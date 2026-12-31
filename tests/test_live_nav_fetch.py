"""Unit tests for src/live_nav_fetch.py strict scheme validation and error handling."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.live_nav_fetch import (  # noqa: E402
    MFAPIError,
    SchemeValidationError,
    TARGET_SCHEME_SPECS,
    fetch_multiple_schemes,
    fetch_scheme_nav,
    parse_nav_dataframe,
    validate_mfapi_payload,
    validate_scheme_identity,
)


def _sample_meta(
    scheme_code: str,
    scheme_name: str,
    fund_house: str,
    isin_growth: str | None,
) -> dict:
    return {
        "scheme_code": int(scheme_code),
        "scheme_name": scheme_name,
        "fund_house": fund_house,
        "scheme_type": "Open Ended Schemes",
        "scheme_category": "Equity Scheme - Large Cap Fund",
        "isin_growth": isin_growth,
        "isin_div_reinvestment": None,
    }


def _sample_payload(meta: dict, data: list[dict] | None = None) -> dict:
    return {
        "status": "SUCCESS",
        "meta": meta,
        "data": data
        if data is not None
        else [
            {"date": "24-12-2026", "nav": "105.2500"},
            {"date": "23-12-2026", "nav": "104.8000"},
        ],
    }


class TestLiveNavFetchValidation(unittest.TestCase):
    """Comprehensive validation tests for MFAPI ingestion."""

    def test_all_six_valid_scheme_mappings_pass(self) -> None:
        valid_live_names = {
            "119018": "HDFC Large Cap Fund - Direct Plan - Growth Option",
            "103504": "SBI Large Cap Fund - Regular Plan - Growth",
            "108466": "ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund) - Regular Plan - Growth",
            "106235": "Nippon India Large Cap Fund - Regular Plan - Growth Option",
            "112277": "Axis Large Cap Fund - Regular Plan - Growth Option",
            "114458": "Kotak Large Cap Fund - Regular Plan - Growth",
        }
        self.assertEqual(set(TARGET_SCHEME_SPECS.keys()), set(valid_live_names.keys()))
        for code, api_name in valid_live_names.items():
            spec = TARGET_SCHEME_SPECS[code]
            meta = _sample_meta(code, api_name, spec.expected_fund_house, spec.expected_isin_growth)
            result = validate_scheme_identity(meta, spec)
            self.assertTrue(result["verified"], msg=f"Failed for {code}")
            self.assertEqual(result["detected_plan"], spec.expected_plan)
            self.assertEqual(result["detected_option"], spec.expected_option)
            self.assertTrue(result["isin_verified"])

    def test_wrong_scheme_identity_rejected(self) -> None:
        spec = TARGET_SCHEME_SPECS["119018"]  # HDFC Large Cap Direct Growth
        bad_names = [
            "SBI SMALL CAP FUND - Direct Plan - Growth",
            "HDFC Large & Mid Cap Fund - Direct Plan - Growth Option",
            "HDFC Focused Large-Cap Fund -Direct Plan - Growth Option",
            "HDFC Money Market Fund - Direct Plan - Growth Option",
        ]
        for bad_name in bad_names:
            with self.subTest(bad_name=bad_name):
                meta = _sample_meta("119018", bad_name, spec.expected_fund_house, spec.expected_isin_growth)
                with self.assertRaises(SchemeValidationError):
                    validate_scheme_identity(meta, spec)

        icici_spec = TARGET_SCHEME_SPECS["108466"]
        us_meta = _sample_meta(
            "108466",
            "ICICI Prudential US Bluechip Equity Fund - Regular Plan - Growth",
            icici_spec.expected_fund_house,
            icici_spec.expected_isin_growth,
        )
        with self.assertRaises(SchemeValidationError):
            validate_scheme_identity(us_meta, icici_spec)

    def test_wrong_fund_house_rejected(self) -> None:
        spec = TARGET_SCHEME_SPECS["103504"]
        meta = _sample_meta(
            "103504",
            "SBI Large Cap Fund - Regular Plan - Growth",
            "HDFC Mutual Fund",
            spec.expected_isin_growth,
        )
        with self.assertRaises(SchemeValidationError) as ctx:
            validate_scheme_identity(meta, spec)
        self.assertIn("fund_house mismatch", str(ctx.exception))

    def test_direct_vs_regular_mismatch_rejected(self) -> None:
        # Expect Regular, get Direct
        nippon_spec = TARGET_SCHEME_SPECS["106235"]
        direct_meta = _sample_meta(
            "106235",
            "Nippon India Large Cap Fund - Direct Plan - Growth Option",
            nippon_spec.expected_fund_house,
            nippon_spec.expected_isin_growth,
        )
        with self.assertRaises(SchemeValidationError) as ctx:
            validate_scheme_identity(direct_meta, nippon_spec)
        self.assertIn("plan mismatch", str(ctx.exception))

        # Expect Direct, get Regular
        hdfc_spec = TARGET_SCHEME_SPECS["119018"]
        regular_meta = _sample_meta(
            "119018",
            "HDFC Large Cap Fund - Regular Plan - Growth Option",
            hdfc_spec.expected_fund_house,
            hdfc_spec.expected_isin_growth,
        )
        with self.assertRaises(SchemeValidationError) as ctx2:
            validate_scheme_identity(regular_meta, hdfc_spec)
        self.assertIn("plan mismatch", str(ctx2.exception))

    def test_growth_vs_idcw_mismatch_rejected(self) -> None:
        spec = TARGET_SCHEME_SPECS["114458"]  # Kotak Regular Growth
        for alt_name in (
            "Kotak Large Cap Fund - Regular Plan - IDCW",
            "Kotak Large Cap Fund - Regular Plan - Payout of Income Distribution cum capital withdrawal option",
            "Kotak Large Cap Fund - Regular Plan - Bonus Option",
        ):
            with self.subTest(alt_name=alt_name):
                meta = _sample_meta("114458", alt_name, spec.expected_fund_house, spec.expected_isin_growth)
                with self.assertRaises(SchemeValidationError) as ctx:
                    validate_scheme_identity(meta, spec)
                self.assertIn("option mismatch", str(ctx.exception))

    def test_wrong_isin_rejected(self) -> None:
        spec = TARGET_SCHEME_SPECS["112277"]
        meta = _sample_meta(
            "112277",
            "Axis Large Cap Fund - Regular Plan - Growth Option",
            spec.expected_fund_house,
            "INF000WRONG1",
        )
        with self.assertRaises(SchemeValidationError) as ctx:
            validate_scheme_identity(meta, spec)
        self.assertIn("isin_growth mismatch", str(ctx.exception))

    def test_invalid_api_response_rejected(self) -> None:
        invalid_payloads = [
            [],
            "not-a-dict",
            {"status": "ERROR", "meta": {}, "data": [{"date": "01-01-2025", "nav": "10.0"}]},
            {"status": "SUCCESS", "meta": None, "data": [{"date": "01-01-2025", "nav": "10.0"}]},
            {"status": "SUCCESS", "meta": {}, "data": []},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(MFAPIError):
                    validate_mfapi_payload(payload, "119018")

    def test_missing_nav_fields_rejected(self) -> None:
        bad_rows = [
            [{"date": "01-01-2025"}],  # missing nav
            [{"nav": "10.5"}],  # missing date
            [{"wrong": "value"}],  # missing both
        ]
        for rows in bad_rows:
            with self.subTest(rows=rows):
                with self.assertRaises(MFAPIError):
                    validate_mfapi_payload({"status": "SUCCESS", "meta": {}, "data": rows}, "119018")

    def test_non_positive_nav_detected_and_raw_preserved(self) -> None:
        meta = _sample_meta(
            "112277",
            "Axis Large Cap Fund - Regular Plan - Growth Option",
            "Axis Mutual Fund",
            "INF846K01164",
        )
        rows = [
            {"date": "05-04-2013", "nav": "11.95000"},
            {"date": "07-04-2013", "nav": "0.00000"},  # Sunday placeholder
            {"date": "08-04-2013", "nav": "11.95000"},
        ]
        df, stats, anomalies = parse_nav_dataframe(meta, rows, fallback_code="112277")
        # Raw row MUST remain preserved (3 rows, not 2).
        self.assertEqual(len(df), 3)
        self.assertEqual(stats["non_positive_nav_rows"], 1)
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]["date"], "2013-04-07")
        self.assertEqual(anomalies[0]["weekday"], "Sunday")
        self.assertTrue(anomalies[0]["is_weekend"])
        self.assertEqual(anomalies[0]["classification"], "non_trading_day_placeholder")

    def test_network_timeout_and_http_errors(self) -> None:
        with patch("requests.Session.get", side_effect=requests.exceptions.Timeout("timed out")):
            with self.assertRaises(MFAPIError) as ctx:
                fetch_scheme_nav("119018", max_retries=0, timeout=1)
            self.assertIn("timed out", str(ctx.exception).lower())

        resp_404 = MagicMock()
        resp_404.status_code = 404
        resp_404.raise_for_status.side_effect = requests.exceptions.HTTPError("404 Not Found", response=resp_404)
        with patch("requests.Session.get", return_value=resp_404):
            with self.assertRaises(MFAPIError) as ctx404:
                fetch_scheme_nav("119018", max_retries=0)
            self.assertIn("404", str(ctx404.exception))

        resp_500 = MagicMock()
        resp_500.status_code = 500
        resp_500.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error", response=resp_500)
        with patch("requests.Session.get", return_value=resp_500):
            with self.assertRaises(MFAPIError) as ctx500:
                fetch_scheme_nav("119018", max_retries=0)
            self.assertIn("500", str(ctx500.exception))

    def test_failed_validation_does_not_save_csv(self) -> None:
        spec = TARGET_SCHEME_SPECS["119018"]
        bad_payload = _sample_payload(
            _sample_meta("119018", "SBI SMALL CAP FUND - Direct Plan - Growth", "SBI Mutual Fund", "INF200K01T51")
        )
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = bad_payload

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "live_nav"
            report_path = Path(tmp) / "report.json"
            with patch("requests.Session.get", return_value=mock_resp):
                report = fetch_multiple_schemes(
                    scheme_specs={"119018": spec},
                    output_dir=out_dir,
                    report_path=report_path,
                    save_outputs=True,
                )
            self.assertEqual(report["total_succeeded"], 0)
            self.assertEqual(report["total_failed"], 1)
            self.assertEqual(report["schemes"][0]["verification_status"], "FAILED_VALIDATION")
            self.assertFalse(out_dir.exists() and any(out_dir.glob("*.csv")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
