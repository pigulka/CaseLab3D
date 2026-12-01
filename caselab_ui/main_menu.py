"""Klasyczne, centralne menu główne aplikacji CaseLab 3D.

FIX278W1696: menu jest głównym miejscem dla poleceń plikowych, projektu,
eksportu, narzędzi i pomocy. Pasek „Sterowanie podglądem” został usunięty; polecenia podglądu są w menu „Podgląd”.
Pozostałe paski przy podglądzie są wyłącznie kontekstowe i nie dublują już Nowy/Zapisz/Otwórz ani OpenSCAD/STL.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import messagebox


def _log(app, text: str) -> None:
    writer = getattr(app, "write_log", None)
    if callable(writer):
        try:
            writer(text)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _safe_call(app, method_name: str, friendly_name: str, *args, **kwargs):
    """Zwraca bezpieczny callback menu z czytelną diagnostyką."""

    def run() -> None:
        method = getattr(app, method_name, None)
        if not callable(method):
            messagebox.showwarning(
                "CaseLab 3D",
                f"Funkcja „{friendly_name}” nie jest dostępna w tej wersji.",
                parent=app,
            )
            return
        try:
            method(*args, **kwargs)
        except Exception as exc:
            _log(app, f"BŁĄD menu „{friendly_name}”: {exc}")
            messagebox.showerror(
                "CaseLab 3D",
                f"Nie udało się wykonać:\n{friendly_name}\n\n{exc}",
                parent=app,
            )

    return run


def _add_command(
    menu: tk.Menu,
    app,
    label: str,
    method_name: str,
    accelerator: str | None = None,
    *args,
    **kwargs,
) -> None:
    options = {
        "label": label,
        "command": _safe_call(app, method_name, label, *args, **kwargs),
    }
    if accelerator:
        options["accelerator"] = accelerator
    menu.add_command(**options)


def _add_menu(parent: tk.Menu, title: str) -> tk.Menu:
    menu = tk.Menu(parent, tearoff=False)
    parent.add_cascade(label=title, menu=menu)
    return menu


def _add_dimension_menu(view_menu: tk.Menu, app) -> None:
    if not hasattr(app, "preview_dimension_mode_enabled_var"):
        return

    dimension_menu = tk.Menu(view_menu, tearoff=False)
    view_menu.add_cascade(label="Wymiarowanie", menu=dimension_menu)
    refresh = _safe_call(app, "on_preview_ui_changed", "Odśwież wymiarowanie")
    dimension_menu.add_checkbutton(
        label="Włącz wymiarowanie",
        variable=app.preview_dimension_mode_enabled_var,
        command=refresh,
    )
    dimension_menu.add_separator()
    for label, attr in (
        ("BODY", "preview_dimension_body_enabled_var"),
        ("PCB", "preview_dimension_pcb_enabled_var"),
        ("LID", "preview_dimension_lid_enabled_var"),
        ("LID inside", "preview_dimension_lid_inside_enabled_var"),
        ("Panele FRONT/BACK", "preview_dimension_panels_enabled_var"),
    ):
        if hasattr(app, attr):
            dimension_menu.add_checkbutton(
                label=label,
                variable=getattr(app, attr),
                command=refresh,
            )
    if hasattr(app, "preview_dimension_selected_only_var"):
        dimension_menu.add_separator()
        dimension_menu.add_checkbutton(
            label="Tylko zaznaczony element",
            variable=app.preview_dimension_selected_only_var,
            command=refresh,
        )



def _add_preview_menu(menubar: tk.Menu, app) -> tk.Menu:
    """Buduje centralne menu sterowania podglądem (FIX278W1696)."""
    menu = _add_menu(menubar, "Podgląd")

    # Kamera i podstawowa nawigacja.
    _add_command(menu, app, "Odśwież podgląd", "draw_preview", "F5")
    _add_command(menu, app, "AUTO — główny rzut", "on_preview_auto_requested")
    menu.add_separator()
    _add_command(menu, app, "Przybliż", "zoom_main_preview_in", "Ctrl++")
    _add_command(menu, app, "Oddal", "zoom_main_preview_out", "Ctrl+-")
    _add_command(menu, app, "Zoom 100%", "zoom_main_preview_reset", "Ctrl+1")
    _add_command(menu, app, "Wycentruj widok", "center_main_preview")
    _add_command(menu, app, "Dopasuj cały model", "fit_main_preview", "Home / Ctrl+0")
    _add_command(menu, app, "Fokus na zaznaczeniu", "focus_selected_preview", "F")
    _add_command(menu, app, "Poprzedni kadr", "restore_previous_preview_view", "Alt+←")
    _add_command(menu, app, "Maksymalny podgląd", "toggle_max_preview_mode")

    # Przesuwanie widoku — zachowuje tę samą zmienną co dawny Menubutton.
    pan_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Przesuwanie widoku", menu=pan_menu)
    if hasattr(app, "preview_pan_mode_var"):
        for pan_mode in ("Rolka", "Alt+LPM", "Ctrl+LPM", "LPM tło"):
            pan_menu.add_radiobutton(
                label=pan_mode,
                value=pan_mode,
                variable=app.preview_pan_mode_var,
                command=_safe_call(app, "on_preview_pan_mode_changed", f"Przesuwanie: {pan_mode}"),
            )

    # Presety widoku.
    preset_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Preset widoku", menu=preset_menu)
    preset_menu.add_command(label="Czysty rysunek   Ctrl+Alt+1", command=lambda: app.apply_preview_workspace_preset("clean"))
    preset_menu.add_command(label="Techniczny   Ctrl+Alt+2", command=lambda: app.apply_preview_workspace_preset("technical"))
    preset_menu.add_command(label="Edycja   Ctrl+Alt+3", command=lambda: app.apply_preview_workspace_preset("edit"))

    # Sceny podglądu. Zachowujemy atrybuty używane przez dynamiczne odświeżanie menu.
    app.preview_camera_views_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Sceny podglądu", menu=app.preview_camera_views_menu)
    app.project_preview_camera_bookmark_menu = tk.Menu(app.preview_camera_views_menu, tearoff=False)
    app.preview_camera_views_menu.add_cascade(label="Sceny aktualnego projektu", menu=app.project_preview_camera_bookmark_menu)
    app.preview_camera_bookmark_menu = tk.Menu(app.preview_camera_views_menu, tearoff=False)
    app.preview_camera_views_menu.add_cascade(label="Sceny globalne użytkownika", menu=app.preview_camera_bookmark_menu)
    try:
        app.refresh_project_preview_camera_bookmark_menu()
        app.refresh_preview_camera_bookmark_menu()
    except Exception as exc:
        _log(app, f"UWAGA: nie udało się odświeżyć scen podglądu: {exc}")

    # Nakładki podglądu.
    overlay_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Nakładki podglądu", menu=overlay_menu)
    if hasattr(app, "preview_legend_visible_var"):
        overlay_menu.add_checkbutton(
            label="Legenda", variable=app.preview_legend_visible_var,
            command=lambda: (app.schedule_preview_update(), app.save_app_config()),
        )
    if hasattr(app, "body_space_overlay_visible_var"):
        overlay_menu.add_checkbutton(
            label="BODY / miejsce na elektronikę", variable=app.body_space_overlay_visible_var,
            command=lambda: (app.schedule_preview_update(), app.save_app_config()),
        )
    if hasattr(app, "preview_position_hud_enabled_var"):
        overlay_menu.add_checkbutton(
            label="HUD współrzędnych zaznaczenia", variable=app.preview_position_hud_enabled_var,
            command=_safe_call(app, "on_preview_ui_changed", "HUD współrzędnych"),
        )
    overlay_menu.add_separator()
    if hasattr(app, "preview_floating_overlays_locked_var"):
        overlay_menu.add_checkbutton(
            label="Zablokuj przesuwanie ramek", variable=app.preview_floating_overlays_locked_var,
            command=_safe_call(app, "on_preview_floating_overlays_lock_changed", "Blokada ramek"),
        )
    if hasattr(app, "preview_floating_overlays_edge_snap_var"):
        overlay_menu.add_checkbutton(
            label="Przyciąganie ramek do krawędzi", variable=app.preview_floating_overlays_edge_snap_var,
            command=_safe_call(app, "on_preview_floating_overlays_edge_snap_changed", "Przyciąganie ramek"),
        )
    overlay_menu.add_separator()
    _add_command(overlay_menu, app, "Pokaż i rozwiń podstawowe nakładki", "show_and_expand_basic_preview_overlays")
    _add_command(overlay_menu, app, "Resetuj położenie wszystkich ramek", "reset_all_preview_floating_overlay_positions")
    overlay_menu.add_command(label="Resetuj tylko BODY", command=lambda: app.reset_preview_floating_overlay_position("body_space_overlay"))
    overlay_menu.add_command(label="Resetuj tylko informację o prowadnicach", command=lambda: app.reset_preview_floating_overlay_position("guide_info_box"))
    overlay_menu.add_command(label="Resetuj tylko HUD", command=lambda: app.reset_preview_floating_overlay_position("position_hud"))

    # Układ obszaru roboczego.
    layout_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Układ obszaru roboczego", menu=layout_menu)
    layout_menu.add_command(label="Większy edytor   Ctrl+Shift+1", command=lambda: app.apply_window_workspace_profile("editor"))
    layout_menu.add_command(label="Zrównoważony   Ctrl+Shift+2", command=lambda: app.apply_window_workspace_profile("balanced"))
    layout_menu.add_command(label="Większy podgląd   Ctrl+Shift+3", command=lambda: app.apply_window_workspace_profile("preview"))
    layout_menu.add_separator()
    _add_command(layout_menu, app, "Zapisz mój układ", "save_personal_workspace_snapshot", "Ctrl+Shift+6")
    _add_command(layout_menu, app, "Przywróć mój układ", "restore_personal_workspace_snapshot", "Ctrl+Shift+7")
    _add_command(layout_menu, app, "Panel boczny: zwiń / pokaż", "toggle_left_side_panel")
    _add_command(layout_menu, app, "Mini 3D: pokaż / przywróć", "restore_mini_3d_panel")
    _add_command(layout_menu, app, "Resetuj układ okna", "reset_window_layout")
    _add_command(layout_menu, app, "Resetuj przesunięcia widoków", "reset_preview_view_offsets")

    # Profil tolerancji przeniesiony z dawnego menu Więcej.
    if hasattr(app, "printer_tolerance_profile_var"):
        profile_menu = tk.Menu(menu, tearoff=False)
        menu.add_cascade(label="Profil tolerancji druku", menu=profile_menu)
        try:
            profile_names = app.get_printer_tolerance_profiles().keys()
        except Exception:
            profile_names = ()
        for profile_name in profile_names:
            profile_menu.add_radiobutton(
                label=profile_name, value=profile_name,
                variable=app.printer_tolerance_profile_var,
            )
        profile_menu.add_separator()
        _add_command(profile_menu, app, "Pokaż szczegóły profilu", "show_printer_tolerance_profile_details")
        _add_command(profile_menu, app, "Zastosuj profil tolerancji", "apply_printer_tolerance_profile")

    app.preview_main_menu = menu
    return menu


def _truncate_menu_text(text: str, limit: int = 96) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)].rstrip() + "…"


def _refresh_selection_main_menu(app) -> None:
    """Odświeża status, właściwości i dwie szybkie akcje menu Zaznaczenie."""
    menu = getattr(app, "main_selection_menu", None)
    if menu is None:
        return
    try:
        selected = app.get_current_preview_selection()
        title, detail = app._format_selected_preview_properties()
        enabled = bool(selected)
        menu.entryconfigure(
            app.main_selection_status_index,
            label=(f"Zaznaczone: {title}" if enabled else "Zaznaczone: brak"),
        )
        menu.entryconfigure(
            app.main_selection_detail_index,
            label=("Właściwości: " + _truncate_menu_text(detail, 110)),
        )

        try:
            kind, _data, actions = app._selected_element_action_definitions()
        except Exception:
            kind, actions = None, []
        contextual = [entry for entry in actions if entry[0] not in ("Ustawienia", "Pomoc")]
        app.main_selection_quick_callbacks = [entry[3] for entry in contextual[:2]]
        for slot, index in enumerate(app.main_selection_quick_indices):
            if slot < len(contextual):
                category, label, description, _callback = contextual[slot]
                menu.entryconfigure(
                    index,
                    label=f"{category}: {_truncate_menu_text(label, 58)}",
                    state="normal",
                )
            else:
                menu.entryconfigure(index, label=f"Szybka akcja {slot + 1}: —", state="disabled")

        normal = "normal" if enabled else "disabled"
        for index in app.main_selection_requires_selection_indices:
            menu.entryconfigure(index, state=normal)

        editable_kinds = {"hole", "text", "label", "text_label", "panel", "panel_front", "panel_back", "pcb_board"}
        kind = str((selected or {}).get("kind", ""))
        menu.entryconfigure(
            app.main_selection_edit_position_index,
            state=("normal" if enabled and kind in editable_kinds else "disabled"),
        )
    except Exception as exc:
        _log(app, f"UWAGA: nie udało się odświeżyć menu Zaznaczenie: {exc}")


def _execute_selection_main_quick_action(app, slot: int) -> None:
    _refresh_selection_main_menu(app)
    callbacks = getattr(app, "main_selection_quick_callbacks", []) or []
    if 0 <= int(slot) < len(callbacks):
        try:
            callbacks[int(slot)]()
        finally:
            _refresh_selection_main_menu(app)


def _add_selection_main_menu(menubar: tk.Menu, app) -> tk.Menu:
    """Buduje centralne menu zaznaczenia zamiast dwóch pasków nad Canvasem."""
    menu = tk.Menu(menubar, tearoff=False, postcommand=lambda: _refresh_selection_main_menu(app))
    menubar.add_cascade(label="Zaznaczenie", menu=menu)
    app.main_selection_menu = menu

    menu.add_command(label="Zaznaczone: brak", state="disabled")
    app.main_selection_status_index = menu.index("end")
    menu.add_command(label="Właściwości: kliknij element w podglądzie", state="disabled")
    app.main_selection_detail_index = menu.index("end")
    menu.add_separator()

    _add_command(menu, app, "Przejdź do ustawień elementu", "_jump_selected_help_to_settings")
    settings_index = menu.index("end")
    _add_command(menu, app, "Edytuj dokładną pozycję…", "open_selected_position_editor")
    app.main_selection_edit_position_index = menu.index("end")
    _add_command(menu, app, "Kopiuj właściwości", "copy_selected_preview_properties")
    copy_index = menu.index("end")
    _add_command(menu, app, "Pomoc zaznaczonego elementu", "open_context_help_for_selected_element")
    help_index = menu.index("end")
    _add_command(menu, app, "Więcej akcji…", "open_selected_element_action_center")
    more_index = menu.index("end")
    app.main_selection_requires_selection_indices = [settings_index, copy_index, help_index, more_index]

    menu.add_separator()
    app.main_selection_quick_indices = []
    for slot in range(2):
        menu.add_command(
            label=f"Szybka akcja {slot + 1}: —",
            state="disabled",
            command=lambda idx=slot: _execute_selection_main_quick_action(app, idx),
        )
        app.main_selection_quick_indices.append(menu.index("end"))
    app.main_selection_quick_callbacks = []

    menu.add_separator()
    _add_command(menu, app, "Wyczyść zaznaczenie", "clear_preview_multi_selection_command", "Esc")
    if hasattr(app, "preview_multi_select_mode_var"):
        menu.add_checkbutton(
            label="Zaznaczanie wielu — tryb trwały",
            variable=app.preview_multi_select_mode_var,
            command=_safe_call(app, "on_preview_multi_select_mode_changed", "Tryb zaznaczania wielu"),
        )
    _add_command(menu, app, "Zaznacz wszystko widoczne", "select_all_visible_preview_edit_elements")
    _add_command(menu, app, "Odwróć zaznaczenie widoczne", "invert_visible_preview_edit_selection")

    appearance_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Wygląd zaznaczenia", menu=appearance_menu)
    refresh_selection = lambda: (app.on_preview_ui_changed(), app.save_app_config())
    for label, attr in (
        ("Hover pod kursorem", "preview_selection_hover_enabled_var"),
        ("Cienki obrys", "preview_selection_outline_enabled_var"),
        ("Małe narożniki", "preview_selection_corners_enabled_var"),
        ("Etykieta elementu", "preview_selection_label_enabled_var"),
        ("Prowadnice X/Y", "preview_selected_guides_enabled_var"),
    ):
        if hasattr(app, attr):
            appearance_menu.add_checkbutton(label=label, variable=getattr(app, attr), command=refresh_selection)

    _refresh_selection_main_menu(app)
    return menu

def install_main_menu(app) -> None:
    """Instaluje kompletne menu główne bez dublowania pasków roboczych."""
    menubar = tk.Menu(app, tearoff=False)

    # ------------------------------------------------------------------
    # PLIK — operacje na pliku projektu i zakończenie programu.
    # ------------------------------------------------------------------
    file_menu = _add_menu(menubar, "Plik")
    _add_command(file_menu, app, "Nowy projekt", "new_project", "Ctrl+N")
    _add_command(file_menu, app, "Otwórz projekt…", "open_project", "Ctrl+O")
    file_menu.add_separator()
    _add_command(file_menu, app, "Zapisz", "save_project", "Ctrl+S")
    _add_command(file_menu, app, "Zapisz jako…", "save_project_as", "Ctrl+Shift+S")
    _add_command(file_menu, app, "Zapisz wariant projektu", "save_project_variant")

    templates_menu = tk.Menu(file_menu, tearoff=False)
    file_menu.add_cascade(label="Szablony", menu=templates_menu)
    _add_command(templates_menu, app, "Otwórz zakładkę szablonów", "select_app_tab", None, "tab_templates")
    _add_command(templates_menu, app, "Zapisz projekt jako szablon…", "save_current_project_as_template")
    _add_command(templates_menu, app, "Otwórz folder szablonów", "open_templates_folder")

    recovery_menu = tk.Menu(file_menu, tearoff=False)
    file_menu.add_cascade(label="Odzyskiwanie i kopie", menu=recovery_menu)
    _add_command(recovery_menu, app, "Centrum odzyskiwania", "show_project_recovery_center")
    _add_command(recovery_menu, app, "Przywróć kopię projektu…", "restore_project_backup")
    _add_command(recovery_menu, app, "Otwórz folder kopii", "open_project_backups_folder")

    file_menu.add_separator()
    _add_command(file_menu, app, "Otwórz folder projektów", "open_projects_folder")
    _add_command(file_menu, app, "Pokaż bieżący plik projektu", "reveal_current_project_file")
    file_menu.add_separator()
    _add_command(file_menu, app, "Zamknij", "on_close", "Alt+F4")

    # ------------------------------------------------------------------
    # WIDOK — wyłącznie wygląd i nawigacja podglądu/okna.
    # ------------------------------------------------------------------
    view_menu = _add_menu(menubar, "Widok")
    _add_command(view_menu, app, "Sterowanie przekrojem…", "open_section_position_control")
    _add_command(view_menu, app, "Wyzeruj pozycję przekroju", "reset_section_position")
    _add_dimension_menu(view_menu, app)
    if hasattr(app, "preview_lid_inside_dimensions_enabled_var"):
        view_menu.add_checkbutton(
            label="Szczegóły wymiarów LID inside",
            variable=app.preview_lid_inside_dimensions_enabled_var,
            command=_safe_call(app, "on_preview_ui_changed", "Odśwież podgląd"),
        )
    view_menu.add_separator()
    _add_command(view_menu, app, "Tryb skupienia na rysunku", "toggle_workspace_focus_mode")
    _add_command(view_menu, app, "Dopasuj okno do ekranu", "fit_window_to_current_screen", "Ctrl+Shift+8")
    _add_command(view_menu, app, "Wyśrodkuj okno", "center_window_on_current_screen", "Ctrl+Shift+9")

    # ------------------------------------------------------------------
    # PROJEKT — historia, blokada, kontrola i dokumentacja projektu.
    # ------------------------------------------------------------------
    project_menu = _add_menu(menubar, "Projekt")
    _add_command(project_menu, app, "Cofnij", "undo_project_change", "Ctrl+Z")
    _add_command(project_menu, app, "Ponów", "redo_project_change", "Ctrl+Y")
    project_menu.add_separator()
    _add_command(project_menu, app, "Zablokuj / odblokuj edycję", "toggle_project_edit_lock")
    _add_command(project_menu, app, "Zapisz projekt do dalszej edycji", "save_project_for_editing")
    project_menu.add_separator()
    _add_command(project_menu, app, "Centrum projektu", "open_project_control_center")
    _add_command(project_menu, app, "Kontrola wstępna projektu", "show_project_preflight_center")
    _add_command(project_menu, app, "Diagnostyka projektu", "show_project_diagnostics")
    _add_command(project_menu, app, "Pełny audyt projektu", "run_project_audit_log")
    _add_command(project_menu, app, "Raport podsumowujący", "show_project_summary_report")
    project_menu.add_separator()
    _add_command(project_menu, app, "Konfiguracje i warianty", "show_project_configurations_manager")
    _add_command(project_menu, app, "Wydania projektu", "show_project_release_manager")
    _add_command(project_menu, app, "Dokumentacja wydania", "show_project_release_documentation")

    # ------------------------------------------------------------------
    # EKSPORT — cały przepływ SCAD/STL/PNG oraz OpenSCAD.
    # ------------------------------------------------------------------
    export_menu = _add_menu(menubar, "Eksport")
    _add_command(export_menu, app, "Generuj plik SCAD", "generate_scad_file")
    _add_command(export_menu, app, "Otwórz model w OpenSCAD", "open_scad_in_openscad")
    _add_command(export_menu, app, "Uruchom sam OpenSCAD", "open_openscad_only")
    export_menu.add_separator()
    _add_command(export_menu, app, "Wybierz części do STL…", "open_stl_parts_selector")
    _add_command(export_menu, app, "Generuj STL", "generate_stl_file")
    _add_command(export_menu, app, "Generuj kompletny zestaw STL", "generate_complete_stl_set")
    export_menu.add_separator()
    _add_command(export_menu, app, "Generuj podgląd PNG", "generate_png_preview_file")
    _add_command(export_menu, app, "Generuj komplet widoków PNG", "generate_png_preview_set")
    _add_command(export_menu, app, "Zapisz bieżący podgląd PNG", "save_preview_png")
    export_menu.add_separator()
    _add_command(export_menu, app, "Szybki test eksportu", "run_export_preset_test")
    _add_command(export_menu, app, "Eksport do druku", "run_export_preset_print")
    _add_command(export_menu, app, "Pełna paczka do druku", "run_export_preset_full_package")
    export_menu.add_separator()
    _add_command(export_menu, app, "Otwórz folder wynikowy", "open_output_folder")
    _add_command(export_menu, app, "Otwórz log renderowania OpenSCAD", "open_openscad_render_log")
    export_menu.add_separator()
    _add_command(export_menu, app, "Status OpenSCAD", "refresh_openscad_runtime_status")
    _add_command(export_menu, app, "Przygotuj pliki pomocnicze OpenSCAD", "ensure_openscad_helper_files_silent")
    _add_command(export_menu, app, "Pomoc OpenSCAD", "show_openscad_help")

    # ------------------------------------------------------------------
    # NARZĘDZIA — funkcje techniczne i diagnostyczne.
    # ------------------------------------------------------------------
    tools_menu = _add_menu(menubar, "Narzędzia")
    _add_command(tools_menu, app, "Menedżer biblioteki presetów", "open_preset_editor")
    tools_menu.add_separator()
    _add_command(tools_menu, app, "Pełny test projektu", "run_complete_project_test")
    _add_command(tools_menu, app, "Walidacja geometrii i druku", "run_geometry_print_validation")
    _add_command(tools_menu, app, "Centrum usług walidacji", "show_validation_services_center")
    _add_command(tools_menu, app, "Centrum kalibracji i tolerancji", "open_calibration_tolerance_audit")
    tools_menu.add_separator()
    _add_command(tools_menu, app, "Diagnostyka komend", "show_command_diagnostics")
    _add_command(tools_menu, app, "Diagnostyka transakcji", "show_transaction_diagnostics")
    _add_command(tools_menu, app, "Diagnostyka podglądu", "show_preview_scheduler_diagnostics")
    _add_command(tools_menu, app, "Magistrala zdarzeń", "show_event_bus_diagnostics")

    # ------------------------------------------------------------------
    # PODGLĄD — całe dawne „Sterowanie podglądem” bez zajmowania Canvasu.
    # ------------------------------------------------------------------
    _add_preview_menu(menubar, app)

    # ------------------------------------------------------------------
    # ZAZNACZENIE — akcje i właściwości bez zajmowania miejsca nad Canvasem.
    # ------------------------------------------------------------------
    _add_selection_main_menu(menubar, app)

    # ------------------------------------------------------------------
    # POMOC — jedna, niezdublowana lokalizacja pomocy.
    # ------------------------------------------------------------------
    help_menu = _add_menu(menubar, "Pomoc")
    _add_command(help_menu, app, "Pomoc programu", "show_help_window", "F1")
    _add_command(help_menu, app, "Pomoc bieżącej zakładki", "open_context_help_for_active_tab")
    _add_command(help_menu, app, "Pomoc zaznaczonego elementu", "open_context_help_for_selected_element")
    _add_command(help_menu, app, "Dostępne akcje zaznaczenia", "show_selected_preview_element_info")

    app.config(menu=menubar)
    app.main_menu_bar = menubar
