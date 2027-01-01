# Dashboard Data Model, Relationship Specification & Windows Power BI Build Guide

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Database:** `database/bluestock_mf.db` (`7` actual SQLite tables) + `4` validated processed CSV tables (`data/processed/` & root)

---

## 1. Exact Table Inventory Loaded by the Dashboard

> Note: The capstone PDF mentions 8 tables (`fact_portfolio` is not in the SQLite DB because Day 2 focused on the 6 requested star-schema tables + `fact_sip_industry`). Rather than inventing fake SQLite tables, the dashboard connects directly to the **7 real SQLite tables** + **3 supporting processed CSVs** (+ Day 3 revised scorecard):

| # | Table / Source | Location | Rows | Grain | Role |
| ---: | --- | --- | ---: | --- | --- |
| 1 | `dim_fund` | `database/bluestock_mf.db` | 40 | 1 row per scheme (`amfi_code`) | Dimension |
| 2 | `dim_date` | `database/bluestock_mf.db` | 1,612 | 1 row per calendar day (`2022-01-01`..`2026-05-31`) | Dimension |
| 3 | `fact_nav` | `database/bluestock_mf.db` | 46,000 | 1 row per `(fund_key, date_key)` | Fact (capstone NAV) |
| 4 | `fact_transactions` | `database/bluestock_mf.db` | 32,778 | 1 row per transaction (`tx_id`) | Fact (synthetic sample) |
| 5 | `fact_performance` | `database/bluestock_mf.db` | 40 | 1 row per scheme (`fund_key`) | Fact (scheme AUM snapshot) |
| 6 | `fact_aum` | `database/bluestock_mf.db` | 90 | 1 row per `(date_key, fund_house)` | Fact (AMC periodic AUM, 9 dates) |
| 7 | `fact_sip_industry` | `database/bluestock_mf.db` | 48 | 1 row per calendar month (`date_key` = 1st of month) | Fact (industry SIP macro) |
| 8 | `clean_category_inflows.csv` | `data/processed/` | 144 | 1 row per `(month, category)` (`FY 2024–25`) | Fact (supporting CSV) |
| 9 | `clean_industry_folio_count.csv` | `data/processed/` | 21 | 1 row per milestone month | Fact (supporting CSV) |
| 10 | `clean_benchmark_indices.csv` | `data/processed/` | 8,050 | 1 row per `(date, index_name)` | Fact (synthetic PRI-scale) |
| — | `fund_scorecard_revised.csv` | Repo root | 40 | 1 row per scheme (Day 3 revised, Alpha excluded) | Analytical summary |

*(Live MFAPI CSVs in `data/processed/clean_live_nav.csv` are kept **strictly separate** and not mixed into capstone visuals.)*

---

## 2. Star-Schema Relationship Diagram

```mermaid
erDiagram
    dim_fund ||--o{ fact_nav : "fund_key (1:M)"
    dim_fund ||--o{ fact_transactions : "fund_key (1:M)"
    dim_fund ||--|| fact_performance : "fund_key (1:1)"
    dim_date ||--o{ fact_nav : "date_key (1:M)"
    dim_date ||--o{ fact_transactions : "date_key (1:M)"
    dim_date ||--o{ fact_aum : "date_key (1:M)"
    dim_date ||--o| fact_sip_industry : "date_key (1:1)"
```

### Guardrails Against Wrong Aggregation
- **No many-to-many joins:** All relationships are `1:M` or `1:1`.
- **Do NOT join `fact_sip_industry` directly to `fact_transactions` or `fact_aum`:** Different grains and scopes (macro industry `₹18,838 cr` vs. 5,000-investor sample `₹1.26 cr` in `2024-01`; SIP AUM `₹15.90L cr` subset vs. top-10 AMC AUM `₹62.74L cr`).
- **AMC-level AUM (`fact_aum`) vs. Scheme-level AUM (`fact_performance.aum_crore`):** Displayed separately with explicit units (`₹ lakh crore` vs. `₹ crore`) and scope labels.
- **Unique investors vs. transactions:** Demographic counts always use `COUNT(DISTINCT investor_id)` (`n = 5,000`), never row count (`32,778`).

---

## 3. Windows Power BI Desktop Build Spec (`.pbix` Follow-Up)

When building `dashboard/bluestock_mf_dashboard.pbix` on a Windows machine:
1. Connect via **ODBC SQLite3** (or import `data/processed/*.csv` + `fund_scorecard_revised.csv`).
2. Create the exact 7 `1:M` / `1:1` relationships shown in the diagram above. Set cross-filter direction to **Single** from Dimensions → Facts.
3. Build the 4 pages (`Industry Overview`, `Fund Performance`, `Investor Analytics`, `SIP & Market Trends`) plus 1 hidden drill-through page (`NAV Detail`, accepting `dim_fund[amfi_code]`).
4. Apply the Bluestock-inspired palette: Navy `#102A43`, Blue `#1F4E78`, Teal `#2E8B57`, Amber `#D95F02`, Neutral `#F5F7FA`.
5. Export `dashboard/bluestock_mf_dashboard.pbix` and validate visually against `reports/Dashboard.pdf`.
