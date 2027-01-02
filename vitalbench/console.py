from __future__ import annotations

import os
import re
import sys
import unicodedata

from .models import TestResult, TestSpec
from .registry import TESTS, TEST_BY_ID
from .scoring import calculate_group_scores, metric_ratio
from .i18n import t, test_title


BIG = {
    "0": [" ███ ", "█   █", "█  ██", "█ █ █", "██  █", "█   █", " ███ "],
    "1": ["  █  ", " ██  ", "  █  ", "  █  ", "  █  ", "  █  ", " ███ "],
    "2": [" ███ ", "█   █", "    █", "   █ ", "  █  ", " █   ", "█████"],
    "3": ["████ ", "    █", "    █", " ███ ", "    █", "    █", "████ "],
    "4": ["   █ ", "  ██ ", " █ █ ", "█  █ ", "█████", "   █ ", "   █ "],
    "5": ["█████", "█    ", "█    ", "████ ", "    █", "    █", "████ "],
    "6": [" ███ ", "█    ", "█    ", "████ ", "█   █", "█   █", " ███ "],
    "7": ["█████", "    █", "   █ ", "  █  ", " █   ", " █   ", " █   "],
    "8": [" ███ ", "█   █", "█   █", " ███ ", "█   █", "█   █", " ███ "],
    "9": [" ███ ", "█   █", "█   █", " ████", "    █", "    █", " ███ "],
    ".": ["     ", "     ", "     ", "     ", "     ", " ██  ", " ██  "],
    "-": ["     ", "     ", "     ", "█████", "     ", "     ", "     "],
}


def _ansi(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def _width(value: str) -> int:
    value = re.sub(r"\x1b\[[0-9;]*m", "", value)
    width = 0
    for char in value:
        if unicodedata.combining(char):
            continue
        width += 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
    return width


def _pad(value: str, width: int) -> str:
    return value + " " * max(0, width - _width(value))


def _truncate(value: str, width: int) -> str:
    """Truncate by terminal display cells (not Python code points)."""
    if _width(value) <= width:
        return value
    target = max(0, width - 1)
    output = ""
    used = 0
    for char in value:
        char_width = 0 if unicodedata.combining(char) else 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
        if used + char_width > target:
            break
        output += char
        used += char_width
    return output + "…"


def clear_screen() -> None:
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def big_number(value: float | None) -> None:
    label = "N/A" if value is None else f"{value:.1f}"
    if label == "N/A":
        print("              N/A")
        return
    if len(label) > 8:
        label = f"{value:.1e}"[:8]
    for row in range(7):
        print("  ".join(BIG.get(char, ["     "] * 7)[row] for char in label))


def fmt_metric(result: TestResult, spec: TestSpec) -> str:
    if not result.metrics:
        return "—"
    metric_name = spec.score_metric
    value = result.metrics.get(metric_name) if metric_name else None
    display_metric_name = metric_name
    if value is None:
        # Specialist tests are intentionally not all included in VIAISCORE, but
        # their actual measurements must still be visible in the results table.
        for candidate in (
            "images_per_sec", "samples_per_sec", "tokens_per_sec", "inferences_per_sec",
            "energy_j", "max_temperature_c", "ops_per_sec", "average_watts",
        ):
            if isinstance(result.metrics.get(candidate), (int, float)):
                value = result.metrics[candidate]
                display_metric_name = candidate
                break
    primary = ""
    if isinstance(value, (int, float)):
        value = float(value)
        units = {
            "tokens_per_sec": f"{value:.2f} tok/s",
            "ops_per_sec": f"{value / 1e6:.2f} Mops/s",
            "gflops": f"{value:.2f} GFLOPS",
            "gops": f"{value:.2f} GOPS",
            "gb_per_sec": f"{value:.2f} GB/s",
            "mb_per_sec": f"{value:.1f} MB/s",
            "tflops": f"{value:.3f} TFLOPS",
            "queries_per_sec": f"{value:.2f} q/s",
            "texts_per_sec": f"{value:.2f} texts/s",
            "images_per_sec": f"{value:.1f} img/s",
            "accesses_per_sec": f"{value / 1e6:.2f} Maccess/s",
            "iops": f"{value:.0f} IOPS",
            "requests_per_sec": f"{value:.2f} req/s",
            "samples_per_sec": f"{value:.1f} samples/s",
            "inferences_per_sec": f"{value:.2f} inf/s",
            "energy_j": f"{value:.2f} J",
            "max_temperature_c": f"{value:.1f} °C",
            "average_watts": f"{value:.2f} W",
        }
        primary = units.get(display_metric_name or "", f"{value:.2f}")
    extras: list[str] = []
    if spec.id == "energy":
        if "energy_j" in result.metrics and display_metric_name != "energy_j":
            extras.append(f"{float(result.metrics['energy_j']):.2f} J")
        if "average_watts" in result.metrics:
            extras.append(f"{float(result.metrics['average_watts']):.2f} W avg")
    if spec.id == "thermal":
        if result.metrics.get("max_temperature_c") is not None and display_metric_name != "max_temperature_c":
            extras.append(f"max {float(result.metrics['max_temperature_c']):.1f} °C")
        if result.metrics.get("max_delta_c") is not None:
            extras.append(f"Δ {float(result.metrics['max_delta_c']):.1f} °C")
    if spec.id == "stress" and "ops_per_sec" in result.metrics and display_metric_name != "ops_per_sec":
        extras.append(f"{float(result.metrics['ops_per_sec']) / 1e6:.2f} Mops/s")
    if "loss_reduction" in result.metrics:
        extras.append(f"loss reduction={100 * float(result.metrics['loss_reduction']):.1f}%")
    if "recall_at_1" in result.metrics:
        extras.append(f"R@1={100 * float(result.metrics['recall_at_1']):.1f}%")
    if "recall_at_5" in result.metrics:
        extras.append(f"R@5={100 * float(result.metrics['recall_at_5']):.1f}%")
    if "mrr" in result.metrics:
        extras.append(f"MRR={float(result.metrics['mrr']):.3f}")
    if "answer_exact_match" in result.metrics:
        extras.append(f"exact={100 * float(result.metrics['answer_exact_match']):.1f}%")
    if "model" in result.metrics:
        extras.append(f"model={result.metrics['model']}")
    if "execution" in result.metrics:
        extras.append(str(result.metrics["execution"]))
    if "gpu_offload_percent" in result.metrics and result.metrics["gpu_offload_percent"] is not None:
        extras.append(f"VRAM offload={float(result.metrics['gpu_offload_percent']):.1f}%")
    if "tokens_generated" in result.metrics:
        extras.append(f"tokens={result.metrics['tokens_generated']}")
    if "device_name" in result.metrics:
        extras.append(f"device={result.metrics['device_name']}")
    if "provider" in result.metrics:
        extras.append(f"provider={result.metrics['provider']}")
    if "gpu_count" in result.metrics:
        extras.append(f"GPUs={result.metrics['gpu_count']}")
    if "dimensions" in result.metrics:
        extras.append(f"dim={result.metrics['dimensions']}")
    if "documents" in result.metrics:
        extras.append(f"docs={result.metrics['documents']}")
    if "buffer_mib" in result.metrics:
        extras.append(f"buffer={result.metrics['buffer_mib']} MiB")
    if "file_mib" in result.metrics:
        extras.append(f"file={result.metrics['file_mib']} MiB")
    if "matrix_size" in result.metrics:
        extras.append(f"matrix={result.metrics['matrix_size']}")
    if "max_context_tested" in result.metrics:
        extras.append(f"max_ctx={result.metrics['max_context_tested']}")
    if "sensor" in result.metrics:
        extras.append(f"sensor={result.metrics['sensor']}")
    if "gpu_name" in result.metrics:
        extras.append(f"GPU={result.metrics['gpu_name']}")
    if "provider" not in result.metrics and "device" in result.metrics:
        extras.append(f"device={result.metrics['device']}")
    return "; ".join(([primary] if primary else []) + extras) or "—"


def status_label(status: str | None) -> str:
    if status == "PASS":
        return _ansi("1;32", "PASS")
    if status == "FAIL":
        return _ansi("1;31", "FAIL")
    if status == "SKIP":
        return _ansi("1;33", "SKIP")
    return "—"


def _table_row(values: list[str], widths: list[int]) -> None:
    print("│ " + " │ ".join(_pad(value, width) for value, width in zip(values, widths)) + " │")


def print_results_matrix(latest: dict[str, TestResult]) -> None:
    print("\n" + t("matrix_title"))
    widths = [3, 44, 7, 27, 15, 8]
    line = "├" + "┼".join("─" * (w + 2) for w in widths) + "┤"
    top = "┌" + "┬".join("─" * (w + 2) for w in widths) + "┐"
    bottom = "└" + "┴".join("─" * (w + 2) for w in widths) + "┘"
    print(top)
    _table_row(["№", t("col_test"), t("col_status"), t("col_result"), t("col_score_points"), t("col_time")], widths)
    print(line)
    for index, spec in enumerate(TESTS, 1):
        result = latest.get(spec.id)
        status = status_label(result.status if result else None)
        metric = fmt_metric(result, spec) if result else "—"
        ratio = metric_ratio(spec, result) if result else None
        if result is None or result.status != "PASS":
            score_points = "—"
        elif ratio is None:
            score_points = "N/C"  # measured, but not calibrated for the composite index
        else:
            points_text = f"[{100.0 * ratio:,.1f}]"
            score_points = _ansi("1;30;43", points_text) if sys.stdout.isatty() else points_text
        duration = f"{result.duration_s:.2f}s" if result else "—"
        compact_names = {
            "cpu": "CPU single-core — integer ops",
            "cpu_multi": "CPU multi-core — parallel ops",
            "ai_cpu_gemm": "AI CPU — FP32 GEMM",
            "ai_cpu_int8": "AI CPU — INT8 GEMM",
            "memory": "RAM — copy bandwidth",
            "memory_random": "RAM — random access",
            "storage": "Storage — sequential I/O",
            "storage_random": "Storage — random 4K I/O",
            "gpu": "AI GPU — FP32 GEMM",
            "gpu_fp16": "AI GPU — FP16 GEMM",
            "gpu_bf16": "AI GPU — BF16 GEMM",
            "gpu_memory": "AI GPU — memory bandwidth",
            "multi_gpu_concurrent": "AI GPU — multi-GPU concurrent",
            "ai_cpu": "AI CPU — Qwen inference",
            "ai_gpu": "AI GPU — Qwen offload inference",
            "embeddings_v2": "RAG — embedding throughput",
            "rag_semantic": "RAG — semantic retrieval quality",
            "rag_pipeline": "RAG — end-to-end generation",
            "vision_pretrained": "Vision — MobileNetV3-Small",
            "vision_resnet50": "Vision — ResNet50 classifier",
            "vision_efficientnet_b0": "Vision — EfficientNet-B0",
            "vision_ssdlite320": "Vision — SSDLite320 detection",
        }
        name = _truncate(test_title(spec.id, compact_names.get(spec.id, spec.title)), widths[1])
        metric = _truncate(metric, widths[3])
        _table_row([str(index), name, status, metric, score_points, duration], widths)
    print(bottom)
    print(t("status_pass") + "; " + t("status_fail") + "; " + t("status_skip") + "; " + t("status_notrun") + ".")
    print(t("score_explain"))


def print_run_summary(summary, latest: dict[str, TestResult] | None = None) -> None:
    all_results = latest if latest is not None else {r.test_id: r for r in summary.results}
    print("\n" + "=" * 112)
    print(t("run_title"))
    print("=" * 112)
    print(t("run_profile", profile=summary.profile))
    print_results_matrix(all_results)
    print("\n" + t("run_details"))
    for result in summary.results:
        spec = TEST_BY_ID[result.test_id]
        ratio = metric_ratio(spec, result)
        if ratio is not None:
            score_points = _ansi("1;97;44", f" >>> {100.0 * ratio:.1f} VIAI POINTS <<<")
        else:
            score_points = t("not_in_score")
        print("\n" + _pad(status_label(result.status), 5) + "  " + test_title(spec.id, spec.title))
        print(f"       {t('result_label')}: {fmt_metric(result, spec)} | {t('time_label')}: {result.duration_s:.2f} s | {score_points}")
        if result.message:
            print(f"       {t('measured_label')}: {result.message}")

    groups = calculate_group_scores(TESTS, all_results.values())
    print("\n" + "=" * 112)
    print("                 " + t("group_scores"))
    print("=" * 112)
    for group, (score, coverage, count) in groups.items():
        if count:
            print(f"  {group:<16}  {score:>8.2f} VIAI points   | {t("coverage_short")} {coverage:5.1f}% | {t("tests_short")} {count}")
        else:
            print(f"  {group:<16}  {'—':>8}             | {t("coverage_short")} {coverage:5.1f}% | {t("tests_short")} 0")

    print("\n" + "=" * 112)
    print("                      " + t("overall_title"))
    print("                              VIAISCORE")
    print("                         " + t("overall_result"))
    print("=" * 112)
    big_number(summary.score)
    if summary.score is not None:
        score_text = f"  >>>>>>>>>>>>>  {summary.score:.2f} VIAI POINTS  <<<<<<<<<<<<<"
        print(_ansi("1;97;44", score_text))
    else:
        print("  " + t("insufficient"))
    print("  " + t("coverage", profile=summary.profile, coverage=summary.coverage, count=summary.scored_tests))
    print("  " + t("index_note"))
    print("  " + t("missing_note"))
    print("=" * 112)


def print_catalogue() -> None:
    print("\n" + t("catalogue_title"))
    widths = [15, 13, 53]
    print(f"{'ID':<15} {'GROUP':<13} {t('catalogue_purpose')}")
    print("─" * 88)
    for spec in TESTS:
        print(f"{spec.id:<15} {spec.category[:12]:<13} {test_title(spec.id, spec.title)}")
        if spec.note:
            print(f"{'':>15} {'':>13} {spec.note}")
