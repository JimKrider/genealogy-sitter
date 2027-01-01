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
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gps_telemetry  # noqa: E402
DEFAULT_ORTHO_PATH = REPO_ROOT / "resources" / "surname_orthography.json"
DEFAULT_JURISDICTIONS_PATH = REPO_ROOT / "resources" / "jurisdictions.json"

PLACE_STOP_WORDS = {
    "county", "co", "township", "twp", "parish", "city", "town", "village",
    "borough", "state", "province", "territory", "district", "usa", "united", "states",
}


def ascii_fold(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in norm if not unicodedata.combining(ch))


def _is_int_not_bool(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def russell_soundex(word: str) -> str:
    """NARA / American Soundex treating H and W as transparent (non-separating) letters."""
    w = re.sub(r"[^A-Za-z]", "", ascii_fold(word)).upper()
    if not w:
        return ""
    table = str.maketrans("BFPVCGJKQSXZDTLMNR", "111122222222334556")
    first = w[0]
    digits: list[str] = []
    prev = first.translate(table) if first in "BFPVCGJKQSXZDTLMNR" else ""
    for ch in w[1:]:
        if ch in "HW":
            continue
        if ch in "AEIOUY":
            prev = ""
            continue
        code = ch.translate(table)
        if code.isdigit() and code != prev:
            digits.append(code)
            prev = code
    return (first + "".join(digits) + "000")[:4]


def cologne_phonetics(word: str) -> str:
    """Kolner Phonetik (Hans Joachim Postel, 1969) for German/Swiss/Alsatian surnames."""
    w = word.lower().replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss")
    w = ascii_fold(w)
    w = re.sub(r"[^a-z]", "", w)
    if not w:
        return ""

    raw_digits: list[str] = []
    n = len(w)
    for i, ch in enumerate(w):
        nxt = w[i + 1] if i + 1 < n else None
        prv = w[i - 1] if i > 0 else None
        if ch in "aeijouy":
            c = "0"
        elif ch == "h":
            c = ""
        elif ch == "b":
            c = "1"
        elif ch == "p":
            c = "3" if nxt == "h" else "1"
        elif ch in "dt":
            c = "8" if (nxt is not None and nxt in "csz") else "2"
        elif ch in "fvw":
            c = "3"
        elif ch in "gkq":
            c = "4"
        elif ch == "c":
            if i == 0:
                c = "4" if (nxt is not None and nxt in "ahkloqrux") else "8"
            else:
                if prv is not None and prv in "sz":
                    c = "8"
                elif nxt is not None and nxt in "ahkoqux":
                    c = "4"
                else:
                    c = "8"
        elif ch == "x":
            c = "8" if (prv is not None and prv in "ckq") else "48"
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
        for digit in c:
            raw_digits.append(digit)

    deduped: list[str] = []
    for d in raw_digits:
        if not deduped or deduped[-1] != d:
            deduped.append(d)
    if not deduped:
        return ""
    head = deduped[0]
    tail = [d for d in deduped[1:] if d != "0"]
    return head + "".join(tail)


def load_orthography(path: Path | None = None) -> dict[str, Any]:
    target = path if path and path.is_file() else DEFAULT_ORTHO_PATH
    if not target.is_file():
        return {"surname_clusters": {}, "given_name_equivalents": {}, "rufname_prefixes": [], "ocr_confusion_pairs": []}
    return json.loads(target.read_text(encoding="utf-8"))


def _norm_surname_key(text: str) -> str:
    return ascii_fold(text).strip().lower().replace("'", "").replace("’", "")


def expand_name_variants(
    surname: str,
    given_name: str = "",
    dialect: str = "all",
    ortho_path: Path | None = None,
) -> dict[str, Any]:
    cfg = load_orthography(ortho_path)
    s_clean = ascii_fold(surname).strip().lower()
    s_key = _norm_surname_key(surname)
    s_variants: set[str] = {s_clean} if s_clean else set()
    if s_key and s_key != s_clean:
        s_variants.add(s_key)

    for d_key, group_list in cfg.get("surname_clusters", {}).items():
        if dialect != "all" and d_key != dialect:
            continue
        for cluster in group_list:
            norm_cluster = [ascii_fold(x).lower() for x in cluster]
            key_cluster = [_norm_surname_key(x) for x in cluster]
            if s_clean in norm_cluster or s_key in key_cluster:
                s_variants.update(norm_cluster)

    for a, b in cfg.get("ocr_confusion_pairs", []):
        if a in s_key:
            s_variants.add(s_key.replace(a, b, 1))
        if b in s_key:
            s_variants.add(s_key.replace(b, a, 1))

    g_variants: set[str] = set()
    g_clean = ascii_fold(given_name).strip().lower()
    if g_clean:
        g_variants.add(g_clean)
        tokens = g_clean.split()
        rufname_prefixes = set(cfg.get("rufname_prefixes", []))
        core_tokens = tokens[1:] if len(tokens) >= 2 and tokens[0] in rufname_prefixes else tokens
        if core_tokens != tokens:
            g_variants.add(" ".join(core_tokens))
        for root_name, equivs in cfg.get("given_name_equivalents", {}).items():
            pool = [root_name] + equivs
            for tok in core_tokens:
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


def _extract_rufname_core(given_name: str, rufname_prefixes: set[str]) -> str:
    tokens = ascii_fold(given_name).strip().lower().split()
    if len(tokens) >= 2 and tokens[0] in rufname_prefixes:
        return " ".join(tokens[1:])
    return " ".join(tokens)


def score_record_pair(
    person_a: dict[str, Any],
    person_b: dict[str, Any],
    ortho_path: Path | None = None,
) -> dict[str, Any]:
    """Compute Fellegi-Sunter Bayesian log-odds score and posterior P(Match) with hard veto gates."""
    cfg = load_orthography(ortho_path)
    rufname_prefixes = set(cfg.get("rufname_prefixes", []))
    veto_reasons: list[str] = []
    llr = -2.5
    breakdown: dict[str, float] = {"prior": llr}

    sex_a = str(person_a.get("sex") or "").upper()
    sex_b = str(person_b.get("sex") or "").upper()
    if sex_a in ("M", "F") and sex_b in ("M", "F") and sex_a != sex_b:
        veto_reasons.append(f"Sex mismatch: {sex_a} vs {sex_b}")

    # Symmetric post-mortem veto checks
    for label_p, rec_d, label_e, rec_e in (
        ("A", person_a, "B", person_b),
        ("B", person_b, "A", person_a),
    ):
        d_yr = rec_d.get("death_year")
        e_yr = rec_e.get("event_year")
        b_yr = rec_e.get("birth_year")
        if _is_int_not_bool(d_yr) and _is_int_not_bool(e_yr) and e_yr > d_yr + 1:
            veto_reasons.append(f"Person {label_e} event year {e_yr} occurs after Person {label_p} death year {d_yr}")
        if _is_int_not_bool(d_yr) and _is_int_not_bool(b_yr) and b_yr > d_yr:
            veto_reasons.append(f"Person {label_e} birth year {b_yr} occurs after Person {label_p} death year {d_yr}")

    # Surname comparison
    s_a = str(person_a.get("surname") or "")
    s_b = str(person_b.get("surname") or "")
    if s_a and s_b:
        exp_a = set(expand_name_variants(s_a, ortho_path=ortho_path)["surname_variants"])
        sb_fold = ascii_fold(s_b).strip().lower()
        sb_key = _norm_surname_key(s_b)
        cp_a, cp_b = cologne_phonetics(s_a), cologne_phonetics(s_b)
        sx_a, sx_b = russell_soundex(s_a), russell_soundex(s_b)
        if sb_fold in exp_a or sb_key in exp_a:
            w = 3.2
        elif (cp_a and cp_a == cp_b) or (sx_a and sx_a == sx_b):
            w = 2.4
        else:
            sim = difflib.SequenceMatcher(None, _norm_surname_key(s_a), sb_key).ratio()
            w = 1.5 if sim >= 0.80 else (-2.0 if sim < 0.50 else 0.0)
        llr += w
        breakdown["surname"] = w

    # Given name comparison (comparing Rufname core tokens when multi-token German names appear)
    g_a = str(person_a.get("given_name") or "")
    g_b = str(person_b.get("given_name") or "")
    given_w = 0.0
    if g_a and g_b:
        core_a = _extract_rufname_core(g_a, rufname_prefixes)
        core_b = _extract_rufname_core(g_b, rufname_prefixes)
        g_exp = set(expand_name_variants(s_a or "x", core_a, ortho_path=ortho_path)["given_variants"])
        if core_b == core_a:
            given_w = 2.6
        elif core_b in g_exp or any(tok in g_exp for tok in core_b.split()):
            given_w = 1.9
        else:
            sim = difflib.SequenceMatcher(None, core_a, core_b).ratio()
            given_w = 1.0 if sim >= 0.75 else -1.5
        llr += given_w
        breakdown["given_name"] = given_w

    # Birth year proximity
    by_a = person_a.get("birth_year")
    by_b = person_b.get("birth_year")
    birth_w = 0.0
    if _is_int_not_bool(by_a) and _is_int_not_bool(by_b):
        diff = abs(by_a - by_b)
        if diff == 0:
            birth_w = 2.2
        elif diff <= 2:
            birth_w = 1.4
        elif diff <= 5:
            birth_w = 0.4
        elif diff <= 10:
            birth_w = -1.2
        else:
            birth_w = -4.0
        llr += birth_w
        breakdown["birth_year"] = birth_w

    # Place overlap (ignoring generic administrative stop-words)
    pl_a = ascii_fold(str(person_a.get("place") or "")).lower()
    pl_b = ascii_fold(str(person_b.get("place") or "")).lower()
    if pl_a and pl_b:
        toks_a = {t for t in re.findall(r"[a-z]+", pl_a) if len(t) > 2 and t not in PLACE_STOP_WORDS}
        toks_b = {t for t in re.findall(r"[a-z]+", pl_b) if len(t) > 2 and t not in PLACE_STOP_WORDS}
        overlap = toks_a & toks_b
        w = 2.0 if len(overlap) >= 2 else (1.0 if len(overlap) == 1 else -0.8)
        llr += w
        breakdown["place"] = w

    # FAN-club anchors
    anchors_a = {ascii_fold(str(x)).lower() for x in (person_a.get("fan_anchors") or []) if x}
    anchors_b = {ascii_fold(str(x)).lower() for x in (person_b.get("fan_anchors") or []) if x}
    shared_anchors = sorted(anchors_a & anchors_b)
    fan_w = 0.0
    if shared_anchors:
        fan_w = min(4.5, 1.8 * len(shared_anchors))
        llr += fan_w
        breakdown["fan_anchors"] = fan_w

    if veto_reasons:
        return {
            "decision": "VETO",
            "probability": 0.0,
            "llr": round(llr, 4),
            "veto_reasons": veto_reasons,
            "breakdown": breakdown,
            "shared_fan_anchors": shared_anchors,
        }

    prob = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, llr))))
    has_corroboration = (given_w > 0) or (birth_w > 0) or (fan_w > 0)
    if prob >= 0.90 and has_corroboration:
        decision = "AUTO_CANDIDATE"
    elif prob >= 0.60:
        decision = "HUMAN_REVIEW"
    else:
        decision = "REJECT"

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
    parser.add_argument("--no-log", action="store_true", help="Disable automatic telemetry ledger logging")
    parser.add_argument("--ledger", help="Optional override path for runs.jsonl ledger")
    args = parser.parse_args(argv)

    ortho_p = Path(args.orthography_config) if args.orthography_config else None
    jur_p = Path(args.jurisdictions) if args.jurisdictions else None
    ledger_p = Path(args.ledger) if args.ledger else None

    if args.expand_name:
        result: Any = expand_name_variants(args.expand_name, args.given_name, args.dialect, ortho_p)
        gps_telemetry.record_run(
            tool="gps_search",
            action="expand_name",
            target=f"dialect={args.dialect}",
            status="OK",
            ledger_path=ledger_p,
            no_log=args.no_log,
        )
    elif args.jurisdiction_lookup:
        if args.year is None:
            print("--year is required with --jurisdiction-lookup", file=sys.stderr)
            return 2
        result = lookup_historical_jurisdiction(args.jurisdiction_lookup, args.year, jur_p)
        anach = sum(1 for m in result.get("matches", []) if m.get("anachronistic"))
        gps_telemetry.record_run(
            tool="gps_search",
            action="jurisdiction_lookup",
            target=f"{args.jurisdiction_lookup} ({args.year})",
            status="WARN" if anach else "OK",
            majors=anach,
            ledger_path=ledger_p,
            no_log=args.no_log,
        )
    elif args.score_pair:
        pair_p = Path(args.score_pair)
        pair_data = json.loads(pair_p.read_text(encoding="utf-8"))
        result = score_record_pair(pair_data["person_a"], pair_data["person_b"], ortho_p)
        gps_telemetry.record_run(
            tool="gps_search",
            action="score_pair",
            target=pair_p.name,
            target_path=pair_p,
            status=str(result.get("decision") or "OK"),
            ledger_path=ledger_p,
            no_log=args.no_log,
        )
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
