"""Budowanie zakładki Eksport CaseLab 3D.

Moduł zawiera wyłącznie konstruktor kontrolek. Logika eksportu i callbacki
pozostają w CaseLabApp.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk


def build_export_tab(self):
    """FIX251B: ciaśniejsza zakładka Eksport w układzie operatorskim.

    Układ jest wyłącznie warstwą GUI. Nie zmienia generatora SCAD/STL,
    plików JSON, Liniału ani mechaniki eksportu. Sekcje mniej używane są
    zwijane, żeby odzyskać miejsce w zakładce Eksport.
    """
    try:
        self.export_section_open_vars = {}
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def export_section(title, note="", default_open=True, darker=True):
        bg = "#dbeafe" if darker else "#eaf2ff"
        header_bg = "#bfdbfe" if darker else "#d7e8ff"
        outer = tk.Frame(self.tab_export, bg=bg, bd=1, relief="solid")
        outer.pack(anchor="nw", fill="x", padx=0, pady=(3, 2))

        header = tk.Frame(outer, bg=header_bg)
        header.pack(fill="x")

        state_var = tk.BooleanVar(value=bool(default_open))
        body = tk.Frame(outer, bg=bg)

        def _refresh_button():
            try:
                toggle_btn.configure(text=("▼" if state_var.get() else "►"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def _toggle():
            try:
                if state_var.get():
                    body.pack_forget()
                    state_var.set(False)
                else:
                    body.pack(fill="x", padx=4, pady=(3, 3))
                    state_var.set(True)
                _refresh_button()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        toggle_btn = tk.Button(
            header,
            text=("▼" if default_open else "►"),
            width=2,
            command=_toggle,
            bg=header_bg,
            activebackground="#93c5fd",
            relief="flat",
            font=("Segoe UI", 8, "bold"),
        )
        toggle_btn.pack(side="left", padx=(2, 1), pady=1)
        tk.Label(
            header,
            text=title,
            bg=header_bg,
            fg="#0f2f55",
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(2, 6), pady=2)
        if note:
            tk.Label(
                header,
                text=note,
                bg=header_bg,
                fg="#1f4e79",
                font=("Segoe UI", 7),
            ).pack(side="left", padx=(0, 4), pady=2)

        if default_open:
            body.pack(fill="x", padx=4, pady=(3, 3))
        self.export_section_open_vars[title] = state_var
        return body

    def row(parent, title=None, pady=(0, 1)):
        r = ttk.Frame(parent)
        r.pack(anchor="w", fill="x", pady=pady)
        if title is not None:
            ttk.Label(r, text=title, width=8).pack(side="left", padx=(0, 2))
        return r

    def compact_buttons(parent, items, max_cols=4, padx=1, pady=0):
        """Układa przyciski gęsto jak panel operatorski."""
        box = ttk.Frame(parent)
        box.pack(side="left", anchor="w")
        for idx, item in enumerate(items):
            text, cmd, width = item
            rr = idx // max_cols
            cc = idx % max_cols
            btn = ttk.Button(box, text=text, width=width, command=cmd)
            btn.grid(
                row=rr, column=cc, sticky="w", padx=(0 if cc == 0 else padx, padx), pady=pady
            )
            try:
                self.attach_field_tooltip(btn, self.get_export_button_tooltip(text))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return box

    # ------------------------------------------------------------------
    # 1. Najważniejsze akcje eksportu — zawsze na górze.
    # ------------------------------------------------------------------
    fast = export_section(
        "1. Szybki eksport",
        "SCAD / PNG / STL",
        default_open=True,
        darker=True,
    )
    status_row = ttk.Frame(fast)
    status_row.pack(anchor="w", fill="x", padx=1, pady=(0, 2))
    for label_var in [
        getattr(self, "top_status_project_var", None),
        getattr(self, "top_status_png_var", None),
        getattr(self, "top_status_stl_var", None),
        getattr(self, "top_status_openscad_var", None),
    ]:
        if label_var is not None:
            ttk.Label(status_row, textvariable=label_var, foreground="#1f4e79").pack(side="left", padx=(0, 10))

    r = row(fast, "Akcje:")
    compact_buttons(r, [
        ("SCAD", self.generate_scad_file, 8),
        ("SCAD >", self.open_scad_in_openscad, 8),
        ("STL", self.generate_stl_file, 8),
        ("ALL STL", self.generate_complete_stl_set, 9),
        ("TEST STL", self.generate_print_test_stl_set, 9),
        ("TESTY / KALIBRACJA", self.open_selected_feature_coupon_dialog, 9),
        ("PNG", self.generate_png_preview_file, 8),
        ("6 PNG", self.generate_png_preview_set, 8),
        ("Paczka", self.generate_print_package_basic, 9),
        ("TEST PROJEKTU", self.run_complete_project_test, 14),
    ], max_cols=4)

    r = row(fast, "BAT:")
    compact_buttons(r, [
        ("1 PNG", self.launch_single_png_bat, 8),
        ("6 PNG", self.launch_viewset_png_bat, 8),
        ("STL", self.launch_stl_bat, 8),
        ("Status", self.refresh_export_diagnostics, 8),
        ("Output", self.open_output_folder, 8),
    ], max_cols=4)

    r = row(fast, "Preset:")
    compact_buttons(r, [
        ("Test", self.run_export_preset_test, 8),
        ("Druk", self.run_export_preset_print, 8),
        ("Prezent.", self.run_export_preset_presentation, 9),
        ("Paczka", self.run_export_preset_full_package, 8),
    ], max_cols=4)

    r = row(fast, "Profil:")
    compact_buttons(r, [
        ("Szybki", lambda: self.apply_export_work_profile("fast"), 8),
        ("Dokladny", lambda: self.apply_export_work_profile("check"), 9),
        ("Final", lambda: self.apply_export_work_profile("print"), 8),
        ("Reset", self.reset_export_openscad_safe_defaults, 8),
    ], max_cols=4)

    ready = export_section(
        "2. Gotowosc plikow",
        "SCAD / STL / PNG",
        default_open=True,
        darker=False,
    )
    ready_top = ttk.Frame(ready)
    ready_top.pack(anchor="w", fill="x", padx=1, pady=(0, 2))
    self.export_ready_status_var = tk.StringVar(value="Output: ?")
    ttk.Label(ready_top, textvariable=self.export_ready_status_var, foreground="#1f4e79").pack(side="left", padx=(0, 10))
    ttk.Button(ready_top, text="Odswiez", width=9, command=self.refresh_export_ready_table).pack(side="left", padx=(0, 3))
    ttk.Button(ready_top, text="Otworz", width=8, command=self.open_selected_export_ready_file).pack(side="left", padx=(0, 3))
    ttk.Button(ready_top, text="Output", width=8, command=self.open_output_folder).pack(side="left")

    ready_columns = ("element", "scad", "stl", "png", "date", "size")
    self.export_ready_tree = ttk.Treeview(ready, columns=ready_columns, show="headings", height=6, selectmode="browse")
    for key, title, width, stretch in [
        ("element", "Element", 110, False),
        ("scad", "SCAD", 62, False),
        ("stl", "STL", 62, False),
        ("png", "PNG", 76, False),
        ("date", "Data", 118, False),
        ("size", "Rozmiar", 82, False),
    ]:
        self.export_ready_tree.heading(key, text=title)
        self.export_ready_tree.column(key, width=width, minwidth=50, stretch=stretch, anchor="w")
    self.export_ready_tree.pack(fill="x", padx=1, pady=(0, 2))
    self.export_ready_tree.tag_configure("ready_ok", background="#dcfce7")
    self.export_ready_tree.tag_configure("ready_old", background="#fef9c3")
    self.export_ready_tree.tag_configure("ready_missing", background="#fee2e2")
    self.export_ready_tree.bind("<Double-1>", lambda _event: self.open_selected_export_ready_file())
    self.attach_field_tooltip(
        self.export_ready_tree,
        "Tabela pokazuje, czy dla aktualnej nazwy eksportu istnieja pliki SCAD, STL i PNG. STARE oznacza plik starszy niz SCAD.",
    )

    # ------------------------------------------------------------------
    # 2. Ustawienia plików, trybu i OpenSCAD.
    # ------------------------------------------------------------------
    settings = export_section(
        "3. Pliki i ustawienia",
        "nazwa / tryb / OpenSCAD",
        default_open=True,
        darker=True,
    )
    frame = ttk.Frame(settings)
    frame.pack(anchor="nw", fill="x")
    for col in range(6):
        frame.columnconfigure(col, weight=0)
    frame.columnconfigure(1, weight=1)

    file_name_lbl = ttk.Label(frame, text="Nazwa")
    file_name_lbl.grid(row=0, column=0, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(file_name_lbl, self.get_field_tooltip_text("export_file_name", "Nazwa pliku"))
    self.file_name_entry = ttk.Entry(frame, width=14)
    self.file_name_entry.grid(row=0, column=1, sticky="ew", padx=3, pady=2)
    self.attach_field_tooltip(self.file_name_entry, self.get_field_tooltip_text("export_file_name", "Nazwa pliku"))
    ttk.Label(frame, text="bez ext.", foreground="#666666").grid(row=0, column=2, sticky="w", padx=2, pady=1)

    export_mode_lbl = ttk.Label(frame, text="Tryb")
    export_mode_lbl.grid(row=0, column=3, sticky="e", padx=(12, 3), pady=2)
    self.attach_field_tooltip(export_mode_lbl, self.get_field_tooltip_text("export_mode", "Tryb"))
    self.export_mode = ttk.Combobox(frame, values=["assembly", "selection", "body", "lid", "half_lower", "half_upper", "panel_front", "panel_back", "display_clamp", "display_bezel", "display_bezel_fit_test", "display_bezel_fit_segment", "tilting_display_panel", "tilting_display_base", "tilting_display_pin", "tilting_display_set", "tilting_display_section", "tilting_display_calibration_test", "tilting_display_exploded", "battery_cover", "lightpipe", "lightpipe_clear", "lightpipe_holder", "lightpipe_pair", "test_front", "test_back", "test_left", "test_right", "test_bottom", "test_lid"], width=14, state="readonly")
    self.export_mode.grid(row=0, column=4, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(self.export_mode, self.get_field_tooltip_text("export_mode", "Tryb"))
    self.export_mode.bind("<<ComboboxSelected>>", self.refresh_stl_export_mode_indicator, add="+")

    output_dir_lbl = ttk.Label(frame, text="Output")
    output_dir_lbl.grid(row=1, column=0, sticky="w", padx=3, pady=(4, 1))
    self.attach_field_tooltip(output_dir_lbl, self.get_field_tooltip_text("output_dir", "Katalog wyjściowy"))
    self.output_dir_entry = ttk.Entry(frame, textvariable=self.output_dir_var, width=14)
    self.output_dir_entry.grid(row=1, column=1, columnspan=4, sticky="ew", padx=3, pady=(4, 1))
    self.attach_field_tooltip(self.output_dir_entry, self.get_field_tooltip_text("output_dir", "Katalog wyjściowy"))

    out_btns = ttk.Frame(frame)
    out_btns.grid(row=2, column=1, columnspan=4, sticky="w", padx=3, pady=(0, 4))
    compact_buttons(out_btns, [
        ("...", self.browse_output_dir, 4),
        ("Folder", self.open_output_dir, 8),
        ("Output", self.open_output_folder, 8),
    ], max_cols=4)

    openscad_lbl = ttk.Label(frame, text="OpenSCAD")
    openscad_lbl.grid(row=3, column=0, sticky="w", padx=3, pady=(4, 1))
    self.attach_field_tooltip(openscad_lbl, self.get_field_tooltip_text("openscad_path", "OpenSCAD"))
    self.openscad_path_entry = ttk.Entry(frame, textvariable=self.openscad_path_var, width=14)
    self.openscad_path_entry.grid(row=3, column=1, columnspan=4, sticky="ew", padx=3, pady=(4, 1))
    self.attach_field_tooltip(self.openscad_path_entry, self.get_field_tooltip_text("openscad_path", "OpenSCAD"))

    scad_btns = ttk.Frame(frame)
    scad_btns.grid(row=4, column=1, columnspan=4, sticky="w", padx=3, pady=(0, 2))
    compact_buttons(scad_btns, [
        ("...", self.browse_openscad_path, 4),
        ("Exe", self.choose_openscad_exe_path, 6),
        ("Portable", self.detect_portable_openscad, 9),
        ("Szukaj", lambda: self.detect_openscad_exe_path(silent=False), 7),
        ("Pobierz", self.open_openscad_download_page, 8),
        ("Status", lambda: self.refresh_openscad_runtime_status(show_popup=True), 8),
        ("Reset", self.reset_export_openscad_safe_defaults, 8),
        ("Zapisz", self.save_app_config, 7),
    ], max_cols=4)

    openscad_status_row = ttk.Frame(frame)
    openscad_status_row.grid(row=5, column=1, columnspan=4, sticky="ew", padx=3, pady=(0, 4))
    ttk.Label(
        openscad_status_row,
        textvariable=self.openscad_runtime_status_var,
        foreground="#1f4e79",
        wraplength=520,
    ).pack(side="left", fill="x", expand=True)

    render_settings = ttk.Frame(settings)
    render_settings.pack(fill="x", padx=3, pady=(2, 0))
    self.openscad_img_w_var = tk.StringVar(value="1400")
    self.openscad_img_h_var = tk.StringVar(value="1000")
    self.openscad_camera_distance_var = tk.StringVar(value="260")
    self.load_openscad_render_settings_to_ui()
    png_w_lbl = ttk.Label(render_settings, text="PNG W:")
    png_w_lbl.pack(side="left")
    self.attach_field_tooltip(png_w_lbl, self.get_field_tooltip_text("openscad_img_w", "PNG W"))
    self.openscad_img_w_entry = ttk.Entry(render_settings, textvariable=self.openscad_img_w_var, width=7)
    self.openscad_img_w_entry.pack(side="left", padx=(3, 8))
    self.attach_field_tooltip(self.openscad_img_w_entry, self.get_field_tooltip_text("openscad_img_w", "PNG W"))
    png_h_lbl = ttk.Label(render_settings, text="H:")
    png_h_lbl.pack(side="left")
    self.attach_field_tooltip(png_h_lbl, self.get_field_tooltip_text("openscad_img_h", "PNG H"))
    self.openscad_img_h_entry = ttk.Entry(render_settings, textvariable=self.openscad_img_h_var, width=7)
    self.openscad_img_h_entry.pack(side="left", padx=(3, 8))
    self.attach_field_tooltip(self.openscad_img_h_entry, self.get_field_tooltip_text("openscad_img_h", "PNG H"))
    camera_lbl = ttk.Label(render_settings, text="Kamera:")
    camera_lbl.pack(side="left")
    self.attach_field_tooltip(camera_lbl, self.get_field_tooltip_text("openscad_camera_distance", "Kamera"))
    self.openscad_camera_distance_entry = ttk.Entry(render_settings, textvariable=self.openscad_camera_distance_var, width=7)
    self.openscad_camera_distance_entry.pack(side="left", padx=(3, 8))
    self.attach_field_tooltip(self.openscad_camera_distance_entry, self.get_field_tooltip_text("openscad_camera_distance", "Kamera"))
    save_png_settings_btn = ttk.Button(render_settings, text="Zapisz PNG", command=self.save_openscad_render_settings)
    save_png_settings_btn.pack(side="left", padx=(6, 0))
    self.attach_field_tooltip(save_png_settings_btn, self.get_export_button_tooltip("Zapisz ustawienia PNG"))

    # ------------------------------------------------------------------
    # 3. Opcje PNG — średnio ważne, otwarte domyślnie.
    # ------------------------------------------------------------------
    png_opts = export_section(
        "4. Opcje PNG",
        "widok / jakość / HTML",
        default_open=False,
        darker=False,
    )
    png_frame = ttk.Frame(png_opts)
    png_frame.pack(anchor="nw", fill="x")
    png_mode_lbl = ttk.Label(png_frame, text="Widok PNG")
    png_mode_lbl.grid(row=0, column=0, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(png_mode_lbl, self.get_field_tooltip_text("png_preview_mode", "Widok PNG"))
    self.png_preview_mode_combo = ttk.Combobox(
        png_frame,
        textvariable=self.png_preview_mode_var,
        values=["jak tryb eksportu", "assembly", "body", "lid", "half_lower", "half_upper", "panel_front", "panel_back", "display_clamp", "battery_cover", "test_front", "test_back", "test_left", "test_right", "test_bottom", "test_lid"],
        width=14,
        state="readonly"
    )
    self.png_preview_mode_combo.grid(row=0, column=1, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(self.png_preview_mode_combo, self.get_field_tooltip_text("png_preview_mode", "Widok PNG"))
    png_quality_lbl = ttk.Label(png_frame, text="Jakość / rozmiar")
    png_quality_lbl.grid(row=0, column=2, sticky="e", padx=(16, 3), pady=2)
    self.attach_field_tooltip(png_quality_lbl, self.get_field_tooltip_text("png_preview_quality", "Jakość / rozmiar"))
    self.png_preview_quality_combo = ttk.Combobox(
        png_frame,
        textvariable=self.png_preview_quality_var,
        values=["szybka 800x600", "normalna 1200x900", "wysoka 1600x1200", "bardzo wysoka 2000x1500"],
        width=14,
        state="readonly"
    )
    self.png_preview_quality_combo.grid(row=0, column=3, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(self.png_preview_quality_combo, self.get_field_tooltip_text("png_preview_quality", "Jakość / rozmiar"))
    png_checks = ttk.Frame(png_frame)
    png_checks.grid(row=1, column=0, columnspan=4, sticky="w", padx=3, pady=(4, 0))
    self.png_preview_viewall_check = ttk.Checkbutton(png_checks, text="Dopasuj cały model", variable=self.png_preview_viewall_var)
    self.png_preview_viewall_check.pack(side="left", padx=(0, 12))
    self.attach_field_tooltip(self.png_preview_viewall_check, self.get_field_tooltip_text("png_preview_viewall", "Dopasuj cały model"))
    self.png_preview_open_check = ttk.Checkbutton(png_checks, text="Otwórz po wygenerowaniu", variable=self.png_preview_open_var)
    self.png_preview_open_check.pack(side="left", padx=(0, 12))
    self.attach_field_tooltip(self.png_preview_open_check, self.get_field_tooltip_text("png_preview_open", "Otwórz po wygenerowaniu"))
    self.png_html_auto_check = ttk.Checkbutton(png_checks, text="HTML po komplecie PNG", variable=self.png_html_auto_var)
    self.png_html_auto_check.pack(side="left")
    self.attach_field_tooltip(self.png_html_auto_check, self.get_field_tooltip_text("png_html_auto", "HTML po komplecie PNG"))

    # W1745O6A: sterowanie F6 i profiler są celowo umieszczone po LEWEJ,
    # bez długiego poziomego wiersza. Dzięki temu przyciski pozostają dostępne
    # także przy wąskim oknie programu. Sekcja znajduje się bezpośrednio pod
    # zaznaczeniem „Dopasuj cały model”, zgodnie z układem operatorskim.
    f6_settings = ttk.Frame(png_frame)
    f6_settings.grid(row=2, column=0, columnspan=4, sticky="w", padx=3, pady=(7, 1))

    ttk.Label(f6_settings, text="F6 assembly:").grid(row=0, column=0, sticky="w", pady=(0, 2))
    self.openscad_assembly_f6_quality_combo = ttk.Combobox(
        f6_settings,
        textvariable=self.openscad_assembly_f6_quality_var,
        values=["AUTO — tapeta 48", "Szybki 40", "Zbalansowany 48", "Pełny fn projektu"],
        width=14,
        state="readonly",
    )
    self.openscad_assembly_f6_quality_combo.grid(row=0, column=1, sticky="w", padx=(4, 0), pady=(0, 2))

    f6_actions = ttk.Frame(f6_settings)
    f6_actions.grid(row=1, column=0, columnspan=2, sticky="w", pady=(1, 2))
    ttk.Button(f6_actions, text="Profiluj części", command=self.profile_f6_parts).pack(side="left", padx=(0, 4))
    ttk.Button(f6_actions, text="Raport", command=self.open_latest_f6_profile_report).pack(side="left")

    ttk.Label(
        f6_settings,
        text="AUTO: cap 48 przy ≥60 elementach tapety. STL BODY/LID/połówki zawsze = pełna jakość.",
        foreground="#666666",
        wraplength=250,
        justify="left",
    ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 2))

    self.f6_profile_status_var = tk.StringVar(value="Profil F6: jeszcze nie wykonano")
    ttk.Label(
        f6_settings,
        textvariable=self.f6_profile_status_var,
        foreground="#1f4e79",
        wraplength=250,
        justify="left",
    ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(0, 3))

    ttk.Separator(f6_settings, orient="horizontal").grid(row=4, column=0, columnspan=2, sticky="ew", pady=(4, 5))
    ttk.Label(f6_settings, text="Dokładny cache STL:").grid(row=5, column=0, columnspan=2, sticky="w", pady=(0, 2))
    cache_actions = ttk.Frame(f6_settings)
    cache_actions.grid(row=6, column=0, columnspan=2, sticky="w", pady=(0, 2))
    ttk.Button(cache_actions, text="Buduj / odśwież cache", command=self.build_exact_stl_cache).pack(side="left", padx=(0, 4))
    ttk.Button(cache_actions, text="Assembly cache", command=self.open_exact_cached_assembly).pack(side="left")

    ttk.Button(
        f6_settings,
        text="Odśwież zmienione + otwórz assembly",
        command=self.refresh_exact_cache_and_open,
    ).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(1, 3))

    cache_tools = ttk.Frame(f6_settings)
    cache_tools.grid(row=8, column=0, columnspan=2, sticky="w", pady=(0, 2))
    ttk.Button(cache_tools, text="Sprawdź status", command=self.refresh_exact_cache_status).pack(side="left", padx=(0, 4))
    ttk.Button(cache_tools, text="Wyczyść cache", command=self.clear_exact_stl_cache).pack(side="left")

    self.exact_cache_status_var = tk.StringVar(value="Cache dokładny: jeszcze nie sprawdzony")
    ttk.Label(
        f6_settings,
        textvariable=self.exact_cache_status_var,
        foreground="#216e39",
        wraplength=250,
        justify="left",
    ).grid(row=9, column=0, columnspan=2, sticky="w", pady=(0, 1))

    self.exact_cache_parts_var = tk.StringVar(value="HIT / RENDER: kliknij „Sprawdź status”.")
    ttk.Label(
        f6_settings,
        textvariable=self.exact_cache_parts_var,
        foreground="#555555",
        wraplength=250,
        justify="left",
    ).grid(row=10, column=0, columnspan=2, sticky="w", pady=(0, 3))

    ttk.Label(
        f6_settings,
        text="Spatial Z: wzory/otwory FRONT/BACK/LEFT/RIGHT przebudowują tylko połówkę, której zakres Z dotykają; styk = obie. Zgodny cache z poprzedniej paczki jest importowany automatycznie.",
        foreground="#666666",
        wraplength=250,
        justify="left",
    ).grid(row=11, column=0, columnspan=2, sticky="w", pady=(0, 3))

    ttk.Label(
        png_frame,
        text="'Jak tryb eksportu' używa pola Tryb. PNG zapisuje się w katalogu wyjściowym.",
        foreground="#666666",
        wraplength=320
    ).grid(row=3, column=0, columnspan=4, sticky="w", padx=3, pady=(4, 0))

    # ------------------------------------------------------------------
    # 4. Diagnostyka i logi — zwijane, żeby nie zabierały miejsca.
    # ------------------------------------------------------------------
    diagnostics = export_section(
        "5. Diagnostyka i logi",
        "raporty / logi / BAT",
        default_open=False,
        darker=True,
    )
    r = row(diagnostics, "Raport:")
    compact_buttons(r, [
        ("Odśwież", self.refresh_export_diagnostics, 10),
        ("Kopiuj", self.copy_export_diagnostics_to_clipboard, 10),
        ("Sprawdź PNG", self.check_openscad_png_viewset, 12),
        ("Kopiuj PNG", self.copy_png_viewset_check_to_clipboard, 11),
    ], max_cols=4)
    r = row(diagnostics, "Logi:")
    compact_buttons(r, [
        ("PNG", self.open_png_viewset_log, 8),
        ("STL", self.open_stl_render_log, 8),
        ("BAT", self.open_bat_start_log, 8),
        ("Log BAT", self.open_openscad_render_log, 10),
        ("Pokaż LOG", self.toggle_log_panel, 11),
    ], max_cols=4)
    r = row(diagnostics, "Odtwórz:")
    compact_buttons(r, [
        ("BAT 1 PNG", self.create_openscad_png_bat, 11),
        ("BAT 6 PNG", self.create_openscad_png_viewset_bat, 11),
        ("BAT STL", self.create_openscad_stl_bat, 10),
        ("HTML", self.create_openscad_viewset_html, 8),
        ("Otwórz HTML", self.open_openscad_viewset_html, 12),
    ], max_cols=4)
    r = row(diagnostics, "Pliki:")
    compact_buttons(r, [
        ("Otwórz STL", self.open_latest_stl_file, 11),
        ("Pokaż STL", self.reveal_latest_stl_file, 11),
        ("Otwórz PNG", self.open_latest_png_file, 11),
        ("Wyczyść", self.cleanup_output_generated_files, 10),
    ], max_cols=4)

    diag_text_frame = ttk.Frame(diagnostics)
    diag_text_frame.pack(fill="x", padx=3, pady=(4, 0))
    self.export_diagnostics_text = tk.Text(
        diag_text_frame,
        height=5,
        wrap="none",
        yscrollcommand=lambda first, last: self.export_diagnostics_scrollbar.set(first, last)
    )
    self.export_diagnostics_text.pack(side="left", fill="x", expand=True)
    self.attach_field_tooltip(self.export_diagnostics_text, self.get_field_tooltip_text("export_diagnostics", "Diagnostyka eksportu"))
    self.export_diagnostics_scrollbar = ttk.Scrollbar(
        diag_text_frame,
        orient="vertical",
        command=self.export_diagnostics_text.yview
    )
    self.export_diagnostics_scrollbar.pack(side="right", fill="y")

    def _export_diag_mousewheel(event):
        if getattr(event, "num", None) == 4:
            self.export_diagnostics_text.yview_scroll(-3, "units")
        elif getattr(event, "num", None) == 5:
            self.export_diagnostics_text.yview_scroll(3, "units")
        else:
            delta = int(-1 * (event.delta / 120)) if event.delta else 0
            self.export_diagnostics_text.yview_scroll(delta * 3, "units")
        return "break"

    self.export_diagnostics_text.bind("<MouseWheel>", _export_diag_mousewheel)
    self.export_diagnostics_text.bind("<Button-4>", _export_diag_mousewheel)
    self.export_diagnostics_text.bind("<Button-5>", _export_diag_mousewheel)
    self.export_diagnostics_text.configure(state="disabled")
    self.after(300, self.refresh_export_diagnostics)

    # ------------------------------------------------------------------
    # 5. Podgląd PNG — ważny wizualnie, ale niżej niż generowanie.
    # ------------------------------------------------------------------
    viewer_body = export_section(
        "6. Podgląd PNG",
        "galeria / zoom",
        default_open=False,
        darker=False,
    )
    viewer = ttk.Frame(viewer_body)
    viewer.pack(anchor="nw", fill="both", expand=True)
    viewer.columnconfigure(0, weight=1)
    viewer.rowconfigure(4, weight=1)

    header_row = ttk.Frame(viewer)
    header_row.grid(row=0, column=0, sticky="ew", padx=3, pady=(0, 2))
    header_row.columnconfigure(0, weight=1)
    ttk.Label(header_row, text="Plik PNG").grid(row=0, column=0, sticky="w")
    ttk.Label(header_row, textvariable=self.export_png_gallery_status_var, foreground="#666666").grid(row=0, column=1, sticky="e")

    self.export_png_combo = ttk.Combobox(viewer, textvariable=self.export_png_selected_var, width=14, state="readonly")
    self.export_png_combo.grid(row=1, column=0, sticky="ew", padx=3, pady=(0, 4))
    self.attach_field_tooltip(self.export_png_combo, self.get_field_tooltip_text("export_png_combo", "Plik PNG"))
    self.export_png_combo.bind("<<ComboboxSelected>>", self.on_export_png_selected)

    png_btns = ttk.Frame(viewer)
    png_btns.grid(row=2, column=0, sticky="w", padx=3, pady=(0, 6))
    self.png_prev_btn = ttk.Button(png_btns, text="Poprzedni", width=11, command=self.show_previous_export_png)
    self.png_prev_btn.grid(row=0, column=0, padx=(0, 3), pady=2)
    self.attach_field_tooltip(self.png_prev_btn, self.get_export_button_tooltip("Poprzedni"))

    self.png_next_btn = ttk.Button(png_btns, text="Następny", width=11, command=self.show_next_export_png)
    self.png_next_btn.grid(row=0, column=1, padx=3, pady=2)
    self.attach_field_tooltip(self.png_next_btn, self.get_export_button_tooltip("Następny"))

    self.png_refresh_btn = ttk.Button(png_btns, text="Odśwież", width=10, command=self.refresh_export_png_list)
    self.png_refresh_btn.grid(row=1, column=0, padx=(0, 3), pady=2)
    self.attach_field_tooltip(self.png_refresh_btn, "Odświeża listę plików PNG w katalogu wyjściowym.")

    self.png_latest_btn = ttk.Button(png_btns, text="Ostatni", width=10, command=self.show_latest_export_png)
    self.png_latest_btn.grid(row=1, column=1, padx=3, pady=2)
    self.attach_field_tooltip(self.png_latest_btn, self.get_export_button_tooltip("Ostatni"))

    self.png_open_btn = ttk.Button(png_btns, text="Otwórz PNG", width=11, command=self.open_selected_export_png)
    self.png_open_btn.grid(row=1, column=2, padx=3, pady=2)
    self.attach_field_tooltip(self.png_open_btn, self.get_export_button_tooltip("Otwórz PNG"))

    self.png_folder_btn = ttk.Button(png_btns, text="Folder", width=10, command=self.open_selected_export_png_folder)
    self.png_folder_btn.grid(row=1, column=3, padx=3, pady=2)
    self.attach_field_tooltip(self.png_folder_btn, "Otwiera folder, w którym znajduje się wybrany obraz PNG.")

    self.png_gallery_html_btn = ttk.Button(png_btns, text="Galeria HTML", width=14, command=self.create_png_html_gallery)
    self.png_gallery_html_btn.grid(row=0, column=2, padx=3, pady=2, sticky="w")
    self.attach_field_tooltip(self.png_gallery_html_btn, self.get_export_button_tooltip("Galeria HTML"))

    self.png_open_html_btn = ttk.Button(png_btns, text="Otwórz HTML", width=14, command=self.open_last_png_html_gallery)
    self.png_open_html_btn.grid(row=0, column=3, padx=3, pady=2, sticky="w")
    self.attach_field_tooltip(self.png_open_html_btn, self.get_export_button_tooltip("Otwórz HTML"))

    self.png_gallery_zip_btn = ttk.Button(png_btns, text="ZIP galerii", width=14, command=self.create_png_gallery_zip)
    self.png_gallery_zip_btn.grid(row=2, column=0, padx=(0, 3), pady=(4, 2), sticky="w")
    self.attach_field_tooltip(self.png_gallery_zip_btn, self.get_export_button_tooltip("ZIP galerii"))

    zoom_btns = ttk.Frame(viewer)
    zoom_btns.grid(row=3, column=0, sticky="w", padx=3, pady=(0, 6))
    zoom_lbl = ttk.Label(zoom_btns, text="Zoom")
    zoom_lbl.pack(side="left", padx=(0, 4))
    self.attach_field_tooltip(zoom_lbl, "Sterowanie powiększeniem podglądu PNG.")

    self.png_zoom_out_btn = ttk.Button(zoom_btns, text="-", width=4, command=self.zoom_export_png_out)
    self.png_zoom_out_btn.pack(side="left", padx=(0, 3))
    self.attach_field_tooltip(self.png_zoom_out_btn, self.get_export_button_tooltip("-"))

    self.png_zoom_in_btn = ttk.Button(zoom_btns, text="+", width=4, command=self.zoom_export_png_in)
    self.png_zoom_in_btn.pack(side="left", padx=(0, 3))
    self.attach_field_tooltip(self.png_zoom_in_btn, self.get_export_button_tooltip("+"))

    self.png_zoom_100_btn = ttk.Button(zoom_btns, text="100%", width=7, command=self.zoom_export_png_100)
    self.png_zoom_100_btn.pack(side="left", padx=(0, 3))
    self.attach_field_tooltip(self.png_zoom_100_btn, self.get_export_button_tooltip("100%"))

    self.png_zoom_fit_btn = ttk.Button(zoom_btns, text="Dopasuj", width=9, command=self.zoom_export_png_fit)
    self.png_zoom_fit_btn.pack(side="left", padx=(0, 6))
    self.attach_field_tooltip(self.png_zoom_fit_btn, self.get_export_button_tooltip("Dopasuj"))

    self.png_zoom_status_label = ttk.Label(zoom_btns, textvariable=self.export_png_zoom_var, foreground="#666666")
    self.png_zoom_status_label.pack(side="left")
    self.attach_field_tooltip(self.png_zoom_status_label, "Aktualny zoom podglądu PNG.")

    png_canvas_frame = ttk.Frame(viewer)
    png_canvas_frame.grid(row=4, column=0, sticky="nsew", padx=3, pady=(0, 4))
    png_canvas_frame.rowconfigure(0, weight=1)
    png_canvas_frame.columnconfigure(0, weight=1)
    self.export_png_canvas = tk.Canvas(
        png_canvas_frame,
        width=640,
        height=220,
        bg="white",
        highlightthickness=1,
        highlightbackground="#aaaaaa",
        takefocus=True
    )
    self.export_png_canvas.grid(row=0, column=0, sticky="nsew")
    self.attach_field_tooltip(self.export_png_canvas, self.get_field_tooltip_text("export_png_canvas", "Podgląd PNG"))
    self.export_png_vscroll = ttk.Scrollbar(png_canvas_frame, orient="vertical", command=self.export_png_canvas.yview)
    self.export_png_hscroll = ttk.Scrollbar(png_canvas_frame, orient="horizontal", command=self.export_png_canvas.xview)
    self.export_png_canvas.configure(xscrollcommand=self.export_png_hscroll.set, yscrollcommand=self.export_png_vscroll.set)
    self.export_png_vscroll.grid(row=0, column=1, sticky="ns")
    self.export_png_hscroll.grid(row=1, column=0, sticky="ew")
    self.export_png_canvas.bind("<Enter>", lambda _event: self.export_png_canvas.focus_set())
    self.export_png_canvas.bind("<MouseWheel>", self.on_export_png_mouse_wheel_zoom)
    self.export_png_canvas.bind("<Button-4>", self.on_export_png_mouse_wheel_zoom)
    self.export_png_canvas.bind("<Button-5>", self.on_export_png_mouse_wheel_zoom)
    self.export_png_canvas.bind("<ButtonPress-1>", self.on_export_png_pan_start)
    self.export_png_canvas.bind("<B1-Motion>", self.on_export_png_pan_drag)
    self.export_png_canvas.bind("<ButtonRelease-1>", self.on_export_png_pan_end)
    self.export_png_canvas.bind("<ButtonPress-2>", self.on_export_png_pan_start)
    self.export_png_canvas.bind("<B2-Motion>", self.on_export_png_pan_drag)
    self.export_png_canvas.bind("<ButtonRelease-2>", self.on_export_png_pan_end)
    self.export_png_canvas.bind("<Configure>", self.on_export_png_canvas_configure)
    ttk.Label(viewer, textvariable=self.export_png_info_var, foreground="#444444", wraplength=320).grid(row=5, column=0, sticky="w", padx=3, pady=(2, 0))

    # ------------------------------------------------------------------
    # 6. Projekt JSON — przydatne, ale mniej krytyczne w czasie eksportu.
    # ------------------------------------------------------------------
    project_frame = export_section(
        "7. Projekt JSON",
        "zapis / kopie / ostatnie",
        default_open=False,
        darker=True,
    )
    # FIX278W1694: operacje plikowe i projektowe przeniesiono do menu
    # Plik/Projekt. W zakładce Eksport pozostaje tylko lista ostatnich projektów,
    # ponieważ jest użyteczna przy pracy z wynikami eksportu.
    ttk.Label(
        project_frame,
        text="Operacje Nowy / Otwórz / Zapisz oraz kopie znajdują się w menu Plik i Projekt.",
        foreground="#555555",
        wraplength=410,
    ).grid(row=0, column=0, sticky="w", padx=1, pady=(0, 5))

    recent_frame = ttk.Frame(project_frame)
    recent_frame.grid(row=1, column=0, sticky="ew", padx=1, pady=(3, 0))
    try:
        recent_frame.columnconfigure(0, weight=1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    ttk.Label(recent_frame, text="Ostatnie:", foreground="#444444").grid(row=0, column=0, sticky="w", padx=(0, 0), pady=(0, 2))
    self.recent_project_combo = ttk.Combobox(
        recent_frame,
        textvariable=self.recent_project_selected_var,
        width=14,
        state="readonly"
    )
    self.recent_project_combo.grid(row=1, column=0, sticky="ew", padx=(0, 0), pady=(0, 3))
    self.attach_field_tooltip(self.recent_project_combo, self.get_field_tooltip_text("recent_project_combo", "Ostatnie projekty"))
    self.recent_project_combo.bind("<<ComboboxSelected>>", self.on_recent_project_selected)
    recent_btns = ttk.Frame(recent_frame)
    recent_btns.grid(row=2, column=0, sticky="w", padx=0, pady=(0, 0))
    ttk.Button(recent_btns, text="Otwórz", width=10, command=self.open_selected_recent_project).pack(side="left", padx=(0, 3))
    ttk.Button(recent_btns, text="Pokaż", width=10, command=self.reveal_selected_recent_project).pack(side="left", padx=(0, 3))
    ttk.Button(recent_btns, text="Wyczyść", width=10, command=self.clear_recent_projects).pack(side="left")
    self.refresh_recent_projects_ui()

    note = (
        "Do druku: SCAD -> ALL STL albo Paczka. Sekcje rozwijasz trójkątem."
    )
    ttk.Label(self.tab_export, text=note, wraplength=420, foreground="#555555").pack(anchor="w", padx=6, pady=(2, 0))
    self.after(350, self.refresh_export_ready_table)

