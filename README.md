# Bluestock Fintech — Mutual Fund Analytics Platform

End-to-end data engineering, ETL pipeline, analytics, and dashboard repository for the **Bluestock Fintech Data Analyst Internship Capstone Project**.

This repository currently implements **Day 1: Project Setup + Data Ingestion (ETL)** — covering standardized project scaffolding, dependency management, automated CSV ingestion & profiling for all 10 provided datasets, reusable live NAV fetching from `api.mfapi.in`, dynamic `fund_master` exploration, and AMFI scheme code referential integrity validation.

---

## Project Overview & Objectives

The Indian mutual fund industry spans dozens of AMCs, thousands of schemes, and fragmented public datasets across AMFI, MFAPI, NSE, and BSE. This platform consolidates raw mutual fund data into a reproducible analytics workflow.

**Day 1 Objectives:**
1. Establish a clean, modular, GitHub-ready repository structure.
2. Document and verify core Python data engineering dependencies.
3. Ingest, profile, and check anomalies across all 10 internship CSV datasets without modifying raw source files.
4. Integrate a reusable `mfapi.in` REST API client to fetch historical NAV data with HTTP/timeout/schema validation.
5. Fetch live NAV history for 6 independently verified schemes (`119018`, `103504`, `108466`, `106235`, `112277`, `114458`) with strict scheme/plan/option/ISIN validation.
6. Dynamically explore `01_fund_master.csv` (fund houses, categories, subcategories, risk grades, AMFI code structure).
7. Validate AMFI scheme code consistency between `01_fund_master.csv` and `02_nav_history.csv` (plus secondary scheme-keyed datasets).

---

## Technologies Used

- **Language:** Python 3.10+ (tested on Python 3.13.7)
- **Data Processing:** `pandas`, `numpy`
- **Visualization:** `matplotlib`, `seaborn`, `plotly`
- **Database / ORM (Day 2+):** `sqlalchemy`, SQLite (`sqlite3` built-in)
- **HTTP / API Client:** `requests` (`https://api.mfapi.in/mf/{scheme_code}`)
- **Statistics (Day 4+):** `scipy`
- **Interactive Exploration:** `jupyter`
- **Version Control:** Git & GitHub

---

## Project Structure

```text
bluestock-data-analytics/
├── data/
│   ├── raw/
│   │   ├── 01_fund_master.csv ... 10_benchmark_indices.csv   # Canonical copies of the 10 raw CSVs
│   │   ├── live_nav/                                         # 6 verified live-fetched CSVs from mfapi.in
│   │   └── live_nav_audit_original/                          # Archived initial mismatched fetches (audit)
│   └── processed/                                            # Reserved for Day 2 cleaned outputs
├── notebooks/
│   └── 01_day1_exploration.ipynb                             # Interactive Day 1 companion notebook
├── sql/                                                      # Reserved for Day 2 SQL schema & queries
├── dashboard/                                                # Reserved for Day 5 BI dashboard files
├── tests/
│   └── test_live_nav_fetch.py                                # Strict validation & error-handling tests
├── reports/
│   ├── archive_day1_initial/                                 # Archived initial Day 1 reports & raw search JSON
│   ├── data_quality_summary.json                             # Full per-dataset quality profile
│   ├── data_quality_summary.csv                              # Tabular quality overview
│   ├── fund_master_summary.json                              # Structured fund master exploration
│   ├── fund_master_summary.txt                               # Human-readable fund master summary
│   ├── amfi_validation_report.json                           # AMFI validation metrics & secondary checks
│   ├── amfi_validation_report.csv                            # Scheme-level matching status table
│   ├── live_nav_fetch_report.json                            # Verified live MFAPI fetch metadata & anomalies
│   ├── mfapi_search_evidence.json                            # MFAPI search & external verification evidence
│   └── mfapi_scheme_correction_report.md                     # Full scheme-code correction audit report
├── src/
│   ├── __init__.py
│   ├── data_ingestion.py                                     # CSV discovery, profiling, exploration & validation
│   └── live_nav_fetch.py                                     # Reusable MFAPI historical NAV client
├── requirements.txt
├── README.md
└── .gitignore
```

> **Note:** The original timestamp-prefixed files supplied in the repository root (the 10 CSV files and `1788499980090-36444421-Bluestock_MF_Capstone_Project.pdf`) were intentionally preserved untouched and unmodified. Clean canonical copies (`01_fund_master.csv` – `10_benchmark_indices.csv`) were placed in `data/raw/` for pipeline ingestion.

---

## Installation Instructions

1. **Clone the repository and enter the project folder:**
   ```bash
   git clone https://github.com/paarthrana/bluestock-data-analytics.git
   cd bluestock-data-analytics
   ```
2. **Create and activate a virtual environment (recommended):**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate      # macOS / Linux
   # .venv\Scripts\activate       # Windows
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   > **Compatibility note:** `requirements.txt` pins `reportlab>=4.0,<5`, `streamlit>=1.35,<2`, `pandas>=2.0,<3`, and `pillow>=10,<13` so all D1–D7 scripts, the Streamlit dashboard, PDF report builder, and PPTX builder install cleanly in a single environment (avoiding the `reportlab 5.2.0` ↔ `streamlit 1.51.0` Pillow conflict). Run database/notebook/dashboard scripts using your configured venv or `/opt/anaconda3/bin/python3`.

---

## Execution Instructions

Run all commands from the **repository root**.

### 1. Ingest, Profile, Explore Fund Master & Validate AMFI Codes
```bash
python3 src/data_ingestion.py
```
Optional flags:
- `--raw-dir PATH` — override raw CSV directory (default: `data/raw`)
- `--reports-dir PATH` — override output report directory (default: `reports`)
- `--quiet` — suppress `head(5)` table previews
- `--no-save` — run inspection without writing report files

### 2. Fetch Live Historical NAV Data from MFAPI
```bash
python3 src/live_nav_fetch.py
```
Optional flags:
- `--codes 119018 106235` — fetch a subset of verified AMFI scheme codes (unverified codes are refused)
- `--output-dir PATH` — override CSV output directory (default: `data/raw/live_nav`)
- `--timeout SECONDS` — HTTP request timeout (default: `20`)
- `--retries N` — retry attempts for transient failures (default: `2`)
- `--no-save` — fetch and validate without writing CSV/report files

### 3. Run Unit Tests
```bash
python3 -m unittest discover -s tests -v
```

### 4. Launch the Day 1 Exploration Notebook
```bash
jupyter notebook notebooks/01_day1_exploration.ipynb
```

---

## Dataset Requirements & Inventory

All 10 internship CSV datasets are present in `data/raw/` (87,533 total rows):

| File | Rows | Cols | Missing Cells | Duplicate Rows | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| `01_fund_master.csv` | 40 | 15 | 0 | 0 | 10 fund houses, 2 categories, 12 subcategories, 5 risk grades |
| `02_nav_history.csv` | 46,000 | 3 | 0 | 0 | 2022-01-03 to 2026-05-29; 1,477 high-NAV 3×IQR flags (expected across high-NAV debt/equity schemes) |
| `03_aum_by_fund_house.csv` | 90 | 5 | 0 | 0 | 2022-03-31 to 2025-12-31 |
| `04_monthly_sip_inflows.csv` | 48 | 6 | 12 | 0 | Missing `yoy_growth_pct` for first 12 months (2022-01 to 2022-12, expected YoY baseline) |
| `05_category_inflows.csv` | 144 | 3 | 0 | 0 | 2024-04 to 2025-03; 12 extreme IQR values to review in EDA |
| `06_industry_folio_count.csv` | 21 | 6 | 0 | 0 | 2022-01 to 2025-12 |
| `07_scheme_performance.csv` | 40 | 19 | 0 | 0 | 3×IQR flags on `beta` (6), `sharpe_ratio` (5), `sortino_ratio` (4) |
| `08_investor_transactions.csv` | 32,778 | 13 | 0 | 0 | 2024-01-01 to 2025-05-30 |
| `09_portfolio_holdings.csv` | 322 | 8 | 0 | 0 | Snapshot date 2025-12-31; 1 extreme IQR flag on `weight_pct` |
| `10_benchmark_indices.csv` | 8,050 | 3 | 0 | 0 | 2022-01-03 to 2026-05-29 |

---

## Live API Information (`mfapi.in`)

- **Endpoint:** `GET https://api.mfapi.in/mf/{scheme_code}` (public JSON, no authentication required)
- **Date format in API response:** `DD-MM-YYYY` (parsed explicitly and exported as ISO `YYYY-MM-DD`)
- **Validation checks:** HTTP status check (`raise_for_status`), timeout handling, JSON decoding, required `meta` & `data` schema checks, `status == "SUCCESS"` check, numeric coercion on `nav`, date parsing, duplicate-date and non-positive NAV diagnostics.

### Verified Live Fetch Results (6 / 6 VERIFIED)

All 6 target codes were independently verified against `https://api.mfapi.in/mf/search` and external AMC/AMFI/registrar sources (see [mfapi_scheme_correction_report.md](reports/mfapi_scheme_correction_report.md) and [mfapi_search_evidence.json](reports/mfapi_search_evidence.json)).

| Old Code | Verified Code | Actual Live MFAPI `scheme_name` | Plan / Option | ISIN (Growth) | Rows | Date Range | Latest NAV | Status |
| --- | --- | --- | --- | --- | ---: | --- | ---: | --- |
| `125497` | **`119018`** | HDFC Large Cap Fund - Direct Plan - Growth Option | Direct / Growth | `INF179K01YV8` | 3,441 | 2013-01-01 to 2026-12-24 | 1272.4180 | VERIFIED |
| `119551` | **`103504`** | SBI Large Cap Fund - Regular Plan - Growth | Regular / Growth | `INF200K01180` | 5,094 | 2006-04-03 to 2026-12-24 | 96.6187 | VERIFIED |
| `120503` | **`108466`** | ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund) - Regular Plan - Growth | Regular / Growth | `INF109K01BL4` | 4,572 | 2008-05-26 to 2026-12-24 | 111.9100 | VERIFIED |
| `118632` | **`106235`** | Nippon India Large Cap Fund - Regular Plan - Growth Option | Regular / Growth | `INF204K01562` | 4,767 | 2007-08-09 to 2026-12-24 | 93.8923 | VERIFIED |
| `119092` | **`112277`** | Axis Large Cap Fund - Regular Plan - Growth Option | Regular / Growth | `INF846K01164` | 4,189 | 2010-01-07 to 2026-12-24 | 64.0600 | VERIFIED (1 anomaly flagged) |
| `120841` | **`114458`** | Kotak Large Cap Fund - Regular Plan - Growth | Regular / Growth | `INF174K01153` | 3,930 | 2011-01-03 to 2026-12-24 | 585.0480 | VERIFIED |

---

## Data Validation Methodology

1. **Non-destructive profiling:** Raw CSV files in `data/raw/` are opened read-only and never overwritten.
2. **Schema-adaptive parsing:** `src/data_ingestion.py` detects key columns (`amfi_code`, `fund_house`, `category`, `sub_category`, `risk_category`, `plan`, `expense_ratio_pct`) dynamically rather than assuming hardcoded names.
3. **AMFI code normalization:** Values are trimmed, stripped of trailing `.0` float artifacts, and compared as normalized strings.
4. **Referential integrity results (`01_fund_master.csv` baseline — 40 unique 6-digit codes):**
   - `02_nav_history.csv`: **40 / 40 matched (100.0%)** — 0 missing, 0 orphaned.
   - `07_scheme_performance.csv`: **40 / 40 matched (100.0%)** — 0 missing, 0 orphaned.
   - `08_investor_transactions.csv`: **40 / 40 matched (100.0%)** — 0 missing, 0 orphaned.
   - `09_portfolio_holdings.csv`: **34 / 40 matched (85.0%)** — 0 orphaned; the 6 absent codes (`100025`, `101208`, `118636`, `119120`, `120507`, `120844`) are all **Debt** schemes (Liquid/Gilt/Short Duration), which do not carry equity stock holdings.
5. **Anomaly flagging:** Flags nulls, duplicates, infinite values, negative values in non-negative metrics, extreme 3×IQR outliers, unparseable dates, whitespace anomalies, and non-digit AMFI codes.

---

## Current Implementation Status

- [x] Standard project folder structure created (`data/raw`, `data/processed`, `notebooks`, `sql`, `dashboard`, `reports`, `src`)
- [x] `requirements.txt` and `.gitignore` configured
- [x] All 10 raw CSV datasets copied canonically into `data/raw/` (original root files untouched)
- [x] `src/data_ingestion.py` implemented, syntax-checked, and executed end-to-end
- [x] `src/live_nav_fetch.py` updated with verified scheme codes (`119018`, `103504`, `108466`, `106235`, `112277`, `114458`), strict identity/plan/option/ISIN validation, executed against live `api.mfapi.in` (6/6 verified)
- [x] Unit test suite (`tests/test_live_nav_fetch.py`) passing (11/11 tests)
- [x] Original mismatched fetches and initial reports archived in `data/raw/live_nav_audit_original/` and `reports/archive_day1_initial/`
- [x] Data quality, fund master, AMFI validation, live fetch, MFAPI search evidence, and scheme correction reports generated in `reports/`
- [x] Day 1 companion notebook created at `notebooks/01_day1_exploration.ipynb`
- [x] Day 2: Reusable data cleaning pipeline (`src/data_cleaning.py`), SQLite star schema (`database/schema.sql`), loader (`src/database_loader.py`), 10 analytical SQL queries (`sql/queries.sql`), data dictionary (`docs/data_dictionary.md`), 19/19 tests passing, and reports (`reports/day2_*.md/json`)
- [x] Day 3–4 & Dashboard (`D3`, `D4`, `D5` partial): Performance analytics + revised Alpha-excluded scorecard, 17-chart EDA notebook, interactive Streamlit + Plotly 4-page dashboard + PDF/PNG exports (native `.pbix` pending Windows Power BI Desktop)
- [x] Day 6 (`D6` — 10%): Historical VaR/CVaR (`src/risk_analytics.py`), investor cohort/segmentation (`src/investor_cohort_analysis.py`), peer-grouped rule-based recommender (`src/fund_recommender.py`), 3 executed notebooks (`05_`, `06_`, `07_`), and `reports/day6_advanced_analytics_report.md`
- [ ] Day 7 (`D7` — 15%): Final consolidated report (`Final_Report.pdf`) & presentation (`Presentation.pptx`)

---

## Known Limitations & Important Findings

1. **Legacy Codes Remain in Provided Capstone CSVs (Expected):** The original 10 CSV files (including `01_fund_master.csv`) were preserved unmodified and still contain the legacy/mismatched codes (`125497`, `119551`, `120503`, `118632`, `119092`, `120841`). Live fetches in `data/raw/live_nav/` now use the verified AMFI codes (`119018`, `103504`, `108466`, `106235`, `112277`, `114458`). In Day 2 ETL, use a bridge mapping table when joining live MFAPI histories with capstone CSV tables.
2. **Non-Positive NAV in Axis Live API Data (`112277`):** Scheme `112277` (`Axis Large Cap Fund - Regular Plan - Growth Option`) returned **1 row with `nav = 0.0`** on `2013-04-07` (a Sunday, bracketed by `11.95` on Fri `2013-04-05` and `11.95` on Mon `2013-04-08`). It is preserved raw in `data/raw/live_nav/nav_112277_axis_large_cap_regular_growth.csv` and flagged as `non_trading_day_placeholder` in `reports/live_nav_fetch_report.json` for exclusion during Day 2 cleaning.
3. **No Processed Outputs Yet (By Design):** Day 1 focuses on ingestion, profiling, and validation. Cleaned outputs will be written to `data/processed/` during Day 2 so raw anomalies are not prematurely altered.
4. **Simulated / Anchored Capstone Data:** Per the capstone PDF, `02_nav_history.csv` uses values anchored to public data and `08_investor_transactions.csv` is synthetically generated for educational use.
5. **Statistical Outlier Flags Are Informational:** The 3×IQR flags (such as high-NAV series in `02_nav_history.csv`) indicate skewed distributions across heterogeneous schemes rather than guaranteed data errors.

---

## Team Contribution Placeholders

| Team Member | Role | Day 1 Contributions |
| --- | --- | --- |
| _[Member 1 Name — e.g., Paarth Rana]_ | Data Engineer / Intern | _Project setup, ETL ingestion script, live MFAPI client, AMFI validation, documentation_ |
| _[Member 2 Name]_ | Data Analyst / Intern | _[Add Day 1 review / fund master exploration / notebook verification notes]_ |
| _[Member 3 Name]_ | BI / Analytics Intern | _[Add Day 1 review / dataset dictionary / Day 2 SQL planning notes]_ |

---

*Educational project for the Bluestock Fintech Data Analyst Internship. Not financial advice.*
