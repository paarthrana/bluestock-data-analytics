# Data Dictionary — Bluestock Fintech Mutual Fund Analytics Platform

This document describes every **source dataset** (10 core CSVs + 6 verified live MFAPI CSVs) and every **SQLite star-schema table** in `database/bluestock_mf.db`, including column types, keys, units, allowed values, nullability, and Day 2 cleaning transformations.

---

## Part 1: SQLite Star-Schema Database (`database/bluestock_mf.db`)

### 1.1 `dim_fund`
- **Grain:** 1 row per mutual fund scheme (`40` rows)
- **Source:** `data/raw/01_fund_master.csv` → `data/processed/clean_fund_master.csv`

| Column | Type | Key | Nullable | Units / Allowed Values | Business Definition | Cleaning / Transformation |
| --- | --- | --- | --- | --- | --- | --- |
| `fund_key` | INTEGER | PK | NO | Surrogate `1..40` | Auto-incremented dimension key | Generated on DB load |
| `amfi_code` | TEXT | UK | NO | 6-digit numeric string | Legacy/capstone AMFI scheme identifier | Normalized trimmed string (no `.0`) |
| `live_mfapi_code` | TEXT | — | YES | 6-digit string (`6` populated, `34` NULL) | Verified live MFAPI scheme code bridge | Added in Day 2 from audit table |
| `fund_house` | TEXT | — | NO | 10 AMC names | Asset Management Company name | Whitespace trimmed |
| `scheme_name` | TEXT | — | NO | Official scheme title | Full mutual fund scheme name | Whitespace trimmed |
| `category` | TEXT | — | NO | `Equity`, `Debt` | Broad asset class | Whitespace trimmed |
| `sub_category` | TEXT | — | NO | 12 categories (`Large Cap`, `Mid Cap`, `Small Cap`, `Liquid`, `Gilt`, `Index`, `Index/ETF`, etc.) | SEBI scheme sub-category | Whitespace trimmed; `Index` and `Index/ETF` kept distinct |
| `plan` | TEXT | — | NO | `Regular`, `Direct` | Distribution plan type | Checked via SQL `CHECK` constraint |
| `launch_date` | TEXT | — | NO | ISO `YYYY-MM-DD` | Scheme inception date | Parsed to ISO date string |
| `benchmark` | TEXT | — | NO | Index name | Official scheme benchmark | Whitespace trimmed |
| `expense_ratio_pct` | REAL | — | NO | Percentage points (`0.55`–`1.64` = `0.55%`–`1.64%`) | Annual total expense ratio | Numeric coercion, `>= 0` check |
| `exit_load_pct` | REAL | — | NO | Percentage points (`0.0`–`1.0`) | Exit load fee percentage | Numeric coercion, `>= 0` check |
| `min_sip_amount` | REAL | — | NO | INR (`500`) | Minimum SIP investment | Numeric coercion, `> 0` check |
| `min_lumpsum_amount` | REAL | — | NO | INR | Minimum lumpsum investment | Numeric coercion, `> 0` check |
| `fund_manager` | TEXT | — | NO | Person name | Primary fund manager | Whitespace trimmed |
| `risk_category` | TEXT | — | NO | `Low`, `Moderate`, `Moderately High`, `High`, `Very High` | Risk classification | Whitespace trimmed |
| `sebi_category_code` | TEXT | — | NO | Internal code (`EC01`, `DC01`, etc.) | SEBI/internal category code | Whitespace trimmed |

### 1.2 `dim_date`
- **Grain:** 1 row per calendar day (`1,612` rows: `2022-01-01` to `2026-05-31`)
- **Source:** Generated calendar spanning union of core dataset dates (includes weekends to support weekend transactions)

| Column | Type | Key | Nullable | Units / Allowed Values | Business Definition |
| --- | --- | --- | --- | --- | --- |
| `date_key` | INTEGER | PK | NO | `YYYYMMDD` | Surrogate date key |
| `date` | TEXT | UK | NO | ISO `YYYY-MM-DD` | Calendar date |
| `year` | INTEGER | — | NO | `2022`–`2026` | Calendar year |
| `quarter` | INTEGER | — | NO | `1`–`4` | Calendar quarter |
| `month` | INTEGER | — | NO | `1`–`12` | Calendar month number |
| `year_month` | TEXT | — | NO | `YYYY-MM` | Year-month label |
| `month_name` | TEXT | — | NO | `January`–`December` | Full month name |
| `day` | INTEGER | — | NO | `1`–`31` | Day of month |
| `day_of_week` | INTEGER | — | NO | `0` (Mon)–`6` (Sun) | ISO-style day index |
| `day_name` | TEXT | — | NO | `Monday`–`Sunday` | Day name |
| `is_weekend` | INTEGER | — | NO | `0`, `1` | `1` if Saturday/Sunday |
| `is_weekday` | INTEGER | — | NO | `0`, `1` | `1` if Monday–Friday |
| `fiscal_year` | TEXT | — | NO | `FY2021-22`–`FY2026-27` | Indian financial year (Apr–Mar) |

### 1.3 `fact_nav`
- **Grain:** 1 row per `(fund_key, date_key)` (`46,000` rows = 40 schemes × 1,150 business days)
- **Source:** `data/raw/02_nav_history.csv` → `data/processed/clean_nav_history.csv`

| Column | Type | Key | Nullable | Units / Allowed Values | Business Definition | Cleaning / Transformation |
| --- | --- | --- | --- | --- | --- | --- |
| `nav_id` | INTEGER | PK | NO | Auto-increment | Surrogate row ID | Generated on DB load |
| `fund_key` | INTEGER | FK (`dim_fund`), UK1 | NO | Integer | Scheme dimension reference | Mapped from `amfi_code` |
| `date_key` | INTEGER | FK (`dim_date`), UK1 | NO | `YYYYMMDD` | Date dimension reference | Derived from ISO `date` |
| `amfi_code` | TEXT | — | NO | 6-digit string | Natural traceability key | Normalized string |
| `nav` | REAL | — | NO | INR per unit (`> 0`) | Net Asset Value | Numeric coercion; `CHECK (nav > 0)` |
| `daily_return_pct` | REAL | — | YES | Percentage (`%`) | Day-over-day NAV return | `(nav / lag(nav) - 1) * 100` within scheme; NULL on first row |
| `is_imputed` | INTEGER | — | NO | `0` (observed), `1` (imputed) | Forward-fill flag | `0` for all 46,000 rows (0 business-day gaps) |

### 1.4 `fact_transactions`
- **Grain:** 1 row per investor transaction (`32,778` rows)
- **Source:** `data/raw/08_investor_transactions.csv` → `data/processed/clean_investor_transactions.csv`

| Column | Type | Key | Nullable | Units / Allowed Values | Business Definition | Cleaning / Transformation |
| --- | --- | --- | --- | --- | --- | --- |
| `tx_id` | TEXT | PK | NO | `TXN000001`..`TXN032778` | Deterministic transaction ID | Assigned after sorting |
| `fund_key` | INTEGER | FK (`dim_fund`) | NO | Integer | Scheme dimension reference | Mapped from `amfi_code` |
| `date_key` | INTEGER | FK (`dim_date`) | NO | `YYYYMMDD` | Transaction date reference | Derived from ISO `transaction_date` |
| `investor_id` | TEXT | — | NO | `INV000001`..`INV005000` | Anonymized investor ID | Trimmed string |
| `amfi_code` | TEXT | — | NO | 6-digit string | Natural traceability key | Normalized string |
| `transaction_type` | TEXT | — | NO | `SIP`, `Lumpsum`, `Redemption` | Standardized transaction type | Explicit mapping; unknowns rejected |
| `amount_inr` | REAL | — | NO | INR (`> 0`) | Transaction amount | Numeric coercion; `CHECK (amount_inr > 0)` |
| `state` | TEXT | — | NO | 12 Indian states | Investor state | Trimmed string |
| `city` | TEXT | — | NO | 24 cities | Investor city | Trimmed string |
| `city_tier` | TEXT | — | NO | `T30`, `B30` | AMFI city classification | Checked enum |
| `age_group` | TEXT | — | NO | `18-25`, `26-35`, `36-45`, `46-55`, `56+` | Investor age bracket | Trimmed string |
| `gender` | TEXT | — | NO | `Male`, `Female` | Investor gender | Trimmed string |
| `annual_income_lakh` | REAL | — | YES | INR Lakh | Reported annual income | Numeric coercion |
| `payment_mode` | TEXT | — | NO | `UPI`, `Net Banking`, `Mandate`, `Cheque` | Payment channel | Trimmed string |
| `kyc_status` | TEXT | — | NO | `Verified`, `Pending` | Investor KYC state | Explicit enum check; unknowns rejected |

### 1.5 `fact_performance`
- **Grain:** 1 row per scheme performance snapshot (`40` rows)
- **Source:** `data/raw/07_scheme_performance.csv` → `data/processed/clean_scheme_performance.csv`

| Column | Type | Key | Nullable | Units / Allowed Values | Business Definition | Cleaning / Transformation |
| --- | --- | --- | --- | --- | --- | --- |
| `perf_id` | INTEGER | PK | NO | Auto-increment | Surrogate row ID | Generated on DB load |
| `fund_key` | INTEGER | FK (`dim_fund`), UK | NO | Integer | Scheme dimension reference | Mapped from `amfi_code` |
| `amfi_code` | TEXT | UK | NO | 6-digit string | Natural key | Normalized string |
| `return_1yr_pct` | REAL | — | YES | `%` | 1-year absolute return | Numeric coercion |
| `return_3yr_pct` | REAL | — | YES | `%` CAGR | 3-year annualized return | Numeric coercion |
| `return_5yr_pct` | REAL | — | YES | `%` CAGR | 5-year annualized return | Numeric coercion |
| `benchmark_3yr_pct` | REAL | — | YES | `%` CAGR | Benchmark 3-year return | Numeric coercion |
| `alpha` | REAL | — | YES | Percentage points | Excess return vs benchmark | Numeric coercion |
| `beta` | REAL | — | YES | Ratio | Market sensitivity | Numeric coercion; 3×IQR flagged |
| `sharpe_ratio` | REAL | — | YES | Ratio | Risk-adjusted excess return | Numeric coercion; negative check |
| `sortino_ratio` | REAL | — | YES | Ratio | Downside-risk-adjusted return | Numeric coercion; 3×IQR flagged |
| `std_dev_ann_pct` | REAL | — | YES | `%` | Annualized return volatility | Numeric coercion |
| `max_drawdown_pct` | REAL | — | YES | `%` (negative) | Worst peak-to-trough decline | Numeric coercion |
| `aum_crore` | REAL | — | NO | INR crore (`> 0`) | Scheme-level AUM | Numeric coercion; `CHECK (aum_crore > 0)` |
| `expense_ratio_pct` | REAL | — | NO | Percentage points (`%`) | Annual expense ratio | Checked vs `0.1%–2.5%` range |
| `morningstar_rating` | INTEGER | — | YES | `1`–`5` | Scheme star rating | Checked `BETWEEN 1 AND 5` |
| `risk_grade` | TEXT | — | NO | 5 SEBI risk labels | Risk classification | Matches `dim_fund.risk_category` 100% |
| `expense_ratio_status` | TEXT | — | NO | `ok`, `out_of_range` | Fee validation flag | Derived in Day 2 (`0.1%–2.5%`) |
| `sharpe_status` | TEXT | — | NO | `ok`, `negative` | Sharpe validation flag | Derived in Day 2 |
| `is_statistical_outlier` | INTEGER | — | NO | `0`, `1` | Non-destructive 3×IQR flag | Flags outliers without deletion |

### 1.6 `fact_aum`
- **Grain:** 1 row per `(date_key, fund_house)` (`90` rows = 9 periodic snapshots × 10 fund houses)
- **Source:** `data/raw/03_aum_by_fund_house.csv` → `data/processed/clean_aum_by_fund_house.csv`
- **Caveat:** Snapshots are **semi-annual in 2022–2023 plus select quarters in 2024–2025** (`2022-03-31`, `2022-09-30`, `2023-03-31`, `2023-09-30`, `2024-03-31`, `2024-09-30`, `2024-12-31`, `2025-03-31`, `2025-12-31`).

| Column | Type | Key | Nullable | Units / Allowed Values | Business Definition |
| --- | --- | --- | --- | --- | --- |
| `aum_id` | INTEGER | PK | NO | Auto-increment | Surrogate row ID |
| `date_key` | INTEGER | FK (`dim_date`), UK1 | NO | `YYYYMMDD` | Reporting snapshot date |
| `fund_house` | TEXT | UK1 | NO | 10 AMC names | Fund house name (matches `dim_fund.fund_house`) |
| `aum_lakh_crore` | REAL | — | NO | INR lakh crore (`> 0`) | AMC total AUM (lakh crore) |
| `aum_crore` | REAL | — | NO | INR crore (`> 0`) | AMC total AUM (crore); verified `= aum_lakh_crore × 100,000` |
| `num_schemes` | INTEGER | — | NO | Integer (`> 0`) | Total schemes managed by the AMC |

### 1.7 `fact_sip_industry` (Auxiliary Supporting Table)
- **Grain:** 1 row per calendar month (`48` rows: `2022-01` to `2025-12`)
- **Source:** `data/raw/04_monthly_sip_inflows.csv` → `data/processed/clean_monthly_sip_inflows.csv`

| Column | Type | Key | Nullable | Units / Allowed Values | Business Definition |
| --- | --- | --- | --- | --- | --- |
| `date_key` | INTEGER | PK, FK (`dim_date`) | NO | `YYYYMM01` | Month start date key |
| `month` | TEXT | UK | NO | `YYYY-MM` | Reporting month |
| `sip_inflow_crore` | REAL | — | NO | INR crore (`> 0`) | Monthly industry SIP inflow |
| `active_sip_accounts_crore` | REAL | — | NO | Crore accounts (`> 0`) | Active contributing SIP accounts |
| `new_sip_accounts_lakh` | REAL | — | NO | Lakh accounts (`> 0`) | New SIP registrations |
| `sip_aum_lakh_crore` | REAL | — | NO | INR lakh crore (`> 0`) | Total industry SIP AUM |
| `yoy_growth_pct` | REAL | — | YES | `%` (NULL for 2022) | Source YoY inflow growth |
| `yoy_growth_pct_computed` | REAL | — | YES | `%` (NULL for 2022) | Recomputed `pct_change(12) * 100` check |

---

## Part 2: Additional Cleaned Source Datasets (`data/processed/`, Not Loaded into Core Star Schema)

| Cleaned CSV | Source File | Rows | Key Columns & Units | Notes |
| --- | --- | ---: | --- | --- |
| `clean_category_inflows.csv` | `05_category_inflows.csv` | 144 | `month` (`YYYY-MM`), `category`, `net_inflow_crore` (INR cr; negatives = net outflows), `month_date` | FY 2024–25 (`12 × 12`) |
| `clean_industry_folio_count.csv` | `06_industry_folio_count.csv` | 21 | `month`, `total/equity/debt/hybrid/others_folios_crore`, `month_date` | Component sum matches total within `0.01` cr |
| `clean_portfolio_holdings.csv` | `09_portfolio_holdings.csv` | 322 | `amfi_code`, `stock_symbol`, `stock_name`, `sector`, `weight_pct`, `market_value_cr`, `current_price_inr`, `portfolio_date` | 34 Equity schemes only (`2025-12-31`); weights sum `99.98%–100.02%` |
| `clean_benchmark_indices.csv` | `10_benchmark_indices.csv` | 8,050 | `date`, `index_name` (7 indices), `close_value`, `daily_return_pct` | `1,150` business days × `7` indices |
| `clean_live_nav.csv` | `data/raw/live_nav/*.csv` (6 verified MFAPI schemes) | 25,992 | `amfi_code`, `scheme_name`, `fund_house`, `scheme_category`, `date`, `nav`, `is_imputed`, `daily_return_pct` | 1 row quarantined in `rejected_live_nav.csv` (Axis `112277`, `2013-04-07`, Sunday `nav=0.0`) |
