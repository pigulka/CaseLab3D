from __future__ import annotations

import copy
import hashlib
import http.client
import importlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _pytest_server_helpers import start_server_thread, stop_server_thread

from caselab_core import (
    ProjectCoreFacade,
    ScadService,
    ProjectValidationService,
    AssemblyValidationService,
    GeometryValidationService,
    ProjectController,
    SharedCoreAPI,
)
from caselab_core.command_manifest import canonical_project_snapshot, project_fingerprint
from caselab_core.lazy_preset_library import LazyPresetLibrary


class R77ParityVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = importlib.import_module("caselab_web_server")
        cls.web.load_desktop_engine()

    def setUp(self):
        self.web.reset_command_gateway_for_tests()
        self.server = self.web.create_local_server(0)
        self.thread = start_server_thread(self.server)
        self.host, self.port = self.server.server_address
        self.desktop_api = self._build_desktop_api()

    def tearDown(self):
        stop_server_thread(self.server, self.thread)
        self.web.shutdown_renders()

    def _build_desktop_api(self) -> SharedCoreAPI:
        presets = LazyPresetLibrary(ROOT / "presets")
        core = ProjectCoreFacade(presets)
        controller = ProjectController(
            core=core,
            scad_service=ScadService(lambda params, mode: self.web.generate_full_scad(params, mode, False)),
            project_validation=ProjectValidationService(),
            assembly_validation=AssemblyValidationService(lambda params: []),
            geometry_validation=GeometryValidationService(),
        )
        return SharedCoreAPI(controller, app_version=self.web.APP_VERSION)

    @staticmethod
    def _base_project() -> dict:
        project = json.loads((ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json").read_text(encoding="utf-8-sig"))
        project.update({
            "name": "R7.7_PARITY",
            "case_w": 84.0,
            "case_l": 106.0,
            "case_h": 42.0,
            "wall": 2.0,
            "wall_front": 2.0,
            "wall_back": 2.0,
            "wall_left": 2.0,
            "wall_right": 2.0,
            "bottom": 2.0,
            "lid_th": 2.0,
            "corner_r": 4.0,
            "shell_split_z": 22.0,
            "holes": [],
            "texts": [],
            "text_items": [],
            "displays": [],
            "constraints": [],
            "_project_constraints": [],
        })
        return canonical_project_snapshot(project)

    def _fan40_name(self) -> str:
        catalog = self.desktop_api.preset_catalog()
        matches = [
            row["name"] for row in catalog.get("items", [])
            if row.get("compound") and "FAN 40" in str(row.get("name", "")).upper()
        ]
        self.assertTrue(matches, "Brak compound presetu FAN 40 w katalogu R7")
        return matches[0]

    def _sequence(self) -> list[tuple[str, dict]]:
        fan = self._fan40_name()
        return [
            ("project.patch_params", {"changes": {
                "case_w": 92.0,
                "case_l": 118.0,
                "case_h": 46.0,
                "shell_split_z": 24.0,
                "front_panel_enabled": True,
                "front_panel_mount": "wsuwany",
                "front_slide_left_rail_w": 2.4,
                "front_slide_right_rail_w": 2.4,
                "front_slide_stop_enabled": True,
                "front_slide_stop_x": 7.0,
                "back_panel_enabled": True,
                "back_panel_mount": "wsuwany",
                "back_slide_left_rail_d": 1.8,
                "back_slide_right_rail_d": 1.8,
            }}),
            ("hole.add", {"item": {
                "id": "parity_hole",
                "_core_id": "parity_hole_core",
                "name": "PARITY PORT",
                "wall": "front",
                "type": "rounded_rect",
                "x": 13.0,
                "y": 0.0,
                "z": 18.0,
                "w": 12.0,
                "h": 7.0,
                "radius": 1.2,
            }}),
            ("hole.mirror", {"selector": {"id": "parity_hole"}, "axis": "x", "make_copy": True}),
            ("text.add", {"item": {
                "id": "parity_text",
                "_core_id": "parity_text_core",
                "name": "PARITY",
                "text": "CASELAB R7",
                "wall": "lid",
                "mode": "engraved",
                "x": 16.0,
                "y": 8.0,
                "z": 0.0,
                "size": 5.0,
                "depth": 0.45,
            }}),
            ("text.mirror", {"selector": {"id": "parity_text"}, "axis": "x", "make_copy": True}),
            ("preset.instantiate", {"name": fan, "overrides": {
                "wall": "front",
                "translate": {"x": 0.0, "y": 0.0, "z": 28.0},
            }}),
            ("preset.instantiate", {"name": "@advanced:wallpaper", "overrides": {
                "wall": "lid",
                "pattern": "HEX MESH",
                "mode": "recess",
                "depth": 0.35,
                "margin": 4.0,
                "rivet_pitch": 12.0,
                "rivet_d": 1.4,
            }}),
            ("preset.instantiate", {"name": "@advanced:edge_armor", "overrides": {
                "style": "INDUSTRIAL",
                "scopes": ["body", "lid"],
                "width": 3.2,
                "depth": 0.55,
                "rivets": True,
            }}),
            ("preset.instantiate", {"name": "@advanced:panel_seam", "overrides": {
                "style": "DOUBLE SEAM",
                "height": 1.1,
                "depth": 0.30,
                "count": 2,
                "gap": 3.0,
                "rivets": True,
            }}),
        ]

    def _post(self, path: str, body: dict) -> tuple[int, dict]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=30)
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        connection.request("POST", path, raw, {"Content-Type": "application/json; charset=utf-8"})
        response = connection.getresponse()
        payload = json.loads(response.read().decode("utf-8"))
        status = response.status
        connection.close()
        return status, payload

    def _execute_direct(self, base: dict, sequence: list[tuple[str, dict]]) -> tuple[dict, list[str]]:
        project = copy.deepcopy(base)
        fingerprints: list[str] = []
        for command, payload in sequence:
            response = self.desktop_api.dispatch_command({
                "project": project,
                "command": command,
                "payload": copy.deepcopy(payload),
                "source": "desktop-parity",
            })
            result = response["result"]
            project = result["snapshot"]
            fingerprints.append(result["fingerprint"])
        return canonical_project_snapshot(project), fingerprints

    def _execute_rest(self, base: dict, sequence: list[tuple[str, dict]]) -> tuple[dict, list[str]]:
        project: dict | None = None
        fingerprints: list[str] = []
        for index, (command, payload) in enumerate(sequence):
            request = {
                "command": command,
                "payload": copy.deepcopy(payload),
                "source": "web-parity",
            }
            if index == 0:
                request["project"] = copy.deepcopy(base)
            status, result = self._post("/api/command", request)
            self.assertEqual(200, status, result)
            project = result["snapshot"]
            fingerprints.append(result["fingerprint"])
        self.assertIsNotNone(project)
        return canonical_project_snapshot(project or {}), fingerprints

    def test_complex_desktop_vs_rest_sequence_is_bit_identical(self):
        base = self._base_project()
        sequence = self._sequence()
        desktop, direct_fps = self._execute_direct(base, sequence)
        web, rest_fps = self._execute_rest(base, sequence)

        self.assertEqual(direct_fps, rest_fps, "Fingerprint musi być równy po każdym kroku sekwencji")
        self.assertEqual(desktop, web, "Canonical Project Snapshot Desktop/Web musi być bitowo równy")
        self.assertEqual(project_fingerprint(desktop), project_fingerprint(web))
        self.assertEqual(project_fingerprint(desktop), direct_fps[-1])

        holes = desktop["holes"]
        self.assertTrue(any("FAN 40" in str(h.get("preset_source_name", "")).upper() for h in holes))
        self.assertTrue(any(h.get("wallpaper_generated") for h in holes))
        self.assertTrue(any(h.get("edge_armor_config") for h in holes))
        self.assertTrue(any(h.get("panel_seam_config") for h in holes))

    def test_final_scad_sha256_is_equal_for_direct_and_rest_paths(self):
        base = self._base_project()
        sequence = self._sequence()
        desktop, _ = self._execute_direct(base, sequence)
        web, _ = self._execute_rest(base, sequence)

        direct = self.desktop_api.generate_scad(desktop, "assembly")
        status, rest = self._post("/api/core", {"operation": "generate_scad", "project": web, "mode": "assembly"})
        self.assertEqual(200, status, rest)
        rest_result = rest["result"]
        self.assertEqual(direct["project_fingerprint"], rest_result["project_fingerprint"])
        self.assertEqual(direct["code_sha256"], rest_result["code_sha256"])
        self.assertEqual(
            hashlib.sha256(direct["code"].encode("utf-8")).hexdigest(),
            hashlib.sha256(rest_result["code"].encode("utf-8")).hexdigest(),
        )

    def test_rest_event_log_ends_with_same_final_fingerprint(self):
        base = self._base_project()
        sequence = self._sequence()
        final, fingerprints = self._execute_rest(base, sequence)
        events = self.web.EVENT_BROKER.wait_since(0, timeout=0)
        model_events = [event for event in events if event.get("event") == "project.model.changed"]
        self.assertEqual(len(sequence), len(model_events))
        self.assertEqual(fingerprints[-1], model_events[-1]["data"]["fingerprint"])
        self.assertEqual(project_fingerprint(final), model_events[-1]["data"]["fingerprint"])

    def test_headless_backend_import_does_not_load_tk_or_caselab_ui(self):
        code = """
import sys
import caselab_core.command_dispatcher
import caselab_core.shared_api
import caselab_core.artifact_pipeline
import caselab_web_server
print('TK=' + str(any(k == 'tkinter' or k.startswith('tkinter.') for k in sys.modules)))
print('UI=' + str(any(k == 'caselab_ui' or k.startswith('caselab_ui.') for k in sys.modules)))
"""
        env = dict(**__import__("os").environ)
        env["PYTHONPATH"] = str(ROOT)
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, text=True, capture_output=True, timeout=30)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("TK=False", result.stdout)
        self.assertIn("UI=False", result.stdout)

    def test_r6_io_and_layer_guardrail_remains_green(self):
        env = dict(**__import__("os").environ)
        env["PYTHONPATH"] = str(ROOT)
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "test_r6_full_system_architecture_guardrail.py")],
            cwd=ROOT, env=env, text=True, capture_output=True, timeout=60,
        )
        self.assertEqual(0, result.returncode, result.stdout + "\n" + result.stderr)
        self.assertIn("OK", result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
