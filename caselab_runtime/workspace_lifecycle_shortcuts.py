# -*- coding: utf-8 -*-
"""FIX278W1480 — cykl życia przestrzeni roboczej i skróty klawiszowe.

Implementacje otrzymują bezpośrednio instancję CaseLabApp, dzięki czemu
zachowują rodzicielstwo Tkinter, widżety, konfigurację i kolejność callbacków.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
import importlib
import json
from datetime import datetime
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import filedialog as filedialog

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.ui_bridge import ui_symbol as _r911_ui_symbol
normalize_geometry = _r911_ui_symbol("caselab_ui.window_geometry", "normalize_geometry")
parse_geometry = _r911_ui_symbol("caselab_ui.window_geometry", "parse_geometry")
from caselab_runtime.app_port import app_symbols
(
    APP_VERSION_LABEL,
    PROJECT_RECOVERY_DIR,
    UNTITLED_RECOVERY_NAME,
    technical_log,
) = app_symbols(
    __name__,
    "APP_VERSION_LABEL",
    "PROJECT_RECOVERY_DIR",
    "UNTITLED_RECOVERY_NAME",
    "technical_log",
)


def _main_module(app):
    return importlib.import_module(app.__class__.__module__)


def _sync_app_globals(app):
    """R9.11C: powiąż symbole zadeklarowane przez app_symbols (bez kopiowania
    całej przestrzeni nazw aplikacji do globals() tego modułu)."""
    from caselab_runtime.app_port import ensure_app_symbols_bound

    ensure_app_symbols_bound(app)


def _impl_check_untitled_recovery_on_startup(self):
    """Proponuje odzyskanie projektu, który nie zdążył otrzymać nazwy pliku."""
    try:
        recovery = PROJECT_RECOVERY_DIR / UNTITLED_RECOVERY_NAME
        if not recovery.exists() or getattr(self, "current_project_path", None):
            return
        answer = messagebox.askyesnocancel(
            "Odzyskiwanie projektu bez nazwy",
            "Znaleziono automatycznie zapisany projekt, który nie został jeszcze ręcznie zapisany.\n\n"
            "Tak — odzyskaj projekt bez nazwy\n"
            "Nie — usuń autosave i rozpocznij pusty projekt\n"
            "Anuluj — pozostaw plik odzyskiwania na później",
            parent=self,
        )
        if answer is None:
            return
        if not answer:
            self.remove_project_recovery_file(None)
            return
        self.restore_untitled_recovery(recovery)
    except Exception as e:
        try:
            self.log_exception("check_untitled_recovery_on_startup", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_restore_untitled_recovery(self, recovery_path):
    """Wczytuje autosave projektu bez nazwy, pozostawiając status niezapisany."""
    try:
        recovery_path = Path(recovery_path)
        params = json.loads(recovery_path.read_text(encoding="utf-8"))
        if not isinstance(params, dict):
            raise ValueError("Plik odzyskiwania nie zawiera poprawnego projektu JSON.")
        if params.get("_type") == "CaseLab3D_project_wrapper" and isinstance(params.get("params"), dict):
            params = params["params"]

        # FIX278W55: projekt bez nazwy również może mieć własny katalog zasobów
        # obok pliku BEZ_NAZWY.autosave.caselab.json.
        params = self.resolve_project_asset_paths_after_load(params, recovery_path)

        loaded_edit_lock = bool(params.get("_project_edit_locked", False))
        raw_project_views = params.get("_preview_project_camera_bookmarks", {})
        self.project_preview_camera_bookmarks = dict(raw_project_views) if isinstance(raw_project_views, dict) else {}
        raw_last_view = params.get("_preview_last_view", None)
        self.project_preview_last_view = dict(raw_last_view) if isinstance(raw_last_view, dict) else None

        self.apply_params(params)
        # R9.9.1: przejście blokady musi najpierw odtworzyć poprzednie stany
        # kontrolek, inaczej po odzyskaniu projektu UI może pozostać disabled.
        self.refresh_project_edit_lock_state(loaded_edit_lock)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.param_value_undo_stack.clear()
        self.param_value_redo_stack.clear()
        self.set_current_project_path(None)
        self.set_project_title("Odzyskany projekt bez nazwy")
        self._last_saved_project_hash = "__RECOVERED_UNTITLED_REQUIRES_MANUAL_SAVE__"
        self.refresh_holes_tree()
        if hasattr(self, "texts_tree"):
            self.refresh_texts_tree()
        if self.project_preview_last_view:
            view = self.project_preview_last_view
            self.main_preview_zoom_factor = max(0.25, min(4.0, float(view.get("zoom", 1.0))))
            self.main_preview_pan_x = float(view.get("pan_x", 0.0))
            self.main_preview_pan_y = float(view.get("pan_y", 0.0))
            self.update_main_preview_zoom_label()
        self.refresh_project_preview_camera_bookmark_menu()
        self.draw_preview()
        self.write_log(f"ODZYSKIWANIE: przywrócono projekt bez nazwy: {recovery_path}")
        messagebox.showinfo(
            "Projekt odzyskany",
            "Przywrócono projekt bez nazwy.\n\nUżyj Zapisz lub Zapisz jako, aby nadać mu nazwę i zachować go jako zwykły projekt.",
            parent=self,
        )
        return True
    except Exception as e:
        self.log_exception("restore_untitled_recovery", e)
        messagebox.showerror("Błąd odzyskiwania", str(e), parent=self)
        return False

def _impl__window_virtual_screen_bounds(self):
    """Zwraca obszar pulpitu widziany przez Tk; działa także z przesuniętym pulpitem."""
    try:
        x = int(self.winfo_vrootx())
        y = int(self.winfo_vrooty())
        width = int(self.winfo_vrootwidth())
        height = int(self.winfo_vrootheight())
        if width > 300 and height > 300:
            return x, y, width, height
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return 0, 0, max(1024, int(self.winfo_screenwidth())), max(680, int(self.winfo_screenheight()))

def _impl_apply_saved_window_geometry(self):
    """W550: przywraca okno, ale nie pozwala otworzyć go poza dostępnym pulpitem."""
    try:
        layout = self.get_window_layout_config()
        geometry = str(layout.get("normal_geometry") or layout.get("geometry") or "1500x900").strip()
        sx, sy, sw, sh = self._window_virtual_screen_bounds()
        safe_geometry = normalize_geometry(
            geometry, screen_x=sx, screen_y=sy, screen_width=sw, screen_height=sh,
            min_width=1024, min_height=680, margin=24,
        )
        self.geometry(safe_geometry)
        layout["normal_geometry"] = safe_geometry
        layout["geometry_restore_version"] = 1

        state = str(layout.get("window_state", "normal")).strip().lower()
        if bool(layout.get("maximized", False)):
            state = "zoomed"
        if state in {"iconic", "withdrawn"}:
            state = "normal"
        if state in {"zoomed", "normal"}:
            self.after(150, lambda s=state: self._safe_set_window_state(s))
    except Exception as e:
        self.log_exception("apply_saved_window_geometry", e)

def _impl__safe_set_window_state(self, state):
    """Bezpiecznie ustawia stan okna, jeśli system go obsługuje."""
    try:
        if state == "zoomed":
            self.state("zoomed")
        elif state == "normal":
            self.state("normal")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__safe_get_window_state(self, win=None):
    """Zwraca normal/zoomed/iconic bez wywracania programu na różnych systemach."""
    try:
        target = win if win is not None else self
        state = str(target.state()).strip().lower()
        if state in ["zoomed", "iconic", "withdrawn"]:
            return state
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return "normal"

def _impl_fit_window_to_current_screen(self, event=None):
    """FIX278W560: dopasowuje normalne okno do aktualnego pulpitu."""
    try:
        self._safe_set_window_state("normal")
        self.update_idletasks()
        sx, sy, sw, sh = self._window_virtual_screen_bounds()
        current = str(self.geometry())
        safe = normalize_geometry(
            current, screen_x=sx, screen_y=sy, screen_width=sw, screen_height=sh,
            min_width=1024, min_height=680, margin=24,
        )
        self.geometry(safe)
        self.update_idletasks()
        self.save_window_layout()
        self.write_log("UI: dopasowano okno do aktualnego ekranu.")
    except Exception as exc:
        self.log_exception("fit_window_to_current_screen", exc)
    return "break"

def _impl_center_window_on_current_screen(self, event=None):
    """FIX278W560: centruje okno, zachowując jego bezpieczny rozmiar."""
    try:
        self._safe_set_window_state("normal")
        self.update_idletasks()
        sx, sy, sw, sh = self._window_virtual_screen_bounds()
        safe = normalize_geometry(
            str(self.geometry()), screen_x=sx, screen_y=sy,
            screen_width=sw, screen_height=sh, min_width=1024, min_height=680, margin=24,
        )
        bounds = parse_geometry(safe)
        if bounds is None:
            return "break"
        x = sx + max(0, (sw - bounds.width) // 2)
        y = sy + max(0, (sh - bounds.height) // 2)
        centered = f"{bounds.width}x{bounds.height}{x:+d}{y:+d}"
        self.geometry(centered)
        self.update_idletasks()
        self.save_window_layout()
        self.write_log("UI: wyśrodkowano okno na aktualnym ekranie.")
    except Exception as exc:
        self.log_exception("center_window_on_current_screen", exc)
    return "break"

def _impl_get_current_tab_title(self):
    """Zwraca nazwę aktualnej zakładki Notebook."""
    try:
        notebook = getattr(self, "notebook", None)
        if notebook is None:
            return ""
        selected = notebook.select()
        if not selected:
            return ""
        return str(notebook.tab(selected, "text"))
    except Exception:
        return ""

def _impl__clean_tab_title(self, title):
    """FIX238F: usuwa znaczniki/fallbacki z tytułu zakładki."""
    try:
        txt = str(title).strip()
        while txt.startswith("●"):
            txt = txt[1:].strip()
        return txt
    except Exception:
        return str(title)

def _impl_select_tab_by_title(self, title):
    """Przełącza Notebook na zakładkę po widocznej nazwie."""
    try:
        notebook = getattr(self, "notebook", None)
        if notebook is None or not title:
            return False
        wanted = self._clean_tab_title(title)
        base = getattr(self, "_notebook_tab_base_titles", {})
        for tab_id in notebook.tabs():
            current = base.get(str(tab_id), notebook.tab(tab_id, "text"))
            if self._clean_tab_title(current) == wanted:
                notebook.select(tab_id)
                try:
                    registry = getattr(self, "lazy_tabs", None)
                    if registry is not None:
                        registry.ensure_page(tab_id)
                except Exception as exc:
                    technical_log("Nie udało się zbudować wybranej zakładki", exc, "ui")
                notebook.update_idletasks()
                self.update_active_tab_marker()
                return True
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return False

def _impl_apply_saved_selected_tab(self):
    """Przywraca ostatnio wybraną zakładkę."""
    try:
        layout = self.get_window_layout_config()
        title = layout.get("selected_tab", "")
        if title:
            self._restoring_layout = True
            self.select_tab_by_title(title)
            self._restoring_layout = False
    except Exception:
        self._restoring_layout = False

def _impl_apply_saved_or_default_sash(self, paned, attempt=0):
    """Przywraca separator opcji/podglądu albo ustawia domyślny."""
    try:
        layout = self.get_window_layout_config()
        saved = layout.get("main_sash", None)
        saved_ratio = layout.get("main_sash_ratio", None)
        width = int(paned.winfo_width())

        if width < 900 and attempt < 20:
            self.after(100, lambda: self.apply_saved_or_default_sash(paned, attempt + 1))
            return

        # W540: preferujemy proporcję separatora. Jest odporna na zmianę
        # monitora, rozdzielczości i skalowania DPI. Stary zapis pikselowy
        # pozostaje zgodnym fallbackiem dla konfiguracji z W520 i starszych.
        ratio = None
        try:
            ratio = float(saved_ratio)
            if not 0.16 <= ratio <= 0.46:
                ratio = None
        except Exception:
            ratio = None

        if ratio is not None:
            min_pos = 290
            max_pos = max(min_pos, min(300, width - 560))
            pos = max(min_pos, min(int(round(width * ratio)), max_pos))
            paned.sashpos(0, pos)
        elif isinstance(saved, int) and saved > 120:
            # Zgodność ze starszą konfiguracją zapisaną wyłącznie w pikselach.
            min_pos = 290
            max_pos = max(min_pos, min(300, width - 560))
            pos = max(min_pos, min(saved, max_pos))
            paned.sashpos(0, pos)
        else:
            self._set_initial_sash_positions(paned, 99)
        try:
            manager = getattr(self, "responsive_layout", None)
            if manager is not None:
                manager.set_preferred_sash(int(paned.sashpos(0)), max(1, width))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.after(250, self.save_window_layout)
    except Exception:
        self._set_initial_sash_positions(paned, 99)
        self.after(250, self.save_window_layout)

def _impl__start_responsive_layout(self):
    """W540: uruchamia responsywny układ po odtworzeniu profilu separatora."""
    try:
        manager = getattr(self, "responsive_layout", None)
        pane = getattr(self, "main_paned", None)
        if manager is None or pane is None:
            return
        manager.start(initial_sash=int(pane.sashpos(0)))
    except Exception as exc:
        technical_log("Nie udało się uruchomić responsywnego układu", exc, "ui")

def _impl_build_custom_tab_button_bar(self):
    """Delegat budowania paska nawigacji zakładek do caselab_ui."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    build_custom_tab_button_bar = _runtime_ui_symbol("caselab_ui.tab_navigation_bar", "build_custom_tab_button_bar")
    return build_custom_tab_button_bar(self, technical_log)

def _impl_on_notebook_tab_changed(self, event=None):
    """Buduje zakładkę przy pierwszym wejściu, zapisuje wybór i odświeża marker."""
    try:
        registry = getattr(self, "lazy_tabs", None)
        if registry is not None:
            registry.ensure_selected()
    except Exception as exc:
        technical_log("Nie udało się zbudować leniwej zakładki", exc, "ui")
    self.update_active_tab_marker()
    if getattr(self, "_restoring_layout", False):
        return
    self.schedule_layout_save()

def _impl_confirm_replace_current_project(self, operation_label="otwarciem innego projektu"):
    """Chroni bieżący projekt przed utratą zmian przy Nowy/Otwórz/Ostatnie.

    Zwraca True, gdy operacja zastępująca projekt może być kontynuowana.
    Anulowanie okna lub nieudany zapis zwraca False i pozostawia projekt bez zmian.
    """
    try:
        self.commit_active_parameter_edit_for_undo()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if not self.commit_pending_element_editors(
        f"Przed {operation_label}", parent=self, interactive=False
    ):
        return False

    if not self.has_unsaved_project_changes():
        return True

    answer = messagebox.askyesnocancel(
        "Niezapisane zmiany",
        "W bieżącym projekcie wykryto zmiany od ostatniego zapisu.\n\n"
        f"Czy zapisać projekt przed {operation_label}?\n\n"
        "Tak — zapisz i kontynuuj\n"
        "Nie — odrzuć zmiany i kontynuuj\n"
        "Anuluj — pozostaw bieżący projekt",
        parent=self,
    )
    if answer is None:
        try:
            self.write_log(f"Anulowano operację przed {operation_label}: bieżący projekt pozostał otwarty.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False
    if answer:
        saved_path = self.save_project()
        if not saved_path:
            try:
                self.write_log(f"Operacja przed {operation_label} zatrzymana: projektu nie zapisano.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False
    return True

def _impl_has_unsaved_project_changes(self):
    """Zwraca True, gdy bieżący stan różni się od ostatniego zapisu/otwarcia."""
    try:
        current_hash = self._project_hash_for_status()
        saved_hash = getattr(self, "_last_saved_project_hash", None)
        # FIX278W52: stany odzyskane muszą pozostać oznaczone jako niezapisane
        # nawet wtedy, gdy nie zawierają jeszcze otworów/napisów ani historii Undo.
        if isinstance(saved_hash, str) and saved_hash.startswith("__"):
            return True
        if not getattr(self, "current_project_path", None):
            # Nowy projekt uznajemy za zmieniony tylko wtedy, gdy ma realną zawartość
            # inną od punktu startowego albo użytkownik wykonał operację edycyjną.
            return bool(getattr(self, "holes", [])) or bool(getattr(self, "text_items", [])) or bool(getattr(self, "undo_stack", [])) or bool(getattr(self, "param_value_undo_stack", []))
        return not saved_hash or current_hash != saved_hash
    except Exception:
        return True

def _impl__widget_is_descendant_of(self, widget, ancestor):
    try:
        current = widget
        while current is not None:
            if current is ancestor:
                return True
            parent_name = current.winfo_parent()
            if not parent_name:
                break
            current = current.nametowidget(parent_name)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return False

def _impl__iter_all_widgets(self, root=None):
    root = root or self
    try:
        children = list(root.winfo_children())
    except Exception:
        children = []
    for child in children:
        yield child
        yield from self._iter_all_widgets(child)

def _impl_apply_project_edit_lock(self):
    """Włącza/wyłącza blokadę kontrolek edycyjnych bez blokowania operacji plikowych."""
    locked = bool(self.project_edit_locked_var.get())
    try:
        self.project_edit_lock_label_var.set("Odblokuj" if locked else "Zablokuj")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Podczas blokady dostępne pozostają wyłącznie operacje plikowe,
    # pomoc oraz sam przycisk odblokowania. Pozostałe przyciski (Cofnij,
    # SCAD, operacje grupowe itd.) są blokowane tak samo jak pola edycyjne.
    allowed_button_texts = {"Nowy", "Zapisz", "Zapisz jako", "Otwórz", "Pomoc"}

    if locked:
        # Przy ponownym wywołaniu podczas tej samej blokady zachowujemy pierwszy
        # zapis oryginalnych stanów, zamiast nadpisywać go wartościami disabled.
        if not isinstance(getattr(self, "_project_lock_widget_states", None), dict):
            self._project_lock_widget_states = {}
        for widget in self._iter_all_widgets(self):
            try:
                if widget is getattr(self, "project_lock_button", None) or widget is getattr(self, "help_button", None):
                    continue
                try:
                    if str(widget.cget("text")) in allowed_button_texts:
                        continue
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                old_state = None
                try:
                    old_state = widget.cget("state")
                except Exception:
                    old_state = None
                if old_state is not None:
                    if str(widget) not in self._project_lock_widget_states:
                        self._project_lock_widget_states[str(widget)] = (widget, old_state)
                    try:
                        widget.configure(state="disabled")
                    except Exception:
                        try:
                            widget.state(["disabled"])
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.write_log("Projekt zablokowany przed zmianami.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    else:
        states = dict(getattr(self, "_project_lock_widget_states", {}) or {})
        for _key, pair in states.items():
            try:
                widget, old_state = pair
                if widget.winfo_exists():
                    try:
                        widget.configure(state=old_state)
                    except Exception:
                        if str(old_state) in ("normal", "readonly"):
                            widget.state(["!disabled"])
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._project_lock_widget_states = {}
        try:
            self.write_log("Projekt odblokowany do edycji.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.update_top_status_bar()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_refresh_project_edit_lock_state(self, locked=None):
    """Atomowo odświeża stan edytowalności całego workspace.

    R9.9.1: podczas wczytywania/rollbacku projektu nie wolno zerować
    ``_project_lock_widget_states`` zanim poprzednia blokada zostanie
    odtworzona. W przeciwnym razie widgety pozostają fizycznie w stanie
    ``disabled`` mimo że nowy projekt ma flagę blokady wyłączoną.

    Procedura:
    1. jeżeli istnieje mapa stanów z poprzedniej blokady, najpierw ją odtwarza,
    2. czyści mapę dopiero po odtworzeniu,
    3. ustawia docelową flagę i ponownie stosuje blokadę (jeśli potrzebna).

    Metoda jest idempotentna i zachowuje celowo ``readonly`` Comboboxy oraz
    kontrolki warunkowo disabled, ponieważ ich stan bazowy jest odtwarzany z
    mapy, a nie zastępowany globalnym ``state=normal``.
    """
    if locked is None:
        try:
            locked = bool(self.project_edit_locked_var.get())
        except Exception:
            locked = False
    target_locked = bool(locked)

    states = getattr(self, "_project_lock_widget_states", None)
    if isinstance(states, dict) and states:
        try:
            # Najpierw odblokuj wg ZAPAMIĘTANYCH stanów poprzedniego projektu.
            self.project_edit_locked_var.set(0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        _impl_apply_project_edit_lock(self)

    # Po odtworzeniu poprzedniego UI zaczynamy czysty cykl dla nowego projektu.
    self._project_lock_widget_states = {}
    try:
        self.project_edit_locked_var.set(1 if target_locked else 0)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    _impl_apply_project_edit_lock(self)
    return not target_locked


def _impl_toggle_project_edit_lock(self):
    """Przełącza ochronę projektu przed zmianami z potwierdzeniem odblokowania."""
    currently_locked = bool(self.project_edit_locked_var.get())
    if currently_locked:
        if not messagebox.askyesno(
            "Odblokowanie projektu",
            "Projekt jest chroniony przed zmianami.\n\nCzy odblokować go do edycji?",
            parent=self,
        ):
            return
        self.project_edit_locked_var.set(0)
    else:
        self.project_edit_locked_var.set(1)
    self.apply_project_edit_lock()



def _shutdown_ui_runtime(app, ui_state_manager) -> None:
    """Deterministycznie zwalnia subskrypcje, mostki i callbacki Tk."""
    if bool(getattr(app, "_ui_runtime_shutdown_complete", False)):
        return
    app._ui_runtime_shutdown_complete = True

    def cleanup(name, callback) -> None:
        try:
            callback()
        except Exception as exc:
            try:
                app.log_exception(name, exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    project_bridge = getattr(app, "project_event_bridge", None)
    if project_bridge is not None:
        cleanup("project_event_bridge.close", project_bridge.close)

    reactive_bridge = getattr(app, "reactive_ui", None)
    if reactive_bridge is not None:
        cleanup("reactive_ui.close", reactive_bridge.close)

    scheduler = getattr(app, "preview_scheduler", None)
    if scheduler is not None:
        cleanup("preview_scheduler.cancel", scheduler.cancel)

    event_bus = getattr(app, "event_bus", None)
    architecture_token = getattr(app, "_architecture_event_token", None)
    if event_bus is not None and architecture_token is not None:
        cleanup(
            "event_bus.unsubscribe.architecture",
            lambda: event_bus.unsubscribe(architecture_token),
        )
    app._architecture_event_token = None

    cancel = getattr(app, "after_cancel", None)
    if callable(cancel):
        for attribute, handle in list(vars(app).items()):
            if not attribute.endswith("_after_id") or handle is None:
                continue
            cleanup(
                f"after_cancel.{attribute}",
                lambda pending=handle: cancel(pending),
            )
            setattr(app, attribute, None)

    app._desktop_web_sync_pending_force = False
    cleanup("ui_state_manager.release", lambda: ui_state_manager.release(app))


def _impl_on_close(self):
    """Przed zamknięciem wykrywa niezapisane zmiany i proponuje zapis."""
    try:
        self.commit_active_parameter_edit_for_undo()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if self.has_unsaved_project_changes():
        answer = messagebox.askyesnocancel(
            "Niezapisane zmiany",
            "W projekcie wykryto zmiany od ostatniego zapisu.\n\n"
            "Czy zapisać projekt przed zamknięciem?\n\n"
            "Tak — zapisz i zamknij\nNie — zamknij bez zapisu\nAnuluj — wróć do programu",
            parent=self,
        )
        if answer is None:
            return
        if answer:
            saved_path = self.save_project()
            if not saved_path:
                return

    try:
        try:
            from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
            shutdown_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "shutdown_live_mini3d_interaction")
            shutdown_live_mini3d_interaction(self)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if getattr(self, "_layout_save_after_id", None):
            try:
                self.after_cancel(self._layout_save_after_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._layout_save_after_id = None
        self.update_idletasks()
        self.save_window_layout()
    finally:
        # R9.8A: po zaakceptowaniu zamknięcia deterministycznie usuwamy
        # runtime podglądu przechowywany przez globalny UIStateManager.
        # release() jest idempotentne, więc cleanup jest bezpieczny także przy
        # częściowo zainicjalizowanym lub wielokrotnie zamykanym UI.
        # Runtime nie importuje caselab_app bezpośrednio. Przechodzimy
        # przez istniejący jawny port R6.2, zachowując guardrail warstw.
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        ui_state_manager = _runtime_ui_symbol(
            "caselab_app.ui_state_manager",
            "ui_state_manager",
        )
        _shutdown_ui_runtime(self, ui_state_manager)

        exporter = getattr(self, "async_exporter", None)
        if exporter is not None:
            exporter.shutdown(cancel=True)
            # Z135: zaczekaj na zakończenie procesu bez blokowania pętli Tk.
            def finish_close():
                if exporter.worker.is_alive():
                    self.after(50, finish_close)
                else:
                    self.destroy()
            finish_close()
        else:
            self.destroy()

def _impl__build_top_status_bar(self, parent):
    """Delegat budowania górnego paska statusu do modułu caselab_ui."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    build_top_status_bar = _runtime_ui_symbol("caselab_ui.top_status_bar", "build_top_status_bar")
    return build_top_status_bar(self, parent)

def _impl_apply_top_tools_visibility(self):
    """FIX249H: zwija/pokazuje górny pasek narzędzi bez usuwania kontrolek."""
    try:
        visible = bool(self.top_tools_visible_var.get())
        if hasattr(self, "top_tools_outer_frame") and self.top_tools_outer_frame is not None:
            if visible:
                self.top_tools_outer_frame.grid()
                self.top_tools_toggle_var.set("Ukryj")
            else:
                self.top_tools_outer_frame.grid_remove()
                self.top_tools_toggle_var.set("Pokaż")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_top_tools_visibility(self):
    """FIX249H: prawy przycisk Ukryj/Pokaż dla górnego paska narzędzi."""
    try:
        self.close_all_field_tooltips()
        self.top_tools_visible_var.set(0 if self.top_tools_visible_var.get() else 1)
        self.apply_top_tools_visibility()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_apply_workspace_focus_mode(self, persist=True):
    return self._get_app_config_workspace_controller().apply_workspace_focus_mode(persist)

def _impl_toggle_workspace_focus_mode(self):
    return self._get_app_config_workspace_controller().toggle_workspace_focus_mode()

def _impl_apply_preview_workspace_preset(self, preset):
    return self._get_app_config_workspace_controller().apply_preview_workspace_preset(preset)

def _impl_get_custom_shortcut_definitions(self):
    return {
        "preview_fit_home": {"label": "Dopasuj cały model", "default": "Home", "callback": self.fit_main_preview},
        "preview_fit_alt": {"label": "Dopasuj cały model — alternatywny", "default": "Ctrl+0", "callback": self.fit_main_preview},
        "preview_zoom_100": {"label": "Ustaw zoom 100%", "default": "Ctrl+1", "callback": self.zoom_main_preview_keyboard_reset},
        "preview_focus": {"label": "Fokus na zaznaczeniu", "default": "F", "callback": self.focus_selected_preview_keyboard},
        "preview_previous": {"label": "Wróć do poprzedniego kadru", "default": "Alt+←", "callback": self.restore_previous_preview_view},
        "workspace_clean": {"label": "Preset podglądu — czysty", "default": "Ctrl+Alt+1", "callback": lambda e=None: self.apply_preview_workspace_preset_shortcut("clean", e)},
        "workspace_technical": {"label": "Preset podglądu — techniczny", "default": "Ctrl+Alt+2", "callback": lambda e=None: self.apply_preview_workspace_preset_shortcut("technical", e)},
        "workspace_edit": {"label": "Preset podglądu — edycja", "default": "Ctrl+Alt+3", "callback": lambda e=None: self.apply_preview_workspace_preset_shortcut("edit", e)},
        "workspace_focus": {"label": "Tryb skupienia podglądu", "default": "Ctrl+Alt+0", "callback": self.toggle_workspace_focus_mode_shortcut},
        "layout_editor": {"label": "Układ okna — większy edytor", "default": "Ctrl+Shift+1", "callback": lambda e=None: self.apply_window_workspace_profile_shortcut("editor", e)},
        "layout_balanced": {"label": "Układ okna — zrównoważony", "default": "Ctrl+Shift+2", "callback": lambda e=None: self.apply_window_workspace_profile_shortcut("balanced", e)},
        "layout_preview": {"label": "Układ okna — większy podgląd", "default": "Ctrl+Shift+3", "callback": lambda e=None: self.apply_window_workspace_profile_shortcut("preview", e)},
        "layout_save_personal": {"label": "Układ okna — zapisz mój układ", "default": "Ctrl+Shift+6", "callback": self.save_personal_workspace_snapshot},
        "layout_restore_personal": {"label": "Układ okna — przywróć mój układ", "default": "Ctrl+Shift+7", "callback": self.restore_personal_workspace_snapshot},
        "layout_fit_screen": {"label": "Okno — dopasuj do ekranu", "default": "Ctrl+Shift+8", "callback": self.fit_window_to_current_screen},
        "layout_center_screen": {"label": "Okno — wyśrodkuj", "default": "Ctrl+Shift+9", "callback": self.center_window_on_current_screen},
    }

def _impl_get_custom_shortcut_choices(self):
    choices = ["Home", "End", "F", "Shift+F", "Alt+F", "Ctrl+F", "Alt+←", "Alt+→"]
    choices += [f"Ctrl+{n}" for n in range(10)]
    choices += [f"Ctrl+Alt+{n}" for n in range(10)]
    choices += [f"Ctrl+Shift+{n}" for n in range(10)]
    choices += [f"Alt+{n}" for n in range(10)]
    return choices

def _impl_shortcut_event_to_display(self, event):
    """FIX278W40: zamienia rzeczywiste naciśnięcie klawisza na zapis widoczny w Settings."""
    keysym = str(getattr(event, "keysym", "") or "")
    if not keysym or keysym in {"Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R", "Meta_L", "Meta_R"}:
        return ""

    state = int(getattr(event, "state", 0) or 0)
    modifiers = []
    # Tk/Windows: Shift=0x0001, Control=0x0004, Alt=0x0008 lub 0x20000.
    if state & 0x0004:
        modifiers.append("Ctrl")
    if state & 0x0008 or state & 0x20000:
        modifiers.append("Alt")
    if state & 0x0001:
        modifiers.append("Shift")

    named = {
        "Home": "Home", "End": "End", "Left": "←", "Right": "→",
        "Up": "↑", "Down": "↓", "Escape": "Esc", "Return": "Enter",
        "space": "Spacja", "Delete": "Delete", "BackSpace": "Backspace",
    }
    if keysym in named:
        key = named[keysym]
    elif len(keysym) == 1:
        key = keysym.upper() if keysym.isalpha() else keysym
    else:
        key = keysym

    # Sam Shift przy literze nie powinien dublować wielkiej litery.
    return "+".join(modifiers + [key]) if modifiers else key

def _impl_shortcut_display_to_tk_sequence(self, display):
    text = str(display or "").strip()
    named = {"Home": "<Home>", "End": "<End>", "Alt+←": "<Alt-Left>", "Alt+→": "<Alt-Right>"}
    if text in named:
        return named[text]
    parts = text.split("+")
    key = parts[-1] if parts else ""
    modifiers = parts[:-1]
    mod_map = {"Ctrl": "Control", "Alt": "Alt", "Shift": "Shift"}
    tk_parts = [mod_map[m] for m in modifiers if m in mod_map]
    if len(key) == 1:
        key_name = key.lower() if key.isalpha() else key
        if tk_parts:
            return "<" + "-".join(tk_parts + ["KeyPress", key_name]) + ">"
        return f"<KeyPress-{key_name}>"
    return ""

def _impl_get_custom_shortcuts(self):
    defs = self.get_custom_shortcut_definitions()
    raw = self.app_config.get("custom_shortcuts", {}) if isinstance(getattr(self, "app_config", None), dict) else {}
    if not isinstance(raw, dict):
        raw = {}
    choices = set(self.get_custom_shortcut_choices())
    result = {}
    used = set()
    for sid, info in defs.items():
        value = str(raw.get(sid, info["default"])).strip()
        if value not in choices or value in used:
            value = info["default"]
        result[sid] = value
        used.add(value)
    return result

def _impl_get_shortcut_display(self, shortcut_id):
    defs = self.get_custom_shortcut_definitions()
    values = self.get_custom_shortcuts()
    return values.get(shortcut_id, defs.get(shortcut_id, {}).get("default", ""))

def _impl_apply_custom_shortcut_bindings(self):
    """Podpina aktualne skróty. Wywoływana przy starcie i po zmianie Settings."""
    try:
        defs = self.get_custom_shortcut_definitions()
        old_sequences = getattr(self, "_custom_shortcut_bound_sequences", []) or []
        for sequence in old_sequences:
            try:
                self.unbind_all(sequence)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._custom_shortcut_bound_sequences = []
        for sid, display in self.get_custom_shortcuts().items():
            sequence = self.shortcut_display_to_tk_sequence(display)
            callback = defs[sid]["callback"]
            if sequence:
                self.bind_all(sequence, callback)
                self._custom_shortcut_bound_sequences.append(sequence)
                # Dla pojedynczej litery obsłuż także wersję z Caps Lock / Shift.
                if display == "F":
                    self.bind_all("<KeyPress-F>", callback)
                    self._custom_shortcut_bound_sequences.append("<KeyPress-F>")
    except Exception as exc:
        self.log_exception("apply_custom_shortcut_bindings", exc)

def _impl_save_custom_shortcuts(self, values):
    defs = self.get_custom_shortcut_definitions()
    choices = set(self.get_custom_shortcut_choices())
    clean = {}
    used = {}
    for sid in defs:
        value = str(values.get(sid, defs[sid]["default"])).strip()
        if value not in choices:
            raise ValueError(f"Niedozwolony skrót: {value}")
        if value in used:
            raise ValueError(f"Konflikt: {value} jest już przypisany do „{defs[used[value]]['label']}”.")
        used[value] = sid
        clean[sid] = value
    self.app_config["custom_shortcuts"] = clean
    self.save_app_config()
    self.apply_custom_shortcut_bindings()
    return clean

def _impl_reset_custom_shortcuts_to_defaults(self):
    defaults = {sid: info["default"] for sid, info in self.get_custom_shortcut_definitions().items()}
    return self.save_custom_shortcuts(defaults)

def _impl_build_custom_shortcuts_profile(self):
    """Buduje przenośny profil skrótów niezależny od reszty konfiguracji programu."""
    defs = self.get_custom_shortcut_definitions()
    values = self.get_custom_shortcuts()
    return {
        "format": "CaseLab3D-shortcuts-profile",
        "format_version": 1,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "created_by": APP_VERSION_LABEL,
        "custom_shortcuts": values,
        "actions": {sid: defs[sid]["label"] for sid in defs},
    }

def _impl_export_custom_shortcuts_profile(self, parent=None):
    """Zapisuje bieżące przypisania do czytelnego pliku JSON."""
    target = filedialog.asksaveasfilename(
        parent=parent or self,
        title="Eksport profilu skrótów CaseLab 3D",
        defaultextension=".json",
        filetypes=(("Profil skrótów JSON", "*.json"), ("Wszystkie pliki", "*.*")),
        initialfile="CaseLab3D_skroty.json",
    )
    if not target:
        return None
    payload = self.build_custom_shortcuts_profile()
    io_fs.save_text(Path(target), json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    self.write_log(f"FIX278W39: wyeksportowano profil skrótów: {target}")
    return target

def _impl_import_custom_shortcuts_profile(self, parent=None):
    """Wczytuje profil JSON, sprawdza format, dozwolone klawisze i konflikty."""
    source = filedialog.askopenfilename(
        parent=parent or self,
        title="Import profilu skrótów CaseLab 3D",
        filetypes=(("Profil skrótów JSON", "*.json"), ("Wszystkie pliki", "*.*")),
    )
    if not source:
        return None
    try:
        payload = json.loads(Path(source).read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise ValueError(f"Nie można odczytać pliku JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("Nieprawidłowy profil: główny element JSON musi być obiektem.")
    if payload.get("format") != "CaseLab3D-shortcuts-profile":
        raise ValueError("Nieprawidłowy profil: brak identyfikatora CaseLab3D-shortcuts-profile.")
    if int(payload.get("format_version", 0) or 0) != 1:
        raise ValueError("Nieobsługiwana wersja profilu skrótów.")
    raw = payload.get("custom_shortcuts")
    if not isinstance(raw, dict):
        raise ValueError("Nieprawidłowy profil: brak sekcji custom_shortcuts.")

    defs = self.get_custom_shortcut_definitions()
    imported = {sid: defs[sid]["default"] for sid in defs}
    for sid, value in raw.items():
        if sid in defs:
            imported[sid] = str(value).strip()

    clean = self.save_custom_shortcuts(imported)
    self.write_log(f"FIX278W39: zaimportowano profil skrótów: {source}")
    return clean, source

def _impl_apply_preview_workspace_preset_shortcut(self, preset, event=None):
    return self._get_app_config_workspace_controller().apply_preview_workspace_preset_shortcut(preset, event)

def _impl_toggle_workspace_focus_mode_shortcut(self, event=None):
    return self._get_app_config_workspace_controller().toggle_workspace_focus_mode_shortcut(event)

class WorkspaceLifecycleShortcutsController:
    """Kontroler cyklu życia okna, przestrzeni roboczej i skrótów."""

    def __init__(self, app):
        self.app = app

    def check_untitled_recovery_on_startup(self):
        _sync_app_globals(self.app)
        return _impl_check_untitled_recovery_on_startup(self.app)

    def restore_untitled_recovery(self, recovery_path):
        _sync_app_globals(self.app)
        return _impl_restore_untitled_recovery(self.app, recovery_path)

    def _window_virtual_screen_bounds(self):
        _sync_app_globals(self.app)
        return _impl__window_virtual_screen_bounds(self.app)

    def apply_saved_window_geometry(self):
        _sync_app_globals(self.app)
        return _impl_apply_saved_window_geometry(self.app)

    def _safe_set_window_state(self, state):
        _sync_app_globals(self.app)
        return _impl__safe_set_window_state(self.app, state)

    def _safe_get_window_state(self, win=None):
        _sync_app_globals(self.app)
        return _impl__safe_get_window_state(self.app, win)

    def fit_window_to_current_screen(self, event=None):
        _sync_app_globals(self.app)
        return _impl_fit_window_to_current_screen(self.app, event)

    def center_window_on_current_screen(self, event=None):
        _sync_app_globals(self.app)
        return _impl_center_window_on_current_screen(self.app, event)

    def get_current_tab_title(self):
        _sync_app_globals(self.app)
        return _impl_get_current_tab_title(self.app)

    def _clean_tab_title(self, title):
        _sync_app_globals(self.app)
        return _impl__clean_tab_title(self.app, title)

    def select_tab_by_title(self, title):
        _sync_app_globals(self.app)
        return _impl_select_tab_by_title(self.app, title)

    def apply_saved_selected_tab(self):
        _sync_app_globals(self.app)
        return _impl_apply_saved_selected_tab(self.app)

    def apply_saved_or_default_sash(self, paned, attempt=0):
        _sync_app_globals(self.app)
        return _impl_apply_saved_or_default_sash(self.app, paned, attempt)

    def _start_responsive_layout(self):
        _sync_app_globals(self.app)
        return _impl__start_responsive_layout(self.app)

    def build_custom_tab_button_bar(self):
        _sync_app_globals(self.app)
        return _impl_build_custom_tab_button_bar(self.app)

    def on_notebook_tab_changed(self, event=None):
        _sync_app_globals(self.app)
        return _impl_on_notebook_tab_changed(self.app, event)

    def confirm_replace_current_project(self, operation_label='otwarciem innego projektu'):
        _sync_app_globals(self.app)
        return _impl_confirm_replace_current_project(self.app, operation_label)

    def has_unsaved_project_changes(self):
        _sync_app_globals(self.app)
        return _impl_has_unsaved_project_changes(self.app)

    def _widget_is_descendant_of(self, widget, ancestor):
        _sync_app_globals(self.app)
        return _impl__widget_is_descendant_of(self.app, widget, ancestor)

    def _iter_all_widgets(self, root=None):
        _sync_app_globals(self.app)
        return _impl__iter_all_widgets(self.app, root)

    def apply_project_edit_lock(self):
        _sync_app_globals(self.app)
        return _impl_apply_project_edit_lock(self.app)

    def refresh_project_edit_lock_state(self, locked=None):
        _sync_app_globals(self.app)
        return _impl_refresh_project_edit_lock_state(self.app, locked)

    def toggle_project_edit_lock(self):
        _sync_app_globals(self.app)
        return _impl_toggle_project_edit_lock(self.app)

    def on_close(self):
        _sync_app_globals(self.app)
        return _impl_on_close(self.app)

    def _build_top_status_bar(self, parent):
        _sync_app_globals(self.app)
        return _impl__build_top_status_bar(self.app, parent)

    def apply_top_tools_visibility(self):
        _sync_app_globals(self.app)
        return _impl_apply_top_tools_visibility(self.app)

    def toggle_top_tools_visibility(self):
        _sync_app_globals(self.app)
        return _impl_toggle_top_tools_visibility(self.app)

    def apply_workspace_focus_mode(self, persist=True):
        _sync_app_globals(self.app)
        return _impl_apply_workspace_focus_mode(self.app, persist)

    def toggle_workspace_focus_mode(self):
        _sync_app_globals(self.app)
        return _impl_toggle_workspace_focus_mode(self.app)

    def apply_preview_workspace_preset(self, preset):
        _sync_app_globals(self.app)
        return _impl_apply_preview_workspace_preset(self.app, preset)

    def get_custom_shortcut_definitions(self):
        _sync_app_globals(self.app)
        return _impl_get_custom_shortcut_definitions(self.app)

    def get_custom_shortcut_choices(self):
        _sync_app_globals(self.app)
        return _impl_get_custom_shortcut_choices(self.app)

    def shortcut_event_to_display(self, event):
        _sync_app_globals(self.app)
        return _impl_shortcut_event_to_display(self.app, event)

    def shortcut_display_to_tk_sequence(self, display):
        _sync_app_globals(self.app)
        return _impl_shortcut_display_to_tk_sequence(self.app, display)

    def get_custom_shortcuts(self):
        _sync_app_globals(self.app)
        return _impl_get_custom_shortcuts(self.app)

    def get_shortcut_display(self, shortcut_id):
        _sync_app_globals(self.app)
        return _impl_get_shortcut_display(self.app, shortcut_id)

    def apply_custom_shortcut_bindings(self):
        _sync_app_globals(self.app)
        return _impl_apply_custom_shortcut_bindings(self.app)

    def save_custom_shortcuts(self, values):
        _sync_app_globals(self.app)
        return _impl_save_custom_shortcuts(self.app, values)

    def reset_custom_shortcuts_to_defaults(self):
        _sync_app_globals(self.app)
        return _impl_reset_custom_shortcuts_to_defaults(self.app)

    def build_custom_shortcuts_profile(self):
        _sync_app_globals(self.app)
        return _impl_build_custom_shortcuts_profile(self.app)

    def export_custom_shortcuts_profile(self, parent=None):
        _sync_app_globals(self.app)
        return _impl_export_custom_shortcuts_profile(self.app, parent)

    def import_custom_shortcuts_profile(self, parent=None):
        _sync_app_globals(self.app)
        return _impl_import_custom_shortcuts_profile(self.app, parent)

    def apply_preview_workspace_preset_shortcut(self, preset, event=None):
        _sync_app_globals(self.app)
        return _impl_apply_preview_workspace_preset_shortcut(self.app, preset, event)

    def toggle_workspace_focus_mode_shortcut(self, event=None):
        _sync_app_globals(self.app)
        return _impl_toggle_workspace_focus_mode_shortcut(self.app, event)

