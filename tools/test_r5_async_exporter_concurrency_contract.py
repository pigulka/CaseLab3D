"""R5.4 — kontrakt współbieżności i izolacji AsyncExporter.

Test nie uruchamia OpenSCAD ani Tkintera. Sprawdza realny worker, kolejkę,
blokady, anulowanie, staging ExportFileSystemPort i przekazanie callbacków
z wątku roboczego do bezpiecznej kolejki UI.
"""
from __future__ import annotations

import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Callable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.async_exporter import AsyncExporter, AsyncExportJob, AsyncExportResult
from caselab_runtime.export_context import ExportExecutionContext


class ManualEventLoop:
    """Deterministyczny odpowiednik widget.after() bez GUI."""

    def __init__(self) -> None:
        self.scheduled: list[tuple[int, Callable[[], None]]] = []

    def call_later(self, delay_ms: int, callback: Callable[[], None]) -> str:
        self.scheduled.append((int(delay_ms), callback))
        return f"event-{len(self.scheduled)}"

    def fire_next(self) -> None:
        if not self.scheduled:
            raise AssertionError("Brak zaplanowanego callbacku UI")
        _delay, callback = self.scheduled.pop(0)
        callback()


class DummyHost:
    pass


class AsyncExporterConcurrencyContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.loop = ManualEventLoop()
        self.context = ExportExecutionContext.from_host(DummyHost())
        # R5.4: AsyncExporter ma używać dokładnie portu z ExportExecutionContext.
        self.exporter = AsyncExporter(self.loop, storage=self.context.fs)
        self.addCleanup(self._shutdown)

    def _shutdown(self) -> None:
        self.exporter.shutdown(cancel=True)
        self.exporter.worker.join(timeout=3.0)
        self.assertFalse(self.exporter.worker.is_alive())

    def _job(self, index: int, *, kind: str = "stl", callback=None) -> AsyncExportJob:
        target = self.root / f"job_{index}" / f"result_{index}.{kind}"
        target.parent.mkdir(parents=True, exist_ok=True)
        return AsyncExportJob(
            kind=kind,
            commands=[["openscad", "-o", str(target), f"input_{index}.scad"]],
            output_path=target,
            timeout=5.0,
            callback=callback or (lambda _result: None),
            metadata={"index": index},
        )

    @staticmethod
    def _success(job: AsyncExportJob) -> AsyncExportResult:
        return AsyncExportResult(
            job_id=job.job_id,
            kind=job.kind,
            output_path=job.output_path,
            success=True,
            returncode=0,
            metadata=dict(job.metadata),
        )

    def test_exporter_uses_exact_filesystem_port_from_export_execution_context(self) -> None:
        self.assertIs(self.exporter._storage, self.context.fs)

    def test_simultaneous_submit_is_race_free_and_worker_remains_single_execution_lane(self) -> None:
        active = 0
        max_active = 0
        active_lock = threading.Lock()
        executed: list[str] = []
        callbacks: list[str] = []
        callback_threads: list[int] = []
        main_thread = threading.get_ident()

        def fake_execute(job: AsyncExportJob) -> AsyncExportResult:
            nonlocal active, max_active
            with active_lock:
                active += 1
                max_active = max(max_active, active)
            try:
                time.sleep(0.01)
                executed.append(job.job_id)
                return self._success(job)
            finally:
                with active_lock:
                    active -= 1

        self.exporter._execute = fake_execute  # type: ignore[method-assign]

        jobs = []
        for index, kind in enumerate(("scad", "stl", "png") * 4):
            def done(result, *, _kind=kind):
                callbacks.append(result.job_id)
                callback_threads.append(threading.get_ident())
            jobs.append(self._job(index, kind=kind, callback=done))

        barrier = threading.Barrier(len(jobs) + 1)
        submit_errors: list[BaseException] = []

        def submitter(job: AsyncExportJob) -> None:
            try:
                barrier.wait(timeout=2.0)
                self.exporter.submit(job)
            except BaseException as exc:  # diagnostyka race w teście
                submit_errors.append(exc)

        threads = [threading.Thread(target=submitter, args=(job,)) for job in jobs]
        for thread in threads:
            thread.start()
        barrier.wait(timeout=2.0)
        for thread in threads:
            thread.join(timeout=2.0)

        self.assertEqual(submit_errors, [])
        self.assertTrue(all(not thread.is_alive() for thread in threads))

        self.exporter.queue.join()

        self.assertEqual(max_active, 1, "AsyncExporter ma jeden kontrolowany lane wykonawczy")
        self.assertEqual(set(executed), {job.job_id for job in jobs})
        self.assertEqual(len(executed), len(jobs))
        self.assertEqual(len({job.job_id for job in jobs}), len(jobs))

        # Worker nie może uruchamiać callbacków UI bezpośrednio.
        self.assertEqual(callbacks, [])
        self.loop.fire_next()
        self.assertEqual(set(callbacks), {job.job_id for job in jobs})
        self.assertEqual(callback_threads, [main_thread] * len(jobs))

    def test_cancel_releases_current_job_and_does_not_poison_next_queued_job(self) -> None:
        first_started = threading.Event()
        second_started = threading.Event()

        first = self._job(1, kind="stl")
        second = self._job(2, kind="png")

        def fake_execute(job: AsyncExportJob) -> AsyncExportResult:
            if job.job_id == first.job_id:
                first_started.set()
                deadline = time.monotonic() + 2.0
                while not self.exporter._cancel_event.wait(0.01):
                    if time.monotonic() >= deadline:
                        raise AssertionError("cancel_current() nie dotarł do aktywnego zadania")
                return self.exporter._cancelled_result(job, time.monotonic(), 1)
            second_started.set()
            # Event anulowania musi zostać wyczyszczony przed następnym jobem.
            self.assertFalse(self.exporter._cancel_event.is_set())
            return self._success(job)

        self.exporter._execute = fake_execute  # type: ignore[method-assign]
        self.exporter.submit(first)
        self.exporter.submit(second)

        self.assertTrue(first_started.wait(timeout=1.0))
        self.assertTrue(self.exporter.cancel_current())
        self.exporter.queue.join()

        self.assertTrue(second_started.is_set())
        history = {result.job_id: result for result in self.exporter.stats()["history"]}
        self.assertTrue(history[first.job_id].cancelled)
        self.assertFalse(history[first.job_id].success)
        self.assertTrue(history[second.job_id].success)
        self.assertIsNone(self.exporter._current_job)
        self.assertIsNone(self.exporter._current_process)

    def test_each_job_gets_unique_staging_path_and_cleanup_isolated_from_other_jobs(self) -> None:
        jobs = [self._job(10, kind="stl"), self._job(11, kind="png"), self._job(12, kind="scad")]
        stage_paths: list[Path] = []

        def fake_execute_staged(staged_job: AsyncExportJob) -> AsyncExportResult:
            stage = Path(staged_job.output_path)
            stage_paths.append(stage)
            self.context.fs.store_text(stage, staged_job.job_id, encoding="utf-8")
            return self._success(staged_job)

        self.exporter._execute_staged = fake_execute_staged  # type: ignore[method-assign]

        for job in jobs:
            self.exporter.submit(job)
        self.exporter.queue.join()

        self.assertEqual(len(stage_paths), len(jobs))
        self.assertEqual(len(set(stage_paths)), len(jobs))
        for job, stage in zip(jobs, stage_paths):
            self.assertEqual(stage.parent, job.output_path.parent)
            self.assertEqual(stage.suffix, job.output_path.suffix)
            self.assertFalse(stage.exists(), f"Staging nie został posprzątany: {stage}")
            self.assertTrue(job.output_path.exists())
            self.assertEqual(job.output_path.read_text(encoding="utf-8"), job.job_id)

    def test_post_export_callback_is_deferred_from_worker_to_ui_queue(self) -> None:
        main_thread = threading.get_ident()
        callback_threads: list[int] = []
        callback_results: list[AsyncExportResult] = []

        job = self._job(
            20,
            kind="png",
            callback=lambda result: (
                callback_threads.append(threading.get_ident()),
                callback_results.append(result),
            ),
        )
        self.exporter._execute = self._success  # type: ignore[method-assign]
        self.exporter.submit(job)
        self.exporter.queue.join()

        self.assertEqual(callback_results, [])
        self.loop.fire_next()

        self.assertEqual(len(callback_results), 1)
        self.assertEqual(callback_results[0].job_id, job.job_id)
        self.assertEqual(callback_threads, [main_thread])
        self.assertNotEqual(main_thread, self.exporter.worker.ident)


if __name__ == "__main__":
    unittest.main(verbosity=2)
