from __future__ import annotations

import ctypes
from ctypes import wintypes
from types import SimpleNamespace

from caselab_ui import embedded_webview2 as embed


def _viewer_with_rect(width=640, height=800, scale=1.0, guard=24):
    viewer = embed.EmbeddedWebViewer.__new__(embed.EmbeddedWebViewer)
    viewer.host = SimpleNamespace(
        winfo_id=lambda: 123,
        winfo_width=lambda: width,
        winfo_height=lambda: height,
    )
    viewer._native_embed_scale = scale
    viewer._embedded_bottom_guard_logical_px = guard
    return viewer


def test_real_embedded_instance_reserves_bottom_footer_strip(monkeypatch):
    def rect(_hwnd, ptr):
        ptr._obj.right = 640
        ptr._obj.bottom = 800
        return True

    monkeypatch.setattr(embed, "_embedding_user32", lambda: SimpleNamespace(GetClientRect=rect))
    viewer = _viewer_with_rect()
    assert viewer._host_client_size() == (640, 776)


def test_footer_guard_is_scaled_with_native_chromium_space(monkeypatch):
    def rect(_hwnd, ptr):
        ptr._obj.right = 640
        ptr._obj.bottom = 800
        return True

    monkeypatch.setattr(embed, "_embedding_user32", lambda: SimpleNamespace(GetClientRect=rect))
    viewer = _viewer_with_rect(scale=1.5)
    assert viewer._host_client_size() == (960, 1164)


def test_legacy_or_test_instance_without_guard_keeps_full_height(monkeypatch):
    def rect(_hwnd, ptr):
        ptr._obj.right = 640
        ptr._obj.bottom = 800
        return True

    monkeypatch.setattr(embed, "_embedding_user32", lambda: SimpleNamespace(GetClientRect=rect))
    viewer = embed.EmbeddedWebViewer.__new__(embed.EmbeddedWebViewer)
    viewer.host = SimpleNamespace(winfo_id=lambda: 123, winfo_width=lambda: 640, winfo_height=lambda: 800)
    viewer._native_embed_scale = 1.0
    assert viewer._host_client_size() == (640, 800)
