"""R9.3B — coherent manual TFT editing and moving receiver resize."""
from __future__ import annotations

from pathlib import Path

from caselab_ui.tabs.case_lid_tabs import (
    _r9_3b_anchor_updates,
    _r9_3b_receiver_outer_size,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "caselab_ui" / "tabs" / "case_lid_tabs.py").read_text(encoding="utf-8")


def test_anchor_edit_preserves_existing_offsets_for_static_tft() -> None:
    before = {
        "lid_display_x": 10.0,
        "lid_display_y": -5.0,
        "lid_display_frame_x": 7.0,
        "lid_display_frame_y": -4.0,
        "lid_display_posts_x": 11.0,
        "lid_display_posts_y": -6.0,
        "lid_display_bezel_x": 9.5,
        "lid_display_bezel_y": -4.5,
        "lid_inside_tft_zero_x": 8.0,
        "lid_inside_tft_zero_y": -7.0,
    }
    updates = _r9_3b_anchor_updates(before, 14.0, -2.0, moving=False)
    assert updates["lid_display_frame_x"] == 11.0
    assert updates["lid_display_frame_y"] == -1.0
    assert updates["lid_display_posts_x"] == 15.0
    assert updates["lid_display_posts_y"] == -3.0
    assert updates["lid_display_bezel_x"] == 13.5
    assert updates["lid_display_bezel_y"] == -1.5
    assert "lid_inside_tft_zero_x" not in updates
    assert "lid_inside_tft_zero_y" not in updates


def test_anchor_edit_moves_zero_receiver_for_moving_tft() -> None:
    before = {
        "lid_display_x": 0.0,
        "lid_display_y": -21.0,
        "lid_display_frame_x": -3.0,
        "lid_display_frame_y": -21.0,
        "lid_inside_tft_zero_x": 0.0,
        "lid_inside_tft_zero_y": -21.0,
    }
    updates = _r9_3b_anchor_updates(before, 5.0, -17.0, moving=True)
    assert updates["lid_display_frame_x"] == 2.0
    assert updates["lid_display_frame_y"] == -17.0
    assert updates["lid_inside_tft_zero_x"] == 5.0
    assert updates["lid_inside_tft_zero_y"] == -17.0


def test_receiver_resize_preserves_existing_mechanical_clearance() -> None:
    w, h = _r9_3b_receiver_outer_size(
        window_w=42.0,
        window_h=30.0,
        pocket_w=52.0,
        pocket_h=40.0,
        previous_window_w=38.0,
        previous_window_h=32.0,
        previous_pocket_w=47.0,
        previous_pocket_h=35.0,
        previous_receiver_w=56.8,
        previous_receiver_h=47.2,
        receiver_wall=1.6,
        case_w=100.0,
        case_l=140.0,
        center_x=0.0,
        center_y=0.0,
    )
    # Existing total spare space 9.8 / 12.2 mm is preserved.
    assert w == 61.8
    assert h == 52.2


def test_receiver_resize_enforces_minimum_wall_and_clearance() -> None:
    w, h = _r9_3b_receiver_outer_size(
        window_w=30.0,
        window_h=20.0,
        pocket_w=34.0,
        pocket_h=24.0,
        previous_window_w=30.0,
        previous_window_h=20.0,
        previous_pocket_w=34.0,
        previous_pocket_h=24.0,
        previous_receiver_w=35.0,
        previous_receiver_h=25.0,
        receiver_wall=1.6,
        case_w=80.0,
        case_l=120.0,
        center_x=0.0,
        center_y=0.0,
    )
    # 2*wall + 0.8 mm is the minimum extra outside the module.
    assert w == 38.0
    assert h == 28.0


def test_manual_edit_fields_and_presets_use_same_sync_contract() -> None:
    assert '"<FocusIn>"' in SOURCE
    assert '"<FocusOut>"' in SOURCE
    assert '"<Return>"' in SOURCE
    assert '_r9_3b_commit_tft_edit' in SOURCE
    assert '"preset", before=_r9_3b_before, refresh=False' in SOURCE
    assert '_r9_3b_receiver_outer_size(' in SOURCE
    assert 'lid_inside_tft_zero_outer_w' in SOURCE
    assert 'lid_inside_tft_zero_outer_h' in SOURCE
    assert 'def _center_tft_assembly()' in SOURCE
    assert '"anchor", before=_before, refresh=False' in SOURCE
    assert 'zmiana W/H dopasowuje również kieszeń pozycji 0°' in SOURCE
