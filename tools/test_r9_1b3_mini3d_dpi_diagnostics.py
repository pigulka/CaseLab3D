from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_b2_native_resize_experiment_is_rolled_back():
    text=(ROOT/"caselab_ui/embedded_webview2.py").read_text(encoding="utf-8")
    assert "target_hwnd: int | None = None" not in text
    assert "GetParent(target)" not in text
    assert "width, height = self._host_client_size()" in text

def test_b2_delayed_refit_is_rolled_back():
    text=(ROOT/"caselab_ui/mini_3d_preview.py").read_text(encoding="utf-8")
    assert "_stabilize_embedded_view" not in text
    assert "app.after(120" not in text
    assert "app.after(420" not in text

def test_native_read_only_geometry_diagnostics_exist():
    text=(ROOT/"caselab_ui/embedded_webview2.py").read_text(encoding="utf-8")
    assert "def debug_geometry(self) -> str:" in text
    assert "GetClientRect(host_hwnd" in text
    assert "dpi{hdpi}/{cdpi}" in text

def test_tk_status_exposes_host_child_metrics():
    text=(ROOT/"caselab_ui/mini_3d_preview.py").read_text(encoding="utf-8")
    assert "Mini3D DPI · {metrics}" in text
    assert "viewer.debug_geometry()" in text

def test_browser_title_exposes_css_viewport_and_dpr():
    text=(ROOT/"web/desktop_viewer.html").read_text(encoding="utf-8")
    assert "window.innerWidth" in text
    assert "window.innerHeight" in text
    assert "window.devicePixelRatio" in text
    assert "Mini3D vw=" in text
