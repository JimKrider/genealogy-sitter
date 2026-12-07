<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [docs/ARCHITECTURE.md](https://github.com/JimKrider/genealogy-sitter/blob/main/docs/ARCHITECTURE.md)  
> **Source SHA-256:** `ab691a2d1de6628838ec0873884d83b6e7b64a3026138614505f15ba50eb572b`

# Genealogy Sitter Architecture

Genealogy Sitter pairs deterministic Python 3.9+ stdlib validators with two read-only specialist agents (`gps-auditor` and `gps-privacy`) so family trees are verified before merging or publishing.

## 1. Deterministic Gate (`scripts/gps_gate.py`)

| Suite | Target Defect Class | Severity |
| :--- | :--- | :--- |
| `A_KINSHIP` | `K#None` literals, `2K` / `2K+1` breaks, `HUSB` / `WIFE` sex mismatch, cycles, `> 2` bio parents | `BLOCKER` |
| `B_BIOLOGY` | Posthumous marriage/birth, maternal `< 14` or `> 50` (warn `14`, `49..50`), paternal `< 14` or `> 80` (warn `76..80`), non-twin siblings `< 240` days, lifespan `> 110` | `BLOCKER` or `MAJOR` |
| `C_GEOGRAPHY` | County, state, or modern territory cited prior to legal formation year | `MAJOR` |
| `D_EVIDENCE` | `High` confidence with zero sources or backed only by crowd trees, prose-vs-field year clash (`> 2` yrs) | `BLOCKER` or `MAJOR` |
| `E_PRIVACY` | Enabled by `--public-mode`: unredacted living names or birth dates in primary or nested surfaces, SSNs, raw camera EXIF filenames | `BLOCKER` or `MAJOR` |

## 2. GEDCOM 5.5.1 & Redaction (`scripts/gps_gedcom.py`)

Converts JSON lineage graphs (`nodes`/`edges` or `individuals`/`families`) to strict UTF-8 GEDCOM 5.5.1 (`INDI` individual, `FAM` family, `BIRT` birth, `DEAT` death, `BURI` burial, `MARR` marriage, `SOUR` source, `NOTE` note), with `<= 255`-byte physical line wrapping via `CONC` (inline continuation) and `CONT` (new line), `XREF` (`@I1@`) validation, and `--redact-living`.

## 3. Offline Name & Jurisdiction Helpers (`scripts/gps_search.py`)

- **Phonetics & Dialects**: `scripts/gps_search.py::russell_soundex` (NARA Soundex) and `scripts/gps_search.py::cologne_phonetics` (Postel 1969) paired with dialect clusters in [surname_orthography.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/surname_orthography.json).
- **Fellegi-Sunter Scoring**: `scripts/gps_search.py::score_record_pair` uses prior log-odds `-2.5` across surname, given-name (*Rufname* core), birth year, place, and FAN (Friends, Associates, Neighbors) anchors (`>= 0.90` `AUTO_CANDIDATE`, `0.60 <= P < 0.90` `HUMAN_REVIEW`, `< 0.60` `REJECT`, with symmetric sex and post-mortem `VETO` gates).
