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
                TestResult("cpu", "PASS", {
                    "ops_per_sec": 100.0, "private_path": "/home/private",
                    "latency_p95_ms": 8.25,
                    "runtime_configuration": {"backend": "OpenBLAS", "threads": 8, "local_path": "/tmp/run"},
                    "api_token": "must-not-export",
                }, "Measured with an 8-worker synthetic arithmetic workload."),
                TestResult("llm", "SKIP", {"installed_models": ["private/model-alias"]}, "local model inventory"),
                TestResult("embeddings_v2", "PASS", {
                    "texts_per_sec": 137.85, "texts": 128, "dimensions": 1024,
                    "model": "qwen3-embedding:0.6b", "latency_s": 0.93,
                }, "Real Ollama embeddings on 128 synthetic documents; text contents are not stored.", 0.93),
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
            self.assertNotIn("private/model-alias", text)
            self.assertNotIn("private_path", text)
            self.assertNotIn("api_token", text)
            self.assertNotIn("must-not-export", text)
            self.assertNotIn("local_path", text)
            self.assertNotIn("/tmp/run", text)
            self.assertNotIn("hostname", payload["hardware_class"])
            self.assertIn("os_release", payload["hardware_class"])
            self.assertEqual(payload["benchmark_name"], "VIAI")
            self.assertEqual(payload["schema_version"], "3")
            self.assertEqual(payload["tests"][0]["metrics"]["ops_per_sec"], 100.0)
            self.assertEqual(payload["tests"][0]["metrics"]["latency_p95_ms"], 8.25)
            self.assertEqual(payload["tests"][0]["metrics"]["runtime_configuration"], {"backend": "OpenBLAS", "threads": 8})
            self.assertEqual(payload["tests"][0]["measurement_note"], "Measured with an 8-worker synthetic arithmetic workload.")
            self.assertIn("score", payload["tests"][0])
            self.assertIn("baseline", payload["tests"][0]["score"])
            embedding = next(item for item in payload["tests"] if item["test_id"] == "embeddings_v2")
            self.assertEqual(embedding["metrics"]["texts_per_sec"], 137.85)
            self.assertEqual(embedding["metrics"]["dimensions"], 1024)
            self.assertEqual(embedding["score"]["baseline"], 12.0)
            self.assertEqual(embedding["score"]["score_points"], 1000.0)
            self.assertEqual(embedding["measurement_note"], "Real Ollama embeddings on 128 synthetic documents; text contents are not stored.")


if __name__ == "__main__":
    unittest.main()
