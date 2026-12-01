"""R4.2 AST boundary for the CaseLab UI/controller layer.

This test is intentionally RED on the R3.7 baseline.  It freezes the
architectural debt that R4.3 is expected to remove without importing Tkinter,
starting CaseLabApp, or running OpenSCAD.

Scope is deliberately narrow and actionable:
- ``caselab_app/controller_delegates.py``
- ``caselab_app/runtime_controller_registry.py``

Boundaries checked:
1. controller/delegate modules must not rely on ``foundation import *`` or
   unresolved module globals supplied implicitly by that wildcard import;
2. controller delegates must not import concrete ``caselab_ui`` views/builders
   directly inside entry-point methods;
3. key UI/export/dimension events must cross an explicit dispatcher/event-bus
   boundary instead of calling concrete controllers directly;
4. the delegate layer must not own mutable UI runtime state directly;
5. raw Tk widget state must not be mutated from the delegate layer.

R4.2 does not modify production code.  The failing report is the worklist for
R4.3.
"""

from __future__ import annotations

import ast
import builtins
from dataclasses import dataclass
from pathlib import Path
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONTROLLER_DELEGATES = PROJECT_ROOT / "caselab_app" / "controller_delegates.py"
CONTROLLER_REGISTRY = PROJECT_ROOT / "caselab_app" / "runtime_controller_registry.py"
CONTROLLER_LAYER_FILES = (CONTROLLER_DELEGATES, CONTROLLER_REGISTRY)


# Entry points protected by the R4.1 behavioural contract.  R4.3 is expected
# to preserve their public signatures while routing the event through an
# explicit dispatcher/event-bus boundary.
DISPATCH_REQUIRED_ENTRY_POINTS = {
    # project dimensions / preview refresh
    "_on_total_case_height_changed",
    "_on_lower_half_height_changed",
    "_on_upper_half_height_changed",
    "on_shell_construction_mode_changed",
    "schedule_preview_update",
    "schedule_desktop_web_sync",
    "draw_preview",
    "request_preview_refresh",
    "draw_preview_3d",
    # export / SCAD generation paths frozen by R4.1
    "generate_scad_for_mode",
    "generate_png_preview_file",
    "generate_assembly_side_png_views",
    "generate_complete_stl_set",
    "run_openscad_stl_export",
    "generate_print_package_basic",
}


# Generic names accepted as a future explicit event boundary.  The test does
# not prescribe one concrete implementation; EventBus, ReactiveUiBridge or a
# dedicated UiEventDispatcher can satisfy the architecture.
DISPATCH_MARKERS = {
    "dispatch",
    "dispatcher",
    "emit",
    "event_bus",
    "publish",
    "reactive_ui",
    "ui_event_dispatcher",
}


TK_WIDGET_MUTATORS = {
    "set",
    "configure",
    "config",
    "delete",
    "insert",
    "selection_set",
    "selection_clear",
    "current",
    "state",
    "item",
    "see",
    "focus_set",
    "grid",
    "pack",
    "place",
    "destroy",
}


@dataclass(frozen=True)
class Violation:
    path: Path
    line: int
    column: int
    kind: str
    detail: str

    def render(self) -> str:
        try:
            relative = self.path.relative_to(PROJECT_ROOT)
        except ValueError:
            relative = self.path
        return (
            f"{relative}: line {self.line}, col {self.column}: "
            f"{self.kind}: {self.detail}"
        )


def _parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _location(node: ast.AST) -> tuple[int, int]:
    return (
        int(getattr(node, "lineno", 0) or 0),
        int(getattr(node, "col_offset", 0) or 0) + 1,
    )


def _module_explicit_bindings(tree: ast.Module) -> set[str]:
    """Names explicitly defined/imported at module scope.

    Import-star is intentionally *not* considered a binding.  Any symbol that
    only works because of ``from foundation import *`` therefore remains
    visible to the boundary test as an implicit dependency.
    """
    names: set[str] = set()

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name != "*":
                    names.add(alias.asname or alias.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for child in ast.walk(target):
                    if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
                        names.add(child.id)

    return names


def _function_local_bindings(function: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    names = {
        arg.arg
        for arg in (
            list(function.args.posonlyargs)
            + list(function.args.args)
            + list(function.args.kwonlyargs)
        )
    }
    if function.args.vararg is not None:
        names.add(function.args.vararg.arg)
    if function.args.kwarg is not None:
        names.add(function.args.kwarg.arg)

    class LocalBindingVisitor(ast.NodeVisitor):
        def visit_Name(self, node: ast.Name) -> None:
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                names.add(node.id)

        def visit_Import(self, node: ast.Import) -> None:
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".", 1)[0])

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            for alias in node.names:
                if alias.name != "*":
                    names.add(alias.asname or alias.name)

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            if node is function:
                self.generic_visit(node)
            else:
                names.add(node.name)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            if node is function:
                self.generic_visit(node)
            else:
                names.add(node.name)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            names.add(node.name)

    LocalBindingVisitor().visit(function)
    return names


def _implicit_global_violations(path: Path) -> list[Violation]:
    tree = _parse(path)
    module_bindings = _module_explicit_bindings(tree)
    builtin_names = set(dir(builtins))
    first_use: dict[str, ast.Name] = {}

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        local_bindings = _function_local_bindings(node)
        for child in ast.walk(node):
            if not isinstance(child, ast.Name) or not isinstance(child.ctx, ast.Load):
                continue
            name = child.id
            if name in local_bindings or name in module_bindings or name in builtin_names:
                continue
            previous = first_use.get(name)
            if previous is None or (child.lineno, child.col_offset) < (
                previous.lineno,
                previous.col_offset,
            ):
                first_use[name] = child

    violations: list[Violation] = []
    for name, node in sorted(first_use.items()):
        line, column = _location(node)
        violations.append(
            Violation(
                path,
                line,
                column,
                "ImplicitGlobalDependency",
                f"'{name}' is used without an explicit definition/import",
            )
        )
    return violations


def _wildcard_import_violations(path: Path) -> list[Violation]:
    violations: list[Violation] = []
    for node in ast.walk(_parse(path)):
        if not isinstance(node, ast.ImportFrom):
            continue
        if not any(alias.name == "*" for alias in node.names):
            continue
        line, column = _location(node)
        violations.append(
            Violation(
                path,
                line,
                column,
                "WildcardImport",
                f"from {node.module or '<relative>'} import *",
            )
        )
    return violations


def _direct_ui_import_violations(path: Path) -> list[Violation]:
    violations: list[Violation] = []
    for node in ast.walk(_parse(path)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "caselab_ui" or alias.name.startswith("caselab_ui."):
                    line, column = _location(node)
                    violations.append(
                        Violation(
                            path,
                            line,
                            column,
                            "DirectUiImport",
                            f"import {alias.name}",
                        )
                    )
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module == "caselab_ui" or module.startswith("caselab_ui."):
                line, column = _location(node)
                imported = ", ".join(alias.name for alias in node.names)
                violations.append(
                    Violation(
                        path,
                        line,
                        column,
                        "DirectUiImport",
                        f"from {module} import {imported}",
                    )
                )
    return violations


def _method_map(path: Path) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    tree = _parse(path)
    result: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result.setdefault(node.name, node)
    return result


def _uses_dispatch_boundary(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for node in ast.walk(function):
        if isinstance(node, ast.Attribute) and node.attr in DISPATCH_MARKERS:
            return True
        if isinstance(node, ast.Name) and node.id in DISPATCH_MARKERS:
            return True
    return False


def _dispatcher_route_violations(path: Path) -> list[Violation]:
    methods = _method_map(path)
    violations: list[Violation] = []

    for name in sorted(DISPATCH_REQUIRED_ENTRY_POINTS):
        method = methods.get(name)
        if method is None:
            violations.append(
                Violation(
                    path,
                    0,
                    0,
                    "MissingProtectedEntryPoint",
                    name,
                )
            )
            continue
        if _uses_dispatch_boundary(method):
            continue
        line, column = _location(method)
        violations.append(
            Violation(
                path,
                line,
                column,
                "DirectControllerEventRoute",
                f"{name}() has no explicit dispatcher/event-bus boundary",
            )
        )
    return violations


def _delegate_owned_state_violations(path: Path) -> list[Violation]:
    """Find direct mutable state owned by the delegation shell itself."""
    violations: list[Violation] = []
    tree = _parse(path)

    for node in ast.walk(tree):
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            targets.extend(node.targets)
        elif isinstance(node, ast.AnnAssign):
            targets.append(node.target)
        elif isinstance(node, ast.AugAssign):
            targets.append(node.target)

        for target in targets:
            if (
                isinstance(target, ast.Attribute)
                and isinstance(target.value, ast.Name)
                and target.value.id == "self"
            ):
                line, column = _location(target)
                violations.append(
                    Violation(
                        path,
                        line,
                        column,
                        "DelegateOwnedStateWrite",
                        f"self.{target.attr}",
                    )
                )

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "getattr"
            and len(node.args) >= 2
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "self"
            and isinstance(node.args[1], ast.Constant)
            and isinstance(node.args[1].value, str)
            and node.args[1].value.startswith("_")
            and not node.args[1].value.startswith("_get_")
        ):
            line, column = _location(node)
            violations.append(
                Violation(
                    path,
                    line,
                    column,
                    "DelegateOwnedStateRead",
                    f"getattr(self, {node.args[1].value!r}, ...)",
                )
            )

    return violations


def _rooted_at_self_attribute(node: ast.AST) -> bool:
    current = node
    saw_attribute = False
    while isinstance(current, ast.Attribute):
        saw_attribute = True
        current = current.value
    return saw_attribute and isinstance(current, ast.Name) and current.id == "self"


def _raw_tk_widget_mutation_violations(path: Path) -> list[Violation]:
    violations: list[Violation] = []
    tree = _parse(path)

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in TK_WIDGET_MUTATORS
            and _rooted_at_self_attribute(node.func.value)
        ):
            line, column = _location(node.func)
            violations.append(
                Violation(
                    path,
                    line,
                    column,
                    "RawTkWidgetMutation",
                    f"direct .{node.func.attr}() on self-owned widget",
                )
            )

        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            targets.extend(node.targets)
        elif isinstance(node, ast.AnnAssign):
            targets.append(node.target)
        elif isinstance(node, ast.AugAssign):
            targets.append(node.target)

        for target in targets:
            if isinstance(target, ast.Subscript) and _rooted_at_self_attribute(target.value):
                line, column = _location(target)
                violations.append(
                    Violation(
                        path,
                        line,
                        column,
                        "RawTkWidgetMutation",
                        "direct self.<widget>[...] assignment",
                    )
                )

    return violations


def _fail_with_report(testcase: unittest.TestCase, heading: str, violations: list[Violation]) -> None:
    if not violations:
        return
    ordered = sorted(
        violations,
        key=lambda item: (str(item.path), item.line, item.column, item.kind, item.detail),
    )
    details = "\n".join(f"  - {item.render()}" for item in ordered)
    testcase.fail(f"{heading}\nFound {len(ordered)} violation(s):\n{details}")


class R4ArchitectureBoundaryTests(unittest.TestCase):
    """R4.2 — controlled RED before UI/EventBus refactoring."""

    def test_no_raw_tk_widget_mutation_in_controller_delegate_layer(self) -> None:
        """Thin delegates must never manipulate Tk widget state directly."""
        violations: list[Violation] = []
        for path in CONTROLLER_LAYER_FILES:
            violations.extend(_raw_tk_widget_mutation_violations(path))
        _fail_with_report(
            self,
            "R4.2 raw Tk widget boundary violated.",
            violations,
        )

    def test_no_implicit_foundation_namespace_in_controller_layer(self) -> None:
        """Controller shell must have explicit dependencies, never import-star globals."""
        violations: list[Violation] = []
        for path in CONTROLLER_LAYER_FILES:
            violations.extend(_wildcard_import_violations(path))
            violations.extend(_implicit_global_violations(path))
        _fail_with_report(
            self,
            "R4.2 implicit controller dependency boundary violated.",
            violations,
        )

    def test_controller_delegates_do_not_import_concrete_ui_views(self) -> None:
        """View construction belongs behind a UI controller/factory boundary."""
        violations = _direct_ui_import_violations(CONTROLLER_DELEGATES)
        _fail_with_report(
            self,
            "R4.2 direct UI import boundary violated.",
            violations,
        )

    def test_key_ui_events_cross_explicit_dispatcher_boundary(self) -> None:
        """R4.1-protected events must route via EventBus/dispatcher, not controllers directly."""
        violations = _dispatcher_route_violations(CONTROLLER_DELEGATES)
        _fail_with_report(
            self,
            "R4.2 explicit event-dispatch boundary violated.",
            violations,
        )

    def test_controller_delegates_do_not_own_mutable_ui_runtime_state(self) -> None:
        """Mutable preview/UI state must move to a state manager/controller."""
        violations = _delegate_owned_state_violations(CONTROLLER_DELEGATES)
        _fail_with_report(
            self,
            "R4.2 delegate-owned UI state boundary violated.",
            violations,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
