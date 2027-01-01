<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-search/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-search/SKILL.md)  
> **Source SHA-256:** `5a18657f621e6b2a7f13bd6d90e6811d2a570b08936fdcae83c1764c0fd765f9`

---
name: gps-search
description: "Expand historical surname/given-name variants, resolve historical county formation dates, and score candidate record pairs via Fellegi-Sunter linkage."
---

# `/gps-search` — Historical Name, County & Match Helper

Use this skill when hunting brick-wall ancestors, resolving spelling drift, or scoring candidate records offline.

## 1. Phonetic & Dialect Name Expansion

Always invoke scripts from `<plugin-root>/scripts/` (not under `skills/`). Generate NARA Soundex, Cologne Phonetics, *Rufname* (traditional German call-name) variants, historical diminutives, and cursive/Kurrent OCR confusions from [surname_orthography.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/surname_orthography.json):

```bash
python3 <plugin-root>/scripts/gps_search.py --expand-name "Mueller" --given-name "Johann Friedrich" --dialect german_pa_dutch --json
```

## 2. Historical Jurisdiction Time-Machine

Resolve which parent county, state, province, or historical realm held records on a specific event year:

```bash
python3 <plugin-root>/scripts/gps_search.py --jurisdiction-lookup "Charleston, West Virginia" --year 1840 --json
```

## 3. Fellegi-Sunter Bayesian Record Scoring

Score a candidate JSON pair (`person_a`, `person_b` with keys `surname`, `given_name`, `sex`, `birth_year`, `death_year`, `event_year`, `place`, `fan_anchors`) with symmetric sex and post-mortem `VETO` gates:

```bash
python3 <plugin-root>/scripts/gps_search.py --score-pair <candidate_pair.json> --json
```

Every run is automatically logged to `.genealogy-sitter/runs.jsonl` (inspect via `python3 <plugin-root>/scripts/gps_telemetry.py --summary`).
