import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import demo_archive
from prepare_demo import core_scenarios
from vericlaim.pipeline import run


class SavedDemo(unittest.TestCase):
    def test_core_demo_runs_without_models_and_keeps_unknown_separate(self):
        decisions = {n: run(claim)[1] for n, _, claim in core_scenarios()}
        self.assertEqual(len(decisions), 6)
        self.assertEqual([decisions[n]["fraud_score"] for n in (1, 2, 5, 6)], [.7, 0, .5, .4])
        self.assertEqual(decisions[3]["fraud_assessment"], "insufficient")
        self.assertEqual(decisions[4]["fraud_assessment"], "not_applicable")

    def test_archive_accepts_only_manifest_declared_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = root / "demo-07" / "media"
            files.mkdir(parents=True)
            (files / "example.pdf").write_bytes(b"%PDF-1.4")
            (root / "not-public.txt").write_bytes(b"outside manifest")
            job = {"id": "demo-07", "archived": True, "result": {},
                   "media": [{"name": "example.pdf"}, {"name": "../../not-public.txt"}]}
            (files.parent / "job.json").write_text(json.dumps(job), encoding="utf-8")
            with patch.object(demo_archive, "ROOT", root):
                self.assertEqual(list(demo_archive.jobs()), [job])
                self.assertEqual(demo_archive.media("demo-07", "0"), (b"%PDF-1.4", "application/pdf"))
                self.assertIsNone(demo_archive.media("demo-07", "1"))
                self.assertIsNone(demo_archive.media("demo-07", "../0"))
                self.assertIsNone(demo_archive.load_job("../demo-07"))

    def test_archive_skips_incomplete_or_malformed_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-09").mkdir()
            (root / "demo-09" / "job.json").write_text('{"id": "demo-09", "archived": true}', encoding="utf-8")
            with patch.object(demo_archive, "ROOT", root):
                self.assertEqual(list(demo_archive.jobs()), [])
