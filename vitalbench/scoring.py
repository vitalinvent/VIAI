from __future__ import annotations

from math import exp, log
from typing import Iterable

from .models import TestResult, TestSpec


NORMALIZER_VERSION = "viaiscore-v2"
MIN_RATIO = 0.1
MAX_RATIO = 10.0
CANONICAL_LLM = "qwen3:4b"
CANONICAL_EMBEDDING = "qwen3-embedding:0.6b"


def metric_ratio(spec: TestSpec, result: TestResult) -> float | None:
    if result.status != "PASS":
        return None
    if not spec.score_metric or spec.baseline is None or spec.weight <= 0:
        return None
    # Fixed model/runtime lanes: never mix results from a 0.6B model into a
    # 4B leaderboard or different embedding model into the same RAG baseline.
    if spec.id in {"ai_cpu", "ai_gpu", "llm"} and result.metrics.get("model") != CANONICAL_LLM:
        return None
    if spec.id == "ai_gpu" and float(result.metrics.get("vram_bytes", 0) or 0) <= 0:
        return None
    if spec.id in {"embeddings", "embeddings_v2", "rag", "rag_semantic"} and result.metrics.get("model") != CANONICAL_EMBEDDING:
        return None
    if spec.id == "rag_pipeline":
        if result.metrics.get("embedding_model") != CANONICAL_EMBEDDING or result.metrics.get("model") != CANONICAL_LLM:
            return None
    raw = result.metrics.get(spec.score_metric)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value <= 0 or spec.baseline <= 0:
        return None
    ratio = value / spec.baseline if spec.direction == "higher" else spec.baseline / value
    return max(MIN_RATIO, min(MAX_RATIO, ratio))


def _index(scored: list[tuple[float, float]], total_weight: float) -> tuple[float | None, float, int]:
    if total_weight <= 0:
        return None, 0.0, 0
    used_weight = sum(weight for _, weight in scored)
    coverage = (used_weight / total_weight * 100.0) if total_weight else 0.0
    if not scored or used_weight == 0:
        return None, coverage, 0
    score = 100.0 * exp(sum(log(ratio) * weight for ratio, weight in scored) / used_weight)
    return score, coverage, len(scored)


def calculate_viaiscore(specs: Iterable[TestSpec], results: Iterable[TestResult]) -> tuple[float | None, float, int]:
    spec_list = [spec for spec in specs if spec.score_metric and spec.baseline and spec.weight > 0]
    result_map = {result.test_id: result for result in results}
    total_weight = sum(spec.weight for spec in spec_list)
    scored: list[tuple[float, float]] = []
    for spec in spec_list:
        result = result_map.get(spec.id)
        if not result or not result.has_score:
            continue
        ratio = metric_ratio(spec, result)
        if ratio is not None:
            scored.append((ratio, spec.weight))
    return _index(scored, total_weight)


def calculate_group_scores(specs: Iterable[TestSpec], results: Iterable[TestResult]) -> dict[str, tuple[float | None, float, int]]:
    spec_list = [spec for spec in specs if spec.score_metric and spec.baseline and spec.weight > 0]
    result_map = {result.test_id: result for result in results}
    groups = sorted({spec.score_group for spec in spec_list})
    output: dict[str, tuple[float | None, float, int]] = {}
    for group in groups:
        members = [spec for spec in spec_list if spec.score_group == group]
        total_weight = sum(spec.weight for spec in members)
        scored: list[tuple[float, float]] = []
        for spec in members:
            result = result_map.get(spec.id)
            if not result or not result.has_score:
                continue
            ratio = metric_ratio(spec, result)
            if ratio is not None:
                scored.append((ratio, spec.weight))
        output[group] = _index(scored, total_weight)
    return output


# Backwards compatible import for 0.1 databases and tests.
calculate_parrot_index = calculate_viaiscore
