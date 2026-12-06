<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-audit/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-audit/SKILL.md)  
> **Source SHA-256:** `21b11e9f30ffd34093e03b6c0c8f027dd938f2d6b021ea63bca5542ea9bbb90a`

---
name: gps-audit
description: "Run deterministic and blind-agent Genealogical Proof Standard (GPS) audits on GEDCOM (.ged) or JSON lineage graphs to catch biological impossibilities, Ahnentafel breaks, historical anachronisms, and unsupported claims."
---

# `/gps-audit` — Genealogical Proof Standard Audit

Use this skill whenever auditing a family tree, verifying new research before merging, or reconciling archival sources.

## Step 1: Run the Deterministic Key 1 Gate

Run `scripts/gps_gate.py` against the target GEDCOM or JSON lineage graph:

```bash
python3 scripts/gps_gate.py --input <workspace-tree.ged-or-json> --strict --json
```

When auditing an archival document vault as well, add `--sources-dir` and `--check-pdfs`:

```bash
python3 scripts/gps_gate.py --input <workspace-tree.json> --sources-dir <vault-dir> --check-pdfs --strict --json
```

## Step 2: Review Six Deterministic Suites

- **Suite A (Kinship & Ahnentafel)**: `K#None` literals, `father = 2 * K`, `mother = 2 * K + 1`, sex parity, `HUSB`/`WIFE` role inversions, `> 2` biological parents, ancestor cycles, and collateral `is_direct_ancestor` leaks.
- **Suite B (Biological Physics)**: Death before birth, maternal age `< 14` or `> 50`, paternal age `< 14` or `> 80`, posthumous births (`> 280` days after father's death or after mother's death), posthumous marriages, non-twin siblings `< 240` days apart, lifespans `> 110` years, and copy-pasted lifespans.
- **Suite C (Historical Jurisdictions)**: Places or civil vital claims predating legal county, state, or national formation in [jurisdictions.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/jurisdictions.json).
- **Suite D (Evidence & Codecs)**: `High` confidence on crowd-sourced trees (`WikiTree`, `FamilySearch`, `Ancestry`), prose-vs-field year contradictions, missing cited files, and black-page `JPXDecode`/`JBIG2Decode` PDFs.
- **Suite E (Living Privacy)**: Optional `--check-living-pii` and `--public-mode` sweep.
- **Suite F (Surface Parity)**: Optional `--gedcom-compare` and `--html-dashboard` count parity.

## Step 3: Dispatch Blind Specialist Subagents (Optional Deep Audit)

For contested branches or full-tree campaigns, invoke `gps-inquisitor` and `gps-reconciler` in parallel, citing only [gps-evidentiary-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-evidentiary-standard.md) and the Key 1 JSON findings.
