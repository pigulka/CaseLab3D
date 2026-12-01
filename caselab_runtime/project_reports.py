
"""Kontroler raportów projektu i diagnostyki CaseLab 3D.

FIX278W1190: wydziela raporty projektu, diagnostykę eksportu i okna
diagnostyczne z głównej klasy aplikacji.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
from caselab_runtime.geometry_utils import rect_from_center
import json
import hashlib
import copy
import math
import os
import re
import sys
from html import escape as html_escape
from datetime import datetime, timedelta
import subprocess
import shutil
import struct
import textwrap
import webbrowser
import traceback
import time
import tempfile
import signal
import zlib
import zipfile
import csv
import uuid
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog


class ProjectReportsDiagnosticsController:
    """Buduje raporty i diagnostykę bez zmiany publicznego API aplikacji."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_module_constant(self, name, default=None):
        """Pobiera stałą z modułu głównego aplikacji bez ukrytego importu."""
        module = sys.modules.get(self.app.__class__.__module__)
        if module is not None and hasattr(module, name):
            return getattr(module, name)
        return default

    @property
    def APP_VERSION_LABEL(self):
        """Aktualna etykieta wersji udostępniona przez aplikację."""
        value = getattr(self.app, "APP_VERSION_LABEL", None)
        if value:
            return value
        return self._app_module_constant("APP_VERSION_LABEL", "CaseLab 3D")

    @property
    def PROJECTS_DIR(self):
        """Folder projektów zdefiniowany w module głównym CaseLabApp."""
        fallback = Path(sys.argv[0]).resolve().parent / "projekty"
        return Path(self._app_module_constant("PROJECTS_DIR", fallback))

    @property
    def PROJECT_BACKUPS_DIR(self):
        """Folder kopii projektów zdefiniowany w module głównym CaseLabApp."""
        fallback = self.PROJECTS_DIR / "backups"
        return Path(self._app_module_constant("PROJECT_BACKUPS_DIR", fallback))

    def _fmt_report_mm(self, value):
        """FIX252V: format liczby w raporcie projektu bez zbędnych zer."""
        try:
            v = float(value)
            if abs(v - round(v)) < 0.0001:
                return str(int(round(v)))
            return (f"{v:.2f}".rstrip("0").rstrip("."))
        except Exception:
            return str(value)

    def build_project_connector_report_lines(self):
        """FIX252X: sekcja raportu DB9 / złącza: grupy, wymiary i luzy do panelu."""
        fmt = self._fmt_report_mm
        lines = []
        try:
            holes = [h for h in (getattr(self, "holes", []) or []) if isinstance(h, dict)]

            def _is_db9(h):
                txt = (str(h.get("name", "")) + " " + str(h.get("type", "")) + " " + str(h.get("group_name", ""))).lower()
                return ("db9" in txt) or ("d-sub" in txt) or ("dsub" in txt)

            def _is_connector(h):
                txt = (str(h.get("name", "")) + " " + str(h.get("type", ""))).lower()
                keys = ["usb", "rj45", "hdmi", "dc", "jack", "sma", "anten", "db9", "d-sub", "dsub"]
                return any(k in txt for k in keys)

            def _axis_for_wall(wall):
                wall = str(wall or "")
                if wall in ["left", "right"]:
                    return "y", "z"
                if wall in ["lid", "lid_inside", "bottom", "case_bottom"]:
                    return "x", "y"
                return "x", "z"

            def _panel_bounds_for_wall(wall):
                side = None
                if wall in ["panel_front", "front"]:
                    side = "front"
                elif wall in ["panel_back", "back"]:
                    side = "back"
                if not side:
                    return None
                try:
                    px = self.get_entry_float(f"{side}_panel_x", 0.0)
                    pz = self.get_entry_float(f"{side}_panel_z", 0.0)
                    pw = self.get_entry_float(f"{side}_panel_w", 0.0)
                    ph = self.get_entry_float(f"{side}_panel_h", 0.0)
                    return {
                        "label": "FRONT" if side == "front" else "BACK",
                        "min_x": px - pw / 2.0,
                        "max_x": px + pw / 2.0,
                        "min_z": pz - ph / 2.0,
                        "max_z": pz + ph / 2.0,
                        "w": pw,
                        "h": ph,
                    }
                except Exception:
                    return None

            def _bbox(items):
                mins_h, maxs_h, mins_v, maxs_v = [], [], [], []
                wall = str((items[0] if items else {}).get("wall", ""))
                ha, va = _axis_for_wall(wall)
                for h in items:
                    cx = float(h.get(ha, 0.0) or 0.0)
                    cz = float(h.get(va, 0.0) or 0.0)
                    ww = float(h.get("w", 0.0) or 0.0)
                    hh = float(h.get("h", 0.0) or 0.0)
                    mins_h.append(cx - ww / 2.0)
                    maxs_h.append(cx + ww / 2.0)
                    mins_v.append(cz - hh / 2.0)
                    maxs_v.append(cz + hh / 2.0)
                if not mins_h:
                    return None
                return min(mins_h), max(maxs_h), min(mins_v), max(maxs_v), ha, va

            def _margin_text(items):
                if not items:
                    return ""
                wall = str(items[0].get("wall", ""))
                pb = _panel_bounds_for_wall(wall)
                bb = _bbox(items)
                if not pb or not bb:
                    return ""
                min_h, max_h, min_v, max_v, ha, va = bb
                left = min_h - pb["min_x"]
                right = pb["max_x"] - max_h
                bottom = min_v - pb["min_z"]
                top = pb["max_z"] - max_v
                state = "OK" if min(left, right, bottom, top) >= 1.0 else "UWAGA"
                return f"margines do panelu {pb['label']}: L/P/D/G={fmt(left)}/{fmt(right)}/{fmt(bottom)}/{fmt(top)} mm | {state}"

            db9_groups = []
            seen = set()
            for h in holes:
                if not _is_db9(h):
                    continue
                gid = str(h.get("group_id") or "")
                key = gid or f"single:{id(h)}"
                if key in seen:
                    continue
                seen.add(key)
                if gid:
                    items = [x for x in holes if str(x.get("group_id") or "") == gid]
                else:
                    items = [h]
                db9_groups.append(items)

            lines.append("[DB9 / ZŁĄCZA]")
            if not db9_groups and not any(_is_connector(h) for h in holes):
                lines.append("Nie wykryto złączy DB9/USB/RJ45/HDMI/DC w otworach projektu.")
                return lines

            if db9_groups:
                for idx, items in enumerate(db9_groups, 1):
                    main = None
                    for h in items:
                        if str(h.get("group_role", "")).lower() == "main" or str(h.get("type", "")).lower() in ["db9", "db9_module"]:
                            main = h
                            break
                    main = main or items[0]
                    wall = str(main.get("wall", "?"))
                    group_name = str(main.get("group_name") or main.get("name") or "DB9")
                    ha, va = _axis_for_wall(wall)
                    lines.append(f"DB9 #{idx}: {group_name} | ściana={wall} | elementy grupy={len(items)}")
                    lines.append(
                        f"  główny otwór: {main.get('name','DB9')} / {main.get('type','?')} | "
                        f"{ha.upper()}={fmt(main.get(ha, 0))}, {va.upper()}={fmt(main.get(va, 0))}, "
                        f"W={fmt(main.get('w', 0))}, H={fmt(main.get('h', 0))} mm"
                    )
                    screws = [h for h in items if ("screw" in str(h.get("group_role", "")).lower()) or ("śruba" in str(h.get("name", "")).lower()) or ("sruba" in str(h.get("name", "")).lower())]
                    if len(screws) >= 2:
                        s_sorted = sorted(screws, key=lambda h: float(h.get(ha, 0.0) or 0.0))
                        spacing = abs(float(s_sorted[-1].get(ha, 0.0) or 0.0) - float(s_sorted[0].get(ha, 0.0) or 0.0))
                        dia = sum(float(s.get("w", 0.0) or 0.0) for s in screws) / max(1, len(screws))
                        lines.append(f"  śruby: rozstaw środków={fmt(spacing)} mm, Ø={fmt(dia)} mm")
                    mt = _margin_text(items)
                    if mt:
                        lines.append("  " + mt)
            else:
                lines.append("DB9: brak")

            other = []
            db9_ids = {id(h) for group in db9_groups for h in group}
            for h in holes:
                if id(h) in db9_ids:
                    continue
                if _is_connector(h):
                    other.append(h)
            if other:
                lines.append("Inne złącza:")
                for h in other:
                    wall = str(h.get("wall", "?"))
                    ha, va = _axis_for_wall(wall)
                    lines.append(
                        f"  - {h.get('name','złącze')} / {h.get('type','?')} | ściana={wall} | "
                        f"{ha.upper()}={fmt(h.get(ha, 0))}, {va.upper()}={fmt(h.get(va, 0))}, "
                        f"W={fmt(h.get('w', 0))}, H={fmt(h.get('h', 0))} mm"
                    )
                    mt = _margin_text([h])
                    if mt:
                        lines.append("    " + mt)
            else:
                lines.append("Inne złącza: brak")
            return lines
        except Exception as e:
            return ["[DB9 / ZŁĄCZA]", "Nie udało się zbudować sekcji złączy: " + str(e)]

    def _report_snapshot_value(self, snapshot, key, default=None):
        """FIX253G: odczyt wartości z snapshotu dla raportu zmian."""
        try:
            if not isinstance(snapshot, dict):
                return default
            return snapshot.get(key, default)
        except Exception:
            return default

    def _report_values_different(self, before, after):
        """FIX253G: porównanie wartości w raporcie bez fałszywych różnic 2 vs 2.0."""
        try:
            if before is None and after is None:
                return False
            try:
                bf = float(before)
                af = float(after)
                return abs(bf - af) > 0.0005
            except Exception:
                return str(before) != str(after)
        except Exception:
            return str(before) != str(after)

    def _report_holes_by_wall_from_snapshot(self, snapshot):
        """FIX253G: zlicza otwory po ścianach dla snapshotu."""
        counts = {}
        try:
            for h in (snapshot or {}).get("holes", []) or []:
                if isinstance(h, dict):
                    wall = str(h.get("wall", h.get("surface", "?")))
                else:
                    wall = "?"
                counts[wall] = counts.get(wall, 0) + 1
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return counts

    def build_project_changes_report_lines(self, before_snapshot=None, after_snapshot=None, title="[ZMIANY]", subtitle=""):
        """FIX253G: sekcja raportu pokazująca wartości przed i po zmianach."""
        fmt = self._fmt_report_mm
        lines = [title]
        try:
            before = before_snapshot if isinstance(before_snapshot, dict) else None
            after = after_snapshot if isinstance(after_snapshot, dict) else self.make_project_snapshot()
            if not before or not after:
                lines.append("Brak punktu odniesienia do porównania.")
                return lines
            if subtitle:
                lines.append(str(subtitle))

            groups = [
                ("Obudowa", [
                    ("case_w", "BODY X"), ("case_l", "BODY Y"), ("case_h", "BODY Z"),
                    ("wall_front", "Ścianka FRONT"), ("wall_back", "Ścianka BACK"),
                    ("wall_left", "Ścianka LEFT"), ("wall_right", "Ścianka RIGHT"),
                    ("bottom", "Dno BODY"), ("lid_rim_h", "Rant/pokrywka wpuszczona"),
                    ("lid_rim_wall", "Grubość rantu LID"), ("lid_rim_inset", "Inset rantu LID"),
                ]),
                ("PCB", [
                    ("pcb_board_enabled", "PCB włączona"), ("pcb_board_w", "PCB X"),
                    ("pcb_board_l", "PCB Y"), ("pcb_board_th", "PCB grubość"),
                    ("pcb_board_x", "PCB pozycja X"), ("pcb_board_y", "PCB pozycja Y"),
                    ("pcb_board_z", "PCB pozycja Z"),
                ]),
                ("Bateria LiPo", [
                    ("battery_lipo_enabled", "LiPo ON"), ("battery_lipo_w", "LiPo X"),
                    ("battery_lipo_l", "LiPo Y"), ("battery_lipo_h", "LiPo Z"),
                    ("battery_lipo_x", "LiPo pozycja X"), ("battery_lipo_y", "LiPo pozycja Y"),
                    ("battery_lipo_clearance", "Luz nad LiPo"),
                    ("battery_lipo_tray_enabled", "Ramka LiPo ON"),
                    ("battery_lipo_tray_wall", "Ścianka ramki"),
                    ("battery_lipo_tray_h", "Wysokość ramki"),
                    ("battery_lipo_tray_gap", "Luz ramki"),
                    ("battery_lipo_top_clips_enabled", "Łapki górne ON"),
                    ("battery_lipo_top_clip_th", "Łapka grubość"),
                    ("battery_lipo_top_clip_z_gap", "Łapka luz Z"),
                    ("battery_lipo_pocket_enabled", "Wnęka LiPo ON"),
                    ("battery_lipo_pocket_h", "Wnęka wysokość"),
                    ("battery_lipo_pocket_wire_holes", "Otwory przewodów ON"),
                    ("battery_lipo_pocket_wire_hole_d", "Otwór przewodów Ø"),
                    ("battery_lipo_hatch_enabled", "Klapka dolna ON"),
                    ("battery_lipo_hatch_margin", "Klapka margines"),
                    ("battery_lipo_hatch_cover_th", "Klapka grubość"),
                ]),
                ("Panel FRONT", [
                    ("front_panel_enabled", "FRONT panel ON"), ("front_panel_mount", "FRONT tryb"),
                    ("front_panel_x", "FRONT X"), ("front_panel_z", "FRONT Z"),
                    ("front_panel_w", "FRONT W"), ("front_panel_h", "FRONT H"),
                ]),
                ("Panel BACK", [
                    ("back_panel_enabled", "BACK panel ON"), ("back_panel_mount", "BACK tryb"),
                    ("back_panel_x", "BACK X"), ("back_panel_z", "BACK Z"),
                    ("back_panel_w", "BACK W"), ("back_panel_h", "BACK H"),
                ]),
                ("Wpust panelu", [
                    ("panel_th", "Grubość panelu"), ("panel_recess_depth", "Głębokość wpustu"),
                    ("panel_recess_sink_extra", "Dodatkowe zagłębienie"),
                    ("panel_press_tab_count", "Liczba wypustek"), ("panel_press_tab_w", "Wypustka W"),
                    ("panel_press_tab_h", "Wypustka H"), ("panel_press_tab_depth", "Wypustka głębokość"),
                    ("panel_press_tab_clearance", "Luz gniazda wypustki panelu"), ("panel_clearance", "Luz montażowy panelu"), ("panel_body_cut_margin", "Margines wycięcia panelu w BODY"),
                ]),
            ]

            changed_any = False
            for group_name, keys in groups:
                group_lines = []
                for key, label in keys:
                    b = before.get(key)
                    a = after.get(key)
                    if self._report_values_different(b, a):
                        changed_any = True
                        # teksty montażu / booleany zostawiamy jako tekst, liczby formatujemy w mm
                        try:
                            float(b); float(a)
                            btxt = fmt(b)
                            atxt = fmt(a)
                            suffix = "" if self.is_dimensionless_param_key(key) else " mm"
                        except Exception:
                            btxt = str(b)
                            atxt = str(a)
                            suffix = ""
                        group_lines.append(f"  - {label}: {btxt} → {atxt}{suffix}")
                if group_lines:
                    lines.append(group_name + ":")
                    lines.extend(group_lines)

            # liczba otworów i tekstów + rozkład po ścianach
            try:
                bh = len(before.get("holes", []) or [])
                ah = len(after.get("holes", []) or [])
                bt = len(before.get("text_items", []) or [])
                at = len(after.get("text_items", []) or [])
                extra = []
                if bh != ah:
                    changed_any = True
                    extra.append(f"  - Otwory: {bh} → {ah}")
                if bt != at:
                    changed_any = True
                    extra.append(f"  - Napisy: {bt} → {at}")
                bcnt = self._report_holes_by_wall_from_snapshot(before)
                acnt = self._report_holes_by_wall_from_snapshot(after)
                if bcnt != acnt:
                    changed_any = True
                    def _cnt_txt(c):
                        return ", ".join(f"{k}:{v}" for k, v in sorted(c.items())) if c else "brak"
                    extra.append(f"  - Otwory po ścianach: {_cnt_txt(bcnt)} → {_cnt_txt(acnt)}")
                if extra:
                    lines.append("Elementy:")
                    lines.extend(extra)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if not changed_any:
                lines.append("Brak wykrytych zmian w głównych parametrach raportu.")
            return lines
        except Exception as e:
            return [title, "Nie udało się zbudować raportu zmian: " + str(e)]

    def build_project_lid_electronics_report_lines(self):
        """FIX253U: skrócona sekcja raportu o elementach LID nad elektroniką.

        Celowo nie zmienia geometrii i nie uruchamia audytu; tylko liczy te same
        podstawowe relacje: protruzja elementu od góry body, Z min, przecięcie XY
        z obrysem PCB oraz luz do PCB top.
        """
        def _fmt(v):
            try:
                return f"{float(v):.2f}".rstrip("0").rstrip(".")
            except Exception:
                return str(v)
        def _flag(name, default=False):
            try:
                var = getattr(self, name, None)
                if var is None:
                    return bool(default)
                return bool(var.get())
            except Exception:
                return bool(default)
        def _txt(name, default=""):
            try:
                var = getattr(self, name, None)
                if var is None:
                    return default
                return str(var.get())
            except Exception:
                return default
        def _rect_overlap(a, b, margin=0.0):
            ax1, ay1, ax2, ay2 = a
            bx1, by1, bx2, by2 = b
            return not (ax2 < bx1 - margin or ax1 > bx2 + margin or ay2 < by1 - margin or ay1 > by2 + margin)
        def _add(features, name, x, y, w, h, protrusion, source):
            try:
                x = float(x); y = float(y); w = max(float(w), 0.01); h = max(float(h), 0.01)
                protrusion = max(float(protrusion), 0.0)
                if protrusion <= 0:
                    return
                features.append({"name": str(name), "source": str(source), "x": x, "y": y, "w": w, "h": h,
                                 "protrusion": protrusion, "rect": rect_from_center(x, y, w, h)})
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        lines = ["[LID / ELEKTRONIKA]"]
        try:
            case_w = self.get_entry_float("case_w", 0)
            case_l = self.get_entry_float("case_l", 0)
            case_h = self.get_entry_float("case_h", 0)
            bottom = self.get_entry_float("bottom", 0)
            wall_front = self.get_entry_float("wall_front", 0)
            wall_back = self.get_entry_float("wall_back", 0)
            wall_left = self.get_entry_float("wall_left", 0)
            wall_right = self.get_entry_float("wall_right", 0)
            lid_style = _txt("lid_style", "")
            lid_rim_h = self.get_entry_float("lid_rim_h", 0)
            features = []

            # Rant pokrywki.
            if ("rant" in lid_style.lower() or "rim" in lid_style.lower() or "wpus" in lid_style.lower()) and lid_rim_h > 0:
                inner_w = max(case_w - wall_left - wall_right, 0)
                inner_l = max(case_l - wall_front - wall_back, 0)
                rim_wall = self.get_entry_float("lid_rim_wall", 1.6)
                _add(features, "rant LID przód", 0, -inner_l/2 + rim_wall/2, inner_w, rim_wall, lid_rim_h, "LID/rant")
                _add(features, "rant LID tył", 0, inner_l/2 - rim_wall/2, inner_w, rim_wall, lid_rim_h, "LID/rant")
                _add(features, "rant LID lewy", -inner_w/2 + rim_wall/2, 0, rim_wall, inner_l, lid_rim_h, "LID/rant")
                _add(features, "rant LID prawy", inner_w/2 - rim_wall/2, 0, rim_wall, inner_l, lid_rim_h, "LID/rant")

            # Słupki LID.
            lid_post_h = self.get_entry_float("lid_post_h", 0)
            lid_post_d = self.get_entry_float("lid_post_d", self.get_entry_float("post_d", 0))
            post_offset = self.get_entry_float("post_offset", 0)
            if _flag("lid_posts_var", False) and lid_post_h > 0:
                manual = str(_txt("post_position_mode", "")).lower().startswith("manual")
                post_positions = []
                if manual:
                    for key, label in [("fl", "FL"), ("fr", "FR"), ("bl", "BL"), ("br", "BR")]:
                        if _flag(f"post_enabled_{key}_var", True):
                            post_positions.append((self.get_entry_float(f"post_{key}_x", 0), self.get_entry_float(f"post_{key}_y", 0), label))
                else:
                    px = max(case_w/2 - post_offset, 0)
                    py = max(case_l/2 - post_offset, 0)
                    for x, y, label, en in [(-px, -py, "FL", "post_enabled_fl_var"), (px, -py, "FR", "post_enabled_fr_var"), (-px, py, "BL", "post_enabled_bl_var"), (px, py, "BR", "post_enabled_br_var")]:
                        if _flag(en, True):
                            post_positions.append((x, y, label))
                for x, y, label in post_positions:
                    _add(features, f"słupek LID {label}", x, y, lid_post_d, lid_post_d, lid_post_h, "LID/słupek")

            # Zatrzaski LID.
            lid_snap_h = self.get_entry_float("lid_snap_h", 0)
            lid_snap_w = self.get_entry_float("lid_snap_w", 0)
            lid_snap_d = self.get_entry_float("lid_snap_d", 0)
            if _flag("lid_snaps_var", False) and lid_snap_h > 0:
                _add(features, "zatrzask LID przód", 0, -case_l/2 + lid_snap_d/2, lid_snap_w, lid_snap_d, lid_snap_h, "LID/zatrzask")
                _add(features, "zatrzask LID tył", 0, case_l/2 - lid_snap_d/2, lid_snap_w, lid_snap_d, lid_snap_h, "LID/zatrzask")
                _add(features, "zatrzask LID lewy", -case_w/2 + lid_snap_d/2, 0, lid_snap_d, lid_snap_w, lid_snap_h, "LID/zatrzask")
                _add(features, "zatrzask LID prawy", case_w/2 - lid_snap_d/2, 0, lid_snap_d, lid_snap_w, lid_snap_h, "LID/zatrzask")

            # Display na LID.
            if _flag("lid_display_enabled_var", False):
                dx = self.get_entry_float("lid_display_x", 0)
                dy = self.get_entry_float("lid_display_y", 0)
                frame_x = self.get_entry_float("lid_display_frame_x", dx)
                frame_y = self.get_entry_float("lid_display_frame_y", dy)
                posts_x = self.get_entry_float("lid_display_posts_x", self.get_entry_float("lid_display_x", 0))
                posts_y = self.get_entry_float("lid_display_posts_y", self.get_entry_float("lid_display_y", 0))
                frame_wall = self.get_entry_float("lid_display_frame_wall", 1.6)
                frame_w = max(self.get_entry_float("lid_display_pocket_w", 0), self.get_entry_float("lid_display_window_w", 0) + 2*frame_wall) + 2*frame_wall
                frame_h = max(self.get_entry_float("lid_display_pocket_h", 0), self.get_entry_float("lid_display_window_h", 0) + 2*frame_wall) + 2*frame_wall
                pocket_depth = self.get_entry_float("lid_display_pocket_depth", 0)
                _add(features, "ramka/kieszeń wyświetlacza LID", frame_x, frame_y, frame_w, frame_h, pocket_depth, "LID/display")
                if _flag("lid_display_posts_enabled_var", False):
                    sx = self.get_entry_float("lid_display_screw_spacing_x", 0)
                    sy = self.get_entry_float("lid_display_screw_spacing_y", 0)
                    pd = self.get_entry_float("lid_display_post_d", 0)
                    ph = self.get_entry_float("lid_display_post_h", 0)
                    for ix in [-1, 1]:
                        for iy in [-1, 1]:
                            _add(features, "słupek wyświetlacza LID", posts_x + ix*sx/2, posts_y + iy*sy/2, pd, pd, ph, "LID/display słupek")
                if _flag("lid_display_clamp_enabled_var", False):
                    cw = self.get_entry_float("lid_display_clamp_w", 0)
                    ch = self.get_entry_float("lid_display_clamp_h", 0)
                    cth = self.get_entry_float("lid_display_clamp_th", 0)
                    coff = self.get_entry_float("lid_display_clamp_offset_z", 0)
                    ph = self.get_entry_float("lid_display_post_h", 0)
                    _add(features, "docisk/osłona wyświetlacza LID", dx, dy, cw, ch, ph + coff + cth, "LID/display clamp")

            # Ręczne wypukłości/teksty od spodu LID.
            for h in getattr(self, "holes", []) or []:
                try:
                    if h.get("enabled") is False:
                        continue
                    wall = self.normalize_text_wall_name(h.get("wall", ""))
                    mode = str(h.get("feature_mode", "cut") or "cut").lower()
                    if wall == "lid_inside" or (wall == "lid" and mode == "raised"):
                        if wall == "lid_inside" and mode in ["cut", "recess"]:
                            continue
                        _add(features, h.get("name", "element LID"), h.get("x", 0), h.get("y", 0), h.get("w", 0), h.get("h", 0), h.get("depth", 1.0), "LID/ręczny")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            pcb_enabled = _flag("pcb_board_enabled_var", False)
            pcb_rect = None
            pcb_top = None
            if pcb_enabled:
                pcb_x = self.get_entry_float("pcb_board_x", 0)
                pcb_y = self.get_entry_float("pcb_board_y", 0)
                pcb_w = self.get_entry_float("pcb_board_w", 0)
                pcb_l = self.get_entry_float("pcb_board_h", self.get_entry_float("pcb_board_l", 0))
                pcb_z = self.get_entry_float("pcb_board_z", 0)
                pcb_th = self.get_entry_float("pcb_board_th", 1.6)
                pcb_top_parts = max(self.get_entry_float("pcb_components_top_h", 0.0), 0.0)
                pcb_rect = rect_from_center(pcb_x, pcb_y, pcb_w, pcb_l)
                pcb_top = bottom + pcb_z + pcb_th + pcb_top_parts
                lines.append(f"PCB top: Z≈{_fmt(pcb_top)} mm")
            else:
                lines.append("PCB: wyłączona — raportuje tylko elementy LID.")

            if not features:
                lines.append("Brak elementów od spodu LID schodzących do wnętrza.")
                return lines

            lowest = max(f["protrusion"] for f in features)
            lines.append(f"Elementy od spodu LID: {len(features)} | najniżej schodzą do Z≈{_fmt(case_h-lowest)} mm")
            overlap_count = 0
            risky_count = 0
            near_count = 0
            for f in features:
                feature_low_z = case_h - f["protrusion"]
                if pcb_rect is not None and pcb_top is not None:
                    over = _rect_overlap(f["rect"], pcb_rect, margin=0.5)
                    clear = feature_low_z - pcb_top
                    if over:
                        overlap_count += 1
                    if over and clear < 1.0:
                        status = "UWAGA"; risky_count += 1
                    elif over and clear < 3.0:
                        status = "INFO"; near_count += 1
                    elif over:
                        status = "OK"
                    else:
                        status = "poza PCB"
                    lines.append(f"- {f['name']} ({f['source']}): Z min≈{_fmt(feature_low_z)} mm, nad PCB={'TAK' if over else 'NIE'}, luz≈{_fmt(clear)} mm — {status}")
                else:
                    lines.append(f"- {f['name']} ({f['source']}): Z min≈{_fmt(feature_low_z)} mm, protruzja={_fmt(f['protrusion'])} mm")
            if pcb_rect is not None:
                lines.append(f"Podsumowanie: nad obrysem PCB={overlap_count}, blisko={near_count}, kolizje/ryzyko={risky_count}.")
            return lines
        except Exception as e:
            return ["[LID / ELEKTRONIKA]", "Nie udało się zbudować sekcji LID/elektronika: " + str(e)]

    def build_project_summary_report(self):
        """FIX252V: zwięzły raport projektu do podglądu/kopiowania."""
        try:
            fmt = self._fmt_report_mm

            def _var_value(name, default=None):
                """FIX252W: bezpieczny odczyt IntVar/StringVar/Combobox bez get_var_value."""
                try:
                    # najpierw typowy atrybut *_var
                    attr = getattr(self, f"{name}_var", None)
                    if attr is not None and hasattr(attr, "get"):
                        return attr.get()
                    # potem atrybut o dokładnej nazwie, np. front_panel_mount_mode
                    attr = getattr(self, name, None)
                    if attr is not None and hasattr(attr, "get"):
                        return attr.get()
                    # specjalne mapowanie nazw zapisanych w projekcie na zmienne UI
                    if name == "front_panel_mount":
                        attr = getattr(self, "front_panel_mount_mode", None)
                        if attr is not None and hasattr(attr, "get"):
                            return attr.get()
                    if name == "back_panel_mount":
                        attr = getattr(self, "back_panel_mount_mode", None)
                        if attr is not None and hasattr(attr, "get"):
                            return attr.get()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return default

            lines = []
            title = str(getattr(self, "project_title_var", tk.StringVar(value="Nowy")).get() or "Nowy")
            path = str(self.current_project_path or "projekt niezapisany")
            lines.append("=== RAPORT PROJEKTU CASELAB 3D ===")
            lines.append(f"Wersja programu: {self.APP_VERSION_LABEL}")
            lines.append(f"Projekt: {title}")
            lines.append(f"Plik: {path}")
            lines.append("")

            # FIX253G: raport zmian przed/po — ostatnia operacja i od zapisu/otwarcia.
            try:
                lines.extend(self.build_project_last_operation_change_lines())
                lines.append("")
                lines.extend(self.build_project_since_save_change_lines())
                lines.append("")
            except Exception as e:
                lines.append("[ZMIANY]")
                lines.append("Nie udało się zbudować sekcji zmian: " + str(e))
                lines.append("")

            case_w = self.get_entry_float("case_w", 0.0)
            case_l = self.get_entry_float("case_l", 0.0)
            case_h = self.get_entry_float("case_h", 0.0)
            bottom = self.get_entry_float("bottom", 0.0)
            wf = self.get_entry_float("wall_front", self.get_entry_float("wall", 0.0))
            wb = self.get_entry_float("wall_back", self.get_entry_float("wall", 0.0))
            wl = self.get_entry_float("wall_left", self.get_entry_float("wall", 0.0))
            wr = self.get_entry_float("wall_right", self.get_entry_float("wall", 0.0))
            inner_w = case_w - wl - wr
            inner_l = case_l - wf - wb
            lines.append("[OBUDOWA]")
            lines.append(f"Zewnętrzne X/Y/Z: {fmt(case_w)} x {fmt(case_l)} x {fmt(case_h)} mm")
            lines.append(f"Wnętrze X/Y: {fmt(inner_w)} x {fmt(inner_l)} mm")
            lines.append(f"Ścianki FRONT/BACK/LEFT/RIGHT: {fmt(wf)} / {fmt(wb)} / {fmt(wl)} / {fmt(wr)} mm")
            lines.append(f"Dno BODY: {fmt(bottom)} mm")
            lines.append("")

            pcb_on = bool(_var_value("pcb_board_enabled", False))
            lines.append("[PCB]")
            if pcb_on:
                pcb_w = self.get_entry_float("pcb_board_w", 0.0)
                pcb_l = self.get_entry_float("pcb_board_l", 0.0)
                pcb_z = self.get_entry_float("pcb_board_z", 0.0)
                pcb_th = self.get_entry_float("pcb_board_th", 0.0)
                pcb_x = self.get_entry_float("pcb_board_x", 0.0)
                pcb_y = self.get_entry_float("pcb_board_y", 0.0)
                lines.append(f"PCB X/Y/Z: {fmt(pcb_w)} x {fmt(pcb_l)} x {fmt(pcb_th)} mm")
                lines.append(f"Pozycja środka PCB: X={fmt(pcb_x)}, Y={fmt(pcb_y)}, Z={fmt(pcb_z)} mm")
                lines.append(f"Zakres PCB X: {fmt(pcb_x - pcb_w/2)}..{fmt(pcb_x + pcb_w/2)} mm")
                lines.append(f"Zakres PCB Y: {fmt(pcb_y - pcb_l/2)}..{fmt(pcb_y + pcb_l/2)} mm")
            else:
                lines.append("PCB: wyłączona")
            lines.append("")

            try:
                lim = self.get_panel_lid_clearance_limits()
                z_min = float(lim.get("z_min", bottom) or bottom)
                z_max = float(lim.get("z_max", case_h) or case_h)
                lid_style = str(lim.get("lid_style", "flat"))
                lid_block = float(lim.get("lid_block", 0.0) or 0.0)
                top_clear = float(lim.get("top_clear", 0.0) or 0.0)
            except Exception:
                z_min, z_max, lid_style, lid_block, top_clear = bottom, case_h, "?", 0.0, 0.0

            lines.append("[PANELE FRONT/BACK]")
            lines.append(f"Bezpieczny zakres Z paneli: {fmt(z_min)}..{fmt(z_max)} mm")
            if lid_block > 0:
                lines.append(f"Pokrywka/rant zabiera od góry: {fmt(lid_block)} mm + luz {fmt(top_clear)} mm")
            else:
                lines.append(f"Luz od góry: {fmt(top_clear)} mm")
            for side_l, label in [("front", "FRONT"), ("back", "BACK")]:
                try:
                    enabled_var = getattr(self, f"{side_l}_panel_enabled_var", None)
                    enabled = True if enabled_var is None else bool(enabled_var.get())
                except Exception:
                    enabled = True
                if not enabled:
                    lines.append(f"{label}: wyłączony")
                    continue
                x = self.get_entry_float(f"{side_l}_panel_x", 0.0)
                z = self.get_entry_float(f"{side_l}_panel_z", 0.0)
                w = self.get_entry_float(f"{side_l}_panel_w", 0.0)
                h = self.get_entry_float(f"{side_l}_panel_h", 0.0)
                bot = z - h / 2.0
                top = z + h / 2.0
                status = "OK" if bot >= z_min - 0.01 and top <= z_max + 0.01 else "UWAGA"
                mount = str(_var_value(f"{side_l}_panel_mount", ""))
                lines.append(f"{label}: X={fmt(x)}, Z={fmt(z)}, W={fmt(w)}, H={fmt(h)} mm | dół={fmt(bot)}, góra={fmt(top)} | {status}")
                if mount:
                    lines.append(f"{label}: tryb montażu: {mount}")
            lines.append("")

            try:
                lines.extend(self.build_project_connector_report_lines())
            except Exception as e:
                lines.append("[DB9 / ZŁĄCZA]")
                lines.append("Nie udało się zbudować sekcji złączy: " + str(e))
            lines.append("")

            try:
                lines.extend(self.build_project_lid_electronics_report_lines())
            except Exception as e:
                lines.append("[LID / ELEKTRONIKA]")
                lines.append("Nie udało się zbudować sekcji LID/elektronika: " + str(e))
            lines.append("")

            lines.append("[ELEMENTY]")
            holes = list(getattr(self, "holes", []) or [])
            texts = list(getattr(self, "text_items", []) or [])
            lines.append(f"Otwory: {len(holes)}")
            holes_by_wall = {}
            for h in holes:
                wall = str(h.get("wall", h.get("surface", "?"))) if isinstance(h, dict) else "?"
                holes_by_wall[wall] = holes_by_wall.get(wall, 0) + 1
            if holes_by_wall:
                lines.append("Otwory po ścianach: " + ", ".join(f"{k}:{v}" for k, v in sorted(holes_by_wall.items())))
            lines.append(f"Napisy: {len(texts)}")
            lines.append("")

            panel_summary, panel_status = self.get_panel_lid_status_summary()
            lines.append("[STATUS]")
            lines.append(panel_summary)
            lines.append(f"Status paneli: {panel_status}")
            lines.append("Uwaga: raport jest skrótem informacyjnym; pełne sprawdzenie wykonuje Audyt.")
            return "\n".join(lines)
        except Exception as e:
            return "Nie udało się zbudować raportu projektu.\n" + str(e)

    def show_project_summary_report(self):
        """FIX252V: pokazuje raport projektu w osobnym oknie z kopiowaniem do schowka."""
        try:
            report = self.build_project_summary_report()
            win = tk.Toplevel(self)
            win.title("Raport projektu")
            win.geometry("760x640")
            win.transient(self)
            outer = ttk.Frame(win, padding=8)
            outer.pack(fill="both", expand=True)
            txt = tk.Text(outer, wrap="word", height=28)
            txt.pack(fill="both", expand=True)
            txt.insert("1.0", report)
            txt.configure(state="disabled")
            btns = ttk.Frame(outer)
            btns.pack(fill="x", pady=(8, 0))

            def _copy():
                try:
                    self.clipboard_clear()
                    self.clipboard_append(report)
                    self.write_log("FIX253G: skopiowano raport projektu do schowka.")
                except Exception as e:
                    self.log_exception("copy_project_summary_report", e)

            ttk.Button(btns, text="Kopiuj", command=_copy).pack(side="left", padx=(0, 4))
            ttk.Button(btns, text="Audyt", command=self.run_project_audit_log).pack(side="left", padx=(0, 4))
            ttk.Button(btns, text="Zamknij", command=win.destroy).pack(side="right")
            self.write_log("FIX253G: pokazano raport projektu.")
        except Exception as e:
            self.log_exception("show_project_summary_report", e)

    def get_export_diagnostics_text(self):
        """FIX231: zwraca uporządkowaną diagnostykę katalogu eksportu SCAD/PNG."""
        try:
            io_fs.ensure_directory(self.get_output_dir_safe(), parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            self.ensure_export_work_dirs()
            self.ensure_openscad_helper_files_silent()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            scad_files = sorted(self.get_output_dir_safe().glob("*.scad"), key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            scad_files = []
        try:
            png_files = sorted(self.get_output_dir_safe().glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            png_files = []
        try:
            stl_files = sorted(self.get_output_dir_safe().glob("*.stl"), key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            stl_files = []

        def fmt_file(p):
            try:
                size_kb = p.stat().st_size / 1024
                return f"{p.name}  ({size_kb:.1f} kB)"
            except Exception:
                return p.name

        lines = []
        lines.append(f"Wersja: {self.APP_VERSION_LABEL}")
        out_dir_for_diag = self.get_output_dir_safe()
        lines.append(f"Katalog programu: {Path(__file__).resolve().parent}")
        lines.append(f"Katalog output: {out_dir_for_diag}")
        lines.append(f"Zapis output: {self.export_dir_write_status(out_dir_for_diag)}")
        lines.append("Podkatalogi pomocnicze: scad / png / stl / logs — przygotowane rezerwowo")
        lines.append("Tryb zapisu: zgodnościowy — główne pliki nadal zapisują się bezpośrednio w output")
        lines.append("Akcje GUI: Diagnostyka / PNG / STL / Menedżer plików / Projekt JSON")

        try:
            png_cat = self.get_png_output_category_status()
        except Exception:
            png_cat = {"viewset_expected": [], "viewset_existing": [], "preview_existing": [], "other_png": []}
        png_ready_count = len(png_cat.get("viewset_existing", []))
        preview_png_count = len(png_cat.get("preview_existing", []))
        try:
            scad_for_status = png_cat.get("scad_path") or self.get_latest_scad_file_for_png_bat()
            expected_stl_for_status = out_dir_for_diag / f"{Path(scad_for_status).stem}.stl" if scad_for_status else out_dir_for_diag / "obudowa_v02.stl"
            stl_status_short = "OK" if expected_stl_for_status.exists() and expected_stl_for_status.stat().st_size > 0 else "BRAK"
        except Exception:
            stl_status_short = "BRAK"
        preview_status = "JEST" if preview_png_count else "BRAK"
        lines.append(f"Status szybki: PNG galerii {png_ready_count}/6, PNG podglądu {preview_status}, STL {stl_status_short}")
        if png_ready_count < 6:
            lines.append("  PNG galerii: użyj Start 6 widoków")
        else:
            lines.append("  PNG galerii: komplet 6 widoków gotowy")
        if preview_png_count:
            latest_preview = sorted(png_cat.get("preview_existing", []), key=lambda p: p.stat().st_mtime, reverse=True)[0]
            lines.append(f"  PNG podglądu: jest — {latest_preview.name} (nie jest liczony do galerii)")
        else:
            lines.append("  PNG podglądu: brak — opcjonalny pojedynczy podgląd OpenSCAD")
        if stl_status_short != "OK":
            lines.append("  STL: użyj Start BAT STL")
        else:
            try:
                lines.append(f"  STL: plik {expected_stl_for_status.name} gotowy")
            except Exception:
                lines.append("  STL: plik STL gotowy")
        try:
            lines.append("  " + self.get_openscad_viewset_freshness_text())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        lines.append("")
        lines.append(f"SCAD: {len(scad_files)} plików")
        if scad_files:
            lines.append(f"  ostatni: {fmt_file(scad_files[0])}")
        lines.append(f"PNG razem: {len(png_files)} plików")
        try:
            viewset_existing = png_cat.get("viewset_existing", [])
            preview_existing = png_cat.get("preview_existing", [])
            other_png = png_cat.get("other_png", [])
            lines.append(f"  PNG galerii: {len(viewset_existing)}/6")
            if viewset_existing:
                newest_gallery_png = sorted(viewset_existing, key=lambda p: p.stat().st_mtime, reverse=True)[0]
                lines.append(f"    ostatni galerii: {fmt_file(newest_gallery_png)}")
            lines.append(f"  PNG podglądu: {len(preview_existing)}")
            if preview_existing:
                newest_preview_png = sorted(preview_existing, key=lambda p: p.stat().st_mtime, reverse=True)[0]
                lines.append(f"    ostatni podglądu: {fmt_file(newest_preview_png)}")
            if other_png:
                lines.append(f"  Inne PNG w output: {len(other_png)}")
        except Exception:
            if png_files:
                lines.append(f"  ostatni: {fmt_file(png_files[0])}")
        lines.append(f"STL: {len(stl_files)} plików")
        if stl_files:
            lines.append(f"  ostatni: {fmt_file(stl_files[0])}")

        out_dir = self.get_output_dir_safe()
        bat_path = out_dir / "render_latest_scad_to_png.bat"
        viewset_bat_path = out_dir / "render_latest_scad_png_viewset.bat"
        stl_bat_path = out_dir / "render_latest_scad_to_stl.bat"
        html_path = out_dir / "openscad_viewset_gallery.html"
        start_log = out_dir / "openscad_bat_start_log.txt"
        view_log = self.get_openscad_render_log_path(viewset=True)
        single_log = self.get_openscad_render_log_path(viewset=False)
        stl_log = self.get_openscad_stl_render_log_path()

        # FIX231: stare pliki kontrolne "probe" były potrzebne tylko przy diagnozie BAT.
        # Po naprawie FIX226F zaciemniały diagnostykę, więc są usuwane automatycznie.
        for old_probe_name in ("openscad_png_viewset_bat_probe.txt", "openscad_png_single_bat_probe.txt"):
            try:
                old_probe = out_dir / old_probe_name
                if old_probe.exists():
                    io_fs.remove_path(old_probe)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        lines.append("")
        lines.append("OpenSCAD — pliki pomocnicze:")
        lines.append(f"  BAT 1 PNG    : {'jest' if bat_path.exists() else 'brak'} — {bat_path.name}")
        lines.append(f"  BAT widoki   : {'jest' if viewset_bat_path.exists() else 'brak'} — {viewset_bat_path.name}")
        lines.append(f"  BAT STL      : {'jest' if stl_bat_path.exists() else 'brak'} — {stl_bat_path.name}")
        lines.append(f"  Galeria HTML : {'jest' if html_path.exists() else 'brak'} — {html_path.name}")
        try:
            viewset_count_for_hint = len(png_cat.get("viewset_existing", []))
            preview_count_for_hint = len(png_cat.get("preview_existing", []))
        except Exception:
            viewset_count_for_hint = 0
            preview_count_for_hint = 0
        if viewset_count_for_hint == 0 and preview_count_for_hint > 0:
            lines.append("  wskazówka    : jest tylko PNG podglądu — galeria HTML wymaga Start BAT widoki")
        elif viewset_count_for_hint == 0:
            lines.append("  wskazówka    : brak PNG galerii — użyj Start BAT widoki, aby wygenerować komplet 6 widoków")
        elif viewset_count_for_hint < 6:
            lines.append(f"  wskazówka    : PNG galerii niekompletne ({viewset_count_for_hint}/6) — uruchom Start BAT widoki ponownie")
        elif viewset_count_for_hint == 6 and not html_path.exists():
            lines.append("  wskazówka    : komplet PNG galerii gotowy — galeria HTML utworzy się przy odświeżeniu diagnostyki lub przyciskiem Galeria HTML")

        lines.append("")
        lines.append("OpenSCAD — logi renderowania:")
        lines.append(f"  start BAT    : {'jest' if start_log.exists() else 'brak'} — {start_log.name}")
        lines.append(f"  log widoków  : {'jest' if view_log.exists() else 'brak'} — {view_log.name}")
        lines.append(f"  log 1 PNG    : {'jest' if single_log.exists() else 'brak'} — {single_log.name}")
        lines.append(f"  log STL      : {'jest' if stl_log.exists() else 'brak'} — {stl_log.name}")

        if start_log.exists():
            lines.append("  ostatni start BAT:")
            try:
                for line in start_log.read_text(encoding="utf-8", errors="replace").splitlines()[-6:]:
                    if line.strip():
                        lines.append(f"    {line}")
            except Exception:
                lines.append("    nie można odczytać logu startu BAT")

        if view_log.exists():
            lines.append("  ostatnie linie logu widoków:")
            for line in self.get_openscad_render_log_tail(viewset=True, max_lines=10).splitlines():
                if line.strip():
                    lines.append(f"    {line}")

        if single_log.exists():
            lines.append("  ostatnie linie logu 1 PNG:")
            for line in self.get_openscad_render_log_tail(viewset=False, max_lines=6).splitlines():
                if line.strip():
                    lines.append(f"    {line}")

        if stl_log.exists():
            lines.append("  ostatnie linie logu STL:")
            for line in self.get_openscad_stl_render_log_tail(max_lines=8).splitlines():
                if line.strip():
                    lines.append(f"    {line}")

        lines.append("")
        lines.append(self.get_png_viewset_check_text())
        lines.append("")
        lines.append(self.get_stl_export_check_text())

        # FIX231: krótka sekcja menedżera plików wynikowych.
        try:
            latest_stl = self.get_latest_output_file("*.stl")
            latest_png = self.get_latest_output_file("*.png")
            latest_gallery_png = None
            latest_preview_png = None
            try:
                if png_cat.get("viewset_existing", []):
                    latest_gallery_png = sorted(png_cat.get("viewset_existing", []), key=lambda p: p.stat().st_mtime, reverse=True)[0]
                if png_cat.get("preview_existing", []):
                    latest_preview_png = sorted(png_cat.get("preview_existing", []), key=lambda p: p.stat().st_mtime, reverse=True)[0]
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            lines.append("")
            lines.append("Menedżer plików wynikowych")
            lines.append("--------------------------------")
            lines.append(f"Output: {out_dir}")
            lines.append(f"Najnowszy STL: {latest_stl.name if latest_stl else 'brak'}")
            lines.append(f"Najnowszy PNG galerii: {latest_gallery_png.name if latest_gallery_png else 'brak'}")
            lines.append(f"Najnowszy PNG podglądu: {latest_preview_png.name if latest_preview_png else 'brak'}")
            lines.append(f"Najnowszy PNG dowolny: {latest_png.name if latest_png else 'brak'}")
            lines.append(f"Galeria HTML: {'jest' if html_path.exists() else 'brak'} — {html_path.name}")
            lines.append(f"Log PNG: {'jest' if view_log.exists() else 'brak'} — {view_log.name}")
            lines.append(f"Log STL: {'jest' if stl_log.exists() else 'brak'} — {stl_log.name}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX230: szybka diagnostyka aktualnego projektu JSON razem z eksportem.
        try:
            lines.append("")
            lines.append(self.get_project_diagnostics_text())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        exe = self.load_openscad_exe_path()
        lines.append("OpenSCAD EXE:")
        if exe:
            exe_path = Path(exe)
            lines.append(f"  {exe_path}")
            lines.append(f"  status: {'OK - plik istnieje' if exe_path.exists() else 'BŁĄD - plik nie istnieje'}")
        else:
            fallback_exe = Path(r"C:\Program Files\OpenSCAD\openscad.exe")
            lines.append("  nie wykryto — BAT użyje domyślnej ścieżki")
            lines.append(f"  domyślnie: {fallback_exe}")
            lines.append(f"  status domyślnej: {'OK - plik istnieje' if fallback_exe.exists() else 'BŁĄD - plik nie istnieje'}")

        render = self.get_openscad_render_settings()
        lines.append("OpenSCAD PNG:")
        lines.append(f"  rozmiar: {render['img_w']} x {render['img_h']} px, kamera: {render['camera_distance']}")

        # FIX236C: pokaż PNG w osobnych grupach, żeby preview nie mieszał się z galerią.
        try:
            viewset_existing = sorted(png_cat.get("viewset_existing", []), key=lambda p: p.stat().st_mtime, reverse=True)
            preview_existing = sorted(png_cat.get("preview_existing", []), key=lambda p: p.stat().st_mtime, reverse=True)
            other_png = sorted(png_cat.get("other_png", []), key=lambda p: p.stat().st_mtime, reverse=True)
            if viewset_existing:
                lines.append("")
                lines.append("Najnowsze PNG galerii 6 widoków:")
                for p in viewset_existing[:8]:
                    lines.append(f"  - {fmt_file(p)}")
            if preview_existing:
                lines.append("")
                lines.append("PNG podglądu OpenSCAD:")
                for p in preview_existing[:4]:
                    lines.append(f"  - {fmt_file(p)}")
            if other_png:
                lines.append("")
                lines.append("Inne PNG w output:")
                for p in other_png[:6]:
                    lines.append(f"  - {fmt_file(p)}")
        except Exception:
            if png_files:
                lines.append("")
                lines.append("Najnowsze PNG:")
                for p in png_files[:8]:
                    lines.append(f"  - {fmt_file(p)}")

        if stl_files:
            lines.append("")
            lines.append("Najnowsze STL:")
            for p in stl_files[:8]:
                lines.append(f"  - {fmt_file(p)}")

        return "\n".join(lines)

    def refresh_export_diagnostics(self):
        """FIX231: odświeża pole diagnostyczne eksportu."""
        try:
            text = self.get_export_diagnostics_text()
            widget = getattr(self, "export_diagnostics_text", None)
            if widget is not None:
                try:
                    widget.configure(state="normal")
                    widget.delete("1.0", "end")
                    widget.insert("1.0", text)
                    widget.configure(state="disabled")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.update_top_status_bar()
            try:
                self.refresh_openscad_runtime_status(show_popup=False)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.refresh_export_ready_table()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if hasattr(self, "write_log"):
                self.write_log("FIX236C: odświeżono diagnostykę eksportu.")
        except Exception as e:
            try:
                self.log_exception("refresh_export_diagnostics", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                messagebox.showerror("Błąd diagnostyki eksportu", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def copy_export_diagnostics_to_clipboard(self):
        """FIX231: kopiuje diagnostykę eksportu do schowka."""
        try:
            data = self.get_export_diagnostics_text()
            self.clipboard_clear()
            self.clipboard_append(data)
            if hasattr(self, "write_log"):
                self.write_log("FIX236C: skopiowano diagnostykę eksportu do schowka.")
        except Exception as e:
            try:
                self.log_exception("copy_export_diagnostics_to_clipboard", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                messagebox.showerror("Błąd kopiowania diagnostyki", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_project_diagnostics_text(self):
        """FIX230: diagnostyka zapisu/wczytywania projektu JSON."""
        lines = []
        try:
            io_fs.ensure_directory(self.PROJECTS_DIR, parents=True, exist_ok=True)
            io_fs.ensure_directory(self.PROJECT_BACKUPS_DIR, parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        lines.append("Diag. JSON")
        lines.append("--------------------------------")
        lines.append(f"Aktualny projekt: {Path(self.current_project_path).name if getattr(self, 'current_project_path', None) else 'brak — użyj Zapisz jako'}")
        lines.append(f"Folder projektów: {self.PROJECTS_DIR}")
        lines.append(f"Folder kopii: {self.PROJECT_BACKUPS_DIR}")

        try:
            project_files = sorted([p for p in self.PROJECTS_DIR.glob("*.json") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            project_files = []
        try:
            backup_files = sorted([p for p in self.PROJECT_BACKUPS_DIR.glob("*.json") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            backup_files = []

        lines.append(f"Pliki projektu w folderze: {len(project_files)}")
        if project_files:
            lines.append(f"  najnowszy: {project_files[0].name} ({project_files[0].stat().st_size / 1024:.1f} kB)")
        lines.append(f"Kopie zapasowe: {len(backup_files)}")
        if backup_files:
            lines.append(f"  najnowsza: {backup_files[0].name} ({backup_files[0].stat().st_size / 1024:.1f} kB)")

        current_path = getattr(self, "current_project_path", None)
        if current_path:
            info = self.get_project_json_info(current_path)
            lines.append("Aktualny plik JSON:")
            lines.append(f"  istnieje: {'TAK' if info['exists'] else 'NIE'}")
            lines.append(f"  poprawny JSON: {'TAK' if info['valid_json'] else 'NIE'}")
            if info["exists"]:
                lines.append(f"  rozmiar: {info['size'] / 1024:.1f} kB")
            if info["title"]:
                lines.append(f"  tytuł: {info['title']}")
            if info["app_version"]:
                lines.append(f"  wersja zapisu: {info['app_version']}")
            lines.append(f"  otwory: {info['holes']}, napisy: {info['texts']}")
            if info["error"]:
                lines.append(f"  błąd odczytu: {info['error']}")

        try:
            recent_existing = [p for p in getattr(self, "recent_projects", []) if Path(p).exists()]
            lines.append(f"Ostatnie: {len(getattr(self, 'recent_projects', []))} wpisów, istnieje: {len(recent_existing)}")
            if recent_existing:
                lines.append(f"  pierwszy: {Path(recent_existing[0]).name}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            params = self.get_clean_project_params()
            lines.append("Stan roboczy w pamięci:")
            lines.append(f"  tytuł: {params.get('project_title', '')}")
            lines.append(f"  typ: {params.get('_type', '')}")
            lines.append(f"  wersja po następnym zapisie: {params.get('_app_version_label', self.APP_VERSION_LABEL)}")
            lines.append(f"  otwory: {len(params.get('holes', [])) if isinstance(params.get('holes', []), list) else 0}")
            texts = params.get('text_items', params.get('texts', []))
            lines.append(f"  napisy: {len(texts) if isinstance(texts, list) else 0}")
        except Exception as e:
            lines.append(f"Stan roboczy w pamięci: błąd diagnostyki — {e}")

        lines.append("Bezpieczeństwo zapisu: kopie zapasowe projektów są tworzone w projekty/backups przed zapisem, kreatorem i przeliczeniem offsetu.")
        return "\n".join(lines)

    def show_project_diagnostics(self):
        """FIX239N: diagnostyka projektu w przewijanym oknie zamiast długiego messageboxa."""
        try:
            text = self.get_project_diagnostics_text()
            try:
                self.clipboard_clear()
                self.clipboard_append(text)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            win = tk.Toplevel(self)
            win.title("Diag.")
            win.transient(self)
            win.geometry("760x520")
            win.minsize(520, 360)
            win.columnconfigure(0, weight=1)
            win.rowconfigure(0, weight=1)

            frame = ttk.Frame(win, padding=8)
            frame.grid(row=0, column=0, sticky="nsew")
            frame.columnconfigure(0, weight=1)
            frame.rowconfigure(0, weight=1)

            txt = tk.Text(frame, wrap="word", height=24, width=90)
            yscroll = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
            txt.configure(yscrollcommand=yscroll.set)
            txt.grid(row=0, column=0, sticky="nsew")
            yscroll.grid(row=0, column=1, sticky="ns")
            txt.insert("1.0", text + "\n\nSkopiowano diagnostykę do schowka.")
            txt.configure(state="disabled")
            try:
                txt.bind("<MouseWheel>", lambda event: txt.yview_scroll(int(-1 * (event.delta / 120)), "units"))
                txt.bind("<Button-4>", lambda event: txt.yview_scroll(-3, "units"))
                txt.bind("<Button-5>", lambda event: txt.yview_scroll(3, "units"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            btns = ttk.Frame(frame)
            btns.grid(row=1, column=0, columnspan=2, sticky="e", pady=(8, 0))
            def _copy_diag():
                try:
                    self.clipboard_clear()
                    self.clipboard_append(text)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            ttk.Button(btns, text="Kopiuj", width=10, command=_copy_diag).pack(side="left", padx=3)
            ttk.Button(btns, text="Zamknij", width=10, command=win.destroy).pack(side="left", padx=3)

            try:
                self.write_log("FIX239N: pokazano diagnostykę projektu JSON w przewijanym oknie.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("show_project_diagnostics", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                messagebox.showerror("Diag.", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def build_project_last_operation_change_lines(self):
        """FIX253G: raport przed/po dla ostatniej operacji z historii Cofnij."""
        try:
            stack = getattr(self, "undo_stack", []) or []
            if not stack:
                return ["[OSTATNIA OPERACJA — PRZED / PO]", "Brak ostatniej operacji w historii Cofnij."]
            item = stack[-1]
            label = str(item.get("label", "zmiana"))
            before = item.get("snapshot")
            after = self.make_project_snapshot()
            return self.build_project_changes_report_lines(
                before,
                after,
                title="[OSTATNIA OPERACJA — PRZED / PO]",
                subtitle=f"Operacja: {label}"
            )
        except Exception as e:
            return ["[OSTATNIA OPERACJA — PRZED / PO]", "Nie udało się odczytać zmian: " + str(e)]

    def build_project_since_save_change_lines(self):
        """FIX253G: raport zmian od ostatniego zapisu/otwarcia projektu."""
        try:
            before = getattr(self, "_last_saved_project_snapshot", None)
            if not isinstance(before, dict):
                return ["[ZMIANY OD OSTATNIEGO ZAPISU/OTWARCIA]", "Brak zapamiętanego punktu zapisu/otwarcia."]
            after = self.make_project_snapshot()
            return self.build_project_changes_report_lines(
                before,
                after,
                title="[ZMIANY OD OSTATNIEGO ZAPISU/OTWARCIA]",
                subtitle="Porównanie: stan z ostatniego zapisu/otwarcia → stan aktualny."
            )
        except Exception as e:
            return ["[ZMIANY OD OSTATNIEGO ZAPISU/OTWARCIA]", "Nie udało się odczytać zmian: " + str(e)]

