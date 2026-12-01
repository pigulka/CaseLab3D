from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.command_manifest import CommandEnvelope, command_names, project_fingerprint
from caselab_core.command_dispatcher import ProjectCommandDispatcher
from caselab_core.facade import ProjectCoreFacade
from caselab_core.preset_service import PresetService
from caselab_core.project_controller import ProjectController
from caselab_core.scad_service import ScadService
from caselab_core.shared_api import SharedCoreAPI
from caselab_core.validation_services import (
    AssemblyValidationService,
    GeometryValidationService,
    ProjectValidationService,
)


def base_project() -> dict:
    return {
        "case_w": 80.0,
        "case_l": 100.0,
        "case_h": 40.0,
        "wall": 0.8,
        "bottom": 2.0,
        "lid_th": 2.0,
        "corner_r": 4.0,
        "split_z": 22.0,
        "holes": [
            {"id": "h1", "_core_id": "hole_h1", "name": "H1", "wall": "front", "type": "rect", "x": 2.0, "y": 0.0, "z": 5.0, "w": 8.0, "h": 5.0},
            {"id": "h2", "_core_id": "hole_h2", "name": "H2", "wall": "lid", "type": "circle", "x": 10.0, "y": 3.0, "z": 0.0, "w": 4.0, "h": 4.0},
        ],
        "texts": [
            {"id": "t1", "_core_id": "text_t1", "text": "ONE", "wall": "lid", "x": 1.0, "y": 2.0, "z": 0.0},
            {"id": "t2", "_core_id": "text_t2", "text": "TWO", "wall": "front", "x": 3.0, "y": 0.0, "z": 4.0},
        ],
        "text_items": [{"id": "STALE", "text": "stale"}],
        "displays": [
            {"id": "d1", "kind": "tft", "wall": "lid", "x": 0.0, "y": 0.0, "locked": False},
            {"id": "d2", "kind": "oled", "wall": "front", "x": 4.0, "y": 0.0, "z": 12.0, "locked": False},
        ],
        "constraints": [
            {"id": "c1", "type": "keepout", "enabled": True},
            {"id": "c2", "type": "align_x", "enabled": True},
        ],
        "_project_constraints": [{"id": "STALE_C"}],
    }


def preset_service() -> PresetService:
    return PresetService({
        "TEST_SINGLE": {
            "type": "rounded_rect", "w": 10.0, "h": 4.0, "radius": 1.0,
            "wall": "front", "name": "TEST_SINGLE",
        },
        "TEST_COMPOUND": {
            "type": "compound",
            "items": [
                {"type": "circle", "w": 3.4, "h": 3.4, "wall": "front", "x": -5.0, "z": 8.0, "group_role": "left"},
                {"type": "circle", "w": 3.4, "h": 3.4, "wall": "front", "x": 5.0, "z": 8.0, "group_role": "right"},
            ],
        },
    })


CASES = {
    "project.patch_params": {"changes": {"case_w": 84.0}},
    "hole.add": {"item": {"id": "h3", "wall": "front", "type": "circle", "x": 0.0, "z": 10.0, "w": 5.0, "h": 5.0}},
    "hole.update": {"selector": {"id": "h1"}, "changes": {"w": 9.0}},
    "hole.delete": {"selector": {"id": "h1"}},
    "hole.duplicate": {"selector": {"id": "h1"}, "offset": {"x": 2.0}},
    "hole.move": {"selector": {"id": "h1"}, "coordinates": {"x": 7.0, "z": 8.0}},
    "hole.mirror": {"selector": {"id": "h1"}, "axis": "x", "make_copy": True},
    "hole.series": {"selector": {"id": "h1"}, "count": 3, "step": {"x": 5.0, "z": 1.0}},
    "hole.reorder": {"selector": {"id": "h2"}, "target_index": 0},
    "placement.apply": {"collection": "holes", "selector": {"id": "h1"}, "intent": "center", "resolved_changes": {"x": 0.0, "z": 20.0}},
    "text.add": {"item": {"id": "t3", "text": "THREE", "wall": "lid", "x": 0.0, "y": 0.0}},
    "text.update": {"selector": {"id": "t1"}, "changes": {"text": "ONE+"}},
    "text.delete": {"selector": {"id": "t1"}},
    "text.duplicate": {"selector": {"id": "t1"}, "offset": {"x": 2.0, "y": 2.0}},
    "text.move": {"selector": {"id": "t1"}, "coordinates": {"x": 6.0, "y": 7.0}},
    "text.mirror": {"selector": {"id": "t1"}, "axis": "y", "make_copy": True},
    "text.reorder": {"selector": {"id": "t2"}, "target_index": 0},
    "display.add": {"item": {"id": "d3", "kind": "tft", "wall": "lid", "x": 1.0, "y": 1.0}},
    "display.update": {"selector": {"id": "d1"}, "changes": {"window_w": 40.0}},
    "display.delete": {"selector": {"id": "d1"}},
    "display.duplicate": {"selector": {"id": "d1"}, "offset": {"x": 3.0}},
    "display.move": {"selector": {"id": "d1"}, "coordinates": {"x": 4.0, "y": -2.0}},
    "display.lock": {"selector": {"id": "d1"}, "locked": True},
    "display.reorder": {"selector": {"id": "d2"}, "target_index": 0},
    "constraint.add": {"item": {"id": "c3", "type": "keepout", "enabled": True}},
    "constraint.update": {"selector": {"id": "c1"}, "changes": {"enabled": False}},
    "constraint.delete": {"selector": {"id": "c1"}},
    "preset.instantiate": {"name": "TEST_SINGLE", "overrides": {"wall": "front", "x": 11.0, "z": 9.0}},
    "preset.user_save": {"key": "r72_user", "normalized_definition": {"name": "R72 USER", "type": "rect", "w": 9.0, "h": 4.0, "recommended_walls": ["front"], "default_snap": "center"}},
    "preset.fast_apply": {"key": "r72_fast", "wall": "front", "placement_intent": "center", "resolved_items": [{"name": "R72 FAST", "type": "rect", "w": 9.0, "h": 4.0, "wall": "front", "x": 0.0, "z": 20.0}], "preset_definition": {"name": "R72 FAST", "type": "rect", "w": 9.0, "h": 4.0}, "source_name": "R72 FAST"},
    "repair.apply": {"repair_id": "wall", "options": {"safe_only": True}},
}


class HeadlessCommandApiTests(unittest.TestCase):
    def test_manifest_commands_are_all_implemented_and_mutate_fingerprint(self):
        non_history = set(command_names()) - {"history.undo", "history.redo"}
        self.assertEqual(set(CASES), non_history)
        for name in command_names():
            if name.startswith("history."):
                continue
            with self.subTest(command=name):
                original = base_project()
                before = project_fingerprint(original)
                dispatcher = ProjectCommandDispatcher(original, preset_service=preset_service())
                result = dispatcher.execute(CommandEnvelope(name, CASES[name], source="test"))
                self.assertTrue(result.changed)
                self.assertEqual(result.command, name)
                self.assertEqual(result.fingerprint, project_fingerprint(result.snapshot))
                self.assertNotEqual(result.fingerprint, before)
                self.assertEqual(original, base_project(), "Dispatcher nie może mutować wejściowego słownika caller-a")

    def test_history_undo_and_redo_restore_exact_fingerprints(self):
        dispatcher = ProjectCommandDispatcher(base_project(), preset_service=preset_service())
        initial = dispatcher.fingerprint
        changed = dispatcher.execute(CommandEnvelope("project.patch_params", {"changes": {"case_w": 91.0}}, source="test"))
        self.assertNotEqual(changed.fingerprint, initial)
        undone = dispatcher.execute(CommandEnvelope("history.undo", {"steps": 1}, source="test"))
        self.assertTrue(undone.changed)
        self.assertEqual(undone.fingerprint, initial)
        redone = dispatcher.execute(CommandEnvelope("history.redo", {"steps": 1}, source="test"))
        self.assertTrue(redone.changed)
        self.assertEqual(redone.fingerprint, changed.fingerprint)

    def test_invalid_payload_is_atomic_and_does_not_change_project(self):
        dispatcher = ProjectCommandDispatcher(base_project(), preset_service=preset_service())
        before_snapshot = dispatcher.snapshot
        before_fingerprint = dispatcher.fingerprint
        with self.assertRaises(ValueError):
            dispatcher.execute(CommandEnvelope("hole.series", {"selector": {"id": "h1"}, "count": 1, "step": {"x": 1.0}}, source="test"))
        self.assertEqual(dispatcher.snapshot, before_snapshot)
        self.assertEqual(dispatcher.fingerprint, before_fingerprint)

    def test_selector_supports_core_id_and_index(self):
        dispatcher = ProjectCommandDispatcher(base_project(), preset_service=preset_service())
        by_core = dispatcher.execute(CommandEnvelope("hole.update", {"selector": {"id": "hole_h1"}, "changes": {"w": 12.0}}))
        self.assertEqual(by_core.snapshot["holes"][0]["w"], 12.0)
        by_index = dispatcher.execute(CommandEnvelope("text.update", {"selector": {"index": 1}, "changes": {"text": "INDEX"}}))
        self.assertEqual(by_index.snapshot["texts"][1]["text"], "INDEX")

    def test_shared_core_api_dispatch_command_uses_same_contract(self):
        presets = preset_service().presets
        core = ProjectCoreFacade(presets)
        controller = ProjectController(
            core=core,
            scad_service=ScadService(lambda params, mode: "// test"),
            project_validation=ProjectValidationService(),
            assembly_validation=AssemblyValidationService(lambda params: []),
            geometry_validation=GeometryValidationService(),
        )
        api = SharedCoreAPI(controller, app_version="Z160")
        request = {
            "project": base_project(),
            "command": "hole.move",
            "payload": {"selector": {"id": "h1"}, "coordinates": {"x": 13.0}},
            "source": "web-test",
        }
        result = api.dispatch_command(request)
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["command"], "hole.move")
        self.assertEqual(result["result"]["snapshot"]["holes"][0]["x"], 13.0)
        self.assertEqual(result["result"]["fingerprint"], project_fingerprint(result["result"]["snapshot"]))
        self.assertIn("dispatch_command", api.capabilities()["operations"])
        via_generic = api.dispatch({"operation": "dispatch_command", **request})
        self.assertEqual(via_generic["result"]["fingerprint"], result["result"]["fingerprint"])

    def test_dispatcher_source_is_headless(self):
        source = (PROJECT_ROOT / "caselab_core" / "command_dispatcher.py").read_text(encoding="utf-8")
        forbidden = ("tkinter", "caselab_ui", "caselab_app", "messagebox", "filedialog")
        for token in forbidden:
            with self.subTest(token=token):
                self.assertNotIn(token, source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
