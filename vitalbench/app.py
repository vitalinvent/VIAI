from __future__ import annotations

from pathlib import Path
from dataclasses import replace
import json
import logging
import sqlite3
import sys
import webbrowser

from . import __version__
from .backends.ollama import OllamaClient
from .backends.ollama_setup import ensure_model, ensure_server, choose_default_model
from .config import load_config, is_termux_environment
from .console import print_catalogue, print_results_matrix, print_run_summary, status_label, fmt_metric
from .sharing import prepare_submission, send_submission, is_upload_configured
from .uploader import UploadError
from .i18n import t, test_title, LANG
from .hardware import ensure_local_profile
from .models import RunSummary, TestResult
from .registry import PROFILES, TESTS
from .reports import export_reports
from .runner import BenchmarkRunner
from .scoring import NORMALIZER_VERSION, calculate_viaiscore
from .storage import ResultStore


def _application_root() -> Path:
    # In a PyInstaller one-file build, writable data must live beside the EXE,
    # not inside the temporary _MEIPASS extraction directory.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


ROOT = _application_root()
LARGE_MODEL_CATALOG = (
    ("1", "qwen3:4b", "small/common", False),
    ("2", "qwen3:8b", "medium", False),
    ("3", "qwen3:14b", "large", True),
    ("4", "qwen3:32b", "very large", True),
    ("5", "qwen3:30b-a3b", "MoE / large download", True),
    ("6", "qwen3:235b-a22b", "extreme / very large storage and RAM", True),
)


def _get_latest_summary(store: ResultStore, profile_uuid: str | None = None) -> RunSummary | None:
    run = store.latest_run(profile_uuid)
    if not run:
        return None
    summary = RunSummary(run_id=run["run_id"], created_at=run["created_at"], profile=run["profile"])
    summary.results = list(store.latest_results(profile_uuid).values())
    summary.profile = "latest-known-suite"
    summary.score = run["score"]
    summary.coverage = run["coverage"]
    summary.scored_tests = run["scored_tests"]
    return summary


def _prepare_ollama(config, hardware: dict, need_embedding: bool = False, model_override: str | None = None) -> str | None:
    print("\n" + t("preparing_backend"))
    client, message = ensure_server(config.ollama_url, auto_install=not is_termux_environment())
    print(message)
    if client is None:
        print(t("ai_tests_skipped"))
        return None

    model_vram = None if hardware.get("gpu_memory_shared") else hardware.get("gpu_vram_bytes")
    preferred = model_override or config.ollama_model
    initial = preferred or choose_default_model(
        hardware.get("ram_bytes"), model_vram, hardware.get("ram_available_bytes")
    )
    fallback_order = ("qwen3:4b", "qwen3:1.7b", "qwen3:0.6b")
    if preferred:
        candidates = (initial,)
    else:
        index = fallback_order.index(initial) if initial in fallback_order else 0
        candidates = fallback_order[index:]

    model = None
    for candidate in candidates:
        ok, detail = ensure_model(client, candidate)
        print(detail)
        if ok:
            model = candidate
            if candidate != initial:
                print(t("adaptive_model", model=candidate))
            break
        if preferred:
            break
        print(f"Automatic fallback: trying a smaller model after {candidate} could not be prepared.")

    if not model:
        print(t("llm_tests_skipped"))
        return None
    if model != "qwen3:4b":
        print(t("adaptive_model", model=model))
    else:
        print("Canonical AI inference model: qwen3:4b. The same model is used for CPU and GPU throughput comparison.")

    if need_embedding:
        embedding_model = config.embedding_model or "qwen3-embedding:0.6b"
        embed_ok, embed_detail = ensure_model(client, embedding_model)
        print(embed_detail)
        if not embed_ok:
            print(t("rag_tests_skipped"))
    return model


def _run_profile(
    profile: str,
    config,
    store: ResultStore,
    local_profile: dict,
    selected_model: str | None = None,
    custom_test_ids: tuple[str, ...] | None = None,
) -> RunSummary:
    runner = BenchmarkRunner(config)
    test_ids = custom_test_ids if custom_test_ids is not None else PROFILES[profile]
    summary = RunSummary(profile=profile)
    print("\n" + t("running_profile", profile=profile, count=len(test_ids)) + "\n")
    for index, test_id in enumerate(test_ids, 1):
        title = next((test_title(t.id, t.title) for t in TESTS if t.id == test_id), test_id)
        logging.getLogger("viai").info("Benchmark test started: %s (%s/%s)", test_id, index, len(test_ids))
        print(f"[{index:02d}/{len(test_ids):02d}] {title} ...", flush=True)
        # Do not gate Ollama AI GPU on PyTorch/nvidia-smi detection: Ollama may
        # support another accelerator backend. The inference adapter verifies
        # actual offloaded VRAM and marks CPU fallback as SKIP.
        result = runner.run_test(test_id, selected_model=selected_model)
        summary.results.append(result)
        logging.getLogger("viai").info(
            "Benchmark test finished: %s status=%s duration_s=%.3f metrics=%s message=%s",
            test_id, result.status, result.duration_s, result.metrics, result.message,
        )
        spec = next((t for t in TESTS if t.id == test_id), None)
        metric = fmt_metric(result, spec) if spec else "—"
        print(f"       {status_label(result.status):<5}  {metric}  ({result.duration_s:.2f} s)")
        if result.message:
            print(f"       {result.message}")

    # Persist current profile, then aggregate the latest v2 result for each test.
    # If the local SQLite file is from an incompatible old executable, keep the
    # completed run as a recovery JSON rather than crashing after all tests finish.
    try:
        store.save_run(summary, local_profile.get("profile_uuid"), local_profile.get("hardware"))
        aggregate = store.latest_results(local_profile.get("profile_uuid"))
        summary.score, summary.coverage, summary.scored_tests = calculate_viaiscore(TESTS, aggregate.values())
        store.update_run_score(summary.run_id, summary.score, summary.coverage, summary.scored_tests)
    except sqlite3.Error as exc:
        logging.getLogger("viai").exception("SQLite save failed; writing recovery JSON")
        summary.score, summary.coverage, summary.scored_tests = calculate_viaiscore(TESTS, summary.results)
        recovery_dir = config.data_dir / "results"
        recovery_dir.mkdir(parents=True, exist_ok=True)
        recovery_path = recovery_dir / f"recovery-{summary.run_id}.json"
        recovery = {
            "schema_version": "viai-local-recovery-v1",
            "run_id": summary.run_id,
            "created_at": summary.created_at,
            "profile": summary.profile,
            "score": summary.score,
            "coverage": summary.coverage,
            "scored_tests": summary.scored_tests,
            "hardware": local_profile.get("hardware", {}),
            "results": [
                {"test_id": item.test_id, "status": item.status, "metrics": item.metrics,
                 "message": item.message, "duration_s": item.duration_s}
                for item in summary.results
            ],
        }
        recovery_path.write_text(json.dumps(recovery, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        aggregate = {item.test_id: item for item in summary.results}
        print(f"WARNING: SQLite save failed ({exc}). Completed test data was preserved as {recovery_path}")
    print_run_summary(summary, aggregate)
    return summary


def _export_latest(store: ResultStore, config, send: bool = False, profile_uuid: str | None = None) -> None:
    summary = _get_latest_summary(store, profile_uuid)
    if not summary:
        print(t("no_results"))
        return
    try:
        prepared = prepare_submission(summary, config, store)
    except UploadError as exc:
        print(t("api_upload_failed", message=str(exc)))
        return
    print(t("archive_created", path=prepared.archive_path))
    print(t("submission_archive_note"))

    if not is_upload_configured(config):
        print(t("api_not_configured"))
        print(t("archive_local_note"))
        return

    answer = input(t("api_confirm")).strip().lower()
    if answer not in {"y", "yes", "д", "да", "j", "ja", "s", "sim", "o", "oui"}:
        print(t("api_cancelled"))
        return

    try:
        print("Encrypting the anonymized archive and sending it over HTTPS…", flush=True)
        result = send_submission(prepared, config, store)
        print(t("api_upload_success", id=result.submission_id))
        if result.duplicate:
            print("This submission was already accepted; the server did not create a duplicate.")
        if config.public_results_url:
            answer = input("Открыть страницу сравнения VIAI? [y/N]: ").strip().lower()
            if answer in {"y", "yes", "д", "да"}:
                webbrowser.open(config.public_results_url)
        else:
            print("После одобрения модератором результат станет доступен на публичной странице сравнения VIAI.")
    except UploadError as exc:
        print(t("api_upload_failed", message=str(exc)))


def _export_reports(store: ResultStore, config, profile_uuid: str | None = None) -> None:
    latest = store.latest_results(profile_uuid)
    if not latest:
        print(t("reports_unavailable"))
        return
    output_dir = config.anonymized_export_dir or config.data_dir / "reports"
    paths = export_reports(latest, output_dir, store.recent_runs(limit=30, profile_uuid=profile_uuid))
    score, coverage, count = calculate_viaiscore(TESTS, latest.values())
    print("\n" + t("reports_updated"))
    for path in paths:
        print(f"  {path.name}")
    print("\n" + (t("score_line", score=score) if score is not None else t("score_unavailable")))
    print(t("coverage_line", coverage=coverage, count=count))
    print(t("charts_updated"))


def _print_history(store: ResultStore, profile_uuid: str | None = None) -> None:
    history = store.recent_runs(profile_uuid=profile_uuid)
    if not history:
        print(t("history_empty"))
        return
    print("\n" + t("history_title"))
    print(t("history_columns"))
    print("─" * 108)
    for item in history:
        score = f"{item['score']:.2f}" if item["score"] is not None else "—"
        version = str(item.get("normalizer_version") or "legacy")
        print(f"{item['created_at'][:29]:<30} {item['profile']:<20} {score:<12} {version:<16} {item['coverage']:.1f}%{'':<4} {item['run_id'][:8]}")



def parse_context_sizes(raw: str, default: tuple[int, ...] = (1024, 4096, 8192)) -> tuple[int, ...]:
    """Parse comma-separated context sizes such as 1k,4k,16k."""
    if not raw.strip():
        return default
    values: list[int] = []
    for item in raw.split(","):
        token = item.strip().lower().replace(" ", "")
        multiplier = 1024 if token.endswith("k") else 1024 * 1024 if token.endswith("m") else 1
        number = token[:-1] if token.endswith(("k", "m")) else token
        value = int(number) * multiplier
        if value < 512 or value > 262144:
            raise ValueError(t("context_range_error"))
        values.append(value)
    result = tuple(sorted(set(values)))
    if not result or len(result) > 8:
        raise ValueError(t("context_count_error"))
    return result


def _llm_inference_menu(config, store, profile: dict) -> None:
    print("\n" + t("llm_menu_title"))
    print(t("model_auto_help"))
    client, message = ensure_server(config.ollama_url, auto_install=not is_termux_environment())
    print(message)
    if client is None:
        print(t("ollama_unavailable"))
        return
    installed_names = sorted(str(item.get("name")) for item in client.tags() if item.get("name"))
    if installed_names:
        print(t("installed_models") + ", ".join(installed_names))
    else:
        print(t("no_installed_models"))
    model_override = input(t("model_prompt")).strip() or None
    if model_override and model_override not in installed_names:
        print(t("model_missing", model=model_override))
        if input(t("download_confirm")).strip() != "DOWNLOAD":
            print(t("download_cancelled"))
            return
    context_raw = input(t("context_prompt")).strip()
    try:
        context_sizes = parse_context_sizes(context_raw)
    except ValueError as exc:
        print(t("context_invalid", error=exc))
        context_sizes = (1024, 4096, 8192)
    print(t("mode_desc"))
    mode = input(t("mode_prompt")).strip()
    if mode not in {"", "1", "2", "3"}:
        print(t("mode_invalid"))
        mode = "3"
    if mode == "1":
        mode_name, gpu_offload = "cpu", False
        test_ids = ("ai_cpu", "llm", "long_context", "concurrency")
    elif mode == "2":
        mode_name, gpu_offload = "gpu", True
        test_ids = ("ai_gpu", "llm", "long_context", "concurrency")
    else:
        mode_name, gpu_offload = "cpu-gpu", None
        test_ids = PROFILES["llm"]
    configured = replace(config, llm_context_sizes=context_sizes, llm_gpu_offload=gpu_offload)
    print(t("parameters", contexts=", ".join(str(v) for v in context_sizes), mode=mode_name))
    model = _prepare_ollama(configured, profile["hardware"], model_override=model_override)
    _run_profile(f"llm-{mode_name}", configured, store, profile, model, test_ids)


def _expanded_menu(config, store, profile: dict) -> None:
    while True:
        print("\n" + "=" * 78)
        print(t("extended_title"))
        print("=" * 78)
        print("  " + t("extended_quick"))
        print("  " + t("extended_standard"))
        print("  " + t("extended_llm"))
        print("  " + t("extended_finetune"))
        print("  " + t("extended_rag"))
        print("  " + t("extended_vision"))
        print("  " + t("extended_custom"))
        print("  " + t("extended_export"))
        print("  " + t("back"))
        choice = input(t("choice")).strip().lower()
        if choice == "1":
            _run_profile("quick_diag", config, store, profile)
        elif choice == "2":
            model = _prepare_ollama(config, profile["hardware"], need_embedding=True)
            _run_profile("standard", config, store, profile, model)
        elif choice == "3":
            _llm_inference_menu(config, store, profile)
        elif choice == "4":
            confirm = input(t("finetune_confirm")).strip()
            if confirm == "RUN":
                _run_profile("finetune", config, store, profile)
            else:
                print(t("finetune_cancelled"))
        elif choice == "5":
            model = _prepare_ollama(config, profile["hardware"], need_embedding=True)
            _run_profile("rag", config, store, profile, model)
        elif choice == "6":
            _run_profile("vision", config, store, profile)
        elif choice == "7":
            print(t("available_tests"))
            print("  " + ", ".join(spec.id for spec in TESTS))
            raw = input(t("custom_prompt")).strip()
            if raw:
                requested = tuple(dict.fromkeys(item.strip() for item in raw.split(",") if item.strip()))
                unknown = sorted(set(requested) - {spec.id for spec in TESTS})
                if unknown:
                    print(t("unknown_tests") + ", ".join(unknown))
                else:
                    if "qlora" in requested and input(t("qlora_confirm")).strip() != "RUN":
                        print(t("qlora_cancelled"))
                        continue
                    if "stress" in requested and input(t("stress_confirm")).strip() != "STRESS":
                        print(t("stress_cancelled"))
                        continue
                    if any(test_id in {"ai_cpu", "ai_gpu", "llm", "long_context", "concurrency", "large_model", "embeddings_v2", "rag_semantic", "rag_pipeline"} for test_id in requested):
                        model = _prepare_ollama(config, profile["hardware"], need_embedding=any(test_id in {"embeddings_v2", "rag_semantic", "rag_pipeline"} for test_id in requested))
                    else:
                        model = None
                    _run_profile("custom", config, store, profile, model, requested)
            else:
                model = _prepare_ollama(config, profile["hardware"], need_embedding=True)
                _run_profile("custom-standard", config, store, profile, model, PROFILES["standard"])
        elif choice == "8":
            _export_reports(store, config, profile.get("profile_uuid"))
        elif choice in {"0", "q", "back"}:
            return
        else:
            print(t("unknown_menu"))


def _large_models_menu(config, store, profile) -> None:
    client, message = ensure_server(config.ollama_url, auto_install=not is_termux_environment())
    print(message)
    if client is None:
        print(t("large_models_unavailable"))
        return
    installed = {str(item.get("name")) for item in client.tags() if item.get("name")}
    print("\n" + t("large_models_title"))
    for number, name, size_label, large in LARGE_MODEL_CATALOG:
        marker = " [LOCAL]" if name in installed else " [DOWNLOAD]"
        print(f"  {number}  {name:<20} {size_label}{marker}")
    print("  " + t("other_model"))
    print("  " + t("back"))
    choice = input(t("large_model_choice")).strip()
    if choice == "0":
        return
    selected = None
    needs_warning = False
    for number, name, _, large in LARGE_MODEL_CATALOG:
        if choice == number:
            selected, needs_warning = name, large
            break
    if choice == "7":
        selected = input(t("other_model_tag")).strip()
        needs_warning = True
    if not selected:
        print(t("model_not_selected"))
        return
    if selected not in installed:
        if needs_warning:
            print(t("large_warning"))
            if input(t("download_selected", model=selected)).strip() != "DOWNLOAD":
                print(t("download_cancelled"))
                return
        ok, detail = ensure_model(client, selected)
        print(detail)
        if not ok:
            return
    print(t("large_generation", model=selected))
    _run_profile("large", config, store, profile, selected)


def console_main() -> int:
    config = load_config(ROOT)
    profile = ensure_local_profile(config.data_dir)
    store = ResultStore(config.db_path)
    if is_termux_environment():
        from .termux_cli import termux_console_main
        return termux_console_main(config, profile, store)
    hardware = profile["hardware"]
    print("=" * 78)
    print(f" {t('app_title')} v{__version__} | VIAISCORE {NORMALIZER_VERSION} | LANG={LANG.upper()}")
    print(" " + t("description"))
    print(f"NPU backends: QNN={('yes' if 'QNNExecutionProvider' in hardware.get('onnx_providers', []) else 'no')} | QAI AppBuilder={('yes' if hardware.get('qai_appbuilder_available') else 'no')} | TensorRT={('yes' if hardware.get('tensorrt_available') else 'no')}")
    print("=" * 78)
    print(f"{t('local_profile')}: {profile['profile_uuid']}")
    print(t("os_arch", os=hardware.get("os_family"), arch=hardware.get("architecture"), threads=hardware.get("logical_cpu_count"), ram=((hardware.get("ram_bytes") or 0) / (1024**3))))
    gpu_summary = ", ".join(device.get("name", "GPU") for device in hardware.get("gpu_devices", [])) or hardware.get("gpu_backend") or t("gpu_none")
    memory_label = "shared" if hardware.get("gpu_memory_shared") else "dedicated"
    print(t("gpu", gpu=gpu_summary, memory=((hardware.get("gpu_vram_bytes") or 0) / (1024**3)), memory_type=memory_label))
    print(t("local_notice") + "\n")

    while True:
        print(t("main_menu"))
        print("  " + t("menu_quick"))
        print("  " + t("menu_extended"))
        print("  " + t("menu_large"))
        print("  " + t("menu_stress"))
        print("  " + t("menu_matrix"))
        print("  " + t("menu_history"))
        print("  " + t("menu_submit"))
        print("  " + t("menu_exit"))
        choice = input(t("menu_prompt")).strip().lower()
        if choice in {"", "1"}:
            model = _prepare_ollama(config, hardware)
            _run_profile("quick", config, store, profile, model)
        elif choice == "2":
            _expanded_menu(config, store, profile)
        elif choice == "3":
            _large_models_menu(config, store, profile)
        elif choice == "4":
            confirm = input(t("stress_main_confirm")).strip()
            if confirm == "STRESS":
                _run_profile("stress", config, store, profile)
            else:
                print(t("stress_cancelled"))
        elif choice == "5":
            latest = store.latest_results(profile.get("profile_uuid"))
            if latest:
                print_results_matrix(latest)
                summary = _get_latest_summary(store, profile.get("profile_uuid"))
                if summary:
                    summary.results = []
                    summary.score, summary.coverage, summary.scored_tests = calculate_viaiscore(TESTS, latest.values())
                    print_run_summary(summary, latest)
            else:
                print_results_matrix({})
        elif choice == "6":
            _print_history(store, profile.get("profile_uuid"))
        elif choice == "7":
            _export_latest(store, config, send=True, profile_uuid=profile.get("profile_uuid"))
        elif choice in {"0", "q", "quit", "exit"}:
            print(t("finished"))
            return 0
        else:
            print(t("unknown_menu"))


def main(argv: list[str] | None = None) -> int:
    """Launch the dark GUI by default; use -i/--interactive for the CLI."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if "-i" in arguments or "--interactive" in arguments:
        return console_main()
    from .gui import launch_gui
    return launch_gui(ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
