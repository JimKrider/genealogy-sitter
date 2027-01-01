#!/usr/bin/env python3
"""Genealogy Sitter GEDCOM 5.5.1 Converter, Validator, and Living Redactor.

Zero-dependency Python 3.9+ CLI (stdlib only) supporting:
  --validate       Validate GEDCOM 5.5.1 syntax, UTF-8 encoding, XREFs, and 255-byte line limits.
  --json-to-ged    Convert a lineage JSON graph (nodes/edges or individuals/families) to GEDCOM 5.5.1.
  --ged-to-json    Parse a GEDCOM 5.5.1 file into normalized JSON (individuals + families).
  --redact-living  Scrub living individuals across INDI, FAM, and NOTE records (supports .json and .ged).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gps_telemetry  # noqa: E402

# Reserve 2 bytes for CRLF terminator so physical lines never exceed 255 bytes per GEDCOM 5.5.1.
MAX_GEDCOM_LINE_BYTES = 253
LIVING_AGE_THRESHOLD = 110

SSN_RE = re.compile(r"(?<![A-Za-z0-9-])\b\d{3}-\d{2}-\d{4}\b(?![A-Za-z0-9-])")
EXIF_FILENAME_RE = re.compile(
    r"\b(?:IMG|DSC|DCIM|PXL|MVIMG)[_-]?\d{3,6}(?:\.[A-Za-z0-9]{2,5})?|\.(?:HEIC|AAE|XMP)\b",
    re.IGNORECASE,
)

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
                avail = max(1, max_bytes - prefix_bytes)
                first_chunk = False
            else:
                line_prefix = f"{level + 1} CONC "
                avail = max(1, max_bytes - len(line_prefix.encode("utf-8")))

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
    if name == "living" or name.startswith("living "):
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


def _extract_explicit_ahnentafel(note_text: str) -> str | None:
    """Extract Ahnentafel K# tokens only from explicit 'Ahnentafel:' labels or leading K# markers."""
    trimmed = note_text.strip()
    if trimmed.startswith("Ahnentafel:") or re.match(r"^K#(?:\d+|None)\b", trimmed):
        head = trimmed.split("|", 1)[0]
        tokens = re.findall(r"\bK#(?:\d+|None)\b", head)
        if tokens:
            return ", ".join(tokens)
    return None


def parse_gedcom(text: str) -> dict[str, Any]:
    """Parse GEDCOM 5.5.1/7.0 text into normalized individuals, families, and sources."""
    individuals: dict[str, dict[str, Any]] = {}
    families: dict[str, dict[str, Any]] = {}
    sources: dict[str, dict[str, Any]] = {}
    line_errors: list[str] = []

    current_record_type: str | None = None
    current_id: str | None = None
    current_subtag: str | None = None
    last_famc_xref: str | None = None

    for lineno, raw_line in enumerate(text.splitlines(keepends=True), start=1):
        body = raw_line.rstrip("\r\n")
        if len(body.encode("utf-8")) > MAX_GEDCOM_LINE_BYTES:
            line_errors.append(
                f"Line {lineno} body exceeds {MAX_GEDCOM_LINE_BYTES} UTF-8 bytes (exceeds 255-byte GEDCOM 5.5.1 physical limit)"
            )
        stripped = body.strip()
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
            last_famc_xref = None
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
                    "famc_pedi": {},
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
                    fx = val.strip()
                    ind["famc"].append(fx)
                    last_famc_xref = fx
                elif tag == "SOUR":
                    ind["sources"].append(val.strip())
                elif tag == "OBJE":
                    ind["objects"].append(val.strip())
                elif tag == "NOTE":
                    ind["notes"].append(val)
                    if ind["ahnentafel"] is None:
                        ind["ahnentafel"] = _extract_explicit_ahnentafel(val)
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
                elif current_subtag == "FAMC" and tag == "PEDI" and last_famc_xref:
                    ind["famc_pedi"][last_famc_xref] = val.strip().lower()
                elif current_subtag == "NOTE" and tag in ("CONC", "CONT") and ind["notes"]:
                    sep = "\n" if tag == "CONT" else ""
                    ind["notes"][-1] = ind["notes"][-1] + sep + val
                    if ind["ahnentafel"] is None:
                        ind["ahnentafel"] = _extract_explicit_ahnentafel(ind["notes"][-1])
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

    # Propagate 2 PEDI non-biological flags onto families per child
    for iid, ind in individuals.items():
        for fx, pedi in ind.get("famc_pedi", {}).items():
            if fx in families and pedi and pedi not in ("birth", "biological"):
                families[fx].setdefault("child_pedigrees", {})[iid] = pedi

    return {
        "individuals": individuals,
        "families": families,
        "sources": sources,
        "line_errors": line_errors,
    }


def normalize_sex(raw: Any) -> str:
    """Normalize sex labels ('Male', 'Female', 'M', 'F', etc.) to GEDCOM 'M', 'F', or 'U'."""
    val = str(raw or "").strip().upper()
    if val in ("M", "MALE", "MAN", "BOY"):
        return "M"
    if val in ("F", "FEMALE", "WOMAN", "GIRL"):
        return "F"
    return "U"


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
    sour_ids = set(parsed["sources"].keys())

    for iid, ind in parsed["individuals"].items():
        for fam_ref in ind["fams"] + ind["famc"]:
            if fam_ref not in fam_ids:
                errors.append(f"INDI {iid} references missing FAM {fam_ref}")
        for sref in ind["sources"]:
            if sref.startswith("@") and sref.endswith("@") and sref not in sour_ids:
                errors.append(f"INDI {iid} references missing SOUR {sref}")
    for fid, fam in parsed["families"].items():
        for role_label, ref in (("HUSB", fam["husb"]), ("WIFE", fam["wife"])):
            if ref and ref not in ind_ids:
                errors.append(f"FAM {fid} {role_label} references missing INDI {ref}")
        for child_ref in fam["children"]:
            if child_ref not in ind_ids:
                errors.append(f"FAM {fid} CHIL references missing INDI {child_ref}")
        for sref in fam["sources"]:
            if sref.startswith("@") and sref.endswith("@") and sref not in sour_ids:
                errors.append(f"FAM {fid} references missing SOUR {sref}")

    if len(ind_ids) > 10 and len(fam_ids) == 0:
        warnings.append(
            f"GEDCOM contains {len(ind_ids)} individuals but 0 FAM family records (disconnected tree)"
        )

    return {
        "ok": len(errors) == 0,
        "individuals_count": len(ind_ids),
        "families_count": len(fam_ids),
        "sources_count": len(sour_ids),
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
        for fam in raw_fams:
            if isinstance(fam, dict):
                families.append(dict(fam))
    elif isinstance(raw_fams, dict):
        families.extend(dict(v) for v in raw_fams.values() if isinstance(v, dict))

    has_relational_fams = any(
        fam.get("husb") or fam.get("wife") or fam.get("children")
        for fam in families
    )
    if not has_relational_fams and isinstance(data.get("edges"), list) and data["edges"]:
        families = []
        parent_pairs: dict[tuple[str, str], dict[str, Any]] = {}
        spouse_pairs: dict[tuple[str, str], dict[str, Any]] = {}
        child_parents: dict[str, dict[str, str]] = {}
        child_pedigrees_map: dict[str, dict[str, str]] = {}

        for edge in data["edges"]:
            if not isinstance(edge, dict):
                continue
            raw_etype = str(edge.get("type") or edge.get("relationship") or "").lower()
            etype = re.sub(r"[\s_-]+", "", raw_etype)
            src = str(edge.get("source") or edge.get("from") or "")
            tgt = str(edge.get("target") or edge.get("to") or "")
            if not src or not tgt:
                continue
            if etype in ("spouse", "marriage", "married", "partner", "couple"):
                pair = tuple(sorted((src, tgt)))
                sex_0 = normalize_sex(nodes_map.get(pair[0], {}).get("sex"))
                sex_1 = normalize_sex(nodes_map.get(pair[1], {}).get("sex"))
                if sex_0 == "F" and sex_1 != "F":
                    husb_id, wife_id = pair[1], pair[0]
                elif sex_1 == "M" and sex_0 != "M":
                    husb_id, wife_id = pair[1], pair[0]
                else:
                    husb_id, wife_id = pair[0], pair[1]
                spouse_pairs.setdefault(pair, {
                    "husb": husb_id,
                    "wife": wife_id,
                    "children": [],
                    "marriage_date": edge.get("marriage_date", ""),
                    "marriage_place": edge.get("marriage_place", ""),
                    "notes": edge.get("notes", ""),
                })
            elif etype in ("parent", "father", "mother", "parentchild"):
                p_sex = normalize_sex(nodes_map.get(src, {}).get("sex"))
                slot = "mother" if etype == "mother" or p_sex == "F" else "father"
                if slot in child_parents.get(tgt, {}) and child_parents[tgt][slot] != src:
                    alt_slot = "mother" if slot == "father" else "father"
                    if alt_slot not in child_parents[tgt]:
                        slot = alt_slot
                child_parents.setdefault(tgt, {})[slot] = src
                pedi = str(edge.get("pedigree") or edge.get("relationship_type") or "").strip().lower()
                if pedi and pedi not in ("birth", "biological"):
                    child_pedigrees_map.setdefault(tgt, {})[slot] = pedi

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
                    "child_pedigrees": {},
                }
                pair_sorted = tuple(sorted((f_id, m_id)))
                if f_id and m_id and pair_sorted in spouse_pairs:
                    sp = spouse_pairs.pop(pair_sorted)
                    parent_pairs[key]["marriage_date"] = sp.get("marriage_date", "")
                    parent_pairs[key]["marriage_place"] = sp.get("marriage_place", "")
                    parent_pairs[key]["notes"] = sp.get("notes", "")
            parent_pairs[key]["children"].append(child_id)
            if child_id in child_pedigrees_map:
                pedi_vals = list(child_pedigrees_map[child_id].values())
                if pedi_vals:
                    parent_pairs[key]["child_pedigrees"][child_id] = pedi_vals[0]

        for fam in list(parent_pairs.values()) + list(spouse_pairs.values()):
            families.append(fam)

    return nodes_map, families


def _scrub_sensitive_note(note_text: str, living_names: list[str]) -> str:
    cleaned = SSN_RE.sub("[REDACTED-ID]", note_text)
    cleaned = EXIF_FILENAME_RE.sub("[REDACTED-FILE]", cleaned)
    for lname in living_names:
        if lname:
            cleaned = re.sub(re.escape(lname), "Living", cleaned, flags=re.IGNORECASE)
    return cleaned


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
            if n.get("is_direct_ancestor") is True or n.get("ahnentafel") or n.get("kekule_num")
        }

    kept_ids = set(nodes_map.keys())
    xref_by_id = {nid: f"@I{idx + 1}@" for idx, nid in enumerate(sorted(kept_ids))}
    living_ids = {nid for nid, n in nodes_map.items() if is_person_living(n)}
    living_names = [
        str(nodes_map[nid].get("name") or "").strip()
        for nid in living_ids
        if str(nodes_map[nid].get("name") or "").strip()
    ]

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
            ged_name = f"Living /{surname}/" if surname else "Living"
        else:
            ged_name = f"{given} /{surname}/".strip() if surname else (full_name or nid)

        lines.extend(split_utf8_gedcom_lines(1, "NAME", ged_name))
        sex = normalize_sex(node.get("sex"))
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

            bur_date = normalize_gedcom_date(node.get("burial_date"))
            bur_plac = str(node.get("burial_place") or "").strip()
            if bur_date or bur_plac:
                lines.append("1 BURI")
                if bur_date:
                    lines.extend(split_utf8_gedcom_lines(2, "DATE", bur_date))
                if bur_plac:
                    lines.extend(split_utf8_gedcom_lines(2, "PLAC", bur_plac))

            for src_item in node.get("sources") or []:
                s_txt = str(src_item).strip()
                if s_txt:
                    lines.extend(split_utf8_gedcom_lines(1, "SOUR", s_txt))

            note_parts: list[str] = []
            raw_k = node.get("ahnentafel") if node.get("ahnentafel") is not None else node.get("kekule_num")
            if raw_k is not None and str(raw_k).strip():
                k_str = str(raw_k).strip()
                if k_str.isdigit():
                    k_str = f"K#{k_str}"
                note_parts.append(f"Ahnentafel: {k_str}")
            raw_notes = node.get("notes")
            if isinstance(raw_notes, list):
                raw_notes = "\n".join(str(x) for x in raw_notes if x)
            if raw_notes:
                n_str = _scrub_sensitive_note(str(raw_notes), living_names) if redact_living else str(raw_notes)
                note_parts.append(n_str)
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
            f_notes = fam.get("notes")
            if isinstance(f_notes, list):
                f_notes = "\n".join(str(x) for x in f_notes if x)
            if f_notes:
                fn_str = _scrub_sensitive_note(str(f_notes), living_names) if redact_living else str(f_notes)
                lines.extend(split_utf8_gedcom_lines(1, "NOTE", fn_str))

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
    parser.add_argument("--no-log", action="store_true", help="Disable automatic telemetry ledger logging")
    parser.add_argument("--ledger", help="Optional override path for runs.jsonl ledger")
    args = parser.parse_args(argv)

    ledger_p = Path(args.ledger) if args.ledger else None
    in_path = Path(args.input)
    if not in_path.is_file():
        print(f"Input file not found: {in_path}", file=sys.stderr)
        return 2

    if args.validate:
        res = validate_gedcom_text(in_path.read_text(encoding="utf-8", errors="replace"))
        ok = res["ok"] and (not args.strict or not res["warnings"])
        res["ok"] = ok
        gps_telemetry.record_run(
            tool="gps_gedcom",
            action="validate_strict" if args.strict else "validate",
            target=str(in_path),
            target_path=in_path,
            status="PASS" if ok else "FAIL",
            individuals=res.get("individuals_count", 0),
            families=res.get("families_count", 0),
            blockers=len(res.get("errors", [])),
            majors=len(res.get("warnings", [])),
            ledger_path=ledger_p,
            no_log=args.no_log,
        )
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
        gps_telemetry.record_run(
            tool="gps_gedcom",
            action="ged_to_json",
            target=str(in_path),
            target_path=in_path,
            status="OK",
            individuals=len(payload["individuals"]),
            families=len(payload["families"]),
            ledger_path=ledger_p,
            no_log=args.no_log,
        )
        return 0

    if args.json_to_ged or args.redact_living:
        if in_path.suffix.lower() == ".ged":
            parsed = parse_gedcom(in_path.read_text(encoding="utf-8", errors="replace"))
            data: dict[str, Any] = {
                "individuals": list(parsed["individuals"].values()),
                "families": list(parsed["families"].values()),
            }
        else:
            data = json.loads(in_path.read_text(encoding="utf-8"))
        ged_text = json_to_gedcom(
            data,
            direct_only=args.direct_only,
            redact_living=args.redact_living,
            tree_name=args.tree_name,
        )
        out_p = Path(args.output) if args.output else None
        if out_p:
            out_p.write_text(ged_text, encoding="utf-8")
        else:
            print(ged_text, end="")
        val = validate_gedcom_text(ged_text)
        gps_telemetry.record_run(
            tool="gps_gedcom",
            action="json_to_ged_redact" if args.redact_living else "json_to_ged",
            target=str(out_p or in_path),
            target_path=out_p or in_path,
            status="PASS" if val["ok"] else "FAIL",
            individuals=val.get("individuals_count", 0),
            families=val.get("families_count", 0),
            blockers=len(val.get("errors", [])),
            majors=len(val.get("warnings", [])),
            ledger_path=ledger_p,
            no_log=args.no_log,
        )
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
