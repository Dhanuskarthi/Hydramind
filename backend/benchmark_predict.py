"""
Benchmark cold vs warm /api/v1/predict latency and process RSS memory.

Usage:
    cd backend
    .\\venv\\Scripts\\python.exe benchmark_predict.py
"""
from __future__ import annotations

import asyncio
import ctypes
import os
import time
import tracemalloc

from app.routers.predict import _PREDICT_CACHE, predict_flood_risk


def _get_rss_mb() -> float:
    """Return current process RSS memory in MB (Windows & POSIX)."""
    if os.name == "nt":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        hproc = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.GetProcessMemoryInfo(hproc, ctypes.byref(pmc), pmc.cb):
            return pmc.WorkingSetSize / (1024 * 1024)
    try:
        import resource  # type: ignore[import-not-found]
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        return 0.0


async def main():
    tracemalloc.start()
    _PREDICT_CACHE.clear()
    rss_before = _get_rss_mb()

    t0 = time.perf_counter()
    res_cold = await predict_flood_risk(district_name="Wayanad", include_unet=False, satellite_image=None)
    cold_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    res_warm = await predict_flood_risk(district_name="Wayanad", include_unet=False, satellite_image=None)
    warm_ms = (time.perf_counter() - t1) * 1000.0

    _, peak_py_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss_after = _get_rss_mb()

    print(f"District: {res_cold['district']} | Cells: {res_cold['pipeline_metadata']['total_cells']}")
    print(f"Cold /predict (disk grid cache + live Open-Meteo): {cold_ms:.1f} ms")
    print(f"Warm /predict (in-memory BoundedTTLCache):         {warm_ms:.3f} ms (cells={res_warm['pipeline_metadata']['total_cells']})")
    print(f"Process RSS before: {rss_before:.1f} MB | after: {rss_after:.1f} MB (Render free-tier limit: 512 MB)")
    print(f"Python peak traced alloc: {peak_py_bytes / (1024 * 1024):.2f} MB")


if __name__ == "__main__":
    asyncio.run(main())
