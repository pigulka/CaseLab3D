from __future__ import annotations

import inspect
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from caselab_ui import desktop_web_viewer as viewer


class Mini3DExactLegacyRenderSafetyTests(unittest.TestCase):
    """R2.2 contract for the Mini3D EXACT OpenSCAD process boundary."""

    def _helper(self):
        helper = getattr(viewer, "_run_exact_openscad_command", None)
        self.assertTrue(
            callable(helper),
            "R2.2 requires Mini3D EXACT to use a dedicated ScadEngineProcessRunner wrapper",
        )
        return helper

    @staticmethod
    def _app(revision: int = 7):
        return SimpleNamespace(
            _mini3d_exact_requested_revision=revision,
            _mini3d_exact_process=None,
        )

    def test_exact_worker_no_longer_uses_direct_pipe_popen(self):
        source = inspect.getsource(viewer._start_exact_mini3d_job)
        self.assertNotIn(
            "subprocess.Popen(",
            source,
            "Mini3D EXACT must not own a legacy PIPE+poll Popen lifecycle",
        )
        self.assertIn("_run_exact_openscad_command", source)

    def test_large_stdout_and_stderr_complete_without_pipe_deadlock(self):
        helper = self._helper()
        app = self._app()
        payload_size = 2 * 1024 * 1024
        code = (
            "import os\n"
            f"n={payload_size}\n"
            "chunk=b'X'*65536\n"
            "left=n\n"
            "while left:\n"
            "    part=chunk[:min(len(chunk),left)]\n"
            "    os.write(1,part); os.write(2,part.replace(b'X',b'Y')); left-=len(part)\n"
            "os.write(1,b'\\nSTDOUT_TAIL_MARKER\\n')\n"
            "os.write(2,b'\\nSTDERR_TAIL_MARKER\\n')\n"
        )
        started = time.monotonic()
        completed = helper(
            app,
            [sys.executable, "-S", "-c", code],
            Path(tempfile.gettempdir()),
            7,
            timeout=8.0,
            poll_interval=0.01,
        )
        elapsed = time.monotonic() - started

        self.assertEqual(completed.returncode, 0)
        self.assertLess(elapsed, 8.0)
        self.assertIn("STDOUT_TAIL_MARKER", completed.stdout)
        self.assertIn("STDERR_TAIL_MARKER", completed.stderr)
        self.assertIsNone(app._mini3d_exact_process)

    def test_timeout_kills_process_tree_and_clears_active_handle(self):
        helper = self._helper()
        app = self._app()
        with tempfile.TemporaryDirectory(prefix="caselab_r22_timeout_") as tmp:
            heartbeat = Path(tmp) / "heartbeat.txt"
            child_pid_path = Path(tmp) / "child.pid"
            child_code = (
                "import pathlib,signal,sys,time\n"
                "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                "p=pathlib.Path(sys.argv[1])\n"
                "with p.open('a', buffering=1) as f:\n"
                "    for _ in range(1200):\n"
                "        f.write('x'); f.flush(); time.sleep(0.05)\n"
            )
            parent_code = (
                "import pathlib,subprocess,sys,time\n"
                "heartbeat=pathlib.Path(sys.argv[1])\n"
                "pidfile=pathlib.Path(sys.argv[2])\n"
                "child_code=sys.argv[3]\n"
                "child=subprocess.Popen([sys.executable,'-S','-c',child_code,str(heartbeat)])\n"
                "pidfile.write_text(str(child.pid), encoding='ascii')\n"
                "time.sleep(60)\n"
            )
            command = [
                sys.executable, "-S", "-c", parent_code,
                str(heartbeat), str(child_pid_path), child_code,
            ]

            with self.assertRaises(subprocess.TimeoutExpired):
                helper(
                    app, command, Path(tmp), 7,
                    timeout=1.2, poll_interval=0.01,
                )

            self.assertIsNone(app._mini3d_exact_process)
            self.assertTrue(child_pid_path.exists(), "descendant did not start before timeout")
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not heartbeat.exists():
                time.sleep(0.02)
            self.assertTrue(heartbeat.exists(), "descendant heartbeat never started before timeout")
            time.sleep(0.20)
            size_after_kill = heartbeat.stat().st_size
            time.sleep(0.40)
            self.assertEqual(
                size_after_kill, heartbeat.stat().st_size,
                "descendant kept running after Mini3D EXACT timeout",
            )

    def test_stale_revision_cancellation_uses_tree_cleanup(self):
        helper = self._helper()
        cancelled_error = getattr(viewer, "ProcessCancelledError", None)
        self.assertIsNotNone(cancelled_error, "R2.2 requires an explicit cancellation result")
        app = self._app(revision=11)
        with tempfile.TemporaryDirectory(prefix="caselab_r22_cancel_") as tmp:
            heartbeat = Path(tmp) / "heartbeat.txt"
            child_pid_path = Path(tmp) / "child.pid"
            child_code = (
                "import pathlib,sys,time\n"
                "p=pathlib.Path(sys.argv[1])\n"
                "with p.open('a', buffering=1) as f:\n"
                "    for _ in range(1200):\n"
                "        f.write('x'); f.flush(); time.sleep(0.05)\n"
            )
            parent_code = (
                "import pathlib,subprocess,sys,time\n"
                "heartbeat=pathlib.Path(sys.argv[1])\n"
                "pidfile=pathlib.Path(sys.argv[2])\n"
                "child_code=sys.argv[3]\n"
                "child=subprocess.Popen([sys.executable,'-S','-c',child_code,str(heartbeat)])\n"
                "pidfile.write_text(str(child.pid), encoding='ascii')\n"
                "time.sleep(60)\n"
            )
            command = [
                sys.executable, "-S", "-c", parent_code,
                str(heartbeat), str(child_pid_path), child_code,
            ]

            def cancel_when_started():
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline and not heartbeat.exists():
                    time.sleep(0.01)
                app._mini3d_exact_requested_revision = 12

            trigger = threading.Thread(target=cancel_when_started, daemon=True)
            trigger.start()
            with self.assertRaises(cancelled_error):
                helper(
                    app, command, Path(tmp), 11,
                    timeout=8.0, poll_interval=0.01,
                )
            trigger.join(timeout=1.0)
            self.assertIsNone(app._mini3d_exact_process)
            self.assertTrue(child_pid_path.exists(), "descendant did not start before stale-revision cancel")
            deadline = time.monotonic() + 1.5
            while time.monotonic() < deadline and not heartbeat.exists():
                time.sleep(0.02)
            self.assertTrue(heartbeat.exists())
            time.sleep(0.20)
            size_after_kill = heartbeat.stat().st_size
            time.sleep(0.35)
            self.assertEqual(size_after_kill, heartbeat.stat().st_size)

    def test_nonzero_exit_preserves_openscad_syntax_diagnostics(self):
        helper = self._helper()
        app = self._app()
        code = (
            "import sys\n"
            "sys.stderr.write('ERROR: Parser error: syntax error in file broken.scad, line 7\\n')\n"
            "sys.stderr.flush()\n"
            "raise SystemExit(1)\n"
        )
        completed = helper(
            app,
            [sys.executable, "-S", "-c", code],
            Path(tempfile.gettempdir()),
            7,
            timeout=5.0,
            poll_interval=0.01,
        )
        self.assertEqual(completed.returncode, 1)
        self.assertIn("Parser error", completed.stderr)
        self.assertIn("broken.scad", completed.stderr)
        self.assertIn("line 7", completed.stderr)
        self.assertIsNone(app._mini3d_exact_process)


if __name__ == "__main__":
    unittest.main(verbosity=2)
