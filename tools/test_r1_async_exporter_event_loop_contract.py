"""R1.4.1 — Safety-Net pollingu callbacków UI w AsyncExporter.

Test jest testem charakterystyki istniejącego kodu R1.3.
Nie uruchamia Tkintera, OpenSCAD ani żadnego subprocessu produkcyjnego.
FakeWidget zapewnia wyłącznie deterministyczne after(delay_ms, callback).

Zakres:
- start pollingu 25 ms,
- brak synchronicznego wykonania callbacków,
- FIFO,
- ponowne planowanie pollingu,
- limit 100 callbacków na przebieg,
- izolacja wyjątku callbacku,
- zatrzymanie pollingu po shutdown(),
- przekazanie callbacku z wątku pomocniczego do pętli UI.
"""
from __future__ import annotations

import sys
import threading
import unittest
from pathlib import Path
from typing import Any, Callable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.async_exporter import AsyncExporter, AsyncExportJob
from caselab_ui.async_export_event_loop_adapter import TkAsyncExportEventLoopAdapter


class FakeWidget:
    """Minimalny, deterministyczny zamiennik widget.after()."""

    def __init__(self) -> None:
        self.after_calls: list[tuple[int, str]] = []
        self._callbacks: dict[str, Callable[[], Any]] = {}
        self._next_id = 1

    def after(self, delay_ms: int, callback: Callable[[], Any]) -> str:
        token = f"after-{self._next_id}"
        self._next_id += 1
        self.after_calls.append((int(delay_ms), token))
        self._callbacks[token] = callback
        return token

    @property
    def pending_tokens(self) -> list[str]:
        return list(self._callbacks.keys())

    def fire_next(self) -> Any:
        """Wykonuje dokładnie jeden najstarszy zaplanowany callback."""
        if not self._callbacks:
            raise AssertionError("FakeWidget: brak oczekującego callbacku")

        token = next(iter(self._callbacks))
        callback = self._callbacks.pop(token)
        return callback()


class AsyncExporterEventLoopContractTests(unittest.TestCase):
    def _make_exporter(self) -> tuple[FakeWidget, AsyncExporter]:
        widget = FakeWidget()
        exporter = AsyncExporter(TkAsyncExportEventLoopAdapter(widget))
        self.addCleanup(self._close_exporter, exporter)
        return widget, exporter

    @staticmethod
    def _close_exporter(exporter: AsyncExporter) -> None:
        """Kończy wyłącznie pusty worker testowy; nie dotyka subprocessów."""
        try:
            exporter.shutdown()
        finally:
            exporter.worker.join(timeout=1.0)

    def test_initialization_schedules_exactly_one_25ms_poll(self) -> None:
        widget, _exporter = self._make_exporter()

        self.assertEqual(len(widget.after_calls), 1)
        self.assertEqual(widget.after_calls[0][0], 25)
        self.assertEqual(len(widget.pending_tokens), 1)

    def test_after_queues_callback_without_synchronous_execution(self) -> None:
        widget, exporter = self._make_exporter()
        calls: list[str] = []

        exporter._after(lambda: calls.append("callback"))

        self.assertEqual(calls, [])
        self.assertEqual(len(widget.pending_tokens), 1)

        widget.fire_next()

        self.assertEqual(calls, ["callback"])

    def test_callbacks_are_drained_in_fifo_order(self) -> None:
        widget, exporter = self._make_exporter()
        calls: list[str] = []

        exporter._after(lambda: calls.append("A"))
        exporter._after(lambda: calls.append("B"))
        exporter._after(lambda: calls.append("C"))

        widget.fire_next()

        self.assertEqual(calls, ["A", "B", "C"])

    def test_drain_reschedules_next_25ms_poll_when_active(self) -> None:
        widget, exporter = self._make_exporter()

        self.assertEqual(len(widget.after_calls), 1)

        widget.fire_next()

        self.assertEqual(len(widget.after_calls), 2)
        self.assertEqual(widget.after_calls[1][0], 25)
        self.assertEqual(len(widget.pending_tokens), 1)
        self.assertTrue(exporter._ui_poll_active)

    def test_one_poll_processes_at_most_100_callbacks(self) -> None:
        widget, exporter = self._make_exporter()
        calls: list[int] = []

        for index in range(105):
            exporter._after(lambda i=index: calls.append(i))

        # Pierwszy przebieg może wykonać najwyżej 100 callbacków.
        widget.fire_next()

        self.assertEqual(calls, list(range(100)))
        self.assertEqual(exporter._ui_callbacks.qsize(), 5)
        self.assertEqual(len(widget.pending_tokens), 1)

        # Następny przebieg wykonuje pozostałe 5.
        widget.fire_next()

        self.assertEqual(calls, list(range(105)))
        self.assertEqual(exporter._ui_callbacks.qsize(), 0)
        self.assertEqual(len(widget.pending_tokens), 1)

    def test_callback_exception_does_not_stop_fifo_or_rescheduling(self) -> None:
        widget, exporter = self._make_exporter()
        calls: list[str] = []

        def failing_callback() -> None:
            calls.append("bad")
            raise RuntimeError("synthetic callback failure")

        exporter._after(failing_callback)
        exporter._after(lambda: calls.append("good"))

        with self.assertLogs("caselab_core.async_exporter", level="ERROR") as captured:
            widget.fire_next()

        self.assertEqual(calls, ["bad", "good"])
        self.assertTrue(
            any("Błąd callbacku eksportu" in line for line in captured.output),
            captured.output,
        )
        self.assertEqual(len(widget.pending_tokens), 1)
        self.assertEqual(widget.after_calls[-1][0], 25)

    def test_shutdown_prevents_last_poll_from_scheduling_another_poll(self) -> None:
        widget, exporter = self._make_exporter()
        calls: list[str] = []

        exporter._after(lambda: calls.append("last"))
        self.assertEqual(len(widget.after_calls), 1)

        exporter.shutdown()
        self.assertFalse(exporter._ui_poll_active)

        # Callback pollingu zaplanowany przed shutdown może jeszcze dojść do skutku.
        # Powinien opróżnić kolejkę, ale nie wolno mu zaplanować kolejnego after().
        widget.fire_next()

        self.assertEqual(calls, ["last"])
        self.assertEqual(len(widget.after_calls), 1)
        self.assertEqual(len(widget.pending_tokens), 0)

    def test_emit_from_worker_thread_is_deferred_to_ui_poll(self) -> None:
        widget, exporter = self._make_exporter()

        callback_threads: list[int] = []
        callback_payloads: list[tuple[str, dict[str, Any]]] = []
        producer_thread_id: list[int] = []
        main_thread_id = threading.get_ident()

        def progress_callback(stage: str, payload: dict[str, Any]) -> None:
            callback_threads.append(threading.get_ident())
            callback_payloads.append((stage, payload))

        job = AsyncExportJob(
            kind="r1-test",
            commands=[],
            output_path=PROJECT_ROOT / "output" / "r1_test_unused.stl",
            timeout=1.0,
            callback=lambda _result: None,
            progress_callback=progress_callback,
        )

        def synthetic_worker() -> None:
            producer_thread_id.append(threading.get_ident())
            exporter._emit(job, "progress", {"value": 123})

        thread = threading.Thread(target=synthetic_worker, name="R1SyntheticWorker")
        thread.start()
        thread.join(timeout=1.0)

        self.assertFalse(thread.is_alive())
        self.assertEqual(len(producer_thread_id), 1)

        # _emit() z wątku pomocniczego nie może wykonać callbacku bezpośrednio.
        self.assertEqual(callback_threads, [])
        self.assertEqual(callback_payloads, [])

        # Dopiero polling wykonany w wątku testu ("UI") uruchamia callback.
        widget.fire_next()

        self.assertEqual(callback_threads, [main_thread_id])
        self.assertNotEqual(callback_threads[0], producer_thread_id[0])

        self.assertEqual(len(callback_payloads), 1)
        stage, payload = callback_payloads[0]
        self.assertEqual(stage, "progress")
        self.assertEqual(payload["value"], 123)
        self.assertEqual(payload["job_id"], job.job_id)
        self.assertEqual(payload["kind"], "r1-test")
        self.assertEqual(payload["stage"], "progress")
        self.assertEqual(payload["output_path"], str(job.output_path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
