"""R2.5 AST boundary: AsyncExporter nie może znać niskopoziomowego filesystemu.

Test analizuje wyłącznie kod źródłowy:

    caselab_core/async_exporter.py

Nie importuje ani nie wykonuje modułu produkcyjnego.

Stan oczekiwany dla bieżącego kodu przed mikro-refaktoryzacją R2.6:
    RED (FAIL)

Powodem RED mają być bezpośrednie operacje staging/publish/cleanup oraz
bezpośrednie użycie ``tempfile`` w AsyncExporter.

Po przyszłym wydzieleniu filesystemu eksportu do osobnego portu test ma
przejść na GREEN bez zmiany kontraktu R2.4.
"""

from __future__ import annotations

import ast
from pathlib import Path
import unittest


class AsyncExporterFilesystemAstBoundaryTests(unittest.TestCase):
    """R2.5 — statyczna granica filesystem/staging dla AsyncExporter."""

    TARGET_OS_MUTATORS = {
        "replace",
        "remove",
        "rename",
        "unlink",
    }

    TARGET_PATH_METHODS = {
        "replace",
        "unlink",
    }

    def setUp(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.target_file = (
            project_root / "caselab_core" / "async_exporter.py"
        )

    @staticmethod
    def _location(node: ast.AST) -> tuple[int, int]:
        """Zwraca linię i kolumnę 0-based dla węzła AST."""
        return (
            int(getattr(node, "lineno", 0) or 0),
            int(getattr(node, "col_offset", 0) or 0),
        )

    def test_async_exporter_has_no_direct_filesystem_staging_operations(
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
        violations: set[tuple[int, int, str]] = set()

        for node in ast.walk(tree):
            line, column = self._location(node)

            # ----------------------------------------------------------
            # 1. Bezpośredni import tempfile:
            #
            #       import tempfile
            #       import tempfile as tmp
            # ----------------------------------------------------------
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "tempfile":
                        violations.add(
                            (
                                line,
                                column,
                                "Import(tempfile)",
                            )
                        )

            # ----------------------------------------------------------
            # 2. Import konkretnych symboli z tempfile:
            #
            #       from tempfile import mkstemp
            #       from tempfile import TemporaryFile
            # ----------------------------------------------------------
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module == "tempfile"
            ):
                imported = ", ".join(alias.name for alias in node.names)
                violations.add(
                    (
                        line,
                        column,
                        f"ImportFrom(tempfile: {imported})",
                    )
                )

            # ----------------------------------------------------------
            # 3. Bezpośrednie użycie tempfile.X:
            #
            #       tempfile.mkstemp(...)
            #       tempfile.NamedTemporaryFile(...)
            #       tempfile.TemporaryFile(...)
            #
            # Raportujemy każde użycie, ponieważ AsyncExporter docelowo
            # nie powinien zarządzać plikami tymczasowymi samodzielnie.
            # ----------------------------------------------------------
            elif (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "tempfile"
            ):
                violations.add(
                    (
                        line,
                        column,
                        f"Attribute(tempfile.{node.attr})",
                    )
                )

            # ----------------------------------------------------------
            # 4. Niskopoziomowe mutacje plików przez os:
            #
            #       os.replace(...)
            #       os.remove(...)
            #       os.rename(...)
            #       os.unlink(...)
            #
            # Celowo NIE blokujemy całego modułu os ani np. os.close(),
            # bo granica R2.5 dotyczy staging/publish/cleanup.
            # ----------------------------------------------------------
            elif (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "os"
                and node.attr in self.TARGET_OS_MUTATORS
            ):
                violations.add(
                    (
                        line,
                        column,
                        f"Attribute(os.{node.attr})",
                    )
                )

            # ----------------------------------------------------------
            # 5. Metody pathlib.Path wykonujące mutację:
            #
            #       path.unlink(...)
            #       path.replace(...)
            #
            # AST nie posiada informacji typów, więc wykrywamy wywołanie
            # metody po nazwie. W obecnym async_exporter.py odpowiada to
            # rzeczywistym obiektom Path.
            # ----------------------------------------------------------
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in self.TARGET_PATH_METHODS
            ):
                # os.replace/os.unlink zostały już wykryte jako osobny,
                # dokładniejszy przypadek i nie powinny być raportowane
                # ponownie jako "Path method".
                if (
                    isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "os"
                ):
                    continue

                func_line, func_column = self._location(node.func)
                violations.add(
                    (
                        func_line,
                        func_column,
                        f"MethodCall(.{node.func.attr}())",
                    )
                )

            # ----------------------------------------------------------
            # 6. Dynamiczny import tempfile:
            #
            #       __import__("tempfile")
            #       importlib.import_module("tempfile")
            #
            # Zapobiega prostemu obejściu boundary przez maskowanie importu.
            # ----------------------------------------------------------
            if isinstance(node, ast.Call):
                if (
                    isinstance(node.func, ast.Name)
                    and node.func.id == "__import__"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value == "tempfile"
                ):
                    arg = node.args[0]
                    arg_line, arg_column = self._location(arg)
                    violations.add(
                        (
                            arg_line,
                            arg_column,
                            '__import__("tempfile")',
                        )
                    )

                if (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "importlib"
                    and node.func.attr == "import_module"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value == "tempfile"
                ):
                    arg = node.args[0]
                    arg_line, arg_column = self._location(arg)
                    violations.add(
                        (
                            arg_line,
                            arg_column,
                            'importlib.import_module("tempfile")',
                        )
                    )

        if violations:
            details = "\n".join(
                f"  - linia {line}, kolumna {column + 1}: {kind}"
                for line, column, kind in sorted(violations)
            )

            self.fail(
                "Naruszenie granicy architektonicznej R2.5: "
                "caselab_core/async_exporter.py zawiera bezpośrednie "
                "operacje filesystem/staging.\n"
                f"Znalezione miejsca:\n{details}\n"
                "AsyncExporter powinien docelowo delegować tworzenie "
                "stagingu, publikację atomową i cleanup do portu I/O."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
