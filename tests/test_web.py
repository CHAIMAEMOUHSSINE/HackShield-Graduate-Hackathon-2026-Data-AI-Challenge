import json
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import ui


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ui.Server(("127.0.0.1", 0), ui.Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def call(self, path, data=None, auth=True):
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["X-VeriClaim-Session"] = ui.TOKEN
        with urlopen(Request(self.base + path, headers=headers,
                             data=json.dumps(data).encode() if data is not None else None), timeout=5) as response:
            return response.status, json.load(response)

    def test_local_guardrails_and_review_preservation(self):
        def status(code, path, payload, auth=True):
            with self.assertRaises(HTTPError) as exc:
                self.call(path, payload, auth)
            self.assertEqual(exc.exception.code, code)

        status(403, "/analyse", {"case": "CLM-SYN-003"}, auth=False)
        status(400, "/analyse", {"claim": {}, "files": [{"name": "note.svg", "data": "AAAA"}]})
        code, job = self.call("/analyse", {"case": "CLM-SYN-003"})
        self.assertEqual(code, 202)
        for _ in range(80):
            _, current = self.call("/jobs/" + job["id"])
            if current["state"] not in {"pending", "running"}:
                break
            time.sleep(.02)
        self.assertEqual(current["state"], "completed")
        d = current["result"]["d"]
        self.assertEqual(d["route"], "fraud_review")
        self.assertEqual(current["stages"]["audio"]["status"], "skipped")
        status(400, "/review", {**job, "note": " ", "action": "override_covered"})
        code, event = self.call("/review", {**job, "note": "Reason recorded for a synthetic test.",
                                           "action": "override_covered"})
        self.assertEqual(code, 201)
        self.assertEqual(event["machine"]["route"], "fraud_review")
        _, updated = self.call("/jobs/" + job["id"])
        self.assertEqual(updated["result"]["d"], d)
        self.assertEqual(updated["reviews"], [event])

    def test_silent_demo_page_and_video_ranges(self):
        with urlopen(self.base + "/demo", timeout=5) as response:
            self.assertIn(b"/demo.mp4", response.read())
        data = ui.DEMO_VIDEO.read_bytes()
        with urlopen(Request(self.base + "/demo.mp4", headers={"Range": "bytes=0-31"}), timeout=5) as response:
            self.assertEqual(response.status, 206)
            self.assertEqual(response.headers["Content-Range"], f"bytes 0-31/{len(data)}")
            self.assertEqual(response.headers["Content-Type"], "video/mp4")
            self.assertEqual(response.read(), data[:32])
        with self.assertRaises(HTTPError) as exc:
            urlopen(Request(self.base + "/demo.mp4", headers={"Range": "bytes=999999999-"}), timeout=5)
        self.assertEqual(exc.exception.code, 416)
