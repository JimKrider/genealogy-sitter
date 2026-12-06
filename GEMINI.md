# Genealogy Sitter — Gemini CLI Context

Genealogy Sitter is a zero-dependency Python 3.9+ verification, living-person privacy, and GEDCOM 5.5.1 toolkit built around the Genealogical Proof Standard (GPS).

## Core Commands

- `/gps-audit`: Run deterministic kinship, Ahnentafel `2K` / `2K+1`, biological physics, historical jurisdiction, and evidence-ceiling checks via `scripts/gps_gate.py`.
- `/gps-redact`: Export living-redacted GEDCOM 5.5.1 via `scripts/gps_gedcom.py` and verify zero living-PII, SSN, or EXIF leaks via `scripts/gps_gate.py --public-mode`.
- `/gps-search`: Expand multi-dialect phonetic name variants, resolve historical county formation dates, and score candidate record pairs via `scripts/gps_search.py`.
