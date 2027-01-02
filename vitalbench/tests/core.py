from __future__ import annotations

import math
import os
import random
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ..models import TestResult


def cpu_test(test_id: str, duration_s: float = 0.8) -> TestResult:
    start = time.perf_counter()
    deadline = start + max(0.15, duration_s)
    x = 0x12345678
    iterations = 0
    while time.perf_counter() < deadline:
        x = (1664525 * x + 1013904223) & 0xFFFFFFFF
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        iterations += 1
    elapsed = time.perf_counter() - start
    return TestResult(test_id, "PASS", {"ops_per_sec": iterations / elapsed, "iterations": iterations, "checksum": x}, "CPU integer + bit-mixing loop; one process.", elapsed)


def _cpu_worker(duration_s: float) -> tuple[int, int]:
    start = time.perf_counter()
    deadline = start + duration_s
    x = 0x9E3779B9
    count = 0
    while time.perf_counter() < deadline:
        x = (1103515245 * x + 12345) & 0xFFFFFFFF
        x ^= (x << 7) & 0xFFFFFFFF
        x ^= x >> 11
        count += 1
    return count, x


def cpu_multi_test(test_id: str, duration_s: float = 0.55, workers: int | None = None) -> TestResult:
    try:
        configured_limit = int(os.environ.get("VIAI_CPU_WORKERS", "8"))
    except ValueError:
        configured_limit = 8
    configured_limit = max(1, min(configured_limit, 8))
    workers = max(1, min(workers or (os.cpu_count() or 1), configured_limit))
    start = time.perf_counter()
    try:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(_cpu_worker, [max(0.2, duration_s)] * workers))
        elapsed = time.perf_counter() - start
        total = sum(item[0] for item in results)
        return TestResult(test_id, "PASS", {
            "ops_per_sec": total / max(elapsed, 1e-9), "workers": workers,
            "iterations": total, "checksum": sum(item[1] for item in results) & 0xFFFFFFFF,
        }, "Multiprocess CPU workload; scales across logical processors, capped at 8 workers for repeatability.", elapsed)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"Multiprocess CPU test failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)


def ai_cpu_gemm_test(test_id: str, size: int = 1024, iterations: int = 5) -> TestResult:
    """Dense FP32 GEMM on CPU using NumPy/BLAS; the primary AI-CPU arithmetic test."""
    start = time.perf_counter()
    try:
        import numpy as np  # type: ignore
    except Exception:
        return TestResult(test_id, "SKIP", {}, "Для воспроизводимого AI CPU GEMM нужен NumPy; установите numpy.")
    try:
        rng = np.random.default_rng(42)
        n = max(256, min(size, 2048))
        a = rng.standard_normal((n, n), dtype=np.float32)
        b = rng.standard_normal((n, n), dtype=np.float32)
        # Warm-up avoids measuring one-time BLAS dispatch.
        _ = a @ b
        t0 = time.perf_counter()
        checksum = 0.0
        for _ in range(max(2, iterations)):
            c = a @ b
            checksum += float(c[0, 0])
        elapsed = time.perf_counter() - t0
        operations = 2.0 * n ** 3 * max(2, iterations)
        gflops = operations / max(elapsed, 1e-9) / 1e9
        return TestResult(test_id, "PASS", {
            "gflops": gflops, "matrix_size": n, "iterations": max(2, iterations),
            "precision": "FP32", "checksum": checksum,
        }, "AI CPU: FP32 dense matrix multiplication through NumPy/BLAS. BLAS thread count is not modified.", time.perf_counter() - start)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"AI CPU GEMM failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)



def ai_cpu_int8_test(test_id: str, size: int = 512, iterations: int = 2) -> TestResult:
    """Integer matrix multiplication on CPU (INT8 x INT8 -> INT32)."""
    start = time.perf_counter()
    try:
        import numpy as np  # type: ignore
    except Exception:
        return TestResult(test_id, "SKIP", {}, "Для AI CPU INT8 GEMM нужен NumPy.")
    try:
        rng = np.random.default_rng(2026)
        n = max(256, min(size, 2048))
        a = rng.integers(-8, 8, size=(n, n), dtype=np.int8)
        b = rng.integers(-8, 8, size=(n, n), dtype=np.int8)
        # NumPy accumulates int8 products into int32 on supported builds.
        warmup = a @ b
        if warmup.dtype != np.int32:
            a32, b32 = a.astype(np.int32), b.astype(np.int32)
            warmup = a32 @ b32
            operation = lambda: a32 @ b32
        else:
            operation = lambda: a @ b
        loops = max(2, iterations)
        t0 = time.perf_counter()
        checksum = 0
        for _ in range(loops):
            out = operation()
            checksum = (checksum + int(out[0, 0])) & 0xFFFFFFFF
        elapsed = time.perf_counter() - t0
        gops = (2.0 * n ** 3 * loops) / max(elapsed, 1e-9) / 1e9
        return TestResult(test_id, "PASS", {
            "gops": gops, "matrix_size": n, "iterations": loops,
            "precision": "INT8xINT8->INT32", "accumulator_dtype": str(out.dtype),
            "checksum": checksum,
        }, "AI CPU integer GEMM; INT8 operands with integer accumulation. This is a compute microbenchmark, not model inference.", elapsed)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"AI CPU INT8 GEMM failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)

def memory_test(test_id: str, size_mib: int = 128, rounds: int = 8) -> TestResult:
    size = max(16, size_mib) * 1024 * 1024
    try:
        source = bytearray((i & 0xFF for i in range(size)))
        target = bytearray(size)
    except (MemoryError, OverflowError) as exc:
        return TestResult(test_id, "SKIP", {}, f"Недостаточно памяти для буфера {size_mib} MiB: {exc}")
    start = time.perf_counter()
    checksum = 0
    for _ in range(max(2, rounds)):
        target[:] = source
        checksum ^= target[(size // 2)]
    elapsed = time.perf_counter() - start
    gb_s = (size * max(2, rounds) * 2) / elapsed / (1024 ** 3)
    return TestResult(test_id, "PASS", {"gb_per_sec": gb_s, "buffer_mib": size_mib, "rounds": max(2, rounds), "checksum": checksum}, "RAM copy workload (read + write traffic).", elapsed)


def memory_random_test(test_id: str, size_mib: int = 64, accesses: int = 500_000) -> TestResult:
    size = max(16, size_mib) * 1024 * 1024
    try:
        data = bytearray(size)
    except MemoryError:
        return TestResult(test_id, "SKIP", {}, f"Не удалось выделить {size_mib} MiB для random memory test.")
    rng = random.Random(90125)
    offsets = [rng.randrange(size) for _ in range(accesses)]
    start = time.perf_counter()
    checksum = 0
    for index, offset in enumerate(offsets):
        data[offset] = (data[offset] + index + 1) & 0xFF
        checksum = (checksum + data[offset]) & 0xFFFFFFFF
    elapsed = time.perf_counter() - start
    return TestResult(test_id, "PASS", {
        "accesses_per_sec": accesses / max(elapsed, 1e-9), "accesses": accesses,
        "buffer_mib": size_mib, "checksum": checksum,
    }, "Random byte-write/read workload across a memory buffer; useful for latency-sensitive access patterns.", elapsed)


def storage_test(test_id: str, size_mib: int = 128) -> TestResult:
    size = max(16, size_mib) * 1024 * 1024
    block = bytes((i & 0xFF for i in range(1024 * 1024)))
    path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix="viaiscore-storage-", delete=False) as handle:
            path = Path(handle.name)
            start = time.perf_counter()
            for _ in range(max(1, size // len(block))):
                handle.write(block)
            handle.flush()
            os.fsync(handle.fileno())
            write_elapsed = time.perf_counter() - start
            handle.seek(0)
            checksum = 0
            read_start = time.perf_counter()
            while chunk := handle.read(1024 * 1024):
                checksum ^= chunk[len(chunk) // 2]
            read_elapsed = time.perf_counter() - read_start
        total_elapsed = write_elapsed + read_elapsed
        return TestResult(test_id, "PASS", {
            "mb_per_sec": size_mib / max(write_elapsed, 1e-9),
            "read_mb_per_sec": size_mib / max(read_elapsed, 1e-9),
            "write_duration_s": write_elapsed, "read_duration_s": read_elapsed,
            "file_mib": size_mib, "checksum": checksum,
        }, "Sequential temporary-file write + fsync + read; the temporary file is deleted.", total_elapsed)
    except OSError as exc:
        return TestResult(test_id, "FAIL", {}, f"Storage test failed: {type(exc).__name__}: {exc}")
    finally:
        if path:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass


def storage_random_test(test_id: str, size_mib: int = 64, block_size: int = 4096, operations: int = 12_000) -> TestResult:
    size = max(16, size_mib) * 1024 * 1024
    rng = random.Random(271828)
    path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix="viaiscore-random-io-", delete=False) as handle:
            path = Path(handle.name)
            handle.truncate(size)
            handle.flush()
            os.fsync(handle.fileno())
            start = time.perf_counter()
            checksum = 0
            for i in range(operations):
                offset = rng.randrange(0, size - block_size + 1)
                offset -= offset % block_size
                handle.seek(offset)
                if i % 2:
                    payload = handle.read(block_size)
                    checksum ^= payload[0] if payload else 0
                else:
                    payload = bytes([i & 0xFF]) * block_size
                    handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
            elapsed = time.perf_counter() - start
        return TestResult(test_id, "PASS", {
            "iops": operations / max(elapsed, 1e-9), "operations": operations,
            "block_bytes": block_size, "file_mib": size_mib, "checksum": checksum,
        }, "Mixed random 4 KiB read/write operations on a temporary file; cache effects remain part of the measured system behavior.", elapsed)
    except OSError as exc:
        return TestResult(test_id, "FAIL", {}, f"Random storage test failed: {type(exc).__name__}: {exc}")
    finally:
        if path:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
