from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_embedded_html_footer_contract_matches_current_native_dual_status():
    # R9.3B9 superseded the temporary B5/B7 HTML-footer design. In embedded
    # mode the browser footer is now intentionally hidden and both status rows
    # are native Tk controls below WebView2, which avoids Chromium clipping.
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert "body.embedded .status{display:none!important" in html
    assert "grid-template-rows:auto minmax(0,1fr) 0" in html


def test_production_webview_does_not_reserve_black_bottom_strip():
    src = (ROOT / "caselab_ui" / "embedded_webview2.py").read_text(encoding="utf-8")
    assert "self._embedded_bottom_guard_logical_px = 0" in src


def test_native_tk_status_carries_construction_preview_message():
    src = (ROOT / "caselab_ui" / "mini_3d_preview.py").read_text(encoding="utf-8")
    assert "Podgląd konstrukcyjny · model wycentrowany" in src
