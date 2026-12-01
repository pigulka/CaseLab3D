"""R9.3D10 — TFT arrows use the clicked display hitbox and cannot silently no-op."""
from __future__ import annotations

from caselab_ui.preview.interaction_controller import PreviewInteractionController


class Entry:
    def __init__(self, value):
        self.value = str(value)
        self.state = "normal"
    def get(self):
        return self.value
    def delete(self, *_args):
        self.value = ""
    def insert(self, _idx, value):
        self.value = str(value)
    def cget(self, _name):
        return self.state
    def configure(self, **kwargs):
        self.state = kwargs.get("state", self.state)


class Var:
    def __init__(self, value):
        self.value = value
    def get(self):
        return self.value


class Event:
    keysym = "Right"
    state = 0
    widget = None


class FakeApp:
    def __init__(self):
        values = {
            "case_w": 71.0, "case_l": 87.0,
            "lid_display_x": 0.0, "lid_display_y": 15.0,
            "lid_display_frame_x": -3.0, "lid_display_frame_y": 15.0,
            "lid_display_posts_x": -4.0, "lid_display_posts_y": 15.0,
            "lid_display_bezel_x": 0.0, "lid_display_bezel_y": 15.0,
            "lid_inside_tft_zero_x": 0.0, "lid_inside_tft_zero_y": 15.0,
            "lid_display_window_w": 38.0, "lid_display_window_h": 32.0,
            "lid_display_pocket_w": 47.0, "lid_display_pocket_h": 35.0,
            "lid_display_clamp_w": 56.0, "lid_display_clamp_h": 46.0,
            "lid_display_screw_spacing_x": 45.0, "lid_display_screw_spacing_y": 40.0,
            "lid_display_post_d": 4.5,
            "tilting_display_panel_w": 61.7, "tilting_display_panel_h": 49.7,
            "lid_inside_tft_zero_outer_w": 59.96, "lid_inside_tft_zero_outer_h": 45.96,
        }
        self.entries = {key: Entry(value) for key, value in values.items()}
        self.tft_lid_type_var = Var("RUCHOMY / UCHYLNY TFT")
        self.lid_display_posts_enabled_var = Var(True)
        self.lid_display_bezel_enabled_var = Var(True)
        # Locks retained by the user's real project from fixed-TFT mode.
        self.preview_locked_display_targets = {
            "lid_display_bezel", "lid_display_frame", "lid_display_posts"
        }
        # Simulate stale selection pointing at a preset/hole while the latest
        # real click hit the moving TFT.
        self.preview_selected_element = {"kind": "hole", "data": {"index": 0}}
        self.preview_press_hitbox = {
            "kind": "display",
            "data": {"target": "tilting_display_flap"},
        }
        self.preview_multi_selection = []
        self._preview_arrow_capture_active = False
        self._preview_arrow_capture_selection = None
        self.logs = []

    def _project_edit_is_locked(self):
        return False
    def focus_get(self):
        return None
    def get_current_preview_selection(self):
        return self.preview_selected_element
    def get_preview_multi_selection(self):
        return []
    def is_selected_preview_locked_for_menu(self, _selected):
        return False
    def get_preview_snap_enabled(self):
        return False
    def get_preview_snap_step(self):
        return 1.0
    def snap_preview_value(self, value):
        return round(float(value), 3)
    def get_entry_float(self, key, default=0.0):
        entry = self.entries.get(key)
        return float(entry.get()) if entry is not None else float(default)
    def set_entry_value(self, key, value):
        entry = self.entries.get(key)
        if entry is not None:
            entry.delete(0, "end")
            entry.insert(0, value)
    def get_preview_display_position_fields(self, target):
        assert target == "tilting_display_flap"
        return ("lid_display_x", "lid_display_y")
    def get_preview_display_target_label(self, target):
        return target
    def push_undo_state(self, *_args):
        pass
    def clamp_preview_value(self, value, min_value, max_value):
        return max(float(min_value), min(float(max_value), float(value)))
    def get_display_drag_bounds(self, target="lid_display_window"):
        if target == "tilting_display_flap":
            return (-3.65, 3.65, -17.65, 17.65)
        if target == "lid_inside_tft_zero_pocket":
            return (-4.52, 4.52, -19.52, 19.52)
        return (-99.0, 99.0, -99.0, 99.0)
    def select_app_tab(self, *_args):
        pass
    def draw_preview(self, *_args):
        pass
    def schedule_floating_preview_object_info_update(self, **_kwargs):
        pass
    def write_log(self, message):
        self.logs.append(message)
    def _preview_projection_value(self):
        return "lid"
    def _activate_display_arrow_capture(self, target):
        self._preview_arrow_capture_active = True
        self._preview_arrow_capture_selection = {
            "kind": "display", "data": {"target": target}
        }
    def format_preview_value(self, value):
        return str(value)
    def is_boolean_param_key(self, _key):
        return False


def test_last_clicked_tft_hitbox_overrides_stale_preset_selection():
    app = FakeApp()
    ctrl = PreviewInteractionController(app)
    before = app.get_entry_float("lid_display_x")
    result = ctrl.move_selected_preview_element_by_arrow(Event())
    assert result == "break"
    assert app.preview_selected_element == {
        "kind": "display", "data": {"target": "tilting_display_flap"}
    }
    assert app.get_entry_float("lid_display_x") == before + 1.0


def test_primary_tft_empty_group_capture_still_moves_selected_anchor():
    app = FakeApp()
    ctrl = PreviewInteractionController(app)
    # Reproduce the historical silent-no-op condition directly.
    ctrl._capture_primary_tft_group_positions = lambda: {}
    before = app.get_entry_float("lid_display_x")
    result = ctrl.move_selected_preview_element_by_arrow(Event())
    assert result == "break"
    assert app.get_entry_float("lid_display_x") == before + 1.0
