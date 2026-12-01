from __future__ import annotations

import ast
from pathlib import Path
import unittest


class TransactionLayerAstBoundaryTests(unittest.TestCase):
    """
    R1.6.2 — granica architektoniczna transaction_layer.

    Test analizuje wyłącznie kod źródłowy:
        caselab_core/transaction_layer.py

    Nie importuje ani nie wykonuje modułu produkcyjnego.

    Stan oczekiwany:
    - przed refaktoryzacją R1.6.2: RED, ponieważ transaction_layer.py
      zawiera bezpośrednie odwołanie do app.update_undo_status_bar();
    - po izolacji zależności UI: GREEN.
    """

    TARGET_ATTRIBUTE = "update_undo_status_bar"

    def setUp(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.target_file = project_root / "caselab_core" / "transaction_layer.py"

    def test_transaction_layer_has_no_direct_undo_status_ui_reference(self) -> None:
        self.assertTrue(
            self.target_file.is_file(),
            f"Brak pliku produkcyjnego: {self.target_file}",
        )

        source = self.target_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(self.target_file))

        violations: list[tuple[int, int]] = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == self.TARGET_ATTRIBUTE:
                violations.append(
                    (
                        int(getattr(node, "lineno", 0) or 0),
                        int(getattr(node, "col_offset", 0) or 0),
                    )
                )

        if violations:
            # ast.walk może odwiedzić tylko jeden Attribute dla pojedynczego
            # app.update_undo_status_bar(), ale deduplikacja utrzymuje komunikat
            # stabilny również przy bardziej złożonych wyrażeniach.
            unique_violations = sorted(set(violations))

            details = "\n".join(
                f"  - linia {line}, kolumna {column + 1}"
                for line, column in unique_violations
            )

            self.fail(
                "Naruszenie granicy architektonicznej R1.6.2: "
                f"caselab_core/transaction_layer.py zawiera bezpośrednie "
                f"odwołanie do interfejsu UI '{self.TARGET_ATTRIBUTE}'.\n"
                f"Znalezione miejsca:\n{details}\n"
                "TransactionManager nie powinien znać bezpośrednio "
                "metody UI update_undo_status_bar()."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
