<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [docs/ARCHITECTURE.md](https://github.com/JimKrider/genealogy-sitter/blob/main/docs/ARCHITECTURE.md)  
> **Source SHA-256:** `e5e77dc089c547a6ff25f3c5eaa7f706788613c30933e47cf79875e7ec2c6b7e`

# Genealogy Sitter Architecture

Genealogy Sitter pairs deterministic Python 3.9+ stdlib validators with read-only specialist AI auditors so genealogy projects enforce the Genealogical Proof Standard (GPS) before data is merged, exported, or published.

## 1. System Overview

```text
GEDCOM 5.5.1 / JSON Lineage Graph / Archival Vault
        |
        v
  [scripts/gps_gate.py]  <-- resources/jurisdictions.json
        |                    (Kinship, 2K/2K+1, Biology, GPS, PII, Parity)
        +---> PASS (exit 0) ---> [scripts/gps_gedcom.py] / [scripts/gps_cas_sync.py]
        |
        +---> FAIL (exit 1) ---> [agents/gps-inquisitor.md] + [agents/gps-reconciler.md]
```

## 2. Deterministic Verification Suites (`scripts/gps_gate.py`)

| Suite | Target Defect Class | Severity |
| :--- | :--- | :--- |
| `A_KINSHIP` | `K#None` literals, `2K` / `2K+1` breaks, `HUSB` / `WIFE` sex mismatch, cycles, `> 2` bio parents | `BLOCKER` |
| `B_BIOLOGY` | Posthumous marriage, birth `> 280` days after father death, maternal age `< 14` or `> 50`, siblings `< 240` days | `BLOCKER` or `MAJOR` |
| `C_GEOGRAPHY` | County, state, or nation cited prior to legal formation year | `MAJOR` |
| `D_EVIDENCE` | `High` confidence backed only by crowd trees, prose-vs-field year clash, `JPXDecode` PDFs | `BLOCKER` or `MAJOR` |
| `E_PRIVACY` | Unredacted living names or birth dates in secondary surfaces, SSNs, `IMG_XXXX` EXIF filenames | `BLOCKER` or `MAJOR` |
| `F_PARITY` | Individual count mismatch across canonical JSON, `.ged` export, and HTML dashboard KPIs | `BLOCKER` |

## 3. Phonetic & Bayesian Record Linkage (`scripts/gps_search_and_link.py`)

- **Phonetic Encoders**: Implements Russell Soundex (`scripts/gps_search_and_link.py::russell_soundex`) and Cologne Phonetics (`scripts/gps_search_and_link.py::cologne_phonetics`) alongside configurable dialect clusters in [surname_orthography.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/surname_orthography.json).
- **Fellegi-Sunter Scoring**: `scripts/gps_search_and_link.py::score_record_pair` combines log-likelihood ratios across surname, given name, birth-year delta, place overlap, and FAN-club anchors (`spouse`, `parent`, `witness`, `neighbor`), converting log-odds to posterior probability with hard `VETO` gates on sex or post-mortem event conflicts.

## 4. Multi-Surface Packaging (`scripts/sync_gemini_bundle.py`)

Running `python3 scripts/sync_gemini_bundle.py --build` mirrors `skills/*/SKILL.md` into `.agents/skills/*/SKILL.md` and writes a flat, SHA-256-indexed `gemini-sync/` bundle for Gemini Gems, NotebookLM, and Google Drive.
