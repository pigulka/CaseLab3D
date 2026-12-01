from __future__ import annotations

from pathlib import Path

from caselab_core.display_mode_contract import (
    normalize_display_project_state,
    tilting_display_active,
)

ROOT = Path(__file__).resolve().parents[1]
PARAM_SOURCE = (ROOT / "caselab_runtime" / "project_parameters.py").read_text(encoding="utf-8")


def test_current_moving_flag_repairs_stale_fixed_master_fields() -> None:
    p = normalize_display_project_state({
        "tilting_display_enabled": True,
        "lid_display_enabled": True,
        "tft_system_enabled": True,
        "tft_mount_location": "POKRYWKA / LID",
        "tft_lid_type": "STAŁY TFT W LID",
        "lid_display_clamp_enabled": True,
    })
    assert p["tilting_display_enabled"] is True
    assert p["lid_display_enabled"] is True
    assert p["tft_system_enabled"] is True
    assert p["tft_mount_location"] == "POKRYWKA / LID"
    assert p["tft_lid_type"] == "RUCHOMY / UCHYLNY TFT"
    # Fixed-only preference is preserved, but R9.3C keeps it ineffective while moving.
    assert p["lid_display_clamp_enabled"] is True


def test_current_false_is_authoritative_over_legacy_and_stale_moving_label() -> None:
    p = normalize_display_project_state({
        "tilting_display_enabled": False,
        "tilting_tft_lid_enabled": True,
        "lid_display_enabled": True,
        "tft_system_enabled": True,
        "tft_mount_location": "POKRYWKA / LID",
        "tft_lid_type": "RUCHOMY / UCHYLNY TFT",
    })
    assert p["tilting_display_enabled"] is False
    assert p["tft_lid_type"] == "STAŁY TFT W LID"


def test_legacy_tilting_key_materializes_current_schema() -> None:
    p = normalize_display_project_state({
        "tilting_tft_lid_enabled": True,
        "lid_display_enabled": False,
    })
    assert p["tilting_display_enabled"] is True
    assert p["lid_display_enabled"] is True
    assert p["tft_system_enabled"] is True
    assert p["tft_mount_location"] == "POKRYWKA / LID"
    assert p["tft_lid_type"] == "RUCHOMY / UCHYLNY TFT"


def test_ui_only_old_project_can_still_recover_moving_mode() -> None:
    p = {
        "tft_system_enabled": True,
        "tft_mount_location": "POKRYWKA / LID",
        "tft_lid_type": "RUCHOMY / UCHYLNY TFT",
    }
    assert tilting_display_active(p) is True
    n = normalize_display_project_state(p)
    assert n["tilting_display_enabled"] is True
    assert n["lid_display_enabled"] is True


def test_other_surface_tft_is_not_forced_back_to_lid() -> None:
    p = normalize_display_project_state({
        "tft_system_enabled": True,
        "tft_mount_location": "FRONT",
        "tft_other_surface": "FRONT",
        "tft_lid_type": "STAŁY TFT W LID",
        "tilting_display_enabled": False,
        "lid_display_enabled": False,
    })
    assert p["tft_system_enabled"] is True
    assert p["tft_mount_location"] == "FRONT"
    assert p["tilting_display_enabled"] is False
    assert p["lid_display_enabled"] is False


def test_project_parameter_boundary_normalizes_on_both_save_and_load() -> None:
    assert "from caselab_core.display_mode_contract import normalize_display_project_state" in PARAM_SOURCE
    assert PARAM_SOURCE.count("params = normalize_display_project_state(params)") >= 2
    assert "zapis zawsze materializuje jeden kanoniczny stan TFT" in PARAM_SOURCE
    assert "normalizujemy tryb TFT zanim jakikolwiek widżet dostanie stan" in PARAM_SOURCE
