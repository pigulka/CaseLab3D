"""Kompaktowy układ paska podglądu bez zmian w logice modelu."""
import tkinter as tk
from tkinter import ttk


def compact_preview_toolbar(app, actions_bar, auto_parts_bar,
                            auto_parts, scad_parts, on_auto_changed):
    """Zachowuje referencje kontrolek i wspólne zmienne widoczności."""
    buttons = app.preview_selected_toolbar_buttons
    # Osobne kontrolki stanu zapobiegają przemianowaniu całego menu
    # Edycja na Zablokuj i wyłączaniu go bez zaznaczenia.
    for key in ("hide", "lock", "copy", "delete", "center", "snap"):
        buttons[key] = ttk.Button(actions_bar)
    app.preview_edit_menu_button.configure(text="Edycja", state="normal")

    def sync_edit_menu():
        for index, key in ((0, "copy"), (1, "delete"), (3, "center"),
                           (4, "center"), (5, "center"), (6, "snap"),
                           (8, "hide"), (9, "lock")):
            app.preview_edit_menu.entryconfigure(index, state=buttons[key].cget("state"))
        app.preview_edit_menu.entryconfigure(11, state=app.edit_undo_button.cget("state"))
        app.preview_edit_menu.entryconfigure(12, state=app.edit_redo_button.cget("state"))

    app.preview_edit_menu.configure(postcommand=sync_edit_menu)
    # Operacje mają pełne nazwy i obsługę aktywności w menu Grupa.
    for key in ("group_quick_align_a", "group_quick_align_b",
                "group_quick_dist_a", "group_quick_dist_b"):
        buttons[key].pack_forget()

    for key, label in (
        ("ruler_line", "Pomiar linii"),
        ("ruler_multi", "Wiele pomiarów"),
        ("ruler_ab", "Pomiar 2 punktów"),
    ):
        buttons[key].configure(text=label, width=0)
    buttons["openscad"].configure(text="OpenSCAD", width=-1)

    # Kontrolki zgodności pozostają żywe dla aktualizacji stanu,
    # ale pasek z ich skrótami nie zajmuje miejsca nad modelem.
    for child in auto_parts_bar.winfo_children():
        child.pack_forget()
    auto_parts_bar.grid_remove()

    layers_button = ttk.Menubutton(actions_bar, text="Warstwy", width=-1)
    layers_button.pack(side="left", padx=(8, 2))
    layers_menu = tk.Menu(layers_button, tearoff=False)
    layers_button.configure(menu=layers_menu)
    app.preview_layers_button = layers_button
    app.preview_layers_menu = layers_menu
    app.preview_layers_submenus = {}
    names = {
        "Leg": "Legenda", "BODY": "Obudowa", "LEFT": "Lewa ściana",
        "RIGHT": "Prawa ściana", "PF": "Przód / panel przedni",
        "PB": "Tył / panel tylny", "LID": "Pokrywka",
        "B": "Obudowa", "L": "Pokrywka", "PCB": "Płytka PCB",
        "P": "Panele", "D": "Kieszeń wyświetlacza",
        "K": "Klapka akumulatora", "LP": "Światłowody",
    }
    for title, parts, controls, callback in (
        ("Widok AUTO (2D)", auto_parts, app.preview_auto_part_checkbuttons, on_auto_changed),
        ("Podgląd OpenSCAD", scad_parts, app.scad_quick_part_checkbuttons,
         app.update_selected_preview_toolbar),
    ):
        menu = tk.Menu(layers_menu, tearoff=False)
        layers_menu.add_cascade(label=title, menu=menu)
        app.preview_layers_submenus[title] = menu
        for key, variable, description in parts:
            menu.add_checkbutton(
                label=names.get(key, description), variable=variable,
                onvalue=1, offvalue=0, command=callback,
            )

        def sync_states(menu=menu, parts=parts, controls=controls):
            for index, (key, variable, description) in enumerate(parts):
                menu.entryconfigure(index, state=controls[key].cget("state"))

        menu.configure(postcommand=sync_states)
    app.attach_field_tooltip(
        layers_button,
        "Widoczność rzutów AUTO (2D) oraz części otwieranych w OpenSCAD. "
        "To nie są przełączniki panelu Mini 3D.",
    )
    app.preview_selected_toolbar_hide_button.grid_configure(
        row=1, rowspan=1, sticky="ne",
    )
