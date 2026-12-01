"""R1.7.9 AST boundary: transaction_layer nie może znać make_project_snapshot.

Test analizuje wyłącznie kod źródłowy:

    caselab_core/transaction_layer.py

Nie importuje ani nie wykonuje modułu produkcyjnego.

Stan oczekiwany dla bieżącego kodu przed refaktoryzacją R1.7.9:
    RED (FAIL)

Powodem RED mają być istniejące odwołania do ``make_project_snapshot``.
Po przyszłym wydzieleniu obsługi snapshotów poza TransactionManager test ma
przejść na GREEN bez zmiany kontraktu transakcji.
"""

from __future__ import annotations

import ast
from pathlib import Path
import unittest


class TransactionSnapshotAstBoundaryTests(unittest.TestCase):
    """R1.7.9 — statyczna granica architektoniczna dla snapshotów projektu."""

    TARGET_NAME = "make_project_snapshot"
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

    def test_transaction_layer_has_no_direct_make_project_snapshot_reference(
        self,
    ) -> None:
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
            #     app.make_project_snapshot
            #     self.make_project_snapshot
            #     dowolny_obiekt.make_project_snapshot
            if (
                isinstance(node, ast.Attribute)
                and node.attr == self.TARGET_NAME
            ):
                violations.append(
                    (
                        int(getattr(node, "lineno", 0) or 0),
                        int(getattr(node, "col_offset", 0) or 0),
                        "Attribute(.make_project_snapshot)",
                    )
                )
                continue

            # Przypadek 2:
            #     getattr(app, "make_project_snapshot", ...)
            #     hasattr(app, "make_project_snapshot")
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
                        violations.append(
                            (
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
                                (
                                    f'{call_name}(..., '
                                    f'"{self.TARGET_NAME}", ...)'
                                ),
                            )
                        )
                        continue

            # Przypadek 3:
            # Bieżący transaction_layer może maskować nazwę jeszcze bardziej,
            # np. iterując po krotce nazw i wywołując:
            #
            #     getattr(app, name, None)
            #
            # gdzie "make_project_snapshot" występuje jako element tej krotki.
            #
            # Granica R1.7.9 ma również zabronić samej wiedzy o tej nazwie
            # wewnątrz transaction_layer.py, dlatego raportujemy dokładny
            # literał tekstowy.
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and node.value == self.TARGET_NAME
            ):
                violations.append(
                    (
                        int(getattr(node, "lineno", 0) or 0),
                        int(getattr(node, "col_offset", 0) or 0),
                        'StringLiteral("make_project_snapshot")',
                    )
                )

        if violations:
            # Deduplikacja stabilizuje komunikat. To samo miejsce może zostać
            # wykryte zarówno jako argument getattr(), jak i literał tekstowy.
            # Preferujemy jeden wpis na lokalizację i rodzaj naruszenia.
            unique_violations = sorted(set(violations))

            details = "\n".join(
                f"  - linia {line}, kolumna {column + 1}: {kind}"
                for line, column, kind in unique_violations
            )

            self.fail(
                "Naruszenie granicy architektonicznej R1.7.9: "
                "caselab_core/transaction_layer.py zawiera bezpośrednią "
                f"wiedzę o '{self.TARGET_NAME}'.\n"
                f"Znalezione miejsca:\n{details}\n"
                "TransactionManager nie powinien bezpośrednio pobierać "
                "snapshotu projektu ani znać nazwy legacy metody snapshotu."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
