"""R8.3 — Fast Preset Management contract.

Fast presets are Core-owned definitions.  UI chooses a preset + placement intent;
PresetManager validates/resolves it, ProjectController owns placement math, and a
single canonical command applies the whole preset so Undo/Redo is atomic.
"""
from __future__ import annotations

import copy
import importlib
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT / "tools" / "test_r8_3_fast_preset_management_contract.js"


def sample_project() -> dict:
    return {
        "_type": "CaseLab3D_project",
        "name": "R8.3 contract",
        "case_w": 100.0,
        "case_l": 80.0,
        "case_h": 40.0,
        "wall": 2.0,
        "wall_front": 2.0,
        "wall_back": 2.0,
        "wall_left": 2.0,
        "wall_right": 2.0,
        "bottom": 2.0,
        "lid_th": 2.0,
        "corner_r": 5.0,
        "holes": [],
        "texts": [],
        "text_items": [],
        "constraints": [],
        "_project_constraints": [],
        "user_presets": {},
    }


class R83FastPresetManagementContract(unittest.TestCase):
    def setUp(self) -> None:
        self.web = importlib.import_module("caselab_web_server")
        self.web.reset_command_gateway_for_tests()
        self.api = self.web.get_shared_core_api()

    def tearDown(self) -> None:
        self.web.shutdown_renders()
        self.web.reset_command_gateway_for_tests()

    def test_fast_catalog_exposes_canonical_connector_display_and_ventilation_presets(self) -> None:
        response = self.api.dispatch({"operation": "fast_preset_catalog", "project": sample_project()})
        self.assertTrue(response["ok"])
        items = response["catalog"]["items"]
        by_key = {row["key"]: row for row in items}
        for key in ("usb_c", "rj45", "oled_096", "lcd_1602", "fan_20"):
            self.assertIn(key, by_key)
            self.assertGreater(float(by_key[key]["w"]), 0.0)
            self.assertGreater(float(by_key[key]["h"]), 0.0)
            self.assertTrue(by_key[key]["recommended_walls"])
            self.assertIn("default_snap", by_key[key])
        self.assertEqual("USB-C", by_key["usb_c"]["source_name"])

    def test_user_preset_save_validation_and_project_catalog_roundtrip(self) -> None:
        project = sample_project()
        saved = self.api.dispatch_command({
            "project": project,
            "command": "preset.user_save",
            "payload": {
                "key": "my_service_port",
                "definition": {
                    "name": "Mój port serwisowy",
                    "type": "rounded",
                    "w": 18.0,
                    "h": 8.0,
                    "radius": 1.5,
                    "category": "USER",
                    "recommended_walls": ["front", "back"],
                    "default_snap": "center",
                },
            },
            "source": "r8.3-contract",
        })["result"]
        snapshot = saved["snapshot"]
        self.assertIn("my_service_port", snapshot["user_presets"])

        catalog = self.api.dispatch({"operation": "fast_preset_catalog", "project": snapshot})["catalog"]
        row = next(item for item in catalog["items"] if item["key"] == "my_service_port")
        self.assertTrue(row["user"])
        self.assertEqual(18.0, row["w"])

        before = copy.deepcopy(snapshot)
        with self.assertRaises(ValueError):
            self.api.dispatch_command({
                "project": snapshot,
                "command": "preset.user_save",
                "payload": {"key": "broken", "definition": {"name": "Broken", "type": "rect", "w": -1, "h": 5}},
                "source": "r8.3-contract",
            })
        self.assertEqual(before, snapshot, "invalid user preset must not mutate caller state")

    def test_fast_apply_uses_placement_engine_and_undo_redo_is_atomic(self) -> None:
        project = sample_project()
        applied = self.api.dispatch_command({
            "project": project,
            "command": "preset.fast_apply",
            "payload": {"key": "usb_c", "wall": "front", "placement_intent": "center", "margin": 2.0},
            "source": "r8.3-contract",
        })["result"]
        self.assertTrue(applied["changed"])
        self.assertEqual(1, len(applied["snapshot"]["holes"]))
        hole = applied["snapshot"]["holes"][0]
        self.assertEqual("front", hole["wall"])
        self.assertAlmostEqual(0.0, float(hole["x"]), places=6)
        self.assertAlmostEqual(20.0, float(hole["z"]), places=6)
        self.assertEqual("USB-C", hole["preset_source_name"])

        undone = self.api.dispatch_command({
            "project": applied["snapshot"], "command": "history.undo", "payload": {"steps": 1}, "source": "r8.3-contract"
        })["result"]
        self.assertEqual([], undone["snapshot"]["holes"])
        redone = self.api.dispatch_command({
            "project": undone["snapshot"], "command": "history.redo", "payload": {"steps": 1}, "source": "r8.3-contract"
        })["result"]
        self.assertEqual(1, len(redone["snapshot"]["holes"]))

    def test_compound_fan_preset_is_one_transaction_with_single_instance_identity(self) -> None:
        project = sample_project()
        applied = self.api.dispatch_command({
            "project": project,
            "command": "preset.fast_apply",
            "payload": {"key": "fan_20", "wall": "back", "placement_intent": "center", "margin": 2.0},
            "source": "r8.3-contract",
        })["result"]
        holes = applied["snapshot"]["holes"]
        self.assertGreaterEqual(len(holes), 5)
        instance_ids = {str(item.get("preset_instance_id") or "") for item in holes}
        self.assertEqual(1, len(instance_ids))
        self.assertNotEqual({""}, instance_ids)
        self.assertTrue(all(item.get("wall") == "back" for item in holes))

        undone = self.api.dispatch_command({
            "project": applied["snapshot"], "command": "history.undo", "payload": {"steps": 1}, "source": "r8.3-contract"
        })["result"]
        self.assertEqual([], undone["snapshot"]["holes"])

    def test_node_fast_preset_panel_contract(self) -> None:
        result = subprocess.run(
            ["node", str(NODE)], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("PASS R8.3 Node", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
