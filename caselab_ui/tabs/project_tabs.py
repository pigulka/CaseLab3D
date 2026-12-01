"""Budowanie zakładek Wnętrze i Szablony CaseLab 3D.

Moduł zawiera wyłącznie konstrukcję widoków oraz wiązanie callbacków aplikacji.
Nie zawiera logiki geometrii ani generatora OpenSCAD.
"""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk


def build_internal_tab(app):
    info = (
        "Przegrody wewnętrzne tworzą prosty organizer w dolnej części obudowy. "
        "Przegrody X biegną po osi Y i dzielą szerokość. "
        "Przegrody Y biegną po osi X i dzielą długość."
    )
    ttk.Label(app.tab_internal, text=info, wraplength=320).pack(anchor="w", pady=(0, 10))

    div_frame = app.blue_label_frame(app.tab_internal, text="Przegrody wewnętrzne / organizer", padding=8)
    div_frame.pack(anchor="nw", fill="x")

    app.internal_dividers_enabled_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        div_frame,
        text="Włącz przegrody wewnętrzne",
        variable=app.internal_dividers_enabled_var,
        command=app.schedule_preview_update
    ).grid(row=0, column=0, columnspan=6, sticky="w", padx=3, pady=3)

    app._add_entry(div_frame, 1, "Liczba przegród X", "internal_dividers_x", unit="szt.", width=8)
    app._add_entry(div_frame, 2, "Liczba przegród Y", "internal_dividers_y", unit="szt.", width=8)
    app._add_entry(div_frame, 3, "Grubość przegród", "internal_divider_th", width=8)
    app._add_entry(div_frame, 4, "Wysokość przegród", "internal_divider_h", width=8)
    app._add_entry(div_frame, 5, "Prześwit od dna", "internal_divider_floor", width=8)
    app._add_entry(div_frame, 6, "Margines od ścian", "internal_divider_margin", width=8)

    app.internal_divider_show_cell_labels_var = tk.IntVar(value=1)
    ttk.Checkbutton(
        div_frame,
        text="Pokaż wymiary komórek na podglądzie",
        variable=app.internal_divider_show_cell_labels_var,
        command=app.schedule_preview_update
    ).grid(row=8, column=0, columnspan=4, sticky="w", padx=3, pady=(8, 2))

    # FIX178E: przycisk pod checkboxem, a nie po prawej stronie.
    ttk.Button(
        div_frame,
        text="Oblicz wymiary komórek",
        command=app.show_internal_divider_cell_info
    ).grid(row=8, column=0, columnspan=4, sticky="w", padx=3, pady=(2, 4))

    app.internal_divider_info_var = tk.StringVar(value="Komórki: —")
    ttk.Label(
        div_frame,
        textvariable=app.internal_divider_info_var,
        wraplength=320,
        foreground="#5a3b00",
        font=("Segoe UI", 9, "bold")
    ).grid(row=9, column=0, columnspan=4, sticky="w", padx=3, pady=(4, 0))

    hint = (
        "Przykład: X=2, Y=1 zrobi dwie przegrody przód-tył "
        "i jedną przegrodę lewo-prawo. "
        "Pozycje są rozkładane równomiernie we wnętrzu obudowy."
    )
    ttk.Label(div_frame, text=hint, wraplength=360, foreground="#555555").grid(
        row=10, column=0, columnspan=4, sticky="w", padx=3, pady=(8, 0)
    )


def build_templates_tab(app, templates_dir: Path):
    # FIX189:
    # W scrollowanej zakładce poprzedni Treeview potrafił praktycznie zniknąć,
    # a użytkownik widział tylko ścieżkę do folderu szablonów.
    # Teraz układ jest jawny: przyciski po lewej, lista po prawej, stała wysokość listy.
    frame = app.blue_label_frame(app.tab_templates, text="Szablony projektów / gotowe starty", padding=8)
    frame.pack(anchor="nw", fill="both", expand=True)

    frame.columnconfigure(0, weight=0)
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(1, weight=1)

    info = (
        "Wybierz szablon z listy po prawej, a potem kliknij 'Utwórz z szablonu'. "
        "Szablon jest tylko punktem startowym — zwykły zapis nie nadpisuje gotowca."
    )
    ttk.Label(frame, text=info, wraplength=320, foreground="#555555").grid(
        row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8)
    )

    left = app.blue_label_frame(frame, text="Akcje", padding=6)
    left.grid(row=1, column=0, sticky="nsw", padx=(0, 8), pady=(0, 6))

    ttk.Button(left, text="Odśw.", width=22, command=app.refresh_project_templates).pack(anchor="w", pady=(0, 4))
    ttk.Button(left, text="Utwórz z szablonu", width=22, command=app.create_project_from_selected_template).pack(anchor="w", pady=(0, 4))
    ttk.Button(left, text="Zapisz jako szablon", width=22, command=app.save_current_project_as_template).pack(anchor="w", pady=(0, 4))
    ttk.Button(left, text="Folder szablonów", width=22, command=app.open_templates_folder).pack(anchor="w", pady=(0, 8))

    app.template_info_var = tk.StringVar(value="Odśw. albo wybierz szablon.")
    ttk.Label(left, textvariable=app.template_info_var, wraplength=180, foreground="#444444").pack(anchor="w", fill="x", pady=(4, 0))

    right = app.blue_label_frame(frame, text="Lista szablonów", padding=6)
    right.grid(row=1, column=1, sticky="nsew", pady=(0, 6))
    right.rowconfigure(0, weight=1)
    right.columnconfigure(0, weight=1)

    columns = ("name", "category", "description", "file")
    app.templates_tree = ttk.Treeview(right, columns=columns, show="headings", height=14)
    app.templates_tree.heading("name", text="Nazwa")
    app.templates_tree.heading("category", text="Kategoria")
    app.templates_tree.heading("description", text="Opis")
    app.templates_tree.heading("file", text="Plik")

    app.templates_tree.column("name", width=170, minwidth=120, anchor="w", stretch=False)
    app.templates_tree.column("category", width=100, minwidth=80, anchor="w", stretch=False)
    app.templates_tree.column("description", width=280, minwidth=160, anchor="w", stretch=True)
    app.templates_tree.column("file", width=170, minwidth=120, anchor="w", stretch=False)

    scroll_y = ttk.Scrollbar(right, orient="vertical", command=app.templates_tree.yview)
    scroll_x = ttk.Scrollbar(right, orient="horizontal", command=app.templates_tree.xview)
    app.templates_tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    app.templates_tree.grid(row=0, column=0, sticky="nsew")
    scroll_y.grid(row=0, column=1, sticky="ns")
    scroll_x.grid(row=1, column=0, sticky="ew")

    app.templates_tree.bind("<<TreeviewSelect>>", app.on_template_selected)
    app.templates_tree.bind("<Double-1>", lambda _event: app.create_project_from_selected_template())

    ttk.Label(
        frame,
        text=f"Folder szablonów: {templates_dir}",
        foreground="#666666",
        wraplength=320
    ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))

    app.after(300, app.refresh_project_templates)
