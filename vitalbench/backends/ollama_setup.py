from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from .ollama import OllamaClient, OllamaError


OFFICIAL_INSTALLERS = {
    "Linux": "https://ollama.com/install.sh",
    "Windows": "https://ollama.com/install.ps1",
}
Progress = Callable[[str], None]


def _emit(callback: Progress | None, message: str) -> None:
    if callback:
        callback(message)
    else:
        print(message, flush=True)


def _find_ollama() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        candidates = [
            local / "Programs" / "Ollama" / "ollama.exe",
            local / "Ollama" / "ollama.exe",
            Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Ollama" / "ollama.exe",
        ]
    else:
        candidates = [
            Path("/usr/local/bin/ollama"), Path("/usr/bin/ollama"),
            Path.home() / ".ollama" / "ollama", Path("/opt/ollama/bin/ollama"),
        ]
    return next((str(path) for path in candidates if path.is_file()), None)


def _run_installer(command: list[str], callback: Progress | None) -> None:
    """Run the official installer without requiring an invisible GUI console."""
    _emit(callback, "Running official Ollama installer; installer output follows.")
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    captured: list[str] = []
    if process.stdout is not None:
        for line in process.stdout:
            line = line.rstrip()
            if line:
                captured.append(line)
                _emit(callback, line)
    return_code = process.wait()
    if return_code != 0:
        tail = "\n".join(captured[-12:])
        raise RuntimeError(f"Ollama installer exited with code {return_code}. {tail}")


def install_ollama(progress: Progress | None = None) -> str:
    """Download and run the current official installer for Windows or Linux."""
    system = "Windows" if os.name == "nt" else "Linux" if sys.platform.startswith("linux") else "Unsupported"
    url = OFFICIAL_INSTALLERS.get(system)
    if not url:
        raise RuntimeError(f"Automatic Ollama installation is not configured for {system}.")

    # The Linux installer may need sudo. Do not start an invisible password prompt
    # from a GUI/no-console process. It may proceed if this session already has
    # cached sudo authorization or is running as root.
    if system == "Linux" and hasattr(os, "geteuid") and os.geteuid() != 0:
        sudo = shutil.which("sudo")
        if not sudo:
            raise RuntimeError("Ollama installation on Linux needs root privileges. Run `sudo -v` once in a terminal, then restart VIAI, or install Ollama manually.")
        check = subprocess.run([sudo, "-n", "true"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if check.returncode != 0:
            raise RuntimeError("Linux needs administrator permission to install Ollama. Run `sudo -v` in a terminal first, then restart VIAI. No password prompt can be shown by the no-console GUI.")

    suffix = ".ps1" if system == "Windows" else ".sh"
    with tempfile.TemporaryDirectory(prefix="viai-ollama-") as temp:
        installer = Path(temp) / f"ollama-install{suffix}"
        request = urllib.request.Request(url, headers={"User-Agent": "VIAI-Benchmark/0.4"})
        _emit(progress, f"Downloading official Ollama installer: {url}")
        with urllib.request.urlopen(request, timeout=90) as response:
            content = response.read(8 * 1024 * 1024 + 1)
        if len(content) > 8 * 1024 * 1024:
            raise RuntimeError("The installer script exceeded the expected size limit.")
        if not content:
            raise RuntimeError("The official installer download was empty.")
        installer.write_bytes(content)
        if system == "Windows":
            powershell = shutil.which("powershell") or shutil.which("pwsh")
            if not powershell:
                raise RuntimeError("PowerShell was not found. Install Ollama from https://ollama.com/download/windows.")
            command = [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(installer)]
        else:
            bash = shutil.which("bash")
            if not bash:
                raise RuntimeError("bash was not found; install Ollama from https://ollama.com/download/linux.")
            command = [bash, str(installer)]
        _run_installer(command, progress)

    executable = _find_ollama()
    if not executable:
        raise RuntimeError("Installer finished, but the Ollama executable was not found. Restart VIAI or install Ollama manually.")
    return executable


def _start_server(executable: str, base_url: str = "http://127.0.0.1:11434") -> None:
    parsed = urlparse(base_url)
    bind_host = parsed.hostname or "127.0.0.1"
    bind_port = parsed.port or (443 if parsed.scheme == "https" else 80 if parsed.scheme == "http" else 11434)
    environment = os.environ.copy()
    environment["OLLAMA_HOST"] = f"{bind_host}:{bind_port}"
    kwargs: dict = {
        "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL, "env": environment,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([executable, "serve"], **kwargs)
    except OSError:
        # An already-running tray/service may own the endpoint.
        pass


def ensure_server(
    base_url: str,
    auto_install: bool = True,
    progress: Progress | None = None,
) -> tuple[OllamaClient | None, str]:
    client = OllamaClient(base_url, timeout=5)
    try:
        client.tags()
        return client, "Ollama server already available."
    except OllamaError:
        pass

    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    is_loopback = host in {"localhost", "127.0.0.1", "::1"}
    if not is_loopback:
        return None, f"Configured remote Ollama endpoint is unavailable: {base_url}. VIAI will not install a local server for a remote URL."

    executable = _find_ollama()
    if not executable and auto_install:
        try:
            executable = install_ollama(progress=progress)
        except Exception as exc:
            return None, f"Automatic Ollama installation failed: {type(exc).__name__}: {exc}"
    if not executable:
        prefix = os.environ.get("PREFIX", "")
        is_termux = bool(os.environ.get("TERMUX_VERSION") or "/com.termux/" in prefix or prefix.endswith("/com.termux/files/usr"))
        if is_termux:
            return None, "Ollama is not installed in Termux. VIAI does not run the standard Linux installer on Android. Install an Android-compatible Ollama runtime separately or set VIAI_OLLAMA_URL to an available LAN/remote endpoint; non-LLM tests remain available."
        return None, "Ollama executable not found. Install from https://ollama.com/download."

    _emit(progress, "Starting local Ollama server...")
    _start_server(executable, base_url)
    for attempt in range(60):
        try:
            client.tags()
            return client, "Ollama local server started and API is responding."
        except OllamaError:
            if attempt in {9, 29, 49}:
                _emit(progress, f"Waiting for Ollama API ({attempt + 1}/60)...")
            time.sleep(1)
    return None, "Ollama executable was found, but its local API did not start on the configured address."


def choose_default_model(
    ram_bytes: int | None, gpu_vram_bytes: int | None = None, ram_available_bytes: int | None = None
) -> str:
    """Select 4B when safe; fall back to 1.7B or 0.6B on constrained systems."""
    total_ram = (ram_bytes or 0) / (1024**3)
    available_ram = (ram_available_bytes if ram_available_bytes is not None else ram_bytes or 0) / (1024**3)
    vram = (gpu_vram_bytes or 0) / (1024**3)
    headroom = available_ram + vram * 0.75
    # Qwen3 4B Q4 is ~2.5 GiB on disk but needs extra memory for runtime/KV cache.
    if headroom >= 7.0 or (total_ram >= 16.0 and headroom >= 5.5):
        return "qwen3:4b"
    if headroom >= 3.5:
        return "qwen3:1.7b"
    return "qwen3:0.6b"


def ensure_model(
    client: OllamaClient,
    model: str,
    progress: bool = True,
    progress_callback: Progress | None = None,
) -> tuple[bool, str]:
    try:
        names = {str(m.get("name")) for m in client.tags() if m.get("name")}
        if model in names:
            return True, f"Model already installed: {model}"
        _emit(progress_callback, f"Model {model} is missing; automatic download is starting.")
        client.pull(model, progress_callback if progress_callback else ((lambda line: _emit(None, line)) if progress else None))
        names = {str(m.get("name")) for m in client.tags() if m.get("name")}
        return model in names, f"Model downloaded: {model}" if model in names else f"Model did not appear in local Ollama registry after download: {model}"
    except Exception as exc:
        return False, f"Could not download model {model}: {type(exc).__name__}: {exc}"
