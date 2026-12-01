from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "caselab_ui" / "top_status_bar.py"


def test_options_notebook_uses_common_height_for_all_pages():
    text = SRC.read_text(encoding="utf-8")
    assert "stable_height = max(heights.values(), default=120)" in text
    assert "height = heights.get(options.select(), 120)" not in text
    assert "options.configure(width=target_width, height=stable_height)" in text


def test_options_width_is_computed_from_all_pages_not_selected_page():
    text = SRC.read_text(encoding="utf-8")
    assert "natural = max((measure() for _arrange, measure in page_layouts.values()), default=1)" in text
    assert "target_width = min(" in text
