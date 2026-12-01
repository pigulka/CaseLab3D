"""R9.3A2 — movable TFT must be directly draggable as one assembly."""
from __future__ import annotations

from pathlib import Path

from caselab_ui.preview.interaction_controller import PreviewInteractionController

ROOT = Path(__file__).resolve().parents[1]
LID_RENDER = (ROOT / "caselab_ui" / "preview" / "lid_top_view_renderer.py").read_text(encoding="utf-8")
SINGLE_RENDER = (ROOT / "caselab_ui" / "preview" / "single_projection_renderer.py").read_text(encoding="utf-8")
VISIBILITY = (ROOT / "caselab_runtime" / "preview_selection" / "visibility_context.py").read_text(encoding="utf-8")
BOUNDS = (ROOT / "caselab_runtime" / "preview_interaction_parts" / "drag_snap.py").read_text(encoding="utf-8")


class _Var:
    def __init__(self, value): self.value = value
    def get(self): return self.value


class _FakeApp:
    def __init__(self):
        self.values = {
            "lid_display_x": 0.0, "lid_display_y": -8.0,
            "lid_display_frame_x": 0.0, "lid_display_frame_y": -8.0,
            "lid_display_posts_x": 0.0, "lid_display_posts_y": -8.0,
            "lid_display_bezel_x": 0.0, "lid_display_bezel_y": -8.0,
            "lid_inside_tft_zero_x": 0.0, "lid_inside_tft_zero_y": -8.0,
        }
        self.entries = {k: object() for k in self.values}
        self.tft_lid_type_var = _Var("RUCHOMY / UCHYLNY TFT")
        self.lid_display_posts_enabled_var = _Var(True)
        self.lid_display_bezel_enabled_var = _Var(False)
        self.preview_locked_display_targets = set()
        self.bounds = {
            "tilting_display_flap": (-20, 20, -30, 30),
            "lid_display_window": (-30, 30, -40, 40),
            "lid_display_frame": (-25, 25, -35, 35),
            "lid_display_posts": (-24, 24, -34, 34),
            "lid_display_bezel": (-30, 30, -40, 40),
            "lid_inside_tft_zero_pocket": (-18, 18, -28, 28),
        }
    def get_entry_float(self, key, default=0): return float(self.values.get(key, default))
    def set_entry_value(self, key, value): self.values[key] = float(value)
    def get_display_drag_bounds(self, target): return self.bounds[target]


def test_movable_flap_is_a_primary_group_target_and_moves_receiver() -> None:
    app = _FakeApp(); ctrl = PreviewInteractionController(app)
    assert ctrl._is_primary_tft_group_target("tilting_display_flap")
    before = ctrl._capture_primary_tft_group_positions()
    assert "lid_inside_tft_zero_x" in before
    ctrl._apply_primary_tft_group_delta(before, 3.0, 4.0)
    assert app.values["lid_display_x"] == 3.0
    assert app.values["lid_display_y"] == -4.0
    assert app.values["lid_inside_tft_zero_x"] == 3.0
    assert app.values["lid_inside_tft_zero_y"] == -4.0


def test_visible_movable_flap_has_real_drag_hitboxes_in_both_lid_renderers() -> None:
    for src in (LID_RENDER, SINGLE_RENDER):
        assert '"target": "tilting_display_flap"' in src
        assert '"field": "lid_display_x"' in src
        assert '"field": "lid_display_y"' in src
        assert "klapka ruchomego TFT" in src


def test_movable_flap_participates_in_position_lock_and_bounds_contracts() -> None:
    assert '"tilting_display_flap": ("lid_display_x", "lid_display_y")' in VISIBILITY
    assert '"tilting_display_flap": "klapka ruchomego TFT"' in VISIBILITY
    assert 'if target == "tilting_display_flap":' in BOUNDS
    assert 'tilting_display_panel_w' in BOUNDS
    assert 'tilting_display_panel_h' in BOUNDS
