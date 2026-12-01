from pathlib import Path


def test_preview_secondary_toolbar_spans_main_preview_and_mini3d_columns():
    src = (Path(__file__).resolve().parents[1] / 'caselab_ui' / 'preview_panel.py').read_text(encoding='utf-8')
    needle = 'selected_bar.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 6))'
    assert needle in src, 'secondary preview toolbar must span columns 0..2 above Mini3D'
