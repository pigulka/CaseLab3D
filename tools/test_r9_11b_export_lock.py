"""R9.11B (M5): eksport pakietu zajmuje ten sam slot co render STL,
oraz izolacja katalogu web/runtime w testach.
"""
from __future__ import annotations

import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import caselab_web_server as web  # noqa: E402
from _pytest_server_helpers import start_server_thread, stop_server_thread  # noqa: E402


class ExportLockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        output = Path(self.tmp.name)
        self.patcher = patch.multiple(web, OUTPUT=output)
        self.patcher.start()
        with web.RENDER_JOBS_LOCK:
            self.saved_jobs = dict(web.RENDER_JOBS)
            web.RENDER_JOBS.clear()
        self.server = web.create_local_server(0)
        self.port = self.server.server_address[1]
        self.thread = start_server_thread(self.server)

    def tearDown(self):
        stop_server_thread(self.server, self.thread)
        self.server.server_close()
        with web.RENDER_JOBS_LOCK:
            web.RENDER_JOBS.clear()
            web.RENDER_JOBS.update(self.saved_jobs)
        self.patcher.stop()
        self.tmp.cleanup()

    def post(self, path, payload):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request("POST", path, json.dumps(payload), {"Content-Type": "application/json"})
            response = conn.getresponse()
            return response.status, json.loads(response.read() or b"{}")
        finally:
            conn.close()

    def test_second_export_waits_for_first(self):
        started, release = threading.Event(), threading.Event()

        def slow_export(_self, path, project, profile="FULL_PACKAGE"):
            started.set()
            release.wait(20)
            return {"files": []}

        project = dict(web.DEFAULT_PROJECT)
        first = {}
        with patch.object(web.WebArtifactExportRunner, "__init__", lambda self: None), \
                patch.object(web.WebArtifactExportRunner, "execute_artifact_request", slow_export):
            worker = threading.Thread(target=lambda: first.update(
                result=self.post("/api/export/package", {"project": project})))
            worker.start()
            self.assertTrue(started.wait(20))
            status, body = self.post("/api/export/complete-stl", {"project": project})
            self.assertEqual(status, 409, body)
            status, body = self.post("/api/stl", {"project": project, "part": "body"})
            self.assertEqual(status, 409, body)
            release.set()
            worker.join(20)
        self.assertEqual(first["result"][0], 200, first)
        with web.RENDER_JOBS_LOCK:
            jobs = [j for j in web.RENDER_JOBS.values() if str(j.get("part", "")).startswith("export:")]
        self.assertEqual([j["status"] for j in jobs], ["done"])

    def test_failed_export_frees_the_slot(self):
        def broken(_self, path, project, profile="FULL_PACKAGE"):
            raise RuntimeError("awaria eksportu")

        project = dict(web.DEFAULT_PROJECT)
        with patch.object(web.WebArtifactExportRunner, "__init__", lambda self: None), \
                patch.object(web.WebArtifactExportRunner, "execute_artifact_request", broken):
            status, _ = self.post("/api/export/package", {"project": project})
            self.assertEqual(status, 500)
            with web.RENDER_JOBS_LOCK:
                self.assertFalse(any(j["status"] in {"queued", "running"} for j in web.RENDER_JOBS.values()))
                self.assertEqual([j["status"] for j in web.RENDER_JOBS.values()], ["error"])


class RuntimeIsolationTests(unittest.TestCase):
    def test_runtime_dir_env_is_honoured_everywhere(self):
        from caselab_runtime import runtime_paths
        from caselab_ui import desktop_web_viewer

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CASELAB_WEB_RUNTIME_DIR": tmp}):
            self.assertEqual(runtime_paths.web_runtime_dir(), Path(tmp).resolve())
            self.assertEqual(desktop_web_viewer._runtime_dir(None), Path(tmp).resolve())

    def test_test_session_does_not_use_shipped_runtime(self):
        from caselab_runtime import runtime_paths

        shipped = (ROOT / "web" / "runtime").resolve()
        self.assertNotEqual(runtime_paths.web_runtime_dir(), shipped)
        self.assertNotEqual(web.RUNTIME, shipped)


if __name__ == "__main__":
    unittest.main()
