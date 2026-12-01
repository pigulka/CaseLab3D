"""R6.1 — pełnosystemowy guardrail architektury CaseLab3D.

Test jest wyłącznie statycznym audytem AST. Nie importuje modułów produkcyjnych,
nie uruchamia Tkintera/OpenSCAD i nie modyfikuje kodu aplikacji.

Sprawdzane granice:
1. caselab_core nie może zależeć od App/UI/Runtime ani Tkintera.
2. caselab_runtime nie może zależeć od App/UI/Tkinter; komunikacja ma iść przez
   jawne porty/konteksty.
3. warstwa GUI (caselab_ui; historyczna nazwa caselab_gui jest również
   obsługiwana) nie może sięgać bezpośrednio do domeny/runtime. Dozwolone
   przejścia to Event Bus / UI State Manager / UI Event Dispatcher.
4. surowe mutujące I/O ma występować wyłącznie w jawnych adapterach I/O.
5. rdzeń obliczeniowy i silnik eksportu nie mogą importować Tkinter/GUI.

R6.1 jest guardrailem repozytoryjnym: jeśli istnieje legacy coupling, test ma
zwrócić czytelny RED z plikiem i numerem linii, zamiast go ukrywać.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
import unittest
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PACKAGE_DIRS = {
    "core": PROJECT_ROOT / "caselab_core",
    "runtime": PROJECT_ROOT / "caselab_runtime",
    "app": PROJECT_ROOT / "caselab_app",
}

if (PROJECT_ROOT / "caselab_gui").is_dir():
    GUI_PACKAGE_NAME = "caselab_gui"
    GUI_DIR = PROJECT_ROOT / "caselab_gui"
else:
    # Aktualna baza CaseLab3D używa nazwy caselab_ui.
    GUI_PACKAGE_NAME = "caselab_ui"
    GUI_DIR = PROJECT_ROOT / "caselab_ui"

# Jawne miejsca, których odpowiedzialnością jest fizyczna mutacja storage.
# Wszystkie pozostałe moduły powinny używać portu/repository zamiast surowego
# pathlib/os/shutil/tempfile.
DESIGNATED_IO_ADAPTERS = {
    Path("caselab_core/export_port.py"),
    Path("caselab_core/project_repository.py"),
    Path("caselab_core/io_port.py"),
    Path("caselab_runtime/project_persistence.py"),
    Path("caselab_runtime/project_recovery.py"),
    Path("caselab_runtime/app_config_workspace.py"),
}

# Warstwa GUI może znać wyłącznie te jawne mosty z composition root.
ALLOWED_GUI_APP_IMPORTS = {
    "caselab_app.ui_state_manager",
    "caselab_app.ui_event_dispatcher",
}

# Event bus jest jedynym dozwolonym bezpośrednim importem Core z UI.
ALLOWED_GUI_CORE_IMPORTS = {
    "caselab_core.event_bus",
}

# Moduły należące do silnika eksportu/obliczeń, które po R5 mają być wolne od
# Tk/GUI niezależnie od pozostałego legacy runtime.
EXPORT_ENGINE_PREFIXES = (
    "caselab_core/async_exporter.py",
    "caselab_core/export_port.py",
    "caselab_core/scad_engine_port.py",
    "caselab_core/scad_service.py",
    "caselab_runtime/export_context.py",
    "caselab_runtime/export_execution.py",
    "caselab_runtime/export_execution_parts/",
    "caselab_runtime/export_ui_port.py",
    "caselab_runtime/openscad_runtime.py",
    "caselab_runtime/print_package.py",
)


@dataclass(frozen=True, order=True)
class Violation:
    category: str
    path: Path
    line: int
    column: int
    detail: str

    def format(self) -> str:
        return (
            f"{self.path.as_posix()}:{self.line}:{self.column} "
            f"[{self.category}] {self.detail}"
        )


def _python_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(directory.rglob("*.py"))


def _relative(path: Path) -> Path:
    return path.relative_to(PROJECT_ROOT)


def _parse(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _location(node: ast.AST) -> tuple[int, int]:
    return (
        int(getattr(node, "lineno", 0) or 0),
        int(getattr(node, "col_offset", 0) or 0) + 1,
    )


def _iter_imports(path: Path) -> Iterable[tuple[ast.AST, str]]:
    tree = _parse(path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node, alias.name
        elif isinstance(node, ast.ImportFrom):
            yield node, node.module or ""


def _module_matches(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(prefix + ".")


def _core_layer_violations() -> list[Violation]:
    violations: list[Violation] = []
    forbidden = ("caselab_app", GUI_PACKAGE_NAME, "caselab_runtime", "tkinter")

    for path in _python_files(PACKAGE_DIRS["core"]):
        for node, module in _iter_imports(path):
            if any(_module_matches(module, prefix) for prefix in forbidden):
                line, col = _location(node)
                violations.append(
                    Violation(
                        "CORE_LAYER",
                        _relative(path),
                        line,
                        col,
                        f"niedozwolony import {module!r}",
                    )
                )
    return violations


def _runtime_layer_violations() -> list[Violation]:
    violations: list[Violation] = []
    forbidden = ("caselab_app", GUI_PACKAGE_NAME, "tkinter")

    for path in _python_files(PACKAGE_DIRS["runtime"]):
        for node, module in _iter_imports(path):
            if any(_module_matches(module, prefix) for prefix in forbidden):
                line, col = _location(node)
                violations.append(
                    Violation(
                        "RUNTIME_LAYER",
                        _relative(path),
                        line,
                        col,
                        f"runtime zależy bezpośrednio od {module!r}",
                    )
                )
    return violations


def _gui_layer_violations() -> list[Violation]:
    violations: list[Violation] = []

    for path in _python_files(GUI_DIR):
        for node, module in _iter_imports(path):
            forbidden_detail: str | None = None

            if _module_matches(module, "caselab_geometry"):
                forbidden_detail = f"GUI importuje geometrię bezpośrednio: {module!r}"
            elif _module_matches(module, "caselab_runtime"):
                forbidden_detail = f"GUI importuje runtime bezpośrednio: {module!r}"
            elif _module_matches(module, "caselab_core"):
                if not any(
                    _module_matches(module, allowed)
                    for allowed in ALLOWED_GUI_CORE_IMPORTS
                ):
                    forbidden_detail = f"GUI omija Event Bus i importuje Core: {module!r}"
            elif _module_matches(module, "caselab_app"):
                if not any(
                    _module_matches(module, allowed)
                    for allowed in ALLOWED_GUI_APP_IMPORTS
                ):
                    forbidden_detail = (
                        "GUI omija UIStateManager/UIEventDispatcher i importuje App: "
                        f"{module!r}"
                    )

            if forbidden_detail:
                line, col = _location(node)
                violations.append(
                    Violation(
                        "GUI_LAYER",
                        _relative(path),
                        line,
                        col,
                        forbidden_detail,
                    )
                )
    return violations


def _alias_map(tree: ast.AST) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                aliases[alias.asname or alias.name] = (
                    f"{module}.{alias.name}" if module else alias.name
                )
    return aliases


def _call_name(node: ast.AST, aliases: dict[str, str]) -> str | None:
    if isinstance(node, ast.Name):
        return aliases.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        base = _call_name(node.value, aliases)
        if base:
            return f"{base}.{node.attr}"
    return None


def _write_mode(call: ast.Call) -> str | None:
    mode: object | None = None
    if len(call.args) >= 2 and isinstance(call.args[1], ast.Constant):
        mode = call.args[1].value
    for keyword in call.keywords:
        if keyword.arg == "mode" and isinstance(keyword.value, ast.Constant):
            mode = keyword.value.value
    return mode if isinstance(mode, str) else None


def _filesystem_mutation_violations() -> list[Violation]:
    """Wykrywa surowe mutujące I/O poza wyznaczonymi adapterami.

    Celowo nie flagujemy metod portu typu ``fs.store_text()`` czy
    ``storage.publish()``. Szukamy niskopoziomowych pathlib/os/shutil/tempfile
    oraz builtin ``open`` w trybie zapisu.
    """

    violations: list[Violation] = []
    path_mutators = {
        "write_text",
        "write_bytes",
        "mkdir",
        "unlink",
        "rmdir",
        "rename",
        "touch",
        "chmod",
        "symlink_to",
        "hardlink_to",
    }
    os_mutators = {
        "os.remove",
        "os.unlink",
        "os.rename",
        "os.replace",
        "os.mkdir",
        "os.makedirs",
        "os.rmdir",
        "os.removedirs",
    }
    shutil_mutators = {
        "shutil.copy",
        "shutil.copy2",
        "shutil.copyfile",
        "shutil.copytree",
        "shutil.move",
        "shutil.rmtree",
    }
    tempfile_mutators = {
        "tempfile.mkstemp",
        "tempfile.mkdtemp",
        "tempfile.NamedTemporaryFile",
        "tempfile.TemporaryDirectory",
    }

    scan_dirs = [PACKAGE_DIRS["core"], PACKAGE_DIRS["runtime"], PACKAGE_DIRS["app"], GUI_DIR]
    for directory in scan_dirs:
        for path in _python_files(directory):
            rel = _relative(path)
            if rel in DESIGNATED_IO_ADAPTERS:
                continue

            tree = _parse(path)
            aliases = _alias_map(tree)

            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue

                call_name = _call_name(node.func, aliases)
                detail: str | None = None

                if isinstance(node.func, ast.Attribute) and node.func.attr in path_mutators:
                    # Metody ExportFileSystemPort mają inne nazwy API
                    # (store_text/ensure_dir/delete_path itd.), więc surowe
                    # write_text/mkdir/unlink są traktowane jako pathlib/raw I/O.
                    detail = f"surowe mutujące I/O: .{node.func.attr}()"
                elif call_name in os_mutators | shutil_mutators | tempfile_mutators:
                    detail = f"surowe mutujące I/O: {call_name}()"
                elif call_name in {"open", "builtins.open"}:
                    mode = _write_mode(node)
                    if mode and any(flag in mode for flag in ("w", "a", "x", "+")):
                        detail = f"surowe mutujące I/O: open(mode={mode!r})"

                if detail:
                    line, col = _location(node)
                    violations.append(
                        Violation(
                            "FILESYSTEM_IO",
                            rel,
                            line,
                            col,
                            detail,
                        )
                    )

    return violations


def _compute_export_gui_import_violations() -> list[Violation]:
    violations: list[Violation] = []

    for directory in (PACKAGE_DIRS["core"], PACKAGE_DIRS["runtime"]):
        for path in _python_files(directory):
            rel_text = _relative(path).as_posix()
            is_export_engine = rel_text.startswith("caselab_core/") or any(
                rel_text == prefix or rel_text.startswith(prefix)
                for prefix in EXPORT_ENGINE_PREFIXES
            )
            if not is_export_engine:
                continue

            for node, module in _iter_imports(path):
                if (
                    _module_matches(module, "tkinter")
                    or _module_matches(module, GUI_PACKAGE_NAME)
                ):
                    line, col = _location(node)
                    violations.append(
                        Violation(
                            "COMPUTE_GUI_IMPORT",
                            _relative(path),
                            line,
                            col,
                            f"silnik obliczeń/eksportu importuje {module!r}",
                        )
                    )
    return violations


def collect_guardrail_violations() -> dict[str, list[Violation]]:
    return {
        "core_layer": sorted(_core_layer_violations()),
        "runtime_layer": sorted(_runtime_layer_violations()),
        "gui_layer": sorted(_gui_layer_violations()),
        "filesystem_io": sorted(_filesystem_mutation_violations()),
        "compute_gui_imports": sorted(_compute_export_gui_import_violations()),
    }


def _failure_message(title: str, violations: list[Violation]) -> str:
    if not violations:
        return ""
    lines = [f"{title}: {len(violations)} naruszeń"]
    lines.extend(f"  - {item.format()}" for item in violations)
    return "\n".join(lines)


class FullSystemArchitectureGuardrailTests(unittest.TestCase):
    maxDiff = None

    def test_core_has_no_upward_ui_app_or_runtime_dependencies(self) -> None:
        violations = _core_layer_violations()
        self.assertFalse(
            violations,
            _failure_message("CORE_LAYER", violations),
        )

    def test_runtime_depends_on_explicit_ports_not_app_ui_or_tkinter(self) -> None:
        violations = _runtime_layer_violations()
        self.assertFalse(
            violations,
            _failure_message("RUNTIME_LAYER", violations),
        )

    def test_gui_accesses_domain_only_through_event_bus_or_state_manager(self) -> None:
        violations = _gui_layer_violations()
        self.assertFalse(
            violations,
            _failure_message("GUI_LAYER", violations),
        )

    def test_mutating_filesystem_io_is_confined_to_designated_adapters(self) -> None:
        violations = _filesystem_mutation_violations()
        self.assertFalse(
            violations,
            _failure_message("FILESYSTEM_IO", violations),
        )

    def test_compute_and_export_engine_do_not_import_tkinter_or_gui(self) -> None:
        violations = _compute_export_gui_import_violations()
        self.assertFalse(
            violations,
            _failure_message("COMPUTE_GUI_IMPORT", violations),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
