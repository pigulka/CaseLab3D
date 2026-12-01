"""Konstruktor panelu podglądu CaseLab 3D.

Moduł zawiera wyłącznie budowanie kontrolek. Logika zdarzeń, renderowania
i operacji modelu pozostaje w CaseLabApp.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk


def build_preview_panel(app, parent):
    """Buduje kompletny panel podglądu, zachowując istniejące callbacki aplikacji."""
    self = app
    parent.rowconfigure(2, weight=1)
    parent.columnconfigure(0, weight=1)
    parent.columnconfigure(1, weight=0)

    # FIX278W1696: cały pasek „Sterowanie podglądem” został usunięty.
    # Jego polecenia są teraz w klasycznym menu „Podgląd”, dzięki czemu
    # podgląd odzyskuje pełną wysokość zajmowaną wcześniej przez ramkę.
    # Atrybuty zgodności pozostają jawnie ustawione na None, ponieważ część
    # starszej logiki sprawdza ich obecność przez getattr/hasattr.
    self.preview_controls_top_frame = None
    self.preview_controls_payload_frame = None
    self.preview_controls_content_frame = None
    self.project_lock_button = None
    self.quick_undo_button = None
    self.quick_redo_button = None
    self.preview_selection_menu = None
    self.preview_move_menu_button = None
    self.preview_move_menu = None
    self.preview_more_menu_button = None
    self.preview_more_menu = None
    self.help_button = None
    self.side_panel_button = None

    info = (
        "Tryb podglądu: ściany, pokrywka, panele, prowadnice i elementy pomocnicze.\n"
        "Sterowanie: kółko = zoom, Spacja+LPM = Pan, F = Fokus na zaznaczeniu, Alt+← = poprzedni kadr, PPM = menu."
    )
    self.preview_info_label = ttk.Label(parent, text=info, wraplength=920)
    self.preview_info_label.grid(row=0, column=0, sticky="ew", pady=(4, 4))
    self.attach_field_tooltip(
        self.preview_info_label,
        "Skrócona instrukcja obsługi pulpitu: wybieranie, przeciąganie, zoom, przesuwanie widoku, pomiary i znaczenie kolorów. Pełny opis znajduje się pod przyciskiem Pomoc."
    )
    self.apply_preview_info_visibility()

    # FIX198: szybki pasek akcji dla zaznaczonego elementu.
    # FIX278W806: ostatni pasek sterowania podglądem otrzymuje wyraźne
    # obramowanie takie jak pozostałe sekcje. Padding utrzymuje równy odstęp
    # przycisków od ramki i nie zmienia ich działania.
    selected_bar = ttk.Frame(
        parent,
        relief="groove",
        borderwidth=1,
        padding=(4, 3),
    )
    selected_bar.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 6))
    self.preview_secondary_toolbar_frame = selected_bar
    selected_bar.columnconfigure(0, weight=1)
    selected_bar.columnconfigure(1, weight=0)
    # FIX198A: wyróżniony opis zaznaczenia — niebieski, pogrubiony.
    self.preview_selected_toolbar_label = ttk.Label(
        selected_bar,
        textvariable=self.preview_selected_toolbar_var,
        foreground="#0057b8",
        font=("Segoe UI", 9, "bold")
    )
    self.preview_selected_toolbar_label.grid(
        row=0, column=0, columnspan=2, sticky="w", padx=(2, 8)
    )

    # FIX236C/FIX249A: pasek zaznaczenia ma osobny rząd na opis i osobny
    # rząd na akcje. Dzięki temu długi opis zaznaczonego elementu nie chowa
    # przycisków Zoom/Edycja/Pozycja/Pomiar poza prawą krawędzią.
    actions_bar = ttk.Frame(selected_bar)
    actions_bar.grid(row=1, column=0, sticky="w", padx=(2, 0), pady=(2, 0))
    self.preview_selected_actions_bar = actions_bar

    # FIX278W1732: drugi rząd dla przełączników AUTO/SCAD.
    # Zapobiega obcinaniu prawej części paska po dodaniu Otwórz/Zapisz.
    auto_parts_bar = ttk.Frame(selected_bar)
    auto_parts_bar.grid(row=2, column=0, sticky="w", padx=(5, 0), pady=(2, 0))
    self.preview_auto_parts_toolbar_frame = auto_parts_bar

    # FIX278W805: przycisk Ukryj/Pokaż przeniesiony do dolnego rzędu,
    # na wysokość ostatnich opcji paska. Pozostaje poza chowanym
    # actions_bar, dlatego po zwinięciu nadal umożliwia przywrócenie paska.
    self.preview_selected_toolbar_hide_button = ttk.Button(
        selected_bar,
        textvariable=self.preview_selected_toolbar_toggle_var,
        width=7,
        command=self.toggle_preview_selected_toolbar_visibility,
    )
    self.preview_selected_toolbar_hide_button.grid(
        row=1, column=1, rowspan=2, sticky="se", padx=(6, 2), pady=(2, 0)
    )

    def _toolbar_group(parent_frame, title):
        group = ttk.Frame(parent_frame)
        group.pack(side="left", padx=(3, 0))
        if title:
            ttk.Label(group, text=title, foreground="#555555").pack(side="left", padx=(0, 2))
        return group

    # FIX249D: zwarty pasek podglądu bez opisów grup.
    # Usunięto napisy Zoom:/Edycja:/Pozycja:/Pomiar:, a przyciski Edycji
    # przeniesiono do tej samej grupy co sterowanie zoomem.
    # FIX278W804: uporządkowany dolny pasek sterowania podglądem.
    # Na stałe pozostają tylko najczęstsze akcje zoomu. Pozostałe polecenia
    # widoku i edycji są pogrupowane w dwa czytelne menu rozwijane.
    group_zoom = _toolbar_group(actions_bar, "Zoom")
    ttk.Button(group_zoom, text="−", width=3, command=self.zoom_main_preview_out).pack(side="left", padx=1)
    ttk.Button(group_zoom, text="+", width=3, command=self.zoom_main_preview_in).pack(side="left", padx=1)
    self.main_preview_zoom_combo = ttk.Combobox(
        group_zoom, textvariable=self.main_preview_zoom_preset_var, state="readonly", width=6,
        values=('25%', '30%', '40%', '50%', '60%', '70%', '80%', '90%', '100%', '110%', '120%', '130%', '140%', '150%', '160%', '170%', '180%', '190%', '200%', '210%', '220%', '230%', '240%', '250%', '260%', '270%', '280%', '290%', '300%', '310%', '320%', '330%', '340%', '350%', '360%', '370%', '380%', '390%', '400%')
    )
    self.main_preview_zoom_combo.pack(side="left", padx=(3, 6))
    self.main_preview_zoom_combo.bind("<<ComboboxSelected>>", self.on_main_preview_zoom_preset_changed)
    self.attach_field_tooltip(
        self.main_preview_zoom_combo,
        "Dokładna skala podglądu. Ctrl++/Ctrl+- = zoom, Home = dopasuj cały model."
    )

    # FIX278W1696: usunięto lokalne menu „Widok” obok zoomu.
    # Wszystkie polecenia kamery są dostępne wyłącznie w górnym menu „Podgląd”.

    group_edit_menu = _toolbar_group(actions_bar, "")
    self.preview_edit_menu_button = ttk.Menubutton(group_edit_menu, text="Edycja ▼", width=10)
    self.preview_edit_menu_button.pack(side="left", padx=(1, 3))
    self.preview_edit_menu = tk.Menu(self.preview_edit_menu_button, tearoff=False)
    self.preview_edit_menu_button.configure(menu=self.preview_edit_menu)
    self.preview_edit_menu.add_command(label="Kopiuj zaznaczone", command=self.copy_selected_preview_element)
    self.preview_edit_menu.add_command(label="Usuń zaznaczone   Del", command=self.delete_selected_preview_element)
    self.preview_edit_menu.add_separator()
    self.preview_edit_menu.add_command(label="Wyśrodkuj — obie osie", command=lambda: self.align_selected_preview_element("both"))
    self.preview_edit_menu.add_command(label="Wyśrodkuj — oś X", command=lambda: self.align_selected_preview_element("x"))
    self.preview_edit_menu.add_command(label="Wyśrodkuj — oś Y/Z", command=lambda: self.align_selected_preview_element("yz"))
    self.preview_edit_menu.add_command(label="Przyciągnij do siatki", command=self.snap_selected_preview_element_now)
    self.preview_edit_menu.add_separator()
    self.preview_edit_menu.add_command(label="Ukryj zaznaczone", command=self.toolbar_hide_selected_preview_element)
    self.preview_edit_menu.add_command(label="Zablokuj / odblokuj", command=self.toolbar_lock_selected_preview_element)
    self.preview_edit_menu.add_separator()
    self.preview_edit_menu.add_command(label="Cofnij   Ctrl+Z", command=self.undo_project_change)
    self.preview_edit_menu.add_command(label="Ponów   Ctrl+Y", command=self.redo_project_change)
    self.attach_field_tooltip(
        self.preview_edit_menu_button,
        "Kopiowanie, usuwanie, wyrównanie, Snap, ukrywanie, blokowanie oraz Cofnij/Ponów."
    )

    # Niewidoczne przyciski zgodności zachowują dotychczasowe referencje
    # używane przez mechanizm aktualizacji stanu Undo/Redo.
    self.edit_undo_button = ttk.Button(actions_bar, text="Cof", command=self.undo_project_change)
    self.edit_redo_button = ttk.Button(actions_bar, text="Pon", command=self.redo_project_change)
    self.undo_buttons.append(self.edit_undo_button)
    self.redo_buttons.append(self.edit_redo_button)

    group_edit = group_edit_menu
    group_preview = _toolbar_group(actions_bar, "")
    group_pos = _toolbar_group(actions_bar, "")
    group_multi = _toolbar_group(actions_bar, "")
    group_measure = _toolbar_group(actions_bar, "")

    def _tb_button(parent_frame, key, text, command, width=7):
        btn = ttk.Button(parent_frame, text=text, width=width, command=command)
        btn.pack(side="left", padx=1)
        self.preview_selected_toolbar_buttons[key] = btn
        return btn

    # Polecenia pojedynczego elementu znajdują się teraz w menu „Edycja ▼”.
    for _key in ("hide", "lock", "copy", "delete", "center", "snap"):
        self.preview_selected_toolbar_buttons[_key] = self.preview_edit_menu_button

    # FIX272T: wszystkie operacje grupowe w jednym kompaktowym menu rozwijanym.
    # Zamiast dziewięciu przycisków pasek zajmuje teraz tylko szerokość „Grupa ▼”.
    self.group_edit_menu_button = ttk.Menubutton(group_multi, text="Grupa ▼", width=8)
    self.group_edit_menu_button.pack(side="left", padx=1)

    # FIX278W1737: najczęstsze operacje grupowe są dostępne bez otwierania menu.
    # Krótkie etykiety A/B odpowiadają osiom aktywnej płaszczyzny:
    # FRONT/BACK = X/Z, LEFT/RIGHT = Y/Z, LID/BOTTOM = X/Y.
    self.preview_group_plane_var = tk.StringVar(value="")
    self.preview_group_plane_label = ttk.Label(group_multi, textvariable=self.preview_group_plane_var)
    self.preview_group_plane_label.pack(side="left", padx=(4, 2))

    _tb_button(group_multi, "group_quick_align_a", "A=", lambda: self.align_multi_selection_axis(0), width=3)
    _tb_button(group_multi, "group_quick_align_b", "B=", lambda: self.align_multi_selection_axis(1), width=3)
    _tb_button(group_multi, "group_quick_dist_a", "A↔", lambda: self.distribute_multi_selection_axis(0), width=3)
    _tb_button(group_multi, "group_quick_dist_b", "B↕", lambda: self.distribute_multi_selection_axis(1), width=3)
    self.group_edit_menu = tk.Menu(self.group_edit_menu_button, tearoff=False)
    self.group_edit_menu_button.configure(menu=self.group_edit_menu)
    self.group_edit_menu_indexes = {}

    def _group_menu_add(key, label, command):
        self.group_edit_menu.add_command(label=label, command=command)
        self.group_edit_menu_indexes[key] = self.group_edit_menu.index("end")

    # FIX273D: niezależny od Ctrl/Shift tryb wielokrotnego wyboru.
    self.group_edit_menu.add_checkbutton(
        label="Zaznaczanie wielu — tryb trwały",
        variable=self.preview_multi_select_mode_var,
        command=self.on_preview_multi_select_mode_changed,
    )
    self.group_edit_menu.add_command(
        label="Zaznacz wszystko widoczne",
        command=self.select_all_visible_preview_edit_elements,
    )
    self.group_edit_menu.add_command(
        label="Odwróć zaznaczenie widoczne",
        command=self.invert_visible_preview_edit_selection,
    )
    self.group_edit_menu.add_command(
        label="Wyczyść zaznaczenie grupowe   Esc",
        command=self.clear_preview_multi_selection_command,
    )
    self.group_edit_menu.add_separator()
    # W1745B: grupy logiczne presetów są tworzone/rozpinane bezpośrednio
    # z tego samego menu, które służy do wielokrotnego zaznaczenia.
    _group_menu_add("group_create", "Grupuj zaznaczone...", self.group_selected_holes)
    _group_menu_add("group_ungroup", "Rozgrupuj preset / grupę", self.ungroup_selected_compound_preset)
    _group_menu_add("group_edit_instance", "Edytuj preset złożony...", self.open_selected_preset_instance_editor)
    self.group_edit_menu.add_separator()
    _group_menu_add("group_shape_fit", "Dopasuj do zaokrąglonego obrysu...", self.fit_selected_compound_preset_to_outline)
    _group_menu_add("group_shape_restore", "Przywróć wymiary przed dopasowaniem", self.restore_selected_compound_preset_shape_fit)
    _group_menu_add("group_corner_wrap", "Owiń przez najbliższy narożnik...", self.wrap_selected_compound_preset_around_corner)
    _group_menu_add("group_corner_margin", "Margines bezpieczeństwa owijania...", self.set_selected_compound_preset_corner_wrap_margin)
    _group_menu_add("group_corner_restore", "Wyłącz owijanie narożnika", self.restore_selected_compound_preset_corner_wrap)

    # W1745D: kopiowanie całej instancji/grupy do dowolnej ściany. Podmenu
    # zachowuje porządek głównego menu Grupa i nie zajmuje sześciu osobnych pozycji.
    self.group_copy_wall_menu = tk.Menu(self.group_edit_menu, tearoff=False)
    self.group_copy_wall_menu_indexes = {}
    for _wall, _label in (("front", "FRONT"), ("back", "BACK"), ("left", "LEFT"), ("right", "RIGHT"), ("lid", "LID"), ("bottom", "BOTTOM")):
        self.group_copy_wall_menu.add_command(
            label=_label,
            command=lambda wall=_wall: self.copy_multi_selection_to_wall(wall),
        )
        self.group_copy_wall_menu_indexes[_wall] = self.group_copy_wall_menu.index("end")
    self.group_edit_menu.add_cascade(label="Kopiuj preset na ścianę ▶", menu=self.group_copy_wall_menu)
    self.group_edit_menu_indexes["group_copy_wall"] = self.group_edit_menu.index("end")
    self.group_edit_menu.add_separator()
    _group_menu_add("group_align_a", "Wyrównaj — oś A", lambda: self.align_multi_selection_axis(0))
    _group_menu_add("group_align_b", "Wyrównaj — oś B", lambda: self.align_multi_selection_axis(1))
    self.group_edit_menu.add_separator()
    _group_menu_add("group_move_a", "Przesuń dokładnie — oś A...", lambda: self.move_multi_selection_axis_exact(0))
    _group_menu_add("group_move_b", "Przesuń dokładnie — oś B...", lambda: self.move_multi_selection_axis_exact(1))
    _group_menu_add("group_series_a", "Seria liniowa — oś A...", lambda: self.create_multi_selection_linear_series(0))
    _group_menu_add("group_series_b", "Seria liniowa — oś B...", lambda: self.create_multi_selection_linear_series(1))
    _group_menu_add("group_grid_2d", "Siatka 2D — osie A × B...", self.create_multi_selection_grid_series)
    _group_menu_add("group_properties", "Edytuj parametry zaznaczonej grupy...", self.edit_multi_selection_properties)
    self.group_edit_menu.add_separator()
    _group_menu_add("group_center_a", "Wyśrodkuj grupę — oś A", lambda: self.center_multi_selection_axis(0))
    _group_menu_add("group_center_b", "Wyśrodkuj grupę — oś B", lambda: self.center_multi_selection_axis(1))
    _group_menu_add("group_mirror_a", "Odbij grupę — oś A", lambda: self.mirror_multi_selection_axis(0))
    _group_menu_add("group_mirror_b", "Odbij grupę — oś B", lambda: self.mirror_multi_selection_axis(1))
    self.group_edit_menu.add_separator()
    _group_menu_add("group_opposite", "Kopiuj na przeciwległą powierzchnię", lambda: self.copy_multi_selection_to_opposite_wall(False))
    _group_menu_add("group_opposite_mirror", "Kopiuj na przeciwległą + odbij A", lambda: self.copy_multi_selection_to_opposite_wall(True))
    self.group_edit_menu.add_separator()
    _group_menu_add("group_dist_a", "Rozmieść równo — oś A", lambda: self.distribute_multi_selection_axis(0))
    _group_menu_add("group_dist_b", "Rozmieść równo — oś B", lambda: self.distribute_multi_selection_axis(1))
    self.group_edit_menu.add_separator()
    _group_menu_add("group_copy", "Kopiuj zaznaczone   Ctrl+C", self.copy_selected_edit_elements)
    _group_menu_add("group_paste", "Wklej kopię   Ctrl+V", lambda: self.paste_edit_elements(5.0))
    _group_menu_add("group_duplicate", "Duplikuj zaznaczone   Ctrl+D", self.duplicate_selected_edit_elements)
    self.group_edit_menu.add_separator()
    _group_menu_add("group_lock", "Zablokuj zaznaczone", lambda: self.set_multi_selection_lock(True))
    _group_menu_add("group_hide", "Ukryj zaznaczone", self.hide_multi_selection)
    self.preview_selected_toolbar_buttons["group_menu"] = self.group_edit_menu_button
    self.attach_field_tooltip(
        self.group_edit_menu_button,
        "Włącz tryb trwały i klikaj kolejne otwory lub napisy. Menu pozwala też zaznaczyć wszystkie widoczne elementy, odwrócić zaznaczenie, wyczyścić je klawiszem Esc oraz wykonać operacje grupowe."
    )

    # FIX236C: dwa osobne narzędzia pomiarowe w grupie Pomiar.
    # Liniał = pomiar klikniętej linii, A-B = klasyczny pomiar dwóch punktów.
    btn_ruler_line = tk.Button(group_measure, text="Liniał", width=6, command=self.toggle_preview_ruler_line)
    btn_ruler_line.pack(side="left", padx=1)
    self.preview_selected_toolbar_buttons["ruler_line"] = btn_ruler_line
    # FIX238F: ML obok Liniału. OFF = pojedynczy pomiar, ON = wiele pomiarów.
    btn_ruler_multi = tk.Button(group_measure, text="ML", width=3, command=self.toggle_preview_ruler_multi)
    btn_ruler_multi.pack(side="left", padx=1)
    self.preview_selected_toolbar_buttons["ruler_multi"] = btn_ruler_multi
    btn_ruler_ab = tk.Button(group_measure, text="A-B", width=4, command=self.toggle_preview_ruler_ab)
    btn_ruler_ab.pack(side="left", padx=1)
    self.preview_selected_toolbar_buttons["ruler_ab"] = btn_ruler_ab

    # FIX278W1697: szybkie przełączniki elementów układu AUTO.
    # Dotyczą wyłącznie wielorzutowego widoku AUTO. Nie zmieniają rzutów
    # pojedynczych, BODY bottom ani LID inside.
    # FIX272S: kompaktowy przycisk uruchomienia OpenSCAD bez długiego napisu,
    # żeby zwolnić miejsce na pasku edycji.
    btn_openscad_toolbar = ttk.Button(group_measure, text="▶", width=3, command=self.open_scad_in_openscad)
    btn_openscad_toolbar.pack(side="left", padx=(3, 1))
    self.preview_selected_toolbar_buttons["openscad"] = btn_openscad_toolbar
    self.attach_field_tooltip(
        btn_openscad_toolbar,
        "Generuje aktualny plik SCAD i otwiera go w OpenSCAD. Jeśli OpenSCAD jest już otwarty, używa bieżącego pliku podglądu."
    )

    # FIX278W1732: widoczne szybkie akcje pliku bezpośrednio za przyciskiem OpenSCAD, przed grupą AUTO.
    # Używają dokładnie tych samych metod co menu Plik i skróty Ctrl+O / Ctrl+S.
    btn_quick_open_project = ttk.Button(
        group_measure,
        text="Otwórz",
        width=7,
        command=self.open_project,
    )
    btn_quick_open_project.pack(side="left", padx=(4, 1))
    self.preview_selected_toolbar_buttons["quick_open_project"] = btn_quick_open_project
    self.attach_field_tooltip(
        btn_quick_open_project,
        "Otwiera projekt CaseLab 3D. Ta sama funkcja co Plik → Otwórz projekt i Ctrl+O.",
    )

    btn_quick_save_project = ttk.Button(
        group_measure,
        text="Zapisz",
        width=7,
        command=self.save_project,
    )
    btn_quick_save_project.pack(side="left", padx=(1, 4))
    self.preview_selected_toolbar_buttons["quick_save_project"] = btn_quick_save_project
    self.attach_field_tooltip(
        btn_quick_save_project,
        "Zapisuje bieżący projekt. Ta sama funkcja co Plik → Zapisz i Ctrl+S.",
    )


    ttk.Label(auto_parts_bar, text="AUTO:", foreground="#555555", font=("Segoe UI", 8, "bold")).pack(
        side="left", padx=(0, 3)
    )

    def _on_auto_view_part_changed():
        """Natychmiast odświeża układ AUTO po zmianie widoczności części.

        W1697 stan przełącznika zmieniał się poprawnie, ale fingerprint cache
        podglądu nie zawierał widoczności części. Scheduler mógł więc uznać,
        że Canvas jest aktualny i pomijał render do kolejnego kliknięcia.
        """
        try:
            self.invalidate_preview_cache("auto_view_part_visibility")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.save_app_config()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.request_preview_refresh(
                reason="auto_view_part_visibility",
                immediate=True,
            )
        except Exception:
            self.draw_preview(
                reason="auto_view_part_visibility",
                immediate=True,
            )

    auto_view_parts = [
        ("Leg", self.preview_auto_legend_visible_var, "Legenda widoku AUTO"),
        ("BODY", self.preview_visible_body_var, "Rzut BODY / miejsce na elektronikę"),
        ("LEFT", self.preview_visible_left_var, "Rzut ściany LEFT"),
        ("RIGHT", self.preview_visible_right_var, "Rzut ściany RIGHT"),
        ("PF", self.preview_visible_front_var, "Panel / ściana FRONT"),
        ("PB", self.preview_visible_back_var, "Panel / ściana BACK"),
        ("LID", self.preview_visible_lid_var, "Rzut LID"),
    ]
    self.preview_auto_part_checkbuttons = {}
    for short_name, variable, description in auto_view_parts:
        chk = tk.Checkbutton(
            auto_parts_bar,
            text=short_name,
            variable=variable,
            onvalue=1,
            offvalue=0,
            indicatoron=True,
            padx=0,
            pady=0,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 8),
            command=_on_auto_view_part_changed,
        )
        chk.pack(side="left", padx=(0, 1))
        self.preview_auto_part_checkbuttons[short_name] = chk
        self.attach_field_tooltip(
            chk,
            f"Widok AUTO: pokaż/ukryj {description}. Nie wpływa na LID inside ani BODY bottom.",
        )

    # FIX271ZP: kompaktowe pola V określające części widoczne w OpenSCAD.
    # Są podpięte do tych samych zmiennych co pełne ustawienia assembly,
    # więc zmiana na pasku natychmiast wpływa na następne otwarcie SCAD.
    scad_quick_parts = [
        ("B", self.scad_preview_show_body_var, "BODY / dolna część obudowy"),
        ("L", self.scad_preview_show_lid_var, "LID / pokrywka"),
        ("PCB", self.scad_preview_show_pcb_var, "Referencyjna płytka PCB"),
        ("P", self.scad_preview_show_panels_var, "Panele FRONT i BACK"),
        ("D", self.scad_preview_show_display_clamp_var, "Docisk / kieszeń wyświetlacza pokazana osobno"),
        ("K", self.scad_preview_show_battery_cover_var, "Klapka LiPo pokazana osobno"),
        ("LP", self.scad_preview_show_lightpipe_var, "Kontrolki / przezroczyste wkładki light-pipe"),
    ]
    self.scad_quick_part_checkbuttons = {}
    ttk.Separator(auto_parts_bar, orient="vertical").pack(side="left", fill="y", padx=(5, 4), pady=1)
    for short_name, variable, description in scad_quick_parts:
        holder = ttk.Frame(auto_parts_bar)
        holder.pack(side="left", padx=(1, 0))
        chk = tk.Checkbutton(
            holder,
            text=short_name,
            variable=variable,
            onvalue=1,
            offvalue=0,
            indicatoron=True,
            padx=0,
            pady=0,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 8),
            command=lambda: self.update_selected_preview_toolbar(),
        )
        chk.pack(side="left")
        self.scad_quick_part_checkbuttons[short_name] = chk
        self.attach_field_tooltip(
            chk,
            f"V = pokaż w OpenSCAD: {description}. Odznaczenie ukrywa element w następnym podglądzie SCAD."
        )

    from caselab_ui.preview_toolbar_layout import compact_preview_toolbar
    compact_preview_toolbar(
        self, actions_bar, auto_parts_bar,
        auto_view_parts, scad_quick_parts, _on_auto_view_part_changed,
    )

    try:
        self.preview_ruler_button_default_bg = btn_ruler_line.cget("bg")
        self.preview_ruler_button_default_active_bg = btn_ruler_line.cget("activebackground")
    except Exception:
        self.preview_ruler_button_default_bg = "SystemButtonFace"
        self.preview_ruler_button_default_active_bg = "SystemButtonFace"
    self.set_preview_ruler_button_visual(False)

    # FIX278W1702: dwa kontekstowe paski zaznaczenia przeniesiono do
    # głównego menu „Zaznaczenie”. Zachowujemy atrybuty zgodności, aby
    # starsza logika aktualizacji mogła bezpiecznie używać getattr().
    self.preview_selected_quick_actions_frame = None
    self.preview_selected_quick_status_var = tk.StringVar(value="Brak zaznaczenia")
    self.preview_selected_quick_settings_button = None
    self.preview_selected_quick_action_buttons = []
    self.preview_selected_quick_more_button = None
    self.preview_selected_quick_help_button = None
    self.preview_selected_quick_action_callbacks = []
    self.preview_quick_actions_toggle_button = None
    self.preview_quick_actions_content_widgets = []

    self.preview_selected_properties_frame = None
    self.preview_selected_properties_title_var = tk.StringVar(value="Brak zaznaczenia")
    self.preview_selected_properties_detail_var = tk.StringVar(
        value="Kliknij element w podglądzie, aby zobaczyć jego właściwości w menu Zaznaczenie."
    )
    self.preview_selected_properties_copy_button = None
    self.preview_selected_properties_edit_button = None
    self.preview_properties_toggle_button = None
    self.preview_properties_content_widgets = []

    # FIX238ZR: przełączniki Widok przeniesione na górny pasek statusu.

    # FIX238ZT: dopiero teraz istnieje pasek, którym steruje przycisk
    # Ukryj/Pokaż pasek.
    self.apply_preview_controls_visibility()
    self.apply_preview_selected_toolbar_visibility()
    self.apply_preview_compact_bars_visibility()

    self.preview_canvas = tk.Canvas(parent, width=760, height=640, bg="white", highlightthickness=1, highlightbackground="#999999", takefocus=True)
    self.preview_canvas.grid(row=2, column=0, sticky="nsew")

    # FIX278W1711: niezależny, zwijany panel orientacyjnego podglądu Mini 3D.
    from caselab_ui.mini_3d_preview import build_mini_3d_panel
    build_mini_3d_panel(self, parent)
    self.attach_field_tooltip(
        self.preview_canvas,
        "Pulpit modelu. LPM wybiera i przeciąga elementy, PPM otwiera menu, dwuklik pokazuje informacje, rolka zmienia zoom dokładnie wokół kursora. Spacja + LPM chwilowo przesuwa cały widok niezależnie od trybu Pan. Klawisz 0 wraca do widoku AUTO. Home albo Ctrl+0 dopasowuje cały rysunek. Ctrl++ i Ctrl+- zmieniają zoom, Ctrl+1 ustawia 100%."
    )
    self.preview_canvas.bind("<Enter>", lambda _event: self.preview_canvas.focus_set())

    # R9.4B: strzałki nie mają osobnych bindów Canvasu. Po zbudowaniu UI
    # priority-router Tk jest dodawany przed bindami klasowymi wszystkich
    # istniejących widgetów; globalny bind_all pozostaje tylko fallbackiem
    # dla kontrolek utworzonych później przez leniwe zakładki.

    self.preview_canvas.bind("<Motion>", self.on_preview_motion)
    self.preview_canvas.bind("<Leave>", self.on_preview_leave)
    self.preview_canvas.bind("<Configure>", self._on_preview_canvas_configure)
    # FIX273A: jeden wspólny handler LPM; sam rozpoznaje Ctrl/Shift przed
    # uruchomieniem Pan i przeciągania. Eliminuje zależność od specyficznych
    # wzorców zdarzeń Tk na Windows.
    self.preview_canvas.bind("<ButtonPress-1>", self.on_preview_press)
    self.preview_canvas.bind("<B1-Motion>", self.on_preview_drag)
    self.preview_canvas.bind("<ButtonRelease-1>", self.on_preview_release)
    self.preview_canvas.bind("<Double-Button-1>", self.on_preview_double_click_info)
    self.preview_canvas.bind("<Button-3>", self.on_preview_context_menu)
    self.preview_canvas.bind("<MouseWheel>", self.on_preview_mousewheel)
    self.preview_canvas.bind("<Button-4>", self.on_preview_mousewheel)
    self.preview_canvas.bind("<Button-5>", self.on_preview_mousewheel)
    # FIX236C: ESC opuszcza tryb pomiaru linijką. Bind globalny działa także,
    # gdy fokus jest w innym polu, ale przechwytuje ESC tylko przy aktywnej linijce.
    self.preview_canvas.bind("<Escape>", self.clear_group_selection_on_escape, add="+")
    self.bind("<Escape>", self.clear_group_selection_on_escape, add="+")
    self.preview_canvas.bind("<Escape>", self.exit_preview_ruler, add="+")
    # FIX277R: Tab działa tylko na płótnie, więc nie blokuje normalnego
    # przechodzenia klawiszem Tab między polami formularzy.
    self.preview_canvas.bind("<Tab>", lambda event: self.cycle_single_preview_surface(1, event))
    self.preview_canvas.bind("<Shift-Tab>", lambda event: self.cycle_single_preview_surface(-1, event))
    self.preview_canvas.bind("<Key-0>", self.on_preview_auto_requested)
    self.preview_canvas.bind("<KP_0>", self.on_preview_auto_requested)
    for _surface_number in range(1, 9):
        self.preview_canvas.bind(
            f"<Key-{_surface_number}>",
            lambda event, number=_surface_number: self.select_single_preview_surface_by_number(number, event)
        )
    self.bind("<Escape>", self.exit_preview_ruler, add="+")

    # FIX182: przesuwanie całego rysunku po powiększeniu środkowym przyciskiem myszy.
    self.preview_canvas.bind("<ButtonPress-2>", self.on_main_preview_pan_start)
    self.preview_canvas.bind("<B2-Motion>", self.on_main_preview_pan_drag)
    self.preview_canvas.bind("<ButtonRelease-2>", self.on_main_preview_pan_end)
    self.apply_workspace_focus_mode(persist=False)
