"""R9.3D2 — legacy locks from fixed TFT must not freeze a movable TFT.

Regression reproduced from the user project saved with:
- tilting_display_enabled=True / lid_mode=tilting_tft
- legacy display locks: bezel, frame, posts
- those legacy fixed-TFT options still enabled for roundtrip preservation.
"""
from __future__ import annotations

from caselab_ui.preview.interaction_controller import PreviewInteractionController


class _Var:
    def __init__(self, value):
        self.value = value
    def get(self):
        return self.value


class _FakeApp:
    def __init__(self):
        self.tft_lid_type_var = _Var("RUCHOMY / UCHYLNY TFT")
        self.tilting_display_enabled_var = _Var(True)
        # Exact important condition from the project: fixed-TFT options remain
        # enabled/preserved although the active mode is movable TFT.
        self.lid_display_posts_enabled_var = _Var(True)
        self.lid_display_bezel_enabled_var = _Var(True)
        self.preview_locked_display_targets = {
            "lid_display_bezel",
            "lid_display_frame",
            "lid_display_posts",
        }


def test_movable_tft_ignores_preserved_fixed_tft_locks() -> None:
    ctrl = PreviewInteractionController(_FakeApp())
    assert ctrl._primary_tft_moving_enabled() is True
    # In movable mode only actual moving mechanics may constrain/lock motion.
    assert ctrl._active_primary_tft_bounds_targets() == [
        "tilting_display_flap",
        "lid_inside_tft_zero_pocket",
    ]
    assert ctrl._primary_tft_group_locked() is False


def test_real_flap_lock_still_blocks_movable_tft() -> None:
    app = _FakeApp()
    app.preview_locked_display_targets.add("tilting_display_flap")
    ctrl = PreviewInteractionController(app)
    assert ctrl._primary_tft_group_locked() is True
