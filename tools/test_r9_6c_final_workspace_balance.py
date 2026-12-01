from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caselab_ui.mini_3d_preview import resolve_mini_3d_width


def test_r96c_fresh_workspace_uses_balanced_mini3d_width():
    assert resolve_mini_3d_width({}) == (380, False)


def test_r96c_legacy_implicit_410_migrates_to_balanced_width():
    assert resolve_mini_3d_width({"mini_3d_width": 410}) == (380, False)


def test_r96c_manual_legacy_width_is_preserved_without_marker():
    assert resolve_mini_3d_width({"mini_3d_width": 487}) == (487, True)


def test_r96c_explicit_user_width_is_preserved_and_clamped():
    assert resolve_mini_3d_width({"mini_3d_width": 410, "mini_3d_width_user_set": True}) == (410, True)
    assert resolve_mini_3d_width({"mini_3d_width": 999, "mini_3d_width_user_set": True}) == (720, True)
    assert resolve_mini_3d_width({"mini_3d_width": 100, "mini_3d_width_user_set": True}) == (300, True)


def test_r96c_tft_actions_stack_and_text_wrap_tracks_panel_width():
    src = (ROOT / "caselab_ui" / "tabs" / "case_lid_tabs.py").read_text(encoding="utf-8")
    assert 'text="WYRÓWNAJ KIESZEŃ + SŁUPKI DO OKNA"' in src
    assert ').grid(row=5, column=0, columnspan=2, sticky="ew", padx=2, pady=2)' in src
    assert 'text="WYŚRODKUJ TFT W LID"' in src
    assert ').grid(row=6, column=0, columnspan=2, sticky="ew", padx=2, pady=2)' in src
    assert "def _r96c_fit_tft_texts(event):" in src
    assert 'tft_master.bind("<Configure>", _r96c_fit_tft_texts, add="+")' in src
    assert 'text="Okno + kieszeń modułu TFT"' in src
    assert 'text="Docisk od spodu (TFT stały)"' in src
    assert 'text="Ramka od góry (TFT stały)"' in src


def test_r96c_workspace_keeps_scroll_padding_compact_and_user_width_persistent():
    infra = (ROOT / "caselab_runtime" / "app_ui_infrastructure.py").read_text(encoding="utf-8")
    mini = (ROOT / "caselab_ui" / "mini_3d_preview.py").read_text(encoding="utf-8")
    assert 'inner = ttk.Frame(canvas, padding=(2, 5, 4, 5), style="BlueTab.TFrame")' in infra
    assert '"mini_3d_width_user_set": bool(app.mini_3d_width_user_set)' in mini
    assert '_apply_user_width(380, save=True)' in mini
