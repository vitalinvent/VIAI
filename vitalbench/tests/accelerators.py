from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

from ..models import TestResult


def _torch():
    try:
        import torch  # type: ignore
        return torch
    except Exception:
        return None


def gpu_test(test_id: str, matrix_size: int = 1024, iterations: int = 12) -> TestResult:
    return gpu_precision_test(test_id, "fp32", matrix_size, iterations)


def gpu_precision_test(test_id: str, precision: str = "fp32", matrix_size: int = 1536, iterations: int = 10) -> TestResult:
    torch = _torch()
    if torch is None:
        return TestResult(test_id, "SKIP", {}, "PyTorch не установлен; CUDA/ROCm direct benchmark недоступен.")
    if not torch.cuda.is_available():
        return TestResult(test_id, "SKIP", {}, "GPU backend PyTorch не обнаружен (CUDA/ROCm).")
    dtype_map = {"fp32": torch.float32, "fp16": torch.float16}
    if hasattr(torch, "bfloat16"):
        dtype_map["bf16"] = torch.bfloat16
    if precision not in dtype_map:
        return TestResult(test_id, "SKIP", {}, f"Тип точности {precision} не поддерживается PyTorch.")
    device = torch.device("cuda:0")
    n = max(256, min(matrix_size, 3072))
    dtype = dtype_map[precision]
    try:
        if precision == "bf16" and hasattr(torch.cuda, "is_bf16_supported") and not torch.cuda.is_bf16_supported():
            return TestResult(test_id, "SKIP", {}, "GPU не поддерживает BF16 в текущем драйвере/runtime.")
        a = torch.randn((n, n), device=device, dtype=dtype)
        b = torch.randn((n, n), device=device, dtype=dtype)
        for _ in range(3):
            c = torch.matmul(a, b)
        torch.cuda.synchronize(device)
        start = time.perf_counter()
        for _ in range(max(3, iterations)):
            c = torch.matmul(a, b)
        torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - start
        loops = max(3, iterations)
        tflops = (2.0 * n ** 3 * loops) / max(elapsed, 1e-9) / 1e12
        props = torch.cuda.get_device_properties(device)
        return TestResult(test_id, "PASS", {
            "tflops": tflops, "device_name": props.name, "matrix_size": n,
            "iterations": loops, "precision": precision.upper(), "checksum": float(c[0, 0].item()),
        }, f"GPU dense GEMM, {precision.upper()}, warm-up and device synchronization included; device={props.name}.", elapsed)
    except RuntimeError as exc:
        message = str(exc)
        status = "SKIP" if any(key in message.lower() for key in ("out of memory", "not implemented", "unsupported")) else "FAIL"
        return TestResult(test_id, status, {}, f"GPU {precision.upper()} workload: {type(exc).__name__}: {message[:600]}", time.perf_counter() - start if 'start' in locals() else 0.0)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"GPU {precision.upper()} test failed: {type(exc).__name__}: {exc}", time.perf_counter() - start if 'start' in locals() else 0.0)


def gpu_memory_test(test_id: str, size_mib: int = 256, iterations: int = 8) -> TestResult:
    torch = _torch()
    if torch is None or not torch.cuda.is_available():
        return TestResult(test_id, "SKIP", {}, "Для GPU memory bandwidth нужен PyTorch с CUDA/ROCm.")
    device = torch.device("cuda:0")
    elements = max(32, size_mib) * 1024 * 1024 // 4
    try:
        source = torch.rand(elements, device=device, dtype=torch.float32)
        target = torch.empty_like(source)
        for _ in range(2):
            target.copy_(source)
        torch.cuda.synchronize(device)
        start = time.perf_counter()
        loops = max(2, iterations)
        for _ in range(loops):
            target.copy_(source)
        torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - start
        gb_s = (elements * 4 * 2 * loops) / max(elapsed, 1e-9) / (1024 ** 3)
        return TestResult(test_id, "PASS", {
            "gb_per_sec": gb_s, "buffer_mib": size_mib, "iterations": loops,
            "device_name": torch.cuda.get_device_name(0), "checksum": float(target[0].item()),
        }, "GPU device-to-device tensor copy; allocation excluded from timed section.", elapsed)
    except Exception as exc:
        return TestResult(test_id, "SKIP" if "out of memory" in str(exc).lower() else "FAIL", {}, f"GPU memory test: {type(exc).__name__}: {exc}")


def multi_gpu_test(test_id: str, matrix_size: int = 1024, iterations: int = 10) -> TestResult:
    torch = _torch()
    if torch is None:
        return TestResult(test_id, "SKIP", {}, "PyTorch не установлен.")
    if not torch.cuda.is_available() or torch.cuda.device_count() < 2:
        return TestResult(test_id, "SKIP", {}, "Для Multi-GPU нужны минимум две CUDA/ROCm GPU, видимые PyTorch.")
    count = torch.cuda.device_count()

    def run_one(index: int) -> tuple[float, str]:
        device = torch.device(f"cuda:{index}")
        n = max(256, min(matrix_size, 2048))
        a = torch.randn((n, n), device=device, dtype=torch.float32)
        b = torch.randn((n, n), device=device, dtype=torch.float32)
        for _ in range(2):
            c = torch.matmul(a, b)
        torch.cuda.synchronize(device)
        start = time.perf_counter()
        loops = max(3, iterations)
        for _ in range(loops):
            c = torch.matmul(a, b)
        torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - start
        return (2.0 * n ** 3 * loops) / max(elapsed, 1e-9) / 1e12, torch.cuda.get_device_name(index)

    start = time.perf_counter()
    try:
        # Workloads are launched concurrently; score reflects aggregate concurrent throughput.
        with ThreadPoolExecutor(max_workers=count) as pool:
            results = list(pool.map(run_one, range(count)))
        elapsed = time.perf_counter() - start
        return TestResult(test_id, "PASS", {
            "tflops": sum(item[0] for item in results), "gpu_count": count,
            "devices": [item[1] for item in results], "wall_time_s": elapsed,
        }, "Concurrent per-device FP32 GEMM; aggregate throughput is measured under simultaneous load.", elapsed)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"Multi-GPU concurrent test failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)


def vision_test(
    test_id: str,
    force_device: str | None = None,
    batch_size: int = 8,
    iterations: int = 10,
    model_name: str = "mobilenet_v3_small",
) -> TestResult:
    """Run pretrained torchvision classification/detection models on the best available device."""
    try:
        import torch  # type: ignore
        from torchvision import models  # type: ignore
    except Exception as exc:
        return TestResult(test_id, "SKIP", {}, f"Нужны совместимые PyTorch и torchvision: {type(exc).__name__}: {exc}")

    cuda_available = bool(torch.cuda.is_available())
    mps_backend = getattr(getattr(torch, "backends", None), "mps", None)
    mps_available = bool(mps_backend is not None and mps_backend.is_available())
    if force_device == "cuda" and not cuda_available:
        return TestResult(test_id, "SKIP", {}, "CUDA/ROCm GPU не обнаружен для Vision GPU test.")
    if force_device == "mps" and not mps_available:
        return TestResult(test_id, "SKIP", {}, "Apple Metal/MPS backend недоступен.")
    if force_device == "cuda":
        device = torch.device("cuda:0")
    elif force_device == "mps":
        device = torch.device("mps")
    elif cuda_available:
        device = torch.device("cuda:0")
    elif mps_available:
        device = torch.device("mps")
    else:
        device = torch.device("cpu")

    classification_models = {
        "mobilenet_v3_small": (models.mobilenet_v3_small, models.MobileNet_V3_Small_Weights.DEFAULT, "MobileNetV3-Small", 224),
        "resnet50": (models.resnet50, models.ResNet50_Weights.DEFAULT, "ResNet50", 224),
        "efficientnet_b0": (models.efficientnet_b0, models.EfficientNet_B0_Weights.DEFAULT, "EfficientNet-B0", 224),
    }
    try:
        if model_name in classification_models:
            factory, weights, display_name, image_size = classification_models[model_name]
            model = factory(weights=weights).eval().to(device)
            batch = torch.randn(batch_size, 3, image_size, image_size, device=device)
            with torch.no_grad():
                for _ in range(2):
                    output = model(batch)
                if device.type == "cuda":
                    torch.cuda.synchronize(device)
                elif device.type == "mps":
                    torch.mps.synchronize()
                start = time.perf_counter()
                loops = max(3, iterations)
                for _ in range(loops):
                    output = model(batch)
                if device.type == "cuda":
                    torch.cuda.synchronize(device)
                elif device.type == "mps":
                    torch.mps.synchronize()
                elapsed = time.perf_counter() - start
            classes = int(output.shape[-1])
        elif model_name == "ssdlite320":
            from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights, ssdlite320_mobilenet_v3_large  # type: ignore
            weights = SSDLite320_MobileNet_V3_Large_Weights.DEFAULT
            model = ssdlite320_mobilenet_v3_large(weights=weights).eval().to(device)
            images = [torch.rand(3, 320, 320, device=device) for _ in range(max(1, batch_size))]
            with torch.no_grad():
                for _ in range(2):
                    output = model(images)
                if device.type == "cuda":
                    torch.cuda.synchronize(device)
                elif device.type == "mps":
                    torch.mps.synchronize()
                start = time.perf_counter()
                loops = max(3, iterations)
                for _ in range(loops):
                    output = model(images)
                if device.type == "cuda":
                    torch.cuda.synchronize(device)
                elif device.type == "mps":
                    torch.mps.synchronize()
                elapsed = time.perf_counter() - start
            classes = len(output[0].get("labels", [])) if output else 0
            display_name = "SSDLite320-MobileNetV3-Large"
        else:
            return TestResult(test_id, "SKIP", {}, f"Неизвестный Vision workload: {model_name}")

        count = batch_size * loops
        device_name = torch.cuda.get_device_name(0) if device.type == "cuda" else str(device)
        return TestResult(test_id, "PASS", {
            "images_per_sec": count / max(elapsed, 1e-9), "device": str(device),
            "device_name": device_name, "batch_size": batch_size, "iterations": loops,
            "model": display_name, "weights": "official pretrained torchvision weights",
            "output_items": classes,
        }, f"{display_name} pretrained inference; official weights are downloaded on first use if absent. Synthetic inputs are used; quality/accuracy is not scored.", elapsed)
    except Exception as exc:
        message = f"Vision benchmark failed: {type(exc).__name__}: {exc}"
        download_related = any(word in str(exc).lower() for word in ("download", "urlopen", "connection", "network"))
        return TestResult(test_id, "SKIP" if download_related or "out of memory" in str(exc).lower() else "FAIL", {}, message, time.perf_counter() - start if 'start' in locals() else 0.0)


def onnx_accelerator_test(test_id: str, npu_only: bool = False) -> TestResult:
    try:
        import numpy as np  # type: ignore
        import onnx  # type: ignore
        import onnxruntime as ort  # type: ignore
        from onnx import TensorProto, helper, numpy_helper  # type: ignore
    except Exception as exc:
        return TestResult(test_id, "SKIP", {}, f"Для ONNX/ускорителя нужны onnx и onnxruntime: {type(exc).__name__}: {exc}")
    providers = ort.get_available_providers()
    if npu_only:
        if "QNNExecutionProvider" in providers:
            provider = "QNNExecutionProvider"
            import os
            backend_name = "QnnHtp.dll" if os.name == "nt" else "libQnnHtp.so"
            provider_options = {"backend_path": backend_name}
        elif "OpenVINOExecutionProvider" in providers:
            provider = "OpenVINOExecutionProvider"
            provider_options = {"device_type": "NPU"}
        else:
            try:
                import importlib.util
                qai_available = importlib.util.find_spec("qai_appbuilder") is not None
            except Exception:
                qai_available = False
            hint = (
                " QAI AppBuilder обнаружен, но ONNX Runtime QNN Execution Provider не зарегистрирован; "
                "одного наличия Python-пакета недостаточно, чтобы подтвердить реальное выполнение на Hexagon NPU."
                if qai_available else " Установите совместимый QAIRT/QNN backend (для Radxa Q6A — QAI AppBuilder/onnxruntime_qnn)."
            )
            return TestResult(test_id, "SKIP", {"available_providers": providers, "qai_appbuilder_detected": qai_available},
                              f"NPU provider не найден. Доступные ONNX providers: {', '.join(providers)}.{hint}")
    else:
        # CPUExecutionProvider is intentionally excluded: a CPU fallback must not be reported as an accelerator.
        order = ["TensorrtExecutionProvider", "CUDAExecutionProvider", "ROCMExecutionProvider", "DmlExecutionProvider", "CoreMLExecutionProvider"]
        provider = next((name for name in order if name in providers), None)
        provider_options = {}
        if not provider:
            return TestResult(test_id, "SKIP", {"available_providers": providers},
                              "ONNX Runtime не обнаружил GPU execution provider; CPU fallback не засчитывается как accelerator.")

    # Build a self-contained deterministic ONNX graph; no external model download is needed.
    a = np.random.default_rng(42).standard_normal((512, 512)).astype(np.float32)
    b = np.random.default_rng(43).standard_normal((512, 512)).astype(np.float32)
    x = helper.make_tensor_value_info("x", TensorProto.FLOAT, [512, 512])
    y = helper.make_tensor_value_info("y", TensorProto.FLOAT, [512, 512])
    initializer = numpy_helper.from_array(b, name="weights")
    node = helper.make_node("MatMul", ["x", "weights"], ["y"])
    graph = helper.make_graph([node], "viaiscore-matmul", [x], [y], [initializer])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    model.ir_version = min(model.ir_version, 9)
    try:
        options = ort.SessionOptions()
        if npu_only:
            # Fail instead of silently assigning unsupported nodes to CPU.
            options.add_session_config_entry("session.disable_cpu_ep_fallback", "1")
        session = ort.InferenceSession(
            model.SerializeToString(), sess_options=options,
            providers=[(provider, provider_options)] if provider_options else [provider],
        )
        active = session.get_providers()
        if provider not in active:
            return TestResult(test_id, "SKIP", {"available_providers": providers, "active_providers": active},
                              f"Запрошенный provider {provider} не стал активным; CPU fallback не засчитывается.")
        for _ in range(2):
            session.run(None, {"x": a})
        start = time.perf_counter()
        loops = 20
        output = None
        for _ in range(loops):
            output = session.run(None, {"x": a})[0]
        elapsed = time.perf_counter() - start
        return TestResult(test_id, "PASS", {
            "inferences_per_sec": loops / max(elapsed, 1e-9), "provider": provider,
            "available_providers": providers, "active_providers": active, "matrix_size": 512,
            "checksum": float(output[0, 0]) if output is not None else 0.0,
        }, f"ONNX FP32 MatMul executed with accelerator provider {provider}; CPU fallback disabled for NPU runs.", elapsed)
    except Exception as exc:
        status = "SKIP" if npu_only or any(word in str(exc).lower() for word in ("not available", "not supported", "out of memory")) else "FAIL"
        return TestResult(test_id, status, {"provider": provider},
                          f"ONNX provider {provider} could not execute the test graph: {type(exc).__name__}: {exc}")


def npu_test(test_id: str) -> TestResult:
    return onnx_accelerator_test(test_id, npu_only=True)
