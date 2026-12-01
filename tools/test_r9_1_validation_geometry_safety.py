"""R9.1A — minimum wall thickness safety contract (R9.0-013).

The Core fast-path and the geometry boundary must reject wall thicknesses below
0.8 mm without mutating caller-owned data.  0.8 mm is the inclusive minimum.
"""
from __future__ import annotations

from copy import deepcopy
import unittest
from unittest.mock import patch

from caselab_core.project_controller import DimensionValidationError, ProjectController
from caselab_geometry.parameter_contract import prepare_geometry_params
from caselab_runtime.parameter_edit_history import (
    _impl_commit_parameter_edit_for_widget,
    _normalize_wall_thickness_draft,
)


MIN_WALL_THICKNESS_MM = 0.8


class _ScadShapeStub:
    @staticmethod
    def is_round_shape(params):
        value = str((params or {}).get("case_shape") or "").strip().lower()
        return value in {"round", "circle", "circular", "okragla", "okrągła"}


def _controller() -> ProjectController:
    controller = ProjectController.__new__(ProjectController)
    controller.scad = _ScadShapeStub()
    return controller


def _rect_project() -> dict:
    return {
        "case_shape": "prostokątna",
        "case_w": 80.0,
        "case_l": 120.0,
        "case_h": 35.0,
        "wall": 2.0,
        "wall_front": 2.0,
        "wall_back": 2.0,
        "wall_left": 2.0,
        "wall_right": 2.0,
        "bottom": 2.0,
        "lid_th": 2.0,
        "corner_r": 5.0,
        "pcb_board_w": 50.0,
        "pcb_board_l": 80.0,
    }


class R91AValidationGeometrySafety(unittest.TestCase):
    def test_fast_path_rejects_rectangular_side_wall_below_minimum(self) -> None:
        controller = _controller()
        project = _rect_project()
        with self.assertRaisesRegex(DimensionValidationError, r"0[.,]8|0\.8|minimum|minimal"):
            controller.validate_dimension_patch(project, {"wall_front": 0.1})
        controller.validate_dimension_patch(project, {"wall_front": MIN_WALL_THICKNESS_MM})

    def test_fast_path_rejects_generic_wall_alias_below_minimum(self) -> None:
        controller = _controller()
        project = _rect_project()
        with self.assertRaisesRegex(DimensionValidationError, r"0[.,]8|0\.8|minimum|minimal"):
            controller.validate_dimension_patch(project, {"wall": 0.1})
        controller.validate_dimension_patch(project, {"wall": MIN_WALL_THICKNESS_MM})

    def test_fast_path_rejects_round_wall_below_minimum(self) -> None:
        controller = _controller()
        project = {
            "case_shape": "okrągła",
            "case_w": 80.0,
            "case_h": 35.0,
            "bottom": 2.0,
            "lid_th": 2.0,
            "wall_front": 2.0,
            "round_d": 80.0,
            "round_wall": 2.0,
        }
        with self.assertRaisesRegex(DimensionValidationError, r"0[.,]8|0\.8|minimum|minimal"):
            controller.validate_dimension_patch(project, {"round_wall": 0.1})
        controller.validate_dimension_patch(project, {"round_wall": MIN_WALL_THICKNESS_MM})

    def test_fast_path_rejects_bottom_and_lid_below_minimum(self) -> None:
        controller = _controller()
        project = _rect_project()
        for key in ("bottom", "lid_th"):
            with self.subTest(key=key):
                with self.assertRaisesRegex(DimensionValidationError, r"0[.,]8|0\.8|minimum|minimal"):
                    controller.validate_dimension_patch(project, {key: 0.1})
                controller.validate_dimension_patch(project, {key: MIN_WALL_THICKNESS_MM})

    def test_parameter_contract_enforces_same_minimum_for_rectangular_and_round(self) -> None:
        rectangular = _rect_project()
        rectangular["wall_left"] = 0.1
        with self.assertRaisesRegex(ValueError, r"0[.,]8|0\.8|minimum|minimal"):
            prepare_geometry_params(rectangular, shape="rectangular")

        rectangular["wall_left"] = MIN_WALL_THICKNESS_MM
        self.assertEqual(MIN_WALL_THICKNESS_MM, prepare_geometry_params(rectangular)["wall_left"])

        for key in ("bottom", "lid_th"):
            candidate = _rect_project()
            candidate[key] = 0.1
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, r"0[.,]8|0\.8|minimum|minimal"):
                    prepare_geometry_params(candidate, shape="rectangular")

        round_project = {
            "case_shape": "okrągła",
            "case_w": 80.0,
            "case_h": 35.0,
            "bottom": 2.0,
            "lid_th": 2.0,
            "wall_front": 2.0,
            "round_d": 80.0,
            "round_wall": 0.1,
        }
        with self.assertRaisesRegex(ValueError, r"0[.,]8|0\.8|minimum|minimal"):
            prepare_geometry_params(round_project, shape="round")
        round_project["round_wall"] = MIN_WALL_THICKNESS_MM
        self.assertEqual(MIN_WALL_THICKNESS_MM, prepare_geometry_params(round_project, shape="round")["round_wall"])


    def test_desktop_commit_clamps_wall_draft_before_confirmation_and_undo(self) -> None:
        class _Widget:
            def __init__(self, value):
                self.value = str(value)
            def __str__(self):
                return "wall-widget"
            def get(self):
                return self.value
            def delete(self, _start, _end=None):
                self.value = ""
            def insert(self, _index, value):
                self.value = str(value)

        widget = _Widget("0.1")
        widget._caselab_user_edited = True
        seen = {"confirm": None, "undo": None}

        class _App:
            _applying_undo_redo = False
            _param_undo_snapshots = {"wall-widget": {"snapshot": {"wall_front": 2.4}, "value": "2.4"}}
            def is_panel_mount_widget(self, _widget):
                return False
            def get_parameter_widget_value(self, _widget):
                return _widget.get()
            def get_parameter_key_for_widget(self, _widget):
                return "wall_front"
            def confirm_sensitive_parameter_change(self, key, old_value, new_value):
                seen["confirm"] = (key, str(old_value), str(new_value))
                return True
            def push_parameter_value_undo(self, key, old_value, new_value, label):
                seen["undo"] = (key, str(old_value), str(new_value), label)
                return True
            def write_log(self, _message):
                pass

        class _MessageBox:
            calls = []
            @classmethod
            def showinfo(cls, title, message, **kwargs):
                cls.calls.append((title, message, kwargs))

        self.assertEqual(("0.8", True), _normalize_wall_thickness_draft("wall_front", "0.1"))
        with patch("caselab_runtime.parameter_edit_history.messagebox", _MessageBox):
            self.assertTrue(_impl_commit_parameter_edit_for_widget(_App(), widget, require_sensitive_confirmation=True))
        self.assertEqual("0.8", widget.get())
        self.assertEqual(("wall_front", "2.4", "0.8"), seen["confirm"][:3])
        self.assertEqual(("wall_front", "2.4", "0.8"), seen["undo"][:3])
        self.assertEqual(1, len(_MessageBox.calls))
        self.assertIn("0.1", _MessageBox.calls[0][1])
        self.assertIn("0.8", _MessageBox.calls[0][1])

    def test_desktop_clamps_bottom_and_lid_drafts(self) -> None:
        self.assertEqual(("0.8", True), _normalize_wall_thickness_draft("bottom", "0.1"))
        self.assertEqual(("0.8", True), _normalize_wall_thickness_draft("lid_th", "0.05"))

    def test_rejected_patch_does_not_mutate_inputs(self) -> None:
        controller = _controller()
        project = _rect_project()
        changes = {"wall_right": 0.1}
        project_before = deepcopy(project)
        changes_before = deepcopy(changes)
        with self.assertRaises(DimensionValidationError):
            controller.validate_dimension_patch(project, changes)
        self.assertEqual(project_before, project)
        self.assertEqual(changes_before, changes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
