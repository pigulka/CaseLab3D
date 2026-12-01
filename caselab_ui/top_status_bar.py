"""Builder górnego paska statusu i narzędzi CaseLab 3D."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk

from caselab_ui.mega_tools_menu import build_mega_tools_menu


def _wrap_toolbar_controls(frame):
    """Układa kontrolki jak prawdziwy pasek przepływowy o zmiennych szerokościach."""
    children = frame.winfo_children()
    for child in children:
        child.pack_forget()
        child.grid_forget()
        child.place_forget()
        if isinstance(child, ttk.Button):
            # Naturalna szerokość tekstu zamiast sztucznie równych komórek.
            child.configure(width=-1)

    gap_x = 4
    gap_y = 6
    inset_x = 6
    inset_y = 4

    def natural_width():
        if not children:
            return 1
        return (
            inset_x * 2
            + sum(max(1, child.winfo_reqwidth()) for child in children)
            + gap_x * max(0, len(children) - 1)
        )

    def arrange(width=900):
        # R9.7E: nie używamy jednej szerokości komórki wyznaczonej przez
        # najdłuższy przycisk. Każda kontrolka zajmuje tylko tyle miejsca,
        # ile rzeczywiście potrzebuje. Dzięki temu na szerokim ekranie cały
        # zestaw Audyt/Kontrola/... mieści się w jednym rzędzie, a przy
        # zwężaniu okna zawija się dopiero wtedy, gdy naprawdę brakuje miejsca.
        usable = max(1, int(width) - inset_x * 2)
        x = inset_x
        y = inset_y
        row_height = 0

        for child in children:
            req_w = max(1, child.winfo_reqwidth())
            req_h = max(1, child.winfo_reqheight())

            if x > inset_x and (x - inset_x) + req_w > usable:
                y += row_height + gap_y
                x = inset_x
                row_height = 0

            child.place(x=x, y=y)
            x += req_w + gap_x
            row_height = max(row_height, req_h)

        return y + row_height + inset_y

    arrange()
    return arrange, natural_width


def build_top_status_bar(app, parent):
    """Buduje kompaktowy status i opcje pogrupowane według zadania."""
    bar = ttk.Frame(parent, padding=(7, 4))
    bar.pack(fill="x", anchor="w", pady=(0, 4))

    row = ttk.Frame(bar)
    row.pack(fill="x", anchor="w")

    details = ttk.Frame(bar)

    def badge(key, var, width, bg="#eeeeee", fg="#222222", expand=False, container=None):
        lbl = tk.Label(
            row if container is None else container,
            textvariable=var,
            width=width,
            anchor="w",
            padx=5,
            pady=1,
            relief="flat",
            bg=bg,
            fg=fg,
            font=("Segoe UI", 9, "bold")
        )
        lbl.pack(
            side="left",
            padx=(0, 4),
            pady=1,
            fill="x" if expand else "none",
            expand=expand
        )
        app.top_status_badges[key] = lbl
        badge_tips = {
            "project": "Nazwa i stan bieżącego projektu. Informuje, czy pracujesz na zapisanym pliku czy nowym projekcie.",
            "save": "Stan zapisu projektu. Pokazuje, czy aktualne zmiany zostały zapisane do JSON.",
            "png": "Stan ostatniego zapisu obrazu PNG z pulpitu lub renderu.",
            "preview": "Aktualny tryb i stan podglądu modelu.",
            "stl": "Stan eksportu STL. „Niewygenerowany” oznacza, że eksportu jeszcze nie uruchamiano; „brak/błąd” wymaga uwagi.",
            "openscad": "Stan OpenSCAD. Program może projektować bez OpenSCAD; jest on potrzebny do dokładnego renderu i eksportu STL/PNG.",
            "panel_lid": "Skrócony status paneli i pokrywki, w tym możliwe ograniczenia wysokości i spasowania.",
        }
        try:
            app.attach_field_tooltip(lbl, badge_tips.get(key, "Pole statusu bieżącego projektu."))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return lbl

    # FIX278W170: pierwsze pole ma większą szerokość minimalną i wykorzystuje
    # wolne miejsce paska i pokazuje pełną nazwę bez programowego skracania.
    badge("project", app.top_status_project_var, 24, "#eaf2ff", expand=True)

    # FIX278W370: budowa menu Narzędzia MEGA została wydzielona z CaseLabApp.
    app.status_mega_tools_button, app.status_mega_tools_menu = build_mega_tools_menu(
        app=app,
        parent=row,
        tooltip_callback=getattr(app, "attach_field_tooltip", None),
    )

    badge("save", app.top_status_save_var, 15, "#fff3cd")
    badge("png", app.top_status_png_var, 14, "#fff3cd", container=details)
    badge("preview", app.top_status_preview_var, 16, "#eeeeee", container=details)
    badge("stl", app.top_status_stl_var, 14, "#fff3cd")
    badge("openscad", app.top_status_openscad_var, 18, "#eeeeee")
    badge("panel_lid", app.top_status_panel_lid_var, 40, "#eeeeee", expand=True, container=details)
    app.top_status_details_frame = details

    def toggle_details():
        if details.winfo_manager():
            details.pack_forget()
            details_button.configure(text="Szczegóły statusu")
        else:
            details.pack(fill="x", after=row, pady=(3, 0))
            details_button.configure(text="Zwiń status")

    details_button = ttk.Button(row, text="Szczegóły statusu", command=toggle_details)
    details_button.pack(side="left", padx=(4, 0))
    app.top_status_details_button = details_button

    # FIX261C: usunięto dodatkowy pasek „Kontekst”.
    # Informacja kontekstowa nadal działa wewnętrznie (np. podświetlanie zakładek),
    # ale nie zajmuje już osobnego wiersza interfejsu.
    app.context_highlight_frame = None
    app.context_highlight_hint_label = None

    # Widok pozostaje pod ręką; rozbudowane opcje nie zabierają miejsca modelowi.
    tools_line = ttk.Frame(bar)
    tools_line.pack(fill="x", anchor="w", pady=(3, 0))
    tools_line.columnconfigure(0, weight=1)
    tools_outer = ttk.Frame(tools_line)
    tools_outer.grid(row=0, column=0, sticky="ew")
    app.top_tools_outer_frame = tools_outer

    app.workspace_focus_mode_button = ttk.Button(
        tools_line,
        textvariable=app.workspace_focus_mode_toggle_var,
        width=14,
        command=app.toggle_workspace_focus_mode
    )
    app.workspace_focus_mode_button.grid(row=0, column=2, sticky="ne", padx=(6, 2))

    app.top_tools_hide_button = ttk.Button(
        tools_line,
        textvariable=app.top_tools_toggle_var,
        width=7,
        command=app.toggle_top_tools_visibility
    )
    app.top_tools_hide_button.grid(row=0, column=3, sticky="ne", padx=(2, 2))

    top_tools_context = ttk.Frame(tools_outer)
    top_tools_context.pack(fill="x", anchor="w", pady=(1, 0))
    options = ttk.Notebook(tools_outer)
    project_tools = ttk.Frame(options, padding=4)
    top_tools_grid = ttk.Frame(options, padding=4)
    top_tools_view = ttk.Frame(options, padding=4)
    options.add(project_tools, text="Narzędzia projektu")
    options.add(top_tools_grid, text="Siatka i przyciąganie")
    options.add(top_tools_view, text="Widoczność")
    app.top_tools_options_notebook = options

    # R9.7E: panel „Opcje” ma szerokość wynikającą z realnej sumy kontrolek.
    # Na szerokim ekranie mieści narzędzia projektu w jednym rzędzie, ale nie
    # rozciąga pustej ramki dalej niż potrzeba. Przy mniejszym oknie automatycznie
    # korzysta z całego dostępnego miejsca i zawija kontrolki przepływowo.
    OPTIONS_PANEL_MIN_WIDTH = 640

    def toggle_options():
        if options.winfo_manager():
            options.pack_forget()
            options_button.configure(text="Opcje")
        else:
            app.top_tools_visible_var.set(True)
            app.apply_top_tools_visibility()
            options.pack(anchor="w", pady=(4, 0))
            options_button.configure(text="Zwiń opcje")

    options_button = ttk.Button(tools_line, text="Opcje", width=11, command=toggle_options)
    options_button.grid(row=0, column=1, sticky="ne", padx=(4, 2))
    app.top_tools_options_button = options_button
    ttk.Label(top_tools_context, text="Ściana").pack(side="left", padx=(0, 4))

    # FIX242A: ręczny wspólny kontekst ściany dla list Otwory/Napisy i dodawania.
    if not hasattr(app, "active_surface_context_var"):
        app.active_surface_context_var = tk.StringVar(value="all")
    app.active_surface_context_combo = ttk.Combobox(
        top_tools_context,
        textvariable=app.active_surface_context_var,
        values=app.get_element_surface_filter_values(),
        state="readonly",
        width=11
    )
    app.active_surface_context_combo.pack(side="left", padx=(0, 2))
    app.active_surface_context_combo.bind("<<ComboboxSelected>>", app.on_active_surface_context_changed)
    app.active_surface_from_selection_button = ttk.Button(
        top_tools_context,
        text="Z elem.",
        width=7,
        command=app.set_active_surface_from_selection
    )
    app.active_surface_from_selection_button.pack(side="left", padx=(0, 2))
    app.active_surface_from_preview_button = ttk.Button(
        top_tools_context,
        text="Z podgl.",
        width=8,
        command=app.set_active_surface_from_preview_selection
    )
    app.active_surface_from_preview_button.pack(side="left", padx=(0, 6))

    ttk.Label(top_tools_context, text="Rzut").pack(side="left", padx=(0, 2))
    app.top_projection_combo = ttk.Combobox(
        top_tools_context,
        textvariable=app.main_preview_projection,
        values=["auto", "top", "spód", "bottom inside", "lid", "lid inside", "front", "front inside", "back", "back inside", "left", "left inside", "right", "right inside", "panel front", "panel front inside", "panel back", "panel back inside", "przekrój X", "przekrój Y"],
        state="readonly",
        width=13
    )
    app.top_projection_combo.pack(side="left", padx=(0, 2))
    app.top_projection_combo.bind("<<ComboboxSelected>>", lambda _event: app.on_preview_projection_changed())
    app.active_surface_from_projection_button = ttk.Button(
        top_tools_context,
        text="Z rzutu",
        width=7,
        command=app.set_active_surface_from_projection
    )
    app.active_surface_from_projection_button.pack(side="left", padx=(0, 2))
    app.preview_prev_surface_tab_button = ttk.Button(
        top_tools_context,
        text="◀ Shift+Tab",
        width=11,
        command=lambda: app.cycle_single_preview_surface(-1)
    )
    app.preview_prev_surface_tab_button.pack(side="left", padx=(2, 1))
    app.preview_next_surface_tab_button = ttk.Button(
        top_tools_context,
        text="Tab ▶",
        width=7,
        command=lambda: app.cycle_single_preview_surface(1)
    )
    app.preview_next_surface_tab_button.pack(side="left", padx=(1, 4))
    if not hasattr(app, "preview_surface_cycle_status_var"):
        app.preview_surface_cycle_status_var = tk.StringVar(value="Aktywny: AUTO")
    app.preview_surface_cycle_status_label = ttk.Label(
        top_tools_context,
        textvariable=app.preview_surface_cycle_status_var,
        width=20,
        anchor="w"
    )
    app.preview_surface_cycle_status_label.pack(side="left", padx=(0, 5))
    app.attach_field_tooltip(
        app.preview_next_surface_tab_button,
        "Przechodzi kolejno: 0 AUTO, 1 FRONT, 2 PANEL 1, 3 BACK, 4 PANEL 2, 5 LEFT, 6 RIGHT, 7 BOTTOM, 8 LID i ponownie AUTO. Nieaktywne panele są pomijane. Shift+Tab przechodzi wstecz."
    )
    app.attach_field_tooltip(
        app.preview_prev_surface_tab_button,
        "Przechodzi do poprzedniego widoku, łącznie z 0 AUTO."
    )
    app.project_audit_button = ttk.Button(
        project_tools,
        text="Audyt",
        width=6,
        command=app.run_project_audit_log
    )
    app.project_audit_button.pack(side="left", padx=(0, 2))
    app.project_preflight_button = ttk.Button(
        project_tools,
        text="Kontrola",
        width=8,
        command=app.show_project_preflight_center
    )
    app.project_preflight_button.pack(side="left", padx=(0, 2))
    # FIX278W261: Model 3D, Plan druku, Produkcja, Rejestr druku,
    # Złożenie, Montaż, Prototyp i Dokumentacja techniczna zostały
    # przeniesione do rozwijanego menu „Narzędzia MEGA” na pasku statusu.
    # Pozostałe narzędzia projektowe pozostają w tym rzędzie.
    app.project_release_documentation_button = ttk.Button(
        project_tools,
        text="Dokumentacja",
        width=12,
        command=app.show_project_release_documentation
    )
    app.project_release_documentation_button.pack(side="left", padx=(0, 2))
    app.attach_field_tooltip(
        app.project_release_documentation_button,
        "Tworzy dokumentację wydania projektu: odcisk SHA-256, status złożenia, zaakceptowane ostrzeżenia, aktywne części i raport do paczki do druku."
    )
    app.project_release_manager_button = ttk.Button(
        project_tools,
        text="Wydania",
        width=9,
        command=app.show_project_release_manager
    )
    app.project_release_manager_button.pack(side="left", padx=(0, 2))
    app.attach_field_tooltip(
        app.project_release_manager_button,
        "Centrum wydań: tworzy numerowane rewizje projektu, zapisuje przenośny snapshot, historię SHA-256 i porównanie zmian między wydaniami."
    )
    app.project_recovery_center_button = ttk.Button(
        project_tools,
        text="Odzyskiwanie",
        width=12,
        command=app.show_project_recovery_center
    )
    app.project_recovery_center_button.pack(side="left", padx=(0, 2))
    app.attach_field_tooltip(
        app.project_recovery_center_button,
        "Centrum odzyskiwania: autosave, kopie zapasowe, walidacja, porównanie i bezpieczne przywracanie projektu."
    )
    app.project_report_button = ttk.Button(
        project_tools,
        text="Raport",
        width=7,
        command=app.show_project_summary_report
    )
    app.project_report_button.pack(side="left", padx=(0, 2))
    app.project_configurations_button = ttk.Button(
        project_tools,
        text="Konfiguracje",
        width=12,
        command=app.show_project_configurations_manager
    )
    app.project_configurations_button.pack(side="left", padx=(0, 2))
    app.attach_field_tooltip(
        app.project_configurations_button,
        "MEGA: zapisuje wiele pełnych konfiguracji konstrukcji w jednym projekcie, umożliwia porównanie, przełączenie i aktualizację bez tworzenia osobnych plików."
    )
    app.save_project_variant_button = ttk.Button(
        project_tools,
        text="Wariant",
        width=8,
        command=app.save_project_variant
    )
    app.save_project_variant_button.pack(side="left", padx=(0, 2))
    app.current_folder_projects_button = ttk.Button(
        project_tools,
        text="Projekty",
        width=8,
        command=app.open_current_folder_projects_dialog
    )
    app.current_folder_projects_button.pack(side="left", padx=(0, 2))
    app.safe_edit_mode_check = ttk.Checkbutton(
        project_tools,
        text="Bezpiecznie",
        variable=app.safe_edit_mode_var
    )
    app.safe_edit_mode_check.pack(side="left", padx=(2, 4))
    app.tight_case_audit_check = ttk.Checkbutton(
        project_tools,
        text="Ciasna",
        variable=app.tight_case_audit_var,
        command=lambda: app.write_log(
            "Audyt ciasnej obudowy: ON - małe luzy PCB będą traktowane jako świadomy projekt."
            if bool(app.tight_case_audit_var.get())
            else "Audyt ciasnej obudowy: OFF - używane są standardowe progi ostrzeżeń."
        )
    )
    app.tight_case_audit_check.pack(side="left", padx=(0, 4))
    app.fix_recess_walls_button = ttk.Button(
        project_tools,
        text="Napraw wpust",
        width=11,
        command=app.adjust_recessed_panel_wall_thickness
    )
    app.fix_recess_walls_button.pack(side="left", padx=(0, 2))
    app.fix_panel_size_button = ttk.Button(
        project_tools,
        text="Napraw panel",
        width=12,
        command=app.adjust_panel_size_to_lid_and_body_limits
    )
    app.fix_panel_size_button.pack(side="left", padx=(0, 2))
    ttk.Button(project_tools, text="Auto", width=5, command=app.on_preview_auto_requested).pack(side="left", padx=(0, 2))
    ttk.Button(project_tools, text="Odśwież status", width=13, command=app.update_top_status_bar).pack(side="left", padx=(4, 8))

    ttk.Checkbutton(top_tools_grid, text="Siatka", variable=app.preview_grid_enabled_var, command=app.on_preview_ui_changed).pack(side="left", padx=(2, 1))
    app.top_grid_step_combo = ttk.Combobox(
        top_tools_grid,
        textvariable=app.preview_grid_step_var,
        values=["1", "2", "2.5", "5", "10"],
        width=4,
        state="readonly"
    )
    app.top_grid_step_combo.pack(side="left", padx=(0, 2))
    app.top_grid_step_combo.bind("<<ComboboxSelected>>", lambda _event: app.on_preview_ui_changed())
    ttk.Checkbutton(top_tools_grid, text="drobna", variable=app.preview_grid_minor_var, command=app.on_preview_ui_changed).pack(side="left", padx=(0, 8))

    ttk.Checkbutton(top_tools_grid, text="Snap", variable=app.preview_snap_enabled, command=app.on_preview_ui_changed).pack(side="left", padx=(2, 1))
    app.top_snap_step_combo = ttk.Combobox(
        top_tools_grid,
        textvariable=app.preview_snap_step,
        values=["0.1", "0.5", "1", "2", "5"],
        width=4,
        state="readonly"
    )
    app.top_snap_step_combo.pack(side="left", padx=(0, 2))
    app.top_snap_step_combo.bind("<<ComboboxSelected>>", lambda _event: app.on_preview_ui_changed())
    ttk.Button(top_tools_grid, text="=S", width=3, command=lambda: (app.set_snap_step_from_grid(), app.on_preview_ui_changed())).pack(side="left", padx=(0, 8))

    ttk.Checkbutton(top_tools_grid, text="Pozycja", variable=app.preview_position_hud_enabled_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_grid, text="Wym.", variable=app.preview_dimension_mode_enabled_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_grid, text="Prow.", variable=app.preview_selected_guides_enabled_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_grid, text="Blok", variable=app.preview_panel_lock_enabled, command=app.on_preview_ui_changed).pack(side="left", padx=(0, 4))

    ttk.Checkbutton(top_tools_view, text="Body", variable=app.preview_visible_body_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="Lid", variable=app.preview_visible_lid_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="Sp", variable=app.show_body_bottom_preview, command=app.on_preview_body_bottom_toggled).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="In", variable=app.show_lid_inside_preview, command=app.on_preview_lid_inside_toggled).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="Fr", variable=app.preview_visible_front_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="Bk", variable=app.preview_visible_back_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="L", variable=app.preview_visible_left_var, command=app.on_preview_ui_changed).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="R", variable=app.preview_visible_right_var, command=app.on_preview_ui_changed).pack(side="left", padx=(0, 4))

    # FIX249F: przełączniki z dawnego paska Lid/Spód przeniesione na górny pasek.
    # To czyści sekcję Sterowanie podglądem, ale nie zmienia działania opcji.
    ttk.Label(top_tools_view, text="Lid", foreground="#555555").pack(side="left", padx=(6, 2))
    ttk.Checkbutton(top_tools_view, text="Osie", variable=app.show_axes, command=app.draw_preview).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="rant", variable=app.show_lid_rim_preview, command=app.draw_preview).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="mont.", variable=app.show_lid_mount_preview, command=app.draw_preview).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="zatrz.", variable=app.show_lid_snap_preview, command=app.draw_preview).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="górna", variable=app.show_lid_edge_preview, command=app.draw_preview).pack(side="left", padx=0)
    ttk.Checkbutton(top_tools_view, text="środek", variable=app.show_lid_inside_preview, command=app.on_preview_lid_inside_toggled).pack(side="left", padx=(0, 4))
    ttk.Label(top_tools_view, text="Spód", foreground="#555555").pack(side="left", padx=(4, 2))
    ttk.Checkbutton(top_tools_view, text="spód", variable=app.show_body_bottom_preview, command=app.on_preview_body_bottom_toggled).pack(side="left", padx=(0, 4))

    page_layouts = {
        str(page): _wrap_toolbar_controls(page)
        for page in (project_tools, top_tools_grid, top_tools_view)
    }

    def fit_options(event=None):
        available = tools_outer.winfo_width()
        if available <= 1:
            available = tools_line.winfo_width()
        if available <= 1:
            available = 1400

        # Szerokość docelowa wynika z największej naturalnej szerokości strony.
        # Nie dokładamy arbitralnego limitu 840/1080 px: jeżeli cały zestaw
        # mieści się w dostępnym miejscu, panel kończy się tuż za ostatnią
        # kontrolką. Gdy okno jest węższe, bierze całą dostępną szerokość i
        # dopiero wtedy przechodzi do kolejnego rzędu.
        natural = max((measure() for _arrange, measure in page_layouts.values()), default=1)
        available_width = max(1, available - 8)
        target_width = min(
            available_width,
            max(min(OPTIONS_PANEL_MIN_WIDTH, available_width), natural + 18),
        )

        content_width = max(320, target_width - 18)
        heights = {
            name: arrange(content_width)
            for name, (arrange, _measure) in page_layouts.items()
        }

        # R9.7F: wszystkie zakładki notebooka muszą mieć IDENTYCZNY obrys.
        # Tk potrafi zmieniać requested size ttk.Notebook zależnie od aktualnie
        # wybranej strony. Przy przełączaniu Narzędzia projektu / Siatka /
        # Widoczność powodowało to zmianę wysokości całego górnego obszaru,
        # a więc także skok/resize desktopu poniżej. Utrzymujemy więc stałą
        # szerokość wyliczoną z najszerszej strony oraz stałą wysokość wyliczoną
        # z najwyższej strony. Zmiana zakładki nie zmienia już geometrii okna.
        stable_height = max(heights.values(), default=120)

        current_width = int(options.cget("width") or 0)
        current_height = int(options.cget("height") or 0)
        if current_width != target_width or current_height != stable_height:
            options.configure(width=target_width, height=stable_height)

    # Reagujemy na zmianę szerokości całego obszaru narzędzi; panel pozostaje
    # wyrównany do lewej, a jego wysokość zmienia się tylko przy rzeczywistym
    # przejściu kontrolek do następnego rzędu.
    tools_outer.bind("<Configure>", fit_options, add="+")
    options.bind("<<NotebookTabChanged>>", fit_options, add="+")
    fit_options()

    app.apply_top_tools_visibility()
    app.update_top_status_bar()
