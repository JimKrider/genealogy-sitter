<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-search/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-search/SKILL.md)  
> **Source SHA-256:** `efc8be3bbbb4eecd83d592f74339a851151aab3687d955bcad140ae85780f674`

---
name: gps-search
description: "Generate multi-dialect phonetic surname/given-name variants, resolve historical county jurisdictions, score candidate record matches via Fellegi-Sunter Bayesian linkage, scan ship manifests for FAN companions, and query open archival APIs."
---

# `/gps-search` — Phonetic Expansion, Linkage & Open-Archive Search

Use this skill when hunting brick-wall ancestors, resolving surname spelling drift, checking historical county boundaries, or scoring candidate records.

## 1. Multi-Dialect Phonetic & Orthography Expansion

Generate Russell Soundex, Cologne Phonetics, *Rufname* call-name variants, historical diminutives, and 19th-century cursive OCR confusions from [surname_orthography.json](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/surname_orthography.json):

```bash
python3 scripts/gps_search_and_link.py --expand-name "Krider" --given-name "Johann Georg" --dialect german_pa_dutch --json
```

## 2. Historical Jurisdiction Time-Machine

Resolve which parent county or historical state held records on a specific event year:

```bash
python3 scripts/gps_search_and_link.py --jurisdiction-lookup "Montgomery County, PA" --year 1765 --json
```

## 3. Fellegi-Sunter Bayesian Record Linkage

Score a candidate record pair (`person_a`, `person_b` in JSON) with hard sex and death-before-event veto gates:

```bash
python3 scripts/gps_search_and_link.py --score-pair <candidate_pair.json> --json
```

- `>= 0.90`: `AUTO_CANDIDATE` (ready for primary verification)
- `0.60 - 0.89`: `HUMAN_REVIEW`
- `< 0.60` or `VETO`: `REJECT`

## 4. Shipmate FAN-Club Scanner & Polite Open APIs

Scan passenger manifests or census sheets for traveling companions within `+/- 15` lines:

```bash
python3 scripts/gps_search_and_link.py --manifest-scan <manifest.csv> --target-surnames "Krider,Kreider,Weber" --window 15 --json
```

Query open public archives at `<= 1` request per second (`--nara-search` or `--loc-search`). Never attempt to bypass CAPTCHAs, login walls, or paywalls; route gated collections to a manual human download queue.
