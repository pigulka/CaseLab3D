# -*- coding: utf-8 -*-
"""FIX278W1670 — moduł rdzenia interakcji podglądu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import copy, importlib, math, os, re, time, traceback
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

def _impl_select_app_tab(self, tab_attr):
    """Przełącza główną zakładkę programu, jeśli istnieje.

    FIX79D:
    Po wprowadzeniu przewijanych zakładek self.tab_* wskazuje na wewnętrzną
    ramkę scrollowaną. Do notebook.select() trzeba przekazać zewnętrzną
    stronę Notebook, zapisaną jako _notebook_page.
    """
    try:
        notebook = getattr(self, "notebook", None)
        tab = getattr(self, tab_attr, None)
        if notebook is None or tab is None:
            return False

        page = getattr(tab, "_notebook_page", tab)
        notebook.select(page)
        notebook.update_idletasks()
        self.update_idletasks()
        return True
    except Exception as e:
        try:
            self.write_log(f"UWAGA: nie udało się przełączyć zakładki {tab_attr}: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

def _impl_jump_to_selected_element_settings(self, kind, data=None):
    """FIX277R: przechodzi do dokładnego pola ustawień klikniętego elementu.

    Samo przełączenie zakładki nie wystarczało, gdy przewijana zakładka
    pozostawała w poprzednim miejscu. Ta funkcja wybiera zakładkę, przewija
    ją do właściwego formularza i chwilowo ustawia fokus na polu pozycji.
    """
    data = data or {}
    try:
        widget = None
        tab_attr = None

        if kind == "hole":
            tab_attr = "tab_holes"
            widget = getattr(self, "hole_x", None)
        elif kind == "text":
            tab_attr = "tab_text"
            widget = getattr(self, "text_x", None)
        elif kind == "panel":
            tab_attr = "tab_panels"
            side = str(data.get("side", "front")).strip().lower()
            widget = self.entries.get(f"{side}_panel_x")
        elif kind == "pcb_board":
            tab_attr = "tab_screws"
            widget = self.entries.get("pcb_board_x")
        elif kind == "pcb_clip":
            tab_attr = "tab_screws"
            clip_id = int(data.get("clip_id", 1) or 1)
            widget = self.entries.get(f"pcb_edge_holder_{clip_id}_x")
        elif kind == "post":
            tab_attr = "tab_screws"
            post_id = str(data.get("post_id", "fl")).strip().lower()
            widget = self.entries.get(f"post_{post_id}_x")
        elif kind == "display":
            target = str(data.get("target", "lid_display") or "lid_display").strip().lower()
            # Z117: jedno źródło prawdy dla nawigacji elementów TFT/LID.
            # Z116 kierował USB-C, kieszeń 0° i bezel do zakładki TFT, ale
            # fokus zawsze lądował na lid_display_x. Korzystamy z tego samego
            # kontraktu pól X/Y, którego używają blokady i narzędzia pozycji.
            try:
                target = self.normalize_preview_display_target(target)
            except Exception:
                if target == "lid_display":
                    target = "lid_display_window"
            tab_attr = "tab_lid" if (
                target.startswith("lid_post_") or target.startswith("lid_hole_")
            ) else "tab_tft"
            fields = None
            try:
                fields = self.get_preview_display_position_fields(target)
            except Exception:
                fields = None
            if fields:
                widget = self.entries.get(fields[0])
            elif target.startswith("lid_post_") or target.startswith("lid_hole_"):
                widget = self.entries.get(f"{target}_x")
            else:
                # Kompatybilność ze starymi/nieznanymi targetami bez
                # przekierowywania znanych elementów na błędne pole.
                widget = self.entries.get("lid_display_x")
        elif kind in ["body_area"]:
            tab_attr = "tab_case"
            widget = self.entries.get("case_w")
        elif kind in ["lid_area"]:
            tab_attr = "tab_lid"
            widget = self.entries.get("lid_th") or self.entries.get("lid_height")
        elif kind == "preview_view":
            view_name = str(data.get("view", "")).strip().lower()
            if view_name in ["lid", "bottom"]:
                tab_attr = "tab_lid"
                widget = self.entries.get("lid_th") or self.entries.get("lid_height")
            elif view_name in ["round_body", "body", "top"]:
                tab_attr = "tab_case"
                widget = self.entries.get("case_w")
            elif view_name in ["front", "back", "left", "right"]:
                tab_attr = "tab_holes"
                widget = getattr(self, "hole_x", None)

        if tab_attr:
            self.select_app_tab(tab_attr)

        if widget is not None:
            def reveal():
                try:
                    inner = self._get_tab_inner_for_widget(widget)
                    self._scroll_to_widget_in_tab(widget, inner)
                    self._focus_and_flash_setting_widget(widget)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.after_idle(reveal)
            self.after(80, reveal)
        return True
    except Exception as e:
        try:
            self.write_log(f"UWAGA: nie udało się przejść do ustawień elementu {kind}: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

def _impl_get_entry_float(self, key, default=0.0):
    """Bezpiecznie odczytuje wartość float z pola Entry."""
    try:
        entry = self.entries.get(key)
        if entry is None:
            return float(default)
        return float(str(entry.get()).replace(",", "."))
    except Exception:
        return float(default)

def _impl_set_entry_value(self, key, value):
    """Bezpiecznie wpisuje wartość do pola Entry."""
    entry = self.entries.get(key)
    if entry is None:
        return
    try:
        entry.delete(0, "end")
        if self.is_boolean_param_key(key) and isinstance(value, bool):
            txt = "1" if value else "0"
        elif self.is_boolean_param_key(key) and str(value).strip().lower() in ["true", "false"]:
            txt = "1" if str(value).strip().lower() == "true" else "0"
        elif isinstance(value, (float, int)):
            try:
                txt = self.format_preview_value(value)
            except Exception:
                txt = f"{float(value):.3f}".rstrip("0").rstrip(".")
        else:
            txt = str(value)
        entry.insert(0, txt)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

class NavigationFieldsMixin:
    def select_app_tab(self, tab_attr):
            return _impl_select_app_tab(self.app, tab_attr)

    def jump_to_selected_element_settings(self, kind, data=None):
            return _impl_jump_to_selected_element_settings(self.app, kind, data)

    def get_entry_float(self, key, default=0.0):
            return _impl_get_entry_float(self.app, key, default)

    def set_entry_value(self, key, value):
            return _impl_set_entry_value(self.app, key, value)
