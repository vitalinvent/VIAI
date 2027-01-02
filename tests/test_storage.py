import sys
import tempfile
import sqlite3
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
                conn.execute("UPDATE benchmark_runs SET normalizer_version='viaiscore-v1' WHERE run_id=?", (old.run_id,))
            self.assertEqual(store.latest_results("hardware-A"), {})
            self.assertEqual(store.recent_runs(profile_uuid="hardware-A"), [])

    def test_legacy_score_columns_are_renamed_without_data_loss(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "legacy.sqlite3"
            legacy_index = "par" + "rot_index"
            legacy_points = "par" + "rot_points"
            with sqlite3.connect(db_path) as conn:
                conn.execute(f"CREATE TABLE benchmark_runs (run_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, profile TEXT NOT NULL, {legacy_index} REAL, coverage REAL NOT NULL DEFAULT 0, scored_tests INTEGER NOT NULL DEFAULT 0)")
                conn.execute(f"INSERT INTO benchmark_runs (run_id,created_at,profile,{legacy_index},coverage,scored_tests) VALUES ('old-run','2026-01-01','quick',123.5,50,1)")
                conn.execute(f"CREATE TABLE benchmark_scores (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, test_id TEXT NOT NULL, metric_name TEXT NOT NULL, metric_value REAL NOT NULL, normalized_ratio REAL NOT NULL, {legacy_points} REAL NOT NULL, weight REAL NOT NULL)")
                conn.execute(f"INSERT INTO benchmark_scores (run_id,test_id,metric_name,metric_value,normalized_ratio,{legacy_points},weight) VALUES ('old-run','cpu','ops',100,1,100,1)")
            ResultStore(db_path)
            with sqlite3.connect(db_path) as conn:
                run_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_runs)")}
                score_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_scores)")}
                self.assertIn("viaiscore", run_columns)
                self.assertIn("score_points", score_columns)
                self.assertEqual(conn.execute("SELECT viaiscore FROM benchmark_runs WHERE run_id='old-run'").fetchone()[0], 123.5)
                self.assertEqual(conn.execute("SELECT score_points FROM benchmark_scores WHERE run_id='old-run'").fetchone()[0], 100.0)
            # A fresh run must save after migration; this is the failure seen in
            # the Windows/Linux console executables when they wrote an obsolete column.
            summary = RunSummary(profile="quick")
            summary.results = [TestResult("cpu", "PASS", {"ops_per_sec": 321.0})]
            store = ResultStore(db_path)
            store.save_run(summary, "profile-A", {"architecture": "x86_64"})
            with sqlite3.connect(db_path) as conn:
                columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_runs)")}
                self.assertIn("viaiscore", columns)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM benchmark_results WHERE run_id=?", (summary.run_id,)).fetchone()[0], 1)

    def test_run_table_missing_score_column_is_repaired_without_crash(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "partial.sqlite3"
            with sqlite3.connect(db_path) as conn:
                conn.execute("CREATE TABLE benchmark_runs (run_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, profile TEXT NOT NULL)")
            store = ResultStore(db_path)
            summary = RunSummary(profile="quick")
            summary.results = [TestResult("cpu", "PASS", {"ops_per_sec": 42.0})]
            store.save_run(summary)
            with store._connect() as conn:
                row = conn.execute("SELECT viaiscore,coverage,scored_tests FROM benchmark_runs WHERE run_id=?", (summary.run_id,)).fetchone()
                self.assertEqual(row, (None, 0.0, 0))


if __name__ == "__main__":
    unittest.main()
