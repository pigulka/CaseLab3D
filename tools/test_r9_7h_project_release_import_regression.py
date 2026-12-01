"""R9.7H — regression tests for ProjectReleaseController runtime globals.

The Windows log from 2026-09-29 exposed a NameError in release documentation
and release manager paths.  These tests execute the affected filename/root
paths and statically guard all module-level globals used by this controller.
"""
from __future__ import annotations

import builtins
import symtable
from pathlib import Path

from caselab_runtime.project_releases import ProjectReleaseController

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "caselab_runtime" / "project_releases.py"


class _FakeApp:
    def __init__(self, out_dir: Path):
        self._out_dir = out_dir

    def safe_project_file_stem(self):
        return "Projekt próbny 01"

    def get_base_filename(self):
        return "Projekt próbny 01"

    def get_output_dir_safe(self):
        return self._out_dir

    def _atomic_write_text_file(self, path, text):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _atomic_write_json_file(self, path, data):
        import json
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _unresolved_module_globals(source: str) -> set[str]:
    table = symtable.symtable(source, str(SRC), "exec")
    module_defs = {
        symbol.get_name()
        for symbol in table.get_symbols()
        if symbol.is_imported() or symbol.is_assigned() or symbol.is_namespace()
    }
    referenced_globals: set[str] = set()

    def walk(node):
        for symbol in node.get_symbols():
            if symbol.is_referenced() and symbol.is_global():
                referenced_globals.add(symbol.get_name())
        for child in node.get_children():
            walk(child)

    walk(table)
    return referenced_globals - module_defs - set(dir(builtins))


def test_r97h_project_release_controller_has_no_missing_runtime_globals():
    unresolved = _unresolved_module_globals(SRC.read_text(encoding="utf-8"))
    assert "re" not in unresolved
    assert "copy" not in unresolved
    assert "APP_VERSION_LABEL" not in unresolved
    assert unresolved == set(), f"unresolved module globals: {sorted(unresolved)}"


def test_r97h_release_root_sanitization_executes_without_nameerror(tmp_path):
    controller = ProjectReleaseController(_FakeApp(tmp_path))
    root = controller._project_release_root()
    assert root.parent == tmp_path / "RELEASES"
    assert root.name == "Projekt_pr_bny_01"


def test_r97h_release_documentation_filename_sanitization_executes(monkeypatch, tmp_path):
    controller = ProjectReleaseController(_FakeApp(tmp_path))
    monkeypatch.setattr(
        ProjectReleaseController,
        "_build_project_release_documentation",
        lambda self, params=None: (
            {"project_name": "Projekt próbny 01"},
            "DOKUMENTACJA\n",
            "WALIDACJA\n",
        ),
    )
    paths, data, release_text = controller._write_project_release_documentation(
        tmp_path, params={}, base_name="Projekt próbny 01"
    )
    assert [p.name for p in paths] == [
        "Projekt_pr_bny_01_DOKUMENTACJA_WYDANIA.txt",
        "Projekt_pr_bny_01_DOKUMENTACJA_WYDANIA.json",
        "Projekt_pr_bny_01_WALIDACJA_ZLOZENIA.txt",
    ]
    assert all(p.is_file() for p in paths)
    assert data["project_name"] == "Projekt próbny 01"
    assert release_text == "DOKUMENTACJA\n"
