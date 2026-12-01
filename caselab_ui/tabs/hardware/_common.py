"""Wspólne importy i symbole domenowe modułów zakładek sprzętowych.

R9.12I: wydzielone z nagłówka caselab_ui/tabs/hardware_tabs.py bez zmian.
Zależności konfigurowalne (CUSTOM_PRESETS_PATH, HOLE_PRESETS, Image, ...) mają
tu wartości domyślne; configure_hardware_tab_dependencies ustawia je w każdym
module części (hardware_tabs.HARDWARE_PART_MODULES).
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)

from caselab_app.ui_state_manager import io_adapter as _ui_io_adapter
io_fs = _ui_io_adapter()
import base64
import copy
import io
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from functools import wraps
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
CombinedPresetView = _domain_symbol("caselab_core.lazy_preset_library", "CombinedPresetView")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
corner_radius_exceeds_limit = _domain_symbol("caselab_core.hole_geometry_limits", "corner_radius_exceeds_limit")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
clean_definition = _domain_symbol("caselab_core.preset_library_formats", "clean_definition")
load_override_store = _domain_symbol("caselab_core.preset_library_formats", "load_override_store")
save_override_store = _domain_symbol("caselab_core.preset_library_formats", "save_override_store")
validate_definition = _domain_symbol("caselab_core.preset_library_formats", "validate_definition")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
fit_hole_to_case_outline = _domain_symbol("caselab_core.compound_preset_tools", "fit_hole_to_case_outline")
nearest_vertical_corner_target = _domain_symbol("caselab_core.compound_preset_tools", "nearest_vertical_corner_target")
vertical_corner_wrap_plan = _domain_symbol("caselab_core.compound_preset_tools", "vertical_corner_wrap_plan")
vertical_corner_wrap_group_safety_shift = _domain_symbol("caselab_core.compound_preset_tools", "vertical_corner_wrap_group_safety_shift")
vertical_corner_wrap_group_bridge_report = _domain_symbol("caselab_core.compound_preset_tools", "vertical_corner_wrap_group_bridge_report")
vertical_corner_wrap_conflict_report = _domain_symbol("caselab_core.compound_preset_tools", "vertical_corner_wrap_conflict_report")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
recess_depth_for_collar = _domain_symbol("caselab_geometry.round_switch_fit", "recess_depth_for_collar")
resolve_round_switch_params = _domain_symbol("caselab_geometry.round_switch_fit", "resolve_round_switch_params")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
LIGHTPIPE_KIND = _domain_symbol("caselab_geometry.lightpipe_insert", "LIGHTPIPE_KIND")
normalize_lightpipe_params = _domain_symbol("caselab_geometry.lightpipe_insert", "normalize_lightpipe_params")
resolve_lightpipe_params = _domain_symbol("caselab_geometry.lightpipe_insert", "resolve_lightpipe_params")
lightpipe_opening_geometry = _domain_symbol("caselab_geometry.lightpipe_insert", "opening_geometry")
wall_thickness_for_lightpipe = _domain_symbol("caselab_geometry.lightpipe_insert", "wall_thickness_for_lightpipe")
make_lightpipe_scad = _domain_symbol("caselab_geometry.lightpipe_insert", "make_lightpipe_scad")
make_lightpipe_holder_scad = _domain_symbol("caselab_geometry.lightpipe_insert", "make_lightpipe_holder_scad")
make_lightpipe_pair_scad = _domain_symbol("caselab_geometry.lightpipe_insert", "make_lightpipe_pair_scad")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
SurfaceObstacle = _domain_symbol("caselab_core.wallpaper_fill", "SurfaceObstacle")
WallpaperElement = _domain_symbol("caselab_core.wallpaper_fill", "WallpaperElement")
filter_elements_against_obstacles = _domain_symbol("caselab_core.wallpaper_fill", "filter_elements_against_obstacles")
generate_wallpaper_elements = _domain_symbol("caselab_core.wallpaper_fill", "generate_wallpaper_elements")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
EDGE_ARMOR_STYLES = _domain_symbol("caselab_core.edge_armor", "EDGE_ARMOR_STYLES")
edge_armor_style_defaults = _domain_symbol("caselab_core.edge_armor", "style_defaults")
edge_armor_body_corner_segments = _domain_symbol("caselab_core.edge_armor", "body_corner_segments")
edge_armor_lid_keepouts = _domain_symbol("caselab_core.edge_armor", "lid_keepouts")
make_edge_armor_config = _domain_symbol("caselab_core.edge_armor", "make_config")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
PANEL_SEAM_STYLES = _domain_symbol("caselab_core.panel_seams", "PANEL_SEAM_STYLES")
panel_seam_style_defaults = _domain_symbol("caselab_core.panel_seams", "style_defaults")
panel_seam_body_keepouts = _domain_symbol("caselab_core.panel_seams", "body_keepouts")
make_panel_seam_config = _domain_symbol("caselab_core.panel_seams", "make_config")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
riveted_theme_profile_names = _domain_symbol("caselab_core.riveted_theme_kit", "profile_names")
riveted_theme_profile = _domain_symbol("caselab_core.riveted_theme_kit", "theme_profile")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
normalize_tilting_display_spec = _domain_symbol("caselab_core.tilting_display_assembly", "normalize_tilting_display_spec")
fit_tilting_display_spec_to_surface = _domain_symbol("caselab_core.tilting_display_assembly", "fit_tilting_display_spec_to_surface")
tilting_display_summary = _domain_symbol("caselab_core.tilting_display_assembly", "tilting_display_summary")

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
enclosure_theme_names = _domain_symbol("caselab_core.enclosure_theme_system", "theme_names")
enclosure_theme_variants = _domain_symbol("caselab_core.enclosure_theme_system", "theme_variants")
enclosure_theme_default_variant = _domain_symbol("caselab_core.enclosure_theme_system", "default_variant")
normalize_enclosure_theme_selection = _domain_symbol("caselab_core.enclosure_theme_system", "normalize_theme_selection")
enclosure_theme_summary = _domain_symbol("caselab_core.enclosure_theme_system", "theme_summary")
enclosure_selector_preset_names = _domain_symbol("caselab_core.enclosure_theme_system", "selector_preset_names")
enclosure_selector_preset_description = _domain_symbol("caselab_core.enclosure_theme_system", "selector_preset_description")
enclosure_selector_motif_names = _domain_symbol("caselab_core.enclosure_theme_system", "selector_motif_names")
enclosure_selector_default_motif = _domain_symbol("caselab_core.enclosure_theme_system", "selector_default_motif")
enclosure_selector_motif_description = _domain_symbol("caselab_core.enclosure_theme_system", "selector_motif_description")
enclosure_selector_style_names = _domain_symbol("caselab_core.enclosure_theme_system", "selector_style_names")
enclosure_selector_default_style = _domain_symbol("caselab_core.enclosure_theme_system", "selector_default_style")
enclosure_selector_style_description = _domain_symbol("caselab_core.enclosure_theme_system", "selector_style_description")
enclosure_selector_resolve = _domain_symbol("caselab_core.enclosure_theme_system", "selector_resolve")
enclosure_selector_from_theme = _domain_symbol("caselab_core.enclosure_theme_system", "selector_from_theme")

# FIX278W804: zależności modułu i instalacja metod zgodności.
CUSTOM_PRESETS_PATH = Path("caselab3d_hole_presets.json")
PRESET_USER_PLUGIN_DIR = Path("presets/user")
PRESET_REJECTED_REPORT_PATH = Path("preset_rejected_report.txt")
PRESET_OVERRIDES_PATH = Path("caselab3d_preset_overrides.json")
ALL_HOLE_SHAPES = ()
HOLE_PRESETS = {}
PIL_AVAILABLE = False
Image = None
ImageTk = None
PARSE_FLOAT = None
POSITIVE_NUMBER = None
