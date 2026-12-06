<!-- genealogy-sitter:gemini-sync -->
> **Canonical Source:** [resources/standards/gps-evidentiary-standard.md](https://github.com/JimKrider/genealogy-sitter/blob/main/resources/standards/gps-evidentiary-standard.md)  
> **Source SHA-256:** `5cec7dc82617ce92f118ebb2a336edbb4f43088afc49825dde327f974b41d391`

# Genealogical Proof Standard (GPS) Evidentiary Standard

Genealogy Sitter enforces the five core elements of the Genealogical Proof Standard across every person, relationship, and citation in a family tree.

## 1. Five Elements of Proof

1. **Reasonably Exhaustive Research**: Search across multiple independent record classes (vital, census, probate, land, church, military, newspaper) rather than stopping at a single index hit.
2. **Complete and Accurate Citations**: Record the repository, collection, volume/page or certificate number, and exact file reference so any reviewer can re-verify the document.
3. **Analysis and Correlation**: Compare structured fields against biographical prose (`notes`) and cross-check witnesses, neighbors, and associates (FAN club).
4. **Conflict Resolution**: Explicitly document why one source outweighs another when birth years, ages, or spellings disagree.
5. **Soundly Written Conclusion**: State whether a link is `Verified`, `Probable`, or `Speculative` without overstating confidence.

## 2. Confidence Ceiling Rules

| Source Class | Maximum Allowed Confidence | Required Corroboration |
| :--- | :--- | :--- |
| Primary vital, church, probate, or land record | `High` | Stored or indexed primary citation |
| Census household enumeration with ages | `High` | Corroborated by a second census or vital record |
| Newspaper obituary or death notice | `Medium` | Corroborated by vital or burial record for `High` |
| `Find a Grave` memorial without headstone photo | `Medium` | Headstone photograph or burial register |
| User-contributed online trees (`WikiTree`, `FamilySearch`, `Ancestry`) | `Medium` | Independent primary record required for `High` |

## 3. Biological & Historical Physics Limits

- Maternal age at birth outside `14` to `50` years triggers a `BLOCKER` (`< 14` or `> 50`) or `MAJOR` (`14-15` or `48-50`).
- Paternal age at birth outside `14` to `80` years triggers a `BLOCKER` (`< 14` or `> 80`) or `MAJOR` (`75-80`).
- Births occurring `> 280` days after a father's death or after a mother's death trigger a `BLOCKER`.
- Non-twin full-sibling births `1` to `240` days apart trigger a `BLOCKER`.
- Historical jurisdictions cited before their legal formation year trigger a `MAJOR` or `BLOCKER` anachronism alert.
