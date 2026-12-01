"""R9.3D14 — real CaseLabApp DISPLAY delegate boundary and arrow movement."""
from pathlib import Path

from caselab_app.application import CaseLabApp
from caselab_app.controller_delegates import ApplicationControllerDelegatesMixin
from caselab_ui.preview.interaction_controller import PreviewInteractionController


ROOT = Path(__file__).resolve().parents[1]


class _Entry:
    def __init__(self, value):
        self.value = str(value)
        self.state = "normal"
    def get(self): return self.value
    def delete(self, *_args): self.value = ""
    def insert(self, _idx, value): self.value = str(value)
    def cget(self, _name): return self.state
    def configure(self, **kwargs): self.state = kwargs.get("state", self.state)


class _Var:
    def __init__(self, value): self.value = value
    def get(self): return self.value


class _SelectionController:
    def normalize_preview_display_target(self, target):
        value = str(target or "lid_display_window").strip().lower()
        return "lid_display_window" if value == "lid_display" else value

    def get_preview_display_position_fields(self, target):
        mapping = {
            "tilting_display_flap": ("lid_display_x", "lid_display_y"),
            "lid_display_window": ("lid_display_x", "lid_display_y"),
        }
        return mapping.get(self.normalize_preview_display_target(target))

    def get_preview_display_target_label(self, target):
        return "klapka ruchomego TFT" if self.normalize_preview_display_target(target) == "tilting_display_flap" else str(target)


class _AppBoundary(ApplicationControllerDelegatesMixin):
    """App-like object: DISPLAY helpers exist ONLY through production delegates."""
    def __init__(self):
        self._selection = _SelectionController()
        values = {
            "case_w": 74.0, "case_l": 92.4,
            "lid_display_x": 0.0, "lid_display_y": 24.0,
            "lid_display_frame_x": 7.0, "lid_display_frame_y": 26.0,
            "lid_display_posts_x": 8.0, "lid_display_posts_y": 2.0,
            "lid_display_bezel_x": 0.0, "lid_display_bezel_y": 24.0,
            "lid_inside_tft_zero_x": 7.0, "lid_inside_tft_zero_y": 24.0,
            "lid_display_window_w": 36.0, "lid_display_window_h": 29.0,
            "lid_display_pocket_w": 44.0, "lid_display_pocket_h": 37.0,
            "lid_display_screw_spacing_x": 44.0, "lid_display_screw_spacing_y": 37.0,
            "lid_display_post_d": 4.5,
            "tilting_display_panel_w": 47.2, "tilting_display_panel_h": 40.2,
            "lid_inside_tft_zero_outer_w": 48.0, "lid_inside_tft_zero_outer_h": 41.0,
        }
        self.entries = {k: _Entry(v) for k, v in values.items()}
        self.tft_lid_type_var = _Var("RUCHOMY / UCHYLNY TFT")
        self.lid_display_posts_enabled_var = _Var(True)
        self.lid_display_bezel_enabled_var = _Var(False)
        self.preview_locked_display_targets = set()
        self.preview_selected_element = {"kind": "display", "data": {"target": "tilting_display_flap"}}
        self.preview_press_hitbox = {"kind": "display", "data": {"target": "tilting_display_flap"}}
        self.preview_multi_selection = []
        self._preview_arrow_capture_active = True
        self._preview_arrow_capture_selection = {"kind": "display", "data": {"target": "tilting_display_flap"}}

    def _get_preview_selection_edit_controller(self): return self._selection
    def _project_edit_is_locked(self): return False
    def focus_get(self): return None
    def get_current_preview_selection(self): return self.preview_selected_element
    def get_preview_multi_selection(self): return []
    def is_selected_preview_locked_for_menu(self, _selected): return False
    def get_preview_snap_enabled(self): return False
    def get_preview_snap_step(self): return 1.0
    def snap_preview_value(self, value): return round(float(value), 3)
    def get_entry_float(self, key, default=0.0):
        e = self.entries.get(key)
        return float(e.get()) if e is not None else float(default)
    def set_entry_value(self, key, value):
        e = self.entries.get(key)
        if e is not None:
            e.delete(0, "end"); e.insert(0, value)
    def push_undo_state(self, *_args): pass
    def clamp_preview_value(self, value, lo, hi): return max(float(lo), min(float(hi), float(value)))
    def get_display_drag_bounds(self, _target="lid_display_window"): return (-20.0, 20.0, -30.0, 30.0)
    def draw_preview(self, *_args): pass
    def schedule_floating_preview_object_info_update(self, **_kwargs): pass
    def write_log(self, _message): pass
    def _preview_projection_value(self): return "lid"
    def _activate_display_arrow_capture(self, target):
        self._preview_arrow_capture_active = True
        self._preview_arrow_capture_selection = {"kind": "display", "data": {"target": target}}
    def _preview_drag_keep_current_tab(self, _tab): pass
    def format_preview_value(self, value): return str(value)
    def is_boolean_param_key(self, _key): return False


class _Event:
    keysym = "Right"
    state = 0
    widget = None


def test_real_app_delegate_boundary_exposes_display_contract_and_moves_tft():
    # On R9.3D13 these attributes were absent on CaseLabApp. The interaction
    # controller therefore hit AttributeError, swallowed it as fields=None,
    # and returned "break" immediately after DISPLAY_BRANCH.
    assert hasattr(CaseLabApp, "normalize_preview_display_target")
    assert hasattr(CaseLabApp, "get_preview_display_position_fields")
    assert hasattr(CaseLabApp, "get_preview_display_target_label")

    app = _AppBoundary()
    controller = PreviewInteractionController(app)
    assert controller.get_preview_display_position_fields("tilting_display_flap") == (
        "lid_display_x", "lid_display_y"
    )

    before = app.get_entry_float("lid_display_x")
    result = controller.move_selected_preview_element_by_arrow(_Event())
    assert result == "break"
    assert app.get_entry_float("lid_display_x") == before + 1.0

    # R9.4A: utrwalenie zachowania produkcyjnego — modyfikatory i blokada
    # muszą korzystać z tej samej delegowanej granicy DISPLAY.
    shift_event = type("ShiftEvent", (), {"keysym": "Right", "state": 0x0001, "widget": None})()
    before_shift = app.get_entry_float("lid_display_x")
    assert controller.move_selected_preview_element_by_arrow(shift_event) == "break"
    assert app.get_entry_float("lid_display_x") == before_shift + 10.0

    ctrl_event = type("CtrlEvent", (), {"keysym": "Left", "state": 0x0004, "widget": None})()
    before_ctrl = app.get_entry_float("lid_display_x")
    assert controller.move_selected_preview_element_by_arrow(ctrl_event) == "break"
    assert app.get_entry_float("lid_display_x") == before_ctrl - 0.1

    app.preview_locked_display_targets = {"tilting_display_flap"}
    before_locked = app.get_entry_float("lid_display_x")
    assert controller.move_selected_preview_element_by_arrow(_Event()) == "break"
    assert app.get_entry_float("lid_display_x") == before_locked

    # R9.4B: po ustabilizowaniu D14 nie utrzymujemy równolegle dawnych,
    # eksperymentalnych dróg dostarczania tego samego klawisza. Sketch ma
    # jeden priority-router Tk, Mini3D ma bezpieczny lokalny command bridge,
    # a oba kończą w move_selected_preview_element_by_arrow().
    bootstrap = (ROOT / "caselab_runtime" / "app_bootstrap_workspace.py").read_text(encoding="utf-8")
    interaction = (ROOT / "caselab_ui" / "preview" / "interaction_controller.py").read_text(encoding="utf-8")
    preview_panel = (ROOT / "caselab_ui" / "preview_panel.py").read_text(encoding="utf-8")

    assert "def install_physical_display_arrow_router" not in bootstrap
    assert "GetAsyncKeyState" not in bootstrap
    assert "_caselab_physical_arrow" not in interaction
    assert "_preview_arrow_last_delivery" not in interaction
    assert "def _restore_display_arrow_focus" not in interaction
    assert "self.preview_canvas.bind(\n            _arrow_sequence,\n            self.move_selected_preview_element_by_arrow" not in preview_panel
    assert "self.install_priority_arrow_key_router()" in bootstrap
    assert "install_mini3d_arrow_key_bridge(self)" in bootstrap
