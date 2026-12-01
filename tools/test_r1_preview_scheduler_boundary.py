"""R1.3.2 — granica architektoniczna PreviewScheduler.

Test analizuje wyłącznie AST modułu caselab_core/preview_scheduler.py.
Rdzeń schedulera nie może bezpośrednio znać metod pętli Tkintera:
.after(), .after_cancel() ani .winfo_exists().
"""
from __future__ import annotations

import ast
import tokenize
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARGET = PROJECT_ROOT / "caselab_core" / "preview_scheduler.py"
FORBIDDEN_ATTRIBUTES = {"after", "after_cancel", "winfo_exists"}


def _find_forbidden_attribute_uses(path: Path) -> list[str]:
    with tokenize.open(path) as handle:
        source = handle.read()

    tree = ast.parse(source, filename=str(path))
    violations: list[tuple[int, int, str]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRIBUTES:
            violations.append((node.lineno, node.col_offset, node.attr))

    violations.sort()
    return [
        f"{path.relative_to(PROJECT_ROOT)}:{line}:{column + 1}: .{name}"
        for line, column, name in violations
    ]


class PreviewSchedulerBoundaryTests(unittest.TestCase):
    def test_preview_scheduler_does_not_use_tk_event_loop_attributes(self) -> None:
        self.assertTrue(TARGET.is_file(), f"Brak pliku: {TARGET}")

        violations = _find_forbidden_attribute_uses(TARGET)

        self.assertEqual(
            violations,
            [],
            "caselab_core/preview_scheduler.py nadal zna bezpośrednie API "
            "pętli Tkintera. Zabronione atrybuty: after, after_cancel, "
            "winfo_exists.\n  - " + "\n  - ".join(violations),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
