# Day 2 Initial Data Profile

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Prepared:** 2026-12-31  
**Scope:** Inspection of all 10 core raw CSV datasets (`data/raw/`), 6 verified live MFAPI NAV CSVs (`data/raw/live_nav/`), existing `README.md`, Day 1 reports, and `reports/mfapi_scheme_correction_report.md` prior to implementing Day 2 cleaning and SQLite loading.

---

## 1. Environment & Prior Context Reviewed

- **Reviewed files:** `README.md`, `reports/data_quality_summary.json`, `reports/fund_master_summary.txt`, `reports/amfi_validation_report.json`, `reports/live_nav_fetch_report.json`, and `reports/mfapi_scheme_correction_report.md`.
- **Execution runtime:** `/opt/anaconda3/bin/python3` (`pandas 2.3.3`, `numpy 2.3.5`, `sqlalchemy 2.0.43`, `sqlite3 3.51.0`). Note: the sandbox default `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3` lacks `sqlalchemy`, so database-loader and SQL tests execute on Anaconda Python.
- **Day 1 AMFI context:** All 40 capstone schemes have 100% AMFI code coverage across `01_fund_master.csv`, `02_nav_history.csv`, `07_scheme_performance.csv`, and `08_investor_transactions.csv`; `09_portfolio_holdings.csv` covers 34/40 (all Equity schemes; the 6 absent schemes are Debt). Live MFAPI fetches in `data/raw/live_nav/` use **verified AMFI codes** (`119018`, `103504`, `108466`, `106235`, `112277`, `114458`), whereas the 10 capstone CSVs retain legacy codes (`125497`, `119551`, `120503`, `118632`, `119092`, `120841`) unmodified.

---

## 2. Core Raw CSV Dataset Inventory (`data/raw/`)

| Dataset | Rows | Cols | Primary / Natural Key | Key Date Field & Range | Null Cells | Exact Dups | Key Relationships |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- |
| `01_fund_master.csv` | 40 | 15 | `amfi_code` | `launch_date` (`1996-09-11`..`2015-12-28`) | 0 | 0 | Master dimension; referenced by `02`, `07`, `08`, `09`; `fund_house` matches `03` (10/10) |
| `02_nav_history.csv` | 46,000 | 3 | `(amfi_code, date)` | `date` (`2022-01-03`..`2026-05-29`) | 0 | 0 | FK `amfi_code` → `01_fund_master` (40/40). Exactly `40 × 1,150` business days; 0 weekend rows; 0 gaps vs `pd.bdate_range` |
| `03_aum_by_fund_house.csv` | 90 | 5 | `(date, fund_house)` | `date` (9 snapshots: `2022-03-31`..`2025-12-31`) | 0 | 0 | `fund_house` matches `01_fund_master` (10/10). **Irregular reporting cadence** (semi-annual in 2022–2023; 9 dates total) |
| `04_monthly_sip_inflows.csv` | 48 | 6 | `month` | `month` (`2022-01`..`2025-12`) | 12 (`yoy_growth_pct`, `2022-01`..`2022-12`) | 0 | Standalone industry SIP monthly table; `yoy_growth_pct` matches `pct_change(12)*100` (max diff `0.0049` pp) |
| `05_category_inflows.csv` | 144 | 3 | `(month, category)` | `month` (`2024-04`..`2025-03`) | 0 | 0 | Standalone FY 2024–25 category flow table (`12 months × 12 categories`) |
| `06_industry_folio_count.csv` | 21 | 6 | `month` | `month` (`2022-01`..`2025-12`) | 0 | 0 | Standalone industry folio milestones; part sum matches `total_folios_crore` (max rounding diff `0.01` cr) |
| `07_scheme_performance.csv` | 40 | 19 | `amfi_code` | Snapshot (no date column) | 0 | 0 | FK `amfi_code` → `01_fund_master` (40/40). Contains scheme-level `aum_crore` & risk/return metrics |
| `08_investor_transactions.csv` | 32,778 | 13 | No natural PK in raw (needs surrogate `tx_id`) | `transaction_date` (`2024-01-01`..`2025-05-30`) | 0 | 0 | FK `amfi_code` → `01_fund_master` (40/40). 5,000 unique investors; **9,231 weekend transactions** |
| `09_portfolio_holdings.csv` | 322 | 8 | `(amfi_code, stock_symbol, portfolio_date)` | `portfolio_date` (`2025-12-31`) | 0 | 0 | FK `amfi_code` → `01_fund_master` (34/40 Equity only). Weights sum to `99.98%–100.02%` per scheme |
| `10_benchmark_indices.csv` | 8,050 | 3 | `(date, index_name)` | `date` (`2022-01-03`..`2026-05-29`) | 0 | 0 | 7 indices × 1,150 business days; 0 missing values; 0 non-positive closes |

### Notable Schema Nuances Observed
1. **`07_scheme_performance.csv.category` vs `01_fund_master.csv`:** In `07_scheme_performance.csv`, the column named `category` contains **subcategories** (`Large Cap`, `Mid Cap`, `Small Cap`, `Liquid`, etc.), matching `01_fund_master.csv.sub_category` (not `01_fund_master.csv.category`, which is `Equity` / `Debt`). `risk_grade` matches `risk_category` 100%, `plan` matches `plan` 100%, and `expense_ratio_pct` matches 100% (`max diff = 0.0`).
2. **`01_fund_master.csv.sub_category`:** Contains both `Index` (1 scheme) and `Index/ETF` (1 scheme). Preserved as-is without guessing.
3. **`08_investor_transactions.csv` categorical domains observed:**
   - `transaction_type`: `{'SIP': 19716, 'Lumpsum': 8095, 'Redemption': 4967}`
   - `kyc_status`: `{'Verified': 30146, 'Pending': 2632}`
   - `payment_mode`: `{'Net Banking': 8250, 'Cheque': 8228, 'UPI': 8154, 'Mandate': 8146}`
   - `city_tier`: `{'T30': 21719, 'B30': 11059}`
   - `age_group`: `{'26-35': 13463, '36-45': 8146, '18-25': 4916, '46-55': 3779, '56+': 2474}`
   - `gender`: `{'Male': 21809, 'Female': 10969}`
   - `amount_inr`: min `400`, max `597,498`, `0` non-positive values.
4. **`07_scheme_performance.csv` numeric ranges:**
   - `expense_ratio_pct`: `0.55%` to `1.64%` (units are percentage points, e.g. `1.54` = `1.54%`, **not** decimals `0.0154`; all 40 fall within `0.1%–2.5%`).
   - `sharpe_ratio`: `0` negative values.
   - `return_1yr_pct`: `4.26%` to `24.93%`.
5. **`03_aum_by_fund_house.csv` unit consistency:** `max |aum_lakh_crore * 100000 - aum_crore| = 1.16e-10` (exact consistency). Reporting dates are `['2022-03-31', '2022-09-30', '2023-03-31', '2023-09-30', '2024-03-31', '2024-09-30', '2024-12-31', '2025-03-31', '2025-12-31']` — 9 snapshots, **not** 48 monthly records.

---

## 3. Verified Live MFAPI NAV Files (`data/raw/live_nav/`)

| File | Rows | Date Range | Nulls | Dups | Weekend Rows | Non-Positive NAV |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `nav_103504_sbi_large_cap_regular_growth.csv` | 5,094 | `2006-04-03`..`2026-12-24` | 0 | 0 | 11 | 0 |
| `nav_106235_nippon_large_cap_regular_growth.csv` | 4,767 | `2007-08-09`..`2026-12-24` | 0 | 0 | 1 | 0 |
| `nav_108466_icici_large_cap_regular_growth.csv` | 4,572 | `2008-05-26`..`2026-12-24` | 0 | 0 | 1 | 0 |
| `nav_112277_axis_large_cap_regular_growth.csv` | 4,189 | `2010-01-07`..`2026-12-24` | 0 | 0 | 10 | **1** (`2013-04-07` Sunday, `nav=0.0`) |
| `nav_114458_kotak_large_cap_regular_growth.csv` | 3,930 | `2011-01-03`..`2026-12-24` | 0 | 0 | 1 | 0 |
| `nav_119018_hdfc_large_cap_direct_growth.csv` | 3,441 | `2013-01-01`..`2026-12-24` | 0 | 0 | 1 | 0 |

Total live MFAPI rows: **25,993**. Only 1 row is invalid (`112277`, `2013-04-07`, Sunday, `nav = 0.0`).

---

## 4. Source-to-Star-Schema Mapping Plan

| Target Table | Type | Source Dataset(s) | Grain | Notes |
| --- | --- | --- | --- | --- |
| `dim_fund` | Dimension | `01_fund_master.csv` | 1 row per mutual fund scheme (`amfi_code`) | Surrogate key `fund_key` + unique natural key `amfi_code`; preserves `live_mfapi_code` bridge column (nullable for unmapped schemes) |
| `dim_date` | Dimension | Calendar covering union of core dataset dates (`2022-01-01`..`2026-05-31`, 1,612 rows) | 1 row per calendar day | Surrogate integer key `date_key` (`YYYYMMDD`) + ISO `date` UNIQUE; covers weekend transactions |
| `fact_nav` | Fact | `02_nav_history.csv` | 1 row per `(fund_key, date_key)` | Includes `nav`, `daily_return_pct`, `is_imputed` |
| `fact_transactions` | Fact | `08_investor_transactions.csv` | 1 row per investor transaction (`tx_id`) | Includes standardized `transaction_type`, `amount_inr`, `kyc_status`, demographics |
| `fact_performance` | Fact | `07_scheme_performance.csv` | 1 row per scheme snapshot (`fund_key`) | Includes standalone scheme-level `aum_crore`, returns, risk metrics, `expense_ratio_pct`, anomaly flags |
| `fact_aum` | Fact | `03_aum_by_fund_house.csv` | 1 row per `(date_key, fund_house)` | Fund-house periodic AUM (`aum_lakh_crore`, `aum_crore`, `num_schemes`); standalone measure, not fabricated |

**Additional cleaned supporting tables** (also produced in `data/processed/` and optionally loadable as auxiliary tables in SQLite so Queries 3/industry analyses run cleanly directly from SQLite!):
- `monthly_sip_inflows` (`04_monthly_sip_inflows.csv`) — **required for Query 3 (SIP YoY growth)** and continuous monthly SIP AUM series!
- `category_inflows` (`05_category_inflows.csv`)
- `industry_folio_count` (`06_industry_folio_count.csv`)
- `portfolio_holdings` (`09_portfolio_holdings.csv`)
- `benchmark_indices` (`10_benchmark_indices.csv`)
- `live_nav_cleaned` (6 verified MFAPI CSVs consolidated cleanly with `112277` `2013-04-07` `nav=0.0` excluded and logged separately!)
