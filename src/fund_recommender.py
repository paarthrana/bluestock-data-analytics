"""D6 Component 3: Transparent Rule-Based Mutual Fund Recommendation Engine.

Uses the **revised Day 3 scorecard** (`fund_scorecard_revised.csv`, keeping
Alpha strictly excluded from recommendation scoring) combined with historical
tail-risk metrics (`data/processed/var_cvar_results.csv`).

Scores schemes **within identical `(category, plan)` peer groups** across three
educational investor profiles:
- **Conservative:** prioritizes lower volatility, drawdown, VaR, CVaR & expenses.
- **Balanced:** balances return, risk-adjusted performance, tail risk & expenses.
- **Growth-oriented:** prioritizes return & Sharpe while keeping downside penalties.

Disclaimer: Educational rule-based model on synthetic capstone data. Not financial advice.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCORECARD_PATH = PROJECT_ROOT / "fund_scorecard_revised.csv"
DEFAULT_VAR_PATH = PROJECT_ROOT / "data" / "processed" / "var_cvar_results.csv"
DEFAULT_OUTPUT_CSV = PROJECT_ROOT / "data" / "processed" / "fund_recommendations.csv"
DEFAULT_REPORT_MD = PROJECT_ROOT / "reports" / "fund_recommendation_methodology.md"

# Profile weights strictly sum to 1.00; Alpha is EXCLUDED from all profiles.
# Directions: higher_is_better = (cagr_3yr, sharpe_ratio)
#             lower_is_better  = (ann_volatility_pct, max_drawdown_abs, var_95_pct, cvar_95_pct, expense_ratio_pct)
PROFILE_WEIGHTS: dict[str, dict[str, float]] = {
    "Conservative": {
        "cagr_3yr": 0.10,
        "sharpe_ratio": 0.15,
        "ann_volatility_pct": 0.20,
        "max_drawdown_abs": 0.15,
        "var_95_pct": 0.10,
        "cvar_95_pct": 0.15,
        "expense_ratio_pct": 0.15,
    },
    "Balanced": {
        "cagr_3yr": 0.25,
        "sharpe_ratio": 0.25,
        "ann_volatility_pct": 0.10,
        "max_drawdown_abs": 0.10,
        "var_95_pct": 0.05,
        "cvar_95_pct": 0.10,
        "expense_ratio_pct": 0.15,
    },
    "Growth-oriented": {
        "cagr_3yr": 0.35,
        "sharpe_ratio": 0.25,
        "ann_volatility_pct": 0.08,
        "max_drawdown_abs": 0.10,
        "var_95_pct": 0.04,
        "cvar_95_pct": 0.08,
        "expense_ratio_pct": 0.10,
    },
}

HIGHER_IS_BETTER = frozenset({"cagr_3yr", "sharpe_ratio"})
LOWER_IS_BETTER = frozenset(
    {"ann_volatility_pct", "max_drawdown_abs", "var_95_pct", "cvar_95_pct", "expense_ratio_pct"}
)


def _normalize_peer_metric(series: pd.Series, higher_is_better: bool) -> pd.Series:
    """Normalize a peer-group metric to [0, 100] via average-tie percentile rank.

    Missing values remain ``NaN`` (never assigned an artificial best score).
    """
    valid = pd.to_numeric(series, errors="coerce")
    return valid.rank(pct=True, method="average", ascending=higher_is_better) * 100.0


def build_recommendations(
    scorecard_df: pd.DataFrame,
    var_df: pd.DataFrame,
    profiles: dict[str, dict[str, float]] = PROFILE_WEIGHTS,
) -> pd.DataFrame:
    """Score and rank funds within ``(category, plan)`` peer groups for each profile."""
    sc = scorecard_df.copy()
    sc["amfi_code"] = sc["amfi_code"].astype(str)
    vr = var_df.copy()
    vr["amfi_code"] = vr["amfi_code"].astype(str)

    merged = sc[
        [
            "amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan",
            "cagr_3yr", "sharpe_ratio", "expense_ratio_pct", "max_drawdown",
            "revised_composite_score", "revised_score_rank",
        ]
    ].merge(
        vr[["amfi_code", "var_95_pct", "cvar_95_pct", "ann_volatility_pct", "eligible"]],
        on="amfi_code",
        how="left",
    )
    # Positive magnitude for drawdown (higher abs drawdown -> worse / lower score)
    merged["max_drawdown_abs"] = merged["max_drawdown"].abs()
    required_metrics = list(HIGHER_IS_BETTER | LOWER_IS_BETTER)
    merged["rec_eligible"] = merged[required_metrics].notna().all(axis=1)

    all_rows: list[dict[str, Any]] = []
    for profile_name, weights in profiles.items():
        if abs(sum(weights.values()) - 1.0) > 1e-9:
            raise ValueError(f"Profile '{profile_name}' weights must sum to 1.0, got {sum(weights.values())}")

        for (cat, plan), grp in merged.groupby(["category", "plan"], sort=True):
            g = grp.copy()
            elig_mask = g["rec_eligible"]
            comp_cols: dict[str, pd.Series] = {}

            for metric in weights:
                col_name = f"score_{metric}"
                comp_cols[col_name] = pd.Series(np.nan, index=g.index, dtype=float)
                if elig_mask.any():
                    comp_cols[col_name].loc[elig_mask] = _normalize_peer_metric(
                        g.loc[elig_mask, metric], higher_is_better=(metric in HIGHER_IS_BETTER)
                    )

            for col_name, ser in comp_cols.items():
                g[col_name] = ser

            g["composite_score"] = np.nan
            if elig_mask.any():
                total = sum(weights[m] * g.loc[elig_mask, f"score_{m}"] for m in weights)
                g.loc[elig_mask, "composite_score"] = total.round(2)

            g["profile_rank"] = np.nan
            if elig_mask.any():
                g.loc[elig_mask, "profile_rank"] = (
                    g.loc[elig_mask, "composite_score"].rank(method="min", ascending=False).astype(int)
                )

            g = g.sort_values(
                ["rec_eligible", "composite_score", "amfi_code"],
                ascending=[False, False, True],
            )
            peer_size = int(elig_mask.sum())

            for _, r in g.iterrows():
                if bool(r["rec_eligible"]):
                    # Build concise, data-backed explanation naming strongest & weakest components
                    comp_map = {m: float(r[f"score_{m}"]) for m in weights}
                    best_m = max(comp_map, key=comp_map.get)
                    worst_m = min(comp_map, key=comp_map.get)
                    explanation = (
                        f"Ranked #{int(r['profile_rank'])}/{peer_size} in {cat} ({plan}) for {profile_name}: "
                        f"strongest on {best_m} ({comp_map[best_m]:.1f} pct), "
                        f"weakest on {worst_m} ({comp_map[worst_m]:.1f} pct). "
                        f"Alpha excluded (0/40 significant regressions)."
                    )
                else:
                    missing = [m for m in required_metrics if pd.isna(r[m])]
                    explanation = f"Not ranked — missing required metric(s): {', '.join(missing)}."

                all_rows.append(
                    {
                        "profile": profile_name,
                        "peer_group": f"{cat} | {plan}",
                        "peer_group_size": peer_size,
                        "amfi_code": r["amfi_code"],
                        "scheme_name": r["scheme_name"],
                        "fund_house": r["fund_house"],
                        "category": cat,
                        "sub_category": r["sub_category"],
                        "plan": plan,
                        "rec_eligible": bool(r["rec_eligible"]),
                        "profile_rank": int(r["profile_rank"]) if pd.notna(r["profile_rank"]) else pd.NA,
                        "composite_score": float(r["composite_score"]) if pd.notna(r["composite_score"]) else np.nan,
                        "score_cagr_3yr": round(float(r["score_cagr_3yr"]), 2) if pd.notna(r["score_cagr_3yr"]) else np.nan,
                        "score_sharpe_ratio": round(float(r["score_sharpe_ratio"]), 2) if pd.notna(r["score_sharpe_ratio"]) else np.nan,
                        "score_ann_volatility_pct": round(float(r["score_ann_volatility_pct"]), 2) if pd.notna(r["score_ann_volatility_pct"]) else np.nan,
                        "score_max_drawdown_abs": round(float(r["score_max_drawdown_abs"]), 2) if pd.notna(r["score_max_drawdown_abs"]) else np.nan,
                        "score_var_95_pct": round(float(r["score_var_95_pct"]), 2) if pd.notna(r["score_var_95_pct"]) else np.nan,
                        "score_cvar_95_pct": round(float(r["score_cvar_95_pct"]), 2) if pd.notna(r["score_cvar_95_pct"]) else np.nan,
                        "score_expense_ratio_pct": round(float(r["score_expense_ratio_pct"]), 2) if pd.notna(r["score_expense_ratio_pct"]) else np.nan,
                        "day3_revised_rank": int(r["revised_score_rank"]) if pd.notna(r["revised_score_rank"]) else pd.NA,
                        "explanation": explanation,
                    }
                )

    return pd.DataFrame(all_rows)


def run_fund_recommender(
    scorecard_path: Path = DEFAULT_SCORECARD_PATH,
    var_path: Path = DEFAULT_VAR_PATH,
    output_csv: Path = DEFAULT_OUTPUT_CSV,
    report_path: Path = DEFAULT_REPORT_MD,
) -> pd.DataFrame:
    """Execute rule-based recommendation engine and export CSV + methodology doc."""
    sc = pd.read_csv(scorecard_path, dtype={"amfi_code": str})
    vr = pd.read_csv(var_path, dtype={"amfi_code": str})
    recs = build_recommendations(sc, vr)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    recs.to_csv(output_csv, index=False)

    lines = [
        "# Fund Recommendation Engine Methodology (D6 — Component 3)",
        "",
        "**Educational rule-based ranking model — NOT financial advice.**",
        "",
        "## Key Design Choices",
        "- **Alpha excluded:** Uses the revised Day 3 scorecard foundation (`fund_scorecard_revised.csv`) paired with historical VaR/CVaR (`var_cvar_results.csv`). Alpha is excluded because `0/40` capstone regressions vs. synthetic PRI-scale `NIFTY100` were statistically significant (`max R² = 0.0028`).",
        "- **Peer-group comparison:** Ranks funds strictly **within identical `(category, plan)` peer groups** (`Equity | Regular`: 26, `Equity | Direct`: 8, `Debt | Regular`: 6) so Direct/Debt schemes never distort Regular/Equity rankings.",
        "- **Normalization:** Average-tie percentile rank (`rank(pct=True, method='average') * 100`). Higher `cagr_3yr` and `sharpe_ratio` improve scores; higher `ann_volatility_pct`, `max_drawdown_abs`, `var_95_pct`, `cvar_95_pct`, and `expense_ratio_pct` reduce scores.",
        "- **Missing values:** Never imputed as best/zero; ineligible rows receive `NaN` score and rank.",
        "",
        "## Exact Profile Weights (Sum = 100%)",
        "| Metric | Direction | Conservative | Balanced | Growth-oriented |",
        "| --- | --- | ---: | ---: | ---: |",
        "| `cagr_3yr` | Higher better | 10% | 25% | 35% |",
        "| `sharpe_ratio` | Higher better | 15% | 25% | 25% |",
        "| `ann_volatility_pct` | Lower better | 20% | 10% | 8% |",
        "| `max_drawdown_abs` | Lower better | 15% | 10% | 10% |",
        "| `var_95_pct` | Lower better | 10% | 5% | 4% |",
        "| `cvar_95_pct` | Lower better | 15% | 10% | 8% |",
        "| `expense_ratio_pct` | Lower better | 15% | 15% | 10% |",
        "| **Total** | — | **100%** | **100%** | **100%** |",
        "",
        "## Top Ranked Fund Per Peer Group & Profile",
        recs[recs["profile_rank"] == 1][["profile", "peer_group", "amfi_code", "scheme_name", "composite_score"]].to_markdown(index=False),
    ]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    LOGGER.info("Saved %d recommendation rows to %s and methodology to %s", len(recs), output_csv, report_path)
    return recs


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    out = run_fund_recommender()
    print(out[out["profile_rank"] == 1][["profile", "peer_group", "amfi_code", "scheme_name", "composite_score"]].to_string(index=False))
