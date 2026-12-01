from __future__ import annotations

import copy
import http.client
import importlib
import json
import sys
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _pytest_server_helpers import start_server_thread, stop_server_thread


class EventGatewayContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = importlib.import_module("caselab_web_server")

    def setUp(self):
        self.web.reset_command_gateway_for_tests()
        with self.web.RENDER_JOBS_LOCK:
            self.web.RENDER_JOBS.clear()
        self.server = self.web.create_local_server(0)
        self.thread = start_server_thread(self.server)
        self.host, self.port = self.server.server_address

    def tearDown(self):
        stop_server_thread(self.server, self.thread)
        self.web.shutdown_renders()

    def _request_json(self, method: str, path: str, body=None):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json; charset=utf-8"} if payload is not None else {}
        conn.request(method, path, body=payload, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        status = response.status
        headers = dict(response.getheaders())
        conn.close()
        data = json.loads(raw.decode("utf-8")) if raw else {}
        return status, headers, data

    def _base_project(self):
        return {
            "name": "R7.3 gateway",
            "case_w": 70.0,
            "case_l": 90.0,
            "case_h": 30.0,
            "holes": [],
            "texts": [],
            "text_items": [],
            "displays": [],
            "constraints": [],
            "_project_constraints": [],
        }

    def test_post_command_mutates_server_session_and_returns_command_result(self):
        status, _headers, result = self._request_json(
            "POST",
            "/api/command",
            {
                "project": self._base_project(),
                "command": "project.patch_params",
                "payload": {"changes": {"case_w": 82.5}},
                "source": "r7.3-test",
            },
        )
        self.assertEqual(200, status)
        self.assertEqual("1.0", result["contract_version"])
        self.assertEqual("project.patch_params", result["command"])
        self.assertTrue(result["changed"])
        self.assertEqual(82.5, result["snapshot"]["case_w"])
        self.assertRegex(result["fingerprint"], r"^[0-9a-f]{64}$")

        # Druga komenda nie przesyła projektu: korzysta z sesyjnego snapshotu Gateway.
        status, _headers, second = self._request_json(
            "POST",
            "/api/command",
            {"command": "project.patch_params", "payload": {"changes": {"case_h": 44.0}}},
        )
        self.assertEqual(200, status)
        self.assertEqual(82.5, second["snapshot"]["case_w"])
        self.assertEqual(44.0, second["snapshot"]["case_h"])
        self.assertNotEqual(result["fingerprint"], second["fingerprint"])

    def test_invalid_command_payload_returns_400_without_mutating_server_state(self):
        base = self._base_project()
        ok_status, _h, first = self._request_json(
            "POST", "/api/command",
            {"project": base, "command": "project.patch_params", "payload": {"changes": {"case_w": 77.0}}},
        )
        self.assertEqual(200, ok_status)
        before_fp = first["fingerprint"]

        status, _headers, error = self._request_json(
            "POST", "/api/command",
            {"command": "hole.update", "payload": {"selector": {"index": 0}}},
        )
        self.assertEqual(400, status)
        self.assertFalse(error["ok"])
        self.assertEqual("validation_error", error["error_type"])
        self.assertTrue(error["error"])

        status, _headers, after = self._request_json(
            "POST", "/api/command",
            {"command": "project.patch_params", "payload": {"changes": {"case_l": 91.0}}},
        )
        self.assertEqual(200, status)
        self.assertEqual(77.0, after["snapshot"]["case_w"])
        self.assertNotEqual(before_fp, after["fingerprint"])

    def test_execution_failure_returns_500(self):
        status, _headers, result = self._request_json(
            "POST", "/api/command",
            {
                "project": self._base_project(),
                "command": "hole.delete",
                "payload": {"selector": {"index": 999}},
            },
        )
        self.assertEqual(500, status)
        self.assertFalse(result["ok"])
        self.assertEqual("execution_error", result["error_type"])

    def test_sse_stream_delivers_project_changed_event_with_fingerprint(self):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/api/events?timeout=3&limit=1")
        response = conn.getresponse()
        self.assertEqual(200, response.status)
        self.assertEqual("text/event-stream; charset=utf-8", response.getheader("Content-Type"))

        command_result = {}
        def send_command():
            time.sleep(0.1)
            status, _headers, body = self._request_json(
                "POST", "/api/command",
                {
                    "project": self._base_project(),
                    "command": "project.patch_params",
                    "payload": {"changes": {"case_w": 88.0}},
                },
            )
            command_result.update(status=status, body=body)

        sender = threading.Thread(target=send_command, daemon=True)
        sender.start()
        raw = response.read().decode("utf-8")
        conn.close()
        sender.join(timeout=5)

        self.assertEqual(200, command_result["status"])
        self.assertIn("event: project.model.changed", raw)
        data_lines = [line[6:] for line in raw.splitlines() if line.startswith("data: ")]
        self.assertTrue(data_lines)
        event_data = json.loads(data_lines[-1])
        self.assertEqual(command_result["body"]["fingerprint"], event_data["fingerprint"])
        self.assertEqual("project.patch_params", event_data["command"])

    def test_render_job_update_is_published_to_event_stream(self):
        job_id = "r73-render-job"
        with self.web.RENDER_JOBS_LOCK:
            self.web.RENDER_JOBS[job_id] = {
                "job_id": job_id,
                "status": "queued",
                "stage": "Oczekiwanie",
                "cancel_event": threading.Event(),
            }
        cursor = self.web.EVENT_BROKER.latest_id
        self.web._job_update(job_id, status="running", stage="OpenSCAD")
        events = self.web.EVENT_BROKER.wait_since(cursor, timeout=1.0)
        render_events = [e for e in events if e["event"] == "render.job.status"]
        self.assertEqual(1, len(render_events))
        self.assertEqual(job_id, render_events[0]["data"]["job_id"])
        self.assertEqual("running", render_events[0]["data"]["status"])
        self.assertEqual("OpenSCAD", render_events[0]["data"]["stage"])

    def test_importing_headless_web_server_does_not_load_tkinter_or_caselab_ui(self):
        # Sprawdzamy w osobnym procesie, bo ten proces mógł wcześniej importować inne testy.
        import subprocess
        code = (
            "import sys; import caselab_web_server; "
            "print(int(any(k == 'tkinter' or k.startswith('tkinter.') for k in sys.modules))); "
            "print(int(any(k == 'caselab_ui' or k.startswith('caselab_ui.') for k in sys.modules)))"
        )
        proc = subprocess.run([sys.executable, "-c", code], cwd=str(self.web.BUNDLE_ROOT), capture_output=True, text=True, check=True)
        lines = [line.strip() for line in proc.stdout.splitlines() if line.strip() in {"0", "1"}]
        self.assertGreaterEqual(len(lines), 2, proc.stdout)
        self.assertEqual(["0", "0"], lines[-2:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
