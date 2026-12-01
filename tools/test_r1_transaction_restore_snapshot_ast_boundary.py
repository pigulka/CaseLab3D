"""R1.7.15 AST boundary: transaction_layer nie może znać restore_project_snapshot.

Test analizuje wyłącznie kod źródłowy:

    caselab_core/transaction_layer.py

Nie importuje ani nie wykonuje modułu produkcyjnego.

Stan oczekiwany dla bieżącego kodu przed refaktoryzacją R1.7.15:
    RED (FAIL)

Powodem RED mają być istniejące odwołania do ``restore_project_snapshot``.
Po przyszłym wydzieleniu przywracania snapshotu do portu test ma przejść
na GREEN bez zmiany kontraktu TransactionManager.
"""

from __future__ import annotations

import ast
from pathlib import Path
import unittest


class TransactionRestoreSnapshotAstBoundaryTests(unittest.TestCase):
    """R1.7.15 — statyczna granica restore_project_snapshot."""

    TARGET_NAME = "restore_project_snapshot"
    MASKING_FUNCTIONS = {"getattr", "hasattr"}

    def setUp(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.target_file = (
            project_root / "caselab_core" / "transaction_layer.py"
        )

    @staticmethod
    def _call_name(node: ast.Call) -> str | None:
        """Zwraca nazwę getattr/hasattr, jeśli wywołanie dotyczy built-inu.

        Obsługiwane formy:
            getattr(...)
            hasattr(...)
            builtins.getattr(...)
            builtins.hasattr(...)

        Dowolne ``obj.getattr(...)`` lub ``obj.hasattr(...)`` nie jest
        traktowane jako built-in.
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

    def test_transaction_layer_has_no_direct_restore_project_snapshot_reference(
        self,
    ) -> None:
        self.assertTrue(
            self.target_file.is_file(),
            f"Brak pliku produkcyjnego: {self.target_file}",
        )

        source = self.target_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(self.target_file))

        # Klucz: (linia, kolumna_0_based)
        # Wartość: rodzaj naruszenia.
        #
        # Słownik zapobiega podwójnemu raportowaniu tego samego miejsca,
        # np. gdy literał jest jednocześnie argumentem getattr()/hasattr().
        violations: dict[tuple[int, int], str] = {}

        for node in ast.walk(tree):
            # Przypadek 1:
            #     app.restore_project_snapshot
            #     self.restore_project_snapshot
            #     dowolny_obiekt.restore_project_snapshot
            if (
                isinstance(node, ast.Attribute)
                and node.attr == self.TARGET_NAME
            ):
                location = (
                    int(getattr(node, "lineno", 0) or 0),
                    int(getattr(node, "col_offset", 0) or 0),
                )
                violations[location] = (
                    "Attribute(.restore_project_snapshot)"
                )
                continue

            # Przypadek 2:
            #     getattr(app, "restore_project_snapshot", ...)
            #     hasattr(app, "restore_project_snapshot")
            if isinstance(node, ast.Call):
                call_name = self._call_name(node)

                if (
                    call_name in self.MASKING_FUNCTIONS
                    and len(node.args) >= 2
                ):
                    attribute_name = node.args[1]

                    if (
                        isinstance(attribute_name, ast.Constant)
                        and isinstance(attribute_name.value, str)
                        and attribute_name.value == self.TARGET_NAME
                    ):
                        location = (
                            int(
                                getattr(
                                    attribute_name,
                                    "lineno",
                                    0,
                                )
                                or 0
                            ),
                            int(
                                getattr(
                                    attribute_name,
                                    "col_offset",
                                    0,
                                )
                                or 0
                            ),
                        )
                        violations[location] = (
                            f'{call_name}(..., "{self.TARGET_NAME}", ...)'
                        )
                        continue

            # Przypadek 3:
            # Sama wiedza o nazwie legacy również narusza granicę, np.:
            #
            #     for name in ("restore_project_snapshot", ...):
            #         getattr(app, name, None)
            #
            # albo dowolny inny literał tekstowy z tą dokładną nazwą.
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and node.value == self.TARGET_NAME
            ):
                location = (
                    int(getattr(node, "lineno", 0) or 0),
                    int(getattr(node, "col_offset", 0) or 0),
                )

                # Zachowujemy dokładniejszy opis, jeśli ta sama lokalizacja
                # została już rozpoznana jako getattr()/hasattr().
                violations.setdefault(
                    location,
                    'StringLiteral("restore_project_snapshot")',
                )

        if violations:
            details = "\n".join(
                f"  - linia {line}, kolumna {column + 1}: {kind}"
                for (line, column), kind in sorted(violations.items())
            )

            self.fail(
                "Naruszenie granicy architektonicznej R1.7.15: "
                "caselab_core/transaction_layer.py zawiera bezpośrednią "
                f"wiedzę o '{self.TARGET_NAME}'.\n"
                f"Znalezione miejsca:\n{details}\n"
                "TransactionManager nie powinien bezpośrednio wywoływać "
                "ani znać nazwy legacy metody przywracania snapshotu."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
