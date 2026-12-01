"""R9.3D1 — moving TFT must remain draggable and keyboard-movable after reopen."""
from __future__ import annotations

from pathlib import Path

from caselab_ui.preview.interaction_controller import PreviewInteractionController

ROOT = Path(__file__).resolve().parents[1]
INTERACTION = (ROOT / "caselab_ui" / "preview" / "interaction_controller.py").read_text(encoding="utf-8")


class _Var:
    def __init__(self, value):
        self.value = value
    def get(self):
        return self.value


class _Canvas:
    def __init__(self):
        self.focus_calls = 0
    def focus_set(self):
        self.focus_calls += 1


class _FakeApp:
    def __init__(self):
        self.tft_lid_type_var = _Var("RUCHOMY / UCHYLNY TFT")
        self.lid_display_posts_enabled_var = _Var(False)
        self.lid_display_bezel_enabled_var = _Var(False)
        self.preview_locked_display_targets = set()
        self.preview_canvas = _Canvas()
        self._preview_arrow_capture_active = False
        self._preview_arrow_capture_selection = None
    def after_idle(self, fn):
        fn()


def test_inactive_fixed_only_lock_does_not_freeze_moving_tft_group() -> None:
    app = _FakeApp()
    app.preview_locked_display_targets = {"lid_display_bezel", "lid_display_posts"}
    ctrl = PreviewInteractionController(app)
    assert ctrl._primary_tft_moving_enabled() is True
    assert ctrl._primary_tft_group_locked() is False


def test_active_moving_tft_lock_still_blocks_group() -> None:
    app = _FakeApp()
    app.preview_locked_display_targets = {"tilting_display_flap"}
    ctrl = PreviewInteractionController(app)
    assert ctrl._primary_tft_group_locked() is True


def test_clicking_moving_tft_arms_priority_arrow_capture() -> None:
    app = _FakeApp()
    ctrl = PreviewInteractionController(app)
    ctrl._activate_display_arrow_capture("tilting_display_flap")
    assert app._preview_arrow_capture_active is True
    assert app._preview_arrow_capture_selection == {
        "kind": "display", "data": {"target": "tilting_display_flap"}
    }
    # R9.3D6: uzbrojenie nie może już wymuszać fokusu Tk kosztem Mini3D.
    assert app.preview_canvas.focus_calls == 0


def test_display_press_path_uses_common_arrow_capture_for_all_display_targets() -> None:
    assert "self._activate_display_arrow_capture(display_target)" in INTERACTION
    # The old USB-only conditional must not be the gate anymore.
    assert 'if display_target == "lid_inside_usb_pocket":' not in INTERACTION
