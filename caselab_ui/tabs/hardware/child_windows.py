"""Zapamiętywanie geometrii okien podrzędnych i edytora presetów.

R9.12I: wydzielone z caselab_ui/tabs/hardware_tabs.py bez zmian logiki.
Funkcje z argumentem ``self`` instaluje w CaseLabApp
hardware_tabs.install_hardware_tab_methods.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)

from caselab_ui.tabs.hardware._common import (  # noqa: F401
    re,
)

def get_child_window_layout_config(self, window_key):
    """Zwraca konfigurację wybranego okna pomocniczego."""
    if not isinstance(getattr(self, "app_config", None), dict):
        self.app_config = {}

    all_windows = self.app_config.get("child_windows", {})
    if not isinstance(all_windows, dict):
        all_windows = {}
        self.app_config["child_windows"] = all_windows

    # Zgodność z FIX104/FIX105: poprzedni edytor presetów zapisywał się osobno.
    if window_key == "preset_editor":
        legacy = self.app_config.get("preset_editor_layout", {})
        if isinstance(legacy, dict) and legacy and window_key not in all_windows:
            all_windows[window_key] = dict(legacy)

    layout = all_windows.get(window_key, {})
    if not isinstance(layout, dict):
        layout = {}
    all_windows[window_key] = layout
    self.app_config["child_windows"] = all_windows
    return layout

def apply_child_window_geometry(self, win, window_key, default_geometry):
    """Przywraca rozmiar, pozycję i stan okna pomocniczego."""
    try:
        layout = self.get_child_window_layout_config(window_key)
        geometry = str(layout.get("normal_geometry") or layout.get("geometry") or "").strip()
        if geometry and re.match(r"^\d+x\d+([+-]\d+){0,2}$", geometry):
            win.geometry(geometry)
        else:
            win.geometry(default_geometry)

        state = str(layout.get("window_state", "normal")).strip().lower()
        if bool(layout.get("maximized", False)):
            state = "zoomed"
        if state == "iconic":
            state = "normal"
        if state in ["zoomed", "normal"]:
            win.after(150, lambda w=win, s=state: self._safe_set_child_window_state(w, s))
    except Exception:
        try:
            win.geometry(default_geometry)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _safe_set_child_window_state(self, win, state):
    """Bezpiecznie ustawia stan okna pomocniczego."""
    try:
        if win is None or not win.winfo_exists():
            return
        if state == "zoomed":
            win.state("zoomed")
        elif state == "normal":
            win.state("normal")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def save_child_window_geometry(self, win, window_key):
    """Zapisuje rozmiar, pozycję i stan okna pomocniczego."""
    try:
        if win is None:
            return
        try:
            if not win.winfo_exists():
                return
        except Exception:
            return

        try:
            win.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        state = self._safe_get_window_state(win)
        if state in ["iconic", "withdrawn"]:
            return

        geometry = str(win.winfo_geometry())
        if not geometry or geometry == "1x1+0+0":
            geometry = str(win.geometry())

        if not re.match(r"^\d+x\d+([+-]\d+){0,2}$", geometry):
            return

        layout = self.get_child_window_layout_config(window_key)
        layout["geometry"] = geometry
        if state == "normal" and geometry != "1x1+0+0":
            layout["normal_geometry"] = geometry
        elif not str(layout.get("normal_geometry", "")).strip():
            layout["normal_geometry"] = geometry
        layout["window_state"] = "zoomed" if state == "zoomed" else "normal"
        layout["maximized"] = state == "zoomed"

        # Zgodność wsteczna dla edytora presetów z FIX104/FIX105.
        if window_key == "preset_editor":
            self.app_config["preset_editor_layout"] = dict(layout)

        self.save_app_config()
        try:
            self.write_log(f"Okno '{window_key}': zapisano układ {geometry}, stan {layout['window_state']}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def schedule_child_window_geometry_save(self, win, window_key, event=None):
    """Opóźniony zapis rozmiaru/pozycji okna pomocniczego."""
    try:
        if getattr(event, "widget", None) is not win:
            return
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    try:
        after_id = getattr(win, "_geometry_save_after_id", None)
        if after_id:
            win.after_cancel(after_id)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    try:
        win._geometry_save_after_id = win.after(
            700,
            lambda w=win, k=window_key: self.save_child_window_geometry(w, k)
        )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def setup_child_window_geometry(self, win, window_key, default_geometry, min_size=None, close_callback=None):
    """Podłącza zapamiętywanie geometrii do okna pomocniczego."""
    self.apply_child_window_geometry(win, window_key, default_geometry)

    if min_size:
        try:
            win.minsize(int(min_size[0]), int(min_size[1]))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def close_window():
        self.save_child_window_geometry(win, window_key)
        if close_callback is not None:
            close_callback()
        else:
            win.destroy()

    win.bind("<Configure>", lambda event, w=win, k=window_key: self.schedule_child_window_geometry_save(w, k, event))
    win.bind("<Unmap>", lambda event, w=win, k=window_key: self.save_child_window_geometry(w, k))
    win.protocol("WM_DELETE_WINDOW", close_window)
    return win

# Zgodność z kodem edytora presetów z wcześniejszych wersji.
def get_preset_editor_layout_config(self):
    return self.get_child_window_layout_config("preset_editor")

def apply_preset_editor_geometry(self, win):
    return self.apply_child_window_geometry(win, "preset_editor", "920x650")

def save_preset_editor_geometry(self, win):
    return self.save_child_window_geometry(win, "preset_editor")

def schedule_preset_editor_geometry_save(self, win, event=None):
    return self.schedule_child_window_geometry_save(win, "preset_editor", event)
