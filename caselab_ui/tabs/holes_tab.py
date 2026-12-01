"""Konstruktor zakładki Otwory CaseLab 3D.

Moduł zawiera wyłącznie budowanie kontrolek. Logika presetów, edycji
i geometrii pozostaje w kontrolerach aplikacji.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk


def build_holes_tab(app, all_hole_shapes):
    """Zbuduj zakładkę biblioteki i edycji otworów."""
    self = app
    """Zakładka otworów z uporządkowaną biblioteką i edycją."""
    intro = (
        "A50H: wybierz PRESET obudowy, potem MOTYW i STYL. Ustawienia wyświetlacza są w zakładce TFT. "
        "Presety elementów, ręczne tekstury i ustawienia techniczne są dostępne niżej jako opcje zaawansowane."
    )
    ttk.Label(self.tab_holes, text=intro, wraplength=320).pack(anchor="w", pady=(0, 8))

    # ------------------------------------------------------------------
    # BIBLIOTEKA OTWORÓW
    # ------------------------------------------------------------------
    library = self.blue_label_frame(self.tab_holes, text="Biblioteka / style / powierzchnie", padding=6)
    # FIX277B: górna biblioteka ma pełne, nieucięte pola, ale nadal pozostaje kompaktowa.
    library.pack(fill="x", anchor="nw", pady=(0, 8))
    library.columnconfigure(0, weight=0, minsize=90)
    library.columnconfigure(1, weight=1, minsize=245)

    categories, _category_map = self.get_hole_preset_categories()
    saved_lib = self._hole_preset_ui_config()

    # W1732: jedna wspólna wartość ściany dla szybkiego wstawiania i edytora.
    self.hole_wall_var = tk.StringVar(value="front")
    hole_wall_values = ["front", "back", "left", "right", "bottom",
                        "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside",
                        "lid", "lid_inside", "panel_front", "panel_back"]

    ttk.Label(library, text="Szukaj").grid(row=0, column=0, sticky="w", padx=3, pady=2)
    search_row = ttk.Frame(library)
    search_row.grid(row=0, column=1, sticky="ew", padx=3, pady=2)
    search_row.columnconfigure(0, weight=1)
    self.hole_preset_search_var = tk.StringVar(value="")
    self.hole_preset_search_entry = ttk.Entry(search_row, textvariable=self.hole_preset_search_var, width=14)
    self.hole_preset_search_entry.grid(row=0, column=0, sticky="ew")
    self.hole_preset_search_var.trace_add("write", self.on_hole_preset_search_changed)
    ttk.Button(search_row, text="Wyczyść", width=8, command=self.clear_hole_preset_filters).grid(row=0, column=1, padx=(5, 0))

    ttk.Label(library, text="Kategoria").grid(row=1, column=0, sticky="w", padx=3, pady=2)
    self.hole_preset_category = ttk.Combobox(library, values=categories, width=14, state="readonly")
    self.hole_preset_category.grid(row=1, column=1, padx=3, pady=2, sticky="ew")
    saved_category = str(saved_lib.get("category", "Wszystkie"))
    self.hole_preset_category.set(saved_category if saved_category in categories else "Wszystkie")
    self.hole_preset_category.bind("<<ComboboxSelected>>", self.on_hole_preset_category_changed)

    ttk.Label(library, text="Podkategoria").grid(row=2, column=0, sticky="w", padx=3, pady=2)
    self.hole_preset_subcategory = ttk.Combobox(library, values=["Wszystkie"], width=14, state="readonly")
    self.hole_preset_subcategory.grid(row=2, column=1, padx=3, pady=2, sticky="ew")
    self.hole_preset_subcategory.set("Wszystkie")
    self.hole_preset_subcategory.bind("<<ComboboxSelected>>", self.on_hole_preset_subcategory_changed)

    # W1745J/W1745K: Styl określa rodzinę (CLEAN/INDUSTRIAL/CYBER/RETRO),
    # a Motyw wybiera konkretny kompatybilny zestaw ozdobników i wentylacji.
    ttk.Label(library, text="Styl").grid(row=3, column=0, sticky="w", padx=3, pady=2)
    styles = self.get_hole_preset_styles()
    self.hole_preset_style = ttk.Combobox(library, values=styles, width=14, state="readonly")
    self.hole_preset_style.grid(row=3, column=1, padx=3, pady=2, sticky="ew")
    saved_style = str(saved_lib.get("style", "Wszystkie"))
    self.hole_preset_style.set(saved_style if saved_style in styles else "Wszystkie")
    self.hole_preset_style.bind("<<ComboboxSelected>>", self.on_hole_preset_style_changed)

    ttk.Label(library, text="Motyw presetu").grid(row=4, column=0, sticky="w", padx=3, pady=2)
    themes = self.get_hole_preset_themes(self.hole_preset_style.get())
    self.hole_preset_theme = ttk.Combobox(library, values=themes, width=14, state="readonly")
    self.hole_preset_theme.grid(row=4, column=1, padx=3, pady=2, sticky="ew")
    saved_theme = str(saved_lib.get("theme", "Wszystkie"))
    self.hole_preset_theme.set(saved_theme if saved_theme in themes else "Wszystkie")
    self.hole_preset_theme.bind("<<ComboboxSelected>>", self.on_hole_preset_theme_changed)

    ttk.Label(library, text="Sortuj").grid(row=5, column=0, sticky="w", padx=3, pady=2)
    sort_row = ttk.Frame(library)
    sort_row.grid(row=5, column=1, sticky="ew", padx=3, pady=2)
    sort_row.columnconfigure(0, weight=1)
    self.hole_preset_sort = ttk.Combobox(sort_row, values=["Alfabetycznie", "Ostatnio używane", "Najczęściej używane"], state="readonly", width=14)
    self.hole_preset_sort.grid(row=0, column=0, sticky="ew")
    self.hole_preset_sort.set(str(saved_lib.get("sort", "Alfabetycznie")))
    self.hole_preset_sort.bind("<<ComboboxSelected>>", self.on_hole_preset_sort_changed)
    self.hole_preset_favorite_button = ttk.Button(sort_row, text="☆ Ulubiony", width=12, command=self.toggle_current_hole_preset_favorite)
    self.hole_preset_favorite_button.grid(row=0, column=1, padx=(5, 0))

    ttk.Label(library, text="Preset").grid(row=6, column=0, sticky="w", padx=3, pady=2)
    self.hole_preset = ttk.Combobox(library, values=list(self.get_hole_presets().keys()), width=14, state="readonly")
    self.hole_preset.grid(row=6, column=1, padx=3, pady=2, sticky="ew")
    self.hole_preset.set("Własny / custom")
    self.hole_preset.bind("<<ComboboxSelected>>", self.apply_hole_preset)

    # W1732/W1734: Szybkie wstawianie — codzienny przepływ bezpośrednio pod wyborem presetu.
    # Zgodność nazwy funkcji: „Dodaj preset do ściany” realizuje przycisk „Dodaj nowy z presetu”.
    workflow = self.blue_label_frame(library, text="1. Preset / pojedynczy element — wybierz ścianę i wykonaj", padding=5)
    workflow.grid(row=7, column=0, columnspan=2, sticky="ew", padx=3, pady=(4, 4))
    workflow.columnconfigure(1, weight=1)
    ttk.Label(workflow, text="Docelowa ściana").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    self.hole_preset_target_wall = ttk.Combobox(
        workflow, textvariable=self.hole_wall_var, values=hole_wall_values, state="readonly", width=14
    )
    self.hole_preset_target_wall.grid(row=0, column=1, sticky="ew", padx=3, pady=3)
    self.hole_preset_target_wall.bind("<<ComboboxSelected>>", self.on_hole_wall_combobox_changed, add="+")

    workflow_buttons = ttk.Frame(workflow)
    workflow_buttons.grid(row=1, column=0, columnspan=2, sticky="ew", padx=3, pady=(2, 3))
    for col in range(3): workflow_buttons.columnconfigure(col, weight=1)
    ttk.Button(workflow_buttons, text="Dodaj nowy z presetu", command=self.add_hole_from_preset).grid(row=0, column=0, padx=(0,2), sticky="ew")
    ttk.Button(workflow_buttons, text="Aktualizuj zaznaczony presetem", command=self.apply_preset_and_update_selected_hole).grid(row=0, column=1, padx=2, sticky="ew")
    ttk.Button(workflow_buttons, text="Wczytaj preset do edytora", command=self.apply_hole_preset).grid(row=0, column=2, padx=(2,0), sticky="ew")

    quick_surfaces = ttk.Frame(workflow)
    quick_surfaces.grid(row=2, column=0, columnspan=2, sticky="ew", padx=3, pady=(2, 0))
    for col in range(6): quick_surfaces.columnconfigure(col, weight=1)
    for col, (label, wall) in enumerate([("FRONT","front"),("BACK","back"),("LEFT","left"),("RIGHT","right"),("LID","lid"),("BOTTOM","bottom")]):
        ttk.Button(quick_surfaces, text=label, command=lambda w=wall: self.set_hole_wall_to_surface(w)).grid(row=0, column=col, padx=1, sticky="ew")

    # ------------------------------------------------------------------
    # A47 — MOTYW CAŁEJ OBUDOWY (poziom nadrzędny)
    # ------------------------------------------------------------------
    universal = self.blue_label_frame(library, text="Motyw całej obudowy — ustawienia zaawansowane", padding=5)
    universal.grid(row=8, column=0, columnspan=2, sticky="ew", padx=3, pady=(6, 4))
    for col in range(4):
        universal.columnconfigure(col, weight=1)

    theme_names = self.get_universal_enclosure_theme_names()
    self.universal_theme_name_var = tk.StringVar(value=(theme_names[0] if theme_names else ""))
    self.universal_theme_variant_var = tk.StringVar(value="")
    ttk.Label(universal, text="Rodzina / motyw").grid(row=0, column=0, sticky="w", padx=3, pady=2)
    self.universal_theme_name_combo = ttk.Combobox(
        universal, textvariable=self.universal_theme_name_var, values=theme_names, state="readonly", width=14
    )
    self.universal_theme_name_combo.grid(row=0, column=1, sticky="ew", padx=3, pady=2)
    self.universal_theme_name_combo.bind("<<ComboboxSelected>>", self.on_universal_enclosure_theme_changed)
    ttk.Label(universal, text="Wariant").grid(row=0, column=2, sticky="w", padx=3, pady=2)
    self.universal_theme_variant_combo = ttk.Combobox(
        universal, textvariable=self.universal_theme_variant_var, values=[], state="readonly", width=14
    )
    self.universal_theme_variant_combo.grid(row=0, column=3, sticky="ew", padx=3, pady=2)
    self.universal_theme_variant_combo.bind("<<ComboboxSelected>>", self.on_universal_enclosure_theme_changed)

    self.universal_theme_lid_var = tk.BooleanVar(value=True)
    self.universal_theme_front_var = tk.BooleanVar(value=True)
    self.universal_theme_back_var = tk.BooleanVar(value=True)
    self.universal_theme_left_var = tk.BooleanVar(value=True)
    self.universal_theme_right_var = tk.BooleanVar(value=True)
    self.universal_theme_bottom_var = tk.BooleanVar(value=False)
    surfaces = ttk.Frame(universal)
    surfaces.grid(row=1, column=0, columnspan=4, sticky="ew", padx=3, pady=(2, 2))
    ttk.Label(surfaces, text="Powierzchnie:").pack(side="left", padx=(0, 5))
    for label, var in [
        ("LID", self.universal_theme_lid_var), ("FRONT", self.universal_theme_front_var),
        ("BACK", self.universal_theme_back_var), ("LEFT", self.universal_theme_left_var),
        ("RIGHT", self.universal_theme_right_var), ("BOTTOM", self.universal_theme_bottom_var),
    ]:
        ttk.Checkbutton(surfaces, text=label, variable=var, command=self.on_universal_enclosure_theme_changed).pack(side="left", padx=(0, 5))

    ttk.Button(universal, text="Zastosuj motyw", command=self.apply_universal_enclosure_theme).grid(row=2, column=0, columnspan=3, sticky="ew", padx=3, pady=(3, 2))
    ttk.Button(universal, text="Usuń motyw", command=self.remove_universal_enclosure_theme).grid(row=2, column=3, sticky="ew", padx=3, pady=(3, 2))
    self.universal_theme_status = ttk.Label(
        universal, text="Motyw = struktura + powierzchnie + układ frontu + hardware + dekoracje.",
        foreground="#555555", wraplength=460, justify="left",
    )
    self.universal_theme_status.grid(row=3, column=0, columnspan=4, sticky="ew", padx=3, pady=(1, 2))
    self.refresh_universal_enclosure_theme_variants()
    self.on_universal_enclosure_theme_changed()

    # ------------------------------------------------------------------
    # OZDOBNIKI ZESTAWOWE Z BIBLIOTEKI — nadal zwykłe edytowalne presety.
    # To nie jest już nazywane nadrzędnym motywem obudowy, żeby nie mieszać
    # pojęć z A47.
    # ------------------------------------------------------------------
    case_kit = self.blue_label_frame(library, text="3. Ozdobniki zestawowe — LID / FRONT / BACK / SIDE", padding=5)
    case_kit.grid(row=9, column=0, columnspan=2, sticky="ew", padx=3, pady=(4, 4))
    case_kit.columnconfigure(1, weight=1)
    ttk.Label(case_kit, text="Zestaw dekoracyjny").grid(row=0, column=0, sticky="w", padx=3, pady=2)
    kit_values = self.get_hole_case_theme_kits(self.hole_preset_style.get())
    self.hole_case_theme_kit = ttk.Combobox(case_kit, values=kit_values, state="readonly", width=14)
    self.hole_case_theme_kit.grid(row=0, column=1, columnspan=3, sticky="ew", padx=3, pady=2)
    saved_kit = str(saved_lib.get("case_theme_kit", ""))
    self.hole_case_theme_kit.set(saved_kit if saved_kit in kit_values else (kit_values[0] if kit_values else ""))
    self.hole_case_theme_kit.bind("<<ComboboxSelected>>", self.on_case_theme_kit_changed)

    self.case_kit_use_lid = tk.BooleanVar(value=True)
    self.case_kit_use_front = tk.BooleanVar(value=True)
    self.case_kit_use_back = tk.BooleanVar(value=True)
    self.case_kit_use_sides = tk.BooleanVar(value=True)
    ttk.Checkbutton(case_kit, text="LID", variable=self.case_kit_use_lid).grid(row=1, column=0, sticky="w", padx=3)
    ttk.Checkbutton(case_kit, text="FRONT", variable=self.case_kit_use_front).grid(row=1, column=1, sticky="w", padx=3)
    ttk.Checkbutton(case_kit, text="BACK", variable=self.case_kit_use_back).grid(row=1, column=2, sticky="w", padx=3)
    ttk.Checkbutton(case_kit, text="BOKI L+R", variable=self.case_kit_use_sides).grid(row=1, column=3, sticky="w", padx=3)
    ttk.Button(case_kit, text="Dodaj ozdobniki na wybrane ściany", command=self.add_selected_case_theme_kit).grid(row=2, column=0, columnspan=4, sticky="ew", padx=3, pady=(4,2))
    self.case_theme_kit_status = ttk.Label(
        case_kit, text="To są lokalne presety dekoracyjne; po dodaniu można je przesuwać i edytować osobno.",
        foreground="#555555", wraplength=460
    )
    self.case_theme_kit_status.grid(row=3, column=0, columnspan=4, sticky="ew", padx=3, pady=(1,2))

    # ------------------------------------------------------------------
    # POWIERZCHNIA ŚCIANY — parametryczna tapeta/tekstura, bez hardware A41-A44.
    # ------------------------------------------------------------------
    wallpaper = self.blue_label_frame(library, text="4. Powierzchnia ściany — tapeta / tekstura parametryczna", padding=5)
    wallpaper.grid(row=10, column=0, columnspan=2, sticky="ew", padx=3, pady=(4, 4))
    for col in range(4):
        wallpaper.columnconfigure(col, weight=1)

    self.wallpaper_wall_var = tk.StringVar(value="lid")
    ttk.Label(wallpaper, text="Ściana").grid(row=0, column=0, sticky="w", padx=3, pady=2)
    self.wallpaper_wall = ttk.Combobox(
        wallpaper, textvariable=self.wallpaper_wall_var,
        values=["front", "back", "left", "right", "lid", "bottom"], state="readonly", width=13,
    )
    self.wallpaper_wall.grid(row=0, column=1, sticky="ew", padx=3, pady=2)

    self.wallpaper_pattern_var = tk.StringVar(value="HEX MESH")
    ttk.Label(wallpaper, text="Tekstura").grid(row=0, column=2, sticky="w", padx=3, pady=2)
    self.wallpaper_pattern = ttk.Combobox(
        wallpaper, textvariable=self.wallpaper_pattern_var,
        values=[
            "HEX MESH", "DIAGONAL SLATS", "WAVE PANEL", "DOT MATRIX", "CARBON GRID", "CIRCUIT FIELD",
            "WOOD GRAIN — OAK", "WOOD GRAIN — WALNUT", "WOOD GRAIN — DARK WOOD",
            "BRUSHED PANEL — HORIZONTAL", "BRUSHED PANEL — FINE",
        ],
        state="readonly", width=14,
    )
    self.wallpaper_pattern.grid(row=0, column=3, sticky="ew", padx=3, pady=2)
    self.wallpaper_pattern.bind("<<ComboboxSelected>>", self.on_wallpaper_pattern_changed, add="+")

    self.wallpaper_density_var = tk.StringVar(value="Średnia")
    ttk.Label(wallpaper, text="Gęstość").grid(row=1, column=0, sticky="w", padx=3, pady=2)
    ttk.Combobox(wallpaper, textvariable=self.wallpaper_density_var, values=["Rzadka", "Średnia", "Gęsta"], state="readonly", width=12).grid(row=1, column=1, sticky="ew", padx=3, pady=2)
    self.wallpaper_mode_var = tk.StringVar(value="recess")
    ttk.Label(wallpaper, text="Tryb").grid(row=1, column=2, sticky="w", padx=3, pady=2)
    ttk.Combobox(wallpaper, textvariable=self.wallpaper_mode_var, values=["cut", "recess", "raised"], state="readonly", width=12).grid(row=1, column=3, sticky="ew", padx=3, pady=2)

    self.wallpaper_margin_var = tk.StringVar(value="3.0")
    self.wallpaper_clearance_var = tk.StringVar(value="1.5")
    ttk.Label(wallpaper, text="Margines [mm]").grid(row=2, column=0, sticky="w", padx=3, pady=2)
    ttk.Entry(wallpaper, textvariable=self.wallpaper_margin_var, width=8).grid(row=2, column=1, sticky="ew", padx=3, pady=2)
    ttk.Label(wallpaper, text="Keep-out [mm]").grid(row=2, column=2, sticky="w", padx=3, pady=2)
    ttk.Entry(wallpaper, textvariable=self.wallpaper_clearance_var, width=8).grid(row=2, column=3, sticky="ew", padx=3, pady=2)

    self.wallpaper_angle_var = tk.StringVar(value="35")
    self.wallpaper_depth_var = tk.StringVar(value="0.6")
    ttk.Label(wallpaper, text="Kąt [°]").grid(row=3, column=0, sticky="w", padx=3, pady=2)
    ttk.Entry(wallpaper, textvariable=self.wallpaper_angle_var, width=8).grid(row=3, column=1, sticky="ew", padx=3, pady=2)
    ttk.Label(wallpaper, text="Głęb./wys. [mm]").grid(row=3, column=2, sticky="w", padx=3, pady=2)
    ttk.Entry(wallpaper, textvariable=self.wallpaper_depth_var, width=8).grid(row=3, column=3, sticky="ew", padx=3, pady=2)

    self.wallpaper_avoid_holes_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(wallpaper, text="Pomijaj istniejące otwory, słupki i mocowania", variable=self.wallpaper_avoid_holes_var).grid(row=4, column=0, columnspan=4, sticky="w", padx=3, pady=2)
    ttk.Button(wallpaper, text="Wypełnij całą wskazaną ścianę", command=self.fill_selected_wall_with_wallpaper).grid(row=5, column=0, columnspan=4, sticky="ew", padx=3, pady=(3, 2))
    self.wallpaper_status = ttk.Label(
        wallpaper, text="Tekstura powierzchni jest niezależna od ozdobników i od motywu całej obudowy.",
        foreground="#555555", wraplength=460, justify="left",
    )
    self.wallpaper_status.grid(row=6, column=0, columnspan=4, sticky="ew", padx=3, pady=(1, 2))

    # ------------------------------------------------------------------
    # INDUSTRIAL / RIVETED — konstrukcyjne dodatki A41-A44, wydzielone z tapety.
    # ------------------------------------------------------------------
    industrial = self.blue_label_frame(library, text="5. INDUSTRIAL / RIVETED — skóra, okucia i łączenia", padding=5)
    industrial.grid(row=11, column=0, columnspan=2, sticky="ew", padx=3, pady=(4, 4))
    industrial.columnconfigure(0, weight=1)

    skin = ttk.LabelFrame(industrial, text="A41 — RIVETED METAL / skóra", padding=4)
    skin.grid(row=0, column=0, sticky="ew", padx=2, pady=(2, 4))
    for col in range(4): skin.columnconfigure(col, weight=1)
    self.riveted_skin_pattern_var = tk.StringVar(value="RIVETED METAL — CRATE ARMOR")
    self.riveted_skin_density_var = tk.StringVar(value="Średnia")
    self.riveted_skin_mode_var = tk.StringVar(value="mixed")
    self.riveted_skin_margin_var = tk.StringVar(value="3.0")
    self.riveted_skin_clearance_var = tk.StringVar(value="1.5")
    self.riveted_skin_depth_var = tk.StringVar(value="0.6")
    self.riveted_skin_avoid_holes_var = tk.BooleanVar(value=True)

    ttk.Label(skin, text="Wzór blachy").grid(row=0, column=0, sticky="w", padx=2)
    ttk.Combobox(
        skin, textvariable=self.riveted_skin_pattern_var, state="readonly", width=14,
        values=[
            "RIVETED METAL — FRAME", "RIVETED METAL — PANEL", "RIVETED METAL — DUAL PANEL",
            "RIVETED METAL — FRAME HEAVY", "RIVETED METAL — PANEL HEAVY", "RIVETED METAL — CRATE",
            "RIVETED METAL — DOUBLE FRAME", "RIVETED METAL — CORNER PLATES", "RIVETED METAL — CRATE ARMOR",
        ],
    ).grid(row=0, column=1, columnspan=3, sticky="ew", padx=2)
    ttk.Label(skin, text="Gęstość").grid(row=1, column=0, sticky="w", padx=2)
    ttk.Combobox(skin, textvariable=self.riveted_skin_density_var, values=["Rzadka","Średnia","Gęsta"], state="readonly").grid(row=1, column=1, sticky="ew", padx=2)
    ttk.Label(skin, text="Margines / keep-out").grid(row=1, column=2, sticky="w", padx=2)
    mp = ttk.Frame(skin); mp.grid(row=1, column=3, sticky="ew", padx=2); mp.columnconfigure(0,weight=1); mp.columnconfigure(1,weight=1)
    ttk.Entry(mp, textvariable=self.riveted_skin_margin_var, width=6).grid(row=0,column=0,sticky="ew",padx=(0,1))
    ttk.Entry(mp, textvariable=self.riveted_skin_clearance_var, width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))

    # Parametry nitów należą teraz wyłącznie do sekcji INDUSTRIAL.
    self.wallpaper_rivet_diameter_var = tk.StringVar(value="2.8")
    self.wallpaper_rivet_pitch_var = tk.StringVar(value="13.0")
    self.wallpaper_rivet_height_var = tk.StringVar(value="0.85")
    self.wallpaper_rivet_profile_var = tk.StringVar(value="DOME")
    self.wallpaper_rivet_head_height_var = tk.StringVar(value="0.70")
    self.wallpaper_seam_depth_var = tk.StringVar(value="0.60")
    self.wallpaper_seam_width_var = tk.StringVar(value="1.10")
    self.wallpaper_rivet_rows_var = tk.StringVar(value="2")
    self.wallpaper_corner_plate_size_var = tk.StringVar(value="11.0")
    self.wallpaper_rivet_auto_spacing_var = tk.BooleanVar(value=True)
    self.wallpaper_rivet_corner_guard_var = tk.StringVar(value="6.5")

    ttk.Label(skin, text="Nit Ø / skok [mm]").grid(row=2,column=0,sticky="w",padx=2)
    rp0=ttk.Frame(skin); rp0.grid(row=2,column=1,sticky="ew",padx=2); rp0.columnconfigure(0,weight=1); rp0.columnconfigure(1,weight=1)
    ttk.Entry(rp0,textvariable=self.wallpaper_rivet_diameter_var,width=6).grid(row=0,column=0,sticky="ew",padx=(0,1))
    ttk.Entry(rp0,textvariable=self.wallpaper_rivet_pitch_var,width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))
    # A41E legacy label contract retained for regression traceability: text="Główka wys. [mm]"
    ttk.Label(skin,text="Wys. nitu / Główka wys. [mm]").grid(row=2,column=2,sticky="w",padx=2)
    rh=ttk.Frame(skin); rh.grid(row=2,column=3,sticky="ew",padx=2); rh.columnconfigure(0,weight=1); rh.columnconfigure(1,weight=1)
    ttk.Entry(rh,textvariable=self.wallpaper_rivet_height_var,width=6).grid(row=0,column=0,sticky="ew",padx=(0,1))
    ttk.Entry(rh,textvariable=self.wallpaper_rivet_head_height_var,width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Label(skin,text="Profil / Rzędy nitów").grid(row=3,column=0,sticky="w",padx=2)
    rr=ttk.Frame(skin); rr.grid(row=3,column=1,sticky="ew",padx=2); rr.columnconfigure(0,weight=1); rr.columnconfigure(1,weight=1)
    ttk.Combobox(rr,textvariable=self.wallpaper_rivet_profile_var,values=["DOME", "FLAT", "COUNTERSUNK"],state="readonly",width=10).grid(row=0,column=0,sticky="ew",padx=(0,1))
    ttk.Combobox(rr,textvariable=self.wallpaper_rivet_rows_var,values=["1","2"],state="readonly",width=4).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Label(skin,text="Linia szer./głęb.").grid(row=3,column=2,sticky="w",padx=2)
    sd=ttk.Frame(skin); sd.grid(row=3,column=3,sticky="ew",padx=2); sd.columnconfigure(0,weight=1); sd.columnconfigure(1,weight=1)
    ttk.Entry(sd,textvariable=self.wallpaper_seam_width_var,width=6).grid(row=0,column=0,sticky="ew",padx=(0,1))
    ttk.Entry(sd,textvariable=self.wallpaper_seam_depth_var,width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Label(skin,text="Blacha narożna [mm] / guard").grid(row=4,column=0,sticky="w",padx=2)
    cg=ttk.Frame(skin); cg.grid(row=4,column=1,sticky="ew",padx=2); cg.columnconfigure(0,weight=1); cg.columnconfigure(1,weight=1)
    ttk.Entry(cg,textvariable=self.wallpaper_corner_plate_size_var,width=6).grid(row=0,column=0,sticky="ew",padx=(0,1))
    ttk.Entry(cg,textvariable=self.wallpaper_rivet_corner_guard_var,width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Checkbutton(skin,text="AUTO rozstaw nitów",variable=self.wallpaper_rivet_auto_spacing_var).grid(row=4,column=2,sticky="w",padx=2)
    ttk.Checkbutton(skin,text="Keep-out otworów",variable=self.riveted_skin_avoid_holes_var).grid(row=4,column=3,sticky="w",padx=2)
    ttk.Label(skin,text="Tryb / głęb.-wys.").grid(row=5,column=0,sticky="w",padx=2)
    rmd=ttk.Frame(skin); rmd.grid(row=5,column=1,sticky="ew",padx=2); rmd.columnconfigure(0,weight=1); rmd.columnconfigure(1,weight=1)
    ttk.Combobox(rmd,textvariable=self.riveted_skin_mode_var,state="readonly",values=["cut", "recess", "raised", "mixed"],width=8).grid(row=0,column=0,sticky="ew",padx=(0,1))
    ttk.Entry(rmd,textvariable=self.riveted_skin_depth_var,width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Label(skin,text="Parametry A41 są niezależne od zwykłej tapety.",foreground="#555555").grid(row=5,column=2,columnspan=2,sticky="w",padx=2)

    case_skin = ttk.LabelFrame(skin, text="Nałóż na wiele ścian", padding=4)
    case_skin.grid(row=6, column=0, columnspan=4, sticky="ew", padx=2, pady=(4, 2))
    for col in range(6): case_skin.columnconfigure(col, weight=1)
    self.riveted_skin_lid_var = tk.BooleanVar(value=True)
    self.riveted_skin_front_var = tk.BooleanVar(value=True)
    self.riveted_skin_back_var = tk.BooleanVar(value=True)
    self.riveted_skin_left_var = tk.BooleanVar(value=True)
    self.riveted_skin_right_var = tk.BooleanVar(value=True)
    self.riveted_skin_bottom_var = tk.BooleanVar(value=False)
    for col, (label, var) in enumerate([
        ("LID", self.riveted_skin_lid_var), ("FRONT", self.riveted_skin_front_var), ("BACK", self.riveted_skin_back_var),
        ("LEFT", self.riveted_skin_left_var), ("RIGHT", self.riveted_skin_right_var), ("BOTTOM", self.riveted_skin_bottom_var),
    ]):
        ttk.Checkbutton(case_skin, text=label, variable=var).grid(row=0, column=col, sticky="w", padx=2)
    self.riveted_skin_replace_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(case_skin,text="Zastąp istniejącą skórę RIVETED",variable=self.riveted_skin_replace_var).grid(row=1,column=0,columnspan=6,sticky="w",padx=2)
    ttk.Button(case_skin,text="Nałóż / odśwież",command=self.fill_selected_walls_with_riveted_skin).grid(row=2,column=0,columnspan=4,sticky="ew",padx=2,pady=2)
    ttk.Button(case_skin,text="Usuń z wybranych",command=self.remove_riveted_skin_from_selected_walls).grid(row=2,column=4,columnspan=2,sticky="ew",padx=2,pady=2)

    # A42 — EDGE ARMOR.
    edge = ttk.LabelFrame(industrial, text="A42 — RIVETED EDGE ARMOR — okucia krawędzi", padding=4)
    edge.grid(row=1, column=0, sticky="ew", padx=2, pady=(4, 2))
    for col in range(4): edge.columnconfigure(col, weight=1)
    self.edge_armor_style_var = tk.StringVar(value="INDUSTRIAL")
    self.edge_armor_body_var = tk.BooleanVar(value=True)
    self.edge_armor_lid_var = tk.BooleanVar(value=True)
    self.edge_armor_width_var = tk.StringVar(value="5.0")
    self.edge_armor_depth_var = tk.StringVar(value="0.70")
    self.edge_armor_rivets_var = tk.BooleanVar(value=True)
    self.edge_armor_rivet_d_var = tk.StringVar(value="2.6")
    self.edge_armor_rivet_pitch_var = tk.StringVar(value="16.0")
    self.edge_armor_rivet_profile_var = tk.StringVar(value="DOME")
    self.edge_armor_clearance_var = tk.StringVar(value="1.5")
    ttk.Label(edge,text="Styl").grid(row=0,column=0,sticky="w",padx=2)
    edge_style=ttk.Combobox(edge,textvariable=self.edge_armor_style_var,state="readonly",width=14,values=["CLEAN", "INDUSTRIAL", "CRATE HEAVY"])
    edge_style.grid(row=0,column=1,sticky="ew",padx=2); edge_style.bind("<<ComboboxSelected>>",lambda _e:self.edge_armor_apply_style_defaults())
    ttk.Checkbutton(edge,text="BODY",variable=self.edge_armor_body_var).grid(row=0,column=2,sticky="w",padx=2)
    ttk.Checkbutton(edge,text="LID",variable=self.edge_armor_lid_var).grid(row=0,column=3,sticky="w",padx=2)
    ttk.Label(edge,text="Szer. / wypukłość").grid(row=1,column=0,sticky="w",padx=2)
    ep=ttk.Frame(edge); ep.grid(row=1,column=1,sticky="ew",padx=2); ep.columnconfigure(0,weight=1); ep.columnconfigure(1,weight=1)
    ttk.Entry(ep,textvariable=self.edge_armor_width_var,width=6).grid(row=0,column=0,sticky="ew",padx=(0,1)); ttk.Entry(ep,textvariable=self.edge_armor_depth_var,width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Checkbutton(edge,text="Nity",variable=self.edge_armor_rivets_var).grid(row=1,column=2,sticky="w",padx=2)
    ttk.Combobox(edge,textvariable=self.edge_armor_rivet_profile_var,state="readonly",values=["DOME", "FLAT", "COUNTERSUNK"]).grid(row=1,column=3,sticky="ew",padx=2)
    ttk.Label(edge,text="Nit Ø / skok").grid(row=2,column=0,sticky="w",padx=2)
    er=ttk.Frame(edge); er.grid(row=2,column=1,sticky="ew",padx=2); er.columnconfigure(0,weight=1); er.columnconfigure(1,weight=1)
    ttk.Entry(er,textvariable=self.edge_armor_rivet_d_var,width=5).grid(row=0,column=0,sticky="ew",padx=(0,1)); ttk.Entry(er,textvariable=self.edge_armor_rivet_pitch_var,width=5).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Label(edge,text="Keep-out [mm]").grid(row=2,column=2,sticky="w",padx=2); ttk.Entry(edge,textvariable=self.edge_armor_clearance_var,width=8).grid(row=2,column=3,sticky="ew",padx=2)
    ttk.Button(edge,text="Nałóż / odśwież",command=self.apply_riveted_edge_armor).grid(row=3,column=0,columnspan=2,sticky="ew",padx=2,pady=2)
    ttk.Button(edge,text="Usuń",command=self.remove_riveted_edge_armor).grid(row=3,column=2,columnspan=2,sticky="ew",padx=2,pady=2)
    self.edge_armor_status=ttk.Label(edge,text="BODY: rounded corners; LID: rama obwodowa.",foreground="#555555",wraplength=430)
    self.edge_armor_status.grid(row=4,column=0,columnspan=4,sticky="ew",padx=2)

    # A43 — ciągły seam BODY.
    seam = ttk.LabelFrame(industrial, text="A43 — RIVETED CONTINUOUS PANEL SEAMS — BODY", padding=4)
    seam.grid(row=2, column=0, sticky="ew", padx=2, pady=(4, 2))
    for col in range(4): seam.columnconfigure(col, weight=1)
    self.panel_seam_style_var=tk.StringVar(value="SINGLE SEAM"); self.panel_seam_z_var=tk.StringVar(value="15.0")
    self.panel_seam_mode_var=tk.StringVar(value="recess"); self.panel_seam_height_var=tk.StringVar(value="0.9"); self.panel_seam_depth_var=tk.StringVar(value="0.45")
    self.panel_seam_count_var=tk.StringVar(value="1"); self.panel_seam_gap_var=tk.StringVar(value="6.0"); self.panel_seam_rivets_var=tk.BooleanVar(value=False)
    self.panel_seam_rivet_d_var=tk.StringVar(value="2.4"); self.panel_seam_rivet_pitch_var=tk.StringVar(value="18.0"); self.panel_seam_rivet_profile_var=tk.StringVar(value="DOME"); self.panel_seam_clearance_var=tk.StringVar(value="1.5")
    ttk.Label(seam,text="Styl").grid(row=0,column=0,sticky="w",padx=2)
    seam_style=ttk.Combobox(seam,textvariable=self.panel_seam_style_var,state="readonly",values=["SINGLE SEAM","DOUBLE SEAM","CRATE BELT"])
    seam_style.grid(row=0,column=1,sticky="ew",padx=2); seam_style.bind("<<ComboboxSelected>>",lambda _e:self.panel_seam_apply_style_defaults())
    ttk.Label(seam,text="Z środka [mm]").grid(row=0,column=2,sticky="w",padx=2); ttk.Entry(seam,textvariable=self.panel_seam_z_var,width=8).grid(row=0,column=3,sticky="ew",padx=2)
    ttk.Label(seam,text="Tryb / szer.").grid(row=1,column=0,sticky="w",padx=2)
    sm=ttk.Frame(seam); sm.grid(row=1,column=1,sticky="ew",padx=2); sm.columnconfigure(0,weight=1); sm.columnconfigure(1,weight=1)
    ttk.Combobox(sm,textvariable=self.panel_seam_mode_var,state="readonly",values=["recess","raised"],width=8).grid(row=0,column=0,sticky="ew",padx=(0,1)); ttk.Entry(sm,textvariable=self.panel_seam_height_var,width=6).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Label(seam,text="Głęb. / liczba / gap").grid(row=1,column=2,sticky="w",padx=2)
    sg=ttk.Frame(seam); sg.grid(row=1,column=3,sticky="ew",padx=2); [sg.columnconfigure(i,weight=1) for i in range(3)]
    ttk.Entry(sg,textvariable=self.panel_seam_depth_var,width=5).grid(row=0,column=0,sticky="ew",padx=(0,1)); ttk.Combobox(sg,textvariable=self.panel_seam_count_var,state="readonly",values=["1","2","3"],width=3).grid(row=0,column=1,sticky="ew",padx=1); ttk.Entry(sg,textvariable=self.panel_seam_gap_var,width=5).grid(row=0,column=2,sticky="ew",padx=(1,0))
    ttk.Checkbutton(seam,text="Nity",variable=self.panel_seam_rivets_var).grid(row=2,column=0,sticky="w",padx=2); ttk.Combobox(seam,textvariable=self.panel_seam_rivet_profile_var,state="readonly",values=["DOME", "FLAT", "COUNTERSUNK"]).grid(row=2,column=1,sticky="ew",padx=2)
    ttk.Label(seam,text="Nit Ø / skok").grid(row=2,column=2,sticky="w",padx=2)
    sr=ttk.Frame(seam); sr.grid(row=2,column=3,sticky="ew",padx=2); sr.columnconfigure(0,weight=1); sr.columnconfigure(1,weight=1)
    ttk.Entry(sr,textvariable=self.panel_seam_rivet_d_var,width=5).grid(row=0,column=0,sticky="ew",padx=(0,1)); ttk.Entry(sr,textvariable=self.panel_seam_rivet_pitch_var,width=5).grid(row=0,column=1,sticky="ew",padx=(1,0))
    ttk.Label(seam,text="Keep-out [mm]").grid(row=3,column=0,sticky="w",padx=2); ttk.Entry(seam,textvariable=self.panel_seam_clearance_var,width=8).grid(row=3,column=1,sticky="ew",padx=2)
    ttk.Button(seam,text="Nałóż / odśwież",command=self.apply_continuous_panel_seams).grid(row=3,column=2,sticky="ew",padx=2); ttk.Button(seam,text="Usuń",command=self.remove_continuous_panel_seams).grid(row=3,column=3,sticky="ew",padx=2)
    self.panel_seam_status=ttk.Label(seam,text="Ciągła linia FRONT → LEFT/RIGHT → BACK; keep-out działa lokalnie.",foreground="#555555",wraplength=430)
    self.panel_seam_status.grid(row=4,column=0,columnspan=4,sticky="ew",padx=2)

    # A44 zachowany jako ręczny backend/zaawansowany zestaw. A47 RIVETED CRATE
    # deleguje dokładnie tutaj, ale zwykły użytkownik nie musi mieszać go z tapetą.
    theme = ttk.LabelFrame(industrial, text="A44 — RIVETED CRATE THEME — gotowy zestaw / profil zaawansowany", padding=4)
    theme.grid(row=3, column=0, sticky="ew", padx=2, pady=(4, 2))
    for col in range(4): theme.columnconfigure(col, weight=1)
    self.riveted_theme_profile_var=tk.StringVar(value="STANDARD"); self.riveted_theme_skin_var=tk.BooleanVar(value=True); self.riveted_theme_edge_var=tk.BooleanVar(value=True); self.riveted_theme_seam_var=tk.BooleanVar(value=True)
    ttk.Label(theme,text="Profil").grid(row=0,column=0,sticky="w",padx=2)
    profile=ttk.Combobox(theme,textvariable=self.riveted_theme_profile_var,state="readonly",values=["LIGHT","STANDARD","HEAVY"],width=12)
    profile.grid(row=0,column=1,sticky="ew",padx=2); profile.bind("<<ComboboxSelected>>",lambda _e:self.riveted_theme_load_profile())
    ttk.Button(theme,text="Wczytaj parametry A41-A43",command=self.riveted_theme_load_profile).grid(row=0,column=2,columnspan=2,sticky="ew",padx=2)
    ttk.Checkbutton(theme,text="Skóra A41",variable=self.riveted_theme_skin_var).grid(row=1,column=0,sticky="w",padx=2); ttk.Checkbutton(theme,text="Okucia A42",variable=self.riveted_theme_edge_var).grid(row=1,column=1,sticky="w",padx=2); ttk.Checkbutton(theme,text="Seam A43",variable=self.riveted_theme_seam_var).grid(row=1,column=2,sticky="w",padx=2)
    ttk.Button(theme,text="Zastosuj A44",command=self.apply_riveted_crate_theme_kit).grid(row=2,column=0,columnspan=3,sticky="ew",padx=2,pady=2); ttk.Button(theme,text="Usuń A44",command=self.remove_riveted_crate_theme_kit).grid(row=2,column=3,sticky="ew",padx=2,pady=2)
    self.riveted_theme_status=ttk.Label(theme,text="RIVETED CRATE jest motywem całej obudowy, a nie częścią zwykłej tapety.",foreground="#555555",wraplength=430,justify="left")
    self.riveted_theme_status.grid(row=3,column=0,columnspan=4,sticky="ew",padx=2,pady=(2,0))

    status_row = ttk.Frame(library)
    status_row.grid(row=12, column=0, columnspan=2, sticky="ew", padx=3, pady=(0, 3))
    status_row.columnconfigure(0, weight=1)
    self.hole_preset_count_label = ttk.Label(status_row, text="Presetów: 0")
    self.hole_preset_count_label.grid(row=0, column=0, sticky="w")

    advanced_shell = ttk.Frame(library)
    advanced_shell.grid(row=13, column=0, columnspan=2, sticky="ew", padx=3, pady=(3, 2))
    advanced_shell.columnconfigure(0, weight=1)
    advanced_visible = tk.BooleanVar(value=False)
    advanced = self.blue_label_frame(advanced_shell, text="Zarządzanie biblioteką — zaawansowane", padding=5)

    def toggle_advanced_library():
        if advanced_visible.get():
            advanced.grid_remove()
            advanced_visible.set(False)
            advanced_toggle.configure(text="▶ Zarządzanie biblioteką i generatory")
        else:
            advanced.grid(row=1, column=0, sticky="ew", pady=(3, 0))
            advanced_visible.set(True)
            advanced_toggle.configure(text="▼ Zarządzanie biblioteką i generatory")

    advanced_toggle = ttk.Button(
        advanced_shell, text="▶ Zarządzanie biblioteką i generatory", command=toggle_advanced_library
    )
    advanced_toggle.grid(row=0, column=0, sticky="ew")
    for col in range(2): advanced.columnconfigure(col, weight=1)
    ttk.Button(advanced, text="Zapisz własny preset", command=self.save_current_hole_as_preset).grid(row=0, column=0, padx=(0,2), pady=2, sticky="ew")
    ttk.Button(advanced, text="Usuń własny preset", command=self.delete_selected_custom_preset).grid(row=0, column=1, padx=(2,0), pady=2, sticky="ew")
    ttk.Button(advanced, text="Menedżer presetów", command=self.open_preset_editor).grid(row=1, column=0, padx=(0,2), pady=2, sticky="ew")
    ttk.Button(advanced, text="Import / eksport presetów", command=self.open_hole_preset_import_export_menu).grid(row=1, column=1, padx=(2,0), pady=2, sticky="ew")
    ttk.Button(advanced, text="Biblioteka PRO — kategorie", command=self.open_professional_preset_library).grid(row=2, column=0, columnspan=2, pady=2, sticky="ew")
    ttk.Button(advanced, text="Pluginy USER — przeładuj", command=self.reload_user_preset_plugins).grid(row=3, column=0, columnspan=2, pady=2, sticky="ew")
    ttk.Button(advanced, text="Generator otworów na okręgu", command=self.open_radial_hole_generator).grid(row=4, column=0, columnspan=2, pady=(4,2), sticky="ew")

    self.hole_preset_note = ttk.Label(
        library,
        text="Wyszukaj lub wybierz gotowy preset.",
        foreground="#555555",
        wraplength=350,
        justify="left",
    )
    self.hole_preset_note.grid(row=14, column=0, columnspan=2, sticky="ew", padx=3, pady=(3, 2))
    self.on_hole_preset_category_changed()
    self.refresh_hole_preset_list(keep_current=True)

    # ------------------------------------------------------------------
    # A47A — prosty, nadrzędny wybór: PRESET -> MOTYW -> STYL.
    # Techniczne warstwy A38/A41-A44 i biblioteka otworów pozostają w
    # pełni dostępne, ale nie zajmują głównego ekranu podczas codziennej pracy.
    # ------------------------------------------------------------------
    simple = self.blue_label_frame(self.tab_holes, text="Szybki wybór obudowy — PRESET / MOTYW / STYL", padding=8)
    simple.pack(fill="x", anchor="nw", pady=(0, 6), before=library)
    simple.columnconfigure(1, weight=1)

    try:
        initial_simple = self.enclosure_selector_from_theme(
            self.universal_theme_name_var.get(), self.universal_theme_variant_var.get()
        )
    except Exception:
        initial_simple = {}
    preset_names_simple = list(self.get_enclosure_selector_preset_names())
    initial_preset = str(initial_simple.get("preset") or (preset_names_simple[0] if preset_names_simple else ""))
    initial_motif = str(initial_simple.get("motif") or self.get_enclosure_selector_default_motif(initial_preset))
    initial_style = str(initial_simple.get("style") or self.get_enclosure_selector_default_style(initial_preset, initial_motif))

    self.enclosure_simple_preset_var = tk.StringVar(value=initial_preset)
    self.enclosure_simple_motif_var = tk.StringVar(value=initial_motif)
    self.enclosure_simple_style_var = tk.StringVar(value=initial_style)

    ttk.Label(simple, text="1. Wybierz preset", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=(1, 2))
    self.enclosure_simple_preset_combo = ttk.Combobox(
        simple, textvariable=self.enclosure_simple_preset_var, values=preset_names_simple, state="readonly", width=14
    )
    self.enclosure_simple_preset_combo.grid(row=0, column=1, sticky="ew", pady=(1, 2))
    self.enclosure_simple_preset_description = ttk.Label(
        simple, text="", foreground="#555555", wraplength=430, justify="left"
    )
    self.enclosure_simple_preset_description.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(18, 0), pady=(0, 6))

    ttk.Label(simple, text="2. Wybierz motyw", font=("Segoe UI", 9, "bold")).grid(row=2, column=0, sticky="w", padx=(0, 8), pady=(1, 2))
    self.enclosure_simple_motif_combo = ttk.Combobox(
        simple, textvariable=self.enclosure_simple_motif_var, values=[], state="readonly", width=14
    )
    self.enclosure_simple_motif_combo.grid(row=2, column=1, sticky="ew", pady=(1, 2))
    self.enclosure_simple_motif_description = ttk.Label(
        simple, text="", foreground="#555555", wraplength=430, justify="left"
    )
    self.enclosure_simple_motif_description.grid(row=3, column=0, columnspan=2, sticky="ew", padx=(18, 0), pady=(0, 6))

    ttk.Label(simple, text="3. Wybierz styl", font=("Segoe UI", 9, "bold")).grid(row=4, column=0, sticky="w", padx=(0, 8), pady=(1, 2))
    self.enclosure_simple_style_combo = ttk.Combobox(
        simple, textvariable=self.enclosure_simple_style_var, values=[], state="readonly", width=14
    )
    self.enclosure_simple_style_combo.grid(row=4, column=1, sticky="ew", pady=(1, 2))
    self.enclosure_simple_style_description = ttk.Label(
        simple, text="", foreground="#555555", wraplength=430, justify="left"
    )
    self.enclosure_simple_style_description.grid(row=5, column=0, columnspan=2, sticky="ew", padx=(18, 0), pady=(0, 7))

    self.enclosure_simple_status = ttk.Label(
        simple, text="", foreground="#444444", wraplength=460, justify="left"
    )
    self.enclosure_simple_status.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    def _simple_refresh_style(*_args):
        preset = self.enclosure_simple_preset_var.get()
        motif = self.enclosure_simple_motif_var.get()
        styles = list(self.get_enclosure_selector_style_names(preset, motif))
        self.enclosure_simple_style_combo.configure(values=styles)
        if self.enclosure_simple_style_var.get() not in styles:
            self.enclosure_simple_style_var.set(self.get_enclosure_selector_default_style(preset, motif))
        style = self.enclosure_simple_style_var.get()
        self.enclosure_simple_preset_description.configure(
            text=self.get_enclosure_selector_preset_description(preset)
        )
        self.enclosure_simple_motif_description.configure(
            text=self.get_enclosure_selector_motif_description(preset, motif)
        )
        self.enclosure_simple_style_description.configure(
            text=self.get_enclosure_selector_style_description(preset, motif, style)
        )
        try:
            resolved = self.resolve_enclosure_selector(preset, motif, style)
            self.enclosure_simple_status.configure(
                text=f"Gotowe do zastosowania: {resolved.get('preset','')}  →  {resolved.get('motif','')}  →  {resolved.get('style','')}"
            )
        except Exception:
            self.enclosure_simple_status.configure(text="")

    def _simple_refresh_motif(*_args):
        preset = self.enclosure_simple_preset_var.get()
        motifs = list(self.get_enclosure_selector_motif_names(preset))
        self.enclosure_simple_motif_combo.configure(values=motifs)
        if self.enclosure_simple_motif_var.get() not in motifs:
            self.enclosure_simple_motif_var.set(self.get_enclosure_selector_default_motif(preset))
        _simple_refresh_style()

    def _simple_apply_theme():
        try:
            resolved = self.resolve_enclosure_selector(
                self.enclosure_simple_preset_var.get(),
                self.enclosure_simple_motif_var.get(),
                self.enclosure_simple_style_var.get(),
            )
            if not resolved:
                return
            # Synchronizacja z zaawansowanym A47 zachowuje jeden backend i jeden format projektu.
            self.universal_theme_name_var.set(resolved["theme"])
            self.universal_theme_variant_var.set(resolved["variant"])
            self.refresh_universal_enclosure_theme_variants()
            surface_set = set(resolved.get("surfaces", []) or [])
            for wall, attr in (
                ("lid", "universal_theme_lid_var"), ("front", "universal_theme_front_var"),
                ("back", "universal_theme_back_var"), ("left", "universal_theme_left_var"),
                ("right", "universal_theme_right_var"), ("bottom", "universal_theme_bottom_var"),
            ):
                var = getattr(self, attr, None)
                if var is not None:
                    var.set(wall in surface_set)
            ok = self.apply_universal_enclosure_theme(
                theme_name=resolved["theme"], variant_name=resolved["variant"],
                surfaces=list(resolved.get("surfaces", []) or []),
            )
            if ok:
                self.enclosure_simple_status.configure(
                    text=f"Zastosowano: {resolved['preset']}  →  {resolved['motif']}  →  {resolved['style']}"
                )
        except Exception as exc:
            self.enclosure_simple_status.configure(text=f"Nie udało się zastosować stylu: {exc}")

    self.enclosure_simple_preset_combo.bind("<<ComboboxSelected>>", lambda _e: _simple_refresh_motif())
    self.enclosure_simple_motif_combo.bind("<<ComboboxSelected>>", lambda _e: _simple_refresh_style())
    self.enclosure_simple_style_combo.bind("<<ComboboxSelected>>", lambda _e: _simple_refresh_style())

    simple_actions = ttk.Frame(simple)
    simple_actions.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(2, 0))
    simple_actions.columnconfigure(0, weight=3)
    simple_actions.columnconfigure(1, weight=1)
    ttk.Button(simple_actions, text="ZASTOSUJ DO OBUDOWY", command=_simple_apply_theme).grid(row=0, column=0, sticky="ew", padx=(0, 3))
    ttk.Button(simple_actions, text="Usuń motyw", command=self.remove_universal_enclosure_theme).grid(row=0, column=1, sticky="ew", padx=(3, 0))

    # Z116: ustawienia ruchomego TFT są w osobnej zakładce TFT.
    _simple_refresh_motif()

    # Domyślnie chowamy rozbudowaną bibliotekę i warstwy techniczne.
    # Nic nie jest usuwane — to wyłącznie uproszczenie pierwszego widoku.
    simple_advanced_shell = ttk.Frame(self.tab_holes)
    simple_advanced_shell.pack(fill="x", anchor="nw", pady=(0, 8), before=library)
    simple_advanced_visible = tk.BooleanVar(value=False)

    def _toggle_simple_advanced():
        if simple_advanced_visible.get():
            library.pack_forget()
            simple_advanced_visible.set(False)
            simple_advanced_button.configure(text="▶ Presety elementów, tekstury i opcje zaawansowane")
        else:
            library.pack(fill="x", anchor="nw", pady=(0, 8), after=simple_advanced_shell)
            simple_advanced_visible.set(True)
            simple_advanced_button.configure(text="▼ Presety elementów, tekstury i opcje zaawansowane")

    simple_advanced_button = ttk.Button(
        simple_advanced_shell, text="▶ Presety elementów, tekstury i opcje zaawansowane", command=_toggle_simple_advanced
    )
    simple_advanced_button.pack(fill="x")
    library.pack_forget()

    compound_shell = ttk.Frame(self.tab_holes)
    compound_shell.pack(fill="x", anchor="nw", pady=(0, 8))
    compound_shell.columnconfigure(0, weight=1)
    compound_visible = tk.BooleanVar(value=False)
    compound = self.blue_label_frame(compound_shell, text="Preset złożony / rozstaw śrub", padding=8)
    compound.columnconfigure(0, weight=1)

    def toggle_compound_tools():
        if compound_visible.get():
            compound.grid_remove()
            compound_visible.set(False)
            compound_toggle.configure(text="▶ Presety złożone, FAN i serie")
        else:
            compound.grid(row=1, column=0, sticky="ew", pady=(3, 0))
            compound_visible.set(True)
            compound_toggle.configure(text="▼ Presety złożone, FAN i serie")

    compound_toggle = ttk.Button(
        compound_shell, text="▶ Presety złożone, FAN i serie", command=toggle_compound_tools
    )
    compound_toggle.grid(row=0, column=0, sticky="ew")

    # FIX277D: uporządkowany, pionowy układ. Sekcja nie wymaga szerokiego
    # okna i nie ucina kontrolek przy zwężeniu lewego panelu.
    base_box = self.blue_label_frame(compound, text="Podstawowe parametry", padding=5)
    base_box.grid(row=0, column=0, sticky="ew", padx=2, pady=(1, 4))
    base_box.columnconfigure(1, weight=1)
    base_box.columnconfigure(3, weight=1)

    ttk.Label(base_box, text="Rozstaw śrub").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    self.compound_screw_spacing = ttk.Entry(base_box, width=9)
    self.compound_screw_spacing.grid(row=0, column=1, padx=3, pady=3, sticky="ew")
    ttk.Label(base_box, text="mm").grid(row=0, column=2, sticky="w", padx=(0, 8), pady=3)

    ttk.Label(base_box, text="Średnica śrub").grid(row=0, column=3, sticky="w", padx=3, pady=3)
    self.compound_screw_d = ttk.Entry(base_box, width=9)
    self.compound_screw_d.grid(row=0, column=4, padx=3, pady=3, sticky="ew")
    ttk.Label(base_box, text="mm").grid(row=0, column=5, sticky="w", padx=0, pady=3)

    ttk.Label(base_box, text="Mocowanie FAN").grid(row=1, column=0, sticky="w", padx=3, pady=3)
    self.fan_mount_mode = ttk.Combobox(base_box, values=["Śruba przelotowa", "Wkręt w plastik", "Insert termiczny"], width=14, state="readonly")
    self.fan_mount_mode.grid(row=1, column=1, columnspan=2, padx=3, pady=3, sticky="ew")
    self.fan_mount_mode.set("Śruba przelotowa")

    ttk.Label(base_box, text="Słupek Ø").grid(row=1, column=3, sticky="w", padx=3, pady=3)
    self.fan_post_d_entry = ttk.Entry(base_box, width=9)
    self.fan_post_d_entry.grid(row=1, column=4, padx=3, pady=3, sticky="ew")
    self.fan_post_d_entry.insert(0, "6.0")
    ttk.Label(base_box, text="mm").grid(row=1, column=5, sticky="w", pady=3)

    ttk.Label(base_box, text="Wysokość słupka").grid(row=2, column=0, sticky="w", padx=3, pady=3)
    self.fan_post_h_entry = ttk.Entry(base_box, width=9)
    self.fan_post_h_entry.grid(row=2, column=1, padx=3, pady=3, sticky="ew")
    self.fan_post_h_entry.insert(0, "5.0")
    ttk.Label(base_box, text="mm").grid(row=2, column=2, sticky="w", pady=3)
    ttk.Button(base_box, text="Edytuj zaznaczony moduł FAN", command=self.edit_selected_fan_module).grid(row=2, column=3, columnspan=3, padx=3, pady=3, sticky="ew")

    fan_box = self.blue_label_frame(compound, text="Dodatki FAN", padding=5)
    fan_box.grid(row=1, column=0, sticky="ew", padx=2, pady=4)
    fan_box.columnconfigure(1, weight=1)
    fan_box.columnconfigure(3, weight=1)

    self.fan_support_ring_enabled = tk.BooleanVar(value=True)
    ttk.Checkbutton(fan_box, text="Pierścień usztywniający", variable=self.fan_support_ring_enabled).grid(row=0, column=0, columnspan=2, sticky="w", padx=3, pady=3)
    ttk.Label(fan_box, text="Szerokość").grid(row=0, column=2, sticky="w", padx=3, pady=3)
    self.fan_support_ring_w_entry = ttk.Entry(fan_box, width=8)
    self.fan_support_ring_w_entry.grid(row=0, column=3, sticky="ew", padx=3, pady=3)
    self.fan_support_ring_w_entry.insert(0, "1.5")
    ttk.Label(fan_box, text="H").grid(row=0, column=4, sticky="w", padx=3, pady=3)
    self.fan_support_ring_h_entry = ttk.Entry(fan_box, width=8)
    self.fan_support_ring_h_entry.grid(row=0, column=5, sticky="ew", padx=3, pady=3)
    self.fan_support_ring_h_entry.insert(0, "2.0")

    self.fan_air_duct_enabled = tk.BooleanVar(value=False)
    ttk.Checkbutton(fan_box, text="Kanał powietrzny", variable=self.fan_air_duct_enabled).grid(row=1, column=0, columnspan=2, sticky="w", padx=3, pady=3)
    ttk.Label(fan_box, text="Długość").grid(row=1, column=2, sticky="w", padx=3, pady=3)
    self.fan_air_duct_length_entry = ttk.Entry(fan_box, width=8); self.fan_air_duct_length_entry.grid(row=1,column=3,sticky="ew",padx=3,pady=3); self.fan_air_duct_length_entry.insert(0,"10.0")
    ttk.Label(fan_box, text="Ø końca").grid(row=1, column=4, sticky="w", padx=3, pady=3)
    self.fan_air_duct_end_d_entry = ttk.Entry(fan_box, width=8); self.fan_air_duct_end_d_entry.grid(row=1,column=5,sticky="ew",padx=3,pady=3); self.fan_air_duct_end_d_entry.insert(0,"20.0")

    ttk.Label(fan_box, text="Ścianka kanału").grid(row=2, column=0, sticky="w", padx=3, pady=3)
    self.fan_air_duct_wall_entry = ttk.Entry(fan_box, width=8); self.fan_air_duct_wall_entry.grid(row=2,column=1,sticky="ew",padx=3,pady=3); self.fan_air_duct_wall_entry.insert(0,"1.2")
    ttk.Label(fan_box, text="Offset A").grid(row=2, column=2, sticky="w", padx=3, pady=3)
    self.fan_air_duct_offset_a_entry = ttk.Entry(fan_box, width=8); self.fan_air_duct_offset_a_entry.grid(row=2,column=3,sticky="ew",padx=3,pady=3); self.fan_air_duct_offset_a_entry.insert(0,"0")
    ttk.Label(fan_box, text="Offset B").grid(row=2, column=4, sticky="w", padx=3, pady=3)
    self.fan_air_duct_offset_b_entry = ttk.Entry(fan_box, width=8); self.fan_air_duct_offset_b_entry.grid(row=2,column=5,sticky="ew",padx=3,pady=3); self.fan_air_duct_offset_b_entry.insert(0,"0")

    self.fan_filter_enabled = tk.BooleanVar(value=False)
    ttk.Checkbutton(fan_box, text="Filtr przeciwkurzowy", variable=self.fan_filter_enabled).grid(row=3, column=0, columnspan=2, sticky="w", padx=3, pady=3)
    ttk.Label(fan_box, text="Ramka W").grid(row=3, column=2, sticky="w", padx=3, pady=3)
    self.fan_filter_frame_w_entry = ttk.Entry(fan_box, width=8); self.fan_filter_frame_w_entry.grid(row=3,column=3,sticky="ew",padx=3,pady=3); self.fan_filter_frame_w_entry.insert(0,"2.0")
    ttk.Label(fan_box, text="Ramka H").grid(row=3, column=4, sticky="w", padx=3, pady=3)
    self.fan_filter_frame_h_entry = ttk.Entry(fan_box, width=8); self.fan_filter_frame_h_entry.grid(row=3,column=5,sticky="ew",padx=3,pady=3); self.fan_filter_frame_h_entry.insert(0,"2.0")

    ttk.Label(fan_box, text="Gniazdo siatki").grid(row=4, column=0, sticky="w", padx=3, pady=3)
    self.fan_filter_seat_depth_entry = ttk.Entry(fan_box, width=8); self.fan_filter_seat_depth_entry.grid(row=4,column=1,sticky="ew",padx=3,pady=3); self.fan_filter_seat_depth_entry.insert(0,"0.6")
    ttk.Label(fan_box, text="Luz siatki").grid(row=4, column=2, sticky="w", padx=3, pady=3)
    self.fan_filter_clearance_entry = ttk.Entry(fan_box, width=8); self.fan_filter_clearance_entry.grid(row=4,column=3,sticky="ew",padx=3,pady=3); self.fan_filter_clearance_entry.insert(0,"0.3")

    edit_box = self.blue_label_frame(compound, text="Edycja modułów złożonych", padding=5)
    edit_box.grid(row=2, column=0, sticky="ew", padx=2, pady=(4, 1))
    edit_box.columnconfigure(0, weight=1)
    edit_box.columnconfigure(1, weight=1)
    ttk.Button(edit_box, text="Uchwyt PCB prostopadły", command=self.edit_selected_perpendicular_pcb_mount).grid(row=0, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="Switch", command=self.edit_selected_switch_module).grid(row=0, column=1, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="USB-C PCB 20×7 / 2 słupki", command=self.edit_selected_parallel_usb_pcb_mount).grid(row=1, column=0, columnspan=2, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="Uniwersalne słupki inside", command=self.edit_selected_universal_inside_posts).grid(row=2, column=0, columnspan=2, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="Mała PCB bez śrub", command=self.edit_selected_screwless_small_pcb_mount).grid(row=3, column=0, columnspan=2, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="Kontrolka / light-pipe", command=self.edit_selected_lightpipe_module).grid(row=4, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="Eksport CLEAR STL", command=self.export_selected_lightpipe_insert_stl).grid(row=4, column=1, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="Eksport BLACK holder STL", command=self.export_selected_lightpipe_holder_stl).grid(row=5, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(edit_box, text="OpenSCAD CLEAR + BLACK", command=self.open_selected_lightpipe_insert_in_openscad).grid(row=5, column=1, padx=3, pady=3, sticky="ew")
    transform_box = self.blue_label_frame(edit_box, text="Transformacja całego presetu złożonego", padding=4)
    transform_box.grid(row=6, column=0, columnspan=2, sticky="ew", padx=3, pady=(5, 3))
    for col in range(4):
        transform_box.columnconfigure(col, weight=1)
    ttk.Button(transform_box, text="Obrót ↻ 90°", command=lambda: self.rotate_selected_compound_group_90(True)).grid(row=0, column=0, padx=2, pady=2, sticky="ew")
    ttk.Button(transform_box, text="Obrót ↺ 90°", command=lambda: self.rotate_selected_compound_group_90(False)).grid(row=0, column=1, padx=2, pady=2, sticky="ew")
    ttk.Button(transform_box, text="Lustro A", command=lambda: self.mirror_selected_compound_group(0)).grid(row=0, column=2, padx=2, pady=2, sticky="ew")
    ttk.Button(transform_box, text="Lustro B", command=lambda: self.mirror_selected_compound_group(1)).grid(row=0, column=3, padx=2, pady=2, sticky="ew")
    ttk.Button(transform_box, text="Seria kopii…", command=self.duplicate_selected_compound_group_array).grid(row=1, column=0, columnspan=2, padx=2, pady=(3, 2), sticky="ew")
    ttk.Button(transform_box, text="Siatka kopii…", command=self.duplicate_selected_compound_group_grid).grid(row=1, column=2, columnspan=2, padx=2, pady=(3, 2), sticky="ew")

    align_box = self.blue_label_frame(transform_box, text="Wyrównanie wielu grup", padding=3)
    align_box.grid(row=2, column=0, columnspan=4, sticky="ew", padx=2, pady=(5, 2))
    for col in range(3):
        align_box.columnconfigure(col, weight=1)
    ttk.Button(align_box, text="A: początek", command=lambda: self.align_selected_compound_groups("min_a")).grid(row=0, column=0, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="A: środek", command=lambda: self.align_selected_compound_groups("center_a")).grid(row=0, column=1, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="A: koniec", command=lambda: self.align_selected_compound_groups("max_a")).grid(row=0, column=2, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="B: początek", command=lambda: self.align_selected_compound_groups("min_b")).grid(row=1, column=0, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="B: środek", command=lambda: self.align_selected_compound_groups("center_b")).grid(row=1, column=1, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="B: koniec", command=lambda: self.align_selected_compound_groups("max_b")).grid(row=1, column=2, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="Równe środki A", command=lambda: self.align_selected_compound_groups("centers_a")).grid(row=2, column=0, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="Równe odstępy A", command=lambda: self.align_selected_compound_groups("gaps_a")).grid(row=2, column=1, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="Dokładny odstęp…", command=self.set_selected_compound_groups_exact_gap).grid(row=2, column=2, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="Równe środki B", command=lambda: self.align_selected_compound_groups("centers_b")).grid(row=3, column=0, padx=2, pady=2, sticky="ew")
    ttk.Button(align_box, text="Równe odstępy B", command=lambda: self.align_selected_compound_groups("gaps_b")).grid(row=3, column=1, padx=2, pady=2, sticky="ew")
    ttk.Label(align_box, text="Zaznacz min. 2 grupy (Ctrl)", foreground="#555555").grid(row=3, column=2, padx=3, pady=2, sticky="w")
    ttk.Label(transform_box, text="Skróty: Alt+R / Alt+Shift+R / Alt+X / Alt+Y", foreground="#555555").grid(row=3, column=0, columnspan=4, sticky="w", padx=3, pady=(1, 0))

    # ------------------------------------------------------------------
    # EDYCJA OTWORU — FIX277E: kompaktowy, czytelny układ sekcji
    # ------------------------------------------------------------------
    editor = self.blue_label_frame(self.tab_holes, text="3. Parametry i pozycja otworu", padding=7)
    editor.pack(fill="x", anchor="nw", pady=(0, 8))
    editor.columnconfigure(0, weight=1)

    # 1. Identyfikacja i typ elementu.
    identity_box = self.blue_label_frame(editor, text="Element", padding=5)
    identity_box.grid(row=0, column=0, sticky="ew", padx=2, pady=(1, 4))
    identity_box.columnconfigure(1, weight=1)
    identity_box.columnconfigure(3, weight=1)

    ttk.Label(identity_box, text="Nazwa").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    self.hole_name = ttk.Entry(identity_box, width=14)
    self.hole_name.grid(row=0, column=1, padx=3, pady=3, sticky="ew")

    ttk.Label(identity_box, text="Ściana").grid(row=0, column=2, sticky="w", padx=(12, 3), pady=3)
    self.hole_wall = ttk.Combobox(identity_box, textvariable=self.hole_wall_var, values=hole_wall_values, width=14, state="readonly")
    self.hole_wall.grid(row=0, column=3, padx=3, pady=3, sticky="ew")
    self.hole_wall.bind("<<ComboboxSelected>>", self.on_hole_wall_combobox_changed, add="+")

    ttk.Label(identity_box, text="Typ").grid(row=1, column=0, sticky="w", padx=3, pady=3)
    self.hole_type = ttk.Combobox(identity_box, values=all_hole_shapes, width=14, state="readonly")
    self.hole_type.grid(row=1, column=1, padx=3, pady=3, sticky="ew")
    self.hole_type.bind("<<ComboboxSelected>>", self.on_hole_type_changed)

    ttk.Label(identity_box, text="Tryb elementu").grid(row=1, column=2, sticky="w", padx=(12, 3), pady=3)
    self.hole_feature_mode = ttk.Combobox(identity_box, values=["otwór na wylot", "wgłębienie", "wypukłe"], width=14, state="readonly")
    self.hole_feature_mode.grid(row=1, column=3, padx=3, pady=3, sticky="ew")
    self.hole_feature_mode.set("otwór na wylot")
    self.hole_feature_mode.bind("<<ComboboxSelected>>", self.schedule_preview_update)

    ttk.Label(identity_box, text="Strona panelu FRONT/BACK").grid(row=2, column=0, columnspan=2, sticky="w", padx=3, pady=3)
    self.hole_panel_side = ttk.Combobox(identity_box, values=["outside", "inside"], width=12, state="readonly")
    self.hole_panel_side.grid(row=2, column=2, columnspan=2, padx=3, pady=3, sticky="ew")
    self.hole_panel_side.set("outside")
    self.hole_panel_side.bind("<<ComboboxSelected>>", self.schedule_preview_update)

    # 2. Wymiary i geometria.
    size_box = self.blue_label_frame(editor, text="Wymiary i geometria", padding=5)
    size_box.grid(row=1, column=0, sticky="ew", padx=2, pady=4)
    size_box.columnconfigure(1, weight=1)
    size_box.columnconfigure(3, weight=1)

    ttk.Label(size_box, text="Szerokość / średnica").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    self.hole_w = ttk.Entry(size_box, width=10)
    self.hole_w.grid(row=0, column=1, padx=3, pady=3, sticky="ew")

    ttk.Label(size_box, text="Wysokość / długość").grid(row=0, column=2, sticky="w", padx=(12, 3), pady=3)
    self.hole_h = ttk.Entry(size_box, width=10)
    self.hole_h.grid(row=0, column=3, padx=3, pady=3, sticky="ew")

    ttk.Label(size_box, text="Promień narożnika").grid(row=1, column=0, sticky="w", padx=3, pady=3)
    self.hole_radius = ttk.Entry(size_box, width=10)
    self.hole_radius.grid(row=1, column=1, padx=3, pady=3, sticky="ew")

    ttk.Label(size_box, text="Głębokość / wysokość").grid(row=1, column=2, sticky="w", padx=(12, 3), pady=3)
    self.hole_feature_depth = ttk.Entry(size_box, width=10)
    self.hole_feature_depth.grid(row=1, column=3, padx=3, pady=3, sticky="ew")
    self.hole_feature_depth.insert(0, "1.0")

    ttk.Label(size_box, text="Koło").grid(row=2, column=0, sticky="w", padx=3, pady=3)
    self.circle_mode = ttk.Combobox(size_box, values=["średnica", "promień"], width=10, state="readonly")
    self.circle_mode.grid(row=2, column=1, padx=3, pady=3, sticky="ew")
    self.circle_mode.set("średnica")
    self.circle_mode.bind("<<ComboboxSelected>>", self.schedule_preview_update)

    ttk.Label(size_box, text="Wartość koła").grid(row=2, column=2, sticky="w", padx=(12, 3), pady=3)
    self.circle_value = ttk.Entry(size_box, width=10)
    self.circle_value.grid(row=2, column=3, padx=3, pady=3, sticky="ew")

    # 3. Pozycja elementu.
    pos_box = self.blue_label_frame(editor, text="Pozycja", padding=5)
    pos_box.grid(row=2, column=0, sticky="ew", padx=2, pady=4)
    for col in (1, 3, 5):
        pos_box.columnconfigure(col, weight=1)

    ttk.Label(pos_box, text="X lewo/prawo").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    self.hole_x = ttk.Entry(pos_box, width=9)
    self.hole_x.grid(row=0, column=1, padx=3, pady=3, sticky="ew")

    ttk.Label(pos_box, text="Y przód/tył").grid(row=0, column=2, sticky="w", padx=(10, 3), pady=3)
    self.hole_y = ttk.Entry(pos_box, width=9)
    self.hole_y.grid(row=0, column=3, padx=3, pady=3, sticky="ew")

    ttk.Label(pos_box, text="Z od dna").grid(row=0, column=4, sticky="w", padx=(10, 3), pady=3)
    self.hole_z = ttk.Entry(pos_box, width=9)
    self.hole_z.grid(row=0, column=5, padx=3, pady=3, sticky="ew")

    # W1734B: przywrócony, lokalny wybór kroku przesuwania otworów/presetów.
    # Korzysta z istniejących globalnych zmiennych Snap, więc ten sam krok
    # obowiązuje podczas przeciągania myszką i przesuwania strzałkami.
    def _current_hole_move_step_label():
        try:
            if not bool(self.preview_snap_enabled.get()):
                return "Krok: płynnie"
            raw = str(self.preview_snap_step.get()).replace(",", ".").strip() or "1"
            value = float(raw)
            text = (f"{value:.3f}").rstrip("0").rstrip(".").replace(".", ",")
            return f"Krok: {text} mm"
        except Exception:
            return "Krok: 1 mm"

    self.hole_move_step_label_var = tk.StringVar(value=_current_hole_move_step_label())

    def _set_hole_move_step(value):
        if value is None:
            self.preview_snap_enabled.set(0)
        else:
            self.preview_snap_step.set(str(value))
            self.preview_snap_enabled.set(1)
        self.hole_move_step_label_var.set(_current_hole_move_step_label())
        try:
            self.update_hole_editor_context()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.on_preview_ui_changed()
        except Exception:
            self.draw_preview()

    step_row = ttk.Frame(pos_box)
    step_row.grid(row=1, column=0, columnspan=6, sticky="ew", padx=3, pady=(5, 1))
    ttk.Label(step_row, text="Przesuwanie myszką i strzałkami:").pack(side="left", padx=(0, 6))
    self.hole_move_step_button = ttk.Menubutton(
        step_row, textvariable=self.hole_move_step_label_var, width=14
    )
    hole_move_step_menu = tk.Menu(self.hole_move_step_button, tearoff=False)
    hole_move_step_menu.add_command(label="0,1 mm", command=lambda: _set_hole_move_step("0.1"))
    hole_move_step_menu.add_command(label="0,5 mm", command=lambda: _set_hole_move_step("0.5"))
    hole_move_step_menu.add_command(label="1 mm", command=lambda: _set_hole_move_step("1"))
    hole_move_step_menu.add_separator()
    hole_move_step_menu.add_command(label="Płynnie (bez Snap)", command=lambda: _set_hole_move_step(None))
    self.hole_move_step_button.configure(menu=hole_move_step_menu)
    self.hole_move_step_button.pack(side="left")

    # W1735C: stały status aktywnego otworu i gotowości sterowania klawiaturą.
    self.hole_move_status_var = tk.StringVar(
        value="Sterowanie: wybierz otwór — strzałki przesuwają zgodnie z wybranym krokiem"
    )
    self.hole_move_status_label = ttk.Label(
        pos_box, textvariable=self.hole_move_status_var, anchor="w", justify="left"
    )
    self.hole_move_status_label.grid(
        row=2, column=0, columnspan=6, sticky="ew", padx=3, pady=(3, 1)
    )

    # FIX278W1735H: przyciski wyrównania korzystają bezpośrednio z aktywnego
    # indeksu edytora otworów. Globalne zaznaczenie podglądu może chwilowo
    # wskazywać inny element mimo pomarańczowego zaznaczenia otworu.
    def _align_active_hole_from_editor(axis):
        index = getattr(self, "editing_hole_index", None)
        try:
            index = int(index)
        except (TypeError, ValueError):
            index = None
        if index is None or index < 0 or index >= len(self.holes):
            try:
                selected_rows = list(self.holes_tree.selection())
                if selected_rows:
                    index = int(selected_rows[-1])
            except Exception:
                index = None
        if index is None or index < 0 or index >= len(self.holes):
            self.write_log("Wyrównanie otworu: brak aktywnego otworu w edytorze.")
            return
        self.editing_hole_index = index
        self._remember_active_hole_identity(index)
        selection = {"kind": "hole", "data": {"index": index}}
        self.preview_selected_element = selection
        self._preview_arrow_capture_active = True
        self._preview_arrow_capture_selection = selection
        self.align_selected_preview_element(axis)
        try:
            self.after_idle(lambda: self.preview_canvas.focus_set())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX278W1735H/E: szybkie wyrównanie aktywnego otworu do osi ściany.
    align_row = ttk.Frame(pos_box)
    align_row.grid(row=3, column=0, columnspan=6, sticky="ew", padx=3, pady=(4, 1))
    ttk.Label(align_row, text="Szybkie wyrównanie:").pack(side="left", padx=(0, 6))
    ttk.Button(
        align_row, text="Środek poziomo",
        command=lambda: _align_active_hole_from_editor("x")
    ).pack(side="left", padx=(0, 4))
    ttk.Button(
        align_row, text="Środek pionowo",
        command=lambda: _align_active_hole_from_editor("z")
    ).pack(side="left", padx=(0, 4))
    ttk.Button(
        align_row, text="Środek obu osi",
        command=lambda: _align_active_hole_from_editor("both")
    ).pack(side="left")

    # 4. Akcje — W1734: jednoznaczny kontekst NOWY / EDYCJA.
    actions = self.blue_label_frame(editor, text="4. Zastosuj zmiany", padding=5)
    actions.grid(row=3, column=0, sticky="ew", padx=2, pady=(4, 1))
    for col in range(4):
        actions.columnconfigure(col, weight=1)

    self.hole_editor_context_var = tk.StringVar(value="NOWY OTWÓR — pola nie są powiązane z istniejącym elementem")
    self.hole_editor_context_label = ttk.Label(
        actions, textvariable=self.hole_editor_context_var, anchor="w", justify="left"
    )
    self.hole_editor_context_label.grid(row=0, column=0, columnspan=4, padx=3, pady=(2, 2), sticky="ew")

    # FIX278W1735: stały, jednoznaczny wskaźnik powierzchni, na której
    # zostanie utworzony albo zapisany otwór.
    self.hole_target_wall_var = tk.StringVar(value="Docelowa powierzchnia 2D: FRONT")
    self.hole_target_wall_label = tk.Label(
        actions,
        textvariable=self.hole_target_wall_var,
        anchor="w",
        justify="left",
        bg="#fff2cc",
        fg="#9a4b00",
        relief="solid",
        bd=1,
        padx=6,
        pady=3,
        font=("Segoe UI", 9, "bold"),
    )
    self.hole_target_wall_label.grid(row=1, column=0, columnspan=4, padx=3, pady=(1, 5), sticky="ew")

    self.hole_primary_action_button = ttk.Button(
        actions, text="＋ Dodaj nowy otwór", command=self.execute_hole_primary_action
    )
    self.hole_primary_action_button.grid(row=2, column=0, columnspan=2, padx=3, pady=3, sticky="ew")

    self.hole_add_as_new_button = ttk.Button(
        actions, text="Dodaj jako nowy", command=self.add_hole
    )
    self.hole_add_as_new_button.grid(row=2, column=2, padx=3, pady=3, sticky="ew")

    self.hole_cancel_edit_button = ttk.Button(actions, text="Anuluj edycję", command=self.cancel_hole_edit)
    self.hole_cancel_edit_button.grid(row=2, column=3, padx=3, pady=3, sticky="ew")

    ttk.Button(actions, text="Wyczyść pola", command=self.clear_hole_fields).grid(row=3, column=0, padx=3, pady=3, sticky="ew")
    ttk.Button(actions, text="Usuń zaznaczony / Del", command=self.delete_selected_hole).grid(row=3, column=1, columnspan=3, padx=3, pady=3, sticky="ew")

    self.preview_draft_hole = tk.IntVar(value=0)
    ttk.Checkbutton(actions, text="Pokaż element roboczy", variable=self.preview_draft_hole, command=self.draw_preview).grid(row=4, column=0, columnspan=2, sticky="w", padx=3, pady=3)

    self.live_edit_hole = tk.IntVar(value=0)
    ttk.Checkbutton(actions, text="Aktualizuj zaznaczony na żywo", variable=self.live_edit_hole, command=self.schedule_preview_update).grid(row=4, column=2, columnspan=2, sticky="w", padx=3, pady=3)

    self.update_hole_editor_context()

    info = (
        "Osie: X = lewo/prawo, Y = przód/tył, Z = wysokość od dna. "
        "front/back używa X oraz Z. left/right używa Y oraz Z. "
        "lid/lid_inside/bottom/bottom_inside używają X oraz Y. Typy: rect, rounded, circle, oval, slot oraz specjalne: "
        "usb_b, mini_usb, micro_usb, hdmi, mini_hdmi, micro_hdmi, db9, rj45."
    )
    ttk.Label(self.tab_holes, text=info, wraplength=320).pack(anchor="w", pady=(0, 8))

    # W1746B3Z1A16: lista otworów i dane elementów jeden pod drugim.
    # Pionowy układ daje pełną szerokość tabeli i pełną szerokość panelu szczegółów.
    holes_split = ttk.Panedwindow(self.tab_holes, orient="vertical")
    holes_split.pack(fill="both", expand=True)

    list_frame = self.blue_label_frame(holes_split, text="5. Lista istniejących otworów", padding=6)
    data_frame = self.blue_label_frame(holes_split, text="Dane elementów", padding=6)

    holes_split.add(list_frame, weight=5)
    holes_split.add(data_frame, weight=2)

    list_frame.rowconfigure(1, weight=1)
    list_frame.columnconfigure(0, weight=1)
    data_frame.rowconfigure(1, weight=1)
    data_frame.columnconfigure(0, weight=1)

    # FIX241A: filtr powierzchni dla listy otworów.
    holes_filter_bar = ttk.Frame(list_frame)
    holes_filter_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
    ttk.Label(holes_filter_bar, text="Filtr").pack(side="left", padx=(0, 4))
    self.holes_surface_filter_var = tk.StringVar(value="all")
    self.holes_surface_filter_combo = ttk.Combobox(
        holes_filter_bar,
        textvariable=self.holes_surface_filter_var,
        values=self.get_element_surface_filter_values(),
        width=14,
        state="readonly"
    )
    self.holes_surface_filter_combo.pack(side="left", padx=(0, 6))
    self.holes_surface_filter_combo.bind("<<ComboboxSelected>>", self.on_holes_surface_filter_changed)
    ttk.Button(holes_filter_bar, text="Wszystkie", command=lambda: (self.holes_surface_filter_var.set("all"), self.on_holes_surface_filter_changed())).pack(side="left", padx=(0, 6))
    self.holes_filter_info_var = tk.StringVar(value="")
    ttk.Label(holes_filter_bar, textvariable=self.holes_filter_info_var, foreground="#555555").pack(side="left")

    columns = ("name", "mode", "depth", "wall", "type", "radius", "x", "y", "z", "w", "h")
    self.holes_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=10, selectmode="extended")
    headings = {
        "name": "Nazwa",
        "mode": "Tryb",
        "depth": "Gł.",
        "wall": "Ściana",
        "type": "Typ",
        "radius": "R",
        "x": "X",
        "y": "Y",
        "z": "Z",
        "w": "Szer.",
        "h": "Wys./Dł.",
    }
    widths = {
        "name": 120,
        "mode": 90,
        "depth": 50,
        "wall": 70,
        "type": 70,
        "radius": 45,
        "x": 55,
        "y": 55,
        "z": 55,
        "w": 60,
        "h": 70,
    }
    for col in columns:
        self.holes_tree.heading(col, text=headings[col])
        self.holes_tree.column(col, width=widths.get(col, 80), anchor="center", stretch=True)

    tree_scroll_y = ttk.Scrollbar(list_frame, orient="vertical", command=self.holes_tree.yview)
    tree_scroll_x = ttk.Scrollbar(list_frame, orient="horizontal", command=self.holes_tree.xview)
    self.holes_tree.configure(yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)

    self.holes_tree.grid(row=1, column=0, sticky="nsew")
    tree_scroll_y.grid(row=1, column=1, sticky="ns")
    tree_scroll_x.grid(row=2, column=0, sticky="ew")

    # W1746B3Z1A17: zachowujemy szerokość panelu z A16 i dokładamy wiersze.
    # Długie operacje nie są już wciskane po 4-10 elementów w jednej linii.
    list_buttons = self.blue_label_frame(list_frame, text="Operacje na zaznaczeniu", padding=4)
    list_buttons.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
    for col in range(2):
        list_buttons.columnconfigure(col, weight=1)
    button_specs = [
        (0, 0, "Duplikuj", self.duplicate_selected_holes),
        (0, 1, "Kreator serii…", self.open_hole_series_wizard),
        (1, 0, "Usuń", self.delete_selected_hole),
        (1, 1, "Wyczyść wszystkie", self.clear_all_holes),
        (2, 0, "Wyżej ↑", lambda: self.move_selected_hole_in_list(-1)),
        (2, 1, "Niżej ↓", lambda: self.move_selected_hole_in_list(1)),
        (3, 0, "Zapisz 1 jako preset", self.save_selected_hole_as_preset),
        (3, 1, "Preset złożony z zaznaczonych", self.save_selected_holes_as_compound_preset),
    ]
    for row, col, label, command in button_specs:
        ttk.Button(list_buttons, text=label, command=command).grid(
            row=row, column=col, padx=2, pady=2, sticky="ew"
        )

    # Przesunięcie: osobny wiersz dla DX/DY/DZ oraz osobny dla kroku i strzałek.
    move_frame = self.blue_label_frame(list_frame, text="Przesuwanie zaznaczenia", padding=4)
    move_frame.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(4, 0))
    move_frame.columnconfigure(7, weight=1)

    ttk.Label(move_frame, text="DX").grid(row=0, column=0, padx=(0, 2), pady=2, sticky="w")
    self.move_dx = ttk.Entry(move_frame, width=6)
    self.move_dx.grid(row=0, column=1, padx=(0, 7), pady=2, sticky="w")
    self.move_dx.insert(0, "0")
    ttk.Label(move_frame, text="DY").grid(row=0, column=2, padx=(0, 2), pady=2, sticky="w")
    self.move_dy = ttk.Entry(move_frame, width=6)
    self.move_dy.grid(row=0, column=3, padx=(0, 7), pady=2, sticky="w")
    self.move_dy.insert(0, "0")
    ttk.Label(move_frame, text="DZ").grid(row=0, column=4, padx=(0, 2), pady=2, sticky="w")
    self.move_dz = ttk.Entry(move_frame, width=6)
    self.move_dz.grid(row=0, column=5, padx=(0, 7), pady=2, sticky="w")
    self.move_dz.insert(0, "0")
    ttk.Button(move_frame, text="Przesuń", command=self.move_selected_holes).grid(
        row=0, column=6, padx=(0, 2), pady=2, sticky="ew"
    )

    ttk.Label(move_frame, text="Krok").grid(row=1, column=0, padx=(0, 2), pady=2, sticky="w")
    self.hole_nudge_step = ttk.Entry(move_frame, width=6)
    self.hole_nudge_step.grid(row=1, column=1, padx=(0, 7), pady=2, sticky="w")
    self.hole_nudge_step.insert(0, "2.5")
    nudge_specs = [
        ("X−", "x", -1), ("X+", "x", 1),
        ("Y−", "y", -1), ("Y+", "y", 1),
        ("Z−", "z", -1), ("Z+", "z", 1),
    ]
    for idx, (label, axis, sign) in enumerate(nudge_specs, start=2):
        ttk.Button(
            move_frame,
            text=label,
            width=3,
            command=lambda a=axis, s=sign: self.nudge_selected_holes(a, s),
        ).grid(row=1, column=idx, padx=(0, 2), pady=2, sticky="w")
    ttk.Label(
        move_frame,
        text="Ctrl/Shift = zaznacz kilka otworów.",
        foreground="#555555",
    ).grid(row=2, column=0, columnspan=8, sticky="w", pady=(2, 0))

    # Lustro: dwa krótkie wiersze zamiast jednej długiej linii wychodzącej poza panel.
    mirror_frame = self.blue_label_frame(list_frame, text="Lustro", padding=4)
    mirror_frame.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(4, 0))
    for col in range(2):
        mirror_frame.columnconfigure(col, weight=1)
    ttk.Button(mirror_frame, text="Odbij X", command=self.mirror_selected_holes_x).grid(
        row=0, column=0, padx=2, pady=2, sticky="ew"
    )
    ttk.Button(mirror_frame, text="Odbij Y", command=self.mirror_selected_holes_y).grid(
        row=0, column=1, padx=2, pady=2, sticky="ew"
    )
    ttk.Button(mirror_frame, text="Kopia X", command=self.copy_mirror_selected_holes_x).grid(
        row=1, column=0, padx=2, pady=2, sticky="ew"
    )
    ttk.Button(mirror_frame, text="Kopia Y", command=self.copy_mirror_selected_holes_y).grid(
        row=1, column=1, padx=2, pady=2, sticky="ew"
    )
    ttk.Label(
        mirror_frame,
        text="Odbicie względem środka obudowy / pokrywki.",
        foreground="#555555",
    ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))

    list_frame.rowconfigure(1, weight=1)
    list_frame.columnconfigure(0, weight=1)

    self.holes_tree.bind("<<TreeviewSelect>>", self.on_hole_selected)

    ttk.Label(
        data_frame,
        text="Tutaj są dane dodanych otworów. Zaznaczony/edytowany otwór jest oznaczony strzałką.",
        wraplength=330
    ).pack(anchor="w", pady=(0, 6))

    self.holes_info_text = tk.Text(
        data_frame,
        height=9,
        width=72,
        wrap="word",
        bg="#ffffff",
        relief="solid",
        borderwidth=1,
        font=("Consolas", 9)
    )
    self.holes_info_text.pack(fill="both", expand=True)
    self.holes_info_text.tag_configure("selected", foreground="#d00000")
    self.holes_info_text.tag_configure("normal", foreground="#333333")
    self.holes_info_text.configure(state="disabled")
    self.refresh_hole_info_panel()
