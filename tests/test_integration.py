from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "work" / "cleaning"))
sys.path.insert(0, str(ROOT / "work" / "ml"))
sys.path.insert(0, str(ROOT / "work" / "dashboard"))
from normalize import generate_synthetic_sample
from experiments import score_anomalies, forecast_demand, run_experiments
from visualizations import daily_summary, product_ranking


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = generate_synthetic_sample(320, seed=17)

    def test_models_are_deterministic_and_have_expected_columns(self):
        a = score_anomalies(self.data)
        b = score_anomalies(self.data)
        pd.testing.assert_series_equal(a["anomaly_score"], b["anomaly_score"])
        self.assertTrue({"anomaly_flag", "anomaly_reason"}.issubset(a.columns))
        forecast = forecast_demand(self.data, horizon=7)
        self.assertTrue(forecast.groupby("product_id").size().eq(7).all())
        self.assertTrue((forecast["forecast_quantity"] >= 0).all())

    def test_temporal_evaluation_is_documented_and_finite(self):
        report = run_experiments(self.data)
        self.assertEqual(report["split"], "chronological 80/20 per product")
        self.assertIn("results", report)
        for row in report["results"]:
            self.assertGreaterEqual(row["mae"], 0)

    def test_dashboard_aggregates_separate_returns(self):
        daily = daily_summary(self.data)
        ranking = product_ranking(self.data)
        self.assertEqual(len(daily), self.data["transaction_at"].dt.floor("D").nunique())
        self.assertEqual(ranking["product_id"].nunique(), self.data["product_id"].nunique())
        self.assertIn("gross_sales_proxy", ranking.columns)
        self.assertNotIn("profit", " ".join(ranking.columns).lower())


if __name__ == "__main__":
    unittest.main()

