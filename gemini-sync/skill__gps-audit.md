<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-audit/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-audit/SKILL.md)  
> **Source SHA-256:** `1e01fc4ced3ca6793a2bcb47d59a5e698a05f73de3fdde8ee8ceb32843325a4d`

---
name: gps-audit
description: "Run deterministic and read-only Genealogical Proof Standard (GPS) audits on GEDCOM (.ged) or JSON lineage graphs."
---

# `/gps-audit` — Genealogical Proof Standard Audit

Use this skill to audit a GEDCOM 5.5.1 or JSON family tree before merging research or sharing results.

## 1. Run the Deterministic Gate

Always run from the plugin root (`<plugin-root>/scripts/gps_gate.py`, not under `skills/`):

```bash
python3 <plugin-root>/scripts/gps_gate.py --input <workspace-tree.ged-or-json> --strict --json
```

When citations live in an external source catalog (such as `sources_and_matches.json`), pass `--sources-catalog <catalog.json>` to evaluate `High`-confidence citations and catch `SOURCE_TIMELINE_MISMATCH` over-links (sources predating birth or `> 5` years after death).

Every CLI run is automatically logged to `.genealogy-sitter/runs.jsonl` (inspect via `python3 <plugin-root>/scripts/gps_telemetry.py --summary`, or pass `--no-log` to opt out).

This checks five suites defined in [gps-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-standard.md):

- **A — Kinship & Ahnentafel**: `K#None` literals, `father = 2 * K`, `mother = 2 * K + 1`, `ahnentafel` / `kekule_num` sex parity, `HUSB`/`WIFE` role inversions, `> 2` biological parents, ancestor cycles, and collateral `is_direct_ancestor` leaks.
- **B — Biological Physics**: Death before birth, maternal age `< 14` or `> 50`, paternal age `< 14` or `> 80`, marriage `< 13`, posthumous births or marriages, non-twin siblings `< 240` days apart, lifespans `> 110` years, and copy-pasted lifespans.
- **C — Historical Jurisdictions**: Event places predating legal formation in [jurisdictions.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/jurisdictions.json).
- **D — Evidence, Source Timelines & Prose**: `High` confidence with zero sources or backed only by crowd-sourced trees (`WikiTree`, `FamilySearch Family Tree`, `Ancestry Member Trees`, `Geni`), external source-link timeline mismatches, and subject prose-vs-field year contradictions (`> 2` years).
- **E — Living Privacy**: Add `--public-mode` when auditing public exports.

## 2. Optional Deep Review

For contested branches, invoke `gps-auditor` in read-only mode with the JSON findings from `scripts/gps_gate.py`.
