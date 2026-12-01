# -*- coding: utf-8 -*-
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import copy
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import traceback
from datetime import datetime
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    CUSTOM_TEXT_PRESETS_PATH,
    TEXT_PRESET_LIBRARY,
    parse_float,
    positive_number,
) = app_symbols(
    __name__,
    "CUSTOM_TEXT_PRESETS_PATH",
    "TEXT_PRESET_LIBRARY",
    "parse_float",
    "positive_number",
)

class TextEditorMixin:
    """W1640 — wydzielony fragment edytora powierzchniowego."""

    def text_mode_to_code(self, value):
        """Tryb tekstu z UI -> kod."""
        value = str(value or "").strip().lower()
        if "wkl" in value or "grawer" in value:
            return "engraved"
        if "wycin" in value or "wylot" in value:
            return "cut"
        return "raised"

    def text_code_to_mode(self, code):
        code = str(code or "raised").strip().lower()
        if code == "engraved":
            return "wklęsły / grawer"
        if code == "cut":
            return "wycinany na wylot"
        return "wypukły"

    def normalize_text_wall_name(self, wall):
        """FIX239I: normalizuje nazwę powierzchni tekstu z GUI/skrótów do kodu używanego przez generator."""
        value = str(wall or "lid").strip().lower()
        aliases = {
            "przód": "front",
            "przod": "front",
            "front wall": "front",
            "tył": "back",
            "tyl": "back",
            "back wall": "back",
            "lewa": "left",
            "prawa": "right",
            "spód": "bottom",
            "spod": "bottom",
            "dno": "bottom",
            "bottom": "bottom",
            "bootom": "bottom",
            "botom": "bottom",
            "body bottom": "bottom",
            "case bottom": "bottom",
            "spód body": "bottom",
            "spod body": "bottom",
            "spód obudowy": "bottom",
            "spod obudowy": "bottom",
            "lid": "lid",
            "pokrywka": "lid",
            "inside": "lid_inside",
            "środek": "lid_inside",
            "srodek": "lid_inside",
            "wewnątrz": "lid_inside",
            "wewnatrz": "lid_inside",
            "od środka": "lid_inside",
            "od srodka": "lid_inside",
            "lid inside": "lid_inside",
            "lid_inside": "lid_inside",
            "lid-inside": "lid_inside",
            "lid środek": "lid_inside",
            "lid srodek": "lid_inside",
            "lid od środka": "lid_inside",
            "lid od srodka": "lid_inside",
            "inside lid": "lid_inside",
            "front inside": "front_inside",
            "front_inside": "front_inside",
            "przód wewnątrz": "front_inside",
            "przod wewnatrz": "front_inside",
            "back inside": "back_inside",
            "back_inside": "back_inside",
            "tył wewnątrz": "back_inside",
            "tyl wewnatrz": "back_inside",
            "left inside": "left_inside",
            "left_inside": "left_inside",
            "lewa wewnątrz": "left_inside",
            "lewa wewnatrz": "left_inside",
            "right inside": "right_inside",
            "right_inside": "right_inside",
            "prawa wewnątrz": "right_inside",
            "prawa wewnatrz": "right_inside",
            "bottom inside": "bottom_inside",
            "bottom_inside": "bottom_inside",
            "dno wewnątrz": "bottom_inside",
            "dno wewnatrz": "bottom_inside",
            "spód wewnątrz": "bottom_inside",
            "spod wewnatrz": "bottom_inside",
            "pokrywka środek": "lid_inside",
            "pokrywka srodek": "lid_inside",
            "pokrywka od środka": "lid_inside",
            "pokrywka od srodka": "lid_inside",
            "środek lid": "lid_inside",
            "srodek lid": "lid_inside",
        }
        return aliases.get(value, value)

    def apply_text_surface_preview_mode(self, wall):
        """FIX239K: po wyborze powierzchni tekstu przełącza podgląd na pasujący rzut."""
        try:
            wall = self.normalize_text_wall_name(wall)
            if hasattr(self, "main_preview_projection"):
                if wall == "bottom":
                    self.main_preview_projection.set("spód")
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(1)
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(0)
                elif wall == "bottom_inside":
                    self.main_preview_projection.set("bottom inside")
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(1)
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(0)
                elif wall == "lid_inside":
                    self.main_preview_projection.set("lid inside")
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(1)
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(0)
                elif wall == "lid":
                    self.main_preview_projection.set("lid")
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(0)
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(0)
                elif wall in ["front", "back", "left", "right"]:
                    self.main_preview_projection.set(wall)
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(0)
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(0)
                elif wall in ["front_inside", "back_inside", "left_inside", "right_inside"]:
                    self.main_preview_projection.set(wall.replace("_", " "))
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(0)
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(0)
                elif wall == "panel_front":
                    self.main_preview_projection.set("panel front")
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(0)
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(0)
                elif wall == "panel_back":
                    self.main_preview_projection.set("panel back")
                    if hasattr(self, "show_lid_inside_preview"):
                        self.show_lid_inside_preview.set(0)
                    if hasattr(self, "show_body_bottom_preview"):
                        self.show_body_bottom_preview.set(0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def center_text_fields_for_wall(self, wall):
        """FIX242J: ustawia nowe teksty na środku ściany albo panelu."""
        try:
            wall = self.normalize_text_wall_name(wall)
            if wall in ["front", "back", "front_inside", "back_inside"]:
                x = 0.0
                y = 0.0
                z = self.get_entry_float("case_h", 20) / 2.0
            elif wall == "panel_front":
                x = self.get_entry_float("front_panel_x", 0)
                y = 0.0
                z = self.get_entry_float("front_panel_z", self.get_entry_float("case_h", 20) / 2.0)
            elif wall == "panel_back":
                x = self.get_entry_float("back_panel_x", 0)
                y = 0.0
                z = self.get_entry_float("back_panel_z", self.get_entry_float("case_h", 20) / 2.0)
            elif wall in ["left", "right", "left_inside", "right_inside"]:
                x = 0.0
                y = 0.0
                z = self.get_entry_float("case_h", 20) / 2.0
            elif wall in ["bottom", "bottom_inside", "lid", "lid_inside"]:
                x = 0.0
                y = 0.0
                z = 0.0
            else:
                return

            for widget, value in [
                (getattr(self, "text_x", None), x),
                (getattr(self, "text_y", None), y),
                (getattr(self, "text_z", None), z),
            ]:
                if widget is not None:
                    widget.delete(0, "end")
                    widget.insert(0, f"{float(value):g}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def set_text_wall_fields_defaults(self, wall):
        """FIX242J: ustawia nowe teksty domyślnie na środku wybranej ściany/panelu."""
        wall = self.normalize_text_wall_name(wall)
        try:
            self.text_wall.set(wall)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.apply_text_surface_preview_mode(wall)
        self.center_text_fields_for_wall(wall)

    def add_text_on_surface(self, wall):
        """FIX239J: szybkie dodanie nowego napisu na dowolnej obsługiwanej powierzchni."""
        try:
            wall = self.normalize_text_wall_name(wall)
            allowed = ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]
            if wall not in allowed:
                return
            self.set_text_wall_fields_defaults(wall)
            self.add_text_item()
        except Exception as e:
            self.log_exception("add_text_on_surface", e)

    def read_text_fields(self):
        """Pobiera napis z pól edycji."""
        content = self.text_content.get().strip()
        if not content:
            raise ValueError("Treść tekstu nie może być pusta.")

        item = {
            "text": content,
            "wall": self.normalize_text_wall_name(self.text_wall.get() or "lid"),
            "mode": self.text_mode_to_code(self.text_mode.get()),
            "x": parse_float(self.text_x.get() or "0", "Tekst X"),
            "y": parse_float(self.text_y.get() or "0", "Tekst Y"),
            "z": parse_float(self.text_z.get() or "10", "Tekst Z"),
            "size": positive_number(self.text_size.get() or "6", "Rozmiar"),
            "depth": positive_number(self.text_depth.get() or "1", "Grubość / głębokość tekstu"),
            "rotate": parse_float(self.text_rotate.get() or "0", "Obrót tekstu"),
            "font": self.text_font.get().strip() or "Liberation Sans",
            "align": self.text_align.get() or "center",
            "locked": bool(self.text_locked_var.get()) if hasattr(self, "text_locked_var") else False,
            "enabled": True,
        }

        allowed_text_walls = ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]
        if item["wall"] not in allowed_text_walls:
            raise ValueError("Wybierz ścianę tekstu.")
        try:
            # FIX239K: w polu GUI zawsze zostawiamy kod kanoniczny, bez aliasów typu 'inside' / 'spód'.
            self.text_wall.set(item["wall"])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if item["align"] not in ["left", "center", "right"]:
            item["align"] = "center"
        return item

    def set_text_fields(self, item):
        """Wpisuje napis do pól edycji."""
        # Z135: śledź instancję, aby reorder/usunięcie nie zmieniały celu zapisu.
        self._text_editor_identity = {
            "ref": item, "core_id": item.get("_core_id"),
            "index": getattr(self, "editing_text_index", None),
        }
        self.text_content.delete(0, "end")
        self.text_content.insert(0, str(item.get("text", "")))

        self.text_wall.set(self.normalize_text_wall_name(item.get("wall", "lid")))
        self.text_mode.set(self.text_code_to_mode(item.get("mode", "raised")))
        self.text_align.set(item.get("align", "center"))
        try:
            self.text_locked_var.set(1 if item.get("locked", False) else 0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        for widget, key, default in [
            (self.text_x, "x", 0),
            (self.text_y, "y", 0),
            (self.text_z, "z", 10),
            (self.text_size, "size", 6),
            (self.text_depth, "depth", 1),
            (self.text_rotate, "rotate", 0),
            (self.text_font, "font", "Liberation Sans"),
        ]:
            widget.delete(0, "end")
            widget.insert(0, str(item.get(key, default)))

    def refresh_texts_tree(self):
        if not hasattr(self, "texts_tree"):
            return
        old_suppress = getattr(self, "_suppress_text_select", False)
        self._suppress_text_select = True
        try:
            for item in self.texts_tree.get_children():
                self.texts_tree.delete(item)

            surface_filter = self.get_current_surface_filter_value("texts_surface_filter_var")
            for idx, t in enumerate(getattr(self, "text_items", [])):
                if not self.element_matches_surface_filter(t, surface_filter):
                    continue
                self.texts_tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    t.get("text", ""),
                    t.get("wall", ""),
                    self.text_code_to_mode(t.get("mode", "raised")),
                    t.get("x", ""),
                    t.get("y", ""),
                    t.get("z", ""),
                    t.get("size", ""),
                    t.get("depth", ""),
                    t.get("rotate", ""),
                    t.get("font", ""),
                    t.get("align", ""),
                    "tak" if t.get("locked", False) else "nie",
                )
            )
        finally:
            self._suppress_text_select = old_suppress

        self.refresh_element_filter_counters()

    def on_text_selected(self, event=None):
        if getattr(self, "_suppress_text_select", False):
            return
        if getattr(self, "_handling_text_selection", False):
            return
        selected = self.texts_tree.selection()
        if not selected:
            return

        try:
            focused = self.texts_tree.focus()
            index = int(focused if focused in selected else selected[0])
        except Exception:
            return
        if index < 0 or index >= len(self.text_items):
            return

        self._handling_text_selection = True
        try:
            if not self.guard_pending_editors_before_selection_change("text", index, parent=self):
                return
            # select_text_index sam utrzymuje blokadę do after_idle, więc nie
            # zdejmujemy jej ręcznie przed dostarczeniem TreeviewSelect.
            self.select_text_index(index)
            self.editing_text_index = index
            self.preview_selected_element = {"kind": "text", "data": {"index": index}}
            self.set_text_fields(self.text_items[index])
            # FIX241F: wyłączone automatyczne przełączanie filtra po kliknięciu napisu.
            self.draw_preview()
            self.update_context_highlight()
            self.write_log(f"Edytujesz tekst: {self.text_items[index].get('text', '')}")
        finally:
            self._handling_text_selection = False

    def get_selected_text_indices(self):
        """Zwraca indeksy zaznaczonych napisów albo aktualnie edytowany indeks."""
        indices = []
        try:
            if hasattr(self, "texts_tree"):
                for item_id in self.texts_tree.selection():
                    idx = int(item_id)
                    if 0 <= idx < len(self.text_items):
                        indices.append(idx)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if not indices:
            try:
                idx = self.editing_text_index
                if idx is not None and 0 <= int(idx) < len(self.text_items):
                    indices.append(int(idx))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return sorted(set(indices))

    def set_hole_wall_to_surface(self, wall):
        """FIX239X: szybkie ustawienie otworu/presetu na dowolną obsługiwaną powierzchnię."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (set hole wall to surface).")
            return
        try:
            wall = self.normalize_text_wall_name(wall)
            allowed = ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]
            if wall not in allowed:
                return
            self.hole_wall.set(wall)
            if wall in ["bottom", "bottom_inside", "lid", "lid_inside"]:
                self.hole_z.delete(0, "end")
                self.hole_z.insert(0, "0")
            elif wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                self.hole_y.delete(0, "end")
                self.hole_y.insert(0, "0")
                try:
                    if float(self.hole_z.get() or 0) == 0:
                        self.hole_z.delete(0, "end")
                        self.hole_z.insert(0, f"{self.get_entry_float('case_h', 20) / 2.0:g}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            elif wall in ["left", "left_inside", "right", "right_inside"]:
                self.hole_x.delete(0, "end")
                self.hole_x.insert(0, "0")
                try:
                    if float(self.hole_z.get() or 0) == 0:
                        self.hole_z.delete(0, "end")
                        self.hole_z.insert(0, f"{self.get_entry_float('case_h', 20) / 2.0:g}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            indices = []
            try:
                for item_id in self.holes_tree.selection():
                    idx = int(item_id)
                    if 0 <= idx < len(self.holes):
                        indices.append(idx)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if indices:
                self.push_undo_state(f"ustawienie otworów na {wall}")
                for idx in indices:
                    item = dict(self.holes[idx])
                    item["wall"] = wall
                    if wall in ["bottom", "bottom_inside", "lid", "lid_inside"]:
                        item["z"] = 0
                    elif wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                        item["y"] = 0
                        try:
                            if float(item.get("z", 0) or 0) == 0:
                                item["z"] = self.get_entry_float("case_h", 20) / 2.0
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    elif wall in ["left", "left_inside", "right", "right_inside"]:
                        item["x"] = 0
                        try:
                            if float(item.get("z", 0) or 0) == 0:
                                item["z"] = self.get_entry_float("case_h", 20) / 2.0
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    self.holes[idx] = self.clamp_hole_position(item)
                # Z126: nowy cel musi przejąć identity PRZED refreshem. Jeżeli
                # zmiana ściany ukryje go przez bieżący filtr, refresh ma prawo
                # wyczyścić stan i nic po nim nie może go ponownie wskrzesić.
                self.editing_hole_index = indices[0]
                self._remember_active_hole_identity(indices[0])
                self.preview_selected_element = {"kind": "hole", "data": {"index": indices[0]}}
                self.refresh_holes_tree()
                visible_indices = []
                for idx in indices:
                    try:
                        if self.holes_tree.exists(str(idx)):
                            self.holes_tree.selection_add(str(idx))
                            visible_indices.append(idx)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if visible_indices and getattr(self, "editing_hole_index", None) is not None:
                    self.set_hole_fields(self.holes[int(self.editing_hole_index)])
                self.write_log(f"Otwory ustawione na {wall}: {len(indices)}.")
            else:
                self.write_log(f"Pola otworu ustawione na ścianę {wall}. + otwór albo kliknij Aktualizuj.")
            self.apply_text_surface_preview_mode(wall)
            self.draw_preview()
        except Exception as e:
            self.log_exception("set_hole_wall_to_surface", e)

    def set_text_wall_to_surface(self, wall):
        """FIX239J: szybkie ustawienie napisu na dowolną obsługiwaną powierzchnię."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (set text wall to surface).")
            return
        try:
            wall = self.normalize_text_wall_name(wall)
            allowed = ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]
            if wall not in allowed:
                return
            self.set_text_wall_fields_defaults(wall)
            indices = self.get_selected_text_indices()
            if indices:
                self.push_undo_state(f"ustawienie napisów na {wall}")
                for idx in indices:
                    if 0 <= idx < len(self.text_items):
                        item = dict(self.text_items[idx])
                        item["wall"] = wall
                        if wall in ["bottom", "bottom_inside", "lid", "lid_inside"]:
                            item["z"] = 0
                        elif wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                            item["y"] = 0
                            if float(item.get("z", 0) or 0) == 0:
                                item["z"] = self.get_entry_float("case_h", 20) / 2.0
                        elif wall in ["left", "left_inside", "right", "right_inside"]:
                            item["x"] = 0
                            if float(item.get("z", 0) or 0) == 0:
                                item["z"] = self.get_entry_float("case_h", 20) / 2.0
                        self.text_items[idx] = item
                self.refresh_texts_tree()
                for idx in indices:
                    try:
                        self.texts_tree.selection_add(str(idx))
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.editing_text_index = indices[0]
                self.set_text_fields(self.text_items[indices[0]])
                self.preview_selected_element = {"kind": "text", "data": {"index": indices[0]}}
                self.write_log(f"Napisy ustawione na {wall}: {len(indices)}.")
            else:
                self.write_log(f"Pola tekstu ustawione na ścianę {wall}. Dodaj tekst albo kliknij Aktualizuj.")
            self.apply_text_surface_preview_mode(wall)
            self.draw_preview()
        except Exception as e:
            self.log_exception("set_text_wall_to_surface", e)

    def place_text_on_panel(self, side):
        """Ustawia napis na środku panelu front/back.

        Jeżeli zaznaczono istniejące napisy, aktualizuje je.
        Jeżeli nic nie zaznaczono, ustawia pola edycji pod nowy napis.
        """
        try:
            side = str(side).strip().lower()
            if side not in ["front", "back"]:
                return

            enabled_var = getattr(self, f"{side}_panel_enabled_var", None)
            if enabled_var is not None and not bool(enabled_var.get()):
                self.write_log(f"UWAGA: panel {side} jest wyłączony. Włącz panel albo użyj ręcznych współrzędnych.")

            panel_x = self.get_entry_float(f"{side}_panel_x", 0)
            panel_z = self.get_entry_float(f"{side}_panel_z", 10)

            self.text_wall.set(f"panel_{side}")
            self.text_x.delete(0, "end")
            self.text_x.insert(0, f"{panel_x:g}")
            self.text_y.delete(0, "end")
            self.text_y.insert(0, "0")
            self.text_z.delete(0, "end")
            self.text_z.insert(0, f"{panel_z:g}")

            indices = self.get_selected_text_indices()
            if indices:
                for idx in indices:
                    if 0 <= idx < len(self.text_items):
                        item = dict(self.text_items[idx])
                        item["wall"] = f"panel_{side}"
                        item["x"] = panel_x
                        item["y"] = 0
                        item["z"] = panel_z
                        self.text_items[idx] = item
                self.refresh_texts_tree()
                for idx in indices:
                    try:
                        self.texts_tree.selection_add(str(idx))
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.editing_text_index = indices[0]
                self.set_text_fields(self.text_items[indices[0]])
                self.preview_selected_element = {"kind": "text", "data": {"index": indices[0]}}
                self.write_log(f"Napisy ustawione na panelu {side}: {len(indices)}.")
            else:
                self.write_log(f"Pola tekstu ustawione jako panel_{side} na środku panelu. Dodaj tekst albo kliknij Aktualizuj.")

            self.draw_preview()
        except Exception as e:
            self.log_exception("place_text_on_panel", e)
            try:
                messagebox.showerror("Błąd ustawienia tekstu na panelu", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def add_text_item(self):
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (add text item).")
            return
        try:
            # FIX271ZD: jawnie wybrana powierzchnia wewnętrzna ma pierwszeństwo
            # przed aktywnym rzutem/filtrami. Wcześniej np. front_inside po
            # przełączeniu rzutu FRONT był ponownie nadpisywany na front.
            requested_wall = self.normalize_text_wall_name(
                self.text_wall.get() if hasattr(self, "text_wall") else ""
            )
            allowed_text_walls = {
                "front", "back", "left", "right", "bottom",
                "front_inside", "back_inside", "left_inside",
                "right_inside", "bottom_inside", "lid", "lid_inside",
                "panel_front", "panel_back",
            }
            # FIX278W1705B: jawnie wybrana ściana w formularzu jest zawsze
            # nadrzędna. W1705A aktywny filtr potrafił nadpisać także ściany
            # zewnętrzne, przez co napis trafiał na inną powierzchnię niż
            # wskazana przez użytkownika i nie był widoczny/przesuwalny w
            # aktualnym rzucie. Filtr jest używany wyłącznie wtedy, gdy pole
            # ściany nie zawiera poprawnej wartości.
            if requested_wall in allowed_text_walls:
                try:
                    self.text_wall.set(requested_wall)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                self.apply_text_filter_add_target()
            self.push_undo_state("dodanie tekstu")
            item = self.read_text_fields()
            self.warn_surface_context_mismatch("napis", item.get("wall", ""), "texts_surface_filter_var", "dodawanie")
            self.warn_projection_context_mismatch("napis", item.get("wall", ""), "dodawanie")
        except Exception as e:
            messagebox.showerror("Błąd tekstu", str(e))
            return

        item["wall"] = self.normalize_text_wall_name(item.get("wall", "lid"))
        self.text_items.append(item)
        self.editing_text_index = len(self.text_items) - 1
        self.apply_text_surface_preview_mode(item.get("wall"))
        try:
            self.text_wall.set(item.get("wall", "lid"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.refresh_texts_tree()
        # FIX278W1705E: korzystamy ze wspólnego, odpornego na opóźnione
        # <<TreeviewSelect>> zaznaczenia. Nie powstaje kolejka renderów ani
        # po dodaniu, ani przy późniejszym przesuwaniu napisu.
        self.select_text_index(self.editing_text_index)
        self.preview_selected_element = {"kind": "text", "data": {"index": self.editing_text_index}}
        self.draw_preview()
        try:
            # Klawisze strzałek mają od razu sterować zaznaczeniem na
            # podglądzie, a nie pozostawać w polu formularza.
            self.preview_canvas.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.update_context_highlight()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.write_log(f"Dodano tekst: {item['text']} / {item['wall']} / {self.text_code_to_mode(item['mode'])}")
        self.log_text_operation_details("dodano", item)
        self.warn_operation_can_be_undone("dodano napis", f"{item.get('text', '')} / {item.get('wall', '')}")

    def update_selected_text(self):
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (update selected text).")
            return
        # Z135: formularz wskazuje edytowany napis także przy Ctrl/Shift.
        index = self._get_active_text_editor_index()
        if index is None:
            self.write_log("Nie zaznaczono tekstu do aktualizacji.")
            return

        if index < 0 or index >= len(self.text_items):
            self.write_log("Nieprawidłowy indeks tekstu.")
            return

        try:
            from caselab_core.element_edit import merge_element_fields
            item = merge_element_fields(self.text_items[index], self.read_text_fields(), "text")
            self.push_undo_state("aktualizacja tekstu")
            self.warn_surface_context_mismatch("napis", item.get("wall", ""), "texts_surface_filter_var", "aktualizacja")
            self.warn_projection_context_mismatch("napis", item.get("wall", ""), "aktualizacja")
        except Exception as e:
            messagebox.showerror("Błąd tekstu", str(e))
            return

        item["wall"] = self.normalize_text_wall_name(item.get("wall", "lid"))
        self.text_items[index] = item
        self.editing_text_index = index
        self.set_text_fields(item)
        self.apply_text_surface_preview_mode(item.get("wall"))
        self.refresh_texts_tree()
        # FIX278W1705E: po zmianie ściany lub aktywnym filtrze wiersz o iid
        # równym indeksowi może nie istnieć w aktualnym Treeview. Używamy
        # odpornego helpera, który sprawdza exists() i utrzymuje blokadę
        # opóźnionego <<TreeviewSelect>> do after_idle. Sam model i aktywne
        # zaznaczenie pozostają poprawne także wtedy, gdy filtr ukrywa wiersz.
        self.select_text_index(index)
        self.preview_selected_element = {"kind": "text", "data": {"index": index}}
        self.draw_preview()
        self.write_log(f"Zaktualizowano tekst: {item['text']}")
        self.log_text_operation_details("zaktualizowano", item)
        self.warn_operation_can_be_undone("zaktualizowano napis", f"{item.get('text', '')} / {item.get('wall', '')}")

    def delete_selected_text(self):
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (delete selected text).")
            return
        selected = list(self.texts_tree.selection())
        if not selected:
            self.write_log("Nie zaznaczono tekstu do usunięcia.")
            return

        # FIX278W1718E: Delete omija walidację niezastosowanych pól formularza.
        # Usunięcie zaznaczonego napisu nie może być blokowane przez chwilowo
        # niepoprawną wartość wpisaną w edytorze.
        self.push_undo_state("usunięcie tekstu")
        indices = sorted([int(i) for i in selected], reverse=True)
        self.log_batch_operation_details("usunięcie", "napisy", self.text_items, indices)
        for idx in indices:
            if 0 <= idx < len(self.text_items):
                self.text_items.pop(idx)

        self.editing_text_index = None
        self._text_editor_identity = None
        try:
            self.clear_text_fields()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.refresh_texts_tree()
        self.draw_preview()
        self.write_log(f"Usunięto teksty: {len(indices)}")
        self.warn_operation_can_be_undone("usunięto napisy", f"liczba: {len(indices)}")

    def clear_text_fields(self):
        for widget in [
            self.text_content,
            self.text_x,
            self.text_y,
            self.text_z,
            self.text_size,
            self.text_depth,
            self.text_rotate,
            self.text_font,
        ]:
            widget.delete(0, "end")

        self.text_wall.set("lid")
        self.text_mode.set("wypukły")
        self.text_align.set("center")
        self.text_x.insert(0, "0")
        self.text_y.insert(0, "0")
        self.text_z.insert(0, "10")
        self.text_size.insert(0, "6")
        self.text_depth.insert(0, "1")
        self.text_rotate.insert(0, "0")
        self.text_font.insert(0, "Liberation Sans")
        try:
            self.text_locked_var.set(0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.editing_text_index = None
        self._text_editor_identity = None
        try:
            self.texts_tree.selection_remove(self.texts_tree.selection())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
        self.write_log("Wyczyszczono pola tekstu.")

    def _build_text_tab(self):
        """Delegat budowania zakładki napisów do modułu caselab_ui."""
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        build_text_tab = _runtime_ui_symbol("caselab_ui.tabs.text_tab", "build_text_tab")
        return build_text_tab(self)

    def get_selected_or_all_text_indices(self):
        """Zwraca zaznaczone teksty; jeśli brak zaznaczenia, aktywny tekst."""
        indices = self.get_selected_text_indices()
        if not indices:
            index = self.get_selected_text_index_from_preview()
            indices = [index] if index is not None else []
        return [i for i in indices if i is not None and 0 <= i < len(self.text_items)]

    def move_selected_text_in_list(self, direction):
        """Przenosi jeden zaznaczony napis wyżej/niżej w bieżącej kolejności listy."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (move selected text in list).")
            return
        indices = self.get_selected_text_indices()
        if len(indices) != 1:
            messagebox.showwarning("Wybierz jeden napis", "Zaznacz dokładnie jeden napis, który chcesz przenieść wyżej lub niżej.")
            return
        index = indices[0]
        try:
            visible_indices = [int(item_id) for item_id in self.texts_tree.get_children() if str(item_id).isdigit()]
        except Exception:
            visible_indices = list(range(len(self.text_items)))
        if index not in visible_indices:
            return
        position = visible_indices.index(index)
        target_position = position + (-1 if direction < 0 else 1)
        if target_position < 0 or target_position >= len(visible_indices):
            self.write_log("Napis jest już na skraju listy.")
            return
        target_index = visible_indices[target_position]
        if not self.prepare_pending_editors_for_mutation("zmiana kolejności napisów", parent=self):
            return
        self.push_undo_state("zmiana kolejności napisów")
        self.text_items[index], self.text_items[target_index] = self.text_items[target_index], self.text_items[index]
        new_index = target_index
        self.editing_text_index = new_index
        self.preview_selected_element = {"kind": "text", "data": {"index": new_index}}
        self.refresh_texts_tree()
        try:
            self.texts_tree.selection_set(str(new_index))
            self.texts_tree.focus(str(new_index))
            self.texts_tree.see(str(new_index))
            self.set_text_fields(self.text_items[new_index])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
        self.write_log(f"Przeniesiono napis {'wyżej' if direction < 0 else 'niżej'} na liście.")

    def align_selected_texts(self, axis, target):
        """Wyrównuje zaznaczone teksty do środka albo krawędzi obudowy/pokrywki."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (align selected texts).")
            return
        indices = self.get_selected_or_all_text_indices()
        if not indices:
            messagebox.showwarning("Brak zaznaczenia", "Zaznacz jeden lub więcej tekstów.")
            return

        try:
            case_w = self.get_entry_float("case_w", 0)
            case_l = self.get_entry_float("case_l", 0)
            case_h = self.get_entry_float("case_h", 0)
        except Exception:
            case_w = case_l = case_h = 0

        if not self.prepare_pending_editors_for_mutation("wyrównywanie napisów", parent=self):
            return
        self.push_undo_state("wyrównanie napisów")
        for index in indices:
            item = dict(self.text_items[index])
            wall = str(item.get("wall", "lid")).lower()

            if axis == "x":
                if target == "center":
                    item["x"] = 0
                elif target == "left":
                    item["x"] = -case_w / 2
                elif target == "right":
                    item["x"] = case_w / 2

            elif axis == "y":
                if target == "center":
                    item["y"] = 0
                elif target == "front":
                    item["y"] = -case_l / 2
                elif target == "back":
                    item["y"] = case_l / 2

            elif axis == "z":
                if target == "center":
                    item["z"] = case_h / 2
                elif target == "bottom":
                    item["z"] = 0
                elif target == "top":
                    item["z"] = case_h

            # Snap po wyrównaniu, jeśli aktywny.
            if axis in ["x", "y", "z"]:
                item[axis] = self.snap_preview_value(item.get(axis, 0))

            self.text_items[index] = item

        last_index = indices[-1]
        self.editing_text_index = last_index
        self.preview_selected_element = {"kind": "text", "data": {"index": last_index}}
        self.refresh_texts_tree()
        self.select_text_index(last_index)
        self.set_text_fields(self.text_items[last_index])
        self.draw_preview()
        self.write_log(f"Wyrównano teksty: {len(indices)} / {axis}={target}")
        self.log_batch_operation_details("wyrównanie", "napisy", self.text_items, indices, f"{axis}={target}")
        self.warn_operation_can_be_undone("wyrównano napisy", f"liczba: {len(indices)}")

    def distribute_selected_texts(self, axis):
        """Rozkłada zaznaczone teksty równomiernie po X/Y/Z."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (distribute selected texts).")
            return
        indices = self.get_selected_text_indices()
        if len(indices) < 3:
            messagebox.showwarning("Za mało tekstów", "Do rozłożenia równomiernego zaznacz co najmniej 3 teksty.")
            return

        values = []
        for index in indices:
            try:
                values.append((float(self.text_items[index].get(axis, 0)), index))
            except Exception:
                values.append((0, index))

        values.sort()
        min_val = values[0][0]
        max_val = values[-1][0]
        if min_val == max_val:
            self.write_log("Rozłożenie pominięte: wszystkie zaznaczone teksty mają tę samą pozycję.")
            return

        if not self.prepare_pending_editors_for_mutation("rozmieszczanie napisów", parent=self):
            return
        self.push_undo_state("rozłożenie napisów")
        step = (max_val - min_val) / (len(values) - 1)
        for order, (_, index) in enumerate(values):
            item = dict(self.text_items[index])
            item[axis] = self.snap_preview_value(min_val + order * step)
            self.text_items[index] = item

        last_index = values[-1][1]
        self.editing_text_index = last_index
        self.preview_selected_element = {"kind": "text", "data": {"index": last_index}}
        self.refresh_texts_tree()
        self.select_text_index(last_index)
        self.set_text_fields(self.text_items[last_index])
        self.draw_preview()
        self.write_log(f"Rozłożono równomiernie teksty: {len(indices)} po osi {axis.upper()}.")
        self.log_batch_operation_details("rozłożenie", "napisy", self.text_items, [idx for _, idx in values], f"oś={axis.upper()}")
        self.warn_operation_can_be_undone("rozłożono napisy", f"liczba: {len(indices)}")

    def copy_text_style_to_selected(self):
        """Kopiuje styl aktywnego tekstu na pozostałe zaznaczone teksty."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (copy text style to selected).")
            return
        indices = self.get_selected_text_indices()
        if len(indices) < 2:
            messagebox.showwarning("Za mało tekstów", "Zaznacz tekst źródłowy oraz co najmniej jeden tekst docelowy.")
            return

        if not self.prepare_pending_editors_for_mutation("kopiowanie stylu napisów", parent=self):
            return
        self.push_undo_state("kopiowanie stylu napisów")
        source_index = self.editing_text_index if self.editing_text_index in indices else indices[0]
        source = self.text_items[source_index]
        style_keys = ["mode", "size", "depth", "rotate", "font", "align", "locked"]

        changed = 0
        for index in indices:
            if index == source_index:
                continue
            item = dict(self.text_items[index])
            for key in style_keys:
                item[key] = source.get(key, item.get(key))
            self.text_items[index] = item
            changed += 1

        self.refresh_texts_tree()
        self.select_text_index(source_index)
        self.set_text_fields(self.text_items[source_index])
        self.draw_preview()
        self.write_log(f"Skopiowano styl tekstu źródłowego na {changed} tekstów.")
        self.log_batch_operation_details("kopiowanie stylu", "napisy", self.text_items, indices, f"źródło index={source_index}, zmieniono={changed}")
        self.warn_operation_can_be_undone("skopiowano styl napisu", f"zmieniono: {changed}")

    def get_text_preset_library(self):
        presets = {}
        presets.update(TEXT_PRESET_LIBRARY)
        for key, value in getattr(self, "custom_text_presets", {}).items():
            presets[key] = dict(value)
        return presets

    def load_custom_text_presets(self):
        self.custom_text_presets = {}
        path = CUSTOM_TEXT_PRESETS_PATH
        if not path.exists():
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key, value in data.items():
                    if not isinstance(value, dict):
                        continue
                    item = dict(value)
                    item.setdefault("text", key)
                    item.setdefault("wall", "lid")
                    item.setdefault("mode", "engraved")
                    item.setdefault("x", 0)
                    item.setdefault("y", 0)
                    item.setdefault("z", 10)
                    item.setdefault("size", 6)
                    item.setdefault("depth", 1)
                    item.setdefault("rotate", 0)
                    item.setdefault("font", "Liberation Sans")
                    item.setdefault("align", "center")
                    item.setdefault("locked", False)
                    self.custom_text_presets[key] = item
        except Exception:
            self.custom_text_presets = {}

    def save_custom_text_presets(self):
        data = {}
        for key, value in getattr(self, "custom_text_presets", {}).items():
            data[key] = dict(value)
        io_fs.save_text(CUSTOM_TEXT_PRESETS_PATH, json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')

    def refresh_text_preset_combo(self):
        if not hasattr(self, "text_preset_combo"):
            return
        names = list(TEXT_PRESET_LIBRARY.keys()) + sorted(self.custom_text_presets.keys())
        self.text_preset_combo["values"] = names
        if not self.text_preset_var.get() and names:
            self.text_preset_var.set(names[0])
        elif self.text_preset_var.get() not in names and names:
            self.text_preset_var.set(names[0])

    def duplicate_selected_text(self):
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (duplicate selected text).")
            return
        indices = self.get_selected_text_indices()
        if not indices:
            index = self.get_selected_text_index_from_preview()
            indices = [index] if index is not None else []
        if not indices:
            messagebox.showwarning("Brak zaznaczenia", "Zaznacz co najmniej jeden tekst na liście lub w podglądzie.")
            return

        self.warn_surface_distribution("napisy", indices, self.text_items, "duplikowanie napisów")
        if not self.prepare_pending_editors_for_mutation("duplikowanie napisów", parent=self):
            return
        self.push_undo_state("duplikowanie napisów")
        new_indices = []
        for index in indices:
            original = dict(self.text_items[index])
            copy_item = dict(original)
            copy_item["text"] = f"{original.get('text', 'tekst')}_copy"
            wall = copy_item.get("wall", "lid")
            if wall in ["front", "back", "lid"]:
                copy_item["x"] = round(float(copy_item.get("x", 0)) + 5, 3)
            else:
                copy_item["y"] = round(float(copy_item.get("y", 0)) + 5, 3)
            self.text_items.append(copy_item)
            new_indices.append(len(self.text_items) - 1)

        self.refresh_texts_tree()
        try:
            self.texts_tree.selection_set([str(i) for i in new_indices])
            self.texts_tree.see(str(new_indices[-1]))
            self.editing_text_index = new_indices[-1]
            self.set_text_fields(self.text_items[new_indices[-1]])
            self.preview_selected_element = {"kind": "text", "data": {"index": new_indices[-1]}}
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
        self.write_log(f"Duplikowano teksty: {len(new_indices)}")
        self.log_batch_operation_details("duplikowanie", "napisy źródłowe", self.text_items, indices, f"kopie: {len(new_indices)}")
        try:
            if new_indices:
                self.log_text_operation_details("ostatnia kopia", self.text_items[new_indices[-1]])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.warn_operation_can_be_undone("zduplikowano napisy", f"liczba kopii: {len(new_indices)}")

    def apply_text_preset(self):
        name = self.text_preset_var.get().strip()
        presets = self.get_text_preset_library()
        if not name or name not in presets:
            self.write_log("Nie wybrano poprawnego presetu tekstu.")
            return
        item = dict(presets[name])
        self.set_text_fields(item)
        self.write_log(f"Wczytano preset tekstu: {name}")

    def add_text_from_preset(self):
        # FIX239I/FIX241B: preset nie powinien przypadkiem uniemożliwiać dodania
        # na powierzchnię wybraną ręcznie albo przez aktywny filtr listy.
        try:
            current_wall = self.get_surface_filter_add_target("texts_surface_filter_var") or self.normalize_text_wall_name(self.text_wall.get())
        except Exception:
            current_wall = "lid"
        self.apply_text_preset()
        allowed = ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]
        if current_wall in allowed:
            self.set_text_wall_fields_defaults(current_wall)
        self.add_text_item()

    def save_current_text_as_preset(self):
        try:
            item = self.read_text_fields()
        except Exception as e:
            messagebox.showerror("Błąd tekstu", str(e))
            return
        name = simpledialog.askstring("Zapisz preset tekstu", "Podaj nazwę nowego presetu tekstu:", initialvalue=item.get("text", "Nowy napis"))
        if not name:
            return
        name = name.strip()
        if not name:
            return
        if name in TEXT_PRESET_LIBRARY:
            messagebox.showwarning("Nazwa zajęta", "Ta nazwa należy do wbudowanej biblioteki. Wybierz inną nazwę.")
            return
        self.custom_text_presets[name] = dict(item)
        self.save_custom_text_presets()
        self.refresh_text_preset_combo()
        self.text_preset_var.set(name)
        self.write_log(f"Zapisano własny preset tekstu: {name}")

    def delete_selected_text_preset(self):
        name = self.text_preset_var.get().strip()
        if not name:
            return
        if name not in self.custom_text_presets:
            messagebox.showinfo("Preset tekstu", "Można usuwać tylko własne presety tekstu.")
            return
        if not messagebox.askyesno("Usuń preset tekstu", f"Czy usunąć własny preset tekstu '{name}'?"):
            return
        del self.custom_text_presets[name]
        self.save_custom_text_presets()
        self.refresh_text_preset_combo()
        self.write_log(f"Usunięto własny preset tekstu: {name}")

    def export_custom_text_presets(self):
        if not self.custom_text_presets:
            messagebox.showinfo("Eksport presetów tekstu", "Brak własnych presetów tekstu do eksportu.")
            return
        path = filedialog.asksaveasfilename(
            title="Eksport presetów tekstu",
            defaultextension=".json",
            filetypes=[("Pliki JSON", "*.json"), ("Wszystkie pliki", "*.*")],
            initialfile="caselab3d_text_presets_export.json"
        )
        if not path:
            return
        try:
            io_fs.save_text(Path(path), json.dumps(self.custom_text_presets, indent=2, ensure_ascii=False), encoding='utf-8')
            self.write_log(f"Wyeksportowano presety tekstu do: {path}")
        except Exception as e:
            messagebox.showerror("Błąd eksportu", str(e))

    def import_custom_text_presets(self):
        path = filedialog.askopenfilename(
            title="Import presetów tekstu",
            filetypes=[("Pliki JSON", "*.json"), ("Wszystkie pliki", "*.*")]
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Nieprawidłowy format pliku presetów tekstu.")
            imported = 0
            for key, value in data.items():
                if not isinstance(value, dict):
                    continue
                item = dict(value)
                item.setdefault("text", key)
                item.setdefault("wall", "lid")
                item.setdefault("mode", "engraved")
                item.setdefault("x", 0)
                item.setdefault("y", 0)
                item.setdefault("z", 10)
                item.setdefault("size", 6)
                item.setdefault("depth", 1)
                item.setdefault("rotate", 0)
                item.setdefault("font", "Liberation Sans")
                item.setdefault("align", "center")
                item.setdefault("locked", False)
                self.custom_text_presets[str(key)] = item
                imported += 1
            self.save_custom_text_presets()
            self.refresh_text_preset_combo()
            self.write_log(f"Zaimportowano presety tekstu: {imported}")
        except Exception as e:
            messagebox.showerror("Błąd importu", str(e))
