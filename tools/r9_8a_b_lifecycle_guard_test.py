from __future__ import annotations

import gc
import weakref

from caselab_app.ui_state_manager import UIStateManager
from caselab_core.event_bus import EventBus
from caselab_ui.preview.preview_orchestrator import PreviewOrchestrator
from caselab_ui.project_event_bridge import ProjectEventBridge


class _WeakrefableApp:
    pass


class _FailOnceAfterIdleApp:
    """Minimalny fake CaseLabApp dla regresji R9.8B."""

    def __init__(self) -> None:
        self.calls = 0
        self.idle_callbacks: list[object] = []
        self._last_geometry_validation_cache: dict[str, object] = {}

    def after_idle(self, callback):
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("synthetic after_idle failure")
        self.idle_callbacks.append(callback)
        return f"idle-{self.calls}"


def test_preview_orchestrator_does_not_keep_app_alive() -> None:
    state = UIStateManager()
    app = _WeakrefableApp()
    app_ref = weakref.ref(app)

    orchestrator = state.get_preview_orchestrator(app, PreviewOrchestrator)
    assert orchestrator.app is app

    del app
    gc.collect()

    assert app_ref() is None
    assert orchestrator.app is None
    assert len(state._preview_orchestrators) == 0


def test_ui_state_manager_release_is_idempotent_and_clears_runtime_state() -> None:
    state = UIStateManager()
    app = _WeakrefableApp()

    class _Orchestrator:
        pass

    state._preview_orchestrators[app] = _Orchestrator()
    state._preview_render_contexts[app] = object()
    state.capture_webgl_payload(app, {})
    state.register_webgl_sync_handler(app, lambda **_: True)

    state.release(app)
    state.release(app)

    assert state.get_preview_render_context(app) is None
    assert state.get_preview_webgl_state(app) is None
    assert state.invoke_webgl_sync(app) is False
    assert len(state._preview_orchestrators) == 0
    assert len(state._preview_render_contexts) == 0
    assert len(state._preview_webgl_states) == 0
    assert len(state._webgl_sync_handlers) == 0


def test_schedule_failure_does_not_permanently_block_bridge() -> None:
    bus = EventBus()
    app = _FailOnceAfterIdleApp()
    bridge = ProjectEventBridge(bus, app)

    try:
        # Pierwszy scheduling zawodzi. EventBus izoluje wyjątek callbacku,
        # natomiast bridge musi przywrócić możliwość następnej próby.
        bus.publish(
            ProjectEventBridge.TOPIC,
            {
                "collection": "holes",
                "operation": "add",
                "revision_after": 1,
            },
            source="R9.8B-test",
        )

        assert bridge.stats.received == 1
        assert bridge._scheduled is False
        assert app.calls == 1
        assert app.idle_callbacks == []
        assert bus.stats()["error_count"] == 1

        # Drugie zdarzenie musi ponowić scheduling. W R9.7M było blokowane
        # przez pozostawione po pierwszym wyjątku ``_scheduled = True``.
        bus.publish(
            ProjectEventBridge.TOPIC,
            {
                "collection": "holes",
                "operation": "move",
                "revision_after": 2,
            },
            source="R9.8B-test",
        )

        assert bridge.stats.received == 2
        assert app.calls == 2
        assert len(app.idle_callbacks) == 1
        assert bridge._scheduled is True

        callback = app.idle_callbacks.pop(0)
        callback()

        assert bridge._scheduled is False
        assert bridge.stats.flushes == 1
    finally:
        bridge.close()
