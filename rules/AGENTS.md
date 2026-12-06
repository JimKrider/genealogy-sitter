# Genealogy Sitter Core Rules

These rules apply whenever working on a genealogy database, GEDCOM archive, research monograph, or public web export.

## 1. Genealogical Proof Standard (GPS) & Kinship Integrity

- Never invent or infer a parent-child, spousal, or sibling link from surname-plus-county similarity alone.
- Every `High` or `Verified` link must cite at least one primary or corroborated independent record stored or indexed in the workspace.
- Crowd-sourced user trees (`WikiTree`, `Ancestry Member Trees`, `FamilySearch Family Tree`, `Geni`, `MyHeritage Tree`) and uncorroborated `Find a Grave` memorials are research leads only and must stay capped at `Medium` or `Speculative` confidence.
- Verify Ahnentafel (`K#`) math on direct ancestors: father `= 2 * K`, mother `= 2 * K + 1`, even `K > 1` is male, odd `K > 1` is female, and collateral relatives are never marked `is_direct_ancestor = true`.

## 2. Biological & Historical Chronology Physics

- Reject or quarantine posthumous marriages, births `> 280` days after a father's death, births after a mother's death, maternal ages `< 14` or `> 50`, paternal ages `< 14` or `> 80`, non-twin sibling spacing `< 240` days, and lifespans `> 110` years.
- Never cite a county, state, or nation before its legal formation year; record the parent jurisdiction active on the event date (for example, `Philadelphia County, Pennsylvania` before `Montgomery County` formed in `1784`).

## 3. Living-Person Privacy & EXIF Quarantine

- Any person who is explicitly flagged living, lacks a death date with a birth year within `110` years of the current year, or is marked `Living` must be redacted before public HTML, GEDCOM, CSV, or document export.
- Redaction must sweep all secondary surfaces (`families`, `couple_containers`, `notes`, `transcriptions`, `sources`, `gedcomx`), not just primary person nodes.
- Strip raw camera roll filenames (`IMG_XXXX`, `DSC_XXXX`, `.HEIC`, `.AAE`) and Social Security Number patterns before publishing.

## 4. Atomic Multi-Surface Sync & Ethical Archival Access

- Whenever the canonical lineage graph changes, regenerate all derivative surfaces (GEDCOM 5.5.1, HTML dashboards, public redacted bundles, CSV/XLSX tables) and verify counts before pushing to cloud storage.
- Use `scripts/gps_cas_sync.py` compare-and-swap (`expected_sha256` plus TTL lease) to prevent multi-writer overwrites.
- Never solve, click through, or bypass CAPTCHAs, login walls, or paywalls; throttle open archival APIs to `<= 1` request per second.
