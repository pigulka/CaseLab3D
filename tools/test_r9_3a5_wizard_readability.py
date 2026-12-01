from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "caselab_ui" / "wizards" / "new_case_wizard_v2.py"

def _source():
    return SRC.read_text(encoding="utf-8")

def test_fullscreen_body_uses_readable_column_proportions():
    src = _source()
    assert "body.columnconfigure(0, weight=3, minsize=720)" in src
    assert "body.columnconfigure(1, weight=2, minsize=500)" in src
    assert "right.columnconfigure(0, weight=0, minsize=300)" in src
    assert "right.columnconfigure(1, weight=1, minsize=180)" in src

def test_long_labels_wrap_instead_of_being_clipped():
    src = _source()
    assert 'ttk.Label(parent, text=label, justify="left", wraplength=300)' in src
    assert 'width=28' in src
    assert 'width=11, justify="right"' in src

def test_wizard_starts_at_top_after_maximize():
    src = _source()
    assert "def _wizard_scroll_to_top()" in src
    assert "body_canvas.yview_moveto(0.0)" in src
    assert "win.after(120, _wizard_scroll_to_top)" in src
