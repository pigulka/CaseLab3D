from __future__ import annotations

import unittest

from caselab_core.event_bus import EventBus
from caselab_runtime.workspace_lifecycle_shortcuts import _shutdown_ui_runtime
from caselab_ui.project_event_bridge import ProjectEventBridge


class _IdleApp:
    def __init__(self) -> None:
        self.cancelled: list[str] = []
        self._last_geometry_validation_cache: dict[str, object] = {}

    def after_idle(self, callback):
        self.callback = callback
        return "idle-1"

    def after_cancel(self, handle):
        self.cancelled.append(handle)


class _Closeable:
    def __init__(self) -> None:
        self.calls = 0

    def close(self) -> None:
        self.calls += 1


class _Scheduler:
    def __init__(self) -> None:
        self.calls = 0

    def cancel(self) -> None:
        self.calls += 1


class _StateManager:
    def __init__(self) -> None:
        self.released: list[object] = []

    def release(self, app) -> None:
        self.released.append(app)


class _RuntimeApp:
    def __init__(self) -> None:
        self.event_bus = EventBus()
        self.reactive_ui = _Closeable()
        self.project_event_bridge = _Closeable()
        self.preview_scheduler = _Scheduler()
        self.cancelled: list[str] = []
        self._architecture_event_token = self.event_bus.subscribe(
            "*", lambda event: None, weak=False
        )
        self._layout_save_after_id = "layout"
        self._mini_3d_after_id = "mini3d"
        self._desktop_web_sync_after_id = "webgl"
        self._desktop_web_sync_pending_force = True

    def after_cancel(self, handle) -> None:
        self.cancelled.append(handle)


class DeterministicTeardownTests(unittest.TestCase):
    def test_project_event_bridge_close_cancels_pending_idle_callback(self) -> None:
        bus = EventBus()
        app = _IdleApp()
        bridge = ProjectEventBridge(bus, app)

        bus.publish(
            ProjectEventBridge.TOPIC,
            {"collection": "holes", "operation": "add"},
            source="test",
        )
        bridge.close()

        self.assertEqual(app.cancelled, ["idle-1"])
        self.assertIsNone(bridge._idle_handle)
        self.assertNotIn(ProjectEventBridge.TOPIC, bus.stats()["subscriptions"])

    def test_shutdown_ui_runtime_is_idempotent_and_releases_every_owner(self) -> None:
        app = _RuntimeApp()
        state = _StateManager()

        _shutdown_ui_runtime(app, state)
        _shutdown_ui_runtime(app, state)

        self.assertEqual(app.reactive_ui.calls, 1)
        self.assertEqual(app.project_event_bridge.calls, 1)
        self.assertEqual(app.preview_scheduler.calls, 1)
        self.assertEqual(sorted(app.cancelled), ["layout", "mini3d", "webgl"])
        self.assertIsNone(app._architecture_event_token)
        self.assertIsNone(app._layout_save_after_id)
        self.assertIsNone(app._mini_3d_after_id)
        self.assertIsNone(app._desktop_web_sync_after_id)
        self.assertFalse(app._desktop_web_sync_pending_force)
        self.assertNotIn("*", app.event_bus.stats()["subscriptions"])
        self.assertEqual(state.released, [app])


if __name__ == "__main__":
    unittest.main()
