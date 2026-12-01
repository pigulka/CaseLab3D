"""Nawigacja zadaniowa CaseLab Studio z zachowaniem identyfikatorów zakładek."""
import tkinter as tk
from tkinter import ttk


CATEGORIES = {
    "Konstrukcja": ("Obudowa", "Pokrywka", "Panele", "Śruby", "Słupki", "Wnętrze"),
    "Elektronika": ("PCB", "TFT", "LiPo"),
    "Detale i wzory": ("Otwory", "Napisy / tekst", "Szablony", "SMART / FAST"),
    "Podgląd i eksport": ("Podgląd", "Eksport", "Settings"),
}
LABELS = {"TFT": "Wyświetlacz", "LiPo": "Akumulator", "Settings": "Ustawienia",
          "Napisy / tekst": "Napisy", "SMART / FAST": "Edycja grupowa"}


def build_custom_tab_button_bar(app, technical_log):
    """Grupuje sekcje bez zmiany metod edycji i wyszukiwania ustawień."""
    frame = app.tab_button_bar
    nb = app.notebook
    base = app._notebook_tab_base_titles
    if frame is None or nb is None or not base:
        return
    old_binding = getattr(app, "_studio_nav_binding", None)
    if isinstance(old_binding, str) and old_binding:
        nb.unbind("<<NotebookTabChanged>>", old_binding)
    for child in frame.winfo_children():
        child.destroy()
    # Usuwamy także parametry kolumn układu pięciokolumnowego.
    for column in range(5):
        frame.columnconfigure(column, weight=0, minsize=0, uniform="")
    frame.columnconfigure(0, weight=1)
    frame.configure(borderwidth=0, highlightthickness=0)
    body = ttk.Frame(frame, padding=(10, 8))
    body.grid(row=0, column=0, sticky="ew")
    body.columnconfigure(0, weight=1)
    ttk.Label(body, text="CaseLab Studio", style="Studio.Title.TLabel").grid(
        row=0, column=0, sticky="w")
    ttk.Label(body, text="PROJEKTOWANIE OBUDÓW", style="Studio.Caption.TLabel").grid(
        row=1, column=0, sticky="w", pady=(1, 10))

    toolbar = ttk.Frame(body)
    toolbar.grid(row=2, column=0, sticky="ew", pady=(0, 8))
    ttk.Button(toolbar, text="Kreator obudowy", style="Studio.Primary.TButton",
               command=app.open_new_case_wizard_v2).pack(side="left")
    more = ttk.Menubutton(toolbar, text="Więcej", width=-1)
    more.pack(side="right")
    menu = tk.Menu(more, tearoff=False)
    more.configure(menu=menu)
    for label, callback in (
        ("Kreator klasyczny", app.open_new_case_wizard),
        ("Edytuj w kreatorze", app.edit_current_project_in_wizard_v2),
        ("Porównaj z kreatorem", app.open_wizard2_bridge_drift_manager),
        ("Pomoc dla sekcji", app.open_context_help_for_active_tab),
    ):
        menu.add_command(label=label, command=callback)
    app.studio_navigation_tools_menu = menu

    titles = [base.get(str(tab), app._clean_tab_title(nb.tab(tab, "text"))) for tab in nb.tabs()]
    groups = {name: [title for title in titles if title in items]
              for name, items in CATEGORIES.items()}
    unknown = [title for title in titles if not any(title in items for items in CATEGORIES.values())]
    if unknown:
        groups["Pozostałe"] = unknown
    groups = {name: items for name, items in groups.items() if items}
    app.studio_navigation_category_var = tk.StringVar(frame, value=next(iter(groups), ""))
    category = ttk.Combobox(body, textvariable=app.studio_navigation_category_var,
                            values=list(groups), state="readonly", width=16)
    category.grid(row=3, column=0, sticky="ew", pady=(0, 6))
    category.configure(font=("Segoe UI", 9))
    pages = {}
    app._custom_tab_buttons = {}
    for name, items in groups.items():
        page = ttk.Frame(body)
        page.columnconfigure(0, weight=1, uniform="sections")
        page.columnconfigure(1, weight=1, uniform="sections")
        pages[name] = page
        for index, title in enumerate(items):
            button = tk.Button(page, text=LABELS.get(title, title), anchor="w",
                               font=("Segoe UI", 9), relief="flat", borderwidth=0,
                               padx=9, pady=5, width=1, cursor="hand2",
                               command=lambda title=title: app.select_tab_by_title(title))
            button.grid(row=index // 2, column=index % 2, sticky="ew", padx=2, pady=2)
            app._custom_tab_buttons[title] = button

    def show_category(event=None):
        selected = app.studio_navigation_category_var.get()
        for name, page in pages.items():
            if name == selected:
                page.grid(row=4, column=0, sticky="ew")
            else:
                page.grid_remove()

    def follow_selection(event=None):
        selected = str(nb.select())
        title = base.get(selected, "")
        for name, items in groups.items():
            if title in items:
                app.studio_navigation_category_var.set(name)
                break
        show_category()

    category.bind("<<ComboboxSelected>>", show_category)
    app._studio_nav_binding = nb.bind("<<NotebookTabChanged>>", follow_selection, add="+")
    follow_selection()
    app.studio_navigation_pages = pages

    ttk.Separator(body).grid(row=5, column=0, sticky="ew", pady=(8, 6))
    search = ttk.Frame(body)
    search.grid(row=6, column=0, sticky="ew")
    search.columnconfigure(0, weight=1)
    entry = ttk.Entry(search, textvariable=app.setting_search_var, width=10)
    entry.grid(row=0, column=0, sticky="ew", padx=(0, 5))
    entry.bind("<Return>", lambda event: app.run_setting_search(1))
    entry.bind("<Shift-Return>", lambda event: app.run_setting_search(-1))
    ttk.Button(search, text="Szukaj", width=-1, command=lambda: app.run_setting_search(1)).grid(row=0, column=1)
    ttk.Button(search, text="Wyczyść", width=-1, command=app.clear_setting_search).grid(row=0, column=2, padx=(4, 0))
    app.attach_field_tooltip(entry, "Szukaj ustawienia. Enter: następny wynik. Shift+Enter: poprzedni wynik.")
    app.update_active_tab_marker()
