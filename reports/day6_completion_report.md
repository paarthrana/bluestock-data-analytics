# D6 Completion Report — Advanced Analytics (10% Rubric Weight)

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Completed:** 2026-12-31  
**Status:** **PASS**  
**Git Status:** **No commits or pushes performed** (`HEAD` remains `e70f8fc`).

---

## 1. Files Created
- **Source modules:**
  - [src/risk_analytics.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/risk_analytics.py)
  - [src/investor_cohort_analysis.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/investor_cohort_analysis.py)
  - [src/fund_recommender.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/fund_recommender.py)
- **Executed notebooks:**
  - [notebooks/05_advanced_risk_analytics.ipynb](file:///Users/paarthrana/Desktop/bluestock-data-analytics/notebooks/05_advanced_risk_analytics.ipynb) (`1,047,950` bytes)
  - [notebooks/06_investor_cohort_analysis.ipynb](file:///Users/paarthrana/Desktop/bluestock-data-analytics/notebooks/06_investor_cohort_analysis.ipynb) (`1,143,923` bytes)
  - [notebooks/07_fund_recommendation_engine.ipynb](file:///Users/paarthrana/Desktop/bluestock-data-analytics/notebooks/07_fund_recommendation_engine.ipynb) (`16,012` bytes)
- **Processed CSV outputs:**
  - `data/processed/var_cvar_results.csv` (`40` rows)
  - `data/processed/investor_cohort_summary.csv` (`38` segment rows)
  - `data/processed/investor_monthly_activity.csv` (`17` monthly rows)
  - `data/processed/fund_recommendations.csv` (`120` rows = `40` schemes × `3` profiles)
- **Visualisations (`reports/advanced_analytics/`, 300 DPI PNGs):**
  - `var_cvar_comparison_top15.png`, `var_cvar_by_subcategory.png`, `risk_return_cvar_scatter.png`
  - `cohort_age_tier_summary.png`, `cohort_monthly_activity.png`, `cohort_state_kyc_overview.png`
- **Reports & docs:**
  - [reports/var_cvar_analysis.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/var_cvar_analysis.md)
  - [reports/investor_cohort_analysis.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/investor_cohort_analysis.md)
  - [reports/fund_recommendation_methodology.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/fund_recommendation_methodology.md)
  - [reports/day6_advanced_analytics_report.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/day6_advanced_analytics_report.md)
  - [reports/day6_completion_report.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/day6_completion_report.md)
- **Tests:**
  - [tests/test_day6_advanced_analytics.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/tests/test_day6_advanced_analytics.py)
- **Minimally updated:** [README.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/README.md) (added D6 status bullet; existing documentation undisturbed).

## 2. Data Sources & Scope
- `database/bluestock_mf.db` (read-only): **40 schemes**, **46,000 observed NAV rows** (`1,149` daily returns/fund, `2022-01-03`..`2026-05-29`, `0` imputed), **5,000 unique investors**, **32,778 transactions** (`2024-01-01`..`2025-05-30`).
- `fund_scorecard_revised.csv` (Day 3 revised, Alpha excluded).
- Live MFAPI NAV data strictly separated and **not** mixed.

## 3. Calculations Implemented
1. Historical simulation VaR & CVaR at `95%` & `99%` confidence (positive loss %, linear quantile convention, min `250` returns), annualised volatility, and max drawdown.
2. Investor deduplication (`investor_id`) + cross-sectional segmentation (`age_group`, `city_tier`, `state`, `gender`, left-censored `first_observed_month`) + monthly activity trend (`sip`/`lumpsum`/`redemption`, active investors, KYC %).
3. Rule-based educational fund recommender across `Conservative`, `Balanced`, and `Growth-oriented` profiles, Alpha strictly excluded, peer-grouped within `(category, plan)`.

## 4. Test & Notebook Execution Results
- **Syntax check (`py_compile`):** Passed across all 3 D6 modules + test file.
- **Full test suite (`unittest discover -s tests -v`):** **`37 / 37` passed in `0.245s`** (includes 7 new D6 tests verifying VaR/CVaR tail ordering, missing/insufficient-obs `NaN` handling, investor deduplication, `5,000`-investor/`32,778`-tx reconciliation, recommender weight sums & Alpha exclusion, missing-metric handling, and peer-group isolation).
- **Notebooks:** All 3 executed end-to-end via `jupyter nbconvert --to notebook --execute --inplace` with **0 errors**, reconciling exported CSV row counts verbatim.

## 5. Data-Quality Warnings & Unresolved Limitations
- **No true `acquisition_date`:** `first_observed_month` is left-censored at `2024-01` (`1,577 / 5,000` investors appear in month 1).
- **`kyc_status` variation:** Transaction-level KYC verified share is `92.0%`, while investor-level `max(is_kyc_verified)` yields `98.8%–99.8%` because synthetic rows toggle KYC independently within the same `investor_id`.
- **Small 99% VaR tail:** Only ~`12` daily observations fall in the `1%` tail per scheme (`1,149` days).
- **`Debt | Direct` absent:** Peer groups are `Equity | Regular` (26), `Equity | Direct` (8), `Debt | Regular` (6).
- **Synthetic educational datasets:** Capstone NAVs and investor transactions are simulated; not financial advice.

## 6. D1–D5 Preservation & Git Safety
- Original raw CSVs (`data/raw/`), live MFAPI CSVs, Day 2 SQLite DB/reports, Day 3 original & revised scorecards (verified unchanged), Day 4 EDA notebook/charts, and D5 dashboard deliverables remain untouched.
- **Bonus challenges:** Not started.
- **Git status:** `HEAD` at `e70f8fc`; no commits or pushes performed.
