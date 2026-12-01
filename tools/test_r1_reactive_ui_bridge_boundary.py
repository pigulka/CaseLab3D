import ast
from pathlib import Path
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ReactiveUiBridgeBoundaryTests(unittest.TestCase):
    """
    Test AST sprawdzający granicę architektoniczną R1.5:
    Wewnątrz caselab_core/ nie może znajdować się klasa ReactiveUiBridge.
    Przed przeniesieniem bridge'a do caselab_ui test MUSI zwracać FAIL (RED).
    """

    def setUp(self):
        self.target_file = PROJECT_ROOT / "caselab_core" / "reactive_events.py"

    def test_caselab_core_reactive_events_does_not_contain_ui_bridge(self):
        self.assertTrue(
            self.target_file.exists(),
            f"Plik {self.target_file} nie istnieje!",
        )

        source_code = self.target_file.read_text(encoding="utf-8")
        tree = ast.parse(source_code, filename=str(self.target_file))

        defined_classes = [
            node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
        ]

        self.assertNotIn(
            "ReactiveUiBridge",
            defined_classes,
            (
                "Naruszenie granicy architektonicznej R1.5: "
                "Klasa ReactiveUiBridge nadal znajduje się w caselab_core/reactive_events.py! "
                "Powinna zostać przeniesiona do warstwy caselab_ui."
            ),
        )


if __name__ == "__main__":
    unittest.main()