<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [skills/gps-publish/SKILL.md](https://github.com/JimKrider/genealogy-sitter/blob/main/skills/gps-publish/SKILL.md)  
> **Source SHA-256:** `aba955ffd8c803ed79dc586ef09c9fa0b153389a4c6cc87cf7c6e9f70f959d4c`

---
name: gps-publish
description: "Pre-flight archival monograph, Google Docs, and PDF bundle guard enforcing <=4-image upload batching, Blue/Green tab staging, <=5-column tables, clean ASCII/plain-text formatting, and PDF codec checks."
---

# `/gps-publish` — Archival Monograph & Google Docs Guard

Use this skill before publishing illustrated family histories, Google Docs research reports, or PDF source packets. Follow [archival-publishing-and-cas.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/archival-publishing-and-cas.md).

## 1. Plan Image Upload Batches (`<= 4` per Batch)

Ephemeral document image URIs expire if too many images are staged in a single API transaction. Split image lists into `<= 4`-image chunks:

```bash
python3 scripts/gps_cas_sync.py --batch-plan <img1.png> <img2.png> <img3.png> <img4.png> <img5.png>
```

## 2. Check Archival PDF Codecs Before Embedding

Detect `JPXDecode` or `JBIG2Decode` PDFs that render blank or solid black in browser and mobile viewers:

```bash
python3 scripts/gps_gate.py --input <graph.json> --sources-dir <vault-dir> --check-pdfs --json
```

## 3. Monograph Formatting & Staging Invariants

- Stage long Google Docs updates via Blue/Green tab replacement rather than destructive in-place overwrites.
- Keep formatted tables to `<= 5` columns and strip raw Markdown pipes, asterisks, and Unicode emojis before document insertion.
- Verify public-mode PII redaction via `/gps-redact` before sharing any generated monograph.
