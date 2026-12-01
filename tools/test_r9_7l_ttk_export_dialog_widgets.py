"""R9.7L — regresja: widżety ttk w dialogach eksportu nie mogą używać klasycznego tk.

Błąd z Windows/Python 3.14 ujawnił, że ``tk.Frame(..., padding=...)`` kończy się
``TclError: unknown option \"-padding\"``. Analogicznie ``tk.Progressbar`` nie istnieje,
a klasyczny ``tk.LabelFrame`` nie ma opcji ``padding``. Ten test skanuje warstwę
runtime i pilnuje rozdziału namespace tk/ttk dla tych konstrukcji.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "caselab_runtime"


def _call_chain(func: ast.AST) -> str:
    parts: list[str] = []
    node = func
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _runtime_tk_namespace_violations() -> list[tuple[str, int, str, str]]:
    violations: list[tuple[str, int, str, str]] = []
    for path in RUNTIME.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            chain = _call_chain(node.func)
            if not chain:
                continue
            is_tk_namespace = chain.startswith("tk.") or ".tk." in chain
            if not is_tk_namespace:
                continue
            if chain.endswith(".Progressbar"):
                violations.append((str(path.relative_to(ROOT)), node.lineno, chain, "Progressbar należy do ttk"))
            if chain.endswith((".Frame", ".LabelFrame")) and any(
                keyword.arg == "padding" for keyword in node.keywords
            ):
                violations.append((str(path.relative_to(ROOT)), node.lineno, chain, "padding należy do ttk"))
    return violations


def test_no_tk_namespace_is_used_for_ttk_only_export_widgets():
    assert _runtime_tk_namespace_violations() == []


def test_print_package_progress_uses_ttk_frame_and_progressbar():
    source = (ROOT / "caselab_runtime/print_package.py").read_text(encoding="utf-8-sig")
    assert "self.ui.ttk.Frame(win, padding=18)" in source
    assert "self.ui.ttk.Progressbar(frame" in source


def test_async_export_progress_uses_ttk_progressbar():
    source = (ROOT / "caselab_runtime/export_execution_parts/export_presets.py").read_text(encoding="utf-8-sig")
    assert "self.ui.ttk.Progressbar(win" in source


def test_stl_selector_uses_ttk_containers_when_padding_is_requested():
    source = (ROOT / "caselab_runtime/export_execution_parts/stl_selection.py").read_text(encoding="utf-8-sig")
    assert "self.ui.ttk.Frame(win, padding=12)" in source
    assert "self.ui.ttk.LabelFrame(outer" in source


if __name__ == "__main__":
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
    print("R9.7L ttk export dialog widgets: PASS")


def test_print_package_progress_dialog_opens_with_real_tk_and_proxy():
    """Reprodukuje dokładnie ścieżkę z logu: Toplevel(proxy) + Frame(padding) + Progressbar."""
    import tkinter as tk

    from caselab_app.runtime_controller_registry import RuntimeControllerRegistryMixin
    from caselab_runtime.export_context import ExportExecutionContext
    from caselab_runtime.print_package import PrintPackageController
    from caselab_ui.export_ui_bridge import TkExportUIBridge

    root = tk.Tk()
    root.withdraw()
    try:
        safe_cls = RuntimeControllerRegistryMixin._tk_parent_safe_controller_class(
            PrintPackageController
        )
        controller = safe_cls(
            ExportExecutionContext.from_host(root, ui=TkExportUIBridge())
        )
        controller._open_print_package_progress()
        state = controller._print_progress_state
        assert state["window"].winfo_exists()
        assert state["bar"].winfo_class() == "TProgressbar"
        controller._close_print_package_progress()
    finally:
        root.destroy()
