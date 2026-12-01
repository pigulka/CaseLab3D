# -*- coding: utf-8 -*-
"""FIX278W1430 — stan aplikacji, wyszukiwanie ustawień i paski statusu.

Implementacje otrzymują bezpośrednio instancję CaseLabApp, dzięki czemu
zachowują istniejące widżety, zmienne Tkinter i kolejność aktualizacji UI.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
import importlib
import json
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk
from caselab_runtime.ui_bridge import messagebox as messagebox
import unicodedata

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    APP_NAME,
    APP_VERSION_LABEL,
    CASELAB_HELP_TEXT,
    PROJECTS_DIR,
    technical_log,
) = app_symbols(
    __name__,
    "APP_NAME",
    "APP_VERSION_LABEL",
    "CASELAB_HELP_TEXT",
    "PROJECTS_DIR",
    "technical_log",
)


def _main_module(app):
    return importlib.import_module(app.__class__.__module__)


def _sync_app_globals(app):
    """R9.11C: powiąż symbole zadeklarowane przez app_symbols (bez kopiowania
    całej przestrzeni nazw aplikacji do globals() tego modułu)."""
    from caselab_runtime.app_port import ensure_app_symbols_bound

    ensure_app_symbols_bound(app)
    # Kontrola startowa podaje „Folder programu” względem modułu aplikacji.
    globals()["__file__"] = getattr(_main_module(app), "__file__", __file__)


def _impl_run_startup_healthcheck(self):
    """Krótka kontrola startowa środowiska, bez zmiany projektu."""
    try:
        notes = []
        warnings = []
        base_dir = Path(__file__).resolve().parent
        notes.append(f"Program: {APP_VERSION_LABEL}")
        notes.append(f"Folder programu: {base_dir}")

        try:
            out_dir = self.get_output_dir_safe()
            io_fs.ensure_directory(out_dir, parents=True, exist_ok=True)
            if out_dir.exists() and out_dir.is_dir():
                notes.append(f"Output: OK ({out_dir})")
            else:
                warnings.append(f"Output: ścieżka nie jest folderem ({out_dir})")
        except Exception as exc:
            warnings.append(f"Output: nie udało się sprawdzić ({exc})")

        try:
            found_scad = self.ensure_openscad_path_var(silent=True, save=True)
            if found_scad:
                notes.append(f"OpenSCAD: OK ({found_scad})")
            else:
                warnings.append("OpenSCAD: nie znaleziono automatycznie; STL/PNG wymagają wskazania w zakładce Eksport")
        except Exception as exc:
            warnings.append(f"OpenSCAD: błąd kontroli ({exc})")

        try:
            local_projects = sorted(PROJECTS_DIR.glob("*.json")) if PROJECTS_DIR.exists() else []
            notes.append(f"Projekty lokalne: {len(local_projects)}")
        except Exception as exc:
            warnings.append(f"Projekty lokalne: nie udało się policzyć ({exc})")

        try:
            missing_recent = [p for p in getattr(self, "recent_projects", []) if p and not Path(p).exists()]
            if missing_recent:
                warnings.append(f"Ostatnie projekty: {len(missing_recent)} nieistniejące ścieżki pominięte")
                self.recent_projects = [p for p in self.recent_projects if p and Path(p).exists()]
                self.save_app_config()
            else:
                notes.append("Ostatnie projekty: OK")
        except Exception as exc:
            warnings.append(f"Ostatnie projekty: błąd kontroli ({exc})")

        try:
            if hasattr(self, "top_status_hint_var"):
                self.top_status_hint_var.set("Kontrola startowa: OK" if not warnings else f"Kontrola startowa: uwagi {len(warnings)}")
            self.update_top_status_bar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.write_log("=== KONTROLA STARTOWA ===")
        for line in notes:
            self.write_log("OK: " + line)
        for line in warnings:
            self.write_log("UWAGA: " + line)
        self.write_log("Kontrola startowa zakończona: " + ("OK" if not warnings else f"uwagi={len(warnings)}"))
    except Exception as exc:
        self.log_exception("run_startup_healthcheck", exc)

def _impl_get_responsive_layout_status(self):
    """Zwraca lekką diagnostykę układu W520."""
    try:
        manager = getattr(self, "responsive_layout", None)
        return manager.snapshot() if manager is not None else {}
    except Exception:
        return {}

def _impl_update_active_tab_marker(self):
    """FIX238F: aktywną zakładkę wyróżniamy własnym przyciskiem jak Liniał."""
    nb = getattr(self, "notebook", None)
    base = getattr(self, "_notebook_tab_base_titles", {})
    if not nb or not base:
        return
    try:
        context_title = None
        try:
            context_title = self.get_context_highlight_tab_title()
        except Exception:
            context_title = None
        selected = nb.select()
        selected_title = ""
        for tab_id in nb.tabs():
            title = base.get(str(tab_id), self._clean_tab_title(nb.tab(tab_id, "text")))
            # Nie modyfikujemy już tekstu natywnej zakładki znakiem ●.
            try:
                nb.tab(tab_id, text=title)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if str(tab_id) == str(selected):
                selected_title = title

        buttons = getattr(self, "_custom_tab_buttons", {})
        for title, btn in buttons.items():
            active = self._clean_tab_title(title) == self._clean_tab_title(selected_title)
            context_active = bool(context_title) and self._clean_tab_title(title) == self._clean_tab_title(context_title)
            try:
                if active:
                    btn.configure(
                        background="#2563eb",
                        activebackground="#1d4ed8",
                        foreground="#ffffff",
                        relief="sunken",
                        font=("Segoe UI", 8, "bold"),
                        highlightthickness=3 if context_active else 1,
                        highlightbackground="#f59e0b" if context_active else "#1d4ed8",
                    )
                elif context_active:
                    btn.configure(
                        background="#fef3c7",
                        activebackground="#fde68a",
                        foreground="#78350f",
                        relief="raised",
                        font=("Segoe UI", 8, "bold"),
                        highlightthickness=2,
                        highlightbackground="#f59e0b",
                    )
                else:
                    btn.configure(
                        background="#eaf2ff",
                        activebackground="#bfdbfe",
                        foreground="#0f2f55",
                        relief="raised",
                        font=("Segoe UI", 8),
                        highlightthickness=1,
                        highlightbackground="#93c5fd",
                width=10,
                    )
                # Wspólna paleta nawigacji; stan nie zmienia wymiarów przycisku.
                colors = self.theme_manager.theme.colors
                btn.configure(
                    background=colors["accent"] if active else colors["section"],
                    activebackground=colors["accent_hover"] if active else colors["select_bg"],
                    foreground="#ffffff" if active else colors["fg"],
                    activeforeground="#ffffff" if active else colors["fg"],
                    relief="flat", borderwidth=0, width=1,
                    font=("Segoe UI", 10, "bold" if active else "normal"),
                    highlightthickness=1,
                    highlightbackground=colors["accent"] if context_active else colors["border"],
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        technical_log("Nie udało się odświeżyć oznaczenia aktywnej zakładki", e, "ui")

def _impl_normalize_setting_search_text(self, value):
    """FIX250X: normalizuje tekst dla wyszukiwarki ustawień."""
    try:
        import unicodedata
        s = str(value or "").strip().lower()
        s = unicodedata.normalize("NFKD", s)
        s = "".join(ch for ch in s if not unicodedata.combining(ch))
        for a, b in [("ł", "l"), ("Ł", "l"), ("/", " "), ("_", " "), ("-", " ")]:
            s = s.replace(a, b)
        return " ".join(s.split())
    except Exception:
        return str(value or "").strip().lower()

def _impl_register_setting_search_item(self, key, label, widget, extra=""):
    """FIX250X: rejestruje pole/etykietę do wyszukiwarki ustawień."""
    try:
        if widget is None:
            return
        if not hasattr(self, "setting_search_index"):
            self.setting_search_index = []
        key_s = str(key or "").strip()
        label_s = str(label or "").strip()
        extra_s = str(extra or "").strip()
        hay = " ".join(part for part in [label_s, key_s, extra_s] if part)
        self.setting_search_index.append({
            "key": key_s,
            "label": label_s or key_s,
            "widget": widget,
            "search": self.normalize_setting_search_text(hay),
        })
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_rebuild_setting_search_index_from_widgets(self):
    """FIX250X: uzupełnia indeks o przyciski, checkboxy i comboboksy bez ręcznej rejestracji."""
    try:
        existing = set()
        base_items = []
        for item in getattr(self, "setting_search_index", []):
            w = item.get("widget") if isinstance(item, dict) else None
            if w is None:
                continue
            try:
                if not w.winfo_exists():
                    continue
            except Exception:
                continue
            ident = (str(item.get("key", "")), str(item.get("label", "")), str(w))
            if ident in existing:
                continue
            existing.add(ident)
            base_items.append(item)
        self.setting_search_index = base_items

        nb = getattr(self, "notebook", None)
        if not nb:
            return
        for tab_id in nb.tabs():
            try:
                page = nb.nametowidget(tab_id) if isinstance(tab_id, str) else tab_id
            except Exception:
                page = tab_id
            for widget in self._walk_widgets_recursive(page):
                text = self._widget_search_text(widget)
                if not text:
                    continue
                norm = self.normalize_setting_search_text(text)
                if not norm:
                    continue
                ident = ("_widget", text, str(widget))
                if ident in existing:
                    continue
                existing.add(ident)
                self.setting_search_index.append({
                    "key": "",
                    "label": text,
                    "widget": widget,
                    "search": norm,
                })
    except Exception as e:
        technical_log("Nie udało się zbudować indeksu wyszukiwarki ustawień", e, "ui")

def _impl_run_setting_search(self, direction=1):
    """FIX250X: wyszukuje ustawienie po etykiecie, kluczu lub tekście przycisku."""
    try:
        query = self.setting_search_var.get().strip()
    except Exception:
        query = ""
    if not query:
        try:
            self.setting_search_status_var.set("Szukaj ustawień: wpisz nazwę pola")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return
    q = self.normalize_setting_search_text(query)
    self.rebuild_setting_search_index_from_widgets()
    matches = []
    for item in getattr(self, "setting_search_index", []):
        try:
            w = item.get("widget")
            if w is None or not w.winfo_exists():
                continue
            if q in item.get("search", ""):
                matches.append(item)
        except Exception:
            continue
    if not matches:
        self.setting_search_matches = []
        self.setting_search_match_pos = -1
        self.setting_search_status_var.set(f"Nie znaleziono: {query}")
        try:
            self.write_log(f"Szukaj ustawień: nie znaleziono '{query}'.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return

    same_query = getattr(self, "_last_setting_search_query", "") == q
    if not same_query or getattr(self, "setting_search_matches", []) != matches:
        self.setting_search_matches = matches
        self.setting_search_match_pos = 0 if direction >= 0 else len(matches) - 1
        self._last_setting_search_query = q
    else:
        self.setting_search_match_pos = (self.setting_search_match_pos + (1 if direction >= 0 else -1)) % len(matches)

    item = self.setting_search_matches[self.setting_search_match_pos]
    widget = item.get("widget")
    inner = self._select_tab_for_widget(widget)
    self._scroll_to_widget_in_tab(widget, inner)
    self._focus_and_flash_setting_widget(widget)
    label = item.get("label") or item.get("key") or query
    msg = f"Znaleziono {self.setting_search_match_pos + 1}/{len(matches)}: {label}"
    self.setting_search_status_var.set(msg)
    try:
        self.write_log("Szukaj ustawień: " + msg)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_clear_setting_search(self):
    """FIX250X: czyści pole wyszukiwania ustawień."""
    try:
        self.setting_search_var.set("")
        self.setting_search_status_var.set("Szukaj ustawień: wpisz nazwę pola")
        self.setting_search_matches = []
        self.setting_search_match_pos = -1
        self._last_setting_search_query = ""
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__project_hash_for_status(self):
    """FIX236C: stabilny skrót aktualnych parametrów projektu do statusu zapisu."""
    # R9.12: pasek statusu powstaje przed polami formularza; bez nich nie ma
    # czego haszować (wcześniej read_params() rzucał KeyError 'round_d').
    if not getattr(self, "entries", None):
        return None
    try:
        params = self.get_clean_project_params()
        # Wersja programu zmienia się między FIX-ami, więc nie powinna sama oznaczać projektu jako zmienionego.
        params.pop("_app_version", None)
        params.pop("_app_version_label", None)
        return json.dumps(params, sort_keys=True, ensure_ascii=False)
    except Exception:
        return None

def _impl_mark_project_snapshot_saved_for_status(self):
    """FIX236C/FIX253G: zapamiętuje stan projektu po zapisie lub wczytaniu.

    FIX253G dopisuje pełny snapshot, żeby raport mógł pokazać
    co zmieniło się od ostatniego zapisu/otwarcia projektu.
    """
    try:
        self._last_saved_project_hash = self._project_hash_for_status()
    except Exception:
        self._last_saved_project_hash = None
    try:
        self._last_saved_project_snapshot = self.make_project_snapshot()
    except Exception:
        self._last_saved_project_snapshot = None
    self.update_top_status_bar()

def _impl__set_status_badge_color(self, key, state):
    """FIX236C: proste kolory statusów bez wpływu na motyw aplikacji."""
    colors = {
        "ok": ("#d8f3dc", "#064b16"),
        "warn": ("#fff3cd", "#664d03"),
        "bad": ("#f8d7da", "#842029"),
        "info": ("#eaf2ff", "#084298"),
        "neutral": ("#eeeeee", "#333333"),
        "edit": ("#dbeafe", "#0f2f55"),
        "panel": ("#ede9fe", "#4c1d95"),
        "pcb": ("#dcfce7", "#14532d"),
        "audit": ("#fff3cd", "#664d03"),
    }
    try:
        bg, fg = colors.get(state, colors["neutral"])
        lbl = self.top_status_badges.get(key)
        if lbl is not None:
            lbl.configure(bg=bg, fg=fg)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_get_context_highlight_info(self):
    """FIX253N: zwraca opis aktywnego kontekstu edycji i docelowa zakladke."""
    try:
        multi = self.get_preview_multi_selection() if hasattr(self, "get_preview_multi_selection") else []
        if len(multi) >= 2:
            return {
                "text": f"Kontekst: grupa {len(multi)} elem.",
                "tab": None,
                "state": "edit",
                "hint": "Zaznaczono grupe elementow - mozna przesuwac razem."
            }
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    selected = getattr(self, "preview_selected_element", None)
    if isinstance(selected, dict):
        kind = str(selected.get("kind", "") or "").strip().lower()
        data = selected.get("data", {}) or {}
        if kind == "hole":
            idx = data.get("index")
            name = ""
            wall = ""
            try:
                if idx is not None and 0 <= int(idx) < len(self.holes):
                    item = self.holes[int(idx)]
                    name = str(item.get("name", "") or "")
                    wall = str(item.get("wall", "") or "")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            label = name or (f"#{int(idx) + 1}" if idx is not None else "otwor")
            suffix = f" / {wall}" if wall else ""
            return {"text": f"Kontekst: otwor {label}{suffix}", "tab": "Otwory", "state": "edit", "hint": "Aktywny otwor: pozycja, wymiar, sciana i tryb wyciecia."}
        if kind == "text":
            idx = data.get("index")
            label = ""
            try:
                if idx is not None and 0 <= int(idx) < len(self.text_items):
                    label = str(self.text_items[int(idx)].get("text", "") or "")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return {"text": f"Kontekst: napis {label or '#'}", "tab": "Napisy / tekst", "state": "edit", "hint": "Aktywny napis: tresc, rozmiar, glebokosc, pozycja i obrot."}
        if kind == "panel":
            side = str(data.get("side", "") or "").upper()
            return {"text": f"Kontekst: panel {side or 'FRONT/BACK'}", "tab": "Panele", "state": "panel", "hint": "Aktywny panel: wpust, ramka, grubosc, szyny i otwory panelowe."}
        if kind in ["pcb_board", "pcb_clip"]:
            return {"text": "Kontekst: PCB / mocowanie", "tab": "PCB", "state": "pcb", "hint": "Aktywne PCB: wymiary plytki, pozycja, slupki, wsuwanie i zatrzaski."}
        if kind == "post":
            post_id = str(data.get("post_id", "") or "").upper()
            return {"text": f"Kontekst: slupek {post_id or ''}".strip(), "tab": "Śruby / słupki", "state": "pcb", "hint": "Aktywny slupek: pozycja, srednica, wysokosc i otwor."}
        if kind == "display":
            return {"text": "Kontekst: wyswietlacz", "tab": "TFT", "state": "edit", "hint": "Aktywny TFT: okno, kieszen, wneka, ramka i mocowanie sa w jednej zakladce."}
        if kind in ["preview_view", "body_area"]:
            return {"text": "Kontekst: obudowa", "tab": "Obudowa", "state": "info", "hint": "Kliknieto obudowe lub widok modelu."}
        if kind == "lid_area":
            return {"text": "Kontekst: pokrywka", "tab": "Pokrywka", "state": "info", "hint": "Kliknieto pokrywke - edycja pokrywy i zamkniecia."}

    try:
        if getattr(self, "editing_hole_index", None) is not None:
            idx = int(self.editing_hole_index)
            if 0 <= idx < len(self.holes):
                item = self.holes[idx]
                return {"text": f"Kontekst: otwor {item.get('name', idx + 1)}", "tab": "Otwory", "state": "edit", "hint": "Aktywny otwor z listy."}
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if getattr(self, "editing_text_index", None) is not None:
            idx = int(self.editing_text_index)
            if 0 <= idx < len(self.text_items):
                item = self.text_items[idx]
                return {"text": f"Kontekst: napis {item.get('text', idx + 1)}", "tab": "Napisy / tekst", "state": "edit", "hint": "Aktywny napis z listy."}
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return {"text": "Kontekst: brak", "tab": None, "state": "neutral", "hint": "Wybierz element na podgladzie albo z listy, aby zobaczyc pasujace funkcje."}

def _impl_get_context_highlight_tab_title(self):
    try:
        return (self.get_context_highlight_info() or {}).get("tab")
    except Exception:
        return None

def _impl_update_context_highlight(self):
    """FIX253N: odswieza badge kontekstu i delikatne podswietlenie zakladki."""
    try:
        info = self.get_context_highlight_info()
        text = str(info.get("text", "Kontekst: brak") or "Kontekst: brak")
        if len(text) > 46:
            text = text[:43] + "..."
        self.top_status_context_var.set(text)
        self.top_status_context_hint_var.set(str(info.get("hint", "") or ""))
        state = str(info.get("state", "neutral") or "neutral")
        colors = {
            "edit": ("#dbeafe", "#1d4ed8", "#0f2f55", "#eff6ff", "#1e3a8a"),
            "panel": ("#ede9fe", "#7c3aed", "#4c1d95", "#f5f3ff", "#4c1d95"),
            "pcb": ("#dcfce7", "#16a34a", "#14532d", "#f0fdf4", "#14532d"),
            "info": ("#e0f2fe", "#0284c7", "#075985", "#f0f9ff", "#075985"),
            "audit": ("#fef3c7", "#d97706", "#78350f", "#fffbeb", "#78350f"),
            "neutral": ("#e2e8f0", "#94a3b8", "#0f172a", "#f8fafc", "#334155"),
        }
        title_bg, border, title_fg, hint_bg, hint_fg = colors.get(state, colors["neutral"])
        self._set_status_badge_color("context", state)
        try:
            frame = getattr(self, "context_highlight_frame", None)
            if frame is not None:
                frame.configure(bg=hint_bg, highlightbackground=border, highlightcolor=border)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            hint_label = getattr(self, "context_highlight_hint_label", None)
            if hint_label is not None:
                hint_label.configure(bg=hint_bg, fg=hint_fg)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            badge = self.top_status_badges.get("context")
            if badge is not None:
                badge.configure(bg=title_bg, fg=title_fg)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.update_active_tab_marker()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__short_file_label_for_status(self, name, max_len=None):
    """FIX278W170: zwraca pełną nazwę pliku w górnym pasku statusu.

    Wcześniejszy limit 34 znaków skracał nazwę niezależnie od rzeczywistej
    szerokości pola. Pole projektu jest teraz rozciągliwe, dlatego nie
    obcinamy tekstu programowo — system wykorzystuje całą dostępną szerokość.
    Parametr ``max_len`` pozostaje tylko dla zgodności ze starszym kodem.
    """
    try:
        return str(name or "brak")
    except Exception:
        return "brak"

def _impl_show_help_window(self):
    """Otwiera wbudowaną instrukcję CaseLab 3D z wyszukiwarką."""
    try:
        existing = getattr(self, "help_window", None)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_force()
            return

        win = tk.Toplevel(self)
        self.help_window = win
        win.title(f"Pomoc — {APP_NAME}")
        win.geometry("1080x760")
        win.minsize(760, 520)
        try:
            win.transient(self)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        top = ttk.Frame(win, padding=(10, 8, 10, 6))
        top.pack(fill="x")
        ttk.Label(top, text="Pomoc CaseLab 3D", font=("Segoe UI", 13, "bold")).pack(side="left")

        search_var = tk.StringVar()
        ttk.Label(top, text="Szukaj:").pack(side="left", padx=(22, 4))
        search_entry = ttk.Entry(top, textvariable=search_var, width=32)
        search_entry.pack(side="left", padx=(0, 4))

        body = ttk.Frame(win, padding=(10, 0, 10, 8))
        body.pack(fill="both", expand=True)
        text = tk.Text(
            body,
            wrap="word",
            undo=False,
            font=("Segoe UI", 10),
            padx=12,
            pady=10,
            spacing1=1,
            spacing3=3
        )
        scroll = ttk.Scrollbar(body, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        text.insert("1.0", CASELAB_HELP_TEXT.strip() + "\n")
        text.tag_configure("found", background="#fff2a8")
        text.configure(state="disabled")

        status_var = tk.StringVar(value="Wpisz słowo lub nazwę opcji, aby przeszukać instrukcję.")
        bottom = ttk.Frame(win, padding=(10, 0, 10, 10))
        bottom.pack(fill="x")
        ttk.Label(bottom, textvariable=status_var, foreground="#555555").pack(side="left", fill="x", expand=True)

        def search_help(_event=None):
            query = search_var.get().strip()
            text.configure(state="normal")
            text.tag_remove("found", "1.0", "end")
            if not query:
                text.configure(state="disabled")
                status_var.set("Wpisz słowo lub nazwę opcji, aby przeszukać instrukcję.")
                return
            count = 0
            start = "1.0"
            first = None
            while True:
                pos = text.search(query, start, stopindex="end", nocase=True)
                if not pos:
                    break
                end = f"{pos}+{len(query)}c"
                text.tag_add("found", pos, end)
                if first is None:
                    first = pos
                count += 1
                start = end
            text.configure(state="disabled")
            if first:
                text.see(first)
                text.mark_set("insert", first)
                status_var.set(f"Znaleziono: {count}")
            else:
                status_var.set("Nie znaleziono podanego tekstu.")

        def copy_all():
            try:
                self.clipboard_clear()
                self.clipboard_append(CASELAB_HELP_TEXT.strip())
                status_var.set("Instrukcja została skopiowana do schowka.")
            except Exception as exc:
                self.log_exception("copy_help_to_clipboard", exc)

        ttk.Button(top, text="Szukaj", command=search_help).pack(side="left", padx=(0, 4))
        ttk.Button(top, text="Wyczyść", command=lambda: (search_var.set(""), search_help())).pack(side="left")
        ttk.Button(bottom, text="Kopiuj całość", command=copy_all).pack(side="right", padx=(4, 0))
        ttk.Button(bottom, text="Zamknij", command=win.destroy).pack(side="right")

        search_entry.bind("<Return>", search_help)
        search_entry.bind("<Escape>", lambda _e: (search_var.set(""), search_help()))
        win.bind("<Control-f>", lambda _e: (search_entry.focus_set(), search_entry.select_range(0, "end")))
        win.bind("<Escape>", lambda _e: win.destroy())
        search_entry.focus_set()
    except Exception as exc:
        self.log_exception("show_help_window", exc)
        messagebox.showerror("Pomoc", f"Nie udało się otworzyć pomocy:\n{exc}")

def _impl_get_panel_lid_status_summary(self):
    """FIX252U: krótki opis FRONT/BACK: dół, góra i limit pokrywki do paska statusu."""
    try:
        lim = self.get_panel_lid_clearance_limits()
        _fmt = lim.get("fmt", lambda v: str(v))
        z_min = float(lim.get("z_min", 0.0) or 0.0)
        z_max = float(lim.get("z_max", 0.0) or 0.0)
        lid_style = str(lim.get("lid_style", "flat"))
        lid_block = float(lim.get("lid_block", 0.0) or 0.0)
        top_clear = float(lim.get("top_clear", 0.0) or 0.0)
        two_halves_mode = bool(lim.get("two_halves_mode", False))
        upper_roof = float(lim.get("upper_roof", 0.0) or 0.0)
        parts = []
        status = "ok"
        active = 0
        for side, side_l, z_key, h_key in [
            ("F", "front", "front_panel_z", "front_panel_h"),
            ("B", "back", "back_panel_z", "back_panel_h"),
        ]:
            try:
                var = getattr(self, f"{side_l}_panel_enabled_var", None)
                if var is not None and not bool(var.get()):
                    continue
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            z = self.get_entry_float(z_key, 0.0)
            h = self.get_entry_float(h_key, 0.0)
            if h <= 0:
                continue
            active += 1
            bot = z - h / 2.0
            top = z + h / 2.0
            bad_low = bot < z_min - 0.01
            bad_high = top > z_max + 0.01
            if bad_low or bad_high:
                status = "warn"
            mark = "!" if (bad_low or bad_high) else "OK"
            parts.append(f"{side}:{_fmt(bot)}-{_fmt(top)} {mark}")
        if active == 0 or not parts:
            return "Panele: brak aktywnych FRONT/BACK", "neutral"
        lid_txt = f"limit {_fmt(z_min)}-{_fmt(z_max)}"
        if lid_style == "inner_rim" and lid_block > 0:
            lid_txt += f"; LID {_fmt(lid_block)}+{_fmt(top_clear)}"
        else:
            lid_txt += f"; luz {_fmt(top_clear)}"
        return "Panele: " + " | ".join(parts) + " | " + lid_txt, status
    except Exception:
        return "Panele: ?", "neutral"

def _impl_update_top_status_bar(self):
    """FIX236C: odświeża górny pasek: plik, zapis, PNG, preview, STL, OpenSCAD."""
    try:
        # Plik projektu — bez tytułu projektu, tylko nazwa pliku JSON.
        file_name = "brak"
        try:
            if getattr(self, "current_project_path", None):
                file_name = Path(self.current_project_path).name
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.top_status_project_var.set(f"Plik: {self._short_file_label_for_status(file_name)}")
        self._set_status_badge_color("project", "info" if getattr(self, "current_project_path", None) else "neutral")

        # Zapis / niezapisane zmiany
        current_hash = self._project_hash_for_status()
        saved_hash = getattr(self, "_last_saved_project_hash", None)
        if not getattr(self, "current_project_path", None):
            # R9.6A: nowy projekt to stan informacyjny, nie ostrzeżenie.
            self.top_status_save_var.set("Zapis: nowy")
            self._set_status_badge_color("save", "info")
        elif saved_hash and current_hash == saved_hash:
            self.top_status_save_var.set("Zapis: OK")
            self._set_status_badge_color("save", "ok")
        else:
            self.top_status_save_var.set("Zapis: zmiany")
            self._set_status_badge_color("save", "warn")

        # PNG galerii i PNG podglądu
        png_count = 0
        preview_count = 0
        try:
            png_cat = self.get_png_output_category_status()
            png_count = len(png_cat.get("viewset_existing", []))
            preview_count = len(png_cat.get("preview_existing", []))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # R9.6A: „jeszcze nie wykonano” nie jest błędem. Kolor ostrzegawczy
        # pojawia się dopiero wtedy, gdy istnieje częściowy wynik lub oczekiwany
        # artefakt nie został utworzony.
        if png_count >= 6:
            self.top_status_png_var.set("PNG: 6/6")
            self._set_status_badge_color("png", "ok")
        elif png_count > 0:
            self.top_status_png_var.set(f"PNG: {png_count}/6")
            self._set_status_badge_color("png", "warn")
        else:
            self.top_status_png_var.set("PNG: niewygenerowane")
            self._set_status_badge_color("png", "neutral")

        self.top_status_preview_var.set("Podgląd: gotowy" if preview_count else "Podgląd: brak")
        self._set_status_badge_color("preview", "ok" if preview_count else "neutral")

        # STL — rozróżniamy brak eksportu od nieudanego/niekompletnego eksportu.
        stl_ok = False
        stl_state = "neutral"
        stl_text = "STL: niewygenerowany"
        try:
            scad_path = self.get_latest_scad_file_for_png_bat()
            out_dir = self.get_output_dir_safe()
            if scad_path is not None:
                stl_path = out_dir / f"{Path(scad_path).stem}.stl"
                if stl_path.exists():
                    if stl_path.stat().st_size > 0:
                        stl_ok = True
                        stl_state = "ok"
                        stl_text = "STL: OK"
                    else:
                        stl_state = "bad"
                        stl_text = "STL: błąd"
                else:
                    stl_state = "warn"
                    stl_text = "STL: brak"
        except Exception:
            stl_state = "bad"
            stl_text = "STL: błąd statusu"
        self.top_status_stl_var.set(stl_text)
        self._set_status_badge_color("stl", stl_state)

        # OpenSCAD — brak konfiguracji jest ostrzeżeniem funkcjonalnym,
        # a czerwień rezerwujemy dla zapisanej, lecz nieprawidłowej ścieżki.
        openscad_ok = False
        openscad_configured = ""
        try:
            exe = self.load_openscad_exe_path()
            openscad_ok = bool(exe and Path(exe).exists())
        except Exception:
            openscad_ok = False
        try:
            if hasattr(self, "openscad_path_var"):
                openscad_configured = str(self.openscad_path_var.get() or "").strip()
            if not openscad_configured and hasattr(self, "load_openscad_config_data"):
                cfg = self.load_openscad_config_data() or {}
                openscad_configured = str(cfg.get("openscad_exe", "") or "").strip()
        except Exception:
            openscad_configured = ""

        if openscad_ok:
            self.top_status_openscad_var.set("OpenSCAD: OK")
            self._set_status_badge_color("openscad", "ok")
        elif openscad_configured:
            self.top_status_openscad_var.set("OpenSCAD: ścieżka błędna")
            self._set_status_badge_color("openscad", "bad")
        else:
            self.top_status_openscad_var.set("OpenSCAD: niewskazany")
            self._set_status_badge_color("openscad", "warn")

        # FIX252U: skrót położenia paneli względem dna i strefy wpuszczonej pokrywki.
        try:
            panel_summary, panel_status = self.get_panel_lid_status_summary()
            self.top_status_panel_lid_var.set(panel_summary)
            self._set_status_badge_color("panel_lid", panel_status)
        except Exception:
            self.top_status_panel_lid_var.set("Panele: ?")
            self._set_status_badge_color("panel_lid", "neutral")

        # Podpowiedź robocza. R9.6A: komunikat opisuje następny krok, ale
        # nie sugeruje awarii funkcji, która nie jest potrzebna do projektowania.
        if not getattr(self, "current_project_path", None):
            hint = "Nowy projekt — zapisz plik, gdy chcesz zachować zmiany."
        elif not openscad_ok and openscad_configured:
            hint = "OpenSCAD: zapisana ścieżka jest nieprawidłowa — wskaż openscad.exe w zakładce Eksport."
        elif not openscad_ok:
            hint = "OpenSCAD niewskazany — projektowanie działa normalnie; ustaw go przed eksportem STL/PNG."
        elif png_count == 0 and stl_state == "neutral":
            hint = "Projekt gotowy do pracy; STL/PNG nie były jeszcze generowane."
        elif png_count < 6 and not stl_ok:
            hint = "Eksport rozpoczęty: uzupełnij PNG i STL zgodnie z potrzebą."
        elif png_count < 6:
            hint = "STL jest gotowy; wygeneruj komplet PNG galerii, jeśli potrzebujesz podglądu HTML."
        elif not stl_ok:
            hint = "PNG galerii jest gotowe; wygeneruj STL, jeśli potrzebujesz pliku do druku."
        else:
            hint = "Eksport kompletny: PNG 6/6 i STL OK."
        self.top_status_hint_var.set(hint)
        self.update_context_highlight()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_get_undo_status_text(self):
    """FIX238ZC: krótki opis, co można cofnąć/ponowić."""
    try:
        undo_value = getattr(self, "param_value_undo_stack", []) or []
        redo_value = getattr(self, "param_value_redo_stack", []) or []
        undo_snap = getattr(self, "undo_stack", []) or []
        redo_snap = getattr(self, "redo_stack", []) or []

        def short_label(item):
            try:
                if isinstance(item, dict):
                    txt = str(item.get("label") or item.get("key") or "zmiana")
                else:
                    txt = str(item or "zmiana")
                txt = txt.replace("edycja parametru: ", "")
                txt = txt.replace("edycja parametru", "parametr")
                return txt if len(txt) <= 22 else (txt[:19] + "...")
            except Exception:
                return "zmiana"

        if undo_value:
            undo_txt = short_label(undo_value[-1])
            undo_count = len(undo_value) + len(undo_snap)
        elif undo_snap:
            undo_txt = short_label(undo_snap[-1])
            undo_count = len(undo_snap)
        else:
            undo_txt = "pusto"
            undo_count = 0

        if redo_value:
            redo_txt = short_label(redo_value[-1])
            redo_count = len(redo_value) + len(redo_snap)
        elif redo_snap:
            redo_txt = short_label(redo_snap[-1])
            redo_count = len(redo_snap)
        else:
            redo_txt = "pusto"
            redo_count = 0

        if undo_count:
            left = f"Cofnij: {undo_txt} ({undo_count})"
        else:
            left = "Cofnij: pusto"
        if redo_count:
            right = f"Ponów: {redo_txt} ({redo_count})"
        else:
            right = "Ponów: pusto"
        return left + " | " + right
    except Exception:
        return "Cofnij: ? | Ponów: ?"

def _impl_update_undo_status_bar(self):
    """FIX238ZC: odświeża etykietę i stan przycisków Cofnij/Ponów."""
    try:
        if hasattr(self, "undo_status_var"):
            self.undo_status_var.set(self.get_undo_status_text())

        undo_count = len(getattr(self, "param_value_undo_stack", []) or []) + len(getattr(self, "undo_stack", []) or [])
        redo_count = len(getattr(self, "param_value_redo_stack", []) or []) + len(getattr(self, "redo_stack", []) or [])

        for btn in getattr(self, "undo_buttons", []) or []:
            try:
                btn.configure(state=("normal" if undo_count else "disabled"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        for btn in getattr(self, "redo_buttons", []) or []:
            try:
                btn.configure(state=("normal" if redo_count else "disabled"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_set_status_message(self, text: str) -> None:
    """Ustawia wspólny komunikat statusu aplikacji bez ryzyka braku zmiennej Tk."""
    message = "" if text is None else str(text)
    var = getattr(self, "top_status_hint_var", None)
    if var is None:
        var = getattr(self, "status_var", None)
    if var is not None:
        try:
            var.set(message)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


class AppStatusSearchController:
    """Koordynuje stan UI, wyszukiwanie ustawień i paski statusu."""

    def __init__(self, app):
        self.app = app

    def run_startup_healthcheck(self):
        _sync_app_globals(self.app)
        return _impl_run_startup_healthcheck(self.app)

    def get_responsive_layout_status(self):
        _sync_app_globals(self.app)
        return _impl_get_responsive_layout_status(self.app)

    def update_active_tab_marker(self):
        _sync_app_globals(self.app)
        return _impl_update_active_tab_marker(self.app)

    def normalize_setting_search_text(self, value):
        _sync_app_globals(self.app)
        return _impl_normalize_setting_search_text(self.app, value)

    def register_setting_search_item(self, key, label, widget, extra=''):
        _sync_app_globals(self.app)
        return _impl_register_setting_search_item(self.app, key, label, widget, extra)

    def rebuild_setting_search_index_from_widgets(self):
        _sync_app_globals(self.app)
        return _impl_rebuild_setting_search_index_from_widgets(self.app)

    def run_setting_search(self, direction=1):
        _sync_app_globals(self.app)
        return _impl_run_setting_search(self.app, direction)

    def clear_setting_search(self):
        _sync_app_globals(self.app)
        return _impl_clear_setting_search(self.app)

    def _project_hash_for_status(self):
        _sync_app_globals(self.app)
        return _impl__project_hash_for_status(self.app)

    def mark_project_snapshot_saved_for_status(self):
        _sync_app_globals(self.app)
        return _impl_mark_project_snapshot_saved_for_status(self.app)

    def _set_status_badge_color(self, key, state):
        _sync_app_globals(self.app)
        return _impl__set_status_badge_color(self.app, key, state)

    def get_context_highlight_info(self):
        _sync_app_globals(self.app)
        return _impl_get_context_highlight_info(self.app)

    def get_context_highlight_tab_title(self):
        _sync_app_globals(self.app)
        return _impl_get_context_highlight_tab_title(self.app)

    def update_context_highlight(self):
        _sync_app_globals(self.app)
        return _impl_update_context_highlight(self.app)

    def _short_file_label_for_status(self, name, max_len=None):
        _sync_app_globals(self.app)
        return _impl__short_file_label_for_status(self.app, name, max_len)

    def show_help_window(self):
        _sync_app_globals(self.app)
        return _impl_show_help_window(self.app)

    def get_panel_lid_status_summary(self):
        _sync_app_globals(self.app)
        return _impl_get_panel_lid_status_summary(self.app)

    def update_top_status_bar(self):
        _sync_app_globals(self.app)
        return _impl_update_top_status_bar(self.app)

    def get_undo_status_text(self):
        _sync_app_globals(self.app)
        return _impl_get_undo_status_text(self.app)

    def update_undo_status_bar(self):
        _sync_app_globals(self.app)
        return _impl_update_undo_status_bar(self.app)

    def set_status_message(self, text: str) -> None:
        _sync_app_globals(self.app)
        return _impl_set_status_message(self.app, text)
