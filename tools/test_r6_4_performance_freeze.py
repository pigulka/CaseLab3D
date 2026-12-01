"""R6.4 — read-only performance freeze harness.

Standalone benchmark/acceptance harness.  It intentionally defines no pytest
``test_*`` functions so the frozen canonical suite remains 306 tests.  Each
heavy benchmark runs in a fresh Python process and the aggregate command exits
non-zero if a frozen R6 performance invariant is violated.
"""
from __future__ import annotations

import hashlib
import json
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
R61 = json.loads((ROOT / "docs" / "archive" / "R6_1_BASELINE_METRICS.json").read_text(encoding="utf-8"))
R62 = json.loads((ROOT / "docs" / "archive" / "R6_2_METRICS.json").read_text(encoding="utf-8"))
R63 = json.loads((ROOT / "docs" / "archive" / "R6_3_METRICS.json").read_text(encoding="utf-8"))
R61_SCRIPT = ROOT / "tools" / "test_r6_1_performance_benchmark.py"
COMPLEX_PROJECT = ROOT / "verification" / "TEST3_Z115_VARIANT_BASE.caselab.json"


def _run_json(cmd: list[str], prefix: str, timeout: int = 180) -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    proc = subprocess.run(cmd, cwd=ROOT, env=env, text=True, capture_output=True,
                          timeout=timeout, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"probe RC={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    lines = [line for line in proc.stdout.splitlines() if line.startswith(prefix)]
    if not lines:
        raise RuntimeError(f"missing {prefix!r} in probe output: {proc.stdout!r}")
    return json.loads(lines[-1].split("=", 1)[1])


def probe_patch() -> dict[str, Any]:
    return _run_json([sys.executable, str(R61_SCRIPT), "--probe", "patch"], "R6_PROBE_JSON=")


def probe_memory() -> dict[str, Any]:
    return _run_json([sys.executable, str(R61_SCRIPT), "--probe", "memory"], "R6_PROBE_JSON=")


def probe_scad() -> dict[str, Any]:
    return _run_json([sys.executable, str(R61_SCRIPT), "--probe", "scad"], "R6_PROBE_JSON=")


class _Loop:
    def call_later(self, _delay_ms: int, _callback):
        return None


def _async_probe_payload() -> dict[str, Any]:
    from caselab_core.async_exporter import AsyncExporter, AsyncExportJob
    import caselab_web_server as web

    project = json.loads(COMPLEX_PROJECT.read_text(encoding="utf-8"))
    # Warm imports/lazy tables before measuring the actual worker preparation.
    web.generate_scad_via_core(project, "assembly", False)

    caller_thread = threading.get_ident()
    observed: dict[str, Any] = {}
    exporter = AsyncExporter(_Loop())
    try:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            scad_path = td_path / "input.scad"
            target = td_path / "result.stl"
            helper = td_path / "fake_renderer.py"
            helper.write_text(
                "import pathlib,sys\n"
                "a=sys.argv\n"
                "p=pathlib.Path(a[a.index('-o')+1])\n"
                "p.write_bytes(b'R6.4-freeze-output')\n",
                encoding="utf-8",
            )

            def prepare() -> None:
                observed["thread_id"] = threading.get_ident()
                t0 = time.perf_counter()
                code = web.generate_scad_via_core(project, "assembly", False)
                scad_path.write_text(code, encoding="utf-8")
                observed["prepare_ms"] = (time.perf_counter() - t0) * 1000.0
                observed["code_bytes"] = len(code.encode("utf-8"))
                observed["code_sha256"] = hashlib.sha256(code.encode("utf-8")).hexdigest()

            job = AsyncExportJob(
                "stl",
                [[sys.executable, str(helper), "-o", str(target), str(scad_path)]],
                target,
                30.0,
                lambda _result: None,
                prepare=prepare,
            )
            t0 = time.perf_counter()
            exporter.submit(job)
            submit_ms = (time.perf_counter() - t0) * 1000.0
            exporter.queue.join()
            history = exporter.stats()["history"]
            if not history:
                raise RuntimeError("AsyncExporter did not record a result")
            result = history[-1]
            return {
                "submit_ms": submit_ms,
                "prepare_ms": float(observed.get("prepare_ms", 0.0)),
                "caller_thread_id": caller_thread,
                "prepare_thread_id": int(observed.get("thread_id", -1)),
                "prepare_off_caller_thread": int(observed.get("thread_id", -1)) != caller_thread,
                "success": bool(result.success),
                "elapsed_ms": float(result.elapsed_s) * 1000.0,
                "code_bytes": int(observed.get("code_bytes", 0)),
                "code_sha256": str(observed.get("code_sha256", "")),
            }
    finally:
        exporter.shutdown()
        exporter.worker.join(timeout=2.0)


def probe_async() -> dict[str, Any]:
    return _run_json([sys.executable, str(Path(__file__).resolve()), "--async-probe"], "R6_ASYNC_JSON=")


def _pct_change(old: float, new: float) -> float:
    return ((new - old) / old * 100.0) if old else 0.0


def aggregate() -> dict[str, Any]:
    patch = probe_patch()
    memory = probe_memory()
    scad = probe_scad()
    async_metric = probe_async()

    r61_patch = float(R61["metrics"]["patch_params_1000"]["shared_core_timing"]["mean_ms"])
    r62_patch = float(R62["metrics"]["patch_params_1000"]["shared_core_timing"]["mean_ms"])
    current_patch = float(patch["shared_core_timing"]["mean_ms"])
    r61_mem = R61["metrics"]["complex_geometry_peak_memory"]
    r62_mem = R62["metrics"]["complex_geometry_peak_memory"]

    checks = {
        # Keep at least 70% of the R6.1 gain; this is intentionally tolerant of machine noise.
        "patch_keeps_major_speedup": current_patch < r61_patch * 0.30,
        # R6.4 should stay in the R6.2 performance band (25% machine/noise allowance).
        "patch_no_material_regression_vs_r62": current_patch <= r62_patch * 1.25,
        "async_submit_nonblocking": float(async_metric["submit_ms"]) < 5.0,
        "async_prepare_off_caller": bool(async_metric["prepare_off_caller_thread"]),
        "async_job_success": bool(async_metric["success"]),
        # tracemalloc is deterministic enough for a tight guard; RSS sampling is noisier.
        "python_peak_memory_stable": int(memory["python_peak_bytes"]) <= int(r62_mem["python_peak_bytes"] * 1.15),
        "rss_peak_memory_stable": int(memory["rss_peak_delta_bytes"]) <= max(4 * 1024 * 1024, int(r62_mem["rss_peak_delta_bytes"] * 4)),
        "scad_generation_valid": int(scad["code_bytes"]) > 10000 and len(scad["code_sha256"]) == 64,
    }

    return {
        "schema": 1,
        "baseline": "R6.3",
        "patch_params": {
            "r6_1_mean_ms": r61_patch,
            "r6_2_mean_ms": r62_patch,
            "r6_4_mean_ms": current_patch,
            "r6_1_to_r6_4_speedup_x": r61_patch / current_patch,
            "r6_1_to_r6_4_reduction_pct": -_pct_change(r61_patch, current_patch),
            "r6_2_to_r6_4_change_pct": _pct_change(r62_patch, current_patch),
            "current_probe": patch,
        },
        "async_export": {
            "r6_3_recorded_submit_ms": float(R63["worker_handoff"]["submit_ms"]),
            "r6_3_recorded_prepare_ms": float(R63["worker_handoff"]["real_scad_prepare_ms"]),
            "r6_4_probe": async_metric,
        },
        "memory": {
            "r6_1": r61_mem,
            "r6_2": r62_mem,
            "r6_4": memory,
            "python_peak_change_vs_r62_pct": _pct_change(float(r62_mem["python_peak_bytes"]), float(memory["python_peak_bytes"])),
            "rss_delta_change_vs_r62_pct": _pct_change(float(r62_mem["rss_peak_delta_bytes"]), float(memory["rss_peak_delta_bytes"])),
        },
        "scad_warm": scad,
        "checks": checks,
        "all_checks_pass": all(checks.values()),
    }


if __name__ == "__main__" and "--async-probe" in sys.argv:
    print("R6_ASYNC_JSON=" + json.dumps(_async_probe_payload(), sort_keys=True), flush=True)
elif __name__ == "__main__":
    metrics = aggregate()
    print("R6_4_METRICS_JSON=" + json.dumps(metrics, sort_keys=True), flush=True)
    raise SystemExit(0 if metrics["all_checks_pass"] else 1)
