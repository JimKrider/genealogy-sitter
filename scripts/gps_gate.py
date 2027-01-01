#!/usr/bin/env python3
"""Genealogy Sitter Deterministic GPS & Living-Privacy Gate.

Zero-dependency Python 3.9+ CLI (stdlib only) auditing GEDCOM (.ged) and JSON
lineage graphs across five verification suites:
  A. Kinship, XREF, and Ahnentafel (2K / 2K+1) Integrity
  B. Biological and Chronological Physics
  C. Historical Jurisdiction Anachronisms
  D. GPS Confidence Ceilings and Prose-vs-Field Contradictions
  E. Deep Living-Person PII, SSN, and Camera EXIF Quarantine (--public-mode)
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
import gps_telemetry  # noqa: E402
from collections import Counter  # noqa: E402

DEFAULT_JURISDICTIONS_PATH = REPO_ROOT / "resources" / "jurisdictions.json"

MONTH_NUM = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

CROWD_TREE_PATTERNS = re.compile(
    r"\b(wikitree|ancestry\s+(?:member|family|public)?\s*trees?|familysearch\s+(?:family\s+)?tree|geni(?:\.com|\s+world\s+family\s+tree)?|myheritage\s+(?:family\s+)?tree)\b",
    re.IGNORECASE,
)
PRIMARY_CORROBORATION_PATTERNS = re.compile(
    r"\b(census|certificate|parish|baptism|christening|probate|will|deed|land\s+grant|headstone|gravestone|passenger|manifest|naturalization|draft|pension|bible|social\s+security|ssdi|nara|church\s+register|marriage\s+register)\b",
    re.IGNORECASE,
)
EXIF_FILENAME_RE = re.compile(
    r"\b(?:IMG|DSC|DCIM|PXL|MVIMG)[_-]?\d{3,6}(?:\.[A-Za-z0-9]{2,5})?|\.(?:HEIC|AAE|XMP)\b",
    re.IGNORECASE,
)
SSN_RE = re.compile(r"(?<![A-Za-z0-9-])\b\d{3}-\d{2}-\d{4}\b(?![A-Za-z0-9-])")
PROSE_BIRTH_RE = re.compile(
    r"(?<!father )(?<!mother )(?<!parents )(?<!husband )(?<!wife )(?<!spouse )(?<!son )(?<!daughter )(?<!brother )(?<!sister )"
    r"\b(?:born|b\.|geb\.?)\s*(?:circa|abt\.?|about|c\.)?\s*(\d{4})\b",
    re.IGNORECASE,
)
PROSE_DEATH_RE = re.compile(
    r"(?<!father )(?<!mother )(?<!parents )(?<!husband )(?<!wife )(?<!spouse )(?<!son )(?<!daughter )(?<!brother )(?<!sister )"
    r"\b(?:died|d\.|gest\.?|buried)\s*(?:circa|abt\.?|about|c\.)?\s*(\d{4})\b",
    re.IGNORECASE,
)
RELATIVE_CONTEXT_RE = re.compile(
    r"\b(?:son\s+of|daughter\s+of|child\s+of|father|mother|parents?|husband|wife|spouse|"
    r"brother|sister|sibling|in-law|beside|widow|widower|grandfather|grandmother|"
    r"uncle|aunt|cousin|nephew|niece|descendant|ancestor|homonym|not\s+to\s+be\s+confused|"
    r"distinguished\s+from|housemates?|married\s+[A-Z]|buried\s+(?:beside|with|near))\b",
    re.IGNORECASE,
)
RETROSPECTIVE_SOURCE_RE = re.compile(
    r"\b(?:obit(?:uary)?|death\s+notice|estate|probate|will|headstone|gravestone|marker|"
    r"cemetery|burial|biography|memorial|tribute|annual\s+report|history|compilation|"
    r"family\s+bible|family\s+record|lineage|genealogy|pedigree|index|descendancy|"
    r"ahnentafel|dar|sar|funeral|necrology|retrospective|roster|book|monograph|merge\s+printout|"
    r"ancestry\.com|find\s+a\s+grave|wikitree|familysearch)\b",
    re.IGNORECASE,
)
NODE_NOTES_PATH_RE = re.compile(r"^nodes\[(\d+)\]\.notes$")


def _extract_subject_prose_years(notes_text: str, pattern: re.Pattern[str]) -> list[int]:
    """Extract subject birth/death years from prose while ignoring quoted/bracketed relative dates."""
    if not notes_text:
        return []
    # Mask quoted inscriptions and bracketed/parenthetical inline relative tags
    scrubbed = re.sub(r"['\"][^'\"]{0,240}['\"]", " ", notes_text)
    scrubbed = re.sub(r"\[[^\]]{0,240}\]", " ", scrubbed)
    scrubbed = re.sub(r"\([^)]{0,240}\)", " ", scrubbed)

    years: list[int] = []
    for clause in re.split(r"[.;\n]+", scrubbed):
        clause = clause.strip()
        if not clause:
            continue
        for m in pattern.finditer(clause):
            prefix = clause[max(0, m.start() - 75):m.start()]
            if RELATIVE_CONTEXT_RE.search(prefix):
                continue
            years.append(int(m.group(1)))
    return years


def _extract_gedcomx_citations(node: dict[str, Any]) -> list[str]:
    gx = node.get("gedcomx")
    if not gx:
        return []
    citations: list[str] = []
    if isinstance(gx, dict):
        for key in ("sources", "citations", "evidence", "sourceDescriptions"):
            val = gx.get(key)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict):
                        txt = " ".join(
                            str(item.get(k) or "")
                            for k in ("title", "citation", "url", "about", "id", "description")
                            if item.get(k)
                        ).strip()
                        if txt:
                            citations.append(txt)
                    elif str(item).strip():
                        citations.append(str(item).strip())
        for key in ("about", "url", "source", "citation"):
            if gx.get(key) and str(gx[key]).strip():
                citations.append(str(gx[key]).strip())
    elif isinstance(gx, list):
        for item in gx:
            if str(item).strip():
                citations.append(str(item).strip())
    return citations


def _load_sources_catalog(path: Path | None) -> tuple[dict[str, list[str]], list[dict[str, Any]]]:
    """Load an optional external sources catalog JSON ({'sources': [...]}) keyed by linked person_id."""
    if not path or not path.is_file():
        return {}, []
    raw = json.loads(path.read_text(encoding="utf-8"))
    sources = raw.get("sources") if isinstance(raw, dict) else raw
    if not isinstance(sources, list):
        return {}, []
    by_pid: dict[str, list[str]] = {}
    records: list[dict[str, Any]] = []
    for src in sources:
        if not isinstance(src, dict):
            continue
        records.append(src)
        label = " ".join(
            str(src.get(k) or "").strip()
            for k in ("source_id", "title", "category", "source_type", "rel_path")
            if src.get(k)
        ).strip()
        for lp in src.get("linked_people") or []:
            lpid = lp.get("person_id") if isinstance(lp, dict) else str(lp)
            if lpid and label:
                by_pid.setdefault(str(lpid), []).append(label)
    return by_pid, records


def parse_date_info(raw: str | None) -> tuple[dt.date | None, int | None, str]:
    """Return (exact_date_if_exact, year_if_known, qualifier) where qualifier in {EXACT, APPROX, BEF, AFT, RANGE}."""
    if not raw:
        return None, None, "EXACT"
    txt = str(raw).strip()
    if not txt:
        return None, None, "EXACT"

    qual = "EXACT"
    upper = txt.upper()
    if re.match(r"^(?:BET\b|FROM\b)", upper):
        qual = "RANGE"
    elif re.match(r"^(?:BEF\b|BEFORE\b|<)", upper):
        qual = "BEF"
    elif re.match(r"^(?:AFT\b|AFTER\b|>)", upper):
        qual = "AFT"
    elif re.match(r"^(?:ABT\b|ABOUT\b|EST\b|CAL\b|CIRCA\b|CA\.?|C\.|(?:\~))", upper):
        qual = "APPROX"

    # Handle Old Style / New Style dual year (e.g. 12 FEB 1731/32 -> 1732)
    dual_m = re.search(r"\b(\d{4})/(\d{2})\b", txt)
    if dual_m:
        century = dual_m.group(1)[:2]
        ny_year = int(century + dual_m.group(2))
        txt = txt[:dual_m.start()] + str(ny_year) + txt[dual_m.end():]

    iso_m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", txt)
    if iso_m and qual == "EXACT":
        try:
            d = dt.date(int(iso_m.group(1)), int(iso_m.group(2)), int(iso_m.group(3)))
            return d, d.year, qual
        except ValueError:
            pass
    ged_m = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\b", txt)
    if ged_m and qual == "EXACT":
        mo = MONTH_NUM.get(ged_m.group(2).upper())
        if mo:
            try:
                d = dt.date(int(ged_m.group(3)), mo, int(ged_m.group(1)))
                return d, d.year, qual
            except ValueError:
                pass
    yr_m = re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b", txt)
    return None, (int(yr_m.group(1)) if yr_m else None), qual


def _completed_years(earlier: dt.date, later: dt.date) -> int:
    years = later.year - earlier.year
    if (later.month, later.day) < (earlier.month, earlier.day):
        years -= 1
    return years


def parse_k_numbers(raw_k: Any) -> tuple[list[int], bool]:
    """Parse Ahnentafel numbers from scalar, list, or explicit K# strings; reject bare numbers mixed in prose."""
    if raw_k is None or isinstance(raw_k, bool):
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
    text = str(raw_k).strip()
    has_none = bool(re.search(r"\bK#(?:None|null|nan)\b", text, re.IGNORECASE))
    if re.fullmatch(r"\d+", text):
        val = int(text)
        return ([val] if val >= 1 else []), has_none
    nums = [int(m) for m in re.findall(r"\bK#(\d+)\b", text) if int(m) >= 1]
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
    compiled: list[dict[str, Any]] = []
    for item in data.get("jurisdictions", []):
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
            }
        return people, list(parsed["families"].values()), {"gedcom_text": text, "sources": parsed["sources"]}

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


def _check_place_jurisdiction(
    findings: list[dict[str, Any]],
    jurisdictions: list[dict[str, Any]],
    subject: str,
    ev_label: str,
    ev_year: int | None,
    ev_place: str,
) -> None:
    if not ev_year or not ev_place:
        return
    for jur in jurisdictions:
        if ev_year < jur["formed_year"] and any(pat.search(ev_place) for pat in jur["_compiled"]):
            add_finding(
                findings,
                "MAJOR",
                "JURISDICTION_ANACHRONISM",
                "C_GEOGRAPHY",
                subject,
                f"{ev_label} place '{ev_place}' in {ev_year} predates {jur['label']} formation ({jur['formed_year']}); use {jur['parent_jurisdiction']}",
            )


def run_audit(
    *,
    gedcom_path: Path | None = None,
    graph_path: Path | None = None,
    jurisdictions_path: Path | None = None,
    sources_catalog_path: Path | None = None,
    public_mode: bool = False,
) -> dict[str, Any]:
    people, families, raw_payload = normalize_input_dataset(gedcom_path=gedcom_path, graph_path=graph_path)
    findings: list[dict[str, Any]] = []
    jurisdictions = load_jurisdictions(jurisdictions_path)
    catalog_by_pid, catalog_records = _load_sources_catalog(sources_catalog_path)

    if gedcom_path is not None:
        gval = gps_gedcom.validate_gedcom_text(raw_payload["gedcom_text"])
        for err in gval["errors"]:
            add_finding(findings, "BLOCKER", "GEDCOM_SYNTAX", "A_KINSHIP", gedcom_path.name, err)

    parents_of: dict[str, set[str]] = {pid: set() for pid in people}
    father_of: dict[str, str] = {}
    mother_of: dict[str, str] = {}
    children_by_mother: dict[str, list[str]] = {}
    children_without_mother_by_father: dict[str, list[str]] = {}

    for f_idx, fam in enumerate(families):
        fid = str(fam.get("id") or f"F{f_idx + 1}")
        husb = fam.get("husb")
        wife = fam.get("wife")
        children = [c for c in (fam.get("children") or []) if c in people]
        child_pedigrees = fam.get("child_pedigrees") or {}

        is_same_sex = bool(fam.get("same_sex"))
        if husb and husb in people and not is_same_sex:
            if gps_gedcom.normalize_sex(people[husb].get("sex")) == "F":
                add_finding(findings, "BLOCKER", "SEX_ROLE_MISMATCH", "A_KINSHIP", f"{fid}/{husb}",
                            f"Family {fid} assigns female individual {husb} ({people[husb].get('name')}) as HUSB")
        if wife and wife in people and not is_same_sex:
            if gps_gedcom.normalize_sex(people[wife].get("sex")) == "M":
                add_finding(findings, "BLOCKER", "SEX_ROLE_MISMATCH", "A_KINSHIP", f"{fid}/{wife}",
                            f"Family {fid} assigns male individual {wife} ({people[wife].get('name')}) as WIFE")

        m_date, m_year, m_qual = parse_date_info(fam.get("marriage_date"))
        for sp_role, sp_id in (("HUSB", husb), ("WIFE", wife)):
            if not sp_id or sp_id not in people:
                continue
            sp = people[sp_id]
            sb_date, sb_year, sb_qual = parse_date_info(sp.get("birth_date") or sp.get("birth"))
            sd_date, sd_year, sd_qual = parse_date_info(sp.get("death_date") or sp.get("death"))
            if sd_qual != "AFT":
                if m_date and sd_date and m_date > sd_date:
                    add_finding(findings, "BLOCKER", "POSTHUMOUS_MARRIAGE", "B_BIOLOGY", f"{fid}/{sp_id}",
                                f"Marriage date {m_date} occurs after {sp_role} {sp_id} ({sp.get('name')}) death date {sd_date}")
                elif m_year and sd_year and m_qual != "BEF" and m_year > sd_year:
                    add_finding(findings, "BLOCKER", "POSTHUMOUS_MARRIAGE", "B_BIOLOGY", f"{fid}/{sp_id}",
                                f"Marriage year {m_year} occurs after {sp_role} {sp_id} ({sp.get('name')}) death year {sd_year}")
            if m_date and sb_date:
                mage = _completed_years(sb_date, m_date)
                if mage < 13:
                    add_finding(findings, "BLOCKER", "UNDERAGE_MARRIAGE", "B_BIOLOGY", f"{fid}/{sp_id}",
                                f"Spouse {sp_id} ({sp.get('name')}) married at age {mage} (< 13)")
            elif m_year and sb_year and m_qual != "AFT" and sb_qual != "BEF" and (m_year - sb_year) < 13:
                add_finding(findings, "BLOCKER", "UNDERAGE_MARRIAGE", "B_BIOLOGY", f"{fid}/{sp_id}",
                            f"Spouse {sp_id} ({sp.get('name')}) married at age {m_year - sb_year} (< 13)")

        _check_place_jurisdiction(
            findings, jurisdictions, fid, "Marriage", m_year, str(fam.get("marriage_place") or "")
        )

        fam_rel = str(fam.get("pedigree") or fam.get("relationship_type") or "birth").lower()
        for cid in children:
            if cid == husb or cid == wife:
                add_finding(findings, "BLOCKER", "SELF_PARENT_CYCLE", "A_KINSHIP", cid,
                            f"Individual {cid} is listed as their own parent in family {fid}")
                continue
            rel_qual = str(child_pedigrees.get(cid) or fam_rel).lower()
            if rel_qual in ("birth", "biological", ""):
                if husb and husb in people:
                    parents_of[cid].add(husb)
                    father_of.setdefault(cid, husb)
                if wife and wife in people:
                    parents_of[cid].add(wife)
                    mother_of.setdefault(cid, wife)
                    children_by_mother.setdefault(wife, []).append(cid)
                elif husb and husb in people:
                    children_without_mother_by_father.setdefault(husb, []).append(cid)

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

    k_by_pid: dict[str, list[int]] = {}
    owners_of_k: dict[int, list[str]] = {}
    for pid, p in people.items():
        raw_k = (
            p.get("ahnentafel")
            if p.get("ahnentafel") is not None
            else (p.get("kekule_num") if p.get("kekule_num") is not None else (p.get("k_number") or p.get("k_numbers")))
        )
        k_nums, has_none = parse_k_numbers(raw_k)
        if has_none:
            add_finding(findings, "BLOCKER", "K_NONE_LITERAL", "A_KINSHIP", pid,
                        f"Individual {pid} ({p.get('name')}) contains invalid 'K#None' Ahnentafel token")
        k_by_pid[pid] = k_nums
        sex = gps_gedcom.normalize_sex(p.get("sex"))
        for k in k_nums:
            owners_of_k.setdefault(k, []).append(pid)
            if k > 1 and sex in ("M", "F"):
                if k % 2 == 0 and sex != "M":
                    add_finding(findings, "BLOCKER", "AHNENTAFEL_PARITY", "A_KINSHIP", pid,
                                f"Even Ahnentafel K#{k} ({p.get('name')}) has sex '{sex}' instead of 'M'")
                elif k % 2 == 1 and sex != "F":
                    add_finding(findings, "BLOCKER", "AHNENTAFEL_PARITY", "A_KINSHIP", pid,
                                f"Odd Ahnentafel K#{k} ({p.get('name')}) has sex '{sex}' instead of 'F'")

    for k, pids in owners_of_k.items():
        if len(pids) > 1:
            add_finding(findings, "BLOCKER", "DUPLICATE_AHNENTAFEL", "A_KINSHIP", ",".join(pids),
                        f"Multiple individuals claim Ahnentafel K#{k}: {pids}")

    # Direct ancestor reachability from K#1
    reachable_from_k1: set[str] = set()
    k1_roots = owners_of_k.get(1, [])
    if k1_roots:
        stack = list(k1_roots)
        while stack:
            cur = stack.pop()
            if cur not in reachable_from_k1:
                reachable_from_k1.add(cur)
                stack.extend(parents_of.get(cur, ()))

    for pid, p in people.items():
        if p.get("is_direct_ancestor") is True:
            if not k_by_pid[pid]:
                add_finding(findings, "BLOCKER", "COLLATERAL_DIRECT_FLAG", "A_KINSHIP", pid,
                            f"Individual {pid} ({p.get('name')}) has is_direct_ancestor=true without a valid Ahnentafel K# number")
            elif k1_roots and pid not in reachable_from_k1:
                add_finding(findings, "BLOCKER", "COLLATERAL_DIRECT_FLAG", "A_KINSHIP", pid,
                            f"Individual {pid} ({p.get('name')}) has is_direct_ancestor=true but is not reachable from K#1")

    for pid, k_nums in k_by_pid.items():
        if not k_nums:
            continue
        fid = father_of.get(pid)
        mid = mother_of.get(pid)
        for k in k_nums:
            if fid and (2 * k) not in k_by_pid.get(fid, []):
                add_finding(findings, "BLOCKER", "AHNENTAFEL_MATH", "A_KINSHIP", pid,
                            f"Father {fid} of K#{k} ({people[pid].get('name')}) has {k_by_pid.get(fid, [])} instead of expected K#{2 * k}")
            if mid and (2 * k + 1) not in k_by_pid.get(mid, []):
                add_finding(findings, "BLOCKER", "AHNENTAFEL_MATH", "A_KINSHIP", pid,
                            f"Mother {mid} of K#{k} ({people[pid].get('name')}) has {k_by_pid.get(mid, [])} instead of expected K#{2 * k + 1}")

    exact_dob_dod_index: dict[tuple[str, str], list[str]] = {}
    for pid, p in people.items():
        name = str(p.get("name") or pid)
        b_date, b_year, b_qual = parse_date_info(p.get("birth_date") or p.get("birth"))
        d_date, d_year, d_qual = parse_date_info(p.get("death_date") or p.get("death"))
        _, bur_year, _ = parse_date_info(p.get("burial_date"))

        if b_qual != "AFT" and d_qual != "BEF":
            if b_date and d_date and d_date < b_date:
                add_finding(findings, "BLOCKER", "DEATH_BEFORE_BIRTH", "B_BIOLOGY", pid,
                            f"{name} death date {d_date} precedes birth date {b_date}")
            elif b_year and d_year and b_qual != "BEF" and d_qual != "AFT" and d_year < b_year:
                add_finding(findings, "BLOCKER", "DEATH_BEFORE_BIRTH", "B_BIOLOGY", pid,
                            f"{name} death year {d_year} precedes birth year {b_year}")

        if b_date and d_date:
            lifespan = _completed_years(b_date, d_date)
            if lifespan > 110:
                add_finding(findings, "BLOCKER", "IMPOSSIBLE_LIFESPAN", "B_BIOLOGY", pid,
                            f"{name} lifespan {lifespan} years ({b_date} to {d_date}) exceeds 110-year bound")
            exact_dob_dod_index.setdefault((b_date.isoformat(), d_date.isoformat()), []).append(pid)
        elif b_year and d_year and b_qual == "EXACT" and d_qual == "EXACT" and (d_year - b_year) > 110:
            add_finding(findings, "BLOCKER", "IMPOSSIBLE_LIFESPAN", "B_BIOLOGY", pid,
                        f"{name} lifespan {d_year - b_year} years ({b_year}-{d_year}) exceeds 110-year bound")

        for role_label, parent_id in (("Mother", mother_of.get(pid)), ("Father", father_of.get(pid))):
            if not parent_id or parent_id not in people:
                continue
            par = people[parent_id]
            pb_date, pb_year, pb_qual = parse_date_info(par.get("birth_date") or par.get("birth"))
            pd_date, pd_year, pd_qual = parse_date_info(par.get("death_date") or par.get("death"))
            if b_date and pb_date:
                age = _completed_years(pb_date, b_date)
            elif b_year and pb_year and pb_qual != "BEF" and b_qual != "AFT":
                age = b_year - pb_year
            else:
                age = None

            if age is not None:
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

            if pd_qual != "AFT" and b_qual != "BEF":
                if b_date and pd_date:
                    delta_days = (b_date - pd_date).days
                    if role_label == "Mother" and delta_days > 0:
                        add_finding(findings, "BLOCKER", "POSTHUMOUS_MATERNAL_BIRTH", "B_BIOLOGY", pid,
                                    f"{name} born {b_date} after mother {par.get('name')} died on {pd_date}")
                    elif role_label == "Father" and delta_days > 280:
                        add_finding(findings, "BLOCKER", "POSTHUMOUS_PATERNAL_BIRTH", "B_BIOLOGY", pid,
                                    f"{name} born {b_date} ({delta_days} days after father {par.get('name')} died on {pd_date})")
                elif role_label == "Father" and pd_date and b_year:
                    earliest_b = dt.date(b_year, 1, 1)
                    if (earliest_b - pd_date).days > 280:
                        add_finding(findings, "BLOCKER", "POSTHUMOUS_PATERNAL_BIRTH", "B_BIOLOGY", pid,
                                    f"{name} born {b_year} (> 280 days after father {par.get('name')} died on {pd_date})")
                elif b_year and pd_year and b_year > (pd_year + (1 if role_label == "Father" else 0)):
                    add_finding(findings, "BLOCKER", "POSTHUMOUS_BIRTH", "B_BIOLOGY", pid,
                                f"{name} born {b_year} after {role_label.lower()} {par.get('name')} died in {pd_year}")

        _check_place_jurisdiction(findings, jurisdictions, pid, "Birth", b_year, str(p.get("birth_place") or ""))
        _check_place_jurisdiction(findings, jurisdictions, pid, "Death", d_year, str(p.get("death_place") or ""))
        _check_place_jurisdiction(findings, jurisdictions, pid, "Burial", bur_year, str(p.get("burial_place") or ""))

        conf = str(p.get("confidence") or "").strip().lower()
        status_str = str(p.get("status") or "").strip().lower()
        sources_list = [str(s).strip() for s in (p.get("sources") or []) if str(s).strip()]
        sources_list.extend(_extract_gedcomx_citations(p))
        sources_list.extend(catalog_by_pid.get(pid, []))
        sources_blob = " | ".join(sources_list)
        if conf in ("high", "verified", "proven"):
            if status_str in ("tentative", "speculative", "candidate", "unverified"):
                add_finding(findings, "BLOCKER", "CONFIDENCE_STATUS_CLASH", "D_EVIDENCE", pid,
                            f"{name} combines confidence='{p.get('confidence')}' with status='{p.get('status')}'")
            if not sources_list:
                add_finding(findings, "BLOCKER", "UNSUPPORTED_HIGH_CONFIDENCE", "D_EVIDENCE", pid,
                            f"{name} claims '{p.get('confidence')}' confidence with zero cited sources")
            elif CROWD_TREE_PATTERNS.search(sources_blob) and not PRIMARY_CORROBORATION_PATTERNS.search(sources_blob):
                add_finding(findings, "BLOCKER", "CROWD_TREE_HIGH_CONFIDENCE", "D_EVIDENCE", pid,
                            f"{name} claims '{p.get('confidence')}' confidence citing only crowd-sourced tree(s): {sources_blob[:120]}")

        notes_text = str(p.get("notes") or "")
        if notes_text:
            for prose_by in _extract_subject_prose_years(notes_text, PROSE_BIRTH_RE):
                if b_year and abs(prose_by - b_year) > 2:
                    add_finding(findings, "MAJOR", "PROSE_FIELD_CONTRADICTION", "D_EVIDENCE", pid,
                                f"{name} structured birth year {b_year} contradicts biographical note 'born {prose_by}'")
            for prose_dy in _extract_subject_prose_years(notes_text, PROSE_DEATH_RE):
                if d_year and abs(prose_dy - d_year) > 2:
                    add_finding(findings, "MAJOR", "PROSE_FIELD_CONTRADICTION", "D_EVIDENCE", pid,
                                f"{name} structured death year {d_year} contradicts biographical note 'died {prose_dy}'")

    # External source-catalog timeline check (catches over-linking & homonym conflation)
    for src in catalog_records:
        sid = str(src.get("source_id") or "SOURCE")
        _, ev_year, ev_qual = parse_date_info(src.get("event_date"))
        if not ev_year or ev_qual == "RANGE":
            continue
        meta_blob = " ".join(
            str(src.get(k) or "")
            for k in ("title", "summary", "category", "source_type", "rel_path")
            if src.get(k)
        )
        if RETROSPECTIVE_SOURCE_RE.search(meta_blob):
            continue
        for lp in src.get("linked_people") or []:
            lpid = str(lp.get("person_id") if isinstance(lp, dict) else lp)
            if lpid not in people:
                continue
            lp_rat = str(lp.get("rationale") or "") if isinstance(lp, dict) else ""
            if RETROSPECTIVE_SOURCE_RE.search(lp_rat):
                continue
            person = people[lpid]
            _, pb_year, pb_qual = parse_date_info(person.get("birth_date") or person.get("birth"))
            _, pd_year, pd_qual = parse_date_info(person.get("death_date") or person.get("death"))
            if pb_year and pb_qual != "BEF" and ev_year < (pb_year - 1):
                add_finding(
                    findings,
                    "MAJOR",
                    "SOURCE_TIMELINE_MISMATCH",
                    "D_EVIDENCE",
                    f"{sid}/{lpid}",
                    f"Source {sid} ({ev_year}) predates linked person {person.get('name')} ({lpid}, born {pb_year})",
                )
            elif pd_year and pd_qual != "AFT" and ev_year > (pd_year + 5):
                add_finding(
                    findings,
                    "MAJOR",
                    "SOURCE_TIMELINE_MISMATCH",
                    "D_EVIDENCE",
                    f"{sid}/{lpid}",
                    f"Source {sid} ({ev_year}) occurs >5 years after linked person {person.get('name')} ({lpid}, died {pd_year})",
                )

    for (dob_s, dod_s), pids in exact_dob_dod_index.items():
        if len(pids) > 1:
            add_finding(findings, "MAJOR", "DUPLICATE_LIFESPAN_COPYPASTE", "B_BIOLOGY", ",".join(pids),
                        f"Multiple individuals share identical exact birth ({dob_s}) and death ({dod_s}) dates: {pids}")

    # Sibling spacing grouped by biological mother (plus father-only fallback)
    seen_sib_pairs: set[tuple[str, str]] = set()
    for group in list(children_by_mother.values()) + list(children_without_mother_by_father.values()):
        if len(group) < 2:
            continue
        dated_children: list[tuple[dt.date, str]] = []
        for cid in group:
            c_date, _, _ = parse_date_info(people[cid].get("birth_date") or people[cid].get("birth"))
            if c_date:
                dated_children.append((c_date, cid))
        dated_children.sort()
        for idx in range(len(dated_children) - 1):
            d1, id1 = dated_children[idx]
            d2, id2 = dated_children[idx + 1]
            gap = (d2 - d1).days
            pair_key = (min(id1, id2), max(id1, id2))
            if 0 < gap < 240 and pair_key not in seen_sib_pairs:
                seen_sib_pairs.add(pair_key)
                add_finding(findings, "BLOCKER", "IMPOSSIBLE_SIBLING_SPACING", "B_BIOLOGY", f"{id1},{id2}",
                            f"Non-twin siblings {people[id1].get('name')} ({d1}) and {people[id2].get('name')} ({d2}) are {gap} days apart (< 240 days)")

    if public_mode:
        current_year = dt.date.today().year
        living_people = {pid: p for pid, p in people.items() if gps_gedcom.is_person_living(p, current_year)}
        flat_strings = _flatten_strings(raw_payload)
        for pid, lp in living_people.items():
            lname = str(lp.get("name") or "").strip()
            lbirth = str(lp.get("birth_date") or lp.get("birth") or "").strip()
            if lname and lname.lower() != "living" and not lname.lower().startswith("living "):
                add_finding(findings, "BLOCKER", "LIVING_NAME_UNREDACTED", "E_PRIVACY", pid,
                            f"Living person {pid} retains unmasked name '{lname}' in public-mode export")
            if lbirth:
                add_finding(findings, "BLOCKER", "LIVING_DOB_UNREDACTED", "E_PRIVACY", pid,
                            f"Living person {pid} retains birth date '{lbirth}' in public-mode export")

        raw_nodes_list = raw_payload.get("nodes") if isinstance(raw_payload, dict) and isinstance(raw_payload.get("nodes"), list) else []
        living_full_names = [
            str(lp.get("name") or "").strip()
            for lp in living_people.values()
            if str(lp.get("name") or "").strip()
            and not str(lp.get("name") or "").strip().lower().startswith("living")
            and len(str(lp.get("name") or "").strip()) >= 5
        ]

        for path_key, text_val in flat_strings:
            if SSN_RE.search(text_val):
                add_finding(findings, "BLOCKER", "SSN_PATTERN_LEAK", "E_PRIVACY", path_key,
                            f"Potential SSN pattern detected in '{path_key}'")
            if EXIF_FILENAME_RE.search(text_val):
                add_finding(findings, "MAJOR", "RAW_CAMERA_EXIF_FILENAME", "E_PRIVACY", path_key,
                            f"Raw camera/EXIF filename detected in public payload at '{path_key}'")
            # Check secondary surfaces independently of primary node lbirth
            low_key = path_key.lower()
            if any(tok in low_key for tok in ("famil", "couple", "transcription", "notes")) and not low_key.endswith((".birth_date", ".birth")):
                # If this is a deceased person's own notes field, skip their own deceased birth/death years
                node_m = NODE_NOTES_PATH_RE.match(path_key)
                if node_m and int(node_m.group(1)) < len(raw_nodes_list):
                    owner_node = raw_nodes_list[int(node_m.group(1))]
                    if isinstance(owner_node, dict) and not gps_gedcom.is_person_living(owner_node, current_year):
                        # Only flag deceased notes if a living person's name or an explicit living birth date appears
                        leaked_name = next((ln for ln in living_full_names if re.search(rf"\b{re.escape(ln)}\b", text_val, re.IGNORECASE)), None)
                        if leaked_name:
                            add_finding(findings, "BLOCKER", "LIVING_SECONDARY_SURFACE_LEAK", "E_PRIVACY", path_key,
                                        f"Living person name '{leaked_name}' leaked in deceased node notes '{path_key}'")
                        else:
                            _, own_by, _ = parse_date_info(owner_node.get("birth_date") or owner_node.get("birth"))
                            # Remove closed deceased lifespans (e.g. 1930-1994) before scanning for living births
                            cleaned_txt = re.sub(r"\b(?:19|20)\d{2}\s*[–—-]\s*(?:19|20)\d{2}\b", " ", text_val)
                            for bm in re.finditer(r"\b(?:born|b\.)\s+(?:[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+)?(\d{4})\b", cleaned_txt, re.IGNORECASE):
                                yr_val = int(bm.group(1))
                                if yr_val >= (current_year - gps_gedcom.LIVING_AGE_THRESHOLD) and yr_val != own_by:
                                    add_finding(findings, "BLOCKER", "LIVING_SECONDARY_SURFACE_LEAK", "E_PRIVACY", path_key,
                                                f"Potential living birth year {yr_val} leaked in secondary surface '{path_key}'")
                                    break
                        continue

                for yr_m in re.finditer(r"\b(19\d{2}|20\d{2})\b", text_val):
                    yr_val = int(yr_m.group(1))
                    if yr_val >= (current_year - gps_gedcom.LIVING_AGE_THRESHOLD) and re.search(r"\b(?:born|b\.|\d{4}-\d{2}-\d{2})\b", text_val, re.IGNORECASE):
                        add_finding(findings, "BLOCKER", "LIVING_SECONDARY_SURFACE_LEAK", "E_PRIVACY", path_key,
                                    f"Potential living birth year {yr_val} leaked in secondary surface '{path_key}'")
                        break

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
    parser = argparse.ArgumentParser(description="Genealogy Sitter Deterministic GPS Audit Gate")
    parser.add_argument("--input", help="Auto-detect .ged or .json input path")
    parser.add_argument("--gedcom", help="Path to GEDCOM (.ged) file")
    parser.add_argument("--graph", help="Path to JSON lineage graph")
    parser.add_argument("--jurisdictions", help="Optional custom jurisdictions JSON rulebook")
    parser.add_argument("--sources-catalog", help="Optional external sources catalog JSON (e.g. sources_and_matches.json)")
    parser.add_argument("--public-mode", action="store_true", help="Enforce strict public living-person redaction")
    parser.add_argument("--strict", action="store_true", help="Fail on MAJOR findings as well as BLOCKERs")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    parser.add_argument("--out-report", help="Optional path to write JSON report")
    parser.add_argument("--no-log", action="store_true", help="Disable automatic telemetry ledger logging")
    parser.add_argument("--ledger", help="Optional override path for runs.jsonl ledger")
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
        sources_catalog_path=Path(args.sources_catalog) if args.sources_catalog else None,
        public_mode=args.public_mode,
    )

    strict_ok = res["ok"] and (not args.strict or res["summary"]["majors"] == 0)
    res["ok"] = strict_ok
    res["status"] = "PASS" if strict_ok else "FAIL"

    target_p = gedcom_path or graph_path
    code_counts = dict(Counter(f["code"] for f in res["findings"]).most_common(8))
    action_parts = ["audit"]
    if args.public_mode:
        action_parts.append("public")
    if args.strict:
        action_parts.append("strict")
    gps_telemetry.record_run(
        tool="gps_gate",
        action="_".join(action_parts),
        target=str(target_p),
        target_path=target_p,
        status=res["status"],
        individuals=res["summary"]["individuals"],
        families=res["summary"]["families"],
        blockers=res["summary"]["blockers"],
        majors=res["summary"]["majors"],
        nits=res["summary"]["nits"],
        top_codes=code_counts,
        ledger_path=Path(args.ledger) if args.ledger else None,
        no_log=args.no_log,
    )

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
