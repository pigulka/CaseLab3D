from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

"""Port wykonywania zewnętrznych procesów OpenSCAD/eksportu.

Moduł izoluje ``subprocess`` oraz platformowe szczegóły kończenia drzew
procesów od warstwy orkiestracji ``AsyncExporter``.
"""

from typing import Any, Callable, Protocol
import os
import signal
import subprocess
import tempfile
import time


# Publiczne aliasy typów/wyjątków potrzebnych konsumentom portu.
TimeoutExpired = subprocess.TimeoutExpired
CompletedProcess = subprocess.CompletedProcess
DEVNULL = subprocess.DEVNULL


class ProcessCancelledError(RuntimeError):
    """Kontrolowane anulowanie procesu przez warstwę orkiestracji."""

    def __init__(self, command: list[str]):
        self.command = list(command)
        super().__init__("Proces anulowany")


class ProcessHandle(Protocol):
    """Minimalny kontrakt uchwytu procesu potrzebny eksporterowi."""

    pid: int

    def poll(self) -> int | None:
        ...

    def wait(self, timeout: float | None = None) -> int:
        ...

    def kill(self) -> None:
        ...


class ScadEngineProcessRunner:
    """Cienki adapter nad ``subprocess`` dla silnika eksportu."""

    def popen(
        self,
        command: list[str],
        *,
        stdout: Any,
        stderr: Any,
        cwd: str | os.PathLike[str] | None = None,
    ) -> ProcessHandle:
        """Uruchamia proces z zachowaniem dotychczasowych flag platformy."""
        creationflags = 0
        kwargs: dict[str, Any] = {}

        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            kwargs["start_new_session"] = True
        if cwd is not None:
            kwargs["cwd"] = os.fspath(cwd)

        return subprocess.Popen(
            command,
            stdout=stdout,
            stderr=stderr,
            creationflags=creationflags,
            **kwargs,
        )

    @staticmethod
    def _read_capture_bounded(
        file_obj: Any,
        *,
        max_bytes: int = 262144,
        head_bytes: int = 65536,
        head_only: bool = False,
    ) -> str:
        """Czyta diagnostykę z pliku, zachowując początek i koniec dużego logu."""
        try:
            file_obj.flush()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        file_obj.seek(0, os.SEEK_END)
        total = int(file_obj.tell())
        max_bytes = max(1, int(max_bytes))
        if total <= max_bytes:
            file_obj.seek(0)
            data = file_obj.read()
            return data.decode("utf-8", errors="replace")
        if head_only:
            file_obj.seek(0)
            return file_obj.read(max_bytes).decode("utf-8", errors="replace")

        head = min(max(0, int(head_bytes)), max_bytes)
        tail = max_bytes - head
        file_obj.seek(0)
        first = file_obj.read(head) if head else b""
        file_obj.seek(max(0, total - tail))
        last = file_obj.read(tail) if tail else b""
        omitted = max(0, total - len(first) - len(last))
        return (
            first.decode("utf-8", errors="replace")
            + f"\n\n--- POMINIĘTO {omitted} BAJTÓW ŚRODKOWEJ CZĘŚCI LOGU ---\n\n"
            + last.decode("utf-8", errors="replace")
        )

    def run_polled_capture(
        self,
        command: list[str],
        *,
        cwd: str | os.PathLike[str] | None = None,
        timeout: float | None = None,
        cancel_requested: Callable[[], bool] | None = None,
        poll_interval: float = 0.08,
        max_capture_bytes: int = 262144,
        capture_head_only: bool = False,
        terminate_callback: Callable[[ProcessHandle], None] | None = None,
        on_start: Callable[[ProcessHandle], None] | None = None,
        on_poll: Callable[[ProcessHandle, float], None] | None = None,
        on_finish: Callable[[], None] | None = None,
    ) -> CompletedProcess:
        """Uruchamia długi proces bez ryzyka deadlocku PIPE i z tree-kill.

        stdout/stderr są kierowane bezpośrednio do plików tymczasowych. Dzięki
        temu proces potomny może stale zapisywać oba strumienie bez ograniczenia
        pojemnością bufora PIPE. Orkiestrator zachowuje polling potrzebny do
        timeoutu/anulowania, a diagnostyka jest odczytywana dopiero po końcu.
        """
        interval = max(0.005, float(poll_interval))
        with tempfile.TemporaryFile(mode="w+b") as stdout_file, tempfile.TemporaryFile(mode="w+b") as stderr_file:
            process: ProcessHandle | None = None
            started = time.monotonic()
            termination_requested = False
            try:
                process = self.popen(
                    command,
                    stdout=stdout_file,
                    stderr=stderr_file,
                    cwd=cwd,
                )
                if on_start is not None:
                    on_start(process)

                terminate = terminate_callback or self.terminate_process_tree
                while process.poll() is None:
                    elapsed = time.monotonic() - started
                    if cancel_requested is not None and cancel_requested():
                        termination_requested = True
                        terminate(process)
                        raise ProcessCancelledError(command)
                    if timeout is not None and elapsed > float(timeout):
                        termination_requested = True
                        terminate(process)
                        raise self.timeout_expired(command, float(timeout))
                    if on_poll is not None:
                        on_poll(process, elapsed)
                    time.sleep(interval)

                returncode = process.wait()
                stdout = self._read_capture_bounded(
                    stdout_file, max_bytes=max_capture_bytes, head_only=capture_head_only
                )
                stderr = self._read_capture_bounded(
                    stderr_file, max_bytes=max_capture_bytes, head_only=capture_head_only
                )
                return self.completed_process(command, returncode, stdout, stderr)
            finally:
                if process is not None:
                    try:
                        if not termination_requested and process.poll() is None:
                            (terminate_callback or self.terminate_process_tree)(process)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if on_finish is not None:
                    try:
                        on_finish()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    @staticmethod
    def completed_process(
        command: list[str],
        returncode: int,
        stdout: str,
        stderr: str,
    ) -> CompletedProcess:
        """Buduje wynik procesu zgodny z dotychczasowym kontraktem."""
        return CompletedProcess(command, returncode, stdout, stderr)

    @staticmethod
    def timeout_expired(command: list[str], timeout: float) -> TimeoutExpired:
        """Buduje wyjątek timeoutu zgodny z ``subprocess.TimeoutExpired``."""
        return TimeoutExpired(command, timeout)

    @staticmethod
    def run(*args: Any, **kwargs: Any) -> CompletedProcess:
        """Deleguje jednorazowe wywołanie procesu pomocniczego."""
        return subprocess.run(*args, **kwargs)

    def terminate_process_tree(self, process: ProcessHandle) -> None:
        """Kończy proces i jego potomków zgodnie z dotychczasową logiką."""
        try:
            if os.name == "nt":
                self.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=DEVNULL,
                    stderr=DEVNULL,
                    timeout=5,
                )
            else:
                # Zachowaj PGID przed SIGTERM: proces nadrzędny może zakończyć
                # się szybciej niż uparty potomek ignorujący sygnał. Samo
                # process.wait() nie dowodzi wtedy, że cała grupa zniknęła.
                pgid = os.getpgid(process.pid)
                os.killpg(pgid, signal.SIGTERM)
                try:
                    process.wait(timeout=1.0)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                # R2.2: zawsze sprawdź grupę po fazie graceful. Jeżeli istnieje
                # choć jeden potomek, wymuś SIGKILL dla całej grupy.
                try:
                    os.killpg(pgid, 0)
                except ProcessLookupError:
                    return
                except PermissionError:
                    pass
                os.killpg(pgid, signal.SIGKILL)
                try:
                    process.wait(timeout=1.0)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            try:
                process.kill()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
