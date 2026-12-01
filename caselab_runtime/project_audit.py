
"""Kontroler audytu projektu CaseLab 3D.

FIX278W1190: wydziela kontrole projektu, raporty audytu i okno wyników
z głównej klasy aplikacji. Publiczne metody CaseLabApp pozostają delegatami.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
from caselab_core.version_info import APP_VERSION_LABEL
from caselab_runtime.geometry_utils import rect_from_center
from caselab_runtime.format_utils import format_number_compact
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
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.print_package import PrintExportCancelled
from caselab_core.lazy_preset_library import LazyPresetLibrary, CombinedPresetView
from caselab_core.mesh_diagnostics import MeshDiagnosticsAnalyzer, assess_mesh, cluster_problem_points, problem_region
from caselab_core.print_validation_certificate import build_validation_certificate
from caselab_core.compound_preset_tools import vertical_corner_wrap_conflict_report
from caselab_core.stl_provenance import sha256_file, geometry_sha256, compare_package_stls
from caselab_core.project_feature_locator import annotate_problems
from caselab_core.preset_plugin_manager import PresetPluginManager
from caselab_core import (
    ProjectCoreFacade, HoleController, PreviewScheduler, ScadService, ScadGenerationContext,
    ProjectValidationService, AssemblyValidationService, GeometryValidationService,
    ValidationReport, ValidationIssue, ProjectController, EventBus, SharedCoreAPI,
    CommandDispatcher, CommandResult, PreviewCache,
    AsyncExporter, AsyncExportJob, AsyncExportResult,
)
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    PROJECTS_DIR,
    technical_log,
) = app_symbols(
    __name__,
    "PROJECTS_DIR",
    "technical_log",
)
ResponsiveLayoutManager = _runtime_ui_symbol("caselab_ui.responsive_layout", "ResponsiveLayoutManager")
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
normalize_geometry = _runtime_ui_symbol("caselab_ui.window_geometry", "normalize_geometry")
parse_geometry = _runtime_ui_symbol("caselab_ui.window_geometry", "parse_geometry")
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
normalize_workspace_snapshot = _runtime_ui_symbol("caselab_ui.workspace_snapshot", "normalize_workspace_snapshot")
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
build_mega_tools_menu = _runtime_ui_symbol("caselab_ui", "build_mega_tools_menu")
show_preview_scheduler_diagnostics = _runtime_ui_symbol("caselab_ui", "show_preview_scheduler_diagnostics")
show_validation_services_center = _runtime_ui_symbol("caselab_ui", "show_validation_services_center")
show_event_bus_diagnostics = _runtime_ui_symbol("caselab_ui", "show_event_bus_diagnostics")
show_command_diagnostics = _runtime_ui_symbol("caselab_ui", "show_command_diagnostics")
show_transaction_diagnostics = _runtime_ui_symbol("caselab_ui", "show_transaction_diagnostics")
LazyTabRegistry = _runtime_ui_symbol("caselab_ui", "LazyTabRegistry")
ProjectEventBridge = _runtime_ui_symbol("caselab_ui", "ProjectEventBridge")
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
ThemeManager = _runtime_ui_symbol("caselab_ui.theme_manager", "ThemeManager")
THEMES = _runtime_ui_symbol("caselab_ui.theme_manager", "THEMES")

class ProjectAuditController:
    """Wykonuje audyt projektu bez zmiany publicznego API aplikacji."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def count_items_by_wall_for_audit(self, items):
            """FIX247A: zlicza elementy po ścianach do audytu projektu."""
            try:
                counts = {}
                for item in items or []:
                    wall = self.normalize_text_wall_name(item.get("wall", ""))
                    if not wall:
                        wall = "?"
                    counts[wall] = counts.get(wall, 0) + 1
                if not counts:
                    return "brak"
                return ", ".join(f"{wall}:{count}" for wall, count in sorted(counts.items()))
            except Exception:
                return "brak"

    def get_enabled_panel_sides_for_audit(self):
            """FIX247A: zwraca informację o włączonych panelach front/back."""
            enabled = []
            try:
                for side in ["front", "back"]:
                    var = getattr(self, f"{side}_panel_enabled_var", None)
                    if var is not None and bool(var.get()):
                        enabled.append(side)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return ", ".join(enabled) if enabled else "brak"

    def tight_case_audit_enabled(self):
            """Czy audyt ma oceniać projekt jako świadomie bardzo ciasną obudowę."""
            try:
                var = getattr(self, "tight_case_audit_var", None)
                return bool(var.get()) if var is not None else False
            except Exception:
                return False

    def run_project_audit_export_checks(self):
            """FIX247C: dodatkowe kontrole audytu — gotowość do eksportu SCAD/STL/PNG."""
            warnings = 0
            try:
                # Nazwa bazowa eksportu
                try:
                    base_name = self.get_base_filename()
                except Exception:
                    base_name = ""
                if not base_name:
                    self.write_log("UWAGA audyt eksportu: pusta nazwa bazowa eksportu.")
                    warnings += 1
                else:
                    try:
                        raw_name = self.file_name_entry.get().strip() if hasattr(self, "file_name_entry") else base_name
                        if raw_name != base_name:
                            self.write_log(f"Audyt eksportu: nazwa zostanie oczyszczona do: {base_name}")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                # Folder wyjściowy
                try:
                    out_dir_raw = self.output_dir_var.get().strip() if hasattr(self, "output_dir_var") else str(self.get_output_dir())
                    out_dir = Path(out_dir_raw)
                    if not out_dir.exists():
                        self.write_log(f"UWAGA audyt eksportu: folder wyjściowy nie istnieje: {out_dir}")
                        warnings += 1
                    elif not out_dir.is_dir():
                        self.write_log(f"UWAGA audyt eksportu: ścieżka wyjściowa nie jest folderem: {out_dir}")
                        warnings += 1
                    else:
                        try:
                            test_file = out_dir / ".__caselab_write_test.tmp"
                            io_fs.save_text(test_file, 'test', encoding='utf-8')
                            io_fs.remove_path(test_file, missing_ok=True)
                        except Exception:
                            self.write_log(f"UWAGA audyt eksportu: brak pewnego prawa zapisu do folderu: {out_dir}")
                            warnings += 1
                except Exception as e:
                    self.write_log(f"UWAGA audyt eksportu: nie udało się sprawdzić folderu wyjściowego: {e}")
                    warnings += 1

                # OpenSCAD — potrzebny do STL/PNG, nie do samego SCAD.
                try:
                    # FIX253X: zanim zgłosimy brak, spróbuj wykryć automatycznie.
                    try:
                        self.ensure_openscad_path_var(silent=True, save=True)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    scad_path_raw = self.openscad_path_var.get().strip() if hasattr(self, "openscad_path_var") else ""
                    if not scad_path_raw:
                        self.write_log("UWAGA audyt eksportu: brak ścieżki OpenSCAD.exe — SCAD można zapisać, ale STL/PNG mogą nie działać automatycznie.")
                        try:
                            self._audit_openscad_missing_warned = True
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                        warnings += 1
                    else:
                        scad_path = Path(scad_path_raw)
                        if not scad_path.exists():
                            self.write_log(f"UWAGA audyt eksportu: OpenSCAD nie istnieje pod ścieżką: {scad_path}")
                            try:
                                self._audit_openscad_missing_warned = True
                            except Exception:
                                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                            warnings += 1
                        elif scad_path.is_dir():
                            self.write_log(f"UWAGA audyt eksportu: ścieżka OpenSCAD wskazuje folder, nie plik: {scad_path}")
                            try:
                                self._audit_openscad_missing_warned = True
                            except Exception:
                                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                            warnings += 1
                        elif scad_path.suffix.lower() not in [".exe", ".bat", ".cmd", ""]:
                            self.write_log(f"UWAGA audyt eksportu: nietypowe rozszerzenie pliku OpenSCAD: {scad_path.name}")
                            warnings += 1
                except Exception as e:
                    self.write_log(f"UWAGA audyt eksportu: nie udało się sprawdzić OpenSCAD: {e}")
                    warnings += 1

                # Tryb eksportu
                try:
                    mode = self.export_mode.get().strip() if hasattr(self, "export_mode") else "assembly"
                    allowed_modes = ["assembly", "body", "lid", "half_lower", "half_upper", "panel_front", "panel_back", "display_clamp", "tilting_display_panel", "tilting_display_retainer", "tilting_display_base", "tilting_display_pin", "tilting_display_set", "tilting_display_section", "tilting_display_calibration_test", "tilting_display_exploded", "battery_cover", "lightpipe", "lightpipe_clear", "lightpipe_holder", "lightpipe_pair", "test_front", "test_back", "test_left", "test_right", "test_bottom", "test_lid"]
                    if mode not in allowed_modes:
                        self.write_log(f"UWAGA audyt eksportu: nietypowy tryb eksportu: {mode}")
                        warnings += 1
                    if mode in ["panel_front", "panel_back"]:
                        side = "front" if mode == "panel_front" else "back"
                        var = getattr(self, f"{side}_panel_enabled_var", None)
                        if var is not None and not bool(var.get()):
                            self.write_log(f"UWAGA audyt eksportu: tryb {mode}, ale panel {side} jest wyłączony.")
                            warnings += 1
                    if mode == "display_clamp":
                        var = getattr(self, "lid_display_clamp_enabled_var", None)
                        if var is not None and not bool(var.get()):
                            self.write_log("UWAGA audyt eksportu: tryb display_clamp, ale docisk wyświetlacza może być wyłączony.")
                            warnings += 1
                    if mode == "battery_cover":
                        if self.get_entry_float("battery_lipo_hatch_enabled", 0) <= 0:
                            self.write_log("UWAGA audyt eksportu: tryb battery_cover, ale klapka dolna LiPo jest wyłączona.")
                            warnings += 1
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                # PNG
                try:
                    quality = self.png_preview_quality_var.get().strip() if hasattr(self, "png_preview_quality_var") else ""
                    if "bardzo wysoka" in quality.lower():
                        self.write_log("Audyt eksportu: PNG bardzo wysokiej jakości może długo generować się w OpenSCAD.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_export_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_range_checks(self):
            """FIX247B: dodatkowe kontrole audytu — zakresy, wymiary i proste ryzyka."""
            warnings = 0
            try:
                case_w = self.get_entry_float("case_w", 0)
                case_l = self.get_entry_float("case_l", 0)
                case_h = self.get_entry_float("case_h", 0)
                wall_front = self.get_entry_float("wall_front", 0)
                wall_back = self.get_entry_float("wall_back", 0)
                wall_left = self.get_entry_float("wall_left", 0)
                wall_right = self.get_entry_float("wall_right", 0)
                bottom = self.get_entry_float("bottom", 0)

                if case_w <= 0 or case_l <= 0 or case_h <= 0:
                    self.write_log(f"UWAGA audyt: niepoprawne wymiary obudowy case_w={case_w:g}, case_l={case_l:g}, case_h={case_h:g}.")
                    warnings += 1
                if min(wall_front, wall_back, wall_left, wall_right, bottom) <= 0:
                    self.write_log("UWAGA audyt: jedna z grubości ścian/dna jest <= 0.")
                    warnings += 1
                if case_w > 0 and wall_left + wall_right >= case_w:
                    self.write_log("UWAGA audyt: suma grubości ścian lewa+prawa jest większa lub równa szerokości obudowy.")
                    warnings += 1
                if case_l > 0 and wall_front + wall_back >= case_l:
                    self.write_log("UWAGA audyt: suma grubości ścian front+back jest większa lub równa długości obudowy.")
                    warnings += 1
                if case_h > 0 and bottom >= case_h:
                    self.write_log("UWAGA audyt: dno jest grubsze lub równe wysokości body.")
                    warnings += 1

                try:
                    if hasattr(self, "shell_construction_mode") and self.is_two_halves_mode():
                        split_z = self.get_entry_float("shell_split_z", case_h / 2 if case_h else 0)
                        upper_top = self.get_entry_float("shell_upper_top_th", 2.4)
                        if split_z <= bottom + 0.4:
                            self.write_log("UWAGA audyt 2 połówek: poziom podziału jest zbyt nisko względem dna.")
                            warnings += 1
                        if split_z >= case_h - upper_top - 0.4:
                            self.write_log("UWAGA audyt 2 połówek: za mało miejsca na górną skorupę i jej dach.")
                            warnings += 1
                        if upper_top < 1.2:
                            self.write_log("UWAGA audyt 2 połówek: dach górnej połówki jest cieńszy niż 1.2 mm.")
                            warnings += 1
                        self.write_log(f"Audyt 2 połówek: dół={split_z:g} mm, góra={case_h-split_z:g} mm, suma={case_h:g} mm, dach={upper_top:g} mm.")
                except Exception as e:
                    self.write_log(f"UWAGA audyt 2 połówek: nie udało się sprawdzić podziału: {e}")
                    warnings += 1

                holes = getattr(self, "holes", [])
                for i, hole in enumerate(holes, start=1):
                    name = hole.get("name", f"otwór {i}")
                    wall = self.normalize_text_wall_name(hole.get("wall", ""))
                    try:
                        x = float(hole.get("x", 0))
                        y = float(hole.get("y", 0))
                        z = float(hole.get("z", 0))
                        w = float(hole.get("w", 0))
                        h = float(hole.get("h", 0))
                        depth = float(hole.get("feature_depth", 0))
                    except Exception:
                        self.write_log(f"UWAGA audyt: otwór '{name}' ma niepoprawne wartości liczbowe.")
                        warnings += 1
                        continue

                    if w <= 0 or h <= 0:
                        self.write_log(f"UWAGA audyt: otwór '{name}' ma zerową/ujemną szerokość lub wysokość.")
                        warnings += 1
                    if depth < 0:
                        self.write_log(f"UWAGA audyt: otwór '{name}' ma ujemną głębokość/wysokość.")
                        warnings += 1
                    if wall in ["front", "back", "left", "right", "panel_front", "panel_back"] and case_h > 0 and (z < 0 or z > case_h):
                        self.write_log(f"UWAGA audyt: otwór '{name}' ma Z={z:g} poza wysokością body 0..{case_h:g}.")
                        warnings += 1
                    if wall in ["front", "back", "panel_front", "panel_back"] and case_w > 0 and abs(x) + w / 2 > case_w / 2:
                        self.write_log(f"UWAGA audyt: otwór '{name}' może wychodzić poza szerokość ściany/panelu.")
                        warnings += 1
                    if wall in ["left", "right"] and case_l > 0 and abs(y) + w / 2 > case_l / 2:
                        self.write_log(f"UWAGA audyt: otwór '{name}' może wychodzić poza długość bocznej ściany.")
                        warnings += 1

                texts = getattr(self, "text_items", [])
                for i, item in enumerate(texts, start=1):
                    content = item.get("text", f"napis {i}")
                    wall = self.normalize_text_wall_name(item.get("wall", ""))
                    try:
                        x = float(item.get("x", 0))
                        y = float(item.get("y", 0))
                        z = float(item.get("z", 0))
                        size = float(item.get("size", 0))
                        depth = float(item.get("depth", 0))
                    except Exception:
                        self.write_log(f"UWAGA audyt: napis '{content}' ma niepoprawne wartości liczbowe.")
                        warnings += 1
                        continue

                    if size <= 0:
                        self.write_log(f"UWAGA audyt: napis '{content}' ma zerowy/ujemny rozmiar.")
                        warnings += 1
                    if depth < 0:
                        self.write_log(f"UWAGA audyt: napis '{content}' ma ujemną głębokość/wysokość.")
                        warnings += 1
                    if wall in ["front", "back", "left", "right", "panel_front", "panel_back"] and case_h > 0 and (z < 0 or z > case_h):
                        self.write_log(f"UWAGA audyt: napis '{content}' ma Z={z:g} poza wysokością body 0..{case_h:g}.")
                        warnings += 1
                    if wall in ["front", "back", "panel_front", "panel_back"] and case_w > 0 and abs(x) > case_w / 2:
                        self.write_log(f"UWAGA audyt: napis '{content}' ma X poza szerokością ściany/panelu.")
                        warnings += 1
                    if wall in ["left", "right"] and case_l > 0 and abs(y) > case_l / 2:
                        self.write_log(f"UWAGA audyt: napis '{content}' ma Y poza długością bocznej ściany.")
                        warnings += 1

                for side in ["front", "back"]:
                    try:
                        enabled_var = getattr(self, f"{side}_panel_enabled_var", None)
                        if enabled_var is not None and bool(enabled_var.get()):
                            pw = self.get_entry_float(f"{side}_panel_w", 0)
                            ph = self.get_entry_float(f"{side}_panel_h", 0)
                            pz = self.get_entry_float(f"{side}_panel_z", 0)
                            if pw <= 0 or ph <= 0:
                                self.write_log(f"UWAGA audyt: panel {side} ma zerowy/ujemny wymiar.")
                                warnings += 1
                            if case_w > 0 and pw > case_w:
                                self.write_log(f"UWAGA audyt: panel {side} jest szerszy niż obudowa.")
                                warnings += 1
                            if case_h > 0 and (pz < 0 or pz > case_h):
                                self.write_log(f"UWAGA audyt: panel {side} ma Z poza wysokością body.")
                                warnings += 1
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_range_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_panel_rail_pcb_checks(self):
            """FIX250S: audyt ryzyka kolizji PCB z ramką/szynami paneli FRONT/BACK.

            Audyt nie zmienia geometrii. Korzysta z obrysu PCB oraz parametrów
            kieszeni/szyn paneli wsuwanych, żeby wcześnie wykryć sytuacje typu:
            cienki panel BACK blisko płytki, USB-C przy krawędzi PCB albo szyny
            wchodzące w obszar płytki.
            """
            warnings = 0

            def _flag(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is None:
                        return bool(default)
                    return bool(var.get())
                except Exception:
                    return bool(default)

            def _mount(side):
                try:
                    var = getattr(self, f"{side}_panel_mount_mode", None)
                    if var is not None:
                        return str(var.get() or "")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return ""

            def _intervals_overlap(a1, a2, b1, b2, clearance=0.0):
                try:
                    return max(float(a1), float(b1)) <= min(float(a2), float(b2)) + float(clearance)
                except Exception:
                    return False


            def _check_box(side, part_name, x1, x2, y1, y2, pcb_x1, pcb_x2, pcb_y1, pcb_y2, clearance):
                nonlocal warnings
                if _intervals_overlap(x1, x2, pcb_x1, pcb_x2, clearance) and _intervals_overlap(y1, y2, pcb_y1, pcb_y2, clearance):
                    self.write_log(
                        "UWAGA audyt kolizji: PCB może nachodzić na "
                        f"{part_name} panelu {side.upper()} "
                        f"(X {format_number_compact(x1)}..{format_number_compact(x2)}, Y {format_number_compact(y1)}..{format_number_compact(y2)}). "
                        "Zwiększ luz PCB od panelu, przesuń PCB Y, zwęź/wyłącz szynę albo zwiększ szerokość kieszeni tak, żeby szyny poszły poza PCB."
                    )
                    warnings += 1

            try:
                pcb_enabled = _flag("pcb_board_enabled_var", False)
                if not pcb_enabled:
                    # Bez obrysu PCB nie ma czego porównać; to nie jest błąd projektu.
                    return 0

                case_l = self.get_entry_float("case_l", 0)
                wall_front = self.get_entry_float("wall_front", 0)
                wall_back = self.get_entry_float("wall_back", 0)
                panel_th = self.get_entry_float("panel_th", 1.2)
                panel_pocket_clearance = self.get_entry_float("panel_pocket_clearance", self.get_entry_float("panel_clearance", 0.25))

                pcb_x = self.get_entry_float("pcb_board_x", 0)
                pcb_y = self.get_entry_float("pcb_board_y", 0)
                pcb_w = self.get_entry_float("pcb_board_w", 0)
                pcb_l = self.get_entry_float("pcb_board_l", 0)
                pcb_z = self.get_entry_float("pcb_board_z", 0)
                pcb_th = self.get_entry_float("pcb_board_th", 1.6)

                if case_l <= 0 or pcb_w <= 0 or pcb_l <= 0:
                    return 0

                # Mały zapas technologiczny: przy druku realnie warto mieć ok. 0.5-1.0 mm.
                audit_clearance = 0.5
                pcb_x1 = pcb_x - pcb_w / 2
                pcb_x2 = pcb_x + pcb_w / 2
                pcb_y1 = pcb_y - pcb_l / 2
                pcb_y2 = pcb_y + pcb_l / 2

                self.write_log(
                    "Audyt kolizji PCB/panele: "
                    f"PCB X {format_number_compact(pcb_x1)}..{format_number_compact(pcb_x2)}, "
                    f"Y {format_number_compact(pcb_y1)}..{format_number_compact(pcb_y2)}, "
                    f"Z {format_number_compact(pcb_z)}..{format_number_compact(pcb_z + pcb_th + self.get_entry_float('pcb_components_top_h', 0))}; zapas kontrolny {format_number_compact(audit_clearance)} mm."
                )

                for side in ["front", "back"]:
                    enabled_var = getattr(self, f"{side}_panel_enabled_var", None)
                    if enabled_var is None or not bool(enabled_var.get()):
                        continue
                    if _mount(side) != "wsuwany od góry":
                        continue

                    direction = 1 if side == "front" else -1
                    wall_y = (-case_l / 2 + wall_front) if side == "front" else (case_l / 2 - wall_back)

                    pocket_x = self.get_entry_float(f"{side}_slide_pocket_x", self.get_entry_float(f"{side}_panel_x", 0))
                    pocket_w = self.get_entry_float(f"{side}_slide_pocket_w", self.get_entry_float(f"{side}_panel_w", 0))
                    pocket_h = self.get_entry_float(f"{side}_slide_pocket_h", self.get_entry_float(f"{side}_panel_h", 0))
                    pocket_z = self.get_entry_float(f"{side}_slide_pocket_z", 0)
                    left_on = _flag(f"{side}_slide_left_rail_var", True)
                    right_on = _flag(f"{side}_slide_right_rail_var", True)
                    left_w = self.get_entry_float(f"{side}_slide_left_rail_w", self.get_entry_float(f"{side}_slide_rail_w", 0))
                    right_w = self.get_entry_float(f"{side}_slide_right_rail_w", self.get_entry_float(f"{side}_slide_rail_w", 0))
                    left_d = self.get_entry_float(f"{side}_slide_left_rail_d", self.get_entry_float(f"{side}_slide_rail_d", 0))
                    right_d = self.get_entry_float(f"{side}_slide_right_rail_d", self.get_entry_float(f"{side}_slide_rail_d", 0))
                    stop_on = _flag(f"{side}_slide_bottom_stop_var", True)
                    stop_x = self.get_entry_float(f"{side}_slide_stop_x", pocket_x)
                    stop_w = self.get_entry_float(f"{side}_slide_stop_w", pocket_w)
                    stop_d = self.get_entry_float(f"{side}_slide_stop_d", max(left_d, right_d, 0))

                    if pocket_w <= 0:
                        continue

                    rail_specs = [
                        ("lewa szyna", -1, left_on, left_w, left_d),
                        ("prawa szyna", 1, right_on, right_w, right_d),
                    ]
                    for label, sx, on, rail_w, rail_d in rail_specs:
                        if not on or rail_w <= 0 or rail_d <= 0:
                            continue
                        pocket_depth = panel_th + 2 * panel_pocket_clearance + rail_d
                        pocket_side_wall = max(rail_d, 1.2)
                        pocket_slot_w = rail_w + 2 * panel_pocket_clearance
                        pocket_slot_x = pocket_x + sx * (pocket_w / 2 - rail_w / 2)
                        pocket_block_x = pocket_slot_x + sx * pocket_side_wall / 2
                        block_w = pocket_slot_w + pocket_side_wall
                        x1 = pocket_block_x - block_w / 2
                        x2 = pocket_block_x + block_w / 2
                        y1 = min(wall_y, wall_y + direction * pocket_depth)
                        y2 = max(wall_y, wall_y + direction * pocket_depth)
                        _check_box(side, label, x1, x2, y1, y2, pcb_x1, pcb_x2, pcb_y1, pcb_y2, audit_clearance)

                    # Wewnętrzna belka/ogranicznik między szynami. W top-view potrafi wejść w krawędź PCB.
                    max_rail_d = max(left_d if left_on else 0, right_d if right_on else 0)
                    if max_rail_d > 0:
                        inner_y = wall_y + direction * (panel_th + 2 * panel_pocket_clearance + max_rail_d / 2)
                        y1 = inner_y - max_rail_d / 2
                        y2 = inner_y + max_rail_d / 2
                        _check_box(
                            side,
                            "wewnętrzna belka szyn",
                            pocket_x - pocket_w / 2,
                            pocket_x + pocket_w / 2,
                            y1,
                            y2,
                            pcb_x1,
                            pcb_x2,
                            pcb_y1,
                            pcb_y2,
                            audit_clearance,
                        )

                    if stop_on and stop_w > 0 and stop_d > 0:
                        y1 = min(wall_y, wall_y + direction * stop_d)
                        y2 = max(wall_y, wall_y + direction * stop_d)
                        _check_box(
                            side,
                            "dolna poprzeczka STOP",
                            stop_x - stop_w / 2,
                            stop_x + stop_w / 2,
                            y1,
                            y2,
                            pcb_x1,
                            pcb_x2,
                            pcb_y1,
                            pcb_y2,
                            audit_clearance,
                        )

                    # Dodatkowa informacja o odległości krawędzi PCB od strefy ramki po osi Y.
                    max_depth = panel_th + 2 * panel_pocket_clearance + max(left_d if left_on else 0, right_d if right_on else 0, stop_d if stop_on else 0)
                    if side == "back":
                        rail_inner_edge = wall_y - max_depth
                        clear_y = rail_inner_edge - pcb_y2
                    else:
                        rail_inner_edge = wall_y + max_depth
                        clear_y = pcb_y1 - rail_inner_edge
                    if clear_y < audit_clearance:
                        self.write_log(
                            f"UWAGA audyt kolizji: odległość PCB od strefy ramki/szyn {side.upper()} po osi Y wynosi około {format_number_compact(clear_y)} mm. "
                            f"Zalecane minimum: {format_number_compact(audit_clearance)} mm."
                        )
                        warnings += 1

            except Exception as e:
                try:
                    self.log_exception("run_project_audit_panel_rail_pcb_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_lipo_pocket_checks(self):
            """FIX259I: audyt wnęki LiPo, PCB, klapki i słupków/śrub.

            Sprawdza:
            - czy pakiet LiPo mieści się w świetle między słupkami śrub klapki,
            - czy wnęka mieści się w obrysie wewnętrznym body,
            - czy sufit wnęki nie wchodzi w PCB,
            - czy wnęka nie koliduje z głównymi słupkami PCB/body.
            """
            warnings = 0


            def _flag(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is None:
                        return bool(default)
                    return bool(var.get())
                except Exception:
                    return bool(default)


            def _rects_overlap(a, b, margin=0.0):
                ax1, ay1, ax2, ay2 = a
                bx1, by1, bx2, by2 = b
                return not (ax2 < bx1 - margin or ax1 > bx2 + margin or ay2 < by1 - margin or ay1 > by2 + margin)

            def _circle_rect_overlap(cx, cy, r, rect):
                x1, y1, x2, y2 = rect
                nx = min(max(cx, x1), x2)
                ny = min(max(cy, y1), y2)
                return (cx - nx) ** 2 + (cy - ny) ** 2 <= r ** 2

            try:
                if self.get_entry_float("battery_lipo_enabled", 0) <= 0:
                    return 0

                bx = self.get_entry_float("battery_lipo_x", 0)
                by = self.get_entry_float("battery_lipo_y", 0)
                bat_w = self.get_entry_float("battery_lipo_w", 0)
                bat_l = self.get_entry_float("battery_lipo_l", 0)
                bat_h = self.get_entry_float("battery_lipo_h", 0)
                pocket_on = self.get_entry_float("battery_lipo_pocket_enabled", 0) > 0
                hatch_on = self.get_entry_float("battery_lipo_hatch_enabled", 0) > 0
                hatch_screws = self.get_entry_float("battery_lipo_hatch_screw_enabled", 0) > 0

                if not pocket_on and not hatch_on:
                    return 0

                case_w = self.get_entry_float("case_w", 0)
                case_l = self.get_entry_float("case_l", 0)
                bottom = self.get_entry_float("bottom", 0)
                wall_left = self.get_entry_float("wall_left", self.get_entry_float("wall", 2))
                wall_right = self.get_entry_float("wall_right", self.get_entry_float("wall", 2))
                wall_front = self.get_entry_float("wall_front", self.get_entry_float("wall", 2))
                wall_back = self.get_entry_float("wall_back", self.get_entry_float("wall", 2))

                pocket_wall = max(self.get_entry_float("battery_lipo_pocket_wall", 3.0), 3.0 if pocket_on else 0)
                pocket_gap = self.get_entry_float("battery_lipo_pocket_gap", 0.6)
                pocket_h_user = self.get_entry_float("battery_lipo_pocket_h", 8.0)
                hatch_margin = self.get_entry_float("battery_lipo_hatch_margin", 3.0)
                cover_th = self.get_entry_float("battery_lipo_hatch_cover_th", 1.2)
                screw_d = self.get_entry_float("battery_lipo_hatch_screw_d", 2.2)

                inner_w = bat_w + 2 * pocket_gap
                inner_l = bat_l + 2 * pocket_gap
                outer_w = inner_w + 2 * pocket_wall
                outer_l = inner_l + 2 * pocket_wall
                pocket_rect = rect_from_center(bx, by, outer_w, outer_l)
                bat_rect = rect_from_center(bx, by, bat_w, bat_l)

                self.write_log(
                    "Audyt wnęki LiPo: "
                    f"bateria={format_number_compact(bat_w)}x{format_number_compact(bat_l)}x{format_number_compact(bat_h)} mm, "
                    f"wnęka wew.={format_number_compact(inner_w)}x{format_number_compact(inner_l)} mm, "
                    f"zew.={format_number_compact(outer_w)}x{format_number_compact(outer_l)} mm, "
                    f"ścianka={format_number_compact(pocket_wall)} mm, luz={format_number_compact(pocket_gap)} mm."
                )

                # 1) Czy wnęka mieści się w body.
                body_inner = (
                    -case_w / 2.0 + wall_left,
                    -case_l / 2.0 + wall_front,
                    case_w / 2.0 - wall_right,
                    case_l / 2.0 - wall_back,
                )
                px1, py1, px2, py2 = pocket_rect
                ix1, iy1, ix2, iy2 = body_inner
                if px1 < ix1 or px2 > ix2 or py1 < iy1 or py2 > iy2:
                    self.write_log(
                        "UWAGA audyt wnęki LiPo: zewnętrzny obrys wnęki wychodzi poza wewnętrzny obrys body. "
                        f"Wnęka X={format_number_compact(px1)}..{format_number_compact(px2)}, Y={format_number_compact(py1)}..{format_number_compact(py2)}; "
                        f"body wew. X={format_number_compact(ix1)}..{format_number_compact(ix2)}, Y={format_number_compact(iy1)}..{format_number_compact(iy2)}. "
                        "Zmniejsz baterię/wnękę, przesuń LiPo albo zwiększ obudowę."
                    )
                    warnings += 1
                else:
                    clear_l = px1 - ix1
                    clear_r = ix2 - px2
                    clear_f = py1 - iy1
                    clear_b = iy2 - py2
                    self.write_log(
                        "Audyt wnęki LiPo/body: wnęka mieści się w body. "
                        f"Luz do ścian: LEFT={format_number_compact(clear_l)}, RIGHT={format_number_compact(clear_r)}, FRONT={format_number_compact(clear_f)}, BACK={format_number_compact(clear_b)} mm."
                    )

                # 2) PCB względem sufitu wnęki.
                if _flag("pcb_board_enabled_var", False):
                    pcb_z = self.get_entry_float("pcb_board_z", 0)
                    pcb_w = self.get_entry_float("pcb_board_w", 0)
                    pcb_l = self.get_entry_float("pcb_board_l", 0)
                    pcb_x = self.get_entry_float("pcb_board_x", 0)
                    pcb_y = self.get_entry_float("pcb_board_y", 0)
                    pcb_rect = rect_from_center(pcb_x, pcb_y, pcb_w, pcb_l)

                    roof_th = min(max(0.8, pocket_wall * 0.65), 1.4)
                    battery_space_h = max(bat_h + pocket_gap, 1.0)
                    pocket_total_h = max(min(pocket_h_user, battery_space_h + roof_th + 0.6), battery_space_h + roof_th)
                    pocket_top_above_inner_floor = pocket_total_h - bottom
                    z_clear_to_pcb = pcb_z - pocket_top_above_inner_floor

                    if _rects_overlap(pocket_rect, pcb_rect, margin=0):
                        self.write_log(
                            "Audyt wnęki LiPo/PCB: rzut XY wnęki pokrywa się z PCB; "
                            f"góra wnęki jest na ok. {format_number_compact(pocket_top_above_inner_floor)} mm nad dnem wewnętrznym, "
                            f"PCB Z={format_number_compact(pcb_z)} mm, luz Z={format_number_compact(z_clear_to_pcb)} mm."
                        )
                        if z_clear_to_pcb < 0.4:
                            self.write_log(
                                "UWAGA audyt wnęki LiPo/PCB: sufit wnęki jest za blisko PCB albo wchodzi w PCB. "
                                "Podnieś PCB/słupki, zmniejsz wysokość wnęki albo zmniejsz grubość/pozycję komory."
                            )
                            warnings += 1
                    else:
                        self.write_log("Audyt wnęki LiPo/PCB: rzut XY wnęki nie nachodzi na PCB.")

                # 3) Czy klapka, jej gniazdo i śruby mieszczą się w body.
                if hatch_on and hatch_screws:
                    cut_l = bat_l + 2 * hatch_margin
                    cut_w = bat_w + 2 * hatch_margin
                    screw_flange = max(screw_d * 2.8, 6.0)
                    side_flange = max(screw_d * 1.4, 3.0)
                    boss_d = max(screw_d + 3.0, 5.0)
                    cover_th_eff = min(max(cover_th, 0.6), max(bottom - 0.35, 0.6))
                    boss_h_nominal = max(min(bottom + 2.0, pocket_h_user), cover_th_eff + 1.6)
                    boss_h = max(boss_h_nominal - cover_th_eff, 1.2)
                    screw_y = cut_l / 2.0 + screw_flange / 2.0
                    cover_w = cut_w + 2.0 * side_flange
                    cover_l = cut_l + 2.0 * screw_flange
                    lip_gap = max(self.get_entry_float("battery_lipo_hatch_lip_gap", 0.25), 0.0)
                    lip_base_w = inner_w if pocket_on else cut_w
                    lip_base_l = inner_l if pocket_on else cut_l
                    lip_w = max(lip_base_w - 2.0 * lip_gap, 1.0)
                    lip_l = max(lip_base_l - 2.0 * lip_gap, 1.0)

                    self.write_log(
                        "Audyt LiPo/śruby klapki: "
                        f"otwór bottom={format_number_compact(cut_w)}x{format_number_compact(cut_l)} mm, "
                        f"klapka={format_number_compact(cover_w)}x{format_number_compact(cover_l)} mm, "
                        f"język środkowy={format_number_compact(lip_w)}x{format_number_compact(lip_l)} mm, "
                        f"gniazdo pod klapkę={format_number_compact(cover_th_eff)} mm od spodu — klapka licuje z bottom, "
                        f"śruby poza otworem: rozstaw osi Y={format_number_compact(2*screw_y)} mm, "
                        f"średnica gniazda={format_number_compact(boss_d)} mm."
                    )

                    cover_rect = rect_from_center(bx, by, cover_w, cover_l)
                    cx1, cy1, cx2, cy2 = cover_rect
                    if cx1 < -case_w / 2.0 or cx2 > case_w / 2.0 or cy1 < -case_l / 2.0 or cy2 > case_l / 2.0:
                        self.write_log(
                            "UWAGA audyt LiPo/klapka: zewnętrzny obrys klapki wychodzi poza obrys body. "
                            f"Klapka X={format_number_compact(cx1)}..{format_number_compact(cx2)}, Y={format_number_compact(cy1)}..{format_number_compact(cy2)}; "
                            f"body X={format_number_compact(-case_w/2)}..{format_number_compact(case_w/2)}, Y={format_number_compact(-case_l/2)}..{format_number_compact(case_l/2)}. "
                            "Zmniejsz LiPo/klapkę, przesuń LiPo albo powiększ obudowę."
                        )
                        warnings += 1

                    # Gniazda muszą mieścić się w realnym wnętrzu body, poza prostokątnym otworem klapki.
                    for sy in [-1, 1]:
                        cx = bx
                        cy = by + sy * screw_y
                        side = "BACK" if sy > 0 else "FRONT"
                        if _circle_rect_overlap(cx, cy, boss_d / 2.0, rect_from_center(bx, by, cut_w, cut_l)):
                            side = "BACK" if sy > 0 else "FRONT"
                            self.write_log(
                                f"UWAGA audyt LiPo/klapka: gniazdo śruby {side} nadal nachodzi na światło otworu klapki. "
                                "Zwiększ średnicę/kołnierz śrub lub powiększ miejsce wokół klapki."
                            )
                            warnings += 1
                        if cx - boss_d / 2.0 < ix1 or cx + boss_d / 2.0 > ix2 or cy - boss_d / 2.0 < iy1 or cy + boss_d / 2.0 > iy2:
                            self.write_log(
                                f"UWAGA audyt LiPo/klapka: gniazdo śruby {side} może wejść w ścianę body. "
                                f"Śruba X={format_number_compact(cx)}, Y={format_number_compact(cy)}, Ø gniazda={format_number_compact(boss_d)}; "
                                f"wnętrze body X={format_number_compact(ix1)}..{format_number_compact(ix2)}, Y={format_number_compact(iy1)}..{format_number_compact(iy2)}."
                            )
                            warnings += 1

                    # Wysokość gniazd po obniżeniu o grubość klapki.
                    self.write_log(
                        "Audyt śrub klapki: "
                        f"wysokość gniazda po odjęciu grubości klapki={format_number_compact(boss_h)} mm "
                        f"(grubość klapki={format_number_compact(cover_th)} mm)."
                    )

                # 4) Kolizje z głównymi słupkami body/PCB.
                try:
                    post_d = self.get_entry_float("body_post_d", self.get_entry_float("post_d", 7.0))
                    post_r = max(post_d / 2.0, 0.1)
                    post_defs = [
                        ("FL", "post_fl_x", "post_fl_y", "post_enabled_fl"),
                        ("FR", "post_fr_x", "post_fr_y", "post_enabled_fr"),
                        ("BL", "post_bl_x", "post_bl_y", "post_enabled_bl"),
                        ("BR", "post_br_x", "post_br_y", "post_enabled_br"),
                    ]
                    for name, xk, yk, vk in post_defs:
                        if not _flag(vk, True):
                            continue
                        px = self.get_entry_float(xk, 0)
                        py = self.get_entry_float(yk, 0)
                        if _circle_rect_overlap(px, py, post_r, pocket_rect):
                            self.write_log(
                                f"UWAGA audyt wnęki LiPo: wnęka koliduje z głównym słupkiem {name} "
                                f"(X={format_number_compact(px)}, Y={format_number_compact(py)}, Ø={format_number_compact(post_d)}). "
                                "Przesuń LiPo/wnękę albo zmień pozycję słupków."
                            )
                            warnings += 1
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            except Exception as e:
                try:
                    self.log_exception("run_project_audit_lipo_pocket_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_pcb_height_checks(self):
            """FIX250T: audyt wysokości PCB, elementów, słupków i pokrywki.

            Nie zmienia geometrii. Sprawdza, czy PCB nie siedzi poniżej podłogi,
            czy wysokość słupków odpowiada pozycji PCB oraz czy nad płytką zostaje
            praktyczny luz do górnej krawędzi body / rantu pokrywki.
            """
            warnings = 0

            def _flag(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is None:
                        return bool(default)
                    return bool(var.get())
                except Exception:
                    return bool(default)


            try:
                if not _flag("pcb_board_enabled_var", False):
                    return 0

                case_h = self.get_entry_float("case_h", 0)
                bottom = self.get_entry_float("bottom", 0)
                pcb_z = self.get_entry_float("pcb_board_z", 0)
                pcb_th = self.get_entry_float("pcb_board_th", 1.6)
                pcb_bottom_parts = max(self.get_entry_float("pcb_components_bottom_h", 0.0), 0.0)
                pcb_top_parts = max(self.get_entry_float("pcb_components_top_h", 0.0), 0.0)
                body_post_h = self.get_entry_float("body_post_h", self.get_entry_float("post_h", 0))
                lid_style = ""
                try:
                    lid_style = str(self.lid_style.get() or "") if hasattr(self, "lid_style") else ""
                except Exception:
                    lid_style = ""
                lid_rim_h = self.get_entry_float("lid_rim_h", 0)
                min_under_clear = 0.3
                min_top_clear = 1.0

                # Po FIX250M słupki startują od wewnętrznego dna, a pcb_z/body_post_h
                # mają oznaczać wysokość ponad dnem wewnętrznym.
                pcb_bottom_above_floor = pcb_z - pcb_bottom_parts
                pcb_top_above_floor = pcb_z + pcb_th + pcb_top_parts
                usable_h = max(case_h - bottom, 0)
                usable_h_with_rim = usable_h
                if "rant" in lid_style.lower() or "rim" in lid_style.lower():
                    usable_h_with_rim = max(usable_h - lid_rim_h, 0)

                self.write_log(
                    "Audyt wysokości PCB: "
                    f"dno={format_number_compact(bottom)} mm, PCB Z/spód laminatu={format_number_compact(pcb_z)} mm, "
                    f"elementy dół={format_number_compact(pcb_bottom_parts)} mm, laminat={format_number_compact(pcb_th)} mm, elementy góra={format_number_compact(pcb_top_parts)} mm, "
                    f"słupki={format_number_compact(body_post_h)} mm, dostępna wysokość body nad dnem={format_number_compact(usable_h)} mm."
                )

                # FIX256A: rezerwacja miejsca na płaski LiPo pod PCB.
                if self.get_entry_float("battery_lipo_enabled", 0) > 0:
                    bat_h = self.get_entry_float("battery_lipo_h", 0)
                    bat_clear = self.get_entry_float("battery_lipo_clearance", 0)
                    required_pcb_z, required_reason = self.get_required_lipo_pcb_z()
                    if required_pcb_z <= 0:
                        required_pcb_z = bat_h + bat_clear
                        required_reason = f"LiPo {bat_h:g}+luz {bat_clear:g}"
                    pocket_mode = self.get_entry_float("battery_lipo_pocket_enabled", 0) > 0
                    tray_txt = ""
                    if self.get_entry_float("battery_lipo_tray_enabled", 0) > 0 and not pocket_mode:
                        tray_txt = (
                            f", ramka: H={format_number_compact(self.get_entry_float('battery_lipo_tray_h', 0))} "
                            f"ściana={format_number_compact(self.get_entry_float('battery_lipo_tray_wall', 0))} "
                            f"luz={format_number_compact(self.get_entry_float('battery_lipo_tray_gap', 0))}"
                        )
                        if self.get_entry_float("battery_lipo_wire_channel", 0) > 0:
                            try:
                                tray_txt += f", kanał przewodów {self.entries.get('battery_lipo_wire_channel_side').get().strip().upper()} W={format_number_compact(self.get_entry_float('battery_lipo_wire_channel_w', 0))}"
                            except Exception:
                                tray_txt += ", kanał przewodów ON"
                        if self.get_entry_float("battery_lipo_top_clips_enabled", 0) > 0:
                            tray_txt += (
                                f", łapki górne: gr={format_number_compact(self.get_entry_float('battery_lipo_top_clip_th', 0))} "
                                f"luzZ={format_number_compact(self.get_entry_float('battery_lipo_top_clip_z_gap', 0))}"
                            )
                        if self.get_entry_float("battery_lipo_hatch_enabled", 0) > 0:
                            tray_txt += (
                                f", klapka dolna: marg={format_number_compact(self.get_entry_float('battery_lipo_hatch_margin', 0))} "
                                f"gr={format_number_compact(self.get_entry_float('battery_lipo_hatch_cover_th', 0))}"
                            )
                    elif pocket_mode:
                        pocket_wall_effective = max(self.get_entry_float('battery_lipo_pocket_wall', 3.0), 3.0)
                        tray_txt += (
                            f", tryb wnęki LiPo: H={format_number_compact(self.get_entry_float('battery_lipo_pocket_h', 0))} "
                            f"ścianka efektywna={format_number_compact(pocket_wall_effective)} "
                            f"(wpisano {format_number_compact(self.get_entry_float('battery_lipo_pocket_wall', 0))}) "
                            f"luz={format_number_compact(self.get_entry_float('battery_lipo_pocket_gap', 0))}, cienki sufit od strony PCB"
                        )
                        if self.get_entry_float("battery_lipo_tray_enabled", 0) > 0 or self.get_entry_float("battery_lipo_top_clips_enabled", 0) > 0:
                            tray_txt += ", ramka/łapki ignorowane przy aktywnej wnęce"
                        if self.get_entry_float("battery_lipo_pocket_wire_holes", 0) > 0:
                            try:
                                tray_txt += f", otwory przewodów LEFT/RIGHT Ø={format_number_compact(self.get_entry_float('battery_lipo_pocket_wire_hole_d', 0))}"
                            except Exception:
                                tray_txt += ", otwory przewodów ON"
                    if self.get_entry_float("battery_lipo_hatch_enabled", 0) > 0:
                        tray_txt += (
                            f", klapka dolna: marg={format_number_compact(self.get_entry_float('battery_lipo_hatch_margin', 0))} "
                            f"gr={format_number_compact(self.get_entry_float('battery_lipo_hatch_cover_th', 0))}"
                        )
                    if self.get_entry_float("battery_lipo_hatch_enabled", 0) > 0 and self.get_entry_float("battery_lipo_hatch_screw_enabled", 0) > 0:
                        tray_txt += f", gniazda śrub klapki Ø={format_number_compact(self.get_entry_float('battery_lipo_hatch_screw_d', 0))}"
                    self.write_log(
                        f"Audyt LiPo: bateria płaska pod PCB { format_number_compact(self.get_entry_float('battery_lipo_w', 0)) }"
                        f"x{ format_number_compact(self.get_entry_float('battery_lipo_l', 0)) }x{ format_number_compact(bat_h) } mm, "
                        f"wymagane PCB Z >= {format_number_compact(required_pcb_z)} mm ({required_reason}){tray_txt}."
                    )
                    if pcb_z + 0.01 < required_pcb_z:
                        self.write_log(
                            f"UWAGA audyt LiPo: PCB Z={format_number_compact(pcb_z)} mm jest za nisko dla LiPo. "
                            f"Użyj 'Dopasuj PCB nad LiPo' albo zwiększ PCB Z/słupki do min. {format_number_compact(required_pcb_z)} mm."
                        )
                        warnings += 1

                try:
                    warnings += self.run_project_audit_lipo_pocket_checks()
                except Exception as e:
                    try:
                        self.log_exception("run_project_audit_lipo_pocket_checks", e)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                if case_h <= 0 or bottom <= 0:
                    return warnings

                if pcb_z < 0:
                    self.write_log("UWAGA audyt wysokości PCB: PCB ma ujemne Z — płytka wchodzi pod wewnętrzną podłogę.")
                    warnings += 1
                elif pcb_z < min_under_clear:
                    self.write_log(
                        f"UWAGA audyt wysokości PCB: pod PCB zostaje tylko {format_number_compact(pcb_z)} mm. "
                        "Jeżeli pod płytką są elementy, zwiększ wysokość słupków/PCB Z."
                    )
                    warnings += 1

                if body_post_h > 0 and abs(body_post_h - pcb_z) > 0.35:
                    self.write_log(
                        f"UWAGA audyt wysokości PCB: wysokość słupków ({format_number_compact(body_post_h)} mm) "
                        f"różni się od PCB Z ({format_number_compact(pcb_z)} mm). Przy podpórkach pod PCB zwykle te wartości powinny być podobne."
                    )
                    warnings += 1

                top_clear = usable_h - pcb_top_above_floor
                if top_clear < min_top_clear:
                    self.write_log(
                        f"UWAGA audyt wysokości PCB: nad samą PCB zostaje tylko {format_number_compact(top_clear)} mm do górnej krawędzi body. "
                        "To nie uwzględnia elementów na płytce — sprawdź wysokość obudowy."
                    )
                    warnings += 1

                if usable_h_with_rim < usable_h:
                    top_clear_rim = usable_h_with_rim - pcb_top_above_floor
                    if top_clear_rim < min_top_clear:
                        self.write_log(
                            f"UWAGA audyt pokrywki: rant pokrywki może zejść nad PCB. "
                            f"Szacowany luz do rantu: {format_number_compact(top_clear_rim)} mm. "
                            "Zwiększ wysokość body, zmniejsz rant albo obniż PCB."
                        )
                        warnings += 1
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_pcb_height_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_lid_electronics_collision_checks(self):
            """FIX253T: audyt elementów na/od spodu LID względem elektroniki w body.

            Sprawdza elementy, które mogą schodzić od pokrywki do wnętrza obudowy:
            - rant / wpuszczoną pokrywkę,
            - słupki LID,
            - zatrzaski LID,
            - blokady paneli wsuwanych od spodu pokrywki,
            - mocowanie wyświetlacza / słupki / clamp,
            - ręczne elementy na lid_inside oraz wypukłe elementy od spodu LID.

            Audyt nie zmienia geometrii. Liczy przecięcie XY z obrysem PCB i luz Z
            do górnej powierzchni PCB. Jeżeli w projekcie nie ma PCB, raportuje tylko
            najniżej schodzący element LID.
            """
            warnings = 0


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


            def _add_feature(features, name, x, y, w, h, protrusion, source="LID", note=""):
                try:
                    x = float(x); y = float(y); w = max(float(w), 0.01); h = max(float(h), 0.01)
                    protrusion = max(float(protrusion), 0.0)
                    if protrusion <= 0:
                        return
                    features.append({
                        "name": str(name or source),
                        "source": str(source or "LID"),
                        "rect": rect_from_center(x, y, w, h),
                        "x": x,
                        "y": y,
                        "w": w,
                        "h": h,
                        "protrusion": protrusion,
                        "note": str(note or ""),
                    })
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                case_h = self.get_entry_float("case_h", 0)
                bottom = self.get_entry_float("bottom", 0)
                lid_style = _txt("lid_style", "")
                lid_rim_h = self.get_entry_float("lid_rim_h", 0)
                lid_post_h = self.get_entry_float("lid_post_h", 0)
                lid_post_d = self.get_entry_float("lid_post_d", self.get_entry_float("post_d", 0))
                lid_snap_h = self.get_entry_float("lid_snap_h", 0)
                lid_snap_w = self.get_entry_float("lid_snap_w", 0)
                lid_snap_d = self.get_entry_float("lid_snap_d", 0)
                post_offset = self.get_entry_float("post_offset", 0)
                case_w = self.get_entry_float("case_w", 0)
                case_l = self.get_entry_float("case_l", 0)
                wall_front = self.get_entry_float("wall_front", 0)
                wall_back = self.get_entry_float("wall_back", 0)
                wall_left = self.get_entry_float("wall_left", 0)
                wall_right = self.get_entry_float("wall_right", 0)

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
                    pcb_rect = rect_from_center(pcb_x, pcb_y, pcb_w, pcb_l)
                    # Z globalne: dno + wysokość nad wewnętrzną podłogą + grubość PCB.
                    pcb_top = bottom + pcb_z + pcb_th

                features = []

                # W trybie dwóch połówek LID jest górną skorupą; klasyczny rant LID nie istnieje.
                two_halves_mode = self.is_two_halves_mode() if hasattr(self, "is_two_halves_mode") else False
                # Rant wpuszczonej pokrywki — tylko dla klasycznej konstrukcji BODY + LID.
                if (not two_halves_mode) and ("rant" in lid_style.lower() or "rim" in lid_style.lower() or "wpus" in lid_style.lower()):
                    if lid_rim_h > 0:
                        # Cztery pasy rantu. Przy PCB zwykle nie nachodzą, ale audyt pokaże, jeśli płytka jest bardzo blisko krawędzi.
                        inner_w = max(case_w - wall_left - wall_right, 0)
                        inner_l = max(case_l - wall_front - wall_back, 0)
                        rim_wall = self.get_entry_float("lid_rim_wall", 1.6)
                        _add_feature(features, "rant LID przód", 0, -inner_l / 2 + rim_wall / 2, inner_w, rim_wall, lid_rim_h, "LID/rant")
                        _add_feature(features, "rant LID tył", 0, inner_l / 2 - rim_wall / 2, inner_w, rim_wall, lid_rim_h, "LID/rant")
                        _add_feature(features, "rant LID lewy", -inner_w / 2 + rim_wall / 2, 0, rim_wall, inner_l, lid_rim_h, "LID/rant")
                        _add_feature(features, "rant LID prawy", inner_w / 2 - rim_wall / 2, 0, rim_wall, inner_l, lid_rim_h, "LID/rant")

                # Słupki od spodu LID.
                if _flag("lid_posts_var", False) and lid_post_h > 0:
                    try:
                        manual = str(_txt("post_position_mode", "")).lower().startswith("manual")
                    except Exception:
                        manual = False
                    post_positions = []
                    if manual:
                        for key, label in [("fl", "FL"), ("fr", "FR"), ("bl", "BL"), ("br", "BR")]:
                            if _flag(f"post_enabled_{key}_var", True):
                                post_positions.append((self.get_entry_float(f"post_{key}_x", 0), self.get_entry_float(f"post_{key}_y", 0), label))
                    else:
                        px = max(case_w / 2 - post_offset, 0)
                        py = max(case_l / 2 - post_offset, 0)
                        for x, y, label, en in [(-px, -py, "FL", "post_enabled_fl_var"), (px, -py, "FR", "post_enabled_fr_var"), (-px, py, "BL", "post_enabled_bl_var"), (px, py, "BR", "post_enabled_br_var")]:
                            if _flag(en, True):
                                post_positions.append((x, y, label))
                    for x, y, label in post_positions:
                        _add_feature(features, f"słupek LID {label}", x, y, lid_post_d, lid_post_d, lid_post_h, "LID/słupek")

                # Zatrzaski pokrywki.
                if _flag("lid_snaps_var", False) and lid_snap_h > 0:
                    _add_feature(features, "zatrzask LID przód", 0, -case_l / 2 + lid_snap_d / 2, lid_snap_w, lid_snap_d, lid_snap_h, "LID/zatrzask")
                    _add_feature(features, "zatrzask LID tył", 0, case_l / 2 - lid_snap_d / 2, lid_snap_w, lid_snap_d, lid_snap_h, "LID/zatrzask")
                    _add_feature(features, "zatrzask LID lewy", -case_w / 2 + lid_snap_d / 2, 0, lid_snap_d, lid_snap_w, lid_snap_h, "LID/zatrzask")
                    _add_feature(features, "zatrzask LID prawy", case_w / 2 - lid_snap_d / 2, 0, lid_snap_d, lid_snap_w, lid_snap_h, "LID/zatrzask")

                # Blokady paneli wsuwanych od góry.
                if _flag("panel_slide_lid_lock_var", False):
                    lock_h = self.get_entry_float("panel_slide_lock_h", 0)
                    lock_w = self.get_entry_float("panel_slide_lock_w", 0)
                    lock_d = self.get_entry_float("panel_slide_lock_d", 0)
                    if _flag("front_panel_enabled_var", False) and _txt("front_panel_mount", "") == "wsuwany od góry":
                        y = -case_l / 2 + wall_front + self.get_entry_float("panel_th", 1.2) / 2 + self.get_entry_float("panel_clearance", 0.25)
                        x = self.get_entry_float("front_slide_pocket_x", self.get_entry_float("front_panel_x", 0))
                        _add_feature(features, "blokada panelu FRONT od LID", x, y, lock_w, lock_d, lock_h, "LID/blokada panelu")
                    if _flag("back_panel_enabled_var", False) and _txt("back_panel_mount", "") == "wsuwany od góry":
                        y = case_l / 2 - wall_back - self.get_entry_float("panel_th", 1.2) / 2 - self.get_entry_float("panel_clearance", 0.25)
                        x = self.get_entry_float("back_slide_pocket_x", self.get_entry_float("back_panel_x", 0))
                        _add_feature(features, "blokada panelu BACK od LID", x, y, lock_w, lock_d, lock_h, "LID/blokada panelu")

                # Mocowanie wyświetlacza od spodu LID.
                if _flag("lid_display_enabled_var", False):
                    dx = self.get_entry_float("lid_display_x", 0)
                    dy = self.get_entry_float("lid_display_y", 0)
                    frame_wall = self.get_entry_float("lid_display_frame_wall", 1.6)
                    frame_w = max(self.get_entry_float("lid_display_pocket_w", 0), self.get_entry_float("lid_display_window_w", 0) + 2 * frame_wall) + 2 * frame_wall
                    frame_h = max(self.get_entry_float("lid_display_pocket_h", 0), self.get_entry_float("lid_display_window_h", 0) + 2 * frame_wall) + 2 * frame_wall
                    pocket_depth = self.get_entry_float("lid_display_pocket_depth", 0)
                    _add_feature(features, "ramka/kieszeń wyświetlacza LID", dx, dy, frame_w, frame_h, pocket_depth, "LID/display")

                    if _flag("lid_display_posts_enabled_var", False):
                        sx = self.get_entry_float("lid_display_screw_spacing_x", 0)
                        sy = self.get_entry_float("lid_display_screw_spacing_y", 0)
                        pd = self.get_entry_float("lid_display_post_d", 0)
                        ph = self.get_entry_float("lid_display_post_h", 0)
                        for ix in [-1, 1]:
                            for iy in [-1, 1]:
                                _add_feature(features, "słupek wyświetlacza LID", dx + ix * sx / 2, dy + iy * sy / 2, pd, pd, ph, "LID/display słupek")

                    if _flag("lid_display_clamp_enabled_var", False):
                        cw = self.get_entry_float("lid_display_clamp_w", 0)
                        ch = self.get_entry_float("lid_display_clamp_h", 0)
                        cth = self.get_entry_float("lid_display_clamp_th", 0)
                        coff = self.get_entry_float("lid_display_clamp_offset_z", 0)
                        ph = self.get_entry_float("lid_display_post_h", 0)
                        _add_feature(features, "docisk/osłona wyświetlacza LID", dx, dy, cw, ch, ph + coff + cth, "LID/display clamp")

                # Ręczne otwory/wypukłości od spodu LID oraz teksty od spodu.
                for h in getattr(self, "holes", []):
                    if h.get("enabled") is False:
                        continue
                    wall = self.normalize_text_wall_name(h.get("wall", ""))
                    feature_mode = str(h.get("feature_mode", "cut") or "cut").lower()
                    if wall == "lid_inside" or (wall == "lid" and feature_mode == "raised"):
                        depth = float(h.get("depth", 1.0) or 1.0)
                        if wall == "lid_inside" and feature_mode in ["cut", "recess"]:
                            # cut/recess od spodu usuwa materiał, ale nie dodaje elementu do wnętrza.
                            continue
                        _add_feature(features, h.get("name", "element LID"), h.get("x", 0), h.get("y", 0), h.get("w", 0), h.get("h", 0), depth, "LID/ręczny")

                for t in getattr(self, "text_items", []):
                    if t.get("enabled") is False:
                        continue
                    wall = self.normalize_text_wall_name(t.get("wall", ""))
                    mode = str(t.get("mode", "engraved") or "engraved").lower()
                    if wall == "lid_inside" and mode == "raised":
                        size = float(t.get("size", 6) or 6)
                        txt = str(t.get("text", "") or "tekst")
                        # Proste przybliżenie pola tekstu: szerokość ~0.6*size*liczba znaków.
                        w = max(size * max(len(txt), 1) * 0.6, size)
                        h = max(size * 1.2, 0.1)
                        _add_feature(features, f"tekst LID inside '{txt[:18]}'", t.get("x", 0), t.get("y", 0), w, h, t.get("depth", 0.8), "LID/tekst")

                if not features:
                    self.write_log("Audyt LID/elektronika: brak elementów od spodu LID, które mogłyby zejść do wnętrza.")
                    return warnings

                lowest = max(f["protrusion"] for f in features)
                lowest_z = case_h - lowest
                self.write_log(
                    f"Audyt LID/elektronika: elementy od spodu LID={len(features)}, "
                    f"najniżej schodzą do Z≈{format_number_compact(lowest_z)} mm (protruzja max {format_number_compact(lowest)} mm od góry body)."
                )

                if not pcb_enabled or pcb_rect is None or pcb_top is None:
                    self.write_log("Audyt LID/elektronika: PCB wyłączone — sprawdzono tylko obecność i głębokość elementów LID.")
                    return warnings

                safe_clear = 1.0
                near_clear = 3.0
                overlap_count = 0
                risky_count = 0
                min_clearance = None
                min_clearance_name = ""
                for f in features:
                    if not _rect_overlap(f["rect"], pcb_rect, margin=0.5):
                        continue
                    overlap_count += 1
                    feature_low_z = case_h - f["protrusion"]
                    clearance = feature_low_z - pcb_top
                    try:
                        if min_clearance is None or clearance < min_clearance:
                            min_clearance = clearance
                            min_clearance_name = f.get("name", "element LID")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    if clearance < safe_clear:
                        self.write_log(
                            f"UWAGA audyt LID/elektronika: '{f['name']}' ({f['source']}) nachodzi nad obrys PCB i zostawia tylko "
                            f"{format_number_compact(clearance)} mm luzu do górnej powierzchni PCB. "
                            f"Element LID schodzi do Z≈{format_number_compact(feature_low_z)} mm, PCB top≈{format_number_compact(pcb_top)} mm."
                        )
                        warnings += 1
                        risky_count += 1
                    elif clearance < near_clear:
                        self.write_log(
                            f"INFO audyt LID/elektronika: '{f['name']}' ({f['source']}) jest nad PCB, "
                            f"luz do PCB top≈{format_number_compact(clearance)} mm. Sprawdź wysokość realnych elementów na płytce/przewodów."
                        )
                    else:
                        # Nie spamujemy każdym słupkiem; pełną listę dajemy tylko dla elementów bliskich.
                        pass

                # FIX253U: szczegółowa lista elementów LID — wcześniej audyt podawał tylko liczby zbiorcze.
                try:
                    self.write_log("Audyt LID/elektronika — szczegóły elementów od spodu LID:")
                    detail_limit = 24
                    for idx, f in enumerate(features[:detail_limit], start=1):
                        feature_low_z = case_h - f["protrusion"]
                        over_pcb = bool(pcb_rect is not None and _rect_overlap(f["rect"], pcb_rect, margin=0.5))
                        if pcb_top is not None:
                            clearance = feature_low_z - pcb_top
                            if over_pcb and clearance < safe_clear:
                                st = "UWAGA"
                            elif over_pcb and clearance < near_clear:
                                st = "INFO"
                            elif over_pcb:
                                st = "OK"
                            else:
                                st = "poza PCB"
                            self.write_log(
                                f"  - {idx}. {f['name']} ({f['source']}): X={format_number_compact(f['x'])}, Y={format_number_compact(f['y'])}, "
                                f"W/H={format_number_compact(f['w'])}x{format_number_compact(f['h'])} mm, protruzja={format_number_compact(f['protrusion'])} mm, "
                                f"Z min≈{format_number_compact(feature_low_z)} mm, nad PCB={'TAK' if over_pcb else 'NIE'}, "
                                f"luz do PCB top≈{format_number_compact(clearance)} mm — {st}"
                            )
                        else:
                            self.write_log(
                                f"  - {idx}. {f['name']} ({f['source']}): X={format_number_compact(f['x'])}, Y={format_number_compact(f['y'])}, "
                                f"W/H={format_number_compact(f['w'])}x{format_number_compact(f['h'])} mm, protruzja={format_number_compact(f['protrusion'])} mm, "
                                f"Z min≈{format_number_compact(feature_low_z)} mm"
                            )
                    if len(features) > detail_limit:
                        self.write_log(f"Audyt LID/elektronika: pominięto w szczegółach {len(features)-detail_limit} dalszych elementów, żeby nie przepełniać logu.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                try:
                    self._audit_lid_feature_count = len(features)
                    self._audit_lid_overlap_count = overlap_count
                    self._audit_lid_risky_count = risky_count
                    self._audit_lid_min_clearance = min_clearance
                    self._audit_lid_min_clearance_name = min_clearance_name
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                if overlap_count == 0:
                    self.write_log("Audyt LID/elektronika: żaden element od spodu LID nie nachodzi nad obrys PCB.")
                elif risky_count == 0:
                    if min_clearance is not None:
                        self.write_log(
                            f"Audyt LID/elektronika: OK — najbliższy element nad PCB: '{min_clearance_name}', "
                            f"min. luz do PCB top≈{format_number_compact(min_clearance)} mm."
                        )
                    self.write_log(
                        f"Audyt LID/elektronika: elementy LID nad obrysem PCB={overlap_count}, "
                        f"ale nie wykryto oczywistej kolizji z górą PCB."
                    )
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_lid_electronics_collision_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_connector_panel_checks(self):
            """FIX250T: audyt złączy DB9/USB-C/RJ45/DC względem paneli i PCB.

            Audyt opiera się na istniejących otworach startowych. Sprawdza głównie:
            - czy DB9/USB/RJ45/DC na panel_front/panel_back mają włączony panel,
            - czy otwory nie są podejrzanie blisko krawędzi panelu,
            - czy złącza na FRONT/BACK są zgodne z położeniem krawędzi PCB po osi Y.
            """
            warnings = 0

            def _flag(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is None:
                        return bool(default)
                    return bool(var.get())
                except Exception:
                    return bool(default)


            def _panel_enabled(side):
                return _flag(f"{side}_panel_enabled_var", False)

            try:
                holes = getattr(self, "holes", []) or []
                if not holes:
                    return 0

                pcb_enabled = _flag("pcb_board_enabled_var", False)
                pcb_y = self.get_entry_float("pcb_board_y", 0)
                pcb_l = self.get_entry_float("pcb_board_l", 0)
                pcb_y_front = pcb_y - pcb_l / 2
                pcb_y_back = pcb_y + pcb_l / 2
                case_l = self.get_entry_float("case_l", 0)
                wall_front = self.get_entry_float("wall_front", 0)
                wall_back = self.get_entry_float("wall_back", 0)
                body_front_y = -case_l / 2 + wall_front if case_l > 0 else 0
                body_back_y = case_l / 2 - wall_back if case_l > 0 else 0
                tight_audit = self.tight_case_audit_enabled() if hasattr(self, "tight_case_audit_enabled") else False
                recommended_panel_margin = 1.0 if tight_audit else 1.5

                connector_words = ["usb", "db9", "d-sub", "dsub", "rj45", "dc", "gniazdo", "przewód", "przewod"]
                found_connector = False
                db9_front_reported = False
                for i, hole in enumerate(holes, start=1):
                    if hole.get("enabled") is False:
                        continue
                    name = str(hole.get("name", f"otwór {i}") or f"otwór {i}")
                    name_l = name.lower()
                    wall = self.normalize_text_wall_name(hole.get("wall", ""))
                    if not any(word in name_l for word in connector_words):
                        continue
                    found_connector = True
                    try:
                        x = float(hole.get("x", 0))
                        z = float(hole.get("z", 0))
                        w = float(hole.get("w", 0))
                        h = float(hole.get("h", 0))
                    except Exception:
                        self.write_log(f"UWAGA audyt złączy: otwór '{name}' ma niepoprawne współrzędne/wymiary.")
                        warnings += 1
                        continue

                    # Panel musi być włączony, jeśli złącze jest dodane na panel.
                    if wall in ["panel_front", "panel_back"]:
                        side = "front" if wall == "panel_front" else "back"
                        if not _panel_enabled(side):
                            self.write_log(f"UWAGA audyt złączy: '{name}' jest na {wall}, ale panel {side.upper()} jest wyłączony.")
                            warnings += 1
                        panel_w = self.get_entry_float(f"{side}_panel_w", 0)
                        panel_h = self.get_entry_float(f"{side}_panel_h", 0)
                        panel_x = self.get_entry_float(f"{side}_panel_x", 0)
                        panel_z = self.get_entry_float(f"{side}_panel_z", 0)
                        if panel_w > 0:
                            left_clear = (x - w / 2) - (panel_x - panel_w / 2)
                            right_clear = (panel_x + panel_w / 2) - (x + w / 2)
                            min_side_clear = min(left_clear, right_clear)
                            db9_screw_tight_ok = (
                                tight_audit
                                and side == "front"
                                and ("db9" in name_l or "d-sub" in name_l or "dsub" in name_l)
                                and ("śruba" in name_l or "sruba" in name_l or "screw" in name_l)
                                and min_side_clear >= 0.75
                            )
                            if min_side_clear < recommended_panel_margin:
                                if db9_screw_tight_ok:
                                    self.write_log(
                                        f"Audyt ciasnej obudowy: '{name}' ma minimalny luz do bocznej krawędzi panelu FRONT "
                                        f"({format_number_compact(min_side_clear)} mm). Przy profilu CIASNA OBUDOWA przyjęto go do wydruku testowego; "
                                        "nie przesuwaj pojedynczej śruby DB9, bo musi zachować rozstaw złącza."
                                    )
                                else:
                                    self.write_log(
                                        f"UWAGA audyt złączy: '{name}' ma mały luz do bocznej krawędzi panelu {side.upper()} "
                                        f"(min. {format_number_compact(min_side_clear)} mm, zalecane >= {format_number_compact(recommended_panel_margin)} mm)."
                                    )
                                    warnings += 1
                        if panel_h > 0:
                            bot_clear = (z - h / 2) - (panel_z - panel_h / 2)
                            top_clear = (panel_z + panel_h / 2) - (z + h / 2)
                            if min(bot_clear, top_clear) < recommended_panel_margin:
                                self.write_log(
                                    f"UWAGA audyt złączy: '{name}' ma mały luz do górnej/dolnej krawędzi panelu {side.upper()} "
                                    f"(min. {format_number_compact(min(bot_clear, top_clear))} mm, zalecane >= {format_number_compact(recommended_panel_margin)} mm)."
                                )
                                warnings += 1

                    # Wskazówki względem PCB dla front/back/panel_front/panel_back.
                    if pcb_enabled and pcb_l > 0 and case_l > 0:
                        if wall in ["front", "panel_front"]:
                            # Dodatnia wartość oznacza, że krawędź PCB jest cofnięta od wewnętrznej płaszczyzny frontu.
                            gap = pcb_y_front - body_front_y
                            if "db9" in name_l or "d-sub" in name_l or "dsub" in name_l:
                                # Otwór główny i otwory śrub DB9 opisują jedno złącze; raportuj geometrię tylko raz.
                                if db9_front_reported:
                                    continue
                                db9_front_reported = True
                                cfg = self.get_connector_offset_settings() if hasattr(self, "get_connector_offset_settings") else {"front_overhang": 6.0, "front_gap": 1.2}
                                front_overhang = float(cfg.get("front_overhang", 6.0) or 6.0)
                                target_gap = float(cfg.get("front_gap", 1.2) or 1.2)
                                estimated_face_gap = gap - front_overhang
                                tolerance = 1.2 if tight_audit else 0.8
                                db9_panel_mount_ok = (
                                    tight_audit
                                    and wall == "panel_front"
                                    and _panel_enabled("front")
                                    and _flag("front_panel_near_pcb_var", False)
                                    and front_overhang > 0.5
                                )
                                if db9_panel_mount_ok and estimated_face_gap < target_gap - tolerance:
                                    self.write_log(
                                        f"Audyt ciasnej obudowy: DB9/front '{name}' wystaje z PCB około {format_number_compact(front_overhang)} mm, "
                                        f"a krawędź PCB jest {format_number_compact(gap)} mm od FRONT. "
                                        "To nie jest traktowane jako błąd, bo DB9 jest na osobnym panel_front; "
                                        "montuj PCB od góry przed założeniem panelu FRONT."
                                    )
                                elif abs(estimated_face_gap - target_gap) > tolerance:
                                    self.write_log(
                                        f"UWAGA audyt złączy: DB9/front '{name}' — krawędź PCB względem FRONT: {format_number_compact(gap)} mm, "
                                        f"szacowany luz czoła DB9 przy wystawaniu {format_number_compact(front_overhang)} mm: {format_number_compact(estimated_face_gap)} mm. "
                                        f"Docelowo: około {format_number_compact(target_gap)} mm."
                                    )
                                    warnings += 1
                                else:
                                    self.write_log(
                                        f"Audyt złączy: DB9/front '{name}' — krawędź PCB względem FRONT: {format_number_compact(gap)} mm, "
                                        f"szacowany luz czoła DB9: {format_number_compact(estimated_face_gap)} mm."
                                    )
                            elif "usb" in name_l:
                                self.write_log(
                                    f"Audyt złączy: USB/front '{name}' — krawędź PCB względem FRONT: {format_number_compact(gap)} mm."
                                )
                        elif wall in ["back", "panel_back"]:
                            gap = body_back_y - pcb_y_back
                            if "usb" in name_l:
                                cfg = self.get_connector_offset_settings() if hasattr(self, "get_connector_offset_settings") else {"back_overhang": 0.0, "back_gap": 1.2}
                                back_overhang = float(cfg.get("back_overhang", 0.0) or 0.0)
                                target_gap = float(cfg.get("back_gap", 1.2) or 1.2)
                                estimated_face_gap = gap - back_overhang
                                tolerance = 1.2 if tight_audit else 0.8
                                if abs(estimated_face_gap - target_gap) > tolerance:
                                    self.write_log(
                                        f"UWAGA audyt złączy: USB/back '{name}' — krawędź PCB jest około {format_number_compact(gap)} mm od BACK, "
                                        f"szacowany luz czoła USB przy wystawaniu {format_number_compact(back_overhang)} mm: {format_number_compact(estimated_face_gap)} mm. "
                                        f"Docelowo: około {format_number_compact(target_gap)} mm."
                                    )
                                    warnings += 1
                                else:
                                    self.write_log(
                                        f"Audyt złączy: USB/back '{name}' — krawędź PCB blisko BACK: {format_number_compact(gap)} mm."
                                    )
                            elif "db9" in name_l or "d-sub" in name_l or "dsub" in name_l:
                                self.write_log(
                                    f"Audyt złączy: DB9/back '{name}' — krawędź PCB względem BACK: {format_number_compact(gap)} mm."
                                )

                if found_connector:
                    self.write_log("Audyt złączy/paneli: sprawdzono główne otwory złączy względem paneli i PCB.")
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_connector_panel_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_pcb_assembly_checks(self):
            """FIX251O: audyt montażu PCB przy wystających złączach.

            Ten audyt nie sprawdza tylko kolizji statycznej, ale ryzyko fizycznego
            włożenia płytki do obudowy. Przy DB9 wystającym poza laminat i małych
            luzach obudowa z pełnymi stałymi ścianami może być trudna do złożenia.
            Zalecany wariant: PCB wkładana od góry, a panele FRONT/BACK zakładane
            dopiero po osadzeniu płytki.
            """
            warnings = 0

            def _flag(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is not None:
                        return bool(var.get())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return bool(default)


            try:
                holes = getattr(self, "holes", []) or []
                if not holes:
                    return 0

                cfg = self.get_connector_offset_settings() if hasattr(self, "get_connector_offset_settings") else {}
                front_overhang = float(cfg.get("front_overhang", 0.0) or 0.0)
                back_overhang = float(cfg.get("back_overhang", 0.0) or 0.0)
                front_gap_target = float(cfg.get("front_gap", 1.2) or 1.2)
                back_gap_target = float(cfg.get("back_gap", 1.2) or 1.2)

                front_panel_on = _flag("front_panel_enabled_var", False)
                back_panel_on = _flag("back_panel_enabled_var", False)
                pcb_enabled = _flag("pcb_board_enabled_var", False)
                tight_audit = self.tight_case_audit_enabled() if hasattr(self, "tight_case_audit_enabled") else False

                db9_front = []
                db9_fixed_front = []
                usb_back = []
                usb_fixed_back = []
                other_fixed_front_back = []

                for i, hole in enumerate(holes, start=1):
                    if hole.get("enabled") is False:
                        continue
                    name = str(hole.get("name", f"otwór {i}") or f"otwór {i}")
                    name_l = name.lower()
                    wall = self.normalize_text_wall_name(hole.get("wall", ""))
                    is_db9 = ("db9" in name_l) or ("d-sub" in name_l) or ("dsub" in name_l)
                    is_usb = "usb" in name_l
                    is_connector = is_db9 or is_usb or any(word in name_l for word in ["rj45", "dc", "gniazdo", "przewód", "przewod"])

                    if is_db9 and wall == "panel_front":
                        db9_front.append(name)
                    elif is_db9 and wall == "front":
                        db9_fixed_front.append(name)
                    elif is_usb and wall == "panel_back":
                        usb_back.append(name)
                    elif is_usb and wall == "back":
                        usb_fixed_back.append(name)
                    elif is_connector and wall in ["front", "back"]:
                        other_fixed_front_back.append((name, wall))

                # DB9 wystający poza płytkę + pełna stała ściana FRONT to ryzyko montażowe.
                if db9_fixed_front and front_overhang > 0.5:
                    self.write_log(
                        "UWAGA audyt montażu PCB: DB9 jest dodany bezpośrednio na stałej ścianie FRONT, "
                        f"a wystaje poza PCB około {format_number_compact(front_overhang)} mm. Przy ciasnej obudowie może być trudno włożyć płytkę. "
                        "Zalecenie: użyj panel_front jako osobnego panelu i włóż PCB od góry przed założeniem panelu."
                    )
                    warnings += 1

                if usb_fixed_back and abs(back_overhang) <= 0.5 and back_gap_target <= 1.5:
                    self.write_log(
                        "UWAGA audyt montażu PCB: USB jest bezpośrednio na stałej ścianie BACK i ma mały docelowy luz. "
                        "Jeżeli PCB jest wkładana po złożeniu ściany, gniazdo może zahaczać o otwór. "
                        "Bezpieczniej użyć panel_back albo większego luzu montażowego."
                    )
                    warnings += 1

                if db9_front and front_overhang > 0.5:
                    if front_panel_on:
                        self.write_log(
                            "Audyt montażu PCB: DB9 na panel_front — zalecana kolejność montażu: "
                            "najpierw włóż PCB od góry na słupki/podpórki, potem załóż/wsuń panel FRONT z otworem DB9."
                        )
                    else:
                        self.write_log(
                            "UWAGA audyt montażu PCB: DB9 jest na panel_front, ale panel FRONT jest wyłączony. "
                            "Włącz panel FRONT albo przenieś DB9 na inną ścianę."
                        )
                        warnings += 1

                if usb_back:
                    if back_panel_on:
                        self.write_log(
                            "Audyt montażu PCB: USB na panel_back — przy cienkim panelu BACK zalecane jest założenie panelu po osadzeniu PCB."
                        )
                    else:
                        self.write_log(
                            "UWAGA audyt montażu PCB: USB jest na panel_back, ale panel BACK jest wyłączony."
                        )
                        warnings += 1

                # Gdy oba złącza są na osobnych panelach, to wariant montażowy jest dobry.
                if db9_front and usb_back and front_panel_on and back_panel_on:
                    self.write_log(
                        "Audyt montażu PCB: układ DB9/panel_front + USB/panel_back jest montażowo poprawny — "
                        "nie próbuj wkładać PCB przez zamknięte otwory; montuj PCB przed panelami."
                    )

                # FIX251P: panel blisko PCB — boczne szyny i wolny środek.
                try:
                    front_near = bool(getattr(self, "front_panel_near_pcb_var", tk.IntVar(value=0)).get())
                    back_near = bool(getattr(self, "back_panel_near_pcb_var", tk.IntVar(value=0)).get())
                    if db9_front and front_panel_on:
                        if front_near:
                            self.write_log("Audyt montażu PCB: panel FRONT blisko PCB — tryb bocznych szyn i wolnego środka jest włączony.")
                        else:
                            self.write_log("UWAGA audyt montażu PCB: DB9 jest na panel_front blisko krawędzi PCB, ale tryb 'Panel blisko PCB' dla FRONT jest wyłączony. Rozważ włączenie, żeby środkowa belka/stop nie haczyła o DB9/PCB.")
                            warnings += 1
                    if usb_back and back_panel_on:
                        if back_near:
                            self.write_log("Audyt montażu PCB: panel BACK blisko PCB — tryb bocznych szyn i wolnego środka jest włączony.")
                        else:
                            self.write_log("UWAGA audyt montażu PCB: USB jest na panel_back blisko PCB, ale tryb 'Panel blisko PCB' dla BACK jest wyłączony. Rozważ włączenie, żeby ramka/szyna nie kolidowała z PCB lub gniazdem USB.")
                            warnings += 1
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                # Jeżeli obudowa jest bardzo ciasna po bokach, dopisz informację montażową.
                if pcb_enabled:
                    try:
                        case_w = self.get_entry_float("case_w", 0)
                        pcb_w = self.get_entry_float("pcb_board_w", 0)
                        wall_left = self.get_entry_float("wall_left", self.get_entry_float("wall", 0))
                        wall_right = self.get_entry_float("wall_right", self.get_entry_float("wall", 0))
                        inner_w = case_w - wall_left - wall_right
                        side_clear = (inner_w - pcb_w) / 2.0 if inner_w > 0 and pcb_w > 0 else None
                        side_elements = []
                        try:
                            for _item in list(getattr(self, "holes", []) or []) + list(getattr(self, "text_items", []) or []):
                                if isinstance(_item, dict) and _item.get("enabled") is False:
                                    continue
                                _wall = self.normalize_text_wall_name(_item.get("wall", "")) if isinstance(_item, dict) else ""
                                if _wall in ["left", "right", "panel_left", "panel_right"]:
                                    side_elements.append(_item)
                        except Exception:
                            side_elements = []

                        tight_warn_limit = 0.25 if tight_audit else 0.8
                        tight_info_limit = 0.8 if tight_audit else 2.0
                        if side_clear is not None and side_clear < tight_warn_limit:
                            self.write_log(
                                f"UWAGA audyt montażu PCB: boczny luz PCB wynosi tylko około {format_number_compact(side_clear)} mm na stronę. "
                                "To jest skrajnie ciasno i może wymagać szlifowania lub korekty druku."
                            )
                            warnings += 1
                        elif side_clear is not None and side_clear < tight_info_limit:
                            label = "Audyt ciasnej obudowy" if tight_audit else "UWAGA audyt montażu PCB"
                            msg = (
                                f"{label}: boczny luz PCB wynosi około {format_number_compact(side_clear)} mm na stronę. "
                                "Przyjęto jako świadomie ciasny montaż PCB od góry."
                            )
                            if side_elements:
                                self.write_log(
                                    msg + " Projekt ma elementy na LEFT/RIGHT — sprawdź przewody i złącza."
                                )
                                if not tight_audit:
                                    warnings += 1
                            else:
                                self.write_log(msg)
                        elif side_clear is not None and side_clear <= 3.0:
                            self.write_log(
                                f"Audyt montażu PCB: boczny luz PCB około {format_number_compact(side_clear)} mm na stronę — OK, ale dość ciasno."
                            )
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                if not db9_front and not db9_fixed_front and not usb_back and not usb_fixed_back and not other_fixed_front_back:
                    return warnings

                self.write_log("Audyt montażu PCB: sprawdzono ryzyko wkładania płytki przy złączach i panelach.")
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_pcb_assembly_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_wall_smart_checks(self):
            """FIX251J: audyt współpracy osobnych ścianek z funkcjami inteligentnymi.

            Nie zmienia projektu. Sprawdza, czy osobne grubości FRONT/BACK/LEFT/RIGHT
            są logiczne względem wymiarów obudowy, PCB, offsetu DB9/USB-C oraz paneli.
            Dzięki temu po zmianie ścianek w kreatorze łatwiej wykryć sytuacje, w których
            automat offsetu lub paneli wymaga ponownego przeliczenia.
            """
            warnings = 0


            def _flag(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is not None:
                        return bool(var.get())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return bool(default)

            try:
                case_w = self.get_entry_float("case_w", 0)
                case_l = self.get_entry_float("case_l", 0)
                wall_front = self.get_entry_float("wall_front", self.get_entry_float("wall", 2.4))
                wall_back = self.get_entry_float("wall_back", self.get_entry_float("wall", 2.4))
                wall_left = self.get_entry_float("wall_left", self.get_entry_float("wall", 2.4))
                wall_right = self.get_entry_float("wall_right", self.get_entry_float("wall", 2.4))
                inner_w = case_w - wall_left - wall_right
                inner_l = case_l - wall_front - wall_back
                tight_audit = self.tight_case_audit_enabled() if hasattr(self, "tight_case_audit_enabled") else False

                self.write_log(
                    "Audyt ścianek/smart: "
                    f"FRONT={format_number_compact(wall_front)} BACK={format_number_compact(wall_back)} LEFT={format_number_compact(wall_left)} RIGHT={format_number_compact(wall_right)} mm; "
                    f"wnętrze X={format_number_compact(inner_w)} Y={format_number_compact(inner_l)} mm."
                )

                if case_w <= 0 or case_l <= 0:
                    return warnings
                if inner_w <= 0 or inner_l <= 0:
                    self.write_log("UWAGA audyt ścianek/smart: suma grubości ścianek jest większa od wymiarów obudowy.")
                    warnings += 1
                    return warnings
                if inner_w < 8 or inner_l < 8:
                    self.write_log(
                        f"UWAGA audyt ścianek/smart: bardzo małe wnętrze obudowy ({format_number_compact(inner_w)} x {format_number_compact(inner_l)} mm)."
                    )
                    warnings += 1

                # PCB musi mieścić się w realnym wnętrzu liczonym z osobnych ścianek.
                if _flag("pcb_board_enabled_var", False):
                    pcb_w = self.get_entry_float("pcb_board_w", 0)
                    pcb_l = self.get_entry_float("pcb_board_l", 0)
                    pcb_x = self.get_entry_float("pcb_board_x", 0)
                    pcb_y = self.get_entry_float("pcb_board_y", 0)
                    pcb_x1 = pcb_x - pcb_w / 2
                    pcb_x2 = pcb_x + pcb_w / 2
                    pcb_y1 = pcb_y - pcb_l / 2
                    pcb_y2 = pcb_y + pcb_l / 2
                    inner_x1 = -case_w / 2 + wall_left
                    inner_x2 = case_w / 2 - wall_right
                    inner_y1 = -case_l / 2 + wall_front
                    inner_y2 = case_l / 2 - wall_back
                    min_clear = 0.25 if tight_audit else 0.5
                    clear_left = pcb_x1 - inner_x1
                    clear_right = inner_x2 - pcb_x2
                    clear_front = pcb_y1 - inner_y1
                    clear_back = inner_y2 - pcb_y2
                    min_real_clear = min(clear_left, clear_right, clear_front, clear_back)
                    intentional_front_overlap = False
                    if tight_audit and -0.35 <= clear_front < min_clear:
                        try:
                            holes = getattr(self, "holes", []) or []
                            intentional_front_overlap = (
                                _flag("front_panel_enabled_var", False)
                                and _flag("front_panel_near_pcb_var", False)
                                and clear_left >= min_clear
                                and clear_right >= min_clear
                                and clear_back >= min_clear
                                and any(
                                    isinstance(h, dict)
                                    and h.get("enabled") is not False
                                    and self.normalize_text_wall_name(h.get("wall", "")) == "panel_front"
                                    and any(word in str(h.get("name", "")).lower() for word in ["db9", "d-sub", "dsub"])
                                    for h in holes
                                )
                            )
                        except Exception:
                            intentional_front_overlap = False
                    if min_real_clear < min_clear:
                        if intentional_front_overlap:
                            self.write_log(
                                "Audyt ciasnej obudowy: przednia krawędź PCB wchodzi symbolicznie w strefę panelu FRONT "
                                f"({format_number_compact(clear_front)} mm), przy zachowanych luzach L/P/B={format_number_compact(clear_left)}/{format_number_compact(clear_right)}/{format_number_compact(clear_back)} mm. "
                                "Przy DB9 przechodzącym przez osobny panel i montażu PCB od góry uznano to za świadomy układ kompaktowy."
                            )
                        else:
                            self.write_log(
                                "UWAGA audyt ścianek/smart: PCB jest blisko lub poza wnętrzem po uwzględnieniu osobnych ścianek; "
                                f"luzy L/P/F/B={format_number_compact(clear_left)}/{format_number_compact(clear_right)}/{format_number_compact(clear_front)}/{format_number_compact(clear_back)} mm."
                            )
                            warnings += 1
                    else:
                        prefix = "Audyt ciasnej obudowy" if tight_audit and min_real_clear < 0.8 else "Audyt ścianek/smart"
                        self.write_log(
                            f"{prefix}: PCB mieści się w realnym wnętrzu; "
                            f"luzy L/P/F/B={format_number_compact(clear_left)}/{format_number_compact(clear_right)}/{format_number_compact(clear_front)}/{format_number_compact(clear_back)} mm."
                        )

                # Jeżeli auto offset jest włączony, sprawdzamy, czy aktualny case_l i PCB Y
                # pasują do osobnych ścianek FRONT/BACK i docelowych luzów złączy.
                try:
                    cfg = self.get_connector_offset_settings() if hasattr(self, "get_connector_offset_settings") else {"auto": False}
                except Exception:
                    cfg = {"auto": False}
                if cfg.get("auto") and _flag("pcb_board_enabled_var", False):
                    pcb_l = self.get_entry_float("pcb_board_l", 0)
                    pcb_y = self.get_entry_float("pcb_board_y", 0)
                    expected_case_l = (
                        pcb_l
                        + float(cfg.get("front_overhang", 0.0) or 0.0)
                        + float(cfg.get("front_gap", 1.2) or 1.2)
                        + float(cfg.get("back_overhang", 0.0) or 0.0)
                        + float(cfg.get("back_gap", 1.2) or 1.2)
                        + wall_front
                        + wall_back
                    )
                    body_front_y = -case_l / 2.0 + wall_front
                    expected_pcb_y = body_front_y + float(cfg.get("front_overhang", 0.0) or 0.0) + float(cfg.get("front_gap", 1.2) or 1.2) + pcb_l / 2.0
                    if abs(case_l - expected_case_l) > 0.35 or abs(pcb_y - expected_pcb_y) > 0.35:
                        db9_panel_mount_ok = False
                        try:
                            holes = getattr(self, "holes", []) or []
                            db9_panel_mount_ok = (
                                tight_audit
                                and _flag("front_panel_enabled_var", False)
                                and _flag("front_panel_near_pcb_var", False)
                                and float(cfg.get("front_overhang", 0.0) or 0.0) > 0.5
                                and any(
                                    isinstance(h, dict)
                                    and h.get("enabled") is not False
                                    and self.normalize_text_wall_name(h.get("wall", "")) == "panel_front"
                                    and any(word in str(h.get("name", "")).lower() for word in ["db9", "d-sub", "dsub"])
                                    for h in holes
                                )
                            )
                        except Exception:
                            db9_panel_mount_ok = False
                        if db9_panel_mount_ok:
                            self.write_log(
                                "Audyt ciasnej obudowy: auto offset DB9/USB-C wskazuje większą obudowę, "
                                "ale projekt używa wystającego DB9 na osobnym panel_front. "
                                f"Zachowano ciasny układ: case_l={format_number_compact(case_l)} mm, PCB Y={format_number_compact(pcb_y)} mm; "
                                f"wariant auto dałby case_l={format_number_compact(expected_case_l)} mm, PCB Y={format_number_compact(expected_pcb_y)} mm."
                            )
                        else:
                            self.write_log(
                                "UWAGA audyt ścianek/smart: offset DB9/USB-C może wymagać ponownego przeliczenia po zmianie ścianek. "
                                f"Oczekiwane case_l={format_number_compact(expected_case_l)} mm, PCB Y={format_number_compact(expected_pcb_y)} mm; "
                                f"aktualnie case_l={format_number_compact(case_l)} mm, PCB Y={format_number_compact(pcb_y)} mm."
                            )
                            warnings += 1
                    else:
                        self.write_log("Audyt ścianek/smart: auto offset DB9/USB-C zgodny z aktualnymi ściankami.")

                # Panele: szybka kontrola, czy ich szerokość mieści się w szerokości body po osobnych ściankach.
                for side in ("front", "back"):
                    if not _flag(f"{side}_panel_enabled_var", False):
                        continue
                    panel_w = self.get_entry_float(f"{side}_panel_w", 0)
                    panel_x = self.get_entry_float(f"{side}_panel_x", 0)
                    if panel_w > 0:
                        left_limit = -case_w / 2 + wall_left
                        right_limit = case_w / 2 - wall_right
                        p1 = panel_x - panel_w / 2
                        p2 = panel_x + panel_w / 2
                        if p1 < left_limit or p2 > right_limit:
                            self.write_log(
                                f"UWAGA audyt ścianek/smart: panel {side.upper()} może wychodzić poza wnętrze po uwzględnieniu ścianek LEFT/RIGHT."
                            )
                            warnings += 1
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_wall_smart_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_panel_consistency_checks(self):
            """Sprawdza, czy FRONT/BACK mają spójną konstrukcję paneli.

            To nie wymusza identycznych wymiarów paneli, bo front i back często mają
            inne złącza. Audyt porównuje głównie zasadę montażu i elementy konstrukcyjne.
            """
            warnings = 0


            def _flag(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is not None:
                        return bool(var.get())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return bool(default)

            def _txt_attr(name, default=""):
                try:
                    var = getattr(self, name, None)
                    if var is not None:
                        return str(var.get())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return str(default)

            def _num(key, default=0.0):
                try:
                    return float(self.get_entry_float(key, default))
                except Exception:
                    return float(default)

            def _same_num(a, b, tol=0.05):
                try:
                    return abs(float(a) - float(b)) <= float(tol)
                except Exception:
                    return str(a) == str(b)

            try:
                front_on = _flag("front_panel_enabled_var", False)
                back_on = _flag("back_panel_enabled_var", False)
                if not front_on and not back_on:
                    self.write_log("Audyt spójności paneli: FRONT/BACK wyłączone — brak paneli do porównania.")
                    return 0
                if front_on != back_on:
                    self.write_log(
                        "INFO audyt spójności paneli: włączony jest tylko jeden panel "
                        f"(FRONT={'ON' if front_on else 'OFF'}, BACK={'ON' if back_on else 'OFF'})."
                    )
                    return 0

                front_mount = _txt_attr("front_panel_mount_mode", "wpuszczany od przodu")
                back_mount = _txt_attr("back_panel_mount_mode", "wpuszczany od przodu")
                issues = []
                notes = []

                if front_mount != back_mount:
                    issues.append(f"inny sposób montażu: FRONT='{front_mount}', BACK='{back_mount}'")

                front_near = _flag("front_panel_near_pcb_var", False)
                back_near = _flag("back_panel_near_pcb_var", False)
                if front_near != back_near:
                    issues.append(f"Panel blisko PCB: FRONT={'ON' if front_near else 'OFF'}, BACK={'ON' if back_near else 'OFF'}")

                front_copy = _flag("front_panel_copy_holes_var", True)
                back_copy = _flag("back_panel_copy_holes_var", True)
                if front_copy != back_copy:
                    issues.append(f"kopiowanie otworów na panel: FRONT={'ON' if front_copy else 'OFF'}, BACK={'ON' if back_copy else 'OFF'}")

                shared_specs = [
                    ("grubość panelu", _num("panel_th", 0), _num("panel_th", 0), 0.01),
                    ("luz montażowy panelu", _num("panel_clearance", 0), _num("panel_clearance", 0), 0.01),
                    ("luz kieszeni panelu", _num("panel_pocket_clearance", 0), _num("panel_pocket_clearance", 0), 0.01),
                    ("głębokość wpustu", _num("panel_recess_depth", 0), _num("panel_recess_depth", 0), 0.01),
                    ("dodatkowe zagłębienie wpustu", _num("panel_recess_sink_extra", 0), _num("panel_recess_sink_extra", 0), 0.01),
                    ("min. materiał za wpustem", _num("panel_recess_keep_wall", 0), _num("panel_recess_keep_wall", 0), 0.01),
                    ("min. ramka wpustu", _num("panel_recess_frame_min", 0), _num("panel_recess_frame_min", 0), 0.01),
                    ("liczba wypustek", _num("panel_press_tab_count", 0), _num("panel_press_tab_count", 0), 0.01),
                    ("wypustka W", _num("panel_press_tab_w", 0), _num("panel_press_tab_w", 0), 0.01),
                    ("wypustka H", _num("panel_press_tab_h", 0), _num("panel_press_tab_h", 0), 0.01),
                    ("wypustka głębokość", _num("panel_press_tab_depth", 0), _num("panel_press_tab_depth", 0), 0.01),
                    ("luz gniazda wypustki", _num("panel_press_tab_clearance", 0), _num("panel_press_tab_clearance", 0), 0.01),
                ]
                # Pola wyżej są wspólne dla obu paneli; zostają tu jawnie, żeby raport
                # mówił użytkownikowi, że wspólne zaczepy/wpusty są jedną konfiguracją.
                for label, a, b, tol in shared_specs:
                    if not _same_num(a, b, tol):
                        issues.append(f"{label}: FRONT={format_number_compact(a)}, BACK={format_number_compact(b)}")

                if front_mount == back_mount == "wsuwany od góry":
                    slide_pairs = [
                        ("lewa szyna", _flag("front_slide_left_rail_var", True), _flag("back_slide_left_rail_var", True), "bool"),
                        ("prawa szyna", _flag("front_slide_right_rail_var", True), _flag("back_slide_right_rail_var", True), "bool"),
                        ("poprzeczka STOP", _flag("front_slide_bottom_stop_var", True), _flag("back_slide_bottom_stop_var", True), "bool"),
                        ("kieszeń W", _num("front_slide_pocket_w", 0), _num("back_slide_pocket_w", 0), "num"),
                        ("kieszeń H", _num("front_slide_pocket_h", 0), _num("back_slide_pocket_h", 0), "num"),
                        ("lewa szyna W", _num("front_slide_left_rail_w", 0), _num("back_slide_left_rail_w", 0), "num"),
                        ("prawa szyna W", _num("front_slide_right_rail_w", 0), _num("back_slide_right_rail_w", 0), "num"),
                        ("lewa szyna D", _num("front_slide_left_rail_d", 0), _num("back_slide_left_rail_d", 0), "num"),
                        ("prawa szyna D", _num("front_slide_right_rail_d", 0), _num("back_slide_right_rail_d", 0), "num"),
                    ]
                    for label, a, b, kind in slide_pairs:
                        if kind == "bool":
                            if bool(a) != bool(b):
                                issues.append(f"wsuwany panel — {label}: FRONT={'ON' if a else 'OFF'}, BACK={'ON' if b else 'OFF'}")
                        elif not _same_num(a, b, 0.10):
                            issues.append(f"wsuwany panel — {label}: FRONT={format_number_compact(a)}, BACK={format_number_compact(b)}")

                if front_mount == back_mount == "wpuszczany od przodu":
                    tabs = _num("panel_press_tab_count", 0)
                    if tabs > 0:
                        notes.append(
                            f"oba panele wpuszczane od przodu, wypustki/zaczepy wspólne: {int(round(tabs))} szt., "
                            f"{format_number_compact(_num('panel_press_tab_w', 0))}x{format_number_compact(_num('panel_press_tab_h', 0))}x{format_number_compact(_num('panel_press_tab_depth', 0))} mm"
                        )
                    else:
                        notes.append("oba panele wpuszczane od przodu, wypustki/zaczepy wyłączone")
                elif front_mount == back_mount == "wpuszczany od środka":
                    notes.append("oba panele wpuszczane od środka — spójna zasada montażu")
                elif front_mount == back_mount == "wsuwany od góry":
                    notes.append("oba panele wsuwane od góry — sprawdzono szyny, kieszenie i STOP")

                if issues:
                    self.write_log(
                        "UWAGA audyt spójności paneli: FRONT i BACK nie mają tej samej konstrukcji; "
                        + "; ".join(issues[:8])
                        + ("; ..." if len(issues) > 8 else "")
                    )
                    warnings += 1
                else:
                    detail = "; ".join(notes) if notes else f"oba panele mają ten sam sposób montażu: {front_mount}"
                    self.write_log(f"Audyt spójności paneli: OK — {detail}.")

                fw = _num("front_panel_w", 0); bw = _num("back_panel_w", 0)
                fh = _num("front_panel_h", 0); bh = _num("back_panel_h", 0)
                if not _same_num(fw, bw, 0.10) or not _same_num(fh, bh, 0.10):
                    self.write_log(
                        f"INFO audyt spójności paneli: wymiary paneli różnią się "
                        f"(FRONT={format_number_compact(fw)}x{format_number_compact(fh)} mm, BACK={format_number_compact(bw)}x{format_number_compact(bh)} mm). "
                        "To jest dopuszczalne, jeśli front/back mają inne złącza."
                    )
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_panel_consistency_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_printability_checks(self):
            """FIX250T: podstawowy audyt drukowalności 3D.

            Sprawdza wartości, które najczęściej powodują słabe wydruki: cienkie ścianki,
            cienkie panele, małe średnice słupków i za mały luz paneli dla materiału.
            """
            warnings = 0


            def _mat():
                try:
                    if hasattr(self, "material_var"):
                        return str(self.material_var.get() or "").upper()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    return str(self.entries.get("material", "").get()).upper()
                except Exception:
                    return ""

            try:
                material = _mat()
                self.write_log(f"Audyt druku 3D: materiał obudowy = {material or 'NIEUSTAWIONY'}.")
                wall_values = [
                    ("front", self.get_entry_float("wall_front", 0)),
                    ("back", self.get_entry_float("wall_back", 0)),
                    ("left", self.get_entry_float("wall_left", 0)),
                    ("right", self.get_entry_float("wall_right", 0)),
                    ("bottom", self.get_entry_float("bottom", 0)),
                ]
                for name, val in wall_values:
                    if 0 < val < 1.2:
                        self.write_log(f"UWAGA audyt druku 3D: {name} ma tylko {format_number_compact(val)} mm. Dla dyszy 0.4 mm to bardzo cienko.")
                        warnings += 1
                    elif 1.2 <= val < 1.6:
                        self.write_log(f"Audyt druku 3D: {name} ma {format_number_compact(val)} mm — drukowalne, ale słabsze mechanicznie.")

                panel_th = self.get_entry_float("panel_th", 0)
                if 0 < panel_th < 1.2:
                    self.write_log(f"UWAGA audyt druku 3D: grubość panelu { format_number_compact(panel_th) } mm jest bardzo mała.")
                    warnings += 1
                elif 1.2 <= panel_th < 1.5:
                    self.write_log(f"Audyt druku 3D: panel { format_number_compact(panel_th) } mm — dla PETG/ABS bezpieczniej 1.5 mm, jeśli ma być mocny.")

                post_d = self.get_entry_float("body_post_d", self.get_entry_float("post_d", 0))
                hole_d = self.get_entry_float("body_post_hole_d", self.get_entry_float("post_hole_d", 0))
                screw_post_active = False
                try:
                    post_modes = [
                        (bool(self.post_enabled_fl_var.get()) if hasattr(self, "post_enabled_fl_var") else True, self.post_fl_mode.get() if hasattr(self, "post_fl_mode") else "normalne z otworem"),
                        (bool(self.post_enabled_fr_var.get()) if hasattr(self, "post_enabled_fr_var") else True, self.post_fr_mode.get() if hasattr(self, "post_fr_mode") else "normalne z otworem"),
                        (bool(self.post_enabled_bl_var.get()) if hasattr(self, "post_enabled_bl_var") else True, self.post_bl_mode.get() if hasattr(self, "post_bl_mode") else "normalne z otworem"),
                        (bool(self.post_enabled_br_var.get()) if hasattr(self, "post_enabled_br_var") else True, self.post_br_mode.get() if hasattr(self, "post_br_mode") else "normalne z otworem"),
                    ]
                    screw_post_active = any(enabled and mode == "normalne z otworem" for enabled, mode in post_modes)
                except Exception:
                    screw_post_active = True
                if post_d > 0:
                    if post_d < 4.0:
                        self.write_log(f"UWAGA audyt druku 3D: średnica słupka {format_number_compact(post_d)} mm jest mała — ryzyko słabego słupka.")
                        warnings += 1
                    if screw_post_active and hole_d > 0 and post_d - hole_d < 1.4:
                        self.write_log(
                            f"UWAGA audyt druku 3D: słupek {format_number_compact(post_d)} mm i otwór {format_number_compact(hole_d)} mm dają cienką ściankę słupka."
                        )
                        warnings += 1
                    elif not screw_post_active and hole_d > 0:
                        self.write_log("Audyt druku 3D: aktywne słupki PCB są pełne lub ze szczeliną — otwór słupka jest ignorowany.")

                panel_clearance = self.get_entry_float("panel_clearance", self.get_entry_float("panel_pocket_clearance", 0.25))
                recommended = 0.35
                if "PETG" in material:
                    recommended = 0.45
                elif "ABS" in material or "ASA" in material:
                    recommended = 0.50
                elif "TPU" in material:
                    recommended = 0.60
                elif "INNY" in material or not material:
                    recommended = 0.35
                if panel_clearance > 0 and panel_clearance < recommended:
                    self.write_log(
                        f"UWAGA audyt druku 3D: Luz montażowy panelu {format_number_compact(panel_clearance)} mm może być mały dla materiału {material or 'nieznany'}. "
                        f"Zalecane około {format_number_compact(recommended)} mm."
                    )
                    warnings += 1

                panel_recess_depth = self.get_entry_float("panel_recess_depth", 0)
                panel_recess_keep_wall = self.get_entry_float("panel_recess_keep_wall", 1.2)
                panel_recess_frame_min = self.get_entry_float("panel_recess_frame_min", 2.0)
                panel_body_cut_margin = self.get_entry_float("panel_body_cut_margin", 0)
                if panel_recess_keep_wall < 1.0:
                    self.write_log(
                        f"UWAGA audyt druku 3D: minimalna grubość za wpustem panelu to tylko {format_number_compact(panel_recess_keep_wall)} mm. "
                        "Dla FDM bezpieczniej zostawić około 1.2 mm lub więcej."
                    )
                    warnings += 1
                if panel_recess_frame_min < 1.6:
                    self.write_log(
                        f"UWAGA audyt druku 3D: minimalna szerokość ramki wpustu to {format_number_compact(panel_recess_frame_min)} mm. "
                        "Ramka wokół środkowego okna może być słaba."
                    )
                    warnings += 1

                def _panel_enabled(side):
                    try:
                        var = getattr(self, f"{side}_panel_enabled_var", None)
                        return bool(var.get()) if var is not None else False
                    except Exception:
                        return False

                def _panel_mount(side):
                    try:
                        if side == "front" and hasattr(self, "front_panel_mount_mode"):
                            return str(self.front_panel_mount_mode.get())
                        if side == "back" and hasattr(self, "back_panel_mount_mode"):
                            return str(self.back_panel_mount_mode.get())
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    return ""

                for side, wall_key, panel_w_key, panel_h_key in [
                    ("front", "wall_front", "front_panel_w", "front_panel_h"),
                    ("back", "wall_back", "back_panel_w", "back_panel_h"),
                ]:
                    if not _panel_enabled(side) or _panel_mount(side) != "wpuszczany od przodu":
                        continue
                    wall_th = self.get_entry_float(wall_key, 0)
                    panel_w = self.get_entry_float(panel_w_key, 0)
                    panel_h = self.get_entry_float(panel_h_key, 0)
                    recess_eff = min(panel_recess_depth, max(wall_th - panel_recess_keep_wall, 0.1))
                    material_left = wall_th - recess_eff
                    frame_eff = max(panel_body_cut_margin, panel_recess_frame_min)
                    through_w = max(panel_w - 2 * frame_eff, 0)
                    through_h = max(panel_h - 2 * frame_eff, 0)

                    desired_recess = min(panel_recess_depth, panel_th) if panel_th > 0 else panel_recess_depth
                    needed_wall = desired_recess + panel_recess_keep_wall
                    if panel_recess_depth > recess_eff + 0.01:
                        if recess_eff + 0.01 < desired_recess:
                            self.write_log(
                                f"UWAGA audyt paneli: wpust {side.upper()} będzie za płytki. Ustawiono {format_number_compact(panel_recess_depth)} mm, "
                                f"panel ma {format_number_compact(panel_th)} mm, ale przy ścianie {format_number_compact(wall_th)} mm i zapasie "
                                f"{format_number_compact(panel_recess_keep_wall)} mm model użyje tylko około {format_number_compact(recess_eff)} mm. "
                                f"Zwiększ {side.upper()} do min. {format_number_compact(needed_wall)} mm albo zmniejsz grubość/wpust panelu."
                            )
                            warnings += 1
                        else:
                            self.write_log(
                                f"Audyt paneli: wpust {side.upper()} ustawiony na {format_number_compact(panel_recess_depth)} mm, ale przy ścianie "
                                f"{format_number_compact(wall_th)} mm i zapasie {format_number_compact(panel_recess_keep_wall)} mm model użyje około {format_number_compact(recess_eff)} mm."
                            )
                    if wall_th <= panel_recess_keep_wall:
                        self.write_log(
                            f"UWAGA audyt paneli: {side.upper()} ma ścianę {format_number_compact(wall_th)} mm, a wymagane minimum za wpustem to "
                            f"{format_number_compact(panel_recess_keep_wall)} mm. Wpust będzie bardzo płytki albo ściana będzie słaba."
                        )
                        warnings += 1
                    elif material_left < panel_recess_keep_wall:
                        self.write_log(
                            f"UWAGA audyt paneli: za wpustem {side.upper()} zostaje około {format_number_compact(material_left)} mm materiału, "
                            f"mniej niż ustawione {format_number_compact(panel_recess_keep_wall)} mm."
                        )
                        warnings += 1
                    elif material_left < 1.2:
                        self.write_log(
                            f"Audyt paneli: za wpustem {side.upper()} zostaje {format_number_compact(material_left)} mm — drukowalne, ale delikatne."
                        )

                    if frame_eff < 2.0:
                        self.write_log(
                            f"UWAGA audyt paneli: ramka środkowego okna {side.upper()} ma {format_number_compact(frame_eff)} mm. "
                            "Dla mocniejszego frontu/backu rozważ 2.0 mm lub więcej."
                        )
                        warnings += 1
                    if through_w < 4 or through_h < 4:
                        self.write_log(
                            f"UWAGA audyt paneli: po ustawieniu ramki {side.upper()} okno przelotowe ma tylko "
                            f"{format_number_compact(through_w)} x {format_number_compact(through_h)} mm. Sprawdź, czy złącza/otwory mają przejście do wnętrza."
                        )
                        warnings += 1
                    if panel_body_cut_margin < panel_recess_frame_min:
                        self.write_log(
                            f"Audyt paneli: {side.upper()} użyje ramki {format_number_compact(frame_eff)} mm, bo 'Min. szerokość ramki' "
                            f"podnosi wartość ponad 'Nadmiar otworu w body' {format_number_compact(panel_body_cut_margin)} mm."
                        )
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_printability_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_action_summary(self):
            """Dodaje konkretne ostrzezenia i praktyczne kroki na podstawie audytu."""
            try:
                lines = list(getattr(self, "_audit_log_capture", []) or [])
                warnings = [str(x).strip() for x in lines if str(x).strip().startswith("UWAGA")]

                self.write_log("=== ZALECENIA AUDYTU ===")
                if not warnings:
                    self.write_log("OK: brak ostrzezen wymagajacych dzialania.")
                    return

                self.write_log("Ostrzezenia do sprawdzenia:")
                for idx, raw in enumerate(warnings[:8], start=1):
                    short = raw
                    if short.startswith("UWAGA "):
                        short = short[6:]
                    if len(short) > 210:
                        short = short[:207].rstrip() + "..."
                    self.write_log(f"  {idx}. {short}")
                if len(warnings) > 8:
                    self.write_log(f"  INFO: pokazano 8 z {len(warnings)} ostrzezen.")

                actions = []
                exact_hints = []
                param_hints = []
                simple_hints = []
                note_hints = []
                db9_panel_front_tight_ok = any(
                    ("Audyt ciasnej obudowy:" in str(x)
                     and "DB9/front" in str(x)
                     and "osobnym panel_front" in str(x))
                    for x in lines
                )

                def add(text):
                    if text not in actions:
                        actions.append(text)

                def add_exact(text):
                    if text not in exact_hints:
                        exact_hints.append(text)

                def add_param(text):
                    if text not in param_hints:
                        param_hints.append(text)

                def add_simple(text):
                    if text not in simple_hints:
                        simple_hints.append(text)

                def add_note(text):
                    if text not in note_hints:
                        note_hints.append(text)

                for raw in warnings:
                    low = raw.lower()
                    if "db9" in low and ("poza prze" in low or "wychodzi poza" in low):
                        add("DB9/przeswit: nie przesuwaj pojedynczej sruby DB9. Otwory srub musza zachowac fabryczny rozstaw złącza. Poszerz przejscie/ramke panelu FRONT albo caly panel po stronie kolizji.")
                        m = re.search(r"zakres X=([-+]?\d+(?:\.\d+)?)\.\.([-+]?\d+(?:\.\d+)?) mm.*?X=([-+]?\d+(?:\.\d+)?)\.\.([-+]?\d+(?:\.\d+)?) mm", raw)
                        if m:
                            x1, x2, c1, c2 = [float(v) for v in m.groups()]
                            need_left = max(0.0, c1 - x1)
                            need_right = max(0.0, x2 - c2)
                            need = max(need_left, need_right)
                            if need > 0.01:
                                side_name = "lewej" if need_left >= need_right else "prawej"
                                centered_growth = 2.0 * (need + 0.3)
                                add_exact(f"Panel FRONT/przeswit: rozszerz przejscie po {side_name} stronie o min. {need:.1f} mm; z zapasem przyjmij ok. {need + 0.3:.1f} mm.")
                                add_param(f"Panel FRONT / polaczenie polowek: zwieksz prześwit po {side_name} stronie. Jezeli panel pozostaje wycentrowany, zwieksz jego szerokosc lacznie o ok. {centered_growth:.1f} mm. Nie zmieniaj X sruby DB9.")
                                add_simple(f"Najpierw zrob to: poszerz panel/przeswit FRONT po {side_name} stronie o ok. {need + 0.3:.1f} mm; nie przesuwaj otworow srub DB9. Potem ponownie uruchom Audyt.")
                    elif "db9" in low and ("malo materialu" in low or "mało materiału" in low or "left/right" in low):
                        add("DB9/sztywnosc: zachowaj pozycje srub DB9 i dodaj material po stronie krawedzi przez poszerzenie panelu/przeswitu FRONT.")
                        m = re.search(r"LEFT/RIGHT=([-+]?\d+(?:\.\d+)?)/([-+]?\d+(?:\.\d+)?) mm.*?co najmniej.*?([-+]?\d+(?:\.\d+)?) mm", raw)
                        if m:
                            left, right, recommended = [float(v) for v in m.groups()]
                            if left < recommended:
                                lack = recommended - left
                                add_exact(f"Panel FRONT: po lewej stronie brakuje ok. {lack:.1f} mm materialu do zalecanego minimum {recommended:.1f} mm.")
                                add_param(f"Panel FRONT/przeswit: dodaj po lewej co najmniej {lack:.1f} mm materialu, bez zmiany rozstawu otworow DB9.")
                            if right < recommended:
                                lack = recommended - right
                                add_exact(f"Panel FRONT: po prawej stronie brakuje ok. {lack:.1f} mm materialu do zalecanego minimum {recommended:.1f} mm.")
                                add_param(f"Panel FRONT/przeswit: dodaj po prawej co najmniej {lack:.1f} mm materialu, bez zmiany rozstawu otworow DB9.")
                    elif "db9" in low and ("maly luz" in low or "mały luz" in low or "luz do bocznej" in low):
                        add("DB9/luz boczny: nie przesuwaj pojedynczego otworu sruby. Dla większego luzu poszerz panel FRONT lub jego przejscie po stronie krawedzi.")
                        m = re.search(r"min\.\s*([-+]?\d+(?:\.\d+)?) mm, zalecane >=\s*([-+]?\d+(?:\.\d+)?) mm", raw)
                        if m:
                            current_min, recommended = [float(v) for v in m.groups()]
                            if current_min < recommended:
                                lack = recommended - current_min
                                add_exact(f"Panel FRONT: do zalecanego luzu bocznego przy DB9 brakuje ok. {lack:.1f} mm.")
                                add_param(f"Panel FRONT/przeswit: dodaj po stronie krawedzi ok. {lack:.1f} mm luzu; pozostaw X sruby DB9 bez zmian.")
                    elif "pcb jest blisko lub poza wnetrzem" in low or "pcb jest blisko lub poza wnętrzem" in low or "luzy l/p/f/b" in low:
                        add("PCB/ciasna obudowa: sprawdz stronę z ujemnym luzem. Symboliczne wejscie FRONT do 0.35 mm jest akceptowane tylko dla DB9 na osobnym panelu i montazu PCB od gory.")
                        m = re.search(r"luzy L/P/F/B=([-+]?\d+(?:\.\d+)?)/([-+]?\d+(?:\.\d+)?)/([-+]?\d+(?:\.\d+)?)/([-+]?\d+(?:\.\d+)?) mm", raw)
                        if m:
                            lft, rgt, frt, bak = [float(v) for v in m.groups()]
                            if frt < 0:
                                if db9_panel_front_tight_ok and frt >= -0.35:
                                    add_note("PCB/FRONT zostaw bez zmiany: niewielkie wejscie w strefe panelu jest celowe dla DB9, a PCB montujesz od gory przed panelem FRONT.")
                                else:
                                    add_exact(f"PCB/FRONT: do zera brakuje ok. {abs(frt):.1f} mm, a do bezpiecznego luzu 0.5 mm ok. {abs(frt) + 0.5:.1f} mm.")
                                    add_param(f"PCB -> polozenie Y albo Obudowa -> dlugosc: cofnij PCB od FRONT o ok. {abs(frt):.1f} mm; dla luzu 0.5 mm o ok. {abs(frt) + 0.5:.1f} mm.")
                            if lft < 0 or rgt < 0 or bak < 0:
                                add_exact(f"PCB: wykryto ujemny luz L/P/F/B={lft:.1f}/{rgt:.1f}/{frt:.1f}/{bak:.1f} mm; sprawdz strone z minusem przed drukiem.")
                    elif "panel front jest za wysoko" in low or "panel back jest za wysoko" in low:
                        add("Panele: obniz wskazany panel albo zwieksz wysokosc obudowy/gornej polowki, zeby panel nie wyszedl poza dostepna strefe.")
                    elif "pioro/rowek" in low or "pióro/rowek" in low or "rowka" in low or "rowek" in low:
                        add("Polaczenie polowek: sprawdz skore zewnetrzna przy piorze/rowku i wykonaj STL testowy styku przed drukiem calej obudowy.")
                    elif "spojnosci paneli" in low or "spójności paneli" in low or "front/back" in low:
                        add("Panele FRONT/BACK: jesli maja dzialac tak samo, ujednolic montaz, zaczepy/wypustki, szyny, blokady i kopiowanie otworow.")
                    elif "lipo" in low or "wnęki lipo" in low or "wneki lipo" in low or "bateri" in low:
                        add("LiPo/bateria: sprawdz klapke, wneke, sruby i luz do PCB przed drukiem koncowym.")
                    elif "openscad" in low or "folder" in low or "eksport" in low:
                        add("Eksport: ustaw poprawna sciezke OpenSCAD i folder output przed generowaniem STL.")

                if not actions:
                    add("Przejrzyj wszystkie linie UWAGA; eksport testowy jest mozliwy, ale przed drukiem koncowym trzeba swiadomie zaakceptowac albo poprawic ostrzezenia.")

                clean_param_hints = []
                seen_param_groups = set()
                for item in param_hints:
                    if "DB9 sruba L" in item:
                        group = "DB9 sruba L"
                    elif "DB9 sruba P" in item:
                        group = "DB9 sruba P"
                    elif item.startswith("PCB ->"):
                        group = "PCB"
                    else:
                        group = item
                    if group in seen_param_groups:
                        continue
                    seen_param_groups.add(group)
                    clean_param_hints.append(item)

                self.write_log("Kroki praktyczne:")
                if simple_hints:
                    self.write_log("Najprostsza poprawka:")
                    for idx, item in enumerate(simple_hints[:1], start=1):
                        self.write_log(f"  {idx}. {item}")
                    if len(simple_hints) > 1:
                        self.write_log(f"  INFO: pominieto {len(simple_hints) - 1} dalszych prostych akcji.")
                if note_hints:
                    self.write_log("Uwagi montazowe:")
                    for idx, item in enumerate(note_hints[:4], start=1):
                        self.write_log(f"  {idx}. {item}")
                    if len(note_hints) > 4:
                        self.write_log(f"  INFO: pominieto {len(note_hints) - 4} dalszych uwag montazowych.")
                if exact_hints:
                    self.write_log("Korekty orientacyjne:")
                    exact_limit = 3 if simple_hints else 6
                    for idx, item in enumerate(exact_hints[:exact_limit], start=1):
                        self.write_log(f"  {idx}. {item}")
                    if len(exact_hints) > exact_limit and not simple_hints:
                        self.write_log(f"  INFO: pominieto {len(exact_hints) - exact_limit} dalszych korekt.")
                if clean_param_hints:
                    self.write_log("Gdzie zmienic w programie:")
                    param_limit = 2 if simple_hints else 6
                    for idx, item in enumerate(clean_param_hints[:param_limit], start=1):
                        self.write_log(f"  {idx}. {item}")
                    if len(clean_param_hints) > param_limit and not simple_hints:
                        self.write_log(f"  INFO: pominieto {len(clean_param_hints) - param_limit} dalszych wskazowek parametrow.")
                if simple_hints:
                    self.write_log("Podsumowanie: najpierw popraw wskazany DB9, uruchom Audyt ponownie i dopiero wtedy ocen pozostale ostrzezenia.")
                else:
                    for idx, item in enumerate(actions[:6], start=1):
                        self.write_log(f"Zalecenie {idx}: {item}")
                    if len(actions) > 6:
                        self.write_log(f"INFO: pominieto {len(actions) - 6} dalszych zalecen, zeby skrocic podsumowanie.")
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_action_summary", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def split_audit_warning_counts(self, assumed_total=None):
            """FIX253W: dzieli ostrzeżenia audytu na mechaniczne/projektowe i konfigurację/eksport.

            Nie zmienia wyniku audytu ani geometrii. Analizuje tekst bieżącego audytu,
            dzięki czemu ostrzeżenia typu brak OpenSCAD nie mieszają się z ryzykami
            mechanicznymi obudowy.
            """
            mechanical = 0
            config = 0
            seen = set()
            try:
                lines = list(getattr(self, "_audit_log_capture", []) or [])
                for raw in lines:
                    line = str(raw).strip()
                    if not line.startswith("UWAGA"):
                        continue
                    # Nie licz podsumowań ani statusów, tylko realne ostrzeżenia źródłowe.
                    low_summary = line.lower()
                    if (
                        "audyt nowych funkcji" in low_summary
                        and ("wykryto" in low_summary or "zakończony" in low_summary)
                    ):
                        continue
                    if line.startswith("UWAGA:") and "OpenSCAD" not in line and "output" not in line:
                        pass
                    key = line
                    if key in seen:
                        continue
                    seen.add(key)
                    low = line.lower()
                    is_config = (
                        "audyt eksportu" in low
                        or "openscad" in low
                        or "folder wyjściowy" in low
                        or "ścieżka wyjściowa" in low
                        or "output" in low
                        or "stl/png" in low
                        or "nazwa bazowa eksportu" in low
                        or "tryb eksportu" in low
                    )
                    if is_config:
                        config += 1
                    else:
                        mechanical += 1
            except Exception:
                mechanical = 0
                config = 0

            try:
                total = int(assumed_total) if assumed_total is not None else None
            except Exception:
                total = None
            if total is not None:
                split_total = mechanical + config
                # Jeśli jakiś moduł zwrócił warning bez tekstu zaczynającego się od UWAGA,
                # dolicz go konserwatywnie do mechanicznych/projektowych.
                if total > split_total:
                    mechanical += (total - split_total)
            return mechanical, config

    def run_project_audit_print_ready_summary(self, warnings):
            """FIX250Z: czytelne podsumowanie gotowości projektu do eksportu STL.

            Audyt w starszych wersjach wypisywał dużo informacji technicznych, ale końcówka
            nie mówiła wprost, czy projekt można eksportować. Ta funkcja nie zmienia modelu —
            tylko dopisuje na końcu audytu krótką listę kontrolną i status.
            """
            try:
                warnings = int(warnings or 0)
            except Exception:
                warnings = 0

            errors = 0
            ready_notes = []

            def _bool_attr(name, default=False):
                try:
                    var = getattr(self, name, None)
                    if var is not None:
                        return bool(var.get())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return default

            def _path_exists(raw):
                try:
                    if not raw:
                        return False
                    return Path(str(raw)).exists()
                except Exception:
                    return False

            try:
                # Podstawowe części modelu. Body i Lid zawsze powinny być eksportowalne,
                # panele tylko wtedy, gdy są włączone.
                ready_notes.append("OK: body — część podstawowa projektu")
                ready_notes.append("OK: lid — część podstawowa projektu")

                if _bool_attr("front_panel_enabled_var", False):
                    ready_notes.append("OK: panel_front — panel włączony")
                else:
                    ready_notes.append("INFO: panel_front — panel wyłączony")

                if _bool_attr("back_panel_enabled_var", False):
                    ready_notes.append("OK: panel_back — panel włączony")
                else:
                    ready_notes.append("INFO: panel_back — panel wyłączony")

                # Folder output — bez tego eksport jest niewygodny albo niemożliwy.
                try:
                    out_raw = self.output_dir_var.get().strip() if hasattr(self, "output_dir_var") else str(self.get_output_dir())
                    out_dir = Path(out_raw)
                    if out_dir.exists() and out_dir.is_dir():
                        ready_notes.append(f"OK: output — folder dostępny: {out_dir}")
                    else:
                        ready_notes.append(f"BŁĄD: output — folder nie istnieje lub nie jest folderem: {out_dir}")
                        errors += 1
                except Exception as e:
                    ready_notes.append(f"BŁĄD: output — nie udało się sprawdzić folderu: {e}")
                    errors += 1

                # OpenSCAD jest wymagany do automatycznego STL; bez niego można jeszcze zapisać SCAD.
                try:
                    try:
                        self.ensure_openscad_path_var(silent=True, save=True)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    openscad_raw = self.openscad_path_var.get().strip() if hasattr(self, "openscad_path_var") else ""
                    if openscad_raw and _path_exists(openscad_raw):
                        ready_notes.append("OK: OpenSCAD — ścieżka ustawiona")
                    elif openscad_raw:
                        if bool(getattr(self, "_audit_openscad_missing_warned", False)):
                            ready_notes.append(f"INFO: OpenSCAD — plik nie istnieje: {openscad_raw} (ostrzeżenie policzone w audycie eksportu)")
                        else:
                            ready_notes.append(f"UWAGA: OpenSCAD — plik nie istnieje: {openscad_raw}")
                            warnings += 1
                    else:
                        if bool(getattr(self, "_audit_openscad_missing_warned", False)):
                            ready_notes.append("INFO: OpenSCAD — brak ścieżki; automatyczny STL może nie działać (ostrzeżenie policzone raz w audycie eksportu)")
                        else:
                            ready_notes.append("UWAGA: OpenSCAD — brak ścieżki; automatyczny STL może nie działać")
                            warnings += 1
                except Exception:
                    ready_notes.append("UWAGA: OpenSCAD — nie udało się sprawdzić ścieżki")
                    warnings += 1

                # Czy projekt ma jakieś istotne elementy dodatkowe. To informacyjne, bez blokowania.
                try:
                    holes_count = len(getattr(self, "holes", []) or [])
                    text_count = len(getattr(self, "text_items", []) or [])
                    ready_notes.append(f"INFO: elementy — otwory={holes_count}, napisy={text_count}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                # FIX253V: krótkie podsumowanie LID/elektronika także w sekcji gotowości.
                try:
                    lid_count = int(getattr(self, "_audit_lid_feature_count", 0) or 0)
                    lid_overlap = int(getattr(self, "_audit_lid_overlap_count", 0) or 0)
                    lid_risky = int(getattr(self, "_audit_lid_risky_count", 0) or 0)
                    lid_min = getattr(self, "_audit_lid_min_clearance", None)
                    if lid_count > 0:
                        if lid_risky > 0:
                            ready_notes.append(f"UWAGA: LID/elektronika — ryzykowne elementy nad PCB: {lid_risky}")
                        elif lid_overlap > 0 and lid_min is not None:
                            ready_notes.append(f"OK: LID/elektronika — elementy nad PCB={lid_overlap}, min. luz do PCB≈{float(lid_min):.1f} mm")
                        else:
                            ready_notes.append("OK: LID/elektronika — elementy od spodu LID nie nachodzą nad PCB")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                self.write_log("=== GOTOWOŚĆ DO DRUKU / EKSPORTU STL ===")
                for line in ready_notes:
                    self.write_log(line)

                # FIX253W: rozdzielenie ostrzeżeń mechanicznych/projektowych od konfiguracji eksportu.
                try:
                    mech_warnings, config_warnings = self.split_audit_warning_counts(warnings)
                except Exception:
                    mech_warnings, config_warnings = int(warnings or 0), 0
                try:
                    self._last_audit_mechanical_warnings = int(mech_warnings or 0)
                    self._last_audit_config_warnings = int(config_warnings or 0)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                self.write_log(f"Wynik audytu: błędy={errors}, ostrzeżenia={warnings}.")
                self.write_log(
                    f"Wynik audytu — podział: mechaniczne/projektowe={mech_warnings}, "
                    f"konfiguracja/eksport={config_warnings}."
                )
                if errors > 0:
                    self.write_log("STATUS: NIE EKSPORTUJ — popraw błędy przed generowaniem STL.")
                else:
                    if mech_warnings > 0:
                        self.write_log("STATUS MECHANICZNY: DO SPRAWDZENIA — projekt ma ostrzeżenia mechaniczne/projektowe.")
                    else:
                        self.write_log("STATUS MECHANICZNY: GOTOWE — brak oczywistych ostrzeżeń mechanicznych.")
                    if config_warnings > 0:
                        self.write_log("STATUS EKSPORTU: USTAW/KONTROLUJ OpenSCAD.exe — automatyczny STL/PNG może nie działać.")
                    else:
                        self.write_log("STATUS EKSPORTU: OK — brak ostrzeżeń konfiguracji eksportu.")
                    if warnings > 0:
                        self.write_log("STATUS: MOŻNA EKSPORTOWAĆ TESTOWO, ale sprawdź powyższy podział ostrzeżeń.")
                    else:
                        self.write_log("STATUS: GOTOWE DO EKSPORTU STL — brak oczywistych ostrzeżeń.")

                return errors, warnings
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_print_ready_summary", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return 1, warnings

    def run_project_audit_two_halves_features_checks(self):
            """FIX267G: pełny audyt funkcji obudowy dzielonej na dwie połówki.

            Kontroluje pióro/rowek, zatrzaski punktowe, bezpieczne rozmieszczenie
            zatrzasków przy panelach, dzielenie paneli i gniazd wypustek przez linię
            podziału oraz otwory przewodów LEFT/RIGHT we wnęce LiPo.
            Audyt wyłącznie raportuje — nie zmienia parametrów ani geometrii.
            """
            warnings = 0


            def _enabled_entry(key, default=False):
                try:
                    return self.get_entry_float(key, 1 if default else 0) > 0
                except Exception:
                    return bool(default)

            def _panel_enabled(side):
                try:
                    var = getattr(self, f"{side}_panel_enabled_var", None)
                    return bool(var.get()) if var is not None else False
                except Exception:
                    return False

            def _panel_mount(side):
                try:
                    var = getattr(self, f"{side}_panel_mount_mode", None)
                    return str(var.get()).strip().lower() if var is not None else ""
                except Exception:
                    return ""

            try:
                if not self.is_two_halves_mode():
                    return 0

                case_w = self.get_entry_float("case_w", 0)
                case_l = self.get_entry_float("case_l", 0)
                case_h = self.get_entry_float("case_h", 0)
                bottom = self.get_entry_float("bottom", 0)
                split_z = self.get_entry_float("shell_split_z", case_h / 2 if case_h else 0)
                upper_h = max(case_h - split_z, 0)
                upper_top = self.get_entry_float("shell_upper_top_th", 2.4)
                walls = [
                    self.get_entry_float("wall_front", 0),
                    self.get_entry_float("wall_back", 0),
                    self.get_entry_float("wall_left", 0),
                    self.get_entry_float("wall_right", 0),
                ]
                min_wall = min(walls) if walls else 0
                tight_audit = self.tight_case_audit_enabled() if hasattr(self, "tight_case_audit_enabled") else False

                joint_on = _enabled_entry("shell_joint_enabled", True)
                joint_h = self.get_entry_float("shell_joint_h", 2.0)
                joint_th = self.get_entry_float("shell_joint_th", 1.2)
                joint_clear = self.get_entry_float("shell_joint_clearance", 0.30)
                case_shape_now = str(self.case_shape.get() if hasattr(self, "case_shape") else "").strip().lower()
                is_round_now = case_shape_now in ("okrągła", "okragla", "round", "circle")
                thread_on = _enabled_entry("round_thread_enabled", False)
                thread_pitch = self.get_entry_float("round_thread_pitch", 4.0)
                thread_depth = self.get_entry_float("round_thread_depth", 0.8)
                thread_h = self.get_entry_float("round_thread_h", 6.0)
                thread_clear = self.get_entry_float("round_thread_clearance", 0.35)
                thread_starts = max(1, int(round(self.get_entry_float("round_thread_starts", 1))))
                round_d_audit = self.get_entry_float("round_d", case_w if case_w else 80)
                round_wall_audit = self.get_entry_float("round_wall", min_wall if min_wall else 2.4)
                round_inner_d = max(round_d_audit - 2.0 * round_wall_audit, 1.0)
                thread_male_core_d = max(round_inner_d - 2.0 * (thread_depth + thread_clear), 1.0)
                thread_male_outer_d = thread_male_core_d + 2.0 * thread_depth
                thread_female_core_d = thread_male_core_d + 2.0 * thread_clear
                thread_female_outer_d = thread_male_outer_d + 2.0 * thread_clear
                thread_wall_ref = round_wall_audit if is_round_now else min_wall

                self.write_log(
                    "Audyt łączenia połówek: "
                    f"podział Z={format_number_compact(split_z)} mm, dół={format_number_compact(split_z)} mm, "
                    f"góra={format_number_compact(upper_h)} mm, pióro/rowek={'ON' if joint_on else 'OFF'}."
                )

                if joint_on:
                    if joint_h <= 0:
                        self.write_log("UWAGA audyt pióro/rowek: wysokość pióra musi być większa od 0 mm.")
                        warnings += 1
                    elif joint_h + joint_clear + 0.10 >= max(upper_h - upper_top, 0):
                        self.write_log(
                            "UWAGA audyt pióro/rowek: pióro z luzem jest zbyt wysokie względem pustej części górnej połówki. "
                            f"Wymaga około {format_number_compact(joint_h + joint_clear + 0.10)} mm, dostępne około {format_number_compact(max(upper_h - upper_top, 0))} mm."
                        )
                        warnings += 1

                    if joint_th <= 0:
                        self.write_log("UWAGA audyt pióro/rowek: grubość pióra musi być większa od 0 mm.")
                        warnings += 1
                    elif min_wall > 0 and joint_th > min_wall + 0.01:
                        self.write_log(
                            "UWAGA audyt pióro/rowek: grubość pióra jest większa od najcieńszej ściany obudowy "
                            f"({format_number_compact(joint_th)} > {format_number_compact(min_wall)} mm). Połączenie może tworzyć słaby lub wystający pierścień."
                        )
                        warnings += 1

                    if joint_clear < 0:
                        self.write_log("UWAGA audyt pióro/rowek: luz rowka nie może być ujemny.")
                        warnings += 1
                    elif joint_clear < 0.15:
                        self.write_log(
                            f"UWAGA audyt pióro/rowek: luz {format_number_compact(joint_clear)} mm jest bardzo mały dla druku FDM; połówki mogą się nie złożyć."
                        )
                        warnings += 1
                    elif joint_clear > 0.60:
                        self.write_log(
                            f"UWAGA audyt pióro/rowek: luz {format_number_compact(joint_clear)} mm jest duży; połówki mogą mieć wyczuwalny luz boczny."
                        )
                        warnings += 1
                    else:
                        min_skin = 0.65 if tight_audit else 0.80
                        joint_skin = min(max(min_skin, joint_clear + 0.10), max(min_wall - 0.35, 0.35)) if min_wall > 0 else min_skin
                        joint_groove_eff = max(min(joint_th + joint_clear, min_wall - joint_skin), 0.35) if min_wall > 0 else joint_th + joint_clear
                        joint_tongue_eff = max(min(joint_th, joint_groove_eff - joint_clear), 0.30)
                        self.write_log(
                            f"Audyt pióro/rowek: H={format_number_compact(joint_h)} mm, wpisana grubość={format_number_compact(joint_th)} mm, "
                            f"efektywne pióro={format_number_compact(joint_tongue_eff)} mm, rowek={format_number_compact(joint_groove_eff)} mm, "
                            f"pozostawiona skóra zewnętrzna≈{format_number_compact(joint_skin)} mm, luz={format_number_compact(joint_clear)} mm."
                        )
                        if joint_skin + 0.01 < min_skin:
                            self.write_log(
                                f"UWAGA audyt pióro/rowek: zewnętrzna skóra przy rowku ma tylko około {format_number_compact(joint_skin)} mm. "
                                f"Dla ciasnej obudowy celuj w min. {format_number_compact(min_skin)} mm, inaczej mogą pojawić się dziurki albo słaba krawędź."
                            )
                            warnings += 1
                        if joint_tongue_eff + 0.01 < joint_th:
                            self.write_log(
                                "INFO audyt pióro/rowek: grubość została automatycznie ograniczona do najcieńszej ściany, "
                                "aby rowek pozostał widoczny i drukowalny po eksporcie STL."
                            )
                else:
                    self.write_log("INFO audyt łączenia połówek: pióro/rowek jest wyłączone — połówki nie są prowadzone na obwodzie.")

                if thread_on:
                    if not is_round_now:
                        self.write_log("UWAGA audyt gwintu: gwint obwodowy działa tylko dla obudowy okrągłej w trybie dwóch połówek.")
                        warnings += 1
                    else:
                        if thread_pitch < 2.5:
                            self.write_log(f"UWAGA audyt gwintu: skok {format_number_compact(thread_pitch)} mm jest drobny dla druku FDM; zalecane co najmniej około 3–4 mm.")
                            warnings += 1
                        if thread_depth < 0.5:
                            self.write_log(f"UWAGA audyt gwintu: głębokość {format_number_compact(thread_depth)} mm może być zbyt mała, aby gwint pewnie trzymał.")
                            warnings += 1
                        if thread_depth > thread_wall_ref * 0.65 and thread_wall_ref > 0:
                            self.write_log(f"UWAGA audyt gwintu: głębokość {format_number_compact(thread_depth)} mm jest duża względem ścianki {format_number_compact(thread_wall_ref)} mm.")
                            warnings += 1
                        if thread_male_core_d < max(12.0, round_inner_d * 0.35):
                            self.write_log(
                                "UWAGA audyt gwintu: rdzeń męskiego gwintu robi się mały względem średnicy obudowy. "
                                f"Rdzeń Ø={format_number_compact(thread_male_core_d)} mm przy wnętrzu Ø={format_number_compact(round_inner_d)} mm."
                            )
                            warnings += 1
                        if thread_female_outer_d >= round_inner_d + 0.01:
                            self.write_log(
                                "UWAGA audyt gwintu: rowek żeński dochodzi do granicy wewnętrznej ścianki. "
                                f"Rowek max Ø={format_number_compact(thread_female_outer_d)} mm, wnętrze Ø={format_number_compact(round_inner_d)} mm."
                            )
                            warnings += 1
                        if thread_h < thread_pitch:
                            self.write_log("UWAGA audyt gwintu: wysokość gwintu powinna obejmować co najmniej jeden pełny obrót.")
                            warnings += 1
                        if thread_h + thread_clear >= max(upper_h - upper_top, 0):
                            self.write_log("UWAGA audyt gwintu: górna połówka nie ma wystarczającej wysokości na gwint i dach.")
                            warnings += 1
                        if thread_clear < 0.20:
                            self.write_log(f"UWAGA audyt gwintu: luz {format_number_compact(thread_clear)} mm może być zbyt ciasny dla FDM.")
                            warnings += 1
                        elif thread_clear > 0.60:
                            self.write_log(f"UWAGA audyt gwintu: luz {format_number_compact(thread_clear)} mm może powodować wyczuwalne kołysanie po skręceniu.")
                            warnings += 1
                        self.write_log(
                            f"Audyt gwintu okrągłego: skok={format_number_compact(thread_pitch)} mm, głębokość={format_number_compact(thread_depth)} mm, "
                            f"H={format_number_compact(thread_h)} mm, luz radialny={format_number_compact(thread_clear)} mm, zaczepy={thread_starts}; "
                            f"męski rdzeń Ø={format_number_compact(thread_male_core_d)} mm, męski grzbiet Ø={format_number_compact(thread_male_outer_d)} mm, "
                            f"żeński otwór Ø={format_number_compact(thread_female_core_d)} mm, żeński rowek max Ø={format_number_compact(thread_female_outer_d)} mm. "
                            "Gwint zastępuje pióro/rowek i zatrzaski."
                        )

                snap_on = _enabled_entry("shell_snap_enabled", True)
                snap_ridge = _enabled_entry("shell_snap_ridge_enabled", False)
                snap_d = self.get_entry_float("shell_snap_d", 1.6)
                snap_proj = self.get_entry_float("shell_snap_projection", 0.45)
                snap_clear = self.get_entry_float("shell_snap_clearance", 0.20)
                snap_lr = _enabled_entry("shell_snap_lr", True)
                snap_fb = _enabled_entry("shell_snap_fb", True)

                front_blocked = _panel_enabled("front") and _panel_mount("front") == "wpuszczany od przodu"
                back_blocked = _panel_enabled("back") and _panel_mount("back") == "wpuszczany od przodu"
                panel_blocks_end = front_blocked or back_blocked

                if snap_on and not thread_on:
                    if not joint_on:
                        self.write_log("UWAGA audyt zatrzasków: zatrzaski klik są włączone, ale pióro/rowek jest wyłączone — zatrzaski nie zostaną wygenerowane.")
                        warnings += 1
                    if not snap_lr and not snap_fb:
                        self.write_log("UWAGA audyt zatrzasków: wyłączono jednocześnie LEFT/RIGHT i FRONT/BACK — obudowa nie ma zatrzasków klik.")
                        warnings += 1
                    if snap_d <= 0:
                        self.write_log("UWAGA audyt zatrzasków: średnica wypustki musi być większa od 0 mm.")
                        warnings += 1
                    if snap_proj <= 0:
                        self.write_log("UWAGA audyt zatrzasków: wysunięcie wypustki musi być większe od 0 mm.")
                        warnings += 1
                    elif snap_d > 0 and snap_proj >= snap_d:
                        self.write_log(
                            f"UWAGA audyt zatrzasków: wysunięcie {format_number_compact(snap_proj)} mm jest nieprawidłowe względem średnicy {format_number_compact(snap_d)} mm."
                        )
                        warnings += 1
                    elif snap_d > 0 and snap_proj > snap_d * 0.45:
                        self.write_log(
                            f"UWAGA audyt zatrzasków: wysunięcie {format_number_compact(snap_proj)} mm jest agresywne dla wypustki Ø{format_number_compact(snap_d)} mm; może utrudniać rozpinanie."
                        )
                        warnings += 1

                    if snap_clear < 0:
                        self.write_log("UWAGA audyt zatrzasków: luz kieszeni nie może być ujemny.")
                        warnings += 1
                    elif snap_ridge:
                        # W1746B3Y1: szeroki RIDGE ma własny zakres roboczy. 0.08 mm
                        # jest poprawną wartością i nie może być odrzucane przez regułę
                        # odziedziczoną po punktowych zatrzaskach kulistych.
                        if snap_clear < 0.03:
                            self.write_log(f"UWAGA audyt RIDGE: luz X/Y {format_number_compact(snap_clear)} mm jest bardzo ciasny dla FDM.")
                            warnings += 1
                        elif snap_clear > 0.30:
                            self.write_log(f"UWAGA audyt RIDGE: luz X/Y {format_number_compact(snap_clear)} mm może osłabić efekt kliknięcia.")
                            warnings += 1
                    elif snap_clear < 0.10:
                        self.write_log(f"UWAGA audyt zatrzasków: luz kieszeni {format_number_compact(snap_clear)} mm może być zbyt ciasny dla FDM.")
                        warnings += 1
                    elif snap_clear > 0.50:
                        self.write_log(f"UWAGA audyt zatrzasków: luz kieszeni {format_number_compact(snap_clear)} mm może osłabić efekt kliknięcia.")
                        warnings += 1

                    effective = []
                    if snap_lr:
                        effective.append("LEFT/RIGHT po 2 szt." if panel_blocks_end else "LEFT/RIGHT po 1 szt.")
                    if snap_fb:
                        if not front_blocked:
                            effective.append("FRONT 1 szt.")
                        if not back_blocked:
                            effective.append("BACK 1 szt.")
                    self.write_log(
                        "Audyt zatrzasków klik: "
                        f"Ø={format_number_compact(snap_d)} mm, wysunięcie={format_number_compact(snap_proj)} mm, luz kieszeni={format_number_compact(snap_clear)} mm; "
                        f"efektywne rozmieszczenie: {', '.join(item.rstrip('. ') for item in effective) if effective else 'brak'}."
                    )
                    if front_blocked:
                        self.write_log("Audyt zatrzasków/panel FRONT: zatrzask FRONT automatycznie pominięty; zastosowano boczne rozmieszczenie bez kolizji z panelem.")
                    if back_blocked:
                        self.write_log("Audyt zatrzasków/panel BACK: zatrzask BACK automatycznie pominięty; zastosowano boczne rozmieszczenie bez kolizji z panelem.")

                # Panele, ich kieszenie oraz gniazda wypustek względem linii podziału.
                tab_count = int(round(self.get_entry_float("panel_press_tab_count", 0)))
                tab_h = self.get_entry_float("panel_press_tab_h", 0)
                tab_w = self.get_entry_float("panel_press_tab_w", 0)
                tab_depth = self.get_entry_float("panel_press_tab_depth", 0)
                tab_clear = self.get_entry_float("panel_press_tab_clearance", 0)
                body_cut_margin = max(self.get_entry_float("panel_body_cut_margin", 0), self.get_entry_float("panel_recess_frame_min", 0))

                for side in ("front", "back"):
                    if not _panel_enabled(side):
                        continue
                    panel_h = self.get_entry_float(f"{side}_panel_h", 0)
                    panel_z = self.get_entry_float(f"{side}_panel_z", 0)
                    panel_low = panel_z - panel_h / 2
                    panel_high = panel_z + panel_h / 2
                    if panel_high <= split_z + 1e-6:
                        location = "tylko BODY / dolna połówka"
                    elif panel_low >= split_z - 1e-6:
                        location = "tylko LID / górna połówka"
                    else:
                        location = "przecięty przez podział — wycięcie i kieszeń dzielone BODY/LID"
                    self.write_log(
                        f"Audyt panelu {side.upper()}/2 połówki: zakres Z={format_number_compact(panel_low)}..{format_number_compact(panel_high)} mm, "
                        f"podział Z={format_number_compact(split_z)} mm — {location}."
                    )

                    mount = _panel_mount(side)
                    if tab_count > 0:
                        if mount != "wpuszczany od przodu":
                            self.write_log(
                                f"UWAGA audyt wypustek panelu {side.upper()}: panel ma {tab_count} wypustki, ale tryb '{mount or 'nieokreślony'}' "
                                "nie generuje odpowiadających gniazd w ścianie. Ustaw liczbę wypustek 0 albo użyj trybu 'wpuszczany od przodu'."
                            )
                            warnings += 1
                        else:
                            if tab_w <= 0 or tab_h <= 0 or tab_depth <= 0:
                                self.write_log(f"UWAGA audyt wypustek panelu {side.upper()}: co najmniej jeden wymiar wypustki jest <= 0.")
                                warnings += 1
                            if tab_clear < 0:
                                self.write_log(f"UWAGA audyt wypustek panelu {side.upper()}: luz gniazda nie może być ujemny.")
                                warnings += 1
                            elif tab_clear < 0.10:
                                self.write_log(f"UWAGA audyt wypustek panelu {side.upper()}: luz gniazda {format_number_compact(tab_clear)} mm może być zbyt ciasny.")
                                warnings += 1
                            if body_cut_margin > 0 and (tab_w + 2 * tab_clear > body_cut_margin + 0.01 or tab_h + 2 * tab_clear > body_cut_margin + 0.01):
                                self.write_log(
                                    f"UWAGA audyt wypustek panelu {side.upper()}: wypustka z luzem może być większa od pasa ramki "
                                    f"({format_number_compact(tab_w + 2*tab_clear)}x{format_number_compact(tab_h + 2*tab_clear)} mm przy ramce {format_number_compact(body_cut_margin)} mm)."
                                )
                                warnings += 1
                            else:
                                self.write_log(
                                    f"Audyt wypustek panelu {side.upper()}: liczba={tab_count}, wypustka={format_number_compact(tab_w)}x{format_number_compact(tab_h)}x{format_number_compact(tab_depth)} mm, "
                                    f"luz gniazda={format_number_compact(tab_clear)} mm — gniazda wycinane przez pozostałą grubość ściany."
                                )

                # FIX269G: kontrola prześwitu i minimalnej sztywności na styku połówek dla dużych otworów panelowych.
                # Geometria FIX269E wycina pióro/obrzeże przez panel_recess_cuts().
                # Tutaj potwierdzamy, że konkretny otwór panelu przecinający shell_split_z
                # mieści się w efektywnym prześwicie i nie pozostawia zbyt mało materiału
                # po lewej/prawej stronie panelu.
                try:
                    holes_snapshot = [h for h in (getattr(self, "holes", []) or []) if isinstance(h, dict)]
                    # Zalecany pas materiału obok otworu powinien być większy niż samo pióro.
                    # Uwzględniamy grubość ściany panelowej oraz zapas dla druku FDM.
                    seam_wall_front = self.get_entry_float("wall_front", self.get_entry_float("wall", 2.4))
                    seam_wall_back = self.get_entry_float("wall_back", self.get_entry_float("wall", 2.4))
                    min_side_material_by_side = {
                        "front": (max(joint_th + 1.0, seam_wall_front + 0.2, 2.5) if tight_audit else max(2 * joint_th + 1.0, seam_wall_front + 1.0, 3.0)),
                        "back": (max(joint_th + 1.0, seam_wall_back + 0.2, 2.5) if tight_audit else max(2 * joint_th + 1.0, seam_wall_back + 1.0, 3.0)),
                    }

                    for side in ("front", "back"):
                        if not _panel_enabled(side):
                            continue
                        min_side_material = min_side_material_by_side.get(side, 3.0)

                        panel_w = self.get_entry_float(f"{side}_panel_w", 0)
                        panel_h = self.get_entry_float(f"{side}_panel_h", 0)
                        panel_x = self.get_entry_float(f"{side}_panel_x", 0)
                        panel_z = self.get_entry_float(f"{side}_panel_z", 0)
                        panel_low = panel_z - panel_h / 2
                        panel_high = panel_z + panel_h / 2
                        if not (panel_low < split_z < panel_high):
                            continue

                        mount = _panel_mount(side)
                        # Efektywna szerokość prześwitu w obrzeżu jest zgodna z
                        # rzeczywistym przelotowym oknem generowanym w panel_recess_cuts().
                        if mount == "wpuszczany od przodu":
                            frame = max(
                                self.get_entry_float("panel_body_cut_margin", 0),
                                self.get_entry_float("panel_recess_frame_min", 0),
                            )
                            seam_w = max(panel_w - 2 * frame, 1.0)
                        elif mount == "wpuszczany od środka":
                            frame = max(self.get_entry_float("panel_body_cut_margin", 0), 0)
                            seam_w = max(panel_w - 2 * frame, 1.0)
                        else:
                            # Panel wsuwany: prześwit jest zwężony o aktywne szyny boczne.
                            left_on = _enabled_entry(f"{side}_slide_left_rail", True)
                            right_on = _enabled_entry(f"{side}_slide_right_rail", True)
                            left_w = self.get_entry_float(f"{side}_slide_left_rail_w", 0) if left_on else 0
                            right_w = self.get_entry_float(f"{side}_slide_right_rail_w", 0) if right_on else 0
                            seam_w = max(panel_w - left_w - right_w, 1.0)

                        seam_x1 = panel_x - seam_w / 2
                        seam_x2 = panel_x + seam_w / 2
                        found_crossing_hole = False

                        for hole in holes_snapshot:
                            if hole.get("enabled", True) is False:
                                continue
                            feature_mode = str(hole.get("feature_mode", hole.get("mode", "cut"))).strip().lower()
                            if feature_mode not in ("cut", ""):
                                continue
                            wall = str(hole.get("wall", "")).strip().lower()

                            # Bezpośredni otwór panel_front/panel_back oraz otwór z
                            # front/back kopiowany do aktywnego panelu.
                            direct_wall = f"panel_{side}"
                            copied_wall = side
                            if wall not in (direct_wall, copied_wall):
                                continue
                            if wall == copied_wall:
                                copy_var = getattr(self, f"{side}_panel_copy_holes_var", None)
                                try:
                                    copy_enabled = bool(copy_var.get()) if copy_var is not None else True
                                except Exception:
                                    copy_enabled = True
                                if not copy_enabled:
                                    continue

                            hx = float(hole.get("x", 0) or 0)
                            hz = float(hole.get("z", 0) or 0)
                            hw = abs(float(hole.get("w", 0) or 0))
                            hh = abs(float(hole.get("h", hw) or hw))
                            if str(hole.get("type", "")).lower() == "circle":
                                hh = hw
                            hz1 = hz - hh / 2
                            hz2 = hz + hh / 2
                            if not (hz1 < split_z < hz2):
                                continue

                            # Dla otworów front/back sprawdzamy, czy należą do obszaru panelu.
                            hx1 = hx - hw / 2
                            hx2 = hx + hw / 2
                            panel_x1 = panel_x - panel_w / 2
                            panel_x2 = panel_x + panel_w / 2
                            if hx2 < panel_x1 or hx1 > panel_x2:
                                continue

                            found_crossing_hole = True
                            name = str(hole.get("name", "otwór")).strip() or "otwór"
                            left_material = hx1 - panel_x1
                            right_material = panel_x2 - hx2
                            fits_seam = hx1 >= seam_x1 - 0.05 and hx2 <= seam_x2 + 0.05

                            if fits_seam:
                                self.write_log(
                                    f"Audyt panelu {side.upper()}/styk połówek: otwór '{name}' przecina podział Z={format_number_compact(split_z)} mm; "
                                    f"prześwit w obrzeżu/piórze={format_number_compact(seam_w)} mm — OK. "
                                    f"Pozostały materiał LEFT/RIGHT={format_number_compact(max(left_material, 0))}/{format_number_compact(max(right_material, 0))} mm."
                                )
                            else:
                                self.write_log(
                                    f"Audyt panelu {side.upper()}/styk połówek: otwór '{name}' wychodzi poza główny prześwit "
                                    f"X={format_number_compact(seam_x1)}..{format_number_compact(seam_x2)} mm, ale lokalne obejście pióra/rowka "
                                    f"zostanie wykonane wokół X={format_number_compact(hx1)}..{format_number_compact(hx2)} mm — bez przesuwania otworu i bez powiększania obudowy."
                                )

                            if fits_seam and (left_material < min_side_material or right_material < min_side_material):
                                min_found = min(left_material, right_material)
                                if tight_audit and min_found >= max(2.0, joint_th + 0.6):
                                    self.write_log(
                                        f"Audyt ciasnej obudowy: przy otworze '{name}' na {side.upper()} zostaje mało materiału "
                                        f"LEFT/RIGHT={format_number_compact(max(left_material, 0))}/{format_number_compact(max(right_material, 0))} mm; "
                                        f"zaakceptowano jako ciasny projekt, ale druk testowy jest wskazany."
                                    )
                                else:
                                    self.write_log(
                                        f"UWAGA audyt panelu {side.upper()}/sztywność styku: przy otworze '{name}' pozostaje mało materiału "
                                        f"LEFT/RIGHT={format_number_compact(max(left_material, 0))}/{format_number_compact(max(right_material, 0))} mm; "
                                        f"zalecane co najmniej około {format_number_compact(min_side_material)} mm na stronę dla tej ściany i pióra."
                                    )
                                    warnings += 1

                        if not found_crossing_hole:
                            self.write_log(
                                f"Audyt panelu {side.upper()}/styk połówek: panel przecina podział, ale żaden aktywny otwór panelowy "
                                "nie przecina bezpośrednio linii styku; prześwit obrzeża pozostaje zgodny z oknem panelu."
                            )
                except Exception as seam_exc:
                    self.write_log(f"UWAGA audyt panel/styk połówek: nie udało się sprawdzić prześwitu: {seam_exc}")
                    warnings += 1

                # Otwory przewodów wnęki LiPo — tylko LEFT/RIGHT.
                lipo_on = _enabled_entry("battery_lipo_enabled", False)
                pocket_on = _enabled_entry("battery_lipo_pocket_enabled", False)
                wire_on = _enabled_entry("battery_lipo_pocket_wire_holes", False)
                if lipo_on and pocket_on and wire_on:
                    side_raw = "LEFT"
                    try:
                        widget = self.entries.get("battery_lipo_pocket_wire_hole_side")
                        side_raw = str(widget.get() if widget is not None else "LEFT").strip().upper()
                    except Exception:
                        side_raw = "LEFT"
                    side = "RIGHT" if side_raw in ("RIGHT", "PRAWA", "P") else "LEFT"
                    hole_d = self.get_entry_float("battery_lipo_pocket_wire_hole_d", 2.2)
                    spacing = self.get_entry_float("battery_lipo_pocket_wire_hole_spacing", 6.0)
                    bat_l = self.get_entry_float("battery_lipo_l", 0)
                    pocket_gap = self.get_entry_float("battery_lipo_pocket_gap", 0.6)
                    pocket_wall = max(self.get_entry_float("battery_lipo_pocket_wall", 3.0), 3.0)
                    inner_l = bat_l + 2 * pocket_gap
                    max_spacing = max(inner_l - hole_d - 1.2, 0)

                    if hole_d <= 0:
                        self.write_log("UWAGA audyt wnęki LiPo/przewody: średnica otworu musi być większa od 0 mm.")
                        warnings += 1
                    elif hole_d >= pocket_wall + 0.01:
                        self.write_log(
                            f"UWAGA audyt wnęki LiPo/przewody: otwór Ø{format_number_compact(hole_d)} mm jest równy lub większy od grubości ściany wnęki {format_number_compact(pocket_wall)} mm; ścianka może być osłabiona."
                        )
                        warnings += 1
                    if spacing < 0:
                        self.write_log("UWAGA audyt wnęki LiPo/przewody: rozstaw otworów nie może być ujemny.")
                        warnings += 1
                    elif spacing > max_spacing + 0.01:
                        self.write_log(
                            f"UWAGA audyt wnęki LiPo/przewody: zadany rozstaw {format_number_compact(spacing)} mm zostanie ograniczony przez długość wnęki; maksymalnie około {format_number_compact(max_spacing)} mm."
                        )
                        warnings += 1
                    self.write_log(
                        f"Audyt wnęki LiPo/przewody: 2 otwory na ścianie {side}, Ø={format_number_compact(hole_d)} mm, rozstaw={format_number_compact(spacing)} mm; "
                        "FRONT/BACK są konstrukcyjnie wyłączone."
                    )

                if warnings == 0:
                    self.write_log("OK: Audyt nowych funkcji — brak problemów.")
                else:
                    # To jest wyłącznie podsumowanie ostrzeżeń wypisanych wyżej.
                    # Nie zaczynamy od „UWAGA”, aby split_audit_warning_counts()
                    # nie policzył tej samej grupy problemów drugi raz.
                    if warnings == 1:
                        problem_word = "problem"
                    elif warnings in (2, 3, 4):
                        problem_word = "problemy"
                    else:
                        problem_word = "problemów"
                    self.write_log(
                        f"Audyt nowych funkcji: DO SPRAWDZENIA — wykryto {warnings} {problem_word}."
                    )
            except Exception as exc:
                self.write_log(f"UWAGA audyt nowych funkcji: nie udało się wykonać pełnej kontroli: {exc}")
                warnings += 1
                try:
                    self.log_exception("run_project_audit_two_halves_features_checks", exc)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def run_project_audit_corner_wrap_conflict_checks(self):
            """W1745C3C: audyt konfliktów aktywnego wrap z obcymi wycięciami."""
            try:
                holes = list(getattr(self, "holes", []) or [])
                active = [i for i, h in enumerate(holes) if isinstance(h, dict) and bool(h.get("corner_wrap_active", False))]
                if not active:
                    return 0
                case_w = max(float(self.get_entry_float("case_w", 0.0)), 0.0)
                case_l = max(float(self.get_entry_float("case_l", 0.0)), 0.0)
                corner_r = max(float(self.get_entry_float("corner_r", 0.0)), 0.0)
                buckets = {}
                for idx in active:
                    h = holes[idx]
                    key = str(h.get("preset_instance_id", "") or h.get("group_id", "") or f"idx:{idx}")
                    buckets.setdefault(key, []).append(idx)
                warnings = 0
                seen = set()
                for _key, indices in buckets.items():
                    clearance = max(float(holes[indices[0]].get("corner_wrap_margin", 0.8) or 0.0), 0.0)
                    report = vertical_corner_wrap_conflict_report(
                        [holes[i] for i in indices], holes,
                        case_w=case_w, case_l=case_l, corner_r=corner_r,
                        clearance=clearance, exclude_indices=indices,
                    )
                    if report.get("supported", True):
                        continue
                    for conflict in report.get("conflicts", []) or []:
                        pair = (
                            str(conflict.get("candidate_name", "")),
                            str(conflict.get("other_name", "")),
                            int(conflict.get("other_index", -1)),
                        )
                        if pair in seen:
                            continue
                        seen.add(pair)
                        warnings += 1
                        candidate = pair[0] or "preset wrap"
                        other = pair[1] or "istniejący otwór"
                        wall = str(conflict.get("other_wall", "") or "").upper()
                        req = float(conflict.get("required_clearance", clearance) or clearance)
                        gs = float(conflict.get("surface_gap", 0.0) or 0.0)
                        gz = float(conflict.get("z_gap", 0.0) or 0.0)
                        kind = "nakłada się" if bool(conflict.get("overlap", False)) else f"ma mostek mniejszy niż {req:g} mm"
                        self.write_log(
                            f"UWAGA audyt corner-wrap: '{candidate}' {kind} względem '{other}'"
                            f"{(' na ' + wall) if wall else ''}; luz powierzchniowy={gs:.3g} mm, Z={gz:.3g} mm."
                        )
                if warnings == 0:
                    self.write_log("Audyt corner-wrap/otwory: brak konfliktów z istniejącymi wycięciami.")
                return warnings
            except Exception as exc:
                try:
                    self.log_exception("run_project_audit_corner_wrap_conflict_checks", exc)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return 0

    def run_project_audit_round_core_checks(self):
            """FIX268: kontrola możliwości i ograniczeń obudowy okrągłej."""
            warnings = 0
            try:
                params = self.read_params()
                shape = str(params.get("case_shape", "prostokątna")).lower()
                if shape not in ["okrągła", "okragla", "round", "circle"]:
                    return 0
                d = float(params.get("round_d", 80)); wall = float(params.get("round_wall", 2.4))
                h = float(params.get("case_h", 30)); bottom = float(params.get("bottom", 2.4))
                self.write_log(f"Audyt okrągłej obudowy: Ø={d:g} mm, H={h:g} mm, ścianka={wall:g} mm, dno={bottom:g} mm.")
                if d <= 2 * wall + 4:
                    self.write_log("UWAGA audyt okrągły: średnica jest za mała względem grubości ściany."); warnings += 1
                if wall < 1.2:
                    self.write_log("UWAGA audyt okrągły: ścianka poniżej 1.2 mm może być zbyt słaba."); warnings += 1
                if "2 połów" in str(params.get("shell_construction_mode", "")).lower():
                    split_z = float(params.get("shell_split_z", h / 2.0))
                    upper_h = max(h - split_z, 0.0)
                    roof = float(params.get("shell_upper_top_th", params.get("lid_th", 2.4)))
                    self.write_log(f"Audyt okrągły/2 połówki: dół={split_z:g} mm, góra={upper_h:g} mm, dach={roof:g} mm — geometria okrągłego podziału aktywna.")
                    if split_z <= bottom + 0.3 or upper_h <= roof + 0.3:
                        self.write_log("UWAGA audyt okrągły/2 połówki: linia podziału pozostawia zbyt mało miejsca na jedną z połówek."); warnings += 1
                if params.get("front_panel_enabled") or params.get("back_panel_enabled"):
                    self.write_log("UWAGA audyt okrągły: panele FRONT/BACK nie są generowane dla obudowy okrągłej."); warnings += 1
                unsupported = [t for t in (params.get("texts", []) or []) if str(t.get("wall", "")).lower() not in ["lid", "lid_inside"] and t.get("enabled", True) is not False]
                if unsupported:
                    self.write_log(f"UWAGA audyt okrągły: napisy boczne nie są jeszcze generowane ({len(unsupported)} szt.)."); warnings += 1
                self.write_log(f"Audyt okrągły: słupki={'ON' if params.get('body_posts', True) else 'OFF'}, otwory montażowe LID={'ON' if params.get('lid_mount_holes', True) else 'OFF'}, pokrywka={params.get('round_lid_style', 'inner_rim')}.")
            except Exception as exc:
                self.write_log(f"UWAGA audyt okrągły: błąd kontroli: {exc}"); warnings += 1
            return warnings

    def run_project_audit_log(self, show_popup=True, show_panel=True, force=False):
            """FIX250Z/FIX252O: ręczny audyt pokazuje LOG i kończy się statusem gotowości STL.

            FIX252O: zabezpiecza przed podwójnym uruchomieniem audytu przez szybki
            podwójny klik lub zdublowane zdarzenie Tkinter. Sam audyt liczy się raz,
            a ten sam tekst trafia do dolnego LOG-u i do popupu.
            """
            now = time.monotonic()
            try:
                if bool(getattr(self, "_audit_is_running", False)):
                    return
                last = float(getattr(self, "_last_audit_started_at", 0.0) or 0.0)
                if not force and now - last < 0.8:
                    return
                self._audit_is_running = True
                self._last_audit_started_at = now
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            old_audit_capture = getattr(self, "_audit_log_capture", None)
            self._audit_log_capture = []
            # FIX253V: znaczniki bieżącego audytu — używane do deduplikacji ostrzeżeń
            # oraz krótkiego podsumowania LID/elektronika w końcówce audytu.
            try:
                self._audit_openscad_missing_warned = False
                self._audit_lid_min_clearance = None
                self._audit_lid_overlap_count = 0
                self._audit_lid_risky_count = 0
                self._audit_lid_feature_count = 0
                self._last_audit_mechanical_warnings = 0
                self._last_audit_config_warnings = 0
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                # FIX250Y: audyt wypisuje wyniki do logu, więc przy ukrytym panelu
                # najpierw pokazujemy LOG. Nie zmienia to modelu ani parametrów projektu.
                if show_panel:
                    try:
                        self.show_log_panel()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                holes = getattr(self, "holes", [])
                texts = getattr(self, "text_items", [])
                active = self.get_active_surface_context() if hasattr(self, "get_active_surface_context") else "all"
                try:
                    projection = self._preview_projection_value()
                except Exception:
                    projection = "auto"
                try:
                    projection_wall = self.active_projection_surface_wall()
                except Exception:
                    projection_wall = None

                holes_by_wall = self.count_items_by_wall_for_audit(holes)
                texts_by_wall = self.count_items_by_wall_for_audit(texts)
                panels = self.get_enabled_panel_sides_for_audit()

                self.write_log("=== AUDYT PROJEKTU ===")
                self.write_log(f"Audyt: aktywna Śc.={active}, Rzut={projection}, rzut->ściana={projection_wall or 'niejednoznaczny'}")
                self.write_log(
                    "Audyt: profil mechaniczny = CIASNA OBUDOWA"
                    if self.tight_case_audit_enabled()
                    else "Audyt: profil mechaniczny = STANDARD"
                )
                self.write_log(f"Audyt: otwory={len(holes)} | po ścianach: {holes_by_wall}")
                self.write_log(f"Audyt: napisy={len(texts)} | po ścianach: {texts_by_wall}")
                self.write_log(f"Audyt: panele włączone: {panels}")
                try:
                    if getattr(self, "front_panel_enabled_var", None) is not None and bool(self.front_panel_enabled_var.get()):
                        self.write_log(f"Audyt panelu FRONT: sposób montażu = {self.front_panel_mount_mode.get()}")
                        if self.front_panel_mount_mode.get() == "wsuwany od góry":
                            self.write_log(f"Audyt panelu FRONT/szyny: lewa={'ON' if bool(self.front_slide_left_rail_var.get()) else 'OFF'}, prawa={'ON' if bool(self.front_slide_right_rail_var.get()) else 'OFF'}, poprzeczka STOP={'ON' if bool(self.front_slide_bottom_stop_var.get()) else 'OFF'}.")
                    if getattr(self, "back_panel_enabled_var", None) is not None and bool(self.back_panel_enabled_var.get()):
                        self.write_log(f"Audyt panelu BACK: sposób montażu = {self.back_panel_mount_mode.get()}")
                        if self.back_panel_mount_mode.get() == "wsuwany od góry":
                            self.write_log(f"Audyt panelu BACK/szyny: lewa={'ON' if bool(self.back_slide_left_rail_var.get()) else 'OFF'}, prawa={'ON' if bool(self.back_slide_right_rail_var.get()) else 'OFF'}, poprzeczka STOP={'ON' if bool(self.back_slide_bottom_stop_var.get()) else 'OFF'}.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                # FIX252Q: audyt tylko informuje o zbyt cienkiej ścianie pod wpust.
                # Nie zmienia projektu automatycznie. Do korekty służy przycisk "Napraw wpust".

                # Krótkie nieblokujące sygnały ryzyka.
                warnings = 0
                try:
                    if active and active != "all" and projection_wall and active != projection_wall:
                        self.write_log(
                            f"UWAGA audyt: aktywna Śc.={active}, ale aktualny rzut wskazuje {projection_wall}."
                        )
                        warnings += 1
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                try:
                    for name, items in [("otwory", holes), ("napisy", texts)]:
                        disabled = sum(1 for item in items if item.get("enabled") is False)
                        if disabled:
                            self.write_log(f"UWAGA audyt: {name} wyłączone/nieaktywne: {disabled}.")
                            warnings += 1
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                try:
                    for item in holes:
                        wall = self.normalize_text_wall_name(item.get("wall", ""))
                        if wall in ["panel_front", "panel_back"]:
                            side = "front" if wall == "panel_front" else "back"
                            var = getattr(self, f"{side}_panel_enabled_var", None)
                            if var is not None and not bool(var.get()):
                                self.write_log(f"UWAGA audyt: otwór '{item.get('name', '')}' jest na {wall}, ale panel {side} jest wyłączony.")
                                warnings += 1
                    for item in texts:
                        wall = self.normalize_text_wall_name(item.get("wall", ""))
                        if wall in ["panel_front", "panel_back"]:
                            side = "front" if wall == "panel_front" else "back"
                            var = getattr(self, f"{side}_panel_enabled_var", None)
                            if var is not None and not bool(var.get()):
                                self.write_log(f"UWAGA audyt: napis '{item.get('text', '')}' jest na {wall}, ale panel {side} jest wyłączony.")
                                warnings += 1
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                try:
                    warnings += self.run_project_audit_export_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_range_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_corner_wrap_conflict_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_round_core_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_two_halves_features_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_panel_rail_pcb_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_pcb_height_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_lid_electronics_collision_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_connector_panel_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_pcb_assembly_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_panel_lid_clearance_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_wall_smart_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_panel_consistency_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    warnings += self.run_project_audit_printability_checks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                try:
                    self.run_project_audit_action_summary()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                try:
                    _errors, warnings = self.run_project_audit_print_ready_summary(warnings)
                except Exception:
                    _errors = 0

                if _errors:
                    self.write_log(f"Audyt zakończony: błędy={_errors}, ostrzeżenia={warnings}.")
                elif warnings:
                    try:
                        _mw = int(getattr(self, "_last_audit_mechanical_warnings", 0) or 0)
                        _cw = int(getattr(self, "_last_audit_config_warnings", 0) or 0)
                        self.write_log(f"Audyt zakończony: ostrzeżenia mechaniczne/projektowe={_mw}, konfiguracja/eksport={_cw}, razem={warnings}.")
                    except Exception:
                        self.write_log(f"Audyt zakończony: znaleziono ostrzeżenia: {warnings}.")
                else:
                    self.write_log("Audyt zakończony: brak oczywistych ostrzeżeń.")
                audit_text = "\n".join(getattr(self, "_audit_log_capture", []) or [])
                self._last_audit_report_text = audit_text
                self._audit_log_capture = old_audit_capture
                if show_popup:
                    self.show_audit_log_window(audit_text)
                return audit_text
            except Exception as e:
                self._audit_log_capture = old_audit_capture
                try:
                    self.log_exception("run_project_audit_log", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return ""
            finally:
                try:
                    self._audit_is_running = False
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def run_project_audit_panel_lid_clearance_checks(self):
            """FIX252S: audyt paneli względem dna BODY i wpuszczonej pokrywki/rantu LID."""
            warnings = 0
            try:
                lim = self.get_panel_lid_clearance_limits()
                _fmt = lim.get("fmt", lambda v: str(v))
                z_min = float(lim.get("z_min", 0.0) or 0.0)
                z_max = float(lim.get("z_max", 0.0) or 0.0)
                case_h = float(lim.get("case_h", 0.0) or 0.0)
                lid_style = str(lim.get("lid_style", "flat"))
                lid_block = float(lim.get("lid_block", 0.0) or 0.0)
                top_clear = float(lim.get("top_clear", 0.0) or 0.0)
                two_halves_mode = bool(lim.get("two_halves_mode", False))
                upper_roof = float(lim.get("upper_roof", 0.0) or 0.0)
                if case_h <= 0:
                    return 0

                if two_halves_mode:
                    self.write_log(
                        f"Audyt panel/2 połówki: limit góry panelu = {format_number_compact(z_max)} mm "
                        f"(H całkowite {format_number_compact(case_h)} - dach górnej połówki {format_number_compact(upper_roof)} - luz {format_number_compact(top_clear)})."
                    )
                elif lid_style == "inner_rim" and lid_block > 0:
                    self.write_log(
                        f"Audyt panel/LID: pokrywka wpuszczona — limit góry panelu = {format_number_compact(z_max)} mm "
                        f"(H body {format_number_compact(case_h)} - rant LID {format_number_compact(lid_block)} - luz {format_number_compact(top_clear)})."
                    )
                else:
                    self.write_log(
                        f"Audyt panel/LID: limit góry panelu = {format_number_compact(z_max)} mm "
                        f"(H body {format_number_compact(case_h)} - luz {format_number_compact(top_clear)}; LID nie wchodzi do środka)."
                    )

                for side, z_key, h_key, w_key, x_key in [
                    ("FRONT", "front_panel_z", "front_panel_h", "front_panel_w", "front_panel_x"),
                    ("BACK", "back_panel_z", "back_panel_h", "back_panel_w", "back_panel_x"),
                ]:
                    side_l = side.lower()
                    try:
                        var = getattr(self, f"{side_l}_panel_enabled_var", None)
                        if var is not None and not bool(var.get()):
                            continue
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    z = self.get_entry_float(z_key, 0.0)
                    h = self.get_entry_float(h_key, 0.0)
                    if h <= 0:
                        continue
                    p_bot = z - h / 2.0
                    p_top = z + h / 2.0
                    self.write_log(
                        f"Audyt panel/{'2 połówki' if two_halves_mode else 'LID'}: {side} dół={format_number_compact(p_bot)} mm, góra={format_number_compact(p_top)} mm, "
                        f"bezpieczny zakres={format_number_compact(z_min)}..{format_number_compact(z_max)} mm."
                    )
                    if p_bot < z_min - 0.01:
                        self.write_log(
                            f"UWAGA audyt panel/{'2 połówki' if two_halves_mode else 'LID'}: panel {side} zaczyna się za nisko ({format_number_compact(p_bot)} mm). "
                            f"Dół powinien być >= {format_number_compact(z_min)} mm, żeby nie wchodził w dno BODY."
                        )
                        warnings += 1
                    if p_top > z_max + 0.01:
                        over = p_top - z_max
                        if two_halves_mode:
                            msg_lid = " i może kolidować z dachem górnej połówki"
                        else:
                            msg_lid = " i może kolidować z wpuszczoną pokrywką/rantem" if lid_style == "inner_rim" and lid_block > 0 else ""
                        self.write_log(
                            f"UWAGA audyt panel/{'2 połówki' if two_halves_mode else 'LID'}: panel {side} jest za wysoko o około {format_number_compact(over)} mm{msg_lid}. "
                            f"Góra panelu={format_number_compact(p_top)} mm, limit={format_number_compact(z_max)} mm. Użyj 'Napraw panel' i wybierz: powiększ obudowę albo dopasuj panel."
                        )
                        warnings += 1

                    # Kontrola szerokości panelu względem szerokości obudowy. Nie dopasowuje DB9,
                    # tylko wykrywa wyjście panelu poza body w osi X.
                    try:
                        case_w = self.get_entry_float("case_w", 0.0)
                        x = self.get_entry_float(x_key, 0.0)
                        w = self.get_entry_float(w_key, 0.0)
                        if case_w > 0 and w > 0 and abs(x) + w / 2.0 > case_w / 2.0 + 0.01:
                            self.write_log(
                                f"UWAGA audyt panel/{'2 połówki' if two_halves_mode else 'LID'}: panel {side} wychodzi poza szerokość obudowy. "
                                f"X={format_number_compact(x)} mm, W={format_number_compact(w)} mm, limit szerokości body={format_number_compact(case_w)} mm."
                            )
                            warnings += 1
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception as e:
                try:
                    self.log_exception("run_project_audit_panel_lid_clearance_checks", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return warnings

    def get_audit_report_dir(self):
            """Zwraca folder raportów audytu obok projektu albo w lokalnych projektach."""
            try:
                if getattr(self, "current_project_path", None):
                    root = Path(self.current_project_path).parent
                else:
                    root = PROJECTS_DIR
                out = root / "raporty"
                io_fs.ensure_directory(out, parents=True, exist_ok=True)
                return out
            except Exception:
                out = PROJECTS_DIR / "raporty"
                io_fs.ensure_directory(out, parents=True, exist_ok=True)
                return out

    def get_audit_report_base_name(self):
            """Bezpieczna nazwa bazowa raportu audytu."""
            try:
                if getattr(self, "current_project_path", None):
                    name = Path(self.current_project_path).name
                elif hasattr(self, "get_base_filename"):
                    name = str(self.get_base_filename() or "projekt_caselab3d")
                else:
                    name = "projekt_caselab3d"
                if name.lower().endswith(".caselab.json"):
                    name = name[:-len(".caselab.json")]
                elif name.lower().endswith(".json"):
                    name = name[:-len(".json")]
                name = re.sub(r'[<>:"/\\|?*]+', "_", name).strip(" ._") or "projekt_caselab3d"
                return name
            except Exception:
                return "projekt_caselab3d"

    def write_audit_report_files(self, text, report_dir=None, base_name=None):
            """Zapisuje pełny raport audytu jako TXT i HTML."""
            try:
                report_dir = Path(report_dir) if report_dir is not None else self.get_audit_report_dir()
                io_fs.ensure_directory(report_dir, parents=True, exist_ok=True)
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                base = base_name or self.get_audit_report_base_name()
                base = re.sub(r'[<>:"/\\|?*]+', "_", str(base)).strip(" ._") or "projekt_caselab3d"
                txt_path = report_dir / f"{base}_audyt_{stamp}.txt"
                html_path = report_dir / f"{base}_audyt_{stamp}.html"
                report_text = str(text or "").strip()
                header = [
                    f"CaseLab 3D - raport audytu / druku",
                    f"Wersja programu: {APP_VERSION_LABEL}",
                    f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                    f"Projekt: {getattr(self, 'current_project_path', '') or '(niezapisany)'}",
                    "",
                ]
                full_text = "\n".join(header) + report_text + "\n"
                io_fs.save_text(txt_path, full_text, encoding='utf-8')

                def line_class(line):
                    low = line.lower()
                    if "błąd" in low or "blad" in low or "nie eksportuj" in low:
                        return "err"
                    if "uwaga" in low or "ostrzeż" in low or "ostrzez" in low:
                        return "warn"
                    if line.startswith("OK:") or "status: gotowe" in low:
                        return "ok"
                    if line.startswith("===") or line.startswith("CaseLab"):
                        return "head"
                    return "line"

                html_lines = []
                for line in full_text.splitlines():
                    cls = line_class(line)
                    html_lines.append(f'<div class="{cls}">{html_escape(line)}</div>')
                html = """<!doctype html>
    <html lang="pl">
    <head>
    <meta charset="utf-8">
    <title>CaseLab 3D - raport audytu</title>
    <style>
    body { font-family: Consolas, "Segoe UI", monospace; margin: 24px; background: #f8fafc; color: #111827; }
    .box { background: white; border: 1px solid #d1d5db; padding: 16px; border-radius: 8px; }
    .head { font-weight: 700; color: #1d4ed8; margin-top: 10px; }
    .ok { color: #047857; }
    .warn { color: #b45309; font-weight: 600; }
    .err { color: #b91c1c; font-weight: 700; }
    .line { color: #111827; }
    div { white-space: pre-wrap; line-height: 1.35; }
    </style>
    </head>
    <body><div class="box">
    """ + "\n".join(html_lines) + "\n</div></body></html>\n"
                io_fs.save_text(html_path, html, encoding='utf-8')
                self.write_log(f"OK: zapisano raport audytu TXT: {txt_path}")
                self.write_log(f"OK: zapisano raport audytu HTML: {html_path}")
                return txt_path, html_path
            except Exception as e:
                self.write_log(f"BŁĄD zapisu raportu audytu: {e}")
                try:
                    messagebox.showerror("Raport audytu", str(e))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return None, None

    def insert_colored_audit_text(self, txt, text):
            """Wstawia audyt do Text z kolorowaniem OK/UWAGA/BŁĄD."""
            txt.configure(state="normal")
            txt.delete("1.0", "end")
            try:
                txt.tag_configure("audit_head", foreground="#1d4ed8", font=("TkDefaultFont", 9, "bold"))
                txt.tag_configure("audit_ok", foreground="#047857")
                txt.tag_configure("audit_warn", foreground="#b45309", font=("TkDefaultFont", 9, "bold"))
                txt.tag_configure("audit_err", foreground="#b91c1c", font=("TkDefaultFont", 9, "bold"))
                txt.tag_configure("audit_info", foreground="#374151")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            for line in str(text or "").splitlines():
                low = line.lower().strip()
                tag = "audit_info"

                # FIX270X: najpierw rozpoznaj końcowy wynik audytu. Wcześniej wiersze
                # "błędy=0, ostrzeżenia=0" były pomarańczowe/czerwone tylko dlatego,
                # że zawierały słowa „błędy” i „ostrzeżenia”, mimo wartości zerowych.
                audit_zero_result = (
                    ("wynik audytu:" in low and "błędy=0" in low and "ostrzeżenia=0" in low)
                    or ("wynik audytu — podział:" in low
                        and "mechaniczne/projektowe=0" in low
                        and "konfiguracja/eksport=0" in low)
                    or low.startswith("status mechaniczny: gotowe")
                    or low.startswith("status eksportu: ok")
                    or low.startswith("status: gotowe do eksportu")
                    or low.startswith("audyt zakończony: brak")
                )

                if line.startswith("==="):
                    tag = "audit_head"
                elif audit_zero_result or line.startswith("OK:"):
                    tag = "audit_ok"
                elif "nie eksportuj" in low or low.startswith("błąd") or low.startswith("blad"):
                    tag = "audit_err"
                elif "uwaga" in low or "ostrzeż" in low or "ostrzez" in low or "do sprawdzenia" in low:
                    tag = "audit_warn"
                elif "błąd" in low or "blad" in low:
                    tag = "audit_err"
                txt.insert("end", line + "\n", tag)
            txt.configure(state="disabled")
            txt.see("1.0")

    def show_audit_log_window(self, text=None):
            """Pokazuje wynik audytu w osobnym, dużym oknie z możliwością ukrycia."""
            try:
                if text is None:
                    try:
                        text = self.log.get("1.0", "end-1c")
                    except Exception:
                        text = ""

                win = getattr(self, "_audit_log_window", None)
                if win is not None and win.winfo_exists():
                    try:
                        win.deiconify()
                        win.lift()
                        win.focus_force()
                        txt = getattr(self, "_audit_log_text", None)
                        if txt is not None:
                            self.insert_colored_audit_text(txt, text)
                        return
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                win = tk.Toplevel(self)
                self._audit_log_window = win
                win.title("Audyt projektu - pełny log")
                win.geometry("980x720")
                try:
                    win.minsize(760, 420)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                frame = ttk.Frame(win, padding=8)
                frame.pack(fill="both", expand=True)
                frame.rowconfigure(0, weight=1)
                frame.columnconfigure(0, weight=1)

                txt = tk.Text(frame, wrap="word", undo=False)
                self._audit_log_text = txt
                yscroll = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
                txt.configure(yscrollcommand=yscroll.set)
                txt.grid(row=0, column=0, sticky="nsew")
                yscroll.grid(row=0, column=1, sticky="ns")

                self.insert_colored_audit_text(txt, text)

                buttons = ttk.Frame(frame)
                buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

                def copy_audit():
                    try:
                        win.clipboard_clear()
                        win.clipboard_append(txt.get("1.0", "end-1c"))
                        self.write_log("Audyt: skopiowano pełny log do schowka.")
                    except Exception as e:
                        self.write_log(f"Audyt: nie udało się skopiować logu: {e}")

                def save_report():
                    report_text = txt.get("1.0", "end-1c")
                    txt_path, html_path = self.write_audit_report_files(report_text)
                    if txt_path:
                        try:
                            messagebox.showinfo("Raport audytu", f"Zapisano raport:\n{txt_path}\n{html_path}")
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                def open_reports():
                    try:
                        self.open_path_with_system(self.get_audit_report_dir(), "Folder raportów audytu")
                    except Exception as e:
                        self.write_log(f"Audyt: nie udało się otworzyć folderu raportów: {e}")

                ttk.Button(buttons, text="Kopiuj", command=copy_audit).pack(side="left")
                ttk.Button(buttons, text="Raport TXT+HTML", command=save_report).pack(side="left", padx=(6, 0))
                ttk.Button(buttons, text="Otwórz raporty", command=open_reports).pack(side="left", padx=(6, 0))
                ttk.Button(buttons, text="Napraw wpust FRONT/BACK", command=self.adjust_recessed_panel_wall_thickness).pack(side="left", padx=(6, 0))
                ttk.Button(buttons, text="Napraw panel / obudowę", command=self.adjust_panel_size_to_lid_and_body_limits).pack(side="left", padx=(6, 0))
                ttk.Button(buttons, text="Pokaż dolny LOG", command=self.show_log_panel).pack(side="left", padx=(6, 0))
                ttk.Button(buttons, text="Ukryj", command=win.withdraw).pack(side="right")
                win.protocol("WM_DELETE_WINDOW", win.withdraw)
            except Exception as e:
                try:
                    self.write_log(f"UWAGA: nie udało się pokazać okna audytu: {e}")
                except Exception:
                    technical_log("Nie udało się pokazać okna audytu", e, "audit")

