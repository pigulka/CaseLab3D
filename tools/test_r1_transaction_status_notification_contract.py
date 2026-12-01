"""R1.6.1 Safety-Net: kontrakt powiadomienia statusu Undo/Redo w TransactionManager.

Test zamraza obecne zachowanie ``TransactionManager.execute()`` wobec
``app.update_undo_status_bar()`` bez uruchamiania Tkintera, pełnego CaseLabApp,
OpenSCAD ani procesów zewnętrznych.

Ważne: ``FakeTransactionApp.push_undo_snapshot()`` celowo NIE wywołuje
``update_undo_status_bar()``. Dzięki temu licznik powiadomień mierzy wyłącznie
odpowiedzialność samego ``TransactionManager``.
"""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path
from typing import Any, Callable


# Pozwala uruchomić test zarówno przez:
#   python -m unittest tools.test_r1_transaction_status_notification_contract
# jak i bezpośrednio:
#   python tools/test_r1_transaction_status_notification_contract.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.transaction_layer import TransactionManager


class OriginalOperationError(RuntimeError):
    """Kontrolowany wyjątek operacji używany do testów rollbacku."""


class FakeTransactionApp:
    """Minimalny adapter legacy wymagany przez TransactionManager.

    Atrapa przechowuje prosty stan projektu oraz stosy Undo/Redo. Metoda
    ``push_undo_snapshot`` nie odświeża UI — to celowy warunek Safety-Netu.
    """

    def __init__(self, *, status_error: Exception | None = None) -> None:
        self.state: dict[str, Any] = {"value": 0}
        self.undo_stack: list[Any] = []
        self.redo_stack: list[Any] = ["existing-redo"]

        self.status_error = status_error
        self.status_update_attempts = 0
        self.restore_calls = 0
        self.push_undo_calls = 0
        self.call_order: list[str] = []

    def make_project_snapshot(self) -> dict[str, Any]:
        self.call_order.append("snapshot")
        return copy.deepcopy(self.state)

    def restore_project_snapshot(self, snapshot: Any) -> None:
        self.call_order.append("restore")
        self.restore_calls += 1
        self.state = copy.deepcopy(snapshot)

    def push_undo_snapshot(self, snapshot: Any, label: str) -> None:
        self.call_order.append("push_undo")
        self.push_undo_calls += 1
        self.undo_stack.append(
            {
                "snapshot": copy.deepcopy(snapshot),
                "label": str(label),
            }
        )
        # R1.6.1: celowo BRAK update_undo_status_bar().

    def update_undo_status_bar(self) -> None:
        self.call_order.append("status")
        self.status_update_attempts += 1
        if self.status_error is not None:
            raise self.status_error


class StatuslessTransactionApp:
    """Adapter z pełnym snapshot API, ale bez metody statusu UI."""

    def __init__(self) -> None:
        self.state: dict[str, Any] = {"value": 0}
        self.undo_stack: list[Any] = []
        self.redo_stack: list[Any] = []
        self.restore_calls = 0
        self.push_undo_calls = 0

    def make_project_snapshot(self) -> dict[str, Any]:
        return copy.deepcopy(self.state)

    def restore_project_snapshot(self, snapshot: Any) -> None:
        self.restore_calls += 1
        self.state = copy.deepcopy(snapshot)

    def push_undo_snapshot(self, snapshot: Any, label: str) -> None:
        self.push_undo_calls += 1
        self.undo_stack.append(
            {
                "snapshot": copy.deepcopy(snapshot),
                "label": str(label),
            }
        )


class TransactionStatusNotificationContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = TransactionManager()

    def _execute(
        self,
        app: Any,
        operation: Callable[[], Any],
        *,
        label: str = "R1.6.1 test transaction",
    ) -> Any:
        return self.manager.execute(
            app,
            label,
            operation,
            source="R1.6.1-safety-net",
        )

    def test_changed_commit_updates_undo_status_exactly_once(self) -> None:
        app = FakeTransactionApp()

        def operation() -> str:
            app.state["value"] = 1
            return "changed-result"

        result = self._execute(app, operation)

        self.assertEqual(result, "changed-result")
        self.assertEqual(app.status_update_attempts, 1)
        self.assertEqual(app.push_undo_calls, 1)
        self.assertEqual(len(app.undo_stack), 1)
        self.assertEqual(app.undo_stack[0]["snapshot"], {"value": 0})

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])

    def test_no_change_commit_still_updates_undo_status_once(self) -> None:
        app = FakeTransactionApp()
        redo_before = copy.deepcopy(app.redo_stack)

        result = self._execute(app, lambda: "unchanged-result")

        self.assertEqual(result, "unchanged-result")
        self.assertEqual(app.status_update_attempts, 1)
        self.assertEqual(app.push_undo_calls, 0)
        self.assertEqual(app.undo_stack, [])
        self.assertEqual(app.redo_stack, redo_before)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertFalse(record["changed"])

    def test_rollback_restores_snapshot_then_updates_undo_status(self) -> None:
        app = FakeTransactionApp()

        def operation() -> None:
            app.state["value"] = 99
            raise OriginalOperationError("operation failed")

        with self.assertRaisesRegex(OriginalOperationError, "operation failed"):
            self._execute(app, operation)

        self.assertEqual(app.state, {"value": 0})
        self.assertEqual(app.restore_calls, 1)
        self.assertEqual(app.status_update_attempts, 1)
        self.assertLess(app.call_order.index("restore"), app.call_order.index("status"))

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertFalse(record["changed"])
        self.assertEqual(record["error_type"], "OriginalOperationError")

    def test_status_ui_error_during_commit_does_not_lose_successful_commit(self) -> None:
        app = FakeTransactionApp(status_error=RuntimeError("status UI failed"))

        def operation() -> dict[str, str]:
            app.state["value"] = 7
            return {"result": "success"}

        result = self._execute(app, operation)

        self.assertEqual(result, {"result": "success"})
        self.assertEqual(app.state, {"value": 7})
        self.assertEqual(app.status_update_attempts, 1)
        self.assertEqual(app.push_undo_calls, 1)
        self.assertEqual(len(app.undo_stack), 1)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])

    def test_status_ui_error_during_rollback_does_not_replace_original_error(self) -> None:
        app = FakeTransactionApp(status_error=RuntimeError("status UI failed"))

        def operation() -> None:
            app.state["value"] = 123
            raise OriginalOperationError("primary operation error")

        with self.assertRaises(OriginalOperationError) as raised:
            self._execute(app, operation)

        self.assertEqual(str(raised.exception), "primary operation error")
        self.assertNotIsInstance(raised.exception, AttributeError)
        self.assertEqual(app.state, {"value": 0})
        self.assertEqual(app.restore_calls, 1)
        self.assertEqual(app.status_update_attempts, 1)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertEqual(record["error_type"], "OriginalOperationError")
        self.assertIn("primary operation error", record["error"])
        self.assertNotIn("status UI failed", record["error"])

    def test_statusless_headless_adapter_does_not_raise_attribute_error(self) -> None:
        app = StatuslessTransactionApp()

        def operation() -> str:
            app.state["value"] = 42
            return "headless-success"

        result = self._execute(app, operation)

        self.assertEqual(result, "headless-success")
        self.assertEqual(app.state, {"value": 42})
        self.assertEqual(app.push_undo_calls, 1)
        self.assertEqual(len(app.undo_stack), 1)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
