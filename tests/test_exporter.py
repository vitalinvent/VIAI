import json
import sys
import tempfile
from pathlib import Path
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.exporter import create_anonymized_archive
from vitalbench.models import RunSummary, TestResult


class ExporterTests(unittest.TestCase):
    def test_archive_uses_allowlist_and_does_not_export_diagnostics(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            summary = RunSummary(profile="quick")
            summary.results = [
                TestResult("cpu", "PASS", {"ops_per_sec": 100.0, "private_path": "/home/private"}, "sensitive local path /home/private"),
                TestResult("llm", "SKIP", {"installed_models": ["private/model-alias"]}, "local model inventory"),
            ]
            archive_path = create_anonymized_archive(summary, Path(temp_dir))
            with zipfile.ZipFile(archive_path) as archive:
                self.assertEqual(archive.namelist(), ["benchmark_submission.json"])
                payload = json.loads(archive.read("benchmark_submission.json"))
            text = json.dumps(payload)
            self.assertNotIn("sensitive local path", text)
            self.assertNotIn("private_path", text)
            self.assertNotIn("private/model-alias", text)
            self.assertNotIn("installed_models", text)
            self.assertNotIn("hostname", payload["hardware_class"])
            self.assertNotIn("os_release", payload["hardware_class"])
            self.assertEqual(payload["benchmark_name"], "VIAI")
            self.assertEqual(payload["schema_version"], "2")
            self.assertEqual(payload["tests"][0]["metrics"]["ops_per_sec"], 100.0)
            self.assertIn("score", payload["tests"][0])


if __name__ == "__main__":
    unittest.main()
