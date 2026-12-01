from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "caselab_ui" / "mini_3d_preview.py").read_text(encoding="utf-8")


def test_native_footer_has_separate_variable():
    assert 'mini_3d_footer_var = tk.StringVar(value="Podgląd konstrukcyjny · model wycentrowany")' in SRC


def test_visible_footer_is_not_bound_to_technical_status():
    assert 'textvariable=app.mini_3d_footer_var' in SRC
    assert 'textvariable=app.mini_3d_web_status_var' not in SRC


def test_ready_and_fit_restore_construction_footer():
    assert SRC.count('mini_3d_footer_var.set("Podgląd konstrukcyjny · model wycentrowany")') >= 2
