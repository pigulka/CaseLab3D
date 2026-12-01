from __future__ import annotations

import inspect
from pathlib import Path

from caselab_ui import embedded_webview2 as embed

ROOT = Path(__file__).resolve().parents[1]


class _Host:
    def winfo_id(self):
        return 123

    def winfo_fpixels(self, spec):
        assert spec == "1i"
        return 144.0


def test_browser_scale_matches_tk_150_percent_when_host_hwnd_reports_96_dpi():
    assert abs(embed._browser_device_scale_for_host(_Host()) - 1.5) < 1e-9


def test_browser_scale_helper_is_bounded_and_has_safe_fallback():
    class BrokenHost:
        def winfo_id(self):
            raise RuntimeError("no hwnd")
    assert embed._browser_device_scale_for_host(BrokenHost()) == 1.0


def test_edge_launch_passes_embed_scale_to_viewer_url():
    source = inspect.getsource(embed.EmbeddedWebViewer._launch_browser)
    assert "_browser_device_scale_for_host(self.host)" in source
    assert "embed_scale=" in source
    assert "--force-device-scale-factor=" not in source


def test_native_embed_geometry_is_not_rewritten_again():
    source = inspect.getsource(embed.EmbeddedWebViewer._host_client_size)
    assert "width * scale" in source
    assert "height * scale" in source
    assert "target_hwnd" not in inspect.signature(embed.EmbeddedWebViewer._host_client_size).parameters


def test_diagnostics_show_native_scale_and_browser_scale_separately():
    source = inspect.getsource(embed.EmbeddedWebViewer.debug_geometry)
    assert "bs{browser_scale:.2f}" in source
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert "window.devicePixelRatio" in html
    assert "embed_scale" in html
