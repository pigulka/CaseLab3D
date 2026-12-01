import logging
import unittest
from typing import Any, Callable, Dict, List, Tuple

from caselab_core.reactive_events import ReactiveUiStats
from caselab_ui.reactive_bridge import ReactiveUiBridge


class FakeEventBus:
    """Atrapa szyny zdarzeń do testowania subskrypcji i emisji."""

    def __init__(self):
        self.subscriptions: Dict[str, List[Callable]] = {}

    def subscribe(self, event_name: str, callback: Callable, weak: bool = False):
        if event_name not in self.subscriptions:
            self.subscriptions[event_name] = []
        self.subscriptions[event_name].append(callback)
        return callback

    def emit(self, event_name: str, *args, **kwargs):
        if event_name in self.subscriptions:
            for cb in self.subscriptions[event_name]:
                cb(*args, **kwargs)


class FakeUI:
    """Fake UI rejestrujący wywołania metod widoków."""

    def __init__(self):
        self.calls: List[Tuple[str, Tuple[Any, ...]]] = []

    def schedule_preview_refresh(self, *args):
        self.calls.append(("schedule_preview_refresh", args))

    def update_status(self, *args):
        self.calls.append(("update_status", args))


class ReactiveUiBridgeContractTests(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)

    def tearDown(self):
        logging.disable(logging.NOTSET)

    def test_bridge_creation_registers_subscriptions_without_triggering_ui(self):
        bus = FakeEventBus()
        ui = FakeUI()

        bridge = ReactiveUiBridge(bus, ui)

        self.assertIsNotNone(bridge)
        self.assertEqual(
            0,
            len(ui.calls),
            "Utworzenie bridge'a nie powinno wywoływać akcji UI samo z siebie.",
        )
        self.assertGreater(
            len(bus.subscriptions),
            0,
            "Bridge powinien zarejestrować subskrypcje w szynie zdarzeń.",
        )

    def test_reactive_ui_stats_dataclass_contract(self):
        stats = ReactiveUiStats()
        self.assertTrue(hasattr(stats, "__dataclass_fields__"))

    def test_standalone_event_bus_works_without_bridge(self):
        bus = FakeEventBus()
        received = []

        bus.subscribe("core.event", lambda data: received.append(data))
        bus.emit("core.event", "payload_123")

        self.assertEqual(["payload_123"], received)


if __name__ == "__main__":
    unittest.main()