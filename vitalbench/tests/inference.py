from __future__ import annotations

import concurrent.futures
import time

from ..backends.ollama import OllamaClient, OllamaError
from ..models import TestResult


def _tps(response: dict, elapsed: float) -> tuple[int, float]:
    tokens = int(response.get("eval_count", 0) or 0)
    eval_ns = int(response.get("eval_duration", 0) or 0)
    rate = (tokens / (eval_ns / 1e9)) if tokens and eval_ns > 0 else (tokens / max(elapsed, 1e-9) if tokens else 0.0)
    return tokens, rate


def _loaded_model_memory(client: OllamaClient, model: str) -> tuple[int, int]:
    try:
        for item in client.ps():
            if item.get("name") == model:
                return int(item.get("size", 0) or 0), int(item.get("size_vram", 0) or 0)
    except Exception:
        pass
    return 0, 0


def ai_llm_test(test_id: str, base_url: str, model: str, *, gpu: bool, num_predict: int = 32) -> TestResult:
    """Measure the same local model explicitly on CPU or with maximum GPU offload."""
    client = OllamaClient(base_url, timeout=600)
    start = time.perf_counter()
    try:
        # Unload any prior instance so the selected num_gpu mode controls the
        # next model load rather than inheriting another test's placement.
        try:
            client.unload(model)
        except OllamaError:
            pass  # A model that is not loaded cannot be unloaded.
        response = client.generate(
            model,
            "Compute a short technical explanation of a 2x2 matrix multiplication. Use concise text.",
            num_predict=num_predict,
            num_gpu=999 if gpu else 0,
            num_ctx=2048,
            keep_alive="5m",
        )
        elapsed = time.perf_counter() - start
        tokens, rate = _tps(response, elapsed)
        size_bytes, vram_bytes = _loaded_model_memory(client, model)
        if tokens <= 0:
            return TestResult(test_id, "FAIL", {"model": model}, "Ollama did not return eval_count; throughput cannot be verified.", elapsed)
        if gpu and vram_bytes <= 0:
            return TestResult(test_id, "SKIP", {
                "model": model, "tokens_generated": tokens, "tokens_per_sec": rate,
                "model_size_bytes": size_bytes, "vram_bytes": vram_bytes,
            }, "Генерация завершилась, но Ollama не сообщает использование VRAM; это нельзя считать AI GPU результатом.", elapsed)
        if not gpu and vram_bytes > 0:
            return TestResult(test_id, "SKIP", {
                "model": model, "tokens_generated": tokens, "tokens_per_sec": rate,
                "model_size_bytes": size_bytes, "vram_bytes": vram_bytes,
            }, "Запрошен AI CPU (num_gpu=0), но модель всё ещё занимает VRAM; результат не засчитывается как CPU-only.", elapsed)
        offload_pct = (100.0 * vram_bytes / size_bytes) if size_bytes > 0 else None
        metrics = {
            "tokens_per_sec": rate, "tokens_generated": tokens, "model": model,
            "total_latency_s": elapsed, "prompt_eval_count": int(response.get("prompt_eval_count", 0) or 0),
            "model_size_bytes": size_bytes, "vram_bytes": vram_bytes,
            "gpu_offload_percent": offload_pct, "execution": "gpu" if gpu else "cpu",
        }
        message = (
            f"Ollama AI {'GPU' if gpu else 'CPU'} inference; num_gpu={'999 (maximum offload)' if gpu else '0 (CPU only)'}. "
            f"VRAM offload={offload_pct:.1f}%" if gpu and offload_pct is not None else
            "Ollama AI CPU inference; GPU offload explicitly disabled (num_gpu=0)."
        )
        return TestResult(test_id, "PASS", metrics, message, elapsed)
    except OllamaError as exc:
        return TestResult(test_id, "SKIP", {}, f"Ollama inference unavailable: {exc}", time.perf_counter() - start)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"AI LLM test failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)


def llm_test(
    test_id: str, base_url: str, preferred_model: str | None, num_predict: int = 48,
    gpu_offload: bool | None = None,
) -> TestResult:
    client = OllamaClient(base_url, timeout=600)
    start = time.perf_counter()
    try:
        model = client.select_model(preferred_model)
        if not model:
            return TestResult(test_id, "SKIP", {}, "В Ollama нет доступной Qwen3-модели. Автоподготовка Ollama выполняется при запуске профиля.")
        num_gpu = 999 if gpu_offload is True else 0 if gpu_offload is False else None
        response = client.generate(model, "Reply with the numbers from 1 to 5, separated by spaces.", num_predict=num_predict, num_gpu=num_gpu)
        elapsed = time.perf_counter() - start
        tokens, rate = _tps(response, elapsed)
        size_bytes, vram_bytes = _loaded_model_memory(client, model)
        if gpu_offload is True and vram_bytes <= 0:
            return TestResult(test_id, "SKIP", {"model": model, "tokens_generated": tokens, "tokens_per_sec": rate, "vram_bytes": vram_bytes}, "Запрошен GPU inference, но Ollama не подтвердила размещение модели в VRAM.", elapsed)
        if tokens <= 0:
            return TestResult(test_id, "FAIL", {"model": model}, "Модель ответила, но Ollama не вернула eval_count; TPS не рассчитан.", elapsed)
        return TestResult(test_id, "PASS", {
            "tokens_per_sec": rate, "tokens_generated": tokens, "model": model,
            "total_latency_s": elapsed, "load_duration_s": int(response.get("load_duration", 0) or 0) / 1e9,
            "execution": "cpu" if gpu_offload is False else "gpu" if gpu_offload is True else "automatic",
            "vram_bytes": vram_bytes,
        }, "Ollama local inference; prompt и текст ответа не сохраняются.", elapsed)
    except OllamaError as exc:
        return TestResult(test_id, "SKIP", {}, f"Локальный Ollama backend недоступен: {exc}", time.perf_counter() - start)


def embeddings_test(test_id: str, base_url: str, model: str | None = None, batch_size: int = 64) -> TestResult:
    client = OllamaClient(base_url, timeout=600)
    try:
        model = model or client.embedding_model()
        if not model:
            return TestResult(test_id, "SKIP", {}, "Не найдена embedding-модель. Расширенный профиль автоматически загружает qwen3-embedding:0.6b.")
        texts = [f"Benchmark document {i:04d}. Artificial intelligence systems measure compute, memory, vector search, distributed execution and reliability." for i in range(batch_size)]
        # Warm-up avoids charging initial runner allocation to the steady-state throughput.
        client.embed(model, texts[:2])
        start = time.perf_counter()
        response = client.embed(model, texts)
        elapsed = time.perf_counter() - start
        vectors = response.get("embeddings", [])
        if len(vectors) != len(texts):
            return TestResult(test_id, "FAIL", {"model": model}, "Embedding backend вернул неожиданное число векторов.", elapsed)
        dimensions = len(vectors[0]) if vectors else 0
        return TestResult(test_id, "PASS", {
            "texts_per_sec": len(texts) / max(elapsed, 1e-9), "texts": len(texts),
            "dimensions": dimensions, "model": model, "latency_s": elapsed,
        }, f"Real Ollama embeddings on {batch_size} synthetic documents; text contents are not stored.", elapsed)
    except OllamaError as exc:
        return TestResult(test_id, "SKIP", {}, f"Ollama embedding API unavailable: {exc}")


def long_context_test(
    test_id: str, base_url: str, model: str,
    contexts: tuple[int, ...] = (1024, 4096, 8192), gpu_offload: bool | None = None,
) -> TestResult:
    client = OllamaClient(base_url, timeout=1800)
    measurements: list[dict] = []
    for context in contexts:
        # Approximate English token count at ~4 characters/token; actual prompt_eval_count is recorded.
        body = ("The benchmark evaluates context retention, retrieval and reasoning across a long technical document. " * ((context * 4) // 100 + 1))
        prompt = body[: context * 4] + "\nQuestion: State the recurring topic in one phrase."
        start = time.perf_counter()
        try:
            num_gpu = 999 if gpu_offload is True else 0 if gpu_offload is False else None
            response = client.generate(model, prompt, num_predict=24, num_gpu=num_gpu, num_ctx=context, keep_alive="10m")
            elapsed = time.perf_counter() - start
            tokens, rate = _tps(response, elapsed)
            _, vram_bytes = _loaded_model_memory(client, model)
            if gpu_offload is True and vram_bytes <= 0:
                measurements.append({"context": context, "status": "no_gpu_offload"})
                break
            if tokens <= 0:
                measurements.append({"context": context, "status": "no_tokens"})
                continue
            measurements.append({
                "context": context, "prompt_tokens": int(response.get("prompt_eval_count", 0) or 0),
                "decode_tokens": tokens, "tokens_per_sec": rate, "latency_s": elapsed,
            })
        except OllamaError as exc:
            measurements.append({"context": context, "status": "failed", "reason": str(exc)[:300]})
            break
    valid = [item for item in measurements if item.get("tokens_per_sec", 0) > 0]
    if not valid:
        return TestResult(test_id, "SKIP", {"model": model, "context_results": measurements}, "Ни один размер контекста не был успешно обработан.")
    largest = max(item["context"] for item in valid)
    rate = valid[-1]["tokens_per_sec"]
    return TestResult(test_id, "PASS", {
        "tokens_per_sec": rate, "model": model, "max_context_tested": largest,
        "context_results": measurements, "execution": "cpu" if gpu_offload is False else "gpu" if gpu_offload is True else "automatic",
    }, "Ollama long-context capacity/latency sweep; prompt text is synthetic and is not stored.")


def concurrency_test(
    test_id: str, base_url: str, model: str, concurrency: int = 4,
    gpu_offload: bool | None = None,
) -> TestResult:
    prompt = "Return a concise one-sentence explanation of a cache in computer systems."

    def one(_: int) -> tuple[float, int, float]:
        client = OllamaClient(base_url, timeout=900)
        start = time.perf_counter()
        num_gpu = 999 if gpu_offload is True else 0 if gpu_offload is False else None
        response = client.generate(model, prompt, num_predict=24, num_ctx=2048, num_gpu=num_gpu, keep_alive="10m")
        elapsed = time.perf_counter() - start
        tokens, rate = _tps(response, elapsed)
        return elapsed, tokens, rate

    start = time.perf_counter()
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
            results = list(pool.map(one, range(concurrency)))
        elapsed = time.perf_counter() - start
        total_tokens = sum(item[1] for item in results)
        _, vram_bytes = _loaded_model_memory(OllamaClient(base_url, timeout=5), model)
        if gpu_offload is True and vram_bytes <= 0:
            return TestResult(test_id, "SKIP", {"model": model, "tokens_generated": total_tokens, "vram_bytes": vram_bytes}, "Запрошена GPU concurrency, но Ollama не подтвердила использование VRAM.", elapsed)
        return TestResult(test_id, "PASS", {
            "requests_per_sec": concurrency / max(elapsed, 1e-9), "concurrency": concurrency,
            "requests": concurrency, "total_tokens": total_tokens,
            "avg_latency_s": sum(item[0] for item in results) / len(results),
            "model": model, "tokens_per_sec_total": total_tokens / max(elapsed, 1e-9),
            "execution": "cpu" if gpu_offload is False else "gpu" if gpu_offload is True else "automatic",
            "vram_bytes": vram_bytes,
        }, "Concurrent local requests; server queuing and model sharing are included in wall-clock latency.", elapsed)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"Concurrent generation failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)


def large_generation_test(test_id: str, base_url: str, model: str, num_predict: int = 1024, num_ctx: int = 8192) -> TestResult:
    client = OllamaClient(base_url, timeout=3600)
    prompt = "Write a detailed technical explanation of how a modern AI inference server schedules requests, batches tokens, manages KV cache and handles backpressure. Use structured paragraphs."
    start = time.perf_counter()
    try:
        response = client.generate(model, prompt, num_predict=num_predict, num_ctx=num_ctx, num_gpu=999, keep_alive="15m")
        elapsed = time.perf_counter() - start
        tokens, rate = _tps(response, elapsed)
        if tokens <= 0:
            return TestResult(test_id, "FAIL", {"model": model}, "Ollama did not return a measurable token count.", elapsed)
        return TestResult(test_id, "PASS", {
            "tokens_per_sec": rate, "tokens_generated": tokens, "model": model,
            "total_latency_s": elapsed, "context": num_ctx,
            "prompt_eval_count": int(response.get("prompt_eval_count", 0) or 0),
        }, "Long-form model generation; output text is intentionally discarded and not persisted.", elapsed)
    except OllamaError as exc:
        return TestResult(test_id, "SKIP", {"model": model}, f"Large generation unavailable: {exc}", time.perf_counter() - start)
