from __future__ import annotations

from .models import TestSpec


# Baselines are versioned, fixed reference values, not the lowest result in a
# local run. VIAISCORE is a relative composite benchmark index measured in
# "попугаях"; per-test points are normalized to 100 at the reference baseline.
TESTS: tuple[TestSpec, ...] = (
    TestSpec("cpu", "CPU Single-core — целочисленная производительность", "CPU", ("quick", "quick_diag", "standard", "stress"), "ops_per_sec", 10_000_000, "higher", 0.8, True, "Один процесс; целочисленные и bit-mixing операции.", "CPU"),
    TestSpec("cpu_multi", "CPU Multi-core — параллельная нагрузка", "CPU", ("quick", "standard", "stress"), "ops_per_sec", 35_000_000, "higher", 0.8, True, "Многопроцессный workload, масштабирование до 8 workers.", "CPU"),
    TestSpec("ai_cpu_gemm", "AI CPU — FP32 matrix multiplication", "AI CPU", ("quick", "standard"), "gflops", 25.0, "higher", 1.0, True, "Плотное матричное умножение через NumPy/BLAS на CPU.", "AI CPU"),
    TestSpec("ai_cpu_int8", "AI CPU — INT8 integer matrix multiplication", "AI CPU", ("quick", "standard"), "gops", 60.0, "higher", 0.65, True, "INT8 × INT8 с INT32 accumulation; NumPy integer GEMM.", "AI CPU"),
    TestSpec("memory", "RAM — пропускная способность копирования", "Memory", ("quick", "quick_diag", "standard", "stress"), "gb_per_sec", 16.0, "higher", 0.7, True, "Read + write traffic; временный буфер.", "MEMORY"),
    TestSpec("memory_random", "RAM Random — случайный доступ", "Memory", ("standard",), "accesses_per_sec", 150_000, "higher", 0.45, True, "Случайные записи/чтения по буферу RAM.", "MEMORY"),
    TestSpec("storage", "Storage Sequential — чтение и запись", "Storage", ("quick", "quick_diag", "standard"), "mb_per_sec", 700.0, "higher", 0.6, True, "Последовательная запись + fsync + чтение.", "STORAGE"),
    TestSpec("storage_random", "Storage Random — mixed 4K I/O", "Storage", ("standard",), "iops", 1500.0, "higher", 0.45, True, "Случайные блоки 4 KiB, чтение/запись.", "STORAGE"),
    TestSpec("gpu", "AI GPU — FP32 GEMM", "AI GPU", ("quick", "standard", "vision"), "tflops", 0.5, "higher", 0.8, True, "PyTorch CUDA/ROCm FP32 matrix multiplication.", "AI GPU"),
    TestSpec("gpu_fp16", "AI GPU — FP16 GEMM", "AI GPU", ("standard", "vision"), "tflops", 1.0, "higher", 0.55, True, "FP16 throughput; device must support this precision.", "AI GPU"),
    TestSpec("gpu_bf16", "AI GPU — BF16 GEMM", "AI GPU", ("standard", "vision"), "tflops", 1.0, "higher", 0.45, True, "BF16 throughput; device/runtime support is checked.", "AI GPU"),
    TestSpec("gpu_memory", "AI GPU — device memory bandwidth", "AI GPU", ("standard", "vision"), "gb_per_sec", 100.0, "higher", 0.5, True, "GPU device-to-device tensor copy.", "AI GPU"),
    TestSpec("multi_gpu_concurrent", "Multi-GPU — concurrent accelerator throughput", "AI GPU", ("standard", "vision", "stress"), "tflops", 1.0, "higher", 0.45, True, "Concurrent GEMM across all PyTorch CUDA/ROCm devices.", "AI GPU"),
    TestSpec("ai_cpu", "AI CPU — Qwen inference, GPU offload disabled", "AI CPU", ("quick", "standard", "llm"), "tokens_per_sec", 3.0, "higher", 1.0, True, "Ollama num_gpu=0; same canonical model as AI GPU.", "AI CPU"),
    TestSpec("ai_gpu", "AI GPU — Qwen inference with GPU offload", "AI GPU", ("quick", "standard", "llm"), "tokens_per_sec", 12.0, "higher", 1.0, True, "Ollama maximum GPU layer offload; VRAM use must be confirmed.", "AI GPU"),
    TestSpec("llm", "LLM — standard local generation", "Inference", ("standard", "llm"), "tokens_per_sec", 8.0, "higher", 0.0, True, "Legacy model-agnostic inference row; excluded from VIAISCORE to avoid mixing models.", "LLM"),
    TestSpec("large_model", "Large Models — selected model / offload", "Inference", ("large",), "tokens_per_sec", None, "higher", 0.0, True, "Model is selected and downloaded only after the user requests it.", "LLM"),
    TestSpec("long_context", "Long Context — 1K / 4K / 8K context sweep", "Inference", ("standard", "llm", "large"), "tokens_per_sec", None, "higher", 0.0, True, "Measures prefill/decode behavior at several requested context sizes.", "LLM"),
    TestSpec("concurrency", "Concurrency — parallel local generation", "Serving", ("standard", "llm", "large"), "requests_per_sec", 0.20, "higher", 0.55, True, "Four concurrent local requests; server queuing is included.", "SERVING"),
    TestSpec("embeddings_v2", "Embeddings — real embedding throughput", "RAG", ("standard", "rag_semantic"), "texts_per_sec", 12.0, "higher", 0.65, True, "Ollama embeddings; canonical qwen3-embedding:0.6b.", "RAG"),
    TestSpec("rag_semantic", "RAG Retrieval — Recall@1 / @5 / MRR", "RAG", ("standard", "rag_semantic"), "queries_per_sec", 4.0, "higher", 0.8, True, "Actual Qwen embeddings + cosine retrieval on known-answer corpus.", "RAG"),
    TestSpec("rag_pipeline", "RAG End-to-End — retrieve + generate + exact match", "RAG", ("standard", "rag_semantic"), "queries_per_sec", 0.10, "higher", 0.8, True, "Embedding retrieval and local LLM answer validation.", "RAG"),
    TestSpec("vision_pretrained", "Vision — pretrained MobileNetV3-Small inference", "Vision", ("standard", "vision"), "images_per_sec", 30.0, "higher", 0.45, True, "Canonical compact pretrained ImageNet classifier; synthetic inputs; performance only.", "VISION"),
    TestSpec("vision_resnet50", "Vision — pretrained ResNet50 inference", "Vision", ("standard", "vision"), None, None, "higher", 0.0, True, "Deeper pretrained ImageNet classifier; reported as specialist metric, not yet in generic score.", "VISION"),
    TestSpec("vision_efficientnet_b0", "Vision — pretrained EfficientNet-B0 inference", "Vision", ("standard", "vision"), None, None, "higher", 0.0, True, "EfficientNet classification workload with official pretrained weights.", "VISION"),
    TestSpec("vision_ssdlite320", "Vision — SSDLite320 object detection", "Vision", ("standard", "vision"), None, None, "higher", 0.0, True, "Pretrained object-detection model; measures image throughput, not detection accuracy.", "VISION"),
    TestSpec("onnx_accel", "ONNX Accelerator — execution provider test", "Accelerator", ("standard", "vision"), "inferences_per_sec", None, "higher", 0.0, True, "ONNX Runtime provider test; provider name is recorded, not included in generic score.", "ACCELERATOR"),
    TestSpec("npu", "NPU — QNN / OpenVINO NPU execution provider", "NPU", ("standard", "vision"), "inferences_per_sec", None, "higher", 0.0, True, "Only a confirmed NPU execution provider is counted; no CPU fallback is mislabeled as NPU.", "NPU"),
    TestSpec("lora", "LoRA — low-rank adapter training microbenchmark", "Fine-tuning", ("finetune",), "samples_per_sec", None, "higher", 0.0, True, "Synthetic frozen-base LoRA training; separate from pretrained-model quality testing.", "FINE-TUNING"),
    TestSpec("qlora", "QLoRA — real 4-bit Qwen3 mini fine-tuning", "Fine-tuning", ("finetune",), "tokens_per_sec", None, "higher", 0.0, True, "Requires CUDA + Transformers + PEFT + bitsandbytes; downloads Qwen3-0.6B after confirmation.", "FINE-TUNING"),
    TestSpec("energy", "Energy — power / energy telemetry", "Energy", ("stress",), None, None, "lower", 0.0, True, "Intel RAPL or NVIDIA SMI power telemetry; scope is reported.", "POWER"),
    TestSpec("thermal", "Thermal — temperature under sustained load", "Stability", ("stress",), None, None, "lower", 0.0, True, "psutil sensor or NVIDIA SMI temperature.", "STABILITY"),
    TestSpec("stress", "Stress — sustained CPU load", "Stability", ("stress",), None, None, "higher", 0.0, True, "Long-duration load; not included in VIAISCORE.", "STABILITY"),
)

TEST_BY_ID = {test.id: test for test in TESTS}

PROFILES: dict[str, tuple[str, ...]] = {
    "quick": ("cpu", "cpu_multi", "ai_cpu_gemm", "ai_cpu_int8", "memory", "storage", "gpu", "ai_cpu", "ai_gpu"),
    "quick_diag": ("cpu", "memory", "storage"),
    "standard": (
        "cpu", "cpu_multi", "ai_cpu_gemm", "ai_cpu_int8", "memory", "memory_random", "storage", "storage_random",
        "gpu", "gpu_fp16", "gpu_bf16", "gpu_memory", "multi_gpu_concurrent", "ai_cpu", "ai_gpu",
        "embeddings_v2", "rag_semantic", "rag_pipeline", "vision_pretrained", "vision_resnet50",
        "vision_efficientnet_b0", "vision_ssdlite320", "onnx_accel", "npu", "concurrency", "long_context",
    ),
    "extended": (
        "cpu", "cpu_multi", "ai_cpu_gemm", "ai_cpu_int8", "memory", "memory_random", "storage", "storage_random",
        "gpu", "gpu_fp16", "gpu_bf16", "gpu_memory", "multi_gpu_concurrent", "ai_cpu", "ai_gpu",
        "embeddings_v2", "rag_semantic", "rag_pipeline", "vision_pretrained", "vision_resnet50",
        "vision_efficientnet_b0", "vision_ssdlite320", "onnx_accel", "npu", "concurrency", "long_context",
    ),
    "llm": ("ai_cpu", "ai_gpu", "llm", "long_context", "concurrency"),
    "rag": ("embeddings_v2", "rag_semantic", "rag_pipeline"),
    "vision": ("vision_pretrained", "vision_resnet50", "vision_efficientnet_b0", "vision_ssdlite320", "onnx_accel", "npu", "gpu", "gpu_fp16", "gpu_bf16", "gpu_memory", "multi_gpu_concurrent"),
    "finetune": ("lora", "qlora"),
    "large": ("large_model", "long_context", "concurrency"),
    "stress": ("stress", "thermal", "energy"),
}
