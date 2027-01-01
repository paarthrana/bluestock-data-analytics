# Fund Recommendation Engine Methodology (D6 — Component 3)

**Educational rule-based ranking model — NOT financial advice.**

## Key Design Choices
- **Alpha excluded:** Uses the revised Day 3 scorecard foundation (`fund_scorecard_revised.csv`) paired with historical VaR/CVaR (`var_cvar_results.csv`). Alpha is excluded because `0/40` capstone regressions vs. synthetic PRI-scale `NIFTY100` were statistically significant (`max R² = 0.0028`).
- **Peer-group comparison:** Ranks funds strictly **within identical `(category, plan)` peer groups** (`Equity | Regular`: 26, `Equity | Direct`: 8, `Debt | Regular`: 6) so Direct/Debt schemes never distort Regular/Equity rankings.
- **Normalization:** Average-tie percentile rank (`rank(pct=True, method='average') * 100`). Higher `cagr_3yr` and `sharpe_ratio` improve scores; higher `ann_volatility_pct`, `max_drawdown_abs`, `var_95_pct`, `cvar_95_pct`, and `expense_ratio_pct` reduce scores.
- **Missing values:** Never imputed as best/zero; ineligible rows receive `NaN` score and rank.

## Exact Profile Weights (Sum = 100%)
| Metric | Direction | Conservative | Balanced | Growth-oriented |
| --- | --- | ---: | ---: | ---: |
| `cagr_3yr` | Higher better | 10% | 25% | 35% |
| `sharpe_ratio` | Higher better | 15% | 25% | 25% |
| `ann_volatility_pct` | Lower better | 20% | 10% | 8% |
| `max_drawdown_abs` | Lower better | 15% | 10% | 10% |
| `var_95_pct` | Lower better | 10% | 5% | 4% |
| `cvar_95_pct` | Lower better | 15% | 10% | 8% |
| `expense_ratio_pct` | Lower better | 15% | 15% | 10% |
| **Total** | — | **100%** | **100%** | **100%** |

## Top Ranked Fund Per Peer Group & Profile
| profile         | peer_group       |   amfi_code | scheme_name                                   |   composite_score |
|:----------------|:-----------------|------------:|:----------------------------------------------|------------------:|
| Conservative    | Debt | Regular   |      120507 | ICICI Pru Liquid Fund - Regular - Growth      |             92.5  |
| Conservative    | Equity | Direct  |      119552 | SBI Bluechip Fund - Direct Plan - Growth      |             81.25 |
| Conservative    | Equity | Regular |      148567 | Mirae Asset Large Cap Fund - Regular - Growth |             83.85 |
| Balanced        | Debt | Regular   |      120507 | ICICI Pru Liquid Fund - Regular - Growth      |             92.5  |
| Balanced        | Equity | Direct  |      120504 | ICICI Pru Bluechip Fund - Direct - Growth     |             76.25 |
| Balanced        | Equity | Regular |      148567 | Mirae Asset Large Cap Fund - Regular - Growth |             88.08 |
| Growth-oriented | Debt | Regular   |      120507 | ICICI Pru Liquid Fund - Regular - Growth      |             95    |
| Growth-oriented | Equity | Direct  |      120504 | ICICI Pru Bluechip Fund - Direct - Growth     |             81.75 |
| Growth-oriented | Equity | Regular |      148567 | Mirae Asset Large Cap Fund - Regular - Growth |             90.42 |
