from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .backends.ollama_setup import ensure_model, ensure_server
from .config import AppConfig
from .console import print_results_matrix, print_run_summary
from .hardware import detect_hardware
from .registry import TESTS
from .scoring import NORMALIZER_VERSION, calculate_viaiscore
from .storage import ResultStore

LOGGER = logging.getLogger("viai.termux")

QUICK_TESTS = ("cpu", "cpu_multi", "memory", "storage")
FULL_TESTS = (
    "cpu", "cpu_multi", "ai_cpu_gemm", "ai_cpu_int8",
    "memory", "memory_random", "storage", "storage_random", "gpu",
)
CPU_TESTS = ("cpu", "cpu_multi", "ai_cpu_gemm", "ai_cpu_int8")
RAM_TESTS = ("memory", "memory_random")
STORAGE_TESTS = ("storage", "storage_random")


def _getprop(name: str) -> str:
    try:
        getprop = shutil.which("getprop") or "/system/bin/getprop"
        result = subprocess.run(
            [getprop, name], capture_output=True, text=True, timeout=2, check=False
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _configure_logging() -> Path:
    log_dir = Path.home() / ".viai" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "viai.log"
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            handlers=[logging.FileHandler(log_path, encoding="utf-8")],
        )
    return log_path


def _bytes(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "unknown"
    if number < 0:
        return "unknown"
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    for unit in units:
        if number < 1024 or unit == units[-1]:
            return f"{number:.1f} {unit}"
        number /= 1024
    return "unknown"


def _show_system_info(config: AppConfig, hardware: dict) -> None:
    try:
        storage = shutil.disk_usage(Path.home())
        storage_free = _bytes(storage.free)
        storage_total = _bytes(storage.total)
    except OSError:
        storage_free = storage_total = "unknown"
    android_release = _getprop("ro.build.version.release") or "unknown"
    android_sdk = _getprop("ro.build.version.sdk") or "unknown"
    soc = _getprop("ro.soc.model") or _getprop("ro.hardware") or "unknown"
    print("\n=== ANDROID / TERMUX SYSTEM ===")
    print(f"Android:       {android_release} (API {android_sdk})")
    print(f"Termux:        {os.environ.get('TERMUX_VERSION', 'detected')}")
    print(f"CPU:           {hardware.get('cpu_model') or soc}")
    print(f"Architecture:  {platform.machine()}")
    print(f"Logical CPUs:  {hardware.get('logical_cpu_count') or os.cpu_count() or 1}")
    print(f"RAM total:     {_bytes(hardware.get('ram_bytes'))}")
    print(f"RAM available: {_bytes(hardware.get('ram_available_bytes'))}")
    print(f"Storage free:  {storage_free} / {storage_total}")
    print(f"PyTorch:       {'available' if hardware.get('torch_available') else 'not installed'}")
    print(f"Ollama URL:    {config.ollama_url}")
    print(f"VIAISCORE:     {NORMALIZER_VERSION}")
    print(f"Data folder:   {Path.home() / '.viai'}")
    print(f"Upload key:    {'configured' if config.upload_public_key else 'not configured'}")


def _save_settings(config: AppConfig) -> None:
    path = Path.home() / ".viai" / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, json.JSONDecodeError):
        print(f"Не удалось прочитать {path}; файл не изменён.")
        return
    data.setdefault("ollama", {})
    data.setdefault("upload", {})
    data.setdefault("benchmark", {})
    while True:
        print("\n=== SETTINGS ===")
        print(f"1. Ollama URL       [{data['ollama'].get('url', config.ollama_url)}]")
        print(f"2. Default LLM      [{data['ollama'].get('model') or 'automatic / not set'}]")
        print(f"3. Embedding model  [{data['ollama'].get('embedding_model', config.embedding_model)}]")
        print(f"4. Upload public key [{'configured' if data['upload'].get('public_key') or config.upload_public_key else 'not set'}]")
        print("5. Upload endpoint  [show / edit]")
        print("0. Back")
        choice = input("Select: ").strip()
        if choice == "0":
            return
        if choice == "1":
            value = input("Ollama URL (blank = unchanged): ").strip()
            if value:
                data["ollama"]["url"] = value.rstrip("/")
        elif choice == "2":
            value = input("Model tag (blank = automatic): ").strip()
            data["ollama"]["model"] = value
        elif choice == "3":
            value = input("Embedding model (blank = unchanged): ").strip()
            if value:
                data["ollama"]["embedding_model"] = value
        elif choice == "4":
            value = input("Server PUBLIC key (blank = unchanged): ").strip()
            if value:
                data["upload"]["public_key"] = value
        elif choice == "5":
            current = data["upload"].get("url", config.upload_url or "")
            print(f"Current endpoint: {current}")
            value = input("New endpoint (blank = unchanged): ").strip()
            if value:
                data["upload"]["url"] = value
        else:
            print("Неизвестный пункт меню.")
            continue
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temp.replace(path)
        try:
            path.chmod(0o600)
        except OSError:
            pass
        print(f"Настройки сохранены: {path}. Изменения применятся при следующем запуске VIAI.")


def _termux_choose_model(client, configured_model: str | None, default_model: str) -> str | None:
    try:
        installed = sorted(str(item.get("name")) for item in client.tags() if item.get("name"))
    except Exception as exc:
        print(f"Не удалось прочитать список моделей Ollama: {type(exc).__name__}: {exc}")
        return None
    if installed:
        print("Installed models:")
        for name in installed:
            print(f"  - {name}")
    else:
        print("В Ollama пока нет установленных моделей.")
    initial = configured_model or (installed[0] if installed else default_model)
    selected = input(f"Model tag [{initial}]: ").strip() or initial
    if selected not in installed:
        print(f"Модель {selected} отсутствует на сервере Ollama.")
        if input("Скачать модель сейчас? Введите DOWNLOAD для подтверждения: ").strip() != "DOWNLOAD":
            return None
        ok, detail = ensure_model(client, selected)
        print(detail)
        if not ok:
            return None
    return selected


def _ai_menu(config: AppConfig, store: ResultStore, profile: dict) -> None:
    from .app import _run_profile

    client, message = ensure_server(config.ollama_url, auto_install=False)
    print(message)
    if client is None:
        print("AI/LLM тесты пропущены. Укажите совместимый Ollama endpoint в ~/.viai/config.json.")
        return
    while True:
        print("\n=== AI / LLM TESTS ===")
        print("1. LLM inference CPU + GPU offload")
        print("2. Embeddings throughput")
        print("3. RAG retrieval + end-to-end pipeline")
        print("0. Back")
        choice = input("Select: ").strip()
        if choice == "0":
            return
        if choice == "1":
            model = _termux_choose_model(client, config.ollama_model, "qwen3:0.6b")
            if model:
                _run_profile("termux-llm", config, store, profile, model, ("ai_cpu", "ai_gpu"))
        elif choice in {"2", "3"}:
            embedding_model = config.embedding_model or "qwen3-embedding:0.6b"
            try:
                installed = {str(item.get("name")) for item in client.tags() if item.get("name")}
            except Exception as exc:
                print(f"Не удалось проверить модели: {type(exc).__name__}: {exc}")
                continue
            if embedding_model not in installed:
                print(f"Embedding model {embedding_model} отсутствует на Ollama endpoint.")
                if input("Скачать модель? Введите DOWNLOAD: ").strip() != "DOWNLOAD":
                    continue
                ok, detail = ensure_model(client, embedding_model, progress=True)
                print(detail)
                if not ok:
                    continue
            if choice == "2":
                _run_profile("termux-embeddings", config, store, profile, None, ("embeddings_v2",))
            else:
                model = _termux_choose_model(client, config.ollama_model, "qwen3:0.6b")
                if model:
                    _run_profile("termux-rag", config, store, profile, model,
                                  ("embeddings_v2", "rag_semantic", "rag_pipeline"))
        else:
            print("Неизвестный пункт меню.")


def _show_last_results(store: ResultStore, profile_uuid: str) -> None:
    latest = store.latest_results(profile_uuid)
    if not latest:
        print("Локальные результаты пока отсутствуют.")
        return
    print_results_matrix(latest)
    run = store.latest_run(profile_uuid)
    if run:
        score, coverage, count = calculate_viaiscore(TESTS, latest.values())
        from .models import RunSummary
        summary = RunSummary(
            run_id=run["run_id"], created_at=run["created_at"], profile=run["profile"],
            score=score, coverage=coverage, scored_tests=count,
        )
        print_run_summary(summary, latest)
    print("\nПоследние запуски:")
    for item in store.recent_runs(limit=10, profile_uuid=profile_uuid):
        value = f"{item['score']:.2f}" if item.get("score") is not None else "—"
        print(f"  {item['created_at'][:19]} | {item['profile']:<18} | VIAISCORE {value}")


def termux_console_main(config: AppConfig, profile: dict, store: ResultStore) -> int:
    from .app import _export_latest, _run_profile

    log_path = _configure_logging()
    hardware = profile.get("hardware") or detect_hardware()
    _show_system_info(config, hardware)
    print(r"""
 __   _____ ___   ___
 \ \ / /_ _/ __| / __|
  \ V / | |\__ \ \__ \
   \_/ |___|___/ |___/
 Local AI Hardware Benchmark
 Android Termux / AArch64
""")
    print(f"VIAI {__import__('vitalbench').__version__} | VIAISCORE {NORMALIZER_VERSION}")
    print(f"Логи: {log_path}")
    print("Результаты хранятся локально. GPU/PyTorch тесты без совместимого runtime получают SKIP.")

    while True:
        print("\n========== VIAI TERMUX MENU ==========")
        print("1. Quick Benchmark")
        print("2. Full Benchmark (CPU / RAM / Storage / detected GPU)")
        print("3. CPU Tests")
        print("4. RAM Tests")
        print("5. Storage Tests")
        print("6. AI / LLM Tests (optional Ollama endpoint)")
        print("7. View Last Results")
        print("8. Upload Results")
        print("9. System Information")
        print("10. Settings")
        print("0. Exit")
        choice = input("Select: ").strip().lower()
        try:
            if choice == "1":
                _run_profile("termux-quick", config, store, profile, None, QUICK_TESTS)
            elif choice == "2":
                print("Full Benchmark runs multiple CPU/RAM/Storage workloads and may heat the phone.")
                if input("Type RUN to continue: ").strip() == "RUN":
                    _run_profile("termux-full", config, store, profile, None, FULL_TESTS)
                else:
                    print("Full Benchmark cancelled.")
            elif choice == "3":
                _run_profile("termux-cpu", config, store, profile, None, CPU_TESTS)
            elif choice == "4":
                _run_profile("termux-ram", config, store, profile, None, RAM_TESTS)
            elif choice == "5":
                _run_profile("termux-storage", config, store, profile, None, STORAGE_TESTS)
            elif choice == "6":
                _ai_menu(config, store, profile)
            elif choice == "7":
                _show_last_results(store, profile.get("profile_uuid", ""))
            elif choice == "8":
                _export_latest(store, config, send=True, profile_uuid=profile.get("profile_uuid"))
            elif choice == "9":
                _show_system_info(config, hardware)
            elif choice == "10":
                _save_settings(config)
            elif choice in {"0", "q", "quit", "exit"}:
                print("VIAI Termux finished.")
                return 0
            else:
                print("Неизвестный пункт меню.")
        except KeyboardInterrupt:
            print("\nОперация остановлена пользователем. Локальные ранее сохранённые результаты не изменены.")
        except Exception as exc:
            LOGGER.exception("Termux menu action failed")
            print(f"ОШИБКА: {type(exc).__name__}: {exc}")
            print(f"Подробности записаны в {log_path}")
