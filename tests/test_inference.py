import sys
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.models import TestResult
from vitalbench.tests import inference


class FakeOllamaClient:
    def __init__(self, _base_url: str, timeout: float = 600):
        self.timeout = timeout
        self.unloaded = []
        self.vram_bytes = 0

    def unload(self, model: str) -> None:
        self.unloaded.append(model)

    def generate(self, model: str, prompt: str, **kwargs):
        return {
            "eval_count": 24,
            "eval_duration": 2_000_000_000,
            "prompt_eval_count": 32,
        }

    def ps(self):
        return [{"name": "qwen3:4b", "size": 3_000_000_000, "size_vram": self.vram_bytes}]


class InferenceModeTests(unittest.TestCase):
    def test_cpu_arm_requests_unload_and_rejects_vram_residency(self):
        client = FakeOllamaClient("http://127.0.0.1:11434")
        client.vram_bytes = 1024
        with patch.object(inference, "OllamaClient", return_value=client):
            result = inference.ai_llm_test("ai_cpu", "http://127.0.0.1:11434", "qwen3:4b", gpu=False)
        self.assertEqual(client.unloaded, ["qwen3:4b"])
        self.assertEqual(result.status, "SKIP")
        self.assertIn("CPU-only", result.message)

    def test_cpu_arm_records_tokens_per_second_without_vram(self):
        client = FakeOllamaClient("http://127.0.0.1:11434")
        with patch.object(inference, "OllamaClient", return_value=client):
            result = inference.ai_llm_test("ai_cpu", "http://127.0.0.1:11434", "qwen3:4b", gpu=False)
        self.assertEqual(result.status, "PASS")
        self.assertEqual(result.metrics["execution"], "cpu")
        self.assertEqual(result.metrics["tokens_generated"], 24)
        self.assertEqual(result.metrics["tokens_per_sec"], 12.0)

    def test_gpu_arm_requires_nonzero_vram_and_records_offload(self):
        client = FakeOllamaClient("http://127.0.0.1:11434")
        client.vram_bytes = 1_500_000_000
        with patch.object(inference, "OllamaClient", return_value=client):
            result = inference.ai_llm_test("ai_gpu", "http://127.0.0.1:11434", "qwen3:4b", gpu=True)
        self.assertEqual(result.status, "PASS")
        self.assertEqual(result.metrics["execution"], "gpu")
        self.assertGreater(result.metrics["gpu_offload_percent"], 0)

    def test_gpu_arm_without_vram_is_not_pass(self):
        client = FakeOllamaClient("http://127.0.0.1:11434")
        with patch.object(inference, "OllamaClient", return_value=client):
            result = inference.ai_llm_test("ai_gpu", "http://127.0.0.1:11434", "qwen3:4b", gpu=True)
        self.assertEqual(result.status, "SKIP")


if __name__ == "__main__":
    unittest.main()
