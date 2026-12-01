"""Budowa menu Narzędzia MEGA bez zależności od klasy CaseLabApp."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import tkinter as tk
from tkinter import ttk

_MENU_ITEMS = (
    ("Centrum projektu — pulpit MEGA", "show_project_center"),
    ("Centrum edycji grupowej — SMART", "show_smart_group_edit_center"),
    ("Więzy i relacje — SMART CAD", "show_project_constraints_center"),
    ("Diagnostyka podglądu i cache — W460", "show_preview_scheduler_diagnostics"),
    ("Profil wydajności — W1731", "__performance_profile__"),
    ("Centrum walidacji — W360", "show_validation_services_center"),
    ("Diagnostyka zdarzeń — W390", "show_event_bus_diagnostics"),
    ("Diagnostyka komend — W410", "show_command_diagnostics"),
    ("Diagnostyka transakcji — W420", "show_transaction_diagnostics"),
    None,
    ("Model 3D — walidacja geometrii", "run_geometry_print_validation"),
    ("Złożenie — walidacja funkcjonalna", "run_assembly_validation"),
    None,
    ("Plan druku i materiałów", "show_print_material_planner"),
    ("Produkcja — harmonogram drukarek", "show_print_farm_scheduler"),
    ("Rejestr druku i jakości", "show_print_job_history"),
    None,
    ("Montaż — instrukcja krok po kroku", "show_assembly_guide"),
    ("Prototyp — cyfrowe złożenie", "show_digital_assembly_twin"),
    None,
    ("Dokumentacja techniczna", "show_technical_documentation_center"),
)

def build_mega_tools_menu(app, parent, tooltip_callback=None):
    button = ttk.Menubutton(parent, text="Narzędzia MEGA ▾", width=18)
    menu = tk.Menu(button, tearoff=0)
    for item in _MENU_ITEMS:
        if item is None:
            menu.add_separator(); continue
        label, method_name = item
        if method_name == "__performance_profile__":
            from caselab_ui.performance_report_dialog import show_performance_report
            callback = lambda app=app: show_performance_report(app)
        else:
            callback = getattr(app, method_name, None)
        if callback is None:
            menu.add_command(label=label, state="disabled")
        else:
            menu.add_command(label=label, command=callback)
    button.configure(menu=menu)
    button.pack(side="left", padx=(0, 4), pady=1)
    if callable(tooltip_callback):
        try:
            tooltip_callback(button, "Centrum projektu oraz rozwijane menu najważniejszych modułów CaseLab 3D.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return button, menu
