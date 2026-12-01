"""Regresja nawigacji zadaniowej i motywu Studio."""
import tkinter as tk
from tkinter import ttk
import unittest
from types import SimpleNamespace

from caselab_ui.tab_navigation_bar import build_custom_tab_button_bar, CATEGORIES
from caselab_ui.theme_manager import ThemeManager


class StudioNavigationTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.theme = ThemeManager(self.root)
        self.theme.apply()
        self.frame = tk.Frame(self.root)
        self.frame.pack(fill="x")
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True)
        self.base = {}
        for titles in CATEGORIES.values():
            for title in titles:
                page = ttk.Frame(self.nb)
                self.nb.add(page, text=title)
                self.base[str(page)] = title
        self.app = SimpleNamespace(
            tab_button_bar=self.frame, notebook=self.nb,
            _notebook_tab_base_titles=self.base,
            _clean_tab_title=lambda text: text,
            setting_search_var=tk.StringVar(self.root),
            update_active_tab_marker=lambda: None,
            attach_field_tooltip=lambda *args: None,
            run_setting_search=lambda *args: None,
            clear_setting_search=lambda: None,
            open_new_case_wizard_v2=lambda: None,
            open_new_case_wizard=lambda: None,
            edit_current_project_in_wizard_v2=lambda: None,
            open_wizard2_bridge_drift_manager=lambda: None,
            open_context_help_for_active_tab=lambda: None,
        )
        self.app.select_tab_by_title = lambda title: self.nb.select(
            next(tab for tab, name in self.base.items() if name == title))
        build_custom_tab_button_bar(self.app, lambda *args: None)
        self.theme.apply()

    def tearDown(self):
        self.root.destroy()

    def test_all_sections_preserved(self):
        self.assertEqual(set(self.app._custom_tab_buttons), set(self.base.values()))
        self.assertEqual(len(self.app.studio_navigation_pages), 4)
        self.assertEqual(self.app.studio_navigation_tools_menu.index("end"), 3)

    def test_selection_follows_category(self):
        self.app.select_tab_by_title("TFT")
        self.root.update()
        self.assertEqual(self.app.studio_navigation_category_var.get(), "Elektronika")
        self.app._custom_tab_buttons["PCB"].invoke()
        self.assertEqual(self.base[str(self.nb.select())], "PCB")

    def test_rebuild_has_one_navigation_binding(self):
        build_custom_tab_button_bar(self.app, lambda *args: None)
        self.app.select_tab_by_title("Eksport")
        self.root.update()
        self.assertEqual(self.app.studio_navigation_category_var.get(), "Podgląd i eksport")

    def test_neutral_palette_and_dark_theme(self):
        self.assertEqual(self.theme.color("section"), "#ffffff")
        self.assertEqual(self.theme.color("bg"), "#edf0f4")
        self.theme.apply("dark")
        self.assertEqual(self.theme.current_key, "dark")
        self.theme.apply("light")
        self.assertEqual(ttk.Style(self.root).lookup("TButton", "relief"), "flat")

    def test_navigation_fits_sidebar(self):
        self.root.attributes("-alpha", 0.0)
        self.root.geometry("270x900")
        self.root.deiconify()
        self.root.update()
        self.assertLessEqual(self.frame.winfo_reqwidth(), 270)
        for title, button in self.app._custom_tab_buttons.items():
            if button.winfo_ismapped():
                self.assertLessEqual(button.winfo_x() + button.winfo_width(),
                                     button.master.winfo_width())


if __name__ == "__main__":
    unittest.main(verbosity=2)
