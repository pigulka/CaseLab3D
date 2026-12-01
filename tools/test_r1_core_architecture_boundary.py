"""R1.2.2: granica architektoniczna pakietu caselab_core.

Test analizuje kod źródłowy przez AST, bez importowania modułów produkcyjnych.
Chroni zasadę: caselab_core nie może zależeć od Tkintera ani warstw UI/runtime.
"""
from __future__ import annotations

import ast
import tokenize
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORE_DIR = PROJECT_ROOT / "caselab_core"
FORBIDDEN_ROOTS = ("tkinter", "caselab_ui", "caselab_runtime")


def _is_forbidden(module_name: str) -> bool:
    """Zwraca True dla pakietu zabronionego i wszystkich jego podmodułów."""
    return any(
        module_name == root or module_name.startswith(root + ".")
        for root in FORBIDDEN_ROOTS
    )


def _collect_forbidden_imports(path: Path) -> list[str]:
    """Zbiera czytelne opisy zabronionych importów z jednego pliku Python."""
    with tokenize.open(path) as handle:
        source = handle.read()

    tree = ast.parse(source, filename=str(path))
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _is_forbidden(alias.name):
                    violations.append(
                        f"{path.relative_to(PROJECT_ROOT)}:{node.lineno}: import {alias.name}"
                    )

        elif isinstance(node, ast.ImportFrom):
            module_name = node.module or ""

            if _is_forbidden(module_name):
                imported_names = ", ".join(alias.name for alias in node.names)
                violations.append(
                    f"{path.relative_to(PROJECT_ROOT)}:{node.lineno}: "
                    f"from {module_name} import {imported_names}"
                )
                continue

            # Chroni także zapis w rodzaju: from .. import caselab_ui
            if not module_name:
                for alias in node.names:
                    if _is_forbidden(alias.name):
                        violations.append(
                            f"{path.relative_to(PROJECT_ROOT)}:{node.lineno}: "
                            f"relative import {alias.name}"
                        )

    return violations


class CoreArchitectureBoundaryTests(unittest.TestCase):
    def test_caselab_core_has_no_tkinter_ui_or_runtime_imports(self):
        """caselab_core musi pozostać niezależny od UI i runtime."""
        self.assertTrue(CORE_DIR.is_dir(), f"Brak katalogu: {CORE_DIR}")

        python_files = sorted(CORE_DIR.rglob("*.py"))
        self.assertTrue(python_files, f"Brak plików Python w: {CORE_DIR}")

        violations: list[str] = []
        for path in python_files:
            violations.extend(_collect_forbidden_imports(path))

        self.assertEqual(
            violations,
            [],
            "Naruszono granicę architektoniczną caselab_core. "
            "Zabronione są importy tkinter, caselab_ui i caselab_runtime:\n  - "
            + "\n  - ".join(violations),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
