from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
JS = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")
UI = (ROOT / "caselab_ui" / "mini_3d_preview.py").read_text(encoding="utf-8")


def test_embedded_html_status_is_removed_from_visible_viewport():
    assert "body.embedded .status{display:none!important" in HTML
    assert "grid-template-rows:auto minmax(0,1fr) 0" in HTML


def test_webgl_telemetry_is_published_with_heartbeat():
    assert "globalThis.__CASELAB_MINI3D_TELEMETRY=nativeTelemetry" in JS
    assert '" st="+telemetry' in HTML
    assert "encodeURIComponent" in HTML


def test_two_native_tk_status_rows_exist():
    assert 'mini_3d_telemetry_var = tk.StringVar(value="Podgląd konstrukcyjny WebGL · oczekiwanie na dane…")' in UI
    assert "textvariable=app.mini_3d_telemetry_var" in UI
    assert "textvariable=app.mini_3d_footer_var" in UI
