import unittest

from verify_publication import check_path, file_size_limit


class PublicationRules(unittest.TestCase):
    def test_size_allowance_is_specific_to_the_public_demo(self):
        self.assertEqual(file_size_limit("docs/DEMO_VERICLAIM.mp4"), 8 * 1024 * 1024)
        self.assertEqual(file_size_limit("docs/other-video.mp4"), 2 * 1024 * 1024)

    def test_private_assets_and_review_logs_are_denied(self):
        for name in (".env", ".env.local", ".demo-local/demo-01/job.json", "data/vehide/person.jpg",
                     "data/raw/x.txt", "results/reviews.jsonl", "weights.pt", "audio.wav"):
            with self.subTest(name=name):
                self.assertIsNotNone(check_path(name))

    def test_synthetic_fixtures_and_provenance_reports_remain_publishable(self):
        for name in (".env.example", "data/sample-claim/damage-left-side.svg",
                     "data/vehide/README.md", "results/verified/tri-modal-smoke.json"):
            with self.subTest(name=name):
                self.assertIsNone(check_path(name))
