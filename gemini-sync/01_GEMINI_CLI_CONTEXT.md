<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [GEMINI.md](https://github.com/JimKrider/genealogy-sitter/blob/main/GEMINI.md)  
> **Source SHA-256:** `b7147e87cf6070beeb9fc53e41ad2444009fefc2acf4a689dffb9f90db1896ab`

# Genealogy Sitter — Gemini CLI Context

Genealogy Sitter is a zero-dependency Python 3.9+ verification, privacy redaction, phonetic record-linkage, and GEDCOM 5.5.1 toolkit built around the Genealogical Proof Standard (GPS).

## Core Commands

- `/gps-audit`: Run deterministic kinship, Ahnentafel `2K` / `2K+1`, biological physics, historical jurisdiction, and evidence-ceiling checks via `scripts/gps_gate.py`.
- `/gps-search`: Generate multi-dialect phonetic variants, resolve historical county jurisdictions, compute Fellegi-Sunter match probabilities, and scan ship manifests via `scripts/gps_search_and_link.py`.
- `/gps-redact`: Verify deep living-person privacy redaction, SSN quarantine, and camera EXIF removal via `scripts/gps_gate.py` (`--public-mode` and `--check-living-pii`).
- `/gps-gedcom`: Convert between JSON lineage graphs and strict UTF-8 GEDCOM 5.5.1 via `scripts/gps_gedcom.py`.
- `/gps-sync`: Manage compare-and-swap (`sync_lock.json`) leases and derivative SHA-256 manifests via `scripts/gps_cas_sync.py`.
- `/gps-publish`: Enforce `<= 4`-image upload batching, `JPXDecode` / `JBIG2Decode` PDF codec checks, and clean monograph formatting.

## Non-Negotiable Rules

1. Never cite crowd-sourced online trees (`WikiTree`, `FamilySearch`, `Ancestry Member Trees`) as `High` confidence without independent primary corroboration.
2. Always redact living individuals across primary nodes and all secondary containers before public sharing.
3. Never attempt to bypass CAPTCHAs, login walls, or paywalls.
