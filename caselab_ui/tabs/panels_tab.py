"""Budowanie zakładki paneli FRONT/BACK CaseLab 3D.

Moduł zawiera wyłącznie konstrukcję widoku oraz wiązanie istniejących
callbacków aplikacji. Nie zawiera generatora SCAD ani logiki geometrii.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk


def build_panels_tab(app):
    """Zakładka paneli front/back uporządkowana na czytelne sekcje."""
    info = (
        "Panele front/back to osobne maskownice STL. FIX257A pozwala zapisać gotowy panel z otworami, napisami i wypustkami do użycia w innych projektach. "
        "FIX215 porządkuje zakładkę na sekcje: panel, kieszeń, szyny, poprzeczka stop i akcje."
    )
    ttk.Label(app.tab_panels, text=info, wraplength=270).pack(anchor="w", pady=(0, 10))

    app.front_panel_enabled_var = tk.IntVar(value=0)
    app.back_panel_enabled_var = tk.IntVar(value=0)
    app.front_panel_copy_holes_var = tk.IntVar(value=1)
    app.back_panel_copy_holes_var = tk.IntVar(value=1)
    app.panel_slide_lid_lock_var = tk.IntVar(value=0)
    app.front_panel_near_pcb_var = tk.IntVar(value=0)
    app.back_panel_near_pcb_var = tk.IntVar(value=0)
    app.front_panel_mount_mode = tk.StringVar(value="wpuszczany od przodu")
    app.back_panel_mount_mode = tk.StringVar(value="wpuszczany od przodu")

    # FIX238N: narzędzia synchronizacji paneli FRONT/BACK.
    sync_frame = app.blue_label_frame(app.tab_panels, text="Kopiowanie F/B", padding=8)
    sync_frame.pack(anchor="nw", fill="x", pady=(0, 8))
    ttk.Label(
        sync_frame,
        text="Kopiowanie z / na panele: panel, kieszeń, szyny i dolny STOP.",
        wraplength=260
    ).grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=(0, 6))
    ttk.Button(sync_frame, text="F → B", width=8, command=lambda: app.copy_panel_settings_front_back("front", "back")).grid(row=1, column=0, sticky="ew", padx=3, pady=3)
    ttk.Button(sync_frame, text="B → F", width=8, command=lambda: app.copy_panel_settings_front_back("back", "front")).grid(row=1, column=1, sticky="ew", padx=3, pady=3)
    ttk.Button(sync_frame, text="Odśw.", width=8, command=app.schedule_preview_update).grid(row=1, column=2, sticky="ew", padx=3, pady=3)
    ttk.Button(sync_frame, text="Z F→B", width=8, command=app.align_front_back_panel_z).grid(row=2, column=0, sticky="ew", padx=3, pady=3)
    ttk.Button(sync_frame, text="Rozm. F→B", width=10, command=app.fit_front_back_panels_to_same_size).grid(row=2, column=1, columnspan=2, sticky="ew", padx=3, pady=3)
    ttk.Button(sync_frame, text="Dopasuj obudowę do paneli", command=app.fit_case_to_panel_mounts).grid(row=3, column=0, columnspan=3, sticky="ew", padx=3, pady=4)
    for _col in range(3):
        sync_frame.grid_columnconfigure(_col, weight=1)

    panels_row = ttk.Frame(app.tab_panels)
    panels_row.pack(anchor="nw", fill="x")

    front_frame = app.blue_label_frame(panels_row, text="Panel przedni / FRONT", padding=8)
    front_frame.pack(anchor="nw", fill="x", padx=0, pady=(0, 8))

    back_frame = app.blue_label_frame(panels_row, text="Panel tylny / BACK", padding=8)
    back_frame.pack(anchor="nw", fill="x", padx=0, pady=(0, 0))

    # ------------------------------------------------------------------
    # FIX215: pomocnicze budowanie uporządkowanych sekcji panelu.
    # Geometria i nazwy parametrów pozostają bez zmian.
    # ------------------------------------------------------------------
    def make_section(parent, title):
        section = app.blue_label_frame(parent, text=title, padding=6)
        section.pack(anchor="nw", fill="x", padx=0, pady=(0, 6))
        return section

    def build_panel_controls(parent, side, title, enable_text, copy_text, save_text):
        is_front = side == "front"

        basic = make_section(parent, "1. Panel / pozycja")
        enabled_var = app.front_panel_enabled_var if is_front else app.back_panel_enabled_var
        mount_var = app.front_panel_mount_mode if is_front else app.back_panel_mount_mode

        ttk.Checkbutton(
            basic,
            text=enable_text,
            variable=enabled_var,
            command=app.schedule_preview_update
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=3)

        ttk.Label(basic, text="Sposób montażu", width=14, anchor="w").grid(
            row=1, column=0, sticky="w", padx=(4, 8), pady=3
        )
        mount_combo = ttk.Combobox(
            basic,
            textvariable=mount_var,
            values=["wpuszczany od przodu", "wpuszczany od środka", "wsuwany od góry", "scalony — udawany panel w ścianie"],
            width=14,
            state="readonly"
        )
        mount_combo.grid(row=1, column=1, columnspan=2, sticky="w", padx=(0, 3), pady=3)
        if is_front:
            app.front_panel_mount_combo = mount_combo
            app.register_parameter_widget_key(mount_combo, "front_panel_mount")
        else:
            app.back_panel_mount_combo = mount_combo
            app.register_parameter_widget_key(mount_combo, "back_panel_mount")
        # FIX272P: dokładnie jeden callback. Poprzednia wartość pochodzi wyłącznie
        # z ostatniego świadomie zaakceptowanego stanu.
        mount_combo.bind(
            "<<ComboboxSelected>>",
            lambda e, s=side: app.on_panel_mount_selected_confirmed(e, s),
        )
        setattr(app, f"_{side}_panel_mount_confirmed_value", str(mount_var.get()))

        app._add_entry(basic, 2, "Szerokość", f"{side}_panel_w")
        app._add_entry(basic, 3, "Wysokość", f"{side}_panel_h")
        app._add_entry(basic, 4, "Pozycja X środka", f"{side}_panel_x")
        app._add_entry(basic, 5, "Pozycja Z środka", f"{side}_panel_z")

        faux = make_section(parent, "1C. Panel scalony / udawany w ścianie")
        ttk.Label(
            faux,
            text=("Wybierz: „scalony — udawany panel w ścianie”. Panel należy w całości do BODY/dolnej połówki i nigdy nie jest dzielony linią BODY/LID. "
                  "Jeśli wystaje ponad podział, LID automatycznie omija jego obrys z luzem. Otwory i napisy pozostają częścią tego samego BODY STL."),
            foreground="#555555", wraplength=260, justify="left"
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 4))

        presets_frame = make_section(parent, "1A. Szybkie presety panelu")
        ttk.Button(
            presets_frame,
            text="Mały",
            command=lambda s=side: app.apply_panel_quick_preset(s, "small")
        ).grid(row=0, column=0, sticky="w", padx=3, pady=3)
        ttk.Button(
            presets_frame,
            text="Średni",
            command=lambda s=side: app.apply_panel_quick_preset(s, "medium")
        ).grid(row=0, column=1, sticky="w", padx=3, pady=3)
        ttk.Button(
            presets_frame,
            text="Duży",
            command=lambda s=side: app.apply_panel_quick_preset(s, "large")
        ).grid(row=0, column=2, sticky="w", padx=3, pady=3)
        ttk.Button(
            presets_frame,
            text="Serwisowy",
            command=lambda s=side: app.apply_panel_quick_preset(s, "service")
        ).grid(row=1, column=0, columnspan=3, sticky="w", padx=3, pady=3)

        user_presets = make_section(parent, "1B. Własne presety panelu")
        user_var = tk.StringVar(value="")
        setattr(app, f"{side}_user_panel_preset_var", user_var)
        user_combo = ttk.Combobox(user_presets, textvariable=user_var, values=[], width=14, state="readonly")
        setattr(app, f"{side}_user_panel_preset_combo", user_combo)
        user_combo.grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=3)
        ttk.Button(user_presets, text="Wczytaj", command=lambda s=side: app.apply_user_panel_preset(s)).grid(row=1, column=0, sticky="w", padx=3, pady=3)
        ttk.Button(user_presets, text="Zapisz", command=lambda s=side: app.save_user_panel_preset(s)).grid(row=1, column=1, sticky="w", padx=3, pady=3)
        ttk.Button(user_presets, text="Usuń", command=lambda s=side: app.delete_user_panel_preset(s)).grid(row=1, column=2, sticky="w", padx=3, pady=3)

        pocket = make_section(parent, "2. Kieszeń wsuwana od góry")
        app._add_entry(pocket, 0, "Szerokość kieszeni", f"{side}_slide_pocket_w")
        app._add_entry(pocket, 1, "Wysokość kieszeni", f"{side}_slide_pocket_h")
        app._add_entry(pocket, 2, "Pozycja X kieszeni", f"{side}_slide_pocket_x")
        app._add_entry(pocket, 3, "Z kieszeni (0=podłoga)", f"{side}_slide_pocket_z")
        ttk.Label(
            pocket,
            text="Podparcie szyn: 0 = podłoga body, SCAD wtapia w dno o 0.2 mm. Góra kieszeni uwzględnia wpuszczaną pokrywkę/rant",
            foreground="#555555"
        ).grid(row=4, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 3))
        ttk.Button(
            pocket,
            text="Dopasuj\nkieszeń",
            command=lambda s=side: app.fit_slide_pocket_to_panel(s)
        ).grid(row=5, column=0, columnspan=3, sticky="w", padx=3, pady=(6, 3))

        near = make_section(parent, "2B. Panel blisko PCB")
        near_var = app.front_panel_near_pcb_var if is_front else app.back_panel_near_pcb_var
        ttk.Checkbutton(
            near,
            text="Tryb blisko PCB: boczne szyny, wolny środek",
            variable=near_var,
            command=app.schedule_preview_update
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 4))
        app._add_entry(near, 1, "Wolny środek ramki W", f"{side}_panel_center_relief_w")
        ttk.Label(
            near,
            text="Zostawia przerwę w środkowych belkach/stopie panelu, żeby PCB lub złącze nie haczyło przy montażu.",
            foreground="#555555", wraplength=260
        ).grid(row=2, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 3))

        rails = make_section(parent, "3. Szyny lewe/prawe")
        app._add_entry(rails, 0, "Szerokość szyn/ramki", f"{side}_slide_rail_w")
        app._add_entry(rails, 1, "Grubość szyn", f"{side}_slide_rail_d")

        if is_front:
            app.front_slide_left_rail_var = tk.IntVar(value=1)
            app.front_slide_right_rail_var = tk.IntVar(value=1)
            left_var = app.front_slide_left_rail_var
            right_var = app.front_slide_right_rail_var
        else:
            app.back_slide_left_rail_var = tk.IntVar(value=1)
            app.back_slide_right_rail_var = tk.IntVar(value=1)
            left_var = app.back_slide_left_rail_var
            right_var = app.back_slide_right_rail_var

        rail_side = ttk.Frame(rails)
        rail_side.grid(row=2, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 2))
        ttk.Checkbutton(
            rail_side,
            text="Lewa szyna",
            variable=left_var,
            command=app.schedule_preview_update
        ).pack(side="left", padx=(0, 8))
        ttk.Checkbutton(
            rail_side,
            text="Prawa szyna",
            variable=right_var,
            command=app.schedule_preview_update
        ).pack(side="left")

        ttk.Button(
            rails,
            text="Szyny L=P",
            command=lambda s=side: app.sync_slide_rails_left_right(s)
        ).grid(row=3, column=0, columnspan=3, sticky="w", padx=3, pady=(6, 3))

        app._add_entry(rails, 4, "Szer. lewej szyny", f"{side}_slide_left_rail_w")
        app._add_entry(rails, 5, "Szer. prawej szyny", f"{side}_slide_right_rail_w")
        app._add_entry(rails, 6, "Głęb. lewej szyny", f"{side}_slide_left_rail_d")
        app._add_entry(rails, 7, "Głęb. prawej szyny", f"{side}_slide_right_rail_d")

        stop = make_section(parent, "4. Dolna poprzeczka stop")
        if is_front:
            app.front_slide_bottom_stop_var = tk.IntVar(value=1)
            stop_var = app.front_slide_bottom_stop_var
        else:
            app.back_slide_bottom_stop_var = tk.IntVar(value=1)
            stop_var = app.back_slide_bottom_stop_var

        ttk.Checkbutton(
            stop,
            text="Dolna poprzeczka\nSTOP",
            variable=stop_var,
            command=app.schedule_preview_update
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 4))

        ttk.Button(
            stop,
            text="Dopasuj\nSTOP",
            command=lambda s=side: app.fit_stop_bar_to_pocket(s)
        ).grid(row=1, column=0, columnspan=3, sticky="w", padx=3, pady=(4, 4))

        app._add_entry(stop, 2, "Szerokość poprzeczki stop", f"{side}_slide_stop_w")
        app._add_entry(stop, 3, "Pozycja X poprzeczki stop", f"{side}_slide_stop_x")
        app._add_entry(stop, 4, "Podniesienie Z poprzeczki", f"{side}_slide_stop_z_offset")
        app._add_entry(stop, 5, "Wysokość poprzeczki stop", f"{side}_slide_stop_h")
        app._add_entry(stop, 6, "Grubość/głębokość poprzeczki", f"{side}_slide_stop_d")

        actions = make_section(parent, "5. Akcje panelu / modułu")
        copy_var = app.front_panel_copy_holes_var if is_front else app.back_panel_copy_holes_var
        ttk.Checkbutton(
            actions,
            text=copy_text,
            variable=copy_var,
            command=app.schedule_preview_update
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 4))

        ttk.Label(
            actions,
            text="Geometria = same ustawienia panelu. Gotowy moduł = panel + otwory + napisy + wypustki.",
            foreground="#555555",
            wraplength=260,
            justify="left"
        ).grid(row=1, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 4))

        ttk.Button(
            actions,
            text=save_text,
            command=lambda s=side: app.save_panel_settings(s)
        ).grid(row=2, column=0, columnspan=3, sticky="w", padx=3, pady=(4, 4))

        # FIX257A: gotowy panel = geometria + wspólne ustawienia + otwory + wypustki + napisy.
        ttk.Button(
            actions,
            text="Zapisz gotowy\nmoduł",
            command=lambda s=side: app.save_ready_panel_element(s)
        ).grid(row=3, column=0, sticky="ew", padx=3, pady=(4, 4))
        ttk.Button(
            actions,
            text="Wczytaj gotowy\nmoduł",
            command=lambda s=side: app.load_ready_panel_element(s)
        ).grid(row=3, column=1, columnspan=2, sticky="ew", padx=3, pady=(4, 4))

    build_panel_controls(
        front_frame,
        "front",
        "Panel przedni / FRONT",
        "Włącz front",
        "Kopiuj otwory\nfront → panel",
        "Zapisz geometrię\nfront"
    )

    build_panel_controls(
        back_frame,
        "back",
        "Panel tylny / BACK",
        "Włącz back",
        "Kopiuj otwory\nback → panel",
        "Zapisz geometrię\nback"
    )

    # ------------------------------------------------------------------
    # USTAWIENIA WSPÓLNE
    # ------------------------------------------------------------------
    common = app.blue_label_frame(app.tab_panels, text="Ustawienia wspólne paneli", padding=8)
    common.pack(anchor="nw", fill="x", pady=(8, 0))

    common_geom = app.blue_label_frame(common, text="Geometria wspólna", padding=6)
    common_geom.pack(anchor="nw", fill="x", pady=(0, 6))
    app._add_entry(common_geom, 0, "Grubość panelu", "panel_th")
    app._add_entry(common_geom, 1, "Głębokość / pozycja panelu", "panel_recess_depth")
    app._add_entry(common_geom, 2, "Dodatkowe zagłębienie panelu", "panel_recess_sink_extra")
    app._add_entry(common_geom, 3, "Liczba wypustek 0/2/4", "panel_press_tab_count")
    app._add_entry(common_geom, 4, "Wypustka W", "panel_press_tab_w")
    app._add_entry(common_geom, 5, "Wypustka H", "panel_press_tab_h")
    app._add_entry(common_geom, 6, "Wypustka głębokość", "panel_press_tab_depth")
    app._add_entry(common_geom, 7, "Luz gniazda wypustki panelu", "panel_press_tab_clearance")
    app._add_entry(common_geom, 8, "Luz montażowy panelu", "panel_clearance")
    app._add_entry(common_geom, 9, "Luz kieszeni panelu wsuwanego", "panel_pocket_clearance")
    app._add_entry(common_geom, 10, "Promień rogów panelu", "panel_corner_r")
    app._add_entry(common_geom, 11, "Margines wycięcia panelu w BODY", "panel_body_cut_margin")
    app._add_entry(common_geom, 12, "Min. grubość za wpustem", "panel_recess_keep_wall")
    app._add_entry(common_geom, 13, "Min. szerokość ramki", "panel_recess_frame_min")
    app._add_entry(common_geom, 14, "Udawany panel: zagłębienie lica", "panel_fake_inset")
    app._add_entry(common_geom, 15, "Udawany panel: szerokość linii", "panel_fake_seam_w")
    app._add_entry(common_geom, 16, "Udawany panel: głębokość linii", "panel_fake_seam_depth")
    app._add_entry(common_geom, 17, "Udawany panel: luz LID wokół [mm/stronę]", "panel_fake_lid_clearance")

    common_legacy = app.blue_label_frame(common, text="Domyślne wartości / starsze projekty", padding=6)
    common_legacy.pack(anchor="nw", fill="x", pady=(0, 6))
    app._add_entry(common_legacy, 0, "Szerokość przedniej ramki", "panel_rail_w")
    app._add_entry(common_legacy, 1, "Grubość tylnej prowadnicy", "panel_rail_d")
    app._add_entry(common_legacy, 2, "Luz prowadnic od rantu pokrywki", "panel_guide_top_clearance")

    common_lock = app.blue_label_frame(common, text="Lock z pokrywki", padding=6)
    common_lock.pack(anchor="nw", fill="x", pady=(0, 0))
    ttk.Checkbutton(
        common_lock,
        text="Wypustki/blokada panelu wsuwanego od spodu pokrywki",
        variable=app.panel_slide_lid_lock_var,
        command=app.schedule_preview_update
    ).grid(row=0, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 4))
    app._add_entry(common_lock, 1, "Szer. blokady z pokrywki", "panel_slide_lock_w")
    app._add_entry(common_lock, 2, "Głęb. blokady z pokrywki", "panel_slide_lock_d")
    app._add_entry(common_lock, 3, "Wys. blokady z pokrywki", "panel_slide_lock_h")

    # ------------------------------------------------------------------
    # ZAPIS / WCZYTANIE
    # ------------------------------------------------------------------
    io_frame = app.blue_label_frame(app.tab_panels, text="Zapis / wczytanie ustawień paneli", padding=8)
    io_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    ttk.Button(
        io_frame,
        text="Zapisz ustawienia paneli front + back",
        command=app.save_panel_settings
    ).pack(side="left", padx=(0, 6))
    ttk.Button(
        io_frame,
        text="Wczytaj ustawienia paneli",
        command=app.load_panel_settings
    ).pack(side="left", padx=(0, 6))

    note = (
        "Tryb 'wpuszczany od przodu' robi zewnętrzny wpust. "
        "Tryb 'wpuszczany od środka' robi mniejsze okno i panel za ścianką. "
        "Tryb 'wsuwany od góry' robi otwartą od góry kieszeń oraz boczne rowki w ściance. Tryb 'scalony — udawany panel w ścianie' nie tworzy osobnej części: wykonuje płytki odcisk i linię podziału bezpośrednio w ścianie. "
        "FIX217 dodaje szybkie presety oraz własne presety panelu zapisane w katalogu templates jako user_panel_presets.json."
    )
    ttk.Label(app.tab_panels, text=note, wraplength=320, foreground="#555555").pack(anchor="w", pady=(8, 0))

    app.refresh_user_panel_preset_combo()
