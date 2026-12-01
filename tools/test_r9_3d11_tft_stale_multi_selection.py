"""R9.3D11 — stale preset multi-selection must not steal TFT arrow keys."""
from __future__ import annotations

from tools.test_r9_3d10_tft_uses_clicked_hitbox import FakeApp, Event
from caselab_ui.preview.interaction_controller import PreviewInteractionController


class App(FakeApp):
    def __init__(self):
        super().__init__()
        self.preview_multi_selection = [
            {"kind": "hole", "data": {"index": 0}},
            {"kind": "hole", "data": {"index": 1}},
        ]
        self.group_move_called = False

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


def test_stale_preset_group_does_not_intercept_clicked_tft_arrow():
    app = App()
    ctrl = PreviewInteractionController(app)
    before = app.get_entry_float("lid_display_x")
    result = ctrl.move_selected_preview_element_by_arrow(Event())
    assert result == "break"
    assert app.group_move_called is False
    assert app.get_entry_float("lid_display_x") == before + 1.0
    assert app.preview_selected_element == {
        "kind": "display", "data": {"target": "tilting_display_flap"}
    }
