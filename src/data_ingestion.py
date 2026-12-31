"""Day 1 CSV Dataset Ingestion, Profiling, Fund Master Exploration & AMFI Validation.

This module discovers CSV datasets in ``data/raw/``, loads each dataset without
modifying the original files, computes structured data quality metrics, explores
the fund master dataset dynamically, and validates AMFI scheme codes against
NAV history (plus optional cross-checks on other scheme-keyed datasets).

Run from the repository root:
    python3 src/data_ingestion.py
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
DEFAULT_REPORTS_DIR = PROJECT_ROOT / "reports"

# Columns where negative values usually signal a data quality issue.
NON_NEGATIVE_HINT_KEYWORDS = (
    "nav",
    "price",
    "amount",
    "aum",
    "weight",
    "folio",
    "close",
    "expense_ratio",
    "exit_load",
    "min_sip",
    "min_lumpsum",
    "num_schemes",
)

# Columns where zero values should be flagged for review.
STRICTLY_POSITIVE_HINT_KEYWORDS = ("nav", "close_value", "amount_inr", "current_price")


def normalize_amfi_code(series: pd.Series) -> pd.Series:
    """Normalize AMFI scheme codes to trimmed strings without trailing '.0'.

    Preserves missing values as ``pd.NA``.
    """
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


def find_column(df: pd.DataFrame, candidates: list[str], contains: list[str] | None = None) -> str | None:
    """Find the best matching column name without assuming an exact schema."""
    lower_map = {col.lower(): col for col in df.columns}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    if contains:
        for col in df.columns:
            col_low = col.lower()
            if all(token.lower() in col_low for token in contains):
                return col
    return None


def discover_csv_files(raw_dir: Path) -> list[Path]:
    """Return sorted top-level CSV files in ``raw_dir`` (excludes subfolders)."""
    if not raw_dir.exists():
        LOGGER.warning("Raw data directory does not exist: %s", raw_dir)
        return []
    return sorted(p for p in raw_dir.glob("*.csv") if p.is_file())


def detect_anomalies(df: pd.DataFrame, dataset_name: str) -> list[dict[str, Any]]:
    """Run generic and domain-aware anomaly checks on a DataFrame."""
    anomalies: list[dict[str, Any]] = []

    for col in df.columns:
        series = df[col]
        col_low = col.lower()

        # Numeric checks
        if pd.api.types.is_numeric_dtype(series):
            non_null = series.dropna()
            if non_null.empty:
                anomalies.append(
                    {"column": col, "check": "all_null", "count": int(len(df)), "detail": "Column is entirely null."}
                )
                continue

            inf_count = int(np.isinf(non_null.to_numpy(dtype=float)).sum())
            if inf_count > 0:
                anomalies.append(
                    {"column": col, "check": "infinite_values", "count": inf_count, "detail": "Infinite values found."}
                )

            if any(k in col_low for k in NON_NEGATIVE_HINT_KEYWORDS):
                neg_count = int((non_null < 0).sum())
                if neg_count > 0:
                    anomalies.append(
                        {
                            "column": col,
                            "check": "negative_values",
                            "count": neg_count,
                            "detail": f"Min value is {non_null.min():.4f}; expected non-negative.",
                        }
                    )

            if any(k in col_low for k in STRICTLY_POSITIVE_HINT_KEYWORDS):
                zero_count = int((non_null == 0).sum())
                if zero_count > 0:
                    anomalies.append(
                        {
                            "column": col,
                            "check": "zero_values",
                            "count": zero_count,
                            "detail": "Zero values found where strictly positive values are expected.",
                        }
                    )

            # Domain check: expense ratio typically lies in [0, 3.0]% in India
            if "expense_ratio" in col_low:
                out_of_range = int(((non_null < 0) | (non_null > 3.0)).sum())
                if out_of_range > 0:
                    anomalies.append(
                        {
                            "column": col,
                            "check": "expense_ratio_range",
                            "count": out_of_range,
                            "detail": "Values outside typical 0%-3.0% range.",
                        }
                    )

            # Extreme outlier check (3 * IQR rule) for continuous numeric columns with enough rows
            if len(non_null) >= 20 and non_null.nunique() > 10 and "code" not in col_low:
                q1 = float(non_null.quantile(0.25))
                q3 = float(non_null.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    lower = q1 - 3.0 * iqr
                    upper = q3 + 3.0 * iqr
                    outlier_count = int(((non_null < lower) | (non_null > upper)).sum())
                    if outlier_count > 0:
                        anomalies.append(
                            {
                                "column": col,
                                "check": "extreme_iqr_outliers",
                                "count": outlier_count,
                                "detail": f"Outside [{lower:.2f}, {upper:.2f}] (3*IQR fence); review before cleaning.",
                            }
                        )

        # String / object checks
        elif pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            non_null_str = series.dropna().astype(str)
            if not non_null_str.empty:
                whitespace_only = int((non_null_str.str.strip() == "").sum())
                if whitespace_only > 0:
                    anomalies.append(
                        {
                            "column": col,
                            "check": "whitespace_only_strings",
                            "count": whitespace_only,
                            "detail": "Blank/whitespace-only string cells found.",
                        }
                    )
                untrimmed = int((non_null_str != non_null_str.str.strip()).sum())
                if untrimmed > 0:
                    anomalies.append(
                        {
                            "column": col,
                            "check": "leading_trailing_whitespace",
                            "count": untrimmed,
                            "detail": "Strings with leading or trailing spaces found.",
                        }
                    )

        # Date-like column checks
        if any(tok in col_low for tok in ("date", "month")):
            non_null_dt = series.dropna()
            if not non_null_dt.empty:
                parsed = pd.to_datetime(non_null_dt, errors="coerce", format="mixed")
                unparsed_count = int(parsed.isna().sum())
                if unparsed_count > 0:
                    anomalies.append(
                        {
                            "column": col,
                            "check": "unparseable_dates",
                            "count": unparsed_count,
                            "detail": f"Could not parse {unparsed_count} values as valid dates.",
                        }
                    )

        # AMFI code format check
        if "amfi" in col_low and "code" in col_low:
            norm = normalize_amfi_code(series).dropna()
            non_digit = int((~norm.str.fullmatch(r"\d+")).sum())
            if non_digit > 0:
                anomalies.append(
                    {
                        "column": col,
                        "check": "non_numeric_amfi_code",
                        "count": non_digit,
                        "detail": "AMFI codes containing non-digit characters.",
                    }
                )

    # Dataset-specific check: duplicate (amfi_code, date) pairs in NAV history
    if "nav_history" in dataset_name.lower():
        code_col = find_column(df, ["amfi_code", "scheme_code"], ["code"])
        date_col = find_column(df, ["date", "nav_date"], ["date"])
        if code_col and date_col:
            dup_keys = int(df.duplicated(subset=[code_col, date_col]).sum())
            if dup_keys > 0:
                anomalies.append(
                    {
                        "column": f"{code_col}+{date_col}",
                        "check": "duplicate_scheme_date_keys",
                        "count": dup_keys,
                        "detail": "Duplicate (scheme_code, date) records found in NAV history.",
                    }
                )

    return anomalies


def inspect_dataset(csv_path: Path, print_preview: bool = True) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load a CSV dataset and produce its structured data quality profile."""
    df = pd.read_csv(csv_path, encoding="utf-8-sig")

    rows, cols = df.shape
    missing_counts = df.isna().sum()
    missing_by_col = {
        col: {
            "count": int(cnt),
            "pct": round((int(cnt) / rows * 100.0) if rows > 0 else 0.0, 2),
        }
        for col, cnt in missing_counts.items()
        if int(cnt) > 0
    }
    total_missing = int(missing_counts.sum())
    dup_count = int(df.duplicated().sum())
    anomalies = detect_anomalies(df, csv_path.name)

    date_ranges: dict[str, dict[str, str]] = {}
    for col in df.columns:
        if any(tok in col.lower() for tok in ("date", "month")):
            parsed = pd.to_datetime(df[col].dropna(), errors="coerce", format="mixed").dropna()
            if not parsed.empty:
                date_ranges[col] = {
                    "min": str(parsed.min().date()),
                    "max": str(parsed.max().date()),
                }

    profile: dict[str, Any] = {
        "filename": csv_path.name,
        "path": str(csv_path.relative_to(PROJECT_ROOT)) if csv_path.is_relative_to(PROJECT_ROOT) else str(csv_path),
        "rows": int(rows),
        "columns": int(cols),
        "column_names": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "total_missing_cells": total_missing,
        "missing_by_column": missing_by_col,
        "duplicate_rows": dup_count,
        "duplicate_pct": round((dup_count / rows * 100.0) if rows > 0 else 0.0, 2),
        "date_ranges": date_ranges,
        "anomaly_count": len(anomalies),
        "anomalies": anomalies,
    }

    if print_preview:
        print("\n" + "=" * 80)
        print(f"DATASET: {csv_path.name} | Shape: ({rows:,} rows, {cols} cols)")
        print("-" * 80)
        print("Data Types:")
        print(df.dtypes.to_string())
        print("\nFirst 5 Records:")
        print(df.head(5).to_string())
        print(
            f"\nMissing Cells: {total_missing:,}"
            + (f" | Columns with nulls: {missing_by_col}" if missing_by_col else " (none)")
        )
        print(f"Duplicate Rows: {dup_count:,} ({profile['duplicate_pct']}%)")
        if date_ranges:
            print(f"Date Ranges: {date_ranges}")
        if anomalies:
            print(f"Potential Anomalies ({len(anomalies)}):")
            for item in anomalies:
                print(f"  - [{item['check']}] {item['column']}: {item['count']} ({item['detail']})")
        else:
            print("Potential Anomalies: None detected")

    return df, profile


def explore_fund_master(fund_master_df: pd.DataFrame, source_filename: str) -> dict[str, Any]:
    """Explore fund master dimensions dynamically without hardcoding assumptions."""
    amfi_col = find_column(fund_master_df, ["amfi_code", "scheme_code"], ["code"])
    house_col = find_column(fund_master_df, ["fund_house", "amc", "amc_name"], ["house"])
    cat_col = find_column(fund_master_df, ["category", "scheme_category"], ["cat"])
    subcat_col = find_column(fund_master_df, ["sub_category", "subcategory"], ["sub"])
    risk_col = find_column(fund_master_df, ["risk_category", "risk_grade", "risk_level"], ["risk"])
    plan_col = find_column(fund_master_df, ["plan", "plan_type"], ["plan"])
    expense_col = find_column(fund_master_df, ["expense_ratio_pct", "expense_ratio"], ["expense"])

    def _counts(col_name: str | None) -> dict[str, int]:
        if not col_name:
            return {}
        vc = fund_master_df[col_name].dropna().astype(str).value_counts()
        return {str(k): int(v) for k, v in vc.items()}

    amfi_structure: dict[str, Any] = {}
    if amfi_col:
        raw_series = fund_master_df[amfi_col]
        norm = normalize_amfi_code(raw_series)
        non_null = norm.dropna()
        lengths = non_null.str.len().value_counts().sort_index()
        amfi_structure = {
            "column": amfi_col,
            "raw_dtype": str(raw_series.dtype),
            "total_records": int(len(fund_master_df)),
            "null_count": int(norm.isna().sum()),
            "unique_count": int(non_null.nunique()),
            "duplicate_count": int(non_null.duplicated().sum()),
            "all_digits": bool(non_null.str.fullmatch(r"\d+").all()) if not non_null.empty else False,
            "length_distribution": {str(int(k)): int(v) for k, v in lengths.items()},
            "min_code": str(non_null.min()) if not non_null.empty else None,
            "max_code": str(non_null.max()) if not non_null.empty else None,
            "leading_zero_count": int(non_null.str.startswith("0").sum()),
            "sample_codes": non_null.head(10).tolist(),
        }

    summary: dict[str, Any] = {
        "source_file": source_filename,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_schemes": int(len(fund_master_df)),
        "columns_detected": list(fund_master_df.columns),
        "mapped_columns": {
            "amfi_code": amfi_col,
            "fund_house": house_col,
            "category": cat_col,
            "sub_category": subcat_col,
            "risk_grade": risk_col,
            "plan": plan_col,
            "expense_ratio": expense_col,
        },
        "unique_fund_houses": sorted(fund_master_df[house_col].dropna().astype(str).unique().tolist())
        if house_col
        else [],
        "unique_categories": sorted(fund_master_df[cat_col].dropna().astype(str).unique().tolist())
        if cat_col
        else [],
        "unique_subcategories": sorted(fund_master_df[subcat_col].dropna().astype(str).unique().tolist())
        if subcat_col
        else [],
        "unique_risk_grades": sorted(fund_master_df[risk_col].dropna().astype(str).unique().tolist())
        if risk_col
        else [],
        "scheme_counts_per_fund_house": _counts(house_col),
        "scheme_counts_by_category": _counts(cat_col),
        "scheme_counts_by_subcategory": _counts(subcat_col),
        "scheme_counts_by_risk_grade": _counts(risk_col),
        "scheme_counts_by_plan": _counts(plan_col),
        "amfi_code_structure": amfi_structure,
    }

    if expense_col and pd.api.types.is_numeric_dtype(fund_master_df[expense_col]):
        exp = fund_master_df[expense_col].dropna()
        if not exp.empty:
            summary["expense_ratio_stats"] = {
                "min": round(float(exp.min()), 4),
                "median": round(float(exp.median()), 4),
                "mean": round(float(exp.mean()), 4),
                "max": round(float(exp.max()), 4),
            }

    return summary


def format_fund_master_report(summary: dict[str, Any]) -> str:
    """Render a concise, human-readable summary report for fund_master."""
    lines = [
        "Bluestock Fintech — Fund Master Exploration Report",
        "=" * 60,
        f"Source File      : {summary['source_file']}",
        f"Generated (UTC)  : {summary['generated_at_utc']}",
        f"Total Schemes    : {summary['total_schemes']}",
        f"Columns Detected : {', '.join(summary['columns_detected'])}",
        f"Column Mapping   : {json.dumps(summary['mapped_columns'])}",
        "",
        f"Unique Fund Houses ({len(summary['unique_fund_houses'])}):",
    ]
    for house, count in summary["scheme_counts_per_fund_house"].items():
        lines.append(f"  - {house}: {count} schemes")

    lines.append(f"\nScheme Counts by Category ({len(summary['unique_categories'])}):")
    for cat, count in summary["scheme_counts_by_category"].items():
        lines.append(f"  - {cat}: {count} schemes")

    lines.append(f"\nScheme Counts by Subcategory ({len(summary['unique_subcategories'])}):")
    for subcat, count in summary["scheme_counts_by_subcategory"].items():
        lines.append(f"  - {subcat}: {count} schemes")

    lines.append(f"\nScheme Counts by Risk Grade ({len(summary['unique_risk_grades'])}):")
    for risk, count in summary["scheme_counts_by_risk_grade"].items():
        lines.append(f"  - {risk}: {count} schemes")

    if summary.get("scheme_counts_by_plan"):
        lines.append("\nScheme Counts by Plan:")
        for plan, count in summary["scheme_counts_by_plan"].items():
            lines.append(f"  - {plan}: {count} schemes")

    amfi = summary.get("amfi_code_structure", {})
    if amfi:
        lines.extend(
            [
                "",
                "AMFI Scheme Code Structure:",
                f"  - Column             : {amfi['column']} (raw dtype: {amfi['raw_dtype']})",
                f"  - Unique Codes       : {amfi['unique_count']} / {amfi['total_records']}",
                f"  - Null / Duplicates  : {amfi['null_count']} null, {amfi['duplicate_count']} duplicate",
                f"  - All Numeric Digits : {amfi['all_digits']}",
                f"  - Length Distribution: {amfi['length_distribution']}",
                f"  - Min / Max Code     : {amfi['min_code']} / {amfi['max_code']}",
                f"  - Leading Zeros      : {amfi['leading_zero_count']}",
                f"  - Sample Codes       : {', '.join(amfi['sample_codes'])}",
            ]
        )

    if summary.get("expense_ratio_stats"):
        lines.extend(["", f"Expense Ratio Stats (%): {summary['expense_ratio_stats']}"])

    return "\n".join(lines) + "\n"


def validate_amfi_codes(
    datasets: dict[str, pd.DataFrame],
) -> dict[str, Any]:
    """Compare AMFI scheme codes in fund_master against nav_history and other tables."""
    fm_key = next((k for k in datasets if "fund_master" in k.lower()), None)
    nav_key = next((k for k in datasets if "nav_history" in k.lower()), None)

    result: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "limitations": [],
        "fund_master_file": fm_key,
        "nav_history_file": nav_key,
        "primary_comparison": {},
        "secondary_checks": {},
    }

    if not fm_key or not nav_key:
        missing = []
        if not fm_key:
            missing.append("fund_master CSV")
        if not nav_key:
            missing.append("nav_history CSV")
        result["status"] = "incomplete_missing_datasets"
        result["limitations"].append(
            f"AMFI validation could not be completed because {', '.join(missing)} "
            f"was not found in data/raw/."
        )
        return result

    fm_df = datasets[fm_key]
    nav_df = datasets[nav_key]
    fm_col = find_column(fm_df, ["amfi_code", "scheme_code"], ["code"])
    nav_col = find_column(nav_df, ["amfi_code", "scheme_code"], ["code"])

    if not fm_col or not nav_col:
        result["status"] = "incomplete_missing_columns"
        result["limitations"].append(
            f"Could not locate AMFI code column (fund_master={fm_col}, nav_history={nav_col})."
        )
        return result

    fm_codes_norm = normalize_amfi_code(fm_df[fm_col])
    nav_codes_norm = normalize_amfi_code(nav_df[nav_col])

    fm_missing = int(fm_codes_norm.isna().sum())
    nav_missing = int(nav_codes_norm.isna().sum())

    fm_set = set(fm_codes_norm.dropna().tolist())
    nav_set = set(nav_codes_norm.dropna().tolist())

    matched = sorted(fm_set & nav_set)
    in_fm_only = sorted(fm_set - nav_set)
    in_nav_only = sorted(nav_set - fm_set)

    match_pct = round((len(matched) / len(fm_set) * 100.0) if fm_set else 0.0, 2)

    result["primary_comparison"] = {
        "fund_master_code_column": fm_col,
        "nav_history_code_column": nav_col,
        "fund_master_total_rows": int(len(fm_df)),
        "nav_history_total_rows": int(len(nav_df)),
        "fund_master_missing_codes": fm_missing,
        "nav_history_missing_codes": nav_missing,
        "fund_master_unique_codes": len(fm_set),
        "nav_history_unique_codes": len(nav_set),
        "matched_codes_count": len(matched),
        "match_percentage": match_pct,
        "in_fund_master_not_in_nav": in_fm_only,
        "in_nav_not_in_fund_master": in_nav_only,
    }

    # Optional secondary referential integrity checks on other scheme-keyed datasets
    for name, other_df in datasets.items():
        if name in {fm_key, nav_key}:
            continue
        other_col = find_column(other_df, ["amfi_code", "scheme_code"], ["amfi"])
        if not other_col:
            continue
        other_norm = normalize_amfi_code(other_df[other_col])
        other_set = set(other_norm.dropna().tolist())
        other_matched = sorted(other_set & fm_set)
        other_orphans = sorted(other_set - fm_set)
        fm_missing_in_other = sorted(fm_set - other_set)
        result["secondary_checks"][name] = {
            "code_column": other_col,
            "missing_codes": int(other_norm.isna().sum()),
            "unique_codes": len(other_set),
            "matched_with_fund_master": len(other_matched),
            "coverage_of_fund_master_pct": round((len(other_matched) / len(fm_set) * 100.0) if fm_set else 0.0, 2),
            "unmatched_in_dataset": other_orphans,
            "fund_master_codes_not_in_dataset": fm_missing_in_other,
        }

    return result


def build_validation_csv_rows(validation: dict[str, Any], fm_df: pd.DataFrame | None) -> pd.DataFrame:
    """Build a scheme-level CSV table for AMFI validation results."""
    primary = validation.get("primary_comparison", {})
    if not primary:
        return pd.DataFrame(
            [
                {
                    "amfi_code": None,
                    "scheme_name": None,
                    "in_fund_master": False,
                    "in_nav_history": False,
                    "status": validation.get("status", "unknown"),
                }
            ]
        )

    fm_name_map: dict[str, str] = {}
    fm_col = primary["fund_master_code_column"]
    if fm_df is not None:
        name_col = find_column(fm_df, ["scheme_name", "name"], ["name"])
        if name_col:
            tmp = fm_df.copy()
            tmp["_norm_code"] = normalize_amfi_code(tmp[fm_col])
            for _, row in tmp.dropna(subset=["_norm_code"]).iterrows():
                fm_name_map[str(row["_norm_code"])] = str(row[name_col])

    in_fm_only = set(primary["in_fund_master_not_in_nav"])
    in_nav_only = set(primary["in_nav_not_in_fund_master"])
    all_codes = sorted(set(fm_name_map.keys()) | in_fm_only | in_nav_only)

    rows = []
    for code in all_codes:
        in_fm = code not in in_nav_only
        in_nav = code not in in_fm_only
        if in_fm and in_nav:
            status = "matched"
        elif in_fm and not in_nav:
            status = "missing_in_nav_history"
        else:
            status = "orphan_in_nav_history"
        rows.append(
            {
                "amfi_code": code,
                "scheme_name": fm_name_map.get(code, ""),
                "in_fund_master": in_fm,
                "in_nav_history": in_nav,
                "status": status,
            }
        )
    return pd.DataFrame(rows)


def run_ingestion(
    raw_dir: Path = DEFAULT_RAW_DIR,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    save_reports: bool = True,
    print_preview: bool = True,
) -> dict[str, Any]:
    """Execute full Day 1 ingestion, profiling, fund master exploration, and validation."""
    csv_files = discover_csv_files(raw_dir)
    live_nav_dir = raw_dir / "live_nav"
    live_nav_files = sorted(live_nav_dir.glob("*.csv")) if live_nav_dir.exists() else []

    if not csv_files:
        message = (
            f"No CSV datasets found in {raw_dir}. "
            "Place the 10 internship CSV files into data/raw/ and re-run this script."
        )
        LOGGER.warning(message)
        summary = {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "raw_dir": str(raw_dir),
            "datasets_found": 0,
            "live_nav_files_found": len(live_nav_files),
            "status": "no_datasets_found",
            "message": message,
            "datasets": [],
        }
        if save_reports:
            reports_dir.mkdir(parents=True, exist_ok=True)
            (reports_dir / "data_quality_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary

    print(f"Discovered {len(csv_files)} CSV dataset(s) in {raw_dir}")
    if live_nav_files:
        print(f"Also found {len(live_nav_files)} live-fetched NAV CSV(s) in {live_nav_dir}")

    datasets: dict[str, pd.DataFrame] = {}
    profiles: list[dict[str, Any]] = []
    overview_rows: list[dict[str, Any]] = []

    for csv_path in csv_files:
        df, profile = inspect_dataset(csv_path, print_preview=print_preview)
        datasets[csv_path.name] = df
        profiles.append(profile)
        overview_rows.append(
            {
                "filename": profile["filename"],
                "rows": profile["rows"],
                "columns": profile["columns"],
                "total_missing_cells": profile["total_missing_cells"],
                "duplicate_rows": profile["duplicate_rows"],
                "duplicate_pct": profile["duplicate_pct"],
                "anomaly_count": profile["anomaly_count"],
            }
        )

    quality_summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_dir": str(raw_dir.relative_to(PROJECT_ROOT)) if raw_dir.is_relative_to(PROJECT_ROOT) else str(raw_dir),
        "datasets_found": len(csv_files),
        "live_nav_files_found": len(live_nav_files),
        "total_rows_across_datasets": sum(p["rows"] for p in profiles),
        "status": "complete" if len(csv_files) == 10 else "partial",
        "datasets": profiles,
    }

    # Fund master exploration
    fm_key = next((k for k in datasets if "fund_master" in k.lower()), None)
    fund_master_summary: dict[str, Any] | None = None
    if fm_key:
        fund_master_summary = explore_fund_master(datasets[fm_key], fm_key)
        print("\n" + "=" * 80)
        print(format_fund_master_report(fund_master_summary))

    # AMFI code validation
    amfi_validation = validate_amfi_codes(datasets)
    print("=" * 80)
    print("AMFI SCHEME CODE VALIDATION")
    print("-" * 80)
    if amfi_validation["status"] == "complete":
        pc = amfi_validation["primary_comparison"]
        print(f"Fund Master ({amfi_validation['fund_master_file']}): {pc['fund_master_unique_codes']} unique codes")
        print(f"NAV History ({amfi_validation['nav_history_file']}): {pc['nav_history_unique_codes']} unique codes")
        print(f"Matched Codes  : {pc['matched_codes_count']} ({pc['match_percentage']}%)")
        print(f"Missing in NAV : {pc['in_fund_master_not_in_nav'] or 'None'}")
        print(f"Orphans in NAV : {pc['in_nav_not_in_fund_master'] or 'None'}")
        if amfi_validation["secondary_checks"]:
            print("\nSecondary Cross-Checks:")
            for ds_name, stats in amfi_validation["secondary_checks"].items():
                print(
                    f"  - {ds_name}: {stats['matched_with_fund_master']}/{pc['fund_master_unique_codes']} "
                    f"({stats['coverage_of_fund_master_pct']}%) matched, "
                    f"{len(stats['unmatched_in_dataset'])} orphan(s)"
                )
    else:
        print(f"Status: {amfi_validation['status']}")
        for lim in amfi_validation["limitations"]:
            print(f"  - {lim}")

    if save_reports:
        reports_dir.mkdir(parents=True, exist_ok=True)
        (reports_dir / "data_quality_summary.json").write_text(
            json.dumps(quality_summary, indent=2), encoding="utf-8"
        )
        pd.DataFrame(overview_rows).to_csv(reports_dir / "data_quality_summary.csv", index=False)

        if fund_master_summary:
            (reports_dir / "fund_master_summary.json").write_text(
                json.dumps(fund_master_summary, indent=2), encoding="utf-8"
            )
            (reports_dir / "fund_master_summary.txt").write_text(
                format_fund_master_report(fund_master_summary), encoding="utf-8"
            )

        (reports_dir / "amfi_validation_report.json").write_text(
            json.dumps(amfi_validation, indent=2), encoding="utf-8"
        )
        val_df = build_validation_csv_rows(amfi_validation, datasets.get(fm_key) if fm_key else None)
        val_df.to_csv(reports_dir / "amfi_validation_report.csv", index=False)

        print(f"\nSaved reports to: {reports_dir}")

    return {
        "quality_summary": quality_summary,
        "fund_master_summary": fund_master_summary,
        "amfi_validation": amfi_validation,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest and profile Day 1 Bluestock MF CSV datasets.")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR, help="Directory containing raw CSV files.")
    parser.add_argument(
        "--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR, help="Directory where reports will be written."
    )
    parser.add_argument("--no-save", action="store_true", help="Inspect datasets without writing report files.")
    parser.add_argument("--quiet", action="store_true", help="Suppress head() previews.")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    args = parse_args()
    run_ingestion(
        raw_dir=args.raw_dir,
        reports_dir=args.reports_dir,
        save_reports=not args.no_save,
        print_preview=not args.quiet,
    )


if __name__ == "__main__":
    main()
