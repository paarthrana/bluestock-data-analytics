"""Reusable Day 2 Data Cleaning Pipeline for Bluestock Mutual Fund Analytics.

Reads raw datasets from ``data/raw/`` (and verified live MFAPI NAV CSVs from
``data/raw/live_nav/``) without modifying source files, applies deterministic
cleaning/validation rules, saves cleaned CSV outputs to ``data/processed/``,
and writes a structured reconciliation report to ``reports/day2_cleaning_report.json``.

Run from the repository root:
    /opt/anaconda3/bin/python3 src/data_cleaning.py
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_LIVE_DIR = DEFAULT_RAW_DIR / "live_nav"
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "reports" / "day2_cleaning_report.json"

# Verified bridge from legacy capstone amfi_code -> live MFAPI scheme_code
# (see reports/mfapi_scheme_correction_report.md).
CAPSTONE_TO_LIVE_MFAPI_MAP: dict[str, str] = {
    "125497": "119018",  # HDFC Large Cap (formerly HDFC Top 100) - Direct Growth
    "119551": "103504",  # SBI Large Cap (formerly SBI Bluechip) - Regular Growth
    "120503": "108466",  # ICICI Pru Large Cap (erstwhile Bluechip) - Regular Growth
    "118632": "106235",  # Nippon India Large Cap - Regular Growth
    "119092": "112277",  # Axis Large Cap (formerly Axis Bluechip) - Regular Growth
    "120841": "114458",  # Kotak Large Cap (formerly Kotak Bluechip) - Regular Growth
}

TRANSACTION_TYPE_MAP: dict[str, str] = {
    "sip": "SIP",
    "systematic investment plan": "SIP",
    "systematic investment": "SIP",
    "lumpsum": "Lumpsum",
    "lump sum": "Lumpsum",
    "lump-sum": "Lumpsum",
    "purchase": "Lumpsum",
    "one-time": "Lumpsum",
    "redemption": "Redemption",
    "redeem": "Redemption",
    "withdrawal": "Redemption",
}

KYC_STATUS_MAP: dict[str, str] = {
    "verified": "Verified",
    "complete": "Verified",
    "completed": "Verified",
    "approved": "Verified",
    "pending": "Pending",
    "in progress": "Pending",
    "incomplete": "Pending",
}

VALID_TRANSACTION_TYPES = frozenset({"SIP", "Lumpsum", "Redemption"})
VALID_KYC_STATUSES = frozenset({"Verified", "Pending"})


def normalize_code(series: pd.Series) -> pd.Series:
    """Normalize AMFI/scheme codes to trimmed strings without trailing '.0'."""
    def _clean(val: Any) -> Any:
        if pd.isna(val):
            return pd.NA
        text = str(val).strip()
        if not text or text.lower() in {"nan", "none", "null", "na"}:
            return pd.NA
        if re.fullmatch(r"\d+\.0+", text):
            text = text.split(".", 1)[0]
        return text

    return series.map(_clean).astype("string")


def trim_string_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Strip leading/trailing whitespace from string/object columns safely."""
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_object_dtype(out[col]) or pd.api.types.is_string_dtype(out[col]):
            out[col] = out[col].map(lambda v: v.strip() if isinstance(v, str) else v)
    return out


def parse_iso_dates(series: pd.Series, dayfirst: bool = False) -> pd.Series:
    """Parse heterogeneous date strings into pandas datetime64 (NaT on invalid)."""
    return pd.to_datetime(series, errors="coerce", format="mixed", dayfirst=dayfirst)


def clean_fund_master(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Clean 01_fund_master.csv and attach verified live_mfapi_code bridge column."""
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())

    out = trim_string_columns(df)
    out["amfi_code"] = normalize_code(out["amfi_code"])
    out["launch_date"] = parse_iso_dates(out["launch_date"])
    for col in ("expense_ratio_pct", "exit_load_pct", "min_sip_amount", "min_lumpsum_amount"):
        out[col] = pd.to_numeric(out[col], errors="coerce")

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()

    # Check conflicting duplicates on amfi_code
    conflicting = int(out.duplicated(subset=["amfi_code"]).sum())
    invalid_mask = out["amfi_code"].isna() | out["launch_date"].isna()
    rejected = out[invalid_mask].copy()
    if not rejected.empty:
        rejected["rejection_reason"] = "missing_amfi_code_or_invalid_launch_date"
    out = out[~invalid_mask].copy()

    # Attach bridge mapping (nullable for the 34 schemes outside the 6 live MFAPI targets)
    out["live_mfapi_code"] = out["amfi_code"].map(CAPSTONE_TO_LIVE_MFAPI_MAP).astype("string")
    out["launch_date"] = out["launch_date"].dt.strftime("%Y-%m-%d")
    out = out.sort_values("amfi_code").reset_index(drop=True)

    # Missing count excludes intentionally nullable bridge column
    core_cols = [c for c in out.columns if c != "live_mfapi_code"]
    missing_after = int(out[core_cols].isna().sum().sum())

    metrics = {
        "dataset": "01_fund_master.csv",
        "output_file": "clean_fund_master.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": conflicting,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {
            "unmapped_live_mfapi_code": int(out["live_mfapi_code"].isna().sum()),
            "expense_ratio_outside_0_1_to_2_5": int(
                ((out["expense_ratio_pct"] < 0.1) | (out["expense_ratio_pct"] > 2.5)).sum()
            ),
        },
        "transformations": [
            "Trimmed string whitespace",
            "Normalized amfi_code to trimmed string",
            "Parsed launch_date to ISO YYYY-MM-DD",
            "Coerced numeric fee/minimum columns",
            "Added nullable live_mfapi_code bridge column for 6 verified MFAPI schemes",
        ],
    }
    return out, rejected, metrics


def clean_nav_history(
    df: pd.DataFrame,
    *,
    dataset_label: str = "02_nav_history.csv",
    output_file: str = "clean_nav_history.csv",
    code_col: str = "amfi_code",
    calendar_freq: str | None = "B",
    dayfirst: bool = False,
    compute_daily_return: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Clean a NAV history dataset with strict positivity checks and per-scheme imputation.

    Forward-fill only occurs when ``calendar_freq`` is explicitly provided (e.g. ``'B'``
    for business days) and strictly within each scheme's own min..max date span.
    All imputed rows are marked ``is_imputed = 1``; observed rows have ``is_imputed = 0``.
    """
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())

    out = trim_string_columns(df).copy()
    if code_col != "amfi_code" and code_col in out.columns:
        out = out.rename(columns={code_col: "amfi_code"})

    out["amfi_code"] = normalize_code(out["amfi_code"])
    out["date"] = parse_iso_dates(out["date"], dayfirst=dayfirst)
    out["nav"] = pd.to_numeric(out["nav"], errors="coerce")

    # Sort deterministically before duplicate & anomaly handling
    out = out.sort_values(["amfi_code", "date"], kind="mergesort").reset_index(drop=True)

    # Remove exact duplicates first
    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()

    # Detect conflicting duplicates on (amfi_code, date)
    conflict_mask = out.duplicated(subset=["amfi_code", "date"], keep=False)
    conflicting_rows = out[conflict_mask].copy()
    conflicting_count = int(len(conflicting_rows))
    rejected_parts: list[pd.DataFrame] = []
    if not conflicting_rows.empty:
        conflicting_rows["rejection_reason"] = "conflicting_duplicate_scheme_date"
        rejected_parts.append(conflicting_rows)
        out = out[~conflict_mask].copy()

    # Validate required fields and NAV > 0
    invalid_code_or_date = out["amfi_code"].isna() | out["date"].isna()
    non_pos_or_null_nav = out["nav"].isna() | (out["nav"] <= 0)
    bad_mask = invalid_code_or_date | non_pos_or_null_nav

    if bad_mask.any():
        bad = out[bad_mask].copy()
        reasons = []
        for _, row in bad.iterrows():
            if pd.isna(row["amfi_code"]):
                reasons.append("missing_amfi_code")
            elif pd.isna(row["date"]):
                reasons.append("invalid_date")
            elif pd.isna(row["nav"]):
                reasons.append("missing_or_non_numeric_nav")
            elif float(row["nav"]) == 0.0 and row["date"].dayofweek >= 5:
                reasons.append("non_trading_day_zero_nav_placeholder")
            elif float(row["nav"]) <= 0:
                reasons.append("non_positive_nav")
            else:
                reasons.append("invalid_row")
        bad["rejection_reason"] = reasons
        bad["date"] = bad["date"].dt.strftime("%Y-%m-%d")
        rejected_parts.append(bad)
        out = out[~bad_mask].copy()

    out["is_imputed"] = 0
    imputed_rows = 0

    # Optional explicit calendar expansion & per-scheme forward-fill
    metadata_cols = [c for c in out.columns if c not in {"amfi_code", "date", "nav", "is_imputed"}]
    if calendar_freq and not out.empty:
        expanded_frames: list[pd.DataFrame] = []
        for code, grp in out.groupby("amfi_code", sort=True):
            grp = grp.sort_values("date").set_index("date")
            full_idx = pd.date_range(start=grp.index.min(), end=grp.index.max(), freq=calendar_freq)
            # Keep any observed dates outside freq (e.g. Saturday trading) too
            combined_idx = full_idx.union(grp.index).sort_values()
            reindexed = grp.reindex(combined_idx)
            was_missing = reindexed["nav"].isna()
            reindexed["amfi_code"] = code
            reindexed["nav"] = reindexed["nav"].ffill()
            for mcol in metadata_cols:
                reindexed[mcol] = reindexed[mcol].ffill().bfill()
            reindexed["is_imputed"] = was_missing.astype(int)
            reindexed = reindexed.reset_index().rename(columns={"index": "date"})
            expanded_frames.append(reindexed)
        out = pd.concat(expanded_frames, ignore_index=True)
        imputed_rows = int(out["is_imputed"].sum())

    out = out.sort_values(["amfi_code", "date"], kind="mergesort").reset_index(drop=True)

    if compute_daily_return and not out.empty:
        out["daily_return_pct"] = (
            out.groupby("amfi_code")["nav"].pct_change() * 100.0
        ).round(6)

    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    rejected_df = pd.concat(rejected_parts, ignore_index=True) if rejected_parts else pd.DataFrame()

    # For missing_after, ignore intentional first-row NaN in derived daily_return_pct
    check_cols = [c for c in out.columns if c != "daily_return_pct"]
    missing_after = int(out[check_cols].isna().sum().sum())

    transformations = [
        "Normalized amfi_code to trimmed string",
        "Parsed dates to ISO YYYY-MM-DD",
        "Coerced nav to numeric and enforced nav > 0",
        "Sorted by (amfi_code, date)",
        "Removed exact duplicates and quarantined conflicting duplicates",
        "Added is_imputed indicator column",
    ]
    if calendar_freq:
        transformations.append(
            f"Expanded per-scheme calendar (freq='{calendar_freq}') and forward-filled missing NAVs within scheme"
        )
    if compute_daily_return:
        transformations.append("Computed per-scheme daily_return_pct")

    metrics = {
        "dataset": dataset_label,
        "output_file": output_file,
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": conflicting_count,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "rejected_rows": len(rejected_df),
        "imputed_rows": imputed_rows,
        "flagged_anomalies": {
            "non_positive_nav_rejected": int(
                rejected_df["rejection_reason"].isin(["non_positive_nav", "non_trading_day_zero_nav_placeholder"]).sum()
            )
            if not rejected_df.empty and "rejection_reason" in rejected_df.columns
            else 0,
            "weekend_zero_placeholders_rejected": int(
                (rejected_df["rejection_reason"] == "non_trading_day_zero_nav_placeholder").sum()
            )
            if not rejected_df.empty and "rejection_reason" in rejected_df.columns
            else 0,
        },
        "transformations": transformations,
    }
    return out, rejected_df, metrics


def clean_investor_transactions(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Clean 08_investor_transactions.csv with explicit mappings and enum checks."""
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())

    out = trim_string_columns(df).copy()
    out["amfi_code"] = normalize_code(out["amfi_code"])
    out["transaction_date"] = parse_iso_dates(out["transaction_date"])
    out["amount_inr"] = pd.to_numeric(out["amount_inr"], errors="coerce")
    out["annual_income_lakh"] = pd.to_numeric(out["annual_income_lakh"], errors="coerce")

    # Explicit standardization without guessing unknown values
    raw_tx_type = out["transaction_type"].astype("string")
    mapped_tx_type = raw_tx_type.str.lower().map(TRANSACTION_TYPE_MAP)
    unknown_tx_mask = mapped_tx_type.isna()
    unknown_tx_values = sorted(raw_tx_type[unknown_tx_mask].dropna().unique().tolist())
    # Preserve raw value when unknown so nothing is guessed or silently overwritten
    out["transaction_type"] = np.where(unknown_tx_mask, raw_tx_type.astype(object), mapped_tx_type.astype(object))

    raw_kyc = out["kyc_status"].astype("string")
    mapped_kyc = raw_kyc.str.lower().map(KYC_STATUS_MAP)
    unknown_kyc_mask = mapped_kyc.isna()
    unknown_kyc_values = sorted(raw_kyc[unknown_kyc_mask].dropna().unique().tolist())
    out["kyc_status"] = np.where(unknown_kyc_mask, raw_kyc.astype(object), mapped_kyc.astype(object))

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()

    invalid_date = out["transaction_date"].isna()
    invalid_amt = out["amount_inr"].isna() | (out["amount_inr"] <= 0)
    invalid_code = out["amfi_code"].isna()
    invalid_tx_enum = ~out["transaction_type"].isin(VALID_TRANSACTION_TYPES)
    invalid_kyc_enum = ~out["kyc_status"].isin(VALID_KYC_STATUSES)
    bad_mask = invalid_date | invalid_amt | invalid_code | invalid_tx_enum | invalid_kyc_enum

    rejected = out[bad_mask].copy()
    if not rejected.empty:
        reasons = []
        for idx in rejected.index:
            r = []
            if invalid_code.loc[idx]:
                r.append("missing_amfi_code")
            if invalid_date.loc[idx]:
                r.append("invalid_transaction_date")
            if invalid_amt.loc[idx]:
                r.append("non_positive_or_invalid_amount_inr")
            if invalid_tx_enum.loc[idx]:
                r.append("unknown_transaction_type")
            if invalid_kyc_enum.loc[idx]:
                r.append("unknown_kyc_status")
            reasons.append(";".join(r))
        rejected["rejection_reason"] = reasons
        rejected["transaction_date"] = rejected["transaction_date"].dt.strftime("%Y-%m-%d")

    out = out[~bad_mask].copy()
    out = out.sort_values(["transaction_date", "investor_id", "amfi_code"], kind="mergesort").reset_index(drop=True)
    out.insert(0, "tx_id", [f"TXN{i:06d}" for i in range(1, len(out) + 1)])
    out["transaction_date"] = out["transaction_date"].dt.strftime("%Y-%m-%d")

    missing_after = int(out.isna().sum().sum())
    metrics = {
        "dataset": "08_investor_transactions.csv",
        "output_file": "clean_investor_transactions.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": 0,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {
            "unknown_transaction_types": unknown_tx_values,
            "unknown_kyc_statuses": unknown_kyc_values,
            "non_positive_amount_rows": int(invalid_amt.sum()),
            "pending_kyc_rows": int((out["kyc_status"] == "Pending").sum()),
            "weekend_transaction_rows": int(
                (pd.to_datetime(out["transaction_date"]).dt.dayofweek >= 5).sum()
            ),
        },
        "transformations": [
            "Trimmed string whitespace",
            "Standardized transaction_type via explicit mapping (SIP, Lumpsum, Redemption); unknowns rejected/reported",
            "Validated kyc_status against explicit enum (Verified, Pending); unknowns rejected/reported",
            "Validated amount_inr > 0",
            "Standardized transaction_date to ISO YYYY-MM-DD",
            "Removed exact duplicates and assigned deterministic surrogate tx_id",
        ],
    }
    return out, rejected, metrics


def clean_scheme_performance(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Clean 07_scheme_performance.csv while flagging (not deleting) legitimate anomalies."""
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())

    out = trim_string_columns(df).copy()
    out["amfi_code"] = normalize_code(out["amfi_code"])
    # Clarify column semantics: raw 'category' stores subcategory values (Large Cap, Liquid, etc.)
    if "category" in out.columns and "sub_category" not in out.columns:
        out = out.rename(columns={"category": "sub_category"})

    numeric_cols = [
        "return_1yr_pct",
        "return_3yr_pct",
        "return_5yr_pct",
        "benchmark_3yr_pct",
        "alpha",
        "beta",
        "sharpe_ratio",
        "sortino_ratio",
        "std_dev_ann_pct",
        "max_drawdown_pct",
        "aum_crore",
        "expense_ratio_pct",
        "morningstar_rating",
    ]
    for col in numeric_cols:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    conflicting = int(out.duplicated(subset=["amfi_code"]).sum())

    invalid_mask = out["amfi_code"].isna()
    rejected = out[invalid_mask].copy()
    if not rejected.empty:
        rejected["rejection_reason"] = "missing_amfi_code"
    out = out[~invalid_mask].copy()

    # Units verified: expense_ratio_pct is percentage points (0.55 to 1.64 means 0.55% to 1.64%).
    exp_out_of_range = out["expense_ratio_pct"].isna() | (
        (out["expense_ratio_pct"] < 0.1) | (out["expense_ratio_pct"] > 2.5)
    )
    neg_sharpe = out["sharpe_ratio"].notna() & (out["sharpe_ratio"] < 0)
    bad_aum = out["aum_crore"].isna() | (out["aum_crore"] <= 0)

    # Flag 3*IQR statistical outliers across key risk/return metrics without removing them
    iqr_outlier_mask = pd.Series(False, index=out.index)
    iqr_details: dict[str, int] = {}
    for col in ("beta", "sharpe_ratio", "sortino_ratio", "return_1yr_pct", "return_3yr_pct", "return_5yr_pct"):
        if col in out.columns:
            s = out[col].dropna()
            if len(s) >= 20:
                q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    m = (out[col] < q1 - 3 * iqr) | (out[col] > q3 + 3 * iqr)
                    iqr_details[col] = int(m.sum())
                    iqr_outlier_mask |= m

    out["expense_ratio_status"] = np.where(exp_out_of_range, "out_of_range", "ok")
    out["sharpe_status"] = np.where(neg_sharpe, "negative", "ok")
    out["is_statistical_outlier"] = iqr_outlier_mask.astype(int)
    out = out.sort_values("amfi_code").reset_index(drop=True)

    missing_after = int(out.isna().sum().sum())
    metrics = {
        "dataset": "07_scheme_performance.csv",
        "output_file": "clean_scheme_performance.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": conflicting,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {
            "expense_ratio_unit": "percentage_points (e.g. 1.54 = 1.54%)",
            "expense_ratio_range_checked": "0.1% - 2.5%",
            "expense_ratio_out_of_range": int(exp_out_of_range.sum()),
            "negative_sharpe_ratio": int(neg_sharpe.sum()),
            "non_positive_aum": int(bad_aum.sum()),
            "iqr_3x_outliers_flagged_not_deleted": iqr_details,
        },
        "transformations": [
            "Renamed raw 'category' -> 'sub_category' to match 01_fund_master.csv semantics",
            "Coerced all return/risk/ratio/AUM columns to numeric",
            "Validated expense_ratio_pct units (percentage points) against 0.1%-2.5% range",
            "Added non-destructive flags: expense_ratio_status, sharpe_status, is_statistical_outlier",
        ],
    }
    return out, rejected, metrics


def clean_aum_by_fund_house(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())
    out = trim_string_columns(df).copy()
    out["date"] = parse_iso_dates(out["date"])
    out["aum_lakh_crore"] = pd.to_numeric(out["aum_lakh_crore"], errors="coerce")
    out["aum_crore"] = pd.to_numeric(out["aum_crore"], errors="coerce")
    out["num_schemes"] = pd.to_numeric(out["num_schemes"], errors="coerce")

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    conflicting = int(out.duplicated(subset=["date", "fund_house"]).sum())

    unit_mismatch = (out["aum_lakh_crore"] * 100000.0 - out["aum_crore"]).abs() > 1.0
    bad_mask = out["date"].isna() | out["aum_crore"].isna() | (out["aum_crore"] <= 0)
    rejected = out[bad_mask].copy()
    if not rejected.empty:
        rejected["rejection_reason"] = "invalid_date_or_non_positive_aum"
    out = out[~bad_mask].copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out = out.sort_values(["date", "fund_house"]).reset_index(drop=True)

    return out, rejected, {
        "dataset": "03_aum_by_fund_house.csv",
        "output_file": "clean_aum_by_fund_house.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": conflicting,
        "missing_before": missing_before,
        "missing_after": int(out.isna().sum().sum()),
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {"unit_mismatch_rows": int(unit_mismatch.sum())},
        "transformations": [
            "Trimmed fund_house strings",
            "Parsed date to ISO YYYY-MM-DD",
            "Verified unit consistency (aum_lakh_crore * 100000 == aum_crore)",
            "Sorted by (date, fund_house)",
        ],
    }


def clean_monthly_sip_inflows(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())
    out = trim_string_columns(df).copy()
    month_dt = pd.to_datetime(out["month"], format="%Y-%m", errors="coerce")
    for col in ("sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct"):
        out[col] = pd.to_numeric(out[col], errors="coerce")

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    bad_mask = month_dt.isna() | (out["sip_inflow_crore"] <= 0)
    rejected = out[bad_mask].copy()
    out = out[~bad_mask].copy()
    out["month_date"] = pd.to_datetime(out["month"], format="%Y-%m").dt.strftime("%Y-%m-%d")
    out = out.sort_values("month").reset_index(drop=True)
    out["yoy_growth_pct_computed"] = (out["sip_inflow_crore"].pct_change(12) * 100.0).round(2)

    return out, rejected, {
        "dataset": "04_monthly_sip_inflows.csv",
        "output_file": "clean_monthly_sip_inflows.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": int(out.duplicated(subset=["month"]).sum()),
        "missing_before": missing_before,
        "missing_after": int(out.isna().sum().sum()),
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {
            "expected_baseline_null_yoy_rows": int(out["yoy_growth_pct"].isna().sum()),
            "note": "First 12 months (2022-01..2022-12) intentionally remain NULL for YoY growth.",
        },
        "transformations": [
            "Validated month format YYYY-MM and added month_date (YYYY-MM-01)",
            "Coerced all numeric columns",
            "Preserved 12 baseline YoY NULLs (not fabricated)",
            "Added yoy_growth_pct_computed verification column",
        ],
    }


def clean_category_inflows(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())
    out = trim_string_columns(df).copy()
    month_dt = pd.to_datetime(out["month"], format="%Y-%m", errors="coerce")
    out["net_inflow_crore"] = pd.to_numeric(out["net_inflow_crore"], errors="coerce")
    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    bad_mask = month_dt.isna() | out["category"].isna() | out["net_inflow_crore"].isna()
    rejected = out[bad_mask].copy()
    out = out[~bad_mask].copy()
    out["month_date"] = pd.to_datetime(out["month"], format="%Y-%m").dt.strftime("%Y-%m-%d")
    out = out.sort_values(["month", "category"]).reset_index(drop=True)
    return out, rejected, {
        "dataset": "05_category_inflows.csv",
        "output_file": "clean_category_inflows.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": int(out.duplicated(subset=["month", "category"]).sum()),
        "missing_before": missing_before,
        "missing_after": int(out.isna().sum().sum()),
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {"negative_net_inflow_outflow_rows": int((out["net_inflow_crore"] < 0).sum())},
        "transformations": [
            "Validated month format YYYY-MM and added month_date",
            "Trimmed category strings and coerced net_inflow_crore (negatives kept as valid net outflows)",
        ],
    }


def clean_industry_folio_count(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())
    out = trim_string_columns(df).copy()
    month_dt = pd.to_datetime(out["month"], format="%Y-%m", errors="coerce")
    folio_cols = [c for c in out.columns if c != "month"]
    for col in folio_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    bad_mask = month_dt.isna() | (out["total_folios_crore"] <= 0)
    rejected = out[bad_mask].copy()
    out = out[~bad_mask].copy()
    out["month_date"] = pd.to_datetime(out["month"], format="%Y-%m").dt.strftime("%Y-%m-%d")
    out = out.sort_values("month").reset_index(drop=True)
    part_sum = out[["equity_folios_crore", "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore"]].sum(axis=1)
    max_diff = float((part_sum - out["total_folios_crore"]).abs().max())
    return out, rejected, {
        "dataset": "06_industry_folio_count.csv",
        "output_file": "clean_industry_folio_count.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": int(out.duplicated(subset=["month"]).sum()),
        "missing_before": missing_before,
        "missing_after": int(out.isna().sum().sum()),
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {"max_component_sum_rounding_diff_crore": round(max_diff, 4)},
        "transformations": [
            "Validated month format YYYY-MM and added month_date",
            "Coerced all folio columns to numeric and verified part-sum reconciliation",
        ],
    }


def clean_portfolio_holdings(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())
    out = trim_string_columns(df).copy()
    out["amfi_code"] = normalize_code(out["amfi_code"])
    out["portfolio_date"] = parse_iso_dates(out["portfolio_date"])
    for col in ("weight_pct", "market_value_cr", "current_price_inr"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    bad_mask = (
        out["amfi_code"].isna()
        | out["portfolio_date"].isna()
        | (out["weight_pct"] <= 0)
        | (out["current_price_inr"] <= 0)
        | (out["market_value_cr"] < 0)
    )
    rejected = out[bad_mask].copy()
    out = out[~bad_mask].copy()
    out["portfolio_date"] = out["portfolio_date"].dt.strftime("%Y-%m-%d")
    out = out.sort_values(["amfi_code", "weight_pct"], ascending=[True, False]).reset_index(drop=True)
    wsum = out.groupby("amfi_code")["weight_pct"].sum()
    return out, rejected, {
        "dataset": "09_portfolio_holdings.csv",
        "output_file": "clean_portfolio_holdings.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": int(out.duplicated(subset=["amfi_code", "stock_symbol", "portfolio_date"]).sum()),
        "missing_before": missing_before,
        "missing_after": int(out.isna().sum().sum()),
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {
            "scheme_weight_sum_min_pct": round(float(wsum.min()), 2),
            "scheme_weight_sum_max_pct": round(float(wsum.max()), 2),
        },
        "transformations": [
            "Trimmed string whitespace and normalized amfi_code",
            "Parsed portfolio_date to ISO YYYY-MM-DD",
            "Validated weight_pct > 0, current_price_inr > 0, market_value_cr >= 0",
        ],
    }


def clean_benchmark_indices(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_rows = len(df)
    missing_before = int(df.isna().sum().sum())
    out = trim_string_columns(df).copy()
    out["date"] = parse_iso_dates(out["date"])
    out["close_value"] = pd.to_numeric(out["close_value"], errors="coerce")
    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    bad_mask = out["date"].isna() | out["index_name"].isna() | (out["close_value"] <= 0)
    rejected = out[bad_mask].copy()
    out = out[~bad_mask].copy()
    out = out.sort_values(["index_name", "date"]).reset_index(drop=True)
    out["daily_return_pct"] = (out.groupby("index_name")["close_value"].pct_change() * 100.0).round(6)
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    check_cols = [c for c in out.columns if c != "daily_return_pct"]
    return out, rejected, {
        "dataset": "10_benchmark_indices.csv",
        "output_file": "clean_benchmark_indices.csv",
        "source_rows": source_rows,
        "cleaned_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "conflicting_duplicates": int(out.duplicated(subset=["date", "index_name"]).sum()),
        "missing_before": missing_before,
        "missing_after": int(out[check_cols].isna().sum().sum()),
        "rejected_rows": len(rejected),
        "imputed_rows": 0,
        "flagged_anomalies": {},
        "transformations": [
            "Parsed date to ISO YYYY-MM-DD and trimmed index_name",
            "Validated close_value > 0",
            "Computed per-index daily_return_pct",
        ],
    }


def run_cleaning_pipeline(
    raw_dir: Path = DEFAULT_RAW_DIR,
    live_dir: Path = DEFAULT_LIVE_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    report_path: Path = DEFAULT_REPORT_PATH,
) -> dict[str, Any]:
    """Execute Day 2 cleaning across all 10 core datasets and 6 live MFAPI files."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    metrics_list: list[dict[str, Any]] = []

    jobs = [
        ("01_fund_master.csv", clean_fund_master),
        ("02_nav_history.csv", lambda d: clean_nav_history(d, calendar_freq="B")),
        ("03_aum_by_fund_house.csv", clean_aum_by_fund_house),
        ("04_monthly_sip_inflows.csv", clean_monthly_sip_inflows),
        ("05_category_inflows.csv", clean_category_inflows),
        ("06_industry_folio_count.csv", clean_industry_folio_count),
        ("07_scheme_performance.csv", clean_scheme_performance),
        ("08_investor_transactions.csv", clean_investor_transactions),
        ("09_portfolio_holdings.csv", clean_portfolio_holdings),
        ("10_benchmark_indices.csv", clean_benchmark_indices),
    ]

    for filename, fn in jobs:
        src_path = raw_dir / filename
        if not src_path.exists():
            LOGGER.warning("Missing source dataset: %s", src_path)
            continue
        raw_df = pd.read_csv(src_path, encoding="utf-8-sig")
        clean_df, rejected_df, metrics = fn(raw_df)
        out_path = processed_dir / metrics["output_file"]
        clean_df.to_csv(out_path, index=False)
        if not rejected_df.empty:
            rej_path = processed_dir / f"rejected_{metrics['output_file']}"
            rejected_df.to_csv(rej_path, index=False)
            metrics["rejected_file"] = rej_path.name
        metrics_list.append(metrics)
        LOGGER.info(
            "Cleaned %-30s -> %6d rows (src=%6d, rej=%d, imp=%d)",
            filename,
            metrics["cleaned_rows"],
            metrics["source_rows"],
            metrics["rejected_rows"],
            metrics["imputed_rows"],
        )

    # Clean consolidated live MFAPI NAV files (no synthetic holiday fill across 20 years)
    live_files = sorted(live_dir.glob("*.csv")) if live_dir.exists() else []
    if live_files:
        live_raw = pd.concat([pd.read_csv(p) for p in live_files], ignore_index=True)
        live_clean, live_rej, live_metrics = clean_nav_history(
            live_raw,
            dataset_label="data/raw/live_nav/*.csv (6 verified MFAPI schemes)",
            output_file="clean_live_nav.csv",
            code_col="scheme_code",
            calendar_freq=None,
            dayfirst=False,
            compute_daily_return=True,
        )
        live_clean.to_csv(processed_dir / "clean_live_nav.csv", index=False)
        if not live_rej.empty:
            rej_path = processed_dir / "rejected_live_nav.csv"
            live_rej.to_csv(rej_path, index=False)
            live_metrics["rejected_file"] = rej_path.name
        metrics_list.append(live_metrics)
        LOGGER.info(
            "Cleaned %-30s -> %6d rows (src=%6d, rej=%d)",
            "live_nav (6 files)",
            live_metrics["cleaned_rows"],
            live_metrics["source_rows"],
            live_metrics["rejected_rows"],
        )

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_dir": str(raw_dir.relative_to(PROJECT_ROOT)) if raw_dir.is_relative_to(PROJECT_ROOT) else str(raw_dir),
        "processed_dir": str(processed_dir.relative_to(PROJECT_ROOT))
        if processed_dir.is_relative_to(PROJECT_ROOT)
        else str(processed_dir),
        "datasets_processed": len(metrics_list),
        "datasets": metrics_list,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    LOGGER.info("Saved Day 2 cleaning report to %s", report_path)
    return report


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Run Day 2 data cleaning pipeline.")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--live-dir", type=Path, default=DEFAULT_LIVE_DIR)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH)
    args = parser.parse_args()
    run_cleaning_pipeline(args.raw_dir, args.live_dir, args.processed_dir, args.report_path)


if __name__ == "__main__":
    main()
