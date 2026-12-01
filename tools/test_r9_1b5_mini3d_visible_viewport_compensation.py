from __future__ import annotations

import inspect
from pathlib import Path

from caselab_ui import embedded_webview2 as embed

ROOT = Path(__file__).resolve().parents[1]


def test_launch_uses_query_scale_not_ignored_chromium_dpr_flag():
    source = inspect.getsource(embed.EmbeddedWebViewer._launch_browser)
    assert "embed_scale=" in source
    assert "--force-device-scale-factor=" not in source


def test_embedded_viewer_shrinks_logical_app_to_visible_host_fraction():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert 'appRoot.style.width=(100/embedScale)+"%"' in html
    assert 'appRoot.style.height=(100/embedScale)+"%"' in html

    # R9.6M regression guard: do not visually scale the whole embedded .app.
    # On Windows 150% this enlarges the toolbar/canvas a second time, clips
    # visibility checkboxes (Słupki/Light-pipe/etc.) and makes the 3D model
    # appear zoomed after startup/refresh. Width/height are the only allowed
    # compensation here; native HWND sizing handles the physical DPI scale.
    start = html.index("function applyEmbedScale")
    end = html.index("applyEmbedScale(embedScale,false)", start)
    apply = html[start:end]
    assert ".style.transform" not in apply
    assert ".style.transformOrigin" not in apply
    assert ".style.zoom" not in apply
    assert "transform:scale" not in html

    # All visibility controls must remain in the compact embedded toolbar.
    for control in ("body", "lid", "pcb", "display", "frames", "posts",
                    "lightpipe", "printModel", "panels", "lipo", "bottomCover"):
        assert f'id="{control}"' in html


def test_embed_scale_is_clamped_and_defaults_to_one():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert "rawEmbedScale>=0.75" in html
    assert "rawEmbedScale<=3" in html
    assert ":1;" in html


def test_heartbeat_exposes_effective_app_size_for_windows_validation():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert '" es="+embedScale.toFixed(2)' in html
    assert '" app="+aw+"x"+ah' in html


def test_native_hwnd_sizing_logic_is_left_unchanged():
    source = inspect.getsource(embed.EmbeddedWebViewer._host_client_size)
    assert "width * scale" in source
    assert "height * scale" in source
