# Day 3 Performance Analytics Report (Revised with Alpha Exclusion Audit)

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform  
**Date:** 2026-12-31  
**Data Sources (Strictly Separated):**
- **Fund & NAV history:** `database/bluestock_mf.db` (`dim_fund`, `dim_date`, `fact_nav`, read-only — **40 schemes**, **46,000 observed rows**, `2022-01-03` to `2026-05-29`, `0` imputed rows). **Live MFAPI NAV data was NOT mixed into this analysis.**
- **Benchmarks:** `data/processed/clean_benchmark_indices.csv` (`NIFTY50`, `NIFTY100` — **1,150 rows each**, exact 100% date alignment with `fact_nav`). **Both series are synthetic PRI-scale benchmarks (not official Total Return Indices and not live market history).**

**Original Day 3 Outputs Preserved (Byte-for-Byte Verified via SHA-256):**
- Original `fund_scorecard.csv` (30/25/20/15/10 with Alpha) — archived at `reports/archive_day3_original/fund_scorecard.csv`
- Original `alpha_beta.csv` (all OLS diagnostics retained) — archived at `reports/archive_day3_original/alpha_beta.csv`
- Original report — archived at `reports/archive_day3_original/day3_performance_analytics_report.md`

**Git Status:** **No commits or pushes performed** (awaiting review).

---

## 1. Critical Finding: Why Alpha Is Excluded from the Revised Scorecard

OLS regressions (`scipy.stats.linregress`, `n = 1,149` aligned daily return pairs per scheme) of capstone fund daily returns against the **synthetic PRI-scale `NIFTY100` benchmark** reveal **no statistically meaningful market relationship**:

- **Beta range:** `-0.0670` to `+0.1035` (median `-0.0001`)
- **Maximum $R^2$:** **`0.002793`** (median `0.000346`)
- **Statistically significant (`p < 0.05`):** **`0 / 40` schemes**

### Methodological Limitation
Because `NIFTY100` returns explain virtually `0%` of fund return variance in this capstone dataset, the regression intercept (`daily_alpha`, and therefore `annualised_alpha = intercept × 252`) essentially reduces to the fund's raw mean daily return rather than genuine benchmark-adjusted excess return or manager skill. Assigning 20% scorecard weight to Alpha would **double-count raw returns and inject statistically insignificant noise**.

Accordingly:
1. The **original** `fund_scorecard.csv` (30/25/20/15/10) and `alpha_beta.csv` are **preserved verbatim** for auditability.
2. A **separate revised scorecard** ([fund_scorecard_revised.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/fund_scorecard_revised.csv)) **excludes Alpha** and renormalises the remaining 80% weight proportionally across the 4 defensible scheme-level metrics:
   - **3-Year CAGR:** `30 / 80` = **`37.50%`** (higher is better)
   - **Sharpe Ratio:** `25 / 80` = **`31.25%`** (higher is better)
   - **Expense Ratio:** `15 / 80` = **`18.75%`** (inverse — lower is better)
   - **Maximum Drawdown:** `10 / 80` = **`12.50%`** (inverse of `|drawdown|` — less negative is better)
3. Both scorecards use identical average-tie percentile ranking (`rank(pct=True, method="average")`), preserve `cagr_5yr = N/A` (`40/40` NULL), and retain all Alpha/Beta regression columns (`beta`, `annualised_alpha`, `r_squared`, `p_value`, `regression_n`).

---

## 2. Benchmark Type: Synthetic PRI-Scale vs. Real-World TRI

- `NIFTY50` (`17,492.79` → `18,517.65`) and `NIFTY100` (`17,778.24` → `19,696.29`) in `10_benchmark_indices.csv` are **unlabelled synthetic PRI-scale benchmarks** — NOT official NSE Total Return Indices (TRI) and NOT live NSE historical series.
- `dim_fund.benchmark` lists TRI names (`NIFTY 100 TRI`, `NIFTY 50 TRI`, etc.). Comparing total-return mutual fund NAVs against PRI-style series introduces upward bias in Alpha in real markets, and here the synthetic paths are also statistically uncorrelated with the fund paths.
- **Real-world distinction:** Do **not** cite Alpha, Beta, tracking error, or benchmark outperformance from this capstone dataset as evidence of real-world fund manager skill or live market behavior. Production analytics require official NSE Indices TRI exports (`niftyindices.com`), AMFI/MFCentral feeds, and verified live MFAPI NAV histories.

---

## 3. Revised Top 5 Funds (Excluding Alpha)

Source: [fund_scorecard_revised.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/fund_scorecard_revised.csv) (`40 / 40` eligible; `0` fabricated values; `5Y CAGR`: `0 / 40` eligible, recorded `N/A`).

| Rev. Rank | AMFI Code | Scheme Name | 3Y CAGR | Sharpe | Expense Ratio | Max DD | Rev. Score | Orig. Rank | Orig. Score |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `148567` | Mirae Asset Large Cap Fund - Regular - Growth | 33.99% | 1.4625 | 1.46% | -11.27% | **86.56** | 1 | 86.25 |
| 2 | `120504` | ICICI Pru Bluechip Fund - Direct - Growth | 32.48% | 1.0406 | 0.80% | -12.59% | **82.50** | 5 | 80.00 |
| 3 | `120843` | Kotak Flexicap Fund - Regular - Growth | 29.58% | 1.3194 | 1.45% | -12.97% | **80.00** | 3 | 82.00 |
| 4 (tie) | `100033` | HDFC Mid-Cap Opportunities Fund - Regular - Growth | 32.43% | 1.1044 | 1.38% | -16.22% | **79.06** | 4 | 80.75 |
| 4 (tie) | `120505` | ICICI Pru Midcap Fund - Regular - Growth | 31.77% | 1.1906 | 1.36% | -18.19% | **79.06** | 2 | 82.25 |

---

## 4. Original vs. Revised Ranking Comparison

Full 40-scheme comparison with per-fund movement explanations: [reports/scorecard_comparison.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/scorecard_comparison.csv).

- **26 / 40 schemes** changed rank after excluding Alpha; max `|score_delta|` = **`8.16` points**.
- **Top 5 shift:** `148567` (Mirae Asset Large Cap) stays **#1** (`+0.31` pts). `120504` (ICICI Pru Bluechip Direct) **rises 3 spots (`#5 → #2`, `+2.50` pts)** due to its low `0.80%` expense ratio and moderate `-12.59%` drawdown. `120505` (ICICI Pru Midcap) **drops 2 spots (`#2 → #4 tie`, `-3.19` pts)** because it previously benefited from a `95.0` Alpha percentile (`R² = 0.0000001`, `p = 0.990`).
- **Largest risers (removing low-Alpha penalty):**
  - `120507` ICICI Pru Liquid Fund - Regular - Growth: **`#21 → #15` (`+6` spots, `+6.84` pts; old Alpha pct = `25.0`)**
  - `119552` SBI Bluechip Fund - Direct Plan - Growth: **`#14 → #10` (`+4` spots, `+0.25` pts; old Alpha pct = `65.0`)**
  - `120504` ICICI Pru Bluechip Fund - Direct - Growth: **`#5 → #2` (`+3` spots, `+2.50` pts; old Alpha pct = `70.0`)**
- **Largest fallers (removing inflated noisy Alpha bonus):**
  - `119598` SBI Small Cap Fund - Regular Plan - Growth: **`#10 → #15` (`-5` spots, `-8.16` pts; old Alpha pct = `100.0`)**
  - `149324` DSP Small Cap Fund - Regular - Growth: **`#12 → #17` (`-5` spots, `-7.71` pts; old Alpha pct = `97.5`)**
  - `148568` Mirae Asset Emerging Bluechip Fund - Regular - Growth: **`#19 → #24` (`-5` spots, `-3.52` pts; old Alpha pct = `67.5`)**

*(Note: Because `original_score = 0.80 × revised_score + 0.20 × pct_alpha`, reconciliation error across all 40 funds is `≤ 0.02` rounding tolerance.)*

---

## 5. Preserved Original Scorecard (30 / 25 / 20 / 15 / 10 with Alpha)

Source: [fund_scorecard.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/fund_scorecard.csv) (unchanged, SHA-256 verified against `reports/archive_day3_original/fund_scorecard.csv`).

| Orig. Rank | AMFI Code | Scheme Name | 3Y CAGR | Sharpe | Ann. Alpha | Expense Ratio | Max DD | Orig. Score |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `148567` | Mirae Asset Large Cap Fund - Regular - Growth | 33.99% | 1.4625 | 26.98% | 1.46% | -11.27% | **86.25** |
| 2 | `120505` | ICICI Pru Midcap Fund - Regular - Growth | 31.77% | 1.1906 | 29.26% | 1.36% | -18.19% | **82.25** |
| 3 | `120843` | Kotak Flexicap Fund - Regular - Growth | 29.58% | 1.3194 | 27.33% | 1.45% | -12.97% | **82.00** |
| 4 | `100033` | HDFC Mid-Cap Opportunities Fund - Regular - Growth | 32.43% | 1.1044 | 27.20% | 1.38% | -16.22% | **80.75** |
| 5 | `120504` | ICICI Pru Bluechip Fund - Direct - Growth | 32.48% | 1.0406 | 21.19% | 0.80% | -12.59% | **80.00** |

---

## 6. CAGR, Sharpe, Drawdown & Regression Diagnostics (Retained)

- **CAGR (1Y / 3Y / 5Y):** `40/40` eligible for 1Y & 3Y; **`0/40` eligible for 5Y** (`~4.40` yrs available, recorded `N/A`). Top 3Y CAGR: `119094` Axis Midcap (`35.10%`), `148567` Mirae Asset Large Cap (`33.99%`), `120504` ICICI Pru Bluechip Direct (`32.48%`).
- **Sharpe & Sortino** (`rf = 6.5%` annual, compound daily equivalent, `ddof=1`, `× sqrt(252)`): Top Sharpe `148567` Mirae Asset Large Cap (`1.4625`, Sortino `1.4934`), `120843` Kotak Flexicap (`1.3194`, Sortino `1.4187`).
- **Worst Drawdowns (`36` Recovered, `4` Not Recovered):** `119599` SBI Small Cap Direct (`-52.57%`, Not Recovered), `119095` Axis Small Cap (`-51.68%`, Not Recovered), `101207` ABSL Small Cap (`-35.45%`, Not Recovered). Full table: [reports/drawdown_summary.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/drawdown_summary.csv).
- **Alpha & Beta (retained in [alpha_beta.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/alpha_beta.csv), synthetic PRI-scale `NIFTY100`):** Beta `-0.0670` to `+0.1035`, max `R² = 0.002793`, `0/40` `p < 0.05`. Tracking error for original top 5 funds: `18.97%`–`23.20%` vs `NIFTY100`, `19.14%`–`23.31%` vs `NIFTY50`.

---

## 7. Data Limitations Summary

1. **Synthetic / uncorrelated fund & benchmark series:** Do not draw real-world manager-selection or outperformance conclusions from synthetic capstone regression outputs.
2. **PRI-scale synthetic benchmarks vs. TRI labels:** `10_benchmark_indices.csv` is unlabelled PRI-scale synthetic data, not official NSE TRI.
3. **Capstone NAV vs. `07_scheme_performance.csv` divergence:** Independent simulation runs (`~30%–35%` 3Y CAGR from `fact_nav` vs. `~12%–23%` snapshot column in `07_scheme_performance.csv`).
4. **No 5-Year CAGR:** `40/40` recorded as `N/A` (not extrapolated).
5. **Strict source separation:** Live MFAPI NAV histories (6 verified schemes) remain separate in `data/raw/live_nav/` and `data/processed/clean_live_nav.csv`.

---

## 8. Deliverables & Verification

- Archived originals (SHA-256 verified unchanged): `reports/archive_day3_original/fund_scorecard.csv`, `alpha_beta.csv`, `day3_performance_analytics_report.md`
- Preserved originals: [fund_scorecard.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/fund_scorecard.csv), [alpha_beta.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/alpha_beta.csv)
- New revised outputs: [fund_scorecard_revised.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/fund_scorecard_revised.csv), [reports/scorecard_comparison.csv](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/scorecard_comparison.csv)
- Updated code & tests: [src/performance_analytics.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/performance_analytics.py), [tests/test_day3_analytics.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/tests/test_day3_analytics.py)
- Unchanged charts & companion notebook: [reports/benchmark_comparison.png](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/benchmark_comparison.png), [reports/daily_return_distribution.png](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/daily_return_distribution.png), [notebooks/Performance_Analytics.ipynb](file:///Users/paarthrana/Desktop/bluestock-data-analytics/notebooks/Performance_Analytics.ipynb)
- Full test suite (`unittest discover -s tests -v`): **`30 / 30` passed in `0.127s`**.

**No Git commits or pushes performed.**
