from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from caselab_core.event_bus import EventBus
from caselab_core.facade import ProjectCoreFacade
from caselab_core.project_controller import ProjectController
from caselab_core.scad_service import ScadService
from caselab_ui.project_event_bridge import ProjectEventBridge
from caselab_ui.reactive_bridge import ReactiveUiBridge


ROOT = Path(__file__).resolve().parents[1]


class _FakeScheduler:
    def __init__(self) -> None:
        self.requests: list[str] = []
        self.flushes: list[str] = []

    def request(self, *, reason: str):
        self.requests.append(str(reason))
        return len(self.requests)

    def flush(self, *, reason: str):
        self.flushes.append(str(reason))
        return len(self.flushes)


class _FakeStatusVar:
    def __init__(self) -> None:
        self.values: list[str] = []

    def set(self, value: str) -> None:
        self.values.append(str(value))


class _FakeApp:
    def __init__(self) -> None:
        self.idle_callbacks: list[object] = []
        self.preview_reasons: list[str] = []
        self.hole_refreshes = 0
        self.text_refreshes = 0
        self.status_updates = 0
        self.top_status_hint_var = _FakeStatusVar()
        self._last_geometry_validation_cache = {}

    def after_idle(self, callback):
        self.idle_callbacks.append(callback)
        return f"idle-{len(self.idle_callbacks)}"

    def request_preview_refresh(self, *, reason: str):
        self.preview_reasons.append(str(reason))

    def refresh_holes_tree(self):
        self.hole_refreshes += 1

    def refresh_texts_tree(self):
        self.text_refreshes += 1

    def update_top_status_bar(self):
        self.status_updates += 1


def _controller() -> ProjectController:
    # Walidatory nie są używane przez kontrakt R4.1; przekazujemy neutralne stuby.
    noop_validator = object()
    return ProjectController(
        core=ProjectCoreFacade(),
        scad_service=ScadService(generator=lambda params, mode: "// noop"),
        project_validation=noop_validator,
        assembly_validation=noop_validator,
        geometry_validation=noop_validator,
        event_bus=EventBus(),
    )


def _fixed_hole(identifier: str, x: float) -> dict[str, object]:
    return {
        "_core_id": identifier,
        "name": identifier,
        "wall": "front",
        "type": "circle",
        "x": float(x),
        "y": 0.0,
        "z": 10.0,
        "w": 4.0,
        "h": 4.0,
    }


class R41ControllerStateContractTests(unittest.TestCase):
    def test_headless_bridges_import_and_instantiate_without_tkinter(self) -> None:
        """Mosty stanu muszą działać bez inicjalizacji Tk/Tcl ani DISPLAY."""
        code = r'''
import json, sys
from caselab_core.event_bus import EventBus
from caselab_ui.project_event_bridge import ProjectEventBridge
from caselab_ui.reactive_bridge import ReactiveUiBridge

class App:
    def after_idle(self, callback): self.callback = callback
class Scheduler:
    def request(self, *, reason): return reason
    def flush(self, *, reason): return reason

bus = EventBus()
app = App()
project_bridge = ProjectEventBridge(bus, app)
reactive_bridge = ReactiveUiBridge(bus, Scheduler())
tk = sys.modules.get("tkinter")
print(json.dumps({
    "tkinter_loaded": tk is not None,
    "tk_default_root_is_none": (getattr(tk, "_default_root", None) is None) if tk is not None else True,
    "project_bridge": type(project_bridge).__name__,
    "reactive_bridge": type(reactive_bridge).__name__,
}))
project_bridge.close()
reactive_bridge.close()
'''
        completed = subprocess.run(
            [sys.executable, "-S", "-c", code],
            cwd=str(ROOT),
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
        # Import pakietu caselab_ui może załadować moduł tkinter przez __init__,
        # ale kontrakt headless zabrania utworzenia root/Tcl loop.
        self.assertTrue(payload["tk_default_root_is_none"])
        self.assertEqual(payload["project_bridge"], "ProjectEventBridge")
        self.assertEqual(payload["reactive_bridge"], "ReactiveUiBridge")

    def test_single_model_mutation_emits_exactly_one_coherent_notification(self) -> None:
        controller = _controller()
        seen = []
        token = controller.events.subscribe("project.model.changed", seen.append, weak=False)
        try:
            result = controller.add_model_items(
                "holes", [_fixed_hole("hole-a", 1.0)], source="R4.1-test"
            )
        finally:
            controller.events.unsubscribe(token)

        self.assertTrue(result.changed)
        self.assertEqual(result.revision_before, 0)
        self.assertEqual(result.revision_after, 1)
        self.assertEqual(len(seen), 1)
        event = seen[0]
        self.assertEqual(event.topic, "project.model.changed")
        self.assertEqual(event.payload["collection"], "holes")
        self.assertEqual(event.payload["operation"], "add")
        self.assertEqual(event.payload["revision_after"], 1)

    def test_project_event_bridge_coalesces_burst_without_feedback_loop(self) -> None:
        controller = _controller()
        app = _FakeApp()
        bridge = ProjectEventBridge(controller.events, app)
        try:
            controller.add_model_items("holes", [_fixed_hole("hole-a", 1.0)], source="R4.1-test")
            controller.add_model_items("holes", [_fixed_hole("hole-b", 2.0)], source="R4.1-test")

            # Dwie mutacje domeny planują dokładnie jeden flush UI.
            self.assertEqual(len(app.idle_callbacks), 1)
            self.assertEqual(bridge.stats.received, 2)
            self.assertEqual(bridge.stats.flushes, 0)
            self.assertEqual(app.preview_reasons, [])

            app.idle_callbacks.pop(0)()

            self.assertEqual(bridge.stats.flushes, 1)
            self.assertEqual(app.hole_refreshes, 1)
            self.assertEqual(app.status_updates, 1)
            self.assertEqual(app.preview_reasons, ["model:holes"])
            self.assertEqual(bridge.stats.preview_requests, 1)
            # Flush widoku nie publikuje ponownie zmian modelu.
            model_events = [e for e in controller.events.history() if e.topic == "project.model.changed"]
            self.assertEqual(len(model_events), 2)
            self.assertEqual(len(app.idle_callbacks), 0)
        finally:
            bridge.close()

    def test_bridge_close_unsubscribes_and_prevents_handler_leak(self) -> None:
        bus = EventBus()
        app = _FakeApp()
        bridge = ProjectEventBridge(bus, app)
        self.assertEqual(bus.stats()["subscriptions"].get(ProjectEventBridge.TOPIC), 1)

        bridge.close()
        bridge.close()  # idempotentny teardown

        self.assertNotIn(ProjectEventBridge.TOPIC, bus.stats()["subscriptions"])
        bus.publish(
            ProjectEventBridge.TOPIC,
            {"collection": "holes", "operation": "add", "revision_after": 1},
            source="R4.1-test",
        )
        self.assertEqual(app.idle_callbacks, [])
        self.assertEqual(bridge.stats.received, 0)

    def test_controller_and_reactive_notification_sequence_is_deterministic(self) -> None:
        def run_sequence():
            controller = _controller()
            scheduler = _FakeScheduler()
            reactive = ReactiveUiBridge(controller.events, scheduler)
            # Łączymy formalny event parametrów z tym samym EventBus, bez GUI.
            try:
                controller.add_model_items(
                    "holes",
                    [_fixed_hole("hole-a", 1.0), _fixed_hole("hole-b", 2.0)],
                    source="R4.1-test",
                )
                controller.move_model_item("holes", 0, x=7.5, source="R4.1-test")
                controller.reorder_model_item("holes", 0, 1, source="R4.1-test")
                reactive.publish_param_changed("wall", 2.4, source="R4.1-test")
                reactive.publish_holes_changed("sequence_done", 2, source="R4.1-test")
                snapshot = controller.core.snapshot().to_json()
                event_trace = [
                    (event.topic, dict(event.payload))
                    for event in controller.events.history()
                    if event.topic in {
                        "project.model.changed",
                        ReactiveUiBridge.PARAM_CHANGED,
                        ReactiveUiBridge.HOLES_CHANGED,
                        ReactiveUiBridge.PREVIEW_REQUEST,
                    }
                ]
                return snapshot, event_trace, list(scheduler.requests), reactive.snapshot()
            finally:
                reactive.close()

        first = run_sequence()
        second = run_sequence()
        self.assertEqual(first, second)

        snapshot, _events, reasons, stats = first
        self.assertEqual(
            snapshot["holes"],
            [
                _fixed_hole("hole-b", 2.0),
                _fixed_hole("hole-a", 7.5),
            ],
        )
        self.assertEqual(reasons, ["param:wall", "holes:sequence_done"])
        self.assertEqual(stats["param_changes"], 1)
        self.assertEqual(stats["holes_changes"], 1)
        self.assertEqual(stats["preview_requests"], 2)


if __name__ == "__main__":
    unittest.main()
