"""R3.1 — kontrakt granicy asynchronicznego eksportera.

Krok jest wyłącznie diagnostyczno-testowy. Test zamraża istniejący kontrakt:
- import caselab_core.async_exporter pozostaje headless i nie ładuje UI/Tk,
- callbacki worker -> event loop są kolejkowane, a nie wykonywane w workerze,
- anulowanie zadania pozostaje nieblokujące i worker daje się deterministycznie zamknąć,
- staging dwóch równoległych instancji eksportera jest izolowany,
- reprezentatywny profil SCAD zachowuje bitowo stabilny fingerprint i wynik.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.async_exporter import AsyncExporter, AsyncExportJob, AsyncExportResult
from caselab_core.scad_engine_port import CompletedProcess, ProcessCancelledError
from caselab_core.scad_service import ScadGenerationContext, ScadService
from caselab_geometry.scad_generation import generate_round_scad


class ManualEventLoop:
    """Deterministyczna implementacja neutralnego call_later()."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._callbacks: list[tuple[int, object]] = []

    def call_later(self, delay_ms: int, callback):
        with self._lock:
            self._callbacks.append((int(delay_ms), callback))
        return len(self._callbacks)

    def fire_next(self) -> None:
        with self._lock:
            if not self._callbacks:
                raise AssertionError("Brak callbacku event-loop do wykonania")
            _delay, callback = self._callbacks.pop(0)
        callback()


class CancellingRunner:
    """Kontrolowany runner: pracuje do chwili ustawienia cancel_requested()."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.exited = threading.Event()

    def run_polled_capture(self, command, **kwargs):
        cancel_requested = kwargs["cancel_requested"]
        self.started.set()
        try:
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                if cancel_requested():
                    raise ProcessCancelledError(list(command))
                time.sleep(0.005)
            raise AssertionError("Synthetic runner nie otrzymał anulowania")
        finally:
            self.exited.set()

    @staticmethod
    def completed_process(command, returncode, stdout, stderr):
        return CompletedProcess(list(command), returncode, stdout, stderr)

    @staticmethod
    def terminate_process_tree(_process) -> None:
        return None


class R31AsyncExporterBoundaryTests(unittest.TestCase):
    def _make_exporter(self, loop: ManualEventLoop | None = None) -> tuple[ManualEventLoop, AsyncExporter]:
        event_loop = loop or ManualEventLoop()
        exporter = AsyncExporter(event_loop)
        self.addCleanup(self._close_exporter, exporter)
        return event_loop, exporter

    @staticmethod
    def _close_exporter(exporter: AsyncExporter) -> None:
        exporter.shutdown(cancel=True)
        exporter.worker.join(timeout=2.0)
        if exporter.worker.is_alive():
            raise AssertionError("Worker AsyncExporter pozostał żywy po shutdown().")

    @staticmethod
    def _wait_idle(exporter: AsyncExporter, timeout: float = 2.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not exporter.stats()["running"] and exporter.queue.unfinished_tasks == 0:
                return
            time.sleep(0.005)
        raise AssertionError("AsyncExporter nie osiągnął stanu idle w limicie czasu.")

    def test_import_async_exporter_is_headless_and_does_not_load_ui_or_tk(self) -> None:
        """Czysty import podmodułu core nie może inicjalizować UI/Tkinter."""
        code = r'''
import json, sys
import caselab_core.async_exporter
prefixes = ("caselab_ui", "tkinter", "customtkinter")
loaded = sorted(
    name for name in sys.modules
    if any(name == p or name.startswith(p + ".") for p in prefixes)
)
print(json.dumps(loaded))
'''
        env = dict(os.environ)
        for key in list(env):
            if key.startswith("CUA_DD_"):
                env.pop(key, None)
        for key in ("PYTHONSTARTUP", "PYTHONHOME", "PYTHONPATH", "PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
            env.pop(key, None)

        completed = subprocess.run(
            [sys.executable, "-S", "-c", code],
            cwd=PROJECT_ROOT,
            env=env,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout.strip()), [])

    def test_worker_callbacks_are_marshaled_to_event_loop_thread(self) -> None:
        """Progress/result nie mogą wykonywać kodu klienta bezpośrednio w workerze."""
        loop, exporter = self._make_exporter()
        main_thread = threading.get_ident()
        worker_threads: list[int] = []
        callback_threads: list[int] = []
        callback_kinds: list[str] = []

        def fake_execute(job: AsyncExportJob) -> AsyncExportResult:
            worker_threads.append(threading.get_ident())
            exporter._emit(job, "synthetic-progress", {"value": 50})
            return AsyncExportResult(
                job_id=job.job_id,
                kind=job.kind,
                output_path=job.output_path,
                success=True,
                returncode=0,
                metadata=dict(job.metadata),
            )

        def progress(stage: str, _payload: dict) -> None:
            callback_threads.append(threading.get_ident())
            callback_kinds.append(stage)

        def finished(_result: AsyncExportResult) -> None:
            callback_threads.append(threading.get_ident())
            callback_kinds.append("result")

        with tempfile.TemporaryDirectory(prefix="r3_1_callbacks_") as td:
            target = Path(td) / "unused.stl"
            job = AsyncExportJob(
                "stl", [["openscad", "-o", str(target), "input.scad"]],
                target, 5.0, finished, progress_callback=progress,
            )
            with patch.object(exporter, "_execute", side_effect=fake_execute):
                exporter.submit(job)
                self._wait_idle(exporter)

        # queued/progress/finished/result są nadal tylko w kolejce event-loop.
        self.assertEqual(callback_threads, [])
        self.assertEqual(len(worker_threads), 1)
        self.assertNotEqual(worker_threads[0], main_thread)

        loop.fire_next()
        self.assertTrue(callback_threads)
        self.assertTrue(all(thread_id == main_thread for thread_id in callback_threads))
        self.assertIn("synthetic-progress", callback_kinds)
        self.assertIn("result", callback_kinds)

    def test_cancel_is_nonblocking_event_loop_stays_responsive_and_worker_closes(self) -> None:
        """Cancel nie blokuje caller/event-loop, a worker kończy bez wycieku."""
        loop, exporter = self._make_exporter()
        runner = CancellingRunner()
        exporter._process_runner = runner
        sentinel: list[str] = []

        with tempfile.TemporaryDirectory(prefix="r3_1_cancel_") as td:
            target = Path(td) / "cancel.stl"
            job = AsyncExportJob(
                "stl", [["synthetic-openscad", "-o", str(target), "input.scad"]],
                target, 10.0, lambda _result: None,
            )
            exporter.submit(job)
            self.assertTrue(runner.started.wait(1.0), "Worker nie rozpoczął procesu testowego")

            # Event-loop może wykonać własny callback w czasie trwania renderu.
            exporter._after(lambda: sentinel.append("responsive"))
            loop.fire_next()
            self.assertIn("responsive", sentinel)

            started = time.perf_counter()
            self.assertTrue(exporter.cancel_current())
            cancel_elapsed = time.perf_counter() - started
            self.assertLess(cancel_elapsed, 0.10, "cancel_current() nie może czekać na proces")

            self.assertTrue(runner.exited.wait(1.0), "Runner nie zareagował na cancel")
            self._wait_idle(exporter)
            history = exporter.stats()["history"]
            self.assertTrue(history)
            self.assertTrue(history[-1].cancelled)
            self.assertFalse(target.exists())

        exporter.shutdown(cancel=True)
        exporter.worker.join(timeout=1.0)
        self.assertFalse(exporter.worker.is_alive())

    def test_parallel_exporters_use_unique_staging_paths_and_cleanup(self) -> None:
        """Równoległe instancje nie współdzielą plików stagingowych."""
        loop_a, exporter_a = self._make_exporter()
        loop_b, exporter_b = self._make_exporter()
        barrier = threading.Barrier(2)
        stages: dict[str, Path] = {}
        lock = threading.Lock()

        def execute_for(label: str, payload: bytes):
            def _execute(staged_job: AsyncExportJob) -> AsyncExportResult:
                stage = Path(staged_job.output_path)
                with lock:
                    stages[label] = stage
                barrier.wait(timeout=1.0)
                stage.write_bytes(payload)
                return AsyncExportResult(
                    job_id=staged_job.job_id,
                    kind=staged_job.kind,
                    output_path=stage,
                    success=True,
                    returncode=0,
                )
            return _execute

        with tempfile.TemporaryDirectory(prefix="r3_1_staging_") as td:
            root = Path(td)
            target_a = root / "alpha.stl"
            target_b = root / "beta.stl"
            job_a = AsyncExportJob("stl", [["openscad", "-o", str(target_a), "a.scad"]], target_a, 5.0, lambda _r: None)
            job_b = AsyncExportJob("stl", [["openscad", "-o", str(target_b), "b.scad"]], target_b, 5.0, lambda _r: None)

            with (
                patch.object(exporter_a, "_execute_staged", side_effect=execute_for("a", b"A-STL")),
                patch.object(exporter_b, "_execute_staged", side_effect=execute_for("b", b"B-STL")),
            ):
                exporter_a.submit(job_a)
                exporter_b.submit(job_b)
                self._wait_idle(exporter_a)
                self._wait_idle(exporter_b)

            self.assertEqual(set(stages), {"a", "b"})
            self.assertNotEqual(stages["a"], stages["b"])
            self.assertEqual(stages["a"].parent, root)
            self.assertEqual(stages["b"].parent, root)
            self.assertEqual(stages["a"].suffix, ".stl")
            self.assertEqual(stages["b"].suffix, ".stl")
            self.assertFalse(stages["a"].exists())
            self.assertFalse(stages["b"].exists())
            self.assertEqual(target_a.read_bytes(), b"A-STL")
            self.assertEqual(target_b.read_bytes(), b"B-STL")

        # Użycie zmiennych eliminuje przypadkowe "unused" i dokumentuje dwa loop-y.
        self.assertIsInstance(loop_a, ManualEventLoop)
        self.assertIsInstance(loop_b, ManualEventLoop)

    def test_representative_scad_profile_and_result_structure_are_bit_stable(self) -> None:
        """R2 baseline: parametry/fingerprint/SCAD i struktura wyniku są zamrożone."""
        params = {
            "case_shape": "round",
            "shell_construction_mode": "klasyczna BODY + LID",
            "round_d": 80.0,
            "case_w": 80.0,
            "case_l": 80.0,
            "case_h": 35.0,
            "round_wall": 2.4,
            "wall_front": 2.4,
            "wall_back": 2.4,
            "wall_left": 2.4,
            "wall_right": 2.4,
            "bottom": 2.4,
            "lid_th": 2.4,
            "lid_gap": 0.3,
            "lid_rim_h": 4.0,
            "lid_rim_wall": 1.6,
            "round_post_count": 4,
            "round_post_circle_d": 58.0,
            "body_post_d": 7.0,
            "body_post_h": 10.0,
            "body_post_hole_d": 2.8,
            "screw_head_d": 6.0,
            "clearance": 0.25,
            "body_posts": True,
            "lid_mount_holes": True,
            "fn": 48,
            "holes": [],
            "texts": [],
        }
        canonical_params = json.dumps(
            params, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        self.assertEqual(
            hashlib.sha256(canonical_params).hexdigest(),
            "a0b586bd42b6defd1b49aa5d469a6b9158ca3203b916e870afa6979e11f8c192",
        )

        context = ScadGenerationContext.from_params(
            params,
            "assembly",
            quality="production",
            preview_mode=False,
            selected_parts=("body", "lid"),
        )
        self.assertEqual(
            context.project.fingerprint(),
            "98844c49e5c2c73f0880bb45e3082dc2510ea20e87b2f28d381f6e0312551ce1",
        )
        self.assertEqual(
            context.fingerprint(),
            "650dadd253f9801c22c391f73550c875ccb5000cd16af992357a1ccca4f5e624",
        )

        service = ScadService(
            rectangular_generator=generate_round_scad,
            round_generator=generate_round_scad,
        )
        result = service.generate_result(context)

        self.assertEqual(result.mode, "assembly")
        self.assertEqual(result.builder_name, "round")
        self.assertEqual(result.project_fingerprint, context.project.fingerprint())
        self.assertEqual(
            result.code_sha256,
            "bc7839f9d00d6516c8957802a051be7c75194990b13fdc33901623f5baf793d4",
        )
        self.assertEqual(len(result.code.encode("utf-8")), 12604)
        self.assertEqual(
            result.build_stages,
            (
                "normalize_params", "add_header", "add_parameters", "add_body",
                "add_lid", "add_panels", "add_holes", "add_texts",
                "add_accessories", "add_export_dispatch", "legacy_geometry_adapter",
            ),
        )
        self.assertEqual(
            [field.name for field in dataclasses.fields(result)],
            [
                "code", "mode", "project_fingerprint", "code_sha256",
                "duration_ms", "builder_name", "build_stages",
            ],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
