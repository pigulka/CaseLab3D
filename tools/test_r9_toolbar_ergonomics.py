"""Testy kompaktowego paska, bez uruchamiania OpenSCAD i pełnej aplikacji."""
import tkinter as tk
from tkinter import ttk
import unittest

from caselab_ui.top_status_bar import build_top_status_bar


class ToolbarApp:
    def __init__(self, root):
        self.calls = []
        self.top_status_badges = {}
        names = ["workspace_focus_mode_toggle_var","top_tools_toggle_var","active_surface_context_var","main_preview_projection","preview_surface_cycle_status_var","safe_edit_mode_var","tight_case_audit_var","preview_grid_enabled_var","preview_grid_step_var","preview_grid_minor_var","preview_snap_enabled","preview_snap_step","preview_position_hud_enabled_var","preview_dimension_mode_enabled_var","preview_selected_guides_enabled_var","preview_panel_lock_enabled","preview_visible_body_var","preview_visible_lid_var","show_body_bottom_preview","show_lid_inside_preview","preview_visible_front_var","preview_visible_back_var","preview_visible_left_var","preview_visible_right_var","show_axes","show_lid_rim_preview","show_lid_mount_preview","show_lid_snap_preview","show_lid_edge_preview","top_status_project_var","top_status_save_var","top_status_png_var","top_status_preview_var","top_status_stl_var","top_status_openscad_var","top_status_panel_lid_var","top_tools_visible_var"]
        for name in names:
            setattr(self, name, tk.StringVar(root, value="1"))
        self.top_tools_visible_var = tk.BooleanVar(root, value=True)
        self.top_status_project_var.set("Plik: test.caselab.json")

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *args, **kwargs: self.calls.append(name)

    def blue_label_frame(self, parent, **kwargs):
        return ttk.LabelFrame(parent, **kwargs)

    def get_element_surface_filter_values(self):
        return ["all", "front", "back", "lid"]

    def apply_top_tools_visibility(self):
        if self.top_tools_visible_var.get():
            self.top_tools_outer_frame.grid()
        else:
            self.top_tools_outer_frame.grid_remove()


class CompactToolbarTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        from caselab_ui.theme_manager import ThemeManager
        ThemeManager(self.root).apply()
        self.app = ToolbarApp(self.root)
        build_top_status_bar(self.app, self.root)
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def test_details_hidden_and_reversible(self):
        frame = self.app.top_status_details_frame
        self.assertEqual(frame.winfo_manager(), "")
        self.app.top_status_details_button.invoke()
        self.assertEqual(frame.winfo_manager(), "pack")
        self.app.top_status_details_button.invoke()
        self.assertEqual(frame.winfo_manager(), "")
        self.assertEqual(len(self.app.top_status_badges), 7)
        self.assertEqual(
            str(self.app.top_status_badges["png"].cget("textvariable")),
            str(self.app.top_status_png_var),
        )

    def test_options_hidden_and_reversible(self):
        book = self.app.top_tools_options_notebook
        self.assertEqual(book.winfo_manager(), "")
        self.assertEqual(len(book.tabs()), 3)
        self.app.top_tools_options_button.invoke()
        self.assertEqual(book.winfo_manager(), "pack")
        self.app.top_tools_options_button.invoke()
        self.assertEqual(book.winfo_manager(), "")

    def test_options_restore_hidden_toolbar(self):
        self.app.top_tools_visible_var.set(False)
        self.app.apply_top_tools_visibility()
        self.app.top_tools_options_button.invoke()
        self.assertTrue(self.app.top_tools_visible_var.get())
        self.assertEqual(self.app.top_tools_outer_frame.winfo_manager(), "grid")

    def test_project_action_preserves_callback(self):
        self.app.project_audit_button.invoke()
        self.assertIn("run_project_audit_log", self.app.calls)
        self.app.fix_panel_size_button.invoke()
        self.assertIn("adjust_panel_size_to_lid_and_body_limits", self.app.calls)
        self.assertEqual(self.app.project_audit_button.winfo_manager(), "place")

    def test_options_use_flow_layout(self):
        book = self.app.top_tools_options_notebook
        for tab in book.tabs():
            frame = book.nametowidget(tab)
            self.assertGreater(len(frame.winfo_children()), 0)
            for child in frame.winfo_children():
                self.assertEqual(child.winfo_manager(), "place")
        self.assertEqual(self.app.top_projection_combo.winfo_manager(), "pack")
        self.assertEqual(self.app.active_surface_context_combo.winfo_manager(), "pack")

    def test_mapped_options_height_and_tab_changes(self):
        # Przezroczyste okno ma rzeczywistą geometrię, ale nie zasłania pracy.
        self.root.attributes("-alpha", 0.0)
        self.root.geometry("1600x900")
        self.root.deiconify()
        self.app.top_tools_options_button.invoke()
        book = self.app.top_tools_options_notebook
        errors = []
        self.root.report_callback_exception = lambda *args: errors.append(args)
        for width in (1600, 1250, 1600):
            self.root.geometry(f"{width}x900")
            sizes = []
            for tab in book.tabs():
                book.select(tab)
                self.root.update()
                self.root.update_idletasks()
                page = book.nametowidget(tab)
                bottom = max(
                    child.winfo_y() + child.winfo_height()
                    for child in page.winfo_children()
                )
                self.assertGreaterEqual(page.winfo_height(), bottom)
                self.assertLess(book.winfo_height(), 240)
                sizes.append((book.winfo_width(), book.winfo_height()))
            # R9.7F: przełączenie zakładki nie może zmieniać zewnętrznego
            # obrysu notebooka, bo powodowałoby skok desktopu poniżej.
            self.assertEqual(len(set(sizes)), 1, sizes)
        self.assertFalse(errors)

    def test_toolbar_buttons_stay_at_top(self):
        for button in (
            self.app.top_tools_options_button,
            self.app.workspace_focus_mode_button,
            self.app.top_tools_hide_button,
        ):
            self.assertIn("n", str(button.grid_info()["sticky"]))

    def test_project_options_flow_fits_single_row_at_desktop_width(self):
        self.root.attributes("-alpha", 0.0)
        self.root.geometry("1600x900")
        self.root.deiconify()
        self.app.top_tools_options_button.invoke()
        self.root.update()
        book = self.app.top_tools_options_notebook
        page = book.nametowidget(book.tabs()[0])

        # R9.7E: układ jest przepływowy i używa rzeczywistych szerokości
        # kontrolek. Przy 1600 px cały zestaw projektu ma mieścić się w
        # jednym rzędzie bez szerokiego pustego ogona po prawej.
        ys = {child.winfo_y() for child in page.winfo_children()}
        # R9.10C: liczba rzędów zależy od metryk czcionki systemu (Segoe UI na
        # Windows jest węższa niż np. Inter/DejaVu pod Xvfb). Jeden rząd jest
        # wymagany tylko wtedy, gdy kontrolki faktycznie mieszczą się w stronie.
        # Ta sama miara co _wrap_toolbar_controls: wcięcia 2 x 6 px, odstęp 4 px.
        kids = page.winfo_children()
        needed = 12 + sum(child.winfo_reqwidth() for child in kids) + 4 * max(0, len(kids) - 1)
        if needed <= page.winfo_width():
            self.assertEqual(len(ys), 1)
        else:
            self.assertLessEqual(len(ys), 2, (needed, page.winfo_width()))
        right = max(
            child.winfo_x() + child.winfo_width()
            for child in page.winfo_children()
        )
        self.assertLessEqual(right, page.winfo_width())
        if len(ys) == 1:
            self.assertLessEqual(page.winfo_width() - right, 40)
        self.assertGreater(book.winfo_width(), 1080)
        self.assertLess(book.winfo_width(), self.root.winfo_width() - 150)
        # Jeden rząd: < 90 px; drugi rząd (szersza czcionka systemu): < 140 px.
        self.assertLess(book.winfo_height(), 90 if len(ys) == 1 else 140)

        for child in page.winfo_children():
            if isinstance(child, ttk.Button):
                self.assertEqual(int(child.cget("width")), -1)
        self.assertEqual(self.app.fix_recess_walls_button.cget("text"), "Napraw wpust")

    def test_options_panel_stays_left_aligned_and_adapts_to_narrow_window(self):
        self.root.attributes("-alpha", 0.0)
        self.root.geometry("1600x900")
        self.root.deiconify()
        self.app.top_tools_options_button.invoke()
        self.root.update()
        book = self.app.top_tools_options_notebook
        wide_width = book.winfo_width()
        self.assertLessEqual(book.winfo_x(), 4)

        self.root.geometry("760x900")
        self.root.update()
        narrow_width = book.winfo_width()
        self.assertLess(narrow_width, wide_width)
        self.assertLessEqual(narrow_width, 760)
        self.assertLessEqual(book.winfo_x(), 4)
        page = book.nametowidget(book.tabs()[0])
        self.assertGreater(len({child.winfo_y() for child in page.winfo_children()}), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
