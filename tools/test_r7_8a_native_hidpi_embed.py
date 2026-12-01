from __future__ import annotations

import inspect
import unittest
from unittest import mock

from caselab_ui import embedded_webview2 as embed


class _Host:
    def winfo_id(self):
        return 123

    def winfo_width(self):
        return 640

    def winfo_height(self):
        return 480


class _User32:
    def GetClientRect(self, _hwnd, rect_ptr):
        rect = rect_ptr._obj
        rect.left = 0
        rect.top = 0
        rect.right = 640
        rect.bottom = 480
        return 1


class NativeHiDpiEmbedTests(unittest.TestCase):
    def test_dpi_ratio_matches_windows_scaling_levels(self):
        cases = (
            (96, 96, 1.00),
            (96, 120, 1.25),
            (96, 144, 1.50),
            (96, 192, 2.00),
        )
        for host_dpi, target_dpi, expected in cases:
            with self.subTest(target_dpi=target_dpi):
                self.assertAlmostEqual(
                    embed._native_embed_scale_for_dpi(host_dpi, target_dpi),
                    expected,
                    places=6,
                )

    def test_matching_per_monitor_dpi_is_not_scaled_twice(self):
        for dpi in (96, 120, 144, 192, 240):
            with self.subTest(dpi=dpi):
                self.assertEqual(embed._native_embed_scale_for_dpi(dpi, dpi), 1.0)

    def test_host_client_rect_is_converted_to_chromium_pixel_space(self):
        viewer = embed.EmbeddedWebViewer.__new__(embed.EmbeddedWebViewer)
        viewer.host = _Host()
        viewer._native_embed_scale = 1.5
        with mock.patch.object(embed, "_embedding_user32", return_value=_User32()):
            self.assertEqual(viewer._host_client_size(), (960, 720))

    def test_scale_one_preserves_native_host_size(self):
        viewer = embed.EmbeddedWebViewer.__new__(embed.EmbeddedWebViewer)
        viewer.host = _Host()
        viewer._native_embed_scale = 1.0
        with mock.patch.object(embed, "_embedding_user32", return_value=_User32()):
            self.assertEqual(viewer._host_client_size(), (640, 480))

    def test_scale_is_captured_before_cross_process_setparent(self):
        source = inspect.getsource(embed.EmbeddedWebViewer._embed)
        self.assertIn("self._refresh_native_embed_scale(hwnd)", source)
        self.assertLess(
            source.index("self._refresh_native_embed_scale(hwnd)"),
            source.index("user32.SetParent(hwnd, host_hwnd)"),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
