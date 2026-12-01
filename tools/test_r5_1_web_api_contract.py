"""R5.1 — diagnostyczny kontrakt granicy Web API.

Kod produkcyjny pozostaje READ-ONLY. Test zamraża realny HTTP/JSON boundary,
walidację wejścia, publiczną granicę AsyncExporter oraz jawny legacy debt,
który ma zostać usunięty dopiero w R5.2.
"""
from __future__ import annotations

import ast
import http.client
import importlib
import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from _pytest_server_helpers import start_server_thread, stop_server_thread
from caselab_core.async_exporter import AsyncExporter
from caselab_geometry.parameter_contract import prepare_geometry_params

SERVER_PATH = PROJECT_ROOT / "caselab_web_server.py"
APP_JS_PATH = PROJECT_ROOT / "web" / "app.js"
SERVER_TEXT = SERVER_PATH.read_text(encoding="utf-8")
APP_JS_TEXT = APP_JS_PATH.read_text(encoding="utf-8")
SERVER_TREE = ast.parse(SERVER_TEXT, filename=str(SERVER_PATH))


class R51WebApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.web = importlib.import_module("caselab_web_server")

    def setUp(self) -> None:
        self.web.reset_command_gateway_for_tests()
        self._old_engine = self.web._ENGINE
        self._old_engine_error = self.web._ENGINE_ERROR
        self.server = self.web.create_local_server(0)
        self.thread = start_server_thread(self.server)
        self.host, self.port = self.server.server_address

    def tearDown(self) -> None:
        stop_server_thread(self.server, self.thread)
        self.web.shutdown_renders()
        self.web._ENGINE = self._old_engine
        self.web._ENGINE_ERROR = self._old_engine_error
        self.web.reset_command_gateway_for_tests()

    def _request(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=10)
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {} if payload is None else {"Content-Type": "application/json; charset=utf-8"}
        try:
            connection.request(method, path, body=payload, headers=headers)
            response = connection.getresponse()
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw)
        finally:
            connection.close()

    def test_core_status_http_json_schema_is_stable(self) -> None:
        """GET /api/core/status zwraca jawny, serializowalny schemat API."""
        status, payload = self._request("GET", "/api/core/status")
        self.assertEqual(200, status, payload)
        self.assertEqual(True, payload.get("ok"))
        self.assertEqual("1.0", payload.get("api_version"))
        self.assertIsInstance(payload.get("app_version"), str)
        self.assertIsInstance(payload.get("operations"), list)
        self.assertIn("dispatch_command", payload["operations"])
        self.assertEqual(True, payload.get("tkinter_free"))
        json.dumps(payload, ensure_ascii=False)

    def test_invalid_command_returns_400_without_session_mutation(self) -> None:
        """Walidacja command_manifest następuje przed zmianą snapshotu sesji."""
        gateway = self.web.get_command_gateway()
        before = gateway.fingerprint
        status, payload = self._request(
            "POST",
            "/api/command",
            {"command": "hole.add", "payload": {"item": "not-an-object"}},
        )
        self.assertEqual(400, status, payload)
        self.assertEqual(False, payload.get("ok"))
        self.assertEqual("validation_error", payload.get("error_type"))
        self.assertIsInstance(payload.get("error"), str)
        self.assertEqual(before, self.web.get_command_gateway().fingerprint)

    def test_scad_http_maps_parameter_contract_error_to_400(self) -> None:
        """Realny parameter_contract waliduje dane użyte przez ścieżkę /api/scad."""
        class ContractEngine:
            @staticmethod
            def generate_scad(params, part):
                # Adapter jest wyłącznie testowy; walidator jest prawdziwym
                # caselab_geometry.parameter_contract.prepare_geometry_params.
                prepare_geometry_params(params)
                return "// R5.1 contract probe\n"

        self.web._ENGINE = ContractEngine()
        self.web._ENGINE_ERROR = None
        status, payload = self._request(
            "POST",
            "/api/scad",
            {"project": {"name": "R5_1_BAD", "case_w": 10, "case_l": 20, "case_h": 20,
                         "wall": 2, "wall_left": 6, "wall_right": 6,
                         "holes": [], "texts": [], "text_items": []}},
        )
        self.assertEqual(400, status, payload)
        self.assertIn("error", payload)
        self.assertIsInstance(payload["error"], str)

    def test_web_export_runner_uses_public_async_exporter_interface(self) -> None:
        """WebExportRunner dziedziczy po AsyncExporter i wywołuje execute_export()."""
        self.assertTrue(issubclass(self.web.WebExportRunner, AsyncExporter))
        self.assertTrue(callable(getattr(self.web.WebExportRunner, "execute_export", None)))
        self.assertIn("runner.execute_export(AsyncExportJob(", SERVER_TEXT)
        self.assertIn("ScadEngineProcessRunner()", SERVER_TEXT)
        self.assertIn("ExportFileSystemPort()", SERVER_TEXT)

    def test_r5_1_freezes_legacy_boundary_inventory_for_r5_2(self) -> None:
        """Historyczny inwentarz R5.1 pozostaje kontrolowany po eliminacji bypassów R5.2."""
        inventory = {
            "SAVE_DIRECT_PROJECT_REPOSITORY": SERVER_TEXT.count("ProjectRepository().save_project_dict("),
            "SCAD_DIRECT_WRITE": SERVER_TEXT.count("scad.write_text(generate_full_scad("),
            "ARTIFACT_PIPELINE_DIRECT_SCAD_CALLBACK": SERVER_TEXT.count(
                "scad_generator=lambda project, mode: generate_full_scad(dict(project), mode, False)"
            ),
            "ARTIFACT_PIPELINE_DIRECT_EXPORT_CALLS": sum(
                SERVER_TEXT.count(token) for token in (
                    "pipeline.export_complete_stl_set(",
                    "pipeline.export_png_viewset(",
                    "pipeline.export_profile(",
                )
            ),
            "WEB_PARAMETER_CONTRACT_DIRECT_IMPORT": SERVER_TEXT.count("caselab_geometry.parameter_contract"),
        }
        self.assertEqual(
            {
                "SAVE_DIRECT_PROJECT_REPOSITORY": 0,
                "SCAD_DIRECT_WRITE": 0,
                "ARTIFACT_PIPELINE_DIRECT_SCAD_CALLBACK": 0,
                # Metody pipeline istnieją wyłącznie za WebArtifactExportRunner;
                # R5.2 zabrania ich bezpośrednio w Handler.do_POST.
                "ARTIFACT_PIPELINE_DIRECT_EXPORT_CALLS": 3,
                "WEB_PARAMETER_CONTRACT_DIRECT_IMPORT": 0,
            },
            inventory,
        )
        # Frontend ma już wspólną bramę komend/SSE, ale nadal utrzymuje
        # route-specific endpointy render/save/export — świadomy zakres R5.2/R5.3.
        self.assertIn("fetch('/api/command'", APP_JS_TEXT)
        self.assertIn("new EventSource('/api/events')", APP_JS_TEXT)
        for endpoint in ("/api/save", "/api/scad", "/api/render/start", "/api/export/package"):
            self.assertIn(endpoint, APP_JS_TEXT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
