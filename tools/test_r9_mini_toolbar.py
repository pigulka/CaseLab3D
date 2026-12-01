"""Testy układu i poleceń paska Mini 3D."""
import tkinter as tk
from tkinter import ttk
import unittest

from caselab_ui.mini_3d_toolbar import build_mini_toolbar


class MiniToolbarTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.attributes("-alpha", 0)
        self.root.geometry("480x260")
        self.panel = ttk.Frame(self.root)
        self.panel.pack(fill="x")
        self.calls = []
        callbacks = [lambda name=name: self.calls.append(name)
                     for name in ("refresh", "fit", "recover", "window")]
        self.buttons, self.menu = build_mini_toolbar(self.panel, *callbacks)
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def test_callbacks_preserved(self):
        self.buttons[0].invoke()
        self.buttons[1].invoke()
        self.menu.invoke(0)
        self.menu.invoke(2)
        self.assertEqual(self.calls, ["refresh", "fit", "window", "recover"])

    def test_labels_use_requested_width(self):
        self.assertEqual(self.buttons[1].cget("text"), "Dopasuj widok")
        for button in self.buttons:
            self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())

    def test_narrow_panel_wraps_without_clipping(self):
        self.root.geometry("230x260")
        self.root.update()
        self.assertGreater(int(self.buttons[-1].grid_info()["row"]), 0)
        for button in self.buttons:
            self.assertLessEqual(
                button.winfo_x() + button.winfo_width(), self.panel.winfo_width())

    def test_widening_restores_single_row(self):
        self.root.geometry("230x260")
        self.root.update()
        self.root.geometry("640x260")
        self.root.update()
        self.assertEqual([int(b.grid_info()["row"]) for b in self.buttons], [0, 0, 0])


if __name__ == "__main__":
    unittest.main()
