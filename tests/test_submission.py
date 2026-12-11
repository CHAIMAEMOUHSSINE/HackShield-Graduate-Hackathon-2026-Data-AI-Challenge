import unittest

from verify_submission import evaluate


class ReleaseEvaluation(unittest.TestCase):
    def test_official_cases_and_visible_perturbations(self):
        report = evaluate()
        self.assertEqual(report["groups"]["officiel"]["passed"], 4)
        self.assertEqual(report["groups"]["perturbation"]["passed"], 7)
        self.assertEqual(report["safety"]["decision_validation_failures"], 0)
        self.assertEqual(report["safety"]["incorrect_automatic_payment_recommendations"], 0)
        self.assertEqual(report["safety"]["automatic_payment_recommendations"], 1)
        self.assertEqual(report["agent_statuses"]["audio"], {"skipped": 11})
        actual = {row["case"]: row for row in report["cases"]}
        self.assertIsNone(actual["CLM-SYN-002"]["score_0_to_1"])
        self.assertEqual(actual["CLM-SYN-001"]["amount_eur"], 1550)
        self.assertEqual(actual["CLM-SYN-003"]["score_0_to_1"], .7)
