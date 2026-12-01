"""Regresja osadzenia strony bez dekoracji Chromium."""
import unittest
from unittest.mock import patch, Mock
from caselab_ui.native_content_bounds import content_insets
from caselab_ui.embedded_webview2 import EmbeddedWebViewer

# R9.12C: SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS (zamiast MoveWindow).
ASYNC_MOVE_FLAGS = 0x0004 | 0x0010 | 0x4000


class ContentBoundsTests(unittest.TestCase):
    def test_measured_chromium_decorations(self):
        self.assertEqual(content_insets((1202, 260, 1937, 1344),
                                       (1209, 290, 1930, 1337)), (7, 30, 7, 7))

    def test_borderless_content(self):
        self.assertEqual(content_insets((0, 0, 800, 600), (0, 0, 800, 600)), (0, 0, 0, 0))

    def test_reject_popup_and_invalid_rectangles(self):
        for rect in ((-1, 0, 800, 600), (200, 200, 400, 400), (0, 0, 0, 0)):
            self.assertIsNone(content_insets((0, 0, 800, 600), rect))

    def viewer(self):
        viewer = EmbeddedWebViewer.__new__(EmbeddedWebViewer)
        viewer.hwnd = 123
        viewer._destroyed = False
        viewer._last_embedded_size = (0, 0)
        viewer._host_client_size = Mock(return_value=(800, 600))
        viewer.restore = Mock()
        return viewer

    def test_resize_offsets_decorations_without_cropping_page(self):
        viewer = self.viewer()
        api = Mock()
        api.SetWindowPos.return_value = True
        with patch("caselab_ui.embedded_webview2.os.name", "nt"), patch(
            "caselab_ui.embedded_webview2._embedding_user32", return_value=api
        ), patch("caselab_ui.native_content_bounds.chromium_content_insets", return_value=(7, 30, 7, 7)):
            viewer.resize()
            api.SetWindowPos.assert_called_once_with(123, None, -7, -30, 814, 637, ASYNC_MOVE_FLAGS)
            viewer.resize()
            self.assertEqual(api.SetWindowPos.call_count, 1)
            viewer.resize(force=True)
            self.assertEqual(api.SetWindowPos.call_count, 2)

    def test_failed_resize_not_cached(self):
        viewer = self.viewer()
        api = Mock()
        api.SetWindowPos.return_value = False
        with patch("caselab_ui.embedded_webview2.os.name", "nt"), patch(
            "caselab_ui.embedded_webview2._embedding_user32", return_value=api
        ), patch("caselab_ui.native_content_bounds.chromium_content_insets", return_value=None):
            viewer.resize()
            self.assertEqual(viewer._last_embedded_size, (0, 0))

    def test_unknown_new_window_does_not_inherit_old_crop(self):
        viewer = self.viewer()
        viewer._content_insets_hwnd = 456
        viewer._last_content_insets = (7, 30, 7, 7)
        api = Mock()
        with patch("caselab_ui.embedded_webview2.os.name", "nt"), patch(
            "caselab_ui.embedded_webview2._embedding_user32", return_value=api
        ), patch("caselab_ui.native_content_bounds.chromium_content_insets", return_value=None):
            viewer.resize()
            api.SetWindowPos.assert_called_once_with(123, None, 0, 0, 800, 600, ASYNC_MOVE_FLAGS)

    def test_late_measurement_after_async_embed_hides_title_bar(self):
        """R9.12E: pierwszy pomiar zaraz po asynchronicznym _embed() bywa pusty."""
        viewer = self.viewer()
        api = Mock()
        api.SetWindowPos.return_value = True
        measurements = iter([None, (7, 30, 7, 7)])
        with patch("caselab_ui.embedded_webview2.os.name", "nt"), patch(
            "caselab_ui.embedded_webview2._embedding_user32", return_value=api
        ), patch("caselab_ui.native_content_bounds.chromium_content_insets",
                 side_effect=lambda hwnd: next(measurements)):
            viewer.resize(force=True)
            viewer._settle_insets()
        self.assertEqual(api.SetWindowPos.call_args_list[-1].args,
                         (123, None, -7, -30, 814, 637, ASYNC_MOVE_FLAGS))
        self.assertEqual(viewer._content_insets_hwnd, 123)

    def test_embed_paths_schedule_inset_settle(self):
        import inspect
        src = inspect.getsource(EmbeddedWebViewer._adopt_or_embed)
        self.assertIn("_schedule_inset_settle()", src)
        recover = inspect.getsource(EmbeddedWebViewer._recover_visual_surface)
        self.assertIn("_schedule_inset_settle()", recover)

    def test_schedule_inset_settle_uses_tk_after(self):
        viewer = self.viewer()
        viewer.app = Mock()
        viewer._schedule_inset_settle()
        delays = [c.args[0] for c in viewer.app.after.call_args_list]
        self.assertEqual(delays, list(EmbeddedWebViewer.INSET_SETTLE_DELAYS_MS))


if __name__ == "__main__":
    unittest.main(verbosity=2)
