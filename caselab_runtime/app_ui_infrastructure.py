# -*- coding: utf-8 -*-
"""FIX278W1540 MEGA — infrastruktura interfejsu aplikacji.

Implementacje wykonują się na instancji CaseLabApp, zachowując pełną
zgodność widżetów Tkinter, stanu aplikacji i dotychczasowych callbacków.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    TECH_LOG_PATH,
    THEMES,
    UI_ENTRY_COL_MINSIZE,
    UI_LABEL_COL_MINSIZE,
    UI_UNIT_COL_MINSIZE,
    technical_log,
) = app_symbols(
    __name__,
    "TECH_LOG_PATH",
    "THEMES",
    "UI_ENTRY_COL_MINSIZE",
    "UI_LABEL_COL_MINSIZE",
    "UI_UNIT_COL_MINSIZE",
    "technical_log",
)

# Wartość domyślna potrzebna podczas importu modułu; przed wykonaniem
# kontroler synchronizuje ją z głównym modułem aplikacji.
UI_ENTRY_WIDTH = 7
SIDEBAR_SCROLL_CONTENT_MIN_WIDTH = 260

def _sync_main_globals(app):
    """R9.12: wiąże wyłącznie symbole zadeklarowane przez app_symbols.

    Wcześniej kopiowano CAŁĄ przestrzeń nazw aplikacji do globals() modułu.
    """
    from caselab_runtime.app_port import ensure_app_symbols_bound

    ensure_app_symbols_bound(app)

def _impl_report_callback_exception(self, exc, val, tb):
    """Cichy zapis błędów z callbacków Tkinter."""
    try:
        technical_log(
            "".join(traceback.format_exception(exc, val, tb)),
            context="Tkinter callback"
        )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        messagebox.showerror(
            "Błąd programu",
            f"Wystąpił błąd techniczny. Szczegóły zapisano w:\n{TECH_LOG_PATH}"
        )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_normalize_saved_output_dir(self, saved_output_dir):
    """FIX250R: zwraca bezpieczny katalog output dla bieżącej paczki.

    Jeśli konfiguracja zawiera stary absolutny katalog output z innej rozpakowanej
    wersji albo katalog, który nie istnieje, wracamy do lokalnego ./output obok programu.
    To zapobiega błędom typu: nie znaleziono pliku output\render_latest_scad_to_stl.bat.
    """
    try:
        # ``app_ui_infrastructure.py`` leży w podfolderze caselab_runtime.
        # Katalog programu jest poziom wyżej; poprzednie ``parent`` kierowało
        # względne ``output`` omyłkowo do caselab_runtime/output.
        app_dir = Path(__file__).resolve().parents[1]
        default_out = app_dir / "output"
        raw = str(saved_output_dir or "").strip().strip('"')
        if not raw:
            return default_out

        # FIX278W60: konfiguracja dołączona do paczki nie może przenosić
        # ścieżek z komputera, na którym paczka była przygotowywana.
        # Windows nie powinien próbować używać /mnt/data, /tmp ani /home,
        # a Linux/macOS nie powinien przejmować ścieżek C:\\... z obcego systemu.
        raw_norm = raw.replace("\\", "/")
        if sys.platform.startswith("win"):
            if raw_norm.startswith(("/mnt/", "/tmp/", "/home/", "/Users/")):
                return default_out
        else:
            if re.match(r"^[A-Za-z]:/", raw_norm):
                return default_out

        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = (app_dir / candidate).resolve()

        # Stare paczki CaseLab miały zapisane absolutne ścieżki do katalogów z nazwą wersji.
        # Taki wpis nie powinien sterować nowo rozpakowaną paczką.
        low = str(candidate).lower().replace("/", "\\")
        old_pkg_tokens = ("caselab3d_v02_fix", "\\cl247d\\", "\\cl248", "\\fix249", "\\fix250", "\\fix251", "\\fix252")
        current_low = str(app_dir).lower().replace("/", "\\")
        if (
            (any(tok in low for tok in old_pkg_tokens) or re.search(r"\\caselab3d_fix\\d+", low))
            and not low.startswith(current_low)
        ):
            return default_out

        # Nie tworzymy od zera obcego, absolutnego outputu tylko dlatego, że był zapisany
        # w configu. Jeśli użytkownik naprawdę chce zewnętrzny katalog, wybierze go w Eksport.
        if candidate.is_absolute() and not candidate.exists():
            return default_out

        return candidate
    except Exception:
        return Path(__file__).resolve().parents[1] / "output"

def _impl__walk_widgets_recursive(self, widget):
    """FIX250X: bezpieczne przejście po dzieciach widgetu."""
    try:
        yield widget
        for child in widget.winfo_children():
            yield from self._walk_widgets_recursive(child)
    except Exception:
        return

def _impl__widget_search_text(self, widget):
    """FIX250X: pobiera tekst widoczny na labelu/przycisku/checku/comboboxie."""
    parts = []
    # R9.12D: nie każdy widget ma opcje text/textvariable (Frame, Canvas...).
    # Pytamy tylko o istniejące opcje - inaczej log pominiętych wyjątków
    # puchł o setki wpisów TclError przy każdym przebudowaniu indeksu.
    try:
        options = set(widget.keys())
    except Exception:
        options = set()
    try:
        txt = widget.cget("text") if "text" in options else ""
        if txt:
            parts.append(str(txt))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        tv = widget.cget("textvariable") if "textvariable" in options else ""
        if tv:
            val = self.getvar(tv)
            if val:
                parts.append(str(val))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        cls = str(widget.winfo_class())
        if "Entry" in cls or "Combobox" in cls:
            for k, w in getattr(self, "entries", {}).items():
                if w is widget:
                    parts.append(str(k))
                    break
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return " ".join(parts).strip()

def _impl__get_tab_inner_for_widget(self, widget):
    """FIX250X: znajduje przewijaną ramkę zakładki dla widgetu."""
    try:
        w = widget
        while w is not None:
            if hasattr(w, "_notebook_page"):
                return w
            w = getattr(w, "master", None)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl__select_tab_for_widget(self, widget):
    """FIX250X: przełącza lewy panel na zakładkę zawierającą znalezione ustawienie."""
    try:
        inner = self._get_tab_inner_for_widget(widget)
        page = getattr(inner, "_notebook_page", None) if inner is not None else None
        nb = getattr(self, "notebook", None)
        if page is not None and nb is not None:
            nb.select(page)
            self.update_active_tab_marker()
        return inner
    except Exception:
        return None

def _impl__scroll_to_widget_in_tab(self, widget, inner):
    """FIX250X: przewija zakładkę tak, aby znalezione pole było widoczne."""
    try:
        if inner is None:
            return
        self.update_idletasks()
        y = 0
        w = widget
        guard = 0
        while w is not None and w is not inner and guard < 80:
            y += int(w.winfo_y())
            w = getattr(w, "master", None)
            guard += 1
        canvas = getattr(inner, "_scroll_canvas", None)
        if canvas is None:
            return
        self.update_idletasks()
        total = max(1, int(inner.winfo_height()))
        visible = max(1, int(canvas.winfo_height()))
        if total <= visible:
            canvas.yview_moveto(0)
            return
        frac = max(0.0, min(1.0, float(max(0, y - 40)) / float(max(1, total - visible))))
        canvas.yview_moveto(frac)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__focus_and_flash_setting_widget(self, widget):
    """FIX250X: pokazuje użytkownikowi znalezione ustawienie bez ingerencji w wartości."""
    try:
        widget.focus_set()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        cls = str(widget.winfo_class())
        if "Entry" in cls:
            try:
                widget.selection_range(0, "end")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        old_relief = widget.cget("relief")
        widget.configure(relief="solid")
        self.after(700, lambda w=widget, r=old_relief: w.winfo_exists() and w.configure(relief=r))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__bind_mousewheel_to_canvas(self, canvas):
    """Przewijanie stabilnego Canvas: koło=Y, Shift+koło=X."""
    def _delta(event):
        try:
            raw = int(getattr(event, "delta", 0))
            if raw:
                return int(-1 * (raw / 120)) or (-1 if raw > 0 else 1)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 1

    def _on_mousewheel(event):
        canvas.yview_scroll(_delta(event), "units")

    def _on_shift_mousewheel(event):
        canvas.xview_scroll(_delta(event), "units")

    def _on_linux_up(_event):
        canvas.yview_scroll(-3, "units")

    def _on_linux_down(_event):
        canvas.yview_scroll(3, "units")

    def _bind(_event=None):
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        canvas.bind_all("<Shift-MouseWheel>", _on_shift_mousewheel)
        canvas.bind_all("<Button-4>", _on_linux_up)
        canvas.bind_all("<Button-5>", _on_linux_down)

    def _unbind(_event=None):
        canvas.unbind_all("<MouseWheel>")
        canvas.unbind_all("<Shift-MouseWheel>")
        canvas.unbind_all("<Button-4>")
        canvas.unbind_all("<Button-5>")

    canvas.bind("<Enter>", _bind)
    canvas.bind("<Leave>", _unbind)

def _impl_blue_label_frame(self, parent, text="", padding=6, **kwargs):
    """FIX238ZC: realnie kolorowana ramka sekcji.

    ttk.LabelFrame pod motywem Windows/Vista ignoruje tło, dlatego
    zwykły styl ttk nie zmieniał wyglądu pozostałych zakładek.
    Ta funkcja tworzy tk.LabelFrame z własnym tłem i nagłówkiem,
    więc kolor jest widoczny niezależnie od motywu systemowego.
    """
    try:
        pad = int(padding) if padding is not None else 8
    except Exception:
        pad = 8
    allowed = {}
    for key in ("width", "height"):
        if key in kwargs:
            allowed[key] = kwargs[key]
    frame = tk.LabelFrame(
        parent,
        text=text,
        padx=pad,
        pady=pad,
        bg=self.theme_manager.color("section", "#dbeafe") if hasattr(self, "theme_manager") else "#dbeafe",
        fg=self.theme_manager.color("heading_fg", "#0f2f55") if hasattr(self, "theme_manager") else "#0f2f55",
        font=("Segoe UI", 9, "bold"),
        bd=1,
        relief="solid",
        labelanchor="nw",
        highlightthickness=1,
        highlightbackground=self.theme_manager.color("border", "#93c5fd") if hasattr(self, "theme_manager") else "#93c5fd",
        highlightcolor=self.theme_manager.color("accent", "#60a5fa") if hasattr(self, "theme_manager") else "#60a5fa",
        **allowed,
    )
    return frame

def _impl__configure_compact_styles(self):
    """Spójny, zwarty wygląd zakładek i formularzy."""
    try:
        style = ttk.Style(self)
        # FIX238F: aktywną zakładkę oznaczamy własnym paskiem przycisków,
        # więc nie wymuszamy motywu ttk.Notebook.
        style.configure("TNotebook", background="#e6e6e6", borderwidth=0)
        # FIX238F: natywne zakładki Notebook ukryte — przełączanie robi własny pasek przycisków.
        try:
            style.layout("Tabless.TNotebook", [("Notebook.client", {"sticky": "nswe"})])
            style.configure("Tabless.TNotebook", background="#e6e6e6", borderwidth=0)
            # FIX238ZD: dodatkowo chowamy element Tab, bo na części motywów Windows
            # samo usunięcie layoutu Notebook nie ukrywa drugiego paska.
            style.layout("Tabless.TNotebook.Tab", [])
            style.configure("Tabless.TNotebook.Tab", padding=0, borderwidth=0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        style.configure(
            "TNotebook.Tab",
            padding=(10, 4),
            background="#e8e8e8",
            foreground="#202020",
            font=("Segoe UI", 9),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", "#ffd966"), ("active", "#fff2cc"), ("!selected", "#e8e8e8")],
            foreground=[("selected", "#000000"), ("active", "#000000"), ("!selected", "#202020")],
            expand=[("selected", (1, 1, 1, 0))],
        )
        # FIX238ZC: wspólny niebieski styl sekcji dla wszystkich zakładek,
        # spójny z wyglądem zakładki Eksport z FIX238ZA.
        app_panel_bg = "#eaf2ff"
        app_section_bg = "#dbeafe"
        app_section_header = "#bfdbfe"
        app_text_fg = "#0f2f55"
        style.configure("TFrame", background=app_panel_bg)
        style.configure("BlueTab.TFrame", background=app_panel_bg)
        style.configure("TLabelframe", padding=8, background=app_section_bg, bordercolor="#93c5fd", lightcolor="#bfdbfe", darkcolor="#93c5fd")
        style.configure("TLabelframe.Label", font=("Segoe UI", 9, "bold"), background=app_section_header, foreground=app_text_fg)
        style.configure("TLabel", padding=0, background=app_panel_bg, foreground="#202020")
        style.configure("TEntry", padding=(2, 1))
        style.configure("TCombobox", padding=(2, 1))
        style.configure("TCheckbutton", padding=(0, 1))
        style.configure("TButton", padding=(7, 3))
        # FIX236C: aktywny tryb linijki ma widoczny kolor przycisku.
        style.configure("RulerActive.TButton", padding=(7, 3), foreground="#000000", background="#ffd966")
        style.map(
            "RulerActive.TButton",
            foreground=[("active", "#000000"), ("!disabled", "#000000")],
            background=[("active", "#ffcc33"), ("!disabled", "#ffd966")],
        )
    except Exception as e:
        technical_log("Nie udało się ustawić stylu kompaktowego", e, "ui")

def _impl_create_scrollable_tab(self, notebook, title):
    """Tworzy stabilną kartę Canvas z pionowym i poziomym przewijaniem.

    R9.9.2: wewnętrzny formularz nigdy nie jest przebudowywany przy zmianie
    szerokości panelu. Canvas utrzymuje co najmniej SIDEBAR_SCROLL_CONTENT_MIN_WIDTH
    (oraz naturalną szerokość zawartości). Gdy viewport jest węższy, pojawia
    się poziomy scrollbar; nadmiar wysokości obsługuje scrollbar pionowy.
    """
    page = ttk.Frame(notebook, style="BlueTab.TFrame")
    notebook.add(page, text=title)
    if not hasattr(self, "_notebook_tab_base_titles"):
        self._notebook_tab_base_titles = {}
    self._notebook_tab_base_titles[str(page)] = title

    page.rowconfigure(0, weight=1)
    page.rowconfigure(1, weight=0)
    page.columnconfigure(0, weight=1)
    page.columnconfigure(1, weight=0)

    canvas = tk.Canvas(
        page,
        highlightthickness=0,
        borderwidth=0,
        bg=self.theme_manager.color("canvas_bg", "#eaf2ff")
        if hasattr(self, "theme_manager") else "#eaf2ff",
    )
    vscrollbar = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
    hscrollbar = ttk.Scrollbar(page, orient="horizontal", command=canvas.xview)

    inner = ttk.Frame(canvas, padding=(2, 5, 4, 5), style="BlueTab.TFrame")
    # Jawna minimalna szerokość treści — poniżej tej wartości formularz nie
    # jest ściskany. To Canvas przejmuje odpowiedzialność za brak miejsca.
    try:
        inner.configure(width=SIDEBAR_SCROLL_CONTENT_MIN_WIDTH)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    window_id = canvas.create_window((0, 0), window=inner, anchor="nw")
    state = {"viewport_width": 0, "content_width": SIDEBAR_SCROLL_CONTENT_MIN_WIDTH}

    def _refresh_geometry(_event=None):
        try:
            viewport = max(1, int(canvas.winfo_width()))
            requested = viewport
            desired = viewport
            state["viewport_width"] = viewport
            state["content_width"] = requested

            current = int(float(canvas.itemcget(window_id, "width") or 0))
            if current != desired:
                canvas.itemconfigure(window_id, width=desired)

            bbox = canvas.bbox("all")
            if bbox:
                canvas.configure(scrollregion=bbox)

            horizontal = requested > viewport + 1
            if horizontal:
                if hscrollbar.winfo_manager() != "grid":
                    hscrollbar.grid(row=1, column=0, sticky="ew")
            else:
                if hscrollbar.winfo_manager() == "grid":
                    hscrollbar.grid_remove()
                canvas.xview_moveto(0.0)
            inner._scroll_horizontal_visible = bool(horizontal)
        except Exception:
            # Layout nie może przerwać pracy programu.
            pass

    inner.bind("<Configure>", _refresh_geometry, add="+")
    canvas.bind("<Configure>", _refresh_geometry, add="+")
    canvas.configure(
        yscrollcommand=vscrollbar.set,
        xscrollcommand=hscrollbar.set,
    )

    canvas.grid(row=0, column=0, sticky="nsew")
    vscrollbar.grid(row=0, column=1, sticky="ns")
    hscrollbar.grid(row=1, column=0, sticky="ew")
    hscrollbar.grid_remove()

    inner._notebook_page = page
    inner._scroll_canvas = canvas
    inner._scroll_vertical = vscrollbar
    inner._scroll_horizontal = hscrollbar
    inner._scroll_horizontal_visible = False
    inner._scroll_window_id = window_id
    inner._scroll_content_min_width = SIDEBAR_SCROLL_CONTENT_MIN_WIDTH

    self._bind_mousewheel_to_canvas(canvas)
    return inner

def _impl__set_initial_sash_positions(self, paned, attempt=0):
    """Ustawia bezpieczny startowy podział lewy panel / podgląd.

    FIX79A:
    W FIX79 przy zbyt wczesnym wywołaniu szerokość PanedWindow mogła być jeszcze
    bardzo mała, co potrafiło zwinąć lewy panel z opcjami. Teraz czekamy, aż
    okno ma realną szerokość i ustawiamy pozycję z minimalnym miejscem dla opcji.
    """
    try:
        width = int(paned.winfo_width())
        if width < 900 and attempt < 20:
            self.after(100, lambda: self._set_initial_sash_positions(paned, attempt + 1))
            return

        if width <= 0:
            return

        # FIX238ZJ: domyślnie ok. 25% szerokości na zakładki/opcje,
        # reszta na podgląd. Przy małym oknie zachowujemy minimum użytkowe.
        left_min = 290
        right_min = 520

        if width > left_min + right_min:
            pos = max(left_min, min(int(width * 0.25), width - right_min))
        else:
            pos = max(left_min, min(int(width * 0.33), width - 360))

        if pos > 120:
            paned.sashpos(0, pos)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_is_boolean_param_key(self, key):
    key = str(key or "")
    if key.endswith("_enabled") or key.startswith("post_enabled_"):
        return True
    return key in {
        "battery_lipo_auto_raise_pcb",
        "battery_lipo_tray_end_stops",
        "battery_lipo_wire_channel",
        "battery_lipo_pocket_wire_holes",
        "front_panel_copy_holes",
        "back_panel_copy_holes",
        "front_panel_slide_top",
        "back_panel_slide_top",
        "front_panel_inside",
        "back_panel_inside",
        "front_panel_near_pcb",
        "back_panel_near_pcb",
        "panel_slide_lid_lock",
        "lid_screw_holes",
        "lid_mount_holes",
        "body_posts",
        "lid_posts",
        "lid_snaps",
        "body_snap_receivers",
        "connector_offset_auto",
        "thin_back_panel",
        "internal_divider_show_cell_labels",
    }

def _impl_is_count_param_key(self, key):
    key = str(key or "")
    return (
        key.endswith("_count")
        or key in {
            "internal_dividers_x",
            "internal_dividers_y",
            "panel_press_tab_count",
            "round_post_count",
        }
    )

def _impl__add_entry(self, parent, row, label, key, unit="mm", width=UI_ENTRY_WIDTH, column=0, expand=False):
    """Klasyczny, stabilny wiersz: etykieta | pole | jednostka (R9.9.2)."""
    try:
        parent.columnconfigure(column, weight=0, minsize=max(UI_LABEL_COL_MINSIZE, 110))
        parent.columnconfigure(column + 1, weight=1 if expand else 0, minsize=UI_ENTRY_COL_MINSIZE)
        parent.columnconfigure(column + 2, weight=0, minsize=UI_UNIT_COL_MINSIZE)
        parent.columnconfigure(column + 3, weight=1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    label_widget = ttk.Label(parent, text=label, width=14, anchor="w", justify="left", wraplength=140)
    label_widget.grid(row=row, column=column, sticky="w", padx=(2, 2), pady=2)
    self.attach_field_tooltip(label_widget, self.get_field_tooltip_text(key, label))

    e = ttk.Entry(parent, width=width)
    e.grid(row=row, column=column + 1, sticky="ew" if expand else "w", padx=(0, 2), pady=2)
    self.attach_field_tooltip(e, self.get_field_tooltip_text(key, label))

    unit = self.get_param_unit_label(key, unit)
    ttk.Label(parent, text=unit, width=3, anchor="w").grid(
        row=row, column=column + 2, sticky="w", padx=(0, 4), pady=2
    )

    self.entries[key] = e
    try:
        self.ensure_parameter_undo_widget_bound(e, key)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.register_setting_search_item(key, label, e)
        self.register_setting_search_item(key, label, label_widget)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return e

def _impl__add_case_entry(self, parent, row, label, key, unit="mm", width=UI_ENTRY_WIDTH):
    """Klasyczny, stały wiersz zakładki Obudowa: etykieta | pole+jednostka."""
    try:
        parent.columnconfigure(0, weight=0, minsize=110)
        parent.columnconfigure(1, weight=0, minsize=0)
        parent.columnconfigure(2, weight=0, minsize=0)
        parent.columnconfigure(3, weight=1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    label_widget = ttk.Label(
        parent,
        text=label,
        width=14,
        anchor="w",
        justify="left",
    )
    label_widget.grid(row=row, column=0, sticky="w", padx=(2, 2), pady=2)
    self.attach_field_tooltip(label_widget, self.get_field_tooltip_text(key, label))

    value_cell = ttk.Frame(parent)
    value_cell.grid(row=row, column=1, sticky="w", padx=(0, 4), pady=2)

    e = ttk.Entry(value_cell, width=width)
    e.grid(row=0, column=0, sticky="w")
    self.attach_field_tooltip(e, self.get_field_tooltip_text(key, label))

    unit = self.get_param_unit_label(key, unit)
    ttk.Label(value_cell, text=unit, width=3, anchor="w").grid(
        row=0, column=1, sticky="w", padx=(2, 0)
    )

    self.entries[key] = e
    try:
        self.ensure_parameter_undo_widget_bound(e, key)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.register_setting_search_item(key, label, e)
        self.register_setting_search_item(key, label, label_widget)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return e

def _impl__bind_live_preview(self):
    """Podłącza automatyczne odświeżanie rysunku po zmianie parametrów."""
    for entry in self.entries.values():
        # FIX270ZF: nie nadpisuj specjalnych zdarzeń pól.
        # Pola wysokości BODY/LID mają własne KeyRelease/FocusOut do wzajemnego
        # przeliczania; wcześniejsze bind() bez add="+" usuwały te procedury.
        entry.bind("<KeyRelease>", self.schedule_preview_update, add="+")
        entry.bind("<KeyRelease>", lambda event: self.schedule_floating_preview_object_info_update(), add="+")
        entry.bind("<FocusOut>", self.schedule_preview_update, add="+")
        entry.bind("<FocusOut>", lambda event: self.schedule_floating_preview_object_info_update(), add="+")

    for widget_name in [
        "case_shape",
        "shell_construction_mode",
        "corner_style",
        "round_lid_style",
        "lid_style",
        "screw_type",
        "export_mode",
        "front_panel_mount_combo",
        "back_panel_mount_combo",
        "pcb_edge_holder_side",
        "body_post_mode",
        "hole_wall",
        "hole_type",
        "text_wall",
        "text_mode",
        "text_align",
    ]:
        widget = getattr(self, widget_name, None)
        if widget is not None:
            # FIX272N: nie nadpisuj dedykowanych zdarzeń Comboboxa.
            # W szczególności FRONT/BACK mają własne potwierdzenie sposobu montażu.
            widget.bind("<<ComboboxSelected>>", self.schedule_preview_update, add="+")

    # FIX278W1740T: pola edytorów Otwory i Napisy mają oddzielne,
    # idempotentne wiązania. W1740S wspólna pętla nadpisywała callbacki
    # historii parametrów i kierowała Enter z pól napisu do aktualizacji otworu.
    #
    # Enter jest obsługiwany przez jeden kontrolowany handler: jeżeli istnieje
    # aktywny element, jego pełna aktualizacja zapisuje jeden snapshot projektu.
    # Usuwamy wtedy oczekujący snapshot pojedynczego pola, aby Cofnij nie
    # wymagało dwóch kroków (najpierw pole, potem model). Gdy nie ma aktywnego
    # elementu, pozostaje zwykłe zatwierdzenie wartości pola w historii.
    def _bind_object_editor_fields(widget_names, update_callback, active_index_getter, binding_tag):
        for widget_name in widget_names:
            widget = getattr(self, widget_name, None)
            if widget is None:
                continue

            marker = f"_caselab_{binding_tag}_live_preview_bound"
            if bool(getattr(widget, marker, False)):
                continue
            try:
                setattr(widget, marker, True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            widget.bind("<KeyRelease>", self.schedule_preview_update, add="+")
            widget.bind(
                "<KeyRelease>",
                lambda event: self.schedule_floating_preview_object_info_update(),
                add="+",
            )
            widget.bind("<FocusOut>", self.schedule_preview_update, add="+")
            widget.bind(
                "<FocusOut>",
                lambda event: self.schedule_floating_preview_object_info_update(),
                add="+",
            )

            def _commit_object_editor(event, _widget=widget, _update=update_callback, _active=active_index_getter):
                try:
                    active_index = _active()
                except Exception:
                    active_index = None

                if active_index is None:
                    # Brak wybranego elementu: Enter zatwierdza wyłącznie
                    # wartość pola i zachowuje standardową historię parametrów.
                    try:
                        self.on_parameter_edit_commit_explicit(event)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    return "break"

                # Pełna aktualizacja elementu posiada własny snapshot projektu.
                # Czyścimy tylko snapshot bieżącego pola, aby nie tworzyć
                # drugiego, niespójnego kroku Cofnij dla tej samej operacji.
                try:
                    snapshots = getattr(self, "_param_undo_snapshots", {})
                    snapshots.pop(str(_widget), None)
                    self._param_undo_snapshots = snapshots
                    setattr(_widget, "_caselab_user_edited", False)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                _update()
                return "break"

            # Jeden jawny handler zastępuje wcześniejsze, nakładające się
            # skrypty Return dla historii i aktualizacji obiektu.
            widget.bind("<Return>", _commit_object_editor)

    _bind_object_editor_fields(
        ["hole_name", "hole_x", "hole_y", "hole_z", "hole_w", "hole_h", "hole_radius"],
        self.update_selected_hole,
        lambda: self._get_active_hole_editor_index(),
        "hole_editor",
    )
    _bind_object_editor_fields(
        ["text_content", "text_x", "text_y", "text_z", "text_size", "text_depth", "text_rotate", "text_font"],
        self.update_selected_text,
        lambda: self._get_active_text_editor_index(),
        "text_editor",
    )

    if hasattr(self, "preview_draft_hole"):
        self.preview_draft_hole.trace_add("write", lambda *args: self.schedule_preview_update())

    if hasattr(self, "show_axes"):
        self.show_axes.trace_add("write", lambda *args: self.schedule_preview_update())

    if hasattr(self, "preview_3d_enabled"):
        self.preview_3d_enabled.trace_add("write", lambda *args: self.schedule_preview_update())

    if hasattr(self, "live_edit_hole"):
        self.live_edit_hole.trace_add("write", lambda *args: self.schedule_preview_update())

def _impl_center_child_window(self, win, width=None, height=None):
    """Centruje okno potomne względem głównego okna aplikacji.

    FIX277G: wspólna metoda używana przez nowsze generatory. Działa także,
    gdy główne okno nie ma jeszcze pełnych wymiarów ekranowych.
    """
    try:
        win.update_idletasks()
        target_w = int(width or win.winfo_reqwidth() or win.winfo_width())
        target_h = int(height or win.winfo_reqheight() or win.winfo_height())
        target_w = max(target_w, 100)
        target_h = max(target_h, 80)

        self.update_idletasks()
        root_w = max(int(self.winfo_width()), int(self.winfo_reqwidth()), 1)
        root_h = max(int(self.winfo_height()), int(self.winfo_reqheight()), 1)
        root_x = int(self.winfo_rootx())
        root_y = int(self.winfo_rooty())
        x = root_x + max((root_w - target_w) // 2, 0)
        y = root_y + max((root_h - target_h) // 2, 0)
        win.geometry(f"{target_w}x{target_h}+{x}+{y}")
        win.lift()
    except Exception:
        try:
            if width and height:
                win.geometry(f"{int(width)}x{int(height)}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_apply_application_theme(self, theme_key=None, save=True):
    """W500: przełącza motyw bez restartu i odświeża istniejące widgety."""
    key = str(theme_key or self.theme_var.get() or "light").strip().lower()
    if key not in THEMES:
        key = "light"
    self.theme_var.set(key)
    self.theme_manager.apply(key)
    try:
        self.update_idletasks()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if hasattr(self, "preview_cache"):
            self.preview_cache.invalidate("theme_changed")
        self.draw_preview(reason="theme_changed", immediate=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if save:
        self.save_app_config()
    try:
        label = THEMES[key].label
        self.top_status_hint_var.set(f"Motyw: {label}")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__build_theme_settings_panel(self, parent):
    box = self.blue_label_frame(parent, text="Wygląd programu — W500", padding=10)
    box.pack(fill="x", padx=8, pady=8)
    ttk.Label(box, text="Motyw interfejsu:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
    combo = ttk.Combobox(box, state="readonly", width=18, values=["Jasny", "Ciemny"])
    combo.grid(row=0, column=1, sticky="w", pady=4)
    combo.set(THEMES.get(self.theme_var.get(), THEMES["light"]).label)
    info = ttk.Label(box, text="Zmiana działa natychmiast i jest zapamiętywana w caselab3d_config.json.")
    info.grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 8))
    def apply_selected(event=None):
        key = "dark" if combo.get() == "Ciemny" else "light"
        self.apply_application_theme(key, save=True)
    combo.bind("<<ComboboxSelected>>", apply_selected)
    ttk.Button(box, text="Zastosuj", command=apply_selected).grid(row=0, column=2, sticky="w", padx=8)
    ttk.Button(box, text="Przywróć jasny", command=lambda: (combo.set("Jasny"), self.apply_application_theme("light", save=True))).grid(row=2, column=0, sticky="w", pady=4)
    ttk.Button(box, text="Włącz ciemny", command=lambda: (combo.set("Ciemny"), self.apply_application_theme("dark", save=True))).grid(row=2, column=1, sticky="w", pady=4)

def _impl_show_log_panel(self):
    """FIX238ZJ: pokazuje dolne okno LOG na żądanie."""
    try:
        frame = getattr(self, "log_frame", None)
        if frame is not None:
            frame.grid(**getattr(self, "_log_panel_grid_info", {"row": 2, "column": 0, "sticky": "ew", "pady": (8, 0)}))
        if hasattr(self, "log_visible_var"):
            self.log_visible_var.set(True)
    except Exception as e:
        technical_log("Nie udało się pokazać panelu LOG", e, "ui")

def _impl_hide_log_panel(self):
    """FIX238ZJ: ukrywa dolne okno LOG."""
    try:
        frame = getattr(self, "log_frame", None)
        if frame is not None:
            frame.grid_remove()
        if hasattr(self, "log_visible_var"):
            self.log_visible_var.set(False)
    except Exception as e:
        technical_log("Nie udało się ukryć panelu LOG", e, "ui")

def _impl_toggle_log_panel(self):
    """FIX238ZJ: przełącza widoczność dolnego okna LOG."""
    try:
        visible = bool(getattr(self, "log_visible_var", tk.BooleanVar(value=False)).get())
    except Exception:
        visible = False
    if visible:
        self.hide_log_panel()
    else:
        self.show_log_panel()

def _impl_write_log(self, msg):
    try:
        capture = getattr(self, "_audit_log_capture", None)
        if isinstance(capture, list):
            capture.append(str(msg))
        self.log.insert("end", str(msg) + "\n")
        self.log.see("end")
    except Exception as e:
        technical_log(str(msg), exc=e, context="write_log")

class AppUiInfrastructureController:
    """Deleguje operacje do implementacji wykonywanych na CaseLabApp."""

    def __init__(self, app):
        self.app = app

    def report_callback_exception(self, exc, val, tb):
        _sync_main_globals(self.app)
        return _impl_report_callback_exception(self.app, exc, val, tb)

    def normalize_saved_output_dir(self, saved_output_dir):
        _sync_main_globals(self.app)
        return _impl_normalize_saved_output_dir(self.app, saved_output_dir)

    def _walk_widgets_recursive(self, widget):
        _sync_main_globals(self.app)
        return _impl__walk_widgets_recursive(self.app, widget)

    def _widget_search_text(self, widget):
        _sync_main_globals(self.app)
        return _impl__widget_search_text(self.app, widget)

    def _get_tab_inner_for_widget(self, widget):
        _sync_main_globals(self.app)
        return _impl__get_tab_inner_for_widget(self.app, widget)

    def _select_tab_for_widget(self, widget):
        _sync_main_globals(self.app)
        return _impl__select_tab_for_widget(self.app, widget)

    def _scroll_to_widget_in_tab(self, widget, inner):
        _sync_main_globals(self.app)
        return _impl__scroll_to_widget_in_tab(self.app, widget, inner)

    def _focus_and_flash_setting_widget(self, widget):
        _sync_main_globals(self.app)
        return _impl__focus_and_flash_setting_widget(self.app, widget)

    def _bind_mousewheel_to_canvas(self, canvas):
        _sync_main_globals(self.app)
        return _impl__bind_mousewheel_to_canvas(self.app, canvas)

    def blue_label_frame(self, parent, text='', padding=6, **kwargs):
        _sync_main_globals(self.app)
        return _impl_blue_label_frame(self.app, parent, text, padding, **kwargs)

    def _configure_compact_styles(self):
        _sync_main_globals(self.app)
        return _impl__configure_compact_styles(self.app)

    def create_scrollable_tab(self, notebook, title):
        _sync_main_globals(self.app)
        return _impl_create_scrollable_tab(self.app, notebook, title)

    def _set_initial_sash_positions(self, paned, attempt=0):
        _sync_main_globals(self.app)
        return _impl__set_initial_sash_positions(self.app, paned, attempt)

    def is_boolean_param_key(self, key):
        _sync_main_globals(self.app)
        return _impl_is_boolean_param_key(self.app, key)

    def is_count_param_key(self, key):
        _sync_main_globals(self.app)
        return _impl_is_count_param_key(self.app, key)

    def _add_entry(self, parent, row, label, key, unit='mm', width=UI_ENTRY_WIDTH, column=0, expand=False):
        _sync_main_globals(self.app)
        return _impl__add_entry(self.app, parent, row, label, key, unit, width, column, expand)

    def _add_case_entry(self, parent, row, label, key, unit='mm', width=UI_ENTRY_WIDTH):
        _sync_main_globals(self.app)
        return _impl__add_case_entry(self.app, parent, row, label, key, unit, width)

    def _bind_live_preview(self):
        _sync_main_globals(self.app)
        return _impl__bind_live_preview(self.app)

    def center_child_window(self, win, width=None, height=None):
        _sync_main_globals(self.app)
        return _impl_center_child_window(self.app, win, width, height)

    def apply_application_theme(self, theme_key=None, save=True):
        _sync_main_globals(self.app)
        return _impl_apply_application_theme(self.app, theme_key, save)

    def _build_theme_settings_panel(self, parent):
        _sync_main_globals(self.app)
        return _impl__build_theme_settings_panel(self.app, parent)

    def show_log_panel(self):
        _sync_main_globals(self.app)
        return _impl_show_log_panel(self.app)

    def hide_log_panel(self):
        _sync_main_globals(self.app)
        return _impl_hide_log_panel(self.app)

    def toggle_log_panel(self):
        _sync_main_globals(self.app)
        return _impl_toggle_log_panel(self.app)

    def write_log(self, msg):
        _sync_main_globals(self.app)
        return _impl_write_log(self.app, msg)
