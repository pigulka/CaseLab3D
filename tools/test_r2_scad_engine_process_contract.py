"""R2.1 Safety-Net: kontrakt wykonywania procesów w AsyncExporter.

Test zamraża obecne zachowanie ``caselab_core.async_exporter.AsyncExporter``
bez uruchamiania prawdziwego OpenSCAD ani żadnego innego procesu systemowego.

Zakres:
- poprawne przekazanie argv do subprocess.Popen,
- propagacja returncode/stdout/stderr do AsyncExportResult,
- zachowanie dla returncode != 0,
- mapowanie subprocess.TimeoutExpired na nieudany AsyncExportResult,
- anulowanie aktywnego zadania i próba zakończenia procesu.

Test celowo sprawdza obecny kontrakt produkcyjny przez istniejący
``ScadEngineProcessRunner``. Testy integracyjne używają interpretera Pythona
jako deterministycznej atrapy programu CLI, dzięki czemu weryfikują prawdziwy
lifecycle subprocess bez zależności od lokalnej instalacji OpenSCAD.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Callable
from unittest.mock import Mock, patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.async_exporter import (
    AsyncExporter,
    AsyncExportJob,
    AsyncExportResult,
)


class DeterministicEventLoop:
    """Minimalny event loop bez Tkintera.

    ``AsyncExporter`` może planować polling callbacków, ale test niczego nie
    wykonuje automatycznie. Dzięki temu worker i logika procesu są testowane
    bez GUI i bez rekurencyjnego wywoływania pollingu.
    """

    def __init__(self) -> None:
        self.scheduled: list[tuple[int, Callable[[], None]]] = []

    def call_later(
        self,
        delay_ms: int,
        callback: Callable[[], None],
    ) -> str:
        self.scheduled.append((int(delay_ms), callback))
        return f"scheduled-{len(self.scheduled)}"


class FakeProcess:
    """Kontrolowana atrapa obiektu zwracanego przez subprocess.Popen."""

    def __init__(
        self,
        *,
        returncode: int,
        running: bool = False,
        on_poll: Callable[[], None] | None = None,
        pid: int = 4242,
    ) -> None:
        self.returncode = int(returncode)
        self.running = bool(running)
        self.on_poll = on_poll
        self.pid = int(pid)

        self.poll_calls = 0
        self.wait_calls: list[float | None] = []
        self.kill_calls = 0

    def poll(self) -> int | None:
        self.poll_calls += 1
        if self.on_poll is not None:
            self.on_poll()
        return None if self.running else self.returncode

    def wait(self, timeout: float | None = None) -> int:
        self.wait_calls.append(timeout)
        return self.returncode

    def kill(self) -> None:
        self.kill_calls += 1


class AsyncExporterProcessContractTests(unittest.TestCase):
    """R2.1 — Safety-Net procesu zewnętrznego AsyncExporter."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        self.temp_dir = Path(self.tmp.name)
        self.event_loop = DeterministicEventLoop()
        self.exporter = AsyncExporter(self.event_loop)
        self.addCleanup(self._close_exporter)

    def _close_exporter(self) -> None:
        self.exporter.shutdown()
        self.exporter.worker.join(timeout=2.0)
        self.assertFalse(
            self.exporter.worker.is_alive(),
            "Worker AsyncExporter nie zakończył się po shutdown().",
        )

    def _job(
        self,
        *,
        command: list[str],
        output_name: str = "model.stl",
        timeout: float = 5.0,
        validator: Callable[[Path], tuple[bool, str]] | None = None,
    ) -> AsyncExportJob:
        return AsyncExportJob(
            kind="stl",
            commands=[command],
            output_path=self.temp_dir / output_name,
            timeout=timeout,
            callback=lambda _result: None,
            validator=validator,
            metadata={"test": "R2.1"},
        )

    @staticmethod
    def _popen_side_effect(
        process: FakeProcess,
        *,
        stdout_text: str,
        stderr_text: str,
    ) -> Callable[..., FakeProcess]:
        """Buduje atrapę Popen zapisującą dane do plików przekazanych przez kod."""

        def fake_popen(
            command: list[str],
            *,
            stdout: Any,
            stderr: Any,
            **_kwargs: Any,
        ) -> FakeProcess:
            # Produkcyjny _run_command używa binarnych TemporaryFile.
            stdout.write(stdout_text.encode("utf-8"))
            stdout.flush()
            stderr.write(stderr_text.encode("utf-8"))
            stderr.flush()
            return process

        return fake_popen

    def _assert_popen_received_exact_command(
        self,
        popen_mock: Mock,
        expected_command: list[str],
    ) -> None:
        self.assertEqual(popen_mock.call_count, 1)

        args, kwargs = popen_mock.call_args
        self.assertGreaterEqual(len(args), 1)
        self.assertEqual(args[0], expected_command)

        # Obecny kontrakt: stdout/stderr są przechwytywane przez pliki tymczasowe.
        self.assertIn("stdout", kwargs)
        self.assertIn("stderr", kwargs)
        self.assertIn("creationflags", kwargs)

        if os.name == "nt":
            self.assertNotIn("start_new_session", kwargs)
        else:
            self.assertTrue(kwargs.get("start_new_session"))

    def test_success_passes_exact_argv_and_returns_process_output(self) -> None:
        """returncode=0 zachowuje argv, stdout i stderr w AsyncExportResult."""
        command = [
            "openscad",
            "--export-format",
            "binstl",
            "-o",
            str(self.temp_dir / "model.stl"),
            "input.scad",
        ]
        job = self._job(
            command=command,
            validator=lambda _path: (True, ""),
        )

        process = FakeProcess(returncode=0)

        with patch(
            "caselab_core.scad_engine_port.subprocess.Popen",
            side_effect=self._popen_side_effect(
                process,
                stdout_text="render complete\n",
                stderr_text="warning text\n",
            ),
        ) as popen_mock:
            result = self.exporter._execute_staged(job)

        self.assertIsInstance(result, AsyncExportResult)
        self.assertTrue(result.success)
        self.assertFalse(result.cancelled)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "render complete\n")
        self.assertEqual(result.stderr, "warning text\n")
        self.assertEqual(result.error, "")
        self.assertEqual(result.command_index, 1)
        self.assertEqual(result.metadata, {"test": "R2.1"})

        self._assert_popen_received_exact_command(
            popen_mock,
            command,
        )

    def test_nonzero_returncode_preserves_stdout_stderr_and_error(self) -> None:
        """returncode!=0 daje nieudany wynik i zachowuje komunikaty procesu."""
        command = [
            "openscad",
            "-o",
            str(self.temp_dir / "failed.stl"),
            "broken.scad",
        ]
        job = self._job(
            command=command,
            output_name="failed.stl",
        )

        process = FakeProcess(returncode=7)

        with patch(
            "caselab_core.scad_engine_port.subprocess.Popen",
            side_effect=self._popen_side_effect(
                process,
                stdout_text="partial stdout",
                stderr_text="OpenSCAD synthetic failure",
            ),
        ) as popen_mock:
            result = self.exporter._execute_staged(job)

        self.assertFalse(result.success)
        self.assertFalse(result.cancelled)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(result.stdout, "partial stdout")
        self.assertEqual(result.stderr, "OpenSCAD synthetic failure")
        self.assertEqual(
            result.error,
            "OpenSCAD synthetic failure",
        )
        self.assertEqual(result.command_index, 1)

        self._assert_popen_received_exact_command(
            popen_mock,
            command,
        )

    def test_timeout_terminates_process_and_returns_timeout_result(self) -> None:
        """TimeoutExpired jest mapowany na kontrolowany nieudany AsyncExportResult."""
        command = [
            "openscad",
            "-o",
            str(self.temp_dir / "timeout.stl"),
            "slow.scad",
        ]
        job = self._job(
            command=command,
            output_name="timeout.stl",
            timeout=0.01,
        )

        # poll() nigdy nie kończy procesu. Produkcyjny kod po pierwszym
        # 100-ms oczekiwaniu wykryje przekroczenie 0.01 s.
        process = FakeProcess(
            returncode=-15,
            running=True,
        )

        with (
            patch(
                "caselab_core.scad_engine_port.subprocess.Popen",
                side_effect=self._popen_side_effect(
                    process,
                    stdout_text="",
                    stderr_text="",
                ),
            ) as popen_mock,
            patch.object(
                self.exporter,
                "_terminate_process_tree",
            ) as terminate_mock,
        ):
            result = self.exporter._execute_staged(job)

        self.assertFalse(result.success)
        self.assertFalse(result.cancelled)
        self.assertIsNone(result.returncode)
        self.assertEqual(
            result.error,
            "Przekroczono limit czasu 0 s.",
        )
        self.assertEqual(result.command_index, 1)

        terminate_mock.assert_called_once_with(process)
        self._assert_popen_received_exact_command(
            popen_mock,
            command,
        )

    def test_cancel_current_terminates_running_process_and_marks_result_cancelled(
        self,
    ) -> None:
        """Publiczne anulowanie aktywnego joba kończy proces i daje cancelled=True."""
        target = self.temp_dir / "cancelled.stl"
        command = [
            "openscad",
            "-o",
            str(target),
            "cancel.scad",
        ]
        job = AsyncExportJob(
            kind="stl",
            commands=[command],
            output_path=target,
            timeout=30.0,
            callback=lambda _result: None,
            metadata={"test": "R2.1-cancel"},
        )

        process_entered_poll = threading.Event()
        process = FakeProcess(
            returncode=-15,
            running=True,
            on_poll=process_entered_poll.set,
        )

        with (
            patch(
                "caselab_core.scad_engine_port.subprocess.Popen",
                side_effect=self._popen_side_effect(
                    process,
                    stdout_text="",
                    stderr_text="cancelled stderr",
                ),
            ),
            patch.object(
                self.exporter,
                "_terminate_process_tree",
            ) as terminate_mock,
        ):
            self.exporter.submit(job)

            self.assertTrue(
                process_entered_poll.wait(timeout=1.0),
                "Worker nie wszedł do poll() atrapy procesu.",
            )
            self.assertTrue(
                self.exporter.cancel_current(),
                "cancel_current() powinien anulować aktywny job.",
            )

            deadline = time.monotonic() + 2.0
            result: AsyncExportResult | None = None

            while time.monotonic() < deadline:
                history = self.exporter.stats()["history"]
                if history:
                    candidate = history[-1]
                    if candidate.job_id == job.job_id:
                        result = candidate
                        break
                time.sleep(0.01)

        self.assertIsNotNone(
            result,
            "AsyncExporter nie zakończył anulowanego zadania w limicie testu.",
        )
        assert result is not None

        self.assertFalse(result.success)
        self.assertTrue(result.cancelled)
        self.assertEqual(
            result.error,
            "Eksport anulowany przez użytkownika.",
        )
        self.assertEqual(result.command_index, 1)
        self.assertEqual(result.output_path, target)
        self.assertFalse(target.exists())

        terminate_mock.assert_called_once_with(process)


    def test_real_cli_large_stdout_stderr_does_not_deadlock_and_is_bounded(self) -> None:
        """Duże stdout/stderr nie blokują procesu i są odczytywane z limitu 256 KiB."""
        payload_size = 1024 * 1024
        script = (
            "import sys; "
            f"sys.stdout.write('O'*{payload_size}); sys.stdout.flush(); "
            f"sys.stderr.write('E'*{payload_size}); sys.stderr.flush()"
        )
        command = [sys.executable, "-S", "-c", script]
        job = self._job(
            command=command,
            output_name="large-streams.stl",
            timeout=8.0,
            validator=lambda _path: (True, ""),
        )

        started = time.monotonic()
        result = self.exporter._execute_staged(job)
        elapsed = time.monotonic() - started

        self.assertTrue(result.success, result.error or result.stderr)
        self.assertEqual(result.returncode, 0)
        self.assertLess(elapsed, 8.0)
        # Produkcyjny kontrakt AsyncExporter celowo ogranicza diagnostykę do 256 KiB
        # z każdego strumienia po zakończeniu procesu. Sam proces może zapisać więcej,
        # ponieważ stdout/stderr są plikami tymczasowymi, a nie PIPE.
        self.assertEqual(len(result.stdout), 262144)
        self.assertEqual(len(result.stderr), 262144)
        self.assertEqual(set(result.stdout), {"O"})
        self.assertEqual(set(result.stderr), {"E"})

    def test_real_cli_timeout_stops_descendant_heartbeat_without_orphan(self) -> None:
        """Timeout kończy także potomka procesu, więc po wyniku nie zostaje heartbeat."""
        heartbeat = self.temp_dir / "heartbeat.txt"
        child_pid_path = self.temp_dir / "child.pid"

        child_script = (
            "import pathlib,sys,time; "
            "p=pathlib.Path(sys.argv[1]); "
            "f=p.open('a', buffering=1); "
            "[(f.write('x') or f.flush() or time.sleep(0.05)) for _ in range(1200)]"
        )
        # Pętla list-comprehension powyżej nie gwarantuje sleep(), bo f.write() zwraca
        # dodatnią liczbę. Używamy więc exec() z normalną pętlą w procesie potomnym.
        child_script = (
            "import pathlib,sys,time\n"
            "p=pathlib.Path(sys.argv[1])\n"
            "with p.open('a', buffering=1) as f:\n"
            "    for _ in range(1200):\n"
            "        f.write('x'); f.flush(); time.sleep(0.05)\n"
        )
        parent_script = (
            "import pathlib,subprocess,sys,time\n"
            "heartbeat=pathlib.Path(sys.argv[1])\n"
            "pidfile=pathlib.Path(sys.argv[2])\n"
            "child_code=sys.argv[3]\n"
            "child=subprocess.Popen([sys.executable,'-S','-c',child_code,str(heartbeat)])\n"
            "pidfile.write_text(str(child.pid), encoding='ascii')\n"
            "time.sleep(60)\n"
        )
        command = [
            sys.executable, "-S", "-c", parent_script,
            str(heartbeat), str(child_pid_path), child_script,
        ]
        job = self._job(
            command=command,
            output_name="timeout-tree.stl",
            timeout=1.0,
        )

        child_pid: int | None = None
        try:
            result = self.exporter._execute_staged(job)
            self.assertFalse(result.success)
            self.assertIsNone(result.returncode)
            self.assertIn("Przekroczono limit czasu", result.error)
            self.assertTrue(child_pid_path.exists(), "Proces potomny nie zdążył zapisać PID.")
            child_pid = int(child_pid_path.read_text(encoding="ascii").strip())

            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not heartbeat.exists():
                time.sleep(0.02)
            self.assertTrue(heartbeat.exists(), "Potomek nie rozpoczął heartbeat przed timeoutem.")

            # Po zabiciu drzewa rozmiar pliku nie może już rosnąć. Dajemy krótki
            # okres na opróżnienie ostatniego zapisu wykonywanego równolegle z SIGTERM.
            time.sleep(0.20)
            size_1 = heartbeat.stat().st_size
            time.sleep(0.40)
            size_2 = heartbeat.stat().st_size
            self.assertEqual(
                size_2, size_1,
                "Potomek nadal działa po timeout — wykryto osierocony proces CLI.",
            )
        finally:
            # Safety cleanup tylko dla przypadku awarii samego kontraktu.
            if child_pid:
                try:
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill", "/PID", str(child_pid), "/T", "/F"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=3, check=False,
                        )
                    else:
                        os.kill(child_pid, 9)
                except (ProcessLookupError, PermissionError, OSError, subprocess.SubprocessError):
                    pass

    def test_real_cli_scad_syntax_error_maps_exit_code_and_diagnostics(self) -> None:
        """Błąd parsera .scad zachowuje kod wyjścia oraz stderr w wyniku domenowym."""
        diagnostic = "ERROR: Parser error: syntax error in file broken.scad, line 7"
        script = (
            "import sys; "
            f"sys.stderr.write({diagnostic!r} + '\\n'); sys.stderr.flush(); "
            "raise SystemExit(1)"
        )
        command = [sys.executable, "-S", "-c", script]
        job = self._job(
            command=command,
            output_name="syntax-error.stl",
            timeout=5.0,
        )

        result = self.exporter._execute_staged(job)

        self.assertFalse(result.success)
        self.assertFalse(result.cancelled)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Parser error", result.stderr)
        self.assertIn("broken.scad", result.stderr)
        self.assertIn("line 7", result.stderr)
        self.assertIn("Parser error", result.error)



if __name__ == "__main__":
    unittest.main(verbosity=2)
