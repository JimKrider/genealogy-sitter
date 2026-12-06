<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-redact/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-redact/SKILL.md)  
> **Source SHA-256:** `6a4c87f43068b73bceaa2152175be473c3dbeb12588e843b40506f66eddbb50f`

---
name: gps-redact
description: "Export living-redacted GEDCOM 5.5.1 files, validate GEDCOM syntax, and verify zero living-person PII, SSNs, or EXIF filenames in public trees."
---

# `/gps-redact` — Living-Person Privacy & GEDCOM 5.5.1

Use this skill before publishing any tree, dashboard, or GEDCOM export. Follow [gps-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-standard.md).

## 1. Export a Living-Redacted GEDCOM 5.5.1

Scrub living individuals (`is_living=true`, `"Living ..."`, or missing death date within `110` years) to `Living <Surname>` and strip their `BIRT`, `NOTE`, `OBJE`, and living-partner `MARR` events:

```bash
python3 scripts/gps_gedcom.py --json-to-ged --input <canonical_graph.json> --output <public_tree.ged> --redact-living
python3 scripts/gps_gedcom.py --validate --input <public_tree.ged> --strict --json
```

## 2. Sweep Public JSON & GEDCOM Exports

Verify zero leaked living names, birth dates, SSNs, or camera EXIF filenames (`IMG_XXXX`, `.HEIC`, `.AAE`) across primary and nested surfaces:

```bash
python3 scripts/gps_gate.py --input <public_bundle_graph.json> --public-mode --strict --json
```

For fast automated review, invoke `gps-privacy`.
