from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str, timeout: float = 120.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"} if data is not None else {},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise OllamaError(str(exc)) from exc

    def tags(self) -> list[dict]:
        return self._request("GET", "/api/tags").get("models", [])

    def ps(self) -> list[dict]:
        return self._request("GET", "/api/ps").get("models", [])

    def unload(self, model: str) -> None:
        """Ask Ollama to unload a model before a CPU/GPU comparison arm."""
        self._request("POST", "/api/generate", {"model": model, "keep_alive": 0})

    def select_model(self, preferred: str | None = None) -> str | None:
        models = self.tags()
        names = [str(m.get("name", "")) for m in models if m.get("name")]
        if preferred and preferred in names:
            return preferred
        for candidate in ("qwen3:4b", "qwen3:1.7b", "qwen3:0.6b"):
            if candidate in names:
                return candidate
        return None

    def pull(self, model: str, progress: Callable[[str], None] | None = None) -> None:
        """Pull from the configured Ollama server and stream concise progress."""
        payload = json.dumps({"model": model, "stream": True}).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/api/pull", data=payload,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3600) as response:
                for raw_line in response:
                    if not raw_line.strip():
                        continue
                    item = json.loads(raw_line.decode("utf-8"))
                    status = str(item.get("status", "downloading"))
                    total = int(item.get("total", 0) or 0)
                    completed = int(item.get("completed", 0) or 0)
                    if total:
                        message = f"{model}: {status} {completed / total * 100:5.1f}% ({completed // (1024**2)} / {total // (1024**2)} MiB)"
                    else:
                        message = f"{model}: {status}"
                    if progress:
                        progress(message)
                    if item.get("error"):
                        raise OllamaError(str(item["error"]))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise OllamaError(str(exc)) from exc

    def generate(
        self,
        model: str,
        prompt: str,
        num_predict: int = 48,
        *,
        num_gpu: int | None = None,
        num_ctx: int | None = None,
        keep_alive: str = "5m",
        temperature: float = 0.0,
    ) -> dict:
        options: dict = {"num_predict": num_predict, "temperature": temperature, "seed": 42}
        if num_gpu is not None:
            options["num_gpu"] = num_gpu
        if num_ctx is not None:
            options["num_ctx"] = num_ctx
        return self._request("POST", "/api/generate", {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "keep_alive": keep_alive,
            "options": options,
        })

    def embed(self, model: str, texts: list[str]) -> dict:
        return self._request("POST", "/api/embed", {"model": model, "input": texts})

    def embedding_model(self) -> str | None:
        names = [str(m.get("name", "")) for m in self.tags() if m.get("name")]
        candidates = [n for n in names if any(k in n.lower() for k in ("embed", "e5", "bge", "nomic"))]
        return sorted(candidates)[0] if candidates else None


def ollama_model_size(name: str) -> int | None:
    """Return installed model size in bytes when the local API reports it."""
    try:
        for item in OllamaClient("http://127.0.0.1:11434", timeout=3).tags():
            if item.get("name") == name:
                return int(item.get("size", 0) or 0)
    except Exception:
        return None
    return None
