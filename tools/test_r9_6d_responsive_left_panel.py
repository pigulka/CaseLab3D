from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caselab_ui.tabs.case_lid_tabs import resolve_tft_left_panel_layout


def _source():
    return (ROOT / "caselab_ui" / "tabs" / "case_lid_tabs.py").read_text(encoding="utf-8")


def test_r96d_compact_threshold_and_wrap_metrics_are_deterministic():
    compact = resolve_tft_left_panel_layout(430)
    assert compact == {"compact": True, "wrap_main": 400, "wrap_nested": 388}
    edge = resolve_tft_left_panel_layout(459)
    assert edge["compact"] is True
    wide = resolve_tft_left_panel_layout(460)
    assert wide["compact"] is False
    assert wide["wrap_main"] == 430


def test_r96d_tilting_panel_reacts_to_its_real_width():
    src = _source()
    assert 'def _r96d_apply_tilting_compact_layout(event=None):' in src
    assert 'metrics = resolve_tft_left_panel_layout(panel_width)' in src
    assert 'tilt.bind("<Configure>", _r96d_apply_tilting_compact_layout, add="+")' in src
    assert 'self.after_idle(_r96d_apply_tilting_compact_layout)' in src


def test_r96d_long_tft_texts_follow_compact_panel_width():
    src = _source()
    assert 'self.tilting_display_lid_integration_help.configure(wraplength=wrap)' in src
    assert 'self.tilting_display_fit_status.configure(wraplength=wrap)' in src
    assert 'self.tft_print_readiness_status_label.configure(wraplength=metrics["wrap_nested"])' in src
    assert '_tft_cal_help.configure(wraplength=metrics["wrap_nested"])' in src
    assert '_tft_engineering_note.configure(wraplength=wrap)' in src


def test_r96d_export_actions_reflow_to_two_columns_in_compact_mode():
    src = _source()
    assert '_tft_export_panel.grid_configure(row=0, column=0, columnspan=2' in src
    assert '_tft_export_retainer.grid_configure(row=0, column=2, columnspan=2' in src
    assert '_tft_export_lid.grid_configure(row=1, column=0, columnspan=2' in src
    assert '_tft_export_pin.grid_configure(row=1, column=2, columnspan=2' in src
    assert '_tft_export_section.grid_configure(row=3, column=0, columnspan=4' in src


def test_r96d_readiness_and_calibration_actions_stack_in_compact_mode():
    src = _source()
    assert 'enumerate((_tft_ready_check, _tft_ready_preview, _tft_ready_package), start=1)' in src
    assert 'enumerate((_tft_cal_how, _tft_cal_preview, _tft_cal_stl), start=1)' in src
    assert 'widget.grid_configure(row=row, column=0, columnspan=3' in src


def test_r96d_pro_flags_stack_and_a50b_visibility_is_preserved():
    src = _source()
    assert '_tft_locator_check.pack(anchor="w")' in src
    assert '_tft_strain_check.pack(anchor="w", pady=(2,0))' in src
    assert 'base_visible = bool(self.tilting_display_base_export_button.grid_info())' in src
    assert 'if not base_visible:' in src
    assert 'self.tilting_display_base_export_button.grid_remove()' in src
