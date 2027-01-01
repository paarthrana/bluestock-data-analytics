# Day 4 Independent Read-Only EDA Audit

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Audit Date:** 2026-12-31  
**Mode:** Strictly read-only (zero fixes applied during audit; no raw/Day 1–4 files modified).

---

## Audit Scorecard

| # | Audit Check | Verdict | Empirical Evidence |
| --- | --- | --- | --- |
| 1 | SBI AUM `Rs. 12.50 lakh crore` | **PASS** | `SBI Mutual Fund` reports `12.50 lakh crore` (`1,250,000 cr`) on both `2025-03-31` and `2025-12-31` (`num_schemes = 186`). Scope: single AMC total AUM; not industry total (`Rs. 81L cr` in PDF prose) and not top-10 sum (`Rs. 62.74L cr`). |
| 2 | SIP inflow `Rs. 31,002 crore` peak (`2025-12`) | **PASS** | `48` consecutive months (`2022-01`..`2025-12`); unique maximum is **`2025-12` = `31,002 cr`** (`+169.18%` vs `2022-01` `11,517 cr`). Active accounts: `9.35 cr` (`+90.43%`); SIP AUM: `Rs. 15.90L cr` (`+231.25%`). |
| 3 | Folio growth `13.26 cr → 26.12 cr` | **PASS** | Exact endpoints verified (`2022-01`: `13.26 cr`, `2025-12`: `26.12 cr`, `+96.98%`). Equity share constant (`69.98%` → `69.98%`). **Minor note:** series is *not* strictly monotonic — `2022-07` dips `-0.06 cr` (`13.91 → 13.85`). |
| 4 | AUM growth calculations & leading AMC | **PASS** | Latest `2022` snapshot (`2022-09-30`: `Rs. 30.90L cr`) → latest `2025` snapshot (`2025-12-31`: `Rs. 62.74L cr`, **`+103.04%`**). Top 3 growth: **Mirae Asset MF `+168.52%`**, Nippon India MF `+151.80%`, ICICI Prudential MF `+120.08%`. |
| 5 | Demographics based on `5,000` unique investors | **PASS** | Every `investor_id` maps to **exactly 1** `age_group`, `gender`, `state`, and `city_tier` (max nunique = `1`). Deduplicated stats verified: `26–45` = **`65.40%`**, Male **`66.74%`** / Female **`33.26%`**, T30 **`66.70%`** / B30 **`33.30%`**; `0` cities assigned to multiple tiers. |
| 6 | State-wise SIP amounts & synthetic limitation | **WARNING** | Arithmetic exact (`12` states, `19,716` SIP rows), **but** totals range narrowly (`Rs. 1.64 cr` Maharashtra to `Rs. 2.07 cr` Madhya Pradesh; **`CV = 7.12%`**), confirming synthetic near-uniform state sampling rather than real Indian AUM geography. |
| 7 | Category inflow heatmap (`FY 2024–25`) | **PASS** | `144` cells (`12 months × 12 categories`, `2024-04`..`2025-03`), `min = Rs. 437 cr`, `max = Rs. 41,952 cr`, **`0` negative rows**; sequential colormap (`YlGnBu`) correctly selected. Top 5 FY25 cumulative: `Liquid` (`451,275 cr`), `Sectoral/Thematic` (`103,829 cr`), `Flexi Cap` (`63,989 cr`), `Large & Mid Cap` (`57,752 cr`), `Short Duration` (`55,530 cr`). |
| 8 | Sector allocation across `34` equity schemes | **WARNING** | Equal-weighted sum = **`99.9997%`** (`≈ 100.00%`), `0` null sectors, `0` duplicate `(amfi_code, stock_symbol)` pairs; Banking `19.18%`, IT `13.40%`, Pharma `11.98%`. **Synthetic artifact:** max single-stock holding is **`38.18%`** (`INFY` in `119092`; `SUNPHARMA` `35.07%` in `101207`; `BHARTIARTL` `30.44%` in `118632`), exceeding SEBI's real-world 10% single-stock diversification cap. |
| 9 | Statistical & chart integrity (`17` PNGs + `2` Plotly) | **PASS** | All `17` PNG files exist, valid magic bytes, readable at 300 DPI, zero missing `₹` glyphs (uses `Rs. `). `notebooks/EDA_Analysis.ipynb` has `26` cells, `2` interactive Plotly cells, **`0` error outputs**. Correlation matrix confirms off-diagonal `r ∈ [-0.0715, +0.0718]` (independent simulated shocks). |
| 10 | Minor rounding notes | **PASS** | `day4_eda_report.md` reports `SIP +169.2%` (exact `169.18%`), `Folio +97.0%` (exact `96.98%`), `AUM +103.0%` (exact `103.04%`), `Equity 70.0%` (exact `69.98%`) — all consistent at 1 decimal place. |

**Overall Day 4 Audit Verdict:** **PASS with WARNINGs (0 FAIL, 8 PASS, 2 WARNING).**

---

## Discrepancies / Limitations Flagged (Not Modified During Audit)
1. **Industry PDF KPIs vs. dataset totals:** Capstone PDF prose cites industry AUM `Rs. 81 lakh crore` and `1,908` schemes. Our `clean_aum_by_fund_house.csv` covers **10 AMCs only**, summing to **`Rs. 62.74 lakh crore`** and **`1,522` schemes** on `2025-12-31`. Dashboards must NOT label the 10-AMC sum as the `Rs. 81 lakh crore` / `1,908`-scheme industry total.
2. **Portfolio single-stock concentration:** Simulated weights reach `38.18%` (vs. SEBI 10% single-stock norm). Clearly label holdings as educational simulated data.
3. **Uniform state SIP distribution:** `CV = 7.12%` across 12 states confirms synthetic uniform sampling.
4. **Folio series minor dip (`2022-07`):** `13.91 → 13.85 cr` (`-0.06 cr`) — real-to-display quirk preserved without smoothing.
5. **Independent return shocks:** Daily return correlation near `0` across funds (`-0.0715` to `+0.0718`).
