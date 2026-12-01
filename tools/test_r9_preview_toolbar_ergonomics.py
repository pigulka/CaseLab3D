"""Testy paska podglądu na kontrolkach Tk bez silnika geometrii."""
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from caselab_ui.preview_panel import build_preview_panel


class PreviewApp:
    def __init__(self, root):
        self.root = root
        self.calls = []
        self.preview_selected_toolbar_buttons = {}
        self.undo_buttons = []
        self.redo_buttons = []
        self.bind = root.bind

    def __getattr__(self, name):
        if name.endswith("_var"):
            variable = tk.StringVar(self.root, value="1")
            setattr(self, name, variable)
            return variable
        return lambda *args, **kwargs: self.calls.append(name)


class PreviewToolbarTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        from caselab_ui.theme_manager import ThemeManager
        ThemeManager(self.root).apply()
        self.app = PreviewApp(self.root)
        self.parent = ttk.Frame(self.root)
        self.parent.pack(fill="both", expand=True)
        with patch("caselab_ui.mini_3d_preview.build_mini_3d_panel"):
            build_preview_panel(self.app, self.parent)
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def test_layers_hidden_and_two_independent_menus(self):
        self.assertEqual(self.app.preview_auto_parts_toolbar_frame.winfo_manager(), "")
        self.assertEqual(len(self.app.preview_layers_submenus), 2)
        auto = self.app.preview_layers_submenus["Widok AUTO (2D)"]
        scad = self.app.preview_layers_submenus["Podgląd OpenSCAD"]
        self.assertEqual(auto.index("end"), 6)
        self.assertEqual(scad.index("end"), 6)
        self.assertEqual(auto.entrycget(0, "label"), "Legenda")

    def test_auto_layer_toggles_once_and_refreshes(self):
        menu = self.app.preview_layers_submenus["Widok AUTO (2D)"]
        var = self.app.preview_visible_body_var
        var.set("1")
        self.app.calls.clear()
        menu.invoke(1)
        self.assertEqual(var.get(), "0")
        self.assertIn("invalidate_preview_cache", self.app.calls)
        self.assertIn("request_preview_refresh", self.app.calls)
        self.assertIn("save_app_config", self.app.calls)
        self.assertEqual(self.app.scad_preview_show_body_var.get(), "1")

    def test_scad_layer_does_not_change_auto(self):
        menu = self.app.preview_layers_submenus["Podgląd OpenSCAD"]
        menu.invoke(0)
        self.assertEqual(self.app.scad_preview_show_body_var.get(), "0")
        self.assertEqual(self.app.preview_visible_body_var.get(), "1")
        self.assertIn("update_selected_preview_toolbar", self.app.calls)

    def test_group_commands_remain_available(self):
        buttons = self.app.preview_selected_toolbar_buttons
        self.assertEqual(buttons["group_quick_align_a"].winfo_manager(), "")
        index = self.app.group_edit_menu_indexes["group_align_a"]
        self.app.group_edit_menu.invoke(index)
        self.assertIn("align_multi_selection_axis", self.app.calls)

    def test_measurements_keep_callbacks_and_readable_labels(self):
        buttons = self.app.preview_selected_toolbar_buttons
        self.assertEqual(buttons["ruler_multi"].cget("text"), "Wiele pomiarów")
        buttons["ruler_multi"].invoke()
        self.assertIn("toggle_preview_ruler_multi", self.app.calls)
        buttons["openscad"].invoke()
        self.assertIn("open_scad_in_openscad", self.app.calls)

    def test_toolbar_fits_desktop_width(self):
        self.root.attributes("-alpha", 0.0)
        self.root.geometry("1400x900")
        self.root.deiconify()
        self.root.update()
        bar = self.app.preview_secondary_toolbar_frame
        actions = self.app.preview_selected_actions_bar
        hide = self.app.preview_selected_toolbar_hide_button
        self.assertLessEqual(actions.winfo_x() + actions.winfo_reqwidth(), hide.winfo_x())
        self.assertLess(bar.winfo_height(), 110)


if __name__ == "__main__":
    unittest.main(verbosity=2)
