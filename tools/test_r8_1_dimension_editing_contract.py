"""R8.1 — UI Refinement & Dimension Editing contract.

New dimension UX must remain backend-authoritative.  DOM values are only drafts;
commits, quick wall presets and Undo/Redo all flow through project.patch_params /
history commands and are replaced by CommandResult.snapshot.
"""
from __future__ import annotations

import http.client
import importlib
import json
import re
import subprocess
import unittest
from pathlib import Path

from _pytest_server_helpers import start_server_thread, stop_server_thread

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
NODE = ROOT / "tools" / "test_r8_1_dimension_editing_contract.js"
CONTROLLER = (ROOT / "caselab_core" / "project_controller.py").read_text(encoding="utf-8")
SHARED = (ROOT / "caselab_core" / "shared_api.py").read_text(encoding="utf-8")


def function_source(name: str) -> str:
    match = re.search(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", APP)
    if not match:
        raise AssertionError(f"missing function {name}")
    start = match.start(); brace = match.end() - 1; depth = 0; quote = None; escaped = False
    for i in range(brace, len(APP)):
        c = APP[i]
        if quote:
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif c == quote: quote = None
            continue
        if c in {'"', "'", '`'}: quote = c
        elif c == '{': depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0: return APP[start:i + 1]
    raise AssertionError(f"unterminated function {name}")


class R81DimensionEditingContract(unittest.TestCase):
    def test_dimension_toolbar_exposes_standard_wall_presets(self) -> None:
        self.assertIn('id="dimensionUxToolbar"', HTML)
        for value in ("1.2", "1.6", "2.0", "2.4"):
            self.assertRegex(HTML, rf'data-wall-preset="{re.escape(value)}"')
        self.assertIn('id="dimensionStepHint"', HTML)

    def test_dimension_fields_have_dedicated_keyboard_contract(self) -> None:
        self.assertIn("const DIMENSION_EDIT_FIELD_IDS", APP)
        source = function_source("dimensionInputKeydown")
        self.assertIn("ArrowUp", source)
        self.assertIn("ArrowDown", source)
        self.assertIn("Enter", source)
        self.assertIn("Escape", source)
        self.assertIn("restoreDimensionField", source)
        self.assertIn("commitDimensionField", source)

    def test_dimension_commits_and_wall_presets_use_patch_params_only(self) -> None:
        commit = function_source("commitDimensionChanges")
        preset = function_source("applyWallThicknessPreset")
        self.assertIn("sendProjectCommand('project.patch_params'", commit)
        self.assertIn("authoritativeProjectSnapshot()", commit)
        self.assertIn("commitDimensionChanges", preset)
        for key in ("wall", "wall_front", "wall_back", "wall_left", "wall_right"):
            self.assertIn(key, preset)
        self.assertNotRegex(commit, r"loadedProject\s*\[")

    def test_backend_validates_dimension_patch_before_mutation(self) -> None:
        self.assertIn("def validate_dimension_patch", CONTROLLER)
        self.assertIn("_dimension_fast_positive", CONTROLLER)
        self.assertNotIn("from caselab_geometry.parameter_contract import prepare_geometry_params", CONTROLLER)
        self.assertRegex(SHARED, r"validate_dimension_patch\([^\n]+")
        self.assertIn('command == "project.patch_params"', SHARED)

        web = importlib.import_module("caselab_web_server")
        web.reset_command_gateway_for_tests()
        server = web.create_local_server(0)
        thread = start_server_thread(server)
        host, port = server.server_address
        try:
            gateway = web.get_command_gateway()
            before_fp = gateway.fingerprint
            project = gateway.snapshot
            payload = json.dumps({
                "project": project,
                "command": "project.patch_params",
                "payload": {"changes": {"case_w": 1.0}},
                "source": "r8.1-contract",
            }, ensure_ascii=False).encode("utf-8")
            conn = http.client.HTTPConnection(host, port, timeout=10)
            try:
                conn.request("POST", "/api/command", body=payload, headers={"Content-Type": "application/json"})
                response = conn.getresponse()
                body = json.loads(response.read().decode("utf-8"))
            finally:
                conn.close()
            self.assertEqual(400, response.status, body)
            self.assertEqual("validation_error", body.get("error_type"))
            self.assertEqual("parameter_contract", body.get("details"))
            self.assertEqual(before_fp, gateway.fingerprint)
        finally:
            stop_server_thread(server, thread)
            web.shutdown_renders()
            web.reset_command_gateway_for_tests()

    def test_node_dimension_interaction_contract(self) -> None:
        result = subprocess.run(
            ["node", str(NODE)], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("PASS R8.1 Node", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
