# -*- coding: utf-8 -*-
"""FIX278W1400 — projektowanie paneli i gotowe elementy panelowe.

Funkcje implementacyjne otrzymują bezpośrednio instancję CaseLabApp,
dzięki czemu zachowują poprawne rodzicielstwo widżetów Tkinter.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
import copy
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import traceback
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    APP_VERSION,
    APP_VERSION_LABEL,
    PANEL_ELEMENTS_DIR,
    PANEL_SETTINGS_DIR,
    TEMPLATES_DIR,
) = app_symbols(
    __name__,
    "APP_VERSION",
    "APP_VERSION_LABEL",
    "PANEL_ELEMENTS_DIR",
    "PANEL_SETTINGS_DIR",
    "TEMPLATES_DIR",
)

def _impl_fit_case_to_panel_mounts(self):
    """FIX270I: powiększa długość obudowy tylko na żądanie, aby szyny paneli
    wsuwanych od góry nie nachodziły na PCB. Nie przesuwa PCB ani złączy.
    Zwiększenie jest symetryczne, dlatego wymagana korekta od jednej ściany
    powoduje podwojenie brakującego luzu w wymiarze case_l.
    """
    try:
        if not hasattr(self, "entries") or "case_l" not in self.entries:
            return
        pcb_enabled = bool(self.pcb_board_enabled_var.get()) if hasattr(self, "pcb_board_enabled_var") else True
        if not pcb_enabled:
            messagebox.showinfo("Dopasowanie obudowy", "PCB jest wyłączone — nie ma obrysu odniesienia dla szyn paneli.")
            return

        case_l = self.get_entry_float("case_l", 0)
        wall_front = self.get_entry_float("wall_front", 0)
        wall_back = self.get_entry_float("wall_back", 0)
        pcb_y = self.get_entry_float("pcb_board_y", 0)
        pcb_l = self.get_entry_float("pcb_board_l", 0)
        panel_th = self.get_entry_float("panel_th", 1.2)
        pocket_clear = self.get_entry_float("panel_pocket_clearance", self.get_entry_float("panel_clearance", 0.25))
        target_clear = 0.5
        pcb_y1 = pcb_y - pcb_l / 2
        pcb_y2 = pcb_y + pcb_l / 2
        required_extra = 0.0
        details = []

        def flag(name, default=False):
            var = getattr(self, name, None)
            try:
                return bool(var.get()) if var is not None else bool(default)
            except Exception:
                return bool(default)

        for side in ("front", "back"):
            enabled = flag(f"{side}_panel_enabled_var", False)
            mount_var = getattr(self, f"{side}_panel_mount_mode", None)
            mount = str(mount_var.get()) if mount_var is not None else ""
            if not enabled or mount != "wsuwany od góry":
                continue
            wall_y = (-case_l / 2 + wall_front) if side == "front" else (case_l / 2 - wall_back)
            left_on = flag(f"{side}_slide_left_rail_var", True)
            right_on = flag(f"{side}_slide_right_rail_var", True)
            stop_on = flag(f"{side}_slide_bottom_stop_var", True)
            left_d = self.get_entry_float(f"{side}_slide_left_rail_d", 0) if left_on else 0
            right_d = self.get_entry_float(f"{side}_slide_right_rail_d", 0) if right_on else 0
            stop_d = self.get_entry_float(f"{side}_slide_stop_d", 0) if stop_on else 0
            max_depth = panel_th + 2 * pocket_clear + max(left_d, right_d, stop_d)
            if side == "front":
                clear_y = pcb_y1 - (wall_y + max_depth)
            else:
                clear_y = (wall_y - max_depth) - pcb_y2
            deficiency = max(0.0, target_clear - clear_y)
            if deficiency > 0:
                required_extra = max(required_extra, 2.0 * deficiency)
                details.append(f"{side.upper()}: brak {deficiency:.2f} mm")

        if required_extra <= 0.001:
            messagebox.showinfo("Dopasowanie obudowy", "Obudowa ma już co najmniej 0,5 mm luzu między PCB a strefą szyn paneli.")
            return

        new_case_l = case_l + required_extra
        self.entries["case_l"].delete(0, "end")
        self.entries["case_l"].insert(0, f"{new_case_l:.2f}".rstrip("0").rstrip("."))
        try:
            self.push_parameter_history("case_l", str(case_l), self.entries["case_l"].get())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.write_log(
            f"Dopasowanie obudowy do paneli: case_l {case_l:.2f} -> {new_case_l:.2f} mm; "
            + ", ".join(details)
            + ". PCB i złącza nie zostały przesunięte."
        )
        self.schedule_preview_update()
        messagebox.showinfo(
            "Dopasowanie obudowy",
            f"Zwiększono długość obudowy z {case_l:.2f} do {new_case_l:.2f} mm.\n"
            "PCB i złącza pozostały w swoich współrzędnych. Uruchom ponownie audyt."
        )
    except Exception as e:
        try:
            self.log_exception("fit_case_to_panel_mounts", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        messagebox.showerror("Dopasowanie obudowy", f"Nie udało się dopasować obudowy:\n{e}")


def _impl_get_connector_offset_settings(self):
    """FIX250W: pobiera parametry offsetu złączy z głównego okna, nie tylko z kreatora."""
    def f(key, default):
        try:
            return float(self.entries.get(key).get() or default)
        except Exception:
            return float(default)
    try:
        auto = bool(self.connector_offset_auto_var.get()) if hasattr(self, "connector_offset_auto_var") else False
    except Exception:
        auto = False
    return {
        "auto": auto,
        "front_overhang": max(f("front_connector_overhang", 6.0), 0.0),
        "back_overhang": max(f("back_connector_overhang", 0.0), 0.0),
        "front_gap": max(f("front_connector_target_gap", 1.2), 0.2),
        "back_gap": max(f("back_connector_target_gap", 1.2), 0.2),
    }


def _impl_sync_auto_pcb_z_over_lipo(self, force=False):
    """FIX263: automatycznie ustawia najniższe bezpieczne PCB Z nad LiPo.

    Tryb jest aktywny, gdy `battery_lipo_auto_raise_pcb` ma wartość 1.
    Wysokość jest liczona wspólną funkcją audytu LiPo, więc uwzględnia:
    - grubość akumulatora i luz,
    - rzeczywistą górę wnęki LiPo,
    - opcjonalne łapki nad akumulatorem.

    Aktualizowane są również słupki PCB, aby geometria mocowania pozostała
    zgodna z położeniem płytki. Funkcja nie obniża PCB, gdy tryb auto jest
    wyłączony.
    """
    if getattr(self, "_syncing_auto_pcb_z", False):
        return False
    try:
        def raw_bool(key, default=False):
            entry = self.entries.get(key)
            raw = str(entry.get() if entry is not None else default).strip().lower().replace(",", ".")
            if raw in ("1", "1.0", "true", "tak", "yes", "on", "y", "t", "prawda"):
                return True
            if raw in ("0", "0.0", "false", "nie", "no", "off", "n", "f", "falsz", "fałsz", ""):
                return False
            try:
                return float(raw) > 0
            except Exception:
                return bool(default)

        if not force and not raw_bool("battery_lipo_auto_raise_pcb", True):
            return False
        if not raw_bool("battery_lipo_enabled", False):
            return False

        required_pcb_z, _reason = self.get_required_lipo_pcb_z()
        if required_pcb_z <= 0:
            return False
        required_pcb_z = round(float(required_pcb_z) + 1e-9, 3)

        # FIX269X: tryb AUTO wyznacza teraz MINIMUM, a nie sztywną wartość.
        # Użytkownik może ręcznie podnieść słupki/PCB ponad minimum LiPo.
        # Najwyższa z wartości PCB Z i wysokości słupków podstawy staje się
        # wspólną wysokością roboczą. Wartości poniżej minimum są podnoszone.
        def current_float(key, default=None):
            e = self.entries.get(key)
            if e is None:
                return default
            try:
                return float(str(e.get()).strip().replace(",", "."))
            except Exception:
                return default

        current_pcb_z = current_float("pcb_board_z", required_pcb_z)
        current_body_post_h = current_float("body_post_h", current_pcb_z)
        target_z = round(max(required_pcb_z, current_pcb_z or 0.0, current_body_post_h or 0.0), 3)

        self._syncing_auto_pcb_z = True
        changed = False

        for key in ("pcb_board_z", "body_post_h", "post_h"):
            e = self.entries.get(key)
            if e is None:
                continue
            current = current_float(key, None)
            if current is None or abs(current - target_z) > 0.0005:
                self.set_entry_value(key, target_z)
                changed = True

        return changed
    finally:
        self._syncing_auto_pcb_z = False


def _impl_apply_lipo_battery_space_from_main(self):
    """FIX256A: podnosi PCB/słupki tak, aby płaski LiPo zmieścił się pod płytką."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (apply lipo battery space from main).")
        return
    try:
        if self.get_entry_float("battery_lipo_enabled", 0) <= 0:
            self.set_entry_value("battery_lipo_enabled", 1)
        bat_h = self.get_entry_float("battery_lipo_h", 6.0)
        bat_clear = self.get_entry_float("battery_lipo_clearance", 0.8)
        required_pcb_z, required_reason = self.get_required_lipo_pcb_z()
        if required_pcb_z <= 0:
            required_pcb_z = max(bat_h + bat_clear, 0.5)
            required_reason = f"bateria {bat_h:.2f} + luz {bat_clear:.2f}"
        pocket_on = self.get_entry_float("battery_lipo_pocket_enabled", 0) > 0
        if (not pocket_on) and self.get_entry_float("battery_lipo_top_clips_enabled", 0) > 0:
            clip_th = self.get_entry_float("battery_lipo_top_clip_th", 0.8)
            clip_gap = self.get_entry_float("battery_lipo_top_clip_z_gap", 0.4)
            required_pcb_z = max(required_pcb_z, bat_h + clip_gap + clip_th + 0.2)
        old_pcb_z = self.get_entry_float("pcb_board_z", 0.0)
        old_post_h = self.get_entry_float("body_post_h", self.get_entry_float("post_h", old_pcb_z))
        new_pcb_z = max(old_pcb_z, required_pcb_z)
        self.set_entry_value("pcb_board_z", new_pcb_z)
        self.set_entry_value("body_post_h", max(old_post_h, new_pcb_z))
        self.set_entry_value("post_h", max(self.get_entry_float("post_h", new_pcb_z), new_pcb_z))
        try:
            self.push_undo_state("Dopasuj PCB nad LiPo")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        tray_note = ""
        if self.get_entry_float("battery_lipo_tray_enabled", 0) > 0:
            tray_note = f" Ramka LiPo: H={self.get_entry_float('battery_lipo_tray_h', 1.2):.2f} mm."
        if pocket_on:
            tray_note += " Tryb wnęki: ramka/łapki nie są używane w geometrii."
        elif self.get_entry_float("battery_lipo_top_clips_enabled", 0) > 0:
            tray_note += f" Łapki górne: gr={self.get_entry_float('battery_lipo_top_clip_th', 0.8):.2f} mm."
        self.write_log(
            f"LiPo: wymagane PCB Z >= {required_pcb_z:.2f} mm "
            f"({required_reason}); ustawiono PCB Z={new_pcb_z:.2f} mm." + tray_note
        )
        self.schedule_preview_update()
    except Exception as e:
        self.log_exception("apply_lipo_battery_space_from_main", e)
        messagebox.showerror("LiPo", str(e))


def _impl_get_required_lipo_pcb_z(self):
    """FIX259P: wspólne liczenie minimalnego PCB Z dla LiPo, łapek i wnęki."""
    try:
        if self.get_entry_float("battery_lipo_enabled", 0) <= 0:
            return 0.0, "LiPo OFF"
        bat_h = self.get_entry_float("battery_lipo_h", 6.0)
        bat_clear = self.get_entry_float("battery_lipo_clearance", 0.8)
        lower_parts_h = max(self.get_entry_float("pcb_components_bottom_h", 0.0), 0.0)
        required = max(bat_h + bat_clear + lower_parts_h, 0.5)
        reason = f"bateria {bat_h:.2f} + luz {bat_clear:.2f} + elementy pod PCB {lower_parts_h:.2f}"

        pocket_on = self.get_entry_float("battery_lipo_pocket_enabled", 0) > 0
        if pocket_on:
            bottom = self.get_entry_float("bottom", 0.0)
            pocket_wall = max(self.get_entry_float("battery_lipo_pocket_wall", 3.0), 0.6)
            pocket_gap = max(self.get_entry_float("battery_lipo_pocket_gap", 0.6), 0.0)
            pocket_h_user = max(self.get_entry_float("battery_lipo_pocket_h", 8.0), 1.0)
            roof_th = min(max(0.8, pocket_wall * 0.65), 1.4)
            battery_space_h = max(bat_h + pocket_gap, 1.0)
            pocket_total_h = max(min(pocket_h_user, battery_space_h + roof_th + 0.6), battery_space_h + roof_th)
            pocket_top_above_inner_floor = max(pocket_total_h - bottom, 0.0)
            required = max(required, pocket_top_above_inner_floor + bat_clear + lower_parts_h)
            reason = (
                f"góra wnęki {pocket_top_above_inner_floor:.2f} + luz {bat_clear:.2f} + "
                f"elementy pod PCB {lower_parts_h:.2f}; LiPo {bat_h:.2f}"
            )
        elif self.get_entry_float("battery_lipo_top_clips_enabled", 0) > 0:
            clip_th = self.get_entry_float("battery_lipo_top_clip_th", 0.8)
            clip_gap = self.get_entry_float("battery_lipo_top_clip_z_gap", 0.4)
            required = max(required, bat_h + clip_gap + clip_th + 0.2 + lower_parts_h)
            reason = f"łapki nad LiPo {bat_h:.2f}+{clip_gap:.2f}+{clip_th:.2f}+0.20 + elementy pod PCB {lower_parts_h:.2f}"

        return required, reason
    except Exception:
        return 0.0, "błąd obliczeń LiPo"


def _impl_apply_connector_panel_offset_from_main(self):
    """FIX250W: przelicza długość obudowy i PCB Y z wystawania DB9/USB-C poza kreatorem."""
    try:
        self.make_current_project_state_backup(reason="before_connector_offset")
        cfg = self.get_connector_offset_settings()
        if not cfg.get("auto"):
            messagebox.showinfo("Offset złączy", "Włącz najpierw opcję: Auto offset PCB ze złączy.")
            return

        pcb_l = self.get_entry_float("pcb_board_l", 0)
        if pcb_l <= 0:
            messagebox.showwarning("Offset złączy", "Najpierw ustaw poprawną długość PCB.")
            return

        wall_front = self.get_entry_float("wall_front", self.get_entry_float("wall", 2.4))
        wall_back = self.get_entry_float("wall_back", self.get_entry_float("wall", 2.4))
        inner_l = pcb_l + cfg["front_overhang"] + cfg["front_gap"] + cfg["back_overhang"] + cfg["back_gap"]
        case_l = inner_l + wall_front + wall_back

        body_front_y = -case_l / 2.0 + wall_front
        desired_pcb_front_y = body_front_y + cfg["front_overhang"] + cfg["front_gap"]
        pcb_y = desired_pcb_front_y + pcb_l / 2.0

        self.set_entry_value("case_l", case_l)
        self.set_entry_value("pcb_board_y", pcb_y)

        # Jeżeli słupki są w trybie ręczne XY, przesuwamy je tak jak PCB,
        # aby podpórki/słupki ze szczeliną nie zostały w starym miejscu.
        try:
            current_old = self.get_entry_float("pcb_board_y", pcb_y)
        except Exception:
            current_old = pcb_y
        # current_old po set_entry_value jest już nowy, więc używamy wartości z entry sprzed zmiany, jeśli była zapamiętana.
        # Nie wymuszamy przesuwania istniejących słupków, bo użytkownik może je ręcznie ustawić.

        self.schedule_preview_update()
        self.write_log(
            "FIX250W: przeliczono offset złączy z głównego okna: "
            f"case_l={case_l:.2f} mm, PCB Y={pcb_y:.2f} mm, "
            f"FRONT wystaje={cfg['front_overhang']:.2f}/luz={cfg['front_gap']:.2f}, "
            f"BACK wystaje={cfg['back_overhang']:.2f}/luz={cfg['back_gap']:.2f}."
        )
        messagebox.showinfo(
            "Offset złączy",
            f"Przeliczono ustawienia:\nDługość obudowy: {case_l:.2f} mm\nPCB Y: {pcb_y:.2f} mm\n\nKliknij Audyt, żeby sprawdzić DB9/USB-C względem paneli."
        )
    except Exception as e:
        self.log_exception("apply_connector_panel_offset_from_main", e)
        messagebox.showerror("Błąd offsetu złączy", str(e))


def _impl_fit_slide_pocket_to_panel(self, side):
    """FIX205: kopiuje wymiary i pozycję panelu do kieszeni wsuwanej."""
    try:
        side = str(side).lower()
        if side not in ["front", "back"]:
            return

        mapping = [
            (f"{side}_panel_w", f"{side}_slide_pocket_w"),
            (f"{side}_panel_h", f"{side}_slide_pocket_h"),
            ("panel_rail_w", f"{side}_slide_rail_w"),
            ("panel_rail_w", f"{side}_slide_left_rail_w"),
            ("panel_rail_w", f"{side}_slide_right_rail_w"),
            (f"{side}_panel_x", f"{side}_slide_pocket_x"),
            # FIX238ZY: Z kieszeni to start od dołu panelu, nie środek panelu.
            ("__panel_bottom_z__", f"{side}_slide_pocket_z"),
            (f"{side}_slide_pocket_w", f"{side}_slide_stop_w"),
            (f"{side}_slide_pocket_x", f"{side}_slide_stop_x"),
            (None, f"{side}_slide_stop_z_offset"),
            (f"{side}_slide_rail_d", f"{side}_slide_left_rail_d"),
            (f"{side}_slide_rail_d", f"{side}_slide_right_rail_d"),
            (f"{side}_slide_rail_d", f"{side}_slide_stop_d"),
        ]

        # Wysokość poprzeczki stop domyślnie jak szerokość szyny danego panelu.
        if f"{side}_slide_rail_w" in self.entries and f"{side}_slide_stop_h" in self.entries:
            self.entries[f"{side}_slide_stop_h"].delete(0, "end")
            self.entries[f"{side}_slide_stop_h"].insert(0, self.entries[f"{side}_slide_rail_w"].get())

        for src, dst in mapping:
            if dst not in self.entries:
                continue
            self.entries[dst].delete(0, "end")
            if src is None:
                self.entries[dst].insert(0, "0")
            elif src == "__panel_bottom_z__":
                try:
                    pz = float(str(self.entries[f"{side}_panel_z"].get()).replace(",", "."))
                    ph = float(str(self.entries[f"{side}_panel_h"].get()).replace(",", "."))
                    value = max(pz - ph / 2, 0)
                    self.entries[dst].insert(0, f"{value:.3f}".rstrip("0").rstrip("."))
                except Exception:
                    self.entries[dst].insert(0, "0")
            elif src in self.entries:
                self.entries[dst].insert(0, self.entries[src].get())

        self.schedule_preview_update()
        self.write_log(f"FIX205: dopasowano kieszeń wsuwaną do panelu {side}.")
    except Exception as e:
        self.log_exception("fit_slide_pocket_to_panel", e)
        messagebox.showerror("Błąd dopasowania kieszeni", str(e))


def _impl_sync_slide_rails_left_right(self, side):
    """FIX213: wyrównuje parametry lewej i prawej szyny panelu wsuwanego."""
    try:
        side = str(side).lower()
        if side not in ["front", "back"]:
            return

        base_w_key = f"{side}_slide_rail_w"
        base_d_key = f"{side}_slide_rail_d"
        left_w_key = f"{side}_slide_left_rail_w"
        right_w_key = f"{side}_slide_right_rail_w"
        left_d_key = f"{side}_slide_left_rail_d"
        right_d_key = f"{side}_slide_right_rail_d"

        # Wartości bazowe bierzemy z ogólnych pól szyny danego panelu.
        if base_w_key in self.entries:
            base_w = self.entries[base_w_key].get()
            for key in [left_w_key, right_w_key]:
                if key in self.entries:
                    self.entries[key].delete(0, "end")
                    self.entries[key].insert(0, base_w)

        if base_d_key in self.entries:
            base_d = self.entries[base_d_key].get()
            for key in [left_d_key, right_d_key]:
                if key in self.entries:
                    self.entries[key].delete(0, "end")
                    self.entries[key].insert(0, base_d)

        if hasattr(self, f"{side}_slide_left_rail_var"):
            getattr(self, f"{side}_slide_left_rail_var").set(1)
        if hasattr(self, f"{side}_slide_right_rail_var"):
            getattr(self, f"{side}_slide_right_rail_var").set(1)

        self.schedule_preview_update()
        self.write_log(f"FIX213: wyrównano lewą/prawą szynę panelu {side}.")
    except Exception as e:
        self.log_exception("sync_slide_rails_left_right", e)
        messagebox.showerror("Błąd wyrównania szyn", str(e))


def _impl_fit_stop_bar_to_pocket(self, side):
    """FIX214: dopasowuje dolną poprzeczkę stop do aktualnej kieszeni."""
    try:
        side = str(side).lower()
        if side not in ["front", "back"]:
            return

        mappings = [
            (f"{side}_slide_pocket_w", f"{side}_slide_stop_w"),
            (f"{side}_slide_pocket_x", f"{side}_slide_stop_x"),
            (None, f"{side}_slide_stop_z_offset"),
        ]

        # Wysokość stopu bierzemy z większej szerokości aktywnych szyn.
        rail_width_candidates = []
        for key in [f"{side}_slide_left_rail_w", f"{side}_slide_right_rail_w", f"{side}_slide_rail_w", "panel_rail_w"]:
            if key in self.entries:
                try:
                    rail_width_candidates.append(float(str(self.entries[key].get()).replace(",", ".")))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        stop_h_value = str(max(rail_width_candidates) if rail_width_candidates else 3.0)

        # Głębokość stopu bierzemy z większej głębokości aktywnych szyn.
        rail_depth_candidates = []
        for key in [f"{side}_slide_left_rail_d", f"{side}_slide_right_rail_d", f"{side}_slide_rail_d", "panel_rail_d"]:
            if key in self.entries:
                try:
                    rail_depth_candidates.append(float(str(self.entries[key].get()).replace(",", ".")))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        stop_d_value = str(max(rail_depth_candidates) if rail_depth_candidates else 1.6)

        for src, dst in mappings:
            if dst not in self.entries:
                continue
            self.entries[dst].delete(0, "end")
            if src is None:
                self.entries[dst].insert(0, "0")
            elif src in self.entries:
                self.entries[dst].insert(0, self.entries[src].get())

        for key, value in [
            (f"{side}_slide_stop_h", stop_h_value),
            (f"{side}_slide_stop_d", stop_d_value),
        ]:
            if key in self.entries:
                self.entries[key].delete(0, "end")
                self.entries[key].insert(0, value)

        if hasattr(self, f"{side}_slide_bottom_stop_var"):
            getattr(self, f"{side}_slide_bottom_stop_var").set(1)

        self.schedule_preview_update()
        self.write_log(f"FIX214: dopasowano poprzeczkę stop do kieszeni {side}.")
    except Exception as e:
        self.log_exception("fit_stop_bar_to_pocket", e)
        messagebox.showerror("Błąd dopasowania poprzeczki stop", str(e))


def _impl_apply_panel_quick_preset(self, side, preset):
    """FIX216: szybkie presety panelu/kieszeni dla FRONT/BACK."""
    try:
        side = str(side).lower()
        preset = str(preset).lower()
        if side not in ["front", "back"]:
            return

        presets = {
            "small": {
                "panel_w": "40",
                "panel_h": "18",
                "rail_w": "2.5",
                "rail_d": "1.4",
                "stop_h": "2.5",
                "stop_d": "1.4",
            },
            "medium": {
                "panel_w": "60",
                "panel_h": "22",
                "rail_w": "3.0",
                "rail_d": "1.6",
                "stop_h": "3.0",
                "stop_d": "1.6",
            },
            "large": {
                "panel_w": "80",
                "panel_h": "28",
                "rail_w": "3.5",
                "rail_d": "1.8",
                "stop_h": "3.5",
                "stop_d": "1.8",
            },
            "service": {
                "panel_w": "70",
                "panel_h": "32",
                "rail_w": "3.0",
                "rail_d": "1.8",
                "stop_h": "3.0",
                "stop_d": "1.8",
            },
        }

        data = presets.get(preset)
        if not data:
            return

        # Włącz panel i ustaw montaż wsuwany, bo presety dotyczą kieszeni/szyn.
        if hasattr(self, f"{side}_panel_enabled_var"):
            getattr(self, f"{side}_panel_enabled_var").set(1)

        mount_var = getattr(self, f"{side}_panel_mount_mode", None)
        if mount_var is not None:
            mount_var.set("wsuwany od góry")

        # Zachowujemy aktualne X/Z, żeby preset nie przenosił elementu po obudowie.
        x_key = f"{side}_panel_x"
        z_key = f"{side}_panel_z"
        current_x = self.entries[x_key].get() if x_key in self.entries else "0"
        current_z = self.entries[z_key].get() if z_key in self.entries else "14"

        values = {
            f"{side}_panel_w": data["panel_w"],
            f"{side}_panel_h": data["panel_h"],
            f"{side}_slide_pocket_w": data["panel_w"],
            f"{side}_slide_pocket_h": data["panel_h"],
            f"{side}_slide_pocket_x": current_x,
            f"{side}_slide_pocket_z": current_z,

            f"{side}_slide_rail_w": data["rail_w"],
            f"{side}_slide_rail_d": data["rail_d"],
            f"{side}_slide_left_rail_w": data["rail_w"],
            f"{side}_slide_right_rail_w": data["rail_w"],
            f"{side}_slide_left_rail_d": data["rail_d"],
            f"{side}_slide_right_rail_d": data["rail_d"],

            f"{side}_slide_stop_w": data["panel_w"],
            f"{side}_slide_stop_x": current_x,
            f"{side}_slide_stop_z_offset": "0",
            f"{side}_slide_stop_h": data["stop_h"],
            f"{side}_slide_stop_d": data["stop_d"],
        }

        for key, value in values.items():
            if key in self.entries:
                self.entries[key].delete(0, "end")
                self.entries[key].insert(0, value)

        for var_name in [
            f"{side}_slide_left_rail_var",
            f"{side}_slide_right_rail_var",
            f"{side}_slide_bottom_stop_var",
        ]:
            if hasattr(self, var_name):
                getattr(self, var_name).set(1)

        self.schedule_preview_update()
        self.write_log(f"FIX216: zastosowano preset panelu {side}: {preset}.")
    except Exception as e:
        self.log_exception("apply_panel_quick_preset", e)
        messagebox.showerror("Błąd presetu panelu", str(e))


def _impl_get_user_panel_presets_path(self):
    """FIX217: plik własnych presetów paneli użytkownika."""
    try:
        io_fs.ensure_directory(TEMPLATES_DIR, parents=True, exist_ok=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return TEMPLATES_DIR / "user_panel_presets.json"


def _impl_load_user_panel_presets_data(self):
    """FIX217: wczytuje własne presety paneli."""
    try:
        path = self.get_user_panel_presets_path()
        if not path.exists():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _impl_save_user_panel_presets_data(self, data):
    """FIX217: zapisuje własne presety paneli."""
    payload = data if isinstance(data, dict) else {}
    payload["_app_version"] = APP_VERSION
    payload["_app_version_label"] = APP_VERSION_LABEL
    io_fs.save_text(self.get_user_panel_presets_path(), json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _impl_get_side_panel_params(self, side):
    """FIX217: pobiera parametry wybranego panelu do presetu."""
    side = str(side).lower()
    result = {}
    for key in self.get_panel_param_keys():
        if key.startswith(f"{side}_") and key in self.entries:
            result[key] = self.entries[key].get()
    bools = [
        (f"{side}_panel_enabled", f"{side}_panel_enabled_var"),
        (f"{side}_panel_copy_holes", f"{side}_panel_copy_holes_var"),
        (f"{side}_slide_bottom_stop", f"{side}_slide_bottom_stop_var"),
        (f"{side}_slide_left_rail", f"{side}_slide_left_rail_var"),
        (f"{side}_slide_right_rail", f"{side}_slide_right_rail_var"),
    ]
    for data_key, var_name in bools:
        if hasattr(self, var_name):
            result[data_key] = bool(getattr(self, var_name).get())
    mount_var = getattr(self, f"{side}_panel_mount_mode", None)
    if mount_var is not None:
        result[f"{side}_panel_mount"] = mount_var.get()
    return result


def _impl_apply_side_panel_params(self, side, data):
    """FIX217: wpisuje parametry z presetu do wybranego panelu."""
    side = str(side).lower()
    if not isinstance(data, dict):
        return
    for key, value in data.items():
        if key in self.entries:
            self.entries[key].delete(0, "end")
            self.entries[key].insert(0, str(value))
    bools = [
        (f"{side}_panel_enabled", f"{side}_panel_enabled_var"),
        (f"{side}_panel_copy_holes", f"{side}_panel_copy_holes_var"),
        (f"{side}_slide_bottom_stop", f"{side}_slide_bottom_stop_var"),
        (f"{side}_slide_left_rail", f"{side}_slide_left_rail_var"),
        (f"{side}_slide_right_rail", f"{side}_slide_right_rail_var"),
    ]
    for data_key, var_name in bools:
        if data_key in data and hasattr(self, var_name):
            getattr(self, var_name).set(1 if bool(data[data_key]) else 0)
    mount_var = getattr(self, f"{side}_panel_mount_mode", None)
    mount_key = f"{side}_panel_mount"
    if mount_key in data and mount_var is not None:
        mount_var.set(str(data[mount_key]))


def _impl_refresh_user_panel_preset_combo(self, side=None):
    """FIX217: odświeża listę własnych presetów w comboboxach."""
    try:
        data = self.load_user_panel_presets_data()
        names = sorted([k for k, v in data.items() if not str(k).startswith("_") and isinstance(v, dict)])
        sides = ["front", "back"] if side is None else [str(side).lower()]
        for s in sides:
            combo = getattr(self, f"{s}_user_panel_preset_combo", None)
            var = getattr(self, f"{s}_user_panel_preset_var", None)
            if combo is not None:
                combo["values"] = names
            if var is not None and var.get() not in names:
                var.set(names[0] if names else "")
    except Exception as e:
        self.log_exception("refresh_user_panel_preset_combo", e)


def _impl_save_user_panel_preset(self, side):
    """FIX217: zapisuje aktualne ustawienia FRONT/BACK jako własny preset."""
    try:
        side = str(side).lower()
        name = simpledialog.askstring("Zapisz preset panelu", f"Podaj nazwę presetu dla panelu {side}:", parent=self)
        if not name:
            return
        name = name.strip()
        if not name:
            return
        data = self.load_user_panel_presets_data()
        data[name] = {"source_side": side, "params": self.get_side_panel_params(side)}
        self.save_user_panel_presets_data(data)
        self.refresh_user_panel_preset_combo()
        var = getattr(self, f"{side}_user_panel_preset_var", None)
        if var is not None:
            var.set(name)
        self.write_log(f"FIX217: zapisano własny preset panelu {side}: {name}")
    except Exception as e:
        self.log_exception("save_user_panel_preset", e)
        messagebox.showerror("Błąd zapisu presetu", str(e))


def _impl_apply_user_panel_preset(self, side):
    """FIX217: stosuje własny preset do FRONT/BACK; działa też między stronami."""
    try:
        side = str(side).lower()
        var = getattr(self, f"{side}_user_panel_preset_var", None)
        name = var.get().strip() if var is not None else ""
        if not name:
            messagebox.showwarning("Brak presetu", "Wybierz preset z listy.")
            return
        data = self.load_user_panel_presets_data()
        item = data.get(name)
        if not isinstance(item, dict):
            messagebox.showwarning("Brak presetu", f"Nie znaleziono presetu: {name}")
            return
        src_side = str(item.get("source_side", side)).lower()
        params = item.get("params", {})
        converted = {}
        for key, value in params.items():
            if isinstance(key, str) and key.startswith(f"{src_side}_"):
                converted[f"{side}_" + key[len(src_side) + 1:]] = value
            else:
                converted[key] = value
        self.apply_side_panel_params(side, converted)
        self.schedule_preview_update()
        self.write_log(f"FIX217: wczytano własny preset panelu {side}: {name}")
    except Exception as e:
        self.log_exception("apply_user_panel_preset", e)
        messagebox.showerror("Błąd wczytania presetu", str(e))


def _impl_delete_user_panel_preset(self, side):
    """FIX217: usuwa własny preset panelu."""
    try:
        side = str(side).lower()
        var = getattr(self, f"{side}_user_panel_preset_var", None)
        name = var.get().strip() if var is not None else ""
        if not name:
            return
        if not messagebox.askyesno("Usuń preset", f"Usunąć preset panelu: {name}?"):
            return
        data = self.load_user_panel_presets_data()
        if name in data:
            del data[name]
            self.save_user_panel_presets_data(data)
        self.refresh_user_panel_preset_combo()
        self.write_log(f"FIX217: usunięto własny preset panelu: {name}")
    except Exception as e:
        self.log_exception("delete_user_panel_preset", e)
        messagebox.showerror("Błąd usuwania presetu", str(e))


def _impl_copy_panel_settings_front_back(self, src, dst):
    """FIX238N: kopiuje ustawienia panelu/kieszeni/szyn/stop z FRONT do BACK albo odwrotnie."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (copy panel settings front back).")
        return
    try:
        src = str(src or "front").lower()
        dst = str(dst or "back").lower()
        if src not in ["front", "back"] or dst not in ["front", "back"] or src == dst:
            return
        self.push_undo_state(f"kopiowanie ustawień panelu {src} -> {dst}")

        entry_keys = [
            "panel_w", "panel_h", "panel_x", "panel_z",
            "slide_pocket_w", "slide_pocket_h", "slide_pocket_x", "slide_pocket_z",
            "slide_rail_w", "slide_rail_d",
            "slide_left_rail_w", "slide_right_rail_w",
            "slide_left_rail_d", "slide_right_rail_d",
            "slide_stop_w", "slide_stop_x", "slide_stop_z_offset",
            "slide_stop_h", "slide_stop_d",
        ]
        for key in entry_keys:
            self.set_entry_value(f"{dst}_{key}", self.get_entry_float(f"{src}_{key}", 0))

        var_pairs = [
            (f"{src}_panel_enabled_var", f"{dst}_panel_enabled_var"),
            (f"{src}_panel_copy_holes_var", f"{dst}_panel_copy_holes_var"),
            (f"{src}_slide_left_rail_var", f"{dst}_slide_left_rail_var"),
            (f"{src}_slide_right_rail_var", f"{dst}_slide_right_rail_var"),
            (f"{src}_slide_bottom_stop_var", f"{dst}_slide_bottom_stop_var"),
        ]
        for src_attr, dst_attr in var_pairs:
            src_var = getattr(self, src_attr, None)
            dst_var = getattr(self, dst_attr, None)
            if src_var is not None and dst_var is not None:
                try:
                    dst_var.set(src_var.get())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        src_mount = getattr(self, f"{src}_panel_mount_mode", None)
        dst_mount = getattr(self, f"{dst}_panel_mount_mode", None)
        if src_mount is not None and dst_mount is not None:
            try:
                dst_mount.set(src_mount.get())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.preview_selected_element = {"kind": "panel", "data": {"side": dst}}
        self.write_log(f"FIX238N: skopiowano ustawienia panelu {src.upper()} -> {dst.upper()}.")
        self.schedule_preview_update()
    except Exception as e:
        self.log_exception("copy_panel_settings_front_back", e)
        try:
            messagebox.showerror("Kopiowanie panelu", str(e))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_align_front_back_panel_z(self):
    """FIX238N: ustawia taką samą wysokość panelu i kieszeni dla front/back."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (align front back panel z).")
        return
    try:
        self.push_undo_state("wyrównanie Z paneli front/back")
        front_z = self.get_entry_float("front_panel_z", 0)
        front_pocket_z = self.get_entry_float("front_slide_pocket_z", front_z)
        front_stop_z = self.get_entry_float("front_slide_stop_z_offset", 0)
        self.set_entry_value("back_panel_z", front_z)
        self.set_entry_value("back_slide_pocket_z", front_pocket_z)
        self.set_entry_value("back_slide_stop_z_offset", front_stop_z)
        self.write_log("FIX238N: wyrównano Z paneli FRONT/BACK według FRONT.")
        self.schedule_preview_update()
    except Exception as e:
        self.log_exception("align_front_back_panel_z", e)


def _impl_fit_front_back_panels_to_same_size(self):
    """FIX238N: wyrównuje rozmiar panelu i kieszeni BACK do FRONT bez zmiany pozycji."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (fit front back panels to same size).")
        return
    try:
        self.push_undo_state("wyrównanie rozmiaru paneli front/back")
        keys = ["panel_w", "panel_h", "slide_pocket_w", "slide_pocket_h", "slide_stop_w", "slide_stop_h", "slide_stop_d"]
        for key in keys:
            self.set_entry_value(f"back_{key}", self.get_entry_float(f"front_{key}", 0))
        self.write_log("FIX238N: wyrównano rozmiary paneli/kieszeni BACK według FRONT.")
        self.schedule_preview_update()
    except Exception as e:
        self.log_exception("fit_front_back_panels_to_same_size", e)


def _impl__build_panels_tab(self):
    """Delegat budowania zakładki paneli do modułu caselab_ui."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    build_panels_tab = _runtime_ui_symbol("caselab_ui.tabs.panels_tab", "build_panels_tab")
    return build_panels_tab(self)


def _impl_get_panel_param_keys(self, side=None):
    """Zwraca listę kluczy ustawień paneli do zapisu/wczytania."""
    common = [
        "panel_th",
        "panel_recess_depth",
        "panel_recess_sink_extra",
        "panel_press_tabs_enabled",
        "panel_press_tab_count",
        "panel_press_tab_w",
        "panel_press_tab_h",
        "panel_press_tab_depth",
        "panel_press_tab_clearance",
        "panel_clearance",
        "panel_pocket_clearance",
        "panel_corner_r",
        "panel_body_cut_margin",
        "panel_recess_keep_wall",
        "panel_recess_frame_min",
        "panel_rail_w",
        "panel_rail_d",
        "panel_guide_top_clearance",
        "panel_slide_lid_lock",
        "panel_slide_lock_w",
        "panel_slide_lock_d",
        "panel_slide_lock_h",
    ]
    front = [
        "front_panel_enabled",
        "front_panel_copy_holes",
        "front_panel_mount",
        "front_panel_w",
        "front_panel_h",
        "front_panel_z",
        "front_panel_x",
        "front_slide_pocket_w",
        "front_slide_pocket_h",
        "front_slide_rail_w",
        "front_slide_rail_d",
        "front_slide_left_rail",
        "front_slide_right_rail",
        "front_slide_left_rail_w",
        "front_slide_right_rail_w",
        "front_slide_left_rail_d",
        "front_slide_right_rail_d",
        "front_slide_pocket_x",
        "front_slide_pocket_z",
        "front_slide_bottom_stop",
        "front_slide_stop_w",
        "front_slide_stop_x",
        "front_slide_stop_z_offset",
        "front_slide_stop_h",
        "front_slide_stop_d",
        "front_panel_near_pcb",
        "front_panel_center_relief_w",
    ]
    back = [
        "back_panel_enabled",
        "back_panel_copy_holes",
        "back_panel_mount",
        "back_panel_w",
        "back_panel_h",
        "back_panel_z",
        "back_panel_x",
        "back_slide_pocket_w",
        "back_slide_pocket_h",
        "back_slide_rail_w",
        "back_slide_rail_d",
        "back_slide_left_rail",
        "back_slide_right_rail",
        "back_slide_left_rail_w",
        "back_slide_right_rail_w",
        "back_slide_left_rail_d",
        "back_slide_right_rail_d",
        "back_slide_pocket_x",
        "back_slide_pocket_z",
        "back_slide_bottom_stop",
        "back_slide_stop_w",
        "back_slide_stop_x",
        "back_slide_stop_z_offset",
        "back_slide_stop_h",
        "back_slide_stop_d",
        "back_panel_near_pcb",
        "back_panel_center_relief_w",
    ]

    if side == "front":
        return common + front
    if side == "back":
        return common + back
    return common + front + back


def _impl_get_panel_settings_payload(self, side=None):
    """Buduje JSON z aktualnych ustawień paneli."""
    params = self.read_params()
    keys = self.get_panel_param_keys(side)
    payload = {
        "_type": "CaseLab3D_panel_settings",
        "_version": "FIX77",
        "_side": side or "front_back",
        "settings": {key: params[key] for key in keys if key in params},
    }
    return payload


def _impl_apply_panel_settings_payload(self, payload):
    """Wczytuje zapisane ustawienia paneli do GUI."""
    if not isinstance(payload, dict):
        raise ValueError("Plik ustawień panelu musi być obiektem JSON.")

    if payload.get("_type") == "CaseLab3D_panel_settings":
        settings = payload.get("settings", {})
    else:
        # Awaryjna zgodność: pozwala wczytać zwykły słownik z kluczami paneli.
        settings = payload

    if not isinstance(settings, dict):
        raise ValueError("Brak sekcji settings w pliku ustawień panelu.")

    allowed = set(self.get_panel_param_keys(None))
    filtered = {key: value for key, value in settings.items() if key in allowed}
    if not filtered:
        raise ValueError("Plik nie zawiera rozpoznanych ustawień panelu.")

    # Wpisy liczbowe.
    for key, value in filtered.items():
        if key in self.entries:
            self.entries[key].delete(0, "end")
            self.entries[key].insert(0, str(value))

    # Checkbuttony i tryby montażu.
    if hasattr(self, "front_panel_enabled_var") and "front_panel_enabled" in filtered:
        self.front_panel_enabled_var.set(1 if filtered.get("front_panel_enabled") else 0)
    if hasattr(self, "back_panel_enabled_var") and "back_panel_enabled" in filtered:
        self.back_panel_enabled_var.set(1 if filtered.get("back_panel_enabled") else 0)
    if hasattr(self, "front_panel_copy_holes_var") and "front_panel_copy_holes" in filtered:
        self.front_panel_copy_holes_var.set(1 if filtered.get("front_panel_copy_holes") else 0)
    if hasattr(self, "back_panel_copy_holes_var") and "back_panel_copy_holes" in filtered:
        self.back_panel_copy_holes_var.set(1 if filtered.get("back_panel_copy_holes") else 0)
    if hasattr(self, "panel_slide_lid_lock_var") and "panel_slide_lid_lock" in filtered:
        self.panel_slide_lid_lock_var.set(1 if filtered.get("panel_slide_lid_lock") else 0)
    if hasattr(self, "front_panel_near_pcb_var") and "front_panel_near_pcb" in filtered:
        self.front_panel_near_pcb_var.set(1 if filtered.get("front_panel_near_pcb") else 0)
    if hasattr(self, "back_panel_near_pcb_var") and "back_panel_near_pcb" in filtered:
        self.back_panel_near_pcb_var.set(1 if filtered.get("back_panel_near_pcb") else 0)
    if hasattr(self, "front_panel_mount_mode") and "front_panel_mount" in filtered:
        self.front_panel_mount_mode.set(str(filtered.get("front_panel_mount")))
    if hasattr(self, "back_panel_mount_mode") and "back_panel_mount" in filtered:
        self.back_panel_mount_mode.set(str(filtered.get("back_panel_mount")))

    self.draw_preview()
    return len(filtered)


def _impl_save_panel_settings(self, side=None):
    """Zapisuje samą geometrię/ustawienia panelu/paneli do osobnego pliku JSON."""
    try:
        payload = self.get_panel_settings_payload(side)
    except Exception as e:
        messagebox.showerror("Błąd geometrii panelu", str(e))
        return

    io_fs.ensure_directory(PANEL_SETTINGS_DIR, exist_ok=True)

    suffix = {
        None: "front_back",
        "front": "front",
        "back": "back",
    }.get(side, "front_back")

    path = filedialog.asksaveasfilename(
        title="Zapisz geometrię panelu",
        initialdir=str(PANEL_SETTINGS_DIR),
        initialfile=f"panel_{suffix}_geometria.json",
        defaultextension=".json",
        filetypes=[("Geometria panelu JSON", "*.json"), ("Wszystkie pliki", "*.*")]
    )
    if not path:
        return

    try:
        io_fs.save_text(Path(path), json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
        self.write_log(f"OK: zapisano geometrię panelu: {path}")
    except Exception as e:
        messagebox.showerror("Błąd zapisu panelu", str(e))
        self.write_log(f"BŁĄD zapisu geometrii panelu: {e}")


def _impl_load_panel_settings(self):
    """Wczytuje samą geometrię/ustawienia panelu/paneli z JSON."""
    io_fs.ensure_directory(PANEL_SETTINGS_DIR, exist_ok=True)

    path = filedialog.askopenfilename(
        title="Wczytaj geometrię panelu",
        initialdir=str(PANEL_SETTINGS_DIR),
        filetypes=[("Geometria panelu JSON", "*.json"), ("Wszystkie pliki", "*.*")]
    )
    if not path:
        return

    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        count = self.apply_panel_settings_payload(payload)
        self.write_log(f"OK: wczytano geometrię panelu ({count} pól): {path}")
    except Exception as e:
        messagebox.showerror("Błąd wczytywania panelu", str(e))
        self.write_log(f"BŁĄD wczytywania geometrii panelu: {e}")


def _impl_get_panel_wall_name(self, side):
    """FIX257A: zwraca nazwę ściany logicznej panelu."""
    side = str(side or "front").strip().lower()
    return "panel_back" if side == "back" else "panel_front"


def _impl_clone_panel_item_for_template(self, item, side, item_kind="hole"):
    """FIX257A: kopiuje otwór/napis panelu jako element względny do środka panelu."""
    side = str(side or "front").strip().lower()
    try:
        clone = json.loads(json.dumps(item, ensure_ascii=False))
    except Exception:
        clone = dict(item)
    try:
        panel_x = self.get_entry_float(f"{side}_panel_x", 0.0)
        panel_z = self.get_entry_float(f"{side}_panel_z", 0.0)
        clone["_panel_rel_x"] = float(clone.get("x", 0) or 0) - panel_x
        clone["_panel_rel_z"] = float(clone.get("z", 0) or 0) - panel_z
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    clone["_panel_item_kind"] = item_kind
    return clone


def _impl_get_ready_panel_element_payload(self, side):
    """FIX257A: gotowy panel: parametry + otwory + napisy zapisane do użycia w innym projekcie."""
    side = str(side or "front").strip().lower()
    if side not in ["front", "back"]:
        side = "front"
    wall = self.get_panel_wall_name(side)
    params = self.read_params()
    settings_keys = self.get_panel_param_keys(side)
    settings = {key: params.get(key) for key in settings_keys if key in params}

    holes = []
    for item in list(getattr(self, "holes", []) or []):
        try:
            if str(item.get("wall", "")).strip().lower() == wall:
                holes.append(self.clone_panel_item_for_template(item, side, "hole"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    texts = []
    for item in list(getattr(self, "text_items", []) or []):
        try:
            if str(item.get("wall", "")).strip().lower() == wall:
                texts.append(self.clone_panel_item_for_template(item, side, "text"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    return {
        "_type": "CaseLab3D_ready_panel_element",
        "_version": "FIX257A",
        "_app_version": APP_VERSION,
        "_app_version_label": APP_VERSION_LABEL,
        "source_side": side,
        "source_wall": wall,
        "settings": settings,
        "holes": holes,
        "texts": texts,
        "notes": "Gotowy panel: geometria, wspólne ustawienia paneli, wypustki, otwory i napisy. Otwory/napisy zapisane względnie do środka panelu.",
    }


def _impl_save_ready_panel_element(self, side):
    """FIX257B: zapisuje gotowy moduł panelu do pliku JSON."""
    try:
        side = str(side or "front").strip().lower()
        payload = self.get_ready_panel_element_payload(side)
        io_fs.ensure_directory(PANEL_ELEMENTS_DIR, parents=True, exist_ok=True)
        default_name = f"panel_{side}_gotowy.json"
        path = filedialog.asksaveasfilename(
            title=f"Zapisz gotowy moduł panelu {side.upper()}",
            initialdir=str(PANEL_ELEMENTS_DIR),
            initialfile=default_name.replace("_gotowy.json", "_gotowy_modul.json"),
            defaultextension=".json",
            filetypes=[("Gotowy moduł panelu CaseLab JSON", "*.json"), ("Wszystkie pliki", "*.*")]
        )
        if not path:
            return
        io_fs.save_text(Path(path), json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
        self.write_log(
            f"OK: zapisano gotowy moduł panelu {side}: {path} "
            f"(otwory={len(payload.get('holes', []))}, napisy={len(payload.get('texts', []))})."
        )
    except Exception as e:
        self.log_exception("save_ready_panel_element", e)
        messagebox.showerror("Błąd zapisu gotowego modułu panelu", str(e))


def _impl_convert_ready_panel_settings_to_side(self, payload, target_side):
    """FIX257A: mapuje ustawienia panelu FRONT/BACK do wybranej strony docelowej."""
    target_side = str(target_side or "front").strip().lower()
    source_side = str(payload.get("source_side", target_side) or target_side).strip().lower()
    settings = payload.get("settings", {}) or {}
    converted = {}
    for key, value in settings.items():
        if isinstance(key, str) and key.startswith(f"{source_side}_"):
            converted[f"{target_side}_" + key[len(source_side) + 1:]] = value
        else:
            converted[key] = value
    return converted, source_side


def _impl_apply_ready_panel_items(self, payload, target_side, replace_existing=True):
    """FIX257A: wstawia otwory/napisy gotowego panelu na panel_front/panel_back."""
    target_side = str(target_side or "front").strip().lower()
    target_wall = self.get_panel_wall_name(target_side)
    try:
        panel_x = self.get_entry_float(f"{target_side}_panel_x", 0.0)
        panel_z = self.get_entry_float(f"{target_side}_panel_z", 0.0)
    except Exception:
        panel_x = 0.0
        panel_z = 0.0

    if replace_existing:
        self.project_core.replace_holes([
            h for h in list(getattr(self, "holes", []) or [])
            if str(h.get("wall", "")).strip().lower() != target_wall
        ])
        self.project_core.replace_texts([
            t for t in list(getattr(self, "text_items", []) or [])
            if str(t.get("wall", "")).strip().lower() != target_wall
        ])

    added_holes = 0
    for item in payload.get("holes", []) or []:
        if not isinstance(item, dict):
            continue
        try:
            new_item = json.loads(json.dumps(item, ensure_ascii=False))
        except Exception:
            new_item = dict(item)
        rel_x = new_item.pop("_panel_rel_x", None)
        rel_z = new_item.pop("_panel_rel_z", None)
        new_item.pop("_panel_item_kind", None)
        new_item["wall"] = target_wall
        if rel_x is not None:
            try:
                new_item["x"] = panel_x + float(rel_x)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if rel_z is not None:
            try:
                new_item["z"] = panel_z + float(rel_z)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.holes.append(new_item)
        added_holes += 1

    added_texts = 0
    for item in payload.get("texts", []) or []:
        if not isinstance(item, dict):
            continue
        try:
            new_item = json.loads(json.dumps(item, ensure_ascii=False))
        except Exception:
            new_item = dict(item)
        rel_x = new_item.pop("_panel_rel_x", None)
        rel_z = new_item.pop("_panel_rel_z", None)
        new_item.pop("_panel_item_kind", None)
        new_item["wall"] = target_wall
        if rel_x is not None:
            try:
                new_item["x"] = panel_x + float(rel_x)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if rel_z is not None:
            try:
                new_item["z"] = panel_z + float(rel_z)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.text_items.append(new_item)
        added_texts += 1

    return added_holes, added_texts


def _impl_apply_ready_panel_element_payload(self, payload, target_side, replace_existing=True):
    """FIX257A: wczytuje gotowy panel na FRONT albo BACK."""
    if not isinstance(payload, dict) or payload.get("_type") != "CaseLab3D_ready_panel_element":
        raise ValueError("To nie jest plik gotowego panelu CaseLab 3D.")

    target_side = str(target_side or "front").strip().lower()
    if target_side not in ["front", "back"]:
        target_side = "front"

    converted, source_side = self.convert_ready_panel_settings_to_side(payload, target_side)
    self.apply_side_panel_params(target_side, converted)

    # Włącz panel docelowy po wczytaniu gotowego elementu.
    var = getattr(self, f"{target_side}_panel_enabled_var", None)
    if var is not None:
        var.set(1)

    added_holes, added_texts = self.apply_ready_panel_items(payload, target_side, replace_existing=replace_existing)

    try:
        self.refresh_holes_tree()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.refresh_texts_tree()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.schedule_preview_update()
    return source_side, added_holes, added_texts


def _impl_load_ready_panel_element(self, side):
    """FIX257B: wczytuje gotowy moduł panelu z pliku JSON."""
    try:
        side = str(side or "front").strip().lower()
        io_fs.ensure_directory(PANEL_ELEMENTS_DIR, parents=True, exist_ok=True)
        path = filedialog.askopenfilename(
            title=f"Wczytaj gotowy moduł panelu do {side.upper()}",
            initialdir=str(PANEL_ELEMENTS_DIR),
            filetypes=[("Gotowy moduł panelu CaseLab JSON", "*.json"), ("Wszystkie pliki", "*.*")]
        )
        if not path:
            return
        payload = json.loads(Path(path).read_text(encoding="utf-8"))

        target_wall = self.get_panel_wall_name(side)
        existing_count = 0
        try:
            existing_count += sum(1 for h in self.holes if str(h.get("wall", "")).strip().lower() == target_wall)
            existing_count += sum(1 for t in self.text_items if str(t.get("wall", "")).strip().lower() == target_wall)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        replace_existing = True
        if existing_count:
            replace_existing = messagebox.askyesno(
                "Gotowy moduł panelu",
                f"Na {target_wall} są już elementy ({existing_count}).\n\n"
                "TAK = zastąp istniejące otwory/napisy tego panelu.\n"
                "NIE = dopisz elementy do istniejących."
            )

        source_side, added_holes, added_texts = self.apply_ready_panel_element_payload(
            payload, side, replace_existing=replace_existing
        )
        self.write_log(
            f"OK: wczytano gotowy moduł panelu {Path(path).name}: źródło={source_side}, cel={side}, "
            f"otwory={added_holes}, napisy={added_texts}, tryb={'zastąp' if replace_existing else 'dopisz'}."
        )
    except Exception as e:
        self.log_exception("load_ready_panel_element", e)
        messagebox.showerror("Błąd wczytywania gotowego modułu panelu", str(e))


class PanelDesignController:
    """Obsługuje konfigurację paneli, kieszeni, szyn i presetów."""

    def __init__(self, app):
        self.app = app
        # R9.11C: symbole aplikacji wiąże jawny port (app_symbols w nagłówku).
        from caselab_runtime.app_port import ensure_app_symbols_bound

        ensure_app_symbols_bound(app)

    def fit_case_to_panel_mounts(self):
        return _impl_fit_case_to_panel_mounts(self.app)

    def get_connector_offset_settings(self):
        return _impl_get_connector_offset_settings(self.app)

    def sync_auto_pcb_z_over_lipo(self, force=False):
        return _impl_sync_auto_pcb_z_over_lipo(self.app, force)

    def apply_lipo_battery_space_from_main(self):
        return _impl_apply_lipo_battery_space_from_main(self.app)

    def get_required_lipo_pcb_z(self):
        return _impl_get_required_lipo_pcb_z(self.app)

    def apply_connector_panel_offset_from_main(self):
        return _impl_apply_connector_panel_offset_from_main(self.app)

    def fit_slide_pocket_to_panel(self, side):
        return _impl_fit_slide_pocket_to_panel(self.app, side)

    def sync_slide_rails_left_right(self, side):
        return _impl_sync_slide_rails_left_right(self.app, side)

    def fit_stop_bar_to_pocket(self, side):
        return _impl_fit_stop_bar_to_pocket(self.app, side)

    def apply_panel_quick_preset(self, side, preset):
        return _impl_apply_panel_quick_preset(self.app, side, preset)

    def get_user_panel_presets_path(self):
        return _impl_get_user_panel_presets_path(self.app)

    def load_user_panel_presets_data(self):
        return _impl_load_user_panel_presets_data(self.app)

    def save_user_panel_presets_data(self, data):
        return _impl_save_user_panel_presets_data(self.app, data)

    def get_side_panel_params(self, side):
        return _impl_get_side_panel_params(self.app, side)

    def apply_side_panel_params(self, side, data):
        return _impl_apply_side_panel_params(self.app, side, data)

    def refresh_user_panel_preset_combo(self, side=None):
        return _impl_refresh_user_panel_preset_combo(self.app, side)

    def save_user_panel_preset(self, side):
        return _impl_save_user_panel_preset(self.app, side)

    def apply_user_panel_preset(self, side):
        return _impl_apply_user_panel_preset(self.app, side)

    def delete_user_panel_preset(self, side):
        return _impl_delete_user_panel_preset(self.app, side)

    def copy_panel_settings_front_back(self, src, dst):
        return _impl_copy_panel_settings_front_back(self.app, src, dst)

    def align_front_back_panel_z(self):
        return _impl_align_front_back_panel_z(self.app)

    def fit_front_back_panels_to_same_size(self):
        return _impl_fit_front_back_panels_to_same_size(self.app)

    def _build_panels_tab(self):
        return _impl__build_panels_tab(self.app)

    def get_panel_param_keys(self, side=None):
        return _impl_get_panel_param_keys(self.app, side)

    def get_panel_settings_payload(self, side=None):
        return _impl_get_panel_settings_payload(self.app, side)

    def apply_panel_settings_payload(self, payload):
        return _impl_apply_panel_settings_payload(self.app, payload)

    def save_panel_settings(self, side=None):
        return _impl_save_panel_settings(self.app, side)

    def load_panel_settings(self):
        return _impl_load_panel_settings(self.app)

    def get_panel_wall_name(self, side):
        return _impl_get_panel_wall_name(self.app, side)

    def clone_panel_item_for_template(self, item, side, item_kind='hole'):
        return _impl_clone_panel_item_for_template(self.app, item, side, item_kind)

    def get_ready_panel_element_payload(self, side):
        return _impl_get_ready_panel_element_payload(self.app, side)

    def save_ready_panel_element(self, side):
        return _impl_save_ready_panel_element(self.app, side)

    def convert_ready_panel_settings_to_side(self, payload, target_side):
        return _impl_convert_ready_panel_settings_to_side(self.app, payload, target_side)

    def apply_ready_panel_items(self, payload, target_side, replace_existing=True):
        return _impl_apply_ready_panel_items(self.app, payload, target_side, replace_existing)

    def apply_ready_panel_element_payload(self, payload, target_side, replace_existing=True):
        return _impl_apply_ready_panel_element_payload(self.app, payload, target_side, replace_existing)

    def load_ready_panel_element(self, side):
        return _impl_load_ready_panel_element(self.app, side)

    def is_panel_mount_widget(self, widget):
        """FIX272Q: FRONT/BACK mount comboboxes use only their dedicated confirmation path."""
        try:
            return str(getattr(widget, "_caselab_param_key", "")) in ("front_panel_mount", "back_panel_mount")
        except Exception:
            return False

