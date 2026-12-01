"""R1.7.8 Safety-Net: kontrakt snapshotów i detekcji zmian TransactionManager.

Test zamraza obecną semantykę:
- snapshot projektu jest pobierany przed wykonaniem operacji,
- po udanej operacji pobierany jest drugi snapshot do detekcji ``changed``,
- detekcja zmiany opiera się na hashu zawartości snapshotu, a nie na
  tożsamości obiektu,
- changed COMMIT tworzy jeden wpis Undo ze snapshotem POCZĄTKOWYM,
- no-change COMMIT nie tworzy wpisu Undo,
- ROLLBACK przywraca dokładnie snapshot przechwycony przed operacją.

Uwaga: bieżący kontrakt Undo przekazuje do ``push_undo_snapshot()`` snapshot
sprzed operacji. Snapshot końcowy służy do porównania/hashowania i ustalenia
flagi ``changed``.

Test nie uruchamia Tkintera, pełnego CaseLabApp, OpenSCAD, operacji plikowych
ani procesów zewnętrznych.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any, Callable


# Pozwala uruchomić test zarówno przez:
#   python -m unittest tools.test_r1_transaction_snapshot_contract
# jak i bezpośrednio:
#   python tools/test_r1_transaction_snapshot_contract.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.transaction_layer import TransactionManager


class OriginalOperationError(RuntimeError):
    """Kontrolowany wyjątek operacji używany do testu rollbacku."""


class FakeTransactionApp:
    """Minimalny adapter z kontrolowaną sekwencją snapshotów.

    ``snapshots`` jest sekwencją obiektów zwracanych kolejno przez
    ``make_project_snapshot()``. Obiekty są zwracane bez kopiowania, aby test
    mógł zweryfikować dokładną tożsamość snapshotu przekazanego do
    ``push_undo_snapshot()`` i ``restore_project_snapshot()``.
    """

    def __init__(self, snapshots: list[Any]) -> None:
        self._snapshots = list(snapshots)
        self.snapshot_calls = 0

        # Minimalny stan wymagany przez warstwę transakcji i port historii.
        self.undo_stack: list[Any] = []
        self.redo_stack: list[Any] = ["redo_before"]

        self.restore_calls: list[Any] = []
        self.push_undo_calls: list[tuple[Any, str]] = []
        self.call_order: list[str] = []

    def make_project_snapshot(self) -> Any:
        self.call_order.append("snapshot")
        self.snapshot_calls += 1

        index = self.snapshot_calls - 1
        if index >= len(self._snapshots):
            raise AssertionError(
                "TransactionManager wywołał make_project_snapshot() "
                "więcej razy niż przewiduje kontrakt testu."
            )

        return self._snapshots[index]

    def restore_project_snapshot(self, snapshot: Any) -> None:
        self.call_order.append("restore")
        self.restore_calls.append(snapshot)

    def push_undo_snapshot(self, snapshot: Any, label: str) -> None:
        self.call_order.append("push_undo")
        self.push_undo_calls.append((snapshot, str(label)))

        # Minimalna symulacja legacy Undo.
        self.undo_stack.append(
            {
                "snapshot": snapshot,
                "label": str(label),
            }
        )

        # Utworzenie nowej gałęzi Undo odcina Redo.
        self.redo_stack.clear()


class TransactionSnapshotContractTests(unittest.TestCase):
    """R1.7.8 — Safety-Net snapshot/hash/changed dla TransactionManager."""

    DEFAULT_LABEL = "R1.7.8 test transaction"
    SOURCE = "R1.7.8-safety-net"

    def setUp(self) -> None:
        self.manager = TransactionManager()

    def _execute(
        self,
        app: FakeTransactionApp,
        operation: Callable[[], Any],
        *,
        label: str = DEFAULT_LABEL,
    ) -> Any:
        return self.manager.execute(
            app,
            label,
            operation,
            source=self.SOURCE,
        )

    def test_changed_commit_detects_different_snapshot_hash_and_pushes_before_snapshot(
        self,
    ) -> None:
        """Różna zawartość snapshotów daje changed=True i jeden wpis Undo."""
        before_snapshot = {
            "value": 0,
            "nested": {
                "enabled": True,
                "items": [1, 2, 3],
            },
        }
        after_snapshot = {
            "value": 1,
            "nested": {
                "enabled": True,
                "items": [1, 2, 3],
            },
        }

        app = FakeTransactionApp([before_snapshot, after_snapshot])

        operation_seen_snapshot_calls: list[int] = []

        def operation() -> str:
            # Snapshot "before" musi istnieć jeszcze przed wejściem w operację.
            operation_seen_snapshot_calls.append(app.snapshot_calls)
            app.call_order.append("operation")
            return "changed-result"

        result = self._execute(app, operation)

        self.assertEqual(result, "changed-result")
        self.assertEqual(operation_seen_snapshot_calls, [1])
        self.assertEqual(app.snapshot_calls, 2)

        # Kolejność: before snapshot -> operation -> after snapshot -> Undo push.
        self.assertEqual(
            app.call_order,
            ["snapshot", "operation", "snapshot", "push_undo"],
        )

        self.assertEqual(len(app.push_undo_calls), 1)
        pushed_snapshot, pushed_label = app.push_undo_calls[0]

        # Aktualny kontrakt Undo przechowuje stan SPRZED operacji.
        self.assertIs(pushed_snapshot, before_snapshot)
        self.assertIsNot(pushed_snapshot, after_snapshot)
        self.assertEqual(pushed_label, self.DEFAULT_LABEL)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])

    def test_no_change_commit_uses_snapshot_content_hash_not_object_identity(
        self,
    ) -> None:
        """Równa zawartość dwóch różnych obiektów daje changed=False."""
        before_snapshot = {
            "dimensions": {"width": 100, "height": 60},
            "features": ["usb", "tft"],
        }

        # Celowo jest to INNY obiekt oraz inna kolejność kluczy.
        # Hash snapshotu powinien być stabilny dzięki sortowaniu kluczy.
        after_snapshot = {
            "features": ["usb", "tft"],
            "dimensions": {"height": 60, "width": 100},
        }

        self.assertIsNot(before_snapshot, after_snapshot)
        self.assertEqual(before_snapshot, after_snapshot)

        app = FakeTransactionApp([before_snapshot, after_snapshot])

        def operation() -> str:
            app.call_order.append("operation")
            return "unchanged-result"

        result = self._execute(app, operation)

        self.assertEqual(result, "unchanged-result")
        self.assertEqual(app.snapshot_calls, 2)
        self.assertEqual(
            app.call_order,
            ["snapshot", "operation", "snapshot"],
        )

        # Brak zmiany = brak kanonicznego wpisu Undo.
        self.assertEqual(app.push_undo_calls, [])
        self.assertEqual(app.undo_stack, [])

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertFalse(record["changed"])

    def test_rollback_restores_exact_before_snapshot_object(self) -> None:
        """Wyjątek przywraca dokładnie snapshot przechwycony przed operacją."""
        before_snapshot = {
            "value": 0,
            "state": ["original"],
        }

        app = FakeTransactionApp([before_snapshot])
        original_error = OriginalOperationError("primary operation failure")

        def operation() -> None:
            app.call_order.append("operation")
            raise original_error

        with self.assertRaises(OriginalOperationError) as raised:
            self._execute(app, operation)

        self.assertIs(raised.exception, original_error)

        # Przy wyjątku nie ma snapshotu "after".
        self.assertEqual(app.snapshot_calls, 1)
        self.assertEqual(
            app.call_order,
            ["snapshot", "operation", "restore"],
        )

        self.assertEqual(len(app.restore_calls), 1)
        self.assertIs(
            app.restore_calls[0],
            before_snapshot,
            "Rollback musi dostać dokładnie snapshot przechwycony "
            "przed rozpoczęciem operacji.",
        )

        self.assertEqual(app.push_undo_calls, [])

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertFalse(record["changed"])
        self.assertEqual(record["error_type"], "OriginalOperationError")


if __name__ == "__main__":
    unittest.main(verbosity=2)
