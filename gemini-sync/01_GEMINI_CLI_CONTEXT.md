<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [GEMINI.md](https://github.com/JimKrider/genealogy-sitter/blob/main/GEMINI.md)  
> **Source SHA-256:** `fc225d21e34db2ab33989e4caa4152e3a44270685c9328740bfc60a51f5ef4f1`

# Genealogy Sitter — Gemini CLI Context

Genealogy Sitter is a zero-dependency Python 3.9+ verification, living-person privacy, and GEDCOM 5.5.1 toolkit built around the Genealogical Proof Standard (GPS).

## Core Commands

- `/gps-audit`: Run deterministic kinship, Ahnentafel `2K` / `2K+1`, biological physics, historical jurisdiction, external source-timeline, and evidence-ceiling checks via `scripts/gps_gate.py`.
- `/gps-redact`: Export living-redacted GEDCOM 5.5.1 via `scripts/gps_gedcom.py` (with `ParentChild`/`Couple` edge support and `0 FAM` disconnected-tree checks) and verify zero living-PII, SSN, or EXIF leaks via `scripts/gps_gate.py --public-mode`.
- `/gps-search`: Expand multi-dialect phonetic/Kurrent name variants, resolve historical county/province formation dates, and score candidate record pairs via `scripts/gps_search.py`.

All CLI runs log automatically to `.genealogy-sitter/runs.jsonl` (inspect via `scripts/gps_telemetry.py --summary`; opt out with `--no-log`).
