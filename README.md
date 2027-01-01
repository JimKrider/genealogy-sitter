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
| **Kinship & Ahnentafel** | Broken lineage math and roles | `K#None`, `father != 2 * K` (Ahnentafel numbering), `HUSB` / `WIFE` sex mismatch, ancestor cycles, `> 2` bio parents |
| **Biological Physics** | Impossible life timelines | Posthumous marriages, births `> 280` days after father's death, non-twin siblings `< 240` days apart, maternal age `< 14` or `> 50`, lifespan `> 110` |
| **Historical Geography** | Anachronistic place names | Citing `West Virginia` before `1863` (when it was `Virginia`) or `Bronx County, NY` before `1914` |
| **GPS Evidence** | Overstated confidence & over-linked sources | `High` confidence with zero sources or backed only by crowd trees, source-link timeline mismatches (`--sources-catalog`), or subject note-vs-field clashes |
| **Living Privacy (`--public-mode`)** | Public PII leaks & broken exports | Living birth dates leaked in `families[]` or `notes`, SSN patterns, raw `IMG_XXXX` / `.HEIC` / `.AAE` EXIF filenames, or disconnected `0 FAM` GEDCOM exports |
| **Run Telemetry** | Unlogged verification runs | Automatic offline-first JSONL ledger (`.genealogy-sitter/runs.jsonl`) with optional Google Sheet / webhook sync via `scripts/gps_telemetry.py` |

---

## Slash Commands

| Command | Script | Purpose |
| :--- | :--- | :--- |
| **`/gps-audit`** | `scripts/gps_gate.py` | Audit `.ged` or `.json` trees across all deterministic GPS suites |
| **`/gps-redact`** | `scripts/gps_gedcom.py` & `scripts/gps_gate.py` | Export living-redacted GEDCOM 5.5.1 and sweep public JSON with `--public-mode` |
| **`/gps-search`** | `scripts/gps_search.py` | Expand dialect surname spellings, check county/state formation dates, and score candidate pairs |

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
python3 scripts/gps_gedcom.py --json-to-ged --input examples/flawed_family_graph.json --output public_export.ged --redact-living
python3 scripts/gps_gedcom.py --validate --input public_export.ged --strict

# 4. Expand historical name variants or look up a jurisdiction formation year:
python3 scripts/gps_search.py --expand-name "Mueller" --given-name "Johann Friedrich" --dialect german_pa_dutch --json
python3 scripts/gps_search.py --jurisdiction-lookup "Charleston, West Virginia" --year 1840 --json

# 5. Inspect logged runs across audits, exports, and searches:
python3 scripts/gps_telemetry.py --summary
```

---

## Install

- **Antigravity IDE (Local)**: `git clone https://github.com/JimKrider/genealogy-sitter.git ~/.gemini/config/plugins/genealogy-sitter` (or `agy plugin install https://github.com/JimKrider/genealogy-sitter`).
- **Antigravity Cloud**: Attach **`JimKrider/genealogy-sitter`** under **Project Settings > Resources > Add Resource > GitHub**.
- **Gemini CLI**: `gemini extensions install https://github.com/JimKrider/genealogy-sitter`.
- **Gemini Web / Gems / NotebookLM**: Upload the flat `gemini-sync/` folder.
- **Claude Code / Cursor**: Clone the repo and point your agent at `skills/*/SKILL.md` and `agents/*.md`.

## Tests & Verification

```bash
python3 scripts/sync_gemini_bundle.py --verify
python3 -m unittest discover -s tests -v
```
