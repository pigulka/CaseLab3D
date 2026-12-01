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
HW = ROOT / "caselab_ui" / "tabs" / "hardware_tabs.py"
HW_FILES = [HW, *sorted((ROOT / "caselab_ui" / "tabs" / "hardware").glob("*.py"))]
WIZARDS = [
    ROOT / "caselab_ui" / "wizards" / "new_case_wizard.py",
    ROOT / "caselab_ui" / "wizards" / "new_case_wizard_v2.py",
    ROOT / "caselab_ui" / "wizards" / "wizard2_bridge_drift_manager.py",
]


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


def _direct_hole_mutations(path: Path, owner: str) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Assign):
            targets = list(node.targets)
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            targets = [node.target]
        elif isinstance(node, ast.Delete):
            targets = list(node.targets)
        for target in targets:
            if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Attribute):
                base = target.value
                if isinstance(base.value, ast.Name) and base.value.id == owner and base.attr == "holes":
                    found.append((node.lineno, "subscript"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr not in {"append", "extend", "insert", "pop", "remove", "clear"}:
                continue
            base = node.func.value
            if isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name):
                if base.value.id == owner and base.attr == "holes":
                    found.append((node.lineno, node.func.attr))
    return sorted(found)


class TestR43WizardHardwareDecoupling(unittest.TestCase):
    def test_01_public_replace_boundary_exists(self):
        self.assertTrue(callable(getattr(ProjectController, "replace_model_collection", None)))

    def test_02_replace_preserves_identity_and_emits_one_event(self):
        c = controller()
        app = App(holes=[{"name": "A", "x": 1.0}, {"name": "B", "x": 2.0}])
        c.bind(app)
        identity = id(app.holes)
        seen = []
        token = c.events.subscribe("project.model.changed", seen.append, weak=False)
        try:
            result = c.replace_model_collection(
                "holes",
                [{"name": "A", "x": 10.0}, {"name": "C", "x": 3.0}],
                app=app,
                source="R4.3:test",
            )
        finally:
            c.events.unsubscribe(token)
        self.assertEqual(id(app.holes), identity)
        self.assertEqual(app.holes, [{"name": "A", "x": 10.0}, {"name": "C", "x": 3.0}])
        self.assertTrue(result.changed)
        self.assertEqual(result.revision_after - result.revision_before, 1)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].payload["operation"], "replace")
        self.assertEqual(seen[0].payload["collection"], "holes")

    def test_03_replace_noop_is_silent_and_deterministic(self):
        c = controller()
        source = [{"name": "A", "x": 1.0}, {"name": "B", "x": 2.0}]
        app = App(holes=copy.deepcopy(source))
        c.bind(app)
        before_revision = c.core.state.revision
        result = c.replace_model_collection("holes", copy.deepcopy(source), app=app, source="R4.3:test")
        self.assertFalse(result.changed)
        self.assertEqual(c.core.state.revision, before_revision)
        self.assertEqual(
            [event for event in c.events.history() if event.topic == "project.model.changed"],
            [],
        )

    def test_04_remaining_hardware_tabs_do_not_mutate_self_holes_directly(self):
        # R9.12I: hardware_tabs.py podzielony na caselab_ui/tabs/hardware/*.py.
        offenders = []
        for path in HW_FILES:
            offenders.extend(_direct_hole_mutations(path, "self"))
        self.assertEqual(offenders, [])

    def test_05_wizards_do_not_bypass_controller_for_holes_or_texts(self):
        offenders = []
        for path in WIZARDS:
            offenders.extend((path.name, line, kind) for line, kind in _direct_hole_mutations(path, "app"))
            text = path.read_text(encoding="utf-8")
            for needle in (
                "app.project_core.replace_holes(",
                "app.project_core.replace_texts(",
                "app.holes[:] =",
            ):
                if needle in text:
                    offenders.append((path.name, 0, needle))
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
