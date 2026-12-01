from __future__ import annotations

import ast
import unittest
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from caselab_runtime.app_ui_infrastructure import _impl_create_scrollable_tab


ROOT = Path(__file__).resolve().parents[1]


class CompactSidebarContractTests(unittest.TestCase):
    def test_sidebar_geometry_uses_compact_target(self) -> None:
        infrastructure = (ROOT / "caselab_runtime" / "app_ui_infrastructure.py").read_text(encoding="utf-8")
        bootstrap = (ROOT / "caselab_runtime" / "app_bootstrap_workspace.py").read_text(encoding="utf-8")
        lifecycle = (ROOT / "caselab_runtime" / "workspace_lifecycle_shortcuts.py").read_text(encoding="utf-8")

        self.assertIn("SIDEBAR_SCROLL_CONTENT_MIN_WIDTH = 260", infrastructure)
        self.assertIn("left_panel = ttk.Frame(content, width=300)", bootstrap)
        self.assertIn("min_left=290", bootstrap)
        self.assertIn("default_ratio=0.20", bootstrap)
        self.assertIn("min_pos = 290", lifecycle)
        self.assertIn("min(300, width - 560)", lifecycle)

    def test_form_factory_keeps_rows_compact(self) -> None:
        source = (ROOT / "caselab_runtime" / "app_ui_infrastructure.py").read_text(encoding="utf-8")

        self.assertIn("UI_LABEL_COL_MINSIZE, 110", source)
        self.assertIn('text=label, width=14', source)
        self.assertIn('padx=(2, 2), pady=2', source)

    def test_sidebar_tabs_have_no_oversized_entry_or_combobox_widths(self) -> None:
        tabs = ROOT / "caselab_ui" / "tabs"
        violations: list[str] = []

        for path in tabs.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = ""
                if isinstance(node.func, ast.Attribute):
                    name = node.func.attr
                elif isinstance(node.func, ast.Name):
                    name = node.func.id
                if name not in {"Entry", "Combobox"}:
                    continue
                limit = 14
                for keyword in node.keywords:
                    if keyword.arg != "width" or not isinstance(keyword.value, ast.Constant):
                        continue
                    if isinstance(keyword.value.value, int) and keyword.value.value > limit:
                        violations.append(
                            f"{path.name}:{node.lineno} {name} width={keyword.value.value}"
                        )

        self.assertEqual(violations, [], "\n".join(violations))



    def test_balanced_300px_viewport_keeps_readable_rows(self) -> None:
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk niedostępny: {exc}")
        root.withdraw()

        class _Theme:
            @staticmethod
            def color(_key, default):
                return default

        class _App:
            theme_manager = _Theme()
            _notebook_tab_base_titles: dict[str, str] = {}

            @staticmethod
            def _bind_mousewheel_to_canvas(_canvas):
                return None

        try:
            root.geometry("300x320")
            notebook = ttk.Notebook(root)
            notebook.pack(fill="both", expand=True)
            inner = _impl_create_scrollable_tab(_App(), notebook, "Test")
            section = ttk.LabelFrame(inner, text="Pozycja")
            section.pack(fill="x", padx=2, pady=2)
            ttk.Label(section, text="X", width=4).grid(
                row=0, column=0, padx=2, pady=2
            )
            ttk.Entry(section, width=8).grid(
                row=0, column=1, padx=2, pady=2
            )
            ttk.Label(section, text="Y", width=4).grid(
                row=0, column=2, padx=2, pady=2
            )
            ttk.Entry(section, width=8).grid(
                row=0, column=3, padx=2, pady=2
            )
            for index in range(30):
                ttk.Label(inner, text=f"Wiersz {index}").pack(
                    anchor="w", padx=2, pady=2
                )
            root.deiconify()
            for _ in range(8):
                root.update_idletasks()
                root.update()

            grid_positions = [child.grid_info() for child in section.winfo_children()]
            self.assertEqual({int(info["column"]) for info in grid_positions}, {0, 1, 2, 3})
            self.assertFalse(inner._scroll_horizontal_visible)
            self.assertNotEqual(inner._scroll_horizontal.winfo_manager(), "grid")
            bbox = inner._scroll_canvas.bbox("all")
            self.assertIsNotNone(bbox)
            self.assertGreater(bbox[3], inner._scroll_canvas.winfo_height())
        finally:
            root.destroy()

if __name__ == "__main__":
    unittest.main()
