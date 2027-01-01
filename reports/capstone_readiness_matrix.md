# Capstone Final Readiness Matrix & Bonus Evaluation

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Evaluated:** 2026-12-31  
**Policy:** Deliverables are marked **COMPLETE**, **PARTIAL**, or **NOT STARTED** strictly on verified implemented functionality — never merely because a file exists.

---

## 1. Core Rubric Evaluation (D1–D7 = 100%)

| ID | Deliverable | Weight | Status | Existing Evidence / Files | Missing Components | Known Limitations | Recommended Next Action |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| **D1** | ETL pipeline script | 15% | **COMPLETE (PASS)** | `src/data_ingestion.py`, `src/live_nav_fetch.py`, `src/data_cleaning.py`, `tests/test_live_nav_fetch.py` (11/11), `reports/mfapi_scheme_correction_report.md` | None | Legacy capstone AMFI codes remain unmodified in raw CSVs; `dim_fund.live_mfapi_code` bridges the 6 verified schemes | Optionally unify scripts behind one CLI orchestrator |
| **D2** | SQLite database | 10% | **COMPLETE (PASS)** | `database/schema.sql`, `database/bluestock_mf.db`, `src/database_loader.py`, `sql/queries.sql` (10/10 verified), `docs/data_dictionary.md`, `tests/test_day2_pipeline.py` (8/8) | `fact_portfolio` intentionally kept as cleaned CSV (7 core/aux tables loaded, 0 FK violations) | `fact_aum` has no `dim_fund_house` FK; `sqlalchemy` requires Anaconda Python | Ready for submission |
| **D3** | EDA notebook | 15% | **COMPLETE (PASS w/ WARNING)** | `notebooks/EDA_Analysis.ipynb` (26 cells, 0 errors, 2 interactive Plotly), `src/eda_charts.py`, 17 PNGs in `reports/eda_charts/`, `reports/day4_eda_report.md`, `reports/day4_independent_audit.md` | None (`kaleido` absent; resolved with 300-DPI Matplotlib/Seaborn PNG exports) | Synthetic uniform state SIP (`CV = 7.12%`); single-stock holding up to `38.18%`; FY25 category inflows all positive | Ready for submission |
| **D4** | Performance metrics notebook & CSVs | 15% | **COMPLETE (PASS)** | `src/performance_analytics.py`, `notebooks/Performance_Analytics.ipynb` (executed), `fund_scorecard.csv`, `fund_scorecard_revised.csv`, `alpha_beta.csv`, `reports/scorecard_comparison.csv`, `reports/drawdown_summary.csv`, `reports/benchmark_comparison.png`, `tests/test_day3_analytics.py` (11/11) | None | 5Y CAGR `N/A` (4.40 yrs history); synthetic PRI-scale benchmarks yield `0/40` `p < 0.05` (Alpha excluded from revised score) | Ready for submission |
| **D5** | Interactive dashboard | 20% | **PARTIAL (WARNING)** | `dashboard/app.py` (Streamlit + Plotly, 4 pages + drill-through), `dashboard/data_loader.py`, `dashboard/export_static_pages.py`, 4 page PNGs, `reports/Dashboard.pdf` (1.78 MB), `docs/dashboard_data_model.md` | Native **Power BI `.pbix`** (`dashboard/bluestock_mf_dashboard.pbix`) — unavailable on macOS Apple Silicon | Interactive fallback works locally on Streamlit; Power BI Desktop requires Windows | Build `.pbix` on a Windows machine using `docs/dashboard_data_model.md` (1–2 hrs) if grader mandates `.pbix` |
| **D6** | Advanced analytics | 10% | **NOT STARTED** | None (`notebooks/05_advanced_analytics.ipynb` not yet created) | VaR (Historical/Parametric), cohort analysis (tenure vs SIP amount), fund recommender logic, executed notebook | Not part of Day 1–4 + Dashboard task | Prioritise next as Day 6 deliverable |
| **D7** | Final report & presentation | 15% | **NOT STARTED** | Technical markdown reports exist for Days 1–4 & Dashboard | Consolidated `reports/Final_Report.pdf` and `reports/Presentation.pptx` | Not yet drafted | Draft once D6 is complete, pulling verified numbers directly from Day 1–6 outputs |

**Weighted Core Progress:** **55% COMPLETE** (`D1 + D2 + D3 + D4`), **20% PARTIAL** (`D5` — functional interactive Streamlit + PDF + PNGs complete, native `.pbix` outstanding due to macOS platform constraint), **25% NOT STARTED** (`D6 + D7`).

---

## 2. Bonus Challenges Evaluation (Part I — NOT Started)

Do **not** start bonus challenges until `D6`, `D7`, and (if required) Windows `.pbix` for `D5` are complete.

| ID | Bonus Challenge (+10 marks each) | Difficulty | Est. Time | Project Value | Priority | Note |
| --- | --- | --- | --- | --- | --- | --- |
| **B2** | Streamlit web dashboard app | Low | 1–2 hrs (largely built!) | High | **#1** | `dashboard/app.py` already delivers the 4-page + drill-through interactive Streamlit app! Just polish/deploy to Streamlit Cloud after D6/D7 if desired. |
| **B3** | 5-year Monte Carlo NAV simulation | Low–Med | 2–3 hrs | High | **#2** | Natural extension of `src/performance_analytics.py` using existing returns/volatility; great interview visual. |
| **B4** | Markowitz Efficient Frontier | Medium | 3–4 hrs | High | **#3** | Strong quant story — **must** include caveat that synthetic capstone correlations are near zero (`-0.07`..`+0.07`). Better run on the 6 verified live MFAPI schemes! |
| **B1** | Scheduled weekday MFAPI ETL (8 PM) | Low–Med | 1–2 hrs | Medium | **#4** | `src/live_nav_fetch.py` already exists with strict validation; wrap in cron/GitHub Actions. |
| **B5** | Automated weekly HTML email report | Medium | 3–4 hrs | Low–Med | **#5** | Needs SMTP credentials/hosting; lowest ROI relative to D6/D7. |
