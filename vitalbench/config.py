from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import os


@dataclass(frozen=True)
class AppConfig:
    data_dir: Path
    db_path: Path
    ollama_url: str
    ollama_model: str | None
    embedding_model: str | None = "qwen3-embedding:0.6b"
    cpu_seconds: float = 0.75
    memory_mib: int = 128
    storage_mib: int = 64
    gpu_matrix_size: int = 1024
    gpu_iterations: int = 10
    rag_documents: int = 500
    rag_dimensions: int = 128
    llm_context_sizes: tuple[int, ...] = (1024, 4096, 8192)
    llm_gpu_offload: bool | None = None
    anonymized_export_dir: Path | None = None
    upload_url: str | None = None
    upload_public_key: str | None = None
    public_results_url: str | None = None



def _load_local_env(root: Path) -> None:
    """Load simple KEY=VALUE settings from a private project-local .env file.

    Existing process environment always wins. No external dotenv dependency is
    required, which keeps portable builds self-contained.
    """
    env_file = root / ".env"
    if not env_file.is_file():
        return
    try:
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key.replace("_", "A").isalnum():
                os.environ.setdefault(key, value)
    except OSError:
        # Configuration remains usable through normal environment variables.
        return


def is_termux_environment() -> bool:
    """Return True only for the Termux Android userspace."""
    prefix = os.environ.get("PREFIX", "")
    return bool(os.environ.get("TERMUX_VERSION") or "/com.termux/" in prefix or prefix.endswith("/com.termux/files/usr"))


def _termux_user_config(home: Path) -> dict:
    """Read ~/.viai/config.json, creating defaults without overwriting user settings."""
    config_dir = home / ".viai"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_path = config_dir / "config.json"
    defaults = {
        "ollama": {
            "url": "http://127.0.0.1:11434",
            "model": "",
            "embedding_model": "qwen3-embedding:0.6b",
        },
        "upload": {
            "url": "https://vitalinvent.com/viai/api/upload.php",
            "public_key": "",
        },
        "benchmark": {
            "cpu_seconds": 0.75,
            "memory_mib": 64,
            "storage_mib": 32,
        },
    }
    if not config_path.exists():
        config_path.write_text(json.dumps(defaults, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        try:
            config_path.chmod(0o600)
        except OSError:
            pass
        return defaults
    try:
        loaded = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("Termux config.json must contain a JSON object")
        # Merge only known sections while preserving all user-defined future keys.
        merged = dict(defaults)
        for section, values in loaded.items():
            if isinstance(values, dict) and isinstance(merged.get(section), dict):
                merged[section] = {**merged[section], **values}
            else:
                merged[section] = values
        return merged
    except (OSError, json.JSONDecodeError, ValueError):
        # Do not overwrite a malformed user file; defaults keep the app usable.
        return defaults


def load_config(root: Path) -> AppConfig:
    _load_local_env(root)
    """Load portable defaults and optional per-user settings."""
    defaults_path = root / "configs" / "defaults.json"
    raw = json.loads(defaults_path.read_text(encoding="utf-8")) if defaults_path.exists() else {}
    termux = is_termux_environment()
    termux_home = Path.home() / ".viai"
    termux_settings = _termux_user_config(Path.home()) if termux else {}
    settings_ollama = termux_settings.get("ollama", {}) if isinstance(termux_settings.get("ollama"), dict) else {}
    settings_upload = termux_settings.get("upload", {}) if isinstance(termux_settings.get("upload"), dict) else {}
    settings_benchmark = termux_settings.get("benchmark", {}) if isinstance(termux_settings.get("benchmark"), dict) else {}

    frozen = bool(getattr(__import__("sys"), "frozen", False))
    if termux:
        user_root = termux_home
    elif frozen and os.name == "nt":
        user_root = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "VIAI"
    elif frozen:
        user_root = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "VIAI"
    else:
        user_root = root

    data_dir = Path(os.environ.get("VIAI_DATA_DIR", os.environ.get("VITALBENCH_DATA_DIR", str(user_root if termux else user_root / "data")))).expanduser()
    if termux:
        export_default = termux_home / "results"
        for folder in ("results", "logs", "cache", "temp"):
            (termux_home / folder).mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("VIAI_CPU_WORKERS", "4")
    else:
        export_default = user_root / "exports"
    export_dir = Path(os.environ.get("VIAI_EXPORT_DIR", os.environ.get("VITALBENCH_EXPORT_DIR", str(export_default)))).expanduser()

    model_setting = settings_ollama.get("model") if termux else None
    embedding_setting = settings_ollama.get("embedding_model") if termux else None
    upload_url_setting = settings_upload.get("url") if termux else None
    upload_key_setting = settings_upload.get("public_key") if termux else None
    benchmark = raw.get("quick", {})
    cpu_seconds = float(settings_benchmark.get("cpu_seconds", benchmark.get("cpu_seconds", 0.75)))
    memory_mib = int(settings_benchmark.get("memory_mib", benchmark.get("memory_mib", 128)))
    storage_mib = int(settings_benchmark.get("storage_mib", benchmark.get("storage_mib", 64)))

    model_env = os.environ.get("VIAI_MODEL", os.environ.get("VITALBENCH_MODEL"))
    if termux:
        # Keep the Android default lightweight; the user explicitly selects or
        # confirms pulling a model in the Termux AI menu.
        model = model_env or (str(model_setting).strip() or None)
    else:
        model = model_env or model_setting or raw.get("ollama", {}).get("preferred_model") or None
    embedding_model = os.environ.get("VIAI_EMBEDDING_MODEL", os.environ.get("VITALBENCH_EMBEDDING_MODEL")) or embedding_setting or raw.get("ollama", {}).get("embedding_model", "qwen3-embedding:0.6b")
    ollama_url = os.environ.get("VIAI_OLLAMA_URL", os.environ.get("VITALBENCH_OLLAMA_URL")) or settings_ollama.get("url") or raw.get("ollama", {}).get("url", "http://127.0.0.1:11434")
    upload_url = os.environ.get("VIAI_UPLOAD_URL") or upload_url_setting or "https://vitalinvent.com/viai/api/upload.php"
    upload_public_key = os.environ.get("VIAI_UPLOAD_PUBLIC_KEY") or upload_key_setting or ""

    return AppConfig(
        data_dir=data_dir,
        db_path=data_dir / "viai.sqlite3",
        ollama_url=str(ollama_url).rstrip("/"),
        ollama_model=model,
        embedding_model=embedding_model,
        cpu_seconds=cpu_seconds,
        memory_mib=memory_mib,
        storage_mib=storage_mib,
        gpu_matrix_size=int(benchmark.get("gpu_matrix_size", 1024)),
        gpu_iterations=int(benchmark.get("gpu_iterations", 10)),
        rag_documents=int(raw.get("extended", {}).get("rag_documents", 500)),
        rag_dimensions=int(raw.get("extended", {}).get("rag_dimensions", 128)),
        llm_context_sizes=tuple(int(value) for value in raw.get("llm", {}).get("context_sizes", [1024, 4096, 8192])),
        llm_gpu_offload=None,
        anonymized_export_dir=export_dir,
        upload_url=str(upload_url).strip() or None,
        upload_public_key=str(upload_public_key).strip() or None,
        public_results_url=os.environ.get("VIAI_PUBLIC_RESULTS_URL") or settings_upload.get("public_results_url"),
    )
