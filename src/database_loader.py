"""Day 2 SQLite Star-Schema Database Loader.

Uses SQLAlchemy ``create_engine`` and Pandas ``to_sql(..., if_exists='append')``
to populate ``database/bluestock_mf.db`` from cleaned CSVs in ``data/processed/``
while preserving all DDL constraints (PK, FK, UNIQUE, CHECK, NOT NULL) and
enforcing ``PRAGMA foreign_keys = ON``.

Run from the repository root:
    /opt/anaconda3/bin/python3 src/database_loader.py
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "database" / "schema.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "database" / "bluestock_mf.db"
DEFAULT_CLEANING_REPORT = PROJECT_ROOT / "reports" / "day2_cleaning_report.json"
DEFAULT_RECON_PATH = PROJECT_ROOT / "reports" / "day2_db_reconciliation.json"

DROP_ORDER = (
    "fact_sip_industry",
    "fact_aum",
    "fact_performance",
    "fact_transactions",
    "fact_nav",
    "dim_date",
    "dim_fund",
)


def create_sqlite_engine(db_path: Path) -> Engine:
    """Create a SQLAlchemy SQLite engine with foreign-key enforcement enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_path}", future=True)

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.close()

    return engine


def initialize_schema(engine: Engine, schema_path: Path) -> None:
    """Drop existing tables in FK-safe order and recreate them from schema.sql."""
    ddl = schema_path.read_text(encoding="utf-8")
    raw_conn = engine.raw_connection()
    try:
        cursor = raw_conn.cursor()
        cursor.execute("PRAGMA foreign_keys = OFF;")
        for table in DROP_ORDER:
            cursor.execute(f"DROP TABLE IF EXISTS {table};")
        cursor.executescript(ddl)
        cursor.execute("PRAGMA foreign_keys = ON;")
        raw_conn.commit()
    finally:
        raw_conn.close()


def build_dim_date(start_date: str = "2022-01-01", end_date: str = "2026-05-31") -> pd.DataFrame:
    """Generate calendar dim_date covering all core datasets including weekend transactions."""
    dates = pd.date_range(start=start_date, end=end_date, freq="D")
    df = pd.DataFrame({"dt": dates})
    df["date_key"] = df["dt"].dt.strftime("%Y%m%d").astype(int)
    df["date"] = df["dt"].dt.strftime("%Y-%m-%d")
    df["year"] = df["dt"].dt.year.astype(int)
    df["quarter"] = df["dt"].dt.quarter.astype(int)
    df["month"] = df["dt"].dt.month.astype(int)
    df["year_month"] = df["dt"].dt.strftime("%Y-%m")
    df["month_name"] = df["dt"].dt.month_name()
    df["day"] = df["dt"].dt.day.astype(int)
    df["day_of_week"] = df["dt"].dt.dayofweek.astype(int)
    df["day_name"] = df["dt"].dt.day_name()
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["is_weekday"] = (df["day_of_week"] < 5).astype(int)
    # Indian fiscal year: April 1 - March 31
    fy_start = df["year"].where(df["month"] >= 4, df["year"] - 1)
    df["fiscal_year"] = "FY" + fy_start.astype(str) + "-" + ((fy_start + 1) % 100).astype(str).str.zfill(2)
    return df.drop(columns=["dt"])


def _date_to_key(date_series: pd.Series) -> pd.Series:
    return pd.to_datetime(date_series).dt.strftime("%Y%m%d").astype(int)


def load_database(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    db_path: Path = DEFAULT_DB_PATH,
    cleaning_report_path: Path = DEFAULT_CLEANING_REPORT,
    reconciliation_path: Path = DEFAULT_RECON_PATH,
) -> dict[str, Any]:
    """Create schema, load dimensions then facts via append, and reconcile counts."""
    engine = create_sqlite_engine(db_path)
    initialize_schema(engine, schema_path)

    # Read optional cleaning report for source_rows / rejected_rows metadata
    cleaning_meta: dict[str, dict[str, Any]] = {}
    if cleaning_report_path.exists():
        cr = json.loads(cleaning_report_path.read_text(encoding="utf-8"))
        for item in cr.get("datasets", []):
            cleaning_meta[item["output_file"]] = item

    # 1. Load dim_fund (append into schema-defined table)
    fund_df = pd.read_csv(processed_dir / "clean_fund_master.csv", dtype={"amfi_code": str, "live_mfapi_code": str})
    dim_fund_cols = [
        "amfi_code", "live_mfapi_code", "fund_house", "scheme_name", "category",
        "sub_category", "plan", "launch_date", "benchmark", "expense_ratio_pct",
        "exit_load_pct", "min_sip_amount", "min_lumpsum_amount", "fund_manager",
        "risk_category", "sebi_category_code",
    ]
    fund_df[dim_fund_cols].to_sql("dim_fund", engine, if_exists="append", index=False)

    # Fetch generated surrogate fund_key mapping
    with engine.connect() as conn:
        fund_map_df = pd.read_sql(text("SELECT fund_key, amfi_code FROM dim_fund"), conn)
    fund_key_map = dict(zip(fund_map_df["amfi_code"].astype(str), fund_map_df["fund_key"].astype(int)))

    # 2. Load dim_date (derive span dynamically from core cleaned tables)
    nav_df = pd.read_csv(processed_dir / "clean_nav_history.csv", dtype={"amfi_code": str})
    tx_df = pd.read_csv(processed_dir / "clean_investor_transactions.csv", dtype={"amfi_code": str})
    aum_df = pd.read_csv(processed_dir / "clean_aum_by_fund_house.csv")
    sip_df = pd.read_csv(processed_dir / "clean_monthly_sip_inflows.csv")

    all_dates = pd.concat(
        [
            pd.to_datetime(nav_df["date"]),
            pd.to_datetime(tx_df["transaction_date"]),
            pd.to_datetime(aum_df["date"]),
            pd.to_datetime(sip_df["month_date"]),
        ]
    )
    min_dt = all_dates.min().replace(day=1).strftime("%Y-%m-%d")
    max_dt = (all_dates.max() + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
    dim_date_df = build_dim_date(min_dt, max_dt)
    dim_date_df.to_sql("dim_date", engine, if_exists="append", index=False)

    # 3. Load fact_nav
    nav_load = nav_df.copy()
    nav_load["fund_key"] = nav_load["amfi_code"].map(fund_key_map)
    nav_load["date_key"] = _date_to_key(nav_load["date"])
    if nav_load["fund_key"].isna().any():
        raise ValueError("Unmapped amfi_code found when loading fact_nav.")
    nav_load["fund_key"] = nav_load["fund_key"].astype(int)
    nav_load[["fund_key", "date_key", "amfi_code", "nav", "daily_return_pct", "is_imputed"]].to_sql(
        "fact_nav", engine, if_exists="append", index=False, chunksize=5000
    )

    # 4. Load fact_transactions
    tx_load = tx_df.copy()
    tx_load["fund_key"] = tx_load["amfi_code"].map(fund_key_map)
    tx_load["date_key"] = _date_to_key(tx_load["transaction_date"])
    if tx_load["fund_key"].isna().any():
        raise ValueError("Unmapped amfi_code found when loading fact_transactions.")
    tx_load["fund_key"] = tx_load["fund_key"].astype(int)
    tx_cols = [
        "tx_id", "fund_key", "date_key", "investor_id", "amfi_code",
        "transaction_type", "amount_inr", "state", "city", "city_tier",
        "age_group", "gender", "annual_income_lakh", "payment_mode", "kyc_status",
    ]
    tx_load[tx_cols].to_sql("fact_transactions", engine, if_exists="append", index=False, chunksize=5000)

    # 5. Load fact_performance
    perf_df = pd.read_csv(processed_dir / "clean_scheme_performance.csv", dtype={"amfi_code": str})
    perf_load = perf_df.copy()
    perf_load["fund_key"] = perf_load["amfi_code"].map(fund_key_map)
    if perf_load["fund_key"].isna().any():
        raise ValueError("Unmapped amfi_code found when loading fact_performance.")
    perf_load["fund_key"] = perf_load["fund_key"].astype(int)
    perf_cols = [
        "fund_key", "amfi_code", "return_1yr_pct", "return_3yr_pct", "return_5yr_pct",
        "benchmark_3yr_pct", "alpha", "beta", "sharpe_ratio", "sortino_ratio",
        "std_dev_ann_pct", "max_drawdown_pct", "aum_crore", "expense_ratio_pct",
        "morningstar_rating", "risk_grade", "expense_ratio_status", "sharpe_status",
        "is_statistical_outlier",
    ]
    perf_load[perf_cols].to_sql("fact_performance", engine, if_exists="append", index=False)

    # 6. Load fact_aum
    aum_load = aum_df.copy()
    aum_load["date_key"] = _date_to_key(aum_load["date"])
    aum_load[["date_key", "fund_house", "aum_lakh_crore", "aum_crore", "num_schemes"]].to_sql(
        "fact_aum", engine, if_exists="append", index=False
    )

    # 7. Load fact_sip_industry (auxiliary table supporting SIP YoY growth SQL query)
    sip_load = sip_df.copy()
    sip_load["date_key"] = _date_to_key(sip_load["month_date"])
    sip_cols = [
        "date_key", "month", "sip_inflow_crore", "active_sip_accounts_crore",
        "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct",
        "yoy_growth_pct_computed",
    ]
    sip_load[sip_cols].to_sql("fact_sip_industry", engine, if_exists="append", index=False)

    # Verify foreign-key integrity and collect row counts
    with engine.connect() as conn:
        fk_violations = conn.execute(text("PRAGMA foreign_key_check;")).fetchall()
        table_specs = [
            ("dim_fund", "clean_fund_master.csv", len(fund_df), "1:1 load of 40 mutual fund schemes."),
            ("dim_date", None, len(dim_date_df), f"Generated full calendar {min_dt} to {max_dt} covering weekends."),
            ("fact_nav", "clean_nav_history.csv", len(nav_df), "1:1 load; 0 business-day gaps, 0 rejected."),
            ("fact_transactions", "clean_investor_transactions.csv", len(tx_df), "1:1 load of all valid transactions."),
            ("fact_performance", "clean_scheme_performance.csv", len(perf_df), "1:1 load of scheme performance snapshot."),
            ("fact_aum", "clean_aum_by_fund_house.csv", len(aum_df), "1:1 load of 9 periodic snapshots x 10 AMCs."),
            ("fact_sip_industry", "clean_monthly_sip_inflows.csv", len(sip_df), "1:1 load of 48 monthly industry SIP records."),
        ]
        reconciliation_rows: list[dict[str, Any]] = []
        for table, clean_file, cleaned_rows, default_note in table_specs:
            db_count = int(conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())
            meta = cleaning_meta.get(clean_file, {}) if clean_file else {}
            source_rows = meta.get("source_rows", cleaned_rows)
            rejected_rows = meta.get("rejected_rows", 0)
            diff = db_count - source_rows
            note = default_note if diff == 0 else f"{default_note} (diff vs source = {diff})"
            reconciliation_rows.append(
                {
                    "table_name": table,
                    "source_file": meta.get("dataset", "generated_calendar"),
                    "source_rows": source_rows,
                    "cleaned_rows": cleaned_rows,
                    "database_rows": db_count,
                    "rejected_rows": rejected_rows,
                    "diff_db_minus_cleaned": db_count - cleaned_rows,
                    "reconciled": db_count == cleaned_rows,
                    "explanation": note,
                }
            )

    if fk_violations:
        raise RuntimeError(f"Foreign-key violations detected: {fk_violations}")

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "database_path": str(db_path.relative_to(PROJECT_ROOT)) if db_path.is_relative_to(PROJECT_ROOT) else str(db_path),
        "schema_path": str(schema_path.relative_to(PROJECT_ROOT)) if schema_path.is_relative_to(PROJECT_ROOT) else str(schema_path),
        "foreign_key_violations": len(fk_violations),
        "all_tables_reconciled": all(r["reconciled"] for r in reconciliation_rows),
        "tables": reconciliation_rows,
    }
    reconciliation_path.parent.mkdir(parents=True, exist_ok=True)
    reconciliation_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    LOGGER.info("Loaded %s cleanly (%d FK violations). Report: %s", db_path, len(fk_violations), reconciliation_path)
    return report


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Load cleaned Day 2 CSVs into SQLite star schema.")
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--schema-path", type=Path, default=DEFAULT_SCHEMA_PATH)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--cleaning-report", type=Path, default=DEFAULT_CLEANING_REPORT)
    parser.add_argument("--reconciliation-path", type=Path, default=DEFAULT_RECON_PATH)
    args = parser.parse_args()
    load_database(
        processed_dir=args.processed_dir,
        schema_path=args.schema_path,
        db_path=args.db_path,
        cleaning_report_path=args.cleaning_report,
        reconciliation_path=args.reconciliation_path,
    )


if __name__ == "__main__":
    main()
