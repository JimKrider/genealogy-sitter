---
name: gps-redact
description: "Export living-redacted GEDCOM 5.5.1 files, validate GEDCOM syntax, and verify zero living-person PII, SSNs, or EXIF filenames in public trees."
---

# `/gps-redact` — Living-Person Privacy & GEDCOM 5.5.1

Use this skill before publishing any tree, dashboard, or GEDCOM export. Follow [gps-standard.md](../../../resources/standards/gps-standard.md).

## 1. Export a Living-Redacted GEDCOM 5.5.1

Always invoke scripts from `<plugin-root>/scripts/` (not under `skills/`). Scrub living individuals (`is_living=true`, `"Living ..."`, or missing death/burial date with birth year within `110` years) to `Living <Surname>` and strip their `BIRT`, `NOTE`, and living-partner `MARR` events:

```bash
python3 <plugin-root>/scripts/gps_gedcom.py --json-to-ged --input <tree.json> --output <public.ged> --redact-living
python3 <plugin-root>/scripts/gps_gedcom.py --validate --input <public.ged> --strict --json
```

`gps_gedcom.py` handles both relational `families[]` and `ParentChild`/`Couple` `edges[]` graphs, normalizes `Male`/`Female` sex labels, and flags disconnected trees (`> 10` individuals with `0` `FAM` records) under `--strict`.

## 2. Sweep Public JSON & GEDCOM Exports

Verify zero leaked living names, birth dates, SSNs, or camera EXIF filenames (`IMG_XXXX`, `DSC_XXXX`, `.HEIC`, `.AAE`) across primary and nested surfaces (including static site JSON bundles):

```bash
python3 <plugin-root>/scripts/gps_gate.py --input <public-tree.json-or-ged> --public-mode --strict --json
```

Every run is automatically recorded to `.genealogy-sitter/runs.jsonl`. For fast automated review, invoke `gps-privacy`.
