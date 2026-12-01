"""R9.3A1 — unified TFT anchor for Desktop 2D drag/nudge.

The visible window, module pocket/frame and mounting posts are one mechanical
assembly.  Their stored centers may intentionally differ (screen not centered
on PCB), therefore movement must preserve offsets instead of forcing all
centers to the same value.
"""
from __future__ import annotations

from pathlib import Path

from caselab_ui.preview.interaction_controller import PreviewInteractionController


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "caselab_ui" / "preview" / "interaction_controller.py").read_text(encoding="utf-8")
UI_SOURCE = (ROOT / "caselab_ui" / "tabs" / "case_lid_tabs.py").read_text(encoding="utf-8")


class _Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class _FakeApp:
    def __init__(self, *, moving=False):
        self.values = {
            "lid_display_x": 10.0,
            "lid_display_y": 20.0,
            "lid_display_frame_x": 7.0,
            "lid_display_frame_y": 21.0,
            "lid_display_posts_x": 11.0,
            "lid_display_posts_y": 19.0,
            "lid_display_bezel_x": 9.5,
            "lid_display_bezel_y": 20.5,
            "lid_inside_tft_zero_x": 8.0,
            "lid_inside_tft_zero_y": 18.0,
        }
        self.entries = {key: object() for key in self.values}
        self.lid_display_posts_enabled_var = _Var(True)
        self.lid_display_bezel_enabled_var = _Var(True)
        self.tft_lid_type_var = _Var("RUCHOMY TFT W LID" if moving else "STAŁY TFT W LID")
        self.preview_locked_display_targets = set()
        self.bounds = {
            "lid_display_window": (-40.0, 40.0, -50.0, 50.0),
            "lid_display_frame": (-30.0, 30.0, -45.0, 45.0),
            "lid_display_posts": (-25.0, 25.0, -40.0, 40.0),
            "lid_display_bezel": (-20.0, 20.0, -35.0, 35.0),
            "lid_inside_tft_zero_pocket": (-18.0, 18.0, -30.0, 30.0),
        }

    def get_entry_float(self, key, default=0.0):
        return float(self.values.get(key, default))

    def set_entry_value(self, key, value):
        self.values[key] = float(value)

    def get_display_drag_bounds(self, target):
        return self.bounds[target]


def test_static_tft_move_preserves_relative_offsets_for_whole_assembly() -> None:
    app = _FakeApp(moving=False)
    ctrl = PreviewInteractionController(app)
    before = ctrl._capture_primary_tft_group_positions()

    ctrl._apply_primary_tft_group_delta(before, 4.0, -3.0)

    assert app.values["lid_display_x"] == 14.0
    assert app.values["lid_display_y"] == 17.0
    assert app.values["lid_display_frame_x"] == 11.0
    assert app.values["lid_display_frame_y"] == 18.0
    assert app.values["lid_display_posts_x"] == 15.0
    assert app.values["lid_display_posts_y"] == 16.0
    assert app.values["lid_display_bezel_x"] == 13.5
    assert app.values["lid_display_bezel_y"] == 17.5
    # Hidden receiver of the moving TFT is not part of a static TFT drag.
    assert app.values["lid_inside_tft_zero_x"] == 8.0
    assert app.values["lid_inside_tft_zero_y"] == 18.0

    # Critical invariant: offsets window -> PCB pocket/posts remain bit-for-bit.
    assert app.values["lid_display_frame_x"] - app.values["lid_display_x"] == -3.0
    assert app.values["lid_display_posts_y"] - app.values["lid_display_y"] == -1.0


def test_group_delta_is_constrained_by_largest_active_component() -> None:
    app = _FakeApp(moving=False)
    ctrl = PreviewInteractionController(app)
    before = ctrl._capture_primary_tft_group_positions()

    # Bezel is the tightest X bound: max center 20, starts at 9.5 => +10.5 mm.
    dx, dy = ctrl._constrain_primary_tft_group_delta(before, 50.0, 0.0)
    assert dx == 10.5
    assert dy == 0.0


def test_moving_tft_drag_also_moves_zero_degree_receiver_but_not_usb() -> None:
    app = _FakeApp(moving=True)
    app.values["lid_inside_usb_x"] = -14.0
    app.values["lid_inside_usb_y"] = 40.7
    app.entries.update({"lid_inside_usb_x": object(), "lid_inside_usb_y": object()})
    ctrl = PreviewInteractionController(app)
    before = ctrl._capture_primary_tft_group_positions()

    ctrl._apply_primary_tft_group_delta(before, 2.0, 1.5)

    assert app.values["lid_inside_tft_zero_x"] == 10.0
    assert app.values["lid_inside_tft_zero_y"] == 19.5
    assert app.values["lid_inside_usb_x"] == -14.0
    assert app.values["lid_inside_usb_y"] == 40.7


def test_any_lock_in_primary_tft_group_blocks_group_drag() -> None:
    app = _FakeApp(moving=False)
    ctrl = PreviewInteractionController(app)
    assert ctrl._primary_tft_group_locked() is False
    app.preview_locked_display_targets.add("lid_display_posts")
    assert ctrl._primary_tft_group_locked() is True


def test_mouse_drag_and_keyboard_paths_use_group_anchor_contract() -> None:
    assert '"group_values": group_values' in SOURCE
    assert 'self._apply_primary_tft_group_delta(group_originals, delta_x, delta_y)' in SOURCE
    assert 'self._apply_primary_tft_group_delta(originals, delta_x, delta_y)' in SOURCE
    assert 'przesunięto cały zespół TFT' in SOURCE
    assert 'przeciąganie TFT w podglądzie przesuwa cały zespół razem' in UI_SOURCE
