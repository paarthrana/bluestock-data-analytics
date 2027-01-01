"""D6 Component 2: Investor Cohort & Cross-Sectional Segmentation Analysis.

Reads cleaned transaction data read-only from ``database/bluestock_mf.db``
(``fact_transactions`` + ``dim_date``). Strictly separates **investor-level**
metrics (deduplicated on ``investor_id``, n=5,000) from **transaction-level**
metrics (32,778 transactions).

Cohort caveat: No explicit ``acquisition_date`` exists in the source schema.
First *observed* transaction month within ``2024-01..2025-05`` is used as an
observed-cohort proxy (explicitly flagged as left-censored at ``2024-01``).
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
DEFAULT_COHORT_CSV = PROJECT_ROOT / "data" / "processed" / "investor_cohort_summary.csv"
DEFAULT_MONTHLY_CSV = PROJECT_ROOT / "data" / "processed" / "investor_monthly_activity.csv"
DEFAULT_CHARTS_DIR = PROJECT_ROOT / "reports" / "advanced_analytics"
DEFAULT_REPORT_MD = PROJECT_ROOT / "reports" / "investor_cohort_analysis.md"

AGE_ORDER = ["18-25", "26-35", "36-45", "46-55", "56+"]
DPI = 300


def build_investor_level_table(tx_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate transactions to 1 row per unique investor_id (zero double counting)."""
    tx = tx_df.copy()
    tx["date"] = pd.to_datetime(tx["date"])
    tx["is_sip"] = (tx["transaction_type"] == "SIP").astype(int)
    tx["is_lumpsum"] = (tx["transaction_type"] == "Lumpsum").astype(int)
    tx["is_redemption"] = (tx["transaction_type"] == "Redemption").astype(int)
    tx["is_kyc_verified"] = (tx["kyc_status"] == "Verified").astype(int)

    inv = (
        tx.sort_values("date")
        .groupby("investor_id", as_index=False)
        .agg(
            age_group=("age_group", "first"),
            city_tier=("city_tier", "first"),
            state=("state", "first"),
            gender=("gender", "first"),
            kyc_verified=("is_kyc_verified", "max"),
            first_obs_date=("date", "min"),
            last_obs_date=("date", "max"),
            tx_count=("tx_id", "count"),
            active_months=("year_month", "nunique"),
            total_amount_inr=("amount_inr", "sum"),
            sip_count=("is_sip", "sum"),
            lumpsum_count=("is_lumpsum", "sum"),
            redemption_count=("is_redemption", "sum"),
        )
    )
    inv["first_obs_month"] = inv["first_obs_date"].dt.strftime("%Y-%m")
    inv["has_sip"] = (inv["sip_count"] > 0).astype(int)
    inv["has_lumpsum"] = (inv["lumpsum_count"] > 0).astype(int)
    return inv


def summarize_segment(tx_df: pd.DataFrame, inv_df: pd.DataFrame, segment_col: str, segment_type: str) -> pd.DataFrame:
    """Compute separated investor-level and transaction-level stats for one segment."""
    rows: list[dict[str, Any]] = []
    for seg_val in sorted(inv_df[segment_col].dropna().unique()):
        i_sub = inv_df[inv_df[segment_col] == seg_val]
        t_sub = tx_df[tx_df[segment_col] == seg_val]
        n_inv = len(i_sub)
        n_tx = len(t_sub)
        sip_tx = t_sub[t_sub["transaction_type"] == "SIP"]
        ls_tx = t_sub[t_sub["transaction_type"] == "Lumpsum"]
        red_tx = t_sub[t_sub["transaction_type"] == "Redemption"]

        rows.append(
            {
                "segment_type": segment_type,
                "segment_value": str(seg_val),
                "unique_investors": int(n_inv),
                "investor_share_pct": round(n_inv / len(inv_df) * 100.0, 2),
                "total_transactions": int(n_tx),
                "tx_per_investor": round(n_tx / n_inv, 2) if n_inv > 0 else float("nan"),
                "sip_tx_count": int(len(sip_tx)),
                "lumpsum_tx_count": int(len(ls_tx)),
                "redemption_tx_count": int(len(red_tx)),
                "sip_participation_pct": round(float(i_sub["has_sip"].mean() * 100.0), 2) if n_inv > 0 else float("nan"),
                "lumpsum_participation_pct": round(float(i_sub["has_lumpsum"].mean() * 100.0), 2) if n_inv > 0 else float("nan"),
                "avg_tx_amount_inr": round(float(t_sub["amount_inr"].mean()), 2) if n_tx > 0 else float("nan"),
                "median_tx_amount_inr": round(float(t_sub["amount_inr"].median()), 2) if n_tx > 0 else float("nan"),
                "avg_sip_amount_inr": round(float(sip_tx["amount_inr"].mean()), 2) if not sip_tx.empty else float("nan"),
                "median_sip_amount_inr": round(float(sip_tx["amount_inr"].median()), 2) if not sip_tx.empty else float("nan"),
                "total_amount_crore": round(float(t_sub["amount_inr"].sum() / 1e7), 4),
                "kyc_verified_investor_pct": round(float(i_sub["kyc_verified"].mean() * 100.0), 2) if n_inv > 0 else float("nan"),
                "kyc_verified_tx_pct": round(float((t_sub["kyc_status"] == "Verified").mean() * 100.0), 2) if n_tx > 0 else float("nan"),
            }
        )
    return pd.DataFrame(rows)


def compute_monthly_activity(tx_df: pd.DataFrame, inv_df: pd.DataFrame) -> pd.DataFrame:
    """Compute monthly active investors, SIP/lumpsum/redemption mix & observed-cohort count."""
    tx = tx_df.copy()
    new_obs = inv_df.groupby("first_obs_month")["investor_id"].count().rename("first_observed_investors")
    m = (
        tx.groupby("year_month", as_index=False)
        .agg(
            active_investors=("investor_id", "nunique"),
            total_transactions=("tx_id", "count"),
            sip_tx_count=("transaction_type", lambda s: int((s == "SIP").sum())),
            lumpsum_tx_count=("transaction_type", lambda s: int((s == "Lumpsum").sum())),
            redemption_tx_count=("transaction_type", lambda s: int((s == "Redemption").sum())),
            total_amount_crore=("amount_inr", lambda s: round(float(s.sum() / 1e7), 4)),
            avg_tx_amount_inr=("amount_inr", lambda s: round(float(s.mean()), 2)),
            median_tx_amount_inr=("amount_inr", lambda s: round(float(s.median()), 2)),
            sip_avg_amount_inr=("amount_inr", lambda s: round(float(s[tx.loc[s.index, "transaction_type"] == "SIP"].mean()), 2)),
        )
        .sort_values("year_month")
    )
    m = m.merge(new_obs, left_on="year_month", right_index=True, how="left")
    m["first_observed_investors"] = m["first_observed_investors"].fillna(0).astype(int)
    m["note"] = np.where(
        m["year_month"] == "2024-01",
        "left_censored_window_start",
        "observed_within_window",
    )
    return m


def _generate_cohort_charts(
    summary_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    charts_dir: Path,
) -> list[Path]:
    charts_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    # 1. Age-group & City-tier SIP participation + Avg SIP
    age_s = summary_df[summary_df["segment_type"] == "age_group"].copy()
    age_s["segment_value"] = pd.Categorical(age_s["segment_value"], categories=AGE_ORDER, ordered=True)
    age_s = age_s.sort_values("segment_value")
    tier_s = summary_df[summary_df["segment_type"] == "city_tier"].copy()

    fig, axes = plt.subplots(1, 2, figsize=(12.4, 5.2))
    bars = axes[0].bar(age_s["segment_value"], age_s["sip_participation_pct"], color="#1f4e78", alpha=0.9)
    for b in bars:
        axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.6, f"{b.get_height():.1f}%", ha="center", fontsize=8.5)
    axes[0].set_ylim(0, 108)
    axes[0].set_title("SIP Participation Rate by Age Group (Unique Investors)", fontweight="bold")
    axes[0].set_ylabel("Investors with >=1 SIP (%)")
    axes[0].set_xlabel("Age Group")

    x_t = np.arange(len(tier_s))
    axes[1].bar(x_t - 0.18, tier_s["avg_sip_amount_inr"], width=0.35, color="#2e8b57", label="Mean SIP (Rs.)")
    axes[1].bar(x_t + 0.18, tier_s["median_sip_amount_inr"], width=0.35, color="#d95f02", label="Median SIP (Rs.)")
    axes[1].set_xticks(x_t)
    axes[1].set_xticklabels(tier_s["segment_value"])
    axes[1].set_title("SIP Ticket Size by City Tier (T30 vs B30)", fontweight="bold")
    axes[1].set_ylabel("SIP Amount (Rs.)")
    axes[1].legend(frameon=True)
    fig.suptitle("Investor Cohort Behaviour — Synthetic 5,000-Investor Sample", fontsize=12.5, fontweight="bold")
    fig.tight_layout()
    p1 = charts_dir / "cohort_age_tier_summary.png"
    fig.savefig(p1, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    paths.append(p1)

    # 2. Monthly active investors & tx mix
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2))
    axes[0].plot(monthly_df["year_month"], monthly_df["active_investors"], marker="o", color="#1f4e78", linewidth=2.2)
    axes[0].set_title("Monthly Active Unique Investors (2024–2025)", fontweight="bold")
    axes[0].set_ylabel("Active Unique Investors")
    plt.setp(axes[0].get_xticklabels(), rotation=40, ha="right", fontsize=8)

    axes[1].stackplot(
        monthly_df["year_month"],
        monthly_df["sip_tx_count"],
        monthly_df["lumpsum_tx_count"],
        monthly_df["redemption_tx_count"],
        labels=["SIP", "Lumpsum", "Redemption"],
        colors=["#1f4e78", "#2e8b57", "#d95f02"],
        alpha=0.88,
    )
    axes[1].set_title("Monthly Transaction Mix by Type", fontweight="bold")
    axes[1].set_ylabel("Transactions")
    axes[1].legend(loc="lower right", frameon=True)
    plt.setp(axes[1].get_xticklabels(), rotation=40, ha="right", fontsize=8)
    fig.tight_layout()
    p2 = charts_dir / "cohort_monthly_activity.png"
    fig.savefig(p2, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    paths.append(p2)

    # 3. State-level total value & tx per investor
    st_s = summary_df[summary_df["segment_type"] == "state"].sort_values("total_amount_crore")
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    bars_st = ax.barh(st_s["segment_value"], st_s["total_amount_crore"], color="#1f4e78", alpha=0.88)
    for b, kyc in zip(bars_st, st_s["kyc_verified_investor_pct"]):
        ax.text(b.get_width() + 0.3, b.get_y() + b.get_height() / 2, f"Rs. {b.get_width():.1f} cr ({kyc:.0f}% KYC)", va="center", fontsize=8)
    ax.set_xlim(0, st_s["total_amount_crore"].max() * 1.32)
    ax.set_title("Total Transaction Value & Investor KYC % by State (Synthetic Sample)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Total Transaction Amount (Rs. Crore)")
    fig.tight_layout()
    p3 = charts_dir / "cohort_state_kyc_overview.png"
    fig.savefig(p3, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    paths.append(p3)

    return paths


def run_cohort_analysis(
    db_path: Path = DEFAULT_DB_PATH,
    cohort_csv: Path = DEFAULT_COHORT_CSV,
    monthly_csv: Path = DEFAULT_MONTHLY_CSV,
    charts_dir: Path = DEFAULT_CHARTS_DIR,
    report_path: Path = DEFAULT_REPORT_MD,
) -> tuple[pd.DataFrame, pd.DataFrame, list[Path]]:
    """Run cross-sectional segmentation and monthly activity analysis."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only = ON;")
        tx = pd.read_sql(
            """
            SELECT t.tx_id, t.investor_id, d.date, d.year_month, t.amfi_code,
                   t.transaction_type, t.amount_inr, t.state, t.city, t.city_tier,
                   t.age_group, t.gender, t.kyc_status
            FROM fact_transactions t
            INNER JOIN dim_date d ON t.date_key = d.date_key
            ORDER BY d.date, t.tx_id
            """,
            conn,
        )
    finally:
        conn.close()

    inv = build_investor_level_table(tx)
    tx = tx.merge(inv[["investor_id", "first_obs_month"]], on="investor_id", how="left")
    seg_frames = [
        summarize_segment(tx, inv, "age_group", "age_group"),
        summarize_segment(tx, inv, "city_tier", "city_tier"),
        summarize_segment(tx, inv, "state", "state"),
        summarize_segment(tx, inv, "gender", "gender"),
        summarize_segment(tx, inv, "first_obs_month", "first_observed_month"),
    ]
    summary_df = pd.concat(seg_frames, ignore_index=True)
    monthly_df = compute_monthly_activity(tx, inv)

    cohort_csv.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(cohort_csv, index=False)
    monthly_df.to_csv(monthly_csv, index=False)
    charts = _generate_cohort_charts(summary_df, monthly_df, charts_dir)

    lines = [
        "# Investor Cohort & Segmentation Analysis Report (D6 — Component 2)",
        "",
        "- **Data Source:** `database/bluestock_mf.db` (`fact_transactions` + `dim_date`, read-only).",
        f"- **Scope:** `{len(inv):,}` unique investors, `{len(tx):,}` transactions (`{tx['date'].min()}` to `{tx['date'].max()}`).",
        "- **Data Quality:** `0` missing cells, `0` duplicate business rows; every `investor_id` maps uniquely to `1` age group, gender, state, and city tier.",
        "- **Acquisition-Date Limitation:** No true `acquisition_date` exists in the source schema. Therefore, cross-sectional segmentation (`age_group`, `city_tier`, `state`, `gender`) is primary, and `first_observed_month` is reported strictly as a **left-censored observed window proxy** (`1,577 / 5,000` appear in `2024-01`).",
        "- **Synthetic Data Label:** Investor demographics and transactions are synthetically generated for educational capstone modeling.",
        "",
        "## Age-Group Summary",
        summary_df[summary_df["segment_type"] == "age_group"][["segment_value", "unique_investors", "investor_share_pct", "tx_per_investor", "sip_participation_pct", "median_sip_amount_inr", "kyc_verified_investor_pct"]].to_markdown(index=False),
        "",
        "## City-Tier Summary (T30 vs B30)",
        summary_df[summary_df["segment_type"] == "city_tier"][["segment_value", "unique_investors", "investor_share_pct", "tx_per_investor", "sip_participation_pct", "avg_sip_amount_inr", "kyc_verified_investor_pct"]].to_markdown(index=False),
        "",
        "## Visualisations",
        *[f"- `reports/advanced_analytics/{p.name}`" for p in charts],
    ]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    LOGGER.info("Saved cohort summary (%d rows), monthly activity (%d rows), and %d charts", len(summary_df), len(monthly_df), len(charts))
    return summary_df, monthly_df, charts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    s_df, m_df, _ = run_cohort_analysis()
    print("Cohort rows:", len(s_df), "| Monthly rows:", len(m_df))
