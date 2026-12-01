"""R9.4C — frozen regression contract for the manually confirmed Future1 interaction path."""
from __future__ import annotations

import json
from pathlib import Path

from caselab_ui.preview.interaction_controller import PreviewInteractionController
from tools.test_r9_3d14_display_delegate_boundary import _AppBoundary, _Entry

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "verification" / "R9_4C_FUTURE1_INTERACTION_BASE.caselab.json"


class Event:
    def __init__(self, keysym="Right", state=0):
        self.keysym = keysym
        self.state = state
        self.widget = None


class Future1App(_AppBoundary):
    def __init__(self):
        super().__init__()
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        # Load the real user's interaction-relevant numeric state.
        for key, value in data.items():
            if isinstance(value, (int, float)) and key in self.entries:
                self.entries[key] = _Entry(value)
        self.tft_lid_type_var.value = data["tft_lid_type"]
        self.preview_locked_display_targets = set(data.get("_preview_element_locks", {}).get("display_targets", []))
        self.preview_selected_element = {"kind": "display", "data": {"target": "tilting_display_flap"}}
        self.preview_press_hitbox = {"kind": "display", "data": {"target": "tilting_display_flap"}}
        self.preview_multi_selection = []
        self.holes = data.get("holes", [])
        self.undo_calls = 0
        self.group_move_called = False

    def push_undo_state(self, *_args):
        self.undo_calls += 1

    def get_preview_multi_selection(self):
        return list(self.preview_multi_selection)

    def is_preview_element_in_multi_selection(self, kind, **data):
        return any(
            item.get("kind") == kind and dict(item.get("data", {}) or {}) == dict(data or {})
            for item in self.preview_multi_selection
        )

    def move_preview_selection_group_by_delta(self, *_args):
        self.group_move_called = True
        return True


def test_future1_fixture_is_the_confirmed_movable_tft_scenario():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert data["tft_system_enabled"] is True
    assert data["tft_lid_type"] == "RUCHOMY / UCHYLNY TFT"
    assert data["tilting_display_enabled"] is True
    assert data["lid_mode"] == "tilting_tft"
    assert data["_project_edit_locked"] is False
    assert data["lid_display_x"] == 0.0
    assert data["lid_inside_tft_zero_x"] == 7.0


def test_future1_right_arrow_moves_flap_and_zero_pocket_as_one_group():
    app = Future1App()
    ctrl = PreviewInteractionController(app)
    assert ctrl.get_preview_display_position_fields("tilting_display_flap") == ("lid_display_x", "lid_display_y")
    assert ctrl.move_selected_preview_element_by_arrow(Event("Right")) == "break"
    assert app.get_entry_float("lid_display_x") == 1.0
    assert app.get_entry_float("lid_display_y") == 24.0
    assert app.get_entry_float("lid_inside_tft_zero_x") == 8.0
    assert app.get_entry_float("lid_inside_tft_zero_y") == 24.0


def test_future1_modifiers_are_frozen():
    app = Future1App()
    ctrl = PreviewInteractionController(app)
    assert ctrl.move_selected_preview_element_by_arrow(Event("Right", 0x0001)) == "break"
    assert app.get_entry_float("lid_display_x") == 10.0

    app = Future1App()
    ctrl = PreviewInteractionController(app)
    assert ctrl.move_selected_preview_element_by_arrow(Event("Right", 0x0004)) == "break"
    assert app.get_entry_float("lid_display_x") == 0.1


def test_future1_lock_blocks_keyboard_motion():
    app = Future1App()
    app.preview_locked_display_targets = {"tilting_display_flap"}
    ctrl = PreviewInteractionController(app)
    assert ctrl.move_selected_preview_element_by_arrow(Event("Right")) == "break"
    assert app.get_entry_float("lid_display_x") == 0.0


def test_future1_stale_preset_multiselection_cannot_steal_tft_arrow():
    app = Future1App()
    # Real Future1 contains a 5-part grouped ventilation preset at indices 4..8.
    app.preview_multi_selection = [
        {"kind": "hole", "data": {"index": 4}},
        {"kind": "hole", "data": {"index": 5}},
    ]
    app.preview_selected_element = {"kind": "hole", "data": {"index": 4}}
    app.preview_press_hitbox = {"kind": "display", "data": {"target": "tilting_display_flap"}}
    ctrl = PreviewInteractionController(app)
    assert ctrl.move_selected_preview_element_by_arrow(Event("Right")) == "break"
    assert app.group_move_called is False
    assert app.get_entry_float("lid_display_x") == 1.0


def test_freeze_markers_and_required_regressions_exist():
    interaction = (ROOT / "caselab_ui" / "preview" / "interaction_controller.py").read_text(encoding="utf-8")
    delegates = (ROOT / "caselab_app" / "controller_delegates.py").read_text(encoding="utf-8")
    assert "R9.4C INTERACTION FREEZE" in interaction
    assert "R9.4C DISPLAY DELEGATE FREEZE" in delegates
    for required in (
        "test_r9_3d10_tft_uses_clicked_hitbox.py",
        "test_r9_3d11_tft_stale_multi_selection.py",
        "test_r9_3d12_tft_arrow_drag_parity.py",
        "test_r9_3d14_display_delegate_boundary.py",
    ):
        assert (ROOT / "tools" / required).is_file()
