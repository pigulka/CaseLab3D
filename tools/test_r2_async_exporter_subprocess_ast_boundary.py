"""R2.2 AST boundary: AsyncExporter nie może znać subprocess.

Test analizuje wyłącznie kod źródłowy:

    caselab_core/async_exporter.py

Nie importuje ani nie wykonuje modułu produkcyjnego.

Stan oczekiwany dla bieżącego kodu przed mikro-refaktoryzacją R2.3:
    RED (FAIL)

Powodem RED mają być istniejące bezpośrednie zależności od ``subprocess``.
Po przyszłym wydzieleniu wykonywania procesów do ``scad_engine_port`` test
ma przejść na GREEN bez zmiany kontraktu zachowania AsyncExporter.
"""

from __future__ import annotations

import ast
from pathlib import Path
import unittest


class AsyncExporterSubprocessAstBoundaryTests(unittest.TestCase):
    """R2.2 — statyczna granica architektoniczna procesu zewnętrznego."""

    TARGET_MODULE = "subprocess"

    def setUp(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.target_file = (
            project_root / "caselab_core" / "async_exporter.py"
        )

    def test_async_exporter_has_no_direct_subprocess_dependency(self) -> None:
        self.assertTrue(
            self.target_file.is_file(),
            f"Brak pliku produkcyjnego: {self.target_file}",
        )

        source = self.target_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(self.target_file))

        # Klucz: (linia, kolumna_0_based, rodzaj)
        # Set usuwa duplikaty, ale zachowuje osobne rodzaje naruszeń w tej
        # samej lokalizacji, jeżeli rzeczywiście reprezentują inną wiedzę.
        violations: set[tuple[int, int, str]] = set()

        for node in ast.walk(tree):
            line = int(getattr(node, "lineno", 0) or 0)
            column = int(getattr(node, "col_offset", 0) or 0)

            # 1. import subprocess
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == self.TARGET_MODULE:
                        violations.add(
                            (
                                line,
                                column,
                                "Import(subprocess)",
                            )
                        )

            # 2. from subprocess import ...
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module == self.TARGET_MODULE
            ):
                violations.add(
                    (
                        line,
                        column,
                        "ImportFrom(subprocess)",
                    )
                )

            # 3. subprocess.Popen / subprocess.run / TimeoutExpired / itd.
            elif (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == self.TARGET_MODULE
            ):
                violations.add(
                    (
                        line,
                        column,
                        f"Attribute(subprocess.{node.attr})",
                    )
                )

            # 4. Sama nazwa modułu użyta bezpośrednio w AST.
            #    Nie raportujemy Name będącego częścią Attribute osobno,
            #    żeby wynik był czytelny i nie dublował każdej linii.
            elif (
                isinstance(node, ast.Name)
                and node.id == self.TARGET_MODULE
            ):
                violations.add(
                    (
                        line,
                        column,
                        "Name(subprocess)",
                    )
                )

            # 5. Próby dynamicznego importu / maskowania zależności:
            #       __import__("subprocess")
            #       importlib.import_module("subprocess")
            if isinstance(node, ast.Call):
                if (
                    isinstance(node.func, ast.Name)
                    and node.func.id == "__import__"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value == self.TARGET_MODULE
                ):
                    arg = node.args[0]
                    violations.add(
                        (
                            int(getattr(arg, "lineno", line) or line),
                            int(getattr(arg, "col_offset", column) or column),
                            '__import__("subprocess")',
                        )
                    )

                if (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "importlib"
                    and node.func.attr == "import_module"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value == self.TARGET_MODULE
                ):
                    arg = node.args[0]
                    violations.add(
                        (
                            int(getattr(arg, "lineno", line) or line),
                            int(getattr(arg, "col_offset", column) or column),
                            'importlib.import_module("subprocess")',
                        )
                    )

        # Redukujemy podwójny raport:
        # jeśli w tej samej lokalizacji istnieje Attribute(subprocess.X),
        # Name(subprocess) jest tylko składową tego atrybutu.
        attribute_locations = {
            (line, column)
            for line, column, kind in violations
            if kind.startswith("Attribute(subprocess.")
        }

        filtered = {
            entry
            for entry in violations
            if not (
                entry[2] == "Name(subprocess)"
                and (entry[0], entry[1]) in attribute_locations
            )
        }

        if filtered:
            details = "\n".join(
                f"  - linia {line}, kolumna {column + 1}: {kind}"
                for line, column, kind in sorted(filtered)
            )

            self.fail(
                "Naruszenie granicy architektonicznej R2.2: "
                "caselab_core/async_exporter.py zawiera bezpośrednią "
                "zależność od modułu 'subprocess'.\n"
                f"Znalezione miejsca:\n{details}\n"
                "AsyncExporter powinien docelowo korzystać z portu silnika "
                "procesowego/OpenSCAD zamiast znać subprocess bezpośrednio."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
