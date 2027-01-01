# Day 2 Independent Read-Only Audit Report

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Audit Date:** 2026-12-31  
**Audit Mode:** Strictly read-only (`sqlite3` opened via `file:database/bluestock_mf.db?mode=ro` + `PRAGMA query_only = ON`). No existing files, database tables, reports, or Git history were modified. No commits or pushes performed.

**Inspected Artifacts:**
1. `database/bluestock_mf.db`
2. `database/schema.sql`
3. `sql/queries.sql`
4. `reports/day2_db_reconciliation.json`
5. `reports/day2_sql_query_results.json`
6. `reports/day2_completion_report.md`  
*(Cross-checked read-only against `data/raw/03_aum_by_fund_house.csv` and `data/processed/clean_*.csv` for overlap/lineage verification.)*

---

## Executive Scorecard

| # | Audit Check | Verdict | Summary |
| --- | --- | --- | --- |
| 1 | `fact_nav` duplicates at intended grain (`fund_key, date_key`) | **PASS** | `0` duplicate pairs across `46,000` rows (`40 × 1,150`); `0` invalid/null NAVs; `daily_return_pct` matches SQL `LAG()` (`max diff = 0.0`) |
| 2 | Historical NAV vs. live MFAPI NAV overlap & separation | **WARNING** | Properly separated (live MFAPI not loaded into `fact_nav`), **but** `1,082` overlapping trading days show large NAV divergences across the 6 bridged schemes, and `clean_live_nav.csv` lacks an explicit `data_source` column |
| 3 | Primary keys, foreign keys & relational design | **WARNING** | `0` FK violations, valid PKs/CHECKs/UNIQUEs and `0` denormalization drift; minor caveats: `fact_aum` has no `dim_fund_house` FK, and `amfi_code`/`expense_ratio_pct`/`risk_grade` are duplicated in fact tables |
| 4 | `fact_aum` 9 snapshots without invented monthly data | **PASS** | Exact 1:1 match with `03_aum_by_fund_house.csv` (`9` dates × `10` AMCs = `90` rows); `0` interpolated months; `0` unit mismatches |
| 5 | SIP YoY calculation & baseline NULL handling | **PASS** | `12` baseline NULLs (`2022-01..2022-12`) in both source & computed fields; `0` NULLs in `2023-01..2025-12`; `max |src - sql_yoy| = 0.0` |
| 6 | Accuracy of the 10 analytical SQL queries | **WARNING** | All 10 execute cleanly and reconcile to exact totals (`0` SQL bugs); **interpretive caveats** on Q2 (cross-scheme NAV average), Q6 (9 periodic snapshots vs consecutive months), and Q5 (`Kotak Liquid Fund` Sharpe `6.18`) |
| 7 | `fact_sip_industry` grain & double-counting check | **PASS** | Explicit monthly grain (`48` distinct months, all anchored to day `01`); distinct macro industry scope vs `fact_transactions` and `fact_aum` (caveat: do not join unaggregated) |
| 8 | Reconciliation & completion report traceability | **WARNING** | `reports/day2_db_reconciliation.json` matches DB 100%; minor doc gap: `day2_completion_report.md` Section 9 omits literal commit hash `e70f8fc` (written prior to commit) |

**Overall Verdict:** **PASS with WARNINGs (0 FAILs, 4 PASS, 4 WARNING).** The Day 2 database and SQL pipeline are technically sound, reproducible, and free of corruption or fabricated data. The warnings highlight legitimate modeling, source-data, and analytical-interpretation caveats to carry into Day 3+.

---

## Detailed Audit Findings

### 1. `fact_nav` Grain & Duplicate Verification — **PASS**
- Row count: **`46,000`** (`40` distinct `fund_key` × `1,150` distinct `date_key`), range `2022-01-03` to `2026-05-29`.
- Duplicate `(fund_key, date_key)`: **`0`** (enforced by `UNIQUE (fund_key, date_key)`).
- Duplicate `(amfi_code, date_key)`: **`0`**.
- `amfi_code` mismatch vs `dim_fund`: **`0`**.
- Invalid `nav IS NULL OR nav <= 0`: **`0`** (enforced by `CHECK (nav > 0)`).
- `is_imputed` distribution: **`[(0, 46000)]`** (`0` imputed rows).
- `daily_return_pct` verification: `40` NULL rows (exactly 1 per scheme on its first date); across all `45,960` subsequent rows, `max |daily_return_pct - SQL LAG()| = 0.0`.

### 2. Historical NAV (`fact_nav`) vs. Live MFAPI NAV (`clean_live_nav.csv`) Overlap — **WARNING**
- **Separation verified (Good):** Live MFAPI NAV data is **not** loaded into `database/bluestock_mf.db` (`live_nav in SQLite DB?: False`). Zero mixing or duplicate counting occurs inside `fact_nav`.
- **Direct code overlap:** `0` direct matches between `clean_nav_history.csv.amfi_code` and `clean_live_nav.csv.amfi_code` (legacy vs. verified codes).
- **Bridge overlap (`dim_fund.live_mfapi_code`):** When joined via the 6 unique verified mappings (`103504`, `106235`, `108466`, `112277`, `114458`, `119018`), **all 6 schemes overlap across `1,082` trading days** (`2022-01-03`..`2026-05-29`) with **material price differences** between the capstone simulated/anchored series and live MFAPI reality:

| Capstone `amfi_code` | Verified `live_mfapi_code` | Hist Rows | Live Rows | Overlap Days | Mean Abs NAV Diff (₹) | Max Abs NAV Diff (₹) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `118632` | `106235` | 1,150 | 4,767 | 1,082 | 7.02 | 27.40 |
| `119092` | `112277` | 1,150 | 4,188 | 1,082 | 6.21 | 15.60 |
| `119551` | `103504` | 1,150 | 5,094 | 1,082 | 11.25 | 60.76 |
| `120503` | `108466` | 1,150 | 4,572 | 1,082 | 6.66 | 20.06 |
| `120841` | `114458` | 1,150 | 3,930 | 1,082 | 119.82 | 211.83 |
| `125497` | `119018` | 1,150 | 3,441 | 1,082 | 226.10 | 568.12 |

- **Why WARNING:** (1) Anyone joining `clean_live_nav.csv` to `fact_nav` must recognize the capstone series is **anchored/simulated** rather than verbatim live MFAPI history; (2) `clean_live_nav.csv` renames `scheme_code` → `amfi_code` and lacks an explicit `data_source` column (`'capstone_csv'` vs `'mfapi_live'`). Add a source flag before ever loading live data into SQLite.

### 3. Primary Keys, Foreign Keys & Logical Schema Integrity — **WARNING**
- `PRAGMA foreign_key_check`: **`[]` (0 violations)**.
- Table PK/FK inventory verified from SQLite metadata:
  - `dim_fund`: PK `fund_key` (`40` rows), `amfi_code` UNIQUE, `live_mfapi_code` unique across `6` non-null rows (`0` dups).
  - `dim_date`: PK `date_key` (`1,612` rows), `0` mismatches vs `strftime('%Y%m%d', date)`.
  - `fact_nav`: PK `nav_id`, 2 FKs (`dim_fund`, `dim_date`).
  - `fact_transactions`: PK `tx_id`, 2 FKs (`dim_fund`, `dim_date`); **`0` duplicate business rows** even excluding `tx_id`.
  - `fact_performance`: PK `perf_id`, 1 FK (`dim_fund`, UNIQUE 1:1).
  - `fact_aum`: PK `aum_id`, 1 FK (`dim_date`).
  - `fact_sip_industry`: PK `date_key`, 1 FK (`dim_date`).
- Cross-table consistency verified: **`0` mismatches** on `amfi_code` (`fact_nav`, `fact_transactions`, `fact_performance` vs `dim_fund`), `0` mismatches on `risk_grade` vs `risk_category`, `0` mismatches on `expense_ratio_pct`, and `0` `fact_aum.fund_house` values absent from `dim_fund`.
- **Why WARNING (Minor Modeling Caveats):**
  1. `fact_aum` has no foreign key to a `dim_fund_house` dimension — referential integrity on `fund_house` relies on load validation rather than a DB constraint.
  2. `amfi_code`, `expense_ratio_pct`, and `risk_grade` are replicated on fact tables without composite FKs, creating theoretical update-anomaly risk if `dim_fund` is updated independently in future increments.

### 4. `fact_aum` Snapshot Integrity — **PASS**
- Total snapshot dates: **`9`** (`2022-03-31`, `2022-09-30`, `2023-03-31`, `2023-09-30`, `2024-03-31`, `2024-09-30`, `2024-12-31`, `2025-03-31`, `2025-12-31`), **`10` AMCs per date** = **`90` rows**.
- Exact date set match against `data/raw/03_aum_by_fund_house.csv`: **`True`** (no fabricated or interpolated months).
- Unit consistency (`|aum_lakh_crore × 100,000 - aum_crore| > 1`): **`0` rows**.
- Note: Total AMC AUM ranges from **`₹30.18 lakh cr`** (`2022-03-31`) to **`₹62.74 lakh cr`** (`2025-12-31`).

### 5. SIP YoY Calculation & Baseline NULL Handling — **PASS**
- Total rows: **`48`** (`2022-01`..`2025-12`), `0` gaps.
- Baseline `2022-01`..`2022-12`: **`12` NULLs** in source `yoy_growth_pct` and **`12` NULLs** in `yoy_growth_pct_computed` (and `sql_computed_yoy_growth_pct` via `LAG(12)`).
- Post-baseline `2023-01`..`2025-12`: **`0` NULLs** across `36` months.
- Exact formula agreement: **`max |yoy_growth_pct - yoy_growth_pct_computed| = 0.0`**, **`max |yoy_growth_pct - SQL LAG(12)| = 0.0`**.

### 6. Ten Analytical SQL Queries Accuracy — **WARNING**
All `10 / 10` queries in `sql/queries.sql` execute cleanly, match `reports/day2_sql_query_results.json` (`Q1`..`Q10`), and pass exact reconciliation checks:
- **Q1 (`5` rows):** Correctly uses scheme-level `fact_performance.aum_crore` (`Mirae Asset Emerging Bluechip` #1 at `₹49,046 cr`).
- **Q2 (`53` rows):** Observation sum = **`46,000`** (`exact match`). **Caveat (WARNING):** Arithmetic average across 40 schemes mixes heterogeneous NAV price scales (`₹26.14` to `₹3,202.08` in Jan 2022). Properly commented in SQL, but not suitable as a return proxy.
- **Q3 (`48` rows):** Accurate `LAG(12)` YoY growth with clean 2022 baseline NULLs (`max diff = 0.0`).
- **Q4 (`12` rows):** Clean state-level aggregation (`Punjab` #1 by value, `₹315.78M`).
- **Q5 (`14` rows):** Exact boundary check (`expense_ratio_pct = 1.0` has **`0`** rows); split is **`8 Direct, 6 Regular`**. **Caveat:** `Kotak Liquid Fund` has `sharpe_ratio = 6.18` (valid low-volatility denominator effect; already flagged).
- **Q6 (`9` rows):** Accurately returns the 9 actual periodic AMC snapshots without inventing months. **Caveat (WARNING):** Named "Monthly AUM Trends" to match assignment wording, though source granularity is semi-annual/quarterly periodic snapshots (clearly disclosed in SQL comment and reports).
- **Q7 (`10` rows):** Accurate top-10 3Y return ranking with alpha/Sharpe/max drawdown.
- **Q8 (`10` rows):** Accurate AMC scheme count, category/plan mix, avg fee, and tracked AUM.
- **Q9 (`3` rows):** Totals match DB exactly (**`32,778` tx**, **`₹3,521,580,430.00`**).
- **Q10 (`5` rows):** Scheme counts sum to **`40`**. Note: `risk_grade` averages are unweighted across schemes.

### 7. `fact_sip_industry` Grain & Double-Counting Check — **PASS**
- Grain: `48` rows, `48` distinct `month`, `48` distinct `date_key`, **`0` non-`01` day keys** (every row anchored cleanly to the 1st of its month).
- Scope separation verified empirically:
  - `2024-01` industry SIP inflow (`fact_sip_industry`): **`₹18,838.0 cr`** vs. `fact_transactions` sample of 5,000 investors: **`₹1.2635 cr`** (completely different scope — sample investor data is NOT aggregated into `fact_sip_industry`).
  - `2025-12` industry SIP AUM (`fact_sip_industry.sip_aum_lakh_crore`): **`₹15.90 lakh cr`** vs. `fact_aum` top-10 AMC total AUM: **`₹62.74 lakh cr`** (SIP AUM is a subset of total industry AUM — do not sum the two).
- **Guidance for Day 3+ / BI:** Never join `fact_sip_industry` directly to `fact_transactions` or `fact_aum` by `year_month` without pre-aggregating first, or monthly figures will repeat across child rows.

### 8. Report & Reconciliation Consistency — **WARNING**
- All 7 tables in `reports/day2_db_reconciliation.json` match live `COUNT(*)` values in `database/bluestock_mf.db` 100% (`dim_fund`: 40, `dim_date`: 1,612, `fact_nav`: 46,000, `fact_transactions`: 32,778, `fact_performance`: 40, `fact_aum`: 90, `fact_sip_industry`: 48; `foreign_key_violations: 0`).
- **Minor traceability gap (WARNING):** `reports/day2_completion_report.md` Section 9 states the commit will be created "immediately after finalizing this report" rather than listing the literal hash (`e70f8fc`), because it was written prior to the commit. No functional issue.

---

## Recommendations (Non-Blocking, For Day 3+)
1. Add a `data_source` column (`'capstone_csv'` vs `'mfapi_live'`) if live MFAPI NAV data is ever loaded alongside `fact_nav`.
2. In Day 3 EDA / Day 5 BI dashboard, use **normalized indexed returns** (base = 100) rather than Q2's raw cross-scheme average NAV for visual comparisons.
3. Explicitly label `fact_aum` visuals as *"9 Periodic AMC Snapshots (2022–2025)"* and pair them with `fact_sip_industry.sip_aum_lakh_crore` for continuous 48-month trend charts.
4. Keep `fact_sip_industry` in separate queries/tables in Power BI/Tableau (or relate through a `month` bridge table only to pre-aggregated summaries) to prevent fan-out double counting.
5. Optional: introduce `dim_fund_house` if adding AMC-level attributes in a future schema revision.
