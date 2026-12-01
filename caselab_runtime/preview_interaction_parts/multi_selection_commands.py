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

def _impl_on_preview_multi_select_mode_changed(self):
    """FIX273F: trwały tryb wyboru wielu pozostaje aktywny niezależnie od zaznaczenia."""
    try:
        enabled = bool(self.preview_multi_select_mode_var.get())
        if enabled and not self.get_preview_multi_selection():
            current = getattr(self, "preview_selected_element", None)
            if isinstance(current, dict) and current.get("kind") in ("hole", "text"):
                self.preview_multi_selection = [
                    self.normalize_preview_element(current.get("kind"), current.get("data", {}))
                ]
        if hasattr(self, "group_edit_menu_button"):
            count = len(self.get_preview_multi_selection())
            self.group_edit_menu_button.configure(text=(f"Grupa V {count}" if enabled else "Grupa ▼"), state="normal")
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.write_log(
            "Zaznaczanie wielu elementów: " + ("WŁĄCZONE — klikaj kolejne otwory/napisy." if enabled else "WYŁĄCZONE.")
        )
    except Exception as e:
        try:
            self.write_log(f"Błąd zmiany trybu zaznaczania wielu: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_clear_preview_multi_selection_command(self):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="selection_group_clear")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """Czyści grupę, pozostawiając bieżący tryb wyboru wielu."""
    try:
        self.clear_preview_multi_selection()
        self.preview_selected_element = None
        self.clear_text_selection_from_preview()
        self.clear_hole_selection_from_preview()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.write_log("Zaznaczenie grupowe wyczyszczone.")
    except Exception as e:
        self.log_exception("clear_preview_multi_selection_command", e)

def _impl_select_all_visible_preview_edit_elements(self):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="selection_group_all")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """FIX273I: zaznacza wszystkie widoczne otwory i napisy z aktualnego rzutu."""
    try:
        items = []
        for hb in list(getattr(self, "preview_hitboxes", []) or []):
            kind = str(hb.get("kind", ""))
            if kind not in ("hole", "text"):
                continue
            candidate = self.normalize_preview_element(kind, dict(hb.get("data", {}) or {}))
            if not any(self.preview_elements_equal(candidate, old) for old in items):
                items.append(candidate)
        self.preview_multi_selection = items
        self.preview_selected_element = items[-1] if items else None
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.write_log(f"Zaznaczono wszystkie widoczne elementy edycyjne: {len(items)}.")
    except Exception as e:
        self.log_exception("select_all_visible_preview_edit_elements", e)

def _impl_invert_visible_preview_edit_selection(self):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="selection_group_invert")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """FIX273I: odwraca zaznaczenie otworów i napisów widocznych w aktualnym rzucie."""
    try:
        visible = []
        for hb in list(getattr(self, "preview_hitboxes", []) or []):
            kind = str(hb.get("kind", ""))
            if kind not in ("hole", "text"):
                continue
            candidate = self.normalize_preview_element(kind, dict(hb.get("data", {}) or {}))
            if not any(self.preview_elements_equal(candidate, old) for old in visible):
                visible.append(candidate)
        current = self.get_preview_multi_selection()
        result = []
        for candidate in visible:
            if not any(self.preview_elements_equal(candidate, old) for old in current):
                result.append(candidate)
        self.preview_multi_selection = result
        self.preview_selected_element = result[-1] if result else None
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.write_log(f"Odwrócono zaznaczenie widocznych elementów: {len(result)} zaznaczonych.")
    except Exception as e:
        self.log_exception("invert_visible_preview_edit_selection", e)

def _impl_clear_group_selection_on_escape(self, event=None):
    # FIX278W1744A: Esc kończy również lokalny partial redraw 2D, nawet gdy
    # system nie dostarczy później ButtonRelease.
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_partial_2d_drag_overlay = _runtime_ui_symbol("caselab_ui.preview.partial_2d_drag_overlay", "clear_partial_2d_drag_overlay")
        clear_partial_2d_drag_overlay(self, reason="escape")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self._preview_geometry_drag_in_progress = False
    self._mini3d_drag_dirty_marked = False
    self.preview_press_hitbox = None
    self.preview_drag_start = None
    self.preview_drag_active = False
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="escape")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """FIX278W1700: Esc czyści grupę albo pojedyncze zaznaczenie podglądu."""
    try:
        if self.get_preview_multi_selection():
            self.clear_preview_multi_selection_command()
            return "break"
        if self.get_current_preview_selection():
            self.preview_selected_element = None
            self.preview_multi_selection = []
            try:
                self.holes_tree.selection_remove(self.holes_tree.selection())
                self.texts_tree.selection_remove(self.texts_tree.selection())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview("selection.escape")
            self.update_selected_preview_toolbar()
            return "break"
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_on_preview_multi_modifier_press(self, event):
    """FIX272Z: bezpośrednie Ctrl/Shift+LPM dla zaznaczania wielu elementów.

    Ten handler jest przypięty do wyspecjalizowanych zdarzeń Tk:
    <Control-ButtonPress-1> oraz <Shift-ButtonPress-1>. Dzięki temu nie zależy
    od stanu modyfikatora przy ButtonRelease, trybu Pan ani logiki przeciągania.
    """
    try:
        if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
            return "break"

        # Ctrl+Shift jest nadal zarezerwowane dla ramki zaznaczania.
        if self.is_ctrl_shift_event(event):
            return self.on_preview_press(event)

        hb = self.find_preview_hitbox_at(event.x, event.y, prefer_panel=False)
        if not hb:
            # Modyfikator na pustym tle nie kasuje istniejącej grupy.
            return "break"

        kind = str(hb.get("kind", ""))
        allowed = {"hole", "text"}
        if kind not in allowed:
            return "break"

        data = dict(hb.get("data", {}) or {})
        anchor = getattr(self, "preview_selected_element", None)
        self.toggle_preview_multi_selection(kind, data, anchor=anchor)

        # Wyzeruj stan zwykłego kliknięcia, aby ButtonRelease nie wykonał
        # ponownie tej samej operacji i nie usunął elementu z grupy.
        self.preview_press_hitbox = None
        self.preview_drag_start = None
        self.preview_drag_active = False
        self.preview_multi_click_anchor = None
        self.preview_multi_click_modifier = False
        return "break"
    except Exception as e:
        try:
            self.write_log(f"Błąd zaznaczania grupowego Ctrl/Shift+LPM: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"

def _impl_get_selected_text_index_from_preview(self):
    """Zwraca indeks aktywnego tekstu wybranego w tabeli lub na podglądzie."""
    try:
        if hasattr(self, "texts_tree"):
            selected = self.texts_tree.selection()
            if selected:
                idx = int(selected[0])
                if 0 <= idx < len(self.text_items):
                    return idx
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        idx = self.editing_text_index
        if idx is not None and 0 <= int(idx) < len(self.text_items):
            return int(idx)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        selected = getattr(self, "preview_selected_element", None)
        if selected and selected.get("kind") == "text":
            idx = int(selected.get("data", {}).get("index"))
            if 0 <= idx < len(self.text_items):
                return idx
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_clear_text_selection_from_preview(self):
    """Czyści aktywne zaznaczenie tekstu, gdy kliknięto inny obiekt albo puste miejsce."""
    try:
        self.editing_text_index = None
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if hasattr(self, "texts_tree"):
            selected = self.texts_tree.selection()
            if selected:
                self.texts_tree.selection_remove(selected)
                self.texts_tree.focus("")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__global_delete_focus_is_text_input(self, widget):
    """FIX252Z: chroni pola edycyjne przed globalnym kasowaniem obiektów.

    Gdy kursor jest w Entry/Text/Combobox/Spinbox, klawisz Delete ma usuwać
    znak w polu, a nie otwór z projektu.
    """
    try:
        if widget is None:
            return False
        cls = str(widget.winfo_class()).lower()
        if cls in {"entry", "tentry", "text", "combobox", "tcombobox", "spinbox", "tspinbox"}:
            return True
        # Dodatkowo zabezpieczamy własne pola tkinter/ttk po typie obiektu.
        if isinstance(widget, (tk.Entry, tk.Text, tk.Spinbox)):
            return True
        try:
            if isinstance(widget, ttk.Entry) or isinstance(widget, ttk.Combobox) or isinstance(widget, ttk.Spinbox):
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return False

def _impl_on_global_delete_key(self, event=None):
    """Obsługa Delete dla zaznaczonego otworu lub napisu.

    FIX278W1718F: kliknięcie elementu na płótnie nie przenosiło fokusu z pola
    formularza. Poprzednia wersja kończyła wtedy obsługę na ochronie Entry i
    Delete nie wykonywał żadnej operacji. Teraz realne zaznaczenie modelowego
    elementu ma pierwszeństwo, a pola tekstowe są chronione tylko wtedy, gdy
    nie ma żadnego otworu/napisu do usunięcia.
    """
    try:
        selected = self.get_current_preview_selection()
        if selected and selected.get("kind") in ["hole", "text"]:
            self.delete_selected_preview_element()
            return "break"

        holes_selected = False
        texts_selected = False
        if hasattr(self, "holes_tree"):
            try:
                holes_selected = bool(self.holes_tree.selection())
            except Exception:
                holes_selected = False
        if hasattr(self, "texts_tree"):
            try:
                texts_selected = bool(self.texts_tree.selection())
            except Exception:
                texts_selected = False

        if holes_selected:
            self.delete_selected_hole()
            return "break"
        if texts_selected:
            self.delete_selected_text()
            return "break"

        # Dopiero gdy nie ma modelowego elementu do usunięcia, pozostawiamy
        # Delete aktywnemu polu edycyjnemu do kasowania znaku.
        focus = self.focus_get()
        if self._global_delete_focus_is_text_input(focus):
            return None
        return None
    except Exception as e:
        try:
            self.write_log(f"Delete: błąd obsługi klawisza: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"


def _impl_clear_hole_selection_from_preview(self):
    """Czyści aktywne zaznaczenie otworu, gdy kliknięto inny typ obiektu."""
    try:
        self.editing_hole_index = None
        self._active_hole_identity = None
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        capture = getattr(self, "_preview_arrow_capture_selection", None)
        if isinstance(capture, dict) and str(capture.get("kind", "")) == "hole":
            self._preview_arrow_capture_selection = None
            self._preview_arrow_capture_active = False
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if hasattr(self, "holes_tree"):
            selected = self.holes_tree.selection()
            if selected:
                self.holes_tree.selection_remove(selected)
                self.holes_tree.focus("")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.refresh_hole_info_panel()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_get_editable_multi_selection_items(self):
    """FIX272G: zwraca zaznaczone otwory i napisy wraz z ich płaszczyzną edycji."""
    result = []
    for selected in self.get_preview_multi_selection():
        try:
            kind = str(selected.get("kind", ""))
            data = selected.get("data", {}) or {}
            index = int(data.get("index", -1))
            if kind == "hole" and 0 <= index < len(self.holes):
                item = self.holes[index]
            elif kind == "text" and 0 <= index < len(self.text_items):
                item = self.text_items[index]
            else:
                continue
            wall = str(item.get("wall", "")).strip().lower()
            if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                fields = ("x", "z")
            elif wall in ["left", "left_inside", "right", "right_inside"]:
                fields = ("y", "z")
            elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                fields = ("x", "y")
            else:
                continue
            result.append({"kind": kind, "index": index, "item": item, "wall": wall, "fields": fields})
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return result

def _impl_validate_multi_selection_common_plane(self, minimum=2):
    items = self.get_editable_multi_selection_items()
    if len(items) < minimum:
        self.write_log(f"Edycja grupowa: zaznacz co najmniej {minimum} otwory lub napisy.")
        return []
    planes = {tuple(rec.get("fields", ())) for rec in items}
    if len(planes) != 1:
        self.write_log("Edycja grupowa: elementy muszą leżeć na zgodnej płaszczyźnie X/Z, Y/Z albo X/Y.")
        return []
    return items

def _impl_finish_multi_selection_edit(self, description, count):
    try:
        self.refresh_holes_tree()
        self.refresh_texts_tree()
        self.sync_preview_multi_selection_to_trees()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.schedule_autosave()
        self.write_log(f"{description}: zmieniono elementów: {count}.")
    except Exception as e:
        self.log_exception("finish_multi_selection_edit", e)

def _impl_align_multi_selection_axis(self, axis_index):
    """Wyrównuje środki grupy do średniej współrzędnej pierwszej lub drugiej osi."""
    # FIX278W45: operacja grupowa nie może omijać globalnej blokady projektu.
    if self._project_edit_is_locked():
        self.write_log("Wyrównanie grupy zablokowane: projekt jest zablokowany przed zmianami.")
        return
    items = self.validate_multi_selection_common_plane(2)
    if not items:
        return
    axis_index = 0 if int(axis_index) == 0 else 1
    field = items[0]["fields"][axis_index]
    values = [float(rec["item"].get(field, 0) or 0) for rec in items]
    target = self.snap_preview_value(sum(values) / len(values))
    editable = [rec for rec in items if not bool(rec["item"].get("locked", False))]
    if not editable:
        self.write_log("Wyrównanie grupy: wszystkie zaznaczone elementy są zablokowane.")
        return
    self.push_undo_state(f"Grupa: wyrównaj {field.upper()}")
    changed = 0
    for rec in items:
        if rec["item"].get("locked", False):
            continue
        rec["item"][field] = target
        if rec["kind"] == "hole":
            self.holes[rec["index"]] = self.clamp_hole_position(dict(rec["item"]))
        changed += 1
    self.finish_multi_selection_edit(f"Grupa wyrównana {field.upper()}={self.format_preview_value(target)} mm", changed)

class MultiSelectionCommandsMixin:
    def on_preview_multi_select_mode_changed(self):
            return _impl_on_preview_multi_select_mode_changed(self.app)

    def clear_preview_multi_selection_command(self):
            return _impl_clear_preview_multi_selection_command(self.app)

    def select_all_visible_preview_edit_elements(self):
            return _impl_select_all_visible_preview_edit_elements(self.app)

    def invert_visible_preview_edit_selection(self):
            return _impl_invert_visible_preview_edit_selection(self.app)

    def clear_group_selection_on_escape(self, event=None):
            return _impl_clear_group_selection_on_escape(self.app, event)

    def on_preview_multi_modifier_press(self, event):
            return _impl_on_preview_multi_modifier_press(self.app, event)

    def get_selected_text_index_from_preview(self):
            return _impl_get_selected_text_index_from_preview(self.app)

    def clear_text_selection_from_preview(self):
            return _impl_clear_text_selection_from_preview(self.app)

    def _global_delete_focus_is_text_input(self, widget):
            return _impl__global_delete_focus_is_text_input(self.app, widget)

    def on_global_delete_key(self, event=None):
            return _impl_on_global_delete_key(self.app, event)

    def clear_hole_selection_from_preview(self):
            return _impl_clear_hole_selection_from_preview(self.app)

    def get_editable_multi_selection_items(self):
            return _impl_get_editable_multi_selection_items(self.app)

    def validate_multi_selection_common_plane(self, minimum=2):
            return _impl_validate_multi_selection_common_plane(self.app, minimum)

    def finish_multi_selection_edit(self, description, count):
            return _impl_finish_multi_selection_edit(self.app, description, count)

    def align_multi_selection_axis(self, axis_index):
            return _impl_align_multi_selection_axis(self.app, axis_index)
