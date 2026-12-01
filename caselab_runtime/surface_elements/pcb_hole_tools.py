# -*- coding: utf-8 -*-
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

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
    positive_float_from_entry,
) = app_symbols(
    __name__,
    "positive_float_from_entry",
)

class PcbHoleToolsMixin:
    """W1640 — wydzielony fragment edytora powierzchniowego."""

    def calculate_pcb_hole_post_positions(self, params=None):
        """FIX254G: wylicza ręczne XY słupków z otworem pod narożniki PCB.

        Domyślnie słupki są liczone względem obrysu PCB, a nie narożników obudowy.
        Dodatkowo, gdy aktywny jest panel FRONT/BACK w trybie "wpuszczany od przodu",
        odpowiednie słupki są automatycznie dosuwane do ścian i lekko wtapiane,
        aby zwolnić środek obudowy oraz ułatwić montaż paneli.
        Pozycje nadal można skorygować ręcznie.
        """
        if params is None:
            params = {}
        try:
            pcb_x = float(params.get("pcb_board_x", self.get_entry_float("pcb_board_x", 0.0)) or 0.0)
            pcb_y = float(params.get("pcb_board_y", self.get_entry_float("pcb_board_y", 0.0)) or 0.0)
            pcb_w = float(params.get("pcb_board_w", self.get_entry_float("pcb_board_w", 50.0)) or 50.0)
            pcb_l = float(params.get("pcb_board_l", self.get_entry_float("pcb_board_l", 80.0)) or 80.0)
            post_d = float(params.get("body_post_d", self.get_entry_float("body_post_d", self.get_entry_float("post_d", 7.0))) or 7.0)
            margin = float(params.get("pcb_post_edge_margin", self.get_entry_float("pcb_post_edge_margin", 5.0)) or 5.0)
            case_w = float(params.get("case_w", self.get_entry_float("case_w", 80.0)) or 80.0)
            case_l = float(params.get("case_l", self.get_entry_float("case_l", 120.0)) or 120.0)
            wall_left = float(params.get("wall_left", self.get_entry_float("wall_left", self.get_entry_float("wall", 2.4))) or 2.4)
            wall_right = float(params.get("wall_right", self.get_entry_float("wall_right", self.get_entry_float("wall", 2.4))) or 2.4)
            wall_front = float(params.get("wall_front", self.get_entry_float("wall_front", self.get_entry_float("wall", 2.4))) or 2.4)
            wall_back = float(params.get("wall_back", self.get_entry_float("wall_back", self.get_entry_float("wall", 2.4))) or 2.4)
            front_panel_enabled = bool(params.get("front_panel_enabled", self.front_panel_enabled_var.get() if hasattr(self, "front_panel_enabled_var") else False))
            back_panel_enabled = bool(params.get("back_panel_enabled", self.back_panel_enabled_var.get() if hasattr(self, "back_panel_enabled_var") else False))
            front_panel_mount = str(params.get("front_panel_mount", self.front_panel_mount_mode.get() if hasattr(self, "front_panel_mount_mode") else "wpuszczany od przodu"))
            back_panel_mount = str(params.get("back_panel_mount", self.back_panel_mount_mode.get() if hasattr(self, "back_panel_mount_mode") else "wpuszczany od przodu"))

            # Margines nie może wypchnąć słupka poza płytkę. Minimalnie trzymamy środek
            # słupka w obrębie obrysu PCB.
            margin_x = min(max(margin, post_d / 2.0), max(pcb_w / 2.0 - post_d / 2.0, post_d / 2.0))
            margin_y = min(max(margin, post_d / 2.0), max(pcb_l / 2.0 - post_d / 2.0, post_d / 2.0))
            x_abs = max(pcb_w / 2.0 - margin_x, post_d / 2.0)
            y_abs = max(pcb_l / 2.0 - margin_y, post_d / 2.0)

            inner_x = max(case_w / 2.0 - max(wall_left, wall_right) - post_d / 2.0 - 0.4, post_d / 2.0)
            inner_y = max(case_l / 2.0 - max(wall_front, wall_back) - post_d / 2.0 - 0.4, post_d / 2.0)
            x_abs = min(x_abs, inner_x)
            y_abs = min(y_abs, inner_y)

            left_x = pcb_x - x_abs
            right_x = pcb_x + x_abs
            front_y = pcb_y - y_abs
            back_y = pcb_y + y_abs

            front_recessed = front_panel_enabled and front_panel_mount == "wpuszczany od przodu"
            back_recessed = back_panel_enabled and back_panel_mount == "wpuszczany od przodu"
            # FIX254H:
            # Wtopienie musi wejść w ściankę, więc NIE wolno ograniczać pozycji
            # do starego inner_x/inner_y, bo to zatrzymywało słupek przed ścianą.
            wall_embed = min(max(post_d * 0.08, 0.25), 0.7)
            left_touch_x = -case_w / 2.0 + wall_left + post_d / 2.0 - wall_embed
            right_touch_x = case_w / 2.0 - wall_right - post_d / 2.0 + wall_embed
            front_touch_y = -case_l / 2.0 + wall_front + post_d / 2.0 - wall_embed
            back_touch_y = case_l / 2.0 - wall_back - post_d / 2.0 + wall_embed

            # Twarde granice zewnętrzne: słupek może wtopić się w ściankę,
            # ale nie może wyjść poza zewnętrzny obrys obudowy.
            outer_min_x = -case_w / 2.0 + post_d / 2.0
            outer_max_x = case_w / 2.0 - post_d / 2.0
            outer_min_y = -case_l / 2.0 + post_d / 2.0
            outer_max_y = case_l / 2.0 - post_d / 2.0

            # Przy panelu wpuszczanym od przodu dosuwamy słupki do ścian
            # i lekko je wtapiamy w materiał ścianki.
            if front_recessed or back_recessed:
                left_x = max(min(left_touch_x, outer_max_x), outer_min_x)
                right_x = max(min(right_touch_x, outer_max_x), outer_min_x)
            if front_recessed:
                front_y = max(min(front_touch_y, outer_max_y), outer_min_y)
            if back_recessed:
                back_y = max(min(back_touch_y, outer_max_y), outer_min_y)

            return {
                "post_fl_x": left_x,
                "post_fl_y": front_y,
                "post_fr_x": right_x,
                "post_fr_y": front_y,
                "post_bl_x": left_x,
                "post_bl_y": back_y,
                "post_br_x": right_x,
                "post_br_y": back_y,
            }
        except Exception:
            return None

    def apply_pcb_hole_posts_auto(self):
        """FIX253Y: ustawia słupki z otworem automatycznie pod obrys PCB."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (apply pcb hole posts auto).")
            return
        try:
            try:
                self.push_undo_state("Auto słupki z otworem pod PCB")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            positions = self.calculate_pcb_hole_post_positions()
            if not positions:
                raise ValueError("Nie udało się policzyć pozycji słupków pod PCB. Sprawdź wymiary PCB i obudowy.")
            for key, value in positions.items():
                self.set_entry_value(key, value)
            if hasattr(self, "post_position_mode"):
                self.post_position_mode.set("ręczne XY")
            if hasattr(self, "body_posts_var"):
                self.body_posts_var.set(1)
            if hasattr(self, "body_post_mode"):
                self.body_post_mode.set("normalne z otworem")
            for attr in ["post_fl_mode", "post_fr_mode", "post_bl_mode", "post_br_mode"]:
                if hasattr(self, attr):
                    getattr(self, attr).set("normalne z otworem")
            for attr in ["post_enabled_fl_var", "post_enabled_fr_var", "post_enabled_bl_var", "post_enabled_br_var"]:
                if hasattr(self, attr):
                    getattr(self, attr).set(1)
            # Wysokość słupków powinna odpowiadać wysokości PCB nad dnem.
            pcb_z = self.get_entry_float("pcb_board_z", self.get_entry_float("body_post_h", 4.0))
            if pcb_z > 0:
                self.set_entry_value("body_post_h", pcb_z)
                self.set_entry_value("post_h", pcb_z)
            self.draw_preview()
            self.write_log("FIX254H: ustawiono słupki z otworem pod PCB; przy panelu wpuszczanym od przodu słupki są dosunięte do ścian z realnym wtopieniem w materiał. Pozycje można dalej korygować ręcznie w tabeli słupków.")
        except Exception as e:
            messagebox.showerror("Auto słupki pod PCB", str(e))

    def apply_pcb_front_hole_back_clip_posts(self):
        """FIX254A: 2 przednie słupki z otworem + 2 tylne słupki z otworem i zatrzaskiem nad PCB."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (apply pcb front hole back clip posts).")
            return
        try:
            try:
                self.push_undo_state("Słupki PCB: front śruby + back zatrzaski")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.apply_pcb_hole_posts_auto()
            if hasattr(self, "body_post_mode"):
                self.body_post_mode.set("normalne z otworem")
            for attr, mode in [
                ("post_fl_mode", "normalne z otworem"),
                ("post_fr_mode", "normalne z otworem"),
                ("post_bl_mode", "z otworem + tylna podpora"),
                ("post_br_mode", "z otworem + tylna podpora"),
            ]:
                if hasattr(self, attr):
                    getattr(self, attr).set(mode)
            try:
                pcb_z = self.get_entry_float("pcb_board_z", self.get_entry_float("body_post_h", 4.0))
                self.set_entry_value("body_post_h", pcb_z)
                self.set_entry_value("post_h", pcb_z)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            for key, val in [("pcb_clip_clearance", 0.3), ("pcb_clip_lip_len", 2.4), ("pcb_clip_lip_th", 1.2), ("pcb_clip_lip_w", 5.0)]:
                if key in getattr(self, "entries", {}):
                    try:
                        if str(self.entries[key].get()).strip() == "":
                            self.set_entry_value(key, val)
                    except Exception:
                        self.set_entry_value(key, val)
            self.log("FIX254A: ustawiono mocowanie PCB: przód = 2 słupki z otworem, tył = 2 słupki z otworem + wycięcie/górna warga od góry PCB.")
            self.schedule_preview_update()
        except Exception as e:
            messagebox.showerror("Słupki PCB z zatrzaskiem", str(e))

    def set_manual_post_positions_from_offset(self):
        """Ustawia ręczne pozycje słupków na podstawie wymiarów obudowy i pola post_offset."""
        try:
            cw = positive_float_from_entry(self.entries["case_w"], "Szerokość obudowy")
            cl = positive_float_from_entry(self.entries["case_l"], "Długość obudowy")
            off = positive_float_from_entry(self.entries["post_offset"], "Odsunięcie słupków")
            positions = {
                "post_fl_x": -(cw / 2 - off),
                "post_fl_y": -(cl / 2 - off),
                "post_fr_x":  (cw / 2 - off),
                "post_fr_y": -(cl / 2 - off),
                "post_bl_x": -(cw / 2 - off),
                "post_bl_y":  (cl / 2 - off),
                "post_br_x":  (cw / 2 - off),
                "post_br_y":  (cl / 2 - off),
            }
            for key, value in positions.items():
                if key in self.entries:
                    self.entries[key].delete(0, "end")
                    self.entries[key].insert(0, f"{value:.2f}")
            if hasattr(self, "post_position_mode"):
                self.post_position_mode.set("ręczne XY")
            self.draw_preview()
            self.write_log("Przeliczono ręczne pozycje słupków z offsetu.")
        except Exception as e:
            messagebox.showerror("Błąd pozycji słupków", str(e))

    def set_m3_defaults(self):
        self.screw_type.set("M3")
        values = {
            "screw_hole_d": "2.8",
            "screw_head_d": "6.0",
            "post_d": "7.0",
            "post_h": "10.0",
            "body_post_d": "7.0",
            "body_post_h": "10.0",
            "body_post_hole_d": "2.8",
            "lid_post_d": "7.0",
            "lid_post_h": "6.0",
            "lid_post_hole_d": "2.8",
        }
        self.apply_entry_values(values)
        self.draw_preview()
        self.write_log("Ustawiono typowe wartości dla M3.")

    def set_m25_defaults(self):
        self.screw_type.set("M2.5")
        values = {
            "screw_hole_d": "2.3",
            "screw_head_d": "5.0",
            "post_d": "6.0",
            "post_h": "8.0",
            "body_post_d": "6.0",
            "body_post_h": "8.0",
            "body_post_hole_d": "2.3",
            "lid_post_d": "6.0",
            "lid_post_h": "5.0",
            "lid_post_hole_d": "2.3",
        }
        self.apply_entry_values(values)
        self.draw_preview()
        self.write_log("Ustawiono typowe wartości dla M2.5.")
