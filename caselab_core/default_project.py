"""Canonical defaults for a genuinely blank CaseLab project.

R9.1C (R9.0-009) separates *construction defaults* (dimensions, fit, joint
parameters) from optional user features.  A new project may keep useful
construction values, but it must not silently contain hardware, cut-outs,
texts, displays or other optional modules.

This module is intentionally UI-free.  Desktop and Web consume the same domain
flags and collection defaults through small adapters in their own layers.
"""
from __future__ import annotations

import copy
from typing import Any, Mapping


# Optional features that are not part of a plain BODY + LID enclosure.
# Keep shell_joint_* / shell_snap_* out of this list: they are construction/fit
# parameters and R9.1C explicitly preserves construction defaults.
BLANK_OPTIONAL_FEATURE_FLAGS: dict[str, bool] = {
    # BODY / LID hardware
    "body_posts": False,
    "body_lid_mount_link": False,
    "body_lid_mount_auto_height": False,
    # Secondary corner selectors are dormant configuration, not geometry.
    # Keep them ready so enabling BODY/LID mounting produces four corners
    # immediately even in a pristine Blank Box project.
    "post_enabled_fl": True,
    "post_enabled_fr": True,
    "post_enabled_bl": True,
    "post_enabled_br": True,
    "lid_mount_holes": False,
    "lid_posts": False,
    "lid_snaps": False,
    "body_snap_receivers": False,
    "internal_dividers_enabled": False,

    # Fixed / movable TFT and LID-inside modules
    "tft_system_enabled": False,
    "lid_display_enabled": False,
    "z47_parametric_tft_pocket_enabled": False,
    "lid_inside_tft_zero_enabled": False,
    "lid_inside_usb_pocket_enabled": False,
    "lid_display_posts_enabled": False,
    "lid_display_clamp_enabled": False,
    "lid_display_bezel_enabled": False,
    "lid_display_bezel_rim_enabled": False,
    "lid_display_bezel_lock_enabled": False,
    "tilting_display_enabled": False,
    "tilting_display_locator_enabled": False,
    "tilting_display_strain_relief_enabled": False,

    # PCB and PCB helpers
    "pcb_board_enabled": False,
    "pcb_image_enabled": False,
    "pcb_image_manual_crop_enabled": False,
    "pcb_edge_holder_enabled": False,
    "pcb_edge_holder_2_enabled": False,
    "pcb_zone_top_enabled": False,

    # LiPo and its optional geometry
    "battery_lipo_enabled": False,
    "battery_lipo_auto_raise_pcb": False,
    "battery_lipo_tray_enabled": False,
    "battery_lipo_tray_end_stops": False,
    "battery_lipo_wire_channel": False,
    "battery_lipo_top_clips_enabled": False,
    "battery_lipo_hatch_enabled": False,
    "battery_lipo_hatch_screw_enabled": False,
    "battery_lipo_pocket_enabled": False,
    "battery_lipo_pocket_wire_holes": False,
    "battery_lipo_print_membrane_enabled": False,

    # Panels and other optional geometry
    "front_panel_enabled": False,
    "back_panel_enabled": False,
    "panel_press_tabs_enabled": False,
    "round_thread_enabled": False,
    "shell_cantilever_enabled": False,
}

# Explicit reference-layer intent for a pristine blank project.  Numeric editor
# defaults (PCB/LiPo/USB dimensions) are useful as starting values, but they do
# not mean that the user configured those modules.  These flags let preview
# code distinguish a new blank project from a legacy project that intentionally
# keeps an optional module configured while its master switch is OFF.
BLANK_REFERENCE_CONFIG_FLAGS: dict[str, bool] = {
    "pcb_reference_configured": False,
    "battery_lipo_reference_configured": False,
    "lid_inside_usb_reference_configured": False,
}

BLANK_COLLECTION_DEFAULTS: dict[str, list[Any]] = {
    "holes": [],
    "texts": [],
    "text_items": [],
    "displays": [],
}


def blank_project_overlay() -> dict[str, Any]:
    """Return a detached blank-project overlay suitable for any frontend."""
    result: dict[str, Any] = dict(BLANK_OPTIONAL_FEATURE_FLAGS)
    result.update(BLANK_REFERENCE_CONFIG_FLAGS)
    result.update(copy.deepcopy(BLANK_COLLECTION_DEFAULTS))
    return result


def make_blank_project(base: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return ``base`` with every optional feature/collection reset to blank.

    Geometry/construction values already present in ``base`` are preserved.
    This makes the helper safe for Desktop/Web defaults that intentionally use
    different initial dimensions while still sharing one feature contract.
    """
    project = copy.deepcopy(dict(base or {}))
    project.update(blank_project_overlay())

    # Legacy Web aliases kept for compatibility with its lightweight preview.
    if "pcb_enabled" in project:
        project["pcb_enabled"] = False
    return project


def is_blank_project(project: Mapping[str, Any]) -> bool:
    """Pure contract probe used by tests/diagnostics; never mutates input."""
    for key, expected in BLANK_OPTIONAL_FEATURE_FLAGS.items():
        if bool(project.get(key, False)) is not expected:
            return False
    for key, expected in BLANK_REFERENCE_CONFIG_FLAGS.items():
        if bool(project.get(key, False)) is not expected:
            return False
    for key in BLANK_COLLECTION_DEFAULTS:
        value = project.get(key, [])
        if not isinstance(value, list) or value:
            return False
    if bool(project.get("pcb_enabled", False)):
        return False
    return True
