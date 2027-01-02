from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import subprocess
import sys


def _cpu_model_name() -> str | None:
    candidate = platform.processor().strip()
    if candidate and candidate.lower() not in {"", "unknown"}:
        return candidate
    if platform.system() == "Linux":
        try:
            with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as handle:
                lines = handle.readlines()
            # Prefer the stable CPU model fields. The x86 "processor: 0" entry
            # is only a logical-core index and must never be treated as a model.
            for key in ("model name", "hardware", "processor"):
                for line in lines:
                    if line.lower().startswith(key) and ":" in line:
                        value = line.split(":", 1)[1].strip()
                        if value and not value.isdigit():
                            return value
        except OSError:
            pass
    if platform.system() == "Darwin":
        try:
            value = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True, timeout=3).strip()
            return value or None
        except Exception:
            pass
    return None


def _physical_memory() -> int | None:
    try:
        import psutil  # type: ignore
        return int(psutil.virtual_memory().total)
    except Exception:
        pass
    if platform.system() == "Linux":
        try:
            for line in open("/proc/meminfo", encoding="ascii"):
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
        except OSError:
            pass
    if platform.system() == "Windows":
        try:
            import ctypes
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
        except Exception:
            pass
    if platform.system() == "Darwin":
        try:
            output = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=3)
            return int(output.strip())
        except Exception:
            pass
    return None



def _cpu_details() -> tuple[int | None, float | None]:
    """Return non-identifying CPU topology and frequency details when available."""
    try:
        import psutil  # type: ignore
        physical = psutil.cpu_count(logical=False)
        frequencies = psutil.cpu_freq()
        frequency = float(frequencies.max or frequencies.current) if frequencies else None
        return (int(physical) if physical else None, round(frequency, 1) if frequency else None)
    except Exception:
        return None, None


def _available_memory() -> int | None:
    try:
        import psutil  # type: ignore
        return int(psutil.virtual_memory().available)
    except Exception:
        pass
    if platform.system() == "Linux":
        try:
            for line in open("/proc/meminfo", encoding="ascii"):
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
        except OSError:
            pass
    if platform.system() == "Windows":
        try:
            import ctypes
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullAvailPhys)
        except Exception:
            pass
    return None

def _nvidia_gpus() -> tuple[list[dict], int | None]:
    try:
        output = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            text=True, stderr=subprocess.DEVNULL, timeout=4,
        )
        devices = []
        total_vram = 0
        for line in output.splitlines():
            if not line.strip():
                continue
            parts = [part.strip() for part in line.split(",", 1)]
            name = parts[0]
            memory_mib = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
            total_vram += memory_mib * 1024 * 1024
            devices.append({"vendor": "NVIDIA", "name": name, "vram_bytes": memory_mib * 1024 * 1024})
        return devices, total_vram or None
    except Exception:
        return [], None



def _torch_accelerators() -> tuple[list[dict], int | None, str | None, bool]:
    """Detect accelerator devices through PyTorch, including Jetson CUDA without nvidia-smi."""
    try:
        import torch  # type: ignore
        devices: list[dict] = []
        total_memory = 0
        backend = None
        if torch.cuda.is_available():
            is_rocm = bool(getattr(torch.version, "hip", None))
            vendor = "AMD" if is_rocm else "NVIDIA"
            backend = "AMD ROCm (PyTorch)" if is_rocm else "NVIDIA CUDA (PyTorch)"
            for index in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(index)
                memory = int(getattr(props, "total_memory", 0) or 0)
                total_memory += memory
                devices.append({
                    "vendor": vendor,
                    "name": str(getattr(props, "name", f"{vendor} GPU {index}")),
                    "vram_bytes": memory,
                })
            return devices, total_memory or None, backend, bool(devices)
        mps = getattr(getattr(torch, "backends", None), "mps", None)
        if mps is not None and mps.is_available():
            return [{"vendor": "Apple", "name": "Apple Metal (MPS)", "vram_bytes": 0}], None, "Apple Metal (PyTorch MPS)", True
    except Exception:
        pass
    return [], None, None, False


def _onnx_providers() -> list[str]:
    try:
        import onnxruntime as ort  # type: ignore
        return list(ort.get_available_providers())
    except Exception:
        return []


def detect_hardware() -> dict:
    nvidia_devices, vram_bytes = _nvidia_gpus()
    torch_devices, torch_vram, torch_backend, torch_gpu_detected = _torch_accelerators()
    providers = _onnx_providers()
    torch_available = importlib.util.find_spec("torch") is not None
    cpu_physical_cores, cpu_frequency_mhz = _cpu_details()
    gpu_backend = None
    gpu_detected = bool(nvidia_devices) or torch_gpu_detected
    gpu_devices = nvidia_devices or torch_devices
    # Jetson-class aarch64 NVIDIA modules use shared unified memory; counting
    # CUDA-visible memory again on top of RAM would overestimate model headroom.
    gpu_memory_shared = platform.machine().lower() in {"aarch64", "arm64"} and any(
        item.get("vendor") == "NVIDIA" for item in gpu_devices
    )
    if nvidia_devices:
        gpu_backend = "NVIDIA CUDA (nvidia-smi detected)"
    elif torch_gpu_detected:
        gpu_backend = torch_backend
        vram_bytes = torch_vram
    elif shutil.which("rocminfo") or shutil.which("rocm-smi"):
        gpu_detected, gpu_backend = True, "AMD ROCm (tool detected)"
    elif "DmlExecutionProvider" in providers:
        gpu_detected, gpu_backend = True, "DirectML (ONNX Runtime provider)"
    elif "CoreMLExecutionProvider" in providers:
        gpu_backend = "CoreML (ONNX Runtime provider)"
    prefix = os.environ.get("PREFIX", "")
    is_termux = bool(os.environ.get("TERMUX_VERSION") or "/com.termux/" in prefix or prefix.endswith("/com.termux/files/usr"))
    return {
        "os_family": "Android (Termux)" if is_termux else platform.system(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "cpu_model": _cpu_model_name(),
        "cpu_physical_cores": cpu_physical_cores,
        "cpu_frequency_mhz": cpu_frequency_mhz,
        "python_version": platform.python_version(),
        "logical_cpu_count": os.cpu_count() or 1,
        "ram_bytes": _physical_memory(),
        "ram_available_bytes": _available_memory(),
        "gpu_detected": gpu_detected,
        "gpu_backend": gpu_backend,
        "gpu_devices": gpu_devices,
        "gpu_vram_bytes": vram_bytes,
        "gpu_memory_shared": gpu_memory_shared,
        "torch_available": torch_available,
        "psutil_available": importlib.util.find_spec("psutil") is not None,
        "ollama_cli_available": shutil.which("ollama") is not None,
        "onnxruntime_available": bool(providers),
        "onnx_providers": providers,
        "qai_appbuilder_available": importlib.util.find_spec("qai_appbuilder") is not None,
        "tensorrt_available": "TensorrtExecutionProvider" in providers,
    }


def _hardware_signature(hardware: dict) -> dict:
    """Stable capability signature; intentionally excludes serials and network identity."""
    devices = sorted(
        (str(item.get("vendor", "")), str(item.get("name", "")), int(item.get("vram_bytes", 0) or 0))
        for item in hardware.get("gpu_devices", [])
    )
    return {
        "os_family": hardware.get("os_family"),
        "architecture": hardware.get("architecture"),
        "cpu_model": hardware.get("cpu_model"),
        "logical_cpu_count": hardware.get("logical_cpu_count"),
        "ram_bytes": hardware.get("ram_bytes"),
        "gpu_devices": devices,
        "gpu_backend": hardware.get("gpu_backend"),
        "gpu_memory_shared": hardware.get("gpu_memory_shared"),
    }


def ensure_local_profile(data_dir):
    """Create a local profile and rotate its UUID when the detected hardware changes."""
    import json
    import uuid
    from pathlib import Path
    path = Path(data_dir) / "hardware_profile.json"
    hardware = detect_hardware()
    signature = _hardware_signature(hardware)
    if path.exists():
        try:
            profile = json.loads(path.read_text(encoding="utf-8"))
            if profile.get("profile_uuid"):
                old_signature = profile.get("hardware_signature") or _hardware_signature(profile.get("hardware", {}))
                if old_signature != signature:
                    # Keeps old benchmark history in SQLite but prevents cross-device aggregation.
                    profile["profile_uuid"] = str(uuid.uuid4())
                profile["hardware"] = hardware
                profile["hardware_signature"] = signature
                path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
                return profile
        except (OSError, json.JSONDecodeError):
            pass
    profile = {"profile_uuid": str(uuid.uuid4()), "hardware": hardware, "hardware_signature": signature}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    return profile
