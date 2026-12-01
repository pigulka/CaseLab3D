"""R1.7.5 Safety-Net: kontrakt TransactionManager wobec app.redo_stack.

Test zamraza obecną semantykę przechwytywania i przywracania historii Redo:

- no-change COMMIT przywraca stan Redo sprzed transakcji,
- ROLLBACK przywraca stan Redo sprzed transakcji,
- changed COMMIT pozostawia nowy stan Redo utworzony przez ścieżkę commit/Undo
  i nie odtwarza starej gałęzi Redo.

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
#   python -m unittest tools.test_r1_transaction_redo_stack_contract
# jak i bezpośrednio:
#   python tools/test_r1_transaction_redo_stack_contract.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.transaction_layer import TransactionManager


class OriginalOperationError(RuntimeError):
    """Kontrolowany wyjątek operacji używany do testu rollbacku."""


class FakeTransactionApp:
    """Minimalny adapter legacy wymagany przez TransactionManager.

    ``push_undo_snapshot()`` symuluje istotny element zachowania legacy:
    po utworzeniu nowej gałęzi Undo wcześniejsza gałąź Redo jest kasowana.

    Dzięki temu scenariusz changed COMMIT sprawdza, że TransactionManager
    NIE przywraca później starego ``redo_stack`` zapamiętanego przed operacją.
    """

    def __init__(self, redo_stack: list[Any] | None = None) -> None:
        self.state: dict[str, Any] = {"value": 0}

        # Minimalny stan Undo potrzebny adapterowi TransactionManager.
        self.undo_stack: list[Any] = []

        # Celowo tworzymy nową listę, ale zachowujemy elementy wejściowe.
        self.redo_stack: list[Any] = list(redo_stack or [])

        self.restore_calls = 0
        self.push_undo_calls = 0

        # Obserwacje pomocnicze służą wyłącznie do sprawdzenia semantyki.
        self.redo_seen_at_push: list[list[Any]] = []

    def make_project_snapshot(self) -> dict[str, Any]:
        """Zwraca niezależną migawkę bieżącego stanu projektu."""
        return copy.deepcopy(self.state)

    def restore_project_snapshot(self, snapshot: Any) -> None:
        """Przywraca stan projektu podczas rollbacku."""
        self.restore_calls += 1
        self.state = copy.deepcopy(snapshot)

    def push_undo_snapshot(self, snapshot: Any, label: str) -> None:
        """Dodaje kanoniczny wpis Undo i tworzy nową gałąź historii.

        Legacy semantyka nowego Undo kasuje dotychczasowe Redo.
        """
        self.push_undo_calls += 1
        self.redo_seen_at_push.append(list(self.redo_stack))

        self.undo_stack.append(
            {
                "snapshot": copy.deepcopy(snapshot),
                "label": str(label),
            }
        )

        # Nowa operacja po Undo odcina wcześniejszą gałąź Redo.
        self.redo_stack.clear()


class TransactionRedoStackContractTests(unittest.TestCase):
    """R1.7.5 — Safety-Net semantyki TransactionManager + redo_stack."""

    DEFAULT_LABEL = "R1.7.5 test transaction"
    SOURCE = "R1.7.5-safety-net"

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
    def _initial_redo_history() -> list[str]:
        return ["redo_1", "redo_2"]

    def test_no_change_commit_restores_redo_state_from_before_transaction(
        self,
    ) -> None:
        """No-change COMMIT odtwarza gałąź Redo sprzed transakcji."""
        redo_before = self._initial_redo_history()
        app = FakeTransactionApp(redo_before)

        def operation() -> str:
            # Symulacja kodu legacy, który podczas operacji modyfikuje Redo,
            # mimo że finalny snapshot projektu pozostaje bez zmian.
            app.redo_stack.clear()
            app.redo_stack.append("temporary_redo")
            return "unchanged-result"

        result = self._execute(app, operation)

        self.assertEqual(result, "unchanged-result")
        self.assertEqual(app.push_undo_calls, 0)

        # TransactionManager ma odtworzyć dokładnie zawartość sprzed operacji.
        self.assertEqual(app.redo_stack, redo_before)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertFalse(record["changed"])

    def test_rollback_restores_redo_state_from_before_transaction(self) -> None:
        """ROLLBACK odtwarza Redo i przepuszcza pierwotny wyjątek operacji."""
        redo_before = self._initial_redo_history()
        app = FakeTransactionApp(redo_before)
        original_error = OriginalOperationError("primary operation failure")

        def operation() -> None:
            app.state["value"] = 99

            # Symulujemy zniszczenie lub zastąpienie Redo w trakcie operacji.
            app.redo_stack[:] = ["temporary_after_failure"]

            raise original_error

        with self.assertRaises(OriginalOperationError) as raised:
            self._execute(app, operation)

        # Rollback nie może zastąpić pierwotnego wyjątku.
        self.assertIs(raised.exception, original_error)

        self.assertEqual(app.restore_calls, 1)
        self.assertEqual(app.state, {"value": 0})
        self.assertEqual(app.push_undo_calls, 0)

        # Redo wraca dokładnie do gałęzi sprzed rozpoczęcia transakcji.
        self.assertEqual(app.redo_stack, redo_before)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "ROLLBACK")
        self.assertFalse(record["changed"])
        self.assertEqual(record["error_type"], "OriginalOperationError")

    def test_changed_commit_keeps_new_redo_state_and_does_not_restore_old_branch(
        self,
    ) -> None:
        """Changed COMMIT nie odtwarza starej gałęzi Redo."""
        redo_before = self._initial_redo_history()
        app = FakeTransactionApp(redo_before)

        def operation() -> str:
            # Rzeczywista zmiana snapshotu wymusza changed COMMIT.
            app.state["value"] = 1

            # Operacja może po drodze zmienić Redo. Ostateczny stan gałęzi
            # po udanym commicie ustali push_undo_snapshot().
            app.redo_stack[:] = ["redo_modified_during_operation"]
            return "changed-result"

        result = self._execute(app, operation)

        self.assertEqual(result, "changed-result")
        self.assertEqual(app.push_undo_calls, 1)

        # Potwierdzamy, że push_undo_snapshot wykonał się na stanie powstałym
        # podczas operacji, a nie na odtworzonym redo_before.
        self.assertEqual(
            app.redo_seen_at_push,
            [["redo_modified_during_operation"]],
        )

        # Fake push_undo_snapshot odcina gałąź Redo. TransactionManager po
        # changed COMMIT NIE może nadpisać tego stanu starym redo_before.
        self.assertEqual(app.redo_stack, [])
        self.assertNotEqual(app.redo_stack, redo_before)

        record = self.manager.history()[-1]
        self.assertEqual(record["status"], "COMMIT")
        self.assertTrue(record["changed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
