# Changelog

## 0.5.0 — portable CLI and results sharing

- Fixed CLI menu item 7: it now creates the anonymized archive and, after explicit confirmation, attempts encrypted HTTPS upload.
- Added `.env` loading without a third-party dotenv dependency; OS environment overrides local values.
- Added Linux portable build script installing PyNaCl and producing GUI plus terminal-capable CLI binaries.
- Added a dedicated `main_cli.py` launcher so the CLI executable opens the interactive menu directly without a command-line flag.
- Updated Windows build scripts to include PyNaCl, icon and version metadata when available.
- Added `version_info.txt` for VIAI 0.5.0.


## 0.4.1 — Sage UI and live download progress

- Ollama pull and Hugging Face/tqdm download updates are displayed in a single replaceable status line instead of accumulating in the benchmark log.
- Reworked the desktop palette to sage-grey with restrained yellow-sage highlights.
- Added monochrome line icons to the main action buttons.
- Renamed encrypted upload to voluntary VIAI result sharing and explained what the anonymized archive contains and excludes.
- Added `multiprocessing.freeze_support()` before application imports in the Windows/PyInstaller launcher.
- Added regression coverage for Ollama/Hugging Face progress-line detection and fixed pytest collection of the imported `test_title` helper.

## 0.4.0 — Desktop GUI and automatic full research suite

- Made the dark Tkinter desktop GUI the default launcher; added an interactive console path through `python main.py -i`.
- Added color-coded output, large VIAISCORE/coverage cards, progress state and buttons for benchmark suites, matrix, exports and encrypted upload.
- The GUI automatically starts the complete 26-test Standard Research Suite on launch.
- Added one OK/Cancel confirmation for the remaining resource-intensive tests: LLM throughput, large generation, LoRA, QLoRA, energy, thermal and sustained stress. Accepted tests complete all 33 catalogue entries.
- Kept the same selected Qwen3 model for CPU-only and GPU-offload inference, with measured tokens/second and VRAM offload verification; Ollama unloads the model between comparison arms, CPU requires zero VRAM residency and GPU requires non-zero VRAM residency.
- Improved Ollama installation/output handling for GUI/no-console mode; Linux installation reports privilege requirements instead of opening an invisible sudo password prompt.
- Added automatic fallback from Qwen3 4B to 1.7B or 0.6B if model preparation fails.
- Moved the Python package to the project root so the requested PyInstaller command resolves package imports without `--paths`.
- Added a persistent per-user data location for frozen PyInstaller one-file builds.
- Added GUI translations for EN/RU/DE/FR/ES/PT/IT/ZH/JA/KO.
- Added four inference-specific regression tests for CPU-only/GPU-offload verification; project test suite now contains 51 passing unit tests.

## 0.3.0 — VIAI

- Product/app branding shortened to VIAI; the overall composite score remains VIAISCORE, displayed in VIAI score_points.
- Added automatic UI language detection with English, Russian, German, French, Spanish, Portuguese, Italian, Chinese, Japanese and Korean packs.
- Replaced email/SMTP submission with an authenticated encrypted HTTPS POST to a standalone PHP endpoint.
- Added client-side libsodium sealed-box encryption via PyNaCl, HMAC-SHA256 request authentication, timestamps and one-time nonces.
- Added PHP upload receiver using PDO prepared statements, ZIP/schema validation, rate limiting, replay protection and server-side decryption.
- Added MySQL schema and phpMyAdmin import SQL for submissions, encrypted archive storage, test results, flexible metric definitions/values, score groups, moderation, future aggregation snapshots and chart views.

## 0.2.0 — VIAISCORE

- Added test catalog with CPU, AI CPU, GPU, AI GPU, LLM, RAG, Vision, ONNX/NPU, fine-tuning and telemetry workloads.
- Added automatic Ollama detection, official Windows/Linux installer invocation, local server startup, memory-tier Qwen3 model selection and model pull.

## 0.1.0 — Initial benchmark core

- Added CLI, hardware profiles, SQLite history, reports and privacy-filtered export.


## 0.5.1 — shared client upload and Termux support

- Unified GUI and console submission preparation and upload in `vitalbench/sharing.py`.
- Replaced client HMAC/API-key authentication with sealed-box encryption using only the server public key.
- Added canonical receiver at `/viai/api/upload.php`, server-only private-key/rate-limit configuration, and salted IP-hash hourly rate limiting.
- Kept Windows CLI on the dedicated `main_cli.py` console entry point; added a combined portable Windows package build.
- Added Termux source-install/run scripts for ARM64 (`aarch64`) and ARMv7 (`arm`) and disabled the standard Linux Ollama installer in Termux.
- Stored Termux data under `~/.local/share/VIAI/`.

## 0.5.3 — SQLite save hotfix and Termux AArch64 Edition

- Fixed local SQLite schema migration for legacy and partially upgraded `benchmark_runs` tables. The current store repairs missing score, coverage, count, profile and normalizer columns before saving.
- Added an additional recovery JSON when SQLite cannot save a completed benchmark, preventing the console process from losing all visible results at the end of a run.
- Added a dedicated Android Termux AArch64 menu: Quick, Full, CPU, RAM, Storage, optional Ollama AI/LLM, local results, upload, system information and settings.
- Termux user state now lives under `~/.viai/` with config, SQLite, results, logs, cache, temp and venv.
- Replaced the Termux installer and launcher with POSIX `sh`; added API/ABI/Python/storage checks, Termux packages, optional NumPy/psutil, PyNaCl/libsodium build, runtime verification and a `viai` PATH launcher.
- Added an Ubuntu/Linux source-only packaging script for `VIAI-Termux-AArch64.zip`. It excludes glibc `.so`, `.env`, databases, venvs and Python bytecode.
- Capped Termux CPU multi-process tests to four workers by default to reduce thermal load.
