from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
UI = (ROOT / "caselab_ui" / "mini_3d_preview.py").read_text(encoding="utf-8")


def test_embedded_view_hides_all_scrollbars():
    assert 'body.embedded *::-webkit-scrollbar{width:0!important;height:0!important;display:none!important}' in HTML
    assert 'scrollbar-width:none!important' in HTML


def test_fast_only_poll_does_not_replace_embedded_metrics_source():
    assert 'if(d.message&&!embeddedMode)$("info").textContent=d.message' in HTML
    assert 'embeddedMode&&viewer&&typeof viewer.updateInfo==="function"' in HTML


def test_embedded_metrics_are_native_not_clipped_html():
    assert 'body.embedded .status{display:none!important' in HTML
    assert 'textvariable=app.mini_3d_telemetry_var' in UI
