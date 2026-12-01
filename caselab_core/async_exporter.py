from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from queue import Queue, Empty
from threading import Event, Lock, Thread
from typing import Any, Callable, Iterable, Optional, Protocol
import logging
import time
import uuid

from .export_port import ExportFileSystemPort
from .scad_engine_port import (
    CompletedProcess,
    ProcessCancelledError,
    ProcessHandle,
    ScadEngineProcessRunner,
    TimeoutExpired,
)


class AsyncExportEventLoop(Protocol):
    """Neutralny kontrakt pętli zdarzeń dla callbacków eksportera."""

    def call_later(self, delay_ms: int, callback: Callable[[], None]) -> Any:
        ...


@dataclass
class AsyncExportJob:
    kind: str
    commands: list[list[str]]
    output_path: Path
    timeout: float
    callback: Callable[["AsyncExportResult"], None]
    progress_callback: Optional[Callable[[str, dict[str, Any]], None]] = None
    validator: Optional[Callable[[Path], tuple[bool, str]]] = None
    job_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    metadata: dict[str, Any] = field(default_factory=dict)
    # R6.3: kosztowne przygotowanie wejścia (np. generowanie SCAD) może zostać
    # przeniesione do kontrolowanego workera eksportu. Pole jest na końcu, aby
    # zachować pełną kompatybilność wszystkich historycznych wywołań pozycyjnych.
    prepare: Optional[Callable[[], None]] = None


@dataclass
class AsyncExportResult:
    job_id: str
    kind: str
    output_path: Path
    success: bool
    cancelled: bool = False
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    error: str = ""
    elapsed_s: float = 0.0
    command_index: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class AsyncExporter:
    """Jednowątkowa kolejka eksportu OpenSCAD bez dostępu do widgetów Tkinter.

    Funkcje callback/progress są zawsze przekazywane do głównego wątku przez
    neutralny ``AsyncExportEventLoop``. Worker korzysta z portu procesu,
    ścieżek i danych prostych.
    """

    def __init__(
        self,
        event_loop: AsyncExportEventLoop,
        history_limit: int = 100,
        *,
        storage: ExportFileSystemPort | None = None,
    ):
        self.event_loop = event_loop
        self.queue: Queue[AsyncExportJob | None] = Queue()
        self._ui_callbacks: Queue[Callable[[], None]] = Queue()
        self._ui_poll_active = True
        self.history_limit = max(10, int(history_limit))
        self.history: list[AsyncExportResult] = []
        self._history_lock = Lock()
        self._current_lock = Lock()
        self._current_job: AsyncExportJob | None = None
        self._current_process: ProcessHandle | None = None
        self._process_runner = ScadEngineProcessRunner()
        self._storage = storage if storage is not None else ExportFileSystemPort()
        self._cancel_event = Event()
        self._closing = Event()
        self.worker = Thread(target=self._worker, name="CaseLabAsyncExporter", daemon=True)
        self.worker.start()
        # Harmonogram pollingu jest zakładany w głównym wątku podczas __init__.
        # Worker tylko wrzuca callbacki do kolejki i nie zna mechanizmu UI.
        self.event_loop.call_later(25, self._drain_ui_callbacks)

    def submit(self, job: AsyncExportJob) -> str:
        with self._current_lock:
            if self._closing.is_set():
                raise RuntimeError("Kolejka eksportu jest zamykana.")
            self.queue.put(job)
        self._emit(job, "queued", {"queue_size": self.queue.qsize()})
        return job.job_id

    def cancel_current(self) -> bool:
        with self._current_lock:
            job = self._current_job
            if job is None:
                return False
            self._cancel_event.set()
        # Z135: proces kończy worker; wątek Tk pozostaje responsywny.
        self._emit(job, "cancelling", {})
        return True

    def stats(self) -> dict[str, Any]:
        with self._current_lock:
            current = self._current_job
        with self._history_lock:
            history = list(self.history)
        return {
            "queued": self.queue.qsize(),
            "running": bool(current),
            "current_job_id": current.job_id if current else "",
            "current_kind": current.kind if current else "",
            "completed": sum(1 for x in history if x.success),
            "failed": sum(1 for x in history if not x.success and not x.cancelled),
            "cancelled": sum(1 for x in history if x.cancelled),
            "history": history,
        }

    def shutdown(self, cancel: bool = True) -> None:
        with self._current_lock:
            if self._closing.is_set():
                return
            self._closing.set()
            self._ui_poll_active = False
            if cancel:
                self._cancel_event.set()
            self.queue.put(None)

    def _worker(self) -> None:
        while True:
            job = self.queue.get()
            if job is None:
                self.queue.task_done()
                break
            with self._current_lock:
                closing = self._closing.is_set()
                if not closing:
                    self._cancel_event.clear()
                self._current_job = job
                self._current_process = None
            try:
                result = (self._cancelled_result(job, time.monotonic(), 0)
                          if closing else self.execute_export(job))
            except Exception as exc:
                result = AsyncExportResult(
                    job_id=job.job_id, kind=job.kind, output_path=job.output_path,
                    success=False, error=str(exc), metadata=dict(job.metadata),
                )
            with self._history_lock:
                self.history.append(result)
                del self.history[:-self.history_limit]
            with self._current_lock:
                self._current_job = None
                self._current_process = None
            self._emit(job, "finished", {"success": result.success, "cancelled": result.cancelled})
            self._after(lambda r=result, cb=job.callback: cb(r))
            self.queue.task_done()

    def execute_export(self, job: AsyncExportJob) -> AsyncExportResult:
        """Wykonaj pojedyncze zadanie eksportu synchronicznie.

        Publiczna granica dla adapterów headless (np. serwer webowy). Metoda
        zachowuje dokładnie ten sam staging, timeout, walidację, anulowanie i
        kontrakt wyniku co worker kolejki; nie uruchamia dodatkowego wątku ani
        nie wykonuje callbacku końcowego ``job.callback``.
        """
        return self._execute(job)

    def _execute(self, job: AsyncExportJob) -> AsyncExportResult:
        # R6.3: przygotowanie ciężkich danych wejściowych wykonujemy w tym samym
        # workerze co eksport. Dzięki temu submit() pozostaje O(1) i wątek UI
        # nie generuje SCAD przed zakolejkowaniem zadania.
        prepare_started = time.monotonic()
        prepare_elapsed = 0.0
        if job.prepare is not None:
            if self._cancel_event.is_set():
                return self._cancelled_result(job, prepare_started, 0)
            self._emit(job, "preparing", {})
            try:
                job.prepare()
            except Exception as exc:
                return AsyncExportResult(
                    job_id=job.job_id, kind=job.kind, output_path=Path(job.output_path),
                    success=False, error=str(exc) or exc.__class__.__name__,
                    elapsed_s=time.monotonic() - prepare_started, command_index=0,
                    metadata=dict(job.metadata),
                )
            if self._cancel_event.is_set():
                return self._cancelled_result(job, prepare_started, 0)
            prepare_elapsed = time.monotonic() - prepare_started

        # Z135: zachowaj rozszerzenie OpenSCAD i publikuj wynik atomowo.
        target = Path(job.output_path)
        stage = self._storage.create_staging_path(target)
        try:
            commands = []
            for original in job.commands:
                cmd = list(original)
                found = False
                for i in range(len(cmd) - 1):
                    if cmd[i] == "-o" and Path(cmd[i + 1]).resolve() == target.resolve():
                        cmd[i + 1] = str(stage)
                        found = True
                if not found:
                    raise ValueError("Polecenie eksportu nie zawiera poprawnego argumentu -o.")
                commands.append(cmd)
            staged_job = replace(job, output_path=stage, commands=commands)
            result = self._execute_staged(staged_job)
            if prepare_elapsed:
                result = replace(result, elapsed_s=result.elapsed_s + prepare_elapsed)
            if result.success:
                # Ta sama blokada porządkuje anulowanie i publikację pliku.
                with self._current_lock:
                    if self._cancel_event.is_set():
                        result = self._cancelled_result(job, time.monotonic(), result.command_index)
                    else:
                        self._storage.publish(stage, target)
            return replace(result, output_path=target)
        finally:
            self._storage.cleanup(stage)

    def _execute_staged(self, job: AsyncExportJob) -> AsyncExportResult:
        started = time.monotonic()
        last_stdout = ""
        last_stderr = ""
        last_rc: int | None = None
        for index, cmd in enumerate(job.commands, start=1):
            if self._cancel_event.is_set():
                return self._cancelled_result(job, started, index)
            self._storage.remove_if_exists(job.output_path)
            self._emit(job, "started", {"command_index": index, "command_count": len(job.commands), "command": cmd})
            try:
                completed = self._run_command(job, cmd)
            except TimeoutExpired:
                return AsyncExportResult(
                    job_id=job.job_id, kind=job.kind, output_path=job.output_path,
                    success=False, error=f"Przekroczono limit czasu {job.timeout:.0f} s.",
                    elapsed_s=time.monotonic()-started, command_index=index,
                    metadata=dict(job.metadata),
                )
            if self._cancel_event.is_set():
                return self._cancelled_result(job, started, index)
            last_rc = completed.returncode
            last_stdout = completed.stdout or ""
            last_stderr = completed.stderr or ""
            valid, validation_error = (True, "")
            if completed.returncode == 0:
                if job.validator is not None:
                    valid, validation_error = job.validator(job.output_path)
                else:
                    valid = job.output_path.exists() and job.output_path.stat().st_size > 0
                    if not valid:
                        validation_error = "Plik wynikowy nie istnieje albo jest pusty."
            if completed.returncode == 0 and valid:
                return AsyncExportResult(
                    job_id=job.job_id, kind=job.kind, output_path=job.output_path,
                    success=True, returncode=completed.returncode,
                    stdout=last_stdout, stderr=last_stderr,
                    elapsed_s=time.monotonic()-started, command_index=index,
                    metadata=dict(job.metadata),
                )
            if validation_error:
                last_stderr = (last_stderr + "\n" + validation_error).strip()
            self._emit(job, "fallback", {"command_index": index, "returncode": completed.returncode})
        return AsyncExportResult(
            job_id=job.job_id, kind=job.kind, output_path=job.output_path,
            success=False, returncode=last_rc, stdout=last_stdout, stderr=last_stderr,
            error=(last_stderr or last_stdout or "OpenSCAD nie utworzył poprawnego pliku.")[:4000],
            elapsed_s=time.monotonic()-started, command_index=len(job.commands),
            metadata=dict(job.metadata),
        )

    def _run_command(self, job: AsyncExportJob, cmd: list[str]) -> CompletedProcess:
        """R2.3: wykonuje komendę przez jeden wspólny lifecycle procesu."""
        holder: dict[str, ProcessHandle | None] = {"process": None}

        def on_start(process: ProcessHandle) -> None:
            holder["process"] = process
            with self._current_lock:
                self._current_process = process

        def on_finish() -> None:
            process = holder.get("process")
            with self._current_lock:
                if self._current_process is process:
                    self._current_process = None

        try:
            return self._process_runner.run_polled_capture(
                cmd,
                timeout=job.timeout if job.timeout else None,
                cancel_requested=self._cancel_event.is_set,
                poll_interval=0.10,
                max_capture_bytes=262144,
                capture_head_only=True,
                terminate_callback=self._terminate_process_tree,
                on_start=on_start,
                on_finish=on_finish,
            )
        except ProcessCancelledError:
            # _execute_staged() mapuje ustawiony cancel_event na wynik cancelled.
            return self._process_runner.completed_process(cmd, -1, "", "")

    def _cancelled_result(self, job: AsyncExportJob, started: float, index: int) -> AsyncExportResult:
        return AsyncExportResult(
            job_id=job.job_id, kind=job.kind, output_path=job.output_path,
            success=False, cancelled=True, error="Eksport anulowany przez użytkownika.",
            elapsed_s=time.monotonic()-started, command_index=index,
            metadata=dict(job.metadata),
        )

    def _emit(self, job: AsyncExportJob, stage: str, data: dict[str, Any]) -> None:
        if job.progress_callback is None:
            return
        payload = dict(data)
        payload.update({"job_id": job.job_id, "kind": job.kind, "stage": stage, "output_path": str(job.output_path)})
        self._after(lambda cb=job.progress_callback, s=stage, p=payload: cb(s, p))

    def _after(self, callback: Callable[[], None]) -> None:
        self._ui_callbacks.put(callback)

    def _drain_ui_callbacks(self) -> None:
        """Wykonuje callbacki w wątku Tkinter i ponownie planuje polling."""
        processed = 0
        while processed < 100:
            try:
                callback = self._ui_callbacks.get_nowait()
            except Empty:
                break
            try:
                callback()
            except Exception:
                logging.getLogger(__name__).exception("Błąd callbacku eksportu")
            finally:
                self._ui_callbacks.task_done()
            processed += 1
        if self._ui_poll_active:
            try:
                self.event_loop.call_later(25, self._drain_ui_callbacks)
            except Exception:
                self._ui_poll_active = False

    def _terminate_process_tree(self, process: ProcessHandle) -> None:
        self._process_runner.terminate_process_tree(process)
