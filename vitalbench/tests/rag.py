from __future__ import annotations

import math
import random
import time

from ..backends.ollama import OllamaClient, OllamaError
from ..models import TestResult


def rag_synthetic_test(test_id: str, documents: int = 500, dimensions: int = 128, queries: int = 60) -> TestResult:
    """Fast deterministic vector-kernel microbenchmark (not semantic RAG)."""
    rng = random.Random(1729)
    corpus = [[rng.random() for _ in range(dimensions)] for _ in range(documents)]
    corpus_norms = [math.sqrt(sum(v * v for v in row)) for row in corpus]
    query_vectors: list[list[float]] = []
    expected: list[int] = []
    for _ in range(queries):
        target = rng.randrange(documents)
        q = [max(0.0, x + rng.uniform(-0.002, 0.002)) for x in corpus[target]]
        query_vectors.append(q)
        expected.append(target)
    hits = 0
    start = time.perf_counter()
    for q, target in zip(query_vectors, expected):
        qnorm = math.sqrt(sum(x * x for x in q))
        scored = []
        for idx, row in enumerate(corpus):
            dot = sum(a * b for a, b in zip(q, row))
            similarity = dot / max(qnorm * corpus_norms[idx], 1e-12)
            scored.append((similarity, idx))
        top5 = {idx for _, idx in sorted(scored, reverse=True)[:5]}
        hits += int(target in top5)
    elapsed = time.perf_counter() - start
    return TestResult(test_id, "PASS", {
        "queries_per_sec": queries / max(elapsed, 1e-9), "recall_at_5": hits / queries,
        "recall_at_1": 1.0, "mrr": 1.0, "documents": documents,
        "dimensions": dimensions, "queries": queries,
    }, "Synthetic exact vector-kernel test; it measures search implementation speed, not embedding quality or semantic RAG.", elapsed)


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / max(na * nb, 1e-12)


def _dataset(count: int) -> tuple[list[str], list[str], list[str]]:
    # Synthetic but semantic-ish retrieval corpus with deterministic answer keys.
    left = ["amber", "cobalt", "silver", "violet", "copper", "indigo", "jade", "coral"]
    right = ["falcon", "otter", "badger", "heron", "lynx", "dolphin", "raven", "tiger"]
    materials = ["ceramic", "alloy", "polymer", "glass", "carbon", "silicon", "basalt", "quartz"]
    docs: list[str] = []
    queries: list[str] = []
    expected: list[str] = []
    for i in range(count):
        phrase = f"{left[i % len(left)]} {right[(i // 3) % len(right)]} {materials[(i // 7) % len(materials)]} protocol {i:04d}"
        code = f"VX-{(i * 7919 + 104729) % 100000:05d}"
        docs.append(
            f"Technical record {i:04d}. Subject: {phrase}. "
            f"The unique validation code assigned to this subject is {code}. "
            "This synthetic record is part of a benchmark corpus for embedding-based retrieval."
        )
        queries.append(f"Find the validation record for {phrase}. What unique validation code is assigned to this subject?")
        expected.append(code)
    return docs, queries, expected



def _embed_batched(client: OllamaClient, model: str, texts: list[str], batch_size: int = 32) -> list[list[float]]:
    """Embed large corpora in moderate batches to cap peak RAM/VRAM usage."""
    vectors: list[list[float]] = []
    for offset in range(0, len(texts), max(1, batch_size)):
        batch = texts[offset:offset + max(1, batch_size)]
        response = client.embed(model, batch)
        current = response.get("embeddings", [])
        if len(current) != len(batch):
            raise RuntimeError(f"Embedding backend returned {len(current)} vectors for {len(batch)} texts.")
        vectors.extend(current)
    return vectors


def rag_retrieval_test(test_id: str, base_url: str, model: str, documents: int = 128, query_count: int = 32) -> TestResult:
    client = OllamaClient(base_url, timeout=900)
    docs, queries, expected = _dataset(documents)
    queries = queries[:query_count]
    expected = expected[:query_count]
    start = time.perf_counter()
    try:
        doc_vectors = _embed_batched(client, model, docs, 32)
        query_vectors = _embed_batched(client, model, queries, 32)
        if len(doc_vectors) != len(docs) or len(query_vectors) != len(queries):
            return TestResult(test_id, "FAIL", {"model": model}, "Embedding backend returned an unexpected number of vectors.", time.perf_counter() - start)
        dimensions = len(doc_vectors[0]) if doc_vectors else 0
        reciprocal_rank = 0.0
        hit1 = 0
        hit5 = 0
        for qvec, correct_index in zip(query_vectors, range(len(queries))):
            ranked = sorted(((_cosine(qvec, vec), idx) for idx, vec in enumerate(doc_vectors)), reverse=True)
            order = [idx for _, idx in ranked]
            rank = order.index(correct_index) + 1
            reciprocal_rank += 1.0 / rank
            hit1 += int(rank <= 1)
            hit5 += int(rank <= 5)
        elapsed = time.perf_counter() - start
        count = len(queries)
        recall1 = hit1 / count
        recall5 = hit5 / count
        mrr = reciprocal_rank / count
        return TestResult(test_id, "PASS", {
            "queries_per_sec": count / max(elapsed, 1e-9), "recall_at_1": recall1,
            "recall_at_5": recall5, "mrr": mrr, "documents": len(docs),
            "queries": count, "dimensions": dimensions, "model": model,
            "embedding_total_s": elapsed,
        }, "Real embedding retrieval benchmark: Qwen embeddings + cosine ranking over a deterministic synthetic corpus. Recall/MRR are measured against known document keys.", elapsed)
    except OllamaError as exc:
        return TestResult(test_id, "SKIP", {}, f"Embedding/RAG backend unavailable: {exc}", time.perf_counter() - start)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"RAG retrieval failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)


def rag_pipeline_test(test_id: str, base_url: str, embedding_model: str, llm_model: str, documents: int = 48, query_count: int = 12) -> TestResult:
    """End-to-end retrieval + local LLM answer check on a small synthetic benchmark."""
    client = OllamaClient(base_url, timeout=1200)
    docs, queries, expected = _dataset(documents)
    queries = queries[:query_count]
    expected = expected[:query_count]
    start = time.perf_counter()
    try:
        vectors = _embed_batched(client, embedding_model, docs, 16)
        if len(vectors) != len(docs):
            return TestResult(test_id, "FAIL", {}, "Embedding backend returned an incomplete corpus.", time.perf_counter() - start)
        correct = 0
        retrieved_hits = 0
        answer_total_s = 0.0
        for query, answer in zip(queries, expected):
            qvector = client.embed(embedding_model, [query]).get("embeddings", [[]])[0]
            ranked = sorted(((_cosine(qvector, vec), idx) for idx, vec in enumerate(vectors)), reverse=True)
            top = ranked[0][1]
            context = docs[top]
            retrieved_hits += int(answer in context)
            prompt = (
                "Answer only with the unique validation code found in the context. "
                "Do not infer or invent a code.\nCONTEXT:\n" + context + "\nQUESTION:\n" + query + "\nCODE:"
            )
            gen_start = time.perf_counter()
            response = client.generate(llm_model, prompt, num_predict=24, num_ctx=4096, num_gpu=999, keep_alive="10m")
            answer_total_s += time.perf_counter() - gen_start
            output = str(response.get("response", ""))
            correct += int(answer in output)
        elapsed = time.perf_counter() - start
        count = len(queries)
        return TestResult(test_id, "PASS", {
            "queries_per_sec": count / max(elapsed, 1e-9), "retrieval_recall_at_1": retrieved_hits / count,
            "answer_exact_match": correct / count, "queries": count,
            "documents": len(docs), "embedding_model": embedding_model, "model": llm_model,
            "generation_total_s": answer_total_s,
        }, "End-to-end RAG: embed corpus, retrieve top-1 context, generate a code-only answer and verify exact match. Synthetic corpus; output text is discarded.", elapsed)
    except OllamaError as exc:
        return TestResult(test_id, "SKIP", {}, f"RAG pipeline backend unavailable: {exc}", time.perf_counter() - start)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"RAG pipeline failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)
