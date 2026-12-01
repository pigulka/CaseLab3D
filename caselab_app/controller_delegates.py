# -*- coding: utf-8 -*-
"""Publiczne delegaty i mosty integracyjne CaseLabApp.

Plik generowany mechanicznie z zachowaniem sygnatur i treści metod.
"""

from caselab_app.foundation import UI_ENTRY_WIDTH, technical_log
from caselab_app.ui_component_factory import ui_component_factory
from caselab_app.ui_event_dispatcher import ui_event_dispatcher
from caselab_app.ui_state_manager import ui_state_manager


class ApplicationControllerDelegatesMixin:
    """Delegaty publicznego API oraz integracyjne punkty wejścia aplikacji."""

    def check_untitled_recovery_on_startup(self):
        return self._get_workspace_lifecycle_shortcuts_controller().check_untitled_recovery_on_startup()


    def restore_untitled_recovery(self, recovery_path):
        return self._get_workspace_lifecycle_shortcuts_controller().restore_untitled_recovery(recovery_path)


    def apply_saved_preview_ui_config(self):
        return self._get_app_config_workspace_controller().apply_saved_preview_ui_config()


    def on_preview_ui_changed(self):
        return self._get_preview_state_refresh_controller().on_preview_ui_changed()


    def _preview_projection_value(self):
        return self._get_preview_state_refresh_controller()._preview_projection_value()


    def _set_projection_if_available(self, value):
        return self._get_preview_state_refresh_controller()._set_projection_if_available(value)


    def on_section_position_changed(self, value=None):
        return self._get_preview_state_refresh_controller().on_section_position_changed(value)


    def reset_section_position(self):
        return self._get_preview_state_refresh_controller().reset_section_position()


    def open_section_position_control(self):
        return self._get_preview_state_refresh_controller().open_section_position_control()


    def on_preview_projection_changed(self):
        return self._get_preview_state_refresh_controller().on_preview_projection_changed()


    def on_preview_body_bottom_toggled(self):
        return self._get_preview_state_refresh_controller().on_preview_body_bottom_toggled()


    def on_preview_lid_inside_toggled(self):
        return self._get_preview_state_refresh_controller().on_preview_lid_inside_toggled()


    def on_preview_auto_requested(self, event=None):
        return self._get_preview_state_refresh_controller().on_preview_auto_requested(event)


    def active_projection_surface_wall(self):
        return self._get_preview_state_refresh_controller().active_projection_surface_wall()


    def set_active_surface_from_projection(self):
        return self._get_preview_state_refresh_controller().set_active_surface_from_projection()


    def set_hole_wall_to_active_projection(self):
        return self._get_preview_state_refresh_controller().set_hole_wall_to_active_projection()


    def set_text_wall_to_active_projection(self):
        return self._get_preview_state_refresh_controller().set_text_wall_to_active_projection()


    def add_text_on_active_projection(self):
        return self._get_preview_state_refresh_controller().add_text_on_active_projection()


    def report_callback_exception(self, exc, val, tb):
        return self._get_app_ui_infrastructure_controller().report_callback_exception(exc, val, tb)


    def _read_valid_app_config_file(self, path):
        return self._get_app_config_workspace_controller()._read_valid_app_config_file(path)


    def _write_app_config_atomic(self, config_data=None, create_backup=True):
        return self._get_app_config_workspace_controller()._write_app_config_atomic(config_data, create_backup)


    def _preserve_broken_config_file(self, path, role):
        return self._get_app_config_workspace_controller()._preserve_broken_config_file(path, role)


    def _load_app_config_with_recovery(self):
        return self._get_app_config_workspace_controller()._load_app_config_with_recovery()


    def sanitize_legacy_preview_config(self, save_to_disk=False):
        return self._get_app_config_workspace_controller().sanitize_legacy_preview_config(save_to_disk)


    def normalize_saved_output_dir(self, saved_output_dir):
        return self._get_app_ui_infrastructure_controller().normalize_saved_output_dir(saved_output_dir)


    def load_app_config(self):
        return self._get_app_config_workspace_controller().load_app_config()


    def save_app_config(self):
        return self._get_app_config_workspace_controller().save_app_config()


    def get_window_layout_config(self):
        return self._get_app_config_workspace_controller().get_window_layout_config()


    def _window_virtual_screen_bounds(self):
        return self._get_workspace_lifecycle_shortcuts_controller()._window_virtual_screen_bounds()


    def apply_saved_window_geometry(self):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_saved_window_geometry()


    def _safe_set_window_state(self, state):
        return self._get_workspace_lifecycle_shortcuts_controller()._safe_set_window_state(state)


    def _safe_get_window_state(self, win=None):
        return self._get_workspace_lifecycle_shortcuts_controller()._safe_get_window_state(win)


    def fit_window_to_current_screen(self, event=None):
        return self._get_workspace_lifecycle_shortcuts_controller().fit_window_to_current_screen(event)


    def center_window_on_current_screen(self, event=None):
        return self._get_workspace_lifecycle_shortcuts_controller().center_window_on_current_screen(event)


    def get_current_tab_title(self):
        return self._get_workspace_lifecycle_shortcuts_controller().get_current_tab_title()


    def _clean_tab_title(self, title):
        return self._get_workspace_lifecycle_shortcuts_controller()._clean_tab_title(title)


    def select_tab_by_title(self, title):
        return self._get_workspace_lifecycle_shortcuts_controller().select_tab_by_title(title)


    def apply_saved_selected_tab(self):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_saved_selected_tab()


    def apply_saved_or_default_sash(self, paned, attempt=0):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_saved_or_default_sash(paned, attempt)


    def _start_responsive_layout(self):
        return self._get_workspace_lifecycle_shortcuts_controller()._start_responsive_layout()


    def apply_window_workspace_profile(self, profile, *, persist=True):
        return self._get_app_config_workspace_controller().apply_window_workspace_profile(profile, persist=persist)


    def apply_window_workspace_profile_shortcut(self, profile, event=None):
        return self._get_app_config_workspace_controller().apply_window_workspace_profile_shortcut(profile, event)


    def save_personal_workspace_snapshot(self, event=None):
        return self._get_app_config_workspace_controller().save_personal_workspace_snapshot(event)


    def restore_personal_workspace_snapshot(self, event=None):
        return self._get_app_config_workspace_controller().restore_personal_workspace_snapshot(event)


    def reset_window_layout(self, save=True):
        return self._get_app_config_workspace_controller().reset_window_layout(save)


    def save_window_layout(self):
        return self._get_app_config_workspace_controller().save_window_layout()


    def schedule_layout_save(self, event=None):
        return self._get_app_config_workspace_controller().schedule_layout_save(event)


    def _walk_widgets_recursive(self, widget):
        return self._get_app_ui_infrastructure_controller()._walk_widgets_recursive(widget)


    def _widget_search_text(self, widget):
        return self._get_app_ui_infrastructure_controller()._widget_search_text(widget)


    def _get_tab_inner_for_widget(self, widget):
        return self._get_app_ui_infrastructure_controller()._get_tab_inner_for_widget(widget)


    def _select_tab_for_widget(self, widget):
        return self._get_app_ui_infrastructure_controller()._select_tab_for_widget(widget)


    def _scroll_to_widget_in_tab(self, widget, inner):
        return self._get_app_ui_infrastructure_controller()._scroll_to_widget_in_tab(widget, inner)


    def _focus_and_flash_setting_widget(self, widget):
        return self._get_app_ui_infrastructure_controller()._focus_and_flash_setting_widget(widget)


    def build_custom_tab_button_bar(self):
        return self._get_workspace_lifecycle_shortcuts_controller().build_custom_tab_button_bar()


    def on_notebook_tab_changed(self, event=None):
        return self._get_workspace_lifecycle_shortcuts_controller().on_notebook_tab_changed(event)


    def confirm_replace_current_project(self, operation_label='otwarciem innego projektu'):
        return self._get_workspace_lifecycle_shortcuts_controller().confirm_replace_current_project(operation_label)


    def has_unsaved_project_changes(self):
        return self._get_workspace_lifecycle_shortcuts_controller().has_unsaved_project_changes()


    def _widget_is_descendant_of(self, widget, ancestor):
        return self._get_workspace_lifecycle_shortcuts_controller()._widget_is_descendant_of(widget, ancestor)


    def _iter_all_widgets(self, root=None):
        return self._get_workspace_lifecycle_shortcuts_controller()._iter_all_widgets(root)


    def apply_project_edit_lock(self):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_project_edit_lock()


    def refresh_project_edit_lock_state(self, locked=None):
        return self._get_workspace_lifecycle_shortcuts_controller().refresh_project_edit_lock_state(locked)


    def toggle_project_edit_lock(self):
        return self._get_workspace_lifecycle_shortcuts_controller().toggle_project_edit_lock()


    def is_sensitive_project_parameter(self, key):
        return self._get_parameter_edit_history_controller().is_sensitive_project_parameter(key)


    def confirm_sensitive_parameter_change(self, key, old_value, new_value):
        return self._get_parameter_edit_history_controller().confirm_sensitive_parameter_change(key, old_value, new_value)


    def on_panel_mount_selected_confirmed(self, event=None, side=None):
        return self._get_app_workflow_actions_controller().on_panel_mount_selected_confirmed(event, side)


    def on_close(self):
        return self._get_workspace_lifecycle_shortcuts_controller().on_close()


    def apply_export_work_profile(self, profile):
        return self._get_app_workflow_actions_controller().apply_export_work_profile(profile)


    def _bind_mousewheel_to_canvas(self, canvas):
        return self._get_app_ui_infrastructure_controller()._bind_mousewheel_to_canvas(canvas)


    def blue_label_frame(self, parent, text='', padding=6, **kwargs):
        return self._get_app_ui_infrastructure_controller().blue_label_frame(parent, text, padding, **kwargs)


    def _configure_compact_styles(self):
        return self._get_app_ui_infrastructure_controller()._configure_compact_styles()


    def create_scrollable_tab(self, notebook, title):
        return self._get_app_ui_infrastructure_controller().create_scrollable_tab(notebook, title)


    def get_pcb_component_profiles(self):
        return self._get_case_design_assistant_controller().get_pcb_component_profiles()


    def apply_pcb_component_profile(self):
        return self._get_case_design_assistant_controller().apply_pcb_component_profile()


    def show_pcb_component_profile_details(self):
        return self._get_case_design_assistant_controller().show_pcb_component_profile_details()


    def get_printer_tolerance_profiles(self):
        return self._get_case_design_assistant_controller().get_printer_tolerance_profiles()


    def apply_printer_tolerance_profile(self):
        return self._get_case_design_assistant_controller().apply_printer_tolerance_profile()


    def show_printer_tolerance_profile_details(self):
        return self._get_case_design_assistant_controller().show_printer_tolerance_profile_details()


    def _set_initial_sash_positions(self, paned, attempt=0):
        return self._get_app_ui_infrastructure_controller()._set_initial_sash_positions(paned, attempt)


    def _project_center_snapshot(self):
        return self._get_project_center_constraints_controller()._project_center_snapshot()


    def show_project_center(self):
        return self._get_project_center_constraints_controller().show_project_center()


    def _smart_edit_collect_selection(self):
        return self._get_project_center_constraints_controller()._smart_edit_collect_selection()


    def _smart_edit_get_item(self, ref):
        return self._get_project_center_constraints_controller()._smart_edit_get_item(ref)


    def _smart_edit_refresh_after_apply(self, refs):
        return self._get_project_center_constraints_controller()._smart_edit_refresh_after_apply(refs)


    def _constraint_ensure_element_ids(self):
        return self._get_project_center_constraints_controller()._constraint_ensure_element_ids()


    def _constraint_ref_label(self, ref):
        return self._get_project_center_constraints_controller()._constraint_ref_label(ref)


    def _constraint_find_element(self, ref):
        return self._get_project_center_constraints_controller()._constraint_find_element(ref)


    def _constraint_anchor_position(self, anchor_id, params=None):
        return self._get_project_center_constraints_controller()._constraint_anchor_position(anchor_id, params)


    def _constraint_ref_position(self, ref, params=None):
        return self._get_project_center_constraints_controller()._constraint_ref_position(ref, params)


    def _constraint_set_axis(self, ref, axis, value):
        return self._get_project_center_constraints_controller()._constraint_set_axis(ref, axis, value)


    def _constraint_available_refs(self):
        return self._get_project_center_constraints_controller()._constraint_available_refs()


    def _constraint_relation_axes(self, relation, source_pos, target_pos):
        return self._get_project_center_constraints_controller()._constraint_relation_axes(relation, source_pos, target_pos)


    def validate_project_constraints(self, params=None):
        return self._get_project_center_constraints_controller().validate_project_constraints(params)


    def solve_project_constraints(self, params=None, refresh=True, record_undo=False, parent=None):
        return self._get_project_center_constraints_controller().solve_project_constraints(params, refresh, record_undo, parent)


    def show_project_constraints_center(self):
        return self._get_project_center_constraints_controller().show_project_constraints_center()


    def show_smart_group_edit_center(self):
        return self._get_project_center_constraints_controller().show_smart_group_edit_center()


    def _build_top_status_bar(self, parent):
        return self._get_workspace_lifecycle_shortcuts_controller()._build_top_status_bar(parent)


    def apply_top_tools_visibility(self):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_top_tools_visibility()


    def toggle_top_tools_visibility(self):
        return self._get_workspace_lifecycle_shortcuts_controller().toggle_top_tools_visibility()


    def apply_workspace_focus_mode(self, persist=True):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_workspace_focus_mode(persist)


    def toggle_workspace_focus_mode(self):
        return self._get_workspace_lifecycle_shortcuts_controller().toggle_workspace_focus_mode()


    def apply_preview_workspace_preset(self, preset):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_preview_workspace_preset(preset)


    def get_custom_shortcut_definitions(self):
        return self._get_workspace_lifecycle_shortcuts_controller().get_custom_shortcut_definitions()


    def get_custom_shortcut_choices(self):
        return self._get_workspace_lifecycle_shortcuts_controller().get_custom_shortcut_choices()


    def shortcut_event_to_display(self, event):
        return self._get_workspace_lifecycle_shortcuts_controller().shortcut_event_to_display(event)


    def shortcut_display_to_tk_sequence(self, display):
        return self._get_workspace_lifecycle_shortcuts_controller().shortcut_display_to_tk_sequence(display)


    def get_custom_shortcuts(self):
        return self._get_workspace_lifecycle_shortcuts_controller().get_custom_shortcuts()


    def get_shortcut_display(self, shortcut_id):
        return self._get_workspace_lifecycle_shortcuts_controller().get_shortcut_display(shortcut_id)


    def apply_custom_shortcut_bindings(self):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_custom_shortcut_bindings()


    def save_custom_shortcuts(self, values):
        return self._get_workspace_lifecycle_shortcuts_controller().save_custom_shortcuts(values)


    def reset_custom_shortcuts_to_defaults(self):
        return self._get_workspace_lifecycle_shortcuts_controller().reset_custom_shortcuts_to_defaults()


    def build_custom_shortcuts_profile(self):
        return self._get_workspace_lifecycle_shortcuts_controller().build_custom_shortcuts_profile()


    def export_custom_shortcuts_profile(self, parent=None):
        return self._get_workspace_lifecycle_shortcuts_controller().export_custom_shortcuts_profile(parent)


    def import_custom_shortcuts_profile(self, parent=None):
        return self._get_workspace_lifecycle_shortcuts_controller().import_custom_shortcuts_profile(parent)


    def apply_preview_workspace_preset_shortcut(self, preset, event=None):
        return self._get_workspace_lifecycle_shortcuts_controller().apply_preview_workspace_preset_shortcut(preset, event)


    def toggle_workspace_focus_mode_shortcut(self, event=None):
        return self._get_workspace_lifecycle_shortcuts_controller().toggle_workspace_focus_mode_shortcut(event)


    def install_priority_arrow_key_router(self):
        from caselab_runtime.app_bootstrap_workspace import install_priority_arrow_key_router
        return install_priority_arrow_key_router(self)


    def _build_ui(self):
        return self._get_app_bootstrap_workspace_controller().build_main_workspace()


    def get_smart_panel_pocket_tooltip(self, key, label=""):
        return self._get_smart_tooltips_controller().get_smart_panel_pocket_tooltip(key, label)


    def get_smart_pcb_post_tooltip(self, key, label=""):
        return self._get_smart_tooltips_controller().get_smart_pcb_post_tooltip(key, label)


    def get_smart_lid_display_tooltip(self, key, label=""):
        return self._get_smart_tooltips_controller().get_smart_lid_display_tooltip(key, label)


    def get_smart_divider_preview_tooltip(self, key, label=""):
        return self._get_smart_tooltips_controller().get_smart_divider_preview_tooltip(key, label)


    def get_smart_export_project_tooltip(self, key, label=""):
        return self._get_smart_tooltips_controller().get_smart_export_project_tooltip(key, label)


    def get_smart_electronics_cutout_tooltip(self, key, label=""):
        return self._get_smart_tooltips_controller().get_smart_electronics_cutout_tooltip(key, label)


    def get_smart_print_strength_tooltip(self, key, label=""):
        return self._get_smart_tooltips_controller().get_smart_print_strength_tooltip(key, label)


    def get_field_tooltip_text(self, key, label=""):
        return self._get_smart_tooltips_controller().get_field_tooltip_text(key, label)


    def get_smart_control_tooltip(self, widget, text=""):
        return self._get_smart_tooltips_controller().get_smart_control_tooltip(widget, text)


    def get_smart_action_button_tooltip(self, text, widget=None):
        return self._get_smart_tooltips_controller().get_smart_action_button_tooltip(text, widget)


    def widget_is_inside_attr(self, widget, attr_name):
        return self._get_smart_tooltips_controller().widget_is_inside_attr(widget, attr_name)


    def widget_is_tab_button(self, widget):
        return self._get_smart_tooltips_controller().widget_is_tab_button(widget)


    def get_generic_widget_tooltip(self, widget):
        return self._get_smart_tooltips_controller().get_generic_widget_tooltip(widget)


    def attach_global_desktop_help(self):
        return self._get_smart_tooltips_controller().attach_global_desktop_help()


    def attach_tooltip_to_widget_attr(self, attr_name, key, label=""):
        return self._get_smart_tooltips_controller().attach_tooltip_to_widget_attr(attr_name, key, label)


    def get_wall_for_smart_hint(self, kind):
        return self._get_smart_tooltips_controller().get_wall_for_smart_hint(kind)


    def get_smart_xyz_tooltip(self, kind, axis):
        return self._get_smart_tooltips_controller().get_smart_xyz_tooltip(kind, axis)


    def get_current_hole_type_for_hint(self):
        return self._get_smart_tooltips_controller().get_current_hole_type_for_hint()


    def get_current_feature_mode_for_hint(self):
        return self._get_smart_tooltips_controller().get_current_feature_mode_for_hint()


    def get_current_text_mode_for_hint(self):
        return self._get_smart_tooltips_controller().get_current_text_mode_for_hint()


    def get_smart_hole_size_tooltip(self, field):
        return self._get_smart_tooltips_controller().get_smart_hole_size_tooltip(field)


    def get_smart_hole_mode_tooltip(self, field):
        return self._get_smart_tooltips_controller().get_smart_hole_mode_tooltip(field)


    def get_smart_text_shape_tooltip(self, field):
        return self._get_smart_tooltips_controller().get_smart_text_shape_tooltip(field)


    def refresh_smart_shape_tooltips(self):
        return self._get_smart_tooltips_controller().refresh_smart_shape_tooltips()


    def refresh_smart_xyz_tooltips(self):
        return self._get_smart_tooltips_controller().refresh_smart_xyz_tooltips()


    def attach_manual_field_tooltips(self):
        return self._get_smart_tooltips_controller().attach_manual_field_tooltips()


    def close_active_field_tooltip(self):
        return self._get_smart_tooltips_controller().close_active_field_tooltip()


    def close_all_field_tooltips(self):
        return self._get_smart_tooltips_controller().close_all_field_tooltips()


    def bind_global_tooltip_autoclose_events(self):
        return self._get_smart_tooltips_controller().bind_global_tooltip_autoclose_events()


    def attach_field_tooltip(self, widget, text):
        return self._get_smart_tooltips_controller().attach_field_tooltip(widget, text)


    def is_boolean_param_key(self, key):
        return self._get_app_ui_infrastructure_controller().is_boolean_param_key(key)


    def is_count_param_key(self, key):
        return self._get_app_ui_infrastructure_controller().is_count_param_key(key)


    def _add_entry(self, parent, row, label, key, unit='mm', width=UI_ENTRY_WIDTH, column=0, expand=False):
        return self._get_app_ui_infrastructure_controller()._add_entry(parent, row, label, key, unit, width, column, expand)


    def _add_case_entry(self, parent, row, label, key, unit='mm', width=UI_ENTRY_WIDTH):
        return self._get_app_ui_infrastructure_controller()._add_case_entry(parent, row, label, key, unit, width)


    def _bind_live_preview(self):
        return self._get_app_ui_infrastructure_controller()._bind_live_preview()


    def is_parameter_undo_widget(self, widget):
        return self._get_parameter_edit_history_controller().is_parameter_undo_widget(widget)


    def mark_parameter_widget_user_edit(self, event=None):
        return self._get_parameter_edit_history_controller().mark_parameter_widget_user_edit(event)


    def block_parameter_mousewheel_change(self, event=None):
        return self._get_parameter_edit_history_controller().block_parameter_mousewheel_change(event)


    def on_parameter_edit_commit_explicit(self, event=None):
        return self._get_parameter_edit_history_controller().on_parameter_edit_commit_explicit(event)


    def ensure_parameter_undo_widget_bound(self, widget, key=None):
        return self._get_parameter_edit_history_controller().ensure_parameter_undo_widget_bound(widget, key)


    def get_parameter_widget_value(self, widget):
        return self._get_parameter_edit_history_controller().get_parameter_widget_value(widget)


    def register_parameter_widget_key(self, widget, key):
        return self._get_parameter_edit_history_controller().register_parameter_widget_key(widget, key)


    def bind_object_editor_undo_controls(self):
        return self._get_parameter_edit_history_controller().bind_object_editor_undo_controls()


    def is_parameter_option_undo_widget(self, widget):
        return self._get_parameter_edit_history_controller().is_parameter_option_undo_widget(widget)


    def ensure_parameter_option_undo_widget_bound(self, widget):
        return self._get_parameter_edit_history_controller().ensure_parameter_option_undo_widget_bound(widget)


    def iter_parameter_widgets(self, root=None):
        return self._get_parameter_edit_history_controller().iter_parameter_widgets(root)


    def bind_parameter_undo_controls(self):
        return self._get_parameter_edit_history_controller().bind_parameter_undo_controls()


    def on_parameter_edit_begin(self, event=None):
        return self._get_parameter_edit_history_controller().on_parameter_edit_begin(event)


    def on_parameter_edit_commit(self, event=None):
        return self._get_parameter_edit_history_controller().on_parameter_edit_commit(event)


    def get_parameter_key_for_widget(self, widget):
        return self._get_parameter_edit_history_controller().get_parameter_key_for_widget(widget)


    def push_parameter_value_undo(self, param_key, old_value, new_value, label='edycja parametru'):
        return self._get_parameter_edit_history_controller().push_parameter_value_undo(param_key, old_value, new_value, label)


    def restore_parameter_value_change(self, item, use_old=True):
        return self._get_parameter_edit_history_controller().restore_parameter_value_change(item, use_old)


    def undo_parameter_value_change(self):
        return self._get_parameter_edit_history_controller().undo_parameter_value_change()


    def redo_parameter_value_change(self):
        return self._get_parameter_edit_history_controller().redo_parameter_value_change()


    def commit_parameter_edit_for_widget(self, widget, label='edycja parametru', require_sensitive_confirmation=False):
        return self._get_parameter_edit_history_controller().commit_parameter_edit_for_widget(widget, label, require_sensitive_confirmation)


    def commit_active_parameter_edit_for_undo(self):
        return self._get_parameter_edit_history_controller().commit_active_parameter_edit_for_undo()


    def select_app_tab(self, tab_attr):
        return self._get_preview_interaction_core_controller().select_app_tab(tab_attr)


    def jump_to_selected_element_settings(self, kind, data=None):
        return self._get_preview_interaction_core_controller().jump_to_selected_element_settings(kind, data)


    def get_entry_float(self, key, default=0.0):
        return self._get_preview_interaction_core_controller().get_entry_float(key, default)


    def set_entry_value(self, key, value):
        return self._get_preview_interaction_core_controller().set_entry_value(key, value)


    def get_preview_panel_lock_enabled(self):
        return self._get_preview_interaction_core_controller().get_preview_panel_lock_enabled()


    def get_preview_snap_enabled(self):
        return self._get_preview_interaction_core_controller().get_preview_snap_enabled()


    def get_preview_snap_step(self):
        return self._get_preview_interaction_core_controller().get_preview_snap_step()


    def snap_preview_value(self, value):
        return self._get_preview_interaction_core_controller().snap_preview_value(value)


    def clamp_preview_value(self, value, min_value, max_value):
        return self._get_preview_interaction_core_controller().clamp_preview_value(value, min_value, max_value)


    def get_display_drag_bounds(self, target='lid_display_window'):
        return self._get_preview_interaction_core_controller().get_display_drag_bounds(target)


    def get_panel_drag_bounds(self, side, panel_w, panel_h):
        return self._get_preview_interaction_core_controller().get_panel_drag_bounds(side, panel_w, panel_h)


    def apply_panel_preview_position(self, side, new_x, new_z, *, original_panel=None, original_holes=None, original_texts=None, refresh_lists=False):
        return self._get_preview_interaction_core_controller().apply_panel_preview_position(side, new_x, new_z, original_panel=original_panel, original_holes=original_holes, original_texts=original_texts, refresh_lists=refresh_lists)


    def _flush_hole_drag_live_preview(self):
        return self._get_preview_interaction_core_controller()._flush_hole_drag_live_preview()


    def schedule_hole_drag_live_preview(self, max_fps=30):
        return self._get_preview_interaction_core_controller().schedule_hole_drag_live_preview(max_fps)


    def finish_hole_drag_live_preview(self):
        return self._get_preview_interaction_core_controller().finish_hole_drag_live_preview()


    def _flush_panel_drag_live_preview(self):
        return self._get_preview_interaction_core_controller()._flush_panel_drag_live_preview()


    def schedule_panel_drag_live_preview(self, max_fps=28):
        return self._get_preview_interaction_core_controller().schedule_panel_drag_live_preview(max_fps)


    def finish_panel_drag_live_preview(self):
        return self._get_preview_interaction_core_controller().finish_panel_drag_live_preview()


    def _flush_auto_view_drag_live_preview(self):
        return self._get_preview_interaction_core_controller()._flush_auto_view_drag_live_preview()


    def schedule_auto_view_drag_live_preview(self, max_fps=32):
        return self._get_preview_interaction_core_controller().schedule_auto_view_drag_live_preview(max_fps)


    def finish_auto_view_drag_live_preview(self):
        return self._get_preview_interaction_core_controller().finish_auto_view_drag_live_preview()


    def format_preview_value(self, value):
        return self._get_preview_interaction_core_controller().format_preview_value(value)


    def get_preview_view_offsets_config(self):
        return self._get_preview_interaction_core_controller().get_preview_view_offsets_config()


    def reset_preview_view_offsets(self, redraw=True, save=True):
        return self._get_preview_interaction_core_controller().reset_preview_view_offsets(redraw, save)


    def save_preview_view_offsets(self):
        return self._get_preview_interaction_core_controller().save_preview_view_offsets()


    def find_preview_hitbox_at(self, x, y, prefer_panel=False):
        return self._get_preview_interaction_core_controller().find_preview_hitbox_at(x, y, prefer_panel)


    def get_panel_holes_to_move(self, side, panel_x, panel_z, panel_w, panel_h, copy_enabled=True):
        return self._get_preview_interaction_core_controller().get_panel_holes_to_move(side, panel_x, panel_z, panel_w, panel_h, copy_enabled)


    def get_panel_texts_to_move(self, side, panel_x, panel_z, panel_w, panel_h, copy_enabled=True):
        return self._get_preview_interaction_core_controller().get_panel_texts_to_move(side, panel_x, panel_z, panel_w, panel_h, copy_enabled)


    def set_preview_ruler_button_visual(self, active=None):
        return self._get_preview_tools_overlays_controller().set_preview_ruler_button_visual(active)


    def set_preview_ruler_mode(self, mode):
        return self._get_preview_tools_overlays_controller().set_preview_ruler_mode(mode)


    def toggle_preview_ruler_line(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_ruler_line()


    def toggle_preview_ruler_ab(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_ruler_ab()


    def toggle_preview_ruler_multi(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_ruler_multi()


    def toggle_preview_ruler(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_ruler()


    def exit_preview_ruler(self, event=None):
        return self._get_preview_tools_overlays_controller().exit_preview_ruler(event)


    def clear_preview_ruler(self):
        return self._get_preview_tools_overlays_controller().clear_preview_ruler()


    def _distance_point_to_segment_px(self, px, py, x1, y1, x2, y2):
        return self._get_preview_tools_overlays_controller()._distance_point_to_segment_px(px, py, x1, y1, x2, y2)


    def find_preview_line_segment_near(self, x, y, tolerance=8):
        return self._get_preview_tools_overlays_controller().find_preview_line_segment_near(x, y, tolerance)


    def preview_ruler_canvas_to_model(self, p):
        return self._get_preview_tools_overlays_controller().preview_ruler_canvas_to_model(p)


    def preview_ruler_model_to_canvas(self, p):
        return self._get_preview_tools_overlays_controller().preview_ruler_model_to_canvas(p)


    def snap_preview_ruler_point(self, x, y, tolerance=None):
        return self._get_preview_tools_overlays_controller().snap_preview_ruler_point(x, y, tolerance)


    def handle_preview_ruler_click(self, event):
        return self._get_preview_tools_overlays_controller().handle_preview_ruler_click(event)


    def format_preview_ruler_measurement(self, p1, p2):
        return self._get_preview_tools_overlays_controller().format_preview_ruler_measurement(p1, p2)


    def clear_preview_ruler_measurement(self, number):
        return self._get_preview_tools_overlays_controller().clear_preview_ruler_measurement(number)


    def add_preview_ruler_clear_menu_items(self, menu):
        return self._get_preview_tools_overlays_controller().add_preview_ruler_clear_menu_items(menu)


    def add_preview_ruler_measurement(self, mode, points):
        return self._get_preview_tools_overlays_controller().add_preview_ruler_measurement(mode, points)


    def draw_preview_ruler_overlay(self):
        return self._get_preview_tools_overlays_controller().draw_preview_ruler_overlay()


    def find_preview_ruler_label_hitbox(self, x, y):
        return self._get_preview_tools_overlays_controller().find_preview_ruler_label_hitbox(x, y)


    def find_preview_guide_info_box_hitbox(self, x, y):
        return self._get_preview_tools_overlays_controller().find_preview_guide_info_box_hitbox(x, y)


    def find_preview_position_hud_hitbox(self, x, y):
        return self._get_preview_tools_overlays_controller().find_preview_position_hud_hitbox(x, y)


    def find_body_space_overlay_hitbox(self, x, y):
        return self._get_preview_tools_overlays_controller().find_body_space_overlay_hitbox(x, y)


    def toggle_body_space_overlay_collapsed(self):
        return self._get_preview_tools_overlays_controller().toggle_body_space_overlay_collapsed()


    def on_preview_motion(self, event):
        return self._get_preview_interaction_core_controller().on_preview_motion(event)


    def on_preview_leave(self, event=None):
        return self._get_preview_interaction_core_controller().on_preview_leave(event)


    def on_preview_multi_select_mode_changed(self):
        return self._get_preview_interaction_core_controller().on_preview_multi_select_mode_changed()


    def clear_preview_multi_selection_command(self):
        return self._get_preview_interaction_core_controller().clear_preview_multi_selection_command()


    def select_all_visible_preview_edit_elements(self):
        return self._get_preview_interaction_core_controller().select_all_visible_preview_edit_elements()


    def invert_visible_preview_edit_selection(self):
        return self._get_preview_interaction_core_controller().invert_visible_preview_edit_selection()


    def clear_group_selection_on_escape(self, event=None):
        return self._get_preview_interaction_core_controller().clear_group_selection_on_escape(event)


    def on_preview_multi_modifier_press(self, event):
        return self._get_preview_interaction_core_controller().on_preview_multi_modifier_press(event)


    def get_selected_text_index_from_preview(self):
        return self._get_preview_interaction_core_controller().get_selected_text_index_from_preview()


    def clear_text_selection_from_preview(self):
        return self._get_preview_interaction_core_controller().clear_text_selection_from_preview()


    def _global_delete_focus_is_text_input(self, widget):
        return self._get_preview_interaction_core_controller()._global_delete_focus_is_text_input(widget)


    def on_global_delete_key(self, event=None):
        return self._get_preview_interaction_core_controller().on_global_delete_key(event)


    def clear_hole_selection_from_preview(self):
        return self._get_preview_interaction_core_controller().clear_hole_selection_from_preview()


    def get_editable_multi_selection_items(self):
        return self._get_preview_interaction_core_controller().get_editable_multi_selection_items()


    def validate_multi_selection_common_plane(self, minimum=2):
        return self._get_preview_interaction_core_controller().validate_multi_selection_common_plane(minimum)


    def finish_multi_selection_edit(self, description, count):
        return self._get_preview_interaction_core_controller().finish_multi_selection_edit(description, count)


    def align_multi_selection_axis(self, axis_index):
        return self._get_preview_interaction_core_controller().align_multi_selection_axis(axis_index)


    def distribute_multi_selection_axis(self, axis_index):
        return self._get_preview_selection_edit_controller().distribute_multi_selection_axis(axis_index)


    def move_multi_selection_axis_exact(self, axis_index):
        return self._get_preview_selection_edit_controller().move_multi_selection_axis_exact(axis_index)


    def edit_multi_selection_properties(self):
        return self._get_preview_selection_edit_controller().edit_multi_selection_properties()


    def create_multi_selection_linear_series(self, axis_index):
        return self._get_preview_selection_edit_controller().create_multi_selection_linear_series(axis_index)


    def create_multi_selection_grid_series(self):
        return self._get_preview_selection_edit_controller().create_multi_selection_grid_series()


    def mirror_multi_selection_axis(self, axis_index):
        return self._get_preview_selection_edit_controller().mirror_multi_selection_axis(axis_index)


    def center_multi_selection_axis(self, axis_index):
        return self._get_preview_selection_edit_controller().center_multi_selection_axis(axis_index)


    def get_selected_wall_copy_source(self):
        return self._get_preview_selection_edit_controller().get_selected_wall_copy_source()

    def copy_multi_selection_to_wall(self, target_wall):
        return self._get_preview_selection_edit_controller().copy_multi_selection_to_wall(target_wall)

    def copy_multi_selection_to_opposite_wall(self, mirror_axis_a=False):
        return self._get_preview_selection_edit_controller().copy_multi_selection_to_opposite_wall(mirror_axis_a)


    def set_multi_selection_lock(self, locked):
        return self._get_preview_selection_edit_controller().set_multi_selection_lock(locked)


    def hide_multi_selection(self):
        return self._get_preview_selection_edit_controller().hide_multi_selection()


    def _edit_shortcut_native_widget_active(self):
        return self._get_preview_selection_edit_controller()._edit_shortcut_native_widget_active()


    def _project_edit_is_locked(self):
        return self._get_preview_selection_edit_controller()._project_edit_is_locked()


    def get_selected_edit_elements_for_clipboard(self):
        return self._get_preview_selection_edit_controller().get_selected_edit_elements_for_clipboard()


    def copy_selected_edit_elements(self):
        return self._get_preview_selection_edit_controller().copy_selected_edit_elements()


    def _offset_copied_edit_item(self, item, offset_mm):
        return self._get_preview_selection_edit_controller()._offset_copied_edit_item(item, offset_mm)


    def paste_edit_elements(self, offset_mm=5.0):
        return self._get_preview_selection_edit_controller().paste_edit_elements(offset_mm)


    def duplicate_selected_edit_elements(self):
        return self._get_preview_selection_edit_controller().duplicate_selected_edit_elements()


    def copy_selected_edit_elements_shortcut(self, event=None):
        return self._get_preview_selection_edit_controller().copy_selected_edit_elements_shortcut(event)


    def paste_edit_elements_shortcut(self, event=None):
        return self._get_preview_selection_edit_controller().paste_edit_elements_shortcut(event)


    def duplicate_selected_edit_elements_shortcut(self, event=None):
        return self._get_preview_selection_edit_controller().duplicate_selected_edit_elements_shortcut(event)


    def get_selected_preview_toolbar_summary(self):
        return self._get_preview_selection_edit_controller().get_selected_preview_toolbar_summary()


    def update_selected_preview_toolbar(self):
        return self._get_preview_selection_edit_controller().update_selected_preview_toolbar()


    def toolbar_hide_selected_preview_element(self):
        return self._get_preview_selection_edit_controller().toolbar_hide_selected_preview_element()


    def toolbar_lock_selected_preview_element(self):
        return self._get_preview_selection_edit_controller().toolbar_lock_selected_preview_element()


    def snap_value_force(self, value, step=None):
        return self._get_preview_selection_edit_controller().snap_value_force(value, step)


    def snap_selected_preview_element_now(self):
        return self._get_preview_selection_edit_controller().snap_selected_preview_element_now()


    def get_current_preview_selection(self):
        return self._get_preview_selection_edit_controller().get_current_preview_selection()


    # R9.3D14: publiczna granica delegacji dla elementów DISPLAY.
    # PreviewInteractionController działa na głównym CaseLabApp i przez __getattr__
    # oczekuje tych metod właśnie tutaj. Brak delegatów powodował cichy no-op:
    # get_preview_display_position_fields() rzucało AttributeError, które handler
    # strzałek zamieniał na fields=None i kończył przez return "break".
    # R9.4C DISPLAY DELEGATE FREEZE: te trzy delegaty są częścią kontraktu
    # CaseLabApp -> PreviewSelectionEditController i nie mogą zniknąć w refaktorze.
    def normalize_preview_display_target(self, target):
        return self._get_preview_selection_edit_controller().normalize_preview_display_target(target)


    def get_preview_display_position_fields(self, target):
        return self._get_preview_selection_edit_controller().get_preview_display_position_fields(target)


    def get_preview_display_target_label(self, target):
        return self._get_preview_selection_edit_controller().get_preview_display_target_label(target)


    def get_preview_side_var(self, side, prefix='visible'):
        return self._get_preview_selection_edit_controller().get_preview_side_var(side, prefix)


    def get_preview_side_locked(self, side):
        return self._get_preview_selection_edit_controller().get_preview_side_locked(side)


    def set_preview_side_visibility(self, side, visible):
        return self._get_preview_selection_edit_controller().set_preview_side_visibility(side, visible)


    def set_preview_side_lock(self, side, locked):
        return self._get_preview_selection_edit_controller().set_preview_side_lock(side, locked)


    def set_selected_preview_visibility(self, visible):
        return self._get_preview_selection_edit_controller().set_selected_preview_visibility(visible)


    def set_selected_preview_lock(self, locked):
        return self._get_preview_selection_edit_controller().set_selected_preview_lock(locked)


    def is_selected_preview_locked_for_menu(self, selected=None):
        return self._get_preview_selection_edit_controller().is_selected_preview_locked_for_menu(selected)


    def preview_position_edit_is_blocked(self, selected=None, action="Zmiana pozycji"):
        return self._get_preview_selection_edit_controller().preview_position_edit_is_blocked(selected, action)


    def show_all_preview_sides_from_context(self):
        return self._get_preview_selection_edit_controller().show_all_preview_sides_from_context()


    def show_all_preview_elements_from_context(self):
        return self._get_preview_selection_edit_controller().show_all_preview_elements_from_context()


    def unlock_all_preview_items_from_context(self):
        return self._get_preview_selection_edit_controller().unlock_all_preview_items_from_context()


    def on_preview_context_menu(self, event):
        return self._get_preview_selection_edit_controller().on_preview_context_menu(event)


    def delete_selected_preview_element(self):
        return self._get_preview_selection_edit_controller().delete_selected_preview_element()


    def on_preview_floating_overlays_lock_changed(self):
        return self._get_preview_selection_edit_controller().on_preview_floating_overlays_lock_changed()


    def preview_floating_overlays_locked(self):
        return self._get_preview_selection_edit_controller().preview_floating_overlays_locked()


    def on_preview_floating_overlays_edge_snap_changed(self):
        return self._get_preview_selection_edit_controller().on_preview_floating_overlays_edge_snap_changed()


    def snap_preview_floating_overlay_to_edges(self, overlay_kind, threshold=18.0, margin=8.0):
        return self._get_preview_selection_edit_controller().snap_preview_floating_overlay_to_edges(overlay_kind, threshold, margin)


    def reset_all_preview_floating_overlays(self):
        return self._get_preview_selection_edit_controller().reset_all_preview_floating_overlays()


    def show_all_preview_overlays(self):
        return self._get_preview_selection_edit_controller().show_all_preview_overlays()


    def reset_preview_floating_overlay_position(self, overlay_kind, redraw=True):
        return self._get_preview_selection_edit_controller().reset_preview_floating_overlay_position(overlay_kind, redraw)


    def on_preview_double_click_info(self, event):
        return self._get_preview_selection_edit_controller().on_preview_double_click_info(event)


    def show_selected_preview_element_info(self):
        return self._get_preview_selection_edit_controller().show_selected_preview_element_info()


    def show_floating_preview_object_info(self, title, body):
        return self._get_preview_selection_edit_controller().show_floating_preview_object_info(title, body)


    def refresh_floating_preview_object_info(self):
        return self._get_preview_selection_edit_controller().refresh_floating_preview_object_info()


    def close_floating_preview_object_info(self):
        return self._get_preview_selection_edit_controller().close_floating_preview_object_info()


    def update_floating_preview_object_info_if_open(self):
        return self._get_preview_selection_edit_controller().update_floating_preview_object_info_if_open()


    def schedule_floating_preview_object_info_update(self, delay=120):
        return self._get_preview_selection_edit_controller().schedule_floating_preview_object_info_update(delay)


    def _run_floating_preview_object_info_update(self):
        return self._get_preview_selection_edit_controller()._run_floating_preview_object_info_update()


    def _fmt_mm(self, value):
        return self._get_preview_selection_edit_controller()._fmt_mm(value)


    def _edge_info_rect(self, center_x, center_y, width_x, height_y, total_w, total_h, label_x='X', label_y='Y'):
        return self._get_preview_selection_edit_controller()._edge_info_rect(center_x, center_y, width_x, height_y, total_w, total_h, label_x, label_y)


    def build_preview_element_info(self, kind, data):
        return self._get_preview_selection_edit_controller().build_preview_element_info(kind, data)


    def copy_selected_preview_element(self):
        return self._get_preview_selection_edit_controller().copy_selected_preview_element()


    def snap_selected_pcb_clip_to_board(self, mode):
        return self._get_preview_selection_edit_controller().snap_selected_pcb_clip_to_board(mode)


    def move_selected_preview_element_by_arrow(self, event=None):
        return self._get_preview_selection_edit_controller().move_selected_preview_element_by_arrow(event)


    def align_selected_preview_element(self, axis='both'):
        return self._get_preview_selection_edit_controller().align_selected_preview_element(axis)


    def toggle_max_preview_mode(self):
        return self._get_preview_navigation_camera_controller().toggle_max_preview_mode()


    def toggle_left_side_panel(self):
        return self._get_preview_navigation_camera_controller().toggle_left_side_panel()


    def apply_max_preview_mode(self):
        return self._get_preview_navigation_camera_controller().apply_max_preview_mode()


    def get_main_preview_zoom_factor(self):
        return self._get_preview_navigation_camera_controller().get_main_preview_zoom_factor()


    def update_main_preview_zoom_label(self):
        return self._get_preview_navigation_camera_controller().update_main_preview_zoom_label()


    def set_main_preview_zoom_percent(self, percent, redraw=True):
        return self._get_preview_navigation_camera_controller().set_main_preview_zoom_percent(percent, redraw)


    def on_main_preview_zoom_preset_changed(self, event=None):
        return self._get_preview_navigation_camera_controller().on_main_preview_zoom_preset_changed(event)


    def zoom_main_preview_keyboard_in(self, event=None):
        return self._get_preview_navigation_camera_controller().zoom_main_preview_keyboard_in(event)


    def zoom_main_preview_keyboard_out(self, event=None):
        return self._get_preview_navigation_camera_controller().zoom_main_preview_keyboard_out(event)


    def zoom_main_preview_keyboard_reset(self, event=None):
        return self._get_preview_navigation_camera_controller().zoom_main_preview_keyboard_reset(event)


    def capture_main_preview_view(self):
        return self._get_preview_navigation_camera_controller().capture_main_preview_view()


    def capture_preview_scene_state(self):
        return self._get_preview_navigation_camera_controller().capture_preview_scene_state()


    def apply_preview_scene_state(self, state):
        return self._get_preview_navigation_camera_controller().apply_preview_scene_state(state)


    def get_preview_camera_bookmark(self, slot):
        return self._get_preview_navigation_camera_controller().get_preview_camera_bookmark(slot)


    def get_preview_camera_bookmark_label(self, slot):
        return self._get_preview_navigation_camera_controller().get_preview_camera_bookmark_label(slot)


    def save_preview_camera_bookmark(self, slot, ask_name=True):
        return self._get_preview_navigation_camera_controller().save_preview_camera_bookmark(slot, ask_name)


    def restore_preview_camera_bookmark(self, slot):
        return self._get_preview_navigation_camera_controller().restore_preview_camera_bookmark(slot)


    def clear_preview_camera_bookmark(self, slot):
        return self._get_preview_navigation_camera_controller().clear_preview_camera_bookmark(slot)


    def clear_all_preview_camera_bookmarks(self):
        return self._get_preview_navigation_camera_controller().clear_all_preview_camera_bookmarks()


    def refresh_preview_camera_bookmark_menu(self):
        return self._get_preview_navigation_camera_controller().refresh_preview_camera_bookmark_menu()


    def get_project_preview_camera_bookmark(self, slot):
        return self._get_preview_navigation_camera_controller().get_project_preview_camera_bookmark(slot)


    def get_project_preview_camera_bookmark_label(self, slot):
        return self._get_preview_navigation_camera_controller().get_project_preview_camera_bookmark_label(slot)


    def mark_project_camera_change(self):
        return self._get_preview_navigation_camera_controller().mark_project_camera_change()


    def save_project_preview_camera_bookmark(self, slot, ask_name=True):
        return self._get_preview_navigation_camera_controller().save_project_preview_camera_bookmark(slot, ask_name)


    def restore_project_preview_camera_bookmark(self, slot):
        return self._get_preview_navigation_camera_controller().restore_project_preview_camera_bookmark(slot)


    def restore_project_last_preview_view(self):
        return self._get_preview_navigation_camera_controller().restore_project_last_preview_view()


    def clear_project_preview_camera_bookmark(self, slot):
        return self._get_preview_navigation_camera_controller().clear_project_preview_camera_bookmark(slot)


    def clear_all_project_preview_camera_bookmarks(self):
        return self._get_preview_navigation_camera_controller().clear_all_project_preview_camera_bookmarks()


    def refresh_project_preview_camera_bookmark_menu(self):
        return self._get_preview_navigation_camera_controller().refresh_project_preview_camera_bookmark_menu()


    def push_main_preview_view_history(self):
        return self._get_preview_navigation_camera_controller().push_main_preview_view_history()


    def restore_previous_preview_view(self, event=None):
        return self._get_preview_navigation_camera_controller().restore_previous_preview_view(event)


    def get_selected_preview_canvas_bbox(self):
        return self._get_preview_navigation_camera_controller().get_selected_preview_canvas_bbox()


    def focus_selected_preview(self, event=None):
        return self._get_preview_navigation_camera_controller().focus_selected_preview(event)


    def focus_selected_preview_keyboard(self, event=None):
        return self._get_preview_navigation_camera_controller().focus_selected_preview_keyboard(event)


    def zoom_main_preview_in(self):
        return self._get_preview_navigation_camera_controller().zoom_main_preview_in()


    def zoom_main_preview_out(self):
        return self._get_preview_navigation_camera_controller().zoom_main_preview_out()


    def zoom_main_preview_reset(self):
        return self._get_preview_navigation_camera_controller().zoom_main_preview_reset()


    def fit_main_preview(self, event=None):
        return self._get_preview_navigation_camera_controller().fit_main_preview(event)


    def zoom_main_preview_at_pointer(self, event, zoom_in=True):
        return self._get_preview_navigation_camera_controller().zoom_main_preview_at_pointer(event, zoom_in)


    def get_preview_pan_mode(self):
        return self._get_preview_navigation_camera_controller().get_preview_pan_mode()


    def on_preview_pan_mode_changed(self, event=None):
        return self._get_preview_navigation_camera_controller().on_preview_pan_mode_changed(event)


    def is_alt_event(self, event):
        return self._get_preview_navigation_camera_controller().is_alt_event(event)


    def should_start_preview_left_pan(self, event, background_only=False, hitbox=None):
        return self._get_preview_navigation_camera_controller().should_start_preview_left_pan(event, background_only, hitbox)


    def get_main_preview_pan(self):
        return self._get_preview_navigation_camera_controller().get_main_preview_pan()


    def center_main_preview(self):
        return self._get_preview_navigation_camera_controller().center_main_preview()


    def on_main_preview_pan_start(self, event):
        return self._get_preview_navigation_camera_controller().on_main_preview_pan_start(event)


    def on_main_preview_pan_drag(self, event):
        return self._get_preview_navigation_camera_controller().on_main_preview_pan_drag(event)


    def on_main_preview_pan_end(self, event):
        return self._get_preview_navigation_camera_controller().on_main_preview_pan_end(event)


    def set_preview_modifier_key(self, key, pressed):
        return self._get_preview_navigation_camera_controller().set_preview_modifier_key(key, pressed)


    def reset_preview_modifier_keys_if_app_lost_focus(self, event=None):
        return self._get_preview_navigation_camera_controller().reset_preview_modifier_keys_if_app_lost_focus(event)


    def is_space_event(self, event=None):
        return self._get_preview_navigation_camera_controller().is_space_event(event)


    def is_ctrl_event(self, event):
        return self._get_preview_navigation_camera_controller().is_ctrl_event(event)


    def on_preview_mousewheel(self, event):
        return self._get_preview_navigation_camera_controller().on_preview_mousewheel(event)


    def is_shift_event(self, event):
        return self._get_preview_interaction_core_controller().is_shift_event(event)


    def is_ctrl_shift_event(self, event):
        return self._get_preview_interaction_core_controller().is_ctrl_shift_event(event)


    def is_multi_select_event(self, event):
        return self._get_preview_interaction_core_controller().is_multi_select_event(event)


    def sync_preview_multi_selection_to_trees(self):
        return self._get_preview_interaction_core_controller().sync_preview_multi_selection_to_trees()


    def normalize_preview_element(self, kind, data):
        return self._get_preview_interaction_core_controller().normalize_preview_element(kind, data)


    def preview_elements_equal(self, a, b):
        return self._get_preview_interaction_core_controller().preview_elements_equal(a, b)


    def add_preview_element_unique(self, items, kind, data):
        return self._get_preview_interaction_core_controller().add_preview_element_unique(items, kind, data)


    def collect_preview_elements_in_canvas_rect(self, x1, y1, x2, y2):
        return self._get_preview_interaction_core_controller().collect_preview_elements_in_canvas_rect(x1, y1, x2, y2)


    def apply_preview_marquee_selection(self, x1, y1, x2, y2, append=False):
        return self._get_preview_interaction_core_controller().apply_preview_marquee_selection(x1, y1, x2, y2, append)


    def is_preview_element_in_multi_selection(self, kind, **data):
        return self._get_preview_interaction_core_controller().is_preview_element_in_multi_selection(kind, **data)


    def clear_preview_multi_selection(self):
        return self._get_preview_interaction_core_controller().clear_preview_multi_selection()


    def toggle_preview_multi_selection(self, kind, data, anchor=None):
        return self._get_preview_interaction_core_controller().toggle_preview_multi_selection(kind, data, anchor)


    def get_preview_multi_selection(self):
        return self._get_preview_interaction_core_controller().get_preview_multi_selection()


    def capture_multi_selection_original_state(self):
        return self._get_preview_interaction_core_controller().capture_multi_selection_original_state()


    def restore_and_move_multi_selection_drag_state(self, captured, dx, dy):
        return self._get_preview_interaction_core_controller().restore_and_move_multi_selection_drag_state(captured, dx, dy)


    def move_one_preview_element_key_by_delta(self, element, dx, dy):
        return self._get_preview_interaction_core_controller().move_one_preview_element_key_by_delta(element, dx, dy)


    def move_preview_selection_group_by_delta(self, dx, dy):
        return self._get_preview_interaction_core_controller().move_preview_selection_group_by_delta(dx, dy)


    def on_preview_click(self, event):
        return self._get_preview_interaction_core_controller().on_preview_click(event)


    def select_preview_element(self, kind, data):
        return self._get_preview_interaction_core_controller().select_preview_element(kind, data)


    def _schedule_total_case_height_5050(self, event=None):
        return self._get_shell_dimensions_sync_controller()._schedule_total_case_height_5050(event)


    def _schedule_lower_half_height_sync(self, event=None):
        return self._get_shell_dimensions_sync_controller()._schedule_lower_half_height_sync(event)


    def _schedule_upper_half_height_sync(self, event=None):
        return self._get_shell_dimensions_sync_controller()._schedule_upper_half_height_sync(event)


    def _read_complete_half_height(self, key):
        return self._get_shell_dimensions_sync_controller()._read_complete_half_height(key)


    def _update_halves_sum_status(self, total, lower, upper):
        return self._get_shell_dimensions_sync_controller()._update_halves_sum_status(total, lower, upper)


    def _on_total_case_height_changed(self, event=None):
        return ui_event_dispatcher.dispatch(
            self, "_get_shell_dimensions_sync_controller",
            "_on_total_case_height_changed", event
        )



    def _on_lower_half_height_changed(self, event=None):
        return ui_event_dispatcher.dispatch(
            self, "_get_shell_dimensions_sync_controller",
            "_on_lower_half_height_changed", event
        )



    def _on_upper_half_height_changed(self, event=None):
        return ui_event_dispatcher.dispatch(
            self, "_get_shell_dimensions_sync_controller",
            "_on_upper_half_height_changed", event
        )



    def on_shell_construction_mode_changed(self, event=None):
        return ui_event_dispatcher.dispatch(
            self, "_get_shell_dimensions_sync_controller",
            "on_shell_construction_mode_changed", event
        )



    def _preview_cache_snapshot(self):
        return self._get_preview_state_refresh_controller()._preview_cache_snapshot()


    def invalidate_preview_cache(self, reason='manual'):
        return self._get_preview_state_refresh_controller().invalidate_preview_cache(reason)


    def schedule_preview_update(self, event=None, delay=220, live=True):
        return ui_event_dispatcher.dispatch_preview(
            self, "preview.schedule_2d", event, delay, live
        )



    def center_child_window(self, win, width=None, height=None):
        return self._get_app_ui_infrastructure_controller().center_child_window(win, width, height)


    def get_project_recovery_path(self, project_path=None):
        return self._get_project_recovery_controller().get_project_recovery_path(project_path)


    def remove_project_recovery_file(self, project_path=None):
        return self._get_project_recovery_controller().remove_project_recovery_file(project_path)


    def write_project_recovery_file(self, project_path=None):
        return self._get_project_recovery_controller().write_project_recovery_file(project_path)


    def schedule_autosave(self, delay=1200):
        return self._get_project_recovery_controller().schedule_autosave(delay)


    def _run_scheduled_autosave(self):
        return self._get_project_recovery_controller()._run_scheduled_autosave()


    def schedule_fast_preview_update(self, event=None):
        return self._get_preview_state_refresh_controller().schedule_fast_preview_update(event)


    def redraw_preview_scheduled(self):
        return self._get_preview_state_refresh_controller().redraw_preview_scheduled()


    def live_update_preview(self):
        return self._get_preview_state_refresh_controller().live_update_preview()


    def _hole_from_current_fields_or_none(self):
        return self._get_preview_state_refresh_controller()._hole_from_current_fields_or_none()


    def update_case_dimension_summary(self):
        return self._get_case_design_assistant_controller().update_case_dimension_summary()


    def apply_case_size_preset(self, preset_name):
        return self._get_case_design_assistant_controller().apply_case_size_preset(preset_name)


    def set_lid_thickness_quick(self, value):
        return self._get_shell_dimensions_sync_controller().set_lid_thickness_quick(value)


    def focus_lid_thickness_field(self):
        return self._get_case_design_assistant_controller().focus_lid_thickness_field()


    def autofit_display_mount_from_window(self):
        return self._get_display_mount_divider_controller().autofit_display_mount_from_window()


    def sync_display_bezel_to_window(self, force=False):
        return self._get_display_mount_divider_controller().sync_display_bezel_to_window(force)


    def on_toggle_display_bezel_follow_window(self):
        return self._get_display_mount_divider_controller().on_toggle_display_bezel_follow_window()


    def update_display_bezel_fit_status(self, *_args):
        return self._get_display_mount_divider_controller().update_display_bezel_fit_status(*_args)


    def show_display_bezel_fit_report(self):
        return self._get_display_mount_divider_controller().show_display_bezel_fit_report()


    def on_toggle_display_bezel(self):
        return self._get_display_mount_divider_controller().on_toggle_display_bezel()


    def autofit_display_bezel_from_window(self):
        return self._get_display_mount_divider_controller().autofit_display_bezel_from_window()


    def copy_body_posts_to_lid_mounts(self):
        return self._get_display_mount_divider_controller().copy_body_posts_to_lid_mounts()


    def align_lid_holes_to_lid_posts(self):
        return self._get_display_mount_divider_controller().align_lid_holes_to_lid_posts()


    def calculate_internal_divider_cell_info(self, params=None):
        return self._get_display_mount_divider_controller().calculate_internal_divider_cell_info(params)


    def format_internal_divider_cell_info(self, info):
        return self._get_display_mount_divider_controller().format_internal_divider_cell_info(info)


    def update_internal_divider_cell_info_label(self, params=None):
        return self._get_display_mount_divider_controller().update_internal_divider_cell_info_label(params)


    def show_internal_divider_cell_info(self):
        return self._get_display_mount_divider_controller().show_internal_divider_cell_info()


    def open_hole_preset_import_export_menu(self):
        return self._get_surface_elements_editor_controller().open_hole_preset_import_export_menu()


    def open_radial_hole_generator(self):
        return self._get_surface_elements_editor_controller().open_radial_hole_generator()


    def edit_custom_preset_metadata(self, preset_name=None, parent=None):
        return self._get_surface_elements_editor_controller().edit_custom_preset_metadata(preset_name, parent)


    def duplicate_preset_as_user(self, preset_name, parent=None):
        return self._get_surface_elements_editor_controller().duplicate_preset_as_user(preset_name, parent)


    def open_professional_preset_library(self):
        return self._get_surface_elements_editor_controller().open_professional_preset_library()


    def format_hole_info(self, hole, index=None):
        return self._get_surface_elements_editor_controller().format_hole_info(hole, index)


    def refresh_hole_info_panel(self):
        return self._get_surface_elements_editor_controller().refresh_hole_info_panel()


    def get_selected_hole_indices(self):
        return self._get_surface_elements_editor_controller().get_selected_hole_indices()


    def move_selected_hole_in_list(self, direction):
        return self._get_surface_elements_editor_controller().move_selected_hole_in_list(direction)


    def duplicate_selected_holes(self):
        return self._get_surface_elements_editor_controller().duplicate_selected_holes()


    def move_selected_holes(self):
        return self._get_surface_elements_editor_controller().move_selected_holes()


    def nudge_selected_holes(self, axis='x', sign=1):
        return self._get_surface_elements_editor_controller().nudge_selected_holes(axis, sign)


    def mirror_selected_holes(self, axis='x', make_copy=False):
        return self._get_surface_elements_editor_controller().mirror_selected_holes(axis, make_copy)


    def mirror_selected_holes_x(self):
        return self._get_surface_elements_editor_controller().mirror_selected_holes_x()


    def mirror_selected_holes_y(self):
        return self._get_surface_elements_editor_controller().mirror_selected_holes_y()


    def copy_mirror_selected_holes_x(self):
        return self._get_surface_elements_editor_controller().copy_mirror_selected_holes_x()


    def copy_mirror_selected_holes_y(self):
        return self._get_surface_elements_editor_controller().copy_mirror_selected_holes_y()


    def open_hole_series_wizard(self):
        return self._get_surface_elements_editor_controller().open_hole_series_wizard()


    def get_selected_hole_index(self):
        return self._get_surface_elements_editor_controller().get_selected_hole_index()


    def text_mode_to_code(self, value):
        return self._get_surface_elements_editor_controller().text_mode_to_code(value)


    def text_code_to_mode(self, code):
        return self._get_surface_elements_editor_controller().text_code_to_mode(code)


    def normalize_text_wall_name(self, wall):
        return self._get_surface_elements_editor_controller().normalize_text_wall_name(wall)


    def apply_text_surface_preview_mode(self, wall):
        return self._get_surface_elements_editor_controller().apply_text_surface_preview_mode(wall)


    def center_text_fields_for_wall(self, wall):
        return self._get_surface_elements_editor_controller().center_text_fields_for_wall(wall)


    def set_text_wall_fields_defaults(self, wall):
        return self._get_surface_elements_editor_controller().set_text_wall_fields_defaults(wall)


    def add_text_on_surface(self, wall):
        return self._get_surface_elements_editor_controller().add_text_on_surface(wall)


    def read_text_fields(self):
        return self._get_surface_elements_editor_controller().read_text_fields()


    def set_text_fields(self, item):
        return self._get_surface_elements_editor_controller().set_text_fields(item)


    def get_element_surface_filter_values(self):
        return self._get_surface_elements_editor_controller().get_element_surface_filter_values()


    def get_current_surface_filter_value(self, var_name):
        return self._get_surface_elements_editor_controller().get_current_surface_filter_value(var_name)


    def get_preview_selected_surface_context(self):
        return self._get_surface_elements_editor_controller().get_preview_selected_surface_context()


    def set_active_surface_from_preview_selection(self):
        return self._get_surface_elements_editor_controller().set_active_surface_from_preview_selection()


    def get_selected_element_surface_context(self):
        return self._get_surface_elements_editor_controller().get_selected_element_surface_context()


    def set_active_surface_from_selection(self):
        return self._get_surface_elements_editor_controller().set_active_surface_from_selection()


    def get_active_surface_context(self):
        return self._get_surface_elements_editor_controller().get_active_surface_context()


    def set_active_surface_context(self, value, refresh=True):
        return self._get_surface_elements_editor_controller().set_active_surface_context(value, refresh)


    def sync_filters_from_active_surface_context(self):
        return self._get_surface_elements_editor_controller().sync_filters_from_active_surface_context()


    def on_active_surface_context_changed(self, event=None):
        return self._get_surface_elements_editor_controller().on_active_surface_context_changed(event)


    def get_tab_surface_cycle_values(self):
        return self._get_surface_elements_editor_controller().get_tab_surface_cycle_values()


    def update_preview_surface_cycle_status(self, surface=None):
        return self._get_surface_elements_editor_controller().update_preview_surface_cycle_status(surface)


    def select_single_preview_surface_by_number(self, number, event=None):
        return self._get_surface_elements_editor_controller().select_single_preview_surface_by_number(number, event)


    def cycle_single_preview_surface(self, direction=1, event=None):
        return self._get_surface_elements_editor_controller().cycle_single_preview_surface(direction, event)


    def jump_to_selected_element_settings_for_surface(self, surface):
        return self._get_surface_elements_editor_controller().jump_to_selected_element_settings_for_surface(surface)


    def apply_surface_context_preview_mode(self, value):
        return self._get_surface_elements_editor_controller().apply_surface_context_preview_mode(value)


    def sync_surface_filters_from_local_change(self, source_var_name):
        return self._get_surface_elements_editor_controller().sync_surface_filters_from_local_change(source_var_name)


    def run_project_audit_log(self, show_popup=True, show_panel=True, force=False):
        return self._get_surface_elements_editor_controller().run_project_audit_log(show_popup, show_panel, force)


    def safe_edit_enabled(self):
        return self._get_surface_elements_editor_controller().safe_edit_enabled()


    def confirm_safe_edit(self, title, changes=None, extra=None):
        return self._get_surface_elements_editor_controller().confirm_safe_edit(title, changes, extra)


    def adjust_recessed_panel_wall_thickness(self, silent=False, source='button'):
        return self._get_surface_elements_editor_controller().adjust_recessed_panel_wall_thickness(silent, source)


    def get_panel_lid_clearance_limits(self):
        return self._get_surface_elements_editor_controller().get_panel_lid_clearance_limits()


    def run_project_audit_panel_lid_clearance_checks(self):
        return self._get_surface_elements_editor_controller().run_project_audit_panel_lid_clearance_checks()


    def adjust_panel_size_to_lid_and_body_limits(self, silent=False):
        return self._get_surface_elements_editor_controller().adjust_panel_size_to_lid_and_body_limits(silent)


    def format_mm_log_value(self, value):
        return self._get_surface_elements_editor_controller().format_mm_log_value(value)


    def log_hole_operation_details(self, action, hole):
        return self._get_surface_elements_editor_controller().log_hole_operation_details(action, hole)


    def log_text_operation_details(self, action, item):
        return self._get_surface_elements_editor_controller().log_text_operation_details(action, item)


    def summarize_surface_counts_for_log(self, items, indices):
        return self._get_surface_elements_editor_controller().summarize_surface_counts_for_log(items, indices)


    def log_batch_operation_details(self, action, kind, items, indices, extra=''):
        return self._get_surface_elements_editor_controller().log_batch_operation_details(action, kind, items, indices, extra)


    def get_relevant_surface_contexts_for_warning(self, list_var_name):
        return self._get_surface_elements_editor_controller().get_relevant_surface_contexts_for_warning(list_var_name)


    def warn_surface_context_mismatch(self, kind, form_wall, list_var_name, action=''):
        return self._get_surface_elements_editor_controller().warn_surface_context_mismatch(kind, form_wall, list_var_name, action)


    def warn_projection_context_mismatch(self, kind='', form_wall=None, action=''):
        return self._get_surface_elements_editor_controller().warn_projection_context_mismatch(kind, form_wall, action)


    def warn_operation_can_be_undone(self, action, detail=''):
        return self._get_surface_elements_editor_controller().warn_operation_can_be_undone(action, detail)


    def warn_surface_distribution(self, kind, indices, source_list, action):
        return self._get_surface_elements_editor_controller().warn_surface_distribution(kind, indices, source_list, action)


    def warn_filter_target_override(self, kind, current_wall, target_wall):
        return self._get_surface_elements_editor_controller().warn_filter_target_override(kind, current_wall, target_wall)


    def get_surface_filter_add_target(self, var_name):
        return self._get_surface_elements_editor_controller().get_surface_filter_add_target(var_name)


    def apply_hole_filter_add_target(self):
        return self._get_surface_elements_editor_controller().apply_hole_filter_add_target()


    def apply_text_filter_add_target(self):
        return self._get_surface_elements_editor_controller().apply_text_filter_add_target()


    def element_matches_surface_filter(self, item, filter_value):
        return self._get_surface_elements_editor_controller().element_matches_surface_filter(item, filter_value)


    def refresh_element_filter_counters(self):
        return self._get_surface_elements_editor_controller().refresh_element_filter_counters()


    def set_holes_filter_to_wall(self, wall, select_index=None):
        return self._get_surface_elements_editor_controller().set_holes_filter_to_wall(wall, select_index)


    def set_texts_filter_to_wall(self, wall, select_index=None):
        return self._get_surface_elements_editor_controller().set_texts_filter_to_wall(wall, select_index)


    def on_holes_surface_filter_changed(self, event=None):
        return self._get_surface_elements_editor_controller().on_holes_surface_filter_changed(event)


    def on_texts_surface_filter_changed(self, event=None):
        return self._get_surface_elements_editor_controller().on_texts_surface_filter_changed(event)


    def refresh_texts_tree(self):
        return self._get_surface_elements_editor_controller().refresh_texts_tree()


    def on_text_selected(self, event=None):
        return self._get_surface_elements_editor_controller().on_text_selected(event)


    def get_selected_text_indices(self):
        return self._get_surface_elements_editor_controller().get_selected_text_indices()


    def set_hole_wall_to_surface(self, wall):
        return self._get_surface_elements_editor_controller().set_hole_wall_to_surface(wall)


    def set_text_wall_to_surface(self, wall):
        return self._get_surface_elements_editor_controller().set_text_wall_to_surface(wall)


    def place_text_on_panel(self, side):
        return self._get_surface_elements_editor_controller().place_text_on_panel(side)


    def add_text_item(self):
        return self._get_surface_elements_editor_controller().add_text_item()


    def update_selected_text(self):
        return self._get_surface_elements_editor_controller().update_selected_text()


    def delete_selected_text(self):
        return self._get_surface_elements_editor_controller().delete_selected_text()


    def clear_text_fields(self):
        return self._get_surface_elements_editor_controller().clear_text_fields()


    def _build_text_tab(self):
        return self._get_surface_elements_editor_controller()._build_text_tab()


    def get_selected_or_all_text_indices(self):
        return self._get_surface_elements_editor_controller().get_selected_or_all_text_indices()


    def move_selected_text_in_list(self, direction):
        return self._get_surface_elements_editor_controller().move_selected_text_in_list(direction)


    def align_selected_texts(self, axis, target):
        return self._get_surface_elements_editor_controller().align_selected_texts(axis, target)


    def distribute_selected_texts(self, axis):
        return self._get_surface_elements_editor_controller().distribute_selected_texts(axis)


    def copy_text_style_to_selected(self):
        return self._get_surface_elements_editor_controller().copy_text_style_to_selected()


    def get_text_preset_library(self):
        return self._get_surface_elements_editor_controller().get_text_preset_library()


    def load_custom_text_presets(self):
        return self._get_surface_elements_editor_controller().load_custom_text_presets()


    def save_custom_text_presets(self):
        return self._get_surface_elements_editor_controller().save_custom_text_presets()


    def refresh_text_preset_combo(self):
        return self._get_surface_elements_editor_controller().refresh_text_preset_combo()


    def duplicate_selected_text(self):
        return self._get_surface_elements_editor_controller().duplicate_selected_text()


    def apply_text_preset(self):
        return self._get_surface_elements_editor_controller().apply_text_preset()


    def add_text_from_preset(self):
        return self._get_surface_elements_editor_controller().add_text_from_preset()


    def save_current_text_as_preset(self):
        return self._get_surface_elements_editor_controller().save_current_text_as_preset()


    def delete_selected_text_preset(self):
        return self._get_surface_elements_editor_controller().delete_selected_text_preset()


    def export_custom_text_presets(self):
        return self._get_surface_elements_editor_controller().export_custom_text_presets()


    def import_custom_text_presets(self):
        return self._get_surface_elements_editor_controller().import_custom_text_presets()


    def apply_preview_info_visibility(self):
        return self._get_preview_tools_overlays_controller().apply_preview_info_visibility()


    def toggle_preview_info(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_info()


    def apply_preview_controls_visibility(self):
        return self._get_preview_tools_overlays_controller().apply_preview_controls_visibility()


    def toggle_preview_controls_visibility(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_controls_visibility()


    def apply_preview_selected_toolbar_visibility(self):
        return self._get_preview_tools_overlays_controller().apply_preview_selected_toolbar_visibility()


    def toggle_preview_selected_toolbar_visibility(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_selected_toolbar_visibility()


    def apply_preview_compact_bars_visibility(self, schedule_update=True, persist=True):
        return self._get_preview_tools_overlays_controller().apply_preview_compact_bars_visibility(schedule_update, persist)


    def toggle_preview_quick_actions_collapse(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_quick_actions_collapse()


    def toggle_preview_properties_collapse(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_properties_collapse()


    def get_preview_3d_config(self):
        return self._get_preview_tools_overlays_controller().get_preview_3d_config()


    def load_preview_3d_angle(self):
        return self._get_preview_tools_overlays_controller().load_preview_3d_angle()


    def save_preview_3d_angle(self):
        return self._get_preview_tools_overlays_controller().save_preview_3d_angle()


    def rotate_preview_3d(self, delta):
        return self._get_preview_tools_overlays_controller().rotate_preview_3d(delta)


    def reset_preview_3d_rotation(self):
        return self._get_preview_tools_overlays_controller().reset_preview_3d_rotation()


    def draw_preview_3d(self, params):
        return ui_event_dispatcher.dispatch_preview(
            self, "preview.draw_3d", params
        )



    def draw_round_preview(self, params):
        return self._get_preview_tools_overlays_controller().draw_round_preview(params)


    def get_preview_grid_enabled(self):
        return self._get_preview_tools_overlays_controller().get_preview_grid_enabled()


    def get_preview_grid_step(self):
        return self._get_preview_tools_overlays_controller().get_preview_grid_step()


    def get_preview_grid_minor_enabled(self):
        return self._get_preview_tools_overlays_controller().get_preview_grid_minor_enabled()


    def draw_preview_grid_mm(self, c, sx_func, sy_func, x_min, x_max, y_min, y_max, step_mm=None, minor=True):
        return self._get_preview_tools_overlays_controller().draw_preview_grid_mm(c, sx_func, sy_func, x_min, x_max, y_min, y_max, step_mm, minor)


    def set_snap_step_from_grid(self):
        return self._get_preview_tools_overlays_controller().set_snap_step_from_grid()


    def toggle_preview_position_hud(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_position_hud()


    def toggle_preview_selected_guides(self):
        return self._get_preview_tools_overlays_controller().toggle_preview_selected_guides()


    def format_preview_hud_mm(self, value):
        return self._get_preview_tools_overlays_controller().format_preview_hud_mm(value)


    def build_preview_position_hud_text(self):
        return self._get_preview_tools_overlays_controller().build_preview_position_hud_text()


    def draw_preview_position_hud(self, canvas_w, canvas_h):
        return self._get_preview_tools_overlays_controller().draw_preview_position_hud(canvas_w, canvas_h)


    def build_body_space_overlay_lines(self, params):
        return self._get_preview_tools_overlays_controller().build_body_space_overlay_lines(params)


    def draw_body_space_overlay(self, params, canvas_w, canvas_h):
        return self._get_preview_tools_overlays_controller().draw_body_space_overlay(params, canvas_w, canvas_h)


    def draw_section_preview(self, params, axis="x"):
        return self._get_preview_tools_overlays_controller().draw_section_preview(params, axis)


    def toggle_preview_floating_legend(self, event=None):
        return self._get_preview_tools_overlays_controller().toggle_preview_floating_legend(event)


    def draw_preview_floating_legend(self, params, canvas_w, canvas_h):
        return self._get_preview_tools_overlays_controller().draw_preview_floating_legend(params, canvas_w, canvas_h)


    def schedule_desktop_web_sync(self, delay=420, force=False):
        return ui_event_dispatcher.dispatch_preview(
            self, "preview.schedule_webgl", delay, force
        )



    def draw_preview(self, reason='legacy', immediate=False):
        return ui_event_dispatcher.dispatch_preview(
            self, "preview.draw_2d", reason, immediate
        )



    def request_preview_refresh(self, reason='ui_change', immediate=False):
        return ui_event_dispatcher.dispatch_preview(
            self, "preview.request_2d", reason, immediate
        )



    def sync_desktop_web_viewer(self, force=False, request_exact=False):
        return ui_event_dispatcher.dispatch_preview(
            self, "preview.sync_webgl_now", force=force, request_exact=request_exact
        )


    def _on_architecture_event(self, event):
        return self._get_preview_state_refresh_controller()._on_architecture_event(event)


    def save_preview_png(self):
        return self._get_app_workflow_actions_controller().save_preview_png()


    def count_items_by_wall_for_audit(self, items):
        return self._get_project_audit_controller().count_items_by_wall_for_audit(items)


    def get_enabled_panel_sides_for_audit(self):
        return self._get_project_audit_controller().get_enabled_panel_sides_for_audit()


    def tight_case_audit_enabled(self):
        return self._get_project_audit_controller().tight_case_audit_enabled()


    def run_project_audit_export_checks(self):
        return self._get_project_audit_controller().run_project_audit_export_checks()


    def run_project_audit_range_checks(self):
        return self._get_project_audit_controller().run_project_audit_range_checks()


    def run_project_audit_panel_rail_pcb_checks(self):
        return self._get_project_audit_controller().run_project_audit_panel_rail_pcb_checks()


    def fit_case_to_panel_mounts(self):
        return self._get_panel_design_controller().fit_case_to_panel_mounts()


    def get_connector_offset_settings(self):
        return self._get_panel_design_controller().get_connector_offset_settings()


    def sync_auto_pcb_z_over_lipo(self, force=False):
        return self._get_panel_design_controller().sync_auto_pcb_z_over_lipo(force)


    def apply_lipo_battery_space_from_main(self):
        return self._get_panel_design_controller().apply_lipo_battery_space_from_main()


    def get_required_lipo_pcb_z(self):
        return self._get_panel_design_controller().get_required_lipo_pcb_z()


    def apply_connector_panel_offset_from_main(self):
        return self._get_panel_design_controller().apply_connector_panel_offset_from_main()


    def run_project_audit_lipo_pocket_checks(self):
        return self._get_project_audit_controller().run_project_audit_lipo_pocket_checks()


    def run_project_audit_pcb_height_checks(self):
        return self._get_project_audit_controller().run_project_audit_pcb_height_checks()


    def run_project_audit_lid_electronics_collision_checks(self):
        return self._get_project_audit_controller().run_project_audit_lid_electronics_collision_checks()


    def run_project_audit_connector_panel_checks(self):
        return self._get_project_audit_controller().run_project_audit_connector_panel_checks()


    def run_project_audit_pcb_assembly_checks(self):
        return self._get_project_audit_controller().run_project_audit_pcb_assembly_checks()


    def run_project_audit_wall_smart_checks(self):
        return self._get_project_audit_controller().run_project_audit_wall_smart_checks()


    def run_project_audit_panel_consistency_checks(self):
        return self._get_project_audit_controller().run_project_audit_panel_consistency_checks()


    def run_project_audit_printability_checks(self):
        return self._get_project_audit_controller().run_project_audit_printability_checks()


    def run_project_audit_action_summary(self):
        return self._get_project_audit_controller().run_project_audit_action_summary()


    def split_audit_warning_counts(self, assumed_total=None):
        return self._get_project_audit_controller().split_audit_warning_counts(assumed_total)


    def run_project_audit_print_ready_summary(self, warnings):
        return self._get_project_audit_controller().run_project_audit_print_ready_summary(warnings)


    def run_project_audit_two_halves_features_checks(self):
        return self._get_project_audit_controller().run_project_audit_two_halves_features_checks()


    def run_project_audit_round_core_checks(self):
        return self._get_project_audit_controller().run_project_audit_round_core_checks()


    def collect_project_preflight_checks(self):
        return self._get_project_preflight_controller().collect_project_preflight_checks()


    def _preflight_action_for_check(self, check):
        return self._get_project_preflight_controller()._preflight_action_for_check(check)


    def _jump_to_preflight_widget(self, tab_attr, field_key=None, attr_name=None):
        return self._get_project_preflight_controller()._jump_to_preflight_widget(tab_attr, field_key, attr_name)


    def activate_project_preflight_check(self, check, parent=None):
        return self._get_project_preflight_controller().activate_project_preflight_check(check, parent)


    def collect_preflight_safe_fix_plan(self):
        return self._get_project_preflight_controller().collect_preflight_safe_fix_plan()


    def apply_preflight_safe_fixes(self, parent=None):
        return self._get_project_preflight_controller().apply_preflight_safe_fixes(parent)


    def _export_project_fingerprint(self):
        return self._get_project_preflight_controller()._export_project_fingerprint()


    def _record_export_gate_state(self, export_name, result):
        return self._get_project_preflight_controller()._record_export_gate_state(export_name, result)


    def ensure_export_state_unchanged(self, export_name='Eksport', parent=None):
        return self._get_project_preflight_controller().ensure_export_state_unchanged(export_name, parent)


    def _export_preflight_signature(self, result):
        return self._get_project_preflight_controller()._export_preflight_signature(result)


    def _write_export_preflight_report(self, export_name, result, decision):
        return self._get_project_preflight_controller()._write_export_preflight_report(export_name, result, decision)


    def ensure_export_preflight(self, export_name='Eksport', parent=None):
        return self._get_project_preflight_controller().ensure_export_preflight(export_name, parent)


    def collect_export_readiness_result(self):
        return self._get_project_preflight_controller().collect_export_readiness_result()


    def show_export_readiness_test(self, parent=None):
        return self._get_project_preflight_controller().show_export_readiness_test(parent)


    def format_project_preflight_report(self, checks):
        return self._get_project_preflight_controller().format_project_preflight_report(checks)


    def show_project_preflight_center(self):
        return self._get_project_preflight_controller().show_project_preflight_center()


    def fit_slide_pocket_to_panel(self, side):
        return self._get_panel_design_controller().fit_slide_pocket_to_panel(side)


    def sync_slide_rails_left_right(self, side):
        return self._get_panel_design_controller().sync_slide_rails_left_right(side)


    def fit_stop_bar_to_pocket(self, side):
        return self._get_panel_design_controller().fit_stop_bar_to_pocket(side)


    def apply_panel_quick_preset(self, side, preset):
        return self._get_panel_design_controller().apply_panel_quick_preset(side, preset)


    def get_user_panel_presets_path(self):
        return self._get_panel_design_controller().get_user_panel_presets_path()


    def load_user_panel_presets_data(self):
        return self._get_panel_design_controller().load_user_panel_presets_data()


    def save_user_panel_presets_data(self, data):
        return self._get_panel_design_controller().save_user_panel_presets_data(data)


    def get_side_panel_params(self, side):
        return self._get_panel_design_controller().get_side_panel_params(side)


    def apply_side_panel_params(self, side, data):
        return self._get_panel_design_controller().apply_side_panel_params(side, data)


    def refresh_user_panel_preset_combo(self, side=None):
        return self._get_panel_design_controller().refresh_user_panel_preset_combo(side)


    def save_user_panel_preset(self, side):
        return self._get_panel_design_controller().save_user_panel_preset(side)


    def apply_user_panel_preset(self, side):
        return self._get_panel_design_controller().apply_user_panel_preset(side)


    def delete_user_panel_preset(self, side):
        return self._get_panel_design_controller().delete_user_panel_preset(side)


    def copy_panel_settings_front_back(self, src, dst):
        return self._get_panel_design_controller().copy_panel_settings_front_back(src, dst)


    def align_front_back_panel_z(self):
        return self._get_panel_design_controller().align_front_back_panel_z()


    def fit_front_back_panels_to_same_size(self):
        return self._get_panel_design_controller().fit_front_back_panels_to_same_size()


    def _build_panels_tab(self):
        return self._get_panel_design_controller()._build_panels_tab()


    def get_panel_param_keys(self, side=None):
        return self._get_panel_design_controller().get_panel_param_keys(side)


    def get_panel_settings_payload(self, side=None):
        return self._get_panel_design_controller().get_panel_settings_payload(side)


    def apply_panel_settings_payload(self, payload):
        return self._get_panel_design_controller().apply_panel_settings_payload(payload)


    def save_panel_settings(self, side=None):
        return self._get_panel_design_controller().save_panel_settings(side)


    def load_panel_settings(self):
        return self._get_panel_design_controller().load_panel_settings()


    def get_panel_wall_name(self, side):
        return self._get_panel_design_controller().get_panel_wall_name(side)


    def clone_panel_item_for_template(self, item, side, item_kind='hole'):
        return self._get_panel_design_controller().clone_panel_item_for_template(item, side, item_kind)


    def get_ready_panel_element_payload(self, side):
        return self._get_panel_design_controller().get_ready_panel_element_payload(side)


    def save_ready_panel_element(self, side):
        return self._get_panel_design_controller().save_ready_panel_element(side)


    def convert_ready_panel_settings_to_side(self, payload, target_side):
        return self._get_panel_design_controller().convert_ready_panel_settings_to_side(payload, target_side)


    def apply_ready_panel_items(self, payload, target_side, replace_existing=True):
        return self._get_panel_design_controller().apply_ready_panel_items(payload, target_side, replace_existing)


    def apply_ready_panel_element_payload(self, payload, target_side, replace_existing=True):
        return self._get_panel_design_controller().apply_ready_panel_element_payload(payload, target_side, replace_existing)


    def load_ready_panel_element(self, side):
        return self._get_panel_design_controller().load_ready_panel_element(side)


    def _coupon_selected_holes(self):
        return self._get_calibration_control_center_controller()._coupon_selected_holes()


    def _coupon_item_xy(self, item):
        return self._get_calibration_control_center_controller()._coupon_item_xy(item)


    def _coupon_shape_scad(self, shape_type, w, h, radius):
        return self._get_calibration_control_center_controller()._coupon_shape_scad(shape_type, w, h, radius)


    def build_selected_feature_coupon_scad(self, items, plate_th=3.0, margin=6.0, variants=3, clearance_step=0.15, spacing=8.0, test_mode='otwory', pin_h=5.0, center_offset=0.0):
        return self._get_calibration_control_center_controller().build_selected_feature_coupon_scad(items, plate_th, margin, variants, clearance_step, spacing, test_mode, pin_h, center_offset)


    def build_screw_thread_test_scad(self, plate_th=6.0, variants=3, step=0.15, spacing=7.0, center_offset=0.0):
        return self._get_calibration_control_center_controller().build_screw_thread_test_scad(plate_th, variants, step, spacing, center_offset)


    def build_snap_fit_test_scad(self, variants=5, clearance_step=0.15, plate_th=3.0, spacing=8.0, tongue_th=1.8, tongue_len=18.0, hook_h=1.2, center_offset=0.0):
        return self._get_calibration_control_center_controller().build_snap_fit_test_scad(variants, clearance_step, plate_th, spacing, tongue_th, tongue_len, hook_h, center_offset)


    def build_heat_set_insert_test_scad(self, plate_th=8.0, variants=5, step=0.15, spacing=8.0, center_offset=0.0):
        return self._get_calibration_control_center_controller().build_heat_set_insert_test_scad(plate_th, variants, step, spacing, center_offset)


    def build_hex_nut_pocket_test_scad(self, plate_th=6.0, variants=5, step=0.15, spacing=8.0, center_offset=0.0):
        return self._get_calibration_control_center_controller().build_hex_nut_pocket_test_scad(plate_th, variants, step, spacing, center_offset)


    def build_press_fit_pin_test_scad(self, plate_th=4.0, variants=5, step=0.15, spacing=8.0, center_offset=0.0):
        return self._get_calibration_control_center_controller().build_press_fit_pin_test_scad(plate_th, variants, step, spacing, center_offset)


    def get_calibration_profiles(self):
        return self._get_calibration_control_center_controller().get_calibration_profiles()


    def calibration_offset_key_for_mode(self, mode_label):
        return self._get_calibration_control_center_controller().calibration_offset_key_for_mode(mode_label)


    def open_calibration_profile_manager(self, parent=None, on_saved=None):
        return self._get_calibration_control_center_controller().open_calibration_profile_manager(parent, on_saved)


    def build_calibration_suite_html(self, generated, profile_name, variants, step, plate_th):
        return self._get_calibration_control_center_controller().build_calibration_suite_html(generated, profile_name, variants, step, plate_th)


    def generate_full_calibration_suite(self, output_root, items, profile_name, profile_data, plate_th, margin, variants, step, spacing, pin_h, make_stl=True):
        return self._get_calibration_control_center_controller().generate_full_calibration_suite(output_root, items, profile_name, profile_data, plate_th, margin, variants, step, spacing, pin_h, make_stl)


    def classify_hole_for_calibration(self, item):
        return self._get_calibration_control_center_controller().classify_hole_for_calibration(item)


    def _calibration_items_for_scope(self, scope='all'):
        return self._get_calibration_control_center_controller()._calibration_items_for_scope(scope)


    def preview_calibration_profile_application(self, profile_name, profile_data, scope='all', enabled_keys=None):
        return self._get_calibration_control_center_controller().preview_calibration_profile_application(profile_name, profile_data, scope, enabled_keys)


    def apply_calibration_profile_to_project(self, profile_name, profile_data, scope='all', enabled_keys=None, parent=None):
        return self._get_calibration_control_center_controller().apply_calibration_profile_to_project(profile_name, profile_data, scope, enabled_keys, parent)


    def open_apply_calibration_profile_dialog(self, parent=None, initial_profile=None):
        return self._get_calibration_control_center_controller().open_apply_calibration_profile_dialog(parent, initial_profile)


    def get_applied_calibration_items(self):
        return self._get_calibration_control_center_controller().get_applied_calibration_items()


    def restore_calibration_items_to_nominal(self, indices, parent=None):
        return self._get_calibration_control_center_controller().restore_calibration_items_to_nominal(indices, parent)


    def export_calibration_adjustments_report(self, rows, parent=None):
        return self._get_calibration_control_center_controller().export_calibration_adjustments_report(rows, parent)


    def open_calibration_adjustments_manager(self, parent=None):
        return self._get_calibration_control_center_controller().open_calibration_adjustments_manager(parent)


    def collect_calibration_tolerance_audit(self):
        return self._get_calibration_control_center_controller().collect_calibration_tolerance_audit()


    def export_calibration_tolerance_audit_html(self, rows, parent=None):
        return self._get_calibration_control_center_controller().export_calibration_tolerance_audit_html(rows, parent)


    def open_calibration_tolerance_audit(self, parent=None):
        return self._get_calibration_control_center_controller().open_calibration_tolerance_audit(parent)


    def find_hole_index_for_control_center_row(self, row):
        return self._get_calibration_control_center_controller().find_hole_index_for_control_center_row(row)


    def focus_control_center_item(self, row, parent=None):
        return self._get_calibration_control_center_controller().focus_control_center_item(row, parent)


    def _control_center_surface_limits(self, item):
        return self._get_calibration_control_center_controller()._control_center_surface_limits(item)


    def _control_center_wall_thickness(self, item):
        return self._get_calibration_control_center_controller()._control_center_wall_thickness(item)


    def preview_control_center_auto_fix(self, row):
        return self._get_calibration_control_center_controller().preview_control_center_auto_fix(row)


    def apply_control_center_auto_fix(self, row, parent=None, ask=True):
        return self._get_calibration_control_center_controller().apply_control_center_auto_fix(row, parent, ask)


    def apply_all_safe_control_center_fixes(self, rows, parent=None):
        return self._get_calibration_control_center_controller().apply_all_safe_control_center_fixes(rows, parent)


    def open_project_control_center(self, parent=None):
        return self._get_calibration_control_center_controller().open_project_control_center(parent)


    def open_selected_feature_coupon_dialog(self):
        return self._get_calibration_control_center_controller().open_selected_feature_coupon_dialog()


    def get_output_dir(self):
        return self._get_export_workspace_readiness_controller().get_output_dir()


    def browse_output_dir(self):
        return self._get_export_workspace_readiness_controller().browse_output_dir()


    def open_output_dir(self):
        return self._get_export_workspace_readiness_controller().open_output_dir()


    def get_output_dir_safe(self):
        return self._get_export_workspace_readiness_controller().get_output_dir_safe()


    def get_active_scad_stem_for_outputs(self):
        return self._get_export_workspace_readiness_controller().get_active_scad_stem_for_outputs()


    def get_openscad_viewset_png_paths(self, scad_path=None):
        return self._get_export_workspace_readiness_controller().get_openscad_viewset_png_paths(scad_path)


    def get_openscad_preview_png_paths(self, scad_path=None):
        return self._get_export_workspace_readiness_controller().get_openscad_preview_png_paths(scad_path)


    def get_png_output_category_status(self, scad_path=None):
        return self._get_export_workspace_readiness_controller().get_png_output_category_status(scad_path)


    def cleanup_openscad_viewset_png_outputs(self, reason=''):
        return self._get_export_workspace_readiness_controller().cleanup_openscad_viewset_png_outputs(reason)


    def get_openscad_viewset_freshness_text(self):
        return self._get_export_workspace_readiness_controller().get_openscad_viewset_freshness_text()


    def export_dir_write_status(self, directory):
        return self._get_export_workspace_readiness_controller().export_dir_write_status(directory)


    def ensure_export_work_dirs(self):
        return self._get_export_workspace_readiness_controller().ensure_export_work_dirs()


    def ensure_openscad_helper_files_silent(self):
        return self._get_export_workspace_readiness_controller().ensure_openscad_helper_files_silent()


    def get_export_ready_modes(self):
        return self._get_export_workspace_readiness_controller().get_export_ready_modes()


    def format_export_ready_time(self, path):
        return self._get_export_workspace_readiness_controller().format_export_ready_time(path)


    def format_export_ready_size(self, path):
        return self._get_export_workspace_readiness_controller().format_export_ready_size(path)


    def get_export_ready_file_status(self, path, scad_path=None):
        return self._get_export_workspace_readiness_controller().get_export_ready_file_status(path, scad_path)


    def get_export_ready_png_status(self, out_dir, stem, scad_path=None):
        return self._get_export_workspace_readiness_controller().get_export_ready_png_status(out_dir, stem, scad_path)


    def get_export_ready_rows(self):
        return self._get_export_workspace_readiness_controller().get_export_ready_rows()


    def refresh_export_ready_table(self):
        return self._get_export_workspace_readiness_controller().refresh_export_ready_table()


    def open_selected_export_ready_file(self):
        return self._get_export_workspace_readiness_controller().open_selected_export_ready_file()


    def get_export_button_tooltip(self, text):
        return self._get_smart_tooltips_controller().get_export_button_tooltip(text)


    def _smart_case_material_defaults(self):
        return self._get_case_design_assistant_controller()._smart_case_material_defaults()


    def calculate_smart_case_plan(self):
        return self._get_case_design_assistant_controller().calculate_smart_case_plan()


    def show_smart_case_plan(self):
        return self._get_case_design_assistant_controller().show_smart_case_plan()


    def apply_smart_case_plan(self, fast=False):
        return self._get_case_design_assistant_controller().apply_smart_case_plan(fast)


    def _get_active_main_tab_title(self):
        return self._get_context_help_controller()._get_active_main_tab_title()


    def open_context_help_for_active_tab(self):
        return self._get_context_help_controller().open_context_help_for_active_tab()


    def _selected_preview_help_kind(self):
        return self._get_context_help_controller()._selected_preview_help_kind()


    def open_context_help_for_selected_element(self):
        return self._get_context_help_controller().open_context_help_for_selected_element()


    def _show_selected_element_help_window(self, section, description, workflow, shortcuts, buttons, problems):
        return self._get_context_help_controller()._show_selected_element_help_window(section, description, workflow, shortcuts, buttons, problems)


    def _jump_selected_help_to_settings(self, win=None):
        return self._get_context_help_controller()._jump_selected_help_to_settings(win)


    def _selected_element_action_definitions(self):
        return self._get_selected_element_inspector_controller()._selected_element_action_definitions()


    def _format_selected_preview_properties(self):
        return self._get_selected_element_inspector_controller()._format_selected_preview_properties()


    def update_selected_preview_properties(self):
        return self._get_selected_element_inspector_controller().update_selected_preview_properties()


    def open_selected_position_editor(self):
        return self._get_selected_element_inspector_controller().open_selected_position_editor()


    def copy_selected_preview_properties(self):
        return self._get_selected_element_inspector_controller().copy_selected_preview_properties()


    def update_selected_element_quick_actions(self):
        return self._get_selected_element_inspector_controller().update_selected_element_quick_actions()


    def execute_selected_element_quick_action(self, action_index):
        return self._get_selected_element_inspector_controller().execute_selected_element_quick_action(action_index)


    def open_selected_element_action_center(self, parent_window=None):
        return self._get_selected_element_inspector_controller().open_selected_element_action_center(parent_window)


    def _copy_context_help_text(self, section, description, workflow, shortcuts, buttons, problems):
        return self._get_context_help_controller()._copy_context_help_text(section, description, workflow, shortcuts, buttons, problems)


    def apply_application_theme(self, theme_key=None, save=True):
        return self._get_app_ui_infrastructure_controller().apply_application_theme(theme_key, save)


    def _build_theme_settings_panel(self, parent):
        return self._get_app_ui_infrastructure_controller()._build_theme_settings_panel(parent)


    def _unique_project_backup_path(self, stem, reason):
        return self._get_project_recovery_controller()._unique_project_backup_path(stem, reason)


    def _prepare_backup_payload_with_assets(self, payload, source_project_path, backup_path):
        return self._get_project_recovery_controller()._prepare_backup_payload_with_assets(payload, source_project_path, backup_path)


    def make_project_backup_copy(self, source_path=None, reason="save"):
        return self._get_project_recovery_controller().make_project_backup_copy(source_path, reason)


    def make_current_project_state_backup(self, reason="before_change"):
        return self._get_project_recovery_controller().make_current_project_state_backup(reason)


    def cleanup_project_backups(self, max_files=80):
        return self._get_project_recovery_controller().cleanup_project_backups(max_files)


    def _recovery_entry_assets_dir(self, path):
        return self._get_project_recovery_controller()._recovery_entry_assets_dir(path)


    def _validate_recovery_entry(self, path, kind="backup"):
        return self._get_project_recovery_controller()._validate_recovery_entry(path, kind)


    def collect_project_recovery_entries(self):
        return self._get_project_recovery_controller().collect_project_recovery_entries()


    def _format_recovery_entry_details(self, entry):
        return self._get_project_recovery_controller()._format_recovery_entry_details(entry)


    def _compare_recovery_entry_with_current(self, entry):
        return self._get_project_recovery_controller()._compare_recovery_entry_with_current(entry)


    def restore_recovery_entry(self, entry, parent=None):
        return self._get_project_recovery_controller().restore_recovery_entry(entry, parent)


    def _delete_recovery_entry(self, entry):
        return self._get_project_recovery_controller()._delete_recovery_entry(entry)


    def show_project_recovery_center(self):
        return self._get_project_recovery_controller().show_project_recovery_center()


    def open_project_backups_folder(self):
        return self._get_project_recovery_controller().open_project_backups_folder()


    def restore_project_backup(self):
        return self._get_project_recovery_controller().restore_project_backup()


    def add_recent_project(self, path):
        return self._get_project_recovery_controller().add_recent_project(path)


    def refresh_recent_projects_ui(self):
        return self._get_project_recovery_controller().refresh_recent_projects_ui()


    def get_selected_recent_project_path(self):
        return self._get_project_recovery_controller().get_selected_recent_project_path()


    def on_recent_project_selected(self, event=None):
        return self._get_project_recovery_controller().on_recent_project_selected(event)


    def open_selected_recent_project(self):
        return self._get_project_recovery_controller().open_selected_recent_project()


    def open_projects_folder(self):
        return self._get_app_workflow_actions_controller().open_projects_folder()


    def reveal_current_project_file(self):
        return self._get_app_workflow_actions_controller().reveal_current_project_file()


    def reveal_selected_recent_project(self):
        return self._get_project_recovery_controller().reveal_selected_recent_project()


    def get_project_json_info(self, path):
        return self._get_app_workflow_actions_controller().get_project_json_info(path)


    def clear_recent_projects(self):
        return self._get_project_recovery_controller().clear_recent_projects()


    def set_all_walls(self, value):
        return self._get_case_design_assistant_controller().set_all_walls(value)


    def copy_front_wall_to_back(self):
        return self._get_case_design_assistant_controller().copy_front_wall_to_back()


    def copy_left_wall_to_right(self):
        return self._get_case_design_assistant_controller().copy_left_wall_to_right()


    def set_corner_quick(self, style, radius):
        return self._get_case_design_assistant_controller().set_corner_quick(style, radius)


    def show_case_dimension_check(self):
        return self._get_case_design_assistant_controller().show_case_dimension_check()


    def calculate_pcb_hole_post_positions(self, params=None):
        return self._get_surface_elements_editor_controller().calculate_pcb_hole_post_positions(params)


    def apply_pcb_hole_posts_auto(self):
        return self._get_surface_elements_editor_controller().apply_pcb_hole_posts_auto()


    def apply_pcb_front_hole_back_clip_posts(self):
        return self._get_surface_elements_editor_controller().apply_pcb_front_hole_back_clip_posts()


    def set_manual_post_positions_from_offset(self):
        return self._get_surface_elements_editor_controller().set_manual_post_positions_from_offset()


    def set_m3_defaults(self):
        return self._get_surface_elements_editor_controller().set_m3_defaults()


    def set_m25_defaults(self):
        return self._get_surface_elements_editor_controller().set_m25_defaults()


    def apply_entry_values(self, values):
        return self._get_surface_elements_editor_controller().apply_entry_values(values)


    def on_hole_type_changed(self, event=None):
        return self._get_surface_elements_editor_controller().on_hole_type_changed(event)


    def get_circle_diameter_from_ui(self):
        return self._get_surface_elements_editor_controller().get_circle_diameter_from_ui()


    def set_circle_ui_from_diameter(self, diameter):
        return self._get_surface_elements_editor_controller().set_circle_ui_from_diameter(diameter)


    def get_hole_feature_mode_code(self):
        return self._get_surface_elements_editor_controller().get_hole_feature_mode_code()


    def set_hole_feature_mode_from_code(self, code):
        return self._get_surface_elements_editor_controller().set_hole_feature_mode_from_code(code)


    def clamp_hole_position(self, hole):
        return self._get_surface_elements_editor_controller().clamp_hole_position(hole)


    def repair_all_hole_positions(self):
        return self._get_surface_elements_editor_controller().repair_all_hole_positions()


    def read_hole_fields(self):
        return self._get_surface_elements_editor_controller().read_hole_fields()


    def set_hole_fields(self, hole):
        return self._get_surface_elements_editor_controller().set_hole_fields(hole)


    def on_hole_selected(self, event=None):
        return self._get_surface_elements_editor_controller().on_hole_selected(event)


    def on_hole_wall_combobox_changed(self, event=None):
        return self._get_surface_elements_editor_controller().on_hole_wall_combobox_changed(event)


    def commit_active_hole_editor_before_save(self):
        return self._get_parameter_edit_history_controller().commit_active_hole_editor_before_save()


    def _get_active_hole_editor_index(self):
        return self._get_parameter_edit_history_controller()._get_active_hole_editor_index()


    def _get_active_text_editor_index(self):
        return self._get_parameter_edit_history_controller()._get_active_text_editor_index()


    def collect_pending_element_editor_changes(self):
        return self._get_parameter_edit_history_controller().collect_pending_element_editor_changes()


    def guard_pending_editors_before_selection_change(self, target_kind=None, target_index=None, parent=None):
        return self._get_parameter_edit_history_controller().guard_pending_editors_before_selection_change(target_kind, target_index, parent)


    def commit_pending_element_editors(self, context='operacja', parent=None, interactive=False, merge_with_next_undo=False):
        return self._get_parameter_edit_history_controller().commit_pending_element_editors(context, parent, interactive, merge_with_next_undo)


    def prepare_pending_editors_for_mutation(self, context='operacja', parent=None):
        return self._get_parameter_edit_history_controller().prepare_pending_editors_for_mutation(context, parent)


    def update_selected_hole(self):
        return self._get_surface_elements_editor_controller().update_selected_hole()


    def update_hole_editor_context(self):
        """Delegat W1734A do aktualizacji trybu NOWY/EDYCJA w zakładce Otwory."""
        return self._get_surface_elements_editor_controller().update_hole_editor_context()


    def execute_hole_primary_action(self):
        """Delegat W1734A głównej akcji Dodaj/Zapisz zaznaczony."""
        return self._get_surface_elements_editor_controller().execute_hole_primary_action()


    def cancel_hole_edit(self):
        return self._get_surface_elements_editor_controller().cancel_hole_edit()


    def select_hole_index(self, index):
        return self._get_surface_elements_editor_controller().select_hole_index(index)


    def select_text_index(self, index):
        return self._get_surface_elements_editor_controller().select_text_index(index)


    def clear_hole_fields(self):
        return self._get_surface_elements_editor_controller().clear_hole_fields()


    def add_hole(self):
        return self._get_surface_elements_editor_controller().add_hole()


    def sync_project_core(self):
        return self._get_surface_elements_editor_controller().sync_project_core()


    def delete_selected_hole(self):
        return self._get_surface_elements_editor_controller().delete_selected_hole()


    def clear_all_holes(self):
        return self._get_surface_elements_editor_controller().clear_all_holes()


    def _remember_active_hole_identity(self, index):
        """Z131: przekazuje wywołanie aplikacji do kontrolera otworów."""
        return self._get_surface_elements_editor_controller()._remember_active_hole_identity(index)


    def _capture_active_hole_identity(self):
        """Z131: przekazuje wywołanie aplikacji do kontrolera otworów."""
        return self._get_surface_elements_editor_controller()._capture_active_hole_identity()


    def _find_hole_index_by_identity(self, identity):
        """Z131: przekazuje wywołanie aplikacji do kontrolera otworów."""
        return self._get_surface_elements_editor_controller()._find_hole_index_by_identity(identity)


    def _clear_active_hole_selection_state(self):
        """Z131: przekazuje wywołanie aplikacji do kontrolera otworów."""
        return self._get_surface_elements_editor_controller()._clear_active_hole_selection_state()


    def get_active_hole_index(self):
        """Z131: przekazuje wywołanie aplikacji do kontrolera otworów."""
        return self._get_surface_elements_editor_controller().get_active_hole_index()


    def _activate_hole_keyboard_target(self, indices):
        """Z131: przekazuje wywołanie aplikacji do kontrolera otworów."""
        return self._get_surface_elements_editor_controller()._activate_hole_keyboard_target(indices)


    def refresh_holes_tree(self):
        return self._get_surface_elements_editor_controller().refresh_holes_tree()


    def get_base_filename(self):
        return self._get_export_execution_controller().get_base_filename()


    def _display_bezel_export_ready(self):
        return self._get_export_execution_controller()._display_bezel_export_ready()


    def open_display_bezel_in_openscad(self):
        return self._get_export_execution_controller().open_display_bezel_in_openscad()


    def export_display_bezel_stl(self):
        return self._get_export_execution_controller().export_display_bezel_stl()


    def open_display_bezel_fit_test_in_openscad(self):
        return self._get_export_execution_controller().open_display_bezel_fit_test_in_openscad()


    def export_display_bezel_fit_test_stl(self):
        return self._get_export_execution_controller().export_display_bezel_fit_test_stl()


    def open_display_bezel_fit_segment_in_openscad(self):
        return self._get_export_execution_controller().open_display_bezel_fit_segment_in_openscad()


    def export_display_bezel_fit_segment_stl(self):
        return self._get_export_execution_controller().export_display_bezel_fit_segment_stl()


    def select_display_bezel_in_stl_selector(self):
        return self._get_export_execution_controller().select_display_bezel_in_stl_selector()


    def export_tilting_display_panel_stl(self):
        return self._get_export_execution_controller().export_tilting_display_panel_stl()

    def export_tilting_display_retainer_stl(self):
        return self._get_export_execution_controller().export_tilting_display_retainer_stl()


    def export_tilting_display_base_stl(self):
        return self._get_export_execution_controller().export_tilting_display_base_stl()

    def export_tilting_display_lid_stl(self):
        return self._get_export_execution_controller().export_tilting_display_lid_stl()

    def export_tilting_display_print_package(self):
        return self._get_export_execution_controller().export_tilting_display_print_package()

    def check_tilting_display_print_readiness(self, show_dialog=True):
        return self._get_export_execution_controller().check_tilting_display_print_readiness(show_dialog=show_dialog)

    def open_tilting_display_assembly_preview(self):
        return self._get_export_execution_controller().open_tilting_display_assembly_preview()

    def show_tilting_display_calibration_instructions(self):
        return self._get_export_execution_controller().show_tilting_display_calibration_instructions()

    def open_tilting_display_calibration_test_in_openscad(self):
        return self._get_export_execution_controller().open_tilting_display_calibration_test_in_openscad()

    def export_tilting_display_calibration_test(self):
        return self._get_export_execution_controller().export_tilting_display_calibration_test()


    def export_tilting_display_set_stl(self):
        return self._get_export_execution_controller().export_tilting_display_set_stl()


    def export_tilting_display_pin_stl(self):
        return self._get_export_execution_controller().export_tilting_display_pin_stl()

    def open_tilting_display_section_in_openscad(self):
        return self._get_export_execution_controller().open_tilting_display_section_in_openscad()


    def _get_stl_selection_catalog(self):
        # FIX277M: części możliwe do pokazania i eksportu jako osobne bryły.
        return self._get_export_execution_controller()._get_stl_selection_catalog()


    def _get_selected_stl_parts(self):
        return self._get_export_execution_controller()._get_selected_stl_parts()


    def refresh_stl_export_mode_indicator(self, event=None):
        return self._get_export_execution_controller().refresh_stl_export_mode_indicator(event)


    def set_preview_stl_export_mode(self, mode):
        return self._get_export_execution_controller().set_preview_stl_export_mode(mode)


    def open_stl_parts_selector(self):
        # FIX277M: wybór jednej, dwóch lub wielu części do podglądu i jednego STL.
        return self._get_export_execution_controller().open_stl_parts_selector()


    def _append_stl_selection_scad(self, scad_code, selected_parts, gap):
        # FIX277M: układ niezależnych brył w jednym pliku SCAD/STL.
        return self._get_export_execution_controller()._append_stl_selection_scad(scad_code, selected_parts, gap)


    def generate_scad_file(self, mode=None):
        return self._get_export_execution_controller().generate_scad_file(mode)


    def profile_f6_parts(self):
        return self._get_export_execution_controller().profile_f6_parts()


    def open_latest_f6_profile_report(self):
        return self._get_export_execution_controller().open_latest_f6_profile_report()

    def build_exact_stl_cache(self):
        return self._get_export_execution_controller().build_exact_stl_cache()

    def refresh_exact_cache_status(self):
        return self._get_export_execution_controller().refresh_exact_cache_status()

    def refresh_exact_cache_and_open(self):
        return self._get_export_execution_controller().refresh_exact_cache_and_open()

    def open_exact_cached_assembly(self):
        return self._get_export_execution_controller().open_exact_cached_assembly()

    def clear_exact_stl_cache(self):
        return self._get_export_execution_controller().clear_exact_stl_cache()


    def get_png_preview_mode(self):
        return self._get_export_execution_controller().get_png_preview_mode()


    def get_png_preview_imgsize(self):
        return self._get_export_execution_controller().get_png_preview_imgsize()


    def _find_openscad_window_for_process(self, process=None):
        return self._get_export_execution_controller()._find_openscad_window_for_process(process)


    def _send_f5_to_openscad(self, retry=0):
        return self._get_export_execution_controller()._send_f5_to_openscad(retry)


    def _schedule_openscad_f5(self, delay_ms=250):
        return self._get_export_execution_controller()._schedule_openscad_f5(delay_ms)


    def open_openscad_only(self):
        return self._get_export_execution_controller().open_openscad_only()


    def open_scad_in_openscad(self, mode_override=None):
        return self._get_export_execution_controller().open_scad_in_openscad(mode_override)


    def _async_export_progress(self, stage, data):
        return self._get_export_execution_controller()._async_export_progress(stage, data)


    def _open_async_export_progress(self, title, detail):
        return self._get_export_execution_controller()._open_async_export_progress(title, detail)


    def _finish_async_export_window(self, job_id):
        return self._get_export_execution_controller()._finish_async_export_window(job_id)


    def _build_async_stl_commands(self, openscad, scad_path, stl_path):
        return self._get_export_execution_controller()._build_async_stl_commands(openscad, scad_path, stl_path)


    def _build_async_png_commands(self, openscad, scad_path, png_path, img_w, img_h):
        return self._get_export_execution_controller()._build_async_png_commands(openscad, scad_path, png_path, img_w, img_h)


    def generate_stl_file(self):
        return self._get_export_execution_controller().generate_stl_file()


    def generate_print_test_stl_set(self):
        return self._get_export_execution_controller().generate_print_test_stl_set()


    def refresh_export_after_preset(self):
        return self._get_export_execution_controller().refresh_export_after_preset()


    def run_export_preset_test(self):
        return self._get_export_execution_controller().run_export_preset_test()


    def run_export_preset_print(self):
        return self._get_export_execution_controller().run_export_preset_print()


    def run_export_preset_presentation(self):
        return self._get_export_execution_controller().run_export_preset_presentation()


    def run_export_preset_full_package(self):
        return self._get_export_execution_controller().run_export_preset_full_package()


    def _geometry_problem_region(self, point, bounds, mode=''):
        return self._get_validation_tests_controller()._geometry_problem_region(point, bounds, mode)


    def _cluster_geometry_problem_points(self, entries, bounds, mode, kind, severity):
        return self._get_validation_tests_controller()._cluster_geometry_problem_points(entries, bounds, mode, kind, severity)


    def _write_diagnostic_marker_stl(self, path, problems):
        return self._get_validation_tests_controller()._write_diagnostic_marker_stl(path, problems)


    def _geometry_problem_projection(self, problem):
        return self._get_validation_tests_controller()._geometry_problem_projection(problem)


    def _show_geometry_problem_on_preview(self, problem, part_item=None):
        return self._get_validation_tests_controller()._show_geometry_problem_on_preview(problem, part_item)


    def _geometry_mesh_metrics(self, stl_path):
        return self._get_validation_tests_controller()._geometry_mesh_metrics(stl_path)


    def _geometry_part_assessment(self, mode, label, metrics, params):
        return self._get_validation_tests_controller()._geometry_part_assessment(mode, label, metrics, params)


    def _format_geometry_validation_report(self, results, started, temp_cleaned=True):
        return self._get_validation_tests_controller()._format_geometry_validation_report(results, started, temp_cleaned)


    def _show_geometry_validation_results(self, report, final_status, results, report_path):
        return self._get_validation_tests_controller()._show_geometry_validation_results(report, final_status, results, report_path)


    def _open_geometry_validation_progress(self, total_parts):
        return self._get_validation_tests_controller()._open_geometry_validation_progress(total_parts)


    def _assembly_guide_fingerprint(self, params=None):
        return self._get_validation_tests_controller()._assembly_guide_fingerprint(params)


    def _build_assembly_guide_steps(self, params=None):
        return self._get_validation_tests_controller()._build_assembly_guide_steps(params)


    def _format_assembly_guide_report(self, steps, completed=None):
        return self._get_validation_tests_controller()._format_assembly_guide_report(steps, completed)


    def show_assembly_guide(self):
        return self._get_validation_tests_controller().show_assembly_guide()


    def _digital_twin_components(self, params=None):
        return self._get_validation_tests_controller()._digital_twin_components(params)


    def _digital_twin_svg(self, comps, current_order, explode, width=1000, height=700):
        return self._get_validation_tests_controller()._digital_twin_svg(comps, current_order, explode, width, height)


    def show_digital_assembly_twin(self):
        return self._get_validation_tests_controller().show_digital_assembly_twin()


    def _assembly_validation_add(self, rows, status, area, title, detail, value='', action=None, fix=None, marker=None, suggestion=''):
        return self._get_validation_tests_controller()._assembly_validation_add(rows, status, area, title, detail, value, action, fix, marker, suggestion)


    def _assembly_validation_rows(self, params):
        return self._get_validation_tests_controller()._assembly_validation_rows(params)


    def _enrich_assembly_validation_rows(self, rows, params):
        return self._get_validation_tests_controller()._enrich_assembly_validation_rows(rows, params)


    def _assembly_show_row_on_preview(self, row):
        return self._get_validation_tests_controller()._assembly_show_row_on_preview(row)


    def _assembly_go_to_row(self, row):
        return self._get_validation_tests_controller()._assembly_go_to_row(row)


    def _assembly_apply_safe_fixes(self, rows, parent=None):
        return self._get_validation_tests_controller()._assembly_apply_safe_fixes(rows, parent)


    def _assembly_warning_key(self, row):
        return self._get_validation_tests_controller()._assembly_warning_key(row)


    def _assembly_warning_fingerprint(self, row):
        return self._get_validation_tests_controller()._assembly_warning_fingerprint(row)


    def _apply_assembly_warning_acceptances(self, rows):
        return self._get_validation_tests_controller()._apply_assembly_warning_acceptances(rows)


    def _accept_assembly_warning(self, row, parent=None):
        return self._get_validation_tests_controller()._accept_assembly_warning(row, parent)


    def _revoke_assembly_warning_acceptance(self, row, parent=None):
        return self._get_validation_tests_controller()._revoke_assembly_warning_acceptance(row, parent)


    def _format_assembly_validation_report(self, rows):
        return self._get_validation_tests_controller()._format_assembly_validation_report(rows)


    def _show_assembly_validation_results(self, rows, report, final_status, report_path):
        return self._get_validation_tests_controller()._show_assembly_validation_results(rows, report, final_status, report_path)


    def _project_release_fingerprint(self, params=None):
        return self._get_project_release_controller()._project_release_fingerprint(params)


    def _serializable_assembly_rows(self, rows):
        return self._get_project_release_controller()._serializable_assembly_rows(rows)


    def _build_project_release_documentation(self, params=None):
        return self._get_project_release_controller()._build_project_release_documentation(params)


    def _write_project_release_documentation(self, target_dir, params=None, base_name=None):
        return self._get_project_release_controller()._write_project_release_documentation(target_dir, params, base_name)


    def _project_release_root(self):
        return self._get_project_release_controller()._project_release_root()


    def _approved_project_release_path(self):
        return self._get_project_release_controller()._approved_project_release_path()


    def _read_approved_project_release(self):
        return self._get_project_release_controller()._read_approved_project_release()


    def _set_approved_project_release(self, item, parent=None):
        return self._get_project_release_controller()._set_approved_project_release(item, parent)


    def _clear_approved_project_release(self, parent=None):
        return self._get_project_release_controller()._clear_approved_project_release(parent)


    def _release_snapshot_path(self, item):
        return self._get_project_release_controller()._release_snapshot_path(item)


    def _load_release_snapshot_payload(self, item):
        return self._get_project_release_controller()._load_release_snapshot_payload(item)


    def restore_release_as_project_branch(self, item, parent=None):
        return self._get_project_release_controller().restore_release_as_project_branch(item, parent)


    def _scan_project_releases(self):
        return self._get_project_release_controller()._scan_project_releases()


    def _next_project_release_revision(self):
        return self._get_project_release_controller()._next_project_release_revision()


    def _release_manifest_lines(self, folder):
        return self._get_project_release_controller()._release_manifest_lines(folder)


    def _flatten_release_payload(self, value, prefix=''):
        return self._get_project_release_controller()._flatten_release_payload(value, prefix)


    def _compare_release_payloads(self, left, right):
        return self._get_project_release_controller()._compare_release_payloads(left, right)


    def create_numbered_project_release(self, parent=None):
        return self._get_project_release_controller().create_numbered_project_release(parent)


    def show_project_release_manager(self):
        return self._get_project_release_controller().show_project_release_manager()


    def _print_planner_profiles(self):
        return self._get_print_planning_controller()._print_planner_profiles()


    def _print_planner_current_fingerprint(self):
        return self._get_print_planning_controller()._print_planner_current_fingerprint()


    def _print_planner_cached_results(self):
        return self._get_print_planning_controller()._print_planner_cached_results()


    def _print_planner_pack_plates(self, parts, bed_w, bed_d, spacing=6.0):
        return self._get_print_planning_controller()._print_planner_pack_plates(parts, bed_w, bed_d, spacing)


    def _build_print_plan(self, results, material, density, price_kg, flow_g_h, waste_pct, copies, setup_min, bed_w, bed_d, spacing, printer_hour_cost):
        return self._get_print_planning_controller()._build_print_plan(results, material, density, price_kg, flow_g_h, waste_pct, copies, setup_min, bed_w, bed_d, spacing, printer_hour_cost)


    def _format_print_plan_report(self, plan):
        return self._get_print_planning_controller()._format_print_plan_report(plan)


    def _print_farm_default_printers(self):
        return self._get_print_planning_controller()._print_farm_default_printers()


    def _build_print_farm_schedule(self, plan, printers, start_dt):
        return self._get_print_planning_controller()._build_print_farm_schedule(plan, printers, start_dt)


    def _format_print_farm_report(self, schedule, deadline=None):
        return self._get_print_planning_controller()._format_print_farm_report(schedule, deadline)


    def show_print_farm_scheduler(self, plan=None, parent=None):
        return self._get_print_planning_controller().show_print_farm_scheduler(plan, parent)


    def show_print_material_planner(self):
        return self._get_print_planning_controller().show_print_material_planner()


    def _print_job_history_project_fingerprint(self):
        return self._get_print_planning_controller()._print_job_history_project_fingerprint()


    def _print_job_history_current_plan(self):
        return self._get_print_planning_controller()._print_job_history_current_plan()


    def _print_job_history_next_id(self):
        return self._get_print_planning_controller()._print_job_history_next_id()


    def _print_job_history_status(self, item, current_fp=None):
        return self._get_print_planning_controller()._print_job_history_status(item, current_fp)


    def _format_print_job_history_report(self, items=None):
        return self._get_print_planning_controller()._format_print_job_history_report(items)


    def _show_print_job_editor(self, parent, item=None):
        return self._get_print_planning_controller()._show_print_job_editor(parent, item)


    def show_print_job_history(self):
        return self._get_print_planning_controller().show_print_job_history()


    def _build_w360_project_validation_report(self):
        return self._get_validation_tests_controller()._build_w360_project_validation_report()


    def show_validation_services_center(self):
        return self._get_validation_tests_controller().show_validation_services_center()


    def run_assembly_validation(self):
        return self._get_validation_tests_controller().run_assembly_validation()


    def run_geometry_print_validation(self):
        return self._get_validation_tests_controller().run_geometry_print_validation()


    def inspect_stl_file_for_project_test(self, stl_path):
        return self._get_validation_tests_controller().inspect_stl_file_for_project_test(stl_path)


    def run_complete_project_test(self):
        return self._get_validation_tests_controller().run_complete_project_test()


    def get_complete_stl_export_modes(self, params=None):
        return self._get_export_execution_controller().get_complete_stl_export_modes(params)


    def generate_complete_stl_set(self):
        return ui_event_dispatcher.dispatch(
            self, "_get_export_execution_controller",
            "generate_complete_stl_set"
        )



    def openscad_supports_manifold_backend(self, openscad):
        return self._get_export_execution_controller().openscad_supports_manifold_backend(openscad)


    def _prepare_export_target(self, path):
        return self._get_export_execution_controller()._prepare_export_target(path)


    def _validate_stl_file(self, path):
        return self._get_export_execution_controller()._validate_stl_file(path)


    def _validate_png_file(self, path, expected_size=None):
        return self._get_export_execution_controller()._validate_png_file(path, expected_size)


    def run_openscad_stl_export(self, openscad, scad_path, stl_path, timeout=1800, stage_text="OpenSCAD renderuje STL"):
        return ui_event_dispatcher.dispatch(
            self, "_get_export_execution_controller",
            "run_openscad_stl_export",
            openscad, scad_path, stl_path, timeout, stage_text
        )



    def _read_process_log_bounded(self, file_obj, max_bytes=262144, head_bytes=65536):
        return self._get_export_execution_controller()._read_process_log_bounded(file_obj, max_bytes, head_bytes)


    def _run_process_quiet_safe(self, cmd, timeout=None):
        return self._get_export_execution_controller()._run_process_quiet_safe(cmd, timeout)


    def run_openscad_stl_export_quiet(self, openscad, scad_path, stl_path, timeout=1800):
        return self._get_export_execution_controller().run_openscad_stl_export_quiet(openscad, scad_path, stl_path, timeout)


    def run_openscad_png_preview(self, scad_path, png_path, img_w, img_h):
        return self._get_export_execution_controller().run_openscad_png_preview(scad_path, png_path, img_w, img_h)


    def generate_assembly_side_png_views(self, params, output_dir, base_name, img_w, img_h, scad_dir=None, log_prefix="komplet PNG"):
        return ui_event_dispatcher.dispatch(
            self, "_get_export_execution_controller",
            "generate_assembly_side_png_views",
            params, output_dir, base_name, img_w, img_h, scad_dir, log_prefix
        )



    def generate_png_preview_file(self):
        return ui_event_dispatcher.dispatch(
            self, "_get_export_execution_controller",
            "generate_png_preview_file"
        )



    def generate_png_preview_set(self):
        return self._get_export_execution_controller().generate_png_preview_set()


    def get_output_png_candidates(self):
        return self._get_png_gallery_controller().get_output_png_candidates()


    def update_export_png_gallery_status(self):
        return self._get_png_gallery_controller().update_export_png_gallery_status()


    def refresh_export_png_list(self, preferred_path=None):
        return self._get_png_gallery_controller().refresh_export_png_list(preferred_path)


    def clear_export_png_preview(self):
        return self._get_png_gallery_controller().clear_export_png_preview()


    def on_export_png_selected(self, event=None):
        return self._get_png_gallery_controller().on_export_png_selected(event)


    def show_latest_export_png(self):
        return self._get_png_gallery_controller().show_latest_export_png()


    def _get_export_png_anchor(self, event=None):
        return self._get_png_gallery_controller()._get_export_png_anchor(event)


    def display_export_png(self, png_path, anchor=None):
        return self._get_png_gallery_controller().display_export_png(png_path, anchor)


    def redisplay_current_export_png(self, anchor=None):
        return self._get_png_gallery_controller().redisplay_current_export_png(anchor)


    def get_export_png_zoom_scale_for_step(self):
        return self._get_png_gallery_controller().get_export_png_zoom_scale_for_step()


    def zoom_export_png_in(self):
        return self._get_png_gallery_controller().zoom_export_png_in()


    def zoom_export_png_out(self):
        return self._get_png_gallery_controller().zoom_export_png_out()


    def zoom_export_png_100(self):
        return self._get_png_gallery_controller().zoom_export_png_100()


    def zoom_export_png_fit(self):
        return self._get_png_gallery_controller().zoom_export_png_fit()


    def on_export_png_mouse_wheel_zoom(self, event):
        return self._get_png_gallery_controller().on_export_png_mouse_wheel_zoom(event)


    def on_export_png_pan_start(self, event):
        return self._get_png_gallery_controller().on_export_png_pan_start(event)


    def on_export_png_pan_drag(self, event):
        return self._get_png_gallery_controller().on_export_png_pan_drag(event)


    def on_export_png_pan_end(self, event):
        return self._get_png_gallery_controller().on_export_png_pan_end(event)


    def on_export_png_canvas_configure(self, event=None):
        return self._get_png_gallery_controller().on_export_png_canvas_configure(event)


    def get_current_export_png_index(self):
        return self._get_png_gallery_controller().get_current_export_png_index()


    def select_export_png_by_index(self, index):
        return self._get_png_gallery_controller().select_export_png_by_index(index)


    def show_previous_export_png(self):
        return self._get_png_gallery_controller().show_previous_export_png()


    def show_next_export_png(self):
        return self._get_png_gallery_controller().show_next_export_png()


    def create_png_html_gallery(self, gallery_dir=None, open_after=True, show_messages=True):
        return self._get_png_gallery_controller().create_png_html_gallery(gallery_dir, open_after, show_messages)


    def open_last_png_html_gallery(self):
        return self._get_png_gallery_controller().open_last_png_html_gallery()


    def get_current_png_gallery_dir(self):
        return self._get_png_gallery_controller().get_current_png_gallery_dir()


    def _unique_output_file(self, path):
        return self._get_png_gallery_controller()._unique_output_file(path)


    def _write_zip_atomic(self, zip_path, file_entries, text_entries=None):
        return self._get_png_gallery_controller()._write_zip_atomic(zip_path, file_entries, text_entries)


    def create_png_gallery_zip(self):
        return self._get_png_gallery_controller().create_png_gallery_zip()


    def safe_project_file_stem(self):
        return self._get_print_package_controller().safe_project_file_stem()


    def _unique_package_path(self, candidate):
        return self._get_print_package_controller()._unique_package_path(candidate)


    def _remap_package_path(self, path, old_root, new_root):
        return self._get_print_package_controller()._remap_package_path(path, old_root, new_root)


    def _atomic_write_text_file(self, out_path, text):
        return self._get_print_package_controller()._atomic_write_text_file(out_path, text)


    def _write_print_package_verifier(self, package_dir):
        return self._get_print_package_controller()._write_print_package_verifier(package_dir)


    def _write_print_package_manifest(self, package_dir):
        return self._get_print_package_controller()._write_print_package_manifest(package_dir)


    def write_print_package_readme(self, package_dir, params, stl_ok, stl_failed, png_ok, png_failed, html_path, zip_path, project_path, audit_paths=None, validation_paths=None, validation_info=None):
        return self._get_print_package_controller().write_print_package_readme(package_dir, params, stl_ok, stl_failed, png_ok, png_failed, html_path, zip_path, project_path, audit_paths, validation_paths, validation_info)


    def _terminate_export_process(self, process):
        return self._get_print_package_controller()._terminate_export_process(process)


    def _request_print_export_cancel(self):
        return self._get_print_package_controller()._request_print_export_cancel()


    def _set_print_progress(self, title=None, detail=None, current=None, total=None):
        return self._get_print_package_controller()._set_print_progress(title, detail, current, total)


    def _run_process_with_print_progress(self, cmd, timeout=None, stage_text="OpenSCAD renderuje..."):
        return self._get_print_package_controller()._run_process_with_print_progress(cmd, timeout, stage_text)


    def _open_print_package_progress(self):
        return self._get_print_package_controller()._open_print_package_progress()


    def _close_print_package_progress(self):
        return self._get_print_package_controller()._close_print_package_progress()


    def generate_print_package_basic(self):
        return ui_event_dispatcher.dispatch(
            self, "_get_print_package_controller",
            "generate_print_package_basic"
        )



    def _generate_print_package_basic_impl(self):
        return self._get_print_package_controller()._generate_print_package_basic_impl()


    def get_print_part_modes(self, params):
        return self._get_print_package_controller().get_print_part_modes(params)


    def generate_scad_for_mode(self, params, mode, out_path):
        return ui_event_dispatcher.dispatch(
            self, "_get_print_package_controller",
            "generate_scad_for_mode", params, mode, out_path
        )



    def generate_print_set_scad(self):
        return self._get_print_package_controller().generate_print_set_scad()


    def generate_print_set_stl(self):
        return self._get_app_workflow_actions_controller().generate_print_set_stl()


    def run_startup_healthcheck(self):
        return self._get_app_status_search_controller().run_startup_healthcheck()


    def get_responsive_layout_status(self):
        return self._get_app_status_search_controller().get_responsive_layout_status()


    def update_active_tab_marker(self):
        return self._get_app_status_search_controller().update_active_tab_marker()


    def normalize_setting_search_text(self, value):
        return self._get_app_status_search_controller().normalize_setting_search_text(value)


    def register_setting_search_item(self, key, label, widget, extra=''):
        return self._get_app_status_search_controller().register_setting_search_item(key, label, widget, extra)


    def rebuild_setting_search_index_from_widgets(self):
        return self._get_app_status_search_controller().rebuild_setting_search_index_from_widgets()


    def run_setting_search(self, direction=1):
        return self._get_app_status_search_controller().run_setting_search(direction)


    def clear_setting_search(self):
        return self._get_app_status_search_controller().clear_setting_search()


    def _project_hash_for_status(self):
        return self._get_app_status_search_controller()._project_hash_for_status()


    def mark_project_snapshot_saved_for_status(self):
        return self._get_app_status_search_controller().mark_project_snapshot_saved_for_status()


    def _set_status_badge_color(self, key, state):
        return self._get_app_status_search_controller()._set_status_badge_color(key, state)


    def get_context_highlight_info(self):
        return self._get_app_status_search_controller().get_context_highlight_info()


    def get_context_highlight_tab_title(self):
        return self._get_app_status_search_controller().get_context_highlight_tab_title()


    def update_context_highlight(self):
        return self._get_app_status_search_controller().update_context_highlight()


    def _short_file_label_for_status(self, name, max_len=None):
        return self._get_app_status_search_controller()._short_file_label_for_status(name, max_len)


    def show_help_window(self):
        return self._get_app_status_search_controller().show_help_window()


    def get_panel_lid_status_summary(self):
        return self._get_app_status_search_controller().get_panel_lid_status_summary()


    def update_top_status_bar(self):
        return self._get_app_status_search_controller().update_top_status_bar()


    def get_undo_status_text(self):
        return self._get_app_status_search_controller().get_undo_status_text()


    def update_undo_status_bar(self):
        return self._get_app_status_search_controller().update_undo_status_bar()


    def set_status_message(self, text: str) -> None:
        return self._get_app_status_search_controller().set_status_message(text)


    def get_project_title(self):
        return self._get_project_templates_history_controller().get_project_title()


    def set_project_title(self, title):
        return self._get_project_templates_history_controller().set_project_title(title)


    def apply_project_title_from_header(self):
        return self._get_project_templates_history_controller().apply_project_title_from_header()


    def update_project_name_label(self):
        return self._get_project_templates_history_controller().update_project_name_label()


    def set_current_project_path(self, path):
        return self._get_project_templates_history_controller().set_current_project_path(path)


    def ensure_templates_dir(self):
        return self._get_project_templates_history_controller().ensure_templates_dir()


    def refresh_project_templates(self):
        return self._get_project_templates_history_controller().refresh_project_templates()


    def on_template_selected(self, event=None):
        return self._get_project_templates_history_controller().on_template_selected(event)


    def get_selected_template_path(self):
        return self._get_project_templates_history_controller().get_selected_template_path()


    def create_project_from_selected_template(self):
        return self._get_project_templates_history_controller().create_project_from_selected_template()


    def save_current_project_as_template(self):
        return self._get_project_templates_history_controller().save_current_project_as_template()


    def open_templates_folder(self):
        return self._get_project_templates_history_controller().open_templates_folder()


    def get_project_dialog_initialdir(self):
        return self._get_project_templates_history_controller().get_project_dialog_initialdir()


    def get_clean_project_params(self):
        return self._get_project_templates_history_controller().get_clean_project_params()


    def make_project_snapshot(self):
        return self._get_project_templates_history_controller().make_project_snapshot()


    def push_undo_state(self, label='zmiana'):
        return self._get_project_templates_history_controller().push_undo_state(label)


    def push_undo_snapshot(self, snapshot, label='zmiana'):
        return self._get_project_templates_history_controller().push_undo_snapshot(snapshot, label)


    def restore_project_snapshot(self, snapshot):
        return self._get_project_templates_history_controller().restore_project_snapshot(snapshot)


    def undo_project_change(self, event=None):
        return self._get_project_templates_history_controller().undo_project_change(event)


    def redo_project_change(self, event=None):
        return self._get_project_templates_history_controller().redo_project_change(event)


    def new_project(self):
        return self._get_project_templates_history_controller().new_project()


    def get_project_variant_base_name(self):
        return self._get_project_configurations_controller().get_project_variant_base_name()


    def get_project_variant_dir(self):
        return self._get_project_configurations_controller().get_project_variant_dir()


    def get_current_project_folder_for_browser(self):
        return self._get_project_configurations_controller().get_current_project_folder_for_browser()


    def list_projects_in_current_folder(self):
        return self._get_project_configurations_controller().list_projects_in_current_folder()


    def open_current_folder_projects_dialog(self):
        return self._get_project_configurations_controller().open_current_folder_projects_dialog()


    def _design_variant_payload_from_current(self):
        return self._get_project_configurations_controller()._design_variant_payload_from_current()


    def _design_variant_fingerprint(self, payload):
        return self._get_project_configurations_controller()._design_variant_fingerprint(payload)


    def _next_design_variant_id(self):
        return self._get_project_configurations_controller()._next_design_variant_id()


    def _compare_design_variant_payloads(self, left, right, max_rows=500):
        return self._get_project_configurations_controller()._compare_design_variant_payloads(left, right, max_rows)


    def _design_variant_area_for_key(self, key):
        return self._get_project_configurations_controller()._design_variant_area_for_key(key)


    def _design_variant_area_names(self):
        return self._get_project_configurations_controller()._design_variant_area_names()


    def _design_variant_area_keys(self, payload, area):
        return self._get_project_configurations_controller()._design_variant_area_keys(payload, area)


    def _design_variant_display_value(self, value, max_len=80):
        return self._get_project_configurations_controller()._design_variant_display_value(value, max_len)


    def _show_design_variant_matrix(self, parent):
        return self._get_project_configurations_controller()._show_design_variant_matrix(parent)


    def _merge_design_variant_areas(self, parent, variant_id):
        return self._get_project_configurations_controller()._merge_design_variant_areas(parent, variant_id)


    def _configuration_validation_payload_fingerprint(self, payload):
        return self._get_project_configurations_controller()._configuration_validation_payload_fingerprint(payload)


    def _assembly_validation_rows_for_configuration(self, payload):
        return self._get_project_configurations_controller()._assembly_validation_rows_for_configuration(payload)


    def _configuration_validation_summary(self, payload):
        return self._get_project_configurations_controller()._configuration_validation_summary(payload)


    def _configuration_validation_state(self, item):
        return self._get_project_configurations_controller()._configuration_validation_state(item)


    def _format_all_configurations_validation_report(self, entries):
        return self._get_project_configurations_controller()._format_all_configurations_validation_report(entries)


    def _show_all_configurations_validation_results(self, entries, report, report_path, parent=None):
        return self._get_project_configurations_controller()._show_all_configurations_validation_results(entries, report, report_path, parent)


    def run_all_project_configurations_validation(self, parent=None):
        return self._get_project_configurations_controller().run_all_project_configurations_validation(parent)


    def _configuration_quality_score(self, result, state=''):
        return self._get_project_configurations_controller()._configuration_quality_score(result, state)


    def _configuration_quality_grade(self, score, state=''):
        return self._get_project_configurations_controller()._configuration_quality_grade(score, state)


    def _collect_configuration_quality_ranking(self, include_current=True):
        return self._get_project_configurations_controller()._collect_configuration_quality_ranking(include_current)


    def _format_configuration_quality_ranking_report(self, entries):
        return self._get_project_configurations_controller()._format_configuration_quality_ranking_report(entries)


    def _apply_ranked_configuration(self, entry, parent=None):
        return self._get_project_configurations_controller()._apply_ranked_configuration(entry, parent)


    def show_configuration_quality_ranking(self, parent=None, refresh_validation=False):
        return self._get_project_configurations_controller().show_configuration_quality_ranking(parent, refresh_validation)


    def show_project_configurations_manager(self):
        return self._get_project_configurations_controller().show_project_configurations_manager()


    def save_project_variant(self):
        return self._get_project_persistence_controller().save_project_variant()


    def save_project(self):
        return self._get_project_persistence_controller().save_project()


    def save_project_as(self):
        return self._get_project_persistence_controller().save_project_as()


    def get_project_assets_dir_for_path(self, project_path):
        return self._get_project_persistence_controller().get_project_assets_dir_for_path(project_path)


    def prepare_project_assets_for_save(self, params, project_path, update_ui=True):
        return self._get_project_persistence_controller().prepare_project_assets_for_save(params, project_path, update_ui)


    def cleanup_unreferenced_pcb_assets(self, project_path, referenced_path):
        return self._get_project_persistence_controller().cleanup_unreferenced_pcb_assets(project_path, referenced_path)


    def resolve_project_asset_paths_after_load(self, params, project_path):
        return self._get_project_persistence_controller().resolve_project_asset_paths_after_load(params, project_path)


    def _atomic_write_json_file(self, out_path, data):
        return self._get_project_persistence_controller()._atomic_write_json_file(out_path, data)


    def _snapshot_managed_project_assets(self, project_path):
        return self._get_project_persistence_controller()._snapshot_managed_project_assets(project_path)


    def _rollback_new_project_assets(self, project_path, assets_before):
        return self._get_project_persistence_controller()._rollback_new_project_assets(project_path, assets_before)


    def write_project_to_path(self, path, show_message=False):
        return self._get_project_persistence_controller().write_project_to_path(path, show_message)


    def open_project(self):
        return self._get_project_persistence_controller().open_project()


    def load_project(self):
        return self._get_project_persistence_controller().load_project()


    def _capture_project_load_guard_state(self):
        return self._get_project_persistence_controller()._capture_project_load_guard_state()


    def _restore_project_load_guard_state(self, state):
        return self._get_project_persistence_controller()._restore_project_load_guard_state(state)


    def load_project_from_path(self, path):
        return self._get_project_persistence_controller().load_project_from_path(path)


    def clamp_panel_positions_in_params(self, params):
        return self._get_project_persistence_controller().clamp_panel_positions_in_params(params)


    def get_audit_report_dir(self):
        return self._get_project_audit_controller().get_audit_report_dir()


    def get_audit_report_base_name(self):
        return self._get_project_audit_controller().get_audit_report_base_name()


    def write_audit_report_files(self, text, report_dir=None, base_name=None):
        return self._get_project_audit_controller().write_audit_report_files(text, report_dir, base_name)


    def insert_colored_audit_text(self, txt, text):
        return self._get_project_audit_controller().insert_colored_audit_text(txt, text)


    def show_audit_log_window(self, text=None):
        return self._get_project_audit_controller().show_audit_log_window(text)


    def _tech_num(self, params, key, default=0.0):
        return self._get_technical_documentation_controller()._tech_num(params, key, default)


    def _technical_bom_rows(self, params):
        return self._get_technical_documentation_controller()._technical_bom_rows(params)


    def _technical_part_cards(self, params):
        return self._get_technical_documentation_controller()._technical_part_cards(params)


    def _technical_svg(self, params):
        return self._get_technical_documentation_controller()._technical_svg(params)


    def _build_technical_documentation(self):
        return self._get_technical_documentation_controller()._build_technical_documentation()


    def _write_technical_documentation_files(self, data, out_dir=None):
        return self._get_technical_documentation_controller()._write_technical_documentation_files(data, out_dir)


    def show_technical_documentation_center(self):
        return self._get_technical_documentation_controller().show_technical_documentation_center()


    def show_log_panel(self):
        return self._get_app_ui_infrastructure_controller().show_log_panel()


    def hide_log_panel(self):
        return self._get_app_ui_infrastructure_controller().hide_log_panel()


    def toggle_log_panel(self):
        return self._get_app_ui_infrastructure_controller().toggle_log_panel()


    def write_log(self, msg):
        return self._get_app_ui_infrastructure_controller().write_log(msg)

    # FIX278W1600 MEGA: scalone delegaty i mosty integracyjne z dawnej powłoki.

    def log_exception(self, context, exc):
        """Loguje wyjątek techniczny bez przerywania pracy programu."""
        technical_log(str(exc), exc=exc, context=context)


    def remember_panel_mount_before_selection(self, event=None, side=None):
        """FIX272P: zachowane dla zgodności; źródłem prawdy jest wyłącznie wartość zatwierdzona."""
        return None


    def browse_openscad_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().browse_openscad_path(*args, **kwargs)


    def get_portable_openscad_candidates(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_portable_openscad_candidates(*args, **kwargs)


    def detect_portable_openscad(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().detect_portable_openscad(*args, **kwargs)


    def open_openscad_download_page(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_openscad_download_page(*args, **kwargs)


    def show_openscad_help(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().show_openscad_help(*args, **kwargs)


    def get_openscad_executable(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_executable(*args, **kwargs)


    def prefer_openscad_cli_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().prefer_openscad_cli_path(*args, **kwargs)


    def prefer_openscad_gui_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().prefer_openscad_gui_path(*args, **kwargs)


    def get_openscad_gui_executable(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_gui_executable(*args, **kwargs)


    def get_openscad_runtime_info(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_runtime_info(*args, **kwargs)


    def refresh_openscad_runtime_status(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().refresh_openscad_runtime_status(*args, **kwargs)


    def reset_export_openscad_safe_defaults(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().reset_export_openscad_safe_defaults(*args, **kwargs)


    def _fmt_report_mm(self, value):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller()._fmt_report_mm(value)


    def build_project_connector_report_lines(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().build_project_connector_report_lines()


    def _report_snapshot_value(self, snapshot, key, default=None):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller()._report_snapshot_value(snapshot, key, default)


    def _report_values_different(self, before, after):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller()._report_values_different(before, after)


    def _report_holes_by_wall_from_snapshot(self, snapshot):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller()._report_holes_by_wall_from_snapshot(snapshot)


    def build_project_changes_report_lines(self, before_snapshot=None, after_snapshot=None, title="[ZMIANY]", subtitle=""):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().build_project_changes_report_lines(before_snapshot, after_snapshot, title, subtitle)


    def build_project_last_operation_change_lines(self):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_project_reports_controller().build_project_last_operation_change_lines()


    def build_project_since_save_change_lines(self):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_project_reports_controller().build_project_since_save_change_lines()


    def build_project_lid_electronics_report_lines(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().build_project_lid_electronics_report_lines()


    def build_project_summary_report(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().build_project_summary_report()


    def show_project_summary_report(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().show_project_summary_report()


    def is_dimensionless_param_key(self, key):
        return self.is_boolean_param_key(key) or self.is_count_param_key(key)


    def get_param_unit_label(self, key, unit="mm"):
        return "" if self.is_dimensionless_param_key(key) else unit


    def is_panel_mount_widget(self, widget):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_panel_design_controller().is_panel_mount_widget(widget)


    def is_preview_quick_scad_button_at(self, x, y):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_preview_interaction_core_controller().is_preview_quick_scad_button_at(x, y)


    def on_preview_press(self, event):
        controller = self._get_preview_interaction_controller()
        return controller.on_preview_press(event)


    def on_preview_drag(self, event):
        controller = self._get_preview_interaction_controller()
        return controller.on_preview_drag(event)


    def _preview_drag_keep_current_tab(self, target_tab=None):
        controller = self._get_preview_interaction_controller()
        return controller._preview_drag_keep_current_tab(target_tab)


    def on_preview_release(self, event):
        controller = self._get_preview_interaction_controller()
        return controller.on_preview_release(event)


    def is_two_halves_mode(self, value=None):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_shell_dimensions_sync_controller().is_two_halves_mode(value)


    def _set_half_height_value(self, key, value):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_shell_dimensions_sync_controller()._set_half_height_value(key, value)


    def _build_case_tab(self):
        """Delegat budowania zakładki przez jawną fabrykę UI."""
        return ui_component_factory.build_case_tab(self)



    def _build_lid_tab(self):
        """Delegat budowania zakładki przez jawną fabrykę UI."""
        return ui_component_factory.build_lid_tab(self)



    def _build_screws_tab(self):
        """Delegat zakładek sprzętowych przez jawną fabrykę UI."""
        return ui_component_factory.build_hardware_tabs(self)



    def _build_internal_tab(self):
        """Delegat budowania zakładki przez jawną fabrykę UI."""
        return ui_component_factory.build_internal_tab(self)



    def _build_holes_tab(self):
        """Delegat budowania zakładki przez jawną fabrykę UI."""
        return ui_component_factory.build_holes_tab(self)



    def _build_preview_panel(self, parent):
        """Delegat budowania panelu podglądu przez jawną fabrykę UI."""
        return ui_component_factory.build_preview_panel(self, parent)



    def _on_preview_canvas_configure(self, event=None):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_preview_state_refresh_controller()._on_preview_canvas_configure(event)


    def show_event_bus_diagnostics(self):
        return ui_component_factory.show_event_bus_diagnostics(self)



    def show_command_diagnostics(self):
        return ui_component_factory.show_command_diagnostics(self)



    def show_transaction_diagnostics(self):
        return ui_component_factory.show_transaction_diagnostics(self)



    def show_preview_scheduler_diagnostics(self):
        """W370: diagnostyka przez jawną fabrykę UI."""
        return ui_component_factory.show_preview_scheduler_diagnostics(self)



    def _draw_preview_now(self):
        """Deleguje pełny render; W1744B blokuje go podczas geometrycznego drag."""
        import time
        from caselab_core.performance_profiler import record_duration

        if ui_state_manager.preview_geometry_drag_in_progress(self):
            ui_state_manager.record_suppressed_full_redraw(
                self, "_draw_preview_now", hard_guard=True
            )
            return None
        started = time.perf_counter()
        orchestrator = ui_state_manager.get_preview_orchestrator(self)
        try:
            result = orchestrator.render()
            ui_state_manager.record_full_redraw_completed(self, "orchestrator.render")
            return result
        finally:
            record_duration(
                self, "Podgląd 2D — pełny render", started, threshold_ms=90.0
            )



    def _build_templates_tab(self):
        """Delegat budowania zakładki przez jawną fabrykę UI."""
        return ui_component_factory.build_templates_tab(self)



    def get_export_diagnostics_text(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().get_export_diagnostics_text()


    def refresh_export_diagnostics(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().refresh_export_diagnostics()


    def copy_export_diagnostics_to_clipboard(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().copy_export_diagnostics_to_clipboard()


    def get_openscad_config_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_config_path(*args, **kwargs)


    def get_openscad_config_backup_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_config_backup_path(*args, **kwargs)


    def _preserve_broken_openscad_config(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime()._preserve_broken_openscad_config(*args, **kwargs)


    def _read_valid_openscad_config(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime()._read_valid_openscad_config(*args, **kwargs)


    def load_openscad_config_data(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().load_openscad_config_data(*args, **kwargs)


    def get_default_openscad_candidates(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_default_openscad_candidates(*args, **kwargs)


    def _resolve_openscad_candidate(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime()._resolve_openscad_candidate(*args, **kwargs)


    def apply_detected_openscad_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().apply_detected_openscad_path(*args, **kwargs)


    def ensure_openscad_path_var(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().ensure_openscad_path_var(*args, **kwargs)


    def load_openscad_exe_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().load_openscad_exe_path(*args, **kwargs)


    def save_openscad_exe_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().save_openscad_exe_path(*args, **kwargs)


    def detect_openscad_exe_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().detect_openscad_exe_path(*args, **kwargs)


    def get_latest_scad_file_for_png_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_latest_scad_file_for_png_bat(*args, **kwargs)


    def create_openscad_png_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().create_openscad_png_bat(*args, **kwargs)


    def create_openscad_png_viewset_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().create_openscad_png_viewset_bat(*args, **kwargs)


    def create_openscad_stl_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().create_openscad_stl_bat(*args, **kwargs)


    def get_openscad_stl_render_log_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_stl_render_log_path(*args, **kwargs)


    def get_openscad_stl_render_log_tail(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_stl_render_log_tail(*args, **kwargs)


    def get_stl_export_check_text(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_stl_export_check_text(*args, **kwargs)


    def create_openscad_viewset_html(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().create_openscad_viewset_html(*args, **kwargs)


    def open_openscad_viewset_html(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_openscad_viewset_html(*args, **kwargs)


    def open_output_folder(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_output_folder(*args, **kwargs)


    def open_path_with_system(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_path_with_system(*args, **kwargs)


    def reveal_path_in_explorer(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().reveal_path_in_explorer(*args, **kwargs)


    def get_latest_output_file(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_latest_output_file(*args, **kwargs)


    def open_latest_stl_file(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_latest_stl_file(*args, **kwargs)


    def reveal_latest_stl_file(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().reveal_latest_stl_file(*args, **kwargs)


    def open_latest_png_file(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_latest_png_file(*args, **kwargs)


    def open_stl_render_log(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_stl_render_log(*args, **kwargs)


    def open_png_viewset_log(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_png_viewset_log(*args, **kwargs)


    def open_bat_start_log(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_bat_start_log(*args, **kwargs)


    def cleanup_output_generated_files(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().cleanup_output_generated_files(*args, **kwargs)


    def launch_output_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().launch_output_bat(*args, **kwargs)


    def launch_single_png_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().launch_single_png_bat(*args, **kwargs)


    def launch_viewset_png_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().launch_viewset_png_bat(*args, **kwargs)


    def launch_stl_bat(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().launch_stl_bat(*args, **kwargs)


    def get_openscad_render_config_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_render_config_path(*args, **kwargs)


    def get_openscad_render_settings(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_render_settings(*args, **kwargs)


    def save_openscad_render_settings(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().save_openscad_render_settings(*args, **kwargs)


    def load_openscad_render_settings_to_ui(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().load_openscad_render_settings_to_ui(*args, **kwargs)


    def get_expected_openscad_view_pngs(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_expected_openscad_view_pngs(*args, **kwargs)


    def get_png_viewset_check_text(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_png_viewset_check_text(*args, **kwargs)


    def check_openscad_png_viewset(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().check_openscad_png_viewset(*args, **kwargs)


    def copy_png_viewset_check_to_clipboard(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().copy_png_viewset_check_to_clipboard(*args, **kwargs)


    def get_openscad_render_log_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_render_log_path(*args, **kwargs)


    def get_openscad_render_log_tail(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().get_openscad_render_log_tail(*args, **kwargs)


    def open_openscad_render_log(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().open_openscad_render_log(*args, **kwargs)


    def choose_openscad_exe_path(self, *args, **kwargs):
        """FIX278W1160: delegat do centralnego runtime OpenSCAD."""
        return self._get_openscad_runtime().choose_openscad_exe_path(*args, **kwargs)


    def _build_smart_case_tab(self):
        """FIX278W740: delegat przez jawną fabrykę UI."""
        return ui_component_factory.build_smart_case_tab(self)



    def _build_preview_settings_tab(self):
        """FIX278W740: delegat przez jawną fabrykę UI."""
        return ui_component_factory.build_preview_settings_tab(self)



    def _build_settings_tab(self):
        """Delegat budowania zakładki przez jawną fabrykę UI."""
        return ui_component_factory.build_settings_tab(self)



    def _build_export_tab(self):
        """Delegat budowania zakładki przez jawną fabrykę UI."""
        return ui_component_factory.build_export_tab(self)



    def get_project_diagnostics_text(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().get_project_diagnostics_text()


    def show_project_diagnostics(self):
        """Delegat FIX278W1190 do kontrolera raportów i diagnostyki."""
        return self._get_project_reports_controller().show_project_diagnostics()


    def _set_defaults(self):
        """Delegat wartości domyślnych przez jawną fabrykę UI."""
        return ui_component_factory.apply_default_values(self)



    def get_project_params_snapshot(self) -> dict:
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_project_parameters_controller().get_project_params_snapshot()


    def read_params(self):
        """Deleguje odczyt parametrów do kontrolera W1200."""
        return self._get_project_parameters_controller().read_params()


    def show_project_release_documentation(self):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_project_release_controller().show_project_release_documentation()


    def open_selected_export_png(self):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_png_gallery_controller().open_selected_export_png()


    def open_selected_export_png_folder(self):
        """Delegat FIX278W1540 do wyspecjalizowanego kontrolera."""
        return self._get_png_gallery_controller().open_selected_export_png_folder()


    def open_new_case_wizard(self):
        """FIX278W1130: kreator dostarczany przez jawną fabrykę UI."""
        return ui_component_factory.open_new_case_wizard(self)



    def open_new_case_wizard_v2(self):
        """W1746B3Z1A18: otwiera równoległy Kreator 2.0 [TEST]."""
        return ui_component_factory.open_new_case_wizard_v2(self)



    def open_wizard2_bridge_drift_manager(self):
        """W1746B3Z1A31: manager zmian mostu Kreator 2.0 → CaseLab."""
        return ui_component_factory.open_wizard2_bridge_drift_manager(self)



    def edit_current_project_in_wizard_v2(self):
        """W1746B3Z1A32: otwiera bieżący projekt w Kreatorze 2.0."""
        return ui_component_factory.open_existing_project_in_wizard_v2(self)



    def save_project_for_editing(self):
        """Zapisuje projekt roboczy bez pytania, jeśli ma już plik."""
        return self.save_project()


    def load_project_for_editing(self):
        """Wczytuje projekt roboczy do dalszej modyfikacji."""
        return self.open_project()


    def apply_params(self, params):
        """Deleguje zastosowanie parametrów do kontrolera W1200."""
        return self._get_project_parameters_controller().apply_params(params)
