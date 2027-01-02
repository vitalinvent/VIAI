from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import uuid
import zipfile
import math
import re

from .hardware import detect_hardware
from .registry import TEST_BY_ID
from .models import RunSummary
from .scoring import NORMALIZER_VERSION, calculate_group_scores, metric_ratio

# Public hardware data is a strict allowlist; it excludes machine identity and paths.
SAFE_HARDWARE_FIELDS = {
    "os_family", "os_release", "architecture", "cpu_model", "cpu_physical_cores",
    "cpu_frequency_mhz", "python_version", "logical_cpu_count", "ram_bytes",
    "ram_available_bytes", "gpu_detected", "gpu_backend", "gpu_devices", "gpu_vram_bytes",
    "gpu_memory_shared", "torch_available", "psutil_available", "ollama_cli_available",
    "onnxruntime_available", "onnx_providers", "qai_appbuilder_available", "tensorrt_available",
}

# New test metrics are accepted automatically. This denylist is applied recursively
# so future benchmark parameters remain extensible without exporting diagnostics.
_PRIVATE_KEY_PARTS = {
    "host", "hostname", "username", "user", "path", "filepath", "directory", "cwd",
    "ip", "ip_address", "mac", "mac_address", "serial", "serial_number", "prompt",
    "prompts", "output", "outputs", "log", "logs", "dataset", "datasets", "credential",
    "credentials", "secret", "password", "authorization", "api_key", "access_token",
    "token", "url", "endpoint", "command", "command_line", "environment", "env",
    "installed_models", "model_inventory",
}
_PRIVATE_VALUE_PATTERNS = (
    re.compile(r"(?:^|[\s=\"'])(?:/home/|/root/|/Users/|/private/|/var/|/tmp/|/mnt/|[A-Za-z]:\\|\\\\)[^\s\"']+", re.I),
    re.compile(r"(?<![0-9])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9])"),
    re.compile(r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b"),
    re.compile(r"(?i)https?://"),
)


def _safe_key(key: object) -> bool:
    name = str(key).strip().lower()
    if not name or len(name) > 96 or not re.fullmatch(r"[a-zA-Z0-9_.:-]+", name):
        return False
    if name in {"installed_models", "model_inventory"}:
        return False
    parts = set(re.split(r"[^a-z0-9]+", name))
    return not bool(parts & _PRIVATE_KEY_PARTS)


def _safe_value(value: object, depth: int = 0) -> object:
    if depth > 4:
        return None
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        text = value.strip()
        if not text or len(text) > 1024 or any(pattern.search(text) for pattern in _PRIVATE_VALUE_PATTERNS):
            return None
        return text
    if isinstance(value, dict):
        safe = {}
        for key, item in list(value.items())[:128]:
            if _safe_key(key):
                candidate = _safe_value(item, depth + 1)
                if candidate is not None:
                    safe[str(key)[:96]] = candidate
        return safe or None
    if isinstance(value, (list, tuple)):
        safe_items = [_safe_value(item, depth + 1) for item in value[:64]]
        safe_items = [item for item in safe_items if item is not None]
        return safe_items or None
    return None


def _safe_measurement_note(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text or len(text) > 2048:
        return None
    # Measurement notes are useful for explaining how a result was obtained,
    # but must never contain private paths, network identifiers or credentials.
    if any(pattern.search(text) for pattern in _PRIVATE_VALUE_PATTERNS):
        return None
    if re.search(r"(?i)\b(password|secret|credential|api[_ -]?key|authorization|prompt|model output)\s*[:=]", text):
        return None
    return text


def create_anonymized_archive(summary: RunSummary, export_dir: Path) -> Path:
    export_dir.mkdir(parents=True, exist_ok=True)
    detected = detect_hardware()
    safe_hw = {k: v for k, v in detected.items() if k in SAFE_HARDWARE_FIELDS}
    safe_hw = _safe_value(safe_hw) or {}
    public_id = str(uuid.uuid4())
    tests = []
    for result in summary.results:
        spec = TEST_BY_ID.get(result.test_id)
        safe_metrics = _safe_value(result.metrics) or {}
        ratio = metric_ratio(spec, result) if spec else None
        score_metadata = _safe_value({
            "metric": spec.score_metric if spec else None,
            "metric_value": result.metrics.get(spec.score_metric) if spec and spec.score_metric else None,
            "baseline": spec.baseline if spec else None,
            "direction": spec.direction if spec else None,
            "normalized_ratio": ratio,
            "score_points": (100.0 * ratio) if ratio is not None else None,
            "weight": spec.weight if spec else 0.0,
            "group": spec.score_group if spec else "OTHER",
        }) or {}
        tests.append({
            "test_id": result.test_id,
            "title": spec.title if spec else result.test_id,
            "category": spec.category if spec else "OTHER",
            "status": result.status,
            "metrics": safe_metrics,
            "measurement_note": _safe_measurement_note(result.message),
            "duration_s": round(result.duration_s, 4),
            "score": score_metadata,
        })
    group_scores = calculate_group_scores(
        [TEST_BY_ID[test_id] for test_id in TEST_BY_ID], summary.results
    )
    groups_payload = {
        group: {
            "viaiscore": score,
            "coverage_percent": coverage,
            "scored_tests": count,
        }
        for group, (score, coverage, count) in group_scores.items()
    }
    payload = {
        "schema_version": "3",
        "benchmark_name": "VIAI",
        "benchmark_version": "0.5.2",
        "normalizer_version": NORMALIZER_VERSION,
        "submission_id": public_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "profile": summary.profile,
        "aggregation_scope": "latest_known_result_per_test_across_local_runs",
        "viaiscore": summary.score,
        "coverage_percent": summary.coverage,
        "scored_tests": summary.scored_tests,
        "hardware_class": safe_hw,
        "group_scores": groups_payload,
        "tests": tests,
    }
    json_bytes = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    filename = f"viai-submission-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.zip"
    archive_path = export_dir / filename
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("benchmark_submission.json", json_bytes)
    return archive_path
