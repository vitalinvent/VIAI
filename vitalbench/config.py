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


def load_config(root: Path) -> AppConfig:
    _load_local_env(root)
    """Load portable defaults plus optional private local environment overrides."""
    defaults_path = root / "configs" / "defaults.json"
    raw = json.loads(defaults_path.read_text(encoding="utf-8")) if defaults_path.exists() else {}
    frozen = bool(getattr(__import__("sys"), "frozen", False))
    if frozen and os.name == "nt":
        user_root = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "VIAI"
    elif frozen or is_termux_environment():
        user_root = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "VIAI"
    else:
        user_root = root
    data_dir = Path(os.environ.get("VIAI_DATA_DIR", os.environ.get("VITALBENCH_DATA_DIR", str(user_root / "data")))).expanduser()
    export_dir = Path(os.environ.get("VIAI_EXPORT_DIR", os.environ.get("VITALBENCH_EXPORT_DIR", str(user_root / "exports")))).expanduser()
    model = os.environ.get("VIAI_MODEL", os.environ.get("VITALBENCH_MODEL")) or raw.get("ollama", {}).get("preferred_model")
    embedding_model = os.environ.get("VIAI_EMBEDDING_MODEL", os.environ.get("VITALBENCH_EMBEDDING_MODEL")) or raw.get("ollama", {}).get("embedding_model", "qwen3-embedding:0.6b")
    return AppConfig(
        data_dir=data_dir,
        db_path=data_dir / "viai.sqlite3",
        ollama_url=os.environ.get("VIAI_OLLAMA_URL", os.environ.get("VITALBENCH_OLLAMA_URL", raw.get("ollama", {}).get("url", "http://127.0.0.1:11434"))).rstrip("/"),
        ollama_model=model,
        embedding_model=embedding_model,
        cpu_seconds=float(raw.get("quick", {}).get("cpu_seconds", 0.75)),
        memory_mib=int(raw.get("quick", {}).get("memory_mib", 128)),
        storage_mib=int(raw.get("quick", {}).get("storage_mib", 64)),
        gpu_matrix_size=int(raw.get("quick", {}).get("gpu_matrix_size", 1024)),
        gpu_iterations=int(raw.get("quick", {}).get("gpu_iterations", 10)),
        rag_documents=int(raw.get("extended", {}).get("rag_documents", 500)),
        rag_dimensions=int(raw.get("extended", {}).get("rag_dimensions", 128)),
        llm_context_sizes=tuple(int(value) for value in raw.get("llm", {}).get("context_sizes", [1024, 4096, 8192])),
        llm_gpu_offload=None,
        anonymized_export_dir=export_dir,
        upload_url=(os.environ.get("VIAI_UPLOAD_URL", "https://vitalinvent.com/viai/api/upload.php").strip() or None),
        upload_public_key=os.environ.get("VIAI_UPLOAD_PUBLIC_KEY", "").strip() or None,
        public_results_url=os.environ.get("VIAI_PUBLIC_RESULTS_URL"),
    )
