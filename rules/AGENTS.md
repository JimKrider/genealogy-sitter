# Genealogy Sitter Core Rules

These rules apply whenever working on a genealogy database, GEDCOM archive, or public family tree export.

## 1. Genealogical Proof Standard (GPS)

- Never infer parent-child, spousal, or sibling links from surname-plus-county similarity alone.
- Crowd-sourced user trees (`WikiTree`, `Ancestry Member Trees`, `FamilySearch Family Tree`, `Geni`) are research leads only and must stay capped below `High` confidence unless backed by primary records.
- Verify Ahnentafel (`K#`) math: father `= 2 * K`, mother `= 2 * K + 1`, even `K > 1` is male, odd `K > 1` is female, and collateral relatives are never marked `is_direct_ancestor = true`.
- Guard against source over-linking and homonym conflation: never link a contemporary newspaper, deed, or vital record to a person if the source date predates their birth or falls `> 5` years after death unless it is explicitly retrospective (obituary, probate, memorial, or genealogy compilation).
- Respect archival dataset date boundaries (for example, do not cite post-1850 passenger index series for pre-1850 arrivals).

## 2. Visual Ink, Paleography & Conflict Handling

- Rotate upside-down or sideways archival scans upright before transcribing names or dates.
- Use high-resolution 1:1 crops (and inverted black-on-white contrast for dark microfilm) when distinguishing cursive or German Kurrent glyphs (such as `ch` vs. `d`).
- Treat retrospective bronze grave markers and later memorials as secondary evidence when they disagree with contemporary vital or census records — preserve both dates in `notes` and log the conflict rather than silently overwriting primary ink.

## 3. Biological & Historical Physics

- Reject posthumous marriages, births `> 280` days after a father's death or after a mother's death, maternal ages `< 14` or `> 50`, paternal ages `< 14` or `> 80`, non-twin sibling spacing `< 240` days, and lifespans `> 110` years.
- Never cite a county, state, province, or nation before its legal formation year; record the parent jurisdiction active on the event date.

## 4. Living-Person Privacy Redaction & Run Logging

- Redact living individuals (`is_living: true`, `"Living ..."`, or missing death date with birth year within `110` years) across primary nodes, `families`, and `notes` before public export.
- Strip raw camera roll filenames (`IMG_XXXX`, `DSC_XXXX`, `.HEIC`, `.AAE`) and SSN patterns before publishing, and verify non-zero `FAM` records on exported GEDCOMs.
- Keep automatic run telemetry enabled (`.genealogy-sitter/runs.jsonl`, inspect via `scripts/gps_telemetry.py --summary`) so every audit and export is traceable.
