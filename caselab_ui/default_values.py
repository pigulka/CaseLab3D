"""Default-value application for the CaseLab desktop UI.

The module intentionally owns only the widget-population procedure. Project
geometry and SCAD generation remain in caselab_core and the main application.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any, Mapping



# R9.1C: map pure domain feature flags to legacy Tk variable names.  Keeping
# this adapter here prevents caselab_core.default_project from depending on Tk.
_BLANK_UI_VAR_MAP = {
    "body_posts": "body_posts_var",
    "body_lid_mount_link": "body_lid_mount_link_var",
    "body_lid_mount_auto_height": "body_lid_mount_auto_height_var",
    "post_enabled_fl": "post_enabled_fl_var",
    "post_enabled_fr": "post_enabled_fr_var",
    "post_enabled_bl": "post_enabled_bl_var",
    "post_enabled_br": "post_enabled_br_var",
    "lid_mount_holes": "lid_mount_holes_var",
    "lid_posts": "lid_posts_var",
    "lid_snaps": "lid_snaps_var",
    "body_snap_receivers": "body_snap_receivers_var",
    "internal_dividers_enabled": "internal_dividers_enabled_var",
    "tft_system_enabled": "tft_present_var",
    "lid_display_enabled": "lid_display_enabled_var",
    "z47_parametric_tft_pocket_enabled": "z47_parametric_tft_pocket_var",
    "lid_inside_tft_zero_enabled": "lid_inside_tft_zero_enabled_var",
    "lid_inside_usb_pocket_enabled": "lid_inside_usb_pocket_enabled_var",
    "lid_display_posts_enabled": "lid_display_posts_enabled_var",
    "lid_display_clamp_enabled": "lid_display_clamp_enabled_var",
    "lid_display_bezel_enabled": "lid_display_bezel_enabled_var",
    "lid_display_bezel_rim_enabled": "lid_display_bezel_rim_enabled_var",
    "lid_display_bezel_lock_enabled": "lid_display_bezel_lock_enabled_var",
    "tilting_display_enabled": "tilting_display_enabled_var",
    "tilting_display_locator_enabled": "tilting_display_locator_enabled_var",
    "tilting_display_strain_relief_enabled": "tilting_display_strain_relief_enabled_var",
    "pcb_board_enabled": "pcb_board_enabled_var",
    "pcb_image_enabled": "pcb_image_enabled_var",
    "pcb_image_manual_crop_enabled": "pcb_image_manual_crop_enabled_var",
    "pcb_edge_holder_enabled": "pcb_edge_holder_enabled_var",
    "pcb_edge_holder_2_enabled": "pcb_edge_holder_2_enabled_var",
    "front_panel_enabled": "front_panel_enabled_var",
    "back_panel_enabled": "back_panel_enabled_var",
}


def _apply_blank_optional_feature_state(app: Any, blank_feature_flags: Mapping[str, bool]) -> None:
    """R9.1C: force all optional geometry OFF without touching dimensions."""
    for key, enabled in blank_feature_flags.items():
        entry = getattr(app, "entries", {}).get(key)
        if entry is not None:
            try:
                entry.delete(0, "end")
                entry.insert(0, "1" if enabled else "0")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        attr = _BLANK_UI_VAR_MAP.get(key)
        if attr and hasattr(app, attr):
            try:
                getattr(app, attr).set(1 if enabled else 0)
            except Exception:
                try:
                    getattr(app, attr).set(bool(enabled))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def apply_default_values(
    app: Any,
    hole_presets: Mapping[str, Mapping[str, Any]],
    blank_feature_flags: Mapping[str, bool],
) -> None:
    # W1746B3Z1A30: każdy prawdziwie nowy projekt zaczyna bez migawki mostu.
    # Dotyczy to również klasycznego Kreatora, który korzysta z _set_defaults().
    app._wizard2_bridge_manifest = None
    app._wizard2_last_persistent_bridge_report = None
    # W1746B3Z1A32: pełny stan formularza służy wyłącznie projektom
    # utworzonym/zmigrowanym przez Kreator 2.0. Nowy projekt zaczyna bez niego.
    app._wizard2_edit_state = None
    defaults = {
        "case_w": "80",
        "case_l": "120",
        "case_h": "35",
        "shell_split_z": "17.5",
        "shell_upper_h": "17.5",
        "shell_upper_top_th": "2.4",
        "shell_preview_gap": "12",
        "shell_joint_enabled": "1",
        "shell_joint_h": "2.0",
        "shell_joint_th": "1.2",
        "shell_joint_clearance": "0.30",
        "shell_snap_enabled": "1",
        # W1746B3W: 1 = masywny próg liniowy na piórze, 0 = klasyczna wypustka punktowa.
        "shell_snap_ridge_enabled": "0",
        "shell_snap_d": "1.6",
        "shell_snap_projection": "0.45",
        "shell_snap_clearance": "0.20",
        # W1746B3X: niezależna głębokość kieszeni progu RIDGE. Generator
        # zawsze zostawia co najmniej 0.50 mm pełnej zewnętrznej ścianki.
        "shell_snap_socket_depth": "0.65",
        # W1746B3Y: kompensacja większego wydruku LID. Dodatnia wartość przesuwa
        # gniazda LEFT/RIGHT do środka o podaną wartość na stronę.
        "shell_snap_socket_inset": "0.10",
        "shell_snap_lr": "1",
        "shell_snap_fb": "1",
        # W1746B3: serwisowe zatrzaski ścienne. Domyślny tryb ugina języczek LID na zewnątrz,
        # więc nie zabiera miejsca PCB. Cały system pozostaje domyślnie wyłączony.
        "shell_cantilever_enabled": "0",
        "shell_cantilever_outward": "1",
        "shell_cantilever_old_body_compat": "0",
        "shell_cantilever_w": "6.5",
        "shell_cantilever_t": "1.2",
        "shell_cantilever_len": "13.0",
        "shell_cantilever_hook": "0.8",
        "shell_cantilever_hook_h": "1.25",
        "shell_cantilever_clearance": "0.18",
        "shell_cantilever_anchor": "2.1",
        "shell_cantilever_keepout": "1.0",
        "shell_cantilever_pcb_clearance": "0.30",
        "shell_cantilever_left_1_enabled": "1",
        "shell_cantilever_left_2_enabled": "1",
        "shell_cantilever_right_1_enabled": "1",
        "shell_cantilever_right_2_enabled": "1",
        "shell_cantilever_left_y1": "-20.0",
        "shell_cantilever_left_y2": "20.0",
        "shell_cantilever_right_y1": "-20.0",
        "shell_cantilever_right_y2": "20.0",
        "round_thread_enabled": "0",
        "round_thread_pitch": "4.0",
        "round_thread_depth": "0.8",
        "round_thread_h": "6.0",
        "round_thread_clearance": "0.35",
        "round_thread_starts": "1",
        "round_d": "80",
        "round_wall": "2.4",
        "round_post_circle_d": "58",
        "round_post_count": "4",
        "wall_front": "2.4",
        "wall_back": "2.4",
        "wall_left": "2.4",
        "wall_right": "2.4",
        "bottom": "2.4",
        "lid_th": "2.4",
        "corner_r": "5",
        "clearance": "0.25",
        "screw_hole_d": "2.8",
        "screw_head_d": "6.0",
        "post_d": "7.0",
        "post_h": "10.0",
        "post_offset": "10.0",
        "body_post_d": "7.0",
        "body_post_h": "10.0",
        "body_post_hole_d": "2.8",
        "body_post_slot_w": "8.0",
        "body_post_slot_h": "2.0",
        "body_post_slot_depth": "3.5",
        "body_post_slot_wall": "1.6",
        "pcb_clip_clearance": "0.3",
        "pcb_clip_lip_len": "2.4",
        "pcb_clip_lip_th": "1.2",
        "pcb_clip_lip_w": "5.0",
        "lid_post_d": "7.0",
        "lid_post_h": "6.0",
        "lid_post_hole_d": "2.8",
        "lid_post_fl_x": "-30.0", "lid_post_fl_y": "-40.0",
        "lid_post_fr_x": "30.0", "lid_post_fr_y": "-40.0",
        "lid_post_bl_x": "-30.0", "lid_post_bl_y": "40.0",
        "lid_post_br_x": "30.0", "lid_post_br_y": "40.0",
        "lid_hole_fl_x": "-30.0", "lid_hole_fl_y": "-40.0",
        "lid_hole_fr_x": "30.0", "lid_hole_fr_y": "-40.0",
        "lid_hole_bl_x": "-30.0", "lid_hole_bl_y": "40.0",
        "lid_hole_br_x": "30.0", "lid_hole_br_y": "40.0",
        "post_fl_x": "-30.0",
        "post_fl_y": "-50.0",
        "post_fr_x": "30.0",
        "post_fr_y": "-50.0",
        "post_bl_x": "-30.0",
        "post_bl_y": "50.0",
        "post_br_x": "30.0",
        "post_br_y": "50.0",
        "lid_gap": "0.3",
        "lid_rim_h": "4.0",
        "lid_rim_wall": "1.6",
        "lid_rim_inset": "0.6",
        "lid_snap_w": "8.0",
        "lid_snap_d": "1.2",
        "lid_snap_h": "2.0",
        "lid_top_edge": "0.0",
        "lid_display_x": "0",
        "lid_display_y": "0",
        "lid_display_frame_x": "0",
        "lid_display_frame_y": "0",
        "lid_display_posts_x": "0",
        "lid_display_posts_y": "0",
        "lid_display_window_w": "28",
        "lid_display_window_h": "14",
        "lid_display_pocket_w": "36",
        "lid_display_pocket_h": "24",
        "lid_display_pocket_depth": "2.0",
        "lid_display_frame_wall": "2.0",
        # A50H15Z49: niezależne wymiary geometrii po wewnętrznej stronie LID.
        # Nie zastępują powyższych parametrów okna/ramki TFT.
        "lid_inside_tft_zero_x": "0.0",
        "lid_inside_tft_zero_y": "15.0",
        "lid_inside_tft_zero_outer_w": "56.8",
        "lid_inside_tft_zero_outer_h": "47.2",
        "lid_inside_tft_zero_depth": "8.4",
        "lid_inside_tft_zero_wall": "1.6",
        "lid_inside_tft_zero_floor_th": "1.5",
        "lid_inside_tft_zero_top_gap": "0.9",
        "lid_inside_usb_x": "-14.0",
        "lid_inside_usb_y": "40.7",
        "lid_inside_usb_inner_w": "21.0",
        "lid_inside_usb_inner_h": "8.0",
        "lid_inside_usb_depth": "15.5",
        "lid_inside_usb_z_from_roof": "8.4",
        "lid_inside_usb_wall": "1.4",
        "lid_inside_usb_floor_th": "1.4",
        "lid_inside_usb_wire_w": "5.0",
        "lid_inside_usb_wire_h": "3.0",
        "lid_display_post_d": "4.5",
        "lid_display_screw_d": "2.0",
        "lid_display_post_h": "5.0",
        "lid_display_screw_spacing_x": "30",
        "lid_display_screw_spacing_y": "18",
        "lid_display_clamp_w": "40",
        "lid_display_clamp_h": "28",
        "lid_display_clamp_th": "1.6",
        "lid_display_clamp_window_w": "26",
        "lid_display_clamp_window_h": "12",
        "lid_display_clamp_corner_r": "2.0",
        "lid_display_clamp_hole_d": "2.2",
        "lid_display_clamp_offset_z": "0.3",
        "lid_display_bezel_x": "0",
        "lid_display_bezel_y": "0",
        "lid_display_bezel_outer_w": "36",
        "lid_display_bezel_outer_h": "22",
        "lid_display_bezel_window_w": "28",
        "lid_display_bezel_window_h": "14",
        "lid_display_bezel_face_width": "8.0",
        "lid_display_bezel_th": "1.6",
        "lid_display_bezel_corner_r": "2.0",
        "lid_display_bezel_fit_clearance": "0.2",
        "lid_display_bezel_insert_depth": "2.4",
        "lid_display_bezel_insert_wall": "0.8",
        "lid_display_bezel_lock_size": "0.25",
        "lid_display_bezel_lock_h": "0.6",
        "lid_display_bezel_lock_inside_shift": "0.0",
        "lid_display_bezel_fit_test_length": "28",
        "lid_display_bezel_rim_w": "1.2",
        "lid_display_bezel_rim_h": "0.8",
        "body_snap_clearance": "0.3",
        "pcb_board_x": "0",
        "pcb_board_y": "0",
        "pcb_board_z": "10",
        "pcb_board_w": "50",
        "pcb_board_l": "80",
        "pcb_board_th": "1.6",
        "pcb_components_bottom_h": "0.0",
        "pcb_components_top_h": "0.0",
        "pcb_zone_top_enabled": "1",
        "pcb_zone_top_h": "10.0",
        "pcb_zone_top_margin": "1.0",
        "pcb_post_edge_margin": "5.0",
        "battery_lipo_enabled": "0",
        "battery_lipo_x": "0",
        "battery_lipo_y": "0",
        "battery_lipo_w": "35",
        "battery_lipo_l": "50",
        "battery_lipo_h": "6",
        "battery_lipo_clearance": "0.8",
        "battery_lipo_auto_raise_pcb": "1",
        "battery_lipo_tray_enabled": "1",
        "battery_lipo_tray_wall": "1.2",
        "battery_lipo_tray_h": "1.2",
        "battery_lipo_tray_gap": "0.6",
        "battery_lipo_tray_end_stops": "1",
        "battery_lipo_wire_channel": "0",
        "battery_lipo_wire_channel_w": "6",
        "battery_lipo_wire_channel_l": "12",
        "battery_lipo_wire_channel_side": "BACK",
        "battery_lipo_top_clips_enabled": "0",
        "battery_lipo_top_clip_w": "6",
        "battery_lipo_top_clip_d": "4",
        "battery_lipo_top_clip_th": "0.8",
        "battery_lipo_top_clip_z_gap": "0.4",
        "battery_lipo_hatch_enabled": "0",
        "battery_lipo_hatch_margin": "3",
        "battery_lipo_hatch_cover_th": "1.0",
        "battery_lipo_hatch_lip_h": "0",
        "battery_lipo_hatch_lip_gap": "0.25",
        "battery_lipo_hatch_screw_enabled": "1",
        "battery_lipo_hatch_screw_d": "2.2",
        "battery_lipo_pocket_enabled": "0",
        "battery_lipo_pocket_wall": "3",
        "battery_lipo_pocket_h": "8",
        "battery_lipo_pocket_gap": "0.6",
        "battery_lipo_pocket_wire_holes": "0",
        "battery_lipo_pocket_wire_hole_d": "2.2",
        "battery_lipo_pocket_wire_hole_spacing": "6",
        "battery_lipo_pocket_wire_hole_side": "LEFT",
        "battery_lipo_print_membrane_enabled": "0",
        "battery_lipo_print_membrane_th": "0.2",
        "pcb_board_th": "1.6",
        "pcb_components_bottom_h": "0.0",
        "pcb_components_top_h": "0.0",
        "pcb_zone_top_enabled": "1",
        "pcb_zone_top_h": "10.0",
        "pcb_zone_top_margin": "1.0",
        "pcb_post_edge_margin": "5.0",
        "front_connector_overhang": "6.0",
        "back_connector_overhang": "0.0",
        "front_connector_target_gap": "1.2",
        "back_connector_target_gap": "1.2",
        "pcb_edge_holder_1_x": "-15",
        "pcb_edge_holder_1_y": "-30",
        "pcb_edge_holder_1_z": "8.4",
        "pcb_edge_holder_2_x": "15",
        "pcb_edge_holder_2_y": "-30",
        "pcb_edge_holder_2_z": "8.4",
        "pcb_edge_holder_len": "18",
        "pcb_edge_holder_depth": "8",
        "pcb_edge_holder_slot_h": "2.0",
        "pcb_edge_holder_wall": "1.6",
        "pcb_edge_holder_lip": "4",
        "internal_dividers_x": "0",
        "internal_dividers_y": "0",
        "internal_divider_th": "1.6",
        "internal_divider_h": "15",
        "internal_divider_floor": "0",
        "internal_divider_margin": "2",
        "front_panel_w": "60",
        "front_panel_h": "22",
        "front_panel_z": "14",
        "front_panel_x": "0",
        "front_slide_pocket_w": "60",
        "front_slide_pocket_h": "22",
        "front_slide_rail_w": "3.0",
        "front_slide_rail_d": "1.6",
        "front_slide_left_rail_w": "3.0",
        "front_slide_right_rail_w": "3.0",
        "front_slide_left_rail_d": "1.6",
        "front_slide_right_rail_d": "1.6",
        "front_slide_pocket_x": "0",
        "front_slide_pocket_z": "14",
        "front_slide_stop_w": "60",
        "front_slide_stop_x": "0",
        "front_slide_stop_z_offset": "0",
        "front_slide_stop_h": "3.0",
        "front_slide_stop_d": "1.6",
        "front_panel_center_relief_w": "70",
        "back_panel_w": "60",
        "back_panel_h": "22",
        "back_panel_z": "14",
        "back_panel_x": "0",
        "back_slide_pocket_w": "60",
        "back_slide_pocket_h": "22",
        "back_slide_rail_w": "3.0",
        "back_slide_rail_d": "1.6",
        "back_slide_left_rail_w": "3.0",
        "back_slide_right_rail_w": "3.0",
        "back_slide_left_rail_d": "1.6",
        "back_slide_right_rail_d": "1.6",
        "back_slide_pocket_x": "0",
        "back_slide_pocket_z": "14",
        "back_slide_stop_w": "60",
        "back_slide_stop_x": "0",
        "back_slide_stop_z_offset": "0",
        "back_slide_stop_h": "3.0",
        "back_slide_stop_d": "1.6",
        "back_panel_center_relief_w": "70",
        "panel_th": "3.0",
        "panel_recess_depth": "3.4",
        "panel_recess_sink_extra": "0.15",
        "panel_press_tab_count": "4",
        "panel_press_tab_w": "2.4",
        "panel_press_tab_h": "2.4",
        "panel_press_tab_depth": "1.2",
        "panel_press_tab_clearance": "0.25",
        "panel_clearance": "0.25",
        "panel_pocket_clearance": "0.15",
        "panel_corner_r": "2.0",
        "panel_body_cut_margin": "3.0",
        "panel_recess_keep_wall": "1.2",
        "panel_recess_frame_min": "2.0",
        "panel_fake_inset": "0.15",
        "panel_fake_seam_w": "0.8",
        "panel_fake_seam_depth": "0.45",
        "panel_fake_lid_clearance": "0.10",
        "panel_rail_w": "3.0",
        "panel_rail_d": "1.6",
        "panel_guide_top_clearance": "0.8",
        "panel_slide_lock_w": "18.0",
        "panel_slide_lock_d": "4.0",
        "panel_slide_lock_h": "2.0",
    }

    for key, value in defaults.items():
        # FIX255F:
        # Niektóre parametry mogą być wewnętrzne/zgodnościowe i nie mieć już widocznego Entry.
        # Po usunięciu pola "panel_press_tabs_enabled" z UI start programu kończył się KeyError.
        entry = app.entries.get(key)
        if entry is None:
            continue
        entry.delete(0, "end")
        entry.insert(0, value)

    app.screw_type.set("M3")
    if hasattr(app, "case_shape"):
        app.case_shape.set("prostokątna")
    app.corner_style.set("round")
    app.lid_style.set("inner_rim")
    if hasattr(app, "round_lid_style"):
        app.round_lid_style.set("inner_rim")
    if hasattr(app, "lid_mount_holes_var"):
        app.lid_mount_holes_var.set(1)
    if hasattr(app, "lid_posts_var"):
        app.lid_posts_var.set(0)
    if hasattr(app, "lid_snaps_var"):
        app.lid_snaps_var.set(0)
    if hasattr(app, "lid_display_enabled_var"):
        app.lid_display_enabled_var.set(0)
    if hasattr(app, "z47_parametric_tft_pocket_var"):
        app.z47_parametric_tft_pocket_var.set(False)
    if hasattr(app, "lid_inside_tft_zero_enabled_var"):
        app.lid_inside_tft_zero_enabled_var.set(True)
    if hasattr(app, "lid_inside_usb_pocket_enabled_var"):
        app.lid_inside_usb_pocket_enabled_var.set(False)
    if hasattr(app, "lid_display_posts_enabled_var"):
        app.lid_display_posts_enabled_var.set(1)
    if hasattr(app, "lid_display_clamp_enabled_var"):
        app.lid_display_clamp_enabled_var.set(0)
    if hasattr(app, "lid_display_bezel_enabled_var"):
        app.lid_display_bezel_enabled_var.set(0)
    if hasattr(app, "lid_display_bezel_rim_enabled_var"):
        app.lid_display_bezel_rim_enabled_var.set(1)
    if hasattr(app, "lid_display_bezel_lock_enabled_var"):
        app.lid_display_bezel_lock_enabled_var.set(0)
    if hasattr(app, "lid_display_clamp_mode"):
        app.lid_display_clamp_mode.set("ramka z oknem")
    if hasattr(app, "body_posts_var"):
        app.body_posts_var.set(1)
    if hasattr(app, "body_lid_mount_link_var"):
        app.body_lid_mount_link_var.set(0)
    if hasattr(app, "body_lid_mount_auto_height_var"):
        app.body_lid_mount_auto_height_var.set(0)
    if hasattr(app, "post_position_mode"):
        app.post_position_mode.set("auto narożniki")
    if hasattr(app, "body_post_mode"):
        app.body_post_mode.set("normalne z otworem")
    for attr in ["post_fl_mode", "post_fr_mode", "post_bl_mode", "post_br_mode"]:
        if hasattr(app, attr):
            getattr(app, attr).set("normalne z otworem")
    for attr in ["post_enabled_fl_var", "post_enabled_fr_var", "post_enabled_bl_var", "post_enabled_br_var"]:
        if hasattr(app, attr):
            getattr(app, attr).set(1)
    if hasattr(app, "body_snap_receivers_var"):
        app.body_snap_receivers_var.set(0)
    if hasattr(app, "internal_dividers_enabled_var"):
        app.internal_dividers_enabled_var.set(0)
    if hasattr(app, "internal_divider_show_cell_labels_var"):
        app.internal_divider_show_cell_labels_var.set(1)
    if hasattr(app, "internal_divider_info_var"):
        app.internal_divider_info_var.set("Komórki: —")
    if hasattr(app, "pcb_board_enabled_var"):
        app.pcb_board_enabled_var.set(0)
    if hasattr(app, "pcb_board_locked_var"):
        app.pcb_board_locked_var.set(0)
    if hasattr(app, "pcb_image_enabled_var"):
        app.pcb_image_enabled_var.set(0)
    if hasattr(app, "pcb_image_path_var"):
        app.pcb_image_path_var.set("")
    if hasattr(app, "pcb_image_fit_mode_var"):
        app.pcb_image_fit_mode_var.set("Dopasuj do obrysu PCB")
        app.pcb_image_scale_var.set("100")
        app.pcb_image_offset_x_var.set("0")
        app.pcb_image_offset_y_var.set("0")
        app.pcb_image_rotation_var.set("0")
    if hasattr(app, "pcb_edge_holder_enabled_var"):
        app.pcb_edge_holder_enabled_var.set(0)
    if hasattr(app, "pcb_edge_holder_2_enabled_var"):
        app.pcb_edge_holder_2_enabled_var.set(1)
    if hasattr(app, "pcb_edge_holder_side"):
        app.pcb_edge_holder_side.set("front")
    if hasattr(app, "front_panel_enabled_var"):
        app.front_panel_enabled_var.set(0)
    if hasattr(app, "back_panel_enabled_var"):
        app.back_panel_enabled_var.set(0)
    if hasattr(app, "front_slide_bottom_stop_var"):
        app.front_slide_bottom_stop_var.set(1)
    if hasattr(app, "front_panel_near_pcb_var"):
        app.front_panel_near_pcb_var.set(0)
    if hasattr(app, "back_slide_bottom_stop_var"):
        app.back_slide_bottom_stop_var.set(1)
    if hasattr(app, "back_panel_near_pcb_var"):
        app.back_panel_near_pcb_var.set(0)
    if hasattr(app, "front_slide_left_rail_var"):
        app.front_slide_left_rail_var.set(1)
    if hasattr(app, "front_slide_right_rail_var"):
        app.front_slide_right_rail_var.set(1)
    if hasattr(app, "back_slide_left_rail_var"):
        app.back_slide_left_rail_var.set(1)
    if hasattr(app, "back_slide_right_rail_var"):
        app.back_slide_right_rail_var.set(1)
    if hasattr(app, "front_panel_copy_holes_var"):
        app.front_panel_copy_holes_var.set(1)
    if hasattr(app, "back_panel_copy_holes_var"):
        app.back_panel_copy_holes_var.set(1)
    if hasattr(app, "panel_slide_lid_lock_var"):
        app.panel_slide_lid_lock_var.set(0)
    if hasattr(app, "preview_snap_enabled") and app.preview_snap_enabled is not None:
        app.preview_snap_enabled.set(1)
    if hasattr(app, "preview_snap_step") and app.preview_snap_step is not None:
        app.preview_snap_step.set("1")
    if hasattr(app, "preview_panel_lock_enabled") and app.preview_panel_lock_enabled is not None:
        app.preview_panel_lock_enabled.set(0)
    if hasattr(app, "front_panel_mount_mode"):
        app.front_panel_mount_mode.set("wpuszczany od przodu")
    if hasattr(app, "back_panel_mount_mode"):
        app.back_panel_mount_mode.set("wpuszczany od przodu")
    if hasattr(app, "shell_construction_mode"):
        app.shell_construction_mode.set("klasyczna BODY + LID")
        app.on_shell_construction_mode_changed()
    app.file_name_entry.insert(0, "obudowa_v02")
    app.export_mode.set("assembly")

    app.hole_name.insert(0, "USB-C")
    app.hole_wall.set("front")
    app.hole_type.set("rounded")
    app.hole_x.insert(0, "0")
    app.hole_y.insert(0, "0")
    app.hole_z.insert(0, "10")
    app.hole_w.insert(0, "12")
    app.hole_h.insert(0, "6")
    app.hole_radius.insert(0, "2.5")
    if hasattr(app, "circle_mode"):
        app.circle_mode.set("średnica")
    if hasattr(app, "circle_value"):
        app.circle_value.delete(0, "end")
    if hasattr(app, "compound_screw_spacing"):
        app.compound_screw_spacing.delete(0, "end")
        app.compound_screw_spacing.insert(0, "38.0")
    if hasattr(app, "compound_screw_d"):
        app.compound_screw_d.delete(0, "end")
        app.compound_screw_d.insert(0, "3.2")
    if hasattr(app, "fan_post_d_entry"):
        app.fan_post_d_entry.delete(0, "end")
        app.fan_post_d_entry.insert(0, "6.0")
    if hasattr(app, "fan_post_h_entry"):
        app.fan_post_h_entry.delete(0, "end")
        app.fan_post_h_entry.insert(0, "5.0")
    if hasattr(app, "fan_mount_mode"):
        app.fan_mount_mode.set("Śruba przelotowa")
    if hasattr(app, "fan_support_ring_enabled"):
        app.fan_support_ring_enabled.set(True)
    if hasattr(app, "fan_support_ring_w_entry"):
        app.fan_support_ring_w_entry.delete(0, "end")
        app.fan_support_ring_w_entry.insert(0, "1.5")
    if hasattr(app, "fan_support_ring_h_entry"):
        app.fan_support_ring_h_entry.delete(0, "end")
        app.fan_support_ring_h_entry.insert(0, "2.0")
    if hasattr(app, "hole_preset"):
        app.hole_preset.set("USB-C")
    if hasattr(app, "hole_preset_note"):
        app.hole_preset_note.configure(text=hole_presets["USB-C"]["note"])

    # R9.1C / R9.0-009 — Blank Box First.  Historical defaults above retain
    # useful numeric/construction values; optional modules are explicitly OFF.
    _apply_blank_optional_feature_state(app, blank_feature_flags)

    # R9.1C1 — pristine blank project: numeric defaults are only editor seeds.
    # They must not create grey OFF/REFERENCE overlays until the user actually
    # enables/configures the corresponding optional subsystem.
    app._pcb_reference_configured = False
    app._battery_lipo_reference_configured = False
    app._lid_inside_usb_reference_configured = False

    # Rysunek poglądowy ma być widoczny od razu po uruchomieniu.
    app.after(600, app.draw_preview)
