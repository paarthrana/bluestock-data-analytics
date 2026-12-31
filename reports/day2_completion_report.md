# Day 2 Completion Report — Data Cleaning, SQLite Star Schema & Analytical SQL

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Completed (UTC):** 2026-12-31  
**Runtime Verified:** `/opt/anaconda3/bin/python3` (`pandas 2.3.3`, `numpy 2.3.5`, `sqlalchemy 2.0.43`, `sqlite3 3.51.0`) and `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3` (`unittest` / `data_cleaning.py` / `queries.sql`)  
**Push Status:** **Not pushed to GitHub** (local commit only, per instructions).

---

## 1. Cleaning Transformations Summary

Implemented reusable, non-destructive pipeline in [src/data_cleaning.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/data_cleaning.py), outputting cleaned CSVs to `data/processed/` and detailed metrics to [reports/day2_cleaning_report.json](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/day2_cleaning_report.json):

- **NAV history (`02_nav_history.csv` → `clean_nav_history.csv`):** ISO `YYYY-MM-DD` date parsing, AMFI string normalization, deterministic sorting by `(amfi_code, date)`, exact duplicate removal, conflicting duplicate quarantine, strict `nav > 0` check, explicit business-day calendar (`freq='B'`) expansion with per-scheme forward-fill and `is_imputed` indicator (`0` imputed because all 40 schemes already cover all 1,150 business days), and `daily_return_pct`.
- **Live MFAPI NAV histories (6 verified files → `clean_live_nav.csv`):** Same reusable `clean_nav_history()` function (`calendar_freq=None`). Quarantined **1 row** (`112277`, Axis Large Cap Fund, `2013-04-07` Sunday, `nav = 0.0`) into `data/processed/rejected_live_nav.csv` with `rejection_reason = "non_trading_day_zero_nav_placeholder"`. Raw files in `data/raw/live_nav/` remain unchanged.
- **Investor transactions (`08_investor_transactions.csv` → `clean_investor_transactions.csv`):** Explicit `TRANSACTION_TYPE_MAP` (`SIP`, `Lumpsum`, `Redemption`), explicit `KYC_STATUS_MAP` (`Verified`, `Pending`), unknown enum rejection/reporting (never guessed), `amount_inr > 0`, ISO date normalization, exact duplicate removal, and deterministic surrogate `tx_id` (`TXN000001`..`TXN032778`).
- **Scheme performance (`07_scheme_performance.csv` → `clean_scheme_performance.csv`):** Renamed raw `category` → `sub_category` to align with `01_fund_master.csv`, coerced numeric fields, confirmed `expense_ratio_pct` units are **percentage points** (`0.55%`–`1.64%`), checked `0.1%–2.5%` range (`0` out of range), checked negative Sharpe (`0` negative), and added non-destructive flags (`expense_ratio_status`, `sharpe_status`, `is_statistical_outlier` for 3×IQR outliers).
- **Remaining datasets (`01`, `03`, `04`, `05`, `06`, `09`, `10`):** Trimmed strings, ISO dates, numeric coercion, unit reconciliation (`03_aum_by_fund_house.csv`: `aum_lakh_crore * 100000 == aum_crore`), folio part-sum reconciliation (`06_industry_folio_count.csv`: max diff `0.01` cr), portfolio weight sum check (`09_portfolio_holdings.csv`: `99.98%–100.02%`), benchmark `daily_return_pct` (`10_benchmark_indices.csv`), and nullable `live_mfapi_code` bridge column on `01_fund_master.csv` (6 verified mappings populated, 34 NULL).

---

## 2. Before / After Row Counts & Cleaning Metrics

| Dataset | Source Rows | Cleaned Rows | Exact Dups Removed | Missing Before → After | Rejected Rows | Imputed Rows | Notes |
| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |
| `01_fund_master.csv` | 40 | 40 | 0 | 0 → 0 | 0 | 0 | Added nullable `live_mfapi_code` bridge (6 mapped) |
| `02_nav_history.csv` | 46,000 | 46,000 | 0 | 0 → 0 | 0 | 0 | `40 × 1,150` business days; 0 gaps |
| `03_aum_by_fund_house.csv` | 90 | 90 | 0 | 0 → 0 | 0 | 0 | 9 periodic snapshots × 10 AMCs |
| `04_monthly_sip_inflows.csv` | 48 | 48 | 0 | 12 → 24 | 0 | 0 | 12 baseline 2022 NULLs in source `yoy_growth_pct` + 12 matching NULLs in added `yoy_growth_pct_computed` |
| `05_category_inflows.csv` | 144 | 144 | 0 | 0 → 0 | 0 | 0 | Negative values retained as valid net outflows |
| `06_industry_folio_count.csv` | 21 | 21 | 0 | 0 → 0 | 0 | 0 | Max component rounding diff `0.01` cr |
| `07_scheme_performance.csv` | 40 | 40 | 0 | 0 → 0 | 0 | 0 | 0 out-of-range expense ratios; 3×IQR outliers flagged, not dropped |
| `08_investor_transactions.csv` | 32,778 | 32,778 | 0 | 0 → 0 | 0 | 0 | 0 unknown tx types; 0 unknown KYC; 2,632 `Pending` KYC; 9,231 weekend rows |
| `09_portfolio_holdings.csv` | 322 | 322 | 0 | 0 → 0 | 0 | 0 | 34 Equity schemes only (`2025-12-31`) |
| `10_benchmark_indices.csv` | 8,050 | 8,050 | 0 | 0 → 0 | 0 | 0 | 7 indices × 1,150 business days |
| `data/raw/live_nav/*.csv` (6 files) | 25,993 | 25,992 | 0 | 0 → 0 | **1** | 0 | Axis `112277`, `2013-04-07` (Sun), `nav=0.0` quarantined in `rejected_live_nav.csv` |

---

## 3. Database Schema & Fact-Table Grains

Defined in [database/schema.sql](file:///Users/paarthrana/Desktop/bluestock-data-analytics/database/schema.sql), loaded into `database/bluestock_mf.db` via SQLAlchemy `create_engine` + `to_sql(..., if_exists='append')` with `PRAGMA foreign_keys = ON` (never `if_exists='replace'`).

- **`dim_fund`** — *Grain:* 1 row per mutual fund scheme (`fund_key` PK, `amfi_code` UNIQUE, nullable `live_mfapi_code`).
- **`dim_date`** — *Grain:* 1 row per calendar day (`date_key` `YYYYMMDD` PK, `2022-01-01` to `2026-05-31`, 1,612 rows covering weekends and Indian FY).
- **`fact_nav`** — *Grain:* 1 row per `(fund_key, date_key)` (`CHECK (nav > 0)`, `UNIQUE (fund_key, date_key)`).
- **`fact_transactions`** — *Grain:* 1 row per investor transaction (`tx_id` PK, `CHECK (amount_inr > 0)`, enum checks on `transaction_type`, `city_tier`, `kyc_status`).
- **`fact_performance`** — *Grain:* 1 row per scheme performance snapshot (`fund_key` UNIQUE FK, standalone scheme-level `aum_crore > 0`, anomaly status flags).
- **`fact_aum`** — *Grain:* 1 row per `(date_key, fund_house)` (9 periodic AMC snapshots; `UNIQUE (date_key, fund_house)`).
- **`fact_sip_industry`** *(auxiliary)* — *Grain:* 1 row per calendar month (`date_key` PK referencing `YYYY-MM-01`, supports Query 3 SIP YoY growth natively in SQLite).

---

## 4. Loading & Reconciliation Results

Source: [reports/day2_db_reconciliation.json](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/day2_db_reconciliation.json) — **`foreign_key_violations: 0`**, **`all_tables_reconciled: true`**.

| Table | Source File | Source Rows | Cleaned Rows | DB Rows | Rejected | Reconciled |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `dim_fund` | `01_fund_master.csv` | 40 | 40 | 40 | 0 | YES |
| `dim_date` | Generated calendar (`2022-01-01`..`2026-05-31`) | 1,612 | 1,612 | 1,612 | 0 | YES |
| `fact_nav` | `02_nav_history.csv` | 46,000 | 46,000 | 46,000 | 0 | YES |
| `fact_transactions` | `08_investor_transactions.csv` | 32,778 | 32,778 | 32,778 | 0 | YES |
| `fact_performance` | `07_scheme_performance.csv` | 40 | 40 | 40 | 0 | YES |
| `fact_aum` | `03_aum_by_fund_house.csv` | 90 | 90 | 90 | 0 | YES |
| `fact_sip_industry` | `04_monthly_sip_inflows.csv` | 48 | 48 | 48 | 0 | YES |

---

## 5. Ten Analytical SQL Queries & Verified Results

Implemented in [sql/queries.sql](file:///Users/paarthrana/Desktop/bluestock-data-analytics/sql/queries.sql); verbatim JSON outputs captured in [reports/day2_sql_query_results.json](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/day2_sql_query_results.json).

| # | Query | Rows | Sample / Headline Finding |
| --- | --- | ---: | --- |
| Q1 | Top 5 Funds by AUM | 5 | #1 `Mirae Asset Emerging Bluechip Fund - Regular - Growth` (`₹49,046 cr`), #2 `Kotak Emerging Equity Fund` (`₹47,469 cr`), #3 `Nippon India Small Cap Fund` (`₹43,630 cr`) |
| Q2 | Average NAV per Month | 53 | `2022-01` avg `207.06` (`840` obs, 40 schemes, `0` imputed); spans `2022-01` to `2026-05` |
| Q3 | SIP Year-over-Year Growth | 48 | Baseline `2022-01..2022-12` are `NULL`; SQL `LAG(12)` matches source `yoy_growth_pct` across `2023-01..2025-12` |
| Q4 | Transactions Grouped by State | 12 | Top state by value: `Punjab` (`2,965` tx, `₹315.78M`, `90.56%` KYC verified), followed by `Tamil Nadu` (`₹315.18M`) and `Madhya Pradesh` (`₹308.31M`) |
| Q5 | Funds with Expense Ratio Below 1% | 14 | Lowest: `Nippon India Gilt Securities Fund` (`0.55%`), `HDFC Short Term Debt Fund` (`0.56%`), `Kotak Liquid Fund` (`0.60%`, Sharpe `6.18` due to low volatility) |
| Q6 | Monthly AUM Trends | 9 | `2022-03` total `₹30.18 lakh cr` (`10` AMCs) rising across 9 periodic snapshots (`2022-03` to `2025-12`) |
| Q7 | Top 10 Funds by 3-Year Return | 10 | #1 `SBI Small Cap Fund - Regular - Growth` (`23.39%`, alpha `1.23`), #2 `SBI Small Cap - Direct` (`23.14%`), #3 `ABSL Small Cap - Regular` (`22.38%`) |
| Q8 | Fund-House Scheme Distribution | 10 | `Nippon India MF`, `ICICI Prudential MF`, `SBI Mutual Fund` (5 schemes each; `Nippon India MF` leads tracked AUM at `₹154,328 cr`) |
| Q9 | Transaction-Type Distribution | 3 | `SIP`: `19,716` (`60.15%` count, `6.17%` value, avg `₹11,018`); `Lumpsum`: `8,095` (`24.70%` count, `58.49%` value); `Redemption`: `4,967` (`15.15%` count, `35.34%` value) |
| Q10 | Risk-Grade-Wise Performance | 5 | `Very High` (6 schemes) leads 3Y avg return (`21.69%`, std dev `25.0%`); `Moderately High` (4 schemes) shows avg Sharpe `0.96`, Sortino `1.50` |

---

## 6. Test Results

- `python3 -m py_compile` across all `src/` and `tests/` modules: **Passed**.
- `python3 -m unittest discover -s tests -v`: **19 / 19 passed in 0.114s**:
  - `tests/test_day2_pipeline.py` (8 tests): date parsing, NAV positivity + Axis `2013-04-07` exclusion + per-scheme `is_imputed` forward-fill, exact & conflicting duplicates, transaction type/amount/KYC validation, expense-ratio non-destructive flagging, DB reconciliation, FK integrity + `IntegrityError` enforcement, and execution of all 10 SQL queries.
  - `tests/test_live_nav_fetch.py` (11 tests): all 6 valid schemes, wrong identity/AMC/plan/option/ISIN rejection, malformed API payloads, missing fields, non-positive NAV detection, network timeout/HTTP errors, and no CSV written on validation failure.

---

## 7. Files Created and Modified

**Day 2 Deliverables Created**
- `src/data_cleaning.py`, `src/database_loader.py`
- `database/schema.sql`, `database/bluestock_mf.db` *(gitignored via `*.db`)*
- `sql/queries.sql`
- `docs/data_dictionary.md`
- `tests/test_day2_pipeline.py`
- `reports/day2_initial_data_profile.md`, `reports/day2_cleaning_report.json`, `reports/day2_db_reconciliation.json`, `reports/day2_sql_query_results.json`, `reports/day2_completion_report.md`
- Cleaned CSVs in `data/processed/` *(gitignored via `data/processed/*.csv`)*

**Updated**
- `README.md` *(linked Day 2 deliverables)*

**Untouched / Excluded from Git**
- Original 10 root CSVs & capstone PDF (`17884999*`)
- `data/raw/` (core raw CSVs, verified live raw CSVs, and `data/raw/live_nav_audit_original/`)
- `reports/archive_day1_initial/` (initial audit archive)

---

## 8. Unresolved Data Limitations

1. **Irregular AMC AUM snapshots:** `03_aum_by_fund_house.csv` (`fact_aum`) provides **9 periodic snapshots** between `2022-03-31` and `2025-12-31`, not all 48 consecutive months. Query 6 accurately reports the 9 snapshot months without fabricating missing months.
2. **Legacy vs. live AMFI codes:** Original capstone CSVs retain legacy codes (`125497`, `119551`, `120503`, `118632`, `119092`, `120841`). `dim_fund.live_mfapi_code` bridges those 6 schemes to verified live MFAPI codes (`119018`, `103504`, `108466`, `106235`, `112277`, `114458`); the remaining 34 schemes are NULL pending future API reconciliation.
3. **Portfolio holdings scope:** `09_portfolio_holdings.csv` covers 34 Equity schemes only (6 Debt schemes intentionally absent).
4. **Liquid fund Sharpe ratio:** `Kotak Liquid Fund` has `sharpe_ratio = 6.18` due to very low volatility; preserved and flagged as a statistical outlier rather than deleted.
5. **Runtime note:** The default system Python lacks `sqlalchemy`; run `src/database_loader.py` using `/opt/anaconda3/bin/python3` (or a venv created from `requirements.txt`).

---

## 9. Git Commit Summary

The local Git commit is created with message **`Day 2: Cleaned data + SQLite DB loaded`** immediately after finalizing this report; exact commit hash and committed file list are reported in the session completion summary (no push to GitHub performed).
