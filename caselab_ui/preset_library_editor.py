"""W1745K — graphical preset designer with motif metadata and rotated elements."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from copy import deepcopy
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Any, Mapping

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
clean_definition = _domain_symbol("caselab_core.preset_library_formats", "clean_definition")
definitions_equal = _domain_symbol("caselab_core.preset_library_formats", "definitions_equal")
load_json_file = _domain_symbol("caselab_core.preset_library_formats", "load_json_file")
make_library_document = _domain_symbol("caselab_core.preset_library_formats", "make_library_document")
make_preset_document = _domain_symbol("caselab_core.preset_library_formats", "make_preset_document")
parse_import_document = _domain_symbol("caselab_core.preset_library_formats", "parse_import_document")
validate_definition = _domain_symbol("caselab_core.preset_library_formats", "validate_definition")
write_json_file = _domain_symbol("caselab_core.preset_library_formats", "write_json_file")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
corner_radius_exceeds_limit = _domain_symbol("caselab_core.hole_geometry_limits", "corner_radius_exceeds_limit")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
DRAW_TOOL_LABELS = _domain_symbol("caselab_core.preset_graphics", "DRAW_TOOL_LABELS")
drag_box = _domain_symbol("caselab_core.preset_graphics", "drag_box")
make_drawn_child = _domain_symbol("caselab_core.preset_graphics", "make_drawn_child")
resized_child_from_corner = _domain_symbol("caselab_core.preset_graphics", "resized_child_from_corner")
snap_value = _domain_symbol("caselab_core.preset_graphics", "snap_value")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
align_children = _domain_symbol("caselab_core.preset_designer_selection", "align_children")
distribute_children = _domain_symbol("caselab_core.preset_designer_selection", "distribute_children")
move_selected_children = _domain_symbol("caselab_core.preset_designer_selection", "move_children")
normalize_indices = _domain_symbol("caselab_core.preset_designer_selection", "normalize_indices")


class PresetLibraryEditor:
    """Modeless manager that edits effective CaseLab preset definitions.

    Built-in/plugin sources are never overwritten on disk.  Direct ``Zapisz``
    creates a local override under the same library key.  USER presets are
    edited in their normal persistent store.
    """

    def __init__(self, app, *, all_shapes=(), builtin_library=None, initial_preset: str | None = None, project_instance_indices=None):
        self.app = app
        self.all_shapes = tuple(str(x) for x in all_shapes)
        self.builtin = builtin_library
        self.current_key = ""
        self.working: dict[str, Any] = {}
        self.children: list[dict[str, Any]] = []
        self.dirty = False
        self._loading = False
        self._drag = None
        self._undo: list[dict[str, Any]] = []
        self._redo: list[dict[str, Any]] = []
        self._preview_child_boxes: list[tuple[int, float, float, float, float]] = []
        self._preview_handles: list[tuple[str, float, float]] = []
        self._draw_action = None
        self._resize_action = None
        self._rubberband_item = None
        self.project_instance_context = None
        self._build_window()
        self.refresh_catalog(select_key=initial_preset or self._current_app_preset())
        if project_instance_indices:
            self.load_project_instance(project_instance_indices)

    # ------------------------------------------------------------------ UI
    def _build_window(self):
        app = self.app
        win = tk.Toplevel(app)
        self.win = win
        win.title("Menedżer biblioteki presetów — W1745O")
        win.transient(app)
        try:
            app.setup_child_window_geometry(win, "preset_library_editor_w1745e", "1380x820", min_size=(1080, 660))
        except Exception:
            win.geometry("1380x820")
            win.minsize(1080, 660)
            win.protocol("WM_DELETE_WINDOW", self.close)

        root = ttk.Frame(win, padding=8)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(root)
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        toolbar.columnconfigure(1, weight=1)
        ttk.Label(toolbar, text="Szukaj:").grid(row=0, column=0, padx=(0, 4))
        self.search_var = tk.StringVar()
        search = ttk.Entry(toolbar, textvariable=self.search_var)
        search.grid(row=0, column=1, sticky="ew")
        self.source_filter = tk.StringVar(value="Wszystkie")
        src = ttk.Combobox(toolbar, textvariable=self.source_filter,
                           values=("Wszystkie", "Fabryczne", "Nadpisane", "USER", "Plugin"),
                           state="readonly", width=12)
        src.grid(row=0, column=2, padx=(8, 3))
        self.type_filter = tk.StringVar(value="Wszystkie")
        typ = ttk.Combobox(toolbar, textvariable=self.type_filter,
                           values=("Wszystkie", "Pojedyncze", "Złożone"), state="readonly", width=11)
        typ.grid(row=0, column=3, padx=3)
        ttk.Button(toolbar, text="Odśwież", command=lambda: self.refresh_catalog(select_key=self.current_key)).grid(row=0, column=4, padx=(6, 0))
        self.search_var.trace_add("write", lambda *_: self.refresh_catalog(select_key=self.current_key, guard=False))
        src.bind("<<ComboboxSelected>>", lambda _e: self.refresh_catalog(select_key=self.current_key, guard=False))
        typ.bind("<<ComboboxSelected>>", lambda _e: self.refresh_catalog(select_key=self.current_key, guard=False))

        # Catalog.
        left = ttk.LabelFrame(root, text="Biblioteka", padding=6)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 7))
        left.rowconfigure(0, weight=1); left.columnconfigure(0, weight=1)
        self.catalog = ttk.Treeview(left, columns=("name", "type", "source"), show="headings", selectmode="browse", height=24)
        self.catalog.heading("name", text="Preset")
        self.catalog.heading("type", text="Typ")
        self.catalog.heading("source", text="Źródło")
        self.catalog.column("name", width=285, stretch=True)
        self.catalog.column("type", width=80, stretch=False)
        self.catalog.column("source", width=92, stretch=False)
        self.catalog.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.catalog.yview)
        sb.grid(row=0, column=1, sticky="ns"); self.catalog.configure(yscrollcommand=sb.set)
        self.catalog.bind("<<TreeviewSelect>>", self._on_catalog_select)
        self.catalog.bind("<Double-1>", lambda _e: self.add_current_to_project())

        left_buttons = ttk.Frame(left)
        left_buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        for col in range(2): left_buttons.columnconfigure(col, weight=1)
        ttk.Button(left_buttons, text="Nowy prosty", command=lambda: self.new_preset(False)).grid(row=0, column=0, sticky="ew", padx=(0, 2), pady=2)
        ttk.Button(left_buttons, text="Nowy złożony / rysuj", command=lambda: self.new_preset(True)).grid(row=0, column=1, sticky="ew", padx=(2, 0), pady=2)
        ttk.Button(left_buttons, text="Z zaznaczenia projektu", command=self.create_from_project_selection).grid(row=1, column=0, columnspan=2, sticky="ew", pady=2)

        # Main editor notebook.
        editor = ttk.Frame(root)
        editor.grid(row=1, column=1, sticky="nsew")
        editor.rowconfigure(1, weight=1); editor.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar(value="Wybierz preset z biblioteki.")
        status_row = ttk.Frame(editor)
        status_row.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        status_row.columnconfigure(0, weight=1)
        ttk.Label(status_row, textvariable=self.status_var, anchor="w").grid(row=0, column=0, sticky="ew")
        self.project_apply_button = ttk.Button(status_row, text="Zastosuj do tej instancji", command=self.apply_to_project_instance, state="disabled")
        self.project_apply_button.grid(row=0, column=1, padx=(6, 2))
        self.project_save_as_button = ttk.Button(status_row, text="Zapisz jako nowy preset", command=self.save_as_user, state="disabled")
        self.project_save_as_button.grid(row=0, column=2, padx=2)
        self.project_update_library_button = ttk.Button(status_row, text="Aktualizuj preset w bibliotece", command=self.update_library_from_project_instance, state="disabled")
        self.project_update_library_button.grid(row=0, column=3, padx=(2, 0))

        paned = ttk.Panedwindow(editor, orient="horizontal")
        paned.grid(row=1, column=0, sticky="nsew")
        form_host = ttk.Frame(paned, padding=4)
        preview_host = ttk.Frame(paned, padding=4)
        paned.add(form_host, weight=2); paned.add(preview_host, weight=3)
        form_host.columnconfigure(0, weight=1); form_host.rowconfigure(1, weight=1)
        preview_host.columnconfigure(0, weight=1); preview_host.rowconfigure(0, weight=1)

        self.meta = {}
        meta_frame = ttk.LabelFrame(form_host, text="Definicja biblioteczna", padding=6)
        meta_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        meta_frame.columnconfigure(1, weight=1); meta_frame.columnconfigure(3, weight=1)
        self._entry(meta_frame, 0, 0, "Klucz biblioteki", "key", readonly=True, colspan=3)
        self._entry(meta_frame, 1, 0, "Nazwa obiektu", "name")
        self._entry(meta_frame, 1, 2, "Kategoria", "category")
        self._entry(meta_frame, 2, 0, "Podkategoria", "subcategory")
        self._entry(meta_frame, 2, 2, "Tagi (,) ", "tags")
        # W1745K: styl i motyw są normalną częścią definicji, więc także preset
        # USER może należeć do np. CYBER / CYBER HEX i korzystać z filtrów biblioteki.
        self._entry(meta_frame, 3, 0, "Styl", "style_family")
        self._entry(meta_frame, 3, 2, "Motyw", "design_theme")
        self._entry(meta_frame, 4, 0, "Zalecane ściany (,) ", "walls", colspan=3)
        ttk.Label(meta_frame, text="Opis").grid(row=5, column=0, sticky="nw", padx=3, pady=3)
        self.note = tk.Text(meta_frame, height=3, wrap="word")
        self.note.grid(row=5, column=1, columnspan=3, sticky="ew", padx=3, pady=3)
        self.note.bind("<<Modified>>", self._note_modified)

        self.notebook = ttk.Notebook(form_host)
        self.notebook.grid(row=1, column=0, sticky="nsew")
        self.single_tab = ttk.Frame(self.notebook, padding=8)
        self.compound_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.single_tab, text="Preset pojedynczy")
        self.notebook.add(self.compound_tab, text="Preset złożony")
        self._build_single_tab()
        self._build_compound_tab()

        # Graphical compound-preset designer.
        pframe = ttk.LabelFrame(preview_host, text="Graficzny projektant presetu 2D", padding=6)
        pframe.grid(row=0, column=0, sticky="nsew")
        # W1745H: drugi pasek zawiera operacje precyzyjne, dlatego Canvas
        # zajmuje teraz wiersz 2 i nadal dostaje całą wolną wysokość.
        pframe.rowconfigure(2, weight=1); pframe.columnconfigure(0, weight=1)

        drawbar = ttk.Frame(pframe)
        drawbar.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        self.draw_tool = tk.StringVar(value="select")
        tool_specs = [
            ("Wskaźnik", "select"), ("Prostokąt", "rect"), ("Kwadrat", "square"),
            ("Zaokrąglony", "rounded"), ("Elipsa", "oval"), ("Okrąg", "circle"),
            ("Szczelina", "slot"), ("Romb", "diamond"), ("Sześciokąt", "hexagon"),
        ]
        for label, value in tool_specs:
            ttk.Radiobutton(drawbar, text=label, value=value, variable=self.draw_tool,
                            command=self._tool_changed, style="Toolbutton").pack(side="left", padx=(0, 2))
        ttk.Separator(drawbar, orient="vertical").pack(side="left", fill="y", padx=5)
        ttk.Label(drawbar, text="Snap:").pack(side="left")
        self.designer_snap = tk.StringVar(value="0.5")
        snap_box = ttk.Combobox(drawbar, textvariable=self.designer_snap, width=5, state="readonly",
                                values=("0", "0.1", "0.25", "0.5", "1", "2", "5"))
        snap_box.pack(side="left", padx=(2, 5)); snap_box.bind("<<ComboboxSelected>>", lambda _e: self.draw_preview())
        ttk.Label(drawbar, text="Zoom:").pack(side="left")
        self.designer_zoom = tk.StringVar(value="8")
        zoom_box = ttk.Combobox(drawbar, textvariable=self.designer_zoom, width=4, state="readonly",
                                values=("2", "4", "6", "8", "10", "12", "16", "20"))
        zoom_box.pack(side="left", padx=(2, 4)); zoom_box.bind("<<ComboboxSelected>>", lambda _e: self.draw_preview())
        ttk.Button(drawbar, text="Dopasuj", command=self.fit_designer_view).pack(side="left", padx=(0, 4))
        self.designer_grid = tk.BooleanVar(value=True)
        ttk.Checkbutton(drawbar, text="Siatka", variable=self.designer_grid, command=self.draw_preview).pack(side="left")
        ttk.Button(drawbar, text="Biblioteka / pliki", command=self.toggle_file_ops).pack(side="right", padx=(6,0))

        # W1745H: precyzyjne operacje dla wielokrotnego zaznaczenia.  Nazwy A/B
        # są zgodne z osiami używanymi przez projektant presetów.
        precision = ttk.Frame(pframe)
        precision.grid(row=1, column=0, sticky="ew", pady=(0, 5))
        # Dwa krótkie rzędy nie wypychają przycisków poza panel nawet przy
        # mniejszej szerokości okna projektanta.
        prow_a=ttk.Frame(precision); prow_a.pack(fill="x", pady=(0,2))
        ttk.Label(prow_a, text="Zaznaczenie:").pack(side="left", padx=(0,4))
        ttk.Button(prow_a, text="Wszystkie", command=self.select_all_children).pack(side="left", padx=(0,7))
        ttk.Label(prow_a, text="Oś A:").pack(side="left", padx=(0,3))
        for text,mode in (("Lewo A","left"),("Środek A","hcenter"),("Prawo A","right")):
            ttk.Button(prow_a,text=text,command=lambda m=mode:self.align_selected_children(m)).pack(side="left",padx=(0,2))
        ttk.Button(prow_a,text="Rozłóż A",command=lambda:self.distribute_selected_children("a")).pack(side="left",padx=(5,0))

        prow_b=ttk.Frame(precision); prow_b.pack(fill="x")
        ttk.Label(prow_b, text="Oś B:").pack(side="left", padx=(0,3))
        for text,mode in (("Dół B","bottom"),("Środek B","vcenter"),("Góra B","top")):
            ttk.Button(prow_b,text=text,command=lambda m=mode:self.align_selected_children(m)).pack(side="left",padx=(0,2))
        ttk.Button(prow_b,text="Rozłóż B",command=lambda:self.distribute_selected_children("b")).pack(side="left",padx=(5,0))

        self.preview = tk.Canvas(pframe, background="white", highlightthickness=1, highlightbackground="#aaaaaa", takefocus=True)
        self.preview.grid(row=2, column=0, sticky="nsew")
        self.preview.bind("<Configure>", lambda _e: self.draw_preview())
        self.preview.bind("<ButtonPress-1>", self._preview_press)
        self.preview.bind("<B1-Motion>", self._preview_drag)
        self.preview.bind("<ButtonRelease-1>", self._preview_release)
        self.preview.bind("<Button-3>", self._preview_context)
        self.preview.bind("<KeyPress>", self._preview_key)
        self.preview.bind("<Escape>", self._preview_escape)
        self.preview.bind("<Delete>", lambda _e: (self.delete_child(), "break")[1])
        self.preview.bind("<Control-d>", lambda _e: (self.duplicate_child(), "break")[1])
        ttk.Label(pframe, text="W1745H: Ctrl/Shift+klik = wiele figur. Przeciągnięcie jednej z zaznaczonych przesuwa cały zestaw. Strzałki, Delete i Ctrl+D działają na całym zaznaczeniu; dostępne jest też wyrównanie i równy rozkład A/B.",
                  foreground="#555555", wraplength=760).grid(row=3, column=0, sticky="ew", pady=(4, 0))

        op = ttk.LabelFrame(preview_host, text="Biblioteka / pliki", padding=6)
        op.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.file_ops_frame = op
        self.file_ops_visible = False
        for i in range(2): op.columnconfigure(i, weight=1)
        self.save_button = ttk.Button(op, text="Zapisz", command=self.save_current)
        self.save_button.grid(row=0, column=0, sticky="ew", padx=(0, 2), pady=2)
        ttk.Button(op, text="Zapisz jako...", command=self.save_as_user).grid(row=0, column=1, sticky="ew", padx=(2, 0), pady=2)
        self.restore_button = ttk.Button(op, text="Przywróć źródłowy", command=self.restore_source)
        self.restore_button.grid(row=1, column=0, sticky="ew", padx=(0, 2), pady=2)
        self.delete_button = ttk.Button(op, text="Usuń USER", command=self.delete_user).grid(row=1, column=1, sticky="ew", padx=(2, 0), pady=2)
        ttk.Separator(op).grid(row=2, column=0, columnspan=2, sticky="ew", pady=5)
        ttk.Button(op, text="Eksportuj wybrany .clpreset", command=self.export_selected).grid(row=3, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(op, text="Eksportuj USER + nadpisania", command=lambda: self.export_library("custom")).grid(row=4, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(op, text="Eksportuj CAŁĄ bibliotekę", command=lambda: self.export_library("full")).grid(row=5, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(op, text="Importuj preset / bibliotekę", command=self.import_library).grid(row=6, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Separator(op).grid(row=7, column=0, columnspan=2, sticky="ew", pady=5)
        ttk.Button(op, text="Dodaj wybrany preset do projektu", command=self.add_current_to_project).grid(row=8, column=0, columnspan=2, sticky="ew", pady=2)
        op.grid_remove()  # W1745F: projektant graficzny dostaje maksymalną wysokość; panel można rozwinąć przyciskiem.

        bottom = ttk.Frame(editor)
        bottom.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(bottom, text="Cofnij edycję", command=self.undo).pack(side="left")
        ttk.Button(bottom, text="Ponów", command=self.redo).pack(side="left", padx=4)
        ttk.Button(bottom, text="Zamknij", command=self.close).pack(side="right")
        win.bind("<Control-s>", lambda _e: self.save_current())
        win.bind("<Control-S>", lambda _e: self.save_current())
        win.bind("<Control-z>", lambda _e: self.undo())
        win.bind("<Control-y>", lambda _e: self.redo())

    def toggle_file_ops(self):
        frame=getattr(self,"file_ops_frame",None)
        if frame is None:return
        self.file_ops_visible=not bool(getattr(self,"file_ops_visible",False))
        if self.file_ops_visible:frame.grid()
        else:frame.grid_remove()
        try:self.win.after_idle(self.draw_preview)
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _entry(self, parent, row, col, label, key, *, readonly=False, colspan=1):
        ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=3, pady=3)
        var = tk.StringVar()
        ent = ttk.Entry(parent, textvariable=var, state=("readonly" if readonly else "normal"))
        ent.grid(row=row, column=col + 1, columnspan=colspan, sticky="ew", padx=3, pady=3)
        self.meta[key] = var
        if not readonly:
            var.trace_add("write", lambda *_: self._mark_dirty())
        return ent

    def _build_single_tab(self):
        t = self.single_tab
        t.columnconfigure(1, weight=1)
        self.single = {}
        labels = (("type", "Typ", 0), ("w", "Szerokość W", 1), ("h", "Wysokość H", 2), ("radius", "Promień R", 3))
        for key, label, row in labels:
            ttk.Label(t, text=label).grid(row=row, column=0, sticky="w", padx=3, pady=4)
            var = tk.StringVar()
            if key == "type":
                widget = ttk.Combobox(t, textvariable=var, values=self.all_shapes, state="readonly")
                widget.bind("<<ComboboxSelected>>", lambda _e: (self._mark_dirty(), self.draw_preview()))
            else:
                widget = ttk.Entry(t, textvariable=var)
                var.trace_add("write", lambda *_: (self._mark_dirty(), self.draw_preview()))
            widget.grid(row=row, column=1, sticky="ew", padx=3, pady=4)
            self.single[key] = var
        ttk.Label(t, text="Wartości są zapisywane bez pozycji ściany; instancja otrzymuje pozycję dopiero po wstawieniu.",
                  wraplength=520, foreground="#555555").grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def _build_compound_tab(self):
        t = self.compound_tab
        t.columnconfigure(0, weight=1); t.rowconfigure(1, weight=1)
        top = ttk.Frame(t); top.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        self.grouped_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Po wstawieniu zachowaj jako grupę", variable=self.grouped_var,
                        command=self._compound_meta_changed).pack(side="left")
        ttk.Label(top, text="Punkt bazowy:").pack(side="left", padx=(14, 3))
        self.anchor_x = tk.StringVar(value="0"); self.anchor_y = tk.StringVar(value="0")
        for var, label in ((self.anchor_x, "A"), (self.anchor_y, "B")):
            ttk.Label(top, text=label).pack(side="left")
            ttk.Entry(top, textvariable=var, width=7).pack(side="left", padx=(2, 5))
            var.trace_add("write", lambda *_: self._compound_meta_changed())
        ttk.Button(top, text="Wycentruj elementy do 0,0", command=self.center_children).pack(side="right")

        mid = ttk.Panedwindow(t, orient="vertical"); mid.grid(row=1, column=0, sticky="nsew")
        list_frame = ttk.Frame(mid); edit_frame = ttk.LabelFrame(mid, text="Element", padding=6)
        mid.add(list_frame, weight=3); mid.add(edit_frame, weight=2)
        list_frame.columnconfigure(0, weight=1); list_frame.rowconfigure(0, weight=1)
        cols = ("i", "name", "type", "x", "y", "w", "h", "rot", "role")
        # W1745H: rozszerzone zaznaczenie współdzieli stan z Canvasem projektanta.
        self.child_tree = ttk.Treeview(list_frame, columns=cols, show="headings", selectmode="extended", height=9)
        headings = {"i":"#", "name":"Nazwa", "type":"Typ", "x":"A/X", "y":"B/Y", "w":"W", "h":"H", "rot":"Kąt°", "role":"Rola"}
        widths = {"i":35,"name":145,"type":75,"x":62,"y":62,"w":60,"h":60,"rot":58,"role":125}
        for c in cols:
            self.child_tree.heading(c, text=headings[c]); self.child_tree.column(c, width=widths[c], stretch=(c in ("name","role")))
        self.child_tree.grid(row=0, column=0, sticky="nsew")
        sc = ttk.Scrollbar(list_frame, orient="vertical", command=self.child_tree.yview); sc.grid(row=0, column=1, sticky="ns"); self.child_tree.configure(yscrollcommand=sc.set)
        self.child_tree.bind("<<TreeviewSelect>>", self._load_selected_child)
        actions = ttk.Frame(list_frame); actions.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        for text, cmd in (("Dodaj", self.add_child), ("Duplikuj", self.duplicate_child), ("Usuń", self.delete_child), ("↑", lambda:self.move_child(-1)), ("↓", lambda:self.move_child(1))):
            ttk.Button(actions, text=text, command=cmd).pack(side="left", padx=(0,3))

        edit_frame.columnconfigure(1, weight=1); edit_frame.columnconfigure(3, weight=1)
        self.child_vars = {}
        specs = [
            ("name","Nazwa",0,0),("type","Typ",0,2),("x","A / X",1,0),("y","B / Y",1,2),
            ("z","Z dodatkowe",2,0),("w","W",2,2),("h","H",3,0),("radius","R",3,2),
            ("rotate","Kąt [°]",4,0),("role","Rola",4,2),
            ("feature_mode","Tryb",5,0),("depth","Głębokość",5,2),
            ("wall_mode","Strona",6,0),
        ]
        for key,label,row,col in specs:
            ttk.Label(edit_frame,text=label).grid(row=row,column=col,sticky="w",padx=3,pady=2)
            var=tk.StringVar(); self.child_vars[key]=var
            if key=="type":
                w=ttk.Combobox(edit_frame,textvariable=var,values=self.all_shapes,state="readonly")
            elif key=="feature_mode":
                w=ttk.Combobox(edit_frame,textvariable=var,values=("cut","recess","raised"),state="readonly")
            elif key=="wall_mode":
                w=ttk.Combobox(edit_frame,textvariable=var,values=("","inside"),state="readonly")
            else:
                w=ttk.Entry(edit_frame,textvariable=var)
            w.grid(row=row,column=col+1,sticky="ew",padx=3,pady=2)
        ttk.Button(edit_frame, text="Zastosuj pola do elementu", command=self.commit_child_fields).grid(row=7,column=0,columnspan=4,sticky="ew",pady=(6,0))

    # ---------------------------------------------------------- catalog/source
    def _current_app_preset(self):
        try:
            return str(self.app.hole_preset.get() or "")
        except Exception:
            return ""

    def _effective(self):
        return self.app.get_hole_presets()

    def source_kind(self, key: str) -> str:
        custom = getattr(self.app, "custom_hole_presets", {}) or {}
        item = custom.get(key)
        if isinstance(item, Mapping) and item.get("_library_override"):
            return "Nadpisane"
        if isinstance(item, Mapping) and item.get("_plugin_path"):
            return "Plugin"
        if key.startswith("USER: "):
            return "USER"
        try:
            if self.builtin is not None and key in self.builtin:
                return "Fabryczne"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # Część paczek fabrycznych jest ładowana dynamicznie z presets/builtin
        # i nie występuje w historycznym słowniku HOLE_PRESETS przekazanym do UI.
        # Jeśli klucz istnieje w efektywnej bibliotece, ale nie jest lokalnym USER
        # ani pluginem, traktujemy go jak źródło fabryczne, aby Zapisz tworzył
        # odwracalne nadpisanie zamiast przypadkowo zamieniać go w USER.
        try:
            if key in self._effective() and key not in custom:
                return "Fabryczne"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "USER"

    def refresh_catalog(self, *, select_key="", guard=True):
        if guard and self.dirty and select_key != self.current_key:
            if not self._confirm_discard():
                return
        wanted = str(select_key or self.current_key or "")
        q = self.search_var.get().strip().casefold() if hasattr(self, "search_var") else ""
        sf = self.source_filter.get() if hasattr(self, "source_filter") else "Wszystkie"
        tf = self.type_filter.get() if hasattr(self, "type_filter") else "Wszystkie"
        self.catalog.delete(*self.catalog.get_children())
        chosen = None
        names = sorted(list(self._effective().keys()), key=lambda x: str(x).casefold())
        for n, key in enumerate(names):
            try: definition = self._effective().get(key) or {}
            except Exception: continue
            ptype = "Złożony" if str(definition.get("type", "")) == "compound" else "Prosty"
            source = self.source_kind(key)
            if sf != "Wszystkie" and source != sf: continue
            if tf == "Pojedyncze" and ptype != "Prosty": continue
            if tf == "Złożone" and ptype != "Złożony": continue
            hay = f"{key} {definition.get('name','')} {definition.get('category','')} {definition.get('subcategory','')} {definition.get('style_family','')} {definition.get('design_theme','')} {' '.join(str(x) for x in (definition.get('tags',[]) or []))} {definition.get('note','')}".casefold()
            if q and q not in hay: continue
            iid = f"p{n}"
            self.catalog.insert("", "end", iid=iid, values=(key, ptype, source))
            if key == wanted: chosen = iid
        if chosen:
            self.catalog.selection_set(chosen); self.catalog.focus(chosen); self.catalog.see(chosen)
            if wanted != self.current_key:
                self.load_key(wanted)
        elif self.catalog.get_children():
            iid=self.catalog.get_children()[0]; self.catalog.selection_set(iid); self.catalog.focus(iid)
            key=str(self.catalog.item(iid,"values")[0]); self.load_key(key)
        else:
            self.current_key=""; self.status_var.set("Brak presetów spełniających filtr.")

    def _on_catalog_select(self, _event=None):
        sel=self.catalog.selection()
        if not sel: return
        key=str(self.catalog.item(sel[0],"values")[0])
        if key==self.current_key: return
        if self.dirty and not self._confirm_discard():
            # restore selection
            for iid in self.catalog.get_children():
                if str(self.catalog.item(iid,"values")[0]) == self.current_key:
                    self.catalog.selection_set(iid); self.catalog.focus(iid); return
        self.load_key(key)

    def load_key(self, key: str):
        self.project_instance_context = None
        definition = self._effective().get(key)
        if not isinstance(definition, Mapping): return
        self._loading=True
        self.current_key=str(key)
        self.working=clean_definition(definition)
        self.children=deepcopy(self.working.get("children", [])) if str(self.working.get("type",""))=="compound" else []
        self._undo=[]; self._redo=[]
        try:
            self.meta["key"].set(self.current_key)
            self.meta["name"].set(str(self.working.get("name", self.current_key.replace("USER: ","",1))))
            self.meta["category"].set(str(self.working.get("category", "")))
            self.meta["subcategory"].set(str(self.working.get("subcategory", "")))
            self.meta["style_family"].set(str(self.working.get("style_family", "")))
            self.meta["design_theme"].set(str(self.working.get("design_theme", "")))
            self.meta["tags"].set(", ".join(str(x) for x in (self.working.get("tags",[]) or [])))
            self.meta["walls"].set(", ".join(str(x) for x in (self.working.get("recommended_walls",[]) or [])))
            self.note.delete("1.0","end"); self.note.insert("1.0",str(self.working.get("note",""))); self.note.edit_modified(False)
            if self.is_compound:
                self.grouped_var.set(bool(self.working.get("grouped",True)))
                self.anchor_x.set(str(self.working.get("anchor_x",0) or 0)); self.anchor_y.set(str(self.working.get("anchor_y",0) or 0))
                self.notebook.select(self.compound_tab); self.refresh_children(select=0)
            else:
                self.single["type"].set(str(self.working.get("type","rect")))
                self.single["w"].set(str(self.working.get("w",10)))
                self.single["h"].set(str(self.working.get("h",5)))
                self.single["radius"].set(str(self.working.get("radius",0)))
                self.notebook.select(self.single_tab); self.child_tree.delete(*self.child_tree.get_children())
        finally:
            self._loading=False
        self.dirty=False
        if hasattr(self, "draw_tool"): self.draw_tool.set("select")
        self._update_status(); self.draw_preview(); self._update_buttons()

    @property
    def is_compound(self):
        return str(self.working.get("type", "")) == "compound"

    def _update_status(self):
        count=len(self.children) if self.is_compound else 1
        mark=" • niezastosowane zmiany" if self.dirty else ""
        if self.project_instance_context is not None:
            ctx=self.project_instance_context
            src=str(ctx.get("source_key", "") or "bez definicji bibliotecznej")
            wall=str(ctx.get("wall", "") or "").upper()
            self.status_var.set(f"Instancja projektu  |  {src}  |  {wall}  |  elementów: {count}{mark}")
            return
        if not self.current_key:
            self.status_var.set("Nowy preset — zapisz jako USER."); return
        source=self.source_kind(self.current_key)
        self.status_var.set(f"{self.current_key}  |  {source}  |  elementów: {count}{mark}")

    def _update_buttons(self):
        source=self.source_kind(self.current_key) if self.current_key else ""
        restore = source == "Nadpisane"
        try: self.restore_button.configure(state=("normal" if restore else "disabled"))
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        project_mode = self.project_instance_context is not None
        try: self.project_apply_button.configure(state=("normal" if project_mode else "disabled"))
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try: self.project_save_as_button.configure(state=("normal" if project_mode else "disabled"))
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            source_key=str((self.project_instance_context or {}).get("source_key", "") or "")
            self.project_update_library_button.configure(state=("normal" if project_mode and source_key else "disabled"))
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # -------------------------------------------------------------- model edits
    def _mark_dirty(self):
        if self._loading: return
        self.dirty=True; self._update_status()

    def _note_modified(self, _event=None):
        if self._loading:
            self.note.edit_modified(False); return
        if self.note.edit_modified():
            self._mark_dirty(); self.note.edit_modified(False)

    def _compound_meta_changed(self):
        if self._loading: return
        self._mark_dirty(); self.draw_preview()

    def _parse_float(self, value, label, *, positive=False):
        try: number=float(str(value).replace(",","."))
        except Exception: raise ValueError(f"{label}: wpisz liczbę.")
        if positive and number <= 0: raise ValueError(f"{label}: wartość musi być > 0.")
        return number

    def collect_definition(self) -> dict[str, Any]:
        d=clean_definition(self.working)
        d["name"]=self.meta["name"].get().strip() or self.current_key.replace("USER: ","",1) or "Preset"
        d["category"]=self.meta["category"].get().strip() or ("Użytkownika" if self.current_key.startswith("USER: ") else str(d.get("category","Inne") or "Inne"))
        d["subcategory"]=self.meta["subcategory"].get().strip() or "Pozostałe"
        style_family=self.meta["style_family"].get().strip()
        design_theme=self.meta["design_theme"].get().strip()
        if style_family: d["style_family"]=style_family
        else: d.pop("style_family",None)
        if design_theme: d["design_theme"]=design_theme
        else: d.pop("design_theme",None)
        d["tags"]=[x.strip() for x in self.meta["tags"].get().split(",") if x.strip()]
        d["recommended_walls"]=[x.strip().lower() for x in self.meta["walls"].get().split(",") if x.strip()]
        d["note"]=self.note.get("1.0","end").strip()
        if self.is_compound:
            self.commit_child_fields(silent=True)
            d["type"]="compound"; d["grouped"]=bool(self.grouped_var.get()); d["children"]=deepcopy(self.children)
            d["anchor_x"]=self._parse_float(self.anchor_x.get() or "0","Punkt bazowy A")
            d["anchor_y"]=self._parse_float(self.anchor_y.get() or "0","Punkt bazowy B")
            # Bounding dimensions are metadata used by library cards and fit checks.
            if self.children:
                bounds=[self._child_bounds(c) for c in self.children]
                minx=min(b[0] for b in bounds); miny=min(b[1] for b in bounds)
                maxx=max(b[2] for b in bounds); maxy=max(b[3] for b in bounds)
                d["w"]=max(0.001,maxx-minx); d["h"]=max(0.001,maxy-miny)
        else:
            shape=self.single["type"].get() or "rect"
            if self.all_shapes and shape not in self.all_shapes: raise ValueError("Nieobsługiwany typ kształtu.")
            w=self._parse_float(self.single["w"].get(),"W",positive=True); h=self._parse_float(self.single["h"].get(),"H",positive=True)
            r=self._parse_float(self.single["radius"].get() or "0","R")
            if r < 0: raise ValueError("Promień nie może być ujemny.")
            if shape in ("rounded","db9") and corner_radius_exceeds_limit(r,w,h):
                raise ValueError("Promień nie może być większy niż połowa mniejszego wymiaru.")
            d.update(type=shape,w=w,h=h,radius=r)
            d.pop("children",None); d.pop("grouped",None); d.pop("anchor_x",None); d.pop("anchor_y",None)
        errors=validate_definition(self.current_key or "USER: nowy",d,allowed_shapes=self.all_shapes)
        if errors: raise ValueError("\n".join(errors[:8]))
        return d

    def _snapshot(self):
        try: state=self.collect_definition()
        except Exception: state=clean_definition(self.working); state["children"]=deepcopy(self.children)
        self._undo.append(deepcopy(state)); self._undo=self._undo[-40:]; self._redo.clear()

    def undo(self):
        if not self._undo: return
        try: current=self.collect_definition()
        except Exception: current=clean_definition(self.working)
        self._redo.append(deepcopy(current)); state=self._undo.pop(); self._load_working_state(state)

    def redo(self):
        if not self._redo: return
        try: current=self.collect_definition()
        except Exception: current=clean_definition(self.working)
        self._undo.append(deepcopy(current)); state=self._redo.pop(); self._load_working_state(state)

    def _load_working_state(self,state):
        key=self.current_key or "USER: nowy"
        self.working=clean_definition(state); self.children=deepcopy(self.working.get("children",[]))
        self._loading=True
        try:
            self.meta["name"].set(str(self.working.get("name","Preset"))); self.meta["category"].set(str(self.working.get("category",""))); self.meta["subcategory"].set(str(self.working.get("subcategory","")))
            self.meta["style_family"].set(str(self.working.get("style_family",""))); self.meta["design_theme"].set(str(self.working.get("design_theme","")))
            self.meta["tags"].set(", ".join(self.working.get("tags",[]) or [])); self.meta["walls"].set(", ".join(self.working.get("recommended_walls",[]) or []))
            self.note.delete("1.0","end"); self.note.insert("1.0",str(self.working.get("note",""))); self.note.edit_modified(False)
            if str(self.working.get("type",""))=="compound":
                self.notebook.select(self.compound_tab); self.grouped_var.set(bool(self.working.get("grouped",True))); self.anchor_x.set(str(self.working.get("anchor_x",0))); self.anchor_y.set(str(self.working.get("anchor_y",0))); self.refresh_children(select=0)
            else:
                self.notebook.select(self.single_tab)
                for k in ("type","w","h","radius"): self.single[k].set(str(self.working.get(k,{"type":"rect","w":10,"h":5,"radius":0}[k])))
        finally: self._loading=False
        self.current_key=key if self.current_key else ""; self.dirty=True; self._update_status(); self.draw_preview()

    # -------------------------------------------------------------- children
    def refresh_children(self, select=None, *, focus=None):
        """Odśwież listę elementów bez niepotrzebnego gubienia wielozaznaczenia."""
        previous = self._selected_child_indices() if hasattr(self, "child_tree") else []
        self.child_tree.delete(*self.child_tree.get_children())
        for i,c in enumerate(self.children):
            self.child_tree.insert("","end",iid=str(i),values=(i+1,c.get("name","element"),c.get("type","rect"),self._fmt(c.get("x",0)),self._fmt(c.get("y",0)),self._fmt(c.get("w",1)),self._fmt(c.get("h",1)),self._fmt(c.get("rotate",0)),c.get("role","")))
        if self.children:
            if select is None:
                wanted = normalize_indices(self.children, previous)
            elif isinstance(select, (list, tuple, set)):
                wanted = normalize_indices(self.children, select)
            else:
                wanted = normalize_indices(self.children, [select])
            if not wanted:
                wanted = [0]
            focus_idx = int(focus) if focus is not None and int(focus) in wanted else wanted[0]
            self._set_child_selection(wanted, focus=focus_idx, load=True)
        else:
            self._clear_child_fields()
        self.draw_preview()

    @staticmethod
    def _child_bounds(item):
        """Zwróć obwiednię A/B elementu po uwzględnieniu jego obrotu."""
        x=float(item.get("x",0) or 0); y=float(item.get("y",0) or 0)
        w=max(.001,float(item.get("w",1) or 1)); h=max(.001,float(item.get("h",1) or 1))
        a=math.radians(float(item.get("rotate",item.get("rotation",0)) or 0))
        c=abs(math.cos(a)); sn=abs(math.sin(a))
        bw=w*c+h*sn; bh=w*sn+h*c
        return x-bw/2, y-bh/2, x+bw/2, y+bh/2

    @staticmethod
    def _fmt(v):
        try: return f"{float(v):g}"
        except Exception: return str(v)

    def _selected_child_indices(self):
        """Zwróć wszystkie zaznaczone elementy w kolejności geometrycznej listy."""
        if not hasattr(self, "child_tree"):
            return []
        return normalize_indices(self.children, self.child_tree.selection())

    def _selected_child_index(self):
        """Zwróć element główny: fokus Treeview, a dopiero potem pierwszy zaznaczony."""
        selected = self._selected_child_indices()
        if not selected:
            return None
        try:
            focused = int(self.child_tree.focus())
            if focused in selected:
                return focused
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return selected[0]

    def _set_child_selection(self, indices, *, focus=None, load=True):
        selected = normalize_indices(self.children, indices)
        try:
            current = self.child_tree.selection()
            if current:
                self.child_tree.selection_remove(current)
            if selected:
                ids = tuple(str(i) for i in selected)
                self.child_tree.selection_set(*ids)
                primary = int(focus) if focus is not None and int(focus) in selected else selected[0]
                self.child_tree.focus(str(primary))
                self.child_tree.see(str(primary))
            else:
                primary = None
        except Exception:
            primary = selected[0] if selected else None
        if load:
            if primary is None:
                self._clear_child_fields(); self.draw_preview()
            else:
                self._load_selected_child()
        return selected

    def _clear_child_fields(self):
        self._loading=True
        try:
            for v in self.child_vars.values(): v.set("")
        finally: self._loading=False

    def _load_selected_child(self,_event=None):
        idx=self._selected_child_index()
        if idx is None:
            self._clear_child_fields(); self.draw_preview(); return
        c=self.children[idx]; self._loading=True
        try:
            defaults={"name":"element","type":"rect","x":0,"y":0,"z":0,"w":5,"h":2,"radius":0,"rotate":0,"role":"","feature_mode":"cut","depth":1,"wall_mode":""}
            for k,v in self.child_vars.items(): v.set(str(c.get(k,defaults[k]) or ("" if defaults[k]=="" else defaults[k])))
        finally: self._loading=False
        self.preview.focus_set(); self.draw_preview()

    def commit_child_fields(self, *, silent=False):
        # Formularz edytuje element główny wielozaznaczenia. Operacje zbiorcze
        # są wykonywane paskiem precyzyjnym po prawej stronie.
        idx=self._selected_child_index()
        if idx is None: return True
        selected=self._selected_child_indices()
        try:
            c=deepcopy(self.children[idx]); shape=self.child_vars["type"].get() or "rect"
            if self.all_shapes and shape not in self.all_shapes: raise ValueError("Nieobsługiwany typ elementu.")
            c["name"]=self.child_vars["name"].get().strip() or f"Element {idx+1}"; c["type"]=shape
            for k,label,positive in (("x","A/X",False),("y","B/Y",False),("z","Z",False),("w","W",True),("h","H",True),("radius","R",False),("rotate","Kąt",False),("depth","Głębokość",False)):
                c[k]=self._parse_float(self.child_vars[k].get() or "0",label,positive=positive)
            c["rotate"]=((float(c.get("rotate",0))+180.0)%360.0)-180.0
            if abs(c["rotate"])<1e-9: c["rotate"]=0.0
            if c["radius"]<0: raise ValueError("R nie może być ujemne.")
            if shape in ("rounded","db9") and corner_radius_exceeds_limit(c["radius"],c["w"],c["h"]): raise ValueError("R elementu jest większe niż połowa mniejszego wymiaru.")
            c["role"]=self.child_vars["role"].get().strip(); c["feature_mode"]=self.child_vars["feature_mode"].get() or "cut"
            wm=self.child_vars["wall_mode"].get().strip()
            if wm: c["wall_mode"]=wm
            else: c.pop("wall_mode",None)
        except Exception as exc:
            if not silent: messagebox.showerror("Element presetu",str(exc),parent=self.win)
            return False
        if canonicalish(c)!=canonicalish(self.children[idx]):
            if not silent: self._snapshot()
            self.children[idx]=c; self.working["children"]=deepcopy(self.children); self._mark_dirty(); self.refresh_children(select=selected, focus=idx)
        return True

    def add_child(self):
        self._snapshot(); self.children.append({"name":f"Element {len(self.children)+1}","type":"rounded","x":0.0,"y":0.0,"z":0.0,"w":5.0,"h":2.0,"radius":1.0,"rotate":0.0,"feature_mode":"cut","depth":1.0,"role":""}); self.working["type"]="compound"; self.working["children"]=deepcopy(self.children); self._mark_dirty(); self.refresh_children(select=len(self.children)-1)

    def select_all_children(self):
        if not self.children:return
        self._set_child_selection(range(len(self.children)), focus=self._selected_child_index() or 0, load=True)

    def duplicate_child(self):
        selected=self._selected_child_indices()
        if not selected:return
        self._snapshot()
        # Kopie są dodawane razem, więc zachowują wzajemne położenie i od razu
        # mogą być przeciągnięte jako jeden zestaw.
        copies=[]
        for idx in selected:
            c=deepcopy(self.children[idx]); c["name"]=str(c.get("name","Element"))+" copy"; c["x"]=float(c.get("x",0))+2.0
            copies.append(c)
        insert_at=max(selected)+1
        for offset,c in enumerate(copies):
            self.children.insert(insert_at+offset,c)
        new_indices=list(range(insert_at,insert_at+len(copies)))
        self.working["children"]=deepcopy(self.children); self._mark_dirty(); self.refresh_children(select=new_indices, focus=new_indices[0])

    def delete_child(self):
        selected=self._selected_child_indices()
        if not selected:return
        self._snapshot()
        first=min(selected)
        for idx in reversed(selected):
            del self.children[idx]
        self.working["children"]=deepcopy(self.children); self._mark_dirty()
        next_idx=min(first,len(self.children)-1) if self.children else None
        self.refresh_children(select=next_idx)

    def move_child(self,direction):
        selected=self._selected_child_indices()
        if not selected:return
        direction=-1 if int(direction)<0 else 1
        chosen=set(selected)
        if direction<0:
            if min(chosen)==0:return
            order=range(1,len(self.children))
        else:
            if max(chosen)==len(self.children)-1:return
            order=range(len(self.children)-2,-1,-1)
        self._snapshot()
        for idx in order:
            nxt=idx+direction
            if idx in chosen and nxt not in chosen:
                self.children[idx],self.children[nxt]=self.children[nxt],self.children[idx]
                chosen.remove(idx);chosen.add(nxt)
        self.working["children"]=deepcopy(self.children); self._mark_dirty(); self.refresh_children(select=sorted(chosen), focus=min(chosen))

    def center_children(self):
        if not self.children:return
        self._snapshot(); bounds=[self._child_bounds(c) for c in self.children]; minx=min(b[0] for b in bounds); maxx=max(b[2] for b in bounds); miny=min(b[1] for b in bounds); maxy=max(b[3] for b in bounds)
        cx=(minx+maxx)/2; cy=(miny+maxy)/2
        for c in self.children: c["x"]=float(c.get("x",0))-cx; c["y"]=float(c.get("y",0))-cy
        self.working["children"]=deepcopy(self.children)
        self.anchor_x.set("0"); self.anchor_y.set("0"); self._mark_dirty(); self.refresh_children(select=range(len(self.children)), focus=0)

    def align_selected_children(self, mode):
        selected=self._selected_child_indices()
        if len(selected)<2:
            try:self.win.bell()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
        primary=self._selected_child_index()
        updated=align_children(self.children,selected,mode)
        if updated==self.children:return
        self._snapshot();self.children=updated;self.working["children"]=deepcopy(self.children);self._mark_dirty();self.refresh_children(select=selected,focus=primary)

    def distribute_selected_children(self, axis):
        selected=self._selected_child_indices()
        if len(selected)<3:
            try:self.win.bell()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
        primary=self._selected_child_index()
        updated=distribute_children(self.children,selected,axis)
        if updated==self.children:return
        self._snapshot();self.children=updated;self.working["children"]=deepcopy(self.children);self._mark_dirty();self.refresh_children(select=selected,focus=primary)

    # --------------------------------------------------------------- graphical preview / designer
    def _designer_scale_value(self):
        try:
            return max(0.5, min(40.0, float(str(self.designer_zoom.get()).replace(",", "."))))
        except Exception:
            return 8.0

    def _designer_snap_value(self):
        try:
            return max(0.0, min(20.0, float(str(self.designer_snap.get()).replace(",", "."))))
        except Exception:
            return 0.5

    def _canvas_to_local(self, px, py, *, snap=False):
        try:
            ox, oy, scale = self._preview_transform
        except Exception:
            cw=max(300,self.preview.winfo_width()); ch=max(260,self.preview.winfo_height())
            ox,oy,scale=cw/2,ch/2,self._designer_scale_value()
        x=(float(px)-ox)/scale; y=(oy-float(py))/scale
        if snap:
            step=self._designer_snap_value()
            x=snap_value(x,step); y=snap_value(y,step)
        return x,y

    def _local_to_canvas(self, x, y):
        ox,oy,scale=self._preview_transform
        return ox+float(x)*scale, oy-float(y)*scale

    def _tool_changed(self):
        self._draw_action=None; self._resize_action=None; self._drag=None
        self.preview.focus_set(); self.draw_preview()
        tool=str(self.draw_tool.get() or "select")
        if tool=="select": self.status_var.set(self.status_var.get().split("  |  narzędzie:")[0])
        else: self.status_var.set(self.status_var.get().split("  |  narzędzie:")[0] + f"  |  narzędzie: {DRAW_TOOL_LABELS.get(tool,tool)}")

    def fit_designer_view(self):
        if not self.is_compound or not self.children:
            self.designer_zoom.set("8"); self.draw_preview(); return
        cw=max(300,self.preview.winfo_width()); ch=max(260,self.preview.winfo_height()); margin=55
        bounds=[self._child_bounds(c) for c in self.children]
        minx=min(b[0] for b in bounds); miny=min(b[1] for b in bounds)
        maxx=max(b[2] for b in bounds); maxy=max(b[3] for b in bounds)
        spanx=max(4.0,max(abs(minx),abs(maxx))*2.0); spany=max(4.0,max(abs(miny),abs(maxy))*2.0)
        scale=max(1.0,min(30.0,(cw-2*margin)/spanx,(ch-2*margin)/spany))
        self.designer_zoom.set(f"{scale:.1f}"); self.draw_preview()

    def _draw_designer_grid(self, c, cw, ch, ox, oy, scale):
        if not bool(self.designer_grid.get()): return
        # Major 5 mm grid is always visible.  The selected snap grid is added
        # only when it is wide enough not to flood the Canvas.
        minor=self._designer_snap_value()
        steps=[]
        if minor>0 and minor*scale>=5: steps.append((minor,"#f1f1f1",1))
        if not steps or abs(minor-5.0)>1e-9: steps.append((5.0,"#e1e1e1",1))
        for step,color,width in steps:
            px=step*scale
            if px<=0: continue
            x=ox
            while x<cw: c.create_line(x,0,x,ch,fill=color,width=width,tags=("grid",)); x+=px
            x=ox-px
            while x>0: c.create_line(x,0,x,ch,fill=color,width=width,tags=("grid",)); x-=px
            y=oy
            while y<ch: c.create_line(0,y,cw,y,fill=color,width=width,tags=("grid",)); y+=px
            y=oy-px
            while y>0: c.create_line(0,y,cw,y,fill=color,width=width,tags=("grid",)); y-=px
        c.create_line(ox,0,ox,ch,fill="#a9a9a9",width=1)
        c.create_line(0,oy,cw,oy,fill="#a9a9a9",width=1)
        c.create_text(ox+6,8,anchor="nw",text="+B",fill="#666666",font=("Segoe UI",8,"bold"))
        c.create_text(cw-8,oy-6,anchor="se",text="+A",fill="#666666",font=("Segoe UI",8,"bold"))

    @staticmethod
    def _round_rect_points(x1,y1,x2,y2,r):
        r=max(0.0,min(float(r),abs(x2-x1)/2,abs(y2-y1)/2))
        return [x1+r,y1, x2-r,y1, x2,y1, x2,y1+r, x2,y2-r, x2,y2, x2-r,y2,
                x1+r,y2, x1,y2, x1,y2-r, x1,y1+r, x1,y1]

    @staticmethod
    def _rotate_canvas_points(points, cx, cy, angle_deg):
        a=math.radians(float(angle_deg or 0.0)); ca=math.cos(a); sa=math.sin(a)
        out=[]
        for px,py in points:
            dx=px-cx; dy=py-cy
            # Canvas Y rośnie w dół, dlatego znak sin jest odwrócony względem A/B.
            out.append((cx+dx*ca+dy*sa, cy-dx*sa+dy*ca))
        return out

    def _rounded_rect_outline(self,x1,y1,x2,y2,r,steps=5):
        r=max(0.0,min(float(r),abs(x2-x1)/2,abs(y2-y1)/2)); pts=[]
        if r<=.01:return [(x1,y1),(x2,y1),(x2,y2),(x1,y2)]
        for cx,cy,a0 in ((x2-r,y1+r,-90),(x2-r,y2-r,0),(x1+r,y2-r,90),(x1+r,y1+r,180)):
            for k in range(steps+1):
                a=math.radians(a0+90*k/steps);pts.append((cx+r*math.cos(a),cy+r*math.sin(a)))
        return pts

    def _draw_canvas_shape(self, c, item, x1,y1,x2,y2, *, selected=False, dashed=False, preview=False):
        shape=str(item.get("type","rect") or "rect")
        outline="#d66a00" if selected else ("#7c3fb2" if preview else "#0057b8")
        width=3 if selected else (2 if preview else 1); dash=(5,3) if dashed else None
        angle=float(item.get("rotate",item.get("rotation",0)) or 0.0)
        cx=(x1+x2)/2; cy=(y1+y2)/2
        if shape=="circle":
            c.create_oval(x1,y1,x2,y2,outline=outline,width=width,dash=dash);return
        if shape=="oval":
            pts=[]
            for k in range(36):
                a=2*math.pi*k/36;pts.append((cx+(x2-x1)/2*math.cos(a),cy+(y2-y1)/2*math.sin(a)))
        elif shape in ("rounded","slot"):
            rr=float(item.get("radius",0) or 0)
            if shape=="slot": rr=min(float(item.get("w",1)),float(item.get("h",1)))/2
            try: scale=self._preview_transform[2]
            except Exception: scale=1
            pts=self._rounded_rect_outline(x1,y1,x2,y2,rr*scale,6)
        elif shape=="diamond":
            pts=[(cx,y1),(x2,cy),(cx,y2),(x1,cy)]
        elif shape=="hexagon":
            hw=(x2-x1)/2;hh=(y2-y1)/2;pts=[(cx,y1),(x2,cy-hh*.5),(x2,cy+hh*.5),(cx,y2),(x1,cy+hh*.5),(x1,cy-hh*.5)]
        else:
            pts=[(x1,y1),(x2,y1),(x2,y2),(x1,y2)]
        if abs(angle)>1e-9:pts=self._rotate_canvas_points(pts,cx,cy,angle)
        flat=[v for pt in pts for v in pt]
        c.create_polygon(*flat,fill="",outline=outline,width=width,dash=dash)

    def _draw_selected_handles(self, x1,y1,x2,y2):
        self._preview_handles=[]
        for name,px,py in (("nw",x1,y1),("ne",x2,y1),("se",x2,y2),("sw",x1,y2)):
            self.preview.create_rectangle(px-4,py-4,px+4,py+4,fill="white",outline="#d66a00",width=2)
            self._preview_handles.append((name,px,py))

    def draw_preview(self):
        if not hasattr(self,"preview"):return
        c=self.preview; c.delete("all"); self._preview_child_boxes=[]; self._preview_handles=[]
        cw=max(300,c.winfo_width()); ch=max(260,c.winfo_height()); ox=cw/2; oy=ch/2
        scale=self._designer_scale_value(); self._preview_transform=(ox,oy,scale)
        self._draw_designer_grid(c,cw,ch,ox,oy,scale)
        if self.is_compound:
            selected_set=set(self._selected_child_indices())
            primary=self._selected_child_index()
            for i,item in enumerate(self.children):
                x=float(item.get("x",0)); y=float(item.get("y",0)); w=max(.01,float(item.get("w",1))); h=max(.01,float(item.get("h",1)))
                x1=ox+(x-w/2)*scale; x2=ox+(x+w/2)*scale; y1=oy-(y+h/2)*scale; y2=oy-(y-h/2)*scale
                self._draw_canvas_shape(c,item,x1,y1,x2,y2,selected=(i in selected_set))
                bx1,by1,bx2,by2=self._child_bounds(item); hx1=ox+bx1*scale; hx2=ox+bx2*scale; hy1=oy-by2*scale; hy2=oy-by1*scale
                c.create_text((x1+x2)/2,(y1+y2)/2,text=str(i+1),font=("Segoe UI",8,"bold"),fill="#333333")
                self._preview_child_boxes.append((i,hx1,hy1,hx2,hy2))
                # Uchwyty skalowania pozostają na obwiedni. Pozwala to bezpiecznie
                # zmieniać W/H także dla figury obróconej bez utraty jej kąta.
                if i==primary: self._draw_selected_handles(hx1,hy1,hx2,hy2)
            try:
                ax=float(str(self.anchor_x.get()).replace(",",".")); ay=float(str(self.anchor_y.get()).replace(",","."));
                px=ox+ax*scale; py=oy-ay*scale
                c.create_oval(px-5,py-5,px+5,py+5,fill="white",outline="#c00000",width=2)
                c.create_line(px-8,py,px+8,py,fill="#c00000");c.create_line(px,py-8,px,py+8,fill="#c00000")
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if not self.children:
                c.create_text(ox,oy-18,text="Pusty preset złożony",font=("Segoe UI",12,"bold"),fill="#777777")
                c.create_text(ox,oy+8,text="Wybierz figurę na pasku i narysuj ją myszą.",font=("Segoe UI",9),fill="#777777")
        else:
            try:w=max(.01,float(str(self.single["w"].get()).replace(",","."))); h=max(.01,float(str(self.single["h"].get()).replace(",",".")))
            except Exception:return
            x1=ox-w*scale/2;x2=ox+w*scale/2;y1=oy-h*scale/2;y2=oy+h*scale/2
            item={"type":self.single["type"].get(),"w":w,"h":h,"radius":float(str(self.single["radius"].get() or 0).replace(",",".")) if self.single["radius"].get() else 0}
            self._draw_canvas_shape(c,item,x1,y1,x2,y2)
            c.create_text(8,8,anchor="nw",text=f"{item['type']}  {w:g} × {h:g} mm",font=("Segoe UI",9,"bold"))

    def _draw_rubberband(self, event):
        if not self._draw_action:return
        tool,start=self._draw_action
        end=self._canvas_to_local(event.x,event.y,snap=True)
        try:box=drag_box(tool,start,end,snap=self._designer_snap_value())
        except Exception:return
        ox,oy,scale=self._preview_transform
        x1=ox+box["x0"]*scale;x2=ox+box["x1"]*scale;y1=oy-box["y1"]*scale;y2=oy-box["y0"]*scale
        shape={"type":{"square":"rect","circle":"circle","rect":"rect","rounded":"rounded","oval":"oval","slot":"slot","diamond":"diamond","hexagon":"hexagon"}.get(tool,"rect"),"w":box["w"],"h":box["h"],"radius":min(box["w"],box["h"])*.2}
        self._draw_canvas_shape(self.preview,shape,x1,y1,x2,y2,dashed=True,preview=True)
        self.preview.create_text((x1+x2)/2,y1-8,text=f"{box['w']:.1f} × {box['h']:.1f} mm",fill="#7c3fb2",font=("Segoe UI",8,"bold"))

    def _hit_resize_handle(self,event):
        for name,px,py in self._preview_handles:
            if abs(float(event.x)-px)<=7 and abs(float(event.y)-py)<=7:return name
        return None

    def _update_child_tree_row(self,idx):
        if idx is None or not (0<=idx<len(self.children)):return
        c=self.children[idx]
        if self.child_tree.exists(str(idx)):
            self.child_tree.item(str(idx),values=(idx+1,c.get("name","element"),c.get("type","rect"),self._fmt(c.get("x",0)),self._fmt(c.get("y",0)),self._fmt(c.get("w",1)),self._fmt(c.get("h",1)),self._fmt(c.get("rotate",0)),c.get("role","")))

    def _preview_context(self,event):
        if not self.is_compound:return
        hit=None
        for hidx,x1,y1,x2,y2 in reversed(self._preview_child_boxes):
            if x1-4<=event.x<=x2+4 and y1-4<=event.y<=y2+4:hit=hidx;break
        selected=self._selected_child_indices()
        if hit is not None and hit not in selected:
            selected=self._set_child_selection([hit],focus=hit,load=True)
        menu=tk.Menu(self.win,tearoff=False)
        if hit is not None:
            count=max(1,len(selected))
            menu.add_command(label=("Duplikuj zaznaczone" if count>1 else "Duplikuj figurę"),command=self.duplicate_child)
            menu.add_command(label=("Usuń zaznaczone" if count>1 else "Usuń figurę"),command=self.delete_child)
            if count>1:
                align_menu=tk.Menu(menu,tearoff=False)
                for label,mode in (("Lewo A","left"),("Środek A","hcenter"),("Prawo A","right"),("Dół B","bottom"),("Środek B","vcenter"),("Góra B","top")):
                    align_menu.add_command(label=label,command=lambda m=mode:self.align_selected_children(m))
                menu.add_cascade(label="Wyrównaj zaznaczone",menu=align_menu)
                if count>=3:
                    dist_menu=tk.Menu(menu,tearoff=False)
                    dist_menu.add_command(label="Równe odstępy A",command=lambda:self.distribute_selected_children("a"))
                    dist_menu.add_command(label="Równe odstępy B",command=lambda:self.distribute_selected_children("b"))
                    menu.add_cascade(label="Rozłóż zaznaczone",menu=dist_menu)
            menu.add_separator()
            menu.add_command(label="Ustaw punkt bazowy w środku figury głównej",command=self.set_anchor_to_selected_child)
        lx,ly=self._canvas_to_local(event.x,event.y,snap=True)
        menu.add_command(label=f"Ustaw punkt bazowy tutaj ({lx:g}, {ly:g})",command=lambda:self.set_anchor(lx,ly))
        if self.children:
            menu.add_command(label="Zaznacz wszystkie figury",command=self.select_all_children)
            menu.add_command(label="Wycentruj wszystkie figury do 0,0",command=self.center_children)
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
        return "break"

    def set_anchor(self,x,y):
        self._snapshot();self.anchor_x.set(self._fmt(x));self.anchor_y.set(self._fmt(y));self._mark_dirty();self.draw_preview()

    def set_anchor_to_selected_child(self):
        idx=self._selected_child_index()
        if idx is None:return
        c=self.children[idx];self.set_anchor(float(c.get("x",0)),float(c.get("y",0)))

    def _preview_press(self,event):
        if not self.is_compound:return
        self.preview.focus_set()
        tool=str(self.draw_tool.get() or "select")
        if tool!="select":
            self._draw_action=(tool,self._canvas_to_local(event.x,event.y,snap=True)); self._drag=None;self._resize_action=None
            self.draw_preview();self._draw_rubberband(event);return "break"

        handle=self._hit_resize_handle(event)
        primary=self._selected_child_index()
        if handle and primary is not None:
            selected=self._selected_child_indices()
            self._snapshot();self._resize_action=(primary,handle,deepcopy(self.children[primary]),selected);self._drag=None;return "break"

        hit=None
        for hidx,x1,y1,x2,y2 in reversed(self._preview_child_boxes):
            if x1-4<=event.x<=x2+4 and y1-4<=event.y<=y2+4:hit=hidx;break

        ctrl=bool(event.state & 0x4)
        shift=bool(event.state & 0x1)
        selected=self._selected_child_indices()
        if hit is None:
            if not (ctrl or shift):
                self._set_child_selection([],load=True)
            return "break"

        if ctrl:
            # Ctrl+klik przełącza pojedynczy element i nie rozpoczyna przeciągania.
            chosen=set(selected)
            if hit in chosen: chosen.remove(hit)
            else: chosen.add(hit)
            focus=hit if hit in chosen else (min(chosen) if chosen else None)
            self._set_child_selection(sorted(chosen),focus=focus,load=True)
            return "break"
        if shift:
            chosen=set(selected);chosen.add(hit)
            self._set_child_selection(sorted(chosen),focus=hit,load=True)
            return "break"

        # Klik na już zaznaczonej figurze zachowuje cały zestaw i umożliwia jego
        # sztywne przeciągnięcie. Klik poza zestawem rozpoczyna nowe zaznaczenie.
        if hit not in selected:
            selected=self._set_child_selection([hit],focus=hit,load=True)
        else:
            self.child_tree.focus(str(hit));self._load_selected_child();selected=self._selected_child_indices()
        self._snapshot()
        start=self._canvas_to_local(event.x,event.y,snap=False)
        bases={idx:(float(self.children[idx].get("x",0)),float(self.children[idx].get("y",0))) for idx in selected}
        bx,by=bases[hit]
        self._drag=(selected,start[0],start[1],hit,bx,by,bases)
        return "break"

    def _preview_drag(self,event):
        if self._draw_action:
            self.draw_preview();self._draw_rubberband(event);return "break"
        if self._resize_action:
            idx,handle,base,_selected=self._resize_action
            pointer=self._canvas_to_local(event.x,event.y,snap=False)
            try:new=resized_child_from_corner(base,handle,pointer,snap=self._designer_snap_value())
            except Exception:return "break"
            self.children[idx]=new;self.working["children"]=deepcopy(self.children);self._mark_dirty();self._update_child_tree_row(idx);self.draw_preview();return "break"
        if not self._drag:return
        selected,sx,sy,primary,bx,by,bases=self._drag;cx,cy=self._canvas_to_local(event.x,event.y,snap=False)
        target_x=bx+(cx-sx);target_y=by+(cy-sy);step=self._designer_snap_value()
        target_x=snap_value(target_x,step);target_y=snap_value(target_y,step)
        dx=target_x-bx;dy=target_y-by
        for idx in selected:
            base_x,base_y=bases[idx]
            self.children[idx]["x"]=base_x+dx;self.children[idx]["y"]=base_y+dy
            self._update_child_tree_row(idx)
        self.working["children"]=deepcopy(self.children);self._mark_dirty();self.draw_preview();return "break"

    def _preview_release(self,event):
        if self._draw_action:
            tool,start=self._draw_action;self._draw_action=None
            end=self._canvas_to_local(event.x,event.y,snap=True)
            try:
                child=make_drawn_child(tool,start,end,snap=self._designer_snap_value(),ordinal=len(self.children)+1)
                if self.all_shapes and child.get("type") not in self.all_shapes:raise ValueError(f"CaseLab nie obsługuje jeszcze figury: {child.get('type')}")
            except Exception as exc:
                self.draw_preview()
                if "zbyt mała" not in str(exc):messagebox.showerror("Rysowanie figury",str(exc),parent=self.win)
                return "break"
            self._snapshot();self.children.append(child);self.working["type"]="compound";self.working["children"]=deepcopy(self.children);self._mark_dirty();self.refresh_children(select=len(self.children)-1);return "break"
        if self._resize_action:
            idx,_,_,selected=self._resize_action;self._resize_action=None;self.refresh_children(select=selected,focus=idx);return "break"
        if self._drag:
            selected,_,_,primary,_,_,_=self._drag;self._drag=None;self.refresh_children(select=selected,focus=primary);return "break"

    def _preview_escape(self,_event=None):
        self._draw_action=None;self._resize_action=None;self._drag=None
        if hasattr(self,"draw_tool"):self.draw_tool.set("select")
        self.draw_preview();return "break"

    def _preview_key(self,event):
        if not self.is_compound:return
        if event.keysym=="Escape":return self._preview_escape(event)
        selected=self._selected_child_indices()
        if not selected:return
        if event.keysym=="Delete":self.delete_child();return "break"
        if event.state & 0x4 and str(event.keysym).lower()=="d":self.duplicate_child();return "break"
        step=self._designer_snap_value() or .5;dx=dy=0
        if event.keysym=="Left":dx=-step
        elif event.keysym=="Right":dx=step
        elif event.keysym=="Up":dy=step
        elif event.keysym=="Down":dy=-step
        else:return
        primary=self._selected_child_index()
        self._snapshot();self.children=move_selected_children(self.children,selected,dx,dy);self.working["children"]=deepcopy(self.children);self._mark_dirty();self.refresh_children(select=selected,focus=primary);return "break"

    # -------------------------------------------------------- project instance
    def load_project_instance(self, indices):
        """W1745G: otwórz rzeczywistą instancję z projektu w projektancie."""
        from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
        build_instance_definition = _domain_symbol("caselab_core.project_preset_instance_editor", "build_instance_definition")
        try:
            case_h=float(self.app.get_entry_float("case_h", 0.0))
            definition, context = build_instance_definition(
                self.app.holes, indices, library=self._effective(), case_h=case_h,
            )
        except Exception as exc:
            messagebox.showerror("Edytuj preset z projektu", str(exc), parent=self.win)
            return False
        self.project_instance_context=context
        self.current_key=str(context.get("source_key", "") or "")
        self._load_working_state(definition)
        self.meta["key"].set(self.current_key or "<instancja projektu>")
        self.dirty=False
        self._undo=[]; self._redo=[]
        self._update_status(); self._update_buttons(); self.fit_designer_view()
        try:self.win.title("Edytor instancji presetu — W1745O")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:self.app.write_log(f"W1745G: otwarto instancję presetu do edycji ({len(context.get('indices', []))} elem.).")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    def apply_to_project_instance(self):
        """Zastąp tylko bieżącą instancję projektu geometrią z projektanta."""
        if self.project_instance_context is None:
            return False
        from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
        apply_local_ab = _domain_symbol("caselab_core.preset_wall_copy", "apply_local_ab")
        fit_local_group_to_wall = _domain_symbol("caselab_core.preset_wall_copy", "fit_local_group_to_wall")
        item_to_local_ab = _domain_symbol("caselab_core.preset_wall_copy", "item_to_local_ab")
        from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
        prepare_instance_replacement = _domain_symbol("caselab_core.project_preset_instance_editor", "prepare_instance_replacement")
        replacement_collision_report = _domain_symbol("caselab_core.project_preset_instance_editor", "replacement_collision_report")
        try:
            definition=self.collect_definition()
            case_w=float(self.app.get_entry_float("case_w", 0.0))
            case_l=float(self.app.get_entry_float("case_l", 0.0))
            case_h=float(self.app.get_entry_float("case_h", 0.0))
            candidates=prepare_instance_replacement(definition,self.project_instance_context,case_h=case_h)
            wall=str(self.project_instance_context.get("wall", "") or "")
            local=[(h,*item_to_local_ab(h,wall,case_h=case_h)) for h in candidates]
            fitted=fit_local_group_to_wall(local,wall,case_w=case_w,case_l=case_l,case_h=case_h,edge_margin=0.0)
            if not fitted.get("ok",False):
                raise ValueError("Po zmianach preset nie mieści się na tej ścianie. Zmniejsz lub przesuń elementy w edytorze.")
            da=float(fitted.get("delta_a",0.0) or 0.0); db=float(fitted.get("delta_b",0.0) or 0.0)
            if abs(da)>1e-9 or abs(db)>1e-9:
                candidates=[apply_local_ab(h,wall,a,b,case_h=case_h) for h,a,b in fitted.get("items",[])]
            old_indices=sorted({int(i) for i in self.project_instance_context.get("indices",[]) if 0<=int(i)<len(self.app.holes)})
            existing=[dict(h) for i,h in enumerate(self.app.holes) if i not in set(old_indices)]
            conflict=replacement_collision_report(candidates,existing,wall,case_h=case_h)
            if not conflict.get("ok",True):
                rows=conflict.get("conflicts",[])[:5]
                detail="\n".join(f"• {r.get('candidate','element')} ↔ {r.get('existing','otwór')}" for r in rows)
                raise ValueError("Zmodyfikowany preset koliduje z istniejącymi wycięciami:\n"+detail)
        except Exception as exc:
            messagebox.showwarning("Nie zastosowano zmian instancji",str(exc),parent=self.win)
            return False

        self.app.push_undo_state("Preset: edycja instancji")
        # Fresh core IDs prevent stale preview references after add/delete/reorder.
        for item in candidates:
            item["_core_id"]=self.app.project_core.presets.new_core_hole_id()
        insert_at=min(old_indices) if old_indices else len(self.app.holes)
        # R4.4: pracujemy na lokalnym szkicu i publikujemy całą podmianę raz
        # przez ProjectController. UI nie mutuje już listy modelu bezpośrednio.
        holes_draft = list(self.app.holes)
        for i in reversed(old_indices):
            del holes_draft[i]
        for offset,item in enumerate(candidates):
            holes_draft.insert(insert_at+offset,item)
        self.app.project_controller.replace_model_collection(
            "holes", holes_draft, app=self.app, source="preset_editor:apply_project_instance"
        )
        new_indices=list(range(insert_at,insert_at+len(candidates)))
        self.project_instance_context["indices"]=new_indices
        self.project_instance_context["templates"]=[deepcopy(x) for x in candidates]
        self.project_instance_context["base_a"]=float(self.project_instance_context.get("base_a",0.0))+da
        self.project_instance_context["base_b"]=float(self.project_instance_context.get("base_b",0.0))+db
        try:
            self.app.preview_multi_selection=[{"kind":"hole","data":{"index":i}} for i in new_indices]
            self.app.preview_selected_element={"kind":"hole","data":{"index":new_indices[-1]}} if new_indices else None
            self.app.editing_hole_index=new_indices[-1] if new_indices else None
            if new_indices:
                self.app._remember_active_hole_identity(new_indices[-1])
                self.app.set_hole_fields(self.app.holes[new_indices[-1]])
            self.app.refresh_holes_tree(); self.app.sync_preview_multi_selection_to_trees(); self.app.draw_preview(); self.app.schedule_preview_update(); self.app.update_selected_preview_toolbar(); self.app.schedule_autosave()
        except Exception:
            try:self.app.refresh_holes_tree();self.app.draw_preview();self.app.schedule_preview_update()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.working=deepcopy(definition);self.children=deepcopy(definition.get("children",[]));self.dirty=False
        self._update_status();self._update_buttons()
        try:self.app.write_log(f"W1745G: zastosowano edycję tylko do instancji ({len(candidates)} elem.).")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    def update_library_from_project_instance(self):
        """Zapisz bieżącą geometrię instancji pod jej źródłowym kluczem biblioteki."""
        if self.project_instance_context is None:
            return False
        source_key=str(self.project_instance_context.get("source_key", "") or "")
        if not source_key:
            messagebox.showinfo("Aktualizuj bibliotekę","Ta instancja nie ma rozpoznanego presetu źródłowego. Użyj „Zapisz jako nowy preset”.",parent=self.win)
            return False
        self.current_key=source_key
        self.meta["key"].set(source_key)
        ok=self.save_current()
        if ok:
            self.project_instance_context["source_key"]=source_key
            self._update_status();self._update_buttons()
            try:self.app.write_log(f"W1745G: zaktualizowano definicję biblioteczną z instancji: {source_key}.")
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return bool(ok)

    # --------------------------------------------------------------- lifecycle
    def new_preset(self, compound: bool):
        if self.dirty and not self._confirm_discard():return
        self.current_key=""; self.working={"name":"Nowy preset","type":"compound" if compound else "rounded","category":"Użytkownika","subcategory":"Własne presety","style_family":"","design_theme":"","tags":[],"recommended_walls":[],"note":"","grouped":True}
        if compound:self.working["children"]=[]
        else:self.working.update(w=10.0,h=5.0,radius=1.0)
        self.children=deepcopy(self.working.get("children",[])); self.meta["key"].set("<nowy — Zapisz jako>"); self._load_working_state(self.working); self.current_key=""; self.dirty=True
        if compound and hasattr(self,"draw_tool"): self.draw_tool.set("rect")
        self._update_status();self._update_buttons();self.draw_preview()

    def _confirm_discard(self):
        ans=messagebox.askyesnocancel("Niezapisane zmiany","Preset ma niezapisane zmiany.\n\nTak — zapisz\nNie — odrzuć\nAnuluj — zostań w edytorze",parent=self.win)
        if ans is None:return False
        if ans:
            return bool(self.save_current())
        self.dirty=False;return True

    def close(self):
        if self.dirty and not self._confirm_discard():return
        try:self.app.save_child_window_geometry(self.win,"preset_library_editor_w1745e")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.win.destroy()

    # ------------------------------------------------------------- persistence
    def _sync_after_library_change(self, select_key):
        self.app.save_custom_hole_presets()
        self.app.refresh_hole_preset_list(keep_current=True)
        try:self.app.project_core.presets.presets=self.app.get_hole_presets();self.app.project_controller.core.presets.presets=self.app.get_hole_presets()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.refresh_catalog(select_key=select_key,guard=False)
        try:self.app.hole_preset.set(select_key)
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def save_current(self):
        if not self.current_key:
            return self.save_as_user()
        try:d=self.collect_definition()
        except Exception as exc:messagebox.showerror("Nie można zapisać presetu",str(exc),parent=self.win);return False
        key=self.current_key; source=self.source_kind(key); current=self._effective().get(key) or {}
        source_id=self.app.project_core.presets.definition_id(key,current)
        if source == "USER" and not bool(current.get("_plugin_path")):
            d["library_pack"]="USER"; d["preset_id"]=str(current.get("preset_id","") or source_id); d.pop("builtin_override",None); d.pop("override_source",None); self.app.custom_hole_presets[key]=d
        else:
            d["preset_id"]=str(current.get("preset_id","") or source_id); d["derived_from_preset_id"]=str(current.get("derived_from_preset_id","") or source_id); d["derived_from_preset_name"]=str(current.get("derived_from_preset_name","") or key); d["library_pack"]="Nadpisanie użytkownika"; d["builtin_override"]=True; d["override_source"]=source; d["_library_override"]=True; self.app.custom_hole_presets[key]=d
        try:self._sync_after_library_change(key)
        except Exception as exc:messagebox.showerror("Błąd zapisu biblioteki",str(exc),parent=self.win);return False
        self.dirty=False; self.working=clean_definition(self._effective().get(key) or d); self._update_status();self._update_buttons();self.app.write_log(f"W1745G: zapisano definicję biblioteczną {key} ({source}).");return True

    def _unique_user_key(self,base):
        name=str(base or "Preset").replace("USER: ","").strip() or "Preset"; key=f"USER: {name}"; n=2
        while key in self._effective():key=f"USER: {name} ({n})";n+=1
        return key

    def save_as_user(self):
        try:d=self.collect_definition()
        except Exception as exc:messagebox.showerror("Nie można zapisać presetu",str(exc),parent=self.win);return False
        initial=(self.meta["name"].get().strip() or self.current_key.replace("USER: ","",1) or "Mój preset")
        name=simpledialog.askstring("Zapisz jako","Nazwa nowego presetu USER:",initialvalue=initial,parent=self.win)
        if not name:return False
        key=self._unique_user_key(name); source_id=""; source_name=self.current_key
        if self.current_key:
            src=self._effective().get(self.current_key) or {}; source_id=self.app.project_core.presets.definition_id(self.current_key,src)
        d.pop("preset_id",None); d.pop("builtin_override",None); d.pop("override_source",None); d["library_pack"]="USER"; d["derived_from_preset_id"]=source_id; d["derived_from_preset_name"]=source_name; d["name"]=name.strip(); self.app.project_core.presets.ensure_definition_id(key,d); self.app.custom_hole_presets[key]=d
        try:self._sync_after_library_change(key)
        except Exception as exc:messagebox.showerror("Błąd zapisu biblioteki",str(exc),parent=self.win);return False
        self.current_key=key;self.dirty=False;self.load_key(key);self.app.write_log(f"W1745G: Zapisz jako -> {key}.");return True

    def restore_source(self):
        key=self.current_key
        current=getattr(self.app,"custom_hole_presets",{}).get(key)
        if not isinstance(current,Mapping) or not current.get("_library_override"):
            messagebox.showinfo("Przywróć","Ten preset nie ma lokalnego nadpisania.",parent=self.win);return
        if not messagebox.askyesno("Przywróć źródłowy",f"Usunąć lokalne nadpisanie:\n{key}\n\ni ponownie wczytać definicję źródłową?",parent=self.win):return
        del self.app.custom_hole_presets[key]
        try:
            self.app.save_custom_hole_presets();self.app.preset_plugin_manager.invalidate();self.app.load_custom_hole_presets();self.app.refresh_hole_preset_list(keep_current=True);self.refresh_catalog(select_key=key,guard=False);self.load_key(key)
        except Exception as exc:messagebox.showerror("Przywracanie presetu",str(exc),parent=self.win)

    def delete_user(self):
        key=self.current_key; item=getattr(self.app,"custom_hole_presets",{}).get(key)
        if not key.startswith("USER: ") or not isinstance(item,Mapping) or item.get("_plugin_path") or item.get("_library_override"):
            messagebox.showwarning("Usuń preset","Usuwać można lokalne presety USER. Dla nadpisania użyj „Przywróć źródłowy”.",parent=self.win);return
        if not messagebox.askyesno("Usuń preset",f"Trwale usunąć preset USER:\n{key}?",parent=self.win):return
        del self.app.custom_hole_presets[key];self.app.save_custom_hole_presets();self.current_key="";self.dirty=False;self.refresh_catalog(guard=False)

    # -------------------------------------------------------------- import/export
    def _source_tag(self,key):return self.source_kind(key).lower()
    def export_selected(self):
        key=self.current_key
        if not key:return
        try:d=self.collect_definition() if self.dirty else clean_definition(self._effective().get(key) or {})
        except Exception as exc:messagebox.showerror("Eksport",str(exc),parent=self.win);return
        path=filedialog.asksaveasfilename(parent=self.win,title="Eksportuj preset",defaultextension=".clpreset",initialfile=safe_filename(key.replace("USER: ",""))+".clpreset",filetypes=[("CaseLab preset","*.clpreset"),("JSON","*.json"),("Wszystkie","*.*")])
        if not path:return
        try:write_json_file(path,make_preset_document(key,d,source=self._source_tag(key)))
        except Exception as exc:messagebox.showerror("Eksport",str(exc),parent=self.win);return
        self.app.write_log(f"W1745G: eksport presetu {key} -> {path}")

    def export_library(self,scope):
        entries=[]
        if scope=="full": keys=list(self._effective().keys())
        else:
            keys=[k for k in self._effective().keys() if self.source_kind(k) in ("USER","Nadpisane")]
        for key in sorted(keys,key=lambda x:str(x).casefold()):
            try:d=clean_definition(self._effective().get(key) or {})
            except Exception:continue
            entries.append({"key":key,"source":self._source_tag(key),"definition":d})
        title="cała" if scope=="full" else "USER_nadpisania"; path=filedialog.asksaveasfilename(parent=self.win,title="Eksportuj bibliotekę presetów",defaultextension=".clpresetlib",initialfile=f"CaseLab_presety_{title}.clpresetlib",filetypes=[("CaseLab preset library","*.clpresetlib"),("JSON","*.json"),("Wszystkie","*.*")])
        if not path:return
        try:write_json_file(path,make_library_document(entries,library_name="CaseLab 3D",scope=scope))
        except Exception as exc:messagebox.showerror("Eksport biblioteki",str(exc),parent=self.win);return
        messagebox.showinfo("Eksport biblioteki",f"Zapisano {len(entries)} presetów.\n\n{path}",parent=self.win);self.app.write_log(f"W1745G: eksport biblioteki {scope}: {len(entries)} -> {path}")

    def _copy_import_key(self,key):return self._unique_user_key(str(key).replace("USER: ",""))
    def import_library(self):
        path=filedialog.askopenfilename(parent=self.win,title="Importuj preset lub bibliotekę",filetypes=[("CaseLab presety","*.clpreset *.clpresetlib *.json"),("Wszystkie","*.*")])
        if not path:return
        try:records=parse_import_document(load_json_file(path))
        except Exception as exc:messagebox.showerror("Import",str(exc),parent=self.win);return
        conflicts=[]
        for rec in records:
            key=rec["key"]
            if key in self._effective() and not definitions_equal(self._effective().get(key),rec["definition"]):conflicts.append(key)
        policy="overwrite"
        if conflicts:
            ans=messagebox.askyesnocancel("Konflikty importu",f"Znaleziono {len(conflicts)} konfliktów nazw/definicji.\n\nTak — NADPISZ lokalnie\nNie — zapisz konflikty jako kopie USER\nAnuluj — pomiń konflikty",parent=self.win)
            policy="overwrite" if ans is True else ("copy" if ans is False else "skip")
        imported=identical=skipped=0; last=""
        for rec in records:
            key=str(rec["key"]); d=clean_definition(rec["definition"])
            errs=validate_definition(key,d,allowed_shapes=self.all_shapes)
            if errs: skipped+=1;continue
            if key in self._effective():
                existing=self._effective().get(key) or {}
                if definitions_equal(existing,d):identical+=1;continue
                if policy=="skip":skipped+=1;continue
                if policy=="copy":key=self._copy_import_key(key);d.pop("preset_id",None);d["derived_from_preset_id"]=str(rec["definition"].get("preset_id","") or "");d["derived_from_preset_name"]=str(rec["key"]);d["library_pack"]="USER";self.app.project_core.presets.ensure_definition_id(key,d);self.app.custom_hole_presets[key]=d
                else:
                    # USER key updates USER. Every other source is a reversible local override.
                    if key.startswith("USER: ") and self.source_kind(key)=="USER": d["library_pack"]="USER"; self.app.project_core.presets.ensure_definition_id(key,d);self.app.custom_hole_presets[key]=d
                    else: d["_library_override"]=True;d["builtin_override"]=True;d["override_source"]="import";self.app.custom_hole_presets[key]=d
            else:
                if key.startswith("USER: "):d["library_pack"]="USER";self.app.project_core.presets.ensure_definition_id(key,d);self.app.custom_hole_presets[key]=d
                else:d["_library_override"]=True;d["builtin_override"]=True;d["override_source"]="import";self.app.custom_hole_presets[key]=d
            imported+=1;last=key
        try:self.app.save_custom_hole_presets();self.app.refresh_hole_preset_list(keep_current=True);self.refresh_catalog(select_key=last or self.current_key,guard=False)
        except Exception as exc:messagebox.showerror("Import — zapis",str(exc),parent=self.win);return
        messagebox.showinfo("Import zakończony",f"Zaimportowano: {imported}\nIdentyczne: {identical}\nPominięto/błędne: {skipped}",parent=self.win);self.app.write_log(f"W1745G import: {imported}, identical={identical}, skipped={skipped}, {path}")

    # --------------------------------------------------------------- project links
    def add_current_to_project(self):
        if self.dirty:
            if not self.save_current():return
        if not self.current_key:return
        try:self.app.add_hole_from_preset(self.current_key)
        except Exception as exc:messagebox.showerror("Dodaj preset",str(exc),parent=self.win)

    def create_from_project_selection(self):
        try:
            indices=self.app.get_selected_hole_indices()
        except Exception:indices=[]
        if len(indices)>=2:self.app.save_selected_holes_as_compound_preset()
        elif len(indices)==1:self.app.save_selected_hole_as_preset()
        else:messagebox.showwarning("Zaznaczenie projektu","Zaznacz jeden otwór albo kilka otworów w tabeli projektu.",parent=self.win);return
        self.refresh_catalog(select_key=self._current_app_preset(),guard=False)


def canonicalish(value):
    try:return json.dumps(clean_definition(value),sort_keys=True,ensure_ascii=False,separators=(",",":"))
    except Exception:return repr(value)


def safe_filename(text):
    value="".join(ch if ch.isalnum() or ch in "-_. " else "_" for ch in str(text or "preset"));return value.strip().replace(" ","_")[:80] or "preset"


def open_preset_library_editor(app, *, all_shapes=(), builtin_library=None, initial_preset=None, project_instance_indices=None):
    existing=getattr(app,"_w1745e_preset_library_editor",None)
    if existing is not None:
        try:
            if existing.win.winfo_exists():
                existing.win.deiconify();existing.win.lift();existing.win.focus_force()
                if project_instance_indices:
                    existing.load_project_instance(project_instance_indices)
                elif initial_preset:
                    existing.refresh_catalog(select_key=initial_preset,guard=True)
                return existing
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    editor=PresetLibraryEditor(app,all_shapes=all_shapes,builtin_library=builtin_library,initial_preset=initial_preset,project_instance_indices=project_instance_indices)
    app._w1745e_preset_library_editor=editor
    return editor
