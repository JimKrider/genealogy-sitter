# Genealogy Sitter Core Rules

These rules apply whenever working on a genealogy database, GEDCOM archive, or public family tree export.

## 1. Genealogical Proof Standard (GPS)

- Never infer parent-child, spousal, or sibling links from surname-plus-county similarity alone.
- Crowd-sourced user trees (`WikiTree`, `Ancestry Member Trees`, `FamilySearch Family Tree`, `Geni`) are research leads only and must stay capped below `High` confidence unless backed by primary records.
- Verify Ahnentafel (`K#`) math: father `= 2 * K`, mother `= 2 * K + 1`, even `K > 1` is male, odd `K > 1` is female, and collateral relatives are never marked `is_direct_ancestor = true`.

## 2. Biological & Historical Physics

- Reject posthumous marriages, births `> 280` days after a father's death or after a mother's death, maternal ages `< 14` or `> 50`, paternal ages `< 14` or `> 80`, non-twin sibling spacing `< 240` days, and lifespans `> 110` years.
- Never cite a county, state, or nation before its legal formation year; record the parent jurisdiction active on the event date.

## 3. Living-Person Privacy Redaction

- Redact living individuals (`is_living: true`, `"Living ..."`, or missing death date with birth year within `110` years) across primary nodes, `families`, and `notes` before public export.
- Strip raw camera roll filenames (`IMG_XXXX`, `DSC_XXXX`, `.HEIC`, `.AAE`) and SSN patterns before publishing.
