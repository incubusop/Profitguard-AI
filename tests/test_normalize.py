from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "work" / "cleaning"))
from normalize import generate_synthetic_sample, normalize_retail_data


class NormalizeTests(unittest.TestCase):
    def test_synthetic_fixture_has_unified_schema_and_reproducible_values(self):
        a = generate_synthetic_sample(12, seed=7)
        b = generate_synthetic_sample(12, seed=7)
        self.assertEqual(list(a.columns), ["invoice_id", "product_id", "description", "quantity", "unit_price", "transaction_at", "customer_id", "country", "line_revenue", "is_return", "source_row"])
        pd.testing.assert_frame_equal(a, b)
        self.assertTrue(a["country"].eq("SYNTHETIC").all())

    def test_uci_aliases_compute_signed_revenue_and_return_flag(self):
        raw = pd.DataFrame({"InvoiceNo": ["123", "C124"], "StockCode": ["A", "B"], "Quantity": [2, -1], "UnitPrice": [3.5, 4], "InvoiceDate": ["01/12/2010 08:26", "02/12/2010 08:26"]})
        out, audit = normalize_retail_data(raw)
        self.assertEqual(out["line_revenue"].tolist(), [7.0, -4.0])
        self.assertEqual(out["is_return"].tolist(), [False, True])
        self.assertEqual(audit["valid_rows"], 2)

    def test_required_columns_are_checked(self):
        with self.assertRaisesRegex(ValueError, "Missing required columns"):
            normalize_retail_data(pd.DataFrame({"quantity": [1]}))


if __name__ == "__main__":
    unittest.main()
