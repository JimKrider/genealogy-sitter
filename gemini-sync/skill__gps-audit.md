<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-audit/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-audit/SKILL.md)  
> **Source SHA-256:** `41a3e865f5ad287f4709083994e663f5f9773925b2859338808435fa1acba1aa`

---
name: gps-audit
description: "Run deterministic and read-only Genealogical Proof Standard (GPS) audits on GEDCOM (.ged) or JSON lineage graphs."
---

# `/gps-audit` — Genealogical Proof Standard Audit

Use this skill to audit a GEDCOM 5.5.1 or JSON family tree before merging research or sharing results.

## 1. Run the Deterministic Gate

```bash
python3 scripts/gps_gate.py --input <workspace-tree.ged-or-json> --strict --json
```

This checks five suites defined in [gps-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-standard.md):

- **A — Kinship & Ahnentafel**: `K#None` literals, `father = 2 * K`, `mother = 2 * K + 1`, sex parity, `HUSB`/`WIFE` role inversions, `> 2` biological parents, ancestor cycles, and collateral `is_direct_ancestor` leaks.
- **B — Biological Physics**: Death before birth, maternal age `< 14` or `> 50`, paternal age `< 14` or `> 80`, marriage `< 13`, posthumous births or marriages, non-twin siblings `< 240` days apart, lifespans `> 110` years, and copy-pasted lifespans.
- **C — Historical Jurisdictions**: Event places predating legal formation in [jurisdictions.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/jurisdictions.json).
- **D — Evidence & Prose**: `High` confidence with zero sources or backed only by crowd-sourced trees (`WikiTree`, `FamilySearch Family Tree`, `Ancestry Member Trees`, `Geni`) and prose-vs-field year contradictions (`> 2` years).
- **E — Living Privacy**: Add `--public-mode` when auditing public exports.

## 2. Optional Deep Review

For contested branches, invoke `gps-auditor` in read-only mode with the JSON findings from `scripts/gps_gate.py`.
