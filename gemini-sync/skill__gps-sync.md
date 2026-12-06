<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-sync/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-sync/SKILL.md)  
> **Source SHA-256:** `a04de702c5fe5e2b04061b8bd4b8bfebed4801fe15ae505bb9da839e3c4b8944`

---
name: gps-sync
description: "Prevent multi-writer split-brain and derivative surface drift using atomic compare-and-swap (CAS) SHA-256 locks and cross-surface parity verification across JSON, GEDCOM, and HTML dashboards."
---

# `/gps-sync` — Atomic CAS Locking & Multi-Surface Parity

Use this skill whenever multiple agents or workstations update a shared genealogy archive, or after modifying canonical lineage data. Follow [archival-publishing-and-cas.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/archival-publishing-and-cas.md).

## 1. Acquire & Release a Compare-and-Swap (CAS) Lock

Initialize `sync_lock.json` once, then acquire an exclusive TTL lease verified against `--expected-sha256` before editing:

```bash
python3 scripts/gps_cas_sync.py --init-lock --canonical <graph.json> --lock-file <sync_lock.json>
python3 scripts/gps_cas_sync.py --acquire --lock-file <sync_lock.json> --canonical <graph.json> --expected-sha256 <sha256> --owner <agent-id> --ttl-sec 900
```

After completing edits and regenerating derivatives, release the lock:

```bash
python3 scripts/gps_cas_sync.py --release --lock-file <sync_lock.json> --canonical <graph.json> --owner <agent-id>
```

## 2. Verify Cross-Surface Parity & Derivative Manifest

Check that GEDCOM exports and HTML dashboard KPIs match the canonical graph, then build and verify `surface_manifest.json`:

```bash
python3 scripts/gps_gate.py --graph <graph.json> --gedcom-compare <export.ged> --html-dashboard <dashboard.html> --strict --json
python3 scripts/gps_cas_sync.py --build-manifest --canonical <graph.json> --derivatives <export.ged> <dashboard.html> --manifest-file <surface_manifest.json>
python3 scripts/gps_cas_sync.py --verify-manifest --manifest-file <surface_manifest.json>
```
