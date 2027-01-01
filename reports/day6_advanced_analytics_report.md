# D6 Advanced Analytics Report

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform (Rubric `D6`: 10%)  
**Date:** 2026-12-31  
**Git Status:** No commits or pushes performed. All D1–D5 deliverables remain unchanged.

---

## 1. Executive Summary
This report consolidates the three D6 Advanced Analytics components:
1. **Historical Simulation VaR & CVaR** (`95%` and `99%` daily tail risk) across all **40 eligible schemes** (`1,149` trading returns each, `2022-01-03` to `2026-05-29`).
2. **Investor Cohort & Cross-Sectional Segmentation** across **5,000 unique investors** and **32,778 transactions** (`2024-01-01` to `2025-05-30`), strictly separating investor-level and transaction-level metrics.
3. **Rule-Based Mutual Fund Recommendation Engine** across **3 investor profiles** (`Conservative`, `Balanced`, `Growth-oriented`) scored strictly inside `(category, plan)` peer groups using the **revised Day 3 scorecard** (Alpha excluded).

---

## 2. Data Sources & Limitations
- **Capstone SQLite DB (`database/bluestock_mf.db`, read-only):** `dim_fund` (40), `dim_date` (1,612), `fact_nav` (46,000 observed rows, `is_imputed = 0`), `fact_transactions` (32,778 rows).
- **Day 3 Revised Scorecard:** `fund_scorecard_revised.csv` (Alpha excluded; `0/40` regressions significant vs. synthetic PRI-scale `NIFTY100`, `max R² = 0.0028`).
- **Source Separation:** Live MFAPI NAVs (`data/raw/live_nav/`, `data/processed/clean_live_nav.csv`) are **NOT** mixed into capstone risk/recommendation outputs.
- **Synthetic Data Note:** Capstone NAV series and investor transactions are educational simulated datasets; outputs must not be used as real-world investment advice.

---

## 3. Risk Analytics Methodology & Findings (VaR & CVaR)
- **Quantile Convention:** Linear interpolation (`np.quantile(r, 1 - confidence, method='linear')`); positive loss `%` convention (`VaR = -q × 100`, `CVaR = -mean(r[r <= q]) × 100`). Minimum observation threshold: `250` trading returns (`40/40` eligible).
- **Highest Daily Tail Risk (Small Cap Equity):**
  - `118634` Nippon India Small Cap Regular: `VaR 95% = 2.54%`, `CVaR 95% = 3.23%`, `VaR 99% = 3.55%`, `CVaR 99% = 4.24%`
  - `101207` ABSL Small Cap Regular: `VaR 95% = 2.60%`, `CVaR 95% = 3.25%`, `VaR 99% = 3.71%`, `CVaR 99% = 4.21%`
  - `119599` SBI Small Cap Direct: `VaR 95% = 2.69%`, `CVaR 95% = 3.24%`, `VaR 99% = 3.61%`, `CVaR 99% = 4.00%`
- **Lowest Daily Tail Risk (Liquid Debt):**
  - `120507` ICICI Pru Liquid Regular: `VaR 95% = 0.02%`, `CVaR 95% = 0.04%`, `VaR 99% = 0.05%`, `CVaR 99% = 0.06%`
  - `120844` Kotak Liquid Regular: `VaR 95% = 0.03%`, `CVaR 95% = 0.04%`, `VaR 99% = 0.05%`, `CVaR 99% = 0.06%`
  - `101208` ABSL Liquid Regular: `VaR 95% = 0.03%`, `CVaR 95% = 0.04%`, `VaR 99% = 0.05%`, `CVaR 99% = 0.06%`
- Full report: [reports/var_cvar_analysis.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/var_cvar_analysis.md) | Data: [data/processed/var_cvar_results.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/data/processed/var_cvar_results.csv).

---

## 4. Investor Cohort Methodology & Findings
- **Schema Check:** No explicit `acquisition_date` exists; therefore primary analysis uses cross-sectional segmentation (`age_group`, `city_tier`, `state`, `gender`), and `first_observed_month` is flagged as **left-censored at `2024-01`** (`1,577 / 5,000` investors appear in month 1).
- **Key Findings (`n = 5,000` unique investors, `32,778` tx, `0` missing/duplicate rows):**
  - **Age groups:** `26–35` (`2,033` / `40.7%`) and `36–45` (`1,237` / `24.7%`) lead participation. SIP participation is consistently high (`93.8%–95.8%`); median SIP ranges narrowly from `Rs. 5,020` (`18–25`) to `Rs. 5,420.50` (`56+`).
  - **City tiers:** `T30` (`3,335` / `66.7%`, avg SIP `Rs. 11,044`) vs `B30` (`1,665` / `33.3%`, avg SIP `Rs. 10,967`, median `Rs. 5,264` slightly higher than T30 `Rs. 5,071`).
  - **Data-quality warning on `kyc_status`:** Transaction-level KYC verified share is **`92.0%`**, whereas investor-level `max(is_kyc_verified)` yields **`98.8%–99.8%`** because synthetic transactions independently toggle `Pending` vs `Verified` within the same `investor_id`.
- Full report: [reports/investor_cohort_analysis.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/investor_cohort_analysis.md).

---

## 5. Recommendation Engine Methodology & Profile Results
- **Educational rule-based model** built on `fund_scorecard_revised.csv` (**Alpha excluded**) + `var_cvar_results.csv`, normalized via average-tie percentile rank strictly within **`(category, plan)`** peer groups (`Equity | Regular`: 26, `Equity | Direct`: 8, `Debt | Regular`: 6).
- **Weights (`sum = 100%`):**
  - **Conservative:** `10%` 3Y CAGR, `15%` Sharpe, `20%` Vol, `15%` Max DD, `10%` VaR 95%, `15%` CVaR 95%, `15%` Expense Ratio.
  - **Balanced:** `25%` 3Y CAGR, `25%` Sharpe, `10%` Vol, `10%` Max DD, `5%` VaR 95%, `10%` CVaR 95%, `15%` Expense Ratio.
  - **Growth-oriented:** `35%` 3Y CAGR, `25%` Sharpe, `8%` Vol, `10%` Max DD, `4%` VaR 95%, `8%` CVaR 95%, `10%` Expense Ratio.
- **Top-Ranked Scheme per Profile & Peer Group:**

| Profile | `Equity \| Regular` (#1) | `Equity \| Direct` (#1) | `Debt \| Regular` (#1) |
| --- | --- | --- | --- |
| **Conservative** | `148567` Mirae Asset Large Cap (`83.85`) | `119552` SBI Bluechip Direct (`81.25`) | `120507` ICICI Pru Liquid (`92.50`) |
| **Balanced** | `148567` Mirae Asset Large Cap (`88.08`) | `120504` ICICI Pru Bluechip Direct (`76.25`) | `120507` ICICI Pru Liquid (`92.50`) |
| **Growth-oriented** | `148567` Mirae Asset Large Cap (`90.42`) | `120504` ICICI Pru Bluechip Direct (`81.75`) | `120507` ICICI Pru Liquid (`95.00`) |

- Full methodology & output: [reports/fund_recommendation_methodology.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/fund_recommendation_methodology.md) | [data/processed/fund_recommendations.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/data/processed/fund_recommendations.csv).

---

## 6. Visualisations (`reports/advanced_analytics/`, 300 DPI PNGs)
- `var_cvar_comparison_top15.png`
- `var_cvar_by_subcategory.png`
- `risk_return_cvar_scatter.png`
- `cohort_age_tier_summary.png`
- `cohort_monthly_activity.png`
- `cohort_state_kyc_overview.png`

---

## 7. Testing Results
- Full project test suite (`tests/test_day6_advanced_analytics.py` + D1–D4 tests): **`37 / 37` passed in `0.245s`**.
- All 3 D6 notebooks executed end-to-end with **0 errors**.

---

## 8. Limitations & Future Improvements
1. Historical VaR/CVaR relies on ~`12` tail observations at `99%` confidence; complement with parametric/Cornish-Fisher or live-market stress scenarios in production.
2. Add true `account_opened_date` in production CRM/RTA feeds to enable true acquisition cohort retention curves.
3. Expand recommendation universe to include `Debt | Direct` schemes and real-world TRI benchmarks before any commercial deployment.
