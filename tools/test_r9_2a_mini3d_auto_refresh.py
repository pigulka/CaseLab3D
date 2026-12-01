"""R9.2A — Mini3D auto-refresh contract (R9.0-002).

A normal UI parameter/position change must schedule the lightweight Mini3D
refresh directly, not only indirectly after the technical 2D preview redraw.
Heavy/exact OpenSCAD rendering is intentionally not requested here.
"""
from __future__ import annotations

import unittest

from caselab_runtime.preview_state_refresh import _impl_schedule_preview_update


class _Reactive:
    def __init__(self):
        self.calls = []

    def request_preview(self, **kwargs):
        self.calls.append(dict(kwargs))
        return "preview-token"


class _App:
    def __init__(self):
        self.reactive_ui = _Reactive()
        self.mini_calls = []
        self.web_calls = []
        self._preview_geometry_drag_in_progress = False
        self._panel_drag_entry_update_guard = False

    def schedule_mini_3d_refresh(self, delay=360):
        self.mini_calls.append(int(delay))
        return "mini-token"

    def schedule_desktop_web_sync(self, delay=420, force=False):
        self.web_calls.append((int(delay), bool(force)))
        return "web-token"


class R92AMini3DAutoRefreshTests(unittest.TestCase):
    def test_normal_ui_change_schedules_2d_and_lightweight_mini3d(self):
        app = _App()

        result = _impl_schedule_preview_update(app, delay=220, live=True)

        self.assertEqual(result, "preview-token")
        self.assertEqual(len(app.reactive_ui.calls), 1)
        self.assertEqual(len(app.mini_calls), 1)
        self.assertEqual(len(app.web_calls), 1)
        self.assertFalse(app.web_calls[0][1], "auto-refresh must not force exact/heavy rendering")

    def test_fast_parameter_change_uses_short_coalesced_mini3d_delay(self):
        app = _App()

        _impl_schedule_preview_update(app, delay=30, live=False)

        self.assertEqual(len(app.mini_calls), 1)
        self.assertEqual(len(app.web_calls), 1)
        self.assertLessEqual(app.mini_calls[0], 120)
        self.assertLessEqual(app.web_calls[0][0], 180)

    def test_geometry_drag_keeps_full_mini3d_refresh_suppressed(self):
        app = _App()
        app._preview_geometry_drag_in_progress = True

        result = _impl_schedule_preview_update(app, delay=16, live=False)

        self.assertIsNone(result)
        self.assertEqual(app.mini_calls, [])
        self.assertEqual(app.web_calls, [])
        self.assertEqual(app.reactive_ui.calls, [])


if __name__ == "__main__":
    unittest.main()
