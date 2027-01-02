# VIAI — Universal AI Hardware Benchmark

**Version 0.5.3.** VIAI is a cross-platform desktop benchmark for CPU, AI CPU, GPU, AI GPU, memory, storage, local LLM inference, embeddings, RAG, Vision, ONNX/NPU accelerators, fine-tuning, power, temperature and sustained load.

The product name is **VIAI**. The overall benchmark index is **VIAISCORE**. The repository contains generic defaults only; no private hardware inventory, local endpoints, hostnames, usernames, credentials or per-device configuration is included.

## Quick start — GUI is the default

**Windows**

```powershell
python main.py
```

**Linux**

```bash
python3 main.py
```

The application opens a dark graphical interface with run buttons and a color-highlighted output window. On first launch VIAI automatically starts the complete available **Standard Research Suite (26 tests)**. When it finishes, a single **OK / Cancel** dialog offers the remaining resource-intensive tests, which complete the 33-test catalogue when accepted. Those additional tests include ordinary LLM throughput, up to 1,024-token generation, LoRA/QLoRA, power/thermal probes and a 60-second stress run. Cancel leaves them marked as not run (`—`).

The GUI buttons can rerun Quick diagnostics, the Standard suite, CPU-vs-GPU LLM inference, fine-tuning, stress/thermal/energy, long generation, the full result matrix, report export and encrypted sharing. Fine-tuning, stress, large-model downloads and uploads are always protected by **OK / Cancel** confirmation.

The first run can take time: Ollama and models are downloaded automatically where needed. No cloud model endpoint or API key is used for local inference.

## Interactive console

Use `-i` only when a console is available:

```bash
python main.py -i  # or: python main_cli.py
```

The dedicated console launcher is `main_cli.py`; it opens the interactive menu directly. The GUI executable is separate and does not have a terminal.

## Automatic Ollama setup and Qwen3

At startup VIAI checks `http://127.0.0.1:11434`, installs Ollama from the official platform installer if it is missing, starts the local server, then selects and downloads a model if necessary:

- `qwen3:4b` — preferred canonical benchmark model when memory headroom is sufficient.
- `qwen3:1.7b` — automatic fallback for constrained systems.
- `qwen3:0.6b` — fallback for very limited memory.

The same selected model is used for AI CPU (`num_gpu=0`) and AI GPU (maximum Ollama GPU layer offload). Results include generated tokens, **tokens/second**, latency, selected model and GPU memory utilization. AI GPU is only marked `PASS` if Ollama reports that model memory was actually placed in VRAM; a CPU fallback is never presented as a GPU result.

For RAG, the application downloads `qwen3-embedding:0.6b`. The actual tags and their current model sizes are listed in the [Ollama Qwen3 library](https://ollama.com/library/qwen3) and [Qwen3 embedding library](https://ollama.com/library/qwen3-embedding).

Official Ollama installers:

- Linux: `curl -fsSL https://ollama.com/install.sh | sh`
- Windows PowerShell: `irm https://ollama.com/install.ps1 | iex`

VIAI downloads the official script over HTTPS and runs it automatically. The Linux installer needs administrator permission. Since the default executable has no console, run `sudo -v` once in a terminal before launching VIAI when sudo authorization is not already cached. VIAI will not open a hidden password prompt. A remote `VIAI_OLLAMA_URL` is never replaced with a local install.

Sources: [Ollama download/install](https://ollama.com/download), [Linux install documentation](https://docs.ollama.com/linux), [Qwen3 model tags](https://ollama.com/library/qwen3/tags).

## PyInstaller — one-file GUI build

The project uses a top-level `vitalbench/` package so the requested command can resolve imports without extra `--paths` parameters. Install the packager and build:

```bash
python -m pip install pyinstaller
pyinstaller --onefile --noconsole --clean --name="VIAI" main.py
```

The GUI uses Python's built-in Tkinter. The executable stores persistent user data outside PyInstaller's temporary extraction folder:

- Windows: `%LOCALAPPDATA%\VIAI\data` and `%LOCALAPPDATA%\VIAI\exports`.
- Linux: `$XDG_DATA_HOME/VIAI` (normally `~/.local/share/VIAI`) and its `exports` subdirectory.

For a standalone console executable, use the dedicated CLI entry point, not `main.py`:

- Windows: run `build_console_windows.bat`; output is `dist\VIAI-CLI.exe`. Run `build_windows_release.bat` to package both `VIAI.exe` and `VIAI-CLI.exe` together.
- Linux: run `bash build_portable_linux.sh`; output is `dist/VIAI-portable-linux/VIAI-CLI`.

Both builds use `main_cli.py` with `--console`. This launches the interactive menu in the terminal and does not open the GUI. The GUI remains a separate `VIAI` executable built from `main.py` with `--noconsole`.

Optional accelerator libraries are only included in the executable if they are installed in the build environment and PyInstaller detects them. PyTorch/torchvision and CUDA wheels must match the target Python, operating system, driver and accelerator; VIAI intentionally does not blindly pip-install a CUDA stack into end-user machines.

## Automatic test coverage

The test catalogue contains **33 tests**. The Standard Research Suite automatically attempts 26 of them. The 7 additional tests are started together only after the resource-intensive OK/Cancel confirmation. Unsupported or unavailable tests are reported as `SKIP` with a reason; the software does not fabricate measurements.

| Area | Workloads |
|---|---|
| CPU | Single-core integer; multi-core parallel scaling |
| AI CPU | FP32 GEMM; INT8 × INT8 → INT32 GEMM; Qwen3 CPU-only generation |
| RAM | Sequential copy bandwidth; random access |
| Storage | Sequential write/read + fsync; mixed random 4K I/O |
| GPU / AI GPU | FP32, FP16, BF16 GEMM; device memory copy; multi-GPU; Qwen3 inference with VRAM verification |
| LLM | Decode throughput, tokens/second, 1K/4K/8K context sweep, concurrency, 1,024-token generation |
| RAG | Real Qwen3 embeddings, vector retrieval, Recall@1/@5, MRR and retrieve+generate exact match |
| Vision | Pretrained MobileNetV3-Small, ResNet50, EfficientNet-B0 and SSDLite320 |
| Accelerators | ONNX Runtime provider checks, QNN/OpenVINO NPU checks; CPU fallback is never called NPU |
| Fine-tuning | Synthetic frozen-base LoRA adapter microbenchmark; optional actual 4-bit NF4 QLoRA |
| System telemetry | RAPL/NVIDIA power; temperatures; 60-second sustained CPU stress |

### AI CPU vs AI GPU comparison

Both tests use the same selected Qwen3 model and prompt. Before each arm VIAI asks Ollama to unload the model, then loads it with the requested mode: AI CPU sends `num_gpu=0` and requires zero reported VRAM; AI GPU requests maximum layer offload and requires non-zero reported VRAM. A mode that cannot be verified is `SKIP`, not a guessed score. Reports contain model tag, output tokens, decode tokens/second, elapsed latency, VRAM and offload percentage. If the machine cannot load the canonical `qwen3:4b`, VIAI may use 1.7B or 0.6B; these measured values remain visible, but are excluded from the canonical 4B VIAISCORE lane so models of different sizes are not compared as though they were identical.

### Resource-intensive tests

- **LoRA** trains a low-rank adapter over a synthetic frozen linear base model.
- **QLoRA** performs a real tiny Qwen3-0.6B 4-bit NF4 + PEFT run; it requires compatible CUDA PyTorch, Transformers, PEFT, Accelerate and bitsandbytes. The model may download from Hugging Face after the user confirms the heavy test suite.
- **Large generation** requests up to 1,024 generated tokens and may take a long time on CPU-only systems.
- **Stress** runs a sustained 60-second CPU workload and is excluded from VIAISCORE.

## Result statuses and VIAISCORE

The full table shows all registered tests and each test's latest known result for this local hardware profile:

- `PASS` — executed and produced a valid measurement.
- `FAIL` — execution error.
- `SKIP` — attempted, but required hardware, runtime, driver, sensor, model or library was unavailable.
- `—` — not run (including when the user declines the optional high-load suite).
- `N/C` — a result exists but is not yet calibrated for the composite index.

VIAISCORE is a relative weighted geometric index, not a physical unit. A reference baseline equals 100 VIAI score_points. Throughput-like values normalize as result/baseline; latency-like values normalize as baseline/result. Missing tests are excluded rather than counted as zero. The normalizer version is stored with each run. Only matching test versions and canonical model lanes should be compared.

The `viaiscore-v2` normalizer uses fixed baselines and bounded ratios; test weights, baselines and group membership are declared in `vitalbench/registry.py`, with the formula in `vitalbench/scoring.py`.

## Optional dependencies

VIAI starts with the Python standard library. The following packages enable additional tests:

```bash
python -m pip install numpy psutil
python -m pip install torch torchvision
python -m pip install onnx onnxruntime
```

For actual QLoRA, install versions compatible with the local CUDA/PyTorch stack:

```bash
python -m pip install transformers peft accelerate bitsandbytes
```

Do not install an arbitrary CUDA wheel. If a compatible backend is missing, its tests are displayed as `SKIP`; other tests continue.

## Reports, privacy and encrypted upload

Local exports include JSON, CSV, Markdown and SVG charts. The PHP/MySQL server receiver remains available under `server/`; it is not required for local testing. Upload requires an explicit confirmation.

The anonymized payload excludes hostname, username, IP/MAC addresses, serial numbers, local paths, prompts, model output text, logs, datasets, API keys, passwords, tokens and private configuration. The encrypted original archive is stored as ciphertext on the server; parsed numeric metric data is stored separately for future charting. New submissions are published automatically after the server validates the archive and fields (`auto_approve_uploads=true`, the default). The public site includes an English presentation landing page, searchable systems, detailed per-system profiles and side-by-side comparison. See [server/README-PUBLIC-RESULTS-RU.md](server/README-PUBLIC-RESULTS-RU.md) for deployment.

## Development checks

```bash
python -m compileall -q vitalbench main.py tests
python -m unittest discover -s tests -v
```

The source validation suite includes checks for the shared uploader, CLI routing, Windows/Linux console build targets, Termux configuration and the benchmark scoring pipeline. A separate Tkinter smoke test checks that the dark desktop window is constructed. An actual one-file build must be run on the target operating system with PyInstaller installed; the repository includes `build_windows.bat` for the GUI, `build_console_windows.bat` for a console build and `build_windows_release.bat` for both Windows executables.

Python 3.10+ recommended. The source and test suite do not contain per-device configurations or preconfigured credentials.


## Version 0.4.1 — desktop UI refresh

- Download progress from Ollama and Hugging Face is shown in one live status line instead of filling the output log with repeated updates.
- The GUI uses a restrained sage-grey palette with brighter yellow-sage highlights and monochrome line icons.
- The encrypted upload action is presented as voluntary result sharing, with a clearer explanation of the anonymized payload and encryption.
- The Windows launcher calls `multiprocessing.freeze_support()` before importing the application package for PyInstaller compatibility.


## Version 0.5.0 — portable CLI and encrypted sharing

- The CLI menu's result-sharing action now invokes the encrypted upload flow (previously it only created the local ZIP).
- Added local `.env` loading for portable deployments; real process environment variables take precedence.
- Added `build_portable_linux.sh`, which installs the optional PyNaCl upload dependency and builds both GUI and console executables.
- Windows build scripts install the upload dependency and use `assets\logo.ico` plus `version_info.txt` when present.
- Added Windows executable version metadata for 0.5.0.

Linux portable build: `bash build_portable_linux.sh`. CLI: `./dist/VIAI-portable-linux/VIAI-CLI` (opens the interactive menu directly).


## VIAI 0.5.1 — shared upload and Termux support

GUI and CLI now use the same submission preparation and HTTPS upload service. The client creates the allowlisted anonymized ZIP, encrypts it with a libsodium sealed box and the server's **public key**, and sends it to `https://vitalinvent.com/viai/api/upload.php`. The client no longer needs an API key ID, HMAC secret, temporary upload token or server private key. When `VIAI_UPLOAD_PUBLIC_KEY` is not configured, both GUI and CLI can still create a local anonymized archive but do not claim it was uploaded.

The Windows console build is explicitly `main_cli.py` + PyInstaller `--console`; do not build `main.py` as `VIAI-CLI`, because that launcher is GUI-first. Linux GUI and CLI are separate artifacts as well.

### Termux (Android AArch64)

VIAI 0.5.3 includes a separate source-only Android AArch64 bundle. Termux is not a regular glibc Linux target, so no Ubuntu PyInstaller binary or Linux `.so` is used. Build the ZIP on Ubuntu/Linux x86_64 with `sh termux/package_source.sh`, extract it inside Termux, then run `sh install.sh` and `sh run.sh`. The mobile menu contains Quick/Full, CPU, RAM, Storage, optional Ollama AI/LLM, local results, upload, system information and settings. The installer uses Android/Bionic packages and stores user data under `~/.viai/`.

See [Termux installation](termux/README-TERMUX-RU.md) for setup and limitations. This bundle targets ARM64 only; it does not include ARMv7 wheels.

## Public results page

The standalone public site is provided in `server/public/viai/`: `index.php` is the English presentation landing page, `results.php` lists searchable systems, `system.php` shows the full hardware/test profile and scoring inputs, and `compare.php` compares up to four systems in a wide metric matrix. Image placeholders `assets/images/viai_001.jpg` through `viai_010.jpg` can be replaced with custom artwork without changing page code. Only validated and public submissions are displayed. Deployment instructions: `server/README-PUBLIC-RESULTS-RU.md`. Link to the public pages from Joomla; do not paste PHP into an article.


## VIAI 0.5.2 — automatic publishing and public results explorer

- Added automatic approval/publication after successful server-side archive and schema validation; configurable with `auto_approve_uploads`.
- Added an English landing page, searchable public systems, detailed result profiles and four-system comparison.
- Added numbered image placeholders `viai_001.jpg` through `viai_010.jpg` for later replacement with project artwork.
- Expanded the anonymized metric schema to preserve safe future numeric/text/nested parameters and measurement notes.
- Added baseline, normalization direction, normalized ratio, weight and per-test contribution details to each published profile.
- Added English per-metric descriptions and striped, borderless detail tables; comparison starts with system hardware properties.
- Removed the legacy score nickname from application code, UI, schema-facing fields and documentation; normalized names are `VIAISCORE`, `viaiscore` and `score_points`.
- Added a data-preserving server upgrade script for the historical per-test score column.


## VIAI 0.5.3 — SQLite hotfix and Android Termux

If an older Windows/Linux CLI executable ends with an SQLite error mentioning a missing score column, rebuild the CLI from this source: PyInstaller executables contain frozen Python code and are not updated by copying `.py` files beside them. Remove the old `build/` and `dist/` output before rebuilding. The current storage layer migrates older local databases and validates the active schema before saving.

### Termux AArch64 (Android)

A source-only Android ARM64 bundle can be built on Ubuntu/Linux x86_64:

```sh
sh termux/package_source.sh
```

This creates `dist/VIAI-Termux-AArch64.zip`. Extract it in Termux, then run `sh install.sh` and `sh run.sh`. Termux uses Python on Android/Bionic; do not use Ubuntu PyInstaller executables or glibc `.so` files on Android. See `termux/README-TERMUX-RU.md` for setup, local data layout and optional Ollama/upload configuration.
