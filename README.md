# MPCheckUK — MP Spending in Context

A neutral, reproducible, WCAG AA accessible civic reference tool for UK House of Commons MP expenses, parliamentary remuneration, registered financial interests, and division votes. Built with Python 3.12 standard library only (zero external `pip` dependencies) and a zero-build static frontend ready for Cloudflare Pages.

## Key Principles

- **Neutrality & Reproducibility:** All thresholds, Westminster distance bands, minimum peer-group sizes (`n >= 15`), and edge-case rules are committed in `config.json` before running the pipeline and applied identically to all ~650 MPs. No traffic lights, verdict labels, or hand-picked exceptions.
- **Strict Member ID Joins:** All official datasets (UK Parliament Members & Biography APIs, Register of Members' Financial Interests, multi-year IPSA releases, and Commons Votes API) are joined strictly on official Parliament Member ID.
- **Fair Peer Comparisons:** Discretionary expenses (`Office Costs`, `Accommodation`, `MP Travel`) are compared within Westminster distance bands (`London`, `Under 100 Miles`, `100–250 Miles`, `250+ Miles`) using robust statistics (percentile rank, IQR, median, min/max) mapped to a neutral 4-state scale (`Within peer range`, `Above peer range`, `Well above peer range`, `Not enough data to compare`) plus sensitivity testing across alternative band definitions (`Unstable` when category changes).
- **Separated Context:** Staffing payroll, demand-led costs (security, disability assistance, dependant travel, winding-up), and Registered Financial Interests are displayed separately and never merged into discretionary peer comparisons.
- **Cloudflare Pages Ready:** `public/data/mps.json` stores a lightweight index (~2–3 MiB) while individual line-by-line IPSA claims are split into lazy-loaded `public/data/claims/{member_id}.json` files so every static asset stays well under Cloudflare Pages' 25 MiB per-file limit.

## Project Structure

```text
mp-transparency-tracker/
├── config.json                    # Committed thresholds, peer bands, licences & leader roster
├── fetch_data.py                  # Main CLI pipeline orchestrator
├── serve.py                       # Multi-threaded local static server for public/
├── pipeline/
│   ├── config.py                  # config.json loader
│   ├── sources.py                 # Parliament, Interests, IPSA, Votes & Postcodes.io fetchers
│   ├── expenses.py                # IPSA budget-line splitting, multi-year & totalSpend reconciliation
│   ├── peer_analysis.py           # Distance bands, robust stats, sensitivity test & edge cases
│   ├── interests_analysis.py      # Separate interests, deduplication, late flags & committee overlaps
│   ├── emissions.py               # Estimated flight CO2e (UK Gov DESNZ factors)
│   ├── validation.py              # Confounder checks & 50-MP pilot validation
│   └── storage.py                 # SQLite, lightweight mps.json, claims/*.json & methodology.json
├── public/                        # Static site deployable directly to Cloudflare Pages
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── data/
│       ├── mps.json               # Lightweight 650-MP index
│       ├── methodology.json       # Rules, reconciliation, confounders & limitations
│       └── claims/{member_id}.json# Lazy-loaded per-MP IPSA claims
└── tests/
    └── test_pipeline.py           # Unit & integration test suite
```

## Running Locally & Testing

```bash
# Run unit & integration tests
python -m unittest discover -s tests -v

# Rebuild live 650-MP dataset, reconciliation, and split JSON files
python fetch_data.py

# Run offline using fallback sample data
python fetch_data.py --offline

# Start local web server and open http://127.0.0.1:8000
python serve.py
```

## Licences & Attribution

- Contains Parliamentary information licensed under the [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).
- Expense and remuneration data published by the Independent Parliamentary Standards Authority ([IPSA](https://www.theipsa.org.uk/mp-staffing-business-costs/annual-publications)).
- Postcode lookups powered by [Postcodes.io](https://postcodes.io/).
