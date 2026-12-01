# -*- coding: utf-8 -*-
"""FIX278W1400 — szablony, tytuł oraz historia projektu.

Funkcje implementacyjne otrzymują bezpośrednio instancję CaseLabApp,
dzięki czemu zachowują istniejący stan, callbacki i rodzicielstwo Tkinter.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
from caselab_core.default_project import make_blank_project
import copy
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog

from caselab_runtime.preview_selection.visibility_context import PreviewVisibilityContextMixin

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    APP_VERSION,
    APP_VERSION_LABEL,
    PROJECTS_DIR,
    TEMPLATES_DIR,
    safe_filename,
) = app_symbols(
    __name__,
    "APP_VERSION",
    "APP_VERSION_LABEL",
    "PROJECTS_DIR",
    "TEMPLATES_DIR",
    "safe_filename",
)


def _main_module(app):
    return importlib.import_module(app.__class__.__module__)


def _main_module_file(app):
    return getattr(_main_module(app), "__file__", __file__)


def _sync_app_globals(app):
    """R9.11C: powiąż symbole zadeklarowane przez app_symbols (bez kopiowania
    całej przestrzeni nazw aplikacji do globals() tego modułu)."""
    from caselab_runtime.app_port import ensure_app_symbols_bound

    ensure_app_symbols_bound(app)


def _impl_get_project_title(self):
    """FIX188: zwraca edytowalny tytuł projektu z nagłówka."""
    try:
        title = str(self.project_title_var.get() or "").strip()
    except Exception:
        title = ""
    return title or "Nowy"

def _impl_set_project_title(self, title):
    """FIX188: ustawia edytowalny tytuł projektu i odświeża tytuł okna."""
    try:
        title = str(title or "").strip() or "Nowy"
        if hasattr(self, "project_title_var"):
            self.project_title_var.set(title)
        try:
            self.title(f"CaseLab Studio - {title}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        self.log_exception("set_project_title", e)

def _impl_apply_project_title_from_header(self):
    """FIX188: zatwierdza tytuł wpisany w nagłówku."""
    try:
        title = self.get_project_title()
        self.set_project_title(title)
        try:
            self.write_log(f"Tytuł projektu ustawiony: {title}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"
    except Exception as e:
        self.log_exception("apply_project_title_from_header", e)
        return "break"

def _impl_update_project_name_label(self):
    """Aktualizuje nazwę aktualnego projektu w pasku narzędzi."""
    try:
        if self.current_project_path:
            path = Path(self.current_project_path)
            self.current_project_name_var.set(path.name)
        else:
            self.current_project_name_var.set("brak projektu")
    except Exception as e:
        self.log_exception("update_project_name_label", e)

def _impl_set_current_project_path(self, path):
    """Ustawia aktualny plik projektu."""
    try:
        self.current_project_path = str(path) if path else None
        self.update_project_name_label()
        self.update_top_status_bar()
    except Exception as e:
        self.log_exception("set_current_project_path", e)

def _impl_ensure_templates_dir(self):
    """Tworzy katalog szablonów oraz dopracowane szablony startowe."""
    io_fs.ensure_directory(TEMPLATES_DIR, parents=True, exist_ok=True)

    # FIX190A:
    # Szablony startowe mają bezpieczne pozycje paneli front/back, żeby po
    # otwarciu panel nie wychodził poza wysokość dolnej części obudowy.
    sample_templates = [('01_esp32_usb_panel_start.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'ESP32 USB-C panel front', 'case_shape': 'prostokątna', 'case_w': 68, 'case_l': 105, 'case_h': 30, 'wall_front': 2.4, 'wall_back': 2.4, 'wall_left': 2.4, 'wall_right': 2.4, 'bottom': 2.4, 'lid_th': 2.4, 'corner_style': 'round', 'corner_r': 5, 'lid_style': 'inner_rim', 'lid_gap': 0.35, 'lid_rim_h': 4.0, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': True, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 9, 'post_d': 7, 'post_h': 12, 'post_hole_d': 3.2, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': True, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': False, 'internal_dividers_x': 0, 'internal_dividers_y': 0, 'internal_divider_th': 1.6, 'internal_divider_margin': 4, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': True, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': True, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': True, 'back_panel_enabled': False, 'front_panel_mount': 'wpuszczany od przodu', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': False, 'panel_clearance': 0.25, 'panel_rail_w': 2.0, 'lid_display_enabled': False, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': False, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [{'name': 'USB-C front', 'wall': 'front', 'type': 'rounded', 'feature_mode': 'cut', 'x': 0, 'y': 0, 'z': 15, 'w': 12, 'h': 6, 'radius': 1.5, 'enabled': True}, {'name': 'LED status', 'wall': 'front', 'type': 'circle', 'feature_mode': 'cut', 'x': 20, 'y': 0, 'z': 17, 'w': 3, 'h': 3, 'radius': 0, 'enabled': True}], 'texts': [{'text': 'ESP32', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 18, 'z': 10, 'size': 7, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}, {'text': 'USB-C', 'wall': 'panel_front', 'mode': 'engraved', 'x': 0, 'y': 0, 'z': 7, 'size': 4, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': 'ESP32', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 18, 'z': 10, 'size': 7, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}, {'text': 'USB-C', 'wall': 'panel_front', 'mode': 'engraved', 'x': 0, 'y': 0, 'z': 7, 'size': 4, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'ESP32 / USB-C — panel front', 'template_category': 'Elektronika', 'template_description': 'Praktyczny start: obudowa ESP32 z panelem front, otworem USB-C i napisem na pokrywce.', 'front_panel_w': 44, 'front_panel_h': 18, 'front_panel_x': 0, 'front_panel_z': 15.0, 'pcb_board_w': 30, 'pcb_board_l': 55, 'pcb_board_x': 0, 'pcb_board_y': 8}), ('02_modul_zasilania_18650.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'Moduł 18650', 'case_shape': 'prostokątna', 'case_w': 66, 'case_l': 125, 'case_h': 32, 'wall_front': 2.4, 'wall_back': 2.4, 'wall_left': 2.4, 'wall_right': 2.4, 'bottom': 2.4, 'lid_th': 2.4, 'corner_style': 'round', 'corner_r': 6, 'lid_style': 'inner_rim', 'lid_gap': 0.35, 'lid_rim_h': 4.0, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': True, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 9, 'post_d': 7, 'post_h': 12, 'post_hole_d': 3.2, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': True, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': False, 'internal_dividers_x': 0, 'internal_dividers_y': 0, 'internal_divider_th': 1.6, 'internal_divider_margin': 4, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': True, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': False, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': True, 'back_panel_enabled': True, 'front_panel_mount': 'wpuszczany od przodu', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': False, 'panel_clearance': 0.25, 'panel_rail_w': 2.0, 'lid_display_enabled': False, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': False, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [{'name': 'USB-C ładowanie', 'wall': 'front', 'type': 'rounded', 'feature_mode': 'cut', 'x': 0, 'y': 0, 'z': 16, 'w': 12, 'h': 6, 'radius': 1.5, 'enabled': True}, {'name': 'włącznik', 'wall': 'back', 'type': 'rect', 'feature_mode': 'cut', 'x': 0, 'y': 0, 'z': 16, 'w': 14, 'h': 8, 'radius': 0, 'enabled': True}, {'name': 'LED', 'wall': 'front', 'type': 'circle', 'feature_mode': 'cut', 'x': 20, 'y': 0, 'z': 18, 'w': 3, 'h': 3, 'radius': 0, 'enabled': True}], 'texts': [{'text': '18650 POWER', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 24, 'z': 10, 'size': 6, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}, {'text': '+  -', 'wall': 'back', 'mode': 'engraved', 'x': 0, 'y': 0, 'z': 6, 'size': 4, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': '18650 POWER', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 24, 'z': 10, 'size': 6, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}, {'text': '+  -', 'wall': 'back', 'mode': 'engraved', 'x': 0, 'y': 0, 'z': 6, 'size': 4, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'Moduł zasilania 18650', 'template_category': 'Elektronika', 'template_description': 'Dłuższa obudowa pod ogniwo 18650, płytkę ładowania i prosty panel front.', 'front_panel_w': 48, 'front_panel_h': 20, 'front_panel_x': 0, 'front_panel_z': 16.0, 'back_panel_w': 36, 'back_panel_h': 16, 'back_panel_x': 0, 'back_panel_z': 16.0, 'pcb_board_w': 20, 'pcb_board_l': 35, 'pcb_board_x': 0, 'pcb_board_y': -34}), ('03_panel_wsuwany_od_gory_demo.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'Panel wsuwany demo', 'case_shape': 'prostokątna', 'case_w': 82, 'case_l': 100, 'case_h': 34, 'wall_front': 2.4, 'wall_back': 2.4, 'wall_left': 2.4, 'wall_right': 2.4, 'bottom': 2.4, 'lid_th': 2.4, 'corner_style': 'round', 'corner_r': 4, 'lid_style': 'inner_rim', 'lid_gap': 0.35, 'lid_rim_h': 4.0, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': True, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 9, 'post_d': 7, 'post_h': 12, 'post_hole_d': 3.2, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': True, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': False, 'internal_dividers_x': 0, 'internal_dividers_y': 0, 'internal_divider_th': 1.6, 'internal_divider_margin': 4, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': False, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': False, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': True, 'back_panel_enabled': False, 'front_panel_mount': 'wsuwany od góry', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': True, 'panel_clearance': 0.25, 'panel_rail_w': 2.2, 'lid_display_enabled': False, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': False, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [{'name': 'gniazdo DC', 'wall': 'panel_front', 'type': 'circle', 'feature_mode': 'cut', 'x': -14, 'y': 0, 'z': 17, 'w': 8, 'h': 8, 'radius': 0, 'enabled': True}, {'name': 'USB-C', 'wall': 'panel_front', 'type': 'rounded', 'feature_mode': 'cut', 'x': 8, 'y': 0, 'z': 17, 'w': 12, 'h': 6, 'radius': 1.5, 'enabled': True}, {'name': 'LED', 'wall': 'panel_front', 'type': 'circle', 'feature_mode': 'cut', 'x': 24, 'y': 0, 'z': 19, 'w': 3, 'h': 3, 'radius': 0, 'enabled': True}], 'texts': [{'text': 'SLIDE PANEL', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 20, 'z': 10, 'size': 6, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}, {'text': 'IN/OUT', 'wall': 'panel_front', 'mode': 'engraved', 'x': -3, 'y': 0, 'z': 7, 'size': 4, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': 'SLIDE PANEL', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 20, 'z': 10, 'size': 6, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}, {'text': 'IN/OUT', 'wall': 'panel_front', 'mode': 'engraved', 'x': -3, 'y': 0, 'z': 7, 'size': 4, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'Panel wsuwany od góry — demo', 'template_category': 'Panele', 'template_description': 'Szablon pokazujący poprawny panel wsuwany od góry: realny panel + osobne prowadnice.', 'front_panel_w': 52, 'front_panel_h': 22, 'front_panel_x': 0, 'front_panel_z': 17.0}), ('04_pokrywka_z_wyswietlaczem_oled.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'Pokrywka OLED', 'case_shape': 'prostokątna', 'case_w': 75, 'case_l': 95, 'case_h': 28, 'wall_front': 2.4, 'wall_back': 2.4, 'wall_left': 2.4, 'wall_right': 2.4, 'bottom': 2.4, 'lid_th': 2.4, 'corner_style': 'round', 'corner_r': 5, 'lid_style': 'inner_rim', 'lid_gap': 0.35, 'lid_rim_h': 4.0, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': True, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 9, 'post_d': 7, 'post_h': 12, 'post_hole_d': 3.2, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': True, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': False, 'internal_dividers_x': 0, 'internal_dividers_y': 0, 'internal_divider_th': 1.6, 'internal_divider_margin': 4, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': False, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': False, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': False, 'back_panel_enabled': False, 'front_panel_mount': 'wpuszczany od przodu', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': False, 'panel_clearance': 0.25, 'panel_rail_w': 2.0, 'lid_display_enabled': True, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': True, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [{'name': 'przycisk menu', 'wall': 'lid', 'type': 'circle', 'feature_mode': 'cut', 'x': -20, 'y': -24, 'z': 0, 'w': 5, 'h': 5, 'radius': 0, 'enabled': True}, {'name': 'przycisk ok', 'wall': 'lid', 'type': 'circle', 'feature_mode': 'cut', 'x': 0, 'y': -24, 'z': 0, 'w': 5, 'h': 5, 'radius': 0, 'enabled': True}, {'name': 'przycisk back', 'wall': 'lid', 'type': 'circle', 'feature_mode': 'cut', 'x': 20, 'y': -24, 'z': 0, 'w': 5, 'h': 5, 'radius': 0, 'enabled': True}], 'texts': [{'text': 'OLED', 'wall': 'lid', 'mode': 'engraved', 'x': 0, 'y': 32, 'z': 10, 'size': 6, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': 'OLED', 'wall': 'lid', 'mode': 'engraved', 'x': 0, 'y': 32, 'z': 10, 'size': 6, 'depth': 0.4, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'Pokrywka OLED / TFT', 'template_category': 'Wyświetlacze', 'template_description': 'Start pod mały wyświetlacz w pokrywce: okno, kieszeń, słupki i opis.', 'lid_display_window_enabled': True, 'lid_display_x': 0, 'lid_display_y': 10, 'lid_display_window_w': 28, 'lid_display_window_h': 15, 'lid_display_pocket_w': 36, 'lid_display_pocket_h': 24, 'lid_display_post_d': 4.5, 'lid_display_post_h': 5, 'lid_display_post_hole_d': 2, 'lid_display_post_spacing_x': 44, 'lid_display_post_spacing_y': 28}), ('05_mala_obudowa_czujnika.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'Czujnik mini', 'case_shape': 'prostokątna', 'case_w': 52, 'case_l': 70, 'case_h': 24, 'wall_front': 2.4, 'wall_back': 2.4, 'wall_left': 2.4, 'wall_right': 2.4, 'bottom': 2.4, 'lid_th': 2.4, 'corner_style': 'round', 'corner_r': 4, 'lid_style': 'inner_rim', 'lid_gap': 0.35, 'lid_rim_h': 4.0, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': True, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 7, 'post_d': 6, 'post_h': 10, 'post_hole_d': 3.2, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': True, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': False, 'internal_dividers_x': 0, 'internal_dividers_y': 0, 'internal_divider_th': 1.6, 'internal_divider_margin': 4, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': False, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': False, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': False, 'back_panel_enabled': False, 'front_panel_mount': 'wpuszczany od przodu', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': False, 'panel_clearance': 0.25, 'panel_rail_w': 2.0, 'lid_display_enabled': False, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': False, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [{'name': 'przewód', 'wall': 'back', 'type': 'rounded', 'feature_mode': 'cut', 'x': 0, 'y': 0, 'z': 12, 'w': 10, 'h': 5, 'radius': 1.2, 'enabled': True}, {'name': 'czujnik 1', 'wall': 'lid', 'type': 'circle', 'feature_mode': 'cut', 'x': -10, 'y': 8, 'z': 0, 'w': 4, 'h': 4, 'radius': 0, 'enabled': True}, {'name': 'czujnik 2', 'wall': 'lid', 'type': 'circle', 'feature_mode': 'cut', 'x': 0, 'y': 8, 'z': 0, 'w': 4, 'h': 4, 'radius': 0, 'enabled': True}, {'name': 'czujnik 3', 'wall': 'lid', 'type': 'circle', 'feature_mode': 'cut', 'x': 10, 'y': 8, 'z': 0, 'w': 4, 'h': 4, 'radius': 0, 'enabled': True}], 'texts': [{'text': 'SENSOR', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': -18, 'z': 10, 'size': 5, 'depth': 0.7, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': 'SENSOR', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': -18, 'z': 10, 'size': 5, 'depth': 0.7, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'Mała obudowa czujnika', 'template_category': 'Elektronika', 'template_description': 'Mała obudowa z otworami wentylacyjnymi/czujnika na pokrywce i jednym otworem przewodu.'}), ('06_pudelko_serwisowe_z_przegrodami.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'Organizer serwisowy', 'case_shape': 'prostokątna', 'case_w': 105, 'case_l': 145, 'case_h': 35, 'wall_front': 2.4, 'wall_back': 2.4, 'wall_left': 2.4, 'wall_right': 2.4, 'bottom': 2.4, 'lid_th': 2.4, 'corner_style': 'round', 'corner_r': 6, 'lid_style': 'inner_rim', 'lid_gap': 0.35, 'lid_rim_h': 4.0, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': False, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 9, 'post_d': 7, 'post_h': 12, 'post_hole_d': 3.2, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': False, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': True, 'internal_dividers_x': 2, 'internal_dividers_y': 1, 'internal_divider_th': 1.8, 'internal_divider_margin': 5, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': False, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': False, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': False, 'back_panel_enabled': False, 'front_panel_mount': 'wpuszczany od przodu', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': False, 'panel_clearance': 0.25, 'panel_rail_w': 2.0, 'lid_display_enabled': False, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': False, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [], 'texts': [{'text': 'PARTS', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 24, 'z': 10, 'size': 10, 'depth': 0.9, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': 'PARTS', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 24, 'z': 10, 'size': 10, 'depth': 0.9, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'Pudełko serwisowe z przegrodami', 'template_category': 'Organizer', 'template_description': 'Prostokątne pudełko z podziałem wnętrza na komórki i podpisem na pokrywce.'}), ('07_okragle_pudelko_60mm.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'Okrągłe 60 mm', 'case_shape': 'okrągła', 'case_w': 60, 'case_l': 60, 'case_h': 24, 'wall_front': 2.2, 'wall_back': 2.2, 'wall_left': 2.2, 'wall_right': 2.2, 'bottom': 2.0, 'lid_th': 2.2, 'corner_style': 'round', 'corner_r': 5, 'lid_style': 'inner_rim', 'lid_gap': 0.3, 'lid_rim_h': 4.5, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': True, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 7, 'post_d': 5.5, 'post_h': 10, 'post_hole_d': 2.2, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': True, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': False, 'internal_dividers_x': 0, 'internal_dividers_y': 0, 'internal_divider_th': 1.6, 'internal_divider_margin': 4, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': False, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': False, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': False, 'back_panel_enabled': False, 'front_panel_mount': 'wpuszczany od przodu', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': False, 'panel_clearance': 0.25, 'panel_rail_w': 2.0, 'lid_display_enabled': False, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': False, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [], 'texts': [{'text': '60 mm', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 0, 'z': 10, 'size': 7, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': '60 mm', 'wall': 'lid', 'mode': 'raised', 'x': 0, 'y': 0, 'z': 10, 'size': 7, 'depth': 0.8, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'Okrągłe pudełko 60 mm', 'template_category': 'Okrągłe', 'template_description': 'Dopracowany start okrągłej obudowy/pudełka z 4 słupkami i napisem na pokrywce.', 'round_d': 60, 'round_wall': 2.2, 'round_post_circle_d': 40, 'round_post_count': 4, 'round_lid_style': 'outer_skirt'}), ('08_okragly_organizer_90mm.caselab.json', {'_type': 'CaseLab3D_project', '_app_version': 'FIX190A', '_app_version_label': 'FIX190A TEMPLATE PANEL SAFE Z', 'template': True, 'project_title': 'Okrągły organizer', 'case_shape': 'okrągła', 'case_w': 90, 'case_l': 90, 'case_h': 32, 'wall_front': 2.4, 'wall_back': 2.4, 'wall_left': 2.4, 'wall_right': 2.4, 'bottom': 2.4, 'lid_th': 2.4, 'corner_style': 'round', 'corner_r': 5, 'lid_style': 'inner_rim', 'lid_gap': 0.3, 'lid_rim_h': 4, 'lid_rim_wall': 1.6, 'screw_type': 'M3', 'body_posts': True, 'post_position_mode': 'auto narożniki', 'body_post_mode': 'normalne z otworem', 'post_offset': 9, 'post_d': 6, 'post_h': 14, 'post_hole_d': 2.5, 'post_enabled_fl': True, 'post_enabled_fr': True, 'post_enabled_bl': True, 'post_enabled_br': True, 'lid_mount_holes': True, 'lid_posts': False, 'lid_snaps': False, 'body_snap_receivers': False, 'internal_dividers_enabled': False, 'internal_dividers_x': 0, 'internal_dividers_y': 0, 'internal_divider_th': 1.6, 'internal_divider_margin': 4, 'internal_divider_show_cell_labels': True, 'pcb_board_enabled': False, 'pcb_board_locked': False, 'pcb_edge_holder_enabled': False, 'pcb_edge_holder_2_enabled': True, 'pcb_edge_holder_side': 'front', 'front_panel_enabled': False, 'back_panel_enabled': False, 'front_panel_mount': 'wpuszczany od przodu', 'back_panel_mount': 'wpuszczany od przodu', 'front_panel_copy_holes': True, 'back_panel_copy_holes': True, 'panel_slide_lid_lock': False, 'panel_clearance': 0.25, 'panel_rail_w': 2.0, 'lid_display_enabled': False, 'lid_display_posts_enabled': True, 'lid_display_clamp_enabled': False, 'lid_display_clamp_mode': 'ramka z oknem', 'holes': [], 'texts': [{'text': 'ORGANIZER', 'wall': 'lid', 'mode': 'engraved', 'x': 0, 'y': 0, 'z': 10, 'size': 7, 'depth': 0.5, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'text_items': [{'text': 'ORGANIZER', 'wall': 'lid', 'mode': 'engraved', 'x': 0, 'y': 0, 'z': 10, 'size': 7, 'depth': 0.5, 'rotate': 0, 'font': 'Liberation Sans', 'align': 'center', 'locked': False, 'enabled': True}], 'template_name': 'Okrągły organizer 90 mm', 'template_category': 'Okrągłe', 'template_description': 'Większy okrągły start z 6 słupkami; dobry jako pudełko/organizer.', 'round_d': 90, 'round_wall': 2.4, 'round_post_circle_d': 64, 'round_post_count': 6, 'round_lid_style': 'inner_rim'})]

    try:
        existing = list(TEMPLATES_DIR.glob("*.json"))
    except Exception:
        existing = []

    for filename, data in sample_templates:
        data = dict(data)
        data.setdefault("_type", "CaseLab3D_project")
        data["_app_version"] = APP_VERSION
        data["_app_version_label"] = APP_VERSION_LABEL
        try:
            if "texts" in data and "text_items" not in data:
                data["text_items"] = data["texts"]
            if "text_items" in data and "texts" not in data:
                data["texts"] = data["text_items"]

            # Jeżeli szablon ma panel, dopilnuj pozycji Z także przy pierwszym tworzeniu.
            try:
                data = self.clamp_panel_positions_in_params(data)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            out_path = TEMPLATES_DIR / filename
            if not out_path.exists():
                io_fs.save_text(out_path, json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_refresh_project_templates(self):
    """Odświeża listę szablonów w zakładce Szablony."""
    try:
        self.ensure_templates_dir()
        if not hasattr(self, "templates_tree"):
            return
        self.templates_tree.delete(*self.templates_tree.get_children())
        files = sorted(TEMPLATES_DIR.glob("*.json"))
        for p in files:
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if data.get("_type") == "CaseLab3D_project_wrapper" and isinstance(data.get("params"), dict):
                    data = data["params"]
                name = data.get("template_name") or data.get("name") or p.stem
                category = data.get("template_category") or "Własne"
                description = data.get("template_description") or ""
                self.templates_tree.insert("", "end", iid=str(p), values=(name, category, description, p.name))
            except Exception:
                self.templates_tree.insert("", "end", iid=str(p), values=(p.stem, "Błąd", "Nie udało się odczytać JSON", p.name))
        try:
            children = self.templates_tree.get_children()
            if children:
                self.templates_tree.selection_set(children[0])
                self.templates_tree.focus(children[0])
                self.templates_tree.see(children[0])
                vals = self.templates_tree.item(children[0], "values")
                self.template_info_var.set(f"Wybrany szablon: {vals[0]} | Plik: {Path(children[0]).name}")
            else:
                self.template_info_var.set(f"Brak szablonów JSON w folderze: {TEMPLATES_DIR}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        self.log_exception("refresh_project_templates", e)
        messagebox.showerror("Szablony", str(e))

def _impl_on_template_selected(self, event=None):
    try:
        selected = self.templates_tree.selection() if hasattr(self, "templates_tree") else []
        if not selected:
            self.template_info_var.set("Brak wybranego szablonu.")
            return
        p = Path(selected[0])
        vals = self.templates_tree.item(selected[0], "values")
        self.template_info_var.set(f"Wybrany szablon: {vals[0]} | Plik: {p.name}")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_get_selected_template_path(self):
    selected = self.templates_tree.selection() if hasattr(self, "templates_tree") else []
    if not selected:
        return None
    return Path(selected[0])

def _impl_create_project_from_selected_template(self):
    """Wczytuje szablon jako NOWY projekt, bez ustawiania current_project_path."""
    p = self.get_selected_template_path()
    if not p:
        messagebox.showwarning("Szablony", "Wybierz wiersz z listy szablonów po prawej stronie. Jeśli lista jest pusta, kliknij Odśw. albo sprawdź folder szablonów.")
        return None
    try:
        params = json.loads(p.read_text(encoding="utf-8"))
        if params.get("_type") == "CaseLab3D_project_wrapper" and isinstance(params.get("params"), dict):
            params = params["params"]
        if not isinstance(params, dict):
            raise ValueError("Szablon nie zawiera poprawnego projektu JSON.")

        self.apply_params(params)
        self.undo_stack.clear()
        self.redo_stack.clear()
        try:
            self.param_value_undo_stack.clear()
            self.param_value_redo_stack.clear()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.set_current_project_path(None)
        self.current_project_name_var.set(f"nowy z szablonu: {params.get('template_name', p.stem)}")
        try:
            self.file_name_entry.delete(0, "end")
            self.file_name_entry.insert(0, safe_filename(params.get("template_name", p.stem)))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
        self.write_log(f"OK: utworzono nowy projekt z szablonu: {p.name}. Szablon nie zostanie nadpisany.")
        messagebox.showinfo(
            "Szablon wczytany",
            "Utworzono nowy projekt z szablonu.\\n\\n"
            "Oryginalny szablon nie zostanie nadpisany.\\n"
            "Przycisk Zapisz zadziała jak 'Zapisz jako'."
        )
        return p
    except Exception as e:
        self.log_exception("create_project_from_selected_template", e)
        messagebox.showerror("Szablony", str(e))
        return None

def _impl_save_current_project_as_template(self):
    """Zapisuje aktualny projekt jako nowy szablon."""
    try:
        self.ensure_templates_dir()
        default_name = self.get_base_filename() if hasattr(self, "get_base_filename") else "nowy_szablon"
        template_name = simpledialog.askstring("Nazwa szablonu", "Podaj nazwę szablonu:", initialvalue=default_name)
        if not template_name:
            return None
        category = simpledialog.askstring("Kategoria szablonu", "Podaj kategorię:", initialvalue="Własne") or "Własne"
        description = simpledialog.askstring("Opis szablonu", "Krótki opis:", initialvalue="Własny szablon CaseLab 3D") or ""

        params = self.get_clean_project_params()
        params["template"] = True
        params["template_name"] = template_name
        params["template_category"] = category
        params["template_description"] = description

        filename = safe_filename(template_name)
        if not filename.endswith(".caselab.json"):
            filename += ".caselab.json"
        out_path = TEMPLATES_DIR / filename

        if out_path.exists():
            if not messagebox.askyesno("Szablon istnieje", f"Szablon już istnieje:\\n{out_path.name}\\n\\nNadpisać?"):
                return None

        io_fs.save_text(out_path, json.dumps(params, indent=2, ensure_ascii=False), encoding='utf-8')
        self.refresh_project_templates()
        self.write_log(f"OK: zapisano szablon: {out_path}")
        messagebox.showinfo("Szablon zapisany", f"Zapisano szablon:\\n{out_path}")
        return out_path
    except Exception as e:
        self.log_exception("save_current_project_as_template", e)
        messagebox.showerror("Szablony", str(e))
        return None

def _impl_open_templates_folder(self):
    """Otwiera katalog szablonów w eksploratorze."""
    try:
        self.ensure_templates_dir()
        if sys.platform.startswith("win"):
            os.startfile(str(TEMPLATES_DIR))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(TEMPLATES_DIR)])
        else:
            subprocess.Popen(["xdg-open", str(TEMPLATES_DIR)])
        self.write_log(f"OK: otwarto folder szablonów: {TEMPLATES_DIR}")
    except Exception as e:
        self.log_exception("open_templates_folder", e)
        messagebox.showerror("Szablony", str(e))

def _impl_get_project_dialog_initialdir(self):
    """Zwraca katalog startowy dla zapisu/otwierania projektu."""
    try:
        if self.current_project_path:
            return str(Path(self.current_project_path).parent)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        io_fs.ensure_directory(PROJECTS_DIR, parents=True, exist_ok=True)
        return str(PROJECTS_DIR)
    except Exception:
        return str(Path(_main_module_file(self)).resolve().parent)

def _impl_get_clean_project_params(self):
    """Zwraca parametry projektu bez technicznych pól SCAD."""
    # FIX278W290: przed zapisem synchronizujemy obiekty zależne z aktualnymi
    # parametrami kotwic (PCB, LiPo, panele, wyświetlacz).
    try:
        _constraint_params = self.read_params()
        self.solve_project_constraints(params=_constraint_params, refresh=False, record_undo=False)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    params = self.read_params()
    for key in [
        "body_holes_scad",
        "lid_holes_scad",
        "front_panel_holes_scad",
        "back_panel_holes_scad",
        "front_panel_raised_scad",
        "back_panel_raised_scad",
        "body_raised_scad",
        "lid_raised_scad",
        "body_text_cut_scad",
        "body_text_raised_scad",
        "lid_text_cut_scad",
        "lid_text_raised_scad",
    ]:
        params.pop(key, None)

    # FIX113: jawnie dopisujemy stan przełączników LCD/TFT do pliku projektu.
    # To zabezpiecza projekt nawet wtedy, gdy starszy read_params czegoś nie zwróci.
    try:
        params["lid_display_enabled"] = bool(self.lid_display_enabled_var.get()) if hasattr(self, "lid_display_enabled_var") else bool(params.get("lid_display_enabled", False))
        params["lid_display_posts_enabled"] = bool(self.lid_display_posts_enabled_var.get()) if hasattr(self, "lid_display_posts_enabled_var") else bool(params.get("lid_display_posts_enabled", True))
        params["lid_display_clamp_enabled"] = bool(self.lid_display_clamp_enabled_var.get()) if hasattr(self, "lid_display_clamp_enabled_var") else bool(params.get("lid_display_clamp_enabled", False))
        params["lid_display_bezel_enabled"] = bool(self.lid_display_bezel_enabled_var.get()) if hasattr(self, "lid_display_bezel_enabled_var") else bool(params.get("lid_display_bezel_enabled", False))
        params["lid_display_bezel_follow_window"] = bool(self.lid_display_bezel_follow_window_var.get()) if hasattr(self, "lid_display_bezel_follow_window_var") else bool(params.get("lid_display_bezel_follow_window", True))
        params["lid_display_bezel_rim_enabled"] = bool(self.lid_display_bezel_rim_enabled_var.get()) if hasattr(self, "lid_display_bezel_rim_enabled_var") else bool(params.get("lid_display_bezel_rim_enabled", True))
        params["lid_display_clamp_mode"] = self.lid_display_clamp_mode.get() if hasattr(self, "lid_display_clamp_mode") else params.get("lid_display_clamp_mode", "ramka z oknem")
    except Exception as e:
        self.log_exception("get_clean_project_params/display_flags", e)

    for key in ["template", "template_name", "template_category", "template_description"]:
        params.pop(key, None)

    params["project_title"] = self.get_project_title() if hasattr(self, "project_title_var") else params.get("project_title", "Nowy")
    # FIX278W45: bieżący widok i kadry projektu są częścią pliku projektu.
    params["_preview_last_view"] = self.capture_main_preview_view()
    params["_preview_project_camera_bookmarks"] = dict(getattr(self, "project_preview_camera_bookmarks", {}) or {})
    # FIX278W1742G: blokady robocze podglądu są częścią projektu i snapshotu.
    # Helper zwraca wyłącznie prosty, walidowany kontrakt JSON bez obiektów Tk.
    params["_preview_element_locks"] = PreviewVisibilityContextMixin.capture_preview_lock_state(self)
    params["_assembly_warning_acceptances"] = dict(getattr(self, "project_assembly_warning_acceptances", {}) or {})
    params["_release_branch_origin"] = dict(getattr(self, "project_release_branch_origin", {}) or {})
    params["_design_variants"] = copy.deepcopy(dict(getattr(self, "project_design_variants", {}) or {}))
    params["_active_design_variant_id"] = str(getattr(self, "active_project_design_variant_id", "") or "")
    params["_print_job_history"] = copy.deepcopy(list(getattr(self, "project_print_job_history", []) or []))
    params["_assembly_instruction_progress"] = copy.deepcopy(dict(getattr(self, "project_assembly_instruction_progress", {}) or {}))
    params["_project_constraints"] = copy.deepcopy(list(getattr(self, "project_constraints", []) or []))
    # W1746B3Z1A30: trwała migawka zgodności elementów utworzonych przez
    # Kreator 2.0. Jest częścią zwykłego zapisu, wariantu, autosave i historii.
    _wizard2_manifest = getattr(self, "_wizard2_bridge_manifest", None)
    if isinstance(_wizard2_manifest, dict):
        params["_wizard2_bridge_manifest"] = copy.deepcopy(_wizard2_manifest)
    # W1746B3Z1A32: stan ponownej edycji Kreatora 2.0 jest częścią
    # zwykłego pliku projektu i historii Undo/Redo.
    _wizard2_edit_state = getattr(self, "_wizard2_edit_state", None)
    if isinstance(_wizard2_edit_state, dict):
        params["_wizard2_edit_state"] = copy.deepcopy(_wizard2_edit_state)
    params["_type"] = "CaseLab3D_project"
    params["_app_version"] = APP_VERSION
    params["_app_version_label"] = APP_VERSION_LABEL
    return params

def _impl_make_project_snapshot(self):
    """Zwraca kompletny stan projektu do historii cofania."""
    try:
        params = self.get_clean_project_params()
    except Exception:
        return None
    try:
        return json.loads(json.dumps(params, ensure_ascii=False))
    except Exception:
        return dict(params)

def _impl_push_undo_state(self, label="zmiana"):
    """Zapisuje bieżący stan przed zmianą.

    FIX278W90: jeżeli przed operacją zastosowano niezapisane pola edytora,
    używa snapshotu sprzed zastosowania formularza. Jedno Ctrl+Z cofa więc
    zarówno zmianę formularza, jak i właściwą operację.
    """
    if getattr(self, "_applying_undo_redo", False):
        return
    snapshot = getattr(self, "_pending_editor_merge_snapshot", None)
    self._pending_editor_merge_snapshot = None
    self._pending_editor_merge_context = ""
    if snapshot is None:
        snapshot = self.make_project_snapshot()
    self.push_undo_snapshot(snapshot, label)

def _impl_push_undo_snapshot(self, snapshot, label="zmiana"):
    """Dopisuje gotowy snapshot do stosu undo."""
    if snapshot is None or getattr(self, "_applying_undo_redo", False):
        return

    try:
        current_text = json.dumps(snapshot, sort_keys=True, ensure_ascii=False)
        if self.undo_stack:
            last_text = json.dumps(self.undo_stack[-1].get("snapshot"), sort_keys=True, ensure_ascii=False)
            if current_text == last_text:
                return
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self.undo_stack.append({"label": label, "snapshot": snapshot})
    if len(self.undo_stack) > self.undo_limit:
        self.undo_stack = self.undo_stack[-self.undo_limit:]
    self.redo_stack.clear()
    self.update_undo_status_bar()

def _impl_restore_project_snapshot(self, snapshot):
    """Przywraca stan projektu z historii."""
    if not snapshot:
        return False

    # Z129: apply_params() odbudowuje model z danych migawki, więc słowniki
    # otworów dostają nowe referencje. Przed podmianą zachowujemy stabilną
    # identity aktywnego otworu; po odtworzeniu odnajdziemy go po _core_id.
    # Nie przejmujemy starego focusu Treeview, gdy aktywny jest inny typ.
    active_hole_identity = None
    try:
        active_hole_identity = self._capture_active_hole_identity()
    except Exception:
        active_hole_identity = None

    self._applying_undo_redo = True
    try:
        self.apply_params(snapshot)

        if active_hole_identity is not None:
            try:
                restored_index = self._find_hole_index_by_identity(active_hole_identity)
            except Exception:
                restored_index = None
            if restored_index is not None:
                # Ustawiamy cel przed refreshem. refresh_holes_tree() sprawdzi
                # jeszcze widoczność w aktualnym filtrze i odtworzy spójnie
                # Treeview i Canvas. Formularz/capture uzupełniamy poniżej.
                self.editing_hole_index = restored_index
                self._remember_active_hole_identity(restored_index)
                self.preview_selected_element = {
                    "kind": "hole", "data": {"index": restored_index}
                }
            else:
                # Otworu nie ma w przywróconej migawce — nie wolno przejąć
                # sąsiada znajdującego się pod dawnym indeksem.
                try:
                    self._clear_active_hole_selection_state()
                except Exception:
                    self.editing_hole_index = None
                    self._active_hole_identity = None
        self.refresh_holes_tree()
        # Z130: selection_set() tłumi callback Treeview, więc sam refresh
        # nie przeładuje formularza ani celu klawiatury. Dopiero po kontroli
        # filtra można odtworzyć te warstwy, bez zmiany rzutu/kamery.
        if active_hole_identity is not None:
            index = self.editing_hole_index
            if index is not None:
                self.set_hole_fields(self.holes[index])
                self._preview_arrow_capture_active = True
                self._preview_arrow_capture_selection = {
                    "kind": "hole", "data": {"index": index}
                }
            self.update_hole_editor_context()
        if hasattr(self, "texts_tree"):
            self.refresh_texts_tree()
        self.draw_preview()
        return True
    finally:
        self._applying_undo_redo = False

def _impl_undo_project_change(self, event=None):
    """Cofa zmianę tylko wtedy, gdy projekt nie jest globalnie zablokowany."""
    # FIX278W47: skrót Ctrl+Z działa niezależnie od stanu przycisku.
    # Bez tego zabezpieczenia omijał globalną blokadę projektu.
    if bool(getattr(self, "project_edit_locked_var", None) and self.project_edit_locked_var.get()):
        try:
            self.write_log("Cofnij zablokowane: projekt jest chroniony przed zmianami.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.bell()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"

    self.commit_active_parameter_edit_for_undo()

    # FIX238T: najpierw cofamy ostatnią edycję pola parametru, np. Z kieszeni.
    if self.undo_parameter_value_change():
        return "break"

    if not self.undo_stack:
        try:
            self.write_log("Cofnij: brak wcześniejszego stanu.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"

    current = self.make_project_snapshot()
    item = self.undo_stack.pop()
    if current is not None:
        self.redo_stack.append({"label": item.get("label", "zmiana"), "snapshot": current})
        if len(self.redo_stack) > self.undo_limit:
            self.redo_stack = self.redo_stack[-self.undo_limit:]

    if self.restore_project_snapshot(item.get("snapshot")):
        self.write_log(f"Cofnięto: {item.get('label', 'zmiana')}.")
    self.update_undo_status_bar()
    return "break"

def _impl_redo_project_change(self, event=None):
    """Ponawia zmianę tylko wtedy, gdy projekt nie jest globalnie zablokowany."""
    # FIX278W47: skrót Ctrl+Y / Ctrl+Shift+Z nie może omijać blokady.
    if bool(getattr(self, "project_edit_locked_var", None) and self.project_edit_locked_var.get()):
        try:
            self.write_log("Ponów zablokowane: projekt jest chroniony przed zmianami.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.bell()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"

    # FIX238T: najpierw ponawiamy edycję pola parametru, jeśli taka była cofnięta.
    if self.redo_parameter_value_change():
        return "break"

    if not self.redo_stack:
        try:
            self.write_log("Ponów: brak stanu do ponowienia.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"

    current = self.make_project_snapshot()
    item = self.redo_stack.pop()
    if current is not None:
        self.undo_stack.append({"label": item.get("label", "zmiana"), "snapshot": current})
        if len(self.undo_stack) > self.undo_limit:
            self.undo_stack = self.undo_stack[-self.undo_limit:]

    if self.restore_project_snapshot(item.get("snapshot")):
        self.write_log(f"Ponowiono: {item.get('label', 'zmiana')}.")
    self.update_undo_status_bar()
    return "break"

def _impl_new_project(self):
    """Czyści aktualny projekt po bezpiecznym obsłużeniu niezapisanych zmian."""
    # FIX278W47: wcześniej „Nowy” mógł zastąpić projekt bez możliwości zapisania
    # bieżących zmian. Wspólny strażnik oferuje Zapisz / Odrzuć / Anuluj.
    old_project_path = getattr(self, "current_project_path", None)
    if not self.confirm_replace_current_project("utworzeniem nowego projektu"):
        return
    try:
        # R9.1C / R9.0-009: one canonical blank-project contract.  _set_defaults
        # keeps dimensions/construction values, while its R9.1C adapter switches
        # every optional feature off.  Collections come from the same Core source.
        blank = make_blank_project()
        self._set_defaults()
        self.project_core.replace_holes(blank["holes"], modified=False)
        self.project_core.replace_texts(blank["texts"], modified=False)
        self.project_core.replace_constraints([], modified=False)
        try:
            self.project_core.replace_params({"displays": blank["displays"]}, modified=False)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.editing_hole_index = None
        self._active_hole_identity = None
        self.editing_text_index = None
        self.set_current_project_path(None)
        self.project_preview_camera_bookmarks = {}
        self.project_preview_last_view = None
        self.refresh_project_preview_camera_bookmark_menu()
        self._last_saved_project_hash = None
        self.project_edit_locked_var.set(0)
        self.apply_project_edit_lock()
        self.set_project_title("Nowy")
        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)
        self.refresh_holes_tree()
        if hasattr(self, "texts_tree"):
            self.refresh_texts_tree()
        self.draw_preview()
        # Poprzedni autosave usuwamy dopiero po pomyślnym utworzeniu nowego projektu.
        self.remove_project_recovery_file(old_project_path)
        self.write_log("OK: utworzono nowy pusty projekt.")
    except Exception as e:
        self.log_exception("new_project", e)
        messagebox.showerror("Nowy", str(e))

class ProjectTemplatesHistoryController:
    """Koordynuje szablony, metadane oraz historię projektu."""

    def __init__(self, app):
        self.app = app
        _sync_app_globals(app)

    def get_project_title(self):
        _sync_app_globals(self.app)
        return _impl_get_project_title(self.app)

    def set_project_title(self, title):
        _sync_app_globals(self.app)
        return _impl_set_project_title(self.app, title)

    def apply_project_title_from_header(self):
        _sync_app_globals(self.app)
        return _impl_apply_project_title_from_header(self.app)

    def update_project_name_label(self):
        _sync_app_globals(self.app)
        return _impl_update_project_name_label(self.app)

    def set_current_project_path(self, path):
        _sync_app_globals(self.app)
        return _impl_set_current_project_path(self.app, path)

    def ensure_templates_dir(self):
        _sync_app_globals(self.app)
        return _impl_ensure_templates_dir(self.app)

    def refresh_project_templates(self):
        _sync_app_globals(self.app)
        return _impl_refresh_project_templates(self.app)

    def on_template_selected(self, event=None):
        _sync_app_globals(self.app)
        return _impl_on_template_selected(self.app, event)

    def get_selected_template_path(self):
        _sync_app_globals(self.app)
        return _impl_get_selected_template_path(self.app)

    def create_project_from_selected_template(self):
        _sync_app_globals(self.app)
        return _impl_create_project_from_selected_template(self.app)

    def save_current_project_as_template(self):
        _sync_app_globals(self.app)
        return _impl_save_current_project_as_template(self.app)

    def open_templates_folder(self):
        _sync_app_globals(self.app)
        return _impl_open_templates_folder(self.app)

    def get_project_dialog_initialdir(self):
        _sync_app_globals(self.app)
        return _impl_get_project_dialog_initialdir(self.app)

    def get_clean_project_params(self):
        _sync_app_globals(self.app)
        return _impl_get_clean_project_params(self.app)

    def make_project_snapshot(self):
        _sync_app_globals(self.app)
        return _impl_make_project_snapshot(self.app)

    def push_undo_state(self, label='zmiana'):
        _sync_app_globals(self.app)
        return _impl_push_undo_state(self.app, label)

    def push_undo_snapshot(self, snapshot, label='zmiana'):
        _sync_app_globals(self.app)
        return _impl_push_undo_snapshot(self.app, snapshot, label)

    def restore_project_snapshot(self, snapshot):
        _sync_app_globals(self.app)
        return _impl_restore_project_snapshot(self.app, snapshot)

    def undo_project_change(self, event=None):
        _sync_app_globals(self.app)
        return _impl_undo_project_change(self.app, event)

    def redo_project_change(self, event=None):
        _sync_app_globals(self.app)
        return _impl_redo_project_change(self.app, event)

    def new_project(self):
        _sync_app_globals(self.app)
        return _impl_new_project(self.app)
