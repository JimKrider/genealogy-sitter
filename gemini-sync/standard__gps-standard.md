<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [resources/standards/gps-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-standard.md)  
> **Source SHA-256:** `280589d8308f60e6ceee89c9b7d87ad06540231ac4c5726803684c6716a98e68`

# Genealogical Proof Standard (GPS) & Privacy Reference

Genealogy Sitter enforces core evidentiary, biological, historical, and living-privacy rules across GEDCOM 5.5.1 and JSON lineage graphs.

## 1. Confidence Ceilings

| Source Class | Maximum Confidence | Required Corroboration |
| :--- | :--- | :--- |
| Primary vital, church, probate, or land record | `High` | Stored or indexed primary citation |
| Census household enumeration with ages | `High` | Corroborated by a second census or vital record |
| Newspaper obituary or death notice | `Medium` | Vital or burial record required for `High` |
| User-contributed trees (`WikiTree`, `FamilySearch`, `Ancestry`) | `Medium` | Independent primary record required for `High` |

## 2. Kinship & Biological Bounds

- **Ahnentafel Math**: Father `= 2 * K`, mother `= 2 * K + 1`, even `K > 1` must be male, odd `K > 1` must be female, and collateral relatives are never flagged `is_direct_ancestor = true`.
- **Biological Physics**: Reject posthumous marriages, births `> 280` days after a father's death or after a mother's death, maternal ages `< 14` or `> 50`, paternal ages `< 14` or `> 80`, non-twin sibling spacing `1..240` days, and lifespans `> 110` years.
- **Historical Jurisdictions**: Cite the parent county or state active on the event date (for example, `Philadelphia County, PA` before `Montgomery County` formed in `1784`).

## 3. Living-Person Privacy Redaction

Treat anyone as living if flagged `is_living: true`, named `"Living ..."`, or lacking a death/burial date with birth year within `110` years of the current year. Public exports must scrub living names, birth dates, notes, SSNs (`XXX-XX-XXXX`), and raw camera EXIF filenames (`IMG_XXXX`, `.HEIC`, `.AAE`) across primary and secondary surfaces.
