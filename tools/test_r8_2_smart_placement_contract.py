"""R8.2 — Smart Placement & Snapping Engine contract.

The Web UI may express placement intent, but Core owns all coordinate math,
collision checks and project mutation.  Suggestions are read-only; applying an
intent is one canonical command and therefore one undoable transaction.
"""
from __future__ import annotations

import copy
import importlib
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT / "tools" / "test_r8_2_smart_placement_contract.js"


def sample_project(*, wall: str = "front") -> dict:
    return {
        "_type": "CaseLab3D_project",
        "name": "R8.2 contract",
        "case_w": 100.0,
        "case_l": 80.0,
        "case_h": 40.0,
        "wall": 2.0,
        "wall_front": 2.0,
        "wall_back": 2.0,
        "wall_left": 2.0,
        "wall_right": 2.0,
        "corner_r": 6.0,
        "holes": [{
            "id": "hole_r82",
            "_core_id": "hole_core_r82",
            "name": "USB-C",
            "enabled": True,
            "wall": wall,
            "type": "rect",
            "x": 13.0,
            "y": 7.0,
            "z": 9.0,
            "w": 10.0,
            "h": 4.0,
            "radius": 1.0,
        }],
        "texts": [],
        "text_items": [],
        "constraints": [],
        "_project_constraints": [],
    }


class R82SmartPlacementContract(unittest.TestCase):
    def test_engine_calculates_center_edges_corners_and_symmetric_grid(self) -> None:
        from caselab_core.placement_engine import PlacementEngine

        engine = PlacementEngine()
        project = sample_project()
        item = project["holes"][0]
        center = engine.resolve(project, item, "center", margin=2.0)
        self.assertEqual({"x": 0.0, "z": 20.0}, center.changes)

        left = engine.resolve(project, item, "edge_left", margin=2.0)
        self.assertAlmostEqual(-43.0, left.changes["x"], places=6)
        self.assertAlmostEqual(9.0, left.changes["z"], places=6)

        corner = engine.resolve(project, item, "corner_top_right", margin=2.0)
        self.assertAlmostEqual(39.0, corner.changes["x"], places=6)
        self.assertAlmostEqual(32.0, corner.changes["z"], places=6)

        grid = engine.symmetric_grid(project, "front", rows=2, columns=3, margin=5.0)
        self.assertEqual(6, len(grid))
        xs = sorted({round(point["x"], 6) for point in grid})
        zs = sorted({round(point["z"], 6) for point in grid})
        self.assertEqual(3, len(xs))
        self.assertEqual(2, len(zs))
        self.assertAlmostEqual(-xs[-1], xs[0], places=6)
        self.assertAlmostEqual(40.0 - zs[-1], zs[0], places=6)

    def test_engine_reports_edge_and_pcb_standoff_collisions(self) -> None:
        from caselab_core.placement_engine import PlacementEngine

        engine = PlacementEngine()
        project = sample_project(wall="bottom")
        project.update({
            "body_posts": True,
            "body_post_d": 8.0,
            "post_fl_x": 0.0,
            "post_fl_y": 0.0,
        })
        item = copy.deepcopy(project["holes"][0])
        item.update({"x": 0.0, "y": 0.0, "w": 6.0, "h": 6.0})
        report = engine.analyze(project, item, margin=1.0)
        kinds = {row.kind for row in report.collisions}
        self.assertIn("pcb_standoff", kinds)

        outside = copy.deepcopy(item)
        outside["x"] = 49.0
        report = engine.analyze(project, outside, margin=2.0)
        self.assertIn("edge", {row.kind for row in report.collisions})

    def test_shared_core_returns_read_only_snap_proposals(self) -> None:
        web = importlib.import_module("caselab_web_server")
        web.reset_command_gateway_for_tests()
        try:
            api = web.get_shared_core_api()
            project = sample_project()
            before = copy.deepcopy(project)
            response = api.dispatch({
                "operation": "placement_suggest",
                "project": project,
                "target": {"collection": "holes", "selector": {"id": "hole_r82"}},
                "intents": ["center", "edge_left", "corner_top_right"],
                "margin": 2.0,
            })
            self.assertTrue(response["ok"])
            self.assertEqual(3, len(response["suggestions"]))
            self.assertEqual(before, project, "suggestion API must not mutate caller state")
            self.assertTrue(any(row["intent"] == "center" for row in response["suggestions"]))
            self.assertTrue(any(row.get("guides") for row in response["suggestions"]))
        finally:
            web.reset_command_gateway_for_tests()

    def test_placement_apply_is_one_core_command_and_undo_restores_position(self) -> None:
        web = importlib.import_module("caselab_web_server")
        web.reset_command_gateway_for_tests()
        try:
            api = web.get_shared_core_api()
            project = sample_project()
            placed = api.dispatch_command({
                "project": project,
                "command": "placement.apply",
                "payload": {
                    "collection": "holes",
                    "selector": {"id": "hole_r82"},
                    "intent": "center",
                    "margin": 2.0,
                },
                "source": "r8.2-contract",
            })["result"]
            hole = placed["snapshot"]["holes"][0]
            self.assertEqual(0.0, hole["x"])
            self.assertEqual(20.0, hole["z"])

            undone = api.dispatch_command({
                "project": placed["snapshot"],
                "command": "history.undo",
                "payload": {"steps": 1},
                "source": "r8.2-contract",
            })["result"]
            hole = undone["snapshot"]["holes"][0]
            self.assertEqual(13.0, hole["x"])
            self.assertEqual(9.0, hole["z"])
        finally:
            web.reset_command_gateway_for_tests()

    def test_node_frontend_intent_and_guide_contract(self) -> None:
        result = subprocess.run(
            ["node", str(NODE)], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("PASS R8.2 Node", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
