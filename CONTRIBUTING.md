# Contributing to Genealogy Sitter

Thank you for helping improve open-source genealogical verification tooling.

## Development Invariants

1. **Zero External Dependencies**: Core scripts in `scripts/` and tests in `tests/` must use Python 3.9+ standard library modules only.
2. **Project-Agnostic Rules**: Never commit personal family data, living-person PII, workstation home paths, or private cloud folder IDs.
3. **Skill Size Budget**: Keep every `skills/*/SKILL.md` file at or below `8,192` bytes and maintain 1:1 matching stems in `commands/*.toml`.
4. **Bundle Sync & Tests**: Before opening a pull request, run:

```bash
python3 scripts/sync_gemini_bundle.py --build
python3 scripts/sync_gemini_bundle.py --verify
python3 -m unittest discover -s tests -v
```
