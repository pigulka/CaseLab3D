"""R9.7I: regresja dla brakujących importów ujawnianych dopiero w ścieżkach runtime."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CASES = {
    "caselab_runtime/app_workflow_actions.py": {"json"},
    "caselab_runtime/calibration_control_center.py": {"sys"},
    "caselab_runtime/project_center_constraints.py": {"copy"},
    "caselab_ui/wizards/new_case_wizard.py": {"sys"},
}


def imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.update(alias.asname or alias.name for alias in node.names)
    return names


def qualified_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    return {
        node.value.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
    }


def test_required_runtime_modules_are_explicitly_imported():
    for relative, required in CASES.items():
        path = ROOT / relative
        imports = imported_names(path)
        used = qualified_names(path)
        assert required <= used, f"Test nie pokrywa realnego użycia w {relative}: {required - used}"
        assert required <= imports, f"Brak jawnego importu w {relative}: {required - imports}"


def test_app_workflow_path_dependency_is_explicit():
    path = ROOT / "caselab_runtime/app_workflow_actions.py"
    imports = imported_names(path)
    assert "Path" in imports


def test_project_release_hotfix_remains_present():
    path = ROOT / "caselab_runtime/project_releases.py"
    imports = imported_names(path)
    assert {"re", "copy"} <= imports


if __name__ == "__main__":
    test_required_runtime_modules_are_explicitly_imported()
    test_project_release_hotfix_remains_present()
    print("R9.7I runtime namespace hardening: PASS")
