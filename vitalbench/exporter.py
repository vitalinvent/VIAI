from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import uuid
import zipfile

from .hardware import detect_hardware
from .registry import TEST_BY_ID
from .models import RunSummary
from .scoring import NORMALIZER_VERSION, calculate_group_scores, metric_ratio

# Strict allowlist. No host/user names, network data, serial numbers, paths,
# prompts, outputs, logs, datasets, secrets, environment variables or configs.
SAFE_HARDWARE_FIELDS = {
    "os_family", "architecture", "cpu_model", "python_version", "logical_cpu_count", "ram_bytes",
    "gpu_detected", "gpu_backend", "gpu_devices", "gpu_vram_bytes", "gpu_memory_shared",
    "torch_available", "psutil_available", "ollama_cli_available",
    "onnxruntime_available", "onnx_providers", "qai_appbuilder_available", "tensorrt_available",
}

SAFE_METRIC_KEYS = {
    "cpu": {"ops_per_sec", "iterations", "checksum"},
    "cpu_multi": {"ops_per_sec", "workers", "iterations", "checksum"},
    "ai_cpu_gemm": {"gflops", "matrix_size", "iterations", "precision", "checksum"},
    "ai_cpu_int8": {"gops", "matrix_size", "iterations", "precision", "accumulator_dtype", "checksum"},
    "memory": {"gb_per_sec", "buffer_mib", "rounds", "checksum"},
    "memory_random": {"accesses_per_sec", "accesses", "buffer_mib", "checksum"},
    "storage": {"mb_per_sec", "read_mb_per_sec", "write_duration_s", "read_duration_s", "file_mib", "checksum"},
    "storage_random": {"iops", "operations", "block_bytes", "file_mib", "checksum"},
    "gpu": {"tflops", "device_name", "matrix_size", "iterations", "precision", "checksum"},
    "gpu_fp16": {"tflops", "device_name", "matrix_size", "iterations", "precision", "checksum"},
    "gpu_bf16": {"tflops", "device_name", "matrix_size", "iterations", "precision", "checksum"},
    "gpu_memory": {"gb_per_sec", "buffer_mib", "iterations", "device_name", "checksum"},
    "multi_gpu_concurrent": {"tflops", "gpu_count", "devices", "wall_time_s"},
    "ai_cpu": {"tokens_per_sec", "tokens_generated", "model", "total_latency_s", "prompt_eval_count", "execution"},
    "ai_gpu": {"tokens_per_sec", "tokens_generated", "model", "total_latency_s", "prompt_eval_count", "model_size_bytes", "vram_bytes", "gpu_offload_percent", "execution"},
    "llm": {"tokens_per_sec", "tokens_generated", "model", "total_latency_s", "load_duration_s"},
    "large_model": {"tokens_per_sec", "tokens_generated", "model", "total_latency_s", "context", "prompt_eval_count"},
    "long_context": {"tokens_per_sec", "model", "max_context_tested"},
    "concurrency": {"requests_per_sec", "concurrency", "requests", "total_tokens", "avg_latency_s", "model", "tokens_per_sec_total"},
    "embeddings_v2": {"texts_per_sec", "texts", "dimensions", "model", "latency_s"},
    "rag_semantic": {"queries_per_sec", "recall_at_1", "recall_at_5", "mrr", "documents", "dimensions", "queries", "model", "embedding_total_s"},
    "rag_pipeline": {"queries_per_sec", "retrieval_recall_at_1", "answer_exact_match", "queries", "documents", "embedding_model", "model", "generation_total_s"},
    "vision_pretrained": {"images_per_sec", "device", "device_name", "batch_size", "iterations", "model", "weights", "output_items"},
    "vision_resnet50": {"images_per_sec", "device", "device_name", "batch_size", "iterations", "model", "weights", "output_items"},
    "vision_efficientnet_b0": {"images_per_sec", "device", "device_name", "batch_size", "iterations", "model", "weights", "output_items"},
    "vision_ssdlite320": {"images_per_sec", "device", "device_name", "batch_size", "iterations", "model", "weights", "output_items"},
    "onnx_accel": {"inferences_per_sec", "provider", "available_providers", "active_providers", "matrix_size", "checksum"},
    "npu": {"inferences_per_sec", "provider", "available_providers", "active_providers", "matrix_size", "checksum"},
    "lora": {"samples_per_sec", "steps", "batch_size", "rank", "device", "initial_loss", "final_loss", "loss_reduction"},
    "qlora": {"tokens_per_sec", "tokens_seen", "steps", "model", "quantization", "trainable_parameters", "gpu_name"},
    "energy": {"energy_j", "average_watts", "duration_s", "sensor", "power_before_w", "power_after_w"},
    "thermal": {"max_temperature_c", "max_delta_c", "duration_s"},
    "stress": {"ops_per_sec", "iterations", "duration_s", "max_temperature_c"},
}


def create_anonymized_archive(summary: RunSummary, export_dir: Path) -> Path:
    export_dir.mkdir(parents=True, exist_ok=True)
    safe_hw = {k: v for k, v in detect_hardware().items() if k in SAFE_HARDWARE_FIELDS}
    public_id = str(uuid.uuid4())  # fresh ID for every export; cannot link repeat submissions
    tests = []
    for result in summary.results:
        allowed_metrics = SAFE_METRIC_KEYS.get(result.test_id, set())
        safe_metrics = {key: value for key, value in result.metrics.items() if key in allowed_metrics}
        tests.append({
            "test_id": result.test_id,
            "title": TEST_BY_ID[result.test_id].title if result.test_id in TEST_BY_ID else result.test_id,
            "category": TEST_BY_ID[result.test_id].category if result.test_id in TEST_BY_ID else "OTHER",
            "status": result.status,
            "metrics": safe_metrics,
            "duration_s": round(result.duration_s, 4),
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
    for item, result in zip(tests, summary.results):
        spec = TEST_BY_ID.get(result.test_id)
        ratio = metric_ratio(spec, result) if spec else None
        item["score"] = {
            "metric": spec.score_metric if spec else None,
            "metric_value": result.metrics.get(spec.score_metric) if spec and spec.score_metric else None,
            "normalized_ratio": ratio,
            "viai_parrots": (100.0 * ratio) if ratio is not None else None,
            "weight": spec.weight if spec else 0.0,
            "group": spec.score_group if spec else "OTHER",
        }
    payload = {
        "schema_version": "2",
        "benchmark_name": "VIAI",
        "benchmark_version": "0.5.1",
        "normalizer_version": NORMALIZER_VERSION,
        "submission_id": public_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "profile": summary.profile,
        "aggregation_scope": "latest_known_result_per_test_across_local_runs",
        "viaiscore": summary.score,
        "viaiscore_unit": "VIAI parrots",
        "coverage_percent": summary.coverage,
        "scored_tests": summary.scored_tests,
        "hardware_class": safe_hw,
        "group_scores": groups_payload,
        "tests": tests,
    }
    json_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    filename = f"viai-submission-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.zip"
    archive_path = export_dir / filename
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("benchmark_submission.json", json_bytes)
    return archive_path

