"""Konstruktory zakładek wydzielone z CaseLabApp.

Moduł nie przechowuje stanu projektu; buduje widoki na podstawie kontraktu app.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk


def build_smart_case_tab(app):
    """FIX270Z: SMART CASE z ochroną ścian panelowych oraz FAST SPEED CASE."""
    tab=app.tab_smart_case
    intro=app.blue_label_frame(tab,text="Automatyczny dobór obudowy",padding=8)
    intro.pack(fill="x",padx=6,pady=(6,5))
    ttk.Label(intro,text="Program dobiera bezpieczne ściany, luzy, wymiary obudowy, pióro/rowek, zatrzaski i panele. Nie przesuwa otworów złączy ani nie zmienia wymiarów PCB.",wraplength=330,justify="left").grid(row=0,column=0,columnspan=2,sticky="w",padx=4,pady=(0,7))
    ttk.Label(intro,text="Profil").grid(row=1,column=0,sticky="w",padx=4,pady=3)
    cb=ttk.Combobox(intro,textvariable=app.smart_case_profile_var,state="readonly",values=["KOMPAKTOWY","ZRÓWNOWAŻONY","WYTRZYMAŁY"],width=14)
    cb.grid(row=1,column=1,sticky="ew",padx=4,pady=3)
    ttk.Label(intro,text="Tryb").grid(row=2,column=0,sticky="w",padx=4,pady=3)
    ttk.Combobox(intro,textvariable=app.smart_case_mode_var,state="readonly",values=["SMART CASE","FAST SPEED CASE"],width=14).grid(row=2,column=1,sticky="ew",padx=4,pady=3)
    intro.columnconfigure(1,weight=1)
    locks=app.blue_label_frame(tab,text="Blokady wymiarów",padding=8); locks.pack(fill="x",padx=6,pady=5)
    for r,(txt,var) in enumerate([("Nie zmieniaj szerokości obudowy",app.smart_case_lock_case_w_var),("Nie zmieniaj długości obudowy",app.smart_case_lock_case_l_var),("Nie zmieniaj wysokości obudowy",app.smart_case_lock_case_h_var),("Nigdy nie przesuwaj otworów złączy",app.smart_case_lock_connector_holes_var)]):
        ttk.Checkbutton(locks,text=txt,variable=var).grid(row=r,column=0,sticky="w",padx=4,pady=2)
    actions=app.blue_label_frame(tab,text="Plan i wykonanie",padding=8); actions.pack(fill="x",padx=6,pady=5)
    ttk.Button(actions,text="Pokaż plan",command=app.show_smart_case_plan).grid(row=0,column=0,sticky="ew",padx=3,pady=3)
    ttk.Button(actions,text="Zastosuj SMART CASE",command=lambda:app.apply_smart_case_plan(False)).grid(row=1,column=0,sticky="ew",padx=3,pady=3)
    ttk.Button(actions,text="FAST SPEED CASE — zastosuj i audyt",command=lambda:app.apply_smart_case_plan(True)).grid(row=2,column=0,sticky="ew",padx=3,pady=3)
    actions.columnconfigure(0,weight=1)
    plan=app.blue_label_frame(tab,text="Raport planowanych zmian",padding=6); plan.pack(fill="both",expand=True,padx=6,pady=5)
    app.smart_case_plan_text=tk.Text(plan,height=16,wrap="word",font=("Consolas",8),state="disabled")
    app.smart_case_plan_text.pack(fill="both",expand=True,padx=3,pady=3)
    cb.bind("<<ComboboxSelected>>",lambda _e:app.show_smart_case_plan())


def build_preview_settings_tab(app):
    """FIX277N: ustawienia podglądu oraz wybór części OpenSCAD/STL."""
    tab = app.tab_preview_settings

    def collapsible_section(title, config_key, padding=8, pady=5):
        """FIX278W15A: zwinięcie chowa całą wysoką ramkę z zawartością."""
        wrapper = ttk.Frame(tab, style="BlueTab.TFrame")
        wrapper.pack(fill="x", padx=6, pady=pady)

        # Nagłówek jest osobnym niskim paskiem. Dzięki temu po zwinięciu
        # duża niebieska ramka nie zachowuje swojej poprzedniej wysokości.
        header = ttk.Frame(wrapper, style="BlueTab.TFrame", padding=(4, 2))
        header.pack(fill="x")
        ttk.Label(
            header,
            text=title,
            font=("Segoe UI", 9, "bold"),
            foreground="#0057b8",
        ).pack(side="left", padx=(2, 8))
        toggle_var = tk.StringVar(value="Zwiń")
        toggle = ttk.Button(header, textvariable=toggle_var, width=8)
        toggle.pack(side="right", padx=(4, 1))

        section = app.blue_label_frame(wrapper, text="", padding=padding)
        section.pack(fill="x", pady=(2, 0))
        content = ttk.Frame(section)
        content.pack(fill="x", expand=True)
        collapsed_state = {
            "value": bool(
                (getattr(app, "app_config", {}) or {}).get(config_key, False)
            )
        }

        def apply_state():
            if collapsed_state["value"]:
                section.pack_forget()
                toggle_var.set("Rozwiń")
            else:
                if not section.winfo_manager():
                    section.pack(fill="x", pady=(2, 0))
                toggle_var.set("Zwiń")
            try:
                canvas = getattr(tab, "_scroll_canvas", None)
                if canvas is not None:
                    app.after_idle(
                        lambda: canvas.configure(scrollregion=canvas.bbox("all"))
                    )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def toggle_state():
            collapsed_state["value"] = not collapsed_state["value"]
            try:
                app.app_config[config_key] = bool(collapsed_state["value"])
                app.save_app_config()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            apply_state()

        toggle.configure(command=toggle_state)
        app.after_idle(apply_state)
        return section, content

    info = app.blue_label_frame(tab, text="Podgląd OpenSCAD — tryb assembly", padding=8)
    info.pack(fill="x", padx=6, pady=(6, 5))
    ttk.Label(
        info,
        text=(
            "Te ustawienia zmieniają wyłącznie widok export_mode = \"assembly\". "
            "Nie wpływają na geometrię ani wymiary osobnych plików STL."
        ),
        wraplength=330,
        justify="left",
    ).grid(row=0, column=0, columnspan=2, sticky="w", padx=4, pady=(0, 7))

    ttk.Label(info, text="Układ BODY–LID").grid(row=1, column=0, sticky="w", padx=4, pady=3)
    layout = ttk.Combobox(
        info,
        textvariable=app.scad_preview_layout_var,
        state="readonly",
        values=[
            "Pionowo — jedna nad drugą",
            "Obok siebie",
            "Złożone — bez szczeliny",
        ],
        width=14,
    )
    layout.grid(row=1, column=1, sticky="ew", padx=4, pady=3)

    ttk.Label(info, text="Orientacja górnej połówki").grid(row=2, column=0, sticky="w", padx=4, pady=3)
    orient = ttk.Combobox(
        info,
        textvariable=app.scad_preview_lid_orientation_var,
        state="readonly",
        values=["Montażowa", "Wnętrzem do góry"],
        width=14,
    )
    orient.grid(row=2, column=1, sticky="ew", padx=4, pady=3)

    ttk.Label(info, text="Styl wyświetlania").grid(row=3, column=0, sticky="w", padx=4, pady=3)
    style = ttk.Combobox(
        info,
        textvariable=app.scad_preview_style_var,
        state="readonly",
        values=["Techniczny kolorowy", "Jednolity", "Półprzezroczysty"],
        width=14,
    )
    style.grid(row=3, column=1, sticky="ew", padx=4, pady=3)
    info.columnconfigure(1, weight=1)

    gap = app.blue_label_frame(tab, text="Odstęp", padding=8)
    gap.pack(fill="x", padx=6, pady=5)
    app._add_case_entry(gap, 0, "Szczelina między BODY i LID [mm]", "shell_preview_gap")
    ttk.Label(
        gap,
        text="Działa w układzie pionowym i obok siebie. W trybie złożonym jest ignorowana.",
        wraplength=330,
        justify="left",
    ).grid(row=1, column=0, columnspan=2, sticky="w", padx=4, pady=(2, 4))

    visible_section, visible = collapsible_section(
        "Elementy widoczne w assembly",
        "preview_settings_assembly_collapsed",
        padding=8,
        pady=5,
    )
    options = [
        ("Dolna połówka BODY", app.scad_preview_show_body_var),
        ("Górna połówka LID", app.scad_preview_show_lid_var),
        ("Referencyjna płytka PCB", app.scad_preview_show_pcb_var),
        ("Panele FRONT/BACK", app.scad_preview_show_panels_var),
        ("Docisk wyświetlacza pokazany osobno", app.scad_preview_show_display_clamp_var),
        ("Klapka LiPo pokazana osobno", app.scad_preview_show_battery_cover_var),
        ("Kontrolki / wkładki light-pipe", app.scad_preview_show_lightpipe_var),
    ]
    for row, (label, var) in enumerate(options):
        ttk.Checkbutton(visible, text=label, variable=var, command=app.schedule_preview_update).grid(
            row=row, column=0, sticky="w", padx=4, pady=2
        )

    ttk.Label(visible, text="Sposób pokazania paneli").grid(row=len(options), column=0, sticky="w", padx=4, pady=(7, 2))
    panels_mode = ttk.Combobox(
        visible,
        textvariable=app.scad_preview_panels_mode_var,
        state="readonly",
        values=["Osadzone w obudowie", "Pokazane osobno", "Osadzone i osobno"],
        width=14,
    )
    panels_mode.grid(row=len(options)+1, column=0, sticky="ew", padx=4, pady=(0, 4))
    visible.columnconfigure(0, weight=1)

    # FIX278W1: zwarty panel wyboru części STL — bez usuwania żadnej funkcji.
    stl_section, stl_select = collapsible_section(
        "Części do OpenSCAD / STL",
        "preview_settings_stl_collapsed",
        padding=6,
        pady=5,
    )

    status_row = ttk.Frame(stl_select)
    status_row.pack(fill="x", padx=3, pady=(0, 4))
    ttk.Label(status_row, text="Tryb:", font=("Segoe UI", 9, "bold")).pack(side="left")
    app.stl_export_mode_status_var = tk.StringVar(value="Tryb eksportu: Assembly")
    app.stl_export_mode_status_label = ttk.Label(
        status_row,
        textvariable=app.stl_export_mode_status_var,
        font=("Segoe UI", 9, "bold"),
    )
    app.stl_export_mode_status_label.pack(side="left", padx=(4, 8))

    app.stl_selected_parts_summary_var = tk.StringVar(value="Wybrano: 2 elementy")
    ttk.Label(
        status_row,
        textvariable=app.stl_selected_parts_summary_var,
        foreground="#555555",
    ).pack(side="right")

    action_row = ttk.Frame(stl_select)
    action_row.pack(fill="x", padx=3, pady=(0, 4))
    app.stl_parts_button = ttk.Button(
        action_row,
        text="Wybierz części",
        command=app.open_stl_parts_selector,
    )
    app.stl_parts_button.pack(side="left", padx=(0, 4))
    ttk.Button(
        action_row,
        text="Assembly",
        command=lambda: app.set_preview_stl_export_mode("assembly"),
    ).pack(side="left", padx=(0, 4))
    ttk.Button(
        action_row,
        text="Wybrane",
        command=lambda: app.set_preview_stl_export_mode("selection"),
    ).pack(side="left", padx=(0, 4))
    ttk.Button(
        action_row,
        text="Eksportuj",
        command=app.generate_stl_file,
    ).pack(side="left")

    ttk.Label(
        stl_select,
        text="Assembly i eksport STL są niezależne.",
        wraplength=330,
        justify="left",
        foreground="#555555",
    ).pack(anchor="w", padx=3, pady=(0, 1))
    try:
        app.after_idle(app.refresh_stl_export_mode_indicator)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        app.attach_field_tooltip(
            app.stl_parts_button,
            "Wybiera części generowane w OpenSCAD i STL. Wiele części trafia do jednego STL jako osobne, niepołączone bryły możliwe do rozdzielenia w slicerze.",
        )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def changed(_e=None):
        app.schedule_preview_update(delay=50, live=False)
    layout.bind("<<ComboboxSelected>>", changed)
    orient.bind("<<ComboboxSelected>>", changed)
    style.bind("<<ComboboxSelected>>", changed)
    panels_mode.bind("<<ComboboxSelected>>", changed)

    note_section, note = collapsible_section(
        "Jak używać",
        "preview_settings_help_collapsed",
        padding=6,
        pady=4,
    )
    ttk.Label(
        note,
        text="SCAD służy do kontroli modelu, STL do druku. Szczegóły są w dymkach przy przyciskach.",
        wraplength=330,
        justify="left",
    ).pack(anchor="w", padx=4, pady=2)
