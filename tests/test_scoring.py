import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.models import TestResult, TestSpec
from vitalbench.scoring import calculate_parrot_index, calculate_viaiscore, metric_ratio


class ScoringTests(unittest.TestCase):
    def test_baseline_maps_to_100(self):
        spec = TestSpec("cpu", "CPU", "CPU", ("quick",), "ops", 100.0, "higher", 1.0)
        result = TestResult("cpu", "PASS", {"ops": 100.0})
        score, coverage, count = calculate_parrot_index([spec], [result])
        self.assertAlmostEqual(score, 100.0)
        self.assertAlmostEqual(coverage, 100.0)
        self.assertEqual(count, 1)

    def test_lower_is_better(self):
        spec = TestSpec("latency", "Latency", "LLM", ("quick",), "ms", 100.0, "lower", 1.0)
        result = TestResult("latency", "PASS", {"ms": 50.0})
        self.assertAlmostEqual(metric_ratio(spec, result), 2.0)

    def test_missing_result_does_not_count_as_zero(self):
        a = TestSpec("a", "A", "A", ("quick",), "v", 10.0, "higher", 1.0)
        b = TestSpec("b", "B", "B", ("quick",), "v", 10.0, "higher", 1.0)
        score, coverage, count = calculate_parrot_index([a, b], [TestResult("a", "PASS", {"v": 10.0})])
        self.assertAlmostEqual(score, 100.0)
        self.assertAlmostEqual(coverage, 50.0)
        self.assertEqual(count, 1)

    def test_failed_test_does_not_score(self):
        spec = TestSpec("a", "A", "A", ("quick",), "v", 10.0, "higher", 1.0)
        score, coverage, count = calculate_parrot_index([spec], [TestResult("a", "FAIL", {"v": 1000.0})])
        self.assertIsNone(score)
        self.assertEqual(coverage, 0.0)
        self.assertEqual(count, 0)

    def test_noncanonical_llm_is_visible_but_not_in_generic_index(self):
        spec = TestSpec("llm", "LLM", "Inference", ("quick",), "tokens_per_sec", 8.0, "higher", 1.5)
        result = TestResult("llm", "PASS", {"tokens_per_sec": 100.0, "model": "qwen3:1.7b"})
        score, coverage, count = calculate_parrot_index([spec], [result])
        self.assertIsNone(score)
        self.assertEqual(coverage, 0.0)
        self.assertEqual(count, 0)

    def test_canonical_qwen_is_eligible_for_index(self):
        spec = TestSpec("llm", "LLM", "Inference", ("quick",), "tokens_per_sec", 8.0, "higher", 1.5)
        result = TestResult("llm", "PASS", {"tokens_per_sec": 8.0, "model": "qwen3:4b"})
        score, coverage, count = calculate_parrot_index([spec], [result])
        self.assertAlmostEqual(score, 100.0)
        self.assertAlmostEqual(coverage, 100.0)
        self.assertEqual(count, 1)

    def test_ai_gpu_requires_reported_vram(self):
        spec = TestSpec("ai_gpu", "AI GPU", "AI GPU", ("quick",), "tokens_per_sec", 12.0, "higher", 1.0)
        result = TestResult("ai_gpu", "PASS", {"tokens_per_sec": 100.0, "model": "qwen3:4b", "vram_bytes": 0})
        self.assertIsNone(metric_ratio(spec, result))

    def test_embeddings_requires_canonical_embedding_model(self):
        spec = TestSpec("embeddings_v2", "Embeddings", "RAG", ("standard",), "texts_per_sec", 12.0, "higher", 1.0)
        result = TestResult("embeddings_v2", "PASS", {"texts_per_sec": 100.0, "model": "nomic-embed-text"})
        self.assertIsNone(metric_ratio(spec, result))

    def test_rag_pipeline_requires_both_canonical_models(self):
        spec = TestSpec("rag_pipeline", "RAG pipeline", "RAG", ("standard",), "queries_per_sec", 0.1, "higher", 1.0)
        result = TestResult("rag_pipeline", "PASS", {
            "queries_per_sec": 1.0, "model": "qwen3:4b", "embedding_model": "other-embedding"
        })
        self.assertIsNone(metric_ratio(spec, result))

    def test_non_pass_never_scores_even_with_numeric_metrics(self):
        spec = TestSpec("cpu", "CPU", "CPU", ("quick",), "ops", 100.0, "higher", 1.0)
        for status in ("FAIL", "SKIP"):
            self.assertIsNone(metric_ratio(spec, TestResult("cpu", status, {"ops": 1000.0})))

    def test_viaiscore_name_is_available(self):
        spec = TestSpec("cpu", "CPU", "CPU", ("quick",), "ops", 100.0, "higher", 1.0)
        score, coverage, count = calculate_viaiscore([spec], [TestResult("cpu", "PASS", {"ops": 100.0})])
        self.assertAlmostEqual(score, 100.0)
        self.assertEqual((coverage, count), (100.0, 1))


if __name__ == "__main__":
    unittest.main()
