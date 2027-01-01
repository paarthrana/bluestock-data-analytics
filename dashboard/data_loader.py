"""Shared read-only data loader for the Bluestock MF Dashboard and static exports.

Uses relative paths via pathlib, enforces read-only SQLite access, and keeps
capstone data, live MFAPI data, and synthetic benchmarks strictly separated.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "bluestock_mf.db"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REVISED_SCORECARD_PATH = PROJECT_ROOT / "fund_scorecard_revised.csv"
RETURN_STATS_PATH = PROJECT_ROOT / "reports" / "daily_return_stats.csv"


def load_dashboard_data(root: Path = PROJECT_ROOT) -> dict[str, Any]:
    """Load all verified dashboard tables cleanly without mutating any source."""
    db_file = root / "database" / "bluestock_mf.db"
    pdir = root / "data" / "processed"

    conn = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only = ON;")
        dim_fund = pd.read_sql("SELECT * FROM dim_fund ORDER BY amfi_code", conn)
        dim_date = pd.read_sql("SELECT * FROM dim_date ORDER BY date_key", conn)
        fact_nav = pd.read_sql(
            """
            SELECT n.fund_key, n.amfi_code, d.date, d.year_month, n.nav, n.daily_return_pct, n.is_imputed
            FROM fact_nav n
            INNER JOIN dim_date d ON n.date_key = d.date_key
            ORDER BY n.amfi_code, d.date
            """,
            conn,
        )
        fact_tx = pd.read_sql(
            """
            SELECT t.tx_id, t.fund_key, t.amfi_code, d.date, d.year_month,
                   t.investor_id, t.transaction_type, t.amount_inr, t.state, t.city,
                   t.city_tier, t.age_group, t.gender, t.annual_income_lakh,
                   t.payment_mode, t.kyc_status
            FROM fact_transactions t
            INNER JOIN dim_date d ON t.date_key = d.date_key
            ORDER BY d.date, t.tx_id
            """,
            conn,
        )
        fact_perf = pd.read_sql("SELECT * FROM fact_performance ORDER BY amfi_code", conn)
        fact_aum = pd.read_sql(
            """
            SELECT a.aum_id, d.date, d.year, d.year_month, a.fund_house,
                   a.aum_lakh_crore, a.aum_crore, a.num_schemes
            FROM fact_aum a
            INNER JOIN dim_date d ON a.date_key = d.date_key
            ORDER BY d.date, a.fund_house
            """,
            conn,
        )
        fact_sip = pd.read_sql("SELECT * FROM fact_sip_industry ORDER BY month", conn)
    finally:
        conn.close()

    cat_inflows = pd.read_csv(pdir / "clean_category_inflows.csv")
    folios = pd.read_csv(pdir / "clean_industry_folio_count.csv")
    benchmarks = pd.read_csv(pdir / "clean_benchmark_indices.csv")
    scorecard_rev = pd.read_csv(root / "fund_scorecard_revised.csv", dtype={"amfi_code": str})
    ret_stats = pd.read_csv(root / "reports" / "daily_return_stats.csv", dtype={"amfi_code": str})

    # Parse dates
    fact_nav["date"] = pd.to_datetime(fact_nav["date"])
    fact_tx["date"] = pd.to_datetime(fact_tx["date"])
    fact_aum["date"] = pd.to_datetime(fact_aum["date"])
    fact_sip["month_date"] = pd.to_datetime(fact_sip["month"] + "-01")
    cat_inflows["month_date"] = pd.to_datetime(cat_inflows["month"] + "-01")
    folios["month_date"] = pd.to_datetime(folios["month"] + "-01")
    benchmarks["date"] = pd.to_datetime(benchmarks["date"])

    # Enrich revised scorecard with scheme-level AUM (from fact_performance) and
    # compatible 4.4Y annualised volatility (from fact_nav-based daily_return_stats.csv).
    perf_aum = fact_perf[["amfi_code", "aum_crore"]].copy()
    perf_aum["amfi_code"] = perf_aum["amfi_code"].astype(str)
    vol_df = ret_stats[["amfi_code", "ann_volatility"]].copy()
    vol_df["amfi_code"] = vol_df["amfi_code"].astype(str)
    scorecard_enriched = scorecard_rev.merge(perf_aum, on="amfi_code", how="left").merge(vol_df, on="amfi_code", how="left")

    # Monthly average NIFTY50 (aligned to month start YYYY-MM-01 for dual-axis chart)
    n50 = benchmarks[benchmarks["index_name"] == "NIFTY50"].copy()
    n50["month"] = n50["date"].dt.strftime("%Y-%m")
    n50_monthly = (
        n50.sort_values("date")
        .groupby("month", as_index=False)
        .agg(nifty50_close_eom=("close_value", "last"), nifty50_avg=("close_value", "mean"))
    )
    sip_market = fact_sip.merge(n50_monthly, on="month", how="left")

    return {
        "dim_fund": dim_fund,
        "dim_date": dim_date,
        "fact_nav": fact_nav,
        "fact_transactions": fact_tx,
        "fact_performance": fact_perf,
        "fact_aum": fact_aum,
        "fact_sip_industry": fact_sip,
        "cat_inflows": cat_inflows,
        "folios": folios,
        "benchmarks": benchmarks,
        "scorecard_revised": scorecard_enriched,
        "sip_market": sip_market,
    }


def compute_page1_kpis(data: dict[str, Any]) -> dict[str, Any]:
    """Compute strictly source-verified KPI values with exact dates and scopes."""
    aum = data["fact_aum"]
    latest_aum_dt = aum["date"].max()
    latest_aum = aum[aum["date"] == latest_aum_dt]

    sip = data["fact_sip_industry"].sort_values("month")
    latest_sip = sip.iloc[-1]

    fol = data["folios"].sort_values("month")
    latest_fol = fol.iloc[-1]

    return {
        "top10_amc_aum_lakh_cr": float(latest_aum["aum_lakh_crore"].sum()),
        "top10_amc_count": int(latest_aum["fund_house"].nunique()),
        "top10_amc_schemes": int(latest_aum["num_schemes"].sum()),
        "aum_as_of": str(latest_aum_dt.date()),
        "sip_inflow_crore": float(latest_sip["sip_inflow_crore"]),
        "sip_as_of": str(latest_sip["month"]),
        "sip_active_accts_cr": float(latest_sip["active_sip_accounts_crore"]),
        "folios_crore": float(latest_fol["total_folios_crore"]),
        "folios_as_of": str(latest_fol["month"]),
    }
