# MPCheckUK — v1.0 Release Audit

Audit date: 2026-12-08 (read-only; no application code modified)

## Verdict: GO

## 1. Syntax & Unit Tests
| Check | Result |
|---|---|
| `node --check public/app.js` | Pass (exit 0) |
| `python -m unittest discover -s tests` (`tests/test_pipeline.py`) | 9 / 9 passed |

Note: the test file lives at `tests/test_pipeline.py` (not repo root); run via `unittest discover -s tests`.

## 2. Cloudflare Pages File Sizes (`public/`)
- Total files: **655** (3 top-level: `index.html`, `app.js`, `styles.css`; `data/mps.json`, `data/methodology.json`, 650 × `data/claims/{id}.json`, plus manifest files)
- Total size: 157,136,726 bytes (~149.9 MiB)
- Largest file: `data/mps.json` — 10,273,900 bytes (**9.80 MiB**)
- Files over 25 MiB (26,214,400 bytes): **0**

## 3. Data & Edge-Case Verification
- MPs: **650** (650 unique Member IDs); 650/650 lazy-loaded claims files present
- Financial years: 2023-24, 2024-25, 2025-26, 2026-27 (primary comparison year 2025-26)
- IPSA claims: 195,306; registered interests counted: 3,949
- Peer comparison states: Within peer range 474 · Above 96 · Well above 63 · Not enough data to compare 17 (633 eligible)
- Sensitivity-unstable (band label withheld): 49
- Assigned bands: 100–250 Miles 272 · Under 100 Miles 168 · London 75 · 250+ Miles 69 · none 66 (excluded/unstable)
- Integrity checks: no not-in-office year carries spend or claims; percentile present only where a comparison exists (0 mismatches)

| Archetype | Member | Result |
|---|---|---|
| Recent by-election | #1427 Andy Burnham | Not enough data to compare; 2023-24 to 2025-26 not in office; 2026-27 in office, 0 claims; tenure note present |
| Full-year London | #4518 Tulip Siddiq | Within peer range, 74.1st percentile, London band; 4 years of claims |
| Full-year, joined 2024 | #5091 Nigel Farage | Within peer range, 3.3rd percentile, Under 100 Miles; 2023-24 not in office |
| Cabinet Minister | #4031 Rachel Reeves | Minister flag true; Within peer range, 4.4th percentile, 100–250 Miles |
| Speaker | #467 Sir Lindsay Hoyle | Role-excluded (no percentile); claims published for all years |
| Deputy Speaker | #4048 Caroline Nokes | Same exclusion branch as Speaker (also #4391, #4460, #87) |
| Sinn Féin | #4245 Paul Maskey | Non-sitting; base salary £0.00 shown as "Not drawn"; actual IPSA claims shown; excluded from peers |

Branding / wording:
- `https://buymeacoffee.com/mpcheckuk` linked in `public/index.html`
- Forbidden terms (`red flag`, `dossier`, `freebies`, traffic-light framing) are absent as framing. Matches found are benign:
  - `traffic-light` / `traffic lights` appear only in negations ("Replaced traffic-light framing…", "No traffic lights … are used").
  - `scrutiny` appears 31× in `mps.json` solely inside official committee names (e.g. "European Scrutiny Committee").
  - 0 hits in the 650 claims files, `styles.css`, and `methodology.json`.

## 4. Known Limitations / Follow-ups
- Browser-level verification of the latest UI refinements (role-exclusion copy, Sinn Féin cards, sticky jump bar) was not run in this audit; browser automation was unavailable (quota). Manual spot-check recommended: `#mp-1427`, `#mp-4518`, `#mp-5091`, `#mp-4031`, `#mp-467`, `#mp-4048`, `#mp-4245`.
- Sinn Féin MPs have published IPSA claims; totals are shown while salary is shown as "Not drawn".
- IPSA publishes with a lag; 2026-27 is year-to-date.
- Most MPs show "No vote recorded" on the sample divisions; this may reflect abstention, pairing, or absence and is footnoted in the UI.
