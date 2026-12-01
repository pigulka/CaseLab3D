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

def _impl_on_preview_click(self, event):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_partial_2d_drag_overlay = _runtime_ui_symbol("caselab_ui.preview.partial_2d_drag_overlay", "clear_partial_2d_drag_overlay")
        clear_partial_2d_drag_overlay(self, reason="selection_click")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="selection_click")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """Zgodność wsteczna: pojedyncze kliknięcie bez przeciągania."""
    # FIX272I: zablokowany projekt nie może zmieniać zaznaczenia ani geometrii z podglądu.
    try:
        if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
            self.preview_press_hitbox = None
            self.preview_drag_start = None
            self.preview_drag_active = False
            return "break"
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    hb = self.find_preview_hitbox_at(event.x, event.y, prefer_panel=False)
    if hb is None:
        if not self.is_shift_event(event):
            self.preview_selected_element = None
            self.clear_preview_multi_selection()
            self.clear_text_selection_from_preview()
            self.clear_hole_selection_from_preview()
        self.draw_preview()
        self.update_floating_preview_object_info_if_open()
        return

    kind = hb.get("kind")
    data = hb.get("data", {})
    if self.is_multi_select_event(event):
        anchor = getattr(self, "preview_selected_element", None)
        self.toggle_preview_multi_selection(kind, data, anchor=anchor)
        return "break"
    self.clear_preview_multi_selection()
    self.preview_selected_element = {"kind": kind, "data": dict(data)}
    self.select_preview_element(kind, data)

def _impl_select_preview_element(self, kind, data):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_partial_2d_drag_overlay = _runtime_ui_symbol("caselab_ui.preview.partial_2d_drag_overlay", "clear_partial_2d_drag_overlay")
        clear_partial_2d_drag_overlay(self, reason="selection_changed")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="selection_changed")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """Ładuje kliknięty element z podglądu do odpowiednich pól."""
    if kind != "text":
        self.clear_text_selection_from_preview()
    if kind != "hole":
        self.clear_hole_selection_from_preview()

    if kind == "hole":
        index = data.get("index")
        if index is None or index < 0 or index >= len(self.holes):
            return
        self.editing_hole_index = index
        self._remember_active_hole_identity(index)
        # Z124: samo zaznaczenie na Canvas jest operacją read-only.
        # Kliknięcie nie może clampować ani zapisywać współrzędnych do modelu,
        # bo wybór/nawigacja nie mają historii Undo.
        selected_hole = self.holes[index]
        self.set_hole_fields(selected_hole)
        wall = self.normalize_text_wall_name(selected_hole.get("wall", ""))
        if wall:
            self.set_holes_filter_to_wall(wall, select_index=index)
        else:
            self.select_hole_index(index)
        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)
        self.reset_hole_preset_to_custom()
        self.refresh_hole_info_panel()
        self.jump_to_selected_element_settings("hole", {"index": index})
        self.draw_preview("selection.changed")
        self.update_floating_preview_object_info_if_open()
        group_id = selected_hole.get("group_id", "")
        group_count = len(self.get_hole_group_indices(group_id)) if group_id else 0
        if group_count > 1:
            self.write_log(
                f"Podgląd: zaznaczono grupę {selected_hole.get('group_name', selected_hole.get('name', 'DB9'))} "
                f"({group_count} elementy). Przesuwanie jednego elementu przesuwa cały komplet."
            )
        else:
            self.write_log(f"Podgląd: zaznaczono otwór {index + 1}: {self.holes[index].get('name', '')}.")
        return

    if kind == "pcb_clip":
        clip_id = int(data.get("clip_id", 1) or 1)
        self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
        self.jump_to_selected_element_settings(kind, data)
        self.draw_preview("selection.changed")
        self.update_floating_preview_object_info_if_open()
        self.write_log(f"Podgląd: zaznaczono PCB clip {clip_id}. Możesz przeciągać go myszą.")
        return

    if kind == "pcb_board":
        locked = bool(data.get("locked", False))
        self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
        self.jump_to_selected_element_settings(kind, data)
        self.draw_preview("selection.changed")
        self.update_floating_preview_object_info_if_open()
        if locked:
            self.write_log("Podgląd: zaznaczono obrys PCB. Obrys jest zablokowany.")
        else:
            self.write_log("Podgląd: zaznaczono obrys PCB. Możesz przeciągać go myszą.")
        return

    if kind == "display":
        # FIX271Z: zachowujemy dokładny target klikniętego elementu.
        # Wcześniej każde kliknięcie słupka/otworu LID było natychmiast
        # nadpisywane wspólnym targetem "lid_display", przez co znikało
        # podświetlenie i strzałki nie wiedziały, który element przesuwać.
        target = str(data.get("target", "lid_display") or "lid_display").strip().lower()
        selected_data = {"target": target}
        if data.get("drag_axes"):
            selected_data["drag_axes"] = list(data.get("drag_axes") or [])
        self.preview_selected_element = {"kind": "display", "data": selected_data}
        self.jump_to_selected_element_settings("display", selected_data)
        self.draw_preview("selection.changed")
        self.update_floating_preview_object_info_if_open()

        if target.startswith("lid_post_"):
            corner = target.rsplit("_", 1)[-1].upper()
            self.write_log(
                f"Podgląd: zaznaczono słupek LID {corner}. "
                "Element jest podświetlony; można go przeciągać myszą lub przesuwać strzałkami."
            )
        elif target.startswith("lid_hole_"):
            corner = target.rsplit("_", 1)[-1].upper()
            self.write_log(
                f"Podgląd: zaznaczono otwór LID {corner}. "
                "Element jest podświetlony; można go przeciągać myszą lub przesuwać strzałkami."
            )
        else:
            labels = {
                "lid_display_window": "okno wyświetlacza",
                "lid_display_frame": "ramkę/kieszeń wyświetlacza",
                "lid_display_posts": "słupki wyświetlacza",
                "lid_display": "wyświetlacz/TFT",
            }
            self.write_log(
                f"Podgląd: zaznaczono {labels.get(target, 'element wyświetlacza')}. "
                "Możesz przeciągać go myszą lub przesuwać strzałkami."
            )
        return

    if kind == "panel":
        side = data.get("side", "front")
        try:
            self.holes_tree.selection_remove(self.holes_tree.selection())
            self.editing_hole_index = None
            self.refresh_hole_info_panel()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.preview_selected_element = {"kind": "panel", "data": {"side": side}}
        self.jump_to_selected_element_settings("panel", {"side": side})
        self.draw_preview("selection.changed")
        lock_txt = " Pozycja paneli jest zablokowana." if self.get_preview_panel_lock_enabled() else ""
        if side == "front":
            self.write_log("Podgląd: zaznaczono panel przedni. Przełączono na zakładkę Panele." + lock_txt)
        else:
            self.write_log("Podgląd: zaznaczono panel tylny. Przełączono na zakładkę Panele." + lock_txt)
        return

    if kind == "post":
        post_id = data.get("post_id", "")
        self.preview_selected_element = {"kind": "post", "data": {"post_id": post_id}}
        self.jump_to_selected_element_settings(kind, data)
        self.draw_preview("selection.changed")
        if hasattr(self, "post_position_mode") and self.post_position_mode.get() == "ręczne XY":
            self.write_log(
                f"Podgląd: zaznaczono słupek {post_id}. "
                "Możesz przeciągnąć go myszą w trybie ręczne XY."
            )
        else:
            self.write_log(
                f"Podgląd: zaznaczono słupek {post_id}. "
                "Włącz tryb ręczne XY, żeby przeciągać pojedyncze słupki."
            )
        return

    if kind == "text":
        index = data.get("index")
        if index is None or index < 0 or index >= len(self.text_items):
            return
        self.editing_text_index = index
        self.preview_selected_element = {"kind": "text", "data": {"index": index}}
        item = self.text_items[index]
        self.set_text_fields(item)
        wall = self.normalize_text_wall_name(item.get("wall", ""))
        if wall:
            self.set_texts_filter_to_wall(wall, select_index=index)
        else:
            self.refresh_texts_tree()
            self.select_text_index(index)
        self.jump_to_selected_element_settings("text", {"index": index})
        self.draw_preview("selection.changed")
        self.write_log(
            f"Podgląd: zaznaczono tekst {index + 1}: '{self.text_items[index].get('text', '')}'. "
            "Przełączono na zakładkę Tekst. Możesz przeciągać tekst myszą, a obrót zmieniać kółkiem myszy."
        )
        return

    if kind == "preview_view":
        view_name = str(data.get("view", "")).strip().lower()
        self.preview_selected_element = {"kind": "preview_view", "data": {"view": view_name}}
        if view_name == "round_body":
            self.jump_to_selected_element_settings(kind, data)
            self.draw_preview("selection.changed")
            self.write_log("Podgląd: kliknięto okrągłą obudowę. Przełączono na zakładkę Obudowa.")
            return
        if view_name == "lid":
            self.jump_to_selected_element_settings("preview_view", {"view": view_name})
            self.draw_preview("selection.changed")
            self.write_log("Podgląd: kliknięto pokrywkę / lid top. Przełączono na zakładkę Pokrywka.")
            return
        if view_name in ["front", "back", "left", "right"]:
            self.jump_to_selected_element_settings("preview_view", {"view": view_name})
            self.draw_preview("selection.changed")
            self.write_log(f"Podgląd: kliknięto widok {view_name}. Przełączono na zakładkę Otwory.")
            return
        self.draw_preview("selection.changed")
        return

    if kind == "body_area":
        self.preview_selected_element = {"kind": kind, "data": dict(data)}
        self.jump_to_selected_element_settings(kind, data)
        self.draw_preview("selection.changed")
        self.write_log("Podgląd: kliknięto środek / body top. Przełączono na zakładkę Obudowa.")
        return

    if kind == "lid_area":
        self.preview_selected_element = {"kind": kind, "data": dict(data)}
        self.jump_to_selected_element_settings("lid_area", data)
        self.draw_preview("selection.changed")
        self.write_log("Podgląd: kliknięto pokrywkę / lid top. Przełączono na zakładkę Pokrywka.")
        return

class SelectionActionsMixin:
    def on_preview_click(self, event):
            return _impl_on_preview_click(self.app, event)

    def select_preview_element(self, kind, data):
            return _impl_select_preview_element(self.app, kind, data)

    def is_preview_quick_scad_button_at(self, x, y):
            """FIX259Q: sprawdza hover/click dla szybkiego przycisku SCAD na Canvasie."""
            try:
                x1, y1, x2, y2 = getattr(self, "preview_quick_scad_button_bbox", (None, None, None, None))
                return x1 is not None and float(x1) <= float(x) <= float(x2) and float(y1) <= float(y) <= float(y2)
            except Exception:
                return False
