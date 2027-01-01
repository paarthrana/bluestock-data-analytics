# Part A & C: Repository Discovery & Dashboard Platform Feasibility Report

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Date:** 2026-12-31  
**Machine:** MacBook Air M4 (macOS, Apple Silicon)  
**Git HEAD:** `e70f8fc` (`Day 2: Cleaned data + SQLite DB loaded`) — **no commits or pushes made.**

---

## 1. Repository & Existing Deliverables Inventory

- **Raw Data (`data/raw/`):** 10 canonical capstone CSVs (`01_fund_master.csv`–`10_benchmark_indices.csv`), 6 verified live MFAPI CSVs (`data/raw/live_nav/`), and 6 archived initial fetches (`data/raw/live_nav_audit_original/`). Untouched.
- **Processed Data (`data/processed/`):** 10 cleaned capstone CSVs + `clean_live_nav.csv` + `rejected_live_nav.csv`.
- **Database (`database/`):** `schema.sql` + `bluestock_mf.db` (**7 tables**: `dim_date` 1,612, `dim_fund` 40, `fact_aum` 90, `fact_nav` 46,000, `fact_performance` 40, `fact_sip_industry` 48, `fact_transactions` 32,778).
- **Day 1:** `src/data_ingestion.py`, `src/live_nav_fetch.py`, `reports/data_quality_summary.*`, `reports/amfi_validation_report.*`, `reports/fund_master_summary.*`, `reports/mfapi_scheme_correction_report.md`, `reports/mfapi_search_evidence.json`, `notebooks/01_day1_exploration.ipynb`, `tests/test_live_nav_fetch.py`.
- **Day 2:** `src/data_cleaning.py`, `src/database_loader.py`, `sql/queries.sql`, `docs/data_dictionary.md`, `reports/day2_*.md/json`, `tests/test_day2_pipeline.py`.
- **Day 3:** `src/performance_analytics.py`, `notebooks/Performance_Analytics.ipynb`, `fund_scorecard.csv` (original), `fund_scorecard_revised.csv` (Alpha excluded), `alpha_beta.csv`, `reports/scorecard_comparison.csv`, `reports/drawdown_summary.csv`, `reports/daily_return_stats.csv`, `reports/benchmark_comparison.png`, `reports/daily_return_distribution.png`, `reports/day3_performance_analytics_report.md`, `reports/archive_day3_original/`, `tests/test_day3_analytics.py`.
- **Day 4:** `src/eda_charts.py`, `notebooks/EDA_Analysis.ipynb`, 17 PNGs in `reports/eda_charts/`, `reports/eda_data_availability.md`, `reports/day4_eda_report.md`.

---

## 2. Dashboard Platform Feasibility Assessment (Part C)

| Platform | Installed Locally? | Can Create Genuine Native File Here? | Verdict |
| --- | --- | --- | --- |
| **Power BI Desktop (`.pbix`)** | **NO** (`powerbi` / `pbidesktop` not found; Microsoft ships Power BI Desktop for Windows only — not macOS Apple Silicon) | **NO** — cannot create or validate a genuine `.pbix` | **UNAVAILABLE** (do not fabricate `.pbix`) |
| **Tableau Desktop (`.twbx`)** | **NO** (`tableau` not found in `/Applications` or PATH) | **NO** | **UNAVAILABLE** |
| **Streamlit (`1.51.0`) + Plotly (`6.3.0`)** | **YES** (installed in `/opt/anaconda3/bin/python3`) | **YES** — fully interactive 4-page web app with slicers, tooltips, cross-filtering & drill-through | **RECOMMENDED SUPPLEMENTARY FALLBACK** |
| **PDF Export (`Pillow 12.0.0`)** | **YES** (no `kaleido`/`reportlab`/`weasyprint`) | **YES** — multi-page high-DPI `reports/Dashboard.pdf` rendered from the 4 publication-grade Matplotlib/Seaborn page exports | **AVAILABLE** |

### Recommended Route
1. **Build the interactive 4-page + NAV drill-through Streamlit + Plotly dashboard** at `dashboard/app.py` (using relative paths and `pathlib`, connecting read-only to `database/bluestock_mf.db` + validated processed CSVs).
2. **Generate 4 static 300-DPI dashboard page screenshots** (`reports/dashboard_page_1_industry_overview.png` through `dashboard_page_4_sip_market_trends.png`) and compile them into **`reports/Dashboard.pdf`** so stakeholders get immediate visual deliverables matching the exact 4-page layout.
3. **Leave `dashboard/bluestock_mf_dashboard.pbix` explicitly marked as OUTSTANDING** for completion on a Windows machine with Power BI Desktop (documented step-by-step data model + DAX/visual spec included in `docs/dashboard_data_model.md`).
