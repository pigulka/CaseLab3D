"""R1.7.14 Safety-Net: kontrakt restore_project_snapshot w TransactionManager.

Test zamraza obecną semantykę wywołania:

    app.restore_project_snapshot(snapshot_before)

podczas ROLLBACK.

Obecny kontrakt:
- błąd operacji powoduje dokładnie jedno przywrócenie snapshotu początkowego,
- udany COMMIT (changed i no-change) nie wywołuje restore,
- jeżeli samo restore zgłosi wyjątek, pierwotny wyjątek operacji nadal jest
  propagowany, rekord pozostaje statusem ``ROLLBACK``, a informacja o błędzie
  przywracania jest dopisana do pola ``error``.

Test nie uruchamia Tkintera, pełnego CaseLabApp, OpenSCAD, operacji plikowych
ani procesów zewnętrznych.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any, Callable


# Pozwala uruchomić test zarówno przez:
#   python -m unittest tools.test_r1_transaction_restore_snapshot_contract
# jak i bezpośrednio:
#   python tools/test_r1_transaction_restore_snapshot_contract.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.transaction_layer import TransactionManager


class OriginalOperationError(RuntimeError):
    """Kontrolowany pierwotny wyjątek operacji."""


class RestoreSnapshotError(RuntimeError):
    """Kontrolowany wyjątek zgłaszany przez restore_project_snapshot()."""


class FakeTransactionApp:
    """Minimalny adapter wymagany przez TransactionManager.

    ``make_project_snapshot()`` zwraca kontrolowaną sekwencję obiektów.
    ``restore_project_snapshot()`` rejestruje dokładny obiekt snapshotu
    i opcjonalnie zgłasza kontrolowany błąd przywracania.
    """

    def __init__(
        self,
        snapshots: list[Any],
        *,
        restore_error: Exception | None = None,
    ) -> None:
        self._snapshots = list(snapshots)
        self._snapshot_index = 0

        self.undo_stack: list[Any] = []
        self.redo_stack: list[Any] = ["redo_before"]

        self.restore_error = restore_error

        self.restore_calls: list[Any] = []
        self.push_undo_calls: list[tuple[Any, str]] = []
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

        if self.restore_error is not None:
            raise self.restore_error

    def push_undo_snapshot(self, snapshot: Any, label: str) -> None:
        self.call_order.append("push_undo")
        self.push_undo_calls.append((snapshot, label))

        self.undo_stack.append(
            {
                "snapshot": snapshot,
                "label": label,
            }
        )
        self.redo_stack.clear()


class TransactionRestoreSnapshotContractTests(unittest.TestCase):
    """R1.7.14 — Safety-Net kontraktu restore_project_snapshot()."""

    SOURCE = "R1.7.14-safety-net"

    def setUp(self) -> None:
        self.manager = TransactionManager()

    def _execute(
        self,
        app: FakeTransactionApp,
        operation: Callable[[], Any],
        *,
        label: str = "R1.7.14 test transaction",
    ) -> Any:
        return self.manager.execute(
            app,
            label,
            operation,
            source=self.SOURCE,
        )

    def test_operation_error_rolls_back_exact_before_snapshot_and_reraises_original_error(
        self,
    ) -> None:
        """ROLLBACK dostaje dokładnie snapshot BEFORE i propaguje błąd operacji."""
        before_snapshot = {
            "value": 10,
            "state": ["before"],
        }

        app = FakeTransactionApp([before_snapshot])
        original_error = OriginalOperationError("operation failed")

        def operation() -> None:
            app.call_order.append("operation")
            raise original_error

        with self.assertRaises(OriginalOperationError) as raised:
            self._execute(app, operation)

        # Na zewnątrz wychodzi dokładnie pierwotny obiekt wyjątku.
        self.assertIs(raised.exception, original_error)

        # Przy błędzie operacji snapshot AFTER nie jest wykonywany.
        self.assertEqual(
            app.call_order,
            ["snapshot", "operation", "restore"],
        )

        self.assertEqual(len(app.restore_calls), 1)
        self.assertIs(
            app.restore_calls[0],
            before_snapshot,
            "restore_project_snapshot() musi dostać dokładnie "
            "snapshot początkowy.",
        )

        self.assertEqual(app.push_undo_calls, [])

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertFalse(record["changed"])
        self.assertEqual(record["error_type"], "OriginalOperationError")
        self.assertEqual(record["error"], "operation failed")

    def test_successful_commit_never_calls_restore_for_changed_or_no_change(
        self,
    ) -> None:
        """Ani changed COMMIT, ani no-change COMMIT nie wywołują restore."""
        cases = (
            (
                "changed",
                {"value": 0},
                {"value": 1},
                True,
                1,
            ),
            (
                "no-change",
                {"value": 0, "nested": {"enabled": True}},
                {"nested": {"enabled": True}, "value": 0},
                False,
                0,
            ),
        )

        for (
            case_name,
            before_snapshot,
            after_snapshot,
            expected_changed,
            expected_push_count,
        ) in cases:
            with self.subTest(case=case_name):
                manager = TransactionManager()
                app = FakeTransactionApp(
                    [before_snapshot, after_snapshot]
                )

                def operation() -> str:
                    app.call_order.append("operation")
                    return f"{case_name}-result"

                result = manager.execute(
                    app,
                    f"R1.7.14 {case_name}",
                    operation,
                    source=self.SOURCE,
                )

                self.assertEqual(result, f"{case_name}-result")
                self.assertEqual(
                    app.restore_calls,
                    [],
                    "Udany COMMIT nie może wywoływać "
                    "restore_project_snapshot().",
                )

                self.assertEqual(
                    len(app.push_undo_calls),
                    expected_push_count,
                )

                record = manager.history()[-1]
                self.assertEqual(record["status"], "COMMIT")
                self.assertEqual(
                    record["changed"],
                    expected_changed,
                )

    def test_restore_error_does_not_mask_original_operation_error(
        self,
    ) -> None:
        """Błąd restore jest zapisany w rekordzie, ale nie przesłania operacji."""
        before_snapshot = {
            "value": 123,
            "mode": "before",
        }

        original_error = OriginalOperationError(
            "primary operation failure"
        )
        restore_error = RestoreSnapshotError(
            "restore snapshot failed"
        )

        app = FakeTransactionApp(
            [before_snapshot],
            restore_error=restore_error,
        )

        def operation() -> None:
            app.call_order.append("operation")
            raise original_error

        with self.assertRaises(OriginalOperationError) as raised:
            self._execute(app, operation)

        # Najważniejszy kontrakt: wyjątek rollbacku nie zastępuje
        # pierwotnego wyjątku operacji.
        self.assertIs(raised.exception, original_error)
        self.assertNotIsInstance(
            raised.exception,
            RestoreSnapshotError,
        )

        self.assertEqual(
            app.call_order,
            ["snapshot", "operation", "restore"],
        )

        self.assertEqual(len(app.restore_calls), 1)
        self.assertIs(app.restore_calls[0], before_snapshot)

        record = self.manager.history()[-1]

        # Obecna semantyka TransactionManager używa statusu ROLLBACK także
        # wtedy, gdy samo przywrócenie snapshotu zgłosiło błąd.
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertFalse(record["changed"])

        # error_type nadal opisuje pierwotny błąd operacji.
        self.assertEqual(
            record["error_type"],
            "OriginalOperationError",
        )

        # Pole error zawiera oba błędy: najpierw pierwotny, potem informację
        # diagnostyczną o nieudanym rollbacku.
        self.assertIn(
            "primary operation failure",
            record["error"],
        )
        self.assertIn(
            "błąd rollbacku",
            record["error"],
        )
        self.assertIn(
            "RestoreSnapshotError",
            record["error"],
        )
        self.assertIn(
            "restore snapshot failed",
            record["error"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
