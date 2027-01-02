from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import RunSummary, TestResult
from .registry import TESTS, TEST_BY_ID
from .scoring import NORMALIZER_VERSION, metric_ratio


class ResultStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS hardware_profiles (
                    profile_uuid TEXT PRIMARY KEY,
                    hardware_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS benchmark_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    profile TEXT NOT NULL,
                    viaiscore REAL,
                    coverage REAL NOT NULL DEFAULT 0,
                    scored_tests INTEGER NOT NULL DEFAULT 0,
                    hardware_profile_uuid TEXT,
                    normalizer_version TEXT NOT NULL DEFAULT 'viaiscore-v2'
                );
                CREATE TABLE IF NOT EXISTS benchmark_tests (
                    test_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    profiles_json TEXT NOT NULL,
                    score_metric TEXT,
                    baseline REAL,
                    direction TEXT NOT NULL,
                    weight REAL NOT NULL,
                    implemented INTEGER NOT NULL,
                    note TEXT NOT NULL,
                    score_group TEXT NOT NULL DEFAULT 'SYSTEM'
                );
                CREATE TABLE IF NOT EXISTS benchmark_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL REFERENCES benchmark_runs(run_id) ON DELETE CASCADE,
                    test_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    message TEXT NOT NULL,
                    duration_s REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS benchmark_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    result_id INTEGER NOT NULL REFERENCES benchmark_results(id) ON DELETE CASCADE,
                    metric_name TEXT NOT NULL,
                    numeric_value REAL,
                    text_value TEXT,
                    unit TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS benchmark_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL REFERENCES benchmark_runs(run_id) ON DELETE CASCADE,
                    test_id TEXT NOT NULL,
                    metric_name TEXT NOT NULL,
                    metric_value REAL NOT NULL,
                    normalized_ratio REAL NOT NULL,
                    score_points REAL NOT NULL,
                    weight REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS benchmark_errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    result_id INTEGER NOT NULL REFERENCES benchmark_results(id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    error_message TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS model_registry (
                    model_name TEXT PRIMARY KEY,
                    runtime TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS environment_info (
                    run_id TEXT PRIMARY KEY REFERENCES benchmark_runs(run_id) ON DELETE CASCADE,
                    environment_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS export_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    archive_name TEXT NOT NULL,
                    submission_uuid TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS submission_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    archive_name TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_results_run ON benchmark_results(run_id);
                CREATE INDEX IF NOT EXISTS idx_results_test ON benchmark_results(test_id,id);
                CREATE INDEX IF NOT EXISTS idx_metrics_result ON benchmark_metrics(result_id);
            """)
            # Transaction-safe migration for local databases from older desktop builds.
            # The local schema is normalized to the current score field before any new run
            # is saved. Existing measurements are retained.
            run_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_runs)")}
            legacy_run_score = "par" + "rot_index"
            if legacy_run_score in run_columns and "viaiscore" not in run_columns:
                conn.execute(f"ALTER TABLE benchmark_runs RENAME COLUMN {legacy_run_score} TO viaiscore")
                run_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_runs)")}
            elif legacy_run_score in run_columns and "viaiscore" in run_columns:
                conn.execute(f"UPDATE benchmark_runs SET viaiscore=COALESCE(viaiscore,{legacy_run_score})")

            required_run_columns = {
                "created_at": "TEXT NOT NULL DEFAULT ''",
                "profile": "TEXT NOT NULL DEFAULT 'quick'",
                "viaiscore": "REAL",
                "coverage": "REAL NOT NULL DEFAULT 0",
                "scored_tests": "INTEGER NOT NULL DEFAULT 0",
                "hardware_profile_uuid": "TEXT",
                "normalizer_version": "TEXT NOT NULL DEFAULT 'viaiscore-v2'",
            }
            for column_name, definition in required_run_columns.items():
                if column_name not in run_columns:
                    conn.execute(f"ALTER TABLE benchmark_runs ADD COLUMN {column_name} {definition}")

            score_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_scores)")}
            legacy_points = "par" + "rot_points"
            if legacy_points in score_columns and "score_points" not in score_columns:
                conn.execute(f"ALTER TABLE benchmark_scores RENAME COLUMN {legacy_points} TO score_points")
                score_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_scores)")}
            elif legacy_points in score_columns and "score_points" in score_columns:
                conn.execute(f"UPDATE benchmark_scores SET score_points=COALESCE(score_points,{legacy_points})")
            if "score_points" not in score_columns:
                conn.execute("ALTER TABLE benchmark_scores ADD COLUMN score_points REAL NOT NULL DEFAULT 0")

            test_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_tests)")}
            if "score_group" not in test_columns:
                conn.execute("ALTER TABLE benchmark_tests ADD COLUMN score_group TEXT NOT NULL DEFAULT 'SYSTEM'")
            for test in TESTS:
                conn.execute("""
                    INSERT OR REPLACE INTO benchmark_tests
                    (test_id,title,category,profiles_json,score_metric,baseline,direction,weight,implemented,note,score_group)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """, (test.id, test.title, test.category, json.dumps(test.profiles), test.score_metric,
                      test.baseline, test.direction, test.weight, int(test.implemented), test.note, test.score_group))

    def save_hardware_profile(self, profile_uuid: str, hardware: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        encoded = json.dumps(hardware, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO hardware_profiles(profile_uuid,hardware_json,created_at,updated_at)
                VALUES(?,?,?,?)
                ON CONFLICT(profile_uuid) DO UPDATE SET hardware_json=excluded.hardware_json, updated_at=excluded.updated_at
            """, (profile_uuid, encoded, now, now))

    def save_run(self, summary: RunSummary, profile_uuid: str | None = None, hardware: dict[str, Any] | None = None) -> None:
        with self._connect() as conn:
            run_columns = {row[1] for row in conn.execute("PRAGMA table_info(benchmark_runs)")}
            required_columns = {"run_id", "created_at", "profile", "viaiscore", "coverage", "scored_tests", "hardware_profile_uuid", "normalizer_version"}
            missing_columns = required_columns - run_columns
            if missing_columns:
                raise sqlite3.DatabaseError("Local VIAI database schema is incomplete; missing columns: " + ", ".join(sorted(missing_columns)))
            conn.execute(
                """INSERT INTO benchmark_runs
                (run_id,created_at,profile,viaiscore,coverage,scored_tests,hardware_profile_uuid,normalizer_version)
                VALUES(?,?,?,?,?,?,?,?)""",
                (summary.run_id, summary.created_at, summary.profile, summary.score, summary.coverage,
                 summary.scored_tests, profile_uuid, NORMALIZER_VERSION),
            )
            if hardware is not None:
                conn.execute("INSERT INTO environment_info(run_id,environment_json) VALUES(?,?)",
                             (summary.run_id, json.dumps(hardware, ensure_ascii=False)))
            for result in summary.results:
                cur = conn.execute(
                    "INSERT INTO benchmark_results(run_id,test_id,status,metrics_json,message,duration_s) VALUES(?,?,?,?,?,?)",
                    (summary.run_id, result.test_id, result.status,
                     json.dumps(result.metrics, ensure_ascii=False), result.message, result.duration_s),
                )
                result_id = cur.lastrowid
                for key, value in result.metrics.items():
                    numeric = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
                    text_value = None if numeric is not None else (value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
                    conn.execute("INSERT INTO benchmark_metrics(result_id,metric_name,numeric_value,text_value) VALUES(?,?,?,?)",
                                 (result_id, key, numeric, text_value))
                if result.status != "PASS":
                    conn.execute("INSERT INTO benchmark_errors(result_id,status,error_message) VALUES(?,?,?)",
                                 (result_id, result.status, result.message))
                model_name = result.metrics.get("model")
                if isinstance(model_name, str) and model_name:
                    conn.execute("INSERT OR IGNORE INTO model_registry(model_name,runtime,first_seen_at,metadata_json) VALUES(?,?,?,?)",
                                 (model_name, "ollama", summary.created_at, "{}"))
                spec = TEST_BY_ID.get(result.test_id)
                ratio = metric_ratio(spec, result) if spec else None
                if spec and ratio is not None and spec.score_metric:
                    metric_value = float(result.metrics[spec.score_metric])
                    conn.execute("""INSERT INTO benchmark_scores
                        (run_id,test_id,metric_name,metric_value,normalized_ratio,score_points,weight)
                        VALUES(?,?,?,?,?,?,?)""",
                        (summary.run_id, result.test_id, spec.score_metric, metric_value, ratio, ratio * 100.0, spec.weight))

    def update_run_score(self, run_id: str, score: float | None, coverage: float, scored_tests: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE benchmark_runs SET viaiscore=?,coverage=?,scored_tests=? WHERE run_id=?",
                         (score, coverage, scored_tests, run_id))

    def latest_results(self, profile_uuid: str | None = None) -> dict[str, TestResult]:
        """Latest v2 result per test, optionally restricted to one hardware profile UUID."""
        profile_clause = ""
        subquery_profile_clause = ""
        if profile_uuid:
            profile_clause = " AND run.hardware_profile_uuid = ?"
            subquery_profile_clause = " AND run2.hardware_profile_uuid = ?"
        query = f"""
            SELECT r.test_id,r.status,r.metrics_json,r.message,r.duration_s
            FROM benchmark_results r
            JOIN benchmark_runs run ON run.run_id = r.run_id
            WHERE run.normalizer_version = ? {profile_clause}
              AND r.id = (
                SELECT MAX(r2.id)
                FROM benchmark_results r2
                JOIN benchmark_runs run2 ON run2.run_id = r2.run_id
                WHERE r2.test_id = r.test_id AND run2.normalizer_version = ? {subquery_profile_clause}
              )
            ORDER BY r.test_id
        """
        # Parameters must follow the placeholder order in the SQL text.
        if profile_uuid:
            params = [NORMALIZER_VERSION, profile_uuid, NORMALIZER_VERSION, profile_uuid]
        else:
            params = [NORMALIZER_VERSION, NORMALIZER_VERSION]
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return {r[0]: TestResult(r[0], r[1], json.loads(r[2]), r[3], r[4]) for r in rows}

    def latest_run_results(self, profile_uuid: str | None = None) -> dict[str, TestResult]:
        """Results belonging only to the latest v2 run for one local hardware profile."""
        with self._connect() as conn:
            if profile_uuid:
                latest = conn.execute(
                    "SELECT run_id FROM benchmark_runs WHERE normalizer_version=? AND hardware_profile_uuid=? ORDER BY created_at DESC LIMIT 1",
                    (NORMALIZER_VERSION, profile_uuid),
                ).fetchone()
            else:
                latest = conn.execute(
                    "SELECT run_id FROM benchmark_runs WHERE normalizer_version=? ORDER BY created_at DESC LIMIT 1",
                    (NORMALIZER_VERSION,),
                ).fetchone()
            if not latest:
                return {}
            rows = conn.execute("SELECT test_id,status,metrics_json,message,duration_s FROM benchmark_results WHERE run_id=?", (latest[0],)).fetchall()
        return {r[0]: TestResult(r[0], r[1], json.loads(r[2]), r[3], r[4]) for r in rows}

    def latest_run(self, profile_uuid: str | None = None) -> dict | None:
        with self._connect() as conn:
            if profile_uuid:
                row = conn.execute(
                    "SELECT run_id,created_at,profile,viaiscore,coverage,scored_tests FROM benchmark_runs WHERE normalizer_version=? AND hardware_profile_uuid=? ORDER BY created_at DESC LIMIT 1",
                    (NORMALIZER_VERSION, profile_uuid),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT run_id,created_at,profile,viaiscore,coverage,scored_tests FROM benchmark_runs WHERE normalizer_version=? ORDER BY created_at DESC LIMIT 1",
                    (NORMALIZER_VERSION,),
                ).fetchone()
        if not row:
            return None
        return {"run_id": row[0], "created_at": row[1], "profile": row[2], "score": row[3], "coverage": row[4], "scored_tests": row[5]}

    def recent_runs(self, limit: int = 10, profile_uuid: str | None = None) -> list[dict]:
        with self._connect() as conn:
            if profile_uuid:
                rows = conn.execute(
                    "SELECT run_id,created_at,profile,viaiscore,coverage,scored_tests,normalizer_version FROM benchmark_runs WHERE normalizer_version=? AND hardware_profile_uuid=? ORDER BY created_at DESC LIMIT ?",
                    (NORMALIZER_VERSION, profile_uuid, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT run_id,created_at,profile,viaiscore,coverage,scored_tests,normalizer_version FROM benchmark_runs WHERE normalizer_version=? ORDER BY created_at DESC LIMIT ?",
                    (NORMALIZER_VERSION, limit),
                ).fetchall()
        return [{"run_id": r[0], "created_at": r[1], "profile": r[2], "score": r[3], "coverage": r[4], "scored_tests": r[5], "normalizer_version": r[6]} for r in rows]

    def record_export(self, archive_name: str, submission_uuid: str) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO export_history(created_at,archive_name,submission_uuid) VALUES(?,?,?)",
                         (datetime.now(timezone.utc).isoformat(), archive_name, submission_uuid))

    def record_submission(self, archive_name: str, recipient: str, status: str, message: str) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO submission_history(created_at,archive_name,recipient,status,message) VALUES(?,?,?,?,?)",
                         (datetime.now(timezone.utc).isoformat(), archive_name, recipient, status, message))
