"""R5.3 — Frontend State & Event Contract Alignment.

Kontrakt naprowadzający dla web/app.js. Frontend może utrzymywać lokalny draft
wyłącznie do podglądu podczas wpisywania; każda trwała mutacja projektu musi
przechodzić przez /api/command, a stan kanoniczny po sukcesie pochodzi z
CommandResult.snapshot zwróconego przez backend.
"""
from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_JS = PROJECT_ROOT / "web" / "app.js"
APP_TEXT = APP_JS.read_text(encoding="utf-8")
NODE_TEST = PROJECT_ROOT / "tools" / "test_r5_3_frontend_contract.js"


def _function_source(name: str) -> str:
    match = re.search(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", APP_TEXT)
    if not match:
        raise AssertionError(f"Nie znaleziono funkcji {name}")
    start = match.start()
    brace = match.end() - 1
    depth = 0
    quote = None
    escaped = False
    for index in range(brace, len(APP_TEXT)):
        char = APP_TEXT[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in {'"', "'", "`"}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return APP_TEXT[start:index + 1]
    raise AssertionError(f"Niedomknięta funkcja {name}")


class R53FrontendContractTests(unittest.TestCase):
    def test_node_mock_contract_for_command_error_and_render_polling(self) -> None:
        result = subprocess.run(
            ["node", str(NODE_TEST)], cwd=PROJECT_ROOT,
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("PASS R5.3 Node", result.stdout)

    def test_project_parameter_fields_commit_via_project_patch_params(self) -> None:
        self.assertIn("function commitProjectField(", APP_TEXT)
        source = _function_source("commitProjectField")
        self.assertIn("sendProjectCommand('project.patch_params'", source)
        self.assertIn("apply(authoritativeProjectSnapshot())", source)
        self.assertIn("ids.forEach(id=>{", APP_TEXT)
        self.assertIn("commitProjectField(id)", APP_TEXT)
        # R8.1 routes enclosure dimensions through a dedicated UX adapter,
        # still backed by the same project.patch_params command contract.
        self.assertIn("commitDimensionField(id)", APP_TEXT)

    def test_inspector_commit_is_backend_authoritative(self) -> None:
        source = _function_source("inspectorCommit")
        self.assertIn("sendProjectCommand('project.patch_params'", source)
        self.assertNotIn("apply(p)", source)
        self.assertIn("projectParamChanges(", source)

    def test_command_gateway_applies_only_backend_snapshot_and_preserves_error_details(self) -> None:
        dispatch = _function_source("dispatchProjectCommand")
        apply_result = _function_source("applyCommandSnapshot")
        self.assertIn("project:authoritativeProjectSnapshot()", dispatch)
        self.assertIn("result.details", dispatch)
        self.assertIn("apply(result.snapshot)", apply_result)
        self.assertIn("if(!result||!result.snapshot)", apply_result)
        self.assertIn("sendProjectCommand('preset.instantiate'", APP_TEXT)
        self.assertIn("new EventSource('/api/events')", APP_TEXT)
        self.assertIn("addEventListener('project.model.changed'", APP_TEXT)
        self.assertIn("addEventListener('render.job.status'", APP_TEXT)

    def test_render_status_polling_handles_terminal_states(self) -> None:
        source = _function_source("generateStl")
        self.assertIn("/api/render/start", source)
        self.assertIn("/api/render/status/", source)
        self.assertIn("j.status==='done'", source)
        self.assertIn("j.status==='error'", source)
        self.assertIn("j.status==='cancelled'", source)
        self.assertIn("activeRenderJob=null", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
