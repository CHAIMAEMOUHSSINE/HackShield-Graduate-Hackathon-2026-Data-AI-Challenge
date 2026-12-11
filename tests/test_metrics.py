import unittest

from vericlaim.metrics import latency, routing


class Metrics(unittest.TestCase):
    def test_route_confusion_preserves_asymmetric_errors(self):
        result = routing(["automatic", "fraud_review", "fraud_review"],
                         ["automatic", "human_review", "fraud_review"])
        self.assertEqual(result["accuracy"], .666667)
        self.assertEqual(result["expected_rows_predicted_columns"]["fraud_review"]["human_review"], 1)
        self.assertEqual(result["classes"]["fraud_review"]["recall"], .5)
        self.assertEqual(result["classes"]["fraud_review"]["precision"], 1)
        self.assertIsNone(result["classes"]["human_review"]["recall"])

    def test_route_labels_and_dimensions_are_required(self):
        for expected, predicted in [(["fraud_review"], []), (["fraud_review"], ["pending"])]:
            with self.subTest(expected=expected, predicted=predicted), self.assertRaises(ValueError):
                routing(expected, predicted)

    def test_latency_reports_nearest_rank_and_handles_empty(self):
        self.assertEqual(latency(list(range(1, 21)))["p95_ms_nearest_rank"], 19.0)
        self.assertIsNone(latency([])["mean_ms"])
        with self.assertRaises(ValueError):
            latency([float("nan")])
