import copy
import unittest

from vericlaim.pipeline import load, run


class InsuranceBoundaries(unittest.TestCase):
    def setUp(self):
        self.claim = copy.deepcopy(load("claims.json")[0])

    def test_outside_policy_period_no_automatic_payment(self):
        self.claim["incident"]["date"] = "2025-11-17"
        _, result = run(self.claim)
        self.assertEqual(result["route"], "human_review")
        self.assertEqual(result["decision"], "undetermined")
        self.assertIsNone(result["eligible_amount_eur"])

    def test_at_exact_twenty_percent_no_financial_inflation_signal(self):
        self.claim["estimated_amount_eur"] = "2220.00"
        _, result = run(self.claim)
        self.assertEqual(result["fraud_score"], 0)
        self.assertEqual(result["eligible_amount_eur"], 1550)
        self.claim["estimated_amount_eur"] = "2220.01"
        _, result = run(self.claim)
        self.assertEqual(result["fraud_score"], .4)
        self.assertEqual(result["route"], "human_review")
        self.assertIsNone(result["eligible_amount_eur"])
