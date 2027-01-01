from __future__ import annotations

import time

from .config import AppConfig
from .models import TestResult
from .registry import TEST_BY_ID, PROFILES
from .tests.core import (
    ai_cpu_gemm_test, ai_cpu_int8_test, cpu_test, cpu_multi_test, memory_test,
    memory_random_test, storage_test, storage_random_test,
)
from .tests.accelerators import (
    gpu_test, gpu_precision_test, gpu_memory_test, multi_gpu_test,
    vision_test, onnx_accelerator_test, npu_test,
)
from .tests.inference import (
    ai_llm_test, llm_test, embeddings_test, long_context_test,
    concurrency_test, large_generation_test,
)
from .tests.rag import rag_retrieval_test, rag_pipeline_test
from .tests.finetune import lora_micro_test, qlora_test
from .tests.telemetry import energy_test, thermal_test, stress_test


class BenchmarkRunner:
    def __init__(self, config: AppConfig):
        self.config = config

    def run_profile(self, profile: str, selected_model: str | None = None) -> list[TestResult]:
        if profile not in PROFILES:
            raise ValueError(f"Unknown profile: {profile}")
        return [self.run_test(test_id, selected_model=selected_model) for test_id in PROFILES[profile]]

    def run_test(self, test_id: str, selected_model: str | None = None) -> TestResult:
        if test_id not in TEST_BY_ID:
            return TestResult(test_id, "SKIP", {}, "Unknown test ID.")
        started = time.perf_counter()
        model = selected_model or self.config.ollama_model or "qwen3:4b"
        embedding_model = self.config.embedding_model or "qwen3-embedding:0.6b"
        try:
            if test_id == "cpu":
                result = cpu_test(test_id, self.config.cpu_seconds)
            elif test_id == "cpu_multi":
                result = cpu_multi_test(test_id, max(0.35, self.config.cpu_seconds * 0.7))
            elif test_id == "ai_cpu_gemm":
                result = ai_cpu_gemm_test(test_id, 1024, 6)
            elif test_id == "ai_cpu_int8":
                result = ai_cpu_int8_test(test_id, 512, 2)
            elif test_id == "memory":
                result = memory_test(test_id, self.config.memory_mib, 8)
            elif test_id == "memory_random":
                result = memory_random_test(test_id, 64, 250_000)
            elif test_id == "storage":
                result = storage_test(test_id, self.config.storage_mib)
            elif test_id == "storage_random":
                result = storage_random_test(test_id, 64, 4096, 12_000)
            elif test_id == "gpu":
                result = gpu_test(test_id, self.config.gpu_matrix_size, self.config.gpu_iterations)
            elif test_id == "gpu_fp16":
                result = gpu_precision_test(test_id, "fp16", 1536, 10)
            elif test_id == "gpu_bf16":
                result = gpu_precision_test(test_id, "bf16", 1536, 10)
            elif test_id == "gpu_memory":
                result = gpu_memory_test(test_id, 256, 8)
            elif test_id == "multi_gpu_concurrent":
                result = multi_gpu_test(test_id, 1024, 10)
            elif test_id == "ai_cpu":
                result = ai_llm_test(test_id, self.config.ollama_url, model, gpu=False, num_predict=32)
            elif test_id == "ai_gpu":
                result = ai_llm_test(test_id, self.config.ollama_url, model, gpu=True, num_predict=32)
            elif test_id == "llm":
                result = llm_test(test_id, self.config.ollama_url, model, 48, self.config.llm_gpu_offload)
            elif test_id == "large_model":
                result = large_generation_test(test_id, self.config.ollama_url, model, 1024, 8192)
            elif test_id == "long_context":
                result = long_context_test(test_id, self.config.ollama_url, model, self.config.llm_context_sizes, self.config.llm_gpu_offload)
            elif test_id == "concurrency":
                result = concurrency_test(test_id, self.config.ollama_url, model, 4, self.config.llm_gpu_offload)
            elif test_id == "embeddings_v2":
                result = embeddings_test(test_id, self.config.ollama_url, embedding_model, 128)
            elif test_id == "rag_semantic":
                result = rag_retrieval_test(test_id, self.config.ollama_url, embedding_model, self.config.rag_documents, 100)
            elif test_id == "rag_pipeline":
                result = rag_pipeline_test(test_id, self.config.ollama_url, embedding_model, model, 96, 24)
            elif test_id == "vision_pretrained":
                result = vision_test(test_id, None, 8, 12, "mobilenet_v3_small")
            elif test_id == "vision_resnet50":
                result = vision_test(test_id, None, 4, 8, "resnet50")
            elif test_id == "vision_efficientnet_b0":
                result = vision_test(test_id, None, 8, 10, "efficientnet_b0")
            elif test_id == "vision_ssdlite320":
                result = vision_test(test_id, None, 4, 8, "ssdlite320")
            elif test_id == "onnx_accel":
                result = onnx_accelerator_test(test_id, npu_only=False)
            elif test_id == "npu":
                result = npu_test(test_id)
            elif test_id == "lora":
                result = lora_micro_test(test_id, 80, 64)
            elif test_id == "qlora":
                result = qlora_test(test_id)
            elif test_id == "energy":
                result = energy_test(test_id, 4.0)
            elif test_id == "thermal":
                result = thermal_test(test_id, 10.0)
            elif test_id == "stress":
                result = stress_test(test_id, 60.0)
            else:
                result = TestResult(test_id, "SKIP", {}, "No implementation registered for this test.")
            if result.duration_s <= 0:
                result.duration_s = time.perf_counter() - started
            return result
        except KeyboardInterrupt:
            return TestResult(test_id, "FAIL", {}, "Остановлено пользователем.", time.perf_counter() - started)
        except Exception as exc:
            return TestResult(test_id, "FAIL", {}, f"{type(exc).__name__}: {exc}", time.perf_counter() - started)
