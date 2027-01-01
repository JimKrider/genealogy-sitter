<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [resources/standards/gps-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-standard.md)  
> **Source SHA-256:** `d1233904d79444a40ef0a71b922db0b5861fbd54f402bd33ff949ab69a5a394f`

# Genealogical Proof Standard (GPS) & Privacy Reference

Genealogy Sitter enforces core evidentiary, biological, historical, and living-privacy rules across GEDCOM 5.5.1 and JSON lineage graphs.

## 1. Confidence Ceilings

| Source Class | Maximum Confidence | Required Corroboration |
| :--- | :--- | :--- |
| Primary vital, church, probate, census, or land record | `High` | Stored or indexed primary citation |
| Newspaper obituary or death notice | `Medium` | Vital, census, or burial record required for `High` |
| User-contributed trees (`WikiTree`, `FamilySearch Family Tree`, `Ancestry Member Trees`, `Geni`, `MyHeritage`) | `Medium` | Independent primary record required for `High` |

## 2. Kinship & Biological Bounds

- **Ahnentafel (`K#`) Math**: In binary ancestor numbering (`K#1` proband), father `= 2 * K`, mother `= 2 * K + 1`, even `K > 1` must be male, odd `K > 1` must be female, and collateral (non-direct-line) relatives are never flagged `is_direct_ancestor = true`.
- **Biological Physics (`BLOCKER`)**: Reject posthumous marriages, births `> 280` days after a father's death or after a mother's death, maternal ages `< 14` or `> 50`, paternal ages `< 14` or `> 80`, marriage before age `13`, non-twin sibling spacing `< 240` days (`1..239` days), and lifespans `> 110` years.
- **Biological & Evidence Warnings (`MAJOR`)**: Flag maternal ages `14` or `49..50`, paternal ages `76..80`, subject biographical note-vs-field year discrepancies `> 2` years (ignoring quoted engravings and bracketed relative lifespans), and contemporary source links predating birth or falling `> 5` years after death (`SOURCE_TIMELINE_MISMATCH`).
- **Visual Ink & Paleography**: Rotate upside-down archival images upright before transcribing, inspect 1:1 inverted crops for ambiguous cursive or German Kurrent signatures, and preserve both dates when a retrospective grave marker disagrees with contemporary vital or census ink.
- **Historical Jurisdictions**: Cite the parent county, state, province, or realm active on the event date (for example, `Virginia` before `West Virginia` formed in `1863`, or `Canada West` before `Ontario` formed in `1867`).

## 3. Living-Person Privacy Redaction & Run Logging

Treat anyone as living if flagged `is_living: true`, named `"Living ..."` (or `"Living"`), or lacking a death/burial date with birth year within `110` years of the current year. Public exports (`--public-mode`) must scrub living names, birth dates, notes, SSNs (`XXX-XX-XXXX`), and raw camera EXIF filenames (`IMG_XXXX`, `DSC_XXXX`, `DCIM`, `PXL`, `MVIMG`, `.HEIC`, `.AAE`, `.XMP`) across primary and nested surfaces, while preserving non-zero `FAM` family links in GEDCOM exports. CLI runs log automatically to `.genealogy-sitter/runs.jsonl` (`scripts/gps_telemetry.py`).
