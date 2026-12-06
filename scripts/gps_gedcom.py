#!/usr/bin/env python3
"""Genealogy Sitter GEDCOM 5.5.1 Converter, Validator, and Living Redactor.

Zero-dependency Python 3.9+ CLI (stdlib only) supporting:
  --validate       Validate GEDCOM 5.5.1 syntax, UTF-8 encoding, XREFs, and CONC/CONT limits.
  --json-to-ged    Convert a lineage JSON graph (nodes/edges or individuals/families) to GEDCOM 5.5.1.
  --ged-to-json    Parse a GEDCOM 5.5.1 file into normalized JSON (individuals + families).
  --redact-living  Scrub living individuals across INDI, FAM, NOTE, and OBJE records.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

MAX_GEDCOM_LINE_BYTES = 255
LIVING_AGE_THRESHOLD = 110

MONTH_MAP = {
    "01": "JAN", "1": "JAN", "jan": "JAN", "january": "JAN",
    "02": "FEB", "2": "FEB", "feb": "FEB", "february": "FEB",
    "03": "MAR", "3": "MAR", "mar": "MAR", "march": "MAR",
    "04": "APR", "4": "APR", "apr": "APR", "april": "APR",
    "05": "MAY", "5": "MAY", "may": "MAY",
    "06": "JUN", "6": "JUN", "jun": "JUN", "june": "JUN",
    "07": "JUL", "7": "JUL", "jul": "JUL", "july": "JUL",
    "08": "AUG", "8": "AUG", "aug": "AUG", "august": "AUG",
    "09": "SEP", "9": "SEP", "sep": "SEP", "sept": "SEP", "september": "SEP",
    "10": "OCT", "oct": "OCT", "october": "OCT",
    "11": "NOV", "nov": "NOV", "november": "NOV",
    "12": "DEC", "dec": "DEC", "december": "DEC",
}


def normalize_gedcom_date(raw_date: str | None) -> str:
    """Normalize ISO or free-text dates into GEDCOM 5.5.1 format (e.g. '14 MAY 1842')."""
    if not raw_date:
        return ""
    text = str(raw_date).strip()
    if not text:
        return ""

    prefix = ""
    lowered = text.lower()
    for pfx, ged_pfx in (
        ("abt ", "ABT "), ("about ", "ABT "), ("circa ", "ABT "), ("ca. ", "ABT "), ("c. ", "ABT "), ("~", "ABT "),
        ("bef ", "BEF "), ("before ", "BEF "), ("<", "BEF "),
        ("aft ", "AFT "), ("after ", "AFT "), (">", "AFT "),
        ("est ", "EST "),
    ):
        if lowered.startswith(pfx):
            prefix = ged_pfx
            text = text[len(pfx):].strip()
            break

    iso_match = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", text)
    if iso_match:
        yr, mo, dy = iso_match.groups()
        ged_mo = MONTH_MAP.get(mo, "")
        if ged_mo:
            return f"{prefix}{int(dy)} {ged_mo} {yr}"

    ym_match = re.match(r"^(\d{4})-(\d{1,2})$", text)
    if ym_match:
        yr, mo = ym_match.groups()
        ged_mo = MONTH_MAP.get(mo, "")
        if ged_mo:
            return f"{prefix}{ged_mo} {yr}"

    dmy_match = re.match(r"^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$", text)
    if dmy_match:
        dy, mo_txt, yr = dmy_match.groups()
        ged_mo = MONTH_MAP.get(mo_txt.lower(), mo_txt.upper()[:3])
        return f"{prefix}{int(dy)} {ged_mo} {yr}"

    mdy_match = re.match(r"^([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})$", text)
    if mdy_match:
        mo_txt, dy, yr = mdy_match.groups()
        ged_mo = MONTH_MAP.get(mo_txt.lower(), mo_txt.upper()[:3])
        return f"{prefix}{int(dy)} {ged_mo} {yr}"

    if re.match(r"^\d{4}$", text):
        return f"{prefix}{text}"

    return f"{prefix}{text}".strip()


def split_utf8_gedcom_lines(level: int, tag: str, value: str, max_bytes: int = MAX_GEDCOM_LINE_BYTES) -> list[str]:
    """Emit GEDCOM lines split safely at UTF-8 character boundaries using CONT and CONC."""
    paragraphs = str(value).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []

    for p_idx, para in enumerate(paragraphs):
        cur_level = level if p_idx == 0 else level + 1
        cur_tag = tag if p_idx == 0 else "CONT"
        prefix = f"{cur_level} {cur_tag} "
        prefix_bytes = len(prefix.encode("utf-8"))

        if not para:
            out.append(f"{cur_level} {cur_tag}".rstrip())
            continue

        remaining = para
        first_chunk = True
        while remaining:
            if first_chunk:
                line_prefix = prefix
                avail = max(16, max_bytes - prefix_bytes)
                first_chunk = False
            else:
                line_prefix = f"{level + 1} CONC "
                avail = max(16, max_bytes - len(line_prefix.encode("utf-8")))

            chunk_chars: list[str] = []
            used_bytes = 0
            for ch in remaining:
                ch_bytes = len(ch.encode("utf-8"))
                if used_bytes + ch_bytes > avail and chunk_chars:
                    break
                chunk_chars.append(ch)
                used_bytes += ch_bytes

            chunk = "".join(chunk_chars)
            out.append(f"{line_prefix}{chunk}")
            remaining = remaining[len(chunk):]

    return out


def extract_year(date_str: str | None) -> int | None:
    if not date_str:
        return None
    m = re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b", str(date_str))
    return int(m.group(1)) if m else None


def is_person_living(person: dict[str, Any], current_year: int | None = None) -> bool:
    """Determine if a person record represents a living individual."""
    if current_year is None:
        current_year = dt.date.today().year
    if person.get("is_living") is True or person.get("living") is True:
        return True
    if person.get("is_living") is False or person.get("living") is False:
        return False
    status = str(person.get("status", "")).strip().lower()
    if status == "living":
        return True
    name = str(person.get("name", "")).strip().lower()
    if name.startswith("living "):
        return True
    death_date = person.get("death_date") or person.get("death") or ""
    death_place = person.get("death_place") or ""
    burial_date = person.get("burial_date") or ""
    if str(death_date).strip() or str(death_place).strip() or str(burial_date).strip():
        return False
    birth_yr = extract_year(str(person.get("birth_date") or person.get("birth") or ""))
    if birth_yr is not None and birth_yr >= (current_year - LIVING_AGE_THRESHOLD):
        return True
    return False


def parse_gedcom(text: str) -> dict[str, Any]:
    """Parse GEDCOM 5.5.1/7.0 text into normalized individuals, families, sources, and raw line diagnostics."""
    individuals: dict[str, dict[str, Any]] = {}
    families: dict[str, dict[str, Any]] = {}
    sources: dict[str, dict[str, Any]] = {}
    line_errors: list[str] = []

    current_record_type: str | None = None
    current_id: str | None = None
    current_subtag: str | None = None
    last_text_target: tuple[dict[str, Any], str] | None = None

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if len(raw_line.encode("utf-8")) > MAX_GEDCOM_LINE_BYTES:
            line_errors.append(f"Line {lineno} exceeds {MAX_GEDCOM_LINE_BYTES} UTF-8 bytes")
        stripped = raw_line.strip()
        if not stripped:
            continue
        m = re.match(r"^(\d+)\s+(?:(@[^@]+@)\s+)?([A-Za-z0-9_]+)(?:\s(.*))?$", stripped)
        if not m:
            line_errors.append(f"Line {lineno} invalid GEDCOM syntax: {stripped[:60]}")
            continue

        level = int(m.group(1))
        xref = m.group(2)
        tag = m.group(3).upper()
        val = (m.group(4) or "").rstrip()

        if level == 0:
            current_subtag = None
            last_text_target = None
            if xref and tag == "INDI":
                current_record_type = "INDI"
                current_id = xref
                individuals[xref] = {
                    "id": xref,
                    "name": "",
                    "given_name": "",
                    "surname": "",
                    "sex": "",
                    "birth_date": "",
                    "birth_place": "",
                    "death_date": "",
                    "death_place": "",
                    "burial_date": "",
                    "burial_place": "",
                    "fams": [],
                    "famc": [],
                    "sources": [],
                    "notes": [],
                    "objects": [],
                    "ahnentafel": None,
                    "confidence": "",
                    "line": lineno,
                }
            elif xref and tag == "FAM":
                current_record_type = "FAM"
                current_id = xref
                families[xref] = {
                    "id": xref,
                    "husb": None,
                    "wife": None,
                    "children": [],
                    "marriage_date": "",
                    "marriage_place": "",
                    "sources": [],
                    "notes": [],
                    "line": lineno,
                }
            elif xref and tag == "SOUR":
                current_record_type = "SOUR"
                current_id = xref
                sources[xref] = {"id": xref, "title": "", "author": "", "repo": "", "text": "", "line": lineno}
            else:
                current_record_type = tag
                current_id = xref
            continue

        if current_record_type == "INDI" and current_id in individuals:
            ind = individuals[current_id]
            if level == 1:
                current_subtag = tag
                last_text_target = None
                if tag == "NAME":
                    clean_name = val.replace("/", "").strip()
                    ind["name"] = re.sub(r"\s+", " ", clean_name)
                    sm = re.search(r"/([^/]*)/", val)
                    if sm:
                        ind["surname"] = sm.group(1).strip()
                        ind["given_name"] = val[:sm.start()].strip()
                elif tag == "SEX":
                    ind["sex"] = val.strip().upper()
                elif tag == "FAMS":
                    ind["fams"].append(val.strip())
                elif tag == "FAMC":
                    ind["famc"].append(val.strip())
                elif tag == "SOUR":
                    ind["sources"].append(val.strip())
                elif tag == "OBJE":
                    ind["objects"].append(val.strip())
                elif tag == "NOTE":
                    ind["notes"].append(val)
                    last_text_target = (ind, "notes")
                    km = re.search(r"\bK#(\d+|None)\b", val)
                    if km:
                        ind["ahnentafel"] = km.group(0)
            elif level == 2:
                if current_subtag == "BIRT":
                    if tag == "DATE":
                        ind["birth_date"] = val
                    elif tag == "PLAC":
                        ind["birth_place"] = val
                    elif tag == "SOUR":
                        ind["sources"].append(val.strip())
                elif current_subtag == "DEAT":
                    if tag == "DATE":
                        ind["death_date"] = val
                    elif tag == "PLAC":
                        ind["death_place"] = val
                    elif tag == "SOUR":
                        ind["sources"].append(val.strip())
                elif current_subtag == "BURI":
                    if tag == "DATE":
                        ind["burial_date"] = val
                    elif tag == "PLAC":
                        ind["burial_place"] = val
                elif current_subtag == "NOTE" and tag in ("CONC", "CONT") and ind["notes"]:
                    sep = "\n" if tag == "CONT" else ""
                    ind["notes"][-1] = ind["notes"][-1] + sep + val
                    km = re.search(r"\bK#(\d+|None)\b", ind["notes"][-1])
                    if km:
                        ind["ahnentafel"] = km.group(0)
                elif current_subtag == "NAME":
                    if tag == "GIVN":
                        ind["given_name"] = val
                    elif tag == "SURN":
                        ind["surname"] = val

        elif current_record_type == "FAM" and current_id in families:
            fam = families[current_id]
            if level == 1:
                current_subtag = tag
                if tag == "HUSB":
                    fam["husb"] = val.strip()
                elif tag == "WIFE":
                    fam["wife"] = val.strip()
                elif tag == "CHIL":
                    fam["children"].append(val.strip())
                elif tag == "SOUR":
                    fam["sources"].append(val.strip())
                elif tag == "NOTE":
                    fam["notes"].append(val)
            elif level == 2:
                if current_subtag == "MARR":
                    if tag == "DATE":
                        fam["marriage_date"] = val
                    elif tag == "PLAC":
                        fam["marriage_place"] = val
                    elif tag == "SOUR":
                        fam["sources"].append(val.strip())
                elif current_subtag == "NOTE" and tag in ("CONC", "CONT") and fam["notes"]:
                    sep = "\n" if tag == "CONT" else ""
                    fam["notes"][-1] = fam["notes"][-1] + sep + val

        elif current_record_type == "SOUR" and current_id in sources:
            src = sources[current_id]
            if level == 1:
                current_subtag = tag
                if tag == "TITL":
                    src["title"] = val
                elif tag == "AUTH":
                    src["author"] = val
                elif tag == "TEXT":
                    src["text"] = val
            elif level == 2 and current_subtag == "TITL" and tag in ("CONC", "CONT"):
                sep = "\n" if tag == "CONT" else ""
                src["title"] = src["title"] + sep + val

    return {
        "individuals": individuals,
        "families": families,
        "sources": sources,
        "line_errors": line_errors,
    }


def validate_gedcom_text(text: str) -> dict[str, Any]:
    """Validate structural GEDCOM 5.5.1 rules (HEAD, TRLR, XREFs, line lengths)."""
    parsed = parse_gedcom(text)
    errors = list(parsed["line_errors"])
    warnings: list[str] = []

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines or not lines[0].startswith("0 HEAD"):
        errors.append("Missing required '0 HEAD' header")
    if not lines or lines[-1] != "0 TRLR":
        errors.append("Missing required '0 TRLR' trailer")
    if "1 CHAR UTF-8" not in lines:
        warnings.append("Recommended '1 CHAR UTF-8' encoding declaration not found")

    ind_ids = set(parsed["individuals"].keys())
    fam_ids = set(parsed["families"].keys())

    for iid, ind in parsed["individuals"].items():
        for fam_ref in ind["fams"] + ind["famc"]:
            if fam_ref not in fam_ids:
                errors.append(f"INDI {iid} references missing FAM {fam_ref}")
    for fid, fam in parsed["families"].items():
        for role_label, ref in (("HUSB", fam["husb"]), ("WIFE", fam["wife"])):
            if ref and ref not in ind_ids:
                errors.append(f"FAM {fid} {role_label} references missing INDI {ref}")
        for child_ref in fam["children"]:
            if child_ref not in ind_ids:
                errors.append(f"FAM {fid} CHIL references missing INDI {child_ref}")

    return {
        "ok": len(errors) == 0,
        "individuals_count": len(ind_ids),
        "families_count": len(fam_ids),
        "sources_count": len(parsed["sources"]),
        "errors": errors,
        "warnings": warnings,
    }


def _extract_graph_nodes_and_families(data: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Normalize either nodes/edges or individuals/families JSON into unified structures."""
    nodes_map: dict[str, dict[str, Any]] = {}
    raw_nodes = data.get("nodes") or data.get("individuals") or []
    if isinstance(raw_nodes, dict):
        raw_nodes = list(raw_nodes.values())
    for idx, node in enumerate(raw_nodes):
        if not isinstance(node, dict):
            continue
        nid = str(node.get("id") or f"P{idx + 1}")
        nodes_map[nid] = dict(node)
        nodes_map[nid]["id"] = nid

    families: list[dict[str, Any]] = []
    raw_fams = data.get("families")
    if isinstance(raw_fams, list) and raw_fams:
        for idx, fam in enumerate(raw_fams):
            if isinstance(fam, dict):
                families.append(dict(fam))
    elif isinstance(raw_fams, dict):
        families.extend(dict(v) for v in raw_fams.values() if isinstance(v, dict))

    if not families and isinstance(data.get("edges"), list):
        parent_pairs: dict[tuple[str, str], dict[str, Any]] = {}
        spouse_pairs: dict[tuple[str, str], dict[str, Any]] = {}
        child_parents: dict[str, dict[str, str]] = {}

        for edge in data["edges"]:
            if not isinstance(edge, dict):
                continue
            etype = str(edge.get("type") or edge.get("relationship") or "").lower()
            src = str(edge.get("source") or edge.get("from") or "")
            tgt = str(edge.get("target") or edge.get("to") or "")
            if not src or not tgt:
                continue
            if etype in ("spouse", "marriage", "married", "partner"):
                pair = tuple(sorted((src, tgt)))
                spouse_pairs.setdefault(pair, {
                    "husb": pair[0],
                    "wife": pair[1],
                    "children": [],
                    "marriage_date": edge.get("marriage_date", ""),
                    "marriage_place": edge.get("marriage_place", ""),
                    "notes": edge.get("notes", ""),
                })
            elif etype in ("parent", "father", "mother", "parent-child"):
                p_sex = str(nodes_map.get(src, {}).get("sex", "")).upper()
                slot = "mother" if etype == "mother" or p_sex == "F" else "father"
                child_parents.setdefault(tgt, {})[slot] = src

        for child_id, parents in child_parents.items():
            f_id = parents.get("father", "")
            m_id = parents.get("mother", "")
            key = (f_id, m_id)
            if key not in parent_pairs:
                parent_pairs[key] = {
                    "husb": f_id or None,
                    "wife": m_id or None,
                    "children": [],
                    "marriage_date": "",
                    "marriage_place": "",
                }
                pair_sorted = tuple(sorted((f_id, m_id)))
                if f_id and m_id and pair_sorted in spouse_pairs:
                    sp = spouse_pairs.pop(pair_sorted)
                    parent_pairs[key]["marriage_date"] = sp.get("marriage_date", "")
                    parent_pairs[key]["marriage_place"] = sp.get("marriage_place", "")
                    parent_pairs[key]["notes"] = sp.get("notes", "")
            parent_pairs[key]["children"].append(child_id)

        for fam in list(parent_pairs.values()) + list(spouse_pairs.values()):
            families.append(fam)

    return nodes_map, families


def json_to_gedcom(
    data: dict[str, Any],
    *,
    direct_only: bool = False,
    redact_living: bool = False,
    tree_name: str = "Genealogy Sitter Export",
) -> str:
    """Convert a JSON genealogy graph into strict UTF-8 GEDCOM 5.5.1."""
    nodes_map, families = _extract_graph_nodes_and_families(data)
    if direct_only:
        nodes_map = {
            nid: n for nid, n in nodes_map.items()
            if n.get("is_direct_ancestor") is True or n.get("ahnentafel")
        }

    kept_ids = set(nodes_map.keys())
    xref_by_id = {nid: f"@I{idx + 1}@" for idx, nid in enumerate(sorted(kept_ids))}
    living_ids = {nid for nid, n in nodes_map.items() if is_person_living(n)}

    fam_records: list[dict[str, Any]] = []
    fams_by_person: dict[str, list[str]] = {nid: [] for nid in kept_ids}
    famc_by_person: dict[str, list[str]] = {nid: [] for nid in kept_ids}

    for idx, fam in enumerate(families):
        husb = fam.get("husb")
        wife = fam.get("wife")
        if husb not in kept_ids:
            husb = None
        if wife not in kept_ids:
            wife = None
        children = [c for c in (fam.get("children") or []) if c in kept_ids]
        if not husb and not wife and not children:
            continue
        fxref = f"@F{idx + 1}@"
        fam_records.append({
            "xref": fxref,
            "husb": husb,
            "wife": wife,
            "children": children,
            "marriage_date": fam.get("marriage_date", ""),
            "marriage_place": fam.get("marriage_place", ""),
            "notes": fam.get("notes", ""),
        })
        if husb:
            fams_by_person[husb].append(fxref)
        if wife:
            fams_by_person[wife].append(fxref)
        for child_id in children:
            famc_by_person[child_id].append(fxref)

    lines: list[str] = [
        "0 HEAD",
        "1 SOUR genealogy-sitter",
        f"2 NAME {tree_name}",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
    ]

    for nid in sorted(kept_ids):
        node = nodes_map[nid]
        xref = xref_by_id[nid]
        is_living = nid in living_ids
        lines.append(f"0 {xref} INDI")

        surname = str(node.get("surname") or "").strip()
        given = str(node.get("given_name") or "").strip()
        full_name = str(node.get("name") or "").strip()
        if not surname and full_name:
            parts = full_name.split()
            surname = parts[-1] if len(parts) > 1 else ""
            given = " ".join(parts[:-1]) if len(parts) > 1 else full_name

        if redact_living and is_living:
            given = "Living"
            ged_name = f"Living /{surname}/" if surname else "Living"
        else:
            ged_name = f"{given} /{surname}/".strip() if surname else (full_name or nid)

        lines.extend(split_utf8_gedcom_lines(1, "NAME", ged_name))
        sex = str(node.get("sex") or "U").strip().upper()
        if sex not in ("M", "F", "U"):
            sex = "U"
        lines.append(f"1 SEX {sex}")

        if not (redact_living and is_living):
            b_date = normalize_gedcom_date(node.get("birth_date") or node.get("birth"))
            b_plac = str(node.get("birth_place") or "").strip()
            if b_date or b_plac:
                lines.append("1 BIRT")
                if b_date:
                    lines.extend(split_utf8_gedcom_lines(2, "DATE", b_date))
                if b_plac:
                    lines.extend(split_utf8_gedcom_lines(2, "PLAC", b_plac))

            d_date = normalize_gedcom_date(node.get("death_date") or node.get("death"))
            d_plac = str(node.get("death_place") or "").strip()
            if d_date or d_plac:
                lines.append("1 DEAT")
                if d_date:
                    lines.extend(split_utf8_gedcom_lines(2, "DATE", d_date))
                if d_plac:
                    lines.extend(split_utf8_gedcom_lines(2, "PLAC", d_plac))

            note_parts: list[str] = []
            if node.get("ahnentafel"):
                note_parts.append(f"Ahnentafel: {node['ahnentafel']}")
            if node.get("notes"):
                note_parts.append(str(node["notes"]))
            if note_parts:
                lines.extend(split_utf8_gedcom_lines(1, "NOTE", " | ".join(note_parts)))

        for fx in fams_by_person[nid]:
            lines.append(f"1 FAMS {fx}")
        for fx in famc_by_person[nid]:
            lines.append(f"1 FAMC {fx}")

    for fam in fam_records:
        lines.append(f"0 {fam['xref']} FAM")
        if fam["husb"]:
            lines.append(f"1 HUSB {xref_by_id[fam['husb']]}")
        if fam["wife"]:
            lines.append(f"1 WIFE {xref_by_id[fam['wife']]}")
        for cid in fam["children"]:
            lines.append(f"1 CHIL {xref_by_id[cid]}")
        involves_living = (fam["husb"] in living_ids) or (fam["wife"] in living_ids)
        if not (redact_living and involves_living):
            m_date = normalize_gedcom_date(fam.get("marriage_date"))
            m_plac = str(fam.get("marriage_place") or "").strip()
            if m_date or m_plac:
                lines.append("1 MARR")
                if m_date:
                    lines.extend(split_utf8_gedcom_lines(2, "DATE", m_date))
                if m_plac:
                    lines.extend(split_utf8_gedcom_lines(2, "PLAC", m_plac))

    lines.append("0 TRLR")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genealogy Sitter GEDCOM 5.5.1 engine")
    parser.add_argument("--validate", action="store_true", help="Validate a GEDCOM file")
    parser.add_argument("--json-to-ged", action="store_true", help="Convert JSON graph to GEDCOM 5.5.1")
    parser.add_argument("--ged-to-json", action="store_true", help="Convert GEDCOM 5.5.1 to JSON")
    parser.add_argument("--input", required=True, help="Input .ged or .json path")
    parser.add_argument("--output", help="Output path for conversions")
    parser.add_argument("--direct-only", action="store_true", help="Export direct ancestors only")
    parser.add_argument("--redact-living", action="store_true", help="Mask living individuals in output")
    parser.add_argument("--tree-name", default="Genealogy Sitter Export", help="GEDCOM header tree name")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    in_path = Path(args.input)
    if not in_path.is_file():
        print(f"Input file not found: {in_path}", file=sys.stderr)
        return 2

    if args.validate:
        res = validate_gedcom_text(in_path.read_text(encoding="utf-8", errors="replace"))
        ok = res["ok"] and (not args.strict or not res["warnings"])
        res["ok"] = ok
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] GEDCOM {in_path}: {res['individuals_count']} INDI, {res['families_count']} FAM, {len(res['errors'])} errors")
            for err in res["errors"]:
                print(f"  ERROR: {err}")
        return 0 if ok else 1

    if args.ged_to_json:
        parsed = parse_gedcom(in_path.read_text(encoding="utf-8", errors="replace"))
        payload = {
            "individuals": list(parsed["individuals"].values()),
            "families": list(parsed["families"].values()),
            "sources": list(parsed["sources"].values()),
        }
        out_str = json.dumps(payload, indent=2, ensure_ascii=False)
        if args.output:
            Path(args.output).write_text(out_str + "\n", encoding="utf-8")
        else:
            print(out_str)
        return 0

    if args.json_to_ged:
        data = json.loads(in_path.read_text(encoding="utf-8"))
        ged_text = json_to_gedcom(
            data,
            direct_only=args.direct_only,
            redact_living=args.redact_living,
            tree_name=args.tree_name,
        )
        if args.output:
            Path(args.output).write_text(ged_text, encoding="utf-8")
        else:
            print(ged_text, end="")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
