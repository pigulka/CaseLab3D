"""R4.3 contracts for explicit UI event routing and UI runtime state."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class _Controller:
    def __init__(self):
        self.calls = []

    def run(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return "RESULT"


class _App:
    def __init__(self):
        self.controller = _Controller()

    def _get_test_controller(self):
        return self.controller


class R4EventDispatcherContractTests(unittest.TestCase):
    def test_dispatcher_preserves_provider_method_arguments_and_return_value(self):
        from caselab_app.ui_event_dispatcher import UIEventDispatcher

        app = _App()
        dispatcher = UIEventDispatcher()
        marker = object()
        result = dispatcher.dispatch(
            app,
            "_get_test_controller",
            "run",
            marker,
            7,
            enabled=True,
        )
        self.assertEqual(result, "RESULT")
        self.assertEqual(len(app.controller.calls), 1)
        args, kwargs = app.controller.calls[0]
        self.assertIs(args[0], marker)
        self.assertEqual(args[1], 7)
        self.assertEqual(kwargs, {"enabled": True})

    def test_ui_state_manager_owns_preview_orchestrator_cache(self):
        from caselab_app.ui_state_manager import UIStateManager

        class App:
            pass

        class Orchestrator:
            def __init__(self, app):
                self.app = app

        app = App()
        state = UIStateManager()
        first = state.get_preview_orchestrator(app, Orchestrator)
        second = state.get_preview_orchestrator(app, Orchestrator)

        self.assertIs(first, second)
        self.assertIs(first.app, app)
        self.assertFalse(hasattr(app, "_preview_orchestrator"))

    def test_ui_state_manager_reads_drag_guard_without_delegate_ownership(self):
        from caselab_app.ui_state_manager import UIStateManager

        class App:
            _preview_geometry_drag_in_progress = True

        self.assertTrue(UIStateManager().preview_geometry_drag_in_progress(App()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
