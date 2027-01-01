"""Unit and mathematical validation tests for Day 3 performance analytics."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.performance_analytics import (  # noqa: E402
    REVISED_SCORECARD_WEIGHTS,
    build_fund_scorecard,
    build_revised_fund_scorecard,
    build_scorecard_comparison,
    compute_alpha_beta,
    compute_cagr,
    compute_daily_returns,
    compute_max_drawdown,
    compute_sharpe_ratio,
    compute_sortino_ratio,
    compute_tracking_error,
    daily_risk_free_rate,
)


class TestDay3PerformanceAnalytics(unittest.TestCase):
    """Verify Day 3 financial formulas against hand-calculated values."""

    def test_daily_returns_manual_and_exclusions(self) -> None:
        df = pd.DataFrame(
            {
                "amfi_code": ["A", "A", "A", "A", "B", "B"],
                "date": pd.to_datetime(
                    ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04", "2025-01-01", "2025-01-02"]
                ),
                "nav": [100.0, 110.0, 0.0, 121.0, 50.0, 52.5],
                "is_imputed": [0, 0, 0, 0, 0, 1],
            }
        )
        res = compute_daily_returns(df)
        a = res[res["amfi_code"] == "A"]
        self.assertEqual(len(a), 3)  # nav=0 excluded
        self.assertTrue(pd.isna(a["daily_return"].iloc[0]))
        self.assertAlmostEqual(a["daily_return"].iloc[1], 0.10, places=8)
        self.assertAlmostEqual(a["daily_return"].iloc[2], 0.10, places=8)  # 121/110 - 1
        b = res[res["amfi_code"] == "B"]
        self.assertEqual(len(b), 1)  # imputed row excluded

    def test_cagr_manual_and_insufficient_history(self) -> None:
        dates = pd.to_datetime(["2023-01-01", "2024-01-01", "2026-01-01"])
        navs = pd.Series([100.0, 112.0, 140.0])
        elapsed_3y = (dates[-1] - dates[0]).days
        expected_3y = (140.0 / 100.0) ** (365.25 / elapsed_3y) - 1.0
        self.assertAlmostEqual(compute_cagr(dates, navs, 3.0), expected_3y, places=8)
        # Insufficient history for 5-year CAGR must return NaN (never extrapolate)
        self.assertTrue(math.isnan(compute_cagr(dates, navs, 5.0)))

    def test_daily_risk_free_rate_conversion(self) -> None:
        rf_d = daily_risk_free_rate(0.065, 252)
        expected = (1.065 ** (1.0 / 252.0)) - 1.0
        self.assertAlmostEqual(rf_d, expected, places=12)
        # Compounding back over 252 periods must recover exactly 6.5%
        self.assertAlmostEqual((1.0 + rf_d) ** 252 - 1.0, 0.065, places=10)

    def test_sharpe_and_sortino_manual_and_safe_edge_cases(self) -> None:
        r = pd.Series([0.01, -0.02, 0.015, -0.005, 0.008])
        rf_d = daily_risk_free_rate(0.065, 252)
        expected_sharpe = (r - rf_d).mean() / r.std(ddof=1) * np.sqrt(252)
        self.assertAlmostEqual(compute_sharpe_ratio(r, 0.065, 252), expected_sharpe, places=10)

        r_neg = r[r < 0]
        dd = np.sqrt(np.mean(r_neg ** 2))
        expected_sortino = (r - rf_d).mean() / dd * np.sqrt(252)
        self.assertAlmostEqual(compute_sortino_ratio(r, 0.065, 252), expected_sortino, places=10)

        # Edge cases: all positive (zero downside obs) -> NaN, not inf/crash
        all_pos = pd.Series([0.01, 0.02, 0.01, 0.03])
        self.assertTrue(math.isnan(compute_sortino_ratio(all_pos)))
        # Zero volatility -> NaN
        flat = pd.Series([0.01, 0.01, 0.01, 0.01])
        self.assertTrue(math.isnan(compute_sharpe_ratio(flat)))

    def test_alpha_beta_ols_exact_recovery_and_alignment(self) -> None:
        idx = pd.date_range("2025-01-01", periods=10, freq="B")
        bm = pd.Series([-0.02, 0.01, 0.015, -0.005, 0.03, -0.01, 0.02, 0.005, -0.015, 0.025], index=idx)
        true_alpha = 0.0005
        true_beta = 1.25
        fund = true_alpha + true_beta * bm
        # Drop one date from fund to verify inner alignment
        fund_gapped = fund.drop(idx[4])
        res = compute_alpha_beta(fund_gapped, bm)
        self.assertEqual(res["sample_size"], 9)
        self.assertAlmostEqual(res["beta"], true_beta, places=10)
        self.assertAlmostEqual(res["daily_alpha"], true_alpha, places=10)
        self.assertAlmostEqual(res["annualised_alpha"], true_alpha * 252, places=10)
        self.assertAlmostEqual(res["r_squared"], 1.0, places=10)

    def test_max_drawdown_peak_trough_and_recovery(self) -> None:
        dates = pd.to_datetime(
            ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04", "2025-01-05"]
        )
        # Recovered case: peak 120 (Jan 2), trough 90 (Jan 4, -25%), recovered 125 (Jan 5)
        dd_rec = compute_max_drawdown(dates, pd.Series([100, 120, 100, 90, 125]))
        self.assertAlmostEqual(dd_rec["max_drawdown"], -0.25, places=8)
        self.assertEqual(dd_rec["peak_date"], "2025-01-02")
        self.assertEqual(dd_rec["trough_date"], "2025-01-04")
        self.assertEqual(dd_rec["recovery_date"], "2025-01-05")
        self.assertEqual(dd_rec["recovery_status"], "Recovered")

        # Not recovered case
        dd_open = compute_max_drawdown(dates, pd.Series([100, 120, 100, 90, 110]))
        self.assertAlmostEqual(dd_open["max_drawdown"], -0.25, places=8)
        self.assertIsNone(dd_open["recovery_date"])
        self.assertEqual(dd_open["recovery_status"], "Not Recovered")

    def test_scorecard_weights_direction_and_eligibility(self) -> None:
        df = pd.DataFrame(
            {
                "amfi_code": ["BEST", "WORST", "INELIG"],
                "cagr_3yr": [0.20, 0.05, np.nan],
                "sharpe_ratio": [1.5, 0.2, 0.9],
                "annualised_alpha": [0.05, -0.02, 0.01],
                "expense_ratio_pct": [0.50, 2.00, 1.00],  # lower is better
                "max_drawdown": [-0.08, -0.35, -0.15],    # less negative is better
            }
        )
        sc = build_fund_scorecard(df)
        best = sc[sc["amfi_code"] == "BEST"].iloc[0]
        worst = sc[sc["amfi_code"] == "WORST"].iloc[0]
        inelig = sc[sc["amfi_code"] == "INELIG"].iloc[0]
        self.assertAlmostEqual(best["composite_score"], 100.0, places=6)
        self.assertAlmostEqual(worst["composite_score"], 50.0, places=6)
        self.assertEqual(int(best["score_rank"]), 1)
        self.assertFalse(bool(inelig["score_eligible"]))
        self.assertTrue(pd.isna(inelig["composite_score"]))

    def test_tracking_error_manual_and_alignment(self) -> None:
        idx = pd.date_range("2025-01-01", periods=5, freq="B")
        fund = pd.Series([0.01, 0.02, -0.01, 0.03, 0.00], index=idx)
        bm = pd.Series([0.005, 0.01, -0.015, 0.02, 0.01], index=idx)
        expected = (fund - bm).std(ddof=1) * np.sqrt(252)
        self.assertAlmostEqual(compute_tracking_error(fund, bm), expected, places=10)

    def test_revised_scorecard_weights_sum_and_alpha_independence(self) -> None:
        self.assertAlmostEqual(sum(REVISED_SCORECARD_WEIGHTS.values()), 1.0, places=10)
        self.assertAlmostEqual(REVISED_SCORECARD_WEIGHTS["cagr_3yr"], 0.375, places=10)
        self.assertAlmostEqual(REVISED_SCORECARD_WEIGHTS["sharpe_ratio"], 0.3125, places=10)
        self.assertAlmostEqual(REVISED_SCORECARD_WEIGHTS["expense_ratio_pct"], 0.1875, places=10)
        self.assertAlmostEqual(REVISED_SCORECARD_WEIGHTS["max_drawdown"], 0.125, places=10)
        self.assertNotIn("annualised_alpha", REVISED_SCORECARD_WEIGHTS)

        df = pd.DataFrame(
            {
                "amfi_code": ["A", "B", "C"],
                "cagr_3yr": [0.25, 0.15, 0.05],
                "sharpe_ratio": [1.5, 1.0, 0.5],
                "annualised_alpha": [0.00, 0.10, 0.99],
                "expense_ratio_pct": [0.50, 1.00, 2.00],
                "max_drawdown": [-0.08, -0.15, -0.35],
            }
        )
        r1 = build_revised_fund_scorecard(df)
        df_flipped_alpha = df.copy()
        df_flipped_alpha["annualised_alpha"] = [9.99, -5.00, 0.00]
        r2 = build_revised_fund_scorecard(df_flipped_alpha)
        pd.testing.assert_series_equal(r1["revised_composite_score"], r2["revised_composite_score"])
        self.assertAlmostEqual(r1[r1["amfi_code"] == "A"]["revised_composite_score"].iloc[0], 100.0, places=6)
        self.assertAlmostEqual(r1[r1["amfi_code"] == "C"]["revised_composite_score"].iloc[0], round(100.0 / 3.0, 2), places=6)

    def test_revised_scorecard_average_tie_handling(self) -> None:
        df = pd.DataFrame(
            {
                "amfi_code": ["T1", "T2", "LOW"],
                "cagr_3yr": [0.20, 0.20, 0.05],           # tie at ranks 2,3 -> avg pct = (2/3+3/3)/2 = 83.333%
                "sharpe_ratio": [1.0, 1.0, 0.2],
                "annualised_alpha": [0.01, 0.05, 0.02],
                "expense_ratio_pct": [1.0, 1.0, 2.0],
                "max_drawdown": [-0.10, -0.10, -0.30],
            }
        )
        rev = build_revised_fund_scorecard(df)
        t1 = rev[rev["amfi_code"] == "T1"].iloc[0]
        t2 = rev[rev["amfi_code"] == "T2"].iloc[0]
        self.assertAlmostEqual(t1["rev_pct_cagr_3yr"], 83.333333, places=4)
        self.assertAlmostEqual(t1["revised_composite_score"], t2["revised_composite_score"], places=6)
        self.assertEqual(int(t1["revised_score_rank"]), 1)
        self.assertEqual(int(t2["revised_score_rank"]), 1)

    def test_scorecard_comparison_and_original_preservation(self) -> None:
        orig_path = PROJECT_ROOT / "fund_scorecard.csv"
        rev_path = PROJECT_ROOT / "fund_scorecard_revised.csv"
        comp_path = PROJECT_ROOT / "reports" / "scorecard_comparison.csv"
        if not (orig_path.exists() and rev_path.exists() and comp_path.exists()):
            self.skipTest("Generated scorecard CSVs not yet present.")
        orig = pd.read_csv(orig_path, dtype={"amfi_code": str})
        rev = pd.read_csv(rev_path, dtype={"amfi_code": str})
        comp = pd.read_csv(comp_path, dtype={"amfi_code": str})
        self.assertEqual(len(orig), 40)
        self.assertEqual(len(rev), 40)
        self.assertEqual(len(comp), 40)
        self.assertEqual(int(orig["cagr_5yr"].isna().sum()), 40)
        self.assertEqual(int(rev["cagr_5yr"].isna().sum()), 40)
        # Verify exact reconciliation: original_score == 0.80 * revised_score + 0.20 * pct_alpha (within rounding)
        reconstructed = 0.80 * comp["revised_score"] + 0.20 * comp["pct_alpha"]
        max_err = (reconstructed - comp["original_score"]).abs().max()
        self.assertLessEqual(max_err, 0.02)


if __name__ == "__main__":
    unittest.main(verbosity=2)
