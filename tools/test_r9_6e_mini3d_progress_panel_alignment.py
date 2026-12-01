from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")


def test_r96e_progress_panel_has_symmetric_stage_margins():
    assert ".progress-panel{position:absolute;left:8px;right:8px;bottom:8px" in HTML
    assert "padding:7px 8px 6px" in HTML


def test_r96e_progress_header_and_detail_use_aligned_two_column_grid():
    assert ".progress-head,.progress-detail{display:grid;grid-template-columns:minmax(0,1fr) auto" in HTML
    assert "column-gap:10px" in HTML


def test_r96e_right_side_progress_values_are_tabular_and_right_aligned():
    assert ".progress-head>span:last-child,.progress-detail>span:last-child" in HTML
    assert "min-width:38px;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums" in HTML


def test_r96e_long_progress_labels_ellipsize_instead_of_pushing_layout():
    assert ".progress-head>span:first-child,.progress-detail>span:first-child" in HTML
    assert "white-space:nowrap;overflow:hidden;text-overflow:ellipsis" in HTML


def test_r96e_progress_bar_is_visually_compact():
    assert ".progress-track{height:8px;border-radius:5px" in HTML
    assert ".progress-fill{height:100%;width:0;border-radius:5px" in HTML


def test_r96e_embedded_mini3d_has_even_tighter_progress_metrics():
    assert "body.embedded .progress-panel{left:7px;right:7px;bottom:24px;padding:6px 7px 5px" in HTML
    assert "body.embedded .progress-head{font-size:10px;margin-bottom:4px}" in HTML
    assert "body.embedded .progress-detail{font-size:8.5px;margin-top:3px}" in HTML
    assert "body.embedded .progress-track{height:7px}" in HTML
