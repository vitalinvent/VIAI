from __future__ import annotations

import glob
import os
import subprocess
import time

from ..models import TestResult


def _rapl_readings() -> list[tuple[str, int, int]]:
    values: list[tuple[str, int, int]] = []
    paths = glob.glob("/sys/class/powercap/intel-rapl:*/energy_uj") + glob.glob("/sys/class/powercap/amd-rapl:*/energy_uj")
    for energy_path in paths:
        base = os.path.dirname(energy_path)
        # Only package-level counters are summed; child core/DRAM counters may
        # already be included in the package counter and would double-count.
        if len(os.path.basename(base).split(":")) > 2:
            continue
        try:
            energy = int(open(energy_path, encoding="ascii").read().strip())
            max_path = os.path.join(base, "max_energy_range_uj")
            maximum = int(open(max_path, encoding="ascii").read().strip()) if os.path.exists(max_path) else 0
            values.append((energy_path, energy, maximum))
        except (OSError, ValueError):
            continue
    return values


def _nvidia_power() -> float | None:
    try:
        output = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL, text=True, timeout=3,
        )
        readings = [float(line.strip()) for line in output.splitlines() if line.strip()]
        return sum(readings) if readings else None
    except Exception:
        return None


def energy_test(test_id: str, duration_s: float = 4.0) -> TestResult:
    rapl_before = _rapl_readings()
    nvidia_before = _nvidia_power()
    start = time.perf_counter()
    deadline = start + duration_s
    x = 1
    while time.perf_counter() < deadline:
        x = (x * 1664525 + 1013904223) & 0xFFFFFFFF
        x ^= (x << 11) & 0xFFFFFFFF
    elapsed = time.perf_counter() - start
    rapl_after = _rapl_readings()
    if rapl_before and rapl_after:
        after_map = {path: energy for path, energy, _ in rapl_after}
        energy_uj = 0
        for path, before, maximum in rapl_before:
            if path in after_map:
                delta = after_map[path] - before
                if delta < 0 and maximum:
                    delta += maximum
                energy_uj += max(0, delta)
        joules = energy_uj / 1e6
        return TestResult(test_id, "PASS", {
            "energy_j": joules, "average_watts": joules / max(elapsed, 1e-9),
            "duration_s": elapsed, "sensor": "Intel RAPL", "checksum": x,
        }, "Energy measured through accessible Intel RAPL domains during CPU workload; sensor scope depends on platform firmware.", elapsed)
    nvidia_after = _nvidia_power()
    if nvidia_before is not None and nvidia_after is not None:
        average = (nvidia_before + nvidia_after) / 2.0
        return TestResult(test_id, "PASS", {
            "average_watts": average, "duration_s": elapsed, "sensor": "NVIDIA SMI instantaneous power samples",
            "power_before_w": nvidia_before, "power_after_w": nvidia_after, "checksum": x,
        }, "GPU power is sampled at the beginning and end of a CPU workload; it is an indicative power reading, not integrated whole-system energy.", elapsed)
    return TestResult(test_id, "SKIP", {}, "Нет доступного energy/power sensor: Intel RAPL или NVIDIA SMI power.draw.", elapsed)


def _temperatures() -> dict[str, float]:
    result: dict[str, float] = {}
    try:
        import psutil  # type: ignore
        for sensor, items in (psutil.sensors_temperatures() or {}).items():
            for item in items:
                if item.current is not None:
                    result[f"{sensor}:{item.label or 'sensor'}"] = float(item.current)
    except Exception:
        pass
    try:
        output = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL, text=True, timeout=3,
        )
        for index, value in enumerate(output.splitlines()):
            if value.strip():
                result[f"nvidia_gpu_{index}"] = float(value.strip())
    except Exception:
        pass
    return result


def thermal_test(test_id: str, duration_s: float = 10.0) -> TestResult:
    before = _temperatures()
    if not before:
        return TestResult(test_id, "SKIP", {}, "Температурные датчики недоступны через psutil или nvidia-smi.")
    start = time.perf_counter()
    deadline = start + duration_s
    x = 0xA5A5A5A5
    while time.perf_counter() < deadline:
        x = ((x << 5) ^ (x >> 3) ^ 0x9E3779B9) & 0xFFFFFFFF
    elapsed = time.perf_counter() - start
    after = _temperatures()
    common = set(before) & set(after)
    deltas = {key: after[key] - before[key] for key in common}
    return TestResult(test_id, "PASS", {
        "max_temperature_c": max(after.values()) if after else None,
        "max_delta_c": max(deltas.values()) if deltas else 0.0,
        "temperatures_before": before, "temperatures_after": after,
        "duration_s": elapsed, "checksum": x,
    }, "CPU sustained load with before/after temperature telemetry; throttling is not inferred unless OS telemetry exposes it.", elapsed)


def stress_test(test_id: str, duration_s: float = 60.0) -> TestResult:
    before = _temperatures()
    start = time.perf_counter()
    deadline = start + max(10.0, duration_s)
    x = 0xCAFEBABE
    iterations = 0
    while time.perf_counter() < deadline:
        for _ in range(1000):
            x = (1664525 * x + 1013904223) & 0xFFFFFFFF
            x ^= (x << 13) & 0xFFFFFFFF
            x ^= x >> 17
            iterations += 1
    elapsed = time.perf_counter() - start
    after = _temperatures()
    return TestResult(test_id, "PASS", {
        "ops_per_sec": iterations / max(elapsed, 1e-9), "iterations": iterations,
        "duration_s": elapsed, "temperatures_before": before,
        "temperatures_after": after, "max_temperature_c": max(after.values()) if after else None,
        "checksum": x,
    }, "Sustained CPU thermal/load test. It is intentionally excluded from VIAISCORE and requires explicit user confirmation.", elapsed)
