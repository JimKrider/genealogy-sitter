<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-search/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-search/SKILL.md)  
> **Source SHA-256:** `41f522f7d833af1f7eabf94142b8829a35125791b8db4f2e5158fa7679ffba94`

---
name: gps-search
description: "Expand historical surname/given-name variants, resolve historical county formation dates, and score candidate record pairs via Fellegi-Sunter linkage."
---

# `/gps-search` — Historical Name, County & Match Helper

Use this skill when hunting brick-wall ancestors, resolving spelling drift, or scoring candidate records offline.

## 1. Phonetic & Dialect Name Expansion

Generate Russell Soundex, Cologne Phonetics, *Rufname* call-name variants, historical diminutives, and 19th-century cursive OCR confusions from [surname_orthography.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/surname_orthography.json):

```bash
python3 scripts/gps_search.py --expand-name "Krider" --given-name "Johann Georg" --dialect german_pa_dutch --json
```

## 2. Historical Jurisdiction Time-Machine

Resolve which parent county or state held records on a specific event year:

```bash
python3 scripts/gps_search.py --jurisdiction-lookup "Montgomery County, PA" --year 1765 --json
```

## 3. Fellegi-Sunter Bayesian Record Scoring

Score a candidate pair (`person_a`, `person_b` in JSON) with hard sex and post-mortem `VETO` gates:

```bash
python3 scripts/gps_search.py --score-pair <candidate_pair.json> --json
```
