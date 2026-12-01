"""R1.7.11 Safety-Net: kontrakt push_undo_snapshot w TransactionManager.

Test zamraza obecną semantykę wywołania:

    app.push_undo_snapshot(snapshot_before, label)

dla changed COMMIT oraz zachowanie przy braku zmiany i przy wyjątku
zgłoszonym przez push_undo_snapshot().

Test nie uruchamia Tkintera, pełnego CaseLabApp, OpenSCAD, operacji plikowych
ani procesów zewnętrznych.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any, Callable


# Pozwala uruchomić test zarówno przez:
#   python -m unittest tools.test_r1_transaction_push_undo_contract
# jak i bezpośrednio:
#   python tools/test_r1_transaction_push_undo_contract.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.transaction_layer import TransactionManager


class PushUndoError(RuntimeError):
    """Kontrolowany wyjątek zgłaszany przez FakeTransactionApp."""


class FakeTransactionApp:
    """Minimalny adapter wymagany przez TransactionManager.

    ``make_project_snapshot()`` zwraca kontrolowaną sekwencję obiektów.
    ``push_undo_snapshot()`` rejestruje dokładne argumenty, bez kopiowania,
    dzięki czemu można sprawdzić tożsamość snapshotu początkowego.
    """

    def __init__(
        self,
        snapshots: list[Any],
        *,
        push_error: Exception | None = None,
    ) -> None:
        self._snapshots = list(snapshots)
        self._snapshot_index = 0

        self.undo_stack: list[Any] = []
        self.redo_stack: list[Any] = ["redo_before"]

        self.push_error = push_error

        self.push_undo_calls: list[tuple[Any, str]] = []
        self.restore_calls: list[Any] = []
        self.call_order: list[str] = []

    def make_project_snapshot(self) -> Any:
        self.call_order.append("snapshot")

        if self._snapshot_index >= len(self._snapshots):
            raise AssertionError(
                "TransactionManager wywołał make_project_snapshot() "
                "więcej razy niż przewiduje kontrakt testu."
            )

        snapshot = self._snapshots[self._snapshot_index]
        self._snapshot_index += 1
        return snapshot

    def restore_project_snapshot(self, snapshot: Any) -> None:
        self.call_order.append("restore")
        self.restore_calls.append(snapshot)

    def push_undo_snapshot(self, snapshot: Any, label: str) -> None:
        self.call_order.append("push_undo")

        # Rejestrujemy dokładnie obiekty przekazane przez TransactionManager.
        self.push_undo_calls.append((snapshot, label))

        if self.push_error is not None:
            raise self.push_error

        # Minimalna symulacja legacy stosu Undo.
        self.undo_stack.append(
            {
                "snapshot": snapshot,
                "label": label,
            }
        )

        # Udany nowy wpis Undo odcina dotychczasową gałąź Redo.
        self.redo_stack.clear()


class TransactionPushUndoContractTests(unittest.TestCase):
    """R1.7.11 — Safety-Net kontraktu push_undo_snapshot()."""

    SOURCE = "R1.7.11-safety-net"

    def setUp(self) -> None:
        self.manager = TransactionManager()

    def _execute(
        self,
        app: FakeTransactionApp,
        operation: Callable[[], Any],
        *,
        label: str,
    ) -> Any:
        return self.manager.execute(
            app,
            label,
            operation,
            source=self.SOURCE,
        )

    def test_changed_commit_pushes_exact_before_snapshot_and_label(self) -> None:
        """Changed COMMIT przekazuje dokładnie snapshot BEFORE oraz label."""
        before_snapshot = {
            "value": 10,
            "items": ["a", "b"],
        }
        after_snapshot = {
            "value": 11,
            "items": ["a", "b"],
        }
        label = "Move TFT window"

        app = FakeTransactionApp([before_snapshot, after_snapshot])

        def operation() -> str:
            app.call_order.append("operation")
            return "changed-result"

        result = self._execute(
            app,
            operation,
            label=label,
        )

        self.assertEqual(result, "changed-result")
        self.assertEqual(len(app.push_undo_calls), 1)

        pushed_snapshot, pushed_label = app.push_undo_calls[0]

        # Najważniejszy kontrakt R1.7.11:
        # Undo przechowuje dokładnie stan SPRZED operacji.
        self.assertIs(
            pushed_snapshot,
            before_snapshot,
            "push_undo_snapshot() musi dostać dokładnie snapshot początkowy.",
        )
        self.assertIsNot(pushed_snapshot, after_snapshot)
        self.assertEqual(pushed_label, label)

        self.assertEqual(
            app.call_order,
            ["snapshot", "operation", "snapshot", "push_undo"],
        )

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])

    def test_no_change_commit_does_not_call_push_undo_snapshot(self) -> None:
        """No-change COMMIT nie tworzy nowego wpisu Undo."""
        before_snapshot = {
            "value": 10,
            "settings": {"enabled": True},
        }

        # Inny obiekt, ale ta sama zawartość/hash.
        after_snapshot = {
            "settings": {"enabled": True},
            "value": 10,
        }

        app = FakeTransactionApp([before_snapshot, after_snapshot])

        def operation() -> str:
            app.call_order.append("operation")
            return "unchanged-result"

        result = self._execute(
            app,
            operation,
            label="No-op transaction",
        )

        self.assertEqual(result, "unchanged-result")
        self.assertEqual(app.push_undo_calls, [])
        self.assertEqual(app.undo_stack, [])

        self.assertEqual(
            app.call_order,
            ["snapshot", "operation", "snapshot"],
        )

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertFalse(record["changed"])

    def test_push_undo_exception_rolls_back_and_propagates_original_error(
        self,
    ) -> None:
        """Błąd push_undo_snapshot uruchamia rollback i jest propagowany."""
        before_snapshot = {
            "value": 100,
            "mode": "before",
        }
        after_snapshot = {
            "value": 200,
            "mode": "after",
        }

        push_error = PushUndoError("push undo failed")
        app = FakeTransactionApp(
            [before_snapshot, after_snapshot],
            push_error=push_error,
        )

        def operation() -> str:
            app.call_order.append("operation")
            return "changed-result"

        with self.assertRaises(PushUndoError) as raised:
            self._execute(
                app,
                operation,
                label="Changed transaction with failing Undo",
            )

        # TransactionManager ma przepuścić dokładnie pierwotny wyjątek
        # zgłoszony przez push_undo_snapshot().
        self.assertIs(raised.exception, push_error)

        self.assertEqual(len(app.push_undo_calls), 1)
        pushed_snapshot, pushed_label = app.push_undo_calls[0]

        self.assertIs(pushed_snapshot, before_snapshot)
        self.assertEqual(
            pushed_label,
            "Changed transaction with failing Undo",
        )

        # Błąd występuje już po snapshot AFTER, więc rollback musi użyć
        # snapshotu BEFORE przechwyconego przed operacją.
        self.assertEqual(len(app.restore_calls), 1)
        self.assertIs(
            app.restore_calls[0],
            before_snapshot,
            "Rollback po błędzie push_undo_snapshot() musi dostać "
            "snapshot początkowy.",
        )

        self.assertEqual(
            app.call_order,
            [
                "snapshot",
                "operation",
                "snapshot",
                "push_undo",
                "restore",
            ],
        )

        # Jeśli push zdążyłby dopisać wpis przed zgłoszeniem wyjątku,
        # TransactionManager i tak normalizuje stos do głębokości wejściowej.
        self.assertEqual(app.undo_stack, [])

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertFalse(record["changed"])
        self.assertEqual(record["error_type"], "PushUndoError")
        self.assertIn("push undo failed", record["error"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
