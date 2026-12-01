"""Jedyna granica caselab_app znająca konkretne widoki/buildery caselab_ui."""

from __future__ import annotations

from typing import Any

from caselab_core.default_project import BLANK_OPTIONAL_FEATURE_FLAGS

from caselab_app.foundation import (
    ALL_HOLE_SHAPES,
    CUSTOM_PRESETS_PATH,
    HOLE_PRESETS,
    Image,
    ImageTk,
    PIL_AVAILABLE,
    PRESET_REJECTED_REPORT_PATH,
    PRESET_USER_PLUGIN_DIR,
    TEMPLATES_DIR,
    parse_float,
    positive_number,
)


class UIComponentFactory:
    """Lazy facade dla konkretnych komponentów widoku i kreatorów."""

    @staticmethod
    def build_case_tab(app: Any) -> Any:
        from caselab_ui.tabs.case_lid_tabs import build_case_tab
        return build_case_tab(app)

    @staticmethod
    def build_lid_tab(app: Any) -> Any:
        from caselab_ui.tabs.case_lid_tabs import build_lid_tab
        return build_lid_tab(app)

    @staticmethod
    def build_hardware_tabs(app: Any) -> Any:
        from caselab_ui.tabs.hardware_tabs import build_hardware_tabs
        return build_hardware_tabs(
            app,
            custom_presets_path=CUSTOM_PRESETS_PATH,
            preset_user_plugin_dir=PRESET_USER_PLUGIN_DIR,
            preset_rejected_report_path=PRESET_REJECTED_REPORT_PATH,
            all_hole_shapes=ALL_HOLE_SHAPES,
            hole_presets=HOLE_PRESETS,
            pil_available=PIL_AVAILABLE,
            image_module=Image,
            image_tk_module=ImageTk,
            parse_float_func=parse_float,
            positive_number_func=positive_number,
        )

    @staticmethod
    def build_internal_tab(app: Any) -> Any:
        from caselab_ui.tabs.project_tabs import build_internal_tab
        return build_internal_tab(app)

    @staticmethod
    def build_holes_tab(app: Any) -> Any:
        from caselab_ui.tabs.holes_tab import build_holes_tab
        return build_holes_tab(app, ALL_HOLE_SHAPES)

    @staticmethod
    def build_preview_panel(app: Any, parent: Any) -> Any:
        from caselab_ui.preview_panel import build_preview_panel
        return build_preview_panel(app, parent)

    @staticmethod
    def build_templates_tab(app: Any) -> Any:
        from caselab_ui.tabs.project_tabs import build_templates_tab
        return build_templates_tab(app, TEMPLATES_DIR)

    @staticmethod
    def build_smart_case_tab(app: Any) -> Any:
        from caselab_ui.tabs.workspace_tabs import build_smart_case_tab
        return build_smart_case_tab(app)

    @staticmethod
    def build_preview_settings_tab(app: Any) -> Any:
        from caselab_ui.tabs.workspace_tabs import build_preview_settings_tab
        return build_preview_settings_tab(app)

    @staticmethod
    def build_settings_tab(app: Any) -> Any:
        from caselab_ui.tabs.settings_tab import build_settings_tab
        return build_settings_tab(app)

    @staticmethod
    def build_export_tab(app: Any) -> Any:
        from caselab_ui.tabs.export_tab import build_export_tab
        return build_export_tab(app)

    @staticmethod
    def apply_default_values(app: Any) -> Any:
        from caselab_ui.default_values import apply_default_values
        return apply_default_values(app, HOLE_PRESETS, BLANK_OPTIONAL_FEATURE_FLAGS)

    @staticmethod
    def show_event_bus_diagnostics(app: Any) -> Any:
        from caselab_ui.event_bus_view import show_event_bus_diagnostics
        return show_event_bus_diagnostics(app)

    @staticmethod
    def show_command_diagnostics(app: Any) -> Any:
        from caselab_ui.command_diagnostics_view import show_command_diagnostics
        return show_command_diagnostics(app)

    @staticmethod
    def show_transaction_diagnostics(app: Any) -> Any:
        from caselab_ui.transaction_diagnostics_view import show_transaction_diagnostics
        return show_transaction_diagnostics(app)

    @staticmethod
    def show_preview_scheduler_diagnostics(app: Any) -> Any:
        from caselab_ui.preview_diagnostics_view import show_preview_scheduler_diagnostics
        return show_preview_scheduler_diagnostics(app)

    @staticmethod
    def open_new_case_wizard(app: Any) -> Any:
        from caselab_ui.wizards.new_case_wizard import open_new_case_wizard
        return open_new_case_wizard(app)

    @staticmethod
    def open_new_case_wizard_v2(app: Any) -> Any:
        from caselab_ui.wizards.new_case_wizard_v2 import open_new_case_wizard_v2
        return open_new_case_wizard_v2(app)

    @staticmethod
    def open_wizard2_bridge_drift_manager(app: Any) -> Any:
        from caselab_ui.wizards.wizard2_bridge_drift_manager import open_wizard2_bridge_drift_manager
        return open_wizard2_bridge_drift_manager(app)

    @staticmethod
    def open_existing_project_in_wizard_v2(app: Any) -> Any:
        from caselab_ui.wizards.wizard2_reopen import open_existing_project_in_wizard_v2
        return open_existing_project_in_wizard_v2(app)


ui_component_factory = UIComponentFactory()
