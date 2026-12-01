"""R1.7.3 AST boundary: transaction_layer nie może znać app.undo_stack.

Ten test jest celowo testem granicy architektonicznej. Analizuje wyłącznie kod
źródłowy pliku:

    caselab_core/transaction_layer.py

Nie importuje ani nie wykonuje modułu produkcyjnego.

Stan oczekiwany dla bieżącego kodu przed refaktoryzacją R1.7.3:
    RED (FAIL)

Powodem RED mają być istniejące bezpośrednie odwołania do ``undo_stack``.
Po przyszłym wydzieleniu obsługi stosu Undo poza TransactionManager test ma
przejść na GREEN bez zmiany jego kontraktu.
"""

from __future__ import annotations

import ast
from pathlib import Path
import unittest


class TransactionUndoStackAstBoundaryTests(unittest.TestCase):
    """R1.7.3 — statyczna granica architektoniczna dla undo_stack."""

    TARGET_ATTRIBUTE = "undo_stack"
    MASKING_FUNCTIONS = {"getattr", "hasattr"}

    def setUp(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.target_file = (
            project_root / "caselab_core" / "transaction_layer.py"
        )

    @staticmethod
    def _call_name(node: ast.Call) -> str | None:
        """Zwraca nazwę interesującego wywołania getattr/hasattr.

        Obsługujemy zarówno:
            getattr(...)
            hasattr(...)

        jak i jawne:
            builtins.getattr(...)
            builtins.hasattr(...)

        Nie traktujemy dowolnego ``obj.getattr(...)`` jako built-inu.
        """
        func = node.func

        if isinstance(func, ast.Name):
            return func.id

        if (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "builtins"
        ):
            return func.attr

        return None

    def test_transaction_layer_has_no_direct_undo_stack_reference(self) -> None:
        self.assertTrue(
            self.target_file.is_file(),
            f"Brak pliku produkcyjnego: {self.target_file}",
        )

        source = self.target_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(self.target_file))

        # Każdy wpis:
        #   (linia, kolumna_0_based, rodzaj_naruszenia)
        violations: list[tuple[int, int, str]] = []

        for node in ast.walk(tree):
            # Przypadek 1:
            #     app.undo_stack
            #     self.undo_stack
            #     dowolny_obiekt.undo_stack
            if (
                isinstance(node, ast.Attribute)
                and node.attr == self.TARGET_ATTRIBUTE
            ):
                violations.append(
                    (
                        int(getattr(node, "lineno", 0) or 0),
                        int(getattr(node, "col_offset", 0) or 0),
                        "Attribute(.undo_stack)",
                    )
                )
                continue

            # Przypadek 2:
            #     getattr(app, "undo_stack", ...)
            #     hasattr(app, "undo_stack")
            #
            # Lokalizację raportujemy względem literału "undo_stack",
            # ponieważ to właśnie on tworzy ukryte sprzężenie.
            if not isinstance(node, ast.Call):
                continue

            call_name = self._call_name(node)
            if call_name not in self.MASKING_FUNCTIONS:
                continue

            if len(node.args) < 2:
                continue

            attribute_name = node.args[1]
            if not (
                isinstance(attribute_name, ast.Constant)
                and isinstance(attribute_name.value, str)
                and attribute_name.value == self.TARGET_ATTRIBUTE
            ):
                continue

            violations.append(
                (
                    int(getattr(attribute_name, "lineno", 0) or 0),
                    int(getattr(attribute_name, "col_offset", 0) or 0),
                    f'{call_name}(..., "{self.TARGET_ATTRIBUTE}", ...)',
                )
            )

        if violations:
            # Deduplikacja zabezpiecza komunikat przed wielokrotnym
            # raportowaniem dokładnie tego samego węzła/lokalizacji.
            unique_violations = sorted(set(violations))

            details = "\n".join(
                (
                    f"  - linia {line}, kolumna {column + 1}: {kind}"
                )
                for line, column, kind in unique_violations
            )

            self.fail(
                "Naruszenie granicy architektonicznej R1.7.3: "
                "caselab_core/transaction_layer.py zawiera bezpośrednie "
                f"odwołania do '{self.TARGET_ATTRIBUTE}'.\n"
                f"Znalezione miejsca:\n{details}\n"
                "TransactionManager nie powinien znać bezpośrednio "
                "mechanizmu app.undo_stack."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
