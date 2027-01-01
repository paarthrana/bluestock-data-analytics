# Historical VaR & CVaR Risk Analytics Report (D6 — Component 1)

- **Data Source:** `database/bluestock_mf.db` (`fact_nav` + `dim_fund` + `dim_date`, read-only; capstone data strictly separated from live MFAPI NAVs)
- **Schemes Analysed:** `40` total (`40` eligible with `>= 250` trading return observations)
- **Date Range:** `2022-01-03` to `2026-05-29` (`1149`–`1149` daily returns/fund)
- **Loss Sign Convention:** Positive loss percentages (`VaR 95% = 2.0%` means 5% worst daily losses exceed `2.0%`).
- **Quantile Convention:** Linear interpolation (`np.quantile(r, 1 - confidence, method='linear')`); `CVaR = -mean(r[r <= q]) * 100`.

## Highest Tail-Risk Schemes (by Daily CVaR 99%)
| Code | Scheme | Sub-Category | VaR 95% | CVaR 95% | VaR 99% | CVaR 99% | Ann. Vol | Max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `118634` | Nippon India Small Cap Fund - Regular - Growth | Small Cap | 2.54% | 3.23% | 3.55% | 4.24% | 25.24% | -23.34% |
| `101207` | ABSL Small Cap Fund - Regular - Growth | Small Cap | 2.60% | 3.25% | 3.71% | 4.21% | 25.80% | -35.45% |
| `149324` | DSP Small Cap Fund - Regular - Growth | Small Cap | 2.35% | 3.10% | 3.68% | 4.08% | 24.84% | -31.17% |
| `119599` | SBI Small Cap Fund - Direct Plan - Growth | Small Cap | 2.69% | 3.24% | 3.61% | 4.00% | 24.95% | -52.57% |
| `119095` | Axis Small Cap Fund - Regular - Growth | Small Cap | 2.62% | 3.17% | 3.42% | 3.98% | 25.07% | -51.68% |

## Lowest Tail-Risk Schemes (by Daily CVaR 99%)
| Code | Scheme | Sub-Category | VaR 95% | CVaR 95% | VaR 99% | CVaR 99% | Ann. Vol | Max DD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `120507` | ICICI Pru Liquid Fund - Regular - Growth | Liquid | 0.02% | 0.04% | 0.05% | 0.06% | 0.49% | -0.10% |
| `120844` | Kotak Liquid Fund - Regular - Growth | Liquid | 0.03% | 0.04% | 0.05% | 0.06% | 0.51% | -0.12% |
| `101208` | ABSL Liquid Fund - Regular - Growth | Liquid | 0.03% | 0.04% | 0.05% | 0.06% | 0.51% | -0.16% |
| `118636` | Nippon India Gilt Securities Fund - Regular - Growth | Gilt | 0.38% | 0.49% | 0.55% | 0.65% | 3.99% | -8.32% |
| `119120` | SBI Magnum Gilt Fund - Regular Plan - Growth | Gilt | 0.39% | 0.50% | 0.55% | 0.66% | 3.97% | -4.33% |

## Limitations of Historical Simulation VaR / CVaR
1. **Backward-looking assumption:** Assumes the empirical return distribution from `2022–2026` repeats unchanged.
2. **Small extreme tail sample:** At `99%` confidence over `1,149` observations, only `~12` tail observations drive `CVaR 99%`, creating sampling noise.
3. **No regime-shift modeling:** Cannot anticipate structural liquidity shocks or policy changes unseen in the window.
4. **Synthetic capstone series:** Returns derive from anchored/simulated capstone NAVs rather than live market crashes.

## Visualisations
- `reports/advanced_analytics/var_cvar_comparison_top15.png`
- `reports/advanced_analytics/var_cvar_by_subcategory.png`
- `reports/advanced_analytics/risk_return_cvar_scatter.png`
