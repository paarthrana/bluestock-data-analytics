"""D6 Component 1: Historical Simulation VaR & CVaR Risk Analytics.

Reads observed capstone NAV records read-only from ``database/bluestock_mf.db``
(strictly excluding live MFAPI NAV data, invalid/non-positive NAVs, and any
imputed rows). Expresses VaR and CVaR consistently as **positive loss %**.

Quantile convention:
    ``q = np.quantile(returns, 1 - confidence, method="linear")``
    ``VaR_pct = -q * 100.0``
    ``CVaR_pct = -returns[returns <= q].mean() * 100.0``
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

LOGGER = logging.getLogger(__name__)
sns.set_theme(style="whitegrid", context="notebook", font_scale=0.92)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "database" / "bluestock_mf.db"
DEFAULT_OUTPUT_CSV = PROJECT_ROOT / "data" / "processed" / "var_cvar_results.csv"
DEFAULT_CHARTS_DIR = PROJECT_ROOT / "reports" / "advanced_analytics"
DEFAULT_REPORT_MD = PROJECT_ROOT / "reports" / "var_cvar_analysis.md"

MIN_RETURN_OBSERVATIONS = 250
TRADING_DAYS_PER_YEAR = 252
DPI = 300


def compute_historical_var_cvar(
    daily_returns: pd.Series,
    confidence: float = 0.95,
    min_obs: int = MIN_RETURN_OBSERVATIONS,
) -> tuple[float, float]:
    """Compute historical simulation VaR and CVaR as positive loss percentages.

    Returns ``(np.nan, np.nan)`` when observations are fewer than ``min_obs``
    or contain no finite values — never substitutes zero for missing metrics.
    """
    r = pd.to_numeric(daily_returns, errors="coerce").dropna().to_numpy(dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < min_obs:
        return float("nan"), float("nan")

    alpha = 1.0 - confidence
    q = float(np.quantile(r, alpha, method="linear"))
    tail = r[r <= q]
    if len(tail) == 0:
        return float("nan"), float("nan")

    var_pct = -q * 100.0
    cvar_pct = -float(np.mean(tail)) * 100.0
    return round(var_pct, 6), round(cvar_pct, 6)


def compute_max_drawdown_pct(navs: pd.Series) -> float:
    """Compute maximum peak-to-trough drawdown as a negative percentage."""
    s = pd.to_numeric(navs, errors="coerce").dropna()
    s = s[s > 0]
    if len(s) < 2:
        return float("nan")
    dd = s / s.cummax() - 1.0
    return round(float(dd.min()) * 100.0, 6)


def compute_var_cvar_table(
    funds_df: pd.DataFrame,
    nav_df: pd.DataFrame,
    min_obs: int = MIN_RETURN_OBSERVATIONS,
) -> pd.DataFrame:
    """Compute daily VaR/CVaR (95%, 99%), annualised volatility & max DD per scheme."""
    rows: list[dict[str, Any]] = []

    clean_nav = nav_df.copy()
    clean_nav["date"] = pd.to_datetime(clean_nav["date"])
    clean_nav["nav"] = pd.to_numeric(clean_nav["nav"], errors="coerce")
    clean_nav = clean_nav[clean_nav["nav"].notna() & (clean_nav["nav"] > 0)].copy()
    if "is_imputed" in clean_nav.columns:
        clean_nav = clean_nav[clean_nav["is_imputed"] == 0].copy()

    for _, fund in funds_df.iterrows():
        code = str(fund["amfi_code"])
        grp = clean_nav[clean_nav["amfi_code"].astype(str) == code].sort_values("date").copy()
        if len(grp) < 2:
            rows.append(
                {
                    "amfi_code": code,
                    "scheme_name": fund["scheme_name"],
                    "fund_house": fund["fund_house"],
                    "category": fund["category"],
                    "sub_category": fund["sub_category"],
                    "plan": fund["plan"],
                    "risk_category": fund["risk_category"],
                    "num_nav_obs": int(len(grp)),
                    "num_return_obs": 0,
                    "date_min": None,
                    "date_max": None,
                    "eligible": False,
                    "mean_daily_return_pct": float("nan"),
                    "var_95_pct": float("nan"),
                    "var_99_pct": float("nan"),
                    "cvar_95_pct": float("nan"),
                    "cvar_99_pct": float("nan"),
                    "ann_volatility_pct": float("nan"),
                    "max_drawdown_pct": float("nan"),
                    "tail_obs_95": 0,
                    "tail_obs_99": 0,
                }
            )
            continue

        grp["daily_return"] = grp["nav"].pct_change()
        r = grp["daily_return"].dropna()
        n_ret = int(len(r))
        eligible = n_ret >= min_obs

        var95, cvar95 = compute_historical_var_cvar(r, confidence=0.95, min_obs=min_obs)
        var99, cvar99 = compute_historical_var_cvar(r, confidence=0.99, min_obs=min_obs)
        ann_vol = round(float(r.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR) * 100.0), 6) if n_ret >= 2 else float("nan")
        max_dd = compute_max_drawdown_pct(grp["nav"])
        tail95 = int((r <= np.quantile(r, 0.05, method="linear")).sum()) if eligible else 0
        tail99 = int((r <= np.quantile(r, 0.01, method="linear")).sum()) if eligible else 0

        rows.append(
            {
                "amfi_code": code,
                "scheme_name": fund["scheme_name"],
                "fund_house": fund["fund_house"],
                "category": fund["category"],
                "sub_category": fund["sub_category"],
                "plan": fund["plan"],
                "risk_category": fund["risk_category"],
                "num_nav_obs": int(len(grp)),
                "num_return_obs": n_ret,
                "date_min": str(grp["date"].min().date()),
                "date_max": str(grp["date"].max().date()),
                "eligible": eligible,
                "mean_daily_return_pct": round(float(r.mean() * 100.0), 6) if n_ret >= 1 else float("nan"),
                "var_95_pct": var95,
                "var_99_pct": var99,
                "cvar_95_pct": cvar95,
                "cvar_99_pct": cvar99,
                "ann_volatility_pct": ann_vol,
                "max_drawdown_pct": max_dd,
                "tail_obs_95": tail95,
                "tail_obs_99": tail99,
            }
        )

    out = pd.DataFrame(rows).sort_values(["eligible", "cvar_95_pct"], ascending=[False, False]).reset_index(drop=True)
    return out


def _generate_risk_charts(results: pd.DataFrame, scorecard_path: Path, charts_dir: Path) -> list[Path]:
    charts_dir.mkdir(parents=True, exist_ok=True)
    elig = results[results["eligible"]].copy()
    paths: list[Path] = []

    # 1. Top 15 riskiest schemes: VaR 95% vs VaR 99% vs CVaR 95% vs CVaR 99%
    top15 = elig.sort_values("cvar_95_pct", ascending=False).head(15).sort_values("cvar_95_pct", ascending=True)
    labels = [f"{s.split(' - ')[0][:24]} ({c[-3:]})" for s, c in zip(top15["scheme_name"], top15["amfi_code"])]
    y = np.arange(len(top15))
    fig, ax = plt.subplots(figsize=(12.2, 7.2))
    h = 0.20
    ax.barh(y - 1.5 * h, top15["var_95_pct"], height=h, color="#1f4e78", label="VaR 95% (daily loss %)")
    ax.barh(y - 0.5 * h, top15["cvar_95_pct"], height=h, color="#2e8b57", label="CVaR 95% (expected shortfall %)")
    ax.barh(y + 0.5 * h, top15["var_99_pct"], height=h, color="#d95f02", label="VaR 99% (daily loss %)")
    ax.barh(y + 1.5 * h, top15["cvar_99_pct"], height=h, color="#b22222", label="CVaR 99% (expected shortfall %)")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.3)
    ax.set_xlabel("Daily Tail Loss (%) — Positive Convention")
    ax.set_title("Top 15 Schemes by Daily Tail Risk: Historical VaR vs. CVaR (95% & 99%)", fontsize=12.5, fontweight="bold", pad=12)
    ax.legend(loc="lower right", frameon=True, fontsize=8.5)
    fig.text(0.5, 0.008, "Source: database/bluestock_mf.db (capstone fact_nav, n=1,149 daily returns/fund, 2022–2026). Linear quantile convention.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    p1 = charts_dir / "var_cvar_comparison_top15.png"
    fig.savefig(p1, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    paths.append(p1)

    # 2. Sub-category average VaR 95% & CVaR 95%
    sub_avg = elig.groupby("sub_category", as_index=False)[["var_95_pct", "cvar_95_pct", "var_99_pct", "cvar_99_pct"]].mean()
    sub_avg = sub_avg.sort_values("cvar_95_pct", ascending=True)
    fig, ax = plt.subplots(figsize=(11, 5.8))
    ys = np.arange(len(sub_avg))
    ax.barh(ys - 0.19, sub_avg["var_95_pct"], height=0.36, color="#1f4e78", label="Avg VaR 95%")
    ax.barh(ys + 0.19, sub_avg["cvar_95_pct"], height=0.36, color="#d95f02", label="Avg CVaR 95%")
    for i, r in enumerate(sub_avg.itertuples()):
        ax.text(r.cvar_95_pct + 0.04, i + 0.19, f"{r.cvar_95_pct:.2f}%", va="center", fontsize=7.5)
    ax.set_yticks(ys)
    ax.set_yticklabels(sub_avg["sub_category"], fontsize=9)
    ax.set_xlabel("Average Daily Loss (%)")
    ax.set_title("Average Historical VaR 95% & CVaR 95% by Fund Sub-Category", fontsize=12.5, fontweight="bold", pad=12)
    ax.legend(frameon=True)
    fig.tight_layout()
    p2 = charts_dir / "var_cvar_by_subcategory.png"
    fig.savefig(p2, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    paths.append(p2)

    # 3. Risk-Return Scatter: 3Y CAGR vs. CVaR 95%
    if scorecard_path.exists():
        sc = pd.read_csv(scorecard_path, dtype={"amfi_code": str})
        merged = elig.merge(sc[["amfi_code", "cagr_3yr", "sharpe_ratio"]], on="amfi_code", how="left")
        merged["cagr_3yr_pct"] = merged["cagr_3yr"] * 100.0
        fig, ax = plt.subplots(figsize=(10.8, 6.0))
        sns.scatterplot(
            data=merged,
            x="cvar_95_pct",
            y="cagr_3yr_pct",
            hue="category",
            style="plan",
            size="ann_volatility_pct",
            sizes=(40, 280),
            alpha=0.85,
            palette={"Equity": "#1f4e78", "Debt": "#2e8b57"},
            ax=ax,
        )
        ax.set_xlabel("Daily CVaR 95% (Expected Shortfall Loss %, lower = safer)")
        ax.set_ylabel("3-Year CAGR (%)")
        ax.set_title("Risk-Return Profile: 3-Year CAGR vs. Historical CVaR 95% (40 Schemes)", fontsize=12.5, fontweight="bold", pad=12)
        ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8, frameon=True)
        fig.tight_layout()
        p3 = charts_dir / "risk_return_cvar_scatter.png"
        fig.savefig(p3, dpi=DPI, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        paths.append(p3)

    return paths


def run_risk_analytics(
    db_path: Path = DEFAULT_DB_PATH,
    output_csv: Path = DEFAULT_OUTPUT_CSV,
    charts_dir: Path = DEFAULT_CHARTS_DIR,
    report_path: Path = DEFAULT_REPORT_MD,
    scorecard_path: Path = PROJECT_ROOT / "fund_scorecard_revised.csv",
) -> tuple[pd.DataFrame, list[Path]]:
    """Run full VaR/CVaR historical risk pipeline and save CSV, charts, and report."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only = ON;")
        funds = pd.read_sql(
            "SELECT amfi_code, scheme_name, fund_house, category, sub_category, plan, risk_category FROM dim_fund ORDER BY amfi_code",
            conn,
        )
        nav = pd.read_sql(
            """
            SELECT n.amfi_code, d.date, n.nav, n.is_imputed
            FROM fact_nav n
            INNER JOIN dim_date d ON n.date_key = d.date_key
            WHERE n.nav > 0 AND n.is_imputed = 0
            ORDER BY n.amfi_code, d.date
            """,
            conn,
        )
    finally:
        conn.close()

    results = compute_var_cvar_table(funds, nav, min_obs=MIN_RETURN_OBSERVATIONS)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(output_csv, index=False)

    chart_paths = _generate_risk_charts(results, scorecard_path, charts_dir)

    # Write focused markdown analysis report
    elig = results[results["eligible"]]
    top5_risk = elig.sort_values("cvar_99_pct", ascending=False).head(5)
    low5_risk = elig.sort_values("cvar_99_pct", ascending=True).head(5)

    lines = [
        "# Historical VaR & CVaR Risk Analytics Report (D6 — Component 1)",
        "",
        f"- **Data Source:** `database/bluestock_mf.db` (`fact_nav` + `dim_fund` + `dim_date`, read-only; capstone data strictly separated from live MFAPI NAVs)",
        f"- **Schemes Analysed:** `{len(results)}` total (`{len(elig)}` eligible with `>= {MIN_RETURN_OBSERVATIONS}` trading return observations)",
        f"- **Date Range:** `{elig['date_min'].min()}` to `{elig['date_max'].max()}` (`{elig['num_return_obs'].min()}`–`{elig['num_return_obs'].max()}` daily returns/fund)",
        "- **Loss Sign Convention:** Positive loss percentages (`VaR 95% = 2.0%` means 5% worst daily losses exceed `2.0%`).",
        "- **Quantile Convention:** Linear interpolation (`np.quantile(r, 1 - confidence, method='linear')`); `CVaR = -mean(r[r <= q]) * 100`.",
        "",
        "## Highest Tail-Risk Schemes (by Daily CVaR 99%)",
        "| Code | Scheme | Sub-Category | VaR 95% | CVaR 95% | VaR 99% | CVaR 99% | Ann. Vol | Max DD |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in top5_risk.itertuples():
        lines.append(
            f"| `{r.amfi_code}` | {r.scheme_name} | {r.sub_category} | {r.var_95_pct:.2f}% | {r.cvar_95_pct:.2f}% | {r.var_99_pct:.2f}% | {r.cvar_99_pct:.2f}% | {r.ann_volatility_pct:.2f}% | {r.max_drawdown_pct:.2f}% |"
        )

    lines.extend([
        "",
        "## Lowest Tail-Risk Schemes (by Daily CVaR 99%)",
        "| Code | Scheme | Sub-Category | VaR 95% | CVaR 95% | VaR 99% | CVaR 99% | Ann. Vol | Max DD |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for r in low5_risk.itertuples():
        lines.append(
            f"| `{r.amfi_code}` | {r.scheme_name} | {r.sub_category} | {r.var_95_pct:.2f}% | {r.cvar_95_pct:.2f}% | {r.var_99_pct:.2f}% | {r.cvar_99_pct:.2f}% | {r.ann_volatility_pct:.2f}% | {r.max_drawdown_pct:.2f}% |"
        )

    lines.extend([
        "",
        "## Limitations of Historical Simulation VaR / CVaR",
        "1. **Backward-looking assumption:** Assumes the empirical return distribution from `2022–2026` repeats unchanged.",
        "2. **Small extreme tail sample:** At `99%` confidence over `1,149` observations, only `~12` tail observations drive `CVaR 99%`, creating sampling noise.",
        "3. **No regime-shift modeling:** Cannot anticipate structural liquidity shocks or policy changes unseen in the window.",
        "4. **Synthetic capstone series:** Returns derive from anchored/simulated capstone NAVs rather than live market crashes.",
        "",
        "## Visualisations",
        *[f"- `reports/advanced_analytics/{p.name}`" for p in chart_paths],
    ])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    LOGGER.info("Saved VaR/CVaR CSV (%d rows), %d charts, and %s", len(results), len(chart_paths), report_path)
    return results, chart_paths


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    df_res, _ = run_risk_analytics()
    print(df_res[["amfi_code", "scheme_name", "var_95_pct", "cvar_95_pct", "var_99_pct", "cvar_99_pct"]].head(5).to_string(index=False))
