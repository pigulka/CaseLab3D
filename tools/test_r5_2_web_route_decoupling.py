"""R5.2 — kontrakt Web Route Decoupling & Bypass Elimination.

Test naprowadzający dla usunięcia legacy bypassów z caselab_web_server.py.
Endpointy mają korzystać wyłącznie z publicznych granic ProjectController /
SharedCoreAPI / AsyncExporter, przy zachowaniu kontraktu HTTP frontendu.
"""
from __future__ import annotations

import ast
import copy
import http.client
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from _pytest_server_helpers import start_server_thread, stop_server_thread
from caselab_core.async_exporter import AsyncExporter

SERVER_PATH = PROJECT_ROOT / "caselab_web_server.py"
SERVER_TEXT = SERVER_PATH.read_text(encoding="utf-8")
SERVER_TREE = ast.parse(SERVER_TEXT, filename=str(SERVER_PATH))


def _function_source(name: str, *, owner: str | None = None) -> str:
    for node in ast.walk(SERVER_TREE):
        if owner and isinstance(node, ast.ClassDef) and node.name == owner:
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == name:
                    return ast.get_source_segment(SERVER_TEXT, item) or ""
        if owner is None and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(SERVER_TEXT, node) or ""
    raise AssertionError(f"Nie znaleziono funkcji {owner + '.' if owner else ''}{name}")


class R52WebRouteDecouplingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.web = importlib.import_module("caselab_web_server")

    def setUp(self) -> None:
        self.web.reset_command_gateway_for_tests()
        self._old_api = self.web._SHARED_CORE_API
        self._old_projects = self.web.PROJECTS
        self._old_output = self.web.OUTPUT
        self._old_generate_full_scad = self.web.generate_full_scad
        self._tmp = tempfile.TemporaryDirectory(prefix="caselab-r52-")
        root = Path(self._tmp.name)
        self.web.PROJECTS = root / "projects"
        self.web.OUTPUT = root / "output"
        self.web.PROJECTS.mkdir(parents=True, exist_ok=True)
        self.web.OUTPUT.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self.web.shutdown_renders()
        self.web._SHARED_CORE_API = self._old_api
        self.web.PROJECTS = self._old_projects
        self.web.OUTPUT = self._old_output
        self.web.generate_full_scad = self._old_generate_full_scad
        self.web.reset_command_gateway_for_tests()
        self._tmp.cleanup()

    @staticmethod
    def _request(server, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        host, port = server.server_address
        connection = http.client.HTTPConnection(host, port, timeout=10)
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {} if payload is None else {"Content-Type": "application/json; charset=utf-8"}
        try:
            connection.request(method, path, body=payload, headers=headers)
            response = connection.getresponse()
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw)
        finally:
            connection.close()

    def test_handler_has_no_direct_repository_or_legacy_scad_bypass(self) -> None:
        source = _function_source("do_POST", owner="Handler")
        self.assertNotIn("ProjectRepository()", source)
        self.assertNotIn("generate_full_scad(", source)
        self.assertIn("save_project_dict(", source)
        self.assertIn("generate_scad_via_core(", source)

    def test_project_preparation_migrates_through_project_controller(self) -> None:
        source = _function_source("prepare_full_project")
        self.assertNotIn("ProjectRepository()", source)
        self.assertIn("get_project_controller().migrate_project_dict(", source)

    def test_render_and_scad_route_share_public_core_generator_boundary(self) -> None:
        worker = _function_source("_render_worker")
        self.assertNotIn("generate_full_scad(", worker)
        self.assertIn("generate_scad_via_core(", worker)
        core_generator = _function_source("generate_scad_via_core")
        self.assertIn("get_shared_core_api().generate_scad(", core_generator)
        self.assertNotIn("load_desktop_engine", core_generator)

    def test_artifact_routes_are_hidden_behind_async_exporter_boundary(self) -> None:
        handler = _function_source("do_POST", owner="Handler")
        for token in (
            "pipeline.export_complete_stl_set(",
            "pipeline.export_png_viewset(",
            "pipeline.export_profile(",
        ):
            self.assertNotIn(token, handler)
        pipeline_factory = _function_source("create_artifact_pipeline")
        self.assertNotIn("generate_full_scad(", pipeline_factory)
        self.assertIn("generate_scad_via_core(", pipeline_factory)
        self.assertTrue(issubclass(self.web.WebArtifactExportRunner, AsyncExporter))

    def test_save_and_scad_http_contracts_are_unchanged_while_using_public_core(self) -> None:
        calls: dict[str, list] = {"migrate": [], "save": [], "scad": []}

        class FakeController:
            def migrate_project_dict(self, data):
                calls["migrate"].append(copy.deepcopy(dict(data)))
                result = copy.deepcopy(dict(data))
                result.setdefault("_repository_format_version", 1)
                return result

            def save_project_dict(self, data, path):
                calls["save"].append((copy.deepcopy(dict(data)), Path(path)))
                return Path(path)

        class FakeSharedCoreAPI:
            controller = FakeController()

            def generate_scad(self, project, mode="assembly"):
                calls["scad"].append((copy.deepcopy(dict(project)), str(mode)))
                return {"mode": str(mode), "code": "// R5.2 public core\n"}

        self.web._SHARED_CORE_API = FakeSharedCoreAPI()

        def forbidden_legacy_generator(*_args, **_kwargs):
            raise AssertionError("legacy generate_full_scad bypass invoked")

        self.web.generate_full_scad = forbidden_legacy_generator
        server = self.web.create_local_server(0)
        thread = start_server_thread(server)
        try:
            project = {
                "name": "R5_2 API",
                "case_w": 70,
                "case_l": 90,
                "case_h": 30,
                "wall": 2,
                "holes": [],
                "texts": [],
                "text_items": [],
            }
            save_status, save_payload = self._request(server, "POST", "/api/save", {"project": project})
            self.assertEqual(200, save_status, save_payload)
            self.assertEqual({"ok": True, "filename": "R5_2_API.caselab.json"}, save_payload)
            self.assertEqual(1, len(calls["save"]))

            scad_status, scad_payload = self._request(
                server, "POST", "/api/scad", {"project": project, "part": "body", "fast_preview": True}
            )
            self.assertEqual(200, scad_status, scad_payload)
            self.assertEqual(True, scad_payload.get("ok"))
            self.assertEqual("R5_2_API.scad", scad_payload.get("filename"))
            self.assertEqual("/downloads/R5_2_API.scad", scad_payload.get("url"))
            self.assertEqual("// R5.2 public core\n", (self.web.OUTPUT / "R5_2_API.scad").read_text(encoding="utf-8"))
            self.assertEqual(1, len(calls["scad"]))
            self.assertEqual("body", calls["scad"][0][1])
            self.assertLessEqual(int(calls["scad"][0][0].get("fn", 20)), 20)
        finally:
            stop_server_thread(server, thread)


if __name__ == "__main__":
    unittest.main(verbosity=2)
