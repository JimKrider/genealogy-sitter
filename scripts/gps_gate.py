#!/usr/bin/env python3
"""Genealogy Sitter Key 1 Deterministic GPS, Privacy & Parity Gate.

Zero-dependency Python 3.9+ CLI (stdlib only) auditing GEDCOM (.ged) and JSON
lineage graphs across six deterministic verification suites:
  A. Kinship, XREF, and Ahnentafel (2K / 2K+1) Integrity
  B. Biological and Chronological Physics
  C. Historical Jurisdiction Anachronisms
  D. GPS Confidence Ceilings, Prose-vs-Field Contradictions, Vault & PDF Codecs
  E. Deep Living-Person PII, SSN, and Camera EXIF Quarantine
  F. Cross-Surface Parity (JSON <-> GEDCOM <-> HTML Dashboard KPIs)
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
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gps_gedcom  # noqa: E402

DEFAULT_JURISDICTIONS_PATH = REPO_ROOT / "resources" / "jurisdictions.json"

MONTH_NUM = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

CROWD_TREE_PATTERNS = re.compile(
    r"\b(wikitree|ancestry\s+(?:member|family|public)\s+trees?|familysearch\s+(?:family\s+)?tree|geni\.com|myheritage\s+family\s+tree)\b",
    re.IGNORECASE,
)
PRIMARY_CORROBORATION_PATTERNS = re.compile(
    r"\b(census|certificate|parish|baptism|christening|probate|will|deed|land\s+grant|obituary|headstone|gravestone|passenger|manifest|naturalization|draft|pension|bible|social\s+security|ssdi|nara|church\s+register)\b",
    re.IGNORECASE,
)
EXIF_FILENAME_RE = re.compile(r"\b(?:IMG|DSC|DCIM|PXL|MVIMG)[_-]?\d{3,6}(?:\.[A-Za-z0-9]{2,5})?|\.(?:HEIC|AAE|XMP)\b", re.IGNORECASE)
SSN_RE = re.compile(r"(?<![A-Za-z0-9-])\b\d{3}-\d{2}-\d{4}\b(?![A-Za-z0-9-])")
PROSE_BIRTH_RE = re.compile(r"\b(?:born|b\.|geb\.?)\s*(?:circa|abt\.?|about|c\.)?\s*(\d{4})\b", re.IGNORECASE)
PROSE_DEATH_RE = re.compile(r"\b(?:died|d\.|gest\.?|buried)\s*(?:circa|abt\.?|about|c\.)?\s*(\d{4})\b", re.IGNORECASE)


def parse_exact_date(raw: str | None) -> tuple[dt.date | None, int | None]:
    """Return (exact_date_if_known, year_if_known) from GEDCOM or ISO date string."""
    if not raw:
        return None, None
    txt = str(raw).strip()
    if not txt:
        return None, None
    is_approx = bool(re.match(r"^(?:ABT|ABOUT|BEF|AFT|EST|CIRCA|CA\.?|~|<|>)\b", txt, re.IGNORECASE))
    iso_m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", txt)
    if iso_m and not is_approx:
        try:
            d = dt.date(int(iso_m.group(1)), int(iso_m.group(2)), int(iso_m.group(3)))
            return d, d.year
        except ValueError:
            pass
    ged_m = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\b", txt)
    if ged_m and not is_approx:
        mo = MONTH_NUM.get(ged_m.group(2).upper())
        if mo:
            try:
                d = dt.date(int(ged_m.group(3)), mo, int(ged_m.group(1)))
                return d, d.year
            except ValueError:
                pass
    yr_m = re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b", txt)
    return None, (int(yr_m.group(1)) if yr_m else None)


def parse_k_numbers(raw_k: Any) -> tuple[list[int], bool]:
    """Parse Ahnentafel numbers from scalar, list, or string; return (valid_ints, has_none_literal)."""
    if raw_k is None:
        return [], False
    if isinstance(raw_k, int):
        return ([raw_k] if raw_k >= 1 else []), False
    if isinstance(raw_k, list):
        nums: list[int] = []
        has_none = False
        for item in raw_k:
            sub_nums, sub_none = parse_k_numbers(item)
            nums.extend(sub_nums)
            has_none = has_none or sub_none
        return sorted(set(nums)), has_none
    text = str(raw_k)
    has_none = bool(re.search(r"\bK#(?:None|null|nan)\b", text, re.IGNORECASE))
    nums = [int(m) for m in re.findall(r"(?:K#|(?<!\d))(\d+)\b", text) if int(m) >= 1]
    return sorted(set(nums)), has_none


def add_finding(
    findings: list[dict[str, Any]],
    severity: str,
    code: str,
    suite: str,
    subject: str,
    message: str,
) -> None:
    findings.append({
        "severity": severity,
        "code": code,
        "suite": suite,
        "subject": subject,
        "message": message,
    })


def load_jurisdictions(path: Path | None) -> list[dict[str, Any]]:
    target = path if path and path.is_file() else DEFAULT_JURISDICTIONS_PATH
    if not target.is_file():
        return []
    data = json.loads(target.read_text(encoding="utf-8"))
    rules = data.get("jurisdictions", [])
    compiled: list[dict[str, Any]] = []
    for item in rules:
        pats = [re.compile(p, re.IGNORECASE) for p in item.get("patterns", [])]
        compiled.append({**item, "_compiled": pats})
    return compiled


def normalize_input_dataset(
    gedcom_path: Path | None = None,
    graph_path: Path | None = None,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Load GEDCOM or JSON graph into normalized (people_by_id, families, raw_payload)."""
    if gedcom_path is not None:
        text = gedcom_path.read_text(encoding="utf-8", errors="replace")
        parsed = gps_gedcom.parse_gedcom(text)
        people: dict[str, dict[str, Any]] = {}
        for iid, ind in parsed["individuals"].items():
            src_texts: list[str] = []
            for sref in ind.get("sources", []):
                if sref in parsed["sources"]:
                    src_obj = parsed["sources"][sref]
                    src_texts.append(" ".join(filter(None, [src_obj.get("title"), src_obj.get("text")])))
                else:
                    src_texts.append(sref)
            people[iid] = {
                "id": iid,
                "name": ind.get("name", ""),
                "given_name": ind.get("given_name", ""),
                "surname": ind.get("surname", ""),
                "sex": ind.get("sex", ""),
                "birth_date": ind.get("birth_date", ""),
                "birth_place": ind.get("birth_place", ""),
                "death_date": ind.get("death_date", ""),
                "death_place": ind.get("death_place", ""),
                "burial_date": ind.get("burial_date", ""),
                "burial_place": ind.get("burial_place", ""),
                "notes": "\n".join(ind.get("notes", [])),
                "sources": src_texts,
                "ahnentafel": ind.get("ahnentafel"),
                "objects": ind.get("objects", []),
                "line_errors": parsed["line_errors"],
            }
        families = list(parsed["families"].values())
        return people, families, {"gedcom_text": text, "sources": parsed["sources"]}

    assert graph_path is not None
    raw = json.loads(graph_path.read_text(encoding="utf-8"))
    nodes_map, families = gps_gedcom._extract_graph_nodes_and_families(raw)
    return nodes_map, families, raw


def _flatten_strings(obj: Any, prefix: str = "") -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if isinstance(obj, str):
        out.append((prefix, obj))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            out.extend(_flatten_strings(item, f"{prefix}[{idx}]"))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            nxt = f"{prefix}.{k}" if prefix else str(k)
            out.extend(_flatten_strings(v, nxt))
    return out


def check_pdf_codecs(sources_dir: Path) -> list[dict[str, str]]:
    """Scan PDF files in pure Python stdlib for JPXDecode or JBIG2Decode stream filters."""
    flagged: list[dict[str, str]] = []
    for pdf in sorted(sources_dir.rglob("*.pdf")):
        try:
            raw = pdf.read_bytes()
        except OSError:
            continue
        codecs: list[str] = []
        if b"/JPXDecode" in raw:
            codecs.append("JPXDecode")
        if b"/JBIG2Decode" in raw:
            codecs.append("JBIG2Decode")
        if codecs:
            flagged.append({"path": pdf.as_posix(), "codecs": ", ".join(codecs)})
    return flagged


def run_audit(
    *,
    gedcom_path: Path | None = None,
    graph_path: Path | None = None,
    jurisdictions_path: Path | None = None,
    sources_dir: Path | None = None,
    check_pdfs: bool = False,
    check_living_pii: bool = False,
    public_mode: bool = False,
    html_dashboard: Path | None = None,
    gedcom_compare: Path | None = None,
) -> dict[str, Any]:
    people, families, raw_payload = normalize_input_dataset(gedcom_path=gedcom_path, graph_path=graph_path)
    findings: list[dict[str, Any]] = []
    jurisdictions = load_jurisdictions(jurisdictions_path)

    if gedcom_path is not None:
        gval = gps_gedcom.validate_gedcom_text(raw_payload["gedcom_text"])
        for err in gval["errors"]:
            add_finding(findings, "BLOCKER", "GEDCOM_SYNTAX", "A_KINSHIP", gedcom_path.name, err)

    # Build parent/child maps
    parents_of: dict[str, set[str]] = {pid: set() for pid in people}
    father_of: dict[str, str] = {}
    mother_of: dict[str, str] = {}
    children_of_couple: dict[tuple[str, str], list[str]] = {}

    for f_idx, fam in enumerate(families):
        fid = str(fam.get("id") or f"F{f_idx + 1}")
        husb = fam.get("husb")
        wife = fam.get("wife")
        children = [c for c in (fam.get("children") or []) if c in people]

        # Suite A: Sex-role parity on HUSB/WIFE
        is_same_sex = bool(fam.get("same_sex"))
        if husb and husb in people and not is_same_sex:
            if str(people[husb].get("sex", "")).upper() == "F":
                add_finding(findings, "BLOCKER", "SEX_ROLE_MISMATCH", "A_KINSHIP", f"{fid}/{husb}",
                            f"Family {fid} assigns female individual {husb} ({people[husb].get('name')}) as HUSB")
        if wife and wife in people and not is_same_sex:
            if str(people[wife].get("sex", "")).upper() == "M":
                add_finding(findings, "BLOCKER", "SEX_ROLE_MISMATCH", "A_KINSHIP", f"{fid}/{wife}",
                            f"Family {fid} assigns male individual {wife} ({people[wife].get('name')}) as WIFE")

        # Suite B: Marriage chronology
        m_date, m_year = parse_exact_date(fam.get("marriage_date"))
        for sp_role, sp_id in (("HUSB", husb), ("WIFE", wife)):
            if not sp_id or sp_id not in people:
                continue
            sp = people[sp_id]
            sb_date, sb_year = parse_exact_date(sp.get("birth_date") or sp.get("birth"))
            sd_date, sd_year = parse_exact_date(sp.get("death_date") or sp.get("death"))
            if m_date and sd_date and m_date > sd_date:
                add_finding(findings, "BLOCKER", "POSTHUMOUS_MARRIAGE", "B_BIOLOGY", f"{fid}/{sp_id}",
                            f"Marriage date {m_date} occurs after {sp_role} {sp_id} ({sp.get('name')}) death date {sd_date}")
            elif m_year and sd_year and m_year > sd_year:
                add_finding(findings, "BLOCKER", "POSTHUMOUS_MARRIAGE", "B_BIOLOGY", f"{fid}/{sp_id}",
                            f"Marriage year {m_year} occurs after {sp_role} {sp_id} ({sp.get('name')}) death year {sd_year}")
            if m_year and sb_year and (m_year - sb_year) < 13:
                add_finding(findings, "BLOCKER", "UNDERAGE_MARRIAGE", "B_BIOLOGY", f"{fid}/{sp_id}",
                            f"Spouse {sp_id} ({sp.get('name')}) married at age {m_year - sb_year} (< 13)")

        # Suite C: Marriage jurisdiction anachronism
        m_place = str(fam.get("marriage_place") or "")
        if m_year and m_place:
            for jur in jurisdictions:
                if m_year < jur["formed_year"] and any(p.search(m_place) for p in jur["_compiled"]):
                    add_finding(findings, "MAJOR", "JURISDICTION_ANACHRONISM", "C_GEOGRAPHY", fid,
                                f"Marriage place '{m_place}' in {m_year} predates {jur['label']} formation ({jur['formed_year']}); use {jur['parent_jurisdiction']}")

        couple_key = (str(husb or ""), str(wife or ""))
        for cid in children:
            if cid == husb or cid == wife:
                add_finding(findings, "BLOCKER", "SELF_PARENT_CYCLE", "A_KINSHIP", cid,
                            f"Individual {cid} is listed as their own parent in family {fid}")
                continue
            rel_qual = str(fam.get("pedigree") or fam.get("relationship_type") or "birth").lower()
            if rel_qual in ("birth", "biological", ""):
                if husb and husb in people:
                    parents_of[cid].add(husb)
                    father_of.setdefault(cid, husb)
                if wife and wife in people:
                    parents_of[cid].add(wife)
                    mother_of.setdefault(cid, wife)
                children_of_couple.setdefault(couple_key, []).append(cid)

    # Suite A: >2 bio parents & ancestor cycle detection
    for pid, pset in parents_of.items():
        if len(pset) > 2:
            add_finding(findings, "BLOCKER", "MULTIPLE_BIO_PARENTS", "A_KINSHIP", pid,
                        f"Individual {pid} ({people[pid].get('name')}) has {len(pset)} biological parents: {sorted(pset)}")

    def has_cycle(start_id: str) -> bool:
        visited: set[str] = set()
        stack = list(parents_of.get(start_id, ()))
        while stack:
            cur = stack.pop()
            if cur == start_id:
                return True
            if cur not in visited:
                visited.add(cur)
                stack.extend(parents_of.get(cur, ()))
        return False

    for pid in people:
        if has_cycle(pid):
            add_finding(findings, "BLOCKER", "ANCESTOR_CYCLE", "A_KINSHIP", pid,
                        f"Ancestor graph contains a cycle involving {pid} ({people[pid].get('name')})")

    # Suite A: Ahnentafel 2K / 2K+1 integrity & collateral direct-ancestor leak
    k_by_pid: dict[str, list[int]] = {}
    for pid, p in people.items():
        k_nums, has_none = parse_k_numbers(p.get("ahnentafel") or p.get("k_number") or p.get("k_numbers"))
        if has_none:
            add_finding(findings, "BLOCKER", "K_NONE_LITERAL", "A_KINSHIP", pid,
                        f"Individual {pid} ({p.get('name')}) contains invalid 'K#None' Ahnentafel token")
        k_by_pid[pid] = k_nums
        sex = str(p.get("sex") or "").upper()
        for k in k_nums:
            if k > 1 and sex in ("M", "F"):
                if k % 2 == 0 and sex != "M":
                    add_finding(findings, "BLOCKER", "AHNENTAFEL_PARITY", "A_KINSHIP", pid,
                                f"Even Ahnentafel K#{k} ({p.get('name')}) has sex '{sex}' instead of 'M'")
                elif k % 2 == 1 and sex != "F":
                    add_finding(findings, "BLOCKER", "AHNENTAFEL_PARITY", "A_KINSHIP", pid,
                                f"Odd Ahnentafel K#{k} ({p.get('name')}) has sex '{sex}' instead of 'F'")
        if p.get("is_direct_ancestor") is True and not k_nums:
            add_finding(findings, "BLOCKER", "COLLATERAL_DIRECT_FLAG", "A_KINSHIP", pid,
                        f"Individual {pid} ({p.get('name')}) has is_direct_ancestor=true without a valid Ahnentafel K# number")

    for pid, k_nums in k_by_pid.items():
        if not k_nums:
            continue
        fid = father_of.get(pid)
        mid = mother_of.get(pid)
        for k in k_nums:
            if fid and k_by_pid.get(fid) and (2 * k) not in k_by_pid[fid]:
                add_finding(findings, "BLOCKER", "AHNENTAFEL_MATH", "A_KINSHIP", pid,
                            f"Father {fid} of K#{k} ({people[pid].get('name')}) has {k_by_pid[fid]} instead of expected K#{2 * k}")
            if mid and k_by_pid.get(mid) and (2 * k + 1) not in k_by_pid[mid]:
                add_finding(findings, "BLOCKER", "AHNENTAFEL_MATH", "A_KINSHIP", pid,
                            f"Mother {mid} of K#{k} ({people[pid].get('name')}) has {k_by_pid[mid]} instead of expected K#{2 * k + 1}")

    # Suite B (Person-level + Parent-Child), Suite C (Birth/Death Jurisdictions), Suite D (GPS Confidence + Prose)
    exact_dob_dod_index: dict[tuple[str, str], list[str]] = {}
    for pid, p in people.items():
        name = str(p.get("name") or pid)
        b_raw = p.get("birth_date") or p.get("birth") or ""
        d_raw = p.get("death_date") or p.get("death") or ""
        b_date, b_year = parse_exact_date(b_raw)
        d_date, d_year = parse_exact_date(d_raw)

        if b_date and d_date and d_date < b_date:
            add_finding(findings, "BLOCKER", "DEATH_BEFORE_BIRTH", "B_BIOLOGY", pid,
                        f"{name} death date {d_date} precedes birth date {b_date}")
        elif b_year and d_year and d_year < b_year:
            add_finding(findings, "BLOCKER", "DEATH_BEFORE_BIRTH", "B_BIOLOGY", pid,
                        f"{name} death year {d_year} precedes birth year {b_year}")
        if b_year and d_year and (d_year - b_year) > 110:
            add_finding(findings, "BLOCKER", "IMPOSSIBLE_LIFESPAN", "B_BIOLOGY", pid,
                        f"{name} lifespan {d_year - b_year} years ({b_year}-{d_year}) exceeds 110-year bound")

        if b_date and d_date:
            exact_dob_dod_index.setdefault((b_date.isoformat(), d_date.isoformat()), []).append(pid)

        # Parent biological bounds
        for role_label, parent_id in (("Mother", mother_of.get(pid)), ("Father", father_of.get(pid))):
            if not parent_id or parent_id not in people:
                continue
            par = people[parent_id]
            pb_date, pb_year = parse_exact_date(par.get("birth_date") or par.get("birth"))
            pd_date, pd_year = parse_exact_date(par.get("death_date") or par.get("death"))
            if b_year and pb_year:
                age = b_year - pb_year
                if role_label == "Mother":
                    if age < 14 or age > 50:
                        add_finding(findings, "BLOCKER", "MATERNAL_AGE_BOUND", "B_BIOLOGY", pid,
                                    f"Mother {par.get('name')} ({parent_id}) was age {age} at birth of {name} ({pid})")
                    elif age < 15 or age > 48:
                        add_finding(findings, "MAJOR", "MATERNAL_AGE_WARNING", "B_BIOLOGY", pid,
                                    f"Mother {par.get('name')} ({parent_id}) was age {age} at birth of {name} ({pid})")
                else:
                    if age < 14 or age > 80:
                        add_finding(findings, "BLOCKER", "PATERNAL_AGE_BOUND", "B_BIOLOGY", pid,
                                    f"Father {par.get('name')} ({parent_id}) was age {age} at birth of {name} ({pid})")
                    elif age > 75:
                        add_finding(findings, "MAJOR", "PATERNAL_AGE_WARNING", "B_BIOLOGY", pid,
                                    f"Father {par.get('name')} ({parent_id}) was age {age} at birth of {name} ({pid})")
            if b_date and pd_date:
                delta_days = (b_date - pd_date).days
                if role_label == "Mother" and delta_days > 0:
                    add_finding(findings, "BLOCKER", "POSTHUMOUS_MATERNAL_BIRTH", "B_BIOLOGY", pid,
                                f"{name} born {b_date} after mother {par.get('name')} died on {pd_date}")
                elif role_label == "Father" and delta_days > 280:
                    add_finding(findings, "BLOCKER", "POSTHUMOUS_PATERNAL_BIRTH", "B_BIOLOGY", pid,
                                f"{name} born {b_date} ({delta_days} days after father {par.get('name')} died on {pd_date})")
            elif b_year and pd_year and b_year > (pd_year + (1 if role_label == "Father" else 0)):
                add_finding(findings, "BLOCKER", "POSTHUMOUS_BIRTH", "B_BIOLOGY", pid,
                            f"{name} born {b_year} after {role_label.lower()} {par.get('name')} died in {pd_year}")

        # Suite C: Birth & death historical jurisdictions
        for ev_label, ev_year, ev_place in (
            ("Birth", b_year, str(p.get("birth_place") or "")),
            ("Death", d_year, str(p.get("death_place") or "")),
        ):
            if ev_year and ev_place:
                for jur in jurisdictions:
                    if ev_year < jur["formed_year"] and any(pat.search(ev_place) for pat in jur["_compiled"]):
                        add_finding(findings, "MAJOR", "JURISDICTION_ANACHRONISM", "C_GEOGRAPHY", pid,
                                    f"{ev_label} place '{ev_place}' in {ev_year} for {name} predates {jur['label']} formation ({jur['formed_year']}); use {jur['parent_jurisdiction']}")

        # Suite D: Confidence ceiling & prose-vs-field contradictions
        conf = str(p.get("confidence") or "").strip().lower()
        status_str = str(p.get("status") or "").strip().lower()
        sources_blob = " | ".join(str(s) for s in (p.get("sources") or []))
        if conf in ("high", "verified", "proven"):
            if status_str in ("tentative", "speculative", "candidate", "unverified"):
                add_finding(findings, "BLOCKER", "CONFIDENCE_STATUS_CLASH", "D_EVIDENCE", pid,
                            f"{name} combines confidence='{p.get('confidence')}' with status='{p.get('status')}'")
            if CROWD_TREE_PATTERNS.search(sources_blob) and not PRIMARY_CORROBORATION_PATTERNS.search(sources_blob):
                add_finding(findings, "BLOCKER", "CROWD_TREE_HIGH_CONFIDENCE", "D_EVIDENCE", pid,
                            f"{name} claims '{p.get('confidence')}' confidence citing only crowd-sourced tree(s): {sources_blob[:120]}")

        notes_text = str(p.get("notes") or "")
        if notes_text:
            for bm in PROSE_BIRTH_RE.finditer(notes_text):
                prose_by = int(bm.group(1))
                if b_year and abs(prose_by - b_year) > 2:
                    add_finding(findings, "MAJOR", "PROSE_FIELD_CONTRADICTION", "D_EVIDENCE", pid,
                                f"{name} structured birth year {b_year} contradicts biographical note 'born {prose_by}'")
            for dm in PROSE_DEATH_RE.finditer(notes_text):
                prose_dy = int(dm.group(1))
                if d_year and abs(prose_dy - d_year) > 2:
                    add_finding(findings, "MAJOR", "PROSE_FIELD_CONTRADICTION", "D_EVIDENCE", pid,
                                f"{name} structured death year {d_year} contradicts biographical note 'died {prose_dy}'")

    # Copy-paste exact DOB+DOD across non-twin adults
    for (dob_s, dod_s), pids in exact_dob_dod_index.items():
        if len(pids) > 1:
            add_finding(findings, "MAJOR", "DUPLICATE_LIFESPAN_COPYPASTE", "B_BIOLOGY", ",".join(pids),
                        f"Multiple individuals share identical exact birth ({dob_s}) and death ({dod_s}) dates: {pids}")

    # Sibling spacing 1..240 days
    for couple_key, cids in children_of_couple.items():
        if len(cids) < 2:
            continue
        dated_children: list[tuple[dt.date, str]] = []
        for cid in cids:
            c_date, _ = parse_exact_date(people[cid].get("birth_date") or people[cid].get("birth"))
            if c_date:
                dated_children.append((c_date, cid))
        dated_children.sort()
        for idx in range(len(dated_children) - 1):
            d1, id1 = dated_children[idx]
            d2, id2 = dated_children[idx + 1]
            gap = (d2 - d1).days
            if 0 < gap < 240:
                add_finding(findings, "BLOCKER", "IMPOSSIBLE_SIBLING_SPACING", "B_BIOLOGY", f"{id1},{id2}",
                            f"Full siblings {people[id1].get('name')} ({d1}) and {people[id2].get('name')} ({d2}) are {gap} days apart (< 240 days)")

    # Suite D: Vault file existence & PDF codecs
    if sources_dir is not None and sources_dir.is_dir():
        for pid, p in people.items():
            for ref in p.get("source_files") or []:
                ref_path = sources_dir / str(ref)
                if not ref_path.exists():
                    add_finding(findings, "BLOCKER", "PHANTOM_CITATION_FILE", "D_EVIDENCE", pid,
                                f"{p.get('name')} cites missing archival file: {ref}")
        if check_pdfs:
            for item in check_pdf_codecs(sources_dir):
                add_finding(findings, "MAJOR", "BLACK_PAGE_PDF_CODEC", "D_EVIDENCE", item["path"],
                            f"PDF uses viewer-incompatible codec(s) {item['codecs']}; re-encode to DCTDecode or FlateDecode")

    # Suite E: Deep Living-Person PII, SSN & Camera EXIF Scrubber
    if check_living_pii or public_mode:
        living_people = {pid: p for pid, p in people.items() if gps_gedcom.is_person_living(p)}
        flat_strings = _flatten_strings(raw_payload)
        for pid, lp in living_people.items():
            lname = str(lp.get("name") or "").strip()
            lbirth = str(lp.get("birth_date") or lp.get("birth") or "").strip()
            if public_mode and lname and not lname.lower().startswith("living "):
                add_finding(findings, "BLOCKER", "LIVING_NAME_UNREDACTED", "E_PRIVACY", pid,
                            f"Living person {pid} retains unmasked name '{lname}' in public-mode export")
            if public_mode and lbirth:
                add_finding(findings, "BLOCKER", "LIVING_DOB_UNREDACTED", "E_PRIVACY", pid,
                            f"Living person {pid} retains birth date '{lbirth}' in public-mode export")
                for path_key, text_val in flat_strings:
                    if lbirth in text_val and (not lname or lname.lower() in text_val.lower() or "famil" in path_key.lower() or "couple" in path_key.lower()):
                        if path_key != f"nodes" and not path_key.endswith(".birth_date"):
                            add_finding(findings, "BLOCKER", "LIVING_SECONDARY_SURFACE_LEAK", "E_PRIVACY", path_key,
                                        f"Living birth date '{lbirth}' leaked in secondary surface '{path_key}'")

        for path_key, text_val in flat_strings:
            if SSN_RE.search(text_val):
                add_finding(findings, "BLOCKER", "SSN_PATTERN_LEAK", "E_PRIVACY", path_key,
                            f"Potential SSN pattern detected in '{path_key}'")
            if public_mode and EXIF_FILENAME_RE.search(text_val):
                add_finding(findings, "MAJOR", "RAW_CAMERA_EXIF_FILENAME", "E_PRIVACY", path_key,
                            f"Raw camera/EXIF filename detected in public payload at '{path_key}'")

    # Suite F: Cross-surface parity
    if gedcom_compare is not None and gedcom_compare.is_file():
        g_parsed = gps_gedcom.parse_gedcom(gedcom_compare.read_text(encoding="utf-8", errors="replace"))
        if len(g_parsed["individuals"]) != len(people):
            add_finding(findings, "BLOCKER", "GEDCOM_COUNT_DRIFT", "F_PARITY", gedcom_compare.name,
                        f"Individual count mismatch: canonical={len(people)} vs GEDCOM={len(g_parsed['individuals'])}")

    if html_dashboard is not None and html_dashboard.is_file():
        html_txt = html_dashboard.read_text(encoding="utf-8", errors="replace")
        m_nodes = re.search(r'id=["\']kpi-total-people["\'][^>]*>\s*(\d+)\s*<', html_txt)
        if m_nodes and int(m_nodes.group(1)) != len(people):
            add_finding(findings, "BLOCKER", "HTML_KPI_DRIFT", "F_PARITY", html_dashboard.name,
                        f"HTML KPI kpi-total-people={m_nodes.group(1)} disagrees with canonical count={len(people)}")

    blockers = sum(1 for f in findings if f["severity"] == "BLOCKER")
    majors = sum(1 for f in findings if f["severity"] == "MAJOR")
    nits = sum(1 for f in findings if f["severity"] == "NIT")
    ok = blockers == 0

    return {
        "status": "PASS" if ok else "FAIL",
        "ok": ok,
        "summary": {
            "individuals": len(people),
            "families": len(families),
            "blockers": blockers,
            "majors": majors,
            "nits": nits,
        },
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genealogy Sitter Key 1 Deterministic Audit Gate")
    parser.add_argument("--input", help="Auto-detect .ged or .json input path")
    parser.add_argument("--gedcom", help="Path to GEDCOM (.ged) file")
    parser.add_argument("--graph", help="Path to JSON lineage graph")
    parser.add_argument("--jurisdictions", help="Optional custom jurisdictions JSON rulebook")
    parser.add_argument("--sources-dir", help="Optional archival source folder for vault/PDF checks")
    parser.add_argument("--check-pdfs", action="store_true", help="Scan PDFs for JPXDecode/JBIG2Decode codecs")
    parser.add_argument("--check-living-pii", action="store_true", help="Check SSN/PII hygiene")
    parser.add_argument("--public-mode", action="store_true", help="Enforce strict public living-person redaction")
    parser.add_argument("--html-dashboard", help="Optional HTML dashboard path for KPI count parity")
    parser.add_argument("--gedcom-compare", help="Optional GEDCOM path for cross-surface count parity")
    parser.add_argument("--strict", action="store_true", help="Fail on MAJOR findings as well as BLOCKERs")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    parser.add_argument("--out-report", help="Optional path to write JSON report")
    args = parser.parse_args(argv)

    gedcom_path = Path(args.gedcom) if args.gedcom else None
    graph_path = Path(args.graph) if args.graph else None
    if args.input:
        in_p = Path(args.input)
        if in_p.suffix.lower() == ".ged":
            gedcom_path = in_p
        else:
            graph_path = in_p

    if not gedcom_path and not graph_path:
        print("Provide --input, --gedcom, or --graph", file=sys.stderr)
        return 2
    if gedcom_path and not gedcom_path.is_file():
        print(f"GEDCOM file not found: {gedcom_path}", file=sys.stderr)
        return 2
    if graph_path and not graph_path.is_file():
        print(f"JSON graph file not found: {graph_path}", file=sys.stderr)
        return 2

    res = run_audit(
        gedcom_path=gedcom_path,
        graph_path=graph_path,
        jurisdictions_path=Path(args.jurisdictions) if args.jurisdictions else None,
        sources_dir=Path(args.sources_dir) if args.sources_dir else None,
        check_pdfs=args.check_pdfs,
        check_living_pii=args.check_living_pii,
        public_mode=args.public_mode,
        html_dashboard=Path(args.html_dashboard) if args.html_dashboard else None,
        gedcom_compare=Path(args.gedcom_compare) if args.gedcom_compare else None,
    )

    strict_ok = res["ok"] and (not args.strict or res["summary"]["majors"] == 0)
    res["ok"] = strict_ok
    res["status"] = "PASS" if strict_ok else "FAIL"

    if args.out_report:
        Path(args.out_report).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        s = res["summary"]
        print(
            f"[{res['status']}] individuals={s['individuals']} families={s['families']} "
            f"blockers={s['blockers']} majors={s['majors']} nits={s['nits']}"
        )
        for item in res["findings"]:
            print(f"  [{item['severity']}] {item['code']} ({item['subject']}): {item['message']}")

    return 0 if strict_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
