"""R9.3D12 — TFT arrow path must keep current tab exactly like mouse drag."""
from __future__ import annotations

from tools.test_r9_3d10_tft_uses_clicked_hitbox import FakeApp, Event
from caselab_ui.preview.interaction_controller import PreviewInteractionController


class App(FakeApp):
    def __init__(self):
        super().__init__()
        # Values from user's Future1 project relevant to movable TFT anchors.
        self.entries["lid_display_x"].value = "0.0"
        self.entries["lid_display_y"].value = "24.0"
        self.entries["lid_inside_tft_zero_x"].value = "7.0"
        self.entries["lid_inside_tft_zero_y"].value = "24.0"
        # Actual geometry from test_case_Future1.caselab(4).json
        actual = {
            "case_w": 74.0, "case_l": 92.4,
            "lid_display_window_w": 36.0, "lid_display_window_h": 29.0,
            "lid_display_pocket_w": 44.0, "lid_display_pocket_h": 37.0,
            "lid_display_clamp_w": 48.0, "lid_display_clamp_h": 41.0,
            "lid_display_screw_spacing_x": 44.0, "lid_display_screw_spacing_y": 37.0,
            "tilting_display_panel_w": 47.2, "tilting_display_panel_h": 40.2,
            "lid_inside_tft_zero_outer_w": 48.0, "lid_inside_tft_zero_outer_h": 41.0,
        }
        for key, value in actual.items():
            self.entries[key].value = str(value)
        self.keep_tab_calls = []

    def select_app_tab(self, *_args):
        raise AssertionError("TFT arrow path must not switch tabs")

    def _preview_drag_keep_current_tab(self, target_tab=None):
        self.keep_tab_calls.append(target_tab)
        return False

    def get_display_drag_bounds(self, target="lid_display_window"):
        case_w = self.get_entry_float("case_w")
        case_l = self.get_entry_float("case_l")
        margin = 1.0
        if target == "tilting_display_flap":
            panel_w = max(
                self.get_entry_float("tilting_display_panel_w"),
                self.get_entry_float("lid_display_pocket_w") + 3.2,
                self.get_entry_float("lid_display_window_w"),
                1.0,
            )
            panel_h = max(
                self.get_entry_float("tilting_display_panel_h"),
                self.get_entry_float("lid_display_pocket_h") + 3.2,
                self.get_entry_float("lid_display_window_h"),
                1.0,
            )
            return (
                -case_w / 2 + panel_w / 2 + margin,
                case_w / 2 - panel_w / 2 - margin,
                -case_l / 2 + panel_h / 2 + margin,
                case_l / 2 - panel_h / 2 - margin,
            )
        if target == "lid_inside_tft_zero_pocket":
            ew = self.get_entry_float("lid_inside_tft_zero_outer_w")
            eh = self.get_entry_float("lid_inside_tft_zero_outer_h")
            return (
                -case_w / 2 + ew / 2 + margin,
                case_w / 2 - ew / 2 - margin,
                -case_l / 2 + eh / 2 + margin,
                case_l / 2 - eh / 2 - margin,
            )
        return super().get_display_drag_bounds(target)


def test_tft_arrow_keeps_current_tab_and_moves_future1_anchor():
    app = App()
    ctrl = PreviewInteractionController(app)
    result = ctrl.move_selected_preview_element_by_arrow(Event())
    assert result == "break"
    assert app.get_entry_float("lid_display_x") == 1.0
    assert app.get_entry_float("lid_display_y") == 24.0
    # Whole moving TFT group keeps its saved offset: pocket X 7 -> 8 mm.
    assert app.get_entry_float("lid_inside_tft_zero_x") == 8.0
    assert app.get_entry_float("lid_inside_tft_zero_y") == 24.0


def test_display_arrow_branch_does_not_switch_app_tab():
    import inspect
    source = inspect.getsource(PreviewInteractionController.move_selected_preview_element_by_arrow)
    display_branch = source.split('if kind == "display":', 1)[1].split('if kind == "pcb_board":', 1)[0]
    assert 'self.select_app_tab(_display_tab)' not in display_branch
    assert 'self._preview_drag_keep_current_tab(_display_tab)' in display_branch
