# Day 4 EDA Data Availability Matrix

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Prepared:** 2026-12-31  
**Source Policy:** All Day 4 analyses use cleaned capstone CSVs in `data/processed/`. Live MFAPI NAVs (`data/raw/live_nav/`, `data/processed/clean_live_nav.csv`) and synthetic benchmark indices (`10_benchmark_indices.csv`) are kept strictly separate and **not** mixed into capstone NAV calculations. Raw datasets in `data/raw/` remain untouched.

---

## Analysis-by-Analysis Availability Matrix

| # | Analysis | Required Dataset (`data/processed/`) | Required Fields | Availability | Key Limitations / Caveats |
| --- | --- | --- | --- | --- | --- |
| 1 | NAV trend analysis (40 schemes, 2022–2026) | `clean_nav_history.csv`, `clean_fund_master.csv` | `amfi_code`, `date`, `nav`, `category`, `sub_category`, `scheme_name` | **Available (40/40)** | Simulated/anchored capstone NAV series (`2022-01-03`..`2026-05-29`; 2026 is YTD). Normalized to Base = 100 to compare heterogeneous starting NAVs. |
| 2 | AUM growth by fund house (2022–2025) | `clean_aum_by_fund_house.csv` | `date`, `fund_house`, `aum_lakh_crore`, `aum_crore` | **Available (10 AMCs)** | **9 periodic snapshots** (semi-annual in 2022–2023 plus select quarters in 2024–2025), not 48 monthly rows. Latest snapshot per year used for grouped bar chart. |
| 3 | SIP inflow time series (Jan 2022 – Dec 2025) | `clean_monthly_sip_inflows.csv` | `month`, `month_date`, `sip_inflow_crore`, `active_sip_accounts_crore`, `sip_aum_lakh_crore` | **Available (48/48 months)** | First 12 months (`2022-01..2022-12`) intentionally have NULL `yoy_growth_pct`. |
| 4 | Category inflow heatmap | `clean_category_inflows.csv` | `month`, `category`, `net_inflow_crore` | **Available (12 × 12)** | Covers **FY 2024–25 only** (`2024-04`..`2025-03`). All 144 cells are positive (`₹437–₹41,952 cr`, `0` negative outflows), so sequential colormap used. |
| 5 | Investor demographics | `clean_investor_transactions.csv` | `investor_id`, `age_group`, `gender`, `transaction_type`, `amount_inr` | **Available (5,000 investors)** | **Synthetically generated** sample. Demographics deduplicated to unique `investor_id` (`n = 5,000`); SIP boxplot uses `19,716` SIP transactions. |
| 6 | Geographic distribution | `clean_investor_transactions.csv` | `investor_id`, `state`, `city_tier`, `transaction_type`, `amount_inr` | **Available (12 states)** | Synthetically generated sample covering 12 Indian states & 24 cities; AMFI T30/B30 city-tier classification. |
| 7 | Folio count growth (Jan 2022 – Dec 2025) | `clean_industry_folio_count.csv` | `month`, `month_date`, `total_folios_crore`, `equity/debt/hybrid/others_folios_crore` | **Available (21 milestones)** | 21 milestone months (not all 48 months). Endpoints `13.26 cr` (`2022-01`) and `26.12 cr` (`2025-12`) verified. |
| 8 | NAV return correlation matrix (10 funds) | `clean_nav_history.csv`, `clean_fund_master.csv` | `amfi_code`, `date`, `nav`, `scheme_name` | **Available (1,149 aligned days)** | Capstone daily returns exhibit near-zero cross-fund correlation (independent simulation shocks). Correlation does not imply causation. |
| 9 | Sector allocation donut chart | `clean_portfolio_holdings.csv` | `amfi_code`, `sector`, `weight_pct`, `market_value_cr` | **Available (34 Equity funds)** | Snapshot date `2025-12-31`. 6 Debt funds intentionally absent. `0` null sectors; no cash/debt rows. Equal-weighted across 34 schemes (sum = `100.00%`). |
| 10 | Key EDA findings (10 insights) | All above | Verified chart outputs & stats | **Available (10/10)** | All claims validated numerically; synthetic vs. real-world context explicitly distinguished. |

---

## Claim Validation Summary
- **SBI `₹12.50 lakh crore` AUM:** **VERIFIED** (`2025-03-31` and `2025-12-31` both equal `12.50 lakh crore` / `1,250,000 crore`).
- **SIP `₹31,002 crore` all-time high:** **VERIFIED** (`2025-12` = `31,002 crore`; `+169.2%` vs `2022-01` `11,517 crore`).
- **Folio count `13.26 cr` → `26.12 cr`:** **VERIFIED** (`2022-01` = `13.26 cr`; `2025-12` = `26.12 cr`; `+97.0%`).
- **Static Plotly export dependency (`kaleido`):** `kaleido` is **not installed** in the Anaconda environment; interactive Plotly charts render inside `notebooks/EDA_Analysis.ipynb`, while matching 300 DPI PNG exports in `reports/eda_charts/` are generated via Matplotlib/Seaborn (`src/eda_charts.py`).
