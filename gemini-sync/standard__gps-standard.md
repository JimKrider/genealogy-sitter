<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [resources/standards/gps-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-standard.md)  
> **Source SHA-256:** `8f1a7175e7f0fddaa3a6341aa5652ca4c90e6eabb3362114b9b2930005477e4c`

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
- **Biological & Prose Warnings (`MAJOR`)**: Flag maternal ages `14` or `49..50`, paternal ages `76..80`, and biographical note-vs-field year discrepancies `> 2` years.
- **Historical Jurisdictions**: Cite the parent county or state active on the event date (for example, `Virginia` before `West Virginia` formed in `1863`).

## 3. Living-Person Privacy Redaction

Treat anyone as living if flagged `is_living: true`, named `"Living ..."` (or `"Living"`), or lacking a death/burial date with birth year within `110` years of the current year. Public exports (`--public-mode`) must scrub living names, birth dates, notes, SSNs (`XXX-XX-XXXX`), and raw camera EXIF filenames (`IMG_XXXX`, `DSC_XXXX`, `DCIM`, `PXL`, `MVIMG`, `.HEIC`, `.AAE`, `.XMP`) across primary and nested surfaces.
