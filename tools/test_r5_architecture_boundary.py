"""R5.2 — AST boundary dla pipeline'u eksportu CaseLab3D.

Test jest celowo statyczny: nie uruchamia Tkintera, OpenSCAD ani eksportu.
Przed R5.3 oczekiwany jest kontrolowany RED, który dokumentuje istniejące
sprzężenia warstwy eksportowej z UI, globalnym stanem aplikacji i
bezpośrednimi operacjami filesystemu omijającymi ExportFileSystemPort.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]

EXPORT_FILES = [
    PROJECT_ROOT / "caselab_core" / "async_exporter.py",
    PROJECT_ROOT / "caselab_core" / "scad_service.py",
    PROJECT_ROOT / "caselab_runtime" / "export_execution.py",
    PROJECT_ROOT / "caselab_runtime" / "print_package.py",
    PROJECT_ROOT / "caselab_runtime" / "openscad_runtime.py",
]
EXPORT_FILES += sorted(
    (PROJECT_ROOT / "caselab_runtime" / "export_execution_parts").glob("*.py")
)

ASYNC_EXPORTER = PROJECT_ROOT / "caselab_core" / "async_exporter.py"
EXPORT_PORT = PROJECT_ROOT / "caselab_core" / "export_port.py"


@dataclass(frozen=True)
class Violation:
    path: Path
    line: int
    column: int
    kind: str
    detail: str

    def format(self) -> str:
        relative = self.path.relative_to(PROJECT_ROOT)
        return (
            f"{relative}: linia {self.line}, kolumna {self.column}: "
            f"{self.kind} — {self.detail}"
        )


def _parse(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _loc(node: ast.AST) -> tuple[int, int]:
    return (
        int(getattr(node, "lineno", 0) or 0),
        int(getattr(node, "col_offset", 0) or 0) + 1,
    )


def _is_module(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(prefix + ".")


def _format_failure(title: str, violations: list[Violation]) -> str:
    ordered = sorted(
        violations,
        key=lambda item: (
            str(item.path), item.line, item.column, item.kind, item.detail
        ),
    )
    lines = "\n".join(f"  - {item.format()}" for item in ordered)
    return f"{title}\nLiczba naruszeń: {len(ordered)}\n{lines}"


class R5ArchitectureBoundaryTests(unittest.TestCase):
    """R5.2 — granice warstwy eksportu przed dekompozycją R5.3."""

    def test_export_pipeline_does_not_import_ui_or_tkinter(self) -> None:
        """Silnik eksportu nie powinien znać Tkintera ani caselab_ui."""
        violations: list[Violation] = []

        for path in EXPORT_FILES:
            tree = _parse(path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if _is_module(alias.name, "tkinter") or _is_module(
                            alias.name, "caselab_ui"
                        ):
                            line, col = _loc(node)
                            violations.append(
                                Violation(
                                    path, line, col,
                                    "UI_IMPORT",
                                    f"import {alias.name}",
                                )
                            )
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    if _is_module(module, "tkinter") or _is_module(
                        module, "caselab_ui"
                    ):
                        line, col = _loc(node)
                        names = ", ".join(alias.name for alias in node.names)
                        violations.append(
                            Violation(
                                path, line, col,
                                "UI_IMPORT",
                                f"from {module} import {names}",
                            )
                        )

        self.assertFalse(
            violations,
            _format_failure(
                "Warstwa eksportu importuje UI/Tkinter bezpośrednio.",
                violations,
            ),
        )

    def test_async_exporter_is_isolated_from_application_global_state(self) -> None:
        """AsyncExporter z R2 musi pozostać czystym orchestratorem portów."""
        tree = _parse(ASYNC_EXPORTER)
        violations: list[Violation] = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(
                        _is_module(alias.name, prefix)
                        for prefix in ("caselab_app", "caselab_ui", "tkinter")
                    ):
                        line, col = _loc(node)
                        violations.append(
                            Violation(
                                ASYNC_EXPORTER, line, col,
                                "ASYNC_APP_COUPLING", f"import {alias.name}",
                            )
                        )
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(
                    _is_module(module, prefix)
                    for prefix in ("caselab_app", "caselab_ui", "tkinter")
                ):
                    line, col = _loc(node)
                    violations.append(
                        Violation(
                            ASYNC_EXPORTER, line, col,
                            "ASYNC_APP_COUPLING", f"from {module} import ...",
                        )
                    )
            elif isinstance(node, ast.Attribute):
                if (
                    isinstance(node.value, ast.Name)
                    and node.value.id == "self"
                    and node.attr == "app"
                ):
                    line, col = _loc(node)
                    violations.append(
                        Violation(
                            ASYNC_EXPORTER, line, col,
                            "ASYNC_APP_COUPLING", "self.app",
                        )
                    )
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in {
                    "globals", "vars"
                }:
                    line, col = _loc(node)
                    violations.append(
                        Violation(
                            ASYNC_EXPORTER, line, col,
                            "ASYNC_GLOBAL_STATE", f"{node.func.id}()",
                        )
                    )

        self.assertFalse(
            violations,
            _format_failure(
                "AsyncExporter ma twardą zależność od stanu aplikacji.",
                violations,
            ),
        )

    def test_async_exporter_uses_explicit_filesystem_port(self) -> None:
        """R2 ExportFileSystemPort pozostaje jawną granicą AsyncExportera."""
        tree = _parse(ASYNC_EXPORTER)
        imported = False
        constructed = False

        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if module in {"export_port", "caselab_core.export_port"} or (
                    node.level == 1 and module == "export_port"
                ):
                    if any(
                        alias.name == "ExportFileSystemPort" for alias in node.names
                    ):
                        imported = True
            elif isinstance(node, ast.Call):
                if (
                    isinstance(node.func, ast.Name)
                    and node.func.id == "ExportFileSystemPort"
                ):
                    constructed = True

        self.assertTrue(
            imported,
            "async_exporter.py musi jawnie importować ExportFileSystemPort.",
        )
        self.assertTrue(
            constructed,
            "AsyncExporter musi konstruować jawny ExportFileSystemPort.",
        )

    def test_export_runtime_does_not_bind_or_proxy_application_globals(self) -> None:
        """Runtime eksportu nie powinien dziedziczyć namespace'u całej aplikacji."""
        violations: list[Violation] = []

        for path in EXPORT_FILES:
            tree = _parse(path)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    if any(alias.name == "*" for alias in node.names):
                        line, col = _loc(node)
                        violations.append(
                            Violation(
                                path, line, col,
                                "WILDCARD_IMPORT",
                                f"from {module or '<relative>'} import *",
                            )
                        )
                    if _is_module(module, "caselab_app"):
                        line, col = _loc(node)
                        names = ", ".join(alias.name for alias in node.names)
                        violations.append(
                            Violation(
                                path, line, col,
                                "APP_LAYER_IMPORT",
                                f"from {module} import {names}",
                            )
                        )
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        if _is_module(alias.name, "caselab_app"):
                            line, col = _loc(node)
                            violations.append(
                                Violation(
                                    path, line, col,
                                    "APP_LAYER_IMPORT",
                                    f"import {alias.name}",
                                )
                            )
                elif isinstance(node, ast.FunctionDef):
                    if node.name in {
                        "bind_app_globals", "__getattr__", "__setattr__",
                        "_bind_required_app_globals",
                    }:
                        line, col = _loc(node)
                        violations.append(
                            Violation(
                                path, line, col,
                                "IMPLICIT_APP_STATE_API",
                                f"def {node.name}(...) ",
                            )
                        )
                elif isinstance(node, ast.Attribute):
                    if (
                        isinstance(node.value, ast.Name)
                        and node.value.id == "self"
                        and node.attr == "app"
                    ):
                        line, col = _loc(node)
                        violations.append(
                            Violation(
                                path, line, col,
                                "APP_STATE_PROXY",
                                "self.app",
                            )
                        )
                elif isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id in {
                        "globals", "vars"
                    }:
                        line, col = _loc(node)
                        violations.append(
                            Violation(
                                path, line, col,
                                "DYNAMIC_NAMESPACE",
                                f"{node.func.id}()",
                            )
                        )

        self.assertFalse(
            violations,
            _format_failure(
                "Runtime eksportu używa niejawnego stanu/namespace'u aplikacji.",
                violations,
            ),
        )

    def test_export_filesystem_mutations_go_through_export_filesystem_port(self) -> None:
        """Mutujące I/O poza export_port.py jest długiem do usunięcia w R5.3."""
        violations: list[Violation] = []
        path_mutators = {
            "mkdir", "unlink", "write_text", "write_bytes", "touch", "rmdir"
        }
        os_mutators = {"replace", "remove", "rename", "unlink", "makedirs"}

        for path in EXPORT_FILES:
            if path == EXPORT_PORT:
                continue
            tree = _parse(path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "tempfile":
                            line, col = _loc(node)
                            violations.append(
                                Violation(
                                    path, line, col,
                                    "FILESYSTEM_BYPASS",
                                    "import tempfile",
                                )
                            )
                elif isinstance(node, ast.ImportFrom):
                    if (node.module or "") == "tempfile":
                        line, col = _loc(node)
                        violations.append(
                            Violation(
                                path, line, col,
                                "FILESYSTEM_BYPASS",
                                "from tempfile import ...",
                            )
                        )
                elif isinstance(node, ast.Call):
                    func = node.func
                    if isinstance(func, ast.Attribute):
                        if (
                            isinstance(func.value, ast.Name)
                            and func.value.id == "tempfile"
                        ):
                            line, col = _loc(func)
                            violations.append(
                                Violation(
                                    path, line, col,
                                    "FILESYSTEM_BYPASS",
                                    f"tempfile.{func.attr}()",
                                )
                            )
                        elif (
                            isinstance(func.value, ast.Name)
                            and func.value.id == "os"
                            and func.attr in os_mutators
                        ):
                            line, col = _loc(func)
                            violations.append(
                                Violation(
                                    path, line, col,
                                    "FILESYSTEM_BYPASS",
                                    f"os.{func.attr}()",
                                )
                            )
                        elif func.attr in path_mutators:
                            line, col = _loc(func)
                            violations.append(
                                Violation(
                                    path, line, col,
                                    "FILESYSTEM_BYPASS",
                                    f".{func.attr}()",
                                )
                            )

        self.assertFalse(
            violations,
            _format_failure(
                "Mutujące operacje plikowe omijają ExportFileSystemPort.",
                violations,
            ),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
