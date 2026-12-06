<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-audit/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-audit/SKILL.md)  
> **Source SHA-256:** `8501bb50746f78175af2bbd0acb1d697eca4b11063dd2fc9f6393c4497965ca5`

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
- **B — Biological Physics**: Death before birth, maternal age `< 14` or `> 50`, paternal age `< 14` or `> 80`, posthumous births or marriages, non-twin siblings `< 240` days apart, lifespans `> 110` years, and copy-pasted lifespans.
- **C — Historical Jurisdictions**: Event places predating legal formation in [jurisdictions.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/jurisdictions.json).
- **D — Evidence & Prose**: `High` confidence on crowd-sourced trees (`WikiTree`, `FamilySearch`, `Ancestry`) and prose-vs-field year contradictions.
- **E — Living Privacy**: Add `--public-mode` when auditing public exports.

## 2. Optional Deep Review

For contested branches, invoke `gps-auditor` in read-only mode with the Key 1 JSON findings.
