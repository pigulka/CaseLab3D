from __future__ import annotations

import ast
import copy
import unittest
from pathlib import Path

from caselab_core.event_bus import EventBus
from caselab_core.facade import ProjectCoreFacade
from caselab_core.project_controller import ProjectController
from caselab_core.scad_service import ScadService

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    ROOT / "caselab_ui" / "preset_library_editor.py",
    ROOT / "caselab_ui" / "preview" / "interaction_controller.py",
    ROOT / "caselab_ui" / "preview" / "selected_dimension_overlay.py",
]
TRACKED_COLLECTIONS = {"holes", "text_items", "project_constraints", "constraints"}
MUTATING_METHODS = {"append", "extend", "insert", "pop", "remove", "clear", "sort", "reverse"}


class App:
    def __init__(self, holes=None, texts=None, constraints=None):
        self.holes = list(holes or [])
        self.text_items = list(texts or [])
        self.project_constraints = list(constraints or [])
        self.current_project_path = None


def controller() -> ProjectController:
    dummy = object()
    return ProjectController(
        core=ProjectCoreFacade(),
        scad_service=ScadService(generator=lambda params, mode: "// noop"),
        project_validation=dummy,
        assembly_validation=dummy,
        geometry_validation=dummy,
        event_bus=EventBus(),
    )


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _tracked_collection(expr: ast.AST) -> str | None:
    dotted = _dotted_name(expr)
    parts = dotted.split(".")
    if len(parts) >= 2 and parts[0] in {"self", "app"} and parts[-1] in TRACKED_COLLECTIONS:
        return dotted
    return None


def _direct_model_mutations(path: Path) -> list[tuple[int, str, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    offenders: set[tuple[int, str, str]] = set()

    # R4.4 final scanner: oprócz jawnego self/app.<collection>[i] śledzi też
    # proste aliasy typu ``holes = app.holes``. To zamyka obejście, które
    # pierwotny skaner R4.3 pomijał w helperach karty wymiarowej.
    scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for scope in scopes:
        aliases: dict[str, str] = {}
        for node in ast.walk(scope):
            if isinstance(node, ast.Assign):
                collection = _tracked_collection(node.value)
                if collection:
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            aliases[target.id] = collection

        for node in ast.walk(scope):
            targets: list[ast.AST] = []
            if isinstance(node, ast.Assign):
                targets = list(node.targets)
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
                targets = [node.target]
            elif isinstance(node, ast.Delete):
                targets = list(node.targets)
            for target in targets:
                if isinstance(target, ast.Subscript):
                    collection = _tracked_collection(target.value)
                    if collection:
                        offenders.add((node.lineno, "subscript_write", collection))
                    elif isinstance(target.value, ast.Name) and target.value.id in aliases:
                        offenders.add((node.lineno, "alias_subscript_write", aliases[target.value.id]))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr not in MUTATING_METHODS:
                    continue
                collection = _tracked_collection(node.func.value)
                if collection:
                    offenders.add((node.lineno, node.func.attr, collection))
                elif isinstance(node.func.value, ast.Name) and node.func.value.id in aliases:
                    offenders.add((node.lineno, f"alias_{node.func.attr}", aliases[node.func.value.id]))
    return sorted(offenders)


class TestR44PreviewPresetDecoupling(unittest.TestCase):
    def test_01_public_update_boundary_exists(self):
        self.assertTrue(callable(getattr(ProjectController, "update_model_item", None)))
        self.assertTrue(callable(getattr(ProjectController, "replace_model_collection", None)))

    def test_02_hole_update_uses_one_revision_and_one_event(self):
        c = controller()
        app = App(holes=[{"name": "A", "x": 1.0}, {"name": "B", "x": 2.0}])
        c.bind(app)
        identity = id(app.holes)
        seen = []
        token = c.events.subscribe("project.model.changed", seen.append, weak=False)
        try:
            item = copy.deepcopy(app.holes[1])
            item["x"] = 7.5
            result = c.update_model_item("holes", 1, item, source="R4.4:test:preview-hole")
        finally:
            c.events.unsubscribe(token)
        self.assertEqual(id(app.holes), identity)
        self.assertEqual(app.holes[1]["x"], 7.5)
        self.assertEqual(result.revision_after - result.revision_before, 1)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].payload["operation"], "update")
        self.assertEqual(seen[0].payload["collection"], "holes")

    def test_03_text_update_uses_one_revision_and_one_event(self):
        c = controller()
        app = App(texts=[{"text": "A", "x": 1.0}])
        c.bind(app)
        seen = []
        token = c.events.subscribe("project.model.changed", seen.append, weak=False)
        try:
            item = copy.deepcopy(app.text_items[0])
            item["x"] = 4.0
            result = c.update_model_item("texts", 0, item, source="R4.4:test:preview-text")
        finally:
            c.events.unsubscribe(token)
        self.assertEqual(app.text_items[0]["x"], 4.0)
        self.assertEqual(result.revision_after - result.revision_before, 1)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].payload["collection"], "texts")

    def test_04_preset_editor_has_no_direct_project_collection_mutation(self):
        self.assertEqual(_direct_model_mutations(TARGETS[0]), [])

    def test_05_preview_controllers_have_no_direct_project_collection_mutation(self):
        offenders = []
        for path in TARGETS[1:]:
            offenders.extend((path.name, *row) for row in _direct_model_mutations(path))
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
