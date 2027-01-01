# Dashboard Implementation & Final Validation Report

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Date:** 2026-12-31  
**Overall Dashboard Status:** **WARNING (PASS for interactive Streamlit fallback + PDF/PNGs; native `.pbix` outstanding due to macOS Apple Silicon platform constraint)**  
**Git Status:** **No commits or pushes performed** (`HEAD` remains `e70f8fc`).

---

## 1. Platform Selected & Reason

- **Required deliverable:** Power BI Desktop (`dashboard/bluestock_mf_dashboard.pbix`).
- **Platform check (MacBook Air M4):** Neither Power BI Desktop (Windows-only) nor Tableau Desktop is installed. **No fake `.pbix` file was created.**
- **Implemented supplementary platform:** **Streamlit (`1.51.0`) + Plotly (`6.3.0`)** at [dashboard/app.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/dashboard/app.py) with shared read-only loader [dashboard/data_loader.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/dashboard/data_loader.py) and static 4-page exporter [dashboard/export_static_pages.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/dashboard/export_static_pages.py).
- **Power BI follow-up:** Full star-schema relationship diagram and Windows build spec documented in [docs/dashboard_data_model.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/docs/dashboard_data_model.md).

---

## 2. Independent Day 4 EDA Audit Status

**PASS with WARNINGs (0 FAIL, 8 PASS, 2 WARNING)** — see [reports/day4_independent_audit.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/day4_independent_audit.md).
- Verified SBI AUM (`Rs. 12.50L cr`), SIP peak (`Rs. 31,002 cr` in `2025-12`), folios (`13.26 → 26.12 cr`), AMC growth leader (`Mirae Asset MF +168.52%`), unique investor demographics (`n = 5,000`), FY25 category heatmap (`144/144` positive), and `17` PNGs + `2` Plotly notebook cells (`0` errors).
- Warnings flagged: uniform synthetic state SIP (`CV = 7.12%`) and single-stock holding max `38.18%` (above SEBI 10% norm); folio dip `-0.06 cr` in `2022-07` noted.

---

## 3. Four-Page Dashboard Summary & Interactivity

| Page | Visuals & KPIs | Working Slicers | Cross-Filtering / Drill-Through |
| --- | --- | --- | --- |
| **1. Industry Overview** | 4 verified KPIs (`Top-10 AMC AUM: Rs. 62.74L cr`, `SIP: Rs. 31,002 cr`, `Folios: 26.12 cr`, `Top-10 Schemes: 1,522` — explicitly distinguishing PDF full-industry `Rs. 81L cr` / `1,908` schemes!), AUM trend (9 snapshots), AMC bar, AMC share donut, folio trend | **2** (`Years`, `Fund House`) | All 3 Plotly visuals react dynamically to both slicers |
| **2. Fund Performance** | 3Y CAGR vs. Annualised Volatility bubble scatter (size = scheme `aum_crore`), sortable **revised Day 3 scorecard** (Alpha excluded), retained Alpha/Beta expander (*synthetic PRI-scale*), NAV vs. synthetic PRI-scale NIFTY 100 | **3** (`Fund House`, `Category`, `Plan`) | Scheme selector + dedicated **`Drill-Through: NAV Detail`** page with NAV & Drawdown dual panel |
| **3. Investor Analytics** | 4 KPIs (`5,000` unique investors, `32,778` tx, `Rs. 352.16 cr`, `92.0%` KYC), state bar, tx-type donut (`SIP`/`Lumpsum`/`Redemption`), avg SIP by age group, monthly tx volume trend | **3** (`State`, `Age Group`, `City Tier`) | All KPIs and 4 charts dynamically filter; demographics deduplicated on `investor_id` |
| **4. SIP & Market Trends** | Dual-axis Monthly SIP bars + synthetic PRI-scale NIFTY 50 EOM line (no causation implied), FY 2024–25 category inflow heatmap (`YlGnBu`), Top 5 FY25 categories bar | **2** (`SIP/Nifty Years`, `FY25 Categories`) | Dynamic filtering across both time series & category visuals |

**Total working slicers:** **10** (≥ 2 per page across all 4 pages) + **1 drill-through view** (`NAV Detail`) + Plotly interactive hover tooltips on every chart.

---

## 4. Export & Validation Status

| Deliverable | Path | Size / Details | Status |
| --- | --- | --- | --- |
| Interactive App | [dashboard/app.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/dashboard/app.py) | Run via `/opt/anaconda3/bin/streamlit run dashboard/app.py` | **PASS** (compiled & data/slicers verified) |
| Page 1 PNG | [reports/dashboard_page_1_industry_overview.png](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/dashboard_page_1_industry_overview.png) | `448,967` B (200 DPI, 16×9) | **PASS** (visually inspected) |
| Page 2 PNG | [reports/dashboard_page_2_fund_performance.png](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/dashboard_page_2_fund_performance.png) | `667,924` B (200 DPI, 16×9) | **PASS** (visually inspected, table polished) |
| Page 3 PNG | [reports/dashboard_page_3_investor_analytics.png](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/dashboard_page_3_investor_analytics.png) | `415,379` B (200 DPI, 16×9) | **PASS** (visually inspected, margins polished) |
| Page 4 PNG | [reports/dashboard_page_4_sip_market_trends.png](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/dashboard_page_4_sip_market_trends.png) | `393,208` B (200 DPI, 16×9) | **PASS** (visually inspected, margins polished) |
| 4-Page PDF | [reports/Dashboard.pdf](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/Dashboard.pdf) | `1,780,535` B (`%PDF-` verified, 4 pages) | **PASS** |
| Power BI `.pbix` | `dashboard/bluestock_mf_dashboard.pbix` | Not created (macOS M4 cannot run Power BI Desktop) | **OUTSTANDING (WARNING)** |

- **KPI & slicer assertions:** `top10_amc_aum_lakh_cr == 62.74`, `sip_inflow_crore == 31002.0`, `folios_crore == 26.12`, `top10_amc_schemes == 1522`, year/plan/tier/category/drill-through slices all verified programmatically.
- **Prior deliverables integrity:** Raw CSVs, live MFAPI CSVs, SQLite DB, Day 2 reports, Day 3 original & revised scorecards, and Day 4 notebook/charts all preserved untouched.

---

## 5. Files Created & Modified

**Created:**
- `dashboard/data_loader.py`, `dashboard/app.py`, `dashboard/export_static_pages.py`
- `docs/dashboard_data_model.md`
- `reports/day4_discovery_and_platform.md`
- `reports/day4_independent_audit.md`
- `reports/capstone_readiness_matrix.md`
- `reports/dashboard_implementation_report.md`
- `reports/dashboard_page_1_industry_overview.png` .. `dashboard_page_4_sip_market_trends.png`
- `reports/Dashboard.pdf`

**Modified:** None. (Zero existing Day 1–4 files overwritten or deleted.)

---

## 6. Outstanding Deliverables & Next Steps

1. **D5 native `.pbix`:** Build `dashboard/bluestock_mf_dashboard.pbix` on a Windows PC with Power BI Desktop using [docs/dashboard_data_model.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/docs/dashboard_data_model.md) if required by evaluator.
2. **D6 (10%):** Advanced analytics notebook (VaR, cohort analysis, recommender logic).
3. **D7 (15%):** Final report (`Final_Report.pdf`) and presentation slides (`Presentation.pptx`).
4. **Bonus (optional, not started):** Priority order in [reports/capstone_readiness_matrix.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/capstone_readiness_matrix.md).
