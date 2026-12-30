"""Budowanie zakładek Śruby, Słupki, PCB i LiPo.

FIX278W800: kod interfejsu wydzielony z CaseLabApp bez zmiany callbacków
ani logiki geometrii.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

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


# R9.12I: części wydzielone z tego modułu. Re-eksport zachowuje stare API
# (``from caselab_ui.tabs.hardware_tabs import X``) i nazwy dla instalatora metod.
from caselab_ui.tabs.hardware import pcb_image as _hw_pcb_image
from caselab_ui.tabs.hardware.pcb_image import (  # noqa: F401
    _auto_crop_pcb_source_image,
    _build_merged_mosaic_rectangles,
    _build_native_pcb_target_ppm,
    _clear_pcb_image_render_cache,
    _draw_pcb_image_placeholder,
    _get_cached_pcb_photoimage,
    _get_native_pcb_source_rgb,
    _get_tk_pcb_decoder_grid,
    _load_pcb_image_calibrated_source,
    _normalize_tk_color,
    _parse_ppm_rgb_bytes,
    _quantize_hex_color,
    _render_pcb_image_affine,
    _render_pcb_image_canvas_mosaic,
    _render_pcb_image_canvas_mosaic_tk,
    calibrate_pcb_image_two_points,
    choose_pcb_image_file,
    clear_pcb_image_file,
    draw_pcb_image_overlay,
    reset_pcb_image_fit,
)
from caselab_ui.tabs.hardware import surface_themes as _hw_surface_themes
from caselab_ui.tabs.hardware.surface_themes import (  # noqa: F401
    _after_bulk_wallpaper_change,
    _build_riveted_skin_for_wall,
    _build_universal_display_assembly_rows,
    _build_universal_hifi_front_rows,
    _build_universal_lab_front_rows,
    _build_universal_theme_wall_rows,
    _case_theme_kit_surface_size,
    _edge_armor_after_change,
    _edge_armor_settings,
    _hifi_front_theme_elements,
    _install_tilting_tft_project_autosync,
    _lab_front_theme_elements,
    _panel_seam_after_change,
    _panel_seam_settings,
    _project_tft_dimensions_for_tilting,
    _riveted_skin_selected_walls,
    _riveted_skin_settings,
    _riveted_theme_after_change,
    _set_hole_position_fields_for_case_kit,
    _sync_tilting_display_autofit_to_ui,
    _tilting_display_theme_elements,
    _tilting_tft_mount_plan,
    _universal_theme_selected_surfaces,
    _wallpaper_element_to_hole,
    _wallpaper_existing_obstacles,
    _wallpaper_surface_size,
    _wallpaper_wall_aliases,
    add_selected_case_theme_kit,
    apply_continuous_panel_seams,
    apply_riveted_crate_theme_kit,
    apply_riveted_edge_armor,
    apply_universal_enclosure_theme,
    case_theme_kit_component_fits,
    edge_armor_apply_style_defaults,
    enclosure_selector_from_theme,  # noqa: F811 - metoda (self), nadpisuje symbol domenowy z _common
    fill_selected_wall_with_wallpaper,
    fill_selected_walls_with_riveted_skin,
    get_enclosure_selector_default_motif,
    get_enclosure_selector_default_style,
    get_enclosure_selector_motif_description,
    get_enclosure_selector_motif_names,
    get_enclosure_selector_preset_description,
    get_enclosure_selector_preset_names,
    get_enclosure_selector_style_description,
    get_enclosure_selector_style_names,
    get_hole_case_theme_kit_components,
    get_hole_case_theme_kits,
    get_universal_enclosure_theme_names,
    get_universal_enclosure_theme_variants,
    get_universal_tilting_display_spec,
    on_case_theme_kit_changed,
    on_universal_enclosure_theme_changed,
    on_wallpaper_pattern_changed,
    panel_seam_apply_style_defaults,
    refresh_case_theme_kit_values,
    refresh_universal_enclosure_theme_variants,
    remove_continuous_panel_seams,
    remove_riveted_crate_theme_kit,
    remove_riveted_edge_armor,
    remove_riveted_skin_from_selected_walls,
    remove_universal_enclosure_theme,
    resolve_enclosure_selector,
    riveted_theme_load_profile,
    sync_tilting_display_from_project,
)
from caselab_ui.tabs.hardware import child_windows as _hw_child_windows
from caselab_ui.tabs.hardware.child_windows import (  # noqa: F401
    _safe_set_child_window_state,
    apply_child_window_geometry,
    apply_preset_editor_geometry,
    get_child_window_layout_config,
    get_preset_editor_layout_config,
    save_child_window_geometry,
    save_preset_editor_geometry,
    schedule_child_window_geometry_save,
    schedule_preset_editor_geometry_save,
    setup_child_window_geometry,
)
from caselab_ui.tabs.hardware import compound_groups as _hw_compound_groups
from caselab_ui.tabs.hardware.compound_groups import (  # noqa: F401
    _apply_corner_wrap_plan_to_item,
    _clamp_compound_group_delta,
    _clamp_corner_wrap_delta_against_external_holes,
    _clear_corner_wrap_metadata,
    _compound_group_bounds,
    _compound_group_plane_fields,
    _corner_wrap_baseline_hole,
    _corner_wrap_conflict_text,
    _corner_wrap_current_bridge,
    _corner_wrap_external_body_cutouts,
    _corner_wrap_external_conflict_report,
    _corner_wrap_preset_z_layout,
    _corner_wrap_safety_context,
    _corner_wrap_scaled_move_conflict_report,
    _hardware_hole_transaction,
    _hardware_holes,
    _move_compound_group_exact,
    _note_corner_wrap_conflict,
    _reapply_active_corner_wrap_for_indices,
    _reapply_active_shape_fit_for_indices,
    _refresh_after_compound_multi_transform,
    _refresh_compound_selection_after_command,
    _repair_corner_wrap_member_z_offsets_from_preset,
    _repair_corner_wrap_prepared_from_preset,
    _selected_compound_indices_quiet,
    _selected_hole_indices_for_manual_group,
    _shape_fit_baseline_hole,
    _shift_corner_wrap_rigid_frame,
    align_selected_compound_groups,
    apply_group_delta_from_originals,
    capture_hole_group_originals,
    duplicate_selected_compound_group_array,
    duplicate_selected_compound_group_grid,
    fit_selected_compound_preset_to_outline,
    get_hole_group_id_for_index,
    get_hole_group_indices,
    get_hole_preset_instance_id_for_index,
    get_preset_instance_indices,
    get_selected_compound_group_indices,
    get_selected_compound_groups,
    get_selected_preset_instance_indices,
    group_selected_holes,
    is_hole_index_in_group,
    make_compound_group_id,
    mirror_selected_compound_group,
    restore_selected_compound_preset_corner_wrap,
    restore_selected_compound_preset_shape_fit,
    rotate_selected_compound_group_90,
    set_selected_compound_groups_exact_gap,
    set_selected_compound_preset_corner_wrap_margin,
    ungroup_selected_compound_preset,
    update_group_after_hole_field_edit,
    wrap_selected_compound_preset_around_corner,
)
from caselab_ui.tabs.hardware import module_editors as _hw_module_editors
from caselab_ui.tabs.hardware.module_editors import (  # noqa: F401
    _apply_lightpipe_params_to_group,
    _ask_lightpipe_module_parameters,
    _ask_parallel_usb_pcb_mount_parameters,
    _ask_perpendicular_pcb_mount_parameters,
    _ask_screwless_small_pcb_parameters,
    _ask_switch_module_parameters,
    _ask_universal_inside_posts_parameters,
    _commit_hardware_hole_batch,
    _fan_preset_size,
    _selected_lightpipe_context,
    _set_fan_mount_controls_from_preset,
    edit_selected_fan_module,
    edit_selected_lightpipe_module,
    edit_selected_parallel_usb_pcb_mount,
    edit_selected_perpendicular_pcb_mount,
    edit_selected_screwless_small_pcb_mount,
    edit_selected_switch_module,
    edit_selected_universal_inside_posts,
    export_selected_lightpipe_holder_stl,
    export_selected_lightpipe_insert_stl,
    open_selected_lightpipe_insert_in_openscad,
)
HARDWARE_PART_MODULES = (_hw_pcb_image, _hw_surface_themes, _hw_child_windows, _hw_compound_groups, _hw_module_editors,)
_HARDWARE_CONFIG_NAMES = ('CUSTOM_PRESETS_PATH', 'PRESET_USER_PLUGIN_DIR', 'PRESET_REJECTED_REPORT_PATH', 'PRESET_OVERRIDES_PATH', 'ALL_HOLE_SHAPES', 'HOLE_PRESETS', 'PIL_AVAILABLE', 'Image', 'ImageTk', 'PARSE_FLOAT', 'POSITIVE_NUMBER',)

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


def configure_hardware_tab_dependencies(
    *,
    custom_presets_path,
    preset_user_plugin_dir,
    preset_rejected_report_path,
    all_hole_shapes,
    hole_presets,
    pil_available=False,
    image_module=None,
    image_tk_module=None,
    parse_float_func=None,
    positive_number_func=None,
):
    """Ustaw zależności używane przez wydzielone metody sprzętowe."""
    global CUSTOM_PRESETS_PATH, PRESET_USER_PLUGIN_DIR, PRESET_REJECTED_REPORT_PATH, PRESET_OVERRIDES_PATH
    global ALL_HOLE_SHAPES, HOLE_PRESETS, PIL_AVAILABLE, Image, ImageTk
    global PARSE_FLOAT, POSITIVE_NUMBER
    CUSTOM_PRESETS_PATH = Path(custom_presets_path)
    PRESET_USER_PLUGIN_DIR = Path(preset_user_plugin_dir)
    PRESET_REJECTED_REPORT_PATH = Path(preset_rejected_report_path)
    PRESET_OVERRIDES_PATH = CUSTOM_PRESETS_PATH.with_name("caselab3d_preset_overrides.json")
    ALL_HOLE_SHAPES = tuple(all_hole_shapes)
    HOLE_PRESETS = hole_presets
    PIL_AVAILABLE = bool(pil_available)
    Image = image_module
    ImageTk = image_tk_module
    if parse_float_func is not None:
        PARSE_FLOAT = parse_float_func
    if positive_number_func is not None:
        POSITIVE_NUMBER = positive_number_func
    # R9.12I: moduły części czytają te zależności jako własne globalne nazwy.
    current = globals()
    for part in HARDWARE_PART_MODULES:
        for name in _HARDWARE_CONFIG_NAMES:
            if hasattr(part, name):
                setattr(part, name, current[name])


def parse_float(text, field_name):
    """Deleguj walidację liczby do funkcji rdzenia aplikacji."""
    if PARSE_FLOAT is None:
        raise RuntimeError("Brak zależności parse_float w hardware_tabs")
    return PARSE_FLOAT(text, field_name)


def positive_number(text, name):
    """Deleguj walidację liczby dodatniej do funkcji rdzenia aplikacji."""
    if POSITIVE_NUMBER is None:
        raise RuntimeError("Brak zależności positive_number w hardware_tabs")
    return POSITIVE_NUMBER(text, name)


def preset_editor_corner_radius_is_too_large(radius, w, h):
    """Kontrakt W1745A1: promień nie może być większy niż połowa mniejszego wymiaru."""
    return corner_radius_exceeds_limit(radius, w, h)


def install_hardware_tab_methods(app_class):
    """Podepnij wydzielone callbacki jako metody klasy aplikacji.

    W800 przeniósł je do modułu razem z konstruktorem zakładek, ale nie
    zainstalował ponownie w CaseLabApp. Instalacja zachowuje stare API.
    """
    excluded = {
        "build_hardware_tabs",
        "configure_hardware_tab_dependencies",
        "install_hardware_tab_methods",
        "parse_float",
        "positive_number",
    }
    installed = []
    # R9.12I: metody pochodzą z tego modułu i z modułów części (re-eksport).
    method_modules = {__name__, *(part.__name__ for part in HARDWARE_PART_MODULES)}
    for name, value in list(globals().items()):
        if name in excluded or not callable(value):
            continue
        # Tylko funkcje zdefiniowane w tym module lub jego częściach, z pierwszym argumentem self.
        if getattr(value, "__module__", None) not in method_modules:
            continue
        code = getattr(value, "__code__", None)
        if code is None or code.co_argcount < 1 or not code.co_varnames or code.co_varnames[0] != "self":
            continue
        setattr(app_class, name, value)
        installed.append(name)
    return tuple(installed)


def build_hardware_tabs(
    app,
    *,
    custom_presets_path,
    preset_user_plugin_dir,
    preset_rejected_report_path,
    all_hole_shapes,
    hole_presets,
    pil_available=False,
    image_module=None,
    image_tk_module=None,
    parse_float_func=None,
    positive_number_func=None,
):
    """Zbuduj strony Śruby, Słupki, PCB i LiPo na istniejących kartach aplikacji."""
    self = app
    configure_hardware_tab_dependencies(
        custom_presets_path=custom_presets_path,
        preset_user_plugin_dir=preset_user_plugin_dir,
        preset_rejected_report_path=preset_rejected_report_path,
        all_hole_shapes=all_hole_shapes,
        hole_presets=hole_presets,
        pil_available=pil_available,
        image_module=image_module,
        image_tk_module=image_tk_module,
        parse_float_func=parse_float_func,
        positive_number_func=positive_number_func,
    )
    install_hardware_tab_methods(type(app))
    # FIX270ZH: dawna przeładowana zakładka „Śruby / słupki” została
    # rozdzielona na cztery logiczne strony: Śruby, Słupki, PCB i LiPo.
    screw_frame = self.blue_label_frame(self.tab_screws, text="Śruby i otwory montażowe", padding=8)
    screw_frame.pack(anchor="nw", fill="x")

    ttk.Label(screw_frame, text="Typ śruby", width=14, anchor="w").grid(row=0, column=0, sticky="w", padx=(4, 8), pady=3)
    self.screw_type = ttk.Combobox(screw_frame, values=["M2", "M2.5", "M3"], width=10, state="readonly")
    self.screw_type.grid(row=0, column=1, sticky="w", padx=(0, 3), pady=3)
    self._add_entry(screw_frame, 1, "Średnica otworu pod śrubę", "screw_hole_d", unit="mm")
    self._add_entry(screw_frame, 2, "Średnica gniazda pod łeb śruby", "screw_head_d", unit="mm")
    self._add_entry(screw_frame, 3, "Luz montażowy pokrywki", "lid_gap", unit="mm")

    screw_buttons = ttk.Frame(self.tab_screws)
    screw_buttons.pack(anchor="w", fill="x", pady=(8, 0))
    ttk.Button(screw_buttons, text="Ustaw typowe M3", command=self.set_m3_defaults).pack(side="left", padx=(0, 6))
    ttk.Button(screw_buttons, text="Ustaw typowe M2.5", command=self.set_m25_defaults).pack(side="left", padx=(0, 6))

    screw_hint = self.blue_label_frame(self.tab_screws, text="Podpowiedzi", padding=8)
    screw_hint.pack(anchor="nw", fill="x", pady=(8, 0))
    ttk.Label(
        screw_hint,
        text=(
            "Ta zakładka zawiera wyłącznie parametry śrub i otworów montażowych. "
            "Położenia, średnice i typy słupków są w zakładce Słupki. "
            "Wymiary płytki znajdują się w PCB, a bateria i klapka w LiPo."
        ),
        wraplength=430,
        justify="left"
    ).pack(anchor="w")

    frame = self.blue_label_frame(self.tab_posts, text="Parametry słupków", padding=8)
    frame.pack(anchor="nw", fill="x")

    self.post_position_mode = tk.StringVar(value="auto narożniki")
    ttk.Label(frame, text="Sposób rozmieszczenia słupków", width=14, anchor="w").grid(row=0, column=0, sticky="w", padx=(4, 8), pady=3)
    self.post_position_mode_combo = ttk.Combobox(
        frame, textvariable=self.post_position_mode, values=["auto narożniki", "ręczne XY"], width=14, state="readonly"
    )
    self.post_position_mode_combo.grid(row=0, column=1, sticky="w", padx=(0, 3), pady=3)
    self.post_position_mode_combo.bind("<<ComboboxSelected>>", self.schedule_preview_update)

    self._add_entry(frame, 1, "Domyślna średnica słupka", "post_d", unit="mm")
    self._add_entry(frame, 2, "Domyślna wysokość słupka", "post_h", unit="mm")
    self._add_entry(frame, 3, "Odsunięcie od narożnika", "post_offset", unit="mm")

    ttk.Separator(frame, orient="horizontal").grid(row=4, column=0, columnspan=4, sticky="ew", pady=8)
    ttk.Label(frame, text="Słupki BODY", font=("TkDefaultFont", 9, "bold")).grid(row=5, column=0, sticky="w", padx=3, pady=3)
    ttk.Label(frame, text="Domyślny typ słupka", width=14, anchor="w").grid(row=6, column=0, sticky="w", padx=(4, 8), pady=3)
    self.body_post_mode = ttk.Combobox(
        frame, values=["normalne z otworem", "pełne bez otworu", "ze szczeliną PCB", "z otworem + tylna podpora"], width=14, state="readonly"
    )
    self.body_post_mode.grid(row=6, column=1, sticky="w", padx=(0, 3), pady=3)
    # FIX278W1740X: centralne wiązanie w _bind_live_preview.

    self._add_entry(frame, 7, "Średnica słupka BODY", "body_post_d", unit="mm")
    self._add_entry(frame, 8, "Wysokość słupka BODY", "body_post_h", unit="mm")
    self._add_entry(frame, 9, "Średnica otworu w słupku BODY", "body_post_hole_d", unit="mm")
    self._add_entry(frame, 10, "Szczelina PCB — szerokość", "body_post_slot_w", unit="mm")
    self._add_entry(frame, 11, "Szczelina PCB — wysokość", "body_post_slot_h", unit="mm")
    self._add_entry(frame, 12, "Szczelina PCB — głębokość", "body_post_slot_depth", unit="mm")
    self._add_entry(frame, 13, "Górna warga nad PCB", "body_post_slot_wall", unit="mm")
    self._add_entry(frame, 14, "Luz tylnej podpory nad PCB", "pcb_clip_clearance", unit="mm")
    self._add_entry(frame, 15, "Długość tylnej podpory", "pcb_clip_lip_len", unit="mm")
    self._add_entry(frame, 16, "Grubość górnej wargi podpory", "pcb_clip_lip_th", unit="mm")
    self._add_entry(frame, 17, "Szerokość tylnej podpory", "pcb_clip_lip_w", unit="mm")

    ttk.Separator(frame, orient="horizontal").grid(row=18, column=0, columnspan=4, sticky="ew", pady=(8, 4))
    ttk.Label(frame, text="Słupki LID", font=("TkDefaultFont", 9, "bold")).grid(row=19, column=0, sticky="w", padx=3, pady=3)
    self._add_entry(frame, 20, "Średnica słupka LID", "lid_post_d", unit="mm")
    self._add_entry(frame, 21, "Wysokość słupka LID", "lid_post_h", unit="mm")
    self._add_entry(frame, 22, "Średnica otworu w słupku LID", "lid_post_hole_d", unit="mm")

    self.post_enabled_fl_var = tk.IntVar(value=1)
    self.post_enabled_fr_var = tk.IntVar(value=1)
    self.post_enabled_bl_var = tk.IntVar(value=1)
    self.post_enabled_br_var = tk.IntVar(value=1)

    post_frame = self.blue_label_frame(self.tab_posts, text="Pozycje i włączanie słupków", padding=8)
    post_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    ttk.Label(post_frame, text="Słupek").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    ttk.Label(post_frame, text="Włącz").grid(row=0, column=1, sticky="w", padx=3, pady=3)
    ttk.Label(post_frame, text="X").grid(row=0, column=2, sticky="w", padx=3, pady=3)
    ttk.Label(post_frame, text="Y").grid(row=0, column=5, sticky="w", padx=3, pady=3)
    ttk.Label(post_frame, text="Typ").grid(row=0, column=8, sticky="w", padx=3, pady=3)
    for col, size in [(0, 92), (1, 46), (2, 56), (3, 24), (5, 56), (6, 24), (8, 145)]:
        post_frame.columnconfigure(col, weight=0, minsize=size)

    self.post_fl_mode = tk.StringVar(value="normalne z otworem")
    self.post_fr_mode = tk.StringVar(value="normalne z otworem")
    self.post_bl_mode = tk.StringVar(value="normalne z otworem")
    self.post_br_mode = tk.StringVar(value="normalne z otworem")

    rows = [
        ("Lewy przód", "post_fl", self.post_enabled_fl_var, self.post_fl_mode),
        ("Prawy przód", "post_fr", self.post_enabled_fr_var, self.post_fr_mode),
        ("Lewy tył", "post_bl", self.post_enabled_bl_var, self.post_bl_mode),
        ("Prawy tył", "post_br", self.post_enabled_br_var, self.post_br_mode),
    ]
    for idx, (label, key, var, mode_var) in enumerate(rows, start=1):
        ttk.Label(post_frame, text=label).grid(row=idx, column=0, sticky="w", padx=3, pady=3)
        ttk.Checkbutton(post_frame, variable=var, command=self.schedule_preview_update).grid(row=idx, column=1, sticky="w", padx=3, pady=3)
        x_entry = ttk.Entry(post_frame, width=7)
        x_entry.grid(row=idx, column=2, sticky="w", padx=(0, 1), pady=3)
        ttk.Label(post_frame, text="mm", width=3, anchor="w").grid(row=idx, column=3, sticky="w", padx=(0, 6), pady=3)
        y_entry = ttk.Entry(post_frame, width=7)
        y_entry.grid(row=idx, column=5, sticky="w", padx=(0, 1), pady=3)
        ttk.Label(post_frame, text="mm", width=3, anchor="w").grid(row=idx, column=6, sticky="w", padx=(0, 6), pady=3)
        self.entries[f"{key}_x"] = x_entry
        self.entries[f"{key}_y"] = y_entry
        combo = ttk.Combobox(
            post_frame,
            textvariable=mode_var,
            values=["normalne z otworem", "pełne bez otworu", "ze szczeliną PCB", "z otworem + tylna podpora"],
            width=14,
            state="readonly"
        )
        combo.grid(row=idx, column=8, sticky="w", padx=3, pady=3)
        combo.bind("<<ComboboxSelected>>", self.schedule_preview_update)

    # R9.9.3B: zakładki PCB/LiPo są projektowane jawnie pod stały panel 300 px.
    # Nie używamy dynamicznego reflow. Wszystkie szerokie akcje i opisy trafiają
    # do osobnych wierszy, dzięki czemu szerokość karty wyznacza klasyczny
    # układ etykieta | pole | jednostka z _add_entry().
    board_frame = self.blue_label_frame(self.tab_pcb, text="PCB — wymiary i podgląd", padding=8)
    board_frame.pack(anchor="nw", fill="x", pady=(8, 0))
    for col in range(4):
        board_frame.columnconfigure(col, weight=1 if col == 3 else 0)

    self.pcb_board_enabled_var = tk.IntVar(value=0)
    pcb_outline_check = ttk.Checkbutton(
        board_frame,
        text="Włącz obrys PCB w podglądzie",
        variable=self.pcb_board_enabled_var,
        command=self.schedule_preview_update,
    )
    pcb_outline_check.grid(row=0, column=0, columnspan=4, sticky="w", padx=3, pady=2)

    self.pcb_board_locked_var = tk.IntVar(value=0)
    pcb_lock_check = ttk.Checkbutton(
        board_frame,
        text="Zablokuj przesuwanie PCB",
        variable=self.pcb_board_locked_var,
        command=self.schedule_preview_update,
    )
    pcb_lock_check.grid(row=1, column=0, columnspan=4, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(
        pcb_lock_check,
        "Chroni obrys PCB przed przypadkowym przeciągnięciem myszą w podglądzie. "
        "Nie blokuje ręcznej zmiany wymiarów ani pozycji PCB w polach parametrów.",
    )

    ttk.Separator(board_frame, orient="horizontal").grid(
        row=2, column=0, columnspan=4, sticky="ew", padx=3, pady=(5, 4)
    )

    # Obraz referencyjny PCB.
    self.pcb_image_enabled_var = tk.IntVar(value=0)
    self.pcb_image_path_var = tk.StringVar(value="")
    pcb_image_check = ttk.Checkbutton(
        board_frame,
        text="Pokaż obraz PCB",
        variable=self.pcb_image_enabled_var,
        command=self.schedule_preview_update,
    )
    pcb_image_check.grid(row=3, column=0, columnspan=4, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(
        pcb_image_check,
        "Pokazuje wczytany obraz płytki jako pomocniczą nakładkę w podglądzie. "
        "Obraz nie jest częścią modelu STL.",
    )

    pcb_image_buttons = ttk.Frame(board_frame)
    pcb_image_buttons.grid(row=4, column=0, columnspan=4, sticky="w", padx=3, pady=(1, 4))
    pcb_image_load_button = ttk.Button(
        pcb_image_buttons,
        text="Wczytaj obraz PCB",
        command=self.choose_pcb_image_file,
    )
    pcb_image_load_button.pack(side="left", padx=(0, 4))
    pcb_image_clear_button = ttk.Button(
        pcb_image_buttons,
        text="Usuń obraz",
        command=self.clear_pcb_image_file,
    )
    pcb_image_clear_button.pack(side="left")

    self.pcb_image_fit_mode_var = tk.StringVar(value="Dopasuj do obrysu PCB")
    self.pcb_image_scale_var = tk.StringVar(value="100")
    self.pcb_image_offset_x_var = tk.StringVar(value="0")
    self.pcb_image_offset_y_var = tk.StringVar(value="0")
    self.pcb_image_rotation_var = tk.StringVar(value="0")
    self.pcb_image_opacity_var = tk.StringVar(value="70")
    self.pcb_image_auto_crop_var = tk.IntVar(value=1)
    self.pcb_image_manual_crop_enabled_var = tk.IntVar(value=0)
    self.pcb_image_manual_crop_var = tk.StringVar(value="")

    image_fit_frame = ttk.Frame(board_frame)
    image_fit_frame.grid(row=5, column=0, columnspan=4, sticky="ew", padx=3, pady=(2, 5))
    image_fit_frame.columnconfigure(0, weight=0, minsize=98)
    image_fit_frame.columnconfigure(1, weight=0)
    image_fit_frame.columnconfigure(2, weight=1)

    def _pcb_fit_label(row, text):
        ttk.Label(
            image_fit_frame,
            text=text,
            width=13,
            anchor="w",
            justify="left",
            wraplength=96,
        ).grid(row=row, column=0, sticky="w", padx=(0, 3), pady=2)

    _pcb_fit_label(0, "Sposób dopasowania")
    fit_combo = ttk.Combobox(
        image_fit_frame,
        textvariable=self.pcb_image_fit_mode_var,
        values=[
            "Dopasuj do obrysu PCB",
            "Zachowaj proporcje",
            "Wypełnij obrys PCB",
            "Rozciągnij do obrysu PCB",
        ],
        width=13,
        state="readonly",
    )
    fit_combo.grid(row=0, column=1, columnspan=2, sticky="w", pady=2)
    fit_combo.bind("<<ComboboxSelected>>", self.schedule_preview_update)

    _pcb_fit_label(1, "Skala po dopasowaniu")
    scale_entry = ttk.Entry(image_fit_frame, textvariable=self.pcb_image_scale_var, width=7)
    scale_entry.grid(row=1, column=1, sticky="w", padx=(0, 2), pady=2)
    ttk.Label(image_fit_frame, text="%").grid(row=1, column=2, sticky="w", pady=2)

    _pcb_fit_label(2, "Przezroczystość")
    opacity_entry = ttk.Entry(image_fit_frame, textvariable=self.pcb_image_opacity_var, width=7)
    opacity_entry.grid(row=2, column=1, sticky="w", padx=(0, 2), pady=2)
    ttk.Label(image_fit_frame, text="%").grid(row=2, column=2, sticky="w", pady=2)

    _pcb_fit_label(3, "Przesunięcie X")
    offset_x_entry = ttk.Entry(image_fit_frame, textvariable=self.pcb_image_offset_x_var, width=7)
    offset_x_entry.grid(row=3, column=1, sticky="w", padx=(0, 2), pady=2)
    ttk.Label(image_fit_frame, text="mm").grid(row=3, column=2, sticky="w", pady=2)

    _pcb_fit_label(4, "Przesunięcie Y")
    offset_y_entry = ttk.Entry(image_fit_frame, textvariable=self.pcb_image_offset_y_var, width=7)
    offset_y_entry.grid(row=4, column=1, sticky="w", padx=(0, 2), pady=2)
    ttk.Label(image_fit_frame, text="mm").grid(row=4, column=2, sticky="w", pady=2)

    _pcb_fit_label(5, "Obrót")
    rotation_combo = ttk.Combobox(
        image_fit_frame,
        textvariable=self.pcb_image_rotation_var,
        values=["0", "90", "180", "270"],
        width=6,
        state="readonly",
    )
    rotation_combo.grid(row=5, column=1, sticky="w", pady=2)
    rotation_combo.bind("<<ComboboxSelected>>", self.schedule_preview_update)
    ttk.Label(image_fit_frame, text="°").grid(row=5, column=2, sticky="w", pady=2)

    auto_crop_check = ttk.Checkbutton(
        image_fit_frame,
        text="Auto przytnij marginesy obrazu",
        variable=self.pcb_image_auto_crop_var,
        command=self.schedule_preview_update,
    )
    auto_crop_check.grid(row=6, column=0, columnspan=3, sticky="w", pady=(4, 2))

    pcb_fit_buttons = ttk.Frame(image_fit_frame)
    pcb_fit_buttons.grid(row=7, column=0, columnspan=3, sticky="w", pady=(3, 1))
    ttk.Button(
        pcb_fit_buttons,
        text="Dopasuj i wyzeruj",
        command=self.reset_pcb_image_fit,
    ).pack(side="left", padx=(0, 4))
    calibrate_btn = ttk.Button(
        pcb_fit_buttons,
        text="Kalibruj 2 pkt",
        command=self.calibrate_pcb_image_two_points,
    )
    calibrate_btn.pack(side="left")

    self.attach_field_tooltip(
        auto_crop_check,
        "Usuwa jednolite lub przezroczyste marginesy dookoła zdjęcia przed dopasowaniem. "
        "Dzięki temu 100% oznacza rozmiar właściwej płytki, a nie całego pliku ze zbędnym tłem.",
    )
    self.attach_field_tooltip(
        calibrate_btn,
        "Otwiera obraz PCB i pozwala kliknąć dwa przeciwległe narożniki płytki. "
        "Program użyje zaznaczonego obszaru jako właściwego obrysu PCB.",
    )

    for widget in (scale_entry, opacity_entry, offset_x_entry, offset_y_entry):
        widget.bind("<KeyRelease>", self.schedule_preview_update)
        widget.bind("<Return>", self.schedule_preview_update)
        widget.bind("<FocusOut>", self.schedule_preview_update)

    self.attach_field_tooltip(
        scale_entry,
        "Skala jest stosowana dopiero po automatycznym dopasowaniu obrazu do obrysu PCB. 100% oznacza pełne dopasowanie.",
    )
    self.attach_field_tooltip(
        opacity_entry,
        "Widoczność obrazu pomocniczego: 0% oznacza niewidoczny, 100% pełny obraz. "
        "Zalecane 55–75%, aby nadal widzieć linie techniczne.",
    )

    ttk.Separator(board_frame, orient="horizontal").grid(
        row=6, column=0, columnspan=4, sticky="ew", padx=3, pady=(5, 4)
    )
    ttk.Label(board_frame, text="Biblioteka PCB", foreground="#555555").grid(
        row=7, column=0, columnspan=4, sticky="w", padx=3, pady=(2, 2)
    )
    pcb_profile_row = ttk.Frame(board_frame)
    pcb_profile_row.grid(row=8, column=0, columnspan=4, sticky="w", padx=3, pady=2)
    self.pcb_component_profile_combo = ttk.Combobox(
        pcb_profile_row,
        textvariable=self.pcb_component_profile_var,
        values=list(self.get_pcb_component_profiles().keys()),
        width=12,
        state="readonly",
    )
    self.pcb_component_profile_combo.pack(side="left", padx=(0, 3))
    ttk.Button(
        pcb_profile_row,
        text="?",
        width=3,
        command=self.show_pcb_component_profile_details,
    ).pack(side="left", padx=(0, 3))
    ttk.Button(
        pcb_profile_row,
        text="Zastosuj",
        command=self.apply_pcb_component_profile,
    ).pack(side="left")
    ttk.Label(
        board_frame,
        textvariable=self.pcb_component_status_var,
        foreground="#666666",
        justify="left",
        wraplength=245,
    ).grid(row=9, column=0, columnspan=4, sticky="w", padx=3, pady=(0, 4))

    pcb_row = 10
    for label, key, width in [
        ("PCB X", "pcb_board_x", 10),
        ("PCB Y", "pcb_board_y", 10),
        ("PCB wysokość Z", "pcb_board_z", 10),
        ("PCB szerokość", "pcb_board_w", 8),
        ("PCB długość", "pcb_board_l", 8),
        ("PCB laminat — grubość", "pcb_board_th", 8),
        ("Elementy pod laminatem", "pcb_components_bottom_h", 8),
        ("Elementy nad laminatem", "pcb_components_top_h", 8),
        ("Strefa dodatkowa ON 0/1", "pcb_zone_top_enabled", 8),
        ("Dodatkowy zapas nad PCB", "pcb_zone_top_h", 8),
        ("Margines dodatkowej strefy", "pcb_zone_top_margin", 8),
        ("Margines słupków PCB od krawędzi", "pcb_post_edge_margin", 8),
    ]:
        self._add_entry(board_frame, pcb_row, label, key, width=width)
        pcb_row += 1

    ttk.Button(
        board_frame,
        text="Auto słupki pod PCB",
        command=self.apply_pcb_hole_posts_auto,
    ).grid(row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=(5, 2))
    pcb_row += 1
    ttk.Button(
        board_frame,
        text="2 śruby front + tylna podpora",
        command=self.apply_pcb_front_hole_back_clip_posts,
    ).grid(row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=2)
    pcb_row += 1

    ttk.Separator(board_frame, orient="horizontal").grid(
        row=pcb_row, column=0, columnspan=4, sticky="ew", padx=3, pady=(6, 4)
    )
    pcb_row += 1

    # Parametry offsetu złączy poza kreatorem.
    self.connector_offset_auto_var = tk.IntVar(value=1)
    connector_auto_check = ttk.Checkbutton(
        board_frame,
        text="Auto offset PCB ze złączy",
        variable=self.connector_offset_auto_var,
        command=self.schedule_preview_update,
    )
    connector_auto_check.grid(row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=2)
    self.attach_field_tooltip(
        connector_auto_check,
        "Automatyczne parametry do ustawiania PCB względem paneli FRONT/BACK. "
        "Użyj przycisku przeliczania po zmianie wystawania DB9/USB albo docelowych luzów.",
    )
    pcb_row += 1

    for label, key in [
        ("DB9/front wystaje", "front_connector_overhang"),
        ("USB/back wystaje", "back_connector_overhang"),
        ("Luz DB9 do FRONT", "front_connector_target_gap"),
        ("Luz USB do BACK", "back_connector_target_gap"),
    ]:
        self._add_entry(board_frame, pcb_row, label, key, width=8)
        pcb_row += 1

    ttk.Button(
        board_frame,
        text="Przelicz PCB Y / długość złączy",
        command=self.apply_connector_panel_offset_from_main,
    ).grid(row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=(5, 2))
    pcb_row += 1

    ttk.Label(
        board_frame,
        text=(
            "Offset złączy działa poza kreatorem: po zmianie pól kliknij przelicz, potem Audyt. "
            "Dla DB9 6 mm i USB-C równo z PCB zwykle zostaw luzy 1.0–1.5 mm."
        ),
        foreground="#555555",
        wraplength=245,
        justify="left",
    ).grid(row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=(3, 4))
    pcb_row += 1

    ttk.Separator(board_frame, orient="horizontal").grid(
        row=pcb_row, column=0, columnspan=4, sticky="ew", padx=3, pady=(4, 4)
    )
    pcb_row += 1
    ttk.Label(
        board_frame,
        text=(
            "Obraz PCB jest tylko pomocniczą nakładką w podglądzie. PNG/GIF działa bez Pillow; "
            "JPG/BMP wymaga Pillow. Obraz nie trafia do STL."
        ),
        foreground="#555555",
        wraplength=245,
        justify="left",
    ).grid(row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=(2, 2))
    pcb_row += 1
    ttk.Label(board_frame, text="Plik obrazu PCB:").grid(
        row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=(2, 0)
    )
    pcb_row += 1
    ttk.Label(
        board_frame,
        textvariable=self.pcb_image_path_var,
        foreground="#555555",
        wraplength=245,
        justify="left",
    ).grid(row=pcb_row, column=0, columnspan=4, sticky="w", padx=3, pady=(0, 4))

    # Uchwyt krawędziowy PCB — osobna karta, również maks. 4 kolumny.
    pcb_frame = self.blue_label_frame(self.tab_pcb, text="Uchwyt krawędziowy PCB", padding=8)
    pcb_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    self.pcb_edge_holder_enabled_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        pcb_frame,
        text="Włącz uchwyt krawędziowy PCB",
        variable=self.pcb_edge_holder_enabled_var,
        command=self.schedule_preview_update,
    ).grid(row=0, column=0, columnspan=4, sticky="w", padx=3, pady=2)

    self.pcb_edge_holder_2_enabled_var = tk.IntVar(value=1)
    ttk.Checkbutton(
        pcb_frame,
        text="Włącz drugi uchwyt PCB",
        variable=self.pcb_edge_holder_2_enabled_var,
        command=self.schedule_preview_update,
    ).grid(row=1, column=0, columnspan=4, sticky="w", padx=3, pady=2)

    ttk.Label(pcb_frame, text="Strona", width=14, anchor="w").grid(
        row=2, column=0, sticky="w", padx=(2, 2), pady=2
    )
    self.pcb_edge_holder_side = ttk.Combobox(
        pcb_frame,
        values=["front", "back", "left", "right"],
        width=8,
        state="readonly",
    )
    self.pcb_edge_holder_side.grid(row=2, column=1, sticky="w", padx=(0, 2), pady=2)

    ttk.Separator(pcb_frame, orient="horizontal").grid(
        row=3, column=0, columnspan=4, sticky="ew", pady=(5, 4)
    )
    for row, label, key in [
        (4, "Uchwyt 1 - X", "pcb_edge_holder_1_x"),
        (5, "Uchwyt 1 - Y", "pcb_edge_holder_1_y"),
        (6, "Uchwyt 1 - Z", "pcb_edge_holder_1_z"),
        (7, "Uchwyt 2 - X", "pcb_edge_holder_2_x"),
        (8, "Uchwyt 2 - Y", "pcb_edge_holder_2_y"),
        (9, "Uchwyt 2 - Z", "pcb_edge_holder_2_z"),
    ]:
        self._add_entry(pcb_frame, row, label, key, width=8)

    ttk.Separator(pcb_frame, orient="horizontal").grid(
        row=10, column=0, columnspan=4, sticky="ew", pady=(5, 4)
    )
    for row, label, key in [
        (11, "Długość uchwytów", "pcb_edge_holder_len"),
        (12, "Głębokość uchwytów", "pcb_edge_holder_depth"),
        (13, "Szczelina PCB", "pcb_edge_holder_slot_h"),
        (14, "Grubość ścianek", "pcb_edge_holder_wall"),
        (15, "Górna warga", "pcb_edge_holder_lip"),
    ]:
        self._add_entry(pcb_frame, row, label, key, width=8)

    ttk.Label(
        pcb_frame,
        text=(
            "Dla PCB 1.6 mm ustaw szczelinę zwykle 1.9–2.2 mm. "
            "Uchwyt ma dolne oparcie, tylną ściankę i górną wargę."
        ),
        foreground="#555555",
        wraplength=245,
        justify="left",
    ).grid(row=16, column=0, columnspan=4, sticky="w", padx=3, pady=(6, 4))

    # R9.9.3B: LiPo jest długą zakładką, więc zachowujemy wszystkie pola,
    # lecz rozdzielamy je nagłówkami tematycznymi. Szerokość pozostaje stała;
    # dodatkową przestrzeń obsługuje pionowy scroll zakładki.
    battery_frame = self.blue_label_frame(self.tab_lipo, text="Akumulator LiPo", padding=8)
    battery_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    def _lipo_heading(row, text):
        if row:
            ttk.Separator(battery_frame, orient="horizontal").grid(
                row=row, column=0, columnspan=4, sticky="ew", padx=3, pady=(6, 3)
            )
            row += 1
        ttk.Label(
            battery_frame,
            text=text,
            font=("TkDefaultFont", 9, "bold"),
        ).grid(row=row, column=0, columnspan=4, sticky="w", padx=3, pady=(1, 2))
        return row + 1

    lipo_row = _lipo_heading(0, "Położenie i wymiary")
    for label, key in [
        ("LiPo ON 0/1", "battery_lipo_enabled"),
        ("LiPo X", "battery_lipo_x"),
        ("LiPo Y", "battery_lipo_y"),
        ("LiPo szerokość X", "battery_lipo_w"),
        ("LiPo długość Y", "battery_lipo_l"),
        ("LiPo grubość Z", "battery_lipo_h"),
        ("Luz nad LiPo", "battery_lipo_clearance"),
    ]:
        self._add_entry(battery_frame, lipo_row, label, key, width=8)
        lipo_row += 1

    lipo_row = _lipo_heading(lipo_row, "PCB nad LiPo i ramka")
    for label, key in [
        ("Auto PCB Z nad LiPo 0/1", "battery_lipo_auto_raise_pcb"),
        ("Uchwyt/ramka LiPo 0/1", "battery_lipo_tray_enabled"),
        ("Ścianka ramki", "battery_lipo_tray_wall"),
        ("Wysokość ramki", "battery_lipo_tray_h"),
        ("Luz ramki", "battery_lipo_tray_gap"),
        ("Stopery końcowe 0/1", "battery_lipo_tray_end_stops"),
    ]:
        self._add_entry(battery_frame, lipo_row, label, key, width=8)
        lipo_row += 1

    lipo_row = _lipo_heading(lipo_row, "Kanał przewodów")
    for label, key in [
        ("Kanał przewodów 0/1", "battery_lipo_wire_channel"),
        ("Kanał W", "battery_lipo_wire_channel_w"),
        ("Kanał L", "battery_lipo_wire_channel_l"),
        ("Kanał strona", "battery_lipo_wire_channel_side"),
    ]:
        self._add_entry(battery_frame, lipo_row, label, key, width=8)
        lipo_row += 1

    lipo_row = _lipo_heading(lipo_row, "Łapki górne")
    for label, key in [
        ("Łapki górne 0/1", "battery_lipo_top_clips_enabled"),
        ("Łapka szer. wejścia", "battery_lipo_top_clip_w"),
        ("Łapka długość", "battery_lipo_top_clip_d"),
        ("Łapka grubość", "battery_lipo_top_clip_th"),
        ("Łapka luz Z", "battery_lipo_top_clip_z_gap"),
    ]:
        self._add_entry(battery_frame, lipo_row, label, key, width=8)
        lipo_row += 1

    lipo_row = _lipo_heading(lipo_row, "Klapka dolna")
    for label, key in [
        ("Klapka dolna 0/1", "battery_lipo_hatch_enabled"),
        ("Klapka margines", "battery_lipo_hatch_margin"),
        ("Klapka grubość", "battery_lipo_hatch_cover_th"),
        ("Membrana druku 0/1", "battery_lipo_print_membrane_enabled"),
        ("Membrana grubość", "battery_lipo_print_membrane_th"),
        ("Język klapki H", "battery_lipo_hatch_lip_h"),
        ("Język luz", "battery_lipo_hatch_lip_gap"),
        ("Śruby klapki 0/1", "battery_lipo_hatch_screw_enabled"),
        ("Śruba klapki Ø", "battery_lipo_hatch_screw_d"),
    ]:
        self._add_entry(battery_frame, lipo_row, label, key, width=8)
        lipo_row += 1

    lipo_row = _lipo_heading(lipo_row, "Wnęka i otwory przewodów")
    for label, key in [
        ("Wnęka LiPo 0/1", "battery_lipo_pocket_enabled"),
        ("Wnęka ścianka", "battery_lipo_pocket_wall"),
        ("Wnęka wysokość", "battery_lipo_pocket_h"),
        ("Wnęka luz", "battery_lipo_pocket_gap"),
        ("Otwory przewodów 0/1", "battery_lipo_pocket_wire_holes"),
        ("Otwór przewodów Ø", "battery_lipo_pocket_wire_hole_d"),
        ("Otwory rozstaw", "battery_lipo_pocket_wire_hole_spacing"),
        ("Otwory strona LEFT/RIGHT", "battery_lipo_pocket_wire_hole_side"),
    ]:
        self._add_entry(battery_frame, lipo_row, label, key, width=8)
        lipo_row += 1

    ttk.Button(
        battery_frame,
        text="Dopasuj PCB nad LiPo",
        command=self.apply_lipo_battery_space_from_main,
    ).grid(row=lipo_row, column=0, columnspan=4, sticky="w", padx=3, pady=(6, 2))
    lipo_row += 1
    ttk.Label(
        battery_frame,
        text=(
            "Wnęka LiPo ma domyślnie ściankę 3 mm. Otwory przewodów są tylko LEFT/RIGHT; "
            "klapka może mieć 2 otwory pod śruby."
        ),
        foreground="#555555",
        wraplength=245,
        justify="left",
    ).grid(row=lipo_row, column=0, columnspan=4, sticky="w", padx=3, pady=(2, 4))

    btn_row = ttk.Frame(self.tab_posts)
    btn_row.pack(anchor="w", fill="x", pady=(8, 0))
    ttk.Button(btn_row, text="Przelicz ręczne XY z offsetu", command=self.set_manual_post_positions_from_offset).pack(side="left", padx=(0, 6))

    hint = self.blue_label_frame(self.tab_posts, text="Zalecenia dla słupków", padding=8)
    hint.pack(anchor="nw", fill="x", pady=(8, 0))
    ttk.Label(
        hint,
        text=(
            "Tryb auto narożniki używa odsunięcia od narożnika. "
            "Tryb ręczne XY pozwala przesunąć każdy słupek osobno. "
            "Możesz też wyłączyć pojedynczy słupek, gdy koliduje z elektroniką, panelem albo otworem."
        ),
        wraplength=320,
        justify="left"
    ).pack(anchor="w")


def get_hole_presets(self):
    """Zwraca lekki widok fabrycznych presetów i pełnych presetów użytkownika."""
    return CombinedPresetView(HOLE_PRESETS, self.custom_hole_presets)

def get_hole_preset_category(self, preset_name, preset=None):
    """FIX276W: wyznacza kategorię i podkategorię presetu."""
    name = str(preset_name or "")
    preset = preset or self.get_hole_presets().get(name, {}) or {}
    roles = " ".join(str(ch.get("role", "")) for ch in preset.get("children", []) if isinstance(ch, dict))
    text = f"{name} {roles} {preset.get('note', '')}".lower()
    if name.startswith("USER:"):
        return "Użytkownika", "Własne presety"
    explicit_cat = str(preset.get("category", "") or "").strip()
    explicit_sub = str(preset.get("subcategory", "") or "").strip()
    if explicit_cat:
        return explicit_cat, (explicit_sub or "Pozostałe")
    if name == "Własny / custom":
        return "Podstawowe", "Własny kształt"
    if any(k in text for k in ("tact switch", "mikroswitch", "switch", "przycisk", "button")):
        return ("Switche i przyciski", "Okrągłe" if any(k in text for k in ("okrąg", "round")) else "Tact / prostokątne")
    if any(k in text for k in ("pcb", "płytk", "plytk", "moduł", "module", "unipost", "spcb_", "słupki inside")):
        if "usb-c pcb" in text or "usb pcb" in text:
            return "PCB i moduły", "Moduły USB-C"
        if "bez śrub" in text or "prowadnic" in text:
            return "PCB i moduły", "Prowadnice bez śrub"
        if "słup" in text or "post" in text:
            return "PCB i moduły", "Słupki i dystanse"
        return "PCB i moduły", "Uchwyty modułów"
    if any(k in text for k in ("fan", "wentyl", "honeycomb", "plaster miodu", "żaluz", "zaluz", "grill", "air_duct", "filter_")):
        if "fan" in text or "wentylator" in text:
            return "Wentylacja", "Wentylatory FAN"
        if "plaster" in text or "honeycomb" in text:
            return "Wentylacja", "Plaster miodu"
        if "żaluz" in text or "zaluz" in text or "louver" in text:
            return "Wentylacja", "Żaluzje"
        return "Wentylacja", "Kratki i szczeliny"
    if any(k in text for k in ("kabel", "przewód", "przewod", "cable", "opaska", "zip tie", "przepust", "dławik", "dlawik")):
        if "opask" in text or "zip tie" in text:
            return "Kable i przepusty", "Uchwyty pod opaski"
        if "przepust" in text or "dławik" in text or "dlawik" in text:
            return "Kable i przepusty", "Przepusty"
        return "Kable i przepusty", "Prowadzenie przewodów"
    if any(k in text for k in ("usb", "hdmi", "rj45", "db9", "d-sub", "sma", "jack", "dc ", "din 5", "mini din", "gniazdo", "złącze", "zlacze")):
        if "usb" in text: return "Złącza", "USB"
        if "db9" in text or "d-sub" in text: return "Złącza", "D-Sub / DB9"
        if "rj45" in text: return "Złącza", "RJ45"
        if "hdmi" in text: return "Złącza", "HDMI"
        if "sma" in text: return "Złącza", "SMA / antenowe"
        if "din" in text: return "Złącza", "DIN / Mini-DIN"
        return "Złącza", "Pozostałe gniazda"
    if any(k in text for k in ("m2", "m2.5", "m3", "m4", "m5", "śrub", "srub", "nakrętk", "nakretk", "insert", "wkładk", "wkladk", "counterbore", "keyhole", "ucho montaż", "ucho montaz", "podkładk", "podkladk", "nóżk", "nozk", "płozy", "plozy")):
        if "nakrętk" in text or "nakretk" in text: return "Mocowania", "Kieszenie nakrętek"
        if "insert" in text or "wkładk" in text or "wkladk" in text: return "Mocowania", "Wkładki gwintowane"
        if any(k in text for k in ("keyhole", "ucho", "nóżk", "nozk", "płozy", "plozy")): return "Mocowania", "Mocowanie obudowy"
        return "Mocowania", "Śruby i pogłębienia"
    shape = str(preset.get("type", "")).lower()
    if shape == "circle": return "Podstawowe", "Okrągłe"
    if shape in ("slot", "oval"): return "Podstawowe", "Szczeliny i owale"
    if shape in ("rect", "rounded"): return "Podstawowe", "Prostokątne"
    if shape in ("hexagon", "cross", "keyhole"): return "Podstawowe", "Specjalne kształty"
    return "Inne", "Pozostałe"


def _hole_preset_ui_config(self):
    if not isinstance(getattr(self, "app_config", None), dict):
        self.app_config = {}
    cfg = self.app_config.setdefault("hole_preset_library", {})
    if not isinstance(cfg, dict):
        cfg = {}
        self.app_config["hole_preset_library"] = cfg
    cfg.setdefault("favorites", [])
    cfg.setdefault("recent", [])
    cfg.setdefault("usage", {})
    return cfg

def get_hole_preset_favorites(self):
    cfg = self._hole_preset_ui_config()
    return set(str(x) for x in cfg.get("favorites", []) if str(x) in self.get_hole_presets())

def record_hole_preset_usage(self, preset_name):
    name = str(preset_name or "").strip()
    if not name or name == "Własny / custom":
        return
    cfg = self._hole_preset_ui_config()
    recent = [str(x) for x in cfg.get("recent", []) if str(x) != name and str(x) in self.get_hole_presets()]
    recent.insert(0, name)
    cfg["recent"] = recent[:20]
    usage = cfg.get("usage", {}) if isinstance(cfg.get("usage"), dict) else {}
    usage[name] = int(usage.get(name, 0) or 0) + 1
    cfg["usage"] = usage
    try:
        self.save_app_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.update_hole_preset_favorite_button()

def toggle_current_hole_preset_favorite(self):
    name = self.hole_preset.get() if hasattr(self, "hole_preset") else ""
    if not name or name == "Własny / custom":
        return
    cfg = self._hole_preset_ui_config()
    fav = [str(x) for x in cfg.get("favorites", []) if str(x) in self.get_hole_presets()]
    if name in fav:
        fav.remove(name)
    else:
        fav.append(name)
    cfg["favorites"] = fav
    try:
        self.save_app_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.update_hole_preset_favorite_button()
    self.refresh_hole_preset_list(keep_current=True)

def update_hole_preset_favorite_button(self):
    if not hasattr(self, "hole_preset_favorite_button"):
        return
    name = self.hole_preset.get() if hasattr(self, "hole_preset") else ""
    is_fav = name in self.get_hole_preset_favorites()
    self.hole_preset_favorite_button.configure(text=("★ Ulubiony" if is_fav else "☆ Ulubione"))

def clear_hole_preset_filters(self):
    if hasattr(self, "hole_preset_search_var"):
        self.hole_preset_search_var.set("")
    if hasattr(self, "hole_preset_category"):
        self.hole_preset_category.set("Wszystkie")
    if hasattr(self, "hole_preset_subcategory"):
        self.hole_preset_subcategory["values"] = ["Wszystkie"]
        self.hole_preset_subcategory.set("Wszystkie")
    if hasattr(self, "hole_preset_style"):
        self.hole_preset_style.set("Wszystkie")
    if hasattr(self, "hole_preset_theme"):
        self.hole_preset_theme["values"] = self.get_hole_preset_themes("Wszystkie")
        self.hole_preset_theme.set("Wszystkie")
    if hasattr(self, "hole_preset_sort"):
        self.hole_preset_sort.set("Alfabetycznie")
    self.refresh_hole_preset_list(keep_current=True)

def on_hole_preset_search_changed(self, *args):
    self.refresh_hole_preset_list(keep_current=True)

def on_hole_preset_sort_changed(self, event=None):
    cfg = self._hole_preset_ui_config()
    cfg["sort"] = self.hole_preset_sort.get() if hasattr(self, "hole_preset_sort") else "Alfabetycznie"
    try: self.save_app_config()
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.refresh_hole_preset_list(keep_current=True)

def get_hole_preset_preview_text(self, preset_name):
    preset = self.get_hole_presets().get(preset_name, {}) or {}
    if not preset:
        return "Brak pasujących presetów."
    cat, sub = self.get_hole_preset_category(preset_name, preset)
    typ = str(preset.get("type", "?"))
    feature_summary = ""
    if typ == "compound":
        children = list(preset.get('children', []) or [])
        dims = f"{len(children)} elementów"
        # W1745I: przy dekoracjach ważne jest od razu rozróżnienie, czy preset
        # wycina, graweruje czy dodaje materiał. Nie trzeba otwierać edytora,
        # aby zobaczyć charakter gotowego motywu.
        mode_labels = {"cut": "na wylot", "recess": "wgłębienia", "raised": "wypukłe"}
        modes = []
        for child in children:
            mode = str(child.get("feature_mode", "cut") or "cut").strip().lower()
            label = mode_labels.get(mode, mode)
            if label not in modes:
                modes.append(label)
        if modes:
            feature_summary = "Tryby elementów: " + ", ".join(modes)
    else:
        dims = f"{preset.get('w', '?')} × {preset.get('h', '?')} mm"
    note = str(preset.get("note", "")).strip()
    tags = [str(x) for x in (preset.get("tags", []) or []) if str(x).strip()]
    walls = [str(x) for x in (preset.get("recommended_walls", []) or []) if str(x).strip()]
    pack_name = str(preset.get("library_pack", "Fabryczny" if not str(preset_name).startswith("USER:") else "Użytkownika"))
    style_family = str(preset.get("style_family", "") or "").strip()
    design_theme = str(preset.get("design_theme", "") or "").strip()
    base = f"{cat} / {sub} • {typ} • {dims} • {pack_name}"
    extra = []
    if style_family: extra.append("Styl: " + style_family)
    if design_theme: extra.append("Motyw: " + design_theme)
    if feature_summary: extra.append(feature_summary)
    if tags: extra.append("Tagi: " + ", ".join(tags))
    if walls: extra.append("Polecane powierzchnie: " + ", ".join(walls))
    if note: extra.append(note)
    return base + (("\n" + "\n".join(extra)) if extra else "")

def get_hole_preset_categories(self):
    mapping = {}
    for name, preset in self.get_hole_presets().items():
        cat, sub = self.get_hole_preset_category(name, preset)
        mapping.setdefault(cat, set()).add(sub)
    order = ["Wszystkie", "Ulubione", "Ostatnio używane", "Podstawowe", "Złącza", "Wyświetlacze i okna", "Czujniki i optyka", "Audio i akustyka", "Zasilanie i serwis", "Switche i przyciski", "Wentylacja", "Ozdobniki", "PCB i moduły", "Tekstury ścian", "Mocowania", "Kable i przepusty", "Użytkownika", "Inne"]
    return [x for x in order if x in ("Wszystkie", "Ulubione", "Ostatnio używane") or x in mapping], mapping

def get_hole_preset_styles(self):
    """W1745J: dostępne spójne rodziny stylistyczne dla ozdobników/wentylacji."""
    found = set()
    for _name, preset in self.get_hole_presets().items():
        style = str(preset.get("style_family", "") or "").strip().upper()
        if style:
            found.add(style)
    preferred = ["CLEAN", "INDUSTRIAL", "CYBER", "RETRO", "TECH"]
    ordered = [x for x in preferred if x in found]
    ordered.extend(sorted(found - set(ordered), key=str.casefold))
    return ["Wszystkie"] + ordered

def get_hole_preset_themes(self, style="Wszystkie"):
    """W1745K: zwróć motywy zgodne z wybraną rodziną stylu."""
    wanted = str(style or "Wszystkie").strip().upper()
    found = set()
    for _name, preset in self.get_hole_presets().items():
        family = str(preset.get("style_family", "") or "").strip().upper()
        theme = str(preset.get("design_theme", "") or "").strip().upper()
        if not theme:
            continue
        if wanted != "WSZYSTKIE" and family != wanted:
            continue
        found.add(theme)
    preferred = [
        "CLEAN FLOW", "CLEAN EDGE",
        "INDUSTRIAL X", "INDUSTRIAL RIVET",
        "CYBER HEX", "CYBER CIRCUIT",
        "RETRO RADIO", "RETRO METER",
    ]
    ordered = [x for x in preferred if x in found]
    ordered.extend(sorted(found - set(ordered), key=str.casefold))
    return ["Wszystkie"] + ordered


def refresh_hole_preset_theme_values(self):
    if not hasattr(self, "hole_preset_theme"):
        return
    style = self.hole_preset_style.get() if hasattr(self, "hole_preset_style") else "Wszystkie"
    values = self.get_hole_preset_themes(style)
    current = self.hole_preset_theme.get()
    self.hole_preset_theme["values"] = values
    if current not in values:
        self.hole_preset_theme.set("Wszystkie")

def on_hole_preset_style_changed(self, event=None):
    cfg = self._hole_preset_ui_config()
    cfg["style"] = self.hole_preset_style.get() if hasattr(self, "hole_preset_style") else "Wszystkie"
    self.refresh_hole_preset_theme_values()
    self.refresh_case_theme_kit_values()
    cfg["theme"] = self.hole_preset_theme.get() if hasattr(self, "hole_preset_theme") else "Wszystkie"
    try: self.save_app_config()
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.refresh_hole_preset_list(keep_current=True)

def on_hole_preset_theme_changed(self, event=None):
    cfg = self._hole_preset_ui_config()
    cfg["theme"] = self.hole_preset_theme.get() if hasattr(self, "hole_preset_theme") else "Wszystkie"
    try: self.save_app_config()
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.refresh_hole_preset_list(keep_current=True)

def get_filtered_hole_preset_names(self):
    category = self.hole_preset_category.get() if hasattr(self, "hole_preset_category") else "Wszystkie"
    subcategory = self.hole_preset_subcategory.get() if hasattr(self, "hole_preset_subcategory") else "Wszystkie"
    style = self.hole_preset_style.get() if hasattr(self, "hole_preset_style") else "Wszystkie"
    theme = self.hole_preset_theme.get() if hasattr(self, "hole_preset_theme") else "Wszystkie"
    query = self.hole_preset_search_var.get().strip().casefold() if hasattr(self, "hole_preset_search_var") else ""
    favorites = self.get_hole_preset_favorites()
    cfg = self._hole_preset_ui_config()
    recent = [str(x) for x in cfg.get("recent", [])]
    usage = cfg.get("usage", {}) if isinstance(cfg.get("usage"), dict) else {}
    result = []
    for name, preset in self.get_hole_presets().items():
        cat, sub = self.get_hole_preset_category(name, preset)
        if category == "Ulubione" and name not in favorites:
            continue
        if category == "Ostatnio używane" and name not in recent:
            continue
        if category not in ("Wszystkie", "Ulubione", "Ostatnio używane") and cat != category:
            continue
        if subcategory != "Wszystkie" and sub != subcategory:
            continue
        preset_style = str(preset.get("style_family", "") or "").strip().upper()
        if style != "Wszystkie" and preset_style != str(style).upper():
            continue
        preset_theme = str(preset.get("design_theme", "") or "").strip().upper()
        if theme != "Wszystkie" and preset_theme != str(theme).upper():
            continue
        tags = " ".join(str(x) for x in (preset.get("tags", []) or []))
        hay = f"{name} {cat} {sub} {preset.get('type','')} {preset.get('note','')} {preset_style} {preset_theme} {tags}".casefold()
        if query and query not in hay:
            continue
        result.append(name)
    sort_mode = self.hole_preset_sort.get() if hasattr(self, "hole_preset_sort") else "Alfabetycznie"
    if category == "Ostatnio używane" or sort_mode == "Ostatnio używane":
        pos = {name: i for i, name in enumerate(recent)}
        result.sort(key=lambda n: (pos.get(n, 999999), n.casefold()))
    elif sort_mode == "Najczęściej używane":
        result.sort(key=lambda n: (-int(usage.get(n, 0) or 0), n.casefold()))
    else:
        result.sort(key=str.casefold)
    return result

def on_hole_preset_category_changed(self, event=None):
    _, mapping = self.get_hole_preset_categories()
    category = self.hole_preset_category.get() if hasattr(self, "hole_preset_category") else "Wszystkie"
    subs = ["Wszystkie"] if category in ("Wszystkie", "Ulubione", "Ostatnio używane") else ["Wszystkie"] + sorted(mapping.get(category, set()), key=str.casefold)
    self.hole_preset_subcategory["values"] = subs
    if self.hole_preset_subcategory.get() not in subs:
        self.hole_preset_subcategory.set("Wszystkie")
    cfg = self._hole_preset_ui_config()
    cfg["category"] = category
    try: self.save_app_config()
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.refresh_hole_preset_list(keep_current=True)

def on_hole_preset_subcategory_changed(self, event=None):
    self.refresh_hole_preset_list(keep_current=True)

def refresh_hole_preset_list(self, keep_current=True):
    """Odświeża filtrowaną listę presetów w comboboxie."""
    if not hasattr(self, "hole_preset"):
        return
    current = self.hole_preset.get() if keep_current else "Własny / custom"
    values = self.get_filtered_hole_preset_names()
    self.hole_preset["values"] = values
    if current in values:
        self.hole_preset.set(current)
    elif "Własny / custom" in values:
        self.hole_preset.set("Własny / custom")
    elif values:
        self.hole_preset.set(values[0])
    else:
        self.hole_preset.set("")
    self.update_hole_preset_favorite_button()
    if hasattr(self, "hole_preset_count_label"):
        self.hole_preset_count_label.configure(text=f"Presetów: {len(values)}")
    if hasattr(self, "hole_preset_note"):
        self.hole_preset_note.configure(text=self.get_hole_preset_preview_text(self.hole_preset.get()))

def load_custom_hole_presets(self):
    """W1745E: wczytaj USER, pluginy oraz trwałe nadpisania gotowej biblioteki.

    Kolejność jest celowa: starszy plik USER -> pluginy -> lokalne override.
    Dzięki temu edycja gotowego presetu lub pluginu w Menedżerze biblioteki
    ma najwyższy priorytet, ale plik źródłowy pozostaje nietknięty i można
    użyć „Przywróć źródłowy/fabryczny”.
    """
    self.custom_hole_presets = {}
    self.preset_plugin_issues = []

    # Zgodność ze starszym pojedynczym plikiem caselab3d_hole_presets.json.
    try:
        if CUSTOM_PRESETS_PATH.exists():
            data = json.loads(CUSTOM_PRESETS_PATH.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                for raw_key, raw_preset in data.items():
                    if not isinstance(raw_preset, dict):
                        continue
                    key = str(raw_key or "").strip()
                    user_key = key if key.startswith("USER: ") else f"USER: {key}"
                    preset = clean_definition(raw_preset)
                    ptype = str(preset.get("type", "rect") or "rect")
                    if ptype == "compound":
                        children = preset.get("children", [])
                        if not isinstance(children, list) or not children:
                            continue
                        preset.update({"grouped": bool(preset.get("grouped", True))})
                    elif ptype not in ALL_HOLE_SHAPES:
                        continue
                    preset.setdefault("name", user_key.replace("USER: ", "", 1))
                    preset.setdefault("w", 10.0)
                    preset.setdefault("h", 5.0)
                    preset.setdefault("radius", 0.0)
                    preset.setdefault("note", "Własny preset użytkownika.")
                    preset.setdefault("category", "Użytkownika")
                    preset.setdefault("subcategory", "Własne presety")
                    preset.setdefault("tags", [])
                    preset.setdefault("recommended_walls", [])
                    preset.setdefault("library_pack", "USER")
                    preset["_legacy_user_preset"] = True
                    self.custom_hole_presets[user_key] = preset
    except Exception as exc:
        self.preset_plugin_issues.append({"path": str(CUSTOM_PRESETS_PATH), "code": "LEGACY_USER_FILE", "message": str(exc)})

    # Deklaratywne pluginy USER. Wadliwy plik nie blokuje pozostałych.
    try:
        result = self.preset_plugin_manager.scan()
        for key, preset in result.presets.items():
            self.custom_hole_presets[key] = preset
        self.preset_plugin_issues.extend(
            {"path": i.path, "code": i.code, "message": i.message, "preset_id": i.preset_id}
            for i in result.issues
        )
        self.preset_plugin_manager.write_rejected_report(PRESET_REJECTED_REPORT_PATH)
    except Exception as exc:
        self.preset_plugin_issues.append({"path": str(PRESET_USER_PLUGIN_DIR), "code": "PLUGIN_SCAN", "message": str(exc)})

    # W1745E: lokalne, trwałe nadpisania gotowych presetów. Klucz pozostaje
    # dokładnie taki sam jak w źródle, dlatego CombinedPresetView zwraca
    # nadpisanie zamiast fabrycznej/pluginowej definicji.
    try:
        for key, definition in load_override_store(PRESET_OVERRIDES_PATH).items():
            preset = clean_definition(definition)
            errors = validate_definition(key, preset, allowed_shapes=ALL_HOLE_SHAPES)
            if errors:
                self.preset_plugin_issues.append({
                    "path": str(PRESET_OVERRIDES_PATH),
                    "code": "LIBRARY_OVERRIDE",
                    "message": "; ".join(errors),
                    "preset_id": str(preset.get("preset_id", "") or ""),
                })
                continue
            preset["_library_override"] = True
            self.custom_hole_presets[str(key)] = preset
    except Exception as exc:
        self.preset_plugin_issues.append({"path": str(PRESET_OVERRIDES_PATH), "code": "LIBRARY_OVERRIDE_FILE", "message": str(exc)})

    # Każda definicja ma stabilne ID niezależne od instancji w projekcie.
    try:
        for key, preset in self.custom_hole_presets.items():
            if isinstance(preset, dict):
                self.project_core.presets.ensure_definition_id(key, preset)
        self.project_core.presets.presets = self.get_hole_presets()
        if hasattr(self, "project_controller"):
            self.project_controller.core.presets.presets = self.get_hole_presets()
    except Exception as exc:
        self.preset_plugin_issues.append({"path": "preset-library-editor", "code": "PRESET_ID", "message": str(exc)})

def reload_user_preset_plugins(self, show_message=True):
    """Ponownie skanuje presets/user bez restartu programu."""
    try:
        self.preset_plugin_manager.invalidate()
        self.load_custom_hole_presets()
        self.project_core.presets.presets = self.get_hole_presets()
        if hasattr(self, "project_controller"):
            self.project_controller.core.presets.presets = self.get_hole_presets()
        self.refresh_hole_preset_list(keep_current=True)
        diag = self.preset_plugin_manager.diagnostics()
        self.write_log(f"Pluginy presetów USER: pliki={diag['files_scanned']}, zaakceptowane={diag['accepted']}, odrzucone={diag['rejected']}")
        if show_message:
            messagebox.showinfo("Pluginy presetów USER", f"Przeładowano bibliotekę bez restartu.\n\nZaakceptowane presety: {diag['accepted']}\nOdrzucone pliki/presety: {diag['rejected']}\n\nKatalog:\n{PRESET_USER_PLUGIN_DIR}", parent=self)
        return diag
    except Exception as exc:
        if show_message:
            messagebox.showerror("Błąd pluginów presetów", str(exc), parent=self)
        return None

def open_user_preset_plugin_folder(self):
    """Otwiera katalog pluginów USER w systemowym menedżerze plików."""
    io_fs.ensure_directory(PRESET_USER_PLUGIN_DIR, parents=True, exist_ok=True)
    try:
        if os.name == "nt":
            os.startfile(str(PRESET_USER_PLUGIN_DIR))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(PRESET_USER_PLUGIN_DIR)])
        else:
            subprocess.Popen(["xdg-open", str(PRESET_USER_PLUGIN_DIR)])
    except Exception as exc:
        messagebox.showinfo("Katalog pluginów", f"Katalog pluginów USER:\n{PRESET_USER_PLUGIN_DIR}\n\nNie udało się otworzyć automatycznie:\n{exc}", parent=self)

def show_rejected_preset_plugins(self):
    """Pokazuje raport błędnych pluginów bez blokowania poprawnych presetów."""
    try:
        self.preset_plugin_manager.write_rejected_report(PRESET_REJECTED_REPORT_PATH)
        content = PRESET_REJECTED_REPORT_PATH.read_text(encoding="utf-8")
    except Exception as exc:
        content = f"Nie udało się utworzyć raportu:\n{exc}"
    win = tk.Toplevel(self)
    win.title("Presety odrzucone — W490")
    win.geometry("820x520")
    win.transient(self)
    box = tk.Text(win, wrap="word", font=("Consolas", 10))
    box.pack(fill="both", expand=True, padx=10, pady=10)
    box.insert("1.0", content)
    box.configure(state="disabled")
    ttk.Button(win, text="Zamknij", command=win.destroy).pack(pady=(0,10))

def save_custom_hole_presets(self):
    """W1745E: zapisz USER i nadpisania gotowej biblioteki oddzielnie.

    ``caselab3d_hole_presets.json`` pozostaje kompatybilnym magazynem USER.
    ``caselab3d_preset_overrides.json`` przechowuje edycje gotowych presetów
    pod ich oryginalnymi kluczami, dzięki czemu można je później przywrócić.
    """
    user_data = {}
    overrides = {}
    for key, preset in self.custom_hole_presets.items():
        if not isinstance(preset, dict):
            continue
        is_override = bool(preset.get("_library_override", False))
        is_plugin = bool(preset.get("_plugin_path"))
        if is_override:
            overrides[str(key)] = clean_definition(preset)
            continue
        if is_plugin:
            # Źródłowy plugin zarządza własnym plikiem. Edycja przez W1745E
            # staje się override, więc nie trafia w tę gałąź.
            continue
        if not str(key).startswith("USER: "):
            # Zachowaj bezpieczeństwo dla nietypowego wpisu stworzonego przez
            # wcześniejsze wersje: potraktuj go jako lokalne nadpisanie.
            overrides[str(key)] = clean_definition(preset)
            continue
        clean_key = str(key).replace("USER: ", "", 1)
        item = clean_definition(preset)
        item["library_pack"] = str(item.get("library_pack", "USER") or "USER")
        item["preset_id"] = self.project_core.presets.ensure_definition_id(key, preset)
        if item.get("type") == "compound":
            item["grouped"] = bool(preset.get("grouped", True))
        user_data[clean_key] = item

    io_fs.ensure_directory(CUSTOM_PRESETS_PATH.parent, parents=True, exist_ok=True)
    io_fs.save_text(CUSTOM_PRESETS_PATH, json.dumps(user_data, indent=2, ensure_ascii=False), encoding='utf-8')
    save_override_store(PRESET_OVERRIDES_PATH, overrides)

    try:
        self.project_core.presets.presets = self.get_hole_presets()
        if hasattr(self, "project_controller"):
            self.project_controller.core.presets.presets = self.get_hole_presets()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def export_custom_hole_presets(self):
    """Eksportuje starszy JSON wyłącznie z lokalnymi presetami USER."""
    legacy_user_presets = {
        k: v for k, v in self.custom_hole_presets.items()
        if str(k).startswith("USER: ") and isinstance(v, dict)
        and not v.get("_plugin_path") and not v.get("_library_override")
    }
    if not legacy_user_presets:
        messagebox.showinfo("Brak presetów", "Nie ma lokalnych presetów USER do starszego eksportu JSON.")
        return

    path = filedialog.asksaveasfilename(
        title="Eksportuj własne presety",
        defaultextension=".json",
        filetypes=[("JSON", "*.json"), ("Wszystkie pliki", "*.*")]
    )
    if not path:
        return

    data = {}
    for key, preset in legacy_user_presets.items():
        clean_key = key.replace("USER: ", "", 1)
        item = {
            "name": preset.get("name", clean_key),
            "type": preset.get("type", "rect"),
            "w": preset.get("w", 10),
            "h": preset.get("h", 5),
            "radius": preset.get("radius", 0),
            "note": preset.get("note", "Własny preset użytkownika."),
            "category": preset.get("category", "Użytkownika"),
            "subcategory": preset.get("subcategory", "Własne presety"),
            "tags": list(preset.get("tags", []) or []),
            "recommended_walls": list(preset.get("recommended_walls", []) or []),
            "library_pack": preset.get("library_pack", "USER"),
            "preset_id": self.project_core.presets.ensure_definition_id(key, preset),
            "derived_from_preset_id": str(preset.get("derived_from_preset_id", "") or ""),
            "derived_from_preset_name": str(preset.get("derived_from_preset_name", "") or ""),
        }
        if preset.get("type") == "compound":
            item["children"] = preset.get("children", [])
            # W1745A: nie gubimy informacji, czy definicja złożona ma zachowywać grupę.
            item["grouped"] = bool(preset.get("grouped", True))
        data[clean_key] = item

    try:
        io_fs.save_text(Path(path), json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    except Exception as e:
        messagebox.showerror("Błąd eksportu", str(e))
        return

    self.write_log(f"Eksportowano presety USER: {path}")
    messagebox.showinfo("Eksport zakończony", f"Zapisano presety do pliku:\n{path}")

def import_custom_hole_presets(self):
    """Importuje presety USER z pliku JSON i dopisuje je do lokalnej biblioteki."""
    path = filedialog.askopenfilename(
        title="Importuj własne presety",
        filetypes=[("JSON", "*.json"), ("Wszystkie pliki", "*.*")]
    )
    if not path:
        return

    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Plik JSON musi zawierać słownik presetów.")
    except Exception as e:
        messagebox.showerror("Błąd importu", str(e))
        return

    imported = 0
    skipped = 0

    for key, preset in data.items():
        if not isinstance(preset, dict):
            skipped += 1
            continue

        preset_type = preset.get("type", "rect")
        user_key = f"USER: {key}"

        try:
            if preset_type == "compound":
                children = preset.get("children", [])
                if not isinstance(children, list) or not children:
                    skipped += 1
                    continue
                self.custom_hole_presets[user_key] = {
                    "name": str(preset.get("name", key)),
                    "type": "compound",
                    "w": float(preset.get("w", 10)),
                    "h": float(preset.get("h", 5)),
                    "radius": float(preset.get("radius", 0)),
                    "note": str(preset.get("note", "Importowany preset złożony.")),
                    "category": str(preset.get("category", "Użytkownika")),
                    "subcategory": str(preset.get("subcategory", "Własne presety")),
                    "tags": list(preset.get("tags", []) or []),
                    "recommended_walls": list(preset.get("recommended_walls", []) or []),
                    "library_pack": str(preset.get("library_pack", "USER")),
                    "grouped": bool(preset.get("grouped", True)),
                    "children": children,
                }
            else:
                if preset_type not in ALL_HOLE_SHAPES:
                    skipped += 1
                    continue
                self.custom_hole_presets[user_key] = {
                    "name": str(preset.get("name", key)),
                    "type": str(preset_type),
                    "w": float(preset.get("w", 10)),
                    "h": float(preset.get("h", 5)),
                    "radius": float(preset.get("radius", 0)),
                    "note": str(preset.get("note", "Importowany preset użytkownika.")),
                    "category": str(preset.get("category", "Użytkownika")),
                    "subcategory": str(preset.get("subcategory", "Własne presety")),
                    "tags": list(preset.get("tags", []) or []),
                    "recommended_walls": list(preset.get("recommended_walls", []) or []),
                    "library_pack": str(preset.get("library_pack", "USER")),
                }

            loaded_preset = self.custom_hole_presets[user_key]
            if str(preset.get("preset_id", "") or "").strip():
                loaded_preset["preset_id"] = str(preset.get("preset_id")).strip()
            if str(preset.get("derived_from_preset_id", "") or "").strip():
                loaded_preset["derived_from_preset_id"] = str(preset.get("derived_from_preset_id")).strip()
            if str(preset.get("derived_from_preset_name", "") or "").strip():
                loaded_preset["derived_from_preset_name"] = str(preset.get("derived_from_preset_name")).strip()
            self.project_core.presets.ensure_definition_id(user_key, loaded_preset)
            imported += 1
        except Exception:
            skipped += 1

    try:
        self.save_custom_hole_presets()
    except Exception as e:
        messagebox.showerror("Błąd zapisu po imporcie", str(e))
        return

    self.project_core.presets.presets = self.get_hole_presets()
    if hasattr(self, "project_controller"):
        self.project_controller.core.presets.presets = self.get_hole_presets()
    self.refresh_hole_preset_list(keep_current=False)
    if hasattr(self, "hole_preset_note"):
        self.hole_preset_note.configure(text=f"Import presetów: dodano {imported}, pominięto {skipped}.")
    self.write_log(f"Import presetów USER: dodano {imported}, pominięto {skipped}")
    messagebox.showinfo("Import zakończony", f"Dodano: {imported}\nPominięto: {skipped}")

def open_preset_editor(self, initial_preset=None):
    """W1745E: otwiera pełny Menedżer biblioteki presetów.

    Zachowujemy historyczną nazwę callbacku, aby przycisk „Edytor presetów”
    i starsze skróty nie wymagały migracji.
    """
    from caselab_ui.preset_library_editor import open_preset_library_editor
    if initial_preset is None:
        try:
            initial_preset = self.hole_preset.get()
        except Exception:
            initial_preset = None
    return open_preset_library_editor(
        self,
        all_shapes=ALL_HOLE_SHAPES,
        builtin_library=HOLE_PRESETS,
        initial_preset=initial_preset,
    )

def open_selected_preset_instance_editor(self):
    """W1745G: otwiera zaznaczoną instancję/grupę bezpośrednio w projektancie."""
    try:
        indices=list(self.get_selected_hole_indices())
    except Exception:
        indices=[]
    if not indices:
        try:
            idx=self.get_selected_hole_index()
            if idx is not None: indices=[int(idx)]
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if not indices:
        messagebox.showwarning("Edytuj preset z projektu", "Zaznacz otwór należący do presetu lub grupę.", parent=self)
        return None
    # Jeden człon oznacza całą logiczną instancję.  Przy ręcznym multi-select
    # zachowujemy zaznaczenie, o ile wszystkie elementy należą do tej samej grupy.
    seed=self.holes[indices[0]] if 0 <= indices[0] < len(self.holes) else {}
    instance_id=str(seed.get("preset_instance_id", "") or "")
    group_id=str(seed.get("group_id", "") or "")
    if instance_id:
        expanded=list(self.get_preset_instance_indices(instance_id))
        if expanded: indices=expanded
    elif group_id:
        expanded=list(self.get_hole_group_indices(group_id))
        if expanded: indices=expanded
    if not indices:
        return None
    from caselab_ui.preset_library_editor import open_preset_library_editor
    return open_preset_library_editor(
        self,
        all_shapes=ALL_HOLE_SHAPES,
        builtin_library=HOLE_PRESETS,
        initial_preset=str(seed.get("preset_source_name", "") or ""),
        project_instance_indices=indices,
    )

def save_current_hole_as_preset(self):
    """Zapisuje aktualne pola otworu jako własny preset."""
    try:
        hole = self.read_hole_fields()
    except Exception as e:
        messagebox.showerror("Nie można zapisać presetu", str(e))
        return

    preset_name = hole["name"].strip() or "Moj preset"
    key = f"USER: {preset_name}"
    self.custom_hole_presets[key] = {
        "name": preset_name,
        "type": hole["type"],
        "w": hole["w"],
        "h": hole["h"],
        "radius": hole["radius"],
        "note": "Własny preset użytkownika zapisany z pól otworu.",
    }
    self.project_core.presets.ensure_definition_id(key, self.custom_hole_presets[key])

    try:
        self.save_custom_hole_presets()
    except Exception as e:
        messagebox.showerror("Błąd zapisu presetu", str(e))
        return

    self.refresh_hole_preset_list(keep_current=False)
    self.hole_preset.set(key)
    if hasattr(self, "hole_preset_note"):
        self.hole_preset_note.configure(text="Zapisano własny preset użytkownika.")
    self.write_log(f"Zapisano własny preset otworu: {preset_name}")

def save_selected_hole_as_preset(self):
    """Zapisuje zaznaczony otwór z tabeli jako własny preset."""
    index = self.get_selected_hole_index()
    if index is None:
        messagebox.showwarning(
            "Brak zaznaczenia",
            "Najpierw zaznacz otwór w tabeli Lista otworów."
        )
        return

    if index < 0 or index >= len(self.holes):
        messagebox.showwarning("Błąd", "Nieprawidłowy indeks zaznaczonego otworu.")
        return

    hole = self.holes[index]
    preset_name = str(hole.get("name", "Moj preset")).strip() or "Moj preset"
    key = f"USER: {preset_name}"

    self.custom_hole_presets[key] = {
        "name": preset_name,
        "type": hole.get("type", "rect"),
        "w": float(hole.get("w", 10)),
        "h": float(hole.get("h", 5)),
        "radius": float(hole.get("radius", 0)),
        "note": (
            "Własny preset zapisany z zaznaczonego otworu listy. "
            "Pozycja X/Y/Z nie jest zapisywana, bo preset ma być wielokrotnego użytku."
        ),
        "derived_from_preset_id": str(hole.get("preset_source_id", "") or ""),
        "derived_from_preset_name": str(hole.get("preset_source_name", "") or ""),
    }
    self.project_core.presets.ensure_definition_id(key, self.custom_hole_presets[key])

    try:
        self.save_custom_hole_presets()
    except Exception as e:
        messagebox.showerror("Błąd zapisu presetu", str(e))
        return

    self.refresh_hole_preset_list(keep_current=False)
    self.hole_preset.set(key)
    if hasattr(self, "hole_preset_note"):
        self.hole_preset_note.configure(text="Zapisano preset z zaznaczonego otworu listy.")
    self.write_log(f"Zapisano preset z listy otworów: {preset_name}")

def save_selected_holes_as_compound_preset(self):
    """Zapisuje kilka zaznaczonych otworów z tabeli jako jeden preset złożony."""
    try:
        selected = list(self.holes_tree.selection())
        indices = sorted(int(item) for item in selected if str(item).isdigit())
    except Exception:
        indices = []

    indices = [i for i in indices if 0 <= i < len(self.holes)]
    if len(indices) < 2:
        messagebox.showwarning(
            "Za mało otworów",
            "Zaznacz co najmniej dwa otwory w tabeli Lista otworów.\n"
            "Do zaznaczania kilku pozycji użyj Ctrl albo Shift."
        )
        return

    selected_holes = [self.holes[i] for i in indices]
    walls = {h.get("wall", "front") for h in selected_holes}
    if len(walls) > 1:
        messagebox.showwarning(
            "Różne ściany",
            "Preset złożony zapisz z otworów znajdujących się na tej samej ścianie."
        )
        return

    wall = selected_holes[0].get("wall", "front")
    preset_name = simpledialog.askstring(
        "Nazwa presetu złożonego",
        "Podaj nazwę nowego presetu złożonego:",
        initialvalue="Moj komplet otworow",
        parent=self
    )
    if not preset_name:
        return
    preset_name = preset_name.strip() or "Moj komplet otworow"

    # Ustalamy środek kompletu. Przy późniejszym dodawaniu:
    # - front/back: pole X przesuwa poziomo, pole Z przesuwa wysokość,
    # - left/right: pole Y przesuwa poziomo, pole Z przesuwa wysokość,
    # - lid: pola X/Y przesuwają komplet na pokrywce.
    if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
        center_h = sum(float(h.get("x", 0)) for h in selected_holes) / len(selected_holes)
        center_v = sum(float(h.get("z", 0)) for h in selected_holes) / len(selected_holes)
    elif wall in ["left", "left_inside", "right", "right_inside"]:
        center_h = sum(float(h.get("y", 0)) for h in selected_holes) / len(selected_holes)
        center_v = sum(float(h.get("z", 0)) for h in selected_holes) / len(selected_holes)
    else:
        center_h = sum(float(h.get("x", 0)) for h in selected_holes) / len(selected_holes)
        center_v = sum(float(h.get("y", 0)) for h in selected_holes) / len(selected_holes)

    children = []
    max_w = 0
    max_h = 0

    for h in selected_holes:
        if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
            child_x = float(h.get("x", 0)) - center_h
            child_y = float(h.get("z", 0)) - center_v
            child_z = 0
        elif wall in ["left", "left_inside", "right", "right_inside"]:
            child_x = float(h.get("y", 0)) - center_h
            child_y = float(h.get("z", 0)) - center_v
            child_z = 0
        else:
            child_x = float(h.get("x", 0)) - center_h
            child_y = float(h.get("y", 0)) - center_v
            child_z = 0

        child = {
            "name": h.get("name", "otwor"),
            "type": h.get("type", "rect"),
            "x": child_x,
            "y": child_y,
            "z": child_z,
            "w": float(h.get("w", 10)),
            "h": float(h.get("h", 5)),
            "radius": float(h.get("radius", 0)),
        }
        children.append(child)
        max_w = max(max_w, abs(child_x) * 2 + float(h.get("w", 10)))
        max_h = max(max_h, abs(child_z if wall != "lid" else child_y) * 2 + float(h.get("h", 5)))

    key = f"USER: {preset_name}"
    source_ids = {str(h.get("preset_source_id", "") or "") for h in selected_holes if str(h.get("preset_source_id", "") or "")}
    source_names = {str(h.get("preset_source_name", "") or "") for h in selected_holes if str(h.get("preset_source_name", "") or "")}
    self.custom_hole_presets[key] = {
        "name": preset_name,
        "type": "compound",
        "w": max_w if max_w > 0 else 10,
        "h": max_h if max_h > 0 else 5,
        "radius": 0,
        "grouped": True,
        "anchor_x": 0.0,
        "anchor_y": 0.0,
        "coordinate_schema": "local_xy_v1",
        "note": (
            f"Własny preset złożony zapisany z {len(children)} zaznaczonych otworów. "
            "Pozycje są zapisane względnie względem środka kompletu."
        ),
        "children": children,
        "derived_from_preset_id": next(iter(source_ids)) if len(source_ids) == 1 else "",
        "derived_from_preset_name": next(iter(source_names)) if len(source_names) == 1 else "",
    }
    self.project_core.presets.ensure_definition_id(key, self.custom_hole_presets[key])

    try:
        self.save_custom_hole_presets()
    except Exception as e:
        messagebox.showerror("Błąd zapisu presetu złożonego", str(e))
        return

    self.refresh_hole_preset_list(keep_current=False)
    self.hole_preset.set(key)
    if hasattr(self, "hole_preset_note"):
        self.hole_preset_note.configure(text=f"Zapisano preset złożony z {len(children)} otworów.")
    self.write_log(f"Zapisano preset złożony z listy: {preset_name} ({len(children)} otw.)")

def delete_selected_custom_preset(self):
    """Usuwa wybrany własny preset użytkownika."""
    preset_name = self.hole_preset.get() if hasattr(self, "hole_preset") else ""
    if not preset_name.startswith("USER: "):
        messagebox.showwarning(
            "Nie można usunąć",
            "Usuwać można tylko własne presety oznaczone jako USER."
        )
        return

    if preset_name in self.custom_hole_presets:
        del self.custom_hole_presets[preset_name]
        try:
            self.save_custom_hole_presets()
        except Exception as e:
            messagebox.showerror("Błąd zapisu presetów", str(e))
            return
        self.refresh_hole_preset_list(keep_current=False)
        if hasattr(self, "hole_preset_note"):
            self.hole_preset_note.configure(text="Usunięto własny preset.")
        self.write_log(f"Usunięto własny preset: {preset_name}")

def apply_hole_preset(self, event=None):
    """Wpisuje do pól otworu wartości z biblioteki presetów."""
    preset_name = self.hole_preset.get() if hasattr(self, "hole_preset") else ""
    preset = self.get_hole_presets().get(preset_name)
    if not preset:
        return
    self.update_hole_preset_favorite_button()

    if preset_name == "Własny / custom":
        return

    if preset.get("type") == "compound":
        self._set_fan_mount_controls_from_preset(preset_name, preset)
        if hasattr(self, "hole_preset_note"):
            self.hole_preset_note.configure(text=preset.get("note", "Preset złożony. Użyj: Dodaj z biblioteki."))
        self.write_log(f"Wybrano preset złożony: {preset_name}")
        return

    self.hole_name.delete(0, "end")
    self.hole_name.insert(0, preset["name"])

    self.hole_type.set(preset["type"])

    self.hole_w.delete(0, "end")
    self.hole_w.insert(0, str(preset["w"]))

    self.hole_h.delete(0, "end")
    self.hole_h.insert(0, str(preset["h"]))

    self.hole_radius.delete(0, "end")
    self.hole_radius.insert(0, str(preset["radius"]))

    if preset.get("type") == "circle":
        self.set_circle_ui_from_diameter(preset.get("w", 0))
    elif hasattr(self, "circle_value"):
        self._circle_editor_diameter = None
        self.circle_value.delete(0, "end")

    if hasattr(self, "hole_preset_note"):
        self.hole_preset_note.configure(text=preset.get("note", ""))

    # Po wybraniu presetu pokazujemy roboczy otwór, ale nic nie zapisujemy
    # do tabeli, dopóki użytkownik nie kliknie "+ otwór".
    if hasattr(self, "preview_draft_hole"):
        self.preview_draft_hole.set(1)

    self.schedule_preview_update()
    self.write_log(f"Wybrano preset otworu: {preset_name}")

def _finalize_compound_preset_positions_rigid(self, pending_holes, *, base_z):
    """W1745C3A: snap/clamp całego presetu złożonego jedną wspólną deltą.

    Stary kod wywoływał ``clamp_hole_position()`` osobno dla każdego członu.
    Przy aktywnym snapie np. fabryczny skok 2.4 mm szczelin wentylacyjnych
    potrafił zamienić się w 2.0/2.0/... mm. Tutaj snapujemy wyłącznie wspólną
    kotwicę Z i ewentualną korektę granic stosujemy do całej grupy.
    """
    items = [dict(h or {}) for h in list(pending_holes or [])]
    if not items:
        return items
    vertical_walls = {"front", "back", "left", "right", "panel_front", "panel_back"}
    active = [i for i, h in enumerate(items) if str(h.get("wall", "") or "").strip().lower() in vertical_walls]
    if not active:
        return items

    try:
        anchor = float(base_z or 0.0)
    except Exception:
        anchor = 0.0
    try:
        snapped_anchor = float(self.snap_preview_value(anchor)) if hasattr(self, "preview_snap_enabled") else anchor
    except Exception:
        snapped_anchor = anchor
    common_delta = snapped_anchor - anchor
    for i in active:
        items[i]["z"] = float(items[i].get("z", 0.0) or 0.0) + common_delta

    try:
        case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
    except Exception:
        case_h = 0.0
    if case_h > 0.0:
        zs = [float(items[i].get("z", 0.0) or 0.0) for i in active]
        min_z, max_z = min(zs), max(zs)
        # Jedna korekta całej grupy. Jeśli grupa jest wyższa niż BODY, nie ma
        # poprawnej wspólnej delty — zostawiamy relacje bez ich zgniatania.
        if max_z - min_z <= case_h + 1e-9:
            edge_delta = 0.0
            if min_z < 0.0:
                edge_delta = -min_z
            if max_z + edge_delta > case_h:
                edge_delta += case_h - (max_z + edge_delta)
            if abs(edge_delta) > 1e-12:
                for i in active:
                    items[i]["z"] = float(items[i].get("z", 0.0) or 0.0) + edge_delta

    for i in active:
        items[i]["z"] = round(float(items[i].get("z", 0.0) or 0.0), 6)
    return items


def _finish_preset_add_nonblocking(self, preset_name, selected_index=None, *, record_usage=True):
    """Kończy dodawanie presetu bez blokowania głównego callbacku Tkinter.

    FIX278W303: tabela jest odświeżana od razu, natomiast kosztowny podgląd
    (odczyt wszystkich parametrów, więzy, naprawa pozycji i rysowanie) trafia
    do kolejki ``after_idle``. Zapobiega to komunikatowi Windows
    „program nie odpowiada” na rozbudowanych projektach.
    """
    if getattr(self, "_preset_batch_mode", False):
        self._preset_batch_last_index = selected_index
        if record_usage:
            self._preset_batch_usage_names = list(getattr(self, "_preset_batch_usage_names", []) or [])
            self._preset_batch_usage_names.append(str(preset_name))
        return

    # Z126: wybrany człon nowego presetu przejmuje stabilną tożsamość przed
    # odbudową Treeview. To usuwa ostatnią główną ścieżkę „refresh -> aktywacja”.
    if selected_index is not None:
        try:
            idx = int(selected_index)
            if 0 <= idx < len(self.holes):
                self.editing_hole_index = idx
                self._remember_active_hole_identity(idx)
                self.preview_selected_element = {"kind": "hole", "data": {"index": idx}}
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.refresh_holes_tree()
    if selected_index is not None and getattr(self, "editing_hole_index", None) is not None:

        # FIX278W1745A2: po dodaniu presetu (zwłaszcza złożonego) formularz
        # musi natychmiast reprezentować faktycznie aktywny element modelu.
        # W1745A/A1 ustawiał editing_hole_index i zaznaczenie Treeview, ale
        # pozostawiał w Entry dane robocze presetu sprzed wstawienia. Gdy np.
        # pole X było puste, pierwsza próba wybrania kolejnej części grupy
        # uruchamiała guard_pending_editors... i kończyła się komunikatem
        # „Pole X musi być liczbą”. Synchronizujemy pola PRZED zmianą wyboru.
        try:
            idx = int(selected_index)
            if 0 <= idx < len(self.holes):
                self.set_hole_fields(self.holes[idx])
                try:
                    self.update_hole_editor_context()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.refresh_hole_info_panel()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as exc:
            self.log_exception("preset add: synchronize selected hole form", exc)

        if self.select_hole_index(selected_index):
            # FIX278W1735A: nowo dodany preset ma od razu stać się celem
            # sterowania klawiaturą. Wcześniej arrow capture aktywował się dopiero
            # po kliknięciu/drag na Canvas, więc strzałki nie działały tuż po dodaniu.
            self.preview_selected_element = {"kind": "hole", "data": {"index": selected_index}}
            self._preview_arrow_capture_active = True
            self._preview_arrow_capture_selection = {"kind": "hole", "data": {"index": selected_index}}
            try:
                self.after_idle(self.preview_canvas.focus_set)
            except Exception:
                try:
                    self.preview_canvas.focus_set()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(self, "preview_draft_hole"):
        self.preview_draft_hole.set(0)
    try:
        self.update_idletasks()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.after_idle(self.schedule_preview_update)
    except Exception:
        try:
            self.schedule_preview_update()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if record_usage:
        self.record_hole_preset_usage(preset_name)

def apply_preset_and_update_selected_hole(self):
    """W1732: zastosuj wybrany preset do pól i zapisz go w zaznaczonym otworze."""
    preset_name = self.hole_preset.get() if hasattr(self, "hole_preset") else ""
    preset = self.get_hole_presets().get(preset_name)
    if not preset or preset_name == "Własny / custom":
        self.write_log("Wybierz zwykły preset przed aktualizacją zaznaczonego otworu.")
        return False
    if preset.get("type") == "compound":
        self.write_log("Preset złożony dodaje grupę elementów i nie może zastąpić pojedynczego otworu.")
        return False
    selected = self.holes_tree.selection() if hasattr(self, "holes_tree") else ()
    if not selected and getattr(self, "editing_hole_index", None) is None:
        self.write_log("Zaznacz otwór, który ma zostać zaktualizowany presetem.")
        return False
    self.apply_hole_preset()
    self.update_selected_hole()
    self.record_hole_preset_usage(preset_name)
    return True

def add_hole_from_preset(self, preset_name=None):
    """Bezpieczny, nieblokujący punkt wejścia dodawania presetów."""
    if getattr(self, "_preset_add_in_progress", False):
        self.write_log("Dodawanie presetu jest już w toku — pominięto podwójne kliknięcie.")
        return False
    self._preset_add_in_progress = True
    try:
        try:
            self.configure(cursor="watch")
            self.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return self._add_hole_from_preset_core(preset_name)
    except Exception as exc:
        self.log_exception("add_hole_from_preset", exc)
        messagebox.showerror("Błąd dodawania presetu", str(exc), parent=self)
        return False
    finally:
        self._preset_add_in_progress = False
        try:
            self.configure(cursor="")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _add_hole_from_preset_core(self, preset_name=None):
    """Tworzy prawdziwy otwór bezpośrednio z presetu.

    FIX278W303: ``preset_name`` pozwala Bibliotece PRO przekazać dokładnie
    wskazany preset bez pośrednictwa głównego comboboxa. Dzięki temu aktywny
    filtr, odświeżenie listy albo opóźnione zdarzenie Treeview nie może
    podmienić wyboru tuż przed dodaniem.
    """
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (add hole from preset).")
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed dodaniem presetu.", parent=self)
        return
    explicit_name = str(preset_name or "").strip()
    preset_name = explicit_name or (self.hole_preset.get() if hasattr(self, "hole_preset") else "")
    preset = self.get_hole_presets().get(preset_name)
    if explicit_name and hasattr(self, "hole_preset"):
        # Utrzymujemy formularz i zwykłą bibliotekę w zgodzie z wyborem PRO.
        self.hole_preset.set(preset_name)

    if not preset or preset_name == "Własny / custom":
        messagebox.showwarning(
            "Brak presetu",
            "Najpierw wybierz gotowy kształt z biblioteki."
        )
        return

    # FIX278W1733C: jawny cel z sekcji Preset i ściana ma najwyższy priorytet.
    # Wcześniej aktywna powierzchnia / filtr listy mogły nadpisać np. BOTTOM
    # wybrane tuż obok presetu. Zapamiętujemy wybór przed zastosowaniem
    # starszej logiki kontekstowej i przywracamy go jako cel dodawania.
    workflow_target = ""
    try:
        if hasattr(self, "hole_preset_target_wall") and hasattr(self, "hole_wall"):
            workflow_target = str(self.hole_wall.get() or "").strip().lower()
    except Exception:
        workflow_target = ""

    filter_target = None
    if not workflow_target:
        filter_target = self.apply_hole_filter_add_target()

    switch_params = None
    if preset.get("type") == "compound" and ("Tact switch 6x6" in preset_name or "Mikroswitch okrągły" in preset_name):
        switch_params = self._ask_switch_module_parameters(preset_name)
        if not switch_params:
            return
    lightpipe_params = None
    if preset.get("type") == "compound" and str(preset.get("module_kind") or "") == LIGHTPIPE_KIND:
        lightpipe_params = self._ask_lightpipe_module_parameters(preset.get("lightpipe_params"))
        if not lightpipe_params:
            return
    perp_pcb_params = None
    if preset.get("type") == "compound" and "PCB USB-C prostopadle do panelu" in preset_name:
        perp_pcb_params = self._ask_perpendicular_pcb_mount_parameters()
        if not perp_pcb_params:
            return
    usb20_params = None
    if preset.get("type") == "compound" and "USB-C PCB 20x7" in preset_name:
        usb20_params = self._ask_parallel_usb_pcb_mount_parameters()
        if not usb20_params:
            return
    unipost_params = None
    if preset.get("type") == "compound" and "Słupki montażowe inside" in preset_name:
        unipost_params = self._ask_universal_inside_posts_parameters(default_count=int(preset.get("unipost_count",2)))
        if not unipost_params:
            return
    spcb_params = None
    if preset.get("type") == "compound" and "Mała PCB bez śrub" in preset_name:
        spcb_params = self._ask_screwless_small_pcb_parameters()
        if not spcb_params:
            return

    if not getattr(self, "_preset_batch_mode", False):
        self.push_undo_state("dodanie presetu otworu")
    wall = workflow_target or filter_target or self.hole_wall.get() or "front"
    if switch_params and switch_params.get("kind") == "round_switch":
        try:
            project_params = self.get_project_params_snapshot()
        except Exception:
            project_params = {}
        derived_recess, _effective_collar = recess_depth_for_collar(
            project_params, wall, switch_params.get("actuator_length", 0.0)
        )
        switch_params["wall_recess_depth"] = derived_recess
    if workflow_target:
        # Utrzymaj formularz w zgodzie z jawnym wyborem użytkownika.
        try:
            self.hole_wall.set(workflow_target)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    base_x = parse_float(self.hole_x.get() or "0", "X")
    base_y = parse_float(self.hole_y.get() or "0", "Y")
    base_z = parse_float(self.hole_z.get() or "10", "Z")

    if preset.get("type") == "compound":
        pending_holes = []
        try:
            screw_spacing = parse_float(self.compound_screw_spacing.get() or "38", "Rozstaw śrub presetu")
            screw_d = positive_number(self.compound_screw_d.get() or "3.2", "Średnica śrub presetu")
            fan_post_d = positive_number(self.fan_post_d_entry.get() or "6", "Średnica słupka FAN") if hasattr(self, "fan_post_d_entry") else 6.0
            fan_post_h = positive_number(self.fan_post_h_entry.get() or "5", "Wysokość słupka FAN") if hasattr(self, "fan_post_h_entry") else 5.0
            fan_mode = self.fan_mount_mode.get() if hasattr(self, "fan_mount_mode") else "Śruba przelotowa"
            fan_ring_enabled = bool(self.fan_support_ring_enabled.get()) if hasattr(self, "fan_support_ring_enabled") else True
            fan_ring_w = positive_number(self.fan_support_ring_w_entry.get() or "1.5", "Szerokość pierścienia FAN") if hasattr(self, "fan_support_ring_w_entry") else 1.5
            fan_ring_h = positive_number(self.fan_support_ring_h_entry.get() or "2.0", "Grubość pierścienia FAN") if hasattr(self, "fan_support_ring_h_entry") else 2.0
            fan_duct_enabled = bool(self.fan_air_duct_enabled.get()) if hasattr(self, "fan_air_duct_enabled") else False
            fan_duct_length = positive_number(self.fan_air_duct_length_entry.get() or "10", "Długość kanału FAN") if hasattr(self, "fan_air_duct_length_entry") else 10.0
            fan_duct_end_d = positive_number(self.fan_air_duct_end_d_entry.get() or "20", "Średnica końcowa kanału FAN") if hasattr(self, "fan_air_duct_end_d_entry") else 20.0
            fan_duct_wall = positive_number(self.fan_air_duct_wall_entry.get() or "1.2", "Ścianka kanału FAN") if hasattr(self, "fan_air_duct_wall_entry") else 1.2
            fan_duct_offset_a = parse_float(self.fan_air_duct_offset_a_entry.get() or "0", "Offset A kanału FAN") if hasattr(self, "fan_air_duct_offset_a_entry") else 0.0
            fan_duct_offset_b = parse_float(self.fan_air_duct_offset_b_entry.get() or "0", "Offset B kanału FAN") if hasattr(self, "fan_air_duct_offset_b_entry") else 0.0
            fan_filter_enabled = bool(self.fan_filter_enabled.get()) if hasattr(self, "fan_filter_enabled") else False
            fan_filter_frame_w = positive_number(self.fan_filter_frame_w_entry.get() or "2.0", "Szerokość ramki filtra FAN") if hasattr(self, "fan_filter_frame_w_entry") else 2.0
            fan_filter_frame_h = positive_number(self.fan_filter_frame_h_entry.get() or "2.0", "Wysokość ramki filtra FAN") if hasattr(self, "fan_filter_frame_h_entry") else 2.0
            fan_filter_seat_depth = positive_number(self.fan_filter_seat_depth_entry.get() or "0.6", "Głębokość gniazda siatki FAN") if hasattr(self, "fan_filter_seat_depth_entry") else 0.6
            fan_filter_clearance = max(0.0, parse_float(self.fan_filter_clearance_entry.get() or "0.3", "Luz siatki FAN")) if hasattr(self, "fan_filter_clearance_entry") else 0.3
        except Exception as e:
            messagebox.showerror("Błąd presetu złożonego", str(e))
            return

        added_indices = []
        group_id = self.make_compound_group_id("db9" if "DB9" in preset_name.upper() else "grp") if preset.get("grouped", True) else ""
        # W1745E: punkt bazowy presetu złożonego. Dla starszych definicji
        # anchor=(0,0), więc zachowanie pozostaje identyczne.
        try:
            preset_anchor_x = float(preset.get("anchor_x", 0.0) or 0.0)
            preset_anchor_y = float(preset.get("anchor_y", 0.0) or 0.0)
        except Exception:
            preset_anchor_x = 0.0
            preset_anchor_y = 0.0
        for child in preset.get("children", []):
            role = child.get("role", "")
            if role == "support_ring" and not fan_ring_enabled:
                continue
            if role == "air_duct" and not fan_duct_enabled:
                continue
            if role in ("filter_frame", "filter_seat") and not fan_filter_enabled:
                continue
            child_x = float(child.get("x", 0)) - preset_anchor_x
            child_y = float(child.get("y", 0)) - preset_anchor_y
            child_w = float(child.get("w", preset.get("w", 10)))
            child_h = float(child.get("h", preset.get("h", 5)))

            # W1746B3H: light-pipe ma jedno źródło geometrii dla otworu i
            # osobnej wkładki STL. Otwór dostaje wymiar wkładki + 2×luz.
            lightpipe_radius_override = None
            if lightpipe_params and role == "lightpipe_opening":
                child_w, child_h, lightpipe_radius_override = lightpipe_opening_geometry(lightpipe_params)
                child_x = 0.0
                child_y = 0.0

            # FIX275E: parametryczne gniazda switchy.
            switch_depth_override = None
            switch_radius_override = None
            if switch_params and switch_params.get("kind") == "tact6":
                cavity_w = switch_params["body_w"] + 2 * switch_params["clearance"]
                cavity_h = switch_params["body_h"] + 2 * switch_params["clearance"]
                if role == "tact6_actuator_hole":
                    child_x = 0.0; child_y = 0.0
                    child_w = child_h = switch_params["actuator_d"]
                    switch_radius_override = child_w / 2.0
                elif role == "tact6_inner_recess":
                    child_x = 0.0; child_y = 0.0
                    child_w = child_h = switch_params["recess_d"]
                    switch_radius_override = child_w / 2.0
                    switch_depth_override = switch_params["recess_depth"]
                elif role.startswith("tact6_clip_"):
                    sx = -1 if role.endswith(("lt", "ld")) else 1
                    sy = 1 if role.endswith(("lt", "pt")) else -1
                    child_x = sx * (cavity_w / 2.0 + switch_params["clip_w"] / 2.0)
                    child_y = sy * (cavity_h / 2.0 + switch_params["clip_h"] / 2.0)
                    child_w = switch_params["clip_w"]; child_h = switch_params["clip_h"]
                    switch_radius_override = min(0.45, child_w / 3.0, child_h / 3.0)
                    switch_depth_override = switch_params["clip_depth"]
            elif switch_params and switch_params.get("kind") == "round_switch":
                body_d = switch_params["body_d"] + switch_params["clearance"]
                outer_d = body_d + 2.0 * switch_params["socket_wall"]
                if role == "round_switch_socket_ring":
                    child_x = 0.0; child_y = 0.0
                    child_w = child_h = outer_d
                    switch_radius_override = body_d / 2.0
                    switch_depth_override = switch_params["body_depth"]
                elif role == "round_switch_body_recess":
                    # W1746B3B: osobne wybranie ściany pod korpus mikroswitcha.
                    child_x = 0.0; child_y = 0.0
                    child_w = child_h = body_d
                    switch_radius_override = 0.0
                    switch_depth_override = switch_params["wall_recess_depth"]
                elif role == "round_switch_actuator_hole":
                    child_x = 0.0; child_y = 0.0
                    child_w = child_h = switch_params["actuator_d"]
                    switch_radius_override = child_w / 2.0

            # FIX275N: parametryczny uchwyt PCB prostopadły do panelu.
            perp_depth_override = None
            perp_radius_override = None
            if perp_pcb_params:
                gap = perp_pcb_params["pcb_th"] + perp_pcb_params["pcb_clearance"]
                rail_off = gap / 2.0 + perp_pcb_params["rail_th"] / 2.0
                side_off = perp_pcb_params["pcb_w"] / 2.0 + perp_pcb_params["side_stop_th"] / 2.0
                if role == "perp_pcb_usb_opening":
                    child_x = perp_pcb_params["usb_offset"]; child_y = 0.0
                    child_w = perp_pcb_params["usb_w"]; child_h = perp_pcb_params["usb_h"]
                    perp_radius_override = min(perp_pcb_params["usb_radius"], child_w/2.0, child_h/2.0)
                elif role == "perp_pcb_rail_top":
                    child_x = 0.0; child_y = rail_off
                    child_w = perp_pcb_params["pcb_w"]; child_h = perp_pcb_params["rail_th"]
                    perp_depth_override = perp_pcb_params["rail_depth"]
                elif role == "perp_pcb_rail_bottom":
                    child_x = 0.0; child_y = -rail_off
                    child_w = perp_pcb_params["pcb_w"]; child_h = perp_pcb_params["rail_th"]
                    perp_depth_override = perp_pcb_params["rail_depth"]
                elif role == "perp_pcb_side_left":
                    child_x = -side_off; child_y = 0.0
                    child_w = perp_pcb_params["side_stop_th"]; child_h = gap + 2.0 * perp_pcb_params["rail_th"]
                    perp_depth_override = perp_pcb_params["side_stop_depth"]
                elif role == "perp_pcb_side_right":
                    child_x = side_off; child_y = 0.0
                    child_w = perp_pcb_params["side_stop_th"]; child_h = gap + 2.0 * perp_pcb_params["rail_th"]
                    perp_depth_override = perp_pcb_params["side_stop_depth"]

            # FIX276V: parametryczny uchwyt małej PCB bez śrub.
            spcb_depth_override = None
            spcb_enabled_override = None
            if spcb_params:
                rail_off = spcb_params["pcb_w"]/2.0 + spcb_params["clearance"] + spcb_params["rail_th"]/2.0
                if role == "spcb_rail_left":
                    child_x=-rail_off; child_y=0.0; child_w=spcb_params["rail_th"]; child_h=spcb_params["pcb_len"]; spcb_depth_override=spcb_params["rail_depth"]
                elif role == "spcb_rail_right":
                    child_x=rail_off; child_y=0.0; child_w=spcb_params["rail_th"]; child_h=spcb_params["pcb_len"]; spcb_depth_override=spcb_params["rail_depth"]
                elif role == "spcb_end_stop":
                    child_x=0.0; child_y=-(spcb_params["pcb_len"]/2.0+spcb_params["stop_th"]/2.0); child_w=spcb_params["pcb_w"]+2*spcb_params["clearance"]+2*spcb_params["rail_th"]; child_h=spcb_params["stop_th"]; spcb_depth_override=spcb_params["stop_depth"]
                elif role in ("spcb_retainer_left","spcb_retainer_right"):
                    sign=-1 if role.endswith("left") else 1
                    child_x=sign*(spcb_params["pcb_w"]/2.0+spcb_params["clearance"]-spcb_params["retainer_w"]/2.0)
                    child_y=spcb_params["pcb_len"]/2.0-spcb_params["retainer_h"]/2.0
                    child_w=spcb_params["retainer_w"]; child_h=spcb_params["retainer_h"]; spcb_depth_override=spcb_params["retainer_depth"]; spcb_enabled_override=bool(spcb_params["retainer_enabled"])

            # FIX276U: uniwersalne słupki inside.
            unipost_depth_override = None
            unipost_radius_override = None
            unipost_enabled_override = None
            if unipost_params:
                sx=unipost_params["spacing_x"]/2.0; sy=unipost_params["spacing_y"]/2.0
                pos={"unipost_l":(-sx,0),"unipost_p":(sx,0),"unipost_ld":(-sx,-sy),"unipost_pd":(sx,-sy),"unipost_lg":(-sx,sy),"unipost_pg":(sx,sy)}
                if role in pos:
                    child_x,child_y=pos[role]
                    child_w=child_h=unipost_params["post_d"]
                    unipost_depth_override=unipost_params["post_height"]
                    unipost_radius_override=0.0 if unipost_params["hole_type"]=="bez otworu" else unipost_params["hole_d"]/2.0
                    unipost_enabled_override = (role in ["unipost_l","unipost_p"] if unipost_params["count"]==2 else role in ["unipost_ld","unipost_pd","unipost_lg","unipost_pg"])
                elif role.startswith("unipost_bridge"):
                    unipost_depth_override=unipost_params["bridge_height"]
                    unipost_enabled_override=bool(unipost_params["bridge_enabled"])
                    if unipost_params["count"]==2:
                        unipost_enabled_override = unipost_enabled_override and role=="unipost_bridge_h1"
                        child_x=0; child_y=0; child_w=unipost_params["spacing_x"]; child_h=unipost_params["bridge_th"]
                    elif role in ["unipost_bridge_h1","unipost_bridge_h2"]:
                        child_x=0; child_y=(-sy if role.endswith("h1") else sy); child_w=unipost_params["spacing_x"]; child_h=unipost_params["bridge_th"]
                    else:
                        child_x=(-sx if role.endswith("v1") else sx); child_y=0; child_w=unipost_params["bridge_th"]; child_h=unipost_params["spacing_y"]

            # FIX276S: płytka USB-C 20x7 na dwóch słupkach równolegle do panelu.
            usb20_depth_override = None
            usb20_radius_override = None
            if usb20_params:
                if role == "usb20_opening":
                    child_x = usb20_params["usb_offset_x"]; child_y = usb20_params["usb_offset_y"]
                    child_w = usb20_params["usb_w"]; child_h = usb20_params["usb_h"]
                    usb20_radius_override = min(usb20_params["usb_radius"], child_w/2.0, child_h/2.0)
                elif role == "usb20_post_left":
                    child_x = -usb20_params["hole_spacing"]/2.0; child_y = 0.0
                    child_w = child_h = usb20_params["post_d"]
                    usb20_radius_override = usb20_params["post_hole_d"]/2.0
                    usb20_depth_override = usb20_params["post_height"]
                elif role == "usb20_post_right":
                    child_x = usb20_params["hole_spacing"]/2.0; child_y = 0.0
                    child_w = child_h = usb20_params["post_d"]
                    usb20_radius_override = usb20_params["post_hole_d"]/2.0
                    usb20_depth_override = usb20_params["post_height"]
                elif role == "usb20_bottom_stop":
                    child_x = 0.0; child_y = -(usb20_params["pcb_h"]/2.0 + usb20_params["stop_th"]/2.0)
                    child_w = usb20_params["pcb_w"] + 0.4; child_h = usb20_params["stop_th"]
                    usb20_depth_override = usb20_params["stop_height"]
                elif role == "usb20_bridge":
                    child_x = 0.0; child_y = 0.0
                    child_w = usb20_params["hole_spacing"]; child_h = usb20_params["bridge_th"]
                    usb20_depth_override = usb20_params["bridge_height"]

            if role == "left_screw":
                child_x = -screw_spacing / 2
                child_w = screw_d
                child_h = screw_d
            elif role == "right_screw":
                child_x = screw_spacing / 2
                child_w = screw_d
                child_h = screw_d
            elif role.startswith("post_"):
                sx = -1 if role in ("post_fl", "post_bl") else 1
                sy = -1 if role in ("post_fl", "post_fr") else 1
                child_x = sx * screw_spacing / 2
                child_y = sy * screw_spacing / 2
                child_w = fan_post_d
                child_h = fan_post_d
            elif role == "support_ring":
                ring_outer = screw_spacing * 1.41421356237 + fan_post_d
                child_x = 0.0
                child_y = 0.0
                child_w = ring_outer
                child_h = ring_outer
            elif role == "air_duct":
                child_x = fan_duct_offset_a
                child_y = fan_duct_offset_b
                child_h = fan_duct_end_d
            elif role in ("filter_frame", "filter_seat"):
                # Ramka jest większa od nominalnego wentylatora, a gniazdo ma dodatkowy luz na siatkę.
                filter_outer = float(self._fan_preset_size(preset_name, preset) or max(child_w, child_h)) + 6.0
                child_x = 0.0
                child_y = 0.0
                if role == "filter_frame":
                    child_w = filter_outer
                    child_h = filter_outer
                else:
                    child_w = max(filter_outer - 2.0 + 2 * fan_filter_clearance, 1.0)
                    child_h = max(filter_outer - 2.0 + 2 * fan_filter_clearance, 1.0)

            child_wall = wall
            if child.get("wall_mode") == "inside":
                inside_map = {
                    "front": "front_inside", "back": "back_inside",
                    "left": "left_inside", "right": "right_inside",
                    "lid": "lid_inside", "bottom": "bottom_inside",
                    "panel_front": "panel_front", "panel_back": "panel_back",
                }
                child_wall = inside_map.get(wall, wall)
            elif child.get("wall"):
                child_wall = str(child.get("wall"))

            effective_depth = float(child.get("depth", 1.0))
            for candidate in (switch_depth_override, perp_depth_override, usb20_depth_override, unipost_depth_override, spcb_depth_override):
                if candidate is not None:
                    effective_depth = float(candidate)
            if role.startswith("post_"):
                effective_depth = fan_post_h
            elif role == "support_ring":
                effective_depth = fan_ring_h
            elif role == "air_duct":
                effective_depth = fan_duct_length
            elif role == "filter_frame":
                effective_depth = fan_filter_frame_h
            elif role == "filter_seat":
                effective_depth = fan_filter_seat_depth

            effective_radius = float(child.get("radius", 0))
            if role.startswith("post_"):
                effective_radius = (max(0.6, screw_d - 0.8) if fan_mode == "Wkręt w plastik" else screw_d) / 2
            elif role == "support_ring":
                effective_radius = max(child_w - 2 * fan_ring_w, 0.6) / 2
            elif role == "air_duct":
                effective_radius = fan_duct_wall
            elif role == "filter_frame":
                effective_radius = fan_filter_frame_w
            elif role == "filter_seat":
                effective_radius = 1.0 + fan_filter_clearance
            for candidate in (switch_radius_override, perp_radius_override, usb20_radius_override, unipost_radius_override, lightpipe_radius_override):
                if candidate is not None:
                    effective_radius = float(candidate)

            child_hole = {
                "name": child.get("name", preset.get("name", "preset")),
                "wall": child_wall,
                "type": ("rounded" if unipost_params and role.startswith("unipost_") and "bridge" not in role and unipost_params.get("hole_type")=="bez otworu" else child.get("type", "rect")),
                "feature_mode": child.get("feature_mode", "cut"),
                "depth": effective_depth,
                "feature_depth": effective_depth,
                "switch_params": dict(switch_params or {}),
                "lightpipe_params": dict(lightpipe_params or {}),
                "unipost_params": dict(unipost_params or {}),
                "spcb_params": dict(spcb_params or {}),
                "spcb_fixed_geometry": bool(child.get("spcb_fixed_geometry", False)),
                "unipost_fixed_geometry": bool(child.get("unipost_fixed_geometry", False)),
                "usb20_params": dict(usb20_params or {}),
                "usb20_fixed_geometry": bool(child.get("usb20_fixed_geometry", False)),
                "perp_pcb_params": dict(perp_pcb_params or {}),
                "perp_pcb_fixed_geometry": bool(child.get("perp_pcb_fixed_geometry", False)),
                "tact6_fixed_geometry": bool(child.get("tact6_fixed_geometry", False)),
                "round_switch_fixed_geometry": bool(child.get("round_switch_fixed_geometry", False)),
                "round_switch_actuator_length": (float(switch_params.get("actuator_length", 0.0)) if switch_params and switch_params.get("kind") == "round_switch" else float(child.get("round_switch_actuator_length", 0.0) or 0.0)),
                # FIX275B: dla panel_front/panel_back zachowujemy informację,
                # że wypukła kieszeń ma powstać po stronie inside panelu.
                "panel_feature_side": (
                    "inside" if child.get("wall_mode") == "inside" and wall in ["panel_front", "panel_back"]
                    else str(child.get("panel_feature_side", "outside") or "outside")
                ),
                "radius": effective_radius,
                # W1745K: obrót jest częścią definicji członu presetu. Bez tego
                # ukośna kratka wyglądała dobrze w bibliotece JSON, ale po dodaniu
                # do projektu wracała do 0°.
                "rotate": float(child.get("rotate", child.get("rotation", 0.0)) or 0.0),
                "x": base_x + child_x,
                "y": base_y + child_y,
                "z": base_z + float(child.get("z", 0)),
                "w": child_w,
                "h": child_h,
                "enabled": (bool(spcb_enabled_override) if spcb_enabled_override is not None else (bool(unipost_enabled_override) if unipost_enabled_override is not None else (bool(usb20_params.get("stop_enabled")) if usb20_params and role == "usb20_bottom_stop" else (bool(usb20_params.get("bridge_enabled")) if usb20_params and role == "usb20_bridge" else True)))),
            }
            if switch_params and switch_params.get("kind") == "round_switch" and role == "round_switch_body_recess":
                # 0 mm oznacza brak counterbore; człon pozostaje w grupie jako wyłączony,
                # więc późniejsza edycja może go po prostu uaktywnić.
                child_hole["enabled"] = bool(float(switch_params.get("wall_recess_depth", 0.0) or 0.0) > 1e-6)
            if role.startswith("post_"):
                child_hole["fan_mount_mode"] = fan_mode
                child_hole["fan_nominal_hole_d"] = screw_d
                child_hole["fan_post_d"] = fan_post_d
                child_hole["fan_post_h"] = fan_post_h
            elif role == "support_ring":
                child_hole["fan_support_ring_w"] = fan_ring_w
                child_hole["fan_support_ring_h"] = fan_ring_h
            elif role == "air_duct":
                child_hole["fan_air_duct_length"] = fan_duct_length
                child_hole["fan_air_duct_end_d"] = fan_duct_end_d
                child_hole["fan_air_duct_wall"] = fan_duct_wall
                child_hole["fan_air_duct_offset_a"] = fan_duct_offset_a
                child_hole["fan_air_duct_offset_b"] = fan_duct_offset_b
            elif role in ("filter_frame", "filter_seat"):
                child_hole["fan_filter_enabled"] = True
                child_hole["fan_filter_frame_w"] = fan_filter_frame_w
                child_hole["fan_filter_frame_h"] = fan_filter_frame_h
                child_hole["fan_filter_seat_depth"] = fan_filter_seat_depth
                child_hole["fan_filter_clearance"] = fan_filter_clearance
            if group_id:
                child_hole["group_id"] = group_id
                child_hole["group_name"] = preset.get("name", preset_name)
                child_hole["group_role"] = role or child.get("role", "part")

            if child_wall in ["left", "right", "left_inside", "right_inside"]:
                # Dla ścian bocznych współrzędna pozioma to Y, pionowa to Z.
                child_hole["y"] = base_y + child_x
                child_hole["x"] = base_x
                child_hole["z"] = base_z + child_y
            elif child_wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                child_hole["x"] = base_x + child_x
                child_hole["y"] = base_y + child_y
                child_hole["z"] = base_z
            else:
                child_hole["x"] = base_x + child_x
                child_hole["y"] = base_y
                child_hole["z"] = base_z + child_y

            # W1745C3A: nie snapuj/clampuj członów złożonego presetu osobno.
            # Zrobimy to jedną wspólną deltą po zbudowaniu całej grupy.
            pending_holes.append(child_hole)

        pending_holes = _finalize_compound_preset_positions_rigid(
            self, pending_holes, base_z=base_z
        )

        # W1745A: biblioteka i egzemplarz w projekcie są rozdzielone.
        # Wszystkie części jednego presetu złożonego dostają wspólne instance_id,
        # zachowując jednocześnie dotychczasowy group_id używany przez edycję.
        instance_id = self.project_core.presets.stamp_instance(
            preset_name, pending_holes, preset=preset
        )
        result = self.project_controller.add_holes(self, pending_holes, source=f"preset:{preset_name}")
        added_indices = result.indices
        first_index = added_indices[0] if added_indices else None
        self._finish_preset_add_nonblocking(preset_name, first_index)
        self.write_log(
            f"Dodano preset złożony: {preset_name} / {wall} ({len(added_indices)} otw., "
            f"rozstaw={screw_spacing:g} mm, instancja={instance_id})"
        )
        return True

    # FIX278W303: prosty preset tworzymy bezpośrednio z definicji.
    # Nie uruchamiamy ponownie apply_hole_preset(), odczytu całego formularza
    # ani synchronicznego draw_preview() wewnątrz callbacku przycisku.
    wall = filter_target or self.hole_wall.get() or "front"
    try:
        base_x = parse_float(self.hole_x.get() or "0", "X")
        base_y = parse_float(self.hole_y.get() or "0", "Y")
        base_z = parse_float(self.hole_z.get() or "10", "Z")
        feature_mode = self.get_hole_feature_mode_code() if hasattr(self, "get_hole_feature_mode_code") else "cut"
        feature_depth = parse_float(self.hole_feature_depth.get() or "1.0", "Głębokość / wysokość")
    except Exception as exc:
        messagebox.showerror("Błąd otworu z biblioteki", str(exc), parent=self)
        return False

    hole = {
        "name": str(preset.get("name", preset_name)),
        "wall": wall,
        "type": str(preset.get("type", "rect")),
        "radius": float(preset.get("radius", 0.0) or 0.0),
        "rotate": float(preset.get("rotate", preset.get("rotation", 0.0)) or 0.0),
        "x": base_x,
        "y": base_y,
        "z": base_z,
        "w": float(preset.get("w", 10.0) or 10.0),
        "h": float(preset.get("h", preset.get("w", 10.0)) or 10.0),
        "feature_mode": feature_mode,
        "depth": feature_depth,
        "feature_depth": feature_depth,
        "panel_feature_side": (self.hole_panel_side.get() if hasattr(self, "hole_panel_side") else "outside"),
        "enabled": True,
    }
    hole = self.clamp_hole_position(hole)
    instance_id = self.project_core.presets.stamp_instance(
        preset_name, [hole], preset=preset
    )
    result = self.project_controller.add_holes(self, [hole], source=f"preset:{preset_name}")
    new_index = result.indices[0]
    self._finish_preset_add_nonblocking(preset_name, new_index)
    self.write_log(
        f"Dodano otwór z biblioteki: {preset_name} / {hole['wall']} / instancja={instance_id}"
    )
    return True

def reset_hole_preset_to_custom(self):
    """Przełącza listę presetów na tryb ręczny."""
    if hasattr(self, "hole_preset"):
        self.hole_preset.set("Własny / custom")
    if hasattr(self, "hole_preset_note"):
        self.hole_preset_note.configure(text="Tryb ręczny - wpisz własne wymiary otworu.")
