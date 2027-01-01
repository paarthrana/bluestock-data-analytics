"""Comprehensive unit & reconciliation tests for D6 Advanced Analytics."""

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

from src.fund_recommender import PROFILE_WEIGHTS, build_recommendations  # noqa: E402
from src.investor_cohort_analysis import build_investor_level_table, summarize_segment  # noqa: E402
from src.risk_analytics import compute_historical_var_cvar, compute_var_cvar_table  # noqa: E402


class TestD6RiskAnalytics(unittest.TestCase):
    def test_var_cvar_manual_and_tail_ordering(self) -> None:
        # 100 evenly spaced returns from -5.0% to +4.9%
        r = pd.Series(np.linspace(-0.05, 0.049, 100))
        var95, cvar95 = compute_historical_var_cvar(r, confidence=0.95, min_obs=50)
        var99, cvar99 = compute_historical_var_cvar(r, confidence=0.99, min_obs=50)
        self.assertGreater(var95, 0)
        self.assertGreaterEqual(cvar95, var95)
        self.assertGreaterEqual(var99, var95)
        self.assertGreaterEqual(cvar99, var99)
        q05 = np.quantile(r, 0.05, method="linear")
        self.assertAlmostEqual(var95, -q05 * 100.0, places=5)
        self.assertAlmostEqual(cvar95, -r[r <= q05].mean() * 100.0, places=5)

    def test_insufficient_obs_and_missing_values_never_zero(self) -> None:
        short = pd.Series([-0.01, -0.02, 0.01, 0.02])
        v, cv = compute_historical_var_cvar(short, confidence=0.95, min_obs=250)
        self.assertTrue(math.isnan(v) and math.isnan(cv))
        all_nan = pd.Series([np.nan] * 300)
        v2, cv2 = compute_historical_var_cvar(all_nan, confidence=0.95, min_obs=50)
        self.assertTrue(math.isnan(v2) and math.isnan(cv2))

    def test_exported_var_cvar_csv_invariants(self) -> None:
        p = PROJECT_ROOT / "data" / "processed" / "var_cvar_results.csv"
        df = pd.read_csv(p, dtype={"amfi_code": str})
        self.assertEqual(len(df), 40)
        elig = df[df["eligible"]]
        self.assertEqual(len(elig), 40)
        self.assertTrue((elig["cvar_95_pct"] >= elig["var_95_pct"]).all())
        self.assertTrue((elig["cvar_99_pct"] >= elig["var_99_pct"]).all())
        self.assertTrue((elig["var_99_pct"] >= elig["var_95_pct"]).all())


class TestD6InvestorCohorts(unittest.TestCase):
    def test_investor_deduplication_and_no_double_counting(self) -> None:
        tx = pd.DataFrame(
            {
                "tx_id": ["T1", "T2", "T3"],
                "investor_id": ["INV1", "INV1", "INV2"],
                "date": ["2024-01-05", "2024-02-05", "2024-03-05"],
                "year_month": ["2024-01", "2024-02", "2024-03"],
                "amfi_code": ["119551"] * 3,
                "transaction_type": ["SIP", "Lumpsum", "Lumpsum"],
                "amount_inr": [1000.0, 5000.0, 3000.0],
                "state": ["Delhi", "Delhi", "Punjab"],
                "city": ["New Delhi", "New Delhi", "Amritsar"],
                "city_tier": ["T30", "T30", "B30"],
                "age_group": ["26-35", "26-35", "36-45"],
                "gender": ["Male", "Male", "Female"],
                "kyc_status": ["Verified", "Verified", "Pending"],
            }
        )
        inv = build_investor_level_table(tx)
        self.assertEqual(len(inv), 2)
        seg = summarize_segment(tx, inv, "city_tier", "city_tier")
        t30 = seg[seg["segment_value"] == "T30"].iloc[0]
        self.assertEqual(int(t30["unique_investors"]), 1)
        self.assertEqual(int(t30["total_transactions"]), 2)
        self.assertAlmostEqual(float(t30["sip_participation_pct"]), 100.0)
        b30 = seg[seg["segment_value"] == "B30"].iloc[0]
        self.assertAlmostEqual(float(b30["sip_participation_pct"]), 0.0)

    def test_exported_cohort_csv_reconciles_to_5000_investors(self) -> None:
        df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "investor_cohort_summary.csv")
        for seg_type in ("age_group", "city_tier", "state", "gender", "first_observed_month"):
            sub = df[df["segment_type"] == seg_type]
            self.assertEqual(int(sub["unique_investors"].sum()), 5000, msg=f"Mismatch in {seg_type}")
            self.assertEqual(int(sub["total_transactions"].sum()), 32778, msg=f"Mismatch in {seg_type}")


class TestD6FundRecommender(unittest.TestCase):
    def test_weights_sum_to_one_and_exclude_alpha(self) -> None:
        for profile, w in PROFILE_WEIGHTS.items():
            self.assertAlmostEqual(sum(w.values()), 1.0, places=10, msg=profile)
            self.assertNotIn("annualised_alpha", w)
            self.assertNotIn("alpha", w)

    def test_missing_metrics_and_peer_group_separation(self) -> None:
        sc = pd.DataFrame(
            {
                "amfi_code": ["E_GOOD", "E_BAD", "E_MISS", "D_ONLY"],
                "scheme_name": ["Eq Good", "Eq Bad", "Eq Missing", "Debt Only"],
                "fund_house": ["AMC"] * 4,
                "category": ["Equity", "Equity", "Equity", "Debt"],
                "sub_category": ["Large Cap", "Small Cap", "Mid Cap", "Liquid"],
                "plan": ["Regular"] * 4,
                "cagr_3yr": [0.25, 0.08, np.nan, 0.06],
                "sharpe_ratio": [1.4, 0.3, 0.9, 1.8],
                "expense_ratio_pct": [0.9, 1.9, 1.2, 0.5],
                "max_drawdown": [-0.10, -0.35, -0.15, -0.01],
                "revised_composite_score": [85.0, 30.0, np.nan, 65.0],
                "revised_score_rank": [1, 3, np.nan, 2],
            }
        )
        vr = pd.DataFrame(
            {
                "amfi_code": ["E_GOOD", "E_BAD", "E_MISS", "D_ONLY"],
                "var_95_pct": [1.2, 2.8, 1.7, 0.1],
                "cvar_95_pct": [1.6, 3.5, 2.1, 0.2],
                "ann_volatility_pct": [12.0, 26.0, 16.0, 1.0],
                "eligible": [True, True, True, True],
            }
        )
        rec = build_recommendations(sc, vr)
        # Missing metric scheme must NOT be ranked or given artificial best score
        miss_rows = rec[rec["amfi_code"] == "E_MISS"]
        self.assertTrue((~miss_rows["rec_eligible"]).all())
        self.assertTrue(miss_rows["composite_score"].isna().all())
        # Deterministic ranking & peer separation
        eq_bal = rec[(rec["profile"] == "Balanced") & (rec["peer_group"] == "Equity | Regular")]
        self.assertEqual(int(eq_bal[eq_bal["amfi_code"] == "E_GOOD"]["profile_rank"].iloc[0]), 1)
        self.assertAlmostEqual(float(eq_bal[eq_bal["amfi_code"] == "E_GOOD"]["composite_score"].iloc[0]), 100.0, places=5)
        self.assertEqual(int(eq_bal["peer_group_size"].iloc[0]), 2)
        # Debt is scored in its own peer group (size 1)
        debt_bal = rec[(rec["profile"] == "Balanced") & (rec["peer_group"] == "Debt | Regular")]
        self.assertEqual(int(debt_bal["peer_group_size"].iloc[0]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
