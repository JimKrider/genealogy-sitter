<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-gedcom/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-gedcom/SKILL.md)  
> **Source SHA-256:** `1ea37332bc9b8033ef761834f9f72e5d1e678dcd8a6857edd6a4cb983d35cb06`

---
name: gps-gedcom
description: "Convert between JSON lineage graphs and strict UTF-8 GEDCOM 5.5.1 with <=255-byte CONC/CONT wrapping, date normalization, XREF integrity validation, and optional living-person redaction."
---

# `/gps-gedcom` — GEDCOM 5.5.1 Converter & Structural Linter

Use this skill whenever importing, exporting, or validating `.ged` files for Ancestry, FamilySearch, Gramps, or RootsMagic interoperability.

## 1. Validate an Existing GEDCOM File

Check `0 HEAD`, `0 TRLR`, `1 CHAR UTF-8`, cross-reference (`@I...@`, `@F...@`) integrity, syntax, and strict `<= 255`-byte UTF-8 line limits:

```bash
python3 scripts/gps_gedcom.py --validate --input <tree.ged> --strict --json
```

## 2. Export JSON Graph to GEDCOM 5.5.1

Generate a full or direct-ancestors-only GEDCOM 5.5.1 export with automatic multi-byte-safe `CONC`/`CONT` wrapping and normalized GEDCOM dates:

```bash
python3 scripts/gps_gedcom.py --json-to-ged --input <graph.json> --output <export.ged> --tree-name "Family Tree"
```

Add `--direct-only` for a direct-ancestor pedigree export, and `--redact-living` for public sharing.

## 3. Import GEDCOM to Normalized JSON

Parse any GEDCOM 5.5.1 file into structured `individuals`, `families`, and `sources` JSON for downstream analysis:

```bash
python3 scripts/gps_gedcom.py --ged-to-json --input <tree.ged> --output <parsed_graph.json>
```
