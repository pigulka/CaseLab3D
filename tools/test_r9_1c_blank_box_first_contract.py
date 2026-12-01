from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_canonical_blank_project_has_no_user_features_or_elements():
    from caselab_core.default_project import make_blank_project, is_blank_project

    project = make_blank_project({
        "case_w": 80.0, "case_l": 120.0, "case_h": 35.0,
        "shell_joint_enabled": True, "shell_snap_enabled": True,
        "body_posts": True, "lid_mount_holes": True,
        "lid_inside_tft_zero_enabled": True,
        "lid_inside_usb_pocket_enabled": True,
        "battery_lipo_enabled": True,
        "pcb_board_enabled": True,
        "tilting_display_enabled": True,
        "holes": [{"id": "old-hole"}],
        "texts": [{"text": "OLD"}],
        "text_items": [{"text": "OLD"}],
        "displays": [{"id": "old-display"}],
    })

    assert is_blank_project(project)
    assert project["holes"] == []
    assert project["texts"] == []
    assert project["text_items"] == []
    assert project["displays"] == []
    assert project["battery_lipo_enabled"] is False
    assert project["lid_inside_usb_pocket_enabled"] is False
    assert project["lid_display_enabled"] is False
    assert project["tilting_display_enabled"] is False
    assert project["pcb_board_enabled"] is False
    assert project["body_posts"] is False
    assert project["lid_mount_holes"] is False

    # R9.1C1: positive numeric seeds alone must not make a pristine blank
    # project look populated with OFF/REFERENCE overlays.
    assert project["pcb_reference_configured"] is False
    assert project["battery_lipo_reference_configured"] is False
    assert project["lid_inside_usb_reference_configured"] is False

    from caselab_ui.preview.reference_layers import pcb_reference_state, lipo_reference_state
    seeded = dict(project)
    seeded.update({
        "pcb_board_w": 50.0, "pcb_board_l": 80.0,
        "battery_lipo_w": 35.0, "battery_lipo_l": 50.0,
    })
    assert pcb_reference_state(seeded) == (False, False)
    assert lipo_reference_state(seeded) == (False, False)

    # Marker absent => legacy compatibility remains unchanged.
    legacy = {"pcb_board_enabled": False, "pcb_board_w": 50.0, "pcb_board_l": 80.0}
    assert pcb_reference_state(legacy) == (True, False)


def test_blank_overlay_preserves_dimensions_and_construction_defaults():
    from caselab_core.default_project import make_blank_project

    project = make_blank_project({
        "case_w": 91.5, "case_l": 133.0, "case_h": 42.0,
        "wall_front": 2.6, "bottom": 2.8, "lid_th": 2.5,
        "shell_joint_enabled": True, "shell_snap_enabled": True,
    })
    assert project["case_w"] == 91.5
    assert project["case_l"] == 133.0
    assert project["case_h"] == 42.0
    assert project["wall_front"] == 2.6
    assert project["bottom"] == 2.8
    assert project["lid_th"] == 2.5
    assert project["shell_joint_enabled"] is True
    assert project["shell_snap_enabled"] is True


def test_desktop_defaults_and_new_project_use_canonical_blank_contract():
    defaults = (ROOT / "caselab_ui" / "default_values.py").read_text(encoding="utf-8")
    history = (ROOT / "caselab_runtime" / "project_templates_history.py").read_text(encoding="utf-8")
    factory = (ROOT / "caselab_app" / "ui_component_factory.py").read_text(encoding="utf-8")
    assert "blank_feature_flags" in defaults
    assert "BLANK_OPTIONAL_FEATURE_FLAGS" in factory
    assert "_apply_blank_optional_feature_state(app, blank_feature_flags)" in defaults
    assert '"lid_inside_tft_zero_enabled": "lid_inside_tft_zero_enabled_var"' in defaults
    assert '"body_posts": "body_posts_var"' in defaults
    assert "make_blank_project" in history
    assert "_pcb_reference_configured = False" in defaults
    assert "_battery_lipo_reference_configured = False" in defaults
    assert "_lid_inside_usb_reference_configured = False" in defaults
    assert 'blank["holes"]' in history
    assert 'blank["texts"]' in history
    assert 'blank["displays"]' in history


def test_web_default_is_blank_and_keeps_web_geometry_defaults():
    import caselab_web_server as web
    from caselab_core.default_project import is_blank_project

    project = web.DEFAULT_PROJECT
    assert is_blank_project(project)
    assert project["case_w"] == 70.0
    assert project["case_l"] == 90.0
    assert project["case_h"] == 30.0
    assert project["pcb_enabled"] is False


def test_safe_z46_usb_compatibility_code_is_not_replaced_by_blank_default():
    params = (ROOT / "caselab_runtime" / "project_parameters.py").read_text(encoding="utf-8")
    # R9.1C must only alter defaults/new-project state. Existing project migration
    # remains authoritative for saved SAFE Z46/USB projects.
    assert "normalize_z46_reference_lid_params(params)" in params
    assert "_usb_pocket_saved" in params
