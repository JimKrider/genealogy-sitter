# Genealogy Sitter

![Genealogy Sitter Banner](assets/banner.svg)

**Genealogy Sitter** is an open-source, zero-dependency Python 3.9+ plugin and CLI toolkit for **Genealogical Proof Standard (GPS) verification, living-person privacy redaction, phonetic/Bayesian record linkage, GEDCOM 5.5.1 conversion, and multi-surface archive sync**.

## Why Genealogy Sitter?

Family tree projects routinely fail in six predictable ways: broken Ahnentafel (`2K` / `2K+1`) math, biological impossibilities (posthumous marriages, impossible sibling spacing, copy-pasted lifespans), historical county/country anachronisms, overstated `High` confidence on crowd-sourced online trees, living-person PII leaked through secondary `families[]` or `notes[]` fields, and count drift across GEDCOM, HTML, and spreadsheet exports. Genealogy Sitter catches all six deterministically with zero external packages.

## Supported Platforms

- **Antigravity IDE & Cloud**: Install via `plugin.json` and `.agents/skills.json` / `.agents/agents.json`.
- **Gemini CLI**: Install via `gemini-extension.json`, `GEMINI.md`, and `commands/*.toml`.
- **Gemini Web, Gems & NotebookLM**: Upload the flat `gemini-sync/` bundle.
- **Claude Code, Cursor & Standalone CLI**: Run `scripts/*.py` directly with Python 3.9+ (stdlib only).

## Quickstart

Audit any GEDCOM 5.5.1 or JSON lineage graph against all deterministic GPS suites:

```bash
python3 scripts/gps_gate.py --input examples/clean_family_tree.ged --strict
python3 scripts/gps_gate.py --input examples/flawed_family_graph.json --public-mode --check-living-pii --strict
```

Expand surname variants across historical dialects, check historical county formation dates, or score a candidate record pair:

```bash
python3 scripts/gps_search_and_link.py --expand-name "Krider" --given-name "Johann Georg" --dialect german_pa_dutch --json
python3 scripts/gps_search_and_link.py --jurisdiction-lookup "Montgomery County, PA" --year 1765 --json
```

Convert a JSON graph to strict UTF-8 GEDCOM 5.5.1 with living-person redaction:

```bash
python3 scripts/gps_gedcom.py --json-to-ged --input examples/clean_family_graph.json --output /tmp/public_tree.ged --redact-living
python3 scripts/gps_gedcom.py --validate --input examples/clean_family_tree.ged --strict
```

## Skills & Slash Commands

| Command | Script | Purpose |
| :--- | :--- | :--- |
| `/gps-audit` | `scripts/gps_gate.py` | Kinship, `2K` / `2K+1`, biology, jurisdiction, and evidence audit |
| `/gps-search` | `scripts/gps_search_and_link.py` | Multi-dialect phonetics, Fellegi-Sunter linkage, manifest FAN scan, NARA/LoC search |
| `/gps-redact` | `scripts/gps_gate.py` | Deep living-person PII, SSN, and camera EXIF quarantine |
| `/gps-gedcom` | `scripts/gps_gedcom.py` | Bi-directional GEDCOM 5.5.1 converter and `<= 255`-byte `CONC` linter |
| `/gps-sync` | `scripts/gps_cas_sync.py` | Atomic compare-and-swap (`sync_lock.json`) lock and surface manifest guard |
| `/gps-publish` | `scripts/gps_cas_sync.py` | `<= 4`-image batch planner, PDF codec check, and monograph guard |

## Documentation & Standards

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Core Rules](rules/AGENTS.md)
- [GPS Evidentiary Standard](resources/standards/gps-evidentiary-standard.md)
- [Living-Person Privacy Standard](resources/standards/living-privacy-and-redaction.md)
- [Archival Publishing & CAS Standard](resources/standards/archival-publishing-and-cas.md)
- [Contributing Guide](CONTRIBUTING.md)

## Running Tests & Bundle Verification

```bash
python3 scripts/sync_gemini_bundle.py --verify
python3 -m unittest discover -s tests -v
```
