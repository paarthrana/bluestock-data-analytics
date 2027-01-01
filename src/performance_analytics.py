"""Day 3 Mutual Fund Performance Analytics Engine.

Uses ONLY the Day 2 SQLite capstone dataset (``database/bluestock_mf.db``:
``dim_fund``, ``dim_date``, ``fact_nav``) and the cleaned capstone benchmark
series (``data/processed/clean_benchmark_indices.csv``). Does NOT mix live
MFAPI NAV data into capstone metrics.

Run from repository root:
    python3 src/performance_analytics.py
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
from scipy import stats

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "database" / "bluestock_mf.db"
DEFAULT_BENCHMARK_PATH = PROJECT_ROOT / "data" / "processed" / "clean_benchmark_indices.csv"
DEFAULT_REPORTS_DIR = PROJECT_ROOT / "reports"

ANNUAL_RISK_FREE_RATE = 0.065
TRADING_DAYS_PER_YEAR = 252
CALENDAR_DAYS_PER_YEAR = 365.25

SCORECARD_WEIGHTS: dict[str, float] = {
    "cagr_3yr": 0.30,
    "sharpe_ratio": 0.25,
    "annualised_alpha": 0.20,
    "expense_ratio_pct": 0.15,  # inverse (lower is better)
    "max_drawdown": 0.10,       # inverse of |drawdown| (closer to 0 is better)
}

# Revised weights excluding statistically insignificant Alpha (0/40 p < 0.05, max R^2 = 0.002793).
# Renormalised from remaining 80% weight: 30/80=37.5%, 25/80=31.25%, 15/80=18.75%, 10/80=12.5%.
REVISED_SCORECARD_WEIGHTS: dict[str, float] = {
    "cagr_3yr": 0.375,
    "sharpe_ratio": 0.3125,
    "expense_ratio_pct": 0.1875,  # inverse (lower is better)
    "max_drawdown": 0.125,        # inverse of |drawdown| (closer to 0 is better)
}


def daily_risk_free_rate(annual_rate: float = ANNUAL_RISK_FREE_RATE, periods: int = TRADING_DAYS_PER_YEAR) -> float:
    """Convert an annual risk-free rate into its compound daily equivalent."""
    return float((1.0 + annual_rate) ** (1.0 / periods) - 1.0)


def load_capstone_data(
    db_path: Path = DEFAULT_DB_PATH,
    benchmark_path: Path = DEFAULT_BENCHMARK_PATH,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load funds, observed capstone NAV history (read-only), and benchmark indices."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only = ON;")
        funds = pd.read_sql(
            """
            SELECT fund_key, amfi_code, live_mfapi_code, fund_house, scheme_name,
                   category, sub_category, plan, benchmark, expense_ratio_pct, risk_category
            FROM dim_fund
            ORDER BY amfi_code
            """,
            conn,
        )
        nav = pd.read_sql(
            """
            SELECT n.fund_key, n.amfi_code, d.date, n.nav, n.is_imputed
            FROM fact_nav n
            INNER JOIN dim_date d ON n.date_key = d.date_key
            WHERE n.nav > 0 AND n.is_imputed = 0
            ORDER BY n.amfi_code, d.date
            """,
            conn,
        )
    finally:
        conn.close()

    nav["date"] = pd.to_datetime(nav["date"])
    benchmarks = pd.read_csv(benchmark_path)
    benchmarks["date"] = pd.to_datetime(benchmarks["date"])
    benchmarks = benchmarks[benchmarks["close_value"] > 0].sort_values(["index_name", "date"]).reset_index(drop=True)
    return funds, nav, benchmarks


def compute_daily_returns(nav_df: pd.DataFrame, value_col: str = "nav", group_col: str = "amfi_code") -> pd.DataFrame:
    """Compute per-scheme daily simple returns: (NAV_t / NAV_{t-1}) - 1."""
    out = nav_df.copy()
    out = out[out[value_col].notna() & (out[value_col] > 0)].copy()
    if "is_imputed" in out.columns:
        out = out[out["is_imputed"] == 0].copy()
    out = out.sort_values([group_col, "date"], kind="mergesort").reset_index(drop=True)
    out["daily_return"] = out.groupby(group_col)[value_col].pct_change()
    return out


def compute_return_summary(returns_df: pd.DataFrame, group_col: str = "amfi_code") -> pd.DataFrame:
    """Compute descriptive statistics and extreme return flags per scheme."""
    rows: list[dict[str, Any]] = []
    for code, grp in returns_df.groupby(group_col, sort=True):
        r = grp["daily_return"].dropna()
        rows.append(
            {
                "amfi_code": str(code),
                "obs_days": int(len(grp)),
                "return_obs": int(len(r)),
                "date_min": str(grp["date"].min().date()),
                "date_max": str(grp["date"].max().date()),
                "mean_daily_return": float(r.mean()) if not r.empty else np.nan,
                "std_daily_return": float(r.std(ddof=1)) if len(r) > 1 else np.nan,
                "ann_volatility": float(r.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)) if len(r) > 1 else np.nan,
                "min_daily_return": float(r.min()) if not r.empty else np.nan,
                "p5_daily_return": float(r.quantile(0.05)) if not r.empty else np.nan,
                "median_daily_return": float(r.median()) if not r.empty else np.nan,
                "p95_daily_return": float(r.quantile(0.95)) if not r.empty else np.nan,
                "max_daily_return": float(r.max()) if not r.empty else np.nan,
                "skewness": float(r.skew()) if len(r) > 2 else np.nan,
                "kurtosis": float(r.kurt()) if len(r) > 3 else np.nan,
                "extreme_days_gt_5pct": int((r.abs() > 0.05).sum()) if not r.empty else 0,
            }
        )
    return pd.DataFrame(rows)


def compute_cagr(
    dates: pd.Series,
    navs: pd.Series,
    years: float,
    end_date: pd.Timestamp | None = None,
) -> float:
    """Compute CAGR over actual elapsed calendar days without extrapolating.

    Formula: (NAV_end / NAV_start) ** (365.25 / elapsed_days) - 1.
    Returns ``np.nan`` if the series lacks history back to ``end_date - years*365.25``.
    """
    clean = pd.DataFrame({"date": pd.to_datetime(dates), "nav": pd.to_numeric(navs, errors="coerce")})
    clean = clean.dropna().sort_values("date")
    clean = clean[clean["nav"] > 0].reset_index(drop=True)
    if len(clean) < 2:
        return float("nan")

    ref_end = pd.Timestamp(end_date) if end_date is not None else clean["date"].iloc[-1]
    end_candidates = clean[clean["date"] <= ref_end]
    if end_candidates.empty:
        return float("nan")
    end_row = end_candidates.iloc[-1]
    target_start = end_row["date"] - pd.Timedelta(days=round(years * CALENDAR_DAYS_PER_YEAR))

    # Require at least one actual observation on or before target_start (no extrapolation)
    start_candidates = clean[clean["date"] <= target_start]
    if start_candidates.empty:
        return float("nan")
    start_row = start_candidates.iloc[-1]

    elapsed_days = (end_row["date"] - start_row["date"]).days
    if elapsed_days <= 0 or start_row["nav"] <= 0:
        return float("nan")
    return float((end_row["nav"] / start_row["nav"]) ** (CALENDAR_DAYS_PER_YEAR / elapsed_days) - 1.0)


def compute_sharpe_ratio(
    daily_returns: pd.Series,
    annual_rf: float = ANNUAL_RISK_FREE_RATE,
    periods: int = TRADING_DAYS_PER_YEAR,
) -> float:
    """Annualised Sharpe Ratio using daily compound risk-free rate and sample std (ddof=1).

    Sharpe = mean(daily_return - daily_rf) / std(daily_return, ddof=1) * sqrt(252)
    """
    r = pd.to_numeric(daily_returns, errors="coerce").dropna()
    if len(r) < 2:
        return float("nan")
    rf_daily = daily_risk_free_rate(annual_rf, periods)
    excess = r - rf_daily
    vol = float(r.std(ddof=1))
    if not np.isfinite(vol) or vol <= 0:
        return float("nan")
    return float(excess.mean() / vol * np.sqrt(periods))


def compute_sortino_ratio(
    daily_returns: pd.Series,
    annual_rf: float = ANNUAL_RISK_FREE_RATE,
    periods: int = TRADING_DAYS_PER_YEAR,
) -> float:
    """Annualised Sortino Ratio using downside deviation of negative daily returns.

    Downside deviation = sqrt(mean(r_neg ** 2)) where r_neg = r[r < 0].
    Safely returns NaN if fewer than 2 negative returns or zero downside deviation.
    """
    r = pd.to_numeric(daily_returns, errors="coerce").dropna()
    if len(r) < 2:
        return float("nan")
    r_neg = r[r < 0]
    if len(r_neg) < 2:
        return float("nan")
    dd = float(np.sqrt(np.mean(np.square(r_neg.to_numpy(dtype=float)))))
    if not np.isfinite(dd) or dd <= 0:
        return float("nan")
    rf_daily = daily_risk_free_rate(annual_rf, periods)
    excess_mean = float((r - rf_daily).mean())
    return float(excess_mean / dd * np.sqrt(periods))


def compute_alpha_beta(
    fund_returns: pd.Series,
    benchmark_returns: pd.Series,
    periods: int = TRADING_DAYS_PER_YEAR,
) -> dict[str, float | int]:
    """Run OLS regression (fund ~ benchmark) via scipy.stats.linregress."""
    aligned = pd.concat(
        [pd.to_numeric(fund_returns, errors="coerce"), pd.to_numeric(benchmark_returns, errors="coerce")],
        axis=1,
        keys=["fund", "bm"],
    ).dropna()
    n = len(aligned)
    if n < 3 or aligned["bm"].std(ddof=1) == 0:
        return {
            "beta": float("nan"),
            "daily_alpha": float("nan"),
            "annualised_alpha": float("nan"),
            "r_squared": float("nan"),
            "p_value": float("nan"),
            "std_err": float("nan"),
            "sample_size": int(n),
        }
    res = stats.linregress(aligned["bm"].to_numpy(dtype=float), aligned["fund"].to_numpy(dtype=float))
    return {
        "beta": float(res.slope),
        "daily_alpha": float(res.intercept),
        "annualised_alpha": float(res.intercept * periods),
        "r_squared": float(res.rvalue ** 2),
        "p_value": float(res.pvalue),
        "std_err": float(res.stderr),
        "sample_size": int(n),
    }


def compute_max_drawdown(dates: pd.Series, navs: pd.Series) -> dict[str, Any]:
    """Compute maximum drawdown, peak/trough dates, and recovery status."""
    df = pd.DataFrame({"date": pd.to_datetime(dates), "nav": pd.to_numeric(navs, errors="coerce")})
    df = df.dropna().sort_values("date")
    df = df[df["nav"] > 0].reset_index(drop=True)
    if df.empty:
        return {
            "max_drawdown": float("nan"),
            "peak_date": None,
            "trough_date": None,
            "recovery_date": None,
            "recovery_status": "Insufficient Data",
            "days_peak_to_trough": None,
            "days_to_recovery": None,
        }

    df["running_max"] = df["nav"].cummax()
    df["drawdown"] = df["nav"] / df["running_max"] - 1.0

    trough_idx = int(df["drawdown"].idxmin())
    max_dd = float(df.at[trough_idx, "drawdown"])
    trough_date = df.at[trough_idx, "date"]

    peak_nav = float(df.at[trough_idx, "running_max"])
    peak_slice = df.iloc[: trough_idx + 1]
    peak_idx = int(peak_slice[peak_slice["nav"] == peak_nav].index[0])
    peak_date = df.at[peak_idx, "date"]

    post_trough = df.iloc[trough_idx + 1 :]
    recovered = post_trough[post_trough["nav"] >= peak_nav]
    if not recovered.empty:
        recovery_date = recovered.iloc[0]["date"]
        recovery_status = "Recovered"
        days_to_recovery = int((recovery_date - trough_date).days)
        rec_str = str(recovery_date.date())
    else:
        recovery_status = "Not Recovered" if max_dd < 0 else "No Drawdown"
        days_to_recovery = None
        rec_str = None

    return {
        "max_drawdown": max_dd,
        "peak_date": str(peak_date.date()),
        "trough_date": str(trough_date.date()),
        "recovery_date": rec_str,
        "recovery_status": recovery_status,
        "days_peak_to_trough": int((trough_date - peak_date).days),
        "days_to_recovery": days_to_recovery,
    }


def compute_tracking_error(
    fund_returns: pd.Series,
    benchmark_returns: pd.Series,
    periods: int = TRADING_DAYS_PER_YEAR,
) -> float:
    """Annualised tracking error: std(fund_return - bm_return, ddof=1) * sqrt(252)."""
    aligned = pd.concat(
        [pd.to_numeric(fund_returns, errors="coerce"), pd.to_numeric(benchmark_returns, errors="coerce")],
        axis=1,
        keys=["fund", "bm"],
    ).dropna()
    if len(aligned) < 2:
        return float("nan")
    active = aligned["fund"] - aligned["bm"]
    return float(active.std(ddof=1) * np.sqrt(periods))


def build_fund_scorecard(metrics_df: pd.DataFrame) -> pd.DataFrame:
    """Compute 0-100 composite scorecard using average-tie percentile ranking.

    Weights:
      30% 3-year CAGR percentile (higher is better)
      25% Sharpe ratio percentile (higher is better)
      20% Annualised alpha percentile (higher is better)
      15% Expense ratio inverse percentile (lower is better)
      10% Max drawdown inverse percentile (less negative / closer to 0 is better)

    Only schemes with all 5 required inputs non-null receive a composite score.
    """
    required = list(SCORECARD_WEIGHTS.keys())
    out = metrics_df.copy()
    out["score_eligible"] = out[required].notna().all(axis=1)

    elig = out[out["score_eligible"]].copy()
    if not elig.empty:
        elig["pct_cagr_3yr"] = elig["cagr_3yr"].rank(pct=True, method="average", ascending=True) * 100.0
        elig["pct_sharpe"] = elig["sharpe_ratio"].rank(pct=True, method="average", ascending=True) * 100.0
        elig["pct_alpha"] = elig["annualised_alpha"].rank(pct=True, method="average", ascending=True) * 100.0
        # Lower expense ratio -> higher score
        elig["pct_expense_inv"] = elig["expense_ratio_pct"].rank(pct=True, method="average", ascending=False) * 100.0
        # Less negative max_drawdown (e.g. -0.05 > -0.35) -> higher score
        elig["pct_max_dd_inv"] = elig["max_drawdown"].rank(pct=True, method="average", ascending=True) * 100.0

        elig["composite_score"] = (
            0.30 * elig["pct_cagr_3yr"]
            + 0.25 * elig["pct_sharpe"]
            + 0.20 * elig["pct_alpha"]
            + 0.15 * elig["pct_expense_inv"]
            + 0.10 * elig["pct_max_dd_inv"]
        ).round(2)

        elig["score_rank"] = elig["composite_score"].rank(method="min", ascending=False).astype(int)

        score_cols = [
            "pct_cagr_3yr",
            "pct_sharpe",
            "pct_alpha",
            "pct_expense_inv",
            "pct_max_dd_inv",
            "composite_score",
            "score_rank",
        ]
        for col in score_cols:
            out[col] = np.nan
            out.loc[elig.index, col] = elig[col]
    else:
        for col in (
            "pct_cagr_3yr",
            "pct_sharpe",
            "pct_alpha",
            "pct_expense_inv",
            "pct_max_dd_inv",
            "composite_score",
            "score_rank",
        ):
            out[col] = np.nan

    out = out.sort_values(["score_eligible", "composite_score"], ascending=[False, False]).reset_index(drop=True)
    return out


def build_revised_fund_scorecard(metrics_df: pd.DataFrame) -> pd.DataFrame:
    """Compute revised 0-100 composite scorecard EXCLUDING Alpha.

    Renormalised weights (sum = 1.00):
      37.50% 3-year CAGR percentile (higher is better)
      31.25% Sharpe ratio percentile (higher is better)
      18.75% Expense ratio inverse percentile (lower is better)
      12.50% Max drawdown inverse percentile (less negative / closer to 0 is better)

    Retains all Alpha/Beta regression diagnostic columns (beta, annualised_alpha,
    r_squared, p_value, regression_n) for auditability while excluding Alpha from
    scoring. Uses average-tie percentile ranking (method='average').
    """
    required = list(REVISED_SCORECARD_WEIGHTS.keys())
    out = metrics_df.copy()
    out["benchmark_type"] = "synthetic PRI-scale (not official TRI)"
    out["revised_score_eligible"] = out[required].notna().all(axis=1)

    score_cols = [
        "rev_pct_cagr_3yr",
        "rev_pct_sharpe",
        "rev_pct_expense_inv",
        "rev_pct_max_dd_inv",
        "revised_composite_score",
        "revised_score_rank",
    ]
    for col in score_cols:
        out[col] = np.nan

    elig = out[out["revised_score_eligible"]].copy()
    if not elig.empty:
        elig["rev_pct_cagr_3yr"] = elig["cagr_3yr"].rank(pct=True, method="average", ascending=True) * 100.0
        elig["rev_pct_sharpe"] = elig["sharpe_ratio"].rank(pct=True, method="average", ascending=True) * 100.0
        elig["rev_pct_expense_inv"] = elig["expense_ratio_pct"].rank(pct=True, method="average", ascending=False) * 100.0
        elig["rev_pct_max_dd_inv"] = elig["max_drawdown"].rank(pct=True, method="average", ascending=True) * 100.0

        elig["revised_composite_score"] = (
            REVISED_SCORECARD_WEIGHTS["cagr_3yr"] * elig["rev_pct_cagr_3yr"]
            + REVISED_SCORECARD_WEIGHTS["sharpe_ratio"] * elig["rev_pct_sharpe"]
            + REVISED_SCORECARD_WEIGHTS["expense_ratio_pct"] * elig["rev_pct_expense_inv"]
            + REVISED_SCORECARD_WEIGHTS["max_drawdown"] * elig["rev_pct_max_dd_inv"]
        ).round(2)
        elig["revised_score_rank"] = elig["revised_composite_score"].rank(method="min", ascending=False).astype(int)

        for col in score_cols:
            out.loc[elig.index, col] = elig[col]

    out = out.sort_values(
        ["revised_score_eligible", "revised_composite_score", "amfi_code"],
        ascending=[False, False, True],
    ).reset_index(drop=True)
    return out


def build_scorecard_comparison(
    original_scorecard: pd.DataFrame,
    revised_scorecard: pd.DataFrame,
) -> pd.DataFrame:
    """Compare original (with Alpha) vs revised (without Alpha) rankings and scores."""
    orig_cols = [
        "amfi_code",
        "scheme_name",
        "fund_house",
        "category",
        "sub_category",
        "plan",
        "cagr_3yr",
        "cagr_5yr",
        "sharpe_ratio",
        "annualised_alpha",
        "beta",
        "r_squared",
        "p_value",
        "regression_n",
        "expense_ratio_pct",
        "max_drawdown",
        "pct_alpha",
        "composite_score",
        "score_rank",
    ]
    rev_cols = [
        "amfi_code",
        "revised_composite_score",
        "revised_score_rank",
        "revised_score_eligible",
    ]
    orig = original_scorecard[orig_cols].copy()
    orig["amfi_code"] = orig["amfi_code"].astype(str)
    rev = revised_scorecard[rev_cols].copy()
    rev["amfi_code"] = rev["amfi_code"].astype(str)

    comp = orig.merge(rev, on="amfi_code", how="inner")
    comp = comp.rename(
        columns={
            "composite_score": "original_score",
            "score_rank": "original_rank",
            "revised_composite_score": "revised_score",
            "revised_score_rank": "revised_rank",
        }
    )
    comp["score_delta"] = (comp["revised_score"] - comp["original_score"]).round(2)
    # Positive rank_change = moved UP (improved, e.g., rank 5 -> rank 3 gives +2)
    comp["rank_change"] = (comp["original_rank"] - comp["revised_rank"]).astype("Int64")

    def _explain(row: pd.Series) -> str:
        rc = row["rank_change"]
        if pd.isna(rc) or int(rc) == 0:
            return "Unchanged rank; excluding Alpha had neutral net effect."
        direction = "Moved up" if int(rc) > 0 else "Moved down"
        alpha_desc = "lower Alpha percentile boosted score" if int(rc) > 0 else "higher Alpha percentile lowered score"
        return (
            f"{direction} {abs(int(rc))} spot(s) ({int(row['original_rank'])} -> {int(row['revised_rank'])}); "
            f"removing Alpha (pct={row['pct_alpha']:.1f}) — {alpha_desc} after renormalising remaining 4 metrics."
        )

    comp["movement_explanation"] = comp.apply(_explain, axis=1)
    comp["benchmark_type"] = "synthetic PRI-scale (not official TRI)"
    comp = comp.sort_values(["revised_rank", "original_rank"], ascending=[True, True]).reset_index(drop=True)
    return comp


def plot_return_distributions(returns_df: pd.DataFrame, output_path: Path) -> Path:
    """Save diagnostic daily return distribution plot across all 40 schemes."""
    r_pct = returns_df["daily_return"].dropna() * 100.0
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), dpi=150)

    axes[0].hist(r_pct, bins=80, color="#1f77b4", alpha=0.82, edgecolor="white", linewidth=0.3)
    axes[0].axvline(r_pct.mean(), color="#d62728", linestyle="--", linewidth=1.2, label=f"Mean: {r_pct.mean():.3f}%")
    axes[0].axvline(0, color="#333333", linestyle=":", linewidth=1.0)
    axes[0].set_title("Daily Return Distribution (All 40 Schemes)", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("Daily Return (%)")
    axes[0].set_ylabel("Frequency")
    axes[0].legend(frameon=False)
    axes[0].grid(axis="y", alpha=0.25)

    # Boxplot by asset class / subset — plot top volatility distribution summary
    scheme_vol = returns_df.groupby("amfi_code")["daily_return"].std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR) * 100.0
    axes[1].hist(scheme_vol.dropna(), bins=16, color="#2ca02c", alpha=0.82, edgecolor="white")
    axes[1].set_title("Annualised Volatility Across 40 Schemes", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("Annualised Std Dev (%)")
    axes[1].set_ylabel("Scheme Count")
    axes[1].grid(axis="y", alpha=0.25)

    fig.suptitle("Bluestock MF Analytics — Return & Volatility Diagnostics (Capstone NAV)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_benchmark_comparison(
    nav_df: pd.DataFrame,
    benchmarks_df: pd.DataFrame,
    top_schemes: pd.DataFrame,
    output_path: Path,
    end_date: pd.Timestamp | None = None,
) -> tuple[Path, str, str]:
    """Plot top 5 eligible funds vs NIFTY50 & NIFTY100 normalized to 100 over common 3Y window."""
    ref_end = pd.Timestamp(end_date) if end_date is not None else nav_df["date"].max()
    target_start = ref_end - pd.Timedelta(days=round(3 * CALENDAR_DAYS_PER_YEAR))

    # Build wide close table for common dates
    n50 = benchmarks_df[benchmarks_df["index_name"] == "NIFTY50"].set_index("date")["close_value"]
    n100 = benchmarks_df[benchmarks_df["index_name"] == "NIFTY100"].set_index("date")["close_value"]

    series_dict: dict[str, pd.Series] = {}
    for _, row in top_schemes.head(5).iterrows():
        code = str(row["amfi_code"])
        short_name = str(row["scheme_name"]).split(" - ")[0][:28]
        s = nav_df[nav_df["amfi_code"] == code].set_index("date")["nav"]
        series_dict[f"{short_name} ({code})"] = s
    series_dict["NIFTY 50 (PRI-scale)"] = n50
    series_dict["NIFTY 100 (PRI-scale)"] = n100

    combined = pd.DataFrame(series_dict).dropna()
    combined = combined[combined.index <= ref_end]
    start_candidates = combined.index[combined.index >= target_start]
    start_dt = start_candidates[0] if len(start_candidates) > 0 else combined.index[0]
    window = combined[combined.index >= start_dt]
    norm = window / window.iloc[0] * 100.0

    fig, ax = plt.subplots(figsize=(12.5, 6.2), dpi=150)
    palette = ["#1f77b4", "#2ca02c", "#ff7f0e", "#9467bd", "#17becf"]
    for i, col in enumerate(norm.columns):
        if col.startswith("NIFTY 50"):
            ax.plot(norm.index, norm[col], color="#111111", linestyle="--", linewidth=2.0, label=col)
        elif col.startswith("NIFTY 100"):
            ax.plot(norm.index, norm[col], color="#d62728", linestyle="-.", linewidth=2.0, label=col)
        else:
            ax.plot(norm.index, norm[col], color=palette[i % len(palette)], linewidth=1.6, alpha=0.92, label=col)

    ax.axhline(100, color="#666666", linestyle=":", linewidth=0.9)
    ax.set_title(
        "Top 5 Scored Funds vs. NIFTY 50 & NIFTY 100 (Normalized Growth, Base = 100)",
        fontsize=12.5,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Date")
    ax.set_ylabel("Cumulative Growth Index (Base = 100)")
    ax.legend(loc="upper left", fontsize=8.5, frameon=True, framealpha=0.9)
    ax.grid(alpha=0.25)

    start_str, end_str = str(window.index.min().date()), str(window.index.max().date())
    fig.text(
        0.5,
        0.01,
        f"Window: {start_str} to {end_str} ({len(window)} trading days) | Source: Capstone SQLite fact_nav vs 10_benchmark_indices.csv (unlabelled PRI-scale synthetic series, NOT official TRI).",
        ha="center",
        fontsize=8,
        color="#555555",
    )
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path, start_str, end_str


def run_performance_analytics(
    db_path: Path = DEFAULT_DB_PATH,
    benchmark_path: Path = DEFAULT_BENCHMARK_PATH,
    root_dir: Path = PROJECT_ROOT,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
) -> dict[str, Any]:
    """Execute full Day 3 performance analytics pipeline and export deliverables."""
    funds, nav, benchmarks = load_capstone_data(db_path, benchmark_path)
    returns_df = compute_daily_returns(nav, value_col="nav", group_col="amfi_code")
    ret_summary = compute_return_summary(returns_df, group_col="amfi_code")

    bm_ret = compute_daily_returns(benchmarks, value_col="close_value", group_col="index_name")
    n100_ret = bm_ret[bm_ret["index_name"] == "NIFTY100"].set_index("date")["daily_return"]
    n50_ret = bm_ret[bm_ret["index_name"] == "NIFTY50"].set_index("date")["daily_return"]

    common_end_date = nav["date"].max()
    metrics_rows: list[dict[str, Any]] = []
    alpha_beta_rows: list[dict[str, Any]] = []
    drawdown_rows: list[dict[str, Any]] = []

    for _, fund in funds.iterrows():
        code = str(fund["amfi_code"])
        grp = returns_df[returns_df["amfi_code"] == code].sort_values("date")
        r_series = grp.set_index("date")["daily_return"]

        cagr_1y = compute_cagr(grp["date"], grp["nav"], 1.0, end_date=common_end_date)
        cagr_3y = compute_cagr(grp["date"], grp["nav"], 3.0, end_date=common_end_date)
        cagr_5y = compute_cagr(grp["date"], grp["nav"], 5.0, end_date=common_end_date)
        sharpe = compute_sharpe_ratio(r_series)
        sortino = compute_sortino_ratio(r_series)
        ab = compute_alpha_beta(r_series, n100_ret)
        dd = compute_max_drawdown(grp["date"], grp["nav"])
        te_n50 = compute_tracking_error(r_series, n50_ret)
        te_n100 = compute_tracking_error(r_series, n100_ret)

        metrics_rows.append(
            {
                "amfi_code": code,
                "scheme_name": fund["scheme_name"],
                "fund_house": fund["fund_house"],
                "category": fund["category"],
                "sub_category": fund["sub_category"],
                "plan": fund["plan"],
                "risk_category": fund["risk_category"],
                "expense_ratio_pct": float(fund["expense_ratio_pct"]),
                "cagr_1yr": cagr_1y,
                "cagr_3yr": cagr_3y,
                "cagr_5yr": cagr_5y,
                "sharpe_ratio": sharpe,
                "sortino_ratio": sortino,
                "beta": ab["beta"],
                "daily_alpha": ab["daily_alpha"],
                "annualised_alpha": ab["annualised_alpha"],
                "r_squared": ab["r_squared"],
                "p_value": ab["p_value"],
                "regression_n": ab["sample_size"],
                "max_drawdown": dd["max_drawdown"],
                "peak_date": dd["peak_date"],
                "trough_date": dd["trough_date"],
                "recovery_date": dd["recovery_date"],
                "recovery_status": dd["recovery_status"],
                "tracking_error_nifty50": te_n50,
                "tracking_error_nifty100": te_n100,
            }
        )
        alpha_beta_rows.append(
            {
                "amfi_code": code,
                "scheme_name": fund["scheme_name"],
                "fund_house": fund["fund_house"],
                "category": fund["category"],
                "sub_category": fund["sub_category"],
                "benchmark_used": "NIFTY100 (PRI-scale capstone series)",
                "beta": ab["beta"],
                "daily_alpha": ab["daily_alpha"],
                "annualised_alpha": ab["annualised_alpha"],
                "r_squared": ab["r_squared"],
                "p_value": ab["p_value"],
                "std_err": ab["std_err"],
                "sample_size": ab["sample_size"],
                "tracking_error_nifty50": te_n50,
                "tracking_error_nifty100": te_n100,
            }
        )
        drawdown_rows.append(
            {
                "amfi_code": code,
                "scheme_name": fund["scheme_name"],
                "fund_house": fund["fund_house"],
                "category": fund["category"],
                **dd,
            }
        )

    metrics_df = pd.DataFrame(metrics_rows)
    scorecard_df = build_fund_scorecard(metrics_df)
    alpha_beta_df = pd.DataFrame(alpha_beta_rows).sort_values("annualised_alpha", ascending=False).reset_index(drop=True)
    drawdown_df = pd.DataFrame(drawdown_rows).sort_values("max_drawdown", ascending=True).reset_index(drop=True)

    reports_dir.mkdir(parents=True, exist_ok=True)
    scorecard_path = root_dir / "fund_scorecard.csv"
    alpha_beta_path = root_dir / "alpha_beta.csv"
    scorecard_df.to_csv(scorecard_path, index=False)
    alpha_beta_df.to_csv(alpha_beta_path, index=False)
    ret_summary.to_csv(reports_dir / "daily_return_stats.csv", index=False)
    drawdown_df.to_csv(reports_dir / "drawdown_summary.csv", index=False)

    dist_png = plot_return_distributions(returns_df, reports_dir / "daily_return_distribution.png")
    top5 = scorecard_df[scorecard_df["score_eligible"]].head(5)
    bm_png, win_start, win_end = plot_benchmark_comparison(
        nav, benchmarks, top5, reports_dir / "benchmark_comparison.png", end_date=common_end_date
    )

    LOGGER.info(
        "Day 3 analytics complete: %d schemes (%d scored), window=%s..%s",
        len(scorecard_df),
        int(scorecard_df["score_eligible"].sum()),
        win_start,
        win_end,
    )
    return {
        "common_end_date": str(common_end_date.date()),
        "window_3y_start": win_start,
        "window_3y_end": win_end,
        "scorecard": scorecard_df,
        "alpha_beta": alpha_beta_df,
        "drawdowns": drawdown_df,
        "return_stats": ret_summary,
        "dist_png": dist_png,
        "benchmark_png": bm_png,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    res = run_performance_analytics()
    sc = res["scorecard"]
    print("\n=== TOP 5 FUNDS BY COMPOSITE SCORE ===")
    print(
        sc[["score_rank", "amfi_code", "scheme_name", "cagr_3yr", "sharpe_ratio", "annualised_alpha", "expense_ratio_pct", "max_drawdown", "composite_score"]]
        .head(5)
        .to_string(index=False)
    )
    print("\n5-Year CAGR eligible count:", int(sc["cagr_5yr"].notna().sum()), "/ 40")
    print("3-Year Benchmark Chart Window:", res["window_3y_start"], "to", res["window_3y_end"])


if __name__ == "__main__":
    main()
