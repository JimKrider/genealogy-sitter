<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [docs/ARCHITECTURE.md](https://github.com/JimKrider/genealogy-sitter/blob/main/docs/ARCHITECTURE.md)  
> **Source SHA-256:** `0c7d28bc7ecab9b652b4d58cb43b5e710983085d476b93db2bf62b9683386a4b`

# Genealogy Sitter Architecture

Genealogy Sitter pairs deterministic Python 3.9+ stdlib validators with two read-only specialist agents (`gps-auditor` and `gps-privacy`) so family trees are verified before merging or publishing.

## 1. Deterministic Gate (`scripts/gps_gate.py`)

| Suite | Target Defect Class | Severity |
| :--- | :--- | :--- |
| `A_KINSHIP` | `K#None` literals, `2K` / `2K+1` breaks, `HUSB` / `WIFE` sex mismatch, cycles, `> 2` bio parents | `BLOCKER` |
| `B_BIOLOGY` | Posthumous marriage, birth `> 280` days after father death, maternal age `< 14` or `> 50`, siblings `< 240` days | `BLOCKER` or `MAJOR` |
| `C_GEOGRAPHY` | County, state, or nation cited prior to legal formation year | `MAJOR` |
| `D_EVIDENCE` | `High` confidence backed only by crowd trees, prose-vs-field year contradiction | `BLOCKER` or `MAJOR` |
| `E_PRIVACY` | Unredacted living names or birth dates in primary or nested surfaces, SSNs, `IMG_XXXX` EXIF filenames | `BLOCKER` or `MAJOR` |

## 2. GEDCOM 5.5.1 & Redaction (`scripts/gps_gedcom.py`)

Converts JSON lineage graphs (`nodes`/`edges` or `individuals`/`families`) to strict UTF-8 GEDCOM 5.5.1 with `<= 255`-byte `CONC`/`CONT` wrapping, date normalization, XREF validation, and `--redact-living`.

## 3. Offline Name & Jurisdiction Helpers (`scripts/gps_search.py`)

- **Phonetics & Dialects**: `scripts/gps_search.py::russell_soundex` and `scripts/gps_search.py::cologne_phonetics` paired with dialect clusters in [surname_orthography.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/surname_orthography.json).
- **Fellegi-Sunter Scoring**: `scripts/gps_search.py::score_record_pair` combines log-odds across surname, given name, birth year, place, and FAN anchors with hard sex and post-mortem `VETO` gates.
