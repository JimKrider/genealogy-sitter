<p align="center">
  <img src="assets/banner.svg" width="440" height="84" alt="Genealogy Sitter — Proof-First Lineage Verification">
</p>

<p align="center">
  <strong>Proof-first family tree verification, living-person privacy redaction, and GEDCOM 5.5.1 validation.</strong><br>
  Zero-dependency Python 3.9+ CLI and agent plugin built for the Genealogical Proof Standard (GPS).
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> &ensp;·&ensp;
  <a href="#install">Install</a> &ensp;·&ensp;
  <a href="#slash-commands">Commands</a> &ensp;·&ensp;
  <a href="#what-it-catches">What It Catches</a> &ensp;·&ensp;
  <a href="docs/ARCHITECTURE.md">Architecture</a> &ensp;·&ensp;
  <a href="LICENSE">Apache 2.0</a>
</p>

---

## What It Catches

| Suite | Defect Class | Examples |
| :--- | :--- | :--- |
| **Kinship & Ahnentafel** | Broken lineage math and roles | `K#None`, `father != 2 * K`, `WIFE` marked male, ancestor cycles, `> 2` bio parents |
| **Biological Physics** | Impossible life timelines | Posthumous marriages, births `> 280` days after father's death, siblings `< 240` days apart, maternal age `> 50` |
| **Historical Geography** | Anachronistic place names | Citing `Montgomery County, PA` before `1784` or `Italy` before `1861` |
| **GPS Evidence** | Overstated confidence | `High` confidence backed only by `WikiTree` / `FamilySearch` / `Ancestry` trees, or note-vs-field year clashes |
| **Living Privacy** | Public PII leaks | Living birth dates leaked in `families[]` or `notes`, SSN patterns, raw `IMG_XXXX.HEIC` EXIF filenames |

---

## Slash Commands

| Command | Script | Purpose |
| :--- | :--- | :--- |
| **`/gps-audit`** | `scripts/gps_gate.py` | Audit `.ged` or `.json` trees across all 5 deterministic GPS suites |
| **`/gps-redact`** | `scripts/gps_gedcom.py` | Export living-redacted GEDCOM 5.5.1 and sweep public JSON with `--public-mode` |
| **`/gps-search`** | `scripts/gps_search.py` | Expand dialect surname spellings, check county formation dates, and score candidate pairs |

---

## Quickstart

**Prerequisites**: `Python 3.9+` (zero external packages required).

```bash
git clone https://github.com/JimKrider/genealogy-sitter.git
cd genealogy-sitter

# 1. Audit a clean GEDCOM 5.5.1 tree (exits 0):
python3 scripts/gps_gate.py --input examples/clean_family_tree.ged --strict

# 2. Catch planted biological, Ahnentafel, jurisdiction, and living-PII defects (exits 1):
python3 scripts/gps_gate.py --input examples/flawed_family_graph.json --public-mode --strict

# 3. Export a living-redacted GEDCOM 5.5.1 and validate it:
python3 scripts/gps_gedcom.py --json-to-ged --input examples/flawed_family_graph.json --output /tmp/public.ged --redact-living
python3 scripts/gps_gedcom.py --validate --input /tmp/public.ged --strict

# 4. Expand historical name variants or look up a county formation year:
python3 scripts/gps_search.py --expand-name "Krider" --given-name "Johann Georg" --dialect german_pa_dutch --json
python3 scripts/gps_search.py --jurisdiction-lookup "Montgomery County, PA" --year 1765 --json
```

---

## Install

- **Antigravity IDE / Cloud**: `agy plugin install https://github.com/JimKrider/genealogy-sitter` (or attach `JimKrider/genealogy-sitter` in Cloud Resources).
- **Gemini CLI**: `gemini extensions install https://github.com/JimKrider/genealogy-sitter`.
- **Gemini Web / Gems / NotebookLM**: Upload the flat `gemini-sync/` folder.
- **Claude Code / Cursor**: Clone the repo and point your agent at `skills/*/SKILL.md` and `agents/*.md`.

## Tests & Verification

```bash
python3 scripts/sync_gemini_bundle.py --verify
python3 -m unittest discover -s tests -v
```
