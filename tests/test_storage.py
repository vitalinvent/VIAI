import sys
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.models import RunSummary, TestResult
from vitalbench.storage import ResultStore


class StorageTests(unittest.TestCase):
    def test_latest_known_results_are_kept_per_test(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = ResultStore(Path(temp_dir) / "results.sqlite3")
            store.save_hardware_profile("profile-uuid", {"os_family": "Linux", "architecture": "x86_64"})

            first = RunSummary(profile="quick")
            first.results = [
                TestResult("cpu", "PASS", {"ops_per_sec": 100.0}),
                TestResult("memory", "PASS", {"gb_per_sec": 10.0}),
            ]
            store.save_run(first, "profile-uuid", {"os_family": "Linux"})
            store.update_run_score(first.run_id, 100.0, 20.0, 2)

            second = RunSummary(profile="stress")
            second.results = [TestResult("cpu", "PASS", {"ops_per_sec": 200.0})]
            store.save_run(second, "profile-uuid", {"os_family": "Linux"})
            store.update_run_score(second.run_id, 120.0, 20.0, 2)

            latest = store.latest_results()
            self.assertEqual(latest["cpu"].metrics["ops_per_sec"], 200.0)
            self.assertEqual(latest["memory"].metrics["gb_per_sec"], 10.0)
            self.assertEqual(set(store.latest_run_results()), {"cpu"})
            self.assertEqual(store.latest_run()["score"], 120.0)

    def test_schema_has_required_research_tables(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = ResultStore(Path(temp_dir) / "results.sqlite3")
            with store._connect() as conn:
                tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            expected = {
                "hardware_profiles", "benchmark_runs", "benchmark_tests", "benchmark_results",
                "benchmark_metrics", "benchmark_scores", "benchmark_errors", "model_registry",
                "environment_info", "export_history", "submission_history",
            }
            self.assertTrue(expected.issubset(tables))

    def test_mysql_schema_has_extensible_ai_dimensions(self):
        schema = (ROOT / "server" / "sql" / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("viai_dimension_definitions", schema)
        self.assertIn("dimensions_json", schema)
        self.assertIn("chart_config_json", schema)

    def test_results_are_isolated_by_hardware_profile_uuid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = ResultStore(Path(temp_dir) / "results.sqlite3")
            first = RunSummary(profile="quick")
            first.results = [TestResult("cpu", "PASS", {"ops_per_sec": 111.0})]
            store.save_run(first, "hardware-A", {"os_family": "Linux"})
            second = RunSummary(profile="quick")
            second.results = [TestResult("cpu", "PASS", {"ops_per_sec": 999.0})]
            store.save_run(second, "hardware-B", {"os_family": "Windows"})

            a = store.latest_results("hardware-A")
            b = store.latest_results("hardware-B")
            self.assertEqual(a["cpu"].metrics["ops_per_sec"], 111.0)
            self.assertEqual(b["cpu"].metrics["ops_per_sec"], 999.0)

    def test_legacy_normalizer_runs_are_not_in_v2_aggregate(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = ResultStore(Path(temp_dir) / "results.sqlite3")
            old = RunSummary(profile="old")
            old.results = [TestResult("cpu", "PASS", {"ops_per_sec": 1.0})]
            store.save_run(old, "hardware-A", {"os_family": "Linux"})
            with store._connect() as conn:
                conn.execute("UPDATE benchmark_runs SET normalizer_version='parrot-v1' WHERE run_id=?", (old.run_id,))
            self.assertEqual(store.latest_results("hardware-A"), {})
            self.assertEqual(store.recent_runs(profile_uuid="hardware-A"), [])


if __name__ == "__main__":
    unittest.main()
