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

def _impl_is_shift_event(self, event):
    try:
        state_shift = bool(int(getattr(event, "state", 0) or 0) & 0x0001)
    except Exception:
        state_shift = False
    return bool(state_shift or getattr(self, "preview_shift_key_down", False))

def _impl_is_ctrl_shift_event(self, event):
    """FIX253F: Ctrl+Shift jako bezpieczny skrót ramki zaznaczania.
    Ma odróżniać zaznaczanie ramką od zwykłego Shift+klik/przeciągania.
    """
    try:
        return bool(self.is_ctrl_event(event) and self.is_shift_event(event))
    except Exception:
        return False

def _impl_is_multi_select_event(self, event):
    """FIX271ZV: Ctrl+klik lub Shift+klik przełącza element w zaznaczeniu grupowym.
    Ctrl+Shift pozostaje zarezerwowane dla ramki zaznaczania.
    """
    try:
        ctrl = self.is_ctrl_event(event)
        shift = self.is_shift_event(event)
        return bool((ctrl or shift) and not (ctrl and shift))
    except Exception:
        return False

def _impl_sync_preview_multi_selection_to_trees(self):
    """Synchronizuje grupowe zaznaczenie podglądu z listą otworów i napisów."""
    items = self.get_preview_multi_selection()
    hole_ids = []
    text_ids = []
    for item in items:
        try:
            kind = item.get("kind")
            idx = int((item.get("data", {}) or {}).get("index", -1))
            if kind == "hole" and 0 <= idx < len(self.holes):
                hole_ids.append(str(idx))
            elif kind == "text" and 0 <= idx < len(self.text_items):
                text_ids.append(str(idx))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if hasattr(self, "holes_tree"):
            self.holes_tree.selection_remove(self.holes_tree.selection())
            existing = set(self.holes_tree.get_children(""))
            valid = [iid for iid in hole_ids if iid in existing]
            if valid:
                self.holes_tree.selection_set(valid)
                self.holes_tree.see(valid[-1])
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if hasattr(self, "texts_tree"):
            self.texts_tree.selection_remove(self.texts_tree.selection())
            existing = set(self.texts_tree.get_children(""))
            valid = [iid for iid in text_ids if iid in existing]
            if valid:
                self.texts_tree.selection_set(valid)
                self.texts_tree.see(valid[-1])
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_normalize_preview_element(self, kind, data):
    """Normalizuje identyfikator elementu podglądu do porównań grupowych."""
    kind = str(kind or "").strip()
    data = dict(data or {})
    try:
        if kind in ["hole", "text"]:
            return {"kind": kind, "data": {"index": int(data.get("index", -1))}}
        if kind == "pcb_clip":
            return {"kind": kind, "data": {"clip_id": int(data.get("clip_id", 1) or 1)}}
        if kind == "pcb_board":
            return {"kind": kind, "data": {"target": "pcb_board"}}
        if kind == "display":
            target = str(data.get("target", "lid_display_window") or "lid_display_window").strip().lower()
            if target == "lid_display":
                target = "lid_display_window"
            return {"kind": kind, "data": {"target": target}}
        if kind == "panel":
            return {"kind": kind, "data": {"side": str(data.get("side", "front")).lower()}}
        if kind == "post":
            return {"kind": kind, "data": {"post_id": str(data.get("post_id", "")).upper()}}
        if kind == "preview_view":
            return {"kind": kind, "data": {"view": str(data.get("view", "")).lower()}}
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return {"kind": kind, "data": data}

def _impl_preview_elements_equal(self, a, b):
    try:
        aa = self.normalize_preview_element(a.get("kind"), a.get("data", {}))
        bb = self.normalize_preview_element(b.get("kind"), b.get("data", {}))
        return aa.get("kind") == bb.get("kind") and aa.get("data") == bb.get("data")
    except Exception:
        return False

def _impl_add_preview_element_unique(self, items, kind, data):
    """FIX253F: dodaje element do listy zaznaczenia bez duplikatów."""
    try:
        candidate = self.normalize_preview_element(kind, data)
        if not candidate.get("kind"):
            return items
        for item in items:
            if self.preview_elements_equal(candidate, item):
                return items
        items.append(candidate)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return items

def _impl_collect_preview_elements_in_canvas_rect(self, x1, y1, x2, y2):
    """FIX253F: zbiera elementy, których środek hitboxa leży w ramce myszy."""
    rx1, rx2 = sorted([float(x1), float(x2)])
    ry1, ry2 = sorted([float(y1), float(y2)])
    allowed = {"hole", "text"}
    items = []
    for hb in list(getattr(self, "preview_hitboxes", []) or []):
        try:
            kind = str(hb.get("kind", ""))
            if kind not in allowed:
                continue
            bx1, by1, bx2, by2 = hb.get("bbox", (0, 0, 0, 0))
            cx = (float(bx1) + float(bx2)) / 2.0
            cy = (float(by1) + float(by2)) / 2.0
            if not (rx1 <= cx <= rx2 and ry1 <= cy <= ry2):
                continue
            data = dict(hb.get("data", {}) or {})
            # Dla grupy DB9/dowolnego otworu z group_id zaznacz od razu cały komplet.
            if kind == "hole":
                idx = int(data.get("index", -1))
                if 0 <= idx < len(getattr(self, "holes", [])):
                    group_id = str(self.holes[idx].get("group_id", "") or "")
                    group_indices = self.get_hole_group_indices(group_id) if group_id else []
                    if len(group_indices) > 1:
                        for gi in group_indices:
                            items = self.add_preview_element_unique(items, "hole", {"index": int(gi)})
                        continue
            items = self.add_preview_element_unique(items, kind, data)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return items

def _impl_apply_preview_marquee_selection(self, x1, y1, x2, y2, append=False):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="selection_marquee")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """FIX253F: stosuje zaznaczenie ramką i odświeża podgląd/listy."""
    found = self.collect_preview_elements_in_canvas_rect(x1, y1, x2, y2)
    if append:
        items = list(getattr(self, "preview_multi_selection", []) or [])
        for item in found:
            items = self.add_preview_element_unique(items, item.get("kind"), item.get("data", {}))
    else:
        items = found

    self.preview_multi_selection = items
    self.preview_selected_element = items[-1] if items else None
    self.sync_preview_multi_selection_to_trees()

    try:
        if len(items) == 1:
            item = items[0]
            self.select_preview_element(item.get("kind"), item.get("data", {}))
        else:
            self.clear_text_selection_from_preview()
            self.clear_hole_selection_from_preview()
            self.draw_preview()
            self.update_selected_preview_toolbar()
    except Exception:
        self.draw_preview()

    try:
        self.write_log(f"Ramka: zaznaczono elementy: {len(items)}" + (" (dodano do istniejącego zaznaczenia)." if append else "."))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return items

def _impl_is_preview_element_in_multi_selection(self, kind, **data):
    try:
        candidate = self.normalize_preview_element(kind, data)
        for item in list(getattr(self, "preview_multi_selection", []) or []):
            if self.preview_elements_equal(candidate, item):
                return True
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return False

def _impl_clear_preview_multi_selection(self):
    self.preview_multi_selection = []

def _impl_toggle_preview_multi_selection(self, kind, data, anchor=None):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="selection_group_toggle")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """FIX273E: niezależne zaznaczenie wielu otworów i napisów.

    Stan grupy jest przechowywany wyłącznie w ``preview_multi_selection``.
    Nie synchronizujemy go podczas kliknięcia z Treeview, ponieważ listy
    pojedynczego wyboru potrafiły natychmiast zredukować grupę do jednego elementu.
    """
    candidate = self.normalize_preview_element(kind, data)
    if candidate.get("kind") not in ("hole", "text"):
        return None

    items = list(getattr(self, "preview_multi_selection", []) or [])

    # Gdy rozpoczynamy Ctrl/Shift od wcześniej pojedynczo zaznaczonego elementu,
    # dołącz go jako pierwszy element grupy.
    if not items:
        first = None
        if isinstance(anchor, dict) and anchor.get("kind") in ("hole", "text"):
            first = self.normalize_preview_element(anchor.get("kind"), anchor.get("data", {}))
        if first is None:
            current = getattr(self, "preview_selected_element", None)
            if isinstance(current, dict) and current.get("kind") in ("hole", "text"):
                first = self.normalize_preview_element(current.get("kind"), current.get("data", {}))
        if first and not self.preview_elements_equal(first, candidate):
            items.append(first)

    found_index = None
    for i, item in enumerate(items):
        if self.preview_elements_equal(candidate, item):
            found_index = i
            break

    if found_index is None:
        items.append(candidate)
    else:
        items.pop(found_index)

    self.preview_multi_selection = items
    self.preview_selected_element = candidate if found_index is None else (items[-1] if items else None)

    # FIX278W1736: po Ctrl/Shift+klik grupa ma być natychmiastowym celem
    # klawiatury. Wcześniej samo zaznaczenie wielu elementów mogło pozostawić
    # fokus w Treeview/Entry, przez co strzałki zaczynały działać dopiero po
    # dodatkowym kliknięciu lub przeciągnięciu.
    try:
        active = self.preview_selected_element
        if items and isinstance(active, dict):
            self._preview_arrow_capture_active = True
            self._preview_arrow_capture_selection = {
                "kind": active.get("kind"),
                "data": dict(active.get("data", {}) or {}),
            }
            self.after_idle(self.preview_canvas.focus_set)
        elif not items:
            self._preview_arrow_capture_active = False
            self._preview_arrow_capture_selection = None
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Celowo brak sync_preview_multi_selection_to_trees().
    # Treeview pozostaje tylko listą edycyjną pojedynczego elementu.
    try:
        self.draw_preview()
    finally:
        self.update_selected_preview_toolbar()
    self.write_log(f"Grupa podglądu: zaznaczone elementy: {len(items)}.")
    return candidate

def _impl_get_preview_multi_selection(self):
    return list(getattr(self, "preview_multi_selection", []) or [])

def _impl_capture_multi_selection_original_state(self):
    """Zapisuje oryginalny stan elementów grupy do przeciągania myszą."""
    items = self.get_preview_multi_selection()
    captured = []
    for item in items:
        try:
            kind = item.get("kind")
            data = item.get("data", {})
            rec = {"kind": kind, "data": dict(data), "values": {}}

            if kind == "hole":
                idx = int(data.get("index", -1))
                if 0 <= idx < len(self.holes):
                    rec["values"] = dict(self.holes[idx])
                else:
                    continue
            elif kind == "text":
                idx = int(data.get("index", -1))
                if 0 <= idx < len(self.text_items):
                    rec["values"] = dict(self.text_items[idx])
                else:
                    continue
            elif kind == "display":
                rec["values"] = {
                    "lid_display_x": self.get_entry_float("lid_display_x", 0),
                    "lid_display_y": self.get_entry_float("lid_display_y", 0),
                }
            elif kind == "pcb_board":
                if hasattr(self, "pcb_board_locked_var") and bool(self.pcb_board_locked_var.get()):
                    continue
                rec["values"] = {
                    "pcb_board_x": self.get_entry_float("pcb_board_x", 0),
                    "pcb_board_y": self.get_entry_float("pcb_board_y", 0),
                }
            elif kind == "pcb_clip":
                clip_id = int(data.get("clip_id", 1) or 1)
                if clip_id not in [1, 2]:
                    continue
                rec["values"] = {
                    f"pcb_edge_holder_{clip_id}_x": self.get_entry_float(f"pcb_edge_holder_{clip_id}_x", 0),
                    f"pcb_edge_holder_{clip_id}_y": self.get_entry_float(f"pcb_edge_holder_{clip_id}_y", 0),
                }
            elif kind == "post":
                post_id = str(data.get("post_id", "")).lower()
                if post_id not in ["fl", "fr", "bl", "br"]:
                    continue
                try:
                    manual_mode = bool(self.post_position_mode.get() == "ręczne XY")
                except Exception:
                    manual_mode = False
                if not manual_mode:
                    continue
                rec["values"] = {
                    f"post_{post_id}_x": self.get_entry_float(f"post_{post_id}_x", 0),
                    f"post_{post_id}_y": self.get_entry_float(f"post_{post_id}_y", 0),
                }
            elif kind == "panel":
                side = str(data.get("side", "front")).lower()
                if side not in ["front", "back"] or self.get_preview_panel_lock_enabled():
                    continue
                rec["values"] = {
                    f"{side}_panel_x": self.get_entry_float(f"{side}_panel_x", 0),
                    f"{side}_panel_z": self.get_entry_float(f"{side}_panel_z", 0),
                }
            else:
                continue

            captured.append(rec)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return captured

def _impl_restore_and_move_multi_selection_drag_state(self, captured, dx, dy):
    """Ustawia elementy grupy wg stanu początkowego + dx/dy.

    W1745B1: jeżeli wielozaznaczenie jest dokładnie jednym presetem złożonym,
    nie przesuwamy jego członów osobno. Delegujemy cały ruch do tej samej
    sztywnej ścieżki co zwykły drag pojedynczego członu grupy. Dzięki temu:
    * nie wraca błąd składania grupy na granicy,
    * aktywny shape-fit jest przeliczany podczas KAŻDEJ klatki drag,
    * Mini3D dostaje już bieżące wymiary skróconych szczelin.
    """
    if not captured:
        return 0

    # Szybka ścieżka: całe zaznaczenie = jedna kompletna grupa otworów.
    try:
        if len(captured) >= 2 and all(str(rec.get("kind", "")) == "hole" for rec in captured):
            hole_records = []
            group_ids = set()
            walls = set()
            for rec in captured:
                idx = int((rec.get("data", {}) or {}).get("index", -1))
                values = dict(rec.get("values", {}) or {})
                if not (0 <= idx < len(self.holes)):
                    hole_records = []
                    break
                gid = str(values.get("group_id", "") or "")
                if not gid:
                    hole_records = []
                    break
                hole_records.append((idx, values))
                group_ids.add(gid)
                walls.add(str(values.get("wall", "front") or "front").lower())
            if hole_records and len(group_ids) == 1 and len(walls) == 1:
                gid = next(iter(group_ids))
                full_group = set(self.get_hole_group_indices(gid))
                selected_group = {idx for idx, _values in hole_records}
                mover = getattr(self, "apply_group_delta_from_originals", None)
                if full_group == selected_group and callable(mover):
                    wall = next(iter(walls))
                    gdx = gdy = gdz = 0.0
                    if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                        gdx, gdz = dx, dy
                    elif wall in ["left", "left_inside", "right", "right_inside"]:
                        gdy, gdz = dx, dy
                    elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                        gdx, gdy = dx, dy
                    return int(mover(hole_records, gdx, gdy, gdz) or 0)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    moved_count = 0
    moved_hole_indices = []

    def set_from_original(key, base_value, delta):
        self.set_entry_value(key, self.snap_preview_value(float(base_value) + float(delta)))

    for rec in captured:
        try:
            kind = rec.get("kind")
            data = rec.get("data", {})
            values = rec.get("values", {})

            if kind == "hole":
                idx = int(data.get("index", -1))
                if 0 <= idx < len(self.holes):
                    item = dict(values)
                    wall = str(item.get("wall", "front")).lower()
                    if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                        item["x"] = self.snap_preview_value(float(values.get("x", 0)) + dx)
                        item["z"] = self.snap_preview_value(float(values.get("z", 0)) + dy)
                    elif wall in ["left", "left_inside", "right", "right_inside"]:
                        item["y"] = self.snap_preview_value(float(values.get("y", 0)) + dx)
                        item["z"] = self.snap_preview_value(float(values.get("z", 0)) + dy)
                    elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                        item["x"] = self.snap_preview_value(float(values.get("x", 0)) + dx)
                        item["y"] = self.snap_preview_value(float(values.get("y", 0)) + dy)
                    item = self.clamp_hole_position(item)
                    self.holes[idx] = item
                    moved_hole_indices.append(idx)
                    moved_count += 1

            elif kind == "text":
                idx = int(data.get("index", -1))
                if 0 <= idx < len(self.text_items):
                    item = dict(values)
                    wall = str(item.get("wall", "lid")).lower()
                    if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                        item["x"] = self.snap_preview_value(float(values.get("x", 0)) + dx)
                        item["z"] = self.snap_preview_value(float(values.get("z", 0)) + dy)
                    elif wall in ["left", "left_inside", "right", "right_inside"]:
                        item["y"] = self.snap_preview_value(float(values.get("y", 0)) + dx)
                        item["z"] = self.snap_preview_value(float(values.get("z", 0)) + dy)
                    elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                        item["x"] = self.snap_preview_value(float(values.get("x", 0)) + dx)
                        item["y"] = self.snap_preview_value(float(values.get("y", 0)) + dy)
                    self.text_items[idx] = item
                    moved_count += 1

            elif kind == "display":
                new_x = float(values.get("lid_display_x", 0)) + dx
                new_y = float(values.get("lid_display_y", 0)) + dy
                try:
                    min_x, max_x, min_y, max_y = self.get_display_drag_bounds()
                    new_x = self.clamp_preview_value(new_x, min_x, max_x)
                    new_y = self.clamp_preview_value(new_y, min_y, max_y)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.set_entry_value("lid_display_x", self.snap_preview_value(new_x))
                self.set_entry_value("lid_display_y", self.snap_preview_value(new_y))
                moved_count += 1

            elif kind == "pcb_board":
                if hasattr(self, "pcb_board_locked_var") and bool(self.pcb_board_locked_var.get()):
                    continue
                set_from_original("pcb_board_x", values.get("pcb_board_x", 0), dx)
                set_from_original("pcb_board_y", values.get("pcb_board_y", 0), dy)
                moved_count += 1

            elif kind == "pcb_clip":
                clip_id = int(data.get("clip_id", 1) or 1)
                if clip_id in [1, 2]:
                    set_from_original(f"pcb_edge_holder_{clip_id}_x", values.get(f"pcb_edge_holder_{clip_id}_x", 0), dx)
                    set_from_original(f"pcb_edge_holder_{clip_id}_y", values.get(f"pcb_edge_holder_{clip_id}_y", 0), dy)
                    moved_count += 1

            elif kind == "post":
                post_id = str(data.get("post_id", "")).lower()
                if post_id in ["fl", "fr", "bl", "br"]:
                    set_from_original(f"post_{post_id}_x", values.get(f"post_{post_id}_x", 0), dx)
                    set_from_original(f"post_{post_id}_y", values.get(f"post_{post_id}_y", 0), dy)
                    moved_count += 1

            elif kind == "panel":
                side = str(data.get("side", "front")).lower()
                if side in ["front", "back"]:
                    set_from_original(f"{side}_panel_x", values.get(f"{side}_panel_x", 0), dx)
                    set_from_original(f"{side}_panel_z", values.get(f"{side}_panel_z", 0), dy)
                    moved_count += 1

        except Exception as e:
            try:
                self.write_log(f"Grupa: błąd przeciągania elementu {rec.get('kind')}: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if moved_hole_indices:
        try:
            reapplier = getattr(self, "_reapply_active_shape_fit_for_indices", None)
            if callable(reapplier):
                reapplier(moved_hole_indices)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return moved_count

def _impl_move_one_preview_element_key_by_delta(self, element, dx, dy):
    """Przesuwa jeden element o dx/dy bez zapisu undo. Używane przez ruch grupowy."""
    kind = element.get("kind")
    data = element.get("data", {})
    moved = False

    # FIX278W1742A: grupowe przesuwanie strzałkami pomija każdy element
    # zablokowany tym samym poleceniem, które blokuje przeciąganie myszą.
    try:
        if self.is_selected_preview_locked_for_menu(element):
            return False
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def add_entry_delta(key, delta):
        old_value = self.get_entry_float(key, 0)
        self.set_entry_value(key, self.snap_preview_value(old_value + delta))

    try:
        if kind == "hole":
            index = int(data.get("index", -1))
            if 0 <= index < len(self.holes):
                item = dict(self.holes[index])
                wall = str(item.get("wall", "front")).lower()
                if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + dx)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + dy)
                elif wall in ["left", "left_inside", "right", "right_inside"]:
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dx)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + dy)
                elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                    group_dx = -dx if wall == "lid_inside" else dx
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + group_dx)
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dy)
                item = self.clamp_hole_position(item)
                self.holes[index] = item
                moved = True

        elif kind == "text":
            index = int(data.get("index", -1))
            if 0 <= index < len(self.text_items):
                item = dict(self.text_items[index])
                wall = str(item.get("wall", "lid")).lower()
                if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + dx)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + dy)
                elif wall in ["left", "left_inside", "right", "right_inside"]:
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dx)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + dy)
                elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                    group_dx = -dx if wall == "lid_inside" else dx
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + group_dx)
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dy)
                self.text_items[index] = item
                moved = True

        elif kind == "display":
            # Grupowe strzałki zachowują dokładny target elementu LID/display.
            projection = self._preview_projection_value()
            inside_view = projection in ["lid inside", "lid_inside", "lid od środka", "lid od srodka", "pokrywka od środka", "pokrywka od srodka"]
            if projection == "auto":
                try:
                    inside_view = bool(self.show_lid_inside_preview.get())
                except Exception:
                    inside_view = False
            display_dx = -dx if inside_view else dx
            target = str(data.get("target", "lid_display_window") or "lid_display_window").strip().lower()
            if target == "lid_display":
                target = "lid_display_window"
            fields = {
                "lid_display_window": ("lid_display_x", "lid_display_y"),
                "lid_display_frame": ("lid_display_frame_x", "lid_display_frame_y"),
                "lid_display_bezel": ("lid_display_bezel_x", "lid_display_bezel_y"),
                "lid_display_posts": ("lid_display_posts_x", "lid_display_posts_y"),
            }.get(target)
            if fields is None and (target.startswith("lid_post_") or target.startswith("lid_hole_")):
                fields = (f"{target}_x", f"{target}_y")
            if fields is not None:
                x_key, y_key = fields
                new_x = self.get_entry_float(x_key, 0) + display_dx
                new_y = self.get_entry_float(y_key, 0) + dy
                try:
                    min_x, max_x, min_y, max_y = self.get_display_drag_bounds(target)
                    new_x = self.clamp_preview_value(new_x, min_x, max_x)
                    new_y = self.clamp_preview_value(new_y, min_y, max_y)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.set_entry_value(x_key, self.snap_preview_value(new_x))
                self.set_entry_value(y_key, self.snap_preview_value(new_y))
                moved = True

        elif kind == "pcb_board":
            if hasattr(self, "pcb_board_locked_var") and bool(self.pcb_board_locked_var.get()):
                return False
            add_entry_delta("pcb_board_x", dx)
            add_entry_delta("pcb_board_y", dy)
            moved = True

        elif kind == "pcb_clip":
            clip_id = int(data.get("clip_id", 1) or 1)
            if clip_id in [1, 2]:
                add_entry_delta(f"pcb_edge_holder_{clip_id}_x", dx)
                add_entry_delta(f"pcb_edge_holder_{clip_id}_y", dy)
                moved = True

        elif kind == "post":
            post_id = str(data.get("post_id", "")).lower()
            if post_id in ["fl", "fr", "bl", "br"]:
                try:
                    manual_mode = bool(self.post_position_mode.get() == "ręczne XY")
                except Exception:
                    manual_mode = False
                if manual_mode:
                    add_entry_delta(f"post_{post_id}_x", dx)
                    add_entry_delta(f"post_{post_id}_y", dy)
                    moved = True

        elif kind == "panel":
            side = str(data.get("side", "front")).lower()
            if side in ["front", "back"] and not self.get_preview_panel_lock_enabled():
                add_entry_delta(f"{side}_panel_x", dx)
                add_entry_delta(f"{side}_panel_z", dy)
                moved = True
    except Exception as e:
        try:
            self.write_log(f"Grupa: błąd przesuwania elementu {kind}: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    return moved

def _impl_move_preview_selection_group_by_delta(self, dx, dy):
    """Przesuwa grupowe zaznaczenie o dx/dy."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (move preview selection group by delta).")
        return
    items = self.get_preview_multi_selection()
    if len(items) < 2:
        return False

    # FIX278W1742A: nie twórz pustego kroku Undo, gdy cała grupa jest
    # zablokowana. Przy grupie mieszanej przesuwamy wyłącznie elementy odblokowane.
    movable_items = []
    for item in items:
        try:
            if self.is_selected_preview_locked_for_menu(item):
                continue
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        movable_items.append(item)
    if not movable_items:
        self.write_log("Grupa: wszystkie zaznaczone elementy są zablokowane.")
        return False

    # W1745B1: strzałki dla pełnego presetu złożonego korzystają z tej samej
    # sztywnej ścieżki co drag. To również uruchamia aktywne dopasowanie do łuku.
    try:
        if len(movable_items) == len(items) and len(items) >= 2 and all(str(it.get("kind", "")) == "hole" for it in items):
            indices = [int((it.get("data", {}) or {}).get("index", -1)) for it in items]
            valid = [i for i in indices if 0 <= i < len(self.holes)]
            gids = {str(self.holes[i].get("group_id", "") or "") for i in valid}
            walls = {str(self.holes[i].get("wall", "front") or "front").lower() for i in valid}
            if len(valid) == len(items) and len(gids) == 1 and len(walls) == 1 and next(iter(gids), ""):
                gid = next(iter(gids))
                if set(valid) == set(self.get_hole_group_indices(gid)):
                    wall = next(iter(walls))
                    originals = [(i, dict(self.holes[i])) for i in valid]
                    gdx = gdy = gdz = 0.0
                    # W1745D1: podczas ruchu strzałkami pełnego presetu używamy
                    # orientacji ekranu. LEFT/RIGHT mają pion=Y i poziom=Z, więc
                    # stare ogólne dx->Y / dy->Z było nieintuicyjne.
                    arrow_ctx = getattr(self, "_preview_group_arrow_context", None)
                    if isinstance(arrow_ctx, dict) and arrow_ctx.get("keysym"):
                        from caselab_core.preview_arrow_mapping import compound_arrow_model_deltas
                        gdx, gdy, gdz = compound_arrow_model_deltas(
                            wall,
                            arrow_ctx.get("keysym"),
                            arrow_ctx.get("step", 0.0),
                            arrow_ctx.get("drag_axes", []),
                        )
                    elif wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                        gdx, gdz = dx, dy
                    elif wall in ["left", "left_inside", "right", "right_inside"]:
                        gdy, gdz = dx, dy
                    elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                        gdx, gdy = dx, dy
                    mover = getattr(self, "apply_group_delta_from_originals", None)
                    if callable(mover):
                        self.push_undo_state("przesunięcie grupy elementów")
                        moved_count = int(mover(originals, gdx, gdy, gdz) or 0)
                        self.refresh_holes_tree()
                        self.draw_preview()
                        self.schedule_floating_preview_object_info_update(delay=40)
                        # Formularz aktywnego członu musi odpowiadać automatycznie
                        # zmienionemu W/R, inaczej guard pokazuje fałszywe "zmiany".
                        try:
                            idx = int(getattr(self, "editing_hole_index", -1))
                            if idx in valid:
                                self.set_hole_fields(self.holes[idx])
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                        self.write_log(f"Grupa: przesunięto preset złożony: {moved_count}/{len(items)}.")
                        return moved_count > 0
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self.push_undo_state("przesunięcie grupy elementów")
    moved_count = 0
    moved_hole_indices = []
    for item in movable_items:
        if self.move_one_preview_element_key_by_delta(item, dx, dy):
            moved_count += 1
            try:
                if str(item.get("kind", "")) == "hole":
                    moved_hole_indices.append(int((item.get("data", {}) or {}).get("index", -1)))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if moved_hole_indices:
        try:
            reapplier = getattr(self, "_reapply_active_shape_fit_for_indices", None)
            if callable(reapplier):
                reapplier(moved_hole_indices)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self.refresh_holes_tree()
    if hasattr(self, "texts_tree"):
        self.refresh_texts_tree()
    self.draw_preview()
    self.schedule_floating_preview_object_info_update(delay=40)
    self.write_log(f"Grupa: przesunięto elementy: {moved_count}/{len(items)} (odblokowane: {len(movable_items)}).")
    return moved_count > 0

class SelectionModelMixin:
    def is_shift_event(self, event):
            return _impl_is_shift_event(self.app, event)

    def is_ctrl_shift_event(self, event):
            return _impl_is_ctrl_shift_event(self.app, event)

    def is_multi_select_event(self, event):
            return _impl_is_multi_select_event(self.app, event)

    def sync_preview_multi_selection_to_trees(self):
            return _impl_sync_preview_multi_selection_to_trees(self.app)

    def normalize_preview_element(self, kind, data):
            return _impl_normalize_preview_element(self.app, kind, data)

    def preview_elements_equal(self, a, b):
            return _impl_preview_elements_equal(self.app, a, b)

    def add_preview_element_unique(self, items, kind, data):
            return _impl_add_preview_element_unique(self.app, items, kind, data)

    def collect_preview_elements_in_canvas_rect(self, x1, y1, x2, y2):
            return _impl_collect_preview_elements_in_canvas_rect(self.app, x1, y1, x2, y2)

    def apply_preview_marquee_selection(self, x1, y1, x2, y2, append=False):
            return _impl_apply_preview_marquee_selection(self.app, x1, y1, x2, y2, append)

    def is_preview_element_in_multi_selection(self, kind, **data):
            return _impl_is_preview_element_in_multi_selection(self.app, kind, **data)

    def clear_preview_multi_selection(self):
            return _impl_clear_preview_multi_selection(self.app)

    def toggle_preview_multi_selection(self, kind, data, anchor=None):
            return _impl_toggle_preview_multi_selection(self.app, kind, data, anchor)

    def get_preview_multi_selection(self):
            return _impl_get_preview_multi_selection(self.app)

    def capture_multi_selection_original_state(self):
            return _impl_capture_multi_selection_original_state(self.app)

    def restore_and_move_multi_selection_drag_state(self, captured, dx, dy):
            return _impl_restore_and_move_multi_selection_drag_state(self.app, captured, dx, dy)

    def move_one_preview_element_key_by_delta(self, element, dx, dy):
            return _impl_move_one_preview_element_key_by_delta(self.app, element, dx, dy)

    def move_preview_selection_group_by_delta(self, dx, dy):
            return _impl_move_preview_selection_group_by_delta(self.app, dx, dy)
