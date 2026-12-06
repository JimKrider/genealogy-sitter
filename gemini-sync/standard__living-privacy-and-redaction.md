<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [resources/standards/living-privacy-and-redaction.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/living-privacy-and-redaction.md)  
> **Source SHA-256:** `58f96a152fa6b3be4745a84bf66738fe094885a5ff177624beb45568a5d30e20`

# Living-Person Privacy and Redaction Standard

Any genealogy dataset shared on GitHub Pages, public web viewers, Google Docs, or public GEDCOM exports must mask living individuals and scrub sensitive metadata across every nested surface.

## 1. Living-Status Classification

Treat an individual as **living** when any of the following holds:

1. Explicit boolean or tag (`is_living: true`, `living: true`, `status: "Living"`).
2. Given or full name starts with `"Living"`.
3. Missing death date and burial date with a birth year within `110` years of the current calendar year.

## 2. Deep Surface Redaction Checklist

Redacting only primary `nodes[]` or `INDI` records is insufficient. Public exports must sweep and scrub all secondary surfaces:

- **Primary Nodes / `INDI` Records**: Replace given name with `"Living"`, preserve surname only when appropriate, and remove exact birth dates, birth places, residences, and biographical notes.
- **Family & Couple Containers**: Scrub living spouses' birth dates, marriage dates involving living partners, and shared couple narratives (`families[]`, `couple_containers[]`).
- **Transcriptions & Sources**: Mask living informants, living photographers, and unredacted household census rows from recent decades.
- **Sensitive Identifiers**: Block US Social Security Numbers (`XXX-XX-XXXX`) outside internal ID namespaces, phone numbers, email addresses, and street addresses.
- **Camera Roll EXIF Filenames**: Strip raw smartphone/camera filenames (`IMG_XXXX`, `DSC_XXXX`, `.HEIC`, `.AAE`) that leak capture timestamps or GPS coordinates.

## 3. Dual-Denominator Reporting

Never mix private unredacted totals with public redacted totals in the same dashboard or monograph without labeling both denominators explicitly.
