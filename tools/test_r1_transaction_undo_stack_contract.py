"""R1.7.2 Safety-Net: kontrakt TransactionManager wobec app.undo_stack.

Test zamraza obecną semantykę:
- pomiar głębokości Undo przed transakcją,
- usuwanie wpisów legacy dodanych podczas transakcji,
- dodanie dokładnie jednego kanonicznego wpisu dla changed COMMIT,
- brak nowego wpisu dla no-change COMMIT,
- przywrócenie głębokości Undo przy ROLLBACK,
- nienaruszalność historii istniejącej przed rozpoczęciem transakcji.

Test nie uruchamia Tkintera, pełnego CaseLabApp, OpenSCAD, operacji plikowych
ani procesów zewnętrznych.
"""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path
from typing import Any, Callable


# Pozwala uruchomić test zarówno przez:
#   python -m unittest tools.test_r1_transaction_undo_stack_contract
# jak i bezpośrednio:
#   python tools/test_r1_transaction_undo_stack_contract.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.transaction_layer import TransactionManager


class OriginalOperationError(RuntimeError):
    """Kontrolowany wyjątek operacji używany do sprawdzenia rollbacku."""


class FakeTransactionApp:
    """Minimalny adapter wymagany przez TransactionManager.

    ``push_undo_snapshot()`` zapisuje kopię listy ``undo_stack`` widzianą
    dokładnie w chwili wywołania. Elementów tej listy nie kopiujemy głęboko,
    ponieważ test ma również sprawdzać zachowanie tożsamości istniejących
    wpisów Undo.
    """

    def __init__(self, undo_stack: list[Any] | None = None) -> None:
        self.state: dict[str, Any] = {"value": 0}

        # Celowo zachowujemy przekazane obiekty wpisów 1:1.
        self.undo_stack: list[Any] = list(undo_stack or [])
        self.redo_stack: list[Any] = ["existing-redo"]

        self.restore_calls = 0
        self.push_undo_calls = 0

        # Każdy element to płytka kopia listy istniejącej PRZED canonical push.
        # Dzięki temu możemy potwierdzić kolejność:
        # legacy append -> truncation -> push_undo_snapshot().
        self.undo_stack_seen_at_push: list[list[Any]] = []

    def make_project_snapshot(self) -> dict[str, Any]:
        """Zwraca niezależną migawkę bieżącego stanu projektu."""
        return copy.deepcopy(self.state)

    def restore_project_snapshot(self, snapshot: Any) -> None:
        """Przywraca stan projektu; stos Undo pozostawia TransactionManagerowi."""
        self.restore_calls += 1
        self.state = copy.deepcopy(snapshot)

    def push_undo_snapshot(self, snapshot: Any, label: str) -> None:
        """Dodaje pojedynczy kanoniczny wpis Undo dla całej transakcji."""
        self.push_undo_calls += 1

        # Najważniejsza obserwacja dla R1.7.2:
        # legacy wpisy muszą już być usunięte w chwili wejścia tutaj.
        self.undo_stack_seen_at_push.append(list(self.undo_stack))

        self.undo_stack.append(
            {
                "kind": "transaction",
                "snapshot": copy.deepcopy(snapshot),
                "label": str(label),
            }
        )


class TransactionUndoStackContractTests(unittest.TestCase):
    """R1.7.2 — Safety-Net semantyki TransactionManager + undo_stack."""

    DEFAULT_LABEL = "R1.7.2 test transaction"
    SOURCE = "R1.7.2-safety-net"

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

    @staticmethod
    def _legacy_history() -> list[dict[str, Any]]:
        """Tworzy dwa rozróżnialne wpisy istniejącej historii Undo."""
        return [
            {"kind": "preexisting", "id": "undo-0"},
            {"kind": "preexisting", "id": "undo-1"},
        ]

    def test_changed_commit_truncates_legacy_entry_before_canonical_push(self) -> None:
        """Changed COMMIT: legacy wpis znika przed dodaniem canonical Undo."""
        original_history = self._legacy_history()
        app = FakeTransactionApp(original_history)
        undo_before = len(original_history)

        legacy_entry = {"kind": "legacy-during-operation"}

        def operation() -> str:
            # Operacja legacy samodzielnie dopisuje Undo...
            app.undo_stack.append(legacy_entry)
            # ...i rzeczywiście zmienia projekt.
            app.state["value"] = 1
            return "changed-result"

        result = self._execute(app, operation)

        self.assertEqual(result, "changed-result")
        self.assertEqual(app.push_undo_calls, 1)

        # TransactionManager ma usunąć legacy wpis PRZED canonical push.
        self.assertEqual(len(app.undo_stack_seen_at_push), 1)
        stack_seen_at_push = app.undo_stack_seen_at_push[0]
        self.assertEqual(len(stack_seen_at_push), undo_before)
        self.assertFalse(
            any(entry is legacy_entry for entry in stack_seen_at_push),
            "Legacy wpis nadal istniał na undo_stack w chwili canonical push.",
        )

        # Po COMMIT zostaje historia bazowa + dokładnie jeden wpis transakcyjny.
        self.assertEqual(len(app.undo_stack), undo_before + 1)
        self.assertFalse(any(entry is legacy_entry for entry in app.undo_stack))
        self.assertEqual(app.undo_stack[-1]["kind"], "transaction")
        self.assertEqual(app.undo_stack[-1]["snapshot"], {"value": 0})
        self.assertEqual(app.undo_stack[-1]["label"], self.DEFAULT_LABEL)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])
        self.assertEqual(record["undo_before"], undo_before)
        self.assertEqual(record["undo_after"], undo_before + 1)

    def test_no_change_commit_removes_legacy_entry_without_canonical_push(self) -> None:
        """No-change COMMIT: stos wraca dokładnie do głębokości wejściowej."""
        original_history = self._legacy_history()
        app = FakeTransactionApp(original_history)
        undo_before = len(original_history)

        legacy_entry = {"kind": "legacy-during-operation"}

        def operation() -> str:
            # Snapshot końcowy pozostaje identyczny, ale kod legacy dopisuje Undo.
            app.undo_stack.append(legacy_entry)
            return "unchanged-result"

        result = self._execute(app, operation)

        self.assertEqual(result, "unchanged-result")
        self.assertEqual(app.push_undo_calls, 0)
        self.assertEqual(app.undo_stack_seen_at_push, [])

        # Nadmiarowy wpis legacy zostaje usunięty, bez nowego canonical Undo.
        self.assertEqual(len(app.undo_stack), undo_before)
        self.assertFalse(any(entry is legacy_entry for entry in app.undo_stack))

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertFalse(record["changed"])
        self.assertEqual(record["undo_before"], undo_before)
        self.assertEqual(record["undo_after"], undo_before)

    def test_rollback_removes_legacy_entry_and_reraises_original_exception(self) -> None:
        """ROLLBACK: Undo wraca do N, a wyjątek operacji nie jest zastępowany."""
        original_history = self._legacy_history()
        app = FakeTransactionApp(original_history)
        undo_before = len(original_history)

        legacy_entry = {"kind": "legacy-during-operation"}
        original_error = OriginalOperationError("primary operation failure")

        def operation() -> None:
            app.undo_stack.append(legacy_entry)
            app.state["value"] = 99
            raise original_error

        with self.assertRaises(OriginalOperationError) as raised:
            self._execute(app, operation)

        # Przepuszczony ma być dokładnie pierwotny obiekt wyjątku.
        self.assertIs(raised.exception, original_error)

        # Rollback projektu i normalizacja stosu Undo.
        self.assertEqual(app.restore_calls, 1)
        self.assertEqual(app.state, {"value": 0})
        self.assertEqual(app.push_undo_calls, 0)
        self.assertEqual(len(app.undo_stack), undo_before)
        self.assertFalse(any(entry is legacy_entry for entry in app.undo_stack))

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertFalse(record["changed"])
        self.assertEqual(record["undo_before"], undo_before)
        self.assertEqual(record["undo_after"], undo_before)
        self.assertEqual(record["error_type"], "OriginalOperationError")

    def test_truncation_preserves_preexisting_history_identity_and_order(self) -> None:
        """Truncation może usuwać tylko wpisy utworzone po indeksie undo_before."""
        first = {"kind": "preexisting", "id": "first"}
        second = {"kind": "preexisting", "id": "second"}
        third = {"kind": "preexisting", "id": "third"}
        original_history = [first, second, third]

        app = FakeTransactionApp(original_history)
        undo_before = len(original_history)

        legacy_a = {"kind": "legacy", "id": "legacy-a"}
        legacy_b = {"kind": "legacy", "id": "legacy-b"}

        def operation() -> None:
            # Kilka wpisów utworzonych podczas jednej transakcji ma zostać
            # odciętych wyłącznie z ogona stosu.
            app.undo_stack.append(legacy_a)
            app.undo_stack.append(legacy_b)
            app.state["value"] = 7

        self._execute(app, operation)

        self.assertEqual(app.push_undo_calls, 1)
        self.assertEqual(len(app.undo_stack), undo_before + 1)

        # Istniejący prefiks historii musi zachować dokładnie te same obiekty
        # i dokładnie tę samą kolejność.
        for index, expected_entry in enumerate(original_history):
            self.assertIs(
                app.undo_stack[index],
                expected_entry,
                f"Zmodyfikowano lub zastąpiono wpis Undo sprzed transakcji "
                f"na indeksie {index}.",
            )

        # To samo musi być prawdą już w chwili canonical push.
        stack_seen_at_push = app.undo_stack_seen_at_push[0]
        self.assertEqual(len(stack_seen_at_push), undo_before)
        for index, expected_entry in enumerate(original_history):
            self.assertIs(stack_seen_at_push[index], expected_entry)

        self.assertFalse(any(entry is legacy_a for entry in app.undo_stack))
        self.assertFalse(any(entry is legacy_b for entry in app.undo_stack))
        self.assertEqual(app.undo_stack[-1]["kind"], "transaction")

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])
        self.assertEqual(record["undo_before"], undo_before)
        self.assertEqual(record["undo_after"], undo_before + 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
