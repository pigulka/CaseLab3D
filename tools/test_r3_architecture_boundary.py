"""R3.3 AST boundary: caselab_geometry nie może zależeć od caselab_app.

Test analizuje statycznie pliki Python i nie importuje ani nie wykonuje
modułów produkcyjnych.

Granice:
1. żaden plik w ``caselab_geometry/`` nie może importować ``caselab_app``;
2. kod w ``caselab_app/`` ani główny skrypt CaseLab nie może wywoływać
   ``configure_namespace()``.

Na obecnej bazie przed R3.4 test MA CELOWO zakończyć się RED.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
import unittest


@dataclass(frozen=True)
class Violation:
    path: Path
    line: int
    column: int
    kind: str

    def format(self, project_root: Path) -> str:
        try:
            relative = self.path.relative_to(project_root)
        except ValueError:
            relative = self.path

        return (
            f"{relative}: linia {self.line}, kolumna {self.column}: "
            f"{self.kind}"
        )


class R3ArchitectureBoundaryTests(unittest.TestCase):
    """R3.3 — granica caselab_geometry / caselab_app."""

    def setUp(self) -> None:
        self.project_root = Path(__file__).resolve().parents[1]
        self.geometry_dir = self.project_root / "caselab_geometry"
        self.app_dir = self.project_root / "caselab_app"

        self.main_scripts = sorted(
            path
            for path in self.project_root.glob("CaseLab3D*.pyw")
            if path.is_file()
        )

    @staticmethod
    def _parse(path: Path) -> ast.AST:
        source = path.read_text(encoding="utf-8")
        return ast.parse(source, filename=str(path))

    @staticmethod
    def _loc(node: ast.AST) -> tuple[int, int]:
        return (
            int(getattr(node, "lineno", 0) or 0),
            int(getattr(node, "col_offset", 0) or 0) + 1,
        )

    def _geometry_import_violations(self) -> list[Violation]:
        violations: list[Violation] = []

        for path in sorted(self.geometry_dir.rglob("*.py")):
            tree = self._parse(path)

            for node in ast.walk(tree):
                line, column = self._loc(node)

                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if (
                            alias.name == "caselab_app"
                            or alias.name.startswith("caselab_app.")
                        ):
                            violations.append(
                                Violation(
                                    path,
                                    line,
                                    column,
                                    f"Import({alias.name})",
                                )
                            )

                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    if (
                        module == "caselab_app"
                        or module.startswith("caselab_app.")
                    ):
                        names = ", ".join(
                            alias.name for alias in node.names
                        )
                        violations.append(
                            Violation(
                                path,
                                line,
                                column,
                                f"ImportFrom({module}: {names})",
                            )
                        )

        return violations

    def _configure_namespace_call_violations(
        self,
    ) -> list[Violation]:
        violations: list[Violation] = []

        files = sorted(self.app_dir.rglob("*.py")) + self.main_scripts

        for path in files:
            tree = self._parse(path)

            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue

                line, column = self._loc(node.func)

                if (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "configure_namespace"
                ):
                    violations.append(
                        Violation(
                            path,
                            line,
                            column,
                            "Call(.configure_namespace())",
                        )
                    )

                elif (
                    isinstance(node.func, ast.Name)
                    and node.func.id == "configure_namespace"
                ):
                    violations.append(
                        Violation(
                            path,
                            line,
                            column,
                            "Call(configure_namespace())",
                        )
                    )

        return violations

    def test_r3_architecture_boundary(self) -> None:
        self.assertTrue(
            self.geometry_dir.is_dir(),
            f"Brak katalogu: {self.geometry_dir}",
        )
        self.assertTrue(
            self.app_dir.is_dir(),
            f"Brak katalogu: {self.app_dir}",
        )

        violations = (
            self._geometry_import_violations()
            + self._configure_namespace_call_violations()
        )

        if violations:
            ordered = sorted(
                violations,
                key=lambda item: (
                    str(item.path),
                    item.line,
                    item.column,
                    item.kind,
                ),
            )

            details = "\n".join(
                f"  - {item.format(self.project_root)}"
                for item in ordered
            )

            self.fail(
                "Naruszenie granicy architektonicznej R3.3.\n"
                "caselab_geometry nie może importować caselab_app, "
                "a warstwa aplikacji nie może wywoływać "
                "configure_namespace().\n"
                f"Znalezione naruszenia:\n{details}"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
