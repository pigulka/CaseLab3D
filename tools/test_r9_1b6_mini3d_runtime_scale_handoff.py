from __future__ import annotations

import inspect
from pathlib import Path

from caselab_ui import embedded_webview2 as embed

ROOT = Path(__file__).resolve().parents[1]


def test_host_publishes_native_embed_scale_after_hwnd_discovery():
    source = inspect.getsource(embed.EmbeddedWebViewer._embed)
    assert "_publish_runtime_embed_scale" in source
    assert source.index("self._refresh_native_embed_scale(hwnd)") < source.index("_publish_runtime_embed_scale")


def test_runtime_scale_payload_is_session_scoped():
    source = inspect.getsource(embed.EmbeddedWebViewer._publish_runtime_embed_scale)
    assert '"embed_id"' in source
    assert '"scale"' in source
    assert "self._window_token" in source
    assert "mini3d_embed_scale.json" in source


def test_viewer_polls_runtime_scale_payload():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert 'fetch("runtime/mini3d_embed_scale.json?t="+Date.now()' in html
    assert "pollRuntimeEmbedScale" in html
    assert "applyEmbedScale" in html


def test_runtime_scale_is_applied_only_for_matching_embed_id():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert 'String(d.embed_id||"")===embedId' in html


def test_embed_scale_is_mutable_after_startup_handoff():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert "let embedScale=" in html
    assert "const embedScale=" not in html
