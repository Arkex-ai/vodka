from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "vodka_metrics.py"


class MetricsTest(unittest.TestCase):
    def test_eviction(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = [sys.executable, str(CLI), "--session", directory, "--limit", "3"]
            self.assertEqual(json.loads(subprocess.check_output(args))["events"], [])
            lines = ["60.0 fps, 16.6 ms/frame", "Wait on gpu fence timed out after 500ms value 7",
                     "card wait ended what=relay ms=5543", "host GPU device removed"]
            (root / "launcher.log").write_text("".join("2026-12-13T12:00:00.000Z " + line + "\n"
                                                       for line in lines))
            result = json.loads(subprocess.check_output(args))
            self.assertEqual(result["evicted"], 1)
            self.assertEqual([row["kind"] for row in result["events"]], ["timeout", "wait", "removed"])
            self.assertEqual(result["events"][0]["fence"], 7)
            self.assertEqual(result, json.loads((root / "metrics.json").read_bytes()))


if __name__ == "__main__":
    unittest.main()
