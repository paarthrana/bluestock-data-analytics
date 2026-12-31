"""Day 1 Live Mutual Fund NAV Fetcher (MFAPI.in) with Strict Scheme Validation.

Fetches historical NAV time series and scheme metadata from the public
``https://api.mfapi.in/mf/{scheme_code}`` REST API using a reusable client,
strictly validates scheme identity (fund house, plan, option, aliases, ISIN,
and schema), detects anomalies (without silently mutating raw NAV rows), and
saves each verified scheme separately under ``data/raw/live_nav/``.

Run from the repository root:
    python3 src/live_nav_fetch.py
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "live_nav"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "reports" / "live_nav_fetch_report.json"

MFAPI_BASE_URL = "https://api.mfapi.in/mf"
DEFAULT_TIMEOUT_SECONDS = 20
DEFAULT_MAX_RETRIES = 2


@dataclass(frozen=True)
class SchemeSpec:
    """Verified target mutual fund specification for strict API validation."""

    scheme_code: str
    label: str
    output_slug: str
    expected_fund_house: str
    expected_plan: str  # "Direct" or "Regular"
    expected_option: str  # "Growth" or "IDCW"
    expected_name_aliases: tuple[str, ...]
    expected_isin_growth: str | None = None
    original_prompt_code: str | None = None
    rename_note: str = ""


# Independently verified against https://api.mfapi.in/mf/search, live metadata,
# ISIN checks, and external AMC/AMFI sources (see reports/mfapi_search_evidence.json).
TARGET_SCHEME_SPECS: dict[str, SchemeSpec] = {
    "119018": SchemeSpec(
        scheme_code="119018",
        label="HDFC Large Cap (formerly HDFC Top 100) - Direct Growth",
        output_slug="hdfc_large_cap_direct_growth",
        expected_fund_house="HDFC Mutual Fund",
        expected_plan="Direct",
        expected_option="Growth",
        expected_name_aliases=("hdfc large cap fund", "hdfc top 100 fund"),
        expected_isin_growth="INF179K01YV8",
        original_prompt_code="125497",
        rename_note="Renamed from HDFC Top 100 Fund to HDFC Large Cap Fund.",
    ),
    "103504": SchemeSpec(
        scheme_code="103504",
        label="SBI Large Cap (formerly SBI Bluechip) - Regular Growth",
        output_slug="sbi_large_cap_regular_growth",
        expected_fund_house="SBI Mutual Fund",
        expected_plan="Regular",
        expected_option="Growth",
        expected_name_aliases=("sbi large cap fund", "sbi bluechip fund"),
        expected_isin_growth="INF200K01180",
        original_prompt_code="119551",
        rename_note="Renamed from SBI Bluechip Fund to SBI Large Cap Fund.",
    ),
    "108466": SchemeSpec(
        scheme_code="108466",
        label="ICICI Prudential Large Cap (erstwhile Bluechip) - Regular Growth",
        output_slug="icici_large_cap_regular_growth",
        expected_fund_house="ICICI Prudential Mutual Fund",
        expected_plan="Regular",
        expected_option="Growth",
        expected_name_aliases=(
            "icici prudential large cap fund",
            "icici prudential bluechip fund",
        ),
        expected_isin_growth="INF109K01BL4",
        original_prompt_code="120503",
        rename_note="MFAPI explicitly labels it 'ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)'.",
    ),
    "106235": SchemeSpec(
        scheme_code="106235",
        label="Nippon India Large Cap - Regular Growth",
        output_slug="nippon_large_cap_regular_growth",
        expected_fund_house="Nippon India Mutual Fund",
        expected_plan="Regular",
        expected_option="Growth",
        expected_name_aliases=("nippon india large cap fund",),
        expected_isin_growth="INF204K01562",
        original_prompt_code="118632",
        rename_note="Original code 118632 resolved to Direct Plan; 106235 matches Regular Plan in 01_fund_master.csv.",
    ),
    "112277": SchemeSpec(
        scheme_code="112277",
        label="Axis Large Cap (formerly Axis Bluechip) - Regular Growth",
        output_slug="axis_large_cap_regular_growth",
        expected_fund_house="Axis Mutual Fund",
        expected_plan="Regular",
        expected_option="Growth",
        expected_name_aliases=("axis large cap fund", "axis bluechip fund"),
        expected_isin_growth="INF846K01164",
        original_prompt_code="119092",
        rename_note="Renamed from Axis Bluechip Fund to Axis Large Cap Fund.",
    ),
    "114458": SchemeSpec(
        scheme_code="114458",
        label="Kotak Large Cap (formerly Kotak Bluechip) - Regular Growth",
        output_slug="kotak_large_cap_regular_growth",
        expected_fund_house="Kotak Mahindra Mutual Fund",
        expected_plan="Regular",
        expected_option="Growth",
        expected_name_aliases=("kotak large cap fund", "kotak bluechip fund"),
        expected_isin_growth="INF174K01153",
        original_prompt_code="120841",
        rename_note="Renamed from Kotak Bluechip Fund to Kotak Large Cap Fund.",
    ),
}

# Backward-compatible code -> label mapping.
TARGET_SCHEMES: dict[str, str] = {code: spec.label for code, spec in TARGET_SCHEME_SPECS.items()}


class MFAPIError(RuntimeError):
    """Raised when MFAPI returns an invalid response or fails to respond."""


class SchemeValidationError(MFAPIError):
    """Raised when live MFAPI metadata does not match the expected scheme spec."""


def slugify(text: str) -> str:
    """Convert a scheme label into a safe lowercase filename slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return cleaned or "scheme"


def _normalize_text(text: str) -> str:
    """Normalize text for case-insensitive token/substring comparison."""
    # Remove parenthetical notes (e.g., '(erstwhile Bluechip Fund)') only in secondary copy;
    # keep alphanumeric tokens and single spaces.
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9&]+", " ", text.lower())).strip()


def _detect_plan(scheme_name: str) -> str | None:
    """Detect plan type ('Direct', 'Regular', 'Institutional', or None) from scheme name."""
    norm = _normalize_text(scheme_name)
    has_direct = bool(re.search(r"\bdirect\b", norm))
    has_regular = bool(re.search(r"\bregular\b", norm))
    has_inst = bool(re.search(r"\binstitutional\b", norm))
    if has_direct and not has_regular:
        return "Direct"
    if has_regular and not has_direct:
        return "Regular"
    if has_inst and not has_direct and not has_regular:
        return "Institutional"
    return None


def _detect_option(scheme_name: str) -> str | None:
    """Detect payout/growth option from scheme name."""
    norm = _normalize_text(scheme_name)
    has_growth = bool(re.search(r"\bgrowth\b", norm))
    has_idcw = bool(
        re.search(r"\bidcw\b|\bdividend\b|income distribution cum capital withdrawal", norm)
    )
    has_bonus = bool(re.search(r"\bbonus\b", norm))
    if has_bonus:
        return "Bonus"
    if has_idcw and not has_growth:
        return "IDCW"
    if has_growth and not has_idcw:
        return "Growth"
    return None


def validate_mfapi_payload(payload: Any, scheme_code: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Validate structure and required keys of an MFAPI JSON response."""
    if not isinstance(payload, dict):
        raise MFAPIError(f"Scheme {scheme_code}: expected JSON object, got {type(payload).__name__}.")

    status = str(payload.get("status", "")).upper()
    if status and status != "SUCCESS":
        raise MFAPIError(f"Scheme {scheme_code}: API returned non-success status '{status}'.")

    meta = payload.get("meta")
    if not isinstance(meta, dict):
        raise MFAPIError(f"Scheme {scheme_code}: missing or invalid 'meta' object in response.")

    data = payload.get("data")
    if not isinstance(data, list) or len(data) == 0:
        raise MFAPIError(f"Scheme {scheme_code}: missing or empty 'data' NAV history list.")

    for idx, row in enumerate(data[:5]):
        if not isinstance(row, dict) or "date" not in row or "nav" not in row:
            raise MFAPIError(
                f"Scheme {scheme_code}: NAV record at index {idx} must contain 'date' and 'nav' fields."
            )

    return meta, data


def validate_scheme_identity(meta: dict[str, Any], spec: SchemeSpec) -> dict[str, Any]:
    """Strictly verify live MFAPI metadata against the expected SchemeSpec.

    Checks scheme code, fund house, scheme name identity (allowing documented
    AMC rename aliases while rejecting adjacent/unrelated schemes such as
    'Large & Mid Cap', 'Focused Large-Cap', or 'US Bluechip'), plan
    (Direct vs Regular), option (Growth vs IDCW/Bonus), and optional ISIN.
    """
    actual_code = str(meta.get("scheme_code", "")).strip()
    actual_name = str(meta.get("scheme_name", "")).strip()
    actual_house = str(meta.get("fund_house", "")).strip()
    actual_isin = str(meta.get("isin_growth") or "").strip() or None

    errors: list[str] = []

    # 1. Scheme code exact match
    if actual_code != spec.scheme_code:
        errors.append(f"scheme_code mismatch: expected '{spec.scheme_code}', got '{actual_code}'")

    # 2. Fund house match
    if _normalize_text(actual_house) != _normalize_text(spec.expected_fund_house):
        errors.append(f"fund_house mismatch: expected '{spec.expected_fund_house}', got '{actual_house}'")

    # 3. Plan match (Direct vs Regular)
    actual_plan = _detect_plan(actual_name)
    if actual_plan != spec.expected_plan:
        errors.append(
            f"plan mismatch: expected '{spec.expected_plan}', detected '{actual_plan}' in '{actual_name}'"
        )

    # 4. Option match (Growth vs IDCW/Dividend/Bonus)
    actual_option = _detect_option(actual_name)
    if actual_option != spec.expected_option:
        errors.append(
            f"option mismatch: expected '{spec.expected_option}', detected '{actual_option}' in '{actual_name}'"
        )

    # 5. Scheme identity match (before parenthetical rename notes and before '- Direct/- Regular')
    base_name_raw = re.split(r"\(", actual_name, maxsplit=1)[0]
    base_name_raw = re.split(r"\s*-\s*(?:direct|regular|institutional)\b", base_name_raw, maxsplit=1, flags=re.I)[0]
    norm_base = _normalize_text(base_name_raw)
    norm_aliases = [_normalize_text(a) for a in spec.expected_name_aliases]
    if norm_base not in norm_aliases:
        errors.append(
            f"scheme_name identity mismatch: base '{norm_base}' does not match expected aliases {norm_aliases} "
            f"(full API name: '{actual_name}')"
        )

    # 6. ISIN match (if specified)
    if spec.expected_isin_growth and actual_isin != spec.expected_isin_growth:
        errors.append(
            f"isin_growth mismatch: expected '{spec.expected_isin_growth}', got '{actual_isin}'"
        )

    if errors:
        raise SchemeValidationError(
            f"Scheme {spec.scheme_code} ({spec.label}) failed strict validation: " + "; ".join(errors)
        )

    return {
        "verified": True,
        "detected_plan": actual_plan,
        "detected_option": actual_option,
        "matched_base_name": norm_base,
        "isin_verified": bool(spec.expected_isin_growth and actual_isin == spec.expected_isin_growth),
    }


def parse_nav_dataframe(
    meta: dict[str, Any],
    data: list[dict[str, Any]],
    fallback_code: str,
    fallback_name: str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any], list[dict[str, Any]]]:
    """Convert validated MFAPI metadata and NAV rows into a typed DataFrame.

    Preserves raw NAV rows unchanged and returns detailed anomaly records for
    any non-positive NAVs, invalid dates, invalid numerics, or duplicate dates.
    """
    df = pd.DataFrame(data)
    if "date" not in df.columns or "nav" not in df.columns:
        raise MFAPIError(f"Scheme {fallback_code}: NAV dataset missing required 'date' or 'nav' column.")

    initial_rows = len(df)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")

    invalid_dates = int(df["date"].isna().sum())
    invalid_navs = int(df["nav"].isna().sum())

    scheme_code = str(meta.get("scheme_code") or fallback_code).strip()
    scheme_name = str(meta.get("scheme_name") or fallback_name or "").strip()
    fund_house = str(meta.get("fund_house") or "").strip()
    scheme_category = str(meta.get("scheme_category") or "").strip()

    df["scheme_code"] = scheme_code
    df["scheme_name"] = scheme_name
    df["fund_house"] = fund_house
    df["scheme_category"] = scheme_category

    df = df[["scheme_code", "scheme_name", "fund_house", "scheme_category", "date", "nav"]]
    df = df.sort_values("date", kind="mergesort").reset_index(drop=True)

    # Record non-positive NAV anomalies without deleting or mutating raw records.
    anomalies: list[dict[str, Any]] = []
    non_pos_mask = df["nav"].notna() & (df["nav"] <= 0)
    for idx in df.index[non_pos_mask]:
        dt = df.at[idx, "date"]
        nav_val = float(df.at[idx, "nav"])
        is_valid_dt = pd.notna(dt)
        weekday = dt.day_name() if is_valid_dt else None
        is_weekend = bool(dt.dayofweek >= 5) if is_valid_dt else False
        anomalies.append(
            {
                "type": "non_positive_nav",
                "date": str(dt.date()) if is_valid_dt else None,
                "weekday": weekday,
                "is_weekend": is_weekend,
                "nav": nav_val,
                "classification": (
                    "non_trading_day_placeholder"
                    if is_weekend and nav_val == 0.0
                    else "review_required"
                ),
                "day2_handling": (
                    "Exclude from cleaned NAV series (do not forward-fill across non-trading Sunday; "
                    "keep raw row intact in data/raw/live_nav/)."
                    if is_weekend and nav_val == 0.0
                    else "Manual review required before Day 2 cleaning."
                ),
            }
        )

    parse_stats: dict[str, Any] = {
        "raw_rows": initial_rows,
        "invalid_date_rows": invalid_dates,
        "invalid_nav_rows": invalid_navs,
        "duplicate_date_rows": int(df.duplicated(subset=["date"]).sum()),
        "non_positive_nav_rows": int(non_pos_mask.sum()),
    }
    return df, parse_stats, anomalies


def fetch_scheme_nav(
    scheme_code: str | int,
    expected_name: str | None = None,
    *,
    scheme_spec: SchemeSpec | None = None,
    strict_validation: bool = True,
    base_url: str = MFAPI_BASE_URL,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    session: requests.Session | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fetch, strictly validate, and parse historical NAV data for one AMFI scheme code."""
    code_str = str(scheme_code).strip()
    if not code_str.isdigit():
        raise ValueError(f"Invalid scheme_code '{scheme_code}': must contain digits only.")

    spec = scheme_spec or TARGET_SCHEME_SPECS.get(code_str)
    label = spec.label if spec else (expected_name or "N/A")
    url = f"{base_url.rstrip('/')}/{code_str}"
    http = session or requests.Session()
    headers = {"Accept": "application/json", "User-Agent": "Bluestock-MF-Analytics/1.0"}

    last_error: Exception | None = None
    payload: Any = None

    for attempt in range(1, max_retries + 2):
        try:
            LOGGER.info("Fetching scheme %s (%s) from %s [attempt %d]", code_str, label, url, attempt)
            response = http.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            payload = response.json()
            break
        except requests.exceptions.Timeout as exc:
            last_error = MFAPIError(f"Request timed out after {timeout}s for scheme {code_str}: {exc}")
        except requests.exceptions.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else "unknown"
            last_error = MFAPIError(f"HTTP error {status_code} for scheme {code_str}: {exc}")
            if isinstance(status_code, int) and 400 <= status_code < 500 and status_code != 429:
                raise last_error from exc
        except requests.exceptions.RequestException as exc:
            last_error = MFAPIError(f"Network/request error for scheme {code_str}: {exc}")
        except ValueError as exc:
            last_error = MFAPIError(f"Invalid JSON response for scheme {code_str}: {exc}")

        if attempt <= max_retries:
            wait_s = min(2 ** (attempt - 1), 4)
            LOGGER.warning("%s — retrying in %ds", last_error, wait_s)
            time.sleep(wait_s)
        else:
            raise last_error  # type: ignore[misc]

    meta, data = validate_mfapi_payload(payload, code_str)

    validation_result: dict[str, Any] = {"verified": False, "note": "No SchemeSpec provided."}
    if spec is not None and strict_validation:
        validation_result = validate_scheme_identity(meta, spec)
    elif strict_validation and expected_name:
        raise SchemeValidationError(
            f"Strict validation enabled for scheme {code_str}, but no SchemeSpec was provided."
        )

    df, parse_stats, anomalies = parse_nav_dataframe(
        meta, data, fallback_code=code_str, fallback_name=label
    )

    valid_dates = df["date"].dropna()
    valid_navs = df["nav"].dropna()

    metadata_summary: dict[str, Any] = {
        "scheme_code": str(meta.get("scheme_code") or code_str),
        "original_prompt_code": spec.original_prompt_code if spec else None,
        "expected_label": label,
        "scheme_name": meta.get("scheme_name"),
        "fund_house": meta.get("fund_house"),
        "scheme_type": meta.get("scheme_type"),
        "scheme_category": meta.get("scheme_category"),
        "plan": validation_result.get("detected_plan") or _detect_plan(str(meta.get("scheme_name", ""))),
        "option": validation_result.get("detected_option") or _detect_option(str(meta.get("scheme_name", ""))),
        "isin_growth": meta.get("isin_growth"),
        "isin_div_reinvestment": meta.get("isin_div_reinvestment"),
        "rename_note": spec.rename_note if spec else "",
        "api_url": url,
        "verification": validation_result,
        "rows_fetched": int(len(df)),
        "date_min": str(valid_dates.min().date()) if not valid_dates.empty else None,
        "date_max": str(valid_dates.max().date()) if not valid_dates.empty else None,
        "latest_nav": round(float(valid_navs.iloc[-1]), 4) if not valid_navs.empty else None,
        "parse_stats": parse_stats,
        "anomalies": anomalies,
    }
    return df, metadata_summary


def save_scheme_csv(df: pd.DataFrame, scheme_code: str, slug: str, output_dir: Path) -> Path:
    """Save a verified scheme's raw NAV history to an individual CSV file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_df = df.copy()
    out_df["date"] = out_df["date"].dt.strftime("%Y-%m-%d")
    filename = f"nav_{scheme_code}_{slugify(slug)}.csv"
    out_path = output_dir / filename
    out_df.to_csv(out_path, index=False)
    return out_path


def fetch_multiple_schemes(
    scheme_specs: dict[str, SchemeSpec] = TARGET_SCHEME_SPECS,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    report_path: Path = DEFAULT_REPORT_PATH,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    save_outputs: bool = True,
    strict_validation: bool = True,
) -> dict[str, Any]:
    """Fetch and strictly validate multiple mutual fund schemes."""
    results: list[dict[str, Any]] = []
    success_count = 0

    with requests.Session() as session:
        for code, spec in scheme_specs.items():
            entry: dict[str, Any] = {
                "scheme_code": code,
                "original_prompt_code": spec.original_prompt_code,
                "expected_label": spec.label,
                "expected_fund_house": spec.expected_fund_house,
                "expected_plan": spec.expected_plan,
                "expected_option": spec.expected_option,
                "expected_isin_growth": spec.expected_isin_growth,
                "status": "pending",
            }
            try:
                df, meta = fetch_scheme_nav(
                    scheme_code=code,
                    scheme_spec=spec,
                    strict_validation=strict_validation,
                    timeout=timeout,
                    max_retries=max_retries,
                    session=session,
                )
                entry.update(
                    {
                        "status": "success",
                        "verification_status": "VERIFIED" if meta["verification"]["verified"] else "UNVERIFIED",
                        "metadata": meta,
                    }
                )
                if save_outputs:
                    out_path = save_scheme_csv(df, code, spec.output_slug, output_dir)
                    entry["output_file"] = (
                        str(out_path.relative_to(PROJECT_ROOT))
                        if out_path.is_relative_to(PROJECT_ROOT)
                        else str(out_path)
                    )
                success_count += 1
                LOGGER.info(
                    "VERIFIED %s (%s): %d rows [%s to %s], latest NAV=%s, non_pos=%d",
                    code,
                    meta.get("scheme_name"),
                    meta["rows_fetched"],
                    meta["date_min"],
                    meta["date_max"],
                    meta["latest_nav"],
                    meta["parse_stats"]["non_positive_nav_rows"],
                )
            except (MFAPIError, ValueError) as exc:
                entry.update(
                    {
                        "status": "failed",
                        "verification_status": "FAILED_VALIDATION"
                        if isinstance(exc, SchemeValidationError)
                        else "FETCH_ERROR",
                        "error": str(exc),
                    }
                )
                LOGGER.error("FAILED %s (%s): %s", code, spec.label, exc)
            results.append(entry)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "api_base_url": MFAPI_BASE_URL,
        "strict_validation": strict_validation,
        "output_dir": str(output_dir.relative_to(PROJECT_ROOT))
        if output_dir.is_relative_to(PROJECT_ROOT)
        else str(output_dir),
        "total_requested": len(scheme_specs),
        "total_succeeded": success_count,
        "total_failed": len(scheme_specs) - success_count,
        "audit_archive_dir": "data/raw/live_nav_audit_original",
        "schemes": results,
    }

    if save_outputs:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        LOGGER.info("Saved live NAV fetch report to %s", report_path)

    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch verified mutual fund NAV history from mfapi.in.")
    parser.add_argument(
        "--codes",
        nargs="+",
        help="Optional subset of verified AMFI scheme codes (defaults to all 6 Day 1 schemes).",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output folder for NAV CSVs.")
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH, help="JSON summary report path.")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS, help="HTTP timeout in seconds.")
    parser.add_argument("--retries", type=int, default=DEFAULT_MAX_RETRIES, help="Retry attempts for transient errors.")
    parser.add_argument("--no-save", action="store_true", help="Fetch and validate without writing CSV/report files.")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    args = parse_args()

    if args.codes:
        specs: dict[str, SchemeSpec] = {}
        for raw_code in args.codes:
            code = str(raw_code).strip()
            if code not in TARGET_SCHEME_SPECS:
                LOGGER.error("Scheme code %s is not in verified TARGET_SCHEME_SPECS. Refusing unverified fetch.", code)
                return 2
            specs[code] = TARGET_SCHEME_SPECS[code]
    else:
        specs = TARGET_SCHEME_SPECS

    report = fetch_multiple_schemes(
        scheme_specs=specs,
        output_dir=args.output_dir,
        report_path=args.report_path,
        timeout=args.timeout,
        max_retries=args.retries,
        save_outputs=not args.no_save,
        strict_validation=True,
    )

    print("\n" + "=" * 90)
    print("LIVE MFAPI NAV FETCH SUMMARY (STRICT VALIDATION)")
    print("-" * 90)
    print(f"Succeeded: {report['total_succeeded']} / {report['total_requested']} | Failed: {report['total_failed']}")
    for item in report["schemes"]:
        if item["status"] == "success":
            m = item["metadata"]
            print(
                f"  [VERIFIED] {item['scheme_code']} (was {m['original_prompt_code']}) | {m['scheme_name']} | "
                f"{m['rows_fetched']:,} rows ({m['date_min']} to {m['date_max']}) | "
                f"non_pos={m['parse_stats']['non_positive_nav_rows']} | -> {item.get('output_file', 'not saved')}"
            )
        else:
            print(f"  [FAILED]   {item['scheme_code']} | {item['expected_label']} | {item['error']}")

    return 0 if report["total_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
