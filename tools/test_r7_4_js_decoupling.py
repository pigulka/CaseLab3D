from __future__ import annotations

import http.client
import importlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _pytest_server_helpers import start_server_thread, stop_server_thread

APP_JS = ROOT / "web" / "app.js"


def _function_body(source: str, name: str) -> str:
    match = re.search(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", source)
    if not match:
        return ""
    start = source.find("{", match.start())
    depth = 0
    quote = None
    escaped = False
    i = start
    while i < len(source):
        ch = source[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
        else:
            if ch in {"'", '"', "`"}:
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return source[match.start(): i + 1]
        i += 1
    return source[match.start():]


class WebCommandDecouplingContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = importlib.import_module("caselab_web_server")
        cls.js = APP_JS.read_text(encoding="utf-8")

    def setUp(self):
        self.web.reset_command_gateway_for_tests()
        self.server = self.web.create_local_server(0)
        self.thread = start_server_thread(self.server)
        self.host, self.port = self.server.server_address

    def tearDown(self):
        stop_server_thread(self.server, self.thread)
        self.web.shutdown_renders()

    def _request(self, body):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        payload = json.dumps(body).encode("utf-8")
        conn.request("POST", "/api/command", body=payload, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read()
        status = response.status
        conn.close()
        return status, json.loads(raw.decode("utf-8"))

    @staticmethod
    def _base_project():
        return {
            "name": "R7.4 Web parity",
            "case_w": 70.0,
            "case_l": 90.0,
            "case_h": 30.0,
            "wall": 0.5,
            "bottom": 2.0,
            "lid_th": 2.0,
            "holes": [],
            "texts": [],
            "text_items": [],
            "displays": [],
            "constraints": [],
            "_project_constraints": [],
        }

    def test_web_uses_shared_command_and_sse_gateways(self):
        self.assertRegex(self.js, r"fetch\(\s*['\"]\/api\/command['\"]")
        self.assertRegex(self.js, r"new\s+EventSource\(\s*['\"]\/api\/events['\"]")
        self.assertIn("project.model.changed", self.js)
        self.assertIn("fingerprint", self.js)

    def test_named_web_mutators_are_command_wrappers_not_local_collection_mutators(self):
        command_wrappers = {
            "saveHole", "deleteHole", "duplicateHole", "toggleHole", "copyHoleToOppositePanel",
            "mirrorSelectedHole", "createHoleSeries", "saveText", "deleteText", "duplicateText",
            "toggleText", "copyTextOpposite", "mirrorSelectedText", "commitRepair", "undoEdit", "redoEdit",
        }
        for name in sorted(command_wrappers):
            body = _function_body(self.js, name)
            self.assertTrue(body, f"Brak funkcji {name}")
            self.assertIn("sendProjectCommand", body, name)
            self.assertNotRegex(body, r"\.(?:splice|push)\s*\(", name)
            self.assertNotRegex(body, r"\b(?:holes|texts|text_items)\s*=", name)
        for removed in ("normalizeHole", "normalizeProjectText", "applyRepairToProject", "applyHistoryAt"):
            self.assertFalse(_function_body(self.js, removed), f"Lokalna reguła nadal istnieje: {removed}")

    def test_hole_commands_normalize_in_core_and_keep_snapshot_fingerprint_consistent(self):
        status, result = self._request({
            "project": self._base_project(), "command": "hole.add",
            "payload": {"item": {"name": "Port", "type": "circle", "w": "6", "x": "1"}},
        })
        self.assertEqual(200, status)
        hole = result["snapshot"]["holes"][0]
        self.assertEqual("panel_front", hole["wall"])
        self.assertEqual(6.0, hole["w"])
        self.assertEqual(6.0, hole["h"])
        self.assertEqual(0.0, hole["radius"])
        self.assertTrue(hole["enabled"])
        self.assertRegex(result["fingerprint"], r"^[0-9a-f]{64}$")

        status, duplicate = self._request({"command": "hole.duplicate", "payload": {"selector": {"id": hole["id"]}, "offset": {"x": 2}}})
        self.assertEqual(200, status)
        self.assertEqual(2, len(duplicate["snapshot"]["holes"]))
        self.assertNotEqual(result["fingerprint"], duplicate["fingerprint"])

    def test_text_commands_normalize_in_core_and_mirror_via_gateway(self):
        status, result = self._request({
            "project": self._base_project(), "command": "text.add",
            "payload": {"item": {"text": "POWER", "x": "2", "size": "4"}},
        })
        self.assertEqual(200, status)
        text = result["snapshot"]["texts"][0]
        self.assertEqual("POWER", text["text"])
        self.assertEqual("lid", text["wall"])
        self.assertEqual("engraved", text["mode"])
        self.assertEqual(4.0, text["size"])
        self.assertEqual(result["snapshot"]["texts"], result["snapshot"]["text_items"])

        status, mirrored = self._request({"command": "text.mirror", "payload": {"selector": {"id": text["id"]}, "axis": "x", "make_copy": True}})
        self.assertEqual(200, status)
        self.assertEqual(2, len(mirrored["snapshot"]["texts"]))
        self.assertEqual(-2.0, mirrored["snapshot"]["texts"][1]["x"])

    def test_repair_and_history_run_on_server_snapshot(self):
        status, repaired = self._request({
            "project": self._base_project(), "command": "repair.apply", "payload": {"repair_id": "wall"}
        })
        self.assertEqual(200, status)
        self.assertEqual(1.2, repaired["snapshot"]["wall"])
        repaired_fp = repaired["fingerprint"]

        status, undone = self._request({"command": "history.undo", "payload": {"steps": 1}})
        self.assertEqual(200, status)
        self.assertEqual(0.5, undone["snapshot"]["wall"])
        self.assertNotEqual(repaired_fp, undone["fingerprint"])

        status, redone = self._request({"command": "history.redo", "payload": {"steps": 1}})
        self.assertEqual(200, status)
        self.assertEqual(1.2, redone["snapshot"]["wall"])
        self.assertEqual(repaired_fp, redone["fingerprint"])

    def test_invalid_frontend_command_returns_400_and_does_not_corrupt_session(self):
        status, first = self._request({"project": self._base_project(), "command": "project.patch_params", "payload": {"changes": {"case_w": 81}}})
        self.assertEqual(200, status)
        status, error = self._request({"command": "hole.update", "payload": {"selector": {"index": 0}}})
        self.assertEqual(400, status)
        self.assertEqual("validation_error", error["error_type"])
        status, next_result = self._request({"command": "project.patch_params", "payload": {"changes": {"case_h": 31}}})
        self.assertEqual(200, status)
        self.assertEqual(81, next_result["snapshot"]["case_w"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
