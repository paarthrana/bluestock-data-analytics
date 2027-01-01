# D7 Completion Report — Final Report & Presentation (15% Rubric Weight)

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Student:** Paarth Rana  
**Date:** 2026-12-31  
**D7 Status:** **COMPLETE (PASS)**  
**Git Status:** **No commits or pushes performed** (`HEAD` remains `e70f8fc`).

---

## 1. Files Created
- [reports/Final_Report.pdf](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/Final_Report.pdf) — **29-page A4 executive capstone report** (`~11.5 MB`)
- [reports/Presentation.pptx](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/Presentation.pptx) — **18-slide 16:9 widescreen presentation** (`~3.4 MB`, editable native OOXML PowerPoint with 10 embedded charts/screenshots)
- [src/build_final_report.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/build_final_report.py) — reproducible ReportLab generator
- [src/build_presentation.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/build_presentation.py) — reproducible `python-pptx` generator
- [reports/D7_completion_report.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/D7_completion_report.md) — this report

No existing D1–D6 deliverables, raw datasets, or reports were overwritten.

---

## 2. Report Page Count & Presentation Slide Count
- **`reports/Final_Report.pdf`:** **29 pages** (inside requested 25–35 page range; cover page + TOC + 13 sections covering every D1–D6 requirement + appendix with full 40-scheme revised scorecard table & references).
- **`reports/Presentation.pptx`:** **18 slides** (16:9 widescreen, standalone readable with embedded charts, screenshots, KPI cards, tables, and explicit caveats).

---

## 3. Data Sources Used (Verified Directly from Exported Files)
- **Capstone SQLite DB (`database/bluestock_mf.db`, read-only):** `dim_fund` (40), `dim_date` (1,612), `fact_nav` (46,000), `fact_transactions` (32,778), `fact_performance` (40), `fact_aum` (90), `fact_sip_industry` (48).
- **Cleaned CSVs (`data/processed/`):** `clean_category_inflows.csv` (144), `clean_industry_folio_count.csv` (21), `clean_portfolio_holdings.csv` (322), `clean_benchmark_indices.csv` (8,050), `var_cvar_results.csv` (40), `investor_cohort_summary.csv` (38), `investor_monthly_activity.csv` (17), `fund_recommendations.csv` (120).
- **Day 3 Scorecards & Diagnostics:** **`fund_scorecard_revised.csv` (primary, Alpha excluded)**, `reports/scorecard_comparison.csv`, `alpha_beta.csv` (OLS diagnostics retained), `reports/drawdown_summary.csv`.
- **Audit & Reconciliation JSONs:** `reports/day2_db_reconciliation.json`, `reports/day2_sql_query_results.json`, `reports/live_nav_fetch_report.json`, `reports/data_quality_summary.csv`.
- **Strict Separation Preserved:** Live MFAPI histories (`data/raw/live_nav/`, `clean_live_nav.csv`) are NOT mixed into capstone calculations; synthetic PRI-scale benchmarks are explicitly labelled throughout.

---

## 4. Key Findings Included
- **MFAPI Scheme Correction (D1):** All 6 legacy codes caught and remapped via `/mf/search` + ISINs (`119018`, `103504`, `108466`, `106235`, `112277`, `114458`); Axis `112277` Sunday zero NAV (`2013-04-07`) preserved raw and quarantined.
- **Database Integrity (D2):** 7/7 SQLite tables reconciled 100%, 0 FK violations, 10/10 SQL queries verified.
- **Industry Milestones (D3/EDA):** SBI MF `Rs. 12.50L cr` AUM (Mar & Dec 2025), SIP peak `Rs. 31,002 cr` (Dec 2025, `+169.18%`), folios `13.26 → 26.12 cr` (`+96.98%`), top-10 AMC AUM `+103.04%` (`Rs. 30.90L → 62.74L cr`).
- **Alpha Exclusion & Revised Scorecard (D4):** `0/40` OLS regressions significant (`max R² = 0.002793`); top revised fund `148567` Mirae Asset Large Cap (`86.56`); `26/40` schemes shifted rank when excluding Alpha; `5Y CAGR = N/A`.
- **Dashboard (D5):** 4-page + NAV drill-through interactive Streamlit/Plotly app (`10` slicers, `Dashboard.pdf` + 4 PNGs); native Power BI `.pbix` explicitly disclosed as outstanding on macOS M4.
- **Advanced Analytics (D6):** Daily `CVaR 99%` spans `0.06%` (Liquid) to `4.24%` (Small Cap); investor cohorts (`n = 5,000` unique, left-censored `2024-01`, KYC tx `92.0%` vs inv `98.8%–99.8%`); peer-grouped rule-based recommender (`Alpha` excluded).

---

## 5. Visual Assets Embedded
- **EDA PNGs:** `01_nav_trends_large_cap.png`, `02_nav_trends_mid_small_other.png`, `03_nav_trends_debt.png`, `04_annual_scheme_returns_by_year.png`, `05_aum_grouped_bar_by_fund_house.png`, `06_aum_top_amc_growth_pct.png`, `07_monthly_sip_inflows_timeseries.png`, `08_sip_accounts_and_aum_dual.png`, `09_category_inflow_heatmap.png`, `10_investor_age_distribution_pie.png`, `11_sip_amount_boxplot_by_age.png`, `12_investor_gender_distribution.png`, `13_sip_amount_by_state_barh.png`, `14_city_tier_distribution_pie.png`, `15_industry_folio_growth.png`, `16_nav_return_correlation_heatmap.png`, `17_sector_allocation_donut.png`.
- **Performance & Dashboard PNGs:** `daily_return_distribution.png`, `benchmark_comparison.png`, `dashboard_page_1_industry_overview.png` .. `dashboard_page_4_sip_market_trends.png`.
- **Advanced Analytics PNGs:** `var_cvar_comparison_top15.png`, `var_cvar_by_subcategory.png`, `risk_return_cvar_scatter.png`, `cohort_age_tier_summary.png`, `cohort_monthly_activity.png`, `cohort_state_kyc_overview.png`.

---

## 6. Verification Performed
- `%PDF-` header & exact page count check (`29` pages).
- OOXML zip structure check for `Presentation.pptx` (`18` slides, `10` embedded media images).
- Visual inspection of rendered pages via `read_file` — caught & fixed Table 7.2 `"Direction"` column wrap and Slide 18 PDF page count (`26 → 29`) so every figure matches verbatim.
- Verified prior test suite passes: **`37 / 37` tests in `0.245s`**.

---

## 7. Outstanding Limitations
1. **Native Power BI `.pbix` (`D5`):** `dashboard/bluestock_mf_dashboard.pbix` cannot be created/validated on macOS Apple Silicon; remains outstanding for Windows Power BI Desktop using `docs/dashboard_data_model.md`.
2. **Synthetic / PRI-scale data:** Capstone NAVs, benchmarks, demographics, and holdings (`max 38.18%` single-stock) are educational simulated datasets.
3. **5-Year CAGR & AUM cadence:** `5Y CAGR = N/A` (`4.40` yrs); `fact_aum` has `9` periodic snapshots.
4. **Left-censored cohorts & KYC toggle:** No true `acquisition_date`; KYC toggles across synthetic rows of the same `investor_id`.
5. **Minor dependency pin note:** `reportlab 5.2.0` declares `pillow>=13` while `streamlit 1.51.0` declares `pillow<13`; `pillow 12.3.0` is currently installed and generated both `Final_Report.pdf` and `Dashboard.pdf` cleanly.

---

## 8. Final Capstone Readiness Table

| ID | Deliverable | Weight | Status | Basis |
| --- | --- | ---: | --- | --- |
| **D1** | ETL Pipeline | 15% | **COMPLETE (PASS)** | Ingestion, cleaning, verified live MFAPI client (6/6), 11/11 tests |
| **D2** | SQLite Database | 10% | **COMPLETE (PASS)** | 7-table star schema, 0 FK violations, 100% reconciled, 10 SQL queries, 8/8 tests |
| **D3** | EDA | 15% | **COMPLETE (PASS w/ WARN)** | Executed notebook (26 cells, 0 errors), 17 PNGs, 2 Plotly, audited |
| **D4** | Performance Analytics | 15% | **COMPLETE (PASS)** | Executed notebook, CAGR/Sharpe/Sortino/OLS/DD/TE, revised Alpha-excluded scorecard, 11/11 tests |
| **D5** | Interactive Dashboard | 20% | **PARTIAL (WARNING)** | Interactive 4-page + drill-through Streamlit app, 10 slicers, 4 PNGs, `Dashboard.pdf`; **native `.pbix` outstanding** |
| **D6** | Advanced Analytics | 10% | **COMPLETE (PASS)** | Historical VaR/CVaR, cohort segmentation, peer-grouped recommender, 3 executed notebooks, 7/7 tests |
| **D7** | Final Report & Presentation | 15% | **COMPLETE (PASS)** | 29-page `Final_Report.pdf`, 18-slide `Presentation.pptx`, `D7_completion_report.md` |

**Overall Weighted Readiness:** **80% COMPLETE (D1–D4, D6, D7) + 20% PARTIAL (D5 — Streamlit + PDF + PNGs complete, native `.pbix` pending Windows Power BI Desktop).**  
**Bonus Challenges:** None started.  
**Git Status:** Uncommitted / unpushed pending user review.
