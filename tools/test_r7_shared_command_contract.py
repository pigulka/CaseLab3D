from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.command_manifest import (
    COMMAND_MANIFEST,
    COMMAND_MANIFEST_VERSION,
    build_command_result,
    canonical_project_snapshot,
    command_names,
    project_fingerprint,
    validate_command_payload,
)


EXPECTED_COMMANDS = {
    "project.patch_params",
    "hole.add", "hole.update", "hole.delete", "hole.duplicate", "hole.move", "hole.mirror", "hole.series", "hole.reorder",
    "text.add", "text.update", "text.delete", "text.duplicate", "text.move", "text.mirror", "text.reorder",
    "display.add", "display.update", "display.delete", "display.duplicate", "display.move", "display.lock", "display.reorder",
    "constraint.add", "constraint.update", "constraint.delete",
    "preset.instantiate", "preset.user_save", "preset.fast_apply",
    "placement.apply",
    "repair.apply",
    "history.undo", "history.redo",
}


def sample_project() -> dict:
    return {
        "case_w": 80.0,
        "case_l": 100.0,
        "case_h": 40.0,
        "holes": [{"id": "h1", "wall": "front", "type": "rect", "x": 1.0, "z": 2.0, "w": 8.0, "h": 5.0}],
        "texts": [{"id": "t1", "wall": "lid", "text": "R7", "x": 0.0, "y": 0.0}],
        "text_items": [{"id": "STALE_ALIAS", "text": "must be replaced"}],
        "displays": [{"id": "d1", "wall": "lid", "x": 0.0, "y": 0.0, "locked": False}],
        "constraints": [{"id": "c1", "type": "keepout"}],
        "_project_constraints": [{"id": "STALE_CONSTRAINT_ALIAS"}],
    }


SAMPLE_PAYLOADS = {
    "project.patch_params": {"changes": {"case_w": 82.0, "wall": 2.4}},
    "hole.add": {"item": {"wall": "front", "type": "circle", "d": 5.0, "x": 0.0, "z": 10.0}},
    "hole.update": {"selector": {"id": "h1"}, "changes": {"w": 9.0}},
    "hole.delete": {"selector": {"id": "h1"}},
    "hole.duplicate": {"selector": {"id": "h1"}, "offset": {"x": 2.0, "z": 0.0}},
    "hole.move": {"selector": {"id": "h1"}, "coordinates": {"x": 4.0, "z": 6.0}},
    "hole.mirror": {"selector": {"id": "h1"}, "axis": "x", "make_copy": True},
    "hole.series": {"selector": {"id": "h1"}, "count": 4, "step": {"x": 10.0, "z": 0.0}},
    "hole.reorder": {"selector": {"id": "h1"}, "target_index": 0},
    "text.add": {"item": {"wall": "lid", "text": "CASELAB", "size": 5.0}},
    "text.update": {"selector": {"id": "t1"}, "changes": {"text": "R7.1"}},
    "text.delete": {"selector": {"id": "t1"}},
    "text.duplicate": {"selector": {"id": "t1"}, "offset": {"x": 2.0, "y": 2.0}},
    "text.move": {"selector": {"id": "t1"}, "coordinates": {"x": 5.0, "y": 3.0}},
    "text.mirror": {"selector": {"id": "t1"}, "axis": "y", "make_copy": True},
    "text.reorder": {"selector": {"id": "t1"}, "target_index": 0},
    "display.add": {"item": {"wall": "lid", "kind": "tft", "x": 0.0, "y": 0.0}},
    "display.update": {"selector": {"id": "d1"}, "changes": {"window_w": 40.0}},
    "display.delete": {"selector": {"id": "d1"}},
    "display.duplicate": {"selector": {"id": "d1"}, "offset": {"x": 3.0, "y": 0.0}},
    "display.move": {"selector": {"id": "d1"}, "coordinates": {"x": 4.0, "y": -2.0}},
    "display.lock": {"selector": {"id": "d1"}, "locked": True},
    "display.reorder": {"selector": {"id": "d1"}, "target_index": 0},
    "constraint.add": {"item": {"type": "keepout", "wall": "front"}},
    "constraint.update": {"selector": {"id": "c1"}, "changes": {"enabled": False}},
    "constraint.delete": {"selector": {"id": "c1"}},
    "preset.instantiate": {"name": "USB-C", "overrides": {"wall": "front", "x": 0.0, "z": 10.0}},
    "preset.user_save": {"key": "service_port", "definition": {"name": "Service", "type": "rect", "w": 12.0, "h": 6.0}},
    "preset.fast_apply": {"key": "usb_c", "wall": "front", "placement_intent": "center", "margin": 1.2},
    "placement.apply": {"collection": "holes", "selector": {"id": "h1"}, "intent": "center"},
    "repair.apply": {"repair_id": "normalize_text_aliases", "options": {"safe_only": True}},
    "history.undo": {"steps": 1},
    "history.redo": {"steps": 1},
}


class SharedCommandContractTests(unittest.TestCase):
    def test_manifest_has_exact_v1_command_set_and_unique_names(self):
        self.assertEqual(COMMAND_MANIFEST_VERSION, "1.0")
        names = command_names()
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), EXPECTED_COMMANDS)
        self.assertEqual(set(COMMAND_MANIFEST), EXPECTED_COMMANDS)

    def test_every_command_has_json_serializable_schema_and_valid_example_payload(self):
        self.assertEqual(set(SAMPLE_PAYLOADS), EXPECTED_COMMANDS)
        for name in command_names():
            with self.subTest(command=name):
                spec = COMMAND_MANIFEST[name]
                json.dumps(spec.to_dict(), ensure_ascii=False, sort_keys=True)
                normalized = validate_command_payload(name, SAMPLE_PAYLOADS[name])
                self.assertEqual(normalized, SAMPLE_PAYLOADS[name])

    def test_every_command_builds_deterministic_canonical_snapshot_and_fingerprint(self):
        project = sample_project()
        for name in command_names():
            with self.subTest(command=name):
                payload = SAMPLE_PAYLOADS[name]
                first = build_command_result(name, payload, project, changed=True)
                second = build_command_result(name, payload, project, changed=True)
                self.assertEqual(first, second)
                self.assertEqual(first["snapshot"], canonical_project_snapshot(project))
                self.assertEqual(first["fingerprint"], project_fingerprint(project))
                self.assertEqual(len(first["fingerprint"]), 64)
                self.assertEqual(first["command"], name)
                self.assertTrue(first["changed"])

    def test_canonical_snapshot_normalizes_text_and_constraint_aliases_without_mutating_input(self):
        project = sample_project()
        original = json.loads(json.dumps(project))
        snap = canonical_project_snapshot(project)
        self.assertEqual(project, original)
        self.assertEqual(snap["texts"], snap["text_items"])
        self.assertEqual(snap["constraints"], snap["_project_constraints"])
        self.assertEqual(snap["texts"][0]["id"], "t1")
        self.assertEqual(snap["constraints"][0]["id"], "c1")

    def test_fingerprint_is_stable_across_mapping_key_order_and_changes_when_project_changes(self):
        project = sample_project()
        reordered = {key: project[key] for key in reversed(list(project.keys()))}
        self.assertEqual(project_fingerprint(project), project_fingerprint(reordered))
        changed = json.loads(json.dumps(project))
        changed["case_w"] = 80.001
        self.assertNotEqual(project_fingerprint(project), project_fingerprint(changed))

    def test_invalid_payload_is_rejected_with_command_and_field_name(self):
        cases = [
            ("project.patch_params", {}, "changes"),
            ("hole.mirror", {"selector": {"id": "h1"}, "axis": "diagonal"}, "axis"),
            ("hole.series", {"selector": {"id": "h1"}, "count": 1, "step": {"x": 1}}, "count"),
            ("history.undo", {"steps": 0}, "steps"),
        ]
        for name, payload, field in cases:
            with self.subTest(command=name):
                with self.assertRaises(ValueError) as raised:
                    validate_command_payload(name, payload)
                message = str(raised.exception)
                self.assertIn(name, message)
                self.assertIn(field, message)

    def test_documentation_mentions_every_canonical_command(self):
        doc = (PROJECT_ROOT / "docs" / "R7_1_COMMAND_CONTRACT.md").read_text(encoding="utf-8")
        for name in command_names():
            with self.subTest(command=name):
                self.assertIn(f"`{name}`", doc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
