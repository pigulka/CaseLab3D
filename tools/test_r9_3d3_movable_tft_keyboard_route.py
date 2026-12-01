"""R9.4B — consolidated movable-TFT keyboard routing contracts."""
from __future__ import annotations

from pathlib import Path

from caselab_ui.preview.interaction_controller import PreviewInteractionController

ROOT = Path(__file__).resolve().parents[1]
PREVIEW_PANEL = (ROOT / "caselab_ui" / "preview_panel.py").read_text(encoding="utf-8")
BOOTSTRAP = (ROOT / "caselab_runtime" / "app_bootstrap_workspace.py").read_text(encoding="utf-8")
INTERACTION = (ROOT / "caselab_ui" / "preview" / "interaction_controller.py").read_text(encoding="utf-8")


class _Canvas:
    def __init__(self):
        self.focus_calls = 0
        self.force_calls = 0

    def focus_set(self):
        self.focus_calls += 1

    def focus_force(self):
        self.force_calls += 1


class _FakeApp:
    def __init__(self):
        self.preview_canvas = _Canvas()
        self._preview_arrow_capture_active = False
        self._preview_arrow_capture_selection = None
        self.delayed = []

    def after_idle(self, fn):
        self.delayed.append(("idle", fn))

    def after(self, delay_ms, fn):
        self.delayed.append((delay_ms, fn))
        return "after-id"


def test_preview_canvas_uses_central_priority_router_not_direct_arrow_bindings() -> None:
    assert "R9.4B: strzałki nie mają osobnych bindów Canvasu" in PREVIEW_PANEL
    assert "self.preview_canvas.bind(\n            _arrow_sequence,\n            self.move_selected_preview_element_by_arrow" not in PREVIEW_PANEL
    assert "def install_priority_arrow_key_router(app):" in BOOTSTRAP
    for sequence in (
        "<Left>", "<Right>", "<Up>", "<Down>",
        "<Shift-Left>", "<Shift-Right>", "<Shift-Up>", "<Shift-Down>",
        "<Control-Left>", "<Control-Right>", "<Control-Up>", "<Control-Down>",
    ):
        assert f'"{sequence}"' in BOOTSTRAP


def test_display_capture_does_not_steal_focus_from_mini3d() -> None:
    app = _FakeApp()
    ctrl = PreviewInteractionController(app)

    ctrl._activate_display_arrow_capture("tilting_display_flap")

    assert app._preview_arrow_capture_active is True
    assert app._preview_arrow_capture_selection == {
        "kind": "display", "data": {"target": "tilting_display_flap"}
    }
    assert app.preview_canvas.focus_calls == 0
    assert app.preview_canvas.force_calls == 0
    assert app.delayed == []


def test_legacy_native_focus_helper_is_removed() -> None:
    assert "def _restore_display_arrow_focus" not in INTERACTION
    assert "focus_force()" not in INTERACTION
    assert "SetFocus(" not in INTERACTION
