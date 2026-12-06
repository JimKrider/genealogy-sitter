#!/usr/bin/env python3
"""Genealogy Sitter Historical Name Expansion, Jurisdiction Lookup & Record Scoring.

Zero-dependency Python 3.9+ CLI (stdlib only) supporting:
  --expand-name          Multi-dialect phonetic codes, orthography clusters, Rufname, & OCR variants
  --jurisdiction-lookup  Historical parent jurisdiction lookup for a place + year
  --score-pair           Fellegi-Sunter Bayesian record-linkage scorer with chronological veto gates
"""

from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DEFAULT_ORTHO_PATH = REPO_ROOT / "resources" / "surname_orthography.json"
DEFAULT_JURISDICTIONS_PATH = REPO_ROOT / "resources" / "jurisdictions.json"


def ascii_fold(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in norm if not unicodedata.combining(ch))


def russell_soundex(word: str) -> str:
    w = re.sub(r"[^A-Za-z]", "", ascii_fold(word)).upper()
    if not w:
        return ""
    table = str.maketrans("BFPVCGJKQSXZDTLMNR", "111122222222334556")
    first = w[0]
    digits: list[str] = []
    prev = first.translate(table) if first in "BFPVCGJKQSXZDTLMNR" else ""
    for ch in w[1:]:
        if ch in "AEIOUHYW":
            prev = ""
            continue
        code = ch.translate(table)
        if code.isdigit() and code != prev:
            digits.append(code)
            prev = code
    return (first + "".join(digits) + "000")[:4]


def cologne_phonetics(word: str) -> str:
    """Kolner Phonetik (Hans Joachim Postel, 1969) for German/Swiss/Alsatian surnames."""
    w = ascii_fold(word).lower()
    w = (
        w.replace("ä", "a")
        .replace("ö", "o")
        .replace("ü", "u")
        .replace("ß", "ss")
        .replace("ph", "f")
    )
    w = re.sub(r"[^a-z]", "", w)
    if not w:
        return ""

    codes: list[str] = []
    for i, ch in enumerate(w):
        nxt = w[i + 1] if i + 1 < len(w) else ""
        prv = w[i - 1] if i > 0 else ""
        if ch in "aeijouy":
            c = "0"
        elif ch == "h":
            c = ""
        elif ch == "b":
            c = "1"
        elif ch == "p":
            c = "3" if nxt == "h" else "1"
        elif ch in "dt":
            c = "8" if nxt in "csz" else "2"
        elif ch in "fvw":
            c = "3"
        elif ch in "gkq":
            c = "4"
        elif ch == "c":
            if i == 0:
                c = "4" if nxt in "ahkloqrux" else "8"
            else:
                c = "8" if prv in "sz" else ("4" if nxt in "ahkoqux" else "8")
        elif ch == "x":
            c = "8" if prv in "ckq" else "48"
        elif ch == "l":
            c = "5"
        elif ch in "mn":
            c = "6"
        elif ch == "r":
            c = "7"
        elif ch in "sz":
            c = "8"
        else:
            c = ""
        codes.append(c)

    deduped: list[str] = []
    for c in codes:
        if not c:
            continue
        if not deduped or deduped[-1] != c:
            deduped.append(c)
    if not deduped:
        return ""
    head = deduped[0]
    tail = [c for c in deduped[1:] if c != "0"]
    return head + "".join(tail)


def load_orthography(path: Path | None = None) -> dict[str, Any]:
    target = path if path and path.is_file() else DEFAULT_ORTHO_PATH
    if not target.is_file():
        return {"surname_clusters": {}, "given_name_equivalents": {}, "rufname_prefixes": [], "ocr_confusion_pairs": []}
    return json.loads(target.read_text(encoding="utf-8"))


def expand_name_variants(
    surname: str,
    given_name: str = "",
    dialect: str = "all",
    ortho_path: Path | None = None,
) -> dict[str, Any]:
    cfg = load_orthography(ortho_path)
    s_clean = ascii_fold(surname).strip().lower()
    s_variants: set[str] = {s_clean} if s_clean else set()

    for d_key, group_list in cfg.get("surname_clusters", {}).items():
        if dialect != "all" and d_key != dialect:
            continue
        for cluster in group_list:
            norm_cluster = [ascii_fold(x).lower() for x in cluster]
            if s_clean in norm_cluster:
                s_variants.update(norm_cluster)

    for a, b in cfg.get("ocr_confusion_pairs", []):
        if a in s_clean:
            s_variants.add(s_clean.replace(a, b, 1))
        if b in s_clean:
            s_variants.add(s_clean.replace(b, a, 1))

    g_variants: set[str] = set()
    g_clean = ascii_fold(given_name).strip().lower()
    if g_clean:
        g_variants.add(g_clean)
        tokens = g_clean.split()
        rufname_prefixes = set(cfg.get("rufname_prefixes", []))
        if len(tokens) >= 2 and tokens[0] in rufname_prefixes:
            g_variants.add(tokens[1])
            g_variants.add(" ".join(tokens[1:]))
        for root_name, equivs in cfg.get("given_name_equivalents", {}).items():
            pool = [root_name] + equivs
            for tok in tokens:
                if tok in pool:
                    g_variants.update(pool)

    return {
        "surname": surname,
        "soundex": russell_soundex(surname),
        "cologne_phonetics": cologne_phonetics(surname),
        "surname_variants": sorted(s_variants),
        "given_name": given_name,
        "given_variants": sorted(g_variants),
    }


def lookup_historical_jurisdiction(
    place: str,
    year: int,
    jurisdictions_path: Path | None = None,
) -> dict[str, Any]:
    target = jurisdictions_path if jurisdictions_path and jurisdictions_path.is_file() else DEFAULT_JURISDICTIONS_PATH
    rules = json.loads(target.read_text(encoding="utf-8")).get("jurisdictions", []) if target.is_file() else []
    matches: list[dict[str, Any]] = []
    for item in rules:
        if any(re.search(pat, place, re.IGNORECASE) for pat in item.get("patterns", [])):
            is_anachronistic = year < item["formed_year"]
            civil_available = year >= item.get("civil_vital_start_year", 9999)
            matches.append({
                "jurisdiction": item["label"],
                "event_year": year,
                "formed_year": item["formed_year"],
                "anachronistic": is_anachronistic,
                "civil_vital_available": civil_available,
                "recommended_archive_jurisdiction": item["parent_jurisdiction"] if is_anachronistic else item["label"],
            })
    return {"query_place": place, "query_year": year, "matches": matches}


def score_record_pair(
    person_a: dict[str, Any],
    person_b: dict[str, Any],
    ortho_path: Path | None = None,
) -> dict[str, Any]:
    """Compute Fellegi-Sunter Bayesian log-odds score and posterior P(Match) with hard veto gates."""
    veto_reasons: list[str] = []
    llr = -2.5
    breakdown: dict[str, float] = {"prior": llr}

    sex_a = str(person_a.get("sex") or "").upper()
    sex_b = str(person_b.get("sex") or "").upper()
    if sex_a in ("M", "F") and sex_b in ("M", "F") and sex_a != sex_b:
        veto_reasons.append(f"Sex mismatch: {sex_a} vs {sex_b}")

    death_a = person_a.get("death_year")
    event_b = person_b.get("event_year")
    if isinstance(death_a, int) and isinstance(event_b, int) and event_b > death_a + 1:
        veto_reasons.append(f"Event year {event_b} occurs after death year {death_a}")

    s_a = str(person_a.get("surname") or "")
    s_b = str(person_b.get("surname") or "")
    if s_a and s_b:
        exp_a = set(expand_name_variants(s_a, ortho_path=ortho_path)["surname_variants"])
        if ascii_fold(s_b).lower() in exp_a:
            w = 3.2
        elif cologne_phonetics(s_a) == cologne_phonetics(s_b) or russell_soundex(s_a) == russell_soundex(s_b):
            w = 2.4
        else:
            sim = difflib.SequenceMatcher(None, ascii_fold(s_a).lower(), ascii_fold(s_b).lower()).ratio()
            w = 1.5 if sim >= 0.80 else (-2.0 if sim < 0.50 else 0.0)
        llr += w
        breakdown["surname"] = w

    g_a = str(person_a.get("given_name") or "")
    g_b = str(person_b.get("given_name") or "")
    if g_a and g_b:
        g_exp = set(expand_name_variants(s_a or "x", g_a, ortho_path=ortho_path)["given_variants"])
        gb_low = ascii_fold(g_b).lower()
        if gb_low == ascii_fold(g_a).lower():
            w = 2.6
        elif gb_low in g_exp or any(tok in g_exp for tok in gb_low.split()):
            w = 1.9
        else:
            sim = difflib.SequenceMatcher(None, ascii_fold(g_a).lower(), gb_low).ratio()
            w = 1.0 if sim >= 0.75 else -1.5
        llr += w
        breakdown["given_name"] = w

    by_a = person_a.get("birth_year")
    by_b = person_b.get("birth_year")
    if isinstance(by_a, int) and isinstance(by_b, int):
        diff = abs(by_a - by_b)
        if diff == 0:
            w = 2.2
        elif diff <= 2:
            w = 1.4
        elif diff <= 5:
            w = 0.4
        elif diff <= 10:
            w = -1.2
        else:
            w = -4.0
        llr += w
        breakdown["birth_year"] = w

    pl_a = ascii_fold(str(person_a.get("place") or "")).lower()
    pl_b = ascii_fold(str(person_b.get("place") or "")).lower()
    if pl_a and pl_b:
        toks_a = {t for t in re.findall(r"[a-z]+", pl_a) if len(t) > 2}
        toks_b = {t for t in re.findall(r"[a-z]+", pl_b) if len(t) > 2}
        overlap = toks_a & toks_b
        w = 2.0 if len(overlap) >= 2 else (1.0 if len(overlap) == 1 else -0.8)
        llr += w
        breakdown["place"] = w

    anchors_a = {ascii_fold(str(x)).lower() for x in (person_a.get("fan_anchors") or []) if x}
    anchors_b = {ascii_fold(str(x)).lower() for x in (person_b.get("fan_anchors") or []) if x}
    shared_anchors = sorted(anchors_a & anchors_b)
    if shared_anchors:
        w = min(4.5, 1.8 * len(shared_anchors))
        llr += w
        breakdown["fan_anchors"] = w

    if veto_reasons:
        return {
            "decision": "VETO",
            "probability": 0.0,
            "llr": llr,
            "veto_reasons": veto_reasons,
            "breakdown": breakdown,
            "shared_fan_anchors": shared_anchors,
        }

    prob = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, llr))))
    decision = "AUTO_CANDIDATE" if prob >= 0.90 else ("HUMAN_REVIEW" if prob >= 0.60 else "REJECT")
    return {
        "decision": decision,
        "probability": round(prob, 4),
        "llr": round(llr, 4),
        "veto_reasons": [],
        "breakdown": breakdown,
        "shared_fan_anchors": shared_anchors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genealogy Sitter Historical Name & Linkage CLI")
    parser.add_argument("--expand-name", help="Surname to expand across phonetic/orthographic variants")
    parser.add_argument("--given-name", default="", help="Optional given name for diminutive/Rufname expansion")
    parser.add_argument("--dialect", default="all", help="Dialect cluster filter")
    parser.add_argument("--jurisdiction-lookup", help="Place string to check against historical formation dates")
    parser.add_argument("--year", type=int, help="Event year for --jurisdiction-lookup")
    parser.add_argument("--score-pair", help="JSON file containing {'person_a': {...}, 'person_b': {...}}")
    parser.add_argument("--orthography-config", help="Optional custom surname_orthography.json path")
    parser.add_argument("--jurisdictions", help="Optional custom jurisdictions.json path")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--out", help="Optional output file path")
    args = parser.parse_args(argv)

    ortho_p = Path(args.orthography_config) if args.orthography_config else None
    jur_p = Path(args.jurisdictions) if args.jurisdictions else None

    if args.expand_name:
        result: Any = expand_name_variants(args.expand_name, args.given_name, args.dialect, ortho_p)
    elif args.jurisdiction_lookup:
        if args.year is None:
            print("--year is required with --jurisdiction-lookup", file=sys.stderr)
            return 2
        result = lookup_historical_jurisdiction(args.jurisdiction_lookup, args.year, jur_p)
    elif args.score_pair:
        pair_data = json.loads(Path(args.score_pair).read_text(encoding="utf-8"))
        result = score_record_pair(pair_data["person_a"], pair_data["person_b"], ortho_p)
    else:
        parser.print_help()
        return 2

    out_str = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(out_str + "\n", encoding="utf-8")
    print(out_str)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
