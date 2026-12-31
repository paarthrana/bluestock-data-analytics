"""Unit and integration tests for Day 2 data cleaning, SQLite star schema, and SQL queries."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_cleaning import (  # noqa: E402
    clean_investor_transactions,
    clean_nav_history,
    clean_scheme_performance,
)

DB_PATH = PROJECT_ROOT / "database" / "bluestock_mf.db"
QUERIES_PATH = PROJECT_ROOT / "sql" / "queries.sql"
RECON_PATH = PROJECT_ROOT / "reports" / "day2_db_reconciliation.json"


def load_sql_queries(sql_path: Path) -> list[tuple[str, str]]:
    """Parse tagged SQL queries (-- Q{n}: ...) separated by semicolons."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"(--\s*Q\d+:.*?)(?=--\s*Q\d+:|\Z)", re.DOTALL)
    queries: list[tuple[str, str]] = []
    for block in pattern.findall(text):
        header = block.splitlines()[0].strip("- ").strip()
        stmt = block.strip()
        if ";" in stmt:
            stmt = stmt.split(";", 1)[0].strip() + ";"
        queries.append((header, stmt))
    return queries


class TestDay2Cleaning(unittest.TestCase):
    """Unit tests for reusable Day 2 cleaning functions."""

    def test_date_parsing_and_invalid_date_rejected(self) -> None:
        df = pd.DataFrame(
            {
                "amfi_code": ["119018", "119018", "119018"],
                "date": ["2025/01/02", "2025-01-03", "not-a-date"],
                "nav": [100.0, 101.0, 102.0],
            }
        )
        clean, rejected, metrics = clean_nav_history(df, calendar_freq=None)
        self.assertEqual(metrics["cleaned_rows"], 2)
        self.assertEqual(metrics["rejected_rows"], 1)
        self.assertEqual(clean["date"].tolist(), ["2025-01-02", "2025-01-03"])
        self.assertEqual(rejected["rejection_reason"].iloc[0], "invalid_date")

    def test_nav_positivity_axis_zero_and_per_scheme_imputation(self) -> None:
        df = pd.DataFrame(
            {
                "amfi_code": ["112277", "112277", "112277", "112277", "103504", "103504"],
                "date": [
                    "2013-04-05",  # Fri
                    "2013-04-07",  # Sun zero placeholder
                    "2013-04-08",  # Mon
                    "2013-04-10",  # Wed (Tue 2013-04-09 missing -> impute within 112277)
                    "2013-04-08",  # Mon (different scheme)
                    "2013-04-09",  # Tue
                ],
                "nav": [11.95, 0.0, 11.95, 12.10, 50.0, 50.5],
            }
        )
        clean, rejected, metrics = clean_nav_history(df, calendar_freq="B")
        # Axis Sunday zero row quarantined
        self.assertEqual(metrics["rejected_rows"], 1)
        self.assertEqual(rejected["date"].iloc[0], "2013-04-07")
        self.assertEqual(rejected["rejection_reason"].iloc[0], "non_trading_day_zero_nav_placeholder")
        # Tue 2013-04-09 imputed ONLY for 112277 using 112277's Mon value (11.95)
        imputed = clean[clean["is_imputed"] == 1]
        self.assertEqual(len(imputed), 1)
        self.assertEqual(imputed["amfi_code"].iloc[0], "112277")
        self.assertEqual(imputed["date"].iloc[0], "2013-04-09")
        self.assertAlmostEqual(float(imputed["nav"].iloc[0]), 11.95)
        self.assertTrue((clean["nav"] > 0).all())

    def test_duplicate_handling_exact_and_conflicting(self) -> None:
        df = pd.DataFrame(
            {
                "amfi_code": ["103504", "103504", "103504", "103504"],
                "date": ["2025-01-02", "2025-01-02", "2025-01-03", "2025-01-03"],
                "nav": [90.0, 90.0, 91.0, 92.5],  # exact dup + conflicting dup
            }
        )
        clean, rejected, metrics = clean_nav_history(df, calendar_freq=None)
        self.assertEqual(metrics["exact_duplicates_removed"], 1)
        self.assertEqual(metrics["conflicting_duplicates"], 2)
        self.assertEqual(len(clean), 1)
        self.assertEqual(clean["date"].iloc[0], "2025-01-02")
        self.assertEqual(len(rejected), 2)
        self.assertTrue((rejected["rejection_reason"] == "conflicting_duplicate_scheme_date").all())

    def test_transaction_type_amount_and_kyc_validation(self) -> None:
        df = pd.DataFrame(
            {
                "investor_id": ["INV1", "INV2", "INV3", "INV4", "INV5", "INV6"],
                "transaction_date": ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04", "2025-01-05", "2025-01-06"],
                "amfi_code": ["119551"] * 6,
                "transaction_type": ["sip", "lump sum", "Redeem", "SWITCH", "SIP", "SIP"],
                "amount_inr": [1000, 5000, 2000, 1000, -500, 1500],
                "state": ["Delhi"] * 6,
                "city": ["New Delhi"] * 6,
                "city_tier": ["T30"] * 6,
                "age_group": ["26-35"] * 6,
                "gender": ["Male"] * 6,
                "annual_income_lakh": [12.0] * 6,
                "payment_mode": ["UPI"] * 6,
                "kyc_status": ["verified", "pending", "Verified", "Verified", "Verified", "UNKNOWN_KYC"],
            }
        )
        clean, rejected, metrics = clean_investor_transactions(df)
        self.assertEqual(len(clean), 3)
        self.assertEqual(clean["transaction_type"].tolist(), ["SIP", "Lumpsum", "Redemption"])
        self.assertEqual(clean["kyc_status"].tolist(), ["Verified", "Pending", "Verified"])
        self.assertEqual(len(rejected), 3)
        self.assertEqual(metrics["flagged_anomalies"]["unknown_transaction_types"], ["SWITCH"])
        self.assertEqual(metrics["flagged_anomalies"]["unknown_kyc_statuses"], ["UNKNOWN_KYC"])
        self.assertEqual(metrics["flagged_anomalies"]["non_positive_amount_rows"], 1)

    def test_expense_ratio_validation_flags_without_deleting(self) -> None:
        df = pd.DataFrame(
            {
                "amfi_code": ["119551", "119552", "119598"],
                "scheme_name": ["A", "B", "C"],
                "fund_house": ["SBI"] * 3,
                "category": ["Large Cap"] * 3,
                "plan": ["Regular", "Direct", "Regular"],
                "return_1yr_pct": [10.0, 11.0, 12.0],
                "return_3yr_pct": [12.0, 13.0, 14.0],
                "return_5yr_pct": [14.0, 15.0, 16.0],
                "benchmark_3yr_pct": [11.0, 11.0, 11.0],
                "alpha": [1.0, 2.0, 3.0],
                "beta": [0.9, 0.9, 0.9],
                "sharpe_ratio": [0.8, -0.2, 1.1],
                "sortino_ratio": [1.2, 0.3, 1.5],
                "std_dev_ann_pct": [14.0, 14.0, 15.0],
                "max_drawdown_pct": [-18.0, -20.0, -22.0],
                "aum_crore": [10000, 2000, 5000],
                "expense_ratio_pct": [1.54, 0.05, 2.85],  # 1 ok, 2 out of range
                "morningstar_rating": [4, 3, 5],
                "risk_grade": ["Moderate"] * 3,
            }
        )
        clean, rejected, metrics = clean_scheme_performance(df)
        self.assertEqual(len(clean), 3)
        self.assertEqual(len(rejected), 0)
        self.assertEqual(clean["expense_ratio_status"].tolist(), ["ok", "out_of_range", "out_of_range"])
        self.assertEqual(clean["sharpe_status"].tolist(), ["ok", "negative", "ok"])
        self.assertEqual(metrics["flagged_anomalies"]["expense_ratio_out_of_range"], 2)
        self.assertEqual(metrics["flagged_anomalies"]["negative_sharpe_ratio"], 1)


class TestDay2DatabaseAndSQL(unittest.TestCase):
    """Integration tests against database/bluestock_mf.db and sql/queries.sql."""

    def setUp(self) -> None:
        self.assertTrue(DB_PATH.exists(), f"Database missing: {DB_PATH}")
        self.conn = sqlite3.connect(DB_PATH)
        self.conn.execute("PRAGMA foreign_keys = ON;")

    def tearDown(self) -> None:
        self.conn.close()

    def test_database_reconciliation_row_counts(self) -> None:
        recon = json.loads(RECON_PATH.read_text(encoding="utf-8"))
        self.assertTrue(recon["all_tables_reconciled"])
        self.assertEqual(recon["foreign_key_violations"], 0)
        for item in recon["tables"]:
            actual = self.conn.execute(f"SELECT COUNT(*) FROM {item['table_name']}").fetchone()[0]
            self.assertEqual(actual, item["database_rows"])
            self.assertEqual(actual, item["cleaned_rows"])

    def test_foreign_key_integrity_and_enforcement(self) -> None:
        violations = self.conn.execute("PRAGMA foreign_key_check;").fetchall()
        self.assertEqual(violations, [])
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_nav (fund_key, date_key, amfi_code, nav, is_imputed) "
                "VALUES (999999, 20220103, '999999', 100.0, 0);"
            )

    def test_all_ten_sql_queries_execute(self) -> None:
        queries = load_sql_queries(QUERIES_PATH)
        self.assertGreaterEqual(len(queries), 10)
        for header, stmt in queries:
            with self.subTest(query=header):
                cur = self.conn.execute(stmt)
                rows = cur.fetchall()
                self.assertGreater(len(rows), 0, msg=f"{header} returned 0 rows")


if __name__ == "__main__":
    unittest.main(verbosity=2)
