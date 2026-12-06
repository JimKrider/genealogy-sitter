<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-redact/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-redact/SKILL.md)  
> **Source SHA-256:** `18fdee311b5402383938469e46d2d10d0833824670b97f23dd5a7601eb8d9df1`

---
name: gps-redact
description: "Enforce deep living-person privacy redaction across JSON lineage graphs, secondary family/couple containers, notes, GEDCOM exports, SSNs, and camera EXIF filenames before public publishing."
---

# `/gps-redact` — Deep Living-Person Privacy & EXIF Quarantine

Use this skill before publishing any tree, dashboard, GEDCOM, or monograph to GitHub Pages, Google Drive public folders, or external collaborators. Follow [living-privacy-and-redaction.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/living-privacy-and-redaction.md).

## 1. Generate a Living-Redacted GEDCOM 5.5.1 Export

Scrub all living individuals (`is_living=true`, `"Living ..."`, or missing death date with birth year within `110` years) to `Living <Surname>` and strip their `BIRT`, `NOTE`, `OBJE`, and living-partner `MARR` events:

```bash
python3 scripts/gps_gedcom.py --json-to-ged --input <canonical_graph.json> --output <public_tree.ged> --redact-living
```

## 2. Verify Zero Secondary-Surface PII Leaks

Run `scripts/gps_gate.py` in `--public-mode` to sweep every nested JSON key (`nodes`, `families`, `couple_containers`, `notes`, `transcriptions`, `sources`, `gedcomx`) for leaked living birth dates, unmasked living names, SSN patterns, and raw smartphone/camera EXIF filenames (`IMG_XXXX`, `.HEIC`, `.AAE`):

```bash
python3 scripts/gps_gate.py --input <public_bundle_graph.json> --public-mode --check-living-pii --strict --json
```

## 3. Dual-Denominator Check

Confirm that public dashboards and monographs state the redacted public denominator separately from internal unredacted counts. For fast automated review, invoke `gps-privacy-sync`.
