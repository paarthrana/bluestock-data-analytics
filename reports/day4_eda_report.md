# Day 4 Exploratory Data Analysis (EDA) Report

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Date:** 2026-12-31  
**Completion Status:** **PASS** *(with documented static-export dependency fallback: `kaleido` not installed, resolved via matching 300-DPI Matplotlib/Seaborn exports)*  
**Git Status:** **No commits or pushes performed** (awaiting review).

---

## 1. Deliverables Generated

- **Executed Notebook:** [notebooks/EDA_Analysis.ipynb](file:///Users/paarthrana/Desktop/bluestock-data-analytics/notebooks/EDA_Analysis.ipynb) (`10,131,607` bytes — executed end-to-end with **0 errors**, contains 2 interactive Plotly charts, summary tables, and all 17 embedded 300-DPI PNG exports)
- **Reusable Chart Exporter:** [src/eda_charts.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/eda_charts.py) (relative paths only; no machine-specific paths)
- **Data Availability Matrix:** [reports/eda_data_availability.md](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/eda_data_availability.md)
- **Exported 300-DPI PNG Charts (`17` valid PNG files in `reports/eda_charts/`):**
  1. `01_nav_trends_large_cap.png` (1,111,188 B) — 14 Large Cap funds normalized (`Base = 100`, 2023 & 2024 shaded)
  2. `02_nav_trends_mid_small_other.png` (1,516,017 B) — 20 Mid/Small/Other Equity funds normalized
  3. `03_nav_trends_debt.png` (601,034 B) — 6 Debt funds normalized
  4. `04_annual_scheme_returns_by_year.png` (212,540 B) — Calendar-year return boxplots (`2022–2026 YTD`)
  5. `05_aum_grouped_bar_by_fund_house.png` (345,016 B) — Grouped bar by AMC (`2022–2025`), SBI verified
  6. `06_aum_top_amc_growth_pct.png` (218,759 B) — Cumulative AMC AUM growth % (`Sep 2022 → Dec 2025`)
  7. `07_monthly_sip_inflows_timeseries.png` (214,747 B) — Monthly SIP inflows (`2022-01`–`2025-12`), peak verified
  8. `08_sip_accounts_and_aum_dual.png` (266,086 B) — Active SIP accounts & SIP AUM dual-axis trend
  9. `09_category_inflow_heatmap.png` (498,899 B) — FY 2024–25 category net inflow heatmap (sequential `YlGnBu`)
  10. `10_investor_age_distribution_pie.png` (184,846 B) — Age-group pie (`n = 5,000` unique investors)
  11. `11_sip_amount_boxplot_by_age.png` (216,613 B) — SIP amount boxplot by age (`n = 19,716` SIPs)
  12. `12_investor_gender_distribution.png` (132,206 B) — Gender bar chart (`n = 5,000` unique investors)
  13. `13_sip_amount_by_state_barh.png` (221,540 B) — Total SIP value by state (`12` states, `Rs. crore`)
  14. `14_city_tier_distribution_pie.png` (147,121 B) — T30 vs B30 city-tier pie (`n = 5,000`)
  15. `15_industry_folio_growth.png` (271,405 B) — Industry folio growth (`2022-01`–`2025-12`), endpoints verified
  16. `16_nav_return_correlation_heatmap.png` (551,615 B) — Pearson correlation matrix (10 funds, `n = 1,149` days)
  17. `17_sector_allocation_donut.png` (292,555 B) — Equal-weighted sector donut (`34` Equity funds, `14` sectors)

---

## 2. Numerical Claim Verification

| Claim | Dataset Value | Verdict |
| --- | --- | --- |
| SBI MF reached `Rs. 12.50 lakh crore` AUM | `12.50 lakh crore` (`1,250,000 cr`) on `2025-03-31` and `2025-12-31` | **VERIFIED** |
| Monthly SIP inflow all-time high `Rs. 31,002 crore` | `31,002 crore` in `2025-12` (`+169.2%` vs `2022-01` `11,517 cr`) | **VERIFIED** |
| Industry folio count endpoints `13.26 cr` → `26.12 cr` | `13.26 cr` (`2022-01`) → `26.12 cr` (`2025-12`, `+97.0%`) | **VERIFIED** |

---

## 3. Ten Evidence-Based Key EDA Findings

1. **Monthly SIP inflows nearly tripled (`+169.2%`)** from `Rs. 11,517 cr` (`2022-01`) to `Rs. 31,002 cr` (`2025-12`) (*Chart 07*). *Interpretation:* Sustained structural adoption of systematic retail investing.
2. **Active SIP accounts and SIP AUM compounded together:** `4.91 cr` → `9.35 cr` active accounts (`+90.4%`) and `Rs. 4.80L cr` → `Rs. 15.90L cr` SIP AUM (`+231.3%`) (*Chart 08*). *Interpretation:* Growth reflects both broader investor participation and market/flow compounding.
3. **Industry mutual fund folios nearly doubled (`+97.0%`)** from `13.26 cr` to `26.12 cr`, with Equity holding a steady `70.0%` share throughout (*Chart 15*). *Interpretation:* Equity products remain the primary onboarding channel.
4. **SBI Mutual Fund verified at `Rs. 12.50 lakh crore` AUM** across both `2025-03-31` and `2025-12-31` snapshots (*Chart 05*). *Interpretation:* Incumbent AMCs anchor total industry scale.
5. **Top-10 AMC AUM more than doubled (`+103.0%`)** from `Rs. 30.90L cr` (`2022-09`) to `Rs. 62.74L cr` (`2025-12`), led by Mirae Asset MF (`+168.5%`), Nippon India MF (`+151.8%`), and ICICI Prudential MF (`+120.1%`) (*Charts 05 & 06*). *Interpretation:* Expansion is broad-based across AMCs rather than concentrated in one house.
6. **All 144 FY 2024–25 category-month cells are positive** (`min = Rs. 437 cr`, `max = Rs. 41,952 cr`), led cumulatively by `Liquid` (`Rs. 451,275 cr`), `Sectoral/Thematic` (`Rs. 103,829 cr`), and `Flexi Cap` (`Rs. 63,989 cr`); `ELSS` (`Rs. 6,080 cr`) is lowest (*Chart 09*). *Interpretation:* Sequential scale properly represents strictly positive flows; verify against raw AMFI monthly reports for any real-world outflow months.
7. **Working-age investors (`26–45`) make up `65.4%` of unique investors** (`26–35`: `2,033` / `40.7%`; `36–45`: `1,237` / `24.7%`; *Chart 10*), while median SIP tickets stay narrowly clustered (`Rs. 5,020`–`Rs. 5,421` across age groups; *Chart 11*). *Interpretation:* Acquisition skews early/mid-career, while SIP amounts show limited age gradient in this synthetic sample.
8. **Male (`66.7%`) and T30 (`66.7%`) cohorts dominate the 5,000-investor sample**, leaving Female (`33.3%`) and B30 (`33.3%`) at one-third each (*Charts 12 & 14*). State SIP totals range narrowly from `Rs. 1.64 cr` (Maharashtra) to `Rs. 2.07 cr` (Madhya Pradesh) (*Chart 13*). *Interpretation:* Highlights synthetic uniform state sampling and B30/female growth headroom.
9. **Capstone daily fund returns show near-zero cross-scheme correlation** (`r` between `-0.0715` and `+0.0718`, median `+0.0018` across all 45 pairs; *Chart 16*). *Interpretation:* Confirms independent simulated daily return shocks rather than real market co-movement.
10. **Banking (`19.18%`), IT (`13.40%`), and Pharma (`11.98%`) account for `44.56%`** of equal-weighted sector exposure across 34 Equity funds (`sum = 100.00%`; *Chart 17*). *Interpretation:* Financials lead portfolio concentration, broadly mirroring Indian large-cap benchmarks.

*(Bonus NAV context from Chart 04: across `2022-01`–`2026-05`, median full-period return is `111.11%` for Equity vs `30.30%` for Debt; calendar-year median returns were `14.44%` in 2022, `14.54%` in 2023, `7.12%` in 2024, `15.81%` in 2025, and `6.56%` YTD 2026.)*

---

## 4. Data Quality & Methodology Notes

- **Missing datasets / unsupported analyses:** **None** (`10 / 10` analysis sections completed).
- **Static Plotly export fallback:** `kaleido` is not installed in `/opt/anaconda3/bin/python3`. Interactive Plotly charts render inside `notebooks/EDA_Analysis.ipynb`, and matching 300-DPI PNGs are exported via Matplotlib/Seaborn (`src/eda_charts.py`).
- **Font glyph fix applied:** Replaced `₹` with `Rs. ` in `src/eda_charts.py` after catching an Arial missing-glyph warning (`Glyph 8377`) so zero `□` characters appear in PNG exports.
- **Data source separation & integrity:** All 10 original raw CSVs in `data/raw/`, live MFAPI CSVs (`data/raw/live_nav/`), Day 2 DB/reports, and Day 3 scorecards (`fund_scorecard.csv`, `alpha_beta.csv`, SHA-256 verified) remain untouched.
