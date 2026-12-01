"""R6.1 — read-only performance and memory baseline.

This module intentionally does not modify production code.  The benchmark uses
one fixed, complex CaseLab project so R6.2/R6.3 can compare the same workload.
Timing values are observations, not hard pass/fail budgets: CI/container speed
is not a product contract.  The tests assert correctness and completeness of
measurements while emitting machine-readable ``R6_METRIC`` records.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import statistics
import subprocess
import sys
import threading
import time
import tracemalloc
import unittest
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caselab_core.command_dispatcher import ProjectCommandDispatcher
from caselab_core.command_manifest import (
    CommandEnvelope,
    canonical_project_snapshot,
)
from caselab_geometry.parameter_contract import prepare_geometry_params

COMPLEX_PROJECT_PATH = ROOT / "verification" / "TEST3_Z115_VARIANT_BASE.caselab.json"
PATCH_ITERATIONS = 1000
CLONE_ITERATIONS = 1000
SNAPSHOT_ITERATIONS = 1000
SCAD_ITERATIONS = 5


def _complex_project() -> dict[str, Any]:
    return json.loads(COMPLEX_PROJECT_PATH.read_text(encoding="utf-8"))


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return float(ordered[index])


def _timing_summary_ms(samples_s: list[float]) -> dict[str, float]:
    values = [float(v) * 1000.0 for v in samples_s]
    return {
        "count": len(values),
        "total_ms": float(sum(values)),
        "mean_ms": float(statistics.fmean(values)) if values else 0.0,
        "median_ms": float(statistics.median(values)) if values else 0.0,
        "p95_ms": _percentile(values, 0.95),
        "p99_ms": _percentile(values, 0.99),
        "min_ms": float(min(values)) if values else 0.0,
        "max_ms": float(max(values)) if values else 0.0,
    }


def _measure(iterations: int, operation: Callable[[int], Any]) -> tuple[dict[str, float], Any]:
    samples: list[float] = []
    last: Any = None
    for index in range(iterations):
        start = time.perf_counter()
        last = operation(index)
        samples.append(time.perf_counter() - start)
    return _timing_summary_ms(samples), last


def _make_shared_core_api():
    # Imports stay local so the parameter/snapshot microbenchmarks do not pay for
    # controller construction unless they explicitly exercise the public API.
    from caselab_core.facade import ProjectCoreFacade
    from caselab_core.project_controller import ProjectController
    from caselab_core.scad_service import ScadService
    from caselab_core.shared_api import SharedCoreAPI
    from caselab_core.validation_services import (
        AssemblyValidationService, GeometryValidationService, ProjectValidationService,
    )

    controller = ProjectController(
        core=ProjectCoreFacade({}),
        scad_service=ScadService(lambda _params, _mode: "// r6 benchmark noop\n"),
        project_validation=ProjectValidationService(),
        assembly_validation=AssemblyValidationService(lambda _params: []),
        geometry_validation=GeometryValidationService(),
    )
    return SharedCoreAPI(controller, app_version="R6.1-benchmark")


def benchmark_patch_params(iterations: int = PATCH_ITERATIONS) -> dict[str, Any]:
    """Measure both core dispatcher and public SharedCoreAPI command response."""
    project = _complex_project()
    base_w = float(project.get("case_w", 80.0))

    dispatcher = ProjectCommandDispatcher(project)
    def core_operation(index: int):
        value = base_w + (0.125 if index % 2 == 0 else 0.250)
        return dispatcher.execute(
            CommandEnvelope(
                "project.patch_params",
                {"changes": {"case_w": value}},
                source="r6.1-benchmark",
            )
        )
    core_timing, core_last = _measure(iterations, core_operation)

    api = _make_shared_core_api()
    public_project = copy.deepcopy(project)
    public_samples: list[float] = []
    public_last = None
    for index in range(iterations):
        value = base_w + (0.125 if index % 2 == 0 else 0.250)
        start = time.perf_counter()
        public_last = api.dispatch_command({
            "project": public_project,
            "command": "project.patch_params",
            "payload": {"changes": {"case_w": value}},
            "source": "r6.1-benchmark",
        })
        public_samples.append(time.perf_counter() - start)
        public_project = public_last["result"]["snapshot"]
    shared_core_timing = _timing_summary_ms(public_samples)

    final_snapshot = public_last["result"]["snapshot"]
    return {
        "name": "patch_params_1000",
        "iterations": iterations,
        "project_source": str(COMPLEX_PROJECT_PATH.relative_to(ROOT)),
        "project_json_bytes": COMPLEX_PROJECT_PATH.stat().st_size,
        "dispatcher_timing": core_timing,
        "shared_core_timing": shared_core_timing,
        "shared_core_overhead_mean_ms": shared_core_timing["mean_ms"] - core_timing["mean_ms"],
        "final_fingerprint": public_last["result"]["fingerprint"],
        "final_case_w": float(final_snapshot["case_w"]),
        "snapshot_json_bytes": len(json.dumps(final_snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")),
        "dispatcher_final_fingerprint": core_last.fingerprint,
    }


def benchmark_parameter_contract(iterations: int = CLONE_ITERATIONS) -> dict[str, Any]:
    """Separate deepcopy cost from deepcopy+ParameterContract validation cost."""
    project = _complex_project()

    clone_timing, clone_last = _measure(iterations, lambda _i: copy.deepcopy(dict(project)))
    contract_timing, contract_last = _measure(iterations, lambda _i: prepare_geometry_params(project))

    # Contract must isolate nested state from the caller; benchmark correctness matters.
    original_holes = copy.deepcopy(project.get("holes", []))
    if contract_last.get("holes"):
        contract_last["holes"][0]["__r6_probe__"] = True
    isolated = project.get("holes", []) == original_holes

    return {
        "name": "parameter_clone_validation_1000",
        "iterations": iterations,
        "deepcopy_timing": clone_timing,
        "parameter_contract_timing": contract_timing,
        "validation_minus_clone_mean_ms": contract_timing["mean_ms"] - clone_timing["mean_ms"],
        "validation_minus_clone_median_ms": contract_timing["median_ms"] - clone_timing["median_ms"],
        "deepcopy_share_pct": (clone_timing["mean_ms"] / contract_timing["mean_ms"] * 100.0) if contract_timing["mean_ms"] else 0.0,
        "deepcopy_share_median_pct": (clone_timing["median_ms"] / contract_timing["median_ms"] * 100.0) if contract_timing["median_ms"] else 0.0,
        "isolated_nested_state": isolated,
    }


def benchmark_snapshot_json(iterations: int = SNAPSHOT_ITERATIONS) -> dict[str, Any]:
    """Measure canonical snapshot cloning and JSON transport serialize/deserialize separately."""
    project = _complex_project()

    snapshot_timing, snapshot = _measure(iterations, lambda _i: canonical_project_snapshot(project))
    encoded = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    serialize_timing, encoded_last = _measure(
        iterations,
        lambda _i: json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
    )
    deserialize_timing, decoded_last = _measure(iterations, lambda _i: json.loads(encoded))

    return {
        "name": "snapshot_json_roundtrip_1000",
        "iterations": iterations,
        "snapshot_timing": snapshot_timing,
        "serialize_timing": serialize_timing,
        "deserialize_timing": deserialize_timing,
        "roundtrip_mean_ms": snapshot_timing["mean_ms"] + serialize_timing["mean_ms"] + deserialize_timing["mean_ms"],
        "json_bytes": len(encoded_last.encode("utf-8")),
        "roundtrip_equal": canonical_project_snapshot(decoded_last) == canonical_project_snapshot(snapshot),
    }


def benchmark_scad_generation(iterations: int = SCAD_ITERATIONS) -> dict[str, Any]:
    """Measure warm complete SCAD string generation through the public Web->Core boundary."""
    import caselab_web_server as web

    project = _complex_project()
    # One explicit warm-up excludes module/lazy preset initialization from steady-state timing.
    warm = web.generate_scad_via_core(project, "assembly", False)
    timing, last = _measure(iterations, lambda _i: web.generate_scad_via_core(project, "assembly", False))
    return {
        "name": "scad_generation_warm",
        "iterations": iterations,
        "timing": timing,
        "warm_code_bytes": len(warm.encode("utf-8")),
        "code_bytes": len(last.encode("utf-8")),
        "code_sha256": hashlib.sha256(last.encode("utf-8")).hexdigest(),
        "warm_equals_measured": warm == last,
    }


def _rss_bytes() -> int:
    """Best-effort current RSS without adding a project dependency."""
    statm = Path("/proc/self/statm")
    if statm.exists():
        try:
            resident_pages = int(statm.read_text(encoding="ascii").split()[1])
            return resident_pages * int(os.sysconf("SC_PAGE_SIZE"))
        except Exception:
            pass
    try:
        import resource
        value = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        # Linux reports KiB, macOS reports bytes.
        return value * 1024 if sys.platform.startswith("linux") else value
    except Exception:
        return 0


def _memory_probe_payload() -> dict[str, Any]:
    # Imports and fixture load happen before baseline so the reported delta is the
    # generation workload, not Python/module startup.
    import caselab_web_server as web

    project = _complex_project()
    web.generate_scad_via_core(project, "assembly", False)  # warm lazy imports/caches

    baseline_rss = _rss_bytes()
    peak_rss = baseline_rss
    stop = threading.Event()

    def monitor() -> None:
        nonlocal peak_rss
        while not stop.is_set():
            peak_rss = max(peak_rss, _rss_bytes())
            time.sleep(0.001)
        peak_rss = max(peak_rss, _rss_bytes())

    thread = threading.Thread(target=monitor, name="r6-rss-monitor", daemon=True)
    tracemalloc.start()
    thread.start()
    start = time.perf_counter()
    try:
        code = web.generate_scad_via_core(project, "assembly", False)
    finally:
        elapsed = time.perf_counter() - start
        stop.set()
        thread.join(timeout=2.0)
    current_py, peak_py = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "name": "complex_geometry_peak_memory",
        "elapsed_ms": elapsed * 1000.0,
        "rss_baseline_bytes": baseline_rss,
        "rss_peak_bytes": peak_rss,
        "rss_peak_delta_bytes": max(0, peak_rss - baseline_rss),
        "python_current_bytes": current_py,
        "python_peak_bytes": peak_py,
        "code_bytes": len(code.encode("utf-8")),
        "code_sha256": hashlib.sha256(code.encode("utf-8")).hexdigest(),
    }


def benchmark_peak_memory() -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--memory-probe"],
        cwd=str(ROOT),
        env=env,
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"memory probe RC={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    lines = [line for line in proc.stdout.splitlines() if line.startswith("R6_MEMORY_JSON=")]
    if not lines:
        raise AssertionError(f"memory probe did not emit JSON: {proc.stdout!r}")
    return json.loads(lines[-1].split("=", 1)[1])



def _run_isolated_probe(name: str, *, timeout: int = 180) -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--probe", name],
        cwd=str(ROOT),
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"benchmark probe {name!r} RC={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    lines = [line for line in proc.stdout.splitlines() if line.startswith("R6_PROBE_JSON=")]
    if not lines:
        raise AssertionError(f"benchmark probe {name!r} did not emit JSON: {proc.stdout!r}")
    return json.loads(lines[-1].split("=", 1)[1])

def _emit(metric: dict[str, Any]) -> None:
    print("R6_METRIC=" + json.dumps(metric, ensure_ascii=False, sort_keys=True), flush=True)


class R61PerformanceBenchmarkTests(unittest.TestCase):
    def test_patch_params_1000_operations_baseline(self) -> None:
        metric = _run_isolated_probe("patch")
        _emit(metric)
        self.assertEqual(PATCH_ITERATIONS, metric["iterations"])
        self.assertGreater(metric["dispatcher_timing"]["mean_ms"], 0.0)
        self.assertGreater(metric["shared_core_timing"]["mean_ms"], 0.0)
        self.assertGreater(metric["snapshot_json_bytes"], 1000)
        self.assertEqual(64, len(metric["final_fingerprint"]))

    def test_parameter_contract_clone_and_validation_baseline(self) -> None:
        metric = benchmark_parameter_contract()
        _emit(metric)
        self.assertEqual(CLONE_ITERATIONS, metric["iterations"])
        self.assertTrue(metric["isolated_nested_state"])
        self.assertGreater(metric["deepcopy_timing"]["mean_ms"], 0.0)
        self.assertGreater(metric["parameter_contract_timing"]["mean_ms"], 0.0)

    def test_snapshot_json_serialization_deserialization_baseline(self) -> None:
        metric = benchmark_snapshot_json()
        _emit(metric)
        self.assertEqual(SNAPSHOT_ITERATIONS, metric["iterations"])
        self.assertTrue(metric["roundtrip_equal"])
        self.assertGreater(metric["json_bytes"], 1000)
        self.assertGreater(metric["roundtrip_mean_ms"], 0.0)

    def test_scad_string_generation_baseline(self) -> None:
        metric = _run_isolated_probe("scad")
        _emit(metric)
        self.assertEqual(SCAD_ITERATIONS, metric["iterations"])
        self.assertTrue(metric["warm_equals_measured"])
        self.assertGreater(metric["code_bytes"], 10000)
        self.assertEqual(64, len(metric["code_sha256"]))

    def test_complex_geometry_peak_memory_in_fresh_process(self) -> None:
        metric = benchmark_peak_memory()
        _emit(metric)
        self.assertGreater(metric["rss_baseline_bytes"], 0)
        self.assertGreaterEqual(metric["rss_peak_bytes"], metric["rss_baseline_bytes"])
        self.assertGreater(metric["python_peak_bytes"], 0)
        self.assertGreater(metric["code_bytes"], 10000)
        self.assertEqual(64, len(metric["code_sha256"]))


if __name__ == "__main__" and "--memory-probe" in sys.argv:
    print("R6_MEMORY_JSON=" + json.dumps(_memory_probe_payload(), sort_keys=True), flush=True)
elif __name__ == "__main__" and "--probe" in sys.argv:
    index = sys.argv.index("--probe")
    try:
        probe_name = sys.argv[index + 1]
    except IndexError as exc:
        raise SystemExit("--probe requires a name") from exc
    probes = {
        "patch": benchmark_patch_params,
        "parameter": benchmark_parameter_contract,
        "snapshot": benchmark_snapshot_json,
        "scad": benchmark_scad_generation,
        "memory": benchmark_peak_memory,
    }
    if probe_name not in probes:
        raise SystemExit(f"unknown probe: {probe_name}")
    print("R6_PROBE_JSON=" + json.dumps(probes[probe_name](), sort_keys=True), flush=True)
elif __name__ == "__main__":
    unittest.main(verbosity=2)
