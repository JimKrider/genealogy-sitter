<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [resources/standards/archival-publishing-and-cas.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/archival-publishing-and-cas.md)  
> **Source SHA-256:** `00b1dbf98b7a808ffc49537c4fb231508b56d5a7f4d2c5fa4567fea86e6efb3b`

# Archival Publishing, Codec Health, and CAS Sync Standard

Multi-surface genealogy projects drift when canonical graphs are updated without regenerating downstream GEDCOM exports, HTML visualizations, CSV/XLSX tables, and cloud folders.

## 1. Compare-and-Swap (CAS) Multi-Writer Locking

Before mutating a shared canonical lineage file across local workstations and cloud agents:

1. Pull the latest remote state and read `sync_lock.json`.
2. Acquire the lock via `scripts/gps_cas_sync.py --acquire` passing `--expected-sha256` and a bounded `--ttl-sec` lease.
3. Apply local edits and regenerate every derivative surface atomically.
4. Run `scripts/gps_gate.py` and `scripts/gps_cas_sync.py --verify-manifest` before pushing.
5. Release the lock via `scripts/gps_cas_sync.py --release`.

## 2. Archival PDF Codec Hygiene

PDF scans encoded with `JPXDecode` (JPEG2000) or `JBIG2Decode` frequently render as blank or solid black pages in browser and mobile viewers. Re-encode affected scans to `DCTDecode` (JPEG) or `FlateDecode` (PNG) and verify with `scripts/gps_gate.py --check-pdfs`.

## 3. Illustrated Monograph & Google Docs Limits

- Stage major document updates using Blue/Green tab replacement instead of destructive in-place overwrites.
- Chunk image uploads into batches of `<= 4` images per API call so ephemeral image URIs do not expire mid-batch.
- Keep formatted tables to `<= 5` columns and strip raw Markdown pipes, asterisks, and Unicode emojis before document insertion.
