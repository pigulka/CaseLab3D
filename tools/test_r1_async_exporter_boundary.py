"""R1.4.2 — granica architektoniczna AsyncExporter.

caselab_core/async_exporter.py nie może używać bezpośrednio API Tkintera
widget.after(...). Test analizuje kod źródłowy przez AST i niczego nie importuje.
"""
from __future__ import annotations

import ast
import tokenize
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARGET = PROJECT_ROOT / "caselab_core" / "async_exporter.py"
FORBIDDEN_ATTRIBUTE = "after"


def _find_forbidden_after_uses(path: Path) -> list[str]:
    with tokenize.open(path) as handle:
        source = handle.read()

    tree = ast.parse(source, filename=str(path))
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == FORBIDDEN_ATTRIBUTE:
            violations.append(
                f"{path.relative_to(PROJECT_ROOT)}:{node.lineno}: .{node.attr}"
            )

    return sorted(violations)


class AsyncExporterBoundaryTests(unittest.TestCase):
    def test_async_exporter_does_not_use_tk_after_directly(self) -> None:
        self.assertTrue(TARGET.is_file(), f"Brak pliku: {TARGET}")

        violations = _find_forbidden_after_uses(TARGET)

        self.assertEqual(
            violations,
            [],
            "AsyncExporter nie może znać bezpośrednio widget.after(). "
            "Polling UI musi przechodzić przez neutralny adapter pętli zdarzeń:\n  - "
            + "\n  - ".join(violations),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
