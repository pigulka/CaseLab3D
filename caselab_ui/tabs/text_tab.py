"""Budowanie zakładki napisów CaseLab 3D.

Moduł zawiera wyłącznie konstrukcję widoku i wiązanie istniejących
callbacków aplikacji. Nie zawiera logiki geometrii ani OpenSCAD.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk


def build_text_tab(app):
    """Zakładka napisów generowanych w OpenSCAD."""
    info = (
        "Dodawanie napisów na obudowie i pokrywce. "
        "Tekst może być wypukły, wklęsły/grawerowany albo wycinany na wylot. "
        "Uwaga: wygląd fontu zależy od fontów dostępnych w OpenSCAD/systemie."
    )
    ttk.Label(app.tab_text, text=info, wraplength=320).pack(anchor="w", pady=(0, 8))

    edit = app.blue_label_frame(app.tab_text, text="Edycja tekstu", padding=8)
    edit.pack(fill="x", anchor="nw", pady=(0, 8))
    for col in [1, 4]:
        edit.columnconfigure(col, weight=1)

    ttk.Label(edit, text="Treść").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    app.text_content = ttk.Entry(edit, width=14)
    app.text_content.grid(row=0, column=1, padx=3, pady=3, sticky="ew")

    ttk.Label(edit, text="Ściana").grid(row=1, column=0, sticky="w", padx=3, pady=3)
    app.text_wall = ttk.Combobox(edit, values=["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"], width=14, state="readonly")
    app.text_wall.grid(row=1, column=1, padx=3, pady=3, sticky="ew")
    app.text_wall.set("lid")
    app.text_wall.bind("<<ComboboxSelected>>", lambda _event: app.set_text_wall_fields_defaults(app.text_wall.get()))

    ttk.Label(edit, text="Tryb").grid(row=2, column=0, sticky="w", padx=3, pady=3)
    app.text_mode = ttk.Combobox(edit, values=["wypukły", "wklęsły / grawer", "wycinany na wylot"], width=14, state="readonly")
    app.text_mode.grid(row=2, column=1, padx=3, pady=3, sticky="ew")
    app.text_mode.set("wypukły")

    ttk.Label(edit, text="X").grid(row=3, column=0, sticky="w", padx=3, pady=3)
    app.text_x = ttk.Entry(edit, width=10)
    app.text_x.grid(row=3, column=1, padx=3, pady=3, sticky="ew")
    app.text_x.insert(0, "0")

    ttk.Label(edit, text="Y").grid(row=4, column=0, sticky="w", padx=3, pady=3)
    app.text_y = ttk.Entry(edit, width=10)
    app.text_y.grid(row=4, column=1, padx=3, pady=3, sticky="ew")
    app.text_y.insert(0, "0")

    ttk.Label(edit, text="Z").grid(row=5, column=0, sticky="w", padx=3, pady=3)
    app.text_z = ttk.Entry(edit, width=10)
    app.text_z.grid(row=5, column=1, padx=3, pady=3, sticky="ew")
    app.text_z.insert(0, "10")

    ttk.Label(edit, text="Rozmiar").grid(row=0, column=3, sticky="w", padx=(18, 4), pady=3)
    app.text_size = ttk.Entry(edit, width=10)
    app.text_size.grid(row=0, column=4, padx=3, pady=3, sticky="ew")
    app.text_size.insert(0, "6")

    ttk.Label(edit, text="Grubość / głębokość").grid(row=1, column=3, sticky="w", padx=(18, 4), pady=3)
    app.text_depth = ttk.Entry(edit, width=10)
    app.text_depth.grid(row=1, column=4, padx=3, pady=3, sticky="ew")
    app.text_depth.insert(0, "1")

    ttk.Label(edit, text="Obrót").grid(row=2, column=3, sticky="w", padx=(18, 4), pady=3)
    app.text_rotate = ttk.Entry(edit, width=10)
    app.text_rotate.grid(row=2, column=4, padx=3, pady=3, sticky="ew")
    app.text_rotate.insert(0, "0")

    ttk.Label(edit, text="Font").grid(row=3, column=3, sticky="w", padx=(18, 4), pady=3)
    app.text_font = ttk.Entry(edit, width=14)
    app.text_font.grid(row=3, column=4, padx=3, pady=3, sticky="ew")
    app.text_font.insert(0, "Liberation Sans")

    ttk.Label(edit, text="Wyrównanie").grid(row=4, column=3, sticky="w", padx=(18, 4), pady=3)
    app.text_align = ttk.Combobox(edit, values=["left", "center", "right"], width=10, state="readonly")
    app.text_align.grid(row=4, column=4, padx=3, pady=3, sticky="ew")
    app.text_align.set("center")

    app.text_locked_var = tk.IntVar(value=0)
    app.text_locked_check = ttk.Checkbutton(edit, text="Lock pozycji", variable=app.text_locked_var)
    app.text_locked_check.grid(row=5, column=3, columnspan=2, sticky="w", padx=(18, 4), pady=3)

    actions = ttk.Frame(edit)
    actions.grid(row=6, column=0, columnspan=5, sticky="ew", pady=(8, 0))
    for col in range(6):
        actions.columnconfigure(col, weight=1)

    ttk.Button(actions, text="Dodaj tekst", command=app.add_text_item).grid(row=0, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Aktualizuj", command=app.update_selected_text).grid(row=0, column=1, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Duplikuj", command=app.duplicate_selected_text).grid(row=0, column=2, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Usuń / Del", command=app.delete_selected_text).grid(row=0, column=3, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Kopiuj styl", command=app.copy_text_style_to_selected).grid(row=0, column=4, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Wyczyść", command=app.clear_text_fields).grid(row=0, column=5, padx=3, pady=3, sticky="ew")

    ttk.Button(actions, text="X środek", command=lambda: app.align_selected_texts("x", "center")).grid(row=1, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Y środek", command=lambda: app.align_selected_texts("y", "center")).grid(row=1, column=1, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Z środek", command=lambda: app.align_selected_texts("z", "center")).grid(row=1, column=2, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Rozłóż X", command=lambda: app.distribute_selected_texts("x")).grid(row=1, column=3, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Rozłóż Y", command=lambda: app.distribute_selected_texts("y")).grid(row=1, column=4, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Rozłóż Z", command=lambda: app.distribute_selected_texts("z")).grid(row=1, column=5, padx=3, pady=3, sticky="ew")

    ttk.Button(actions, text="Na front", command=lambda: app.set_text_wall_to_surface("front")).grid(row=2, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Na back", command=lambda: app.set_text_wall_to_surface("back")).grid(row=2, column=1, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="pF", command=lambda: app.set_text_wall_to_surface("panel_front")).grid(row=2, column=2, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="pB", command=lambda: app.set_text_wall_to_surface("panel_back")).grid(row=2, column=3, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="LID", command=lambda: app.set_text_wall_to_surface("lid")).grid(row=2, column=4, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="In", command=lambda: app.set_text_wall_to_surface("lid_inside")).grid(row=2, column=5, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Sp", command=lambda: app.set_text_wall_to_surface("bottom")).grid(row=3, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Dodaj front", command=lambda: app.add_text_on_surface("front")).grid(row=3, column=1, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Dodaj back", command=lambda: app.add_text_on_surface("back")).grid(row=3, column=2, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="+Sp", command=lambda: app.add_text_on_surface("bottom")).grid(row=3, column=3, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="+LID", command=lambda: app.add_text_on_surface("lid")).grid(row=3, column=4, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="+In", command=lambda: app.add_text_on_surface("lid_inside")).grid(row=3, column=5, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Akt", command=app.set_text_wall_to_active_projection).grid(row=4, column=0, columnspan=3, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="+Akt", command=app.add_text_on_active_projection).grid(row=4, column=3, columnspan=3, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="+pF", command=lambda: app.add_text_on_surface("panel_front")).grid(row=5, column=0, columnspan=3, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="+pB", command=lambda: app.add_text_on_surface("panel_back")).grid(row=5, column=3, columnspan=3, padx=3, pady=3, sticky="ew")

    text_library = app.blue_label_frame(app.tab_text, text="Biblioteka napisów / etykiet", padding=8)
    text_library.pack(anchor="nw", pady=(0, 8))
    for col in range(4):
        text_library.columnconfigure(col, weight=1 if col == 1 else 0)

    ttk.Label(text_library, text="Preset tekstu").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    app.text_preset_var = tk.StringVar(value="")
    app.text_preset_combo = ttk.Combobox(text_library, textvariable=app.text_preset_var, state="readonly", width=14)
    app.text_preset_combo.grid(row=0, column=1, sticky="ew", padx=3, pady=3)
    ttk.Button(text_library, text="Wstaw do pól", command=app.apply_text_preset).grid(row=0, column=2, sticky="ew", padx=3, pady=3)
    ttk.Button(text_library, text="Dodaj z biblioteki", command=app.add_text_from_preset).grid(row=0, column=3, sticky="ew", padx=3, pady=3)

    ttk.Button(text_library, text="Zapisz jako własny preset", command=app.save_current_text_as_preset).grid(row=1, column=0, sticky="ew", padx=3, pady=3)
    ttk.Button(text_library, text="Usuń własny preset", command=app.delete_selected_text_preset).grid(row=1, column=1, sticky="ew", padx=3, pady=3)
    ttk.Button(text_library, text="Import presetów", command=app.import_custom_text_presets).grid(row=1, column=2, sticky="ew", padx=3, pady=3)
    ttk.Button(text_library, text="Eksport presetów", command=app.export_custom_text_presets).grid(row=1, column=3, sticky="ew", padx=3, pady=3)
    app.refresh_text_preset_combo()

    list_frame = app.blue_label_frame(app.tab_text, text="Lista napisów", padding=6)
    list_frame.pack(fill="both", expand=True, anchor="nw")
    list_frame.rowconfigure(1, weight=1)
    list_frame.columnconfigure(0, weight=1)

    # FIX241A: filtr powierzchni dla listy napisów.
    texts_filter_bar = ttk.Frame(list_frame)
    texts_filter_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
    ttk.Label(texts_filter_bar, text="Filtr").pack(side="left", padx=(0, 4))
    app.texts_surface_filter_var = tk.StringVar(value="all")
    app.texts_surface_filter_combo = ttk.Combobox(
        texts_filter_bar,
        textvariable=app.texts_surface_filter_var,
        values=app.get_element_surface_filter_values(),
        width=14,
        state="readonly"
    )
    app.texts_surface_filter_combo.pack(side="left", padx=(0, 6))
    app.texts_surface_filter_combo.bind("<<ComboboxSelected>>", app.on_texts_surface_filter_changed)
    ttk.Button(texts_filter_bar, text="Wszystkie", command=lambda: (app.texts_surface_filter_var.set("all"), app.on_texts_surface_filter_changed())).pack(side="left", padx=(0, 6))
    app.texts_filter_info_var = tk.StringVar(value="")
    ttk.Label(texts_filter_bar, textvariable=app.texts_filter_info_var, foreground="#555555").pack(side="left")

    columns = ("text", "wall", "mode", "x", "y", "z", "size", "depth", "rotate", "font", "align", "lock")
    app.texts_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=8, selectmode="extended")
    headings = {
        "text": "Tekst",
        "wall": "Ściana",
        "mode": "Tryb",
        "x": "X",
        "y": "Y",
        "z": "Z",
        "size": "Rozm.",
        "depth": "Gł./wys.",
        "rotate": "Obrót",
        "font": "Font",
        "align": "Wyr.",
        "lock": "Lock",
    }
    widths = {
        "text": 150,
        "wall": 65,
        "mode": 120,
        "x": 55,
        "y": 55,
        "z": 55,
        "size": 55,
        "depth": 65,
        "rotate": 55,
        "font": 120,
        "align": 55,
        "lock": 55,
    }
    for col in columns:
        app.texts_tree.heading(col, text=headings[col])
        app.texts_tree.column(col, width=widths.get(col, 80), anchor="center", stretch=True)

    tree_scroll_y = ttk.Scrollbar(list_frame, orient="vertical", command=app.texts_tree.yview)
    tree_scroll_x = ttk.Scrollbar(list_frame, orient="horizontal", command=app.texts_tree.xview)
    app.texts_tree.configure(yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)
    app.texts_tree.grid(row=1, column=0, sticky="nsew")
    tree_scroll_y.grid(row=1, column=1, sticky="ns")
    tree_scroll_x.grid(row=2, column=0, sticky="ew")
    app.texts_tree.bind("<<TreeviewSelect>>", app.on_text_selected)

    text_list_buttons = ttk.Frame(list_frame)
    text_list_buttons.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
    ttk.Button(text_list_buttons, text="Wyżej ↑", command=lambda: app.move_selected_text_in_list(-1)).pack(side="left", padx=(0, 6))
    ttk.Button(text_list_buttons, text="Niżej ↓", command=lambda: app.move_selected_text_in_list(1)).pack(side="left", padx=(0, 6))
    ttk.Button(text_list_buttons, text="Duplikuj", command=app.duplicate_selected_text).pack(side="left", padx=(0, 6))
    ttk.Button(text_list_buttons, text="Usuń", command=app.delete_selected_text).pack(side="left", padx=(0, 6))

    app.refresh_texts_tree()
