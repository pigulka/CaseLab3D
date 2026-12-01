"""Czytelne narzędzia podglądu 3D, niezależne od silnika renderowania."""

import tkinter as tk
from tkinter import ttk


def build_mini_toolbar(parent, refresh, fit, recover, open_window):
    """Zachowaj funkcje techniczne w menu, a główne działania na pasku."""
    refresh_button = ttk.Button(parent, text="Odśwież 3D", width=-1, style="Mini3D.Tool.TButton", command=refresh)
    fit_button = ttk.Button(parent, text="Dopasuj widok", width=-1, style="Mini3D.Tool.TButton", command=fit)
    more_button = ttk.Menubutton(parent, text="Więcej", width=-1, style="Mini3D.Tool.TMenubutton")
    menu = tk.Menu(more_button, tearoff=False)
    menu.add_command(label="Otwórz w osobnym oknie", command=open_window)
    menu.add_separator()
    menu.add_command(label="Uruchom ponownie podgląd", command=recover)
    more_button.configure(menu=menu)
    buttons = (refresh_button, fit_button, more_button)
    state = {"layout": None}

    def arrange(event=None):
        width = event.width if event is not None else parent.winfo_width()
        widths = [button.winfo_reqwidth() + 5 for button in buttons]
        positions = []
        row, column, used = 0, 0, 0
        for requested in widths:
            if column and used + requested > width:
                row, column, used = row + 1, 0, 0
            positions.append((row, column))
            used += requested
            column += 1
        layout = tuple(positions)
        if layout != state["layout"]:
            for button, (row, column) in zip(buttons, positions):
                button.grid(row=row, column=column, sticky="w", padx=(0, 5), pady=(0, 3))
            state["layout"] = layout

    parent.bind("<Configure>", arrange, add="+")
    arrange()
    return buttons, menu
