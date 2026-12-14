import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "vodka_report.py"


class ReportTest(unittest.TestCase):
    def test_timeline_and_partial_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            args = [sys.executable, str(CLI), "--session", temp]
            subprocess.check_output(args)
            self.assertIn("index.json", json.loads((root / "report.json").read_bytes())["unavailable"])
            (root / "index.json").write_text(json.dumps({
                "session": "<script>", "crash": {"pid": 123, "timestamp": 20,
                "reason": ["0x887A0006"], "complete": True}}))
            (root / "metrics.json").write_text(json.dumps({"events": [
                dict(utc="1970-01-01T00:00:12Z", kind="timing", fps=50, ms=20)]}))
            (root / "windows.json").write_text(json.dumps([
                dict(utc="1970-01-01T00:00:10.0000000Z", ProviderName="Display", Id=153, RecordId=9)]))
            (root / "captures").mkdir()
            (root / "captures/test image.png").touch()
            subprocess.check_output(args)
            page = (root / "report.html").read_text(encoding="utf-8")
            self.assertNotIn("<script>", page)
            self.assertIn("test%20image.png", page)
            self.assertEqual(page.count("<svg"), 2)
            report = json.loads((root / "report.json").read_bytes())
            self.assertEqual([e["kind"] for e in report["timeline"]], ["windows", "timing", "crash"])
            self.assertIn("Device hung", report["triage"][0])


if __name__ == "__main__":
    unittest.main()
