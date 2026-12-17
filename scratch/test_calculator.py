import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.calculator import PythonCalculator

class TestCalculator(unittest.TestCase):
    def setUp(self):
        self.calc = PythonCalculator()

    def test_1_percentage_growth(self):
        plan = {
            "operation": "percentage_growth",
            "inputs": {
                "old": {"value_str": "100", "evidence_id": "ev_1"},
                "new": {"value_str": "120", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 20.0)

    def test_2_percentage_decline(self):
        plan = {
            "operation": "percentage_growth",
            "inputs": {
                "old": {"value_str": "100", "evidence_id": "ev_1"},
                "new": {"value_str": "80", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], -20.0)

    def test_3_absolute_difference(self):
        plan = {
            "operation": "absolute_difference",
            "inputs": {
                "old": {"value_str": "100", "evidence_id": "ev_1"},
                "new": {"value_str": "120", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 20.0)

    def test_4_ratio(self):
        plan = {
            "operation": "ratio",
            "inputs": {
                "numerator": {"value_str": "50", "evidence_id": "ev_1"},
                "denominator": {"value_str": "100", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 0.5)

    def test_5_percentage_of_total(self):
        plan = {
            "operation": "percentage_of_total",
            "inputs": {
                "part": {"value_str": "25", "evidence_id": "ev_1"},
                "total": {"value_str": "100", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 25.0)

    def test_6_average(self):
        plan = {
            "operation": "average",
            "inputs": {
                "v1": {"value_str": "10", "evidence_id": "ev_1"},
                "v2": {"value_str": "20", "evidence_id": "ev_2"},
                "v3": {"value_str": "30", "evidence_id": "ev_3"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 20.0)

    def test_7_margin(self):
        plan = {
            "operation": "margin",
            "inputs": {
                "part": {"value_str": "10", "evidence_id": "ev_1"},
                "total": {"value_str": "100", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 10.0)

    def test_8_cagr(self):
        plan = {
            "operation": "cagr",
            "inputs": {
                "start": {"value_str": "100", "evidence_id": "ev_1"},
                "end": {"value_str": "121", "evidence_id": "ev_2"},
                "years": {"value_str": "2", "evidence_id": "ev_3"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 10.0)

    def test_9_normalization(self):
        plan = {
            "operation": "ratio",
            "inputs": {
                "numerator": {"value_str": "1 billion", "evidence_id": "ev_1"},
                "denominator": {"value_str": "1000 million", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertAlmostEqual(res["result"], 1.0)
        
    def test_10_currency(self):
        # Mismatch
        plan = {
            "operation": "absolute_difference",
            "inputs": {
                "old": {"value_str": "$100", "evidence_id": "ev_1"},
                "new": {"value_str": "€120", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "UNIT_MISMATCH")

    def test_11_missing_input(self):
        plan = {
            "operation": "percentage_growth",
            "inputs": {
                "old": {"value_str": "100", "evidence_id": "ev_1"}
                # missing new
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "INSUFFICIENT_INPUTS")

    def test_12_division_by_zero(self):
        plan = {
            "operation": "percentage_growth",
            "inputs": {
                "old": {"value_str": "0", "evidence_id": "ev_1"},
                "new": {"value_str": "100", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertEqual(res["status"], "INVALID_OPERATION")

    def test_13_provenance(self):
        plan = {
            "operation": "percentage_growth",
            "inputs": {
                "old": {"value_str": "100", "evidence_id": "ev_1"},
                "new": {"value_str": "120", "evidence_id": "ev_2"}
            }
        }
        res = self.calc.calculate(plan)
        self.assertIn("ev_1", res["evidence_ids"])
        self.assertIn("ev_2", res["evidence_ids"])

if __name__ == '__main__':
    unittest.main()
