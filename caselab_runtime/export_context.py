from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from caselab_core.export_port import ExportFileSystemPort
from caselab_core.scad_engine_port import ScadEngineProcessRunner

# Jawna allowlista zależności hosta, których używa warstwa eksportu.
EXPORT_HOST_DEPENDENCIES = frozenset({
    '_active_print_package_final','_active_print_package_staging','_async_export_windows',
    '_atomic_write_json_file','_exact_cache_process_lock','_exact_cache_processes',
    '_last_exact_cache_migrated_count','_last_exact_cache_migrated_sources',
    '_openscad_f5_after_id','_openscad_manifold_cache','_openscad_preview_path',
    '_openscad_preview_process','_print_planner_current_fingerprint','_print_progress_state',
    '_stl_selected_parts','_stl_selection_gap','_write_project_release_documentation','_write_zip_atomic',
    'after','after_cancel','async_exporter','cleanup_openscad_viewset_png_outputs','clipboard_append',
    'clipboard_clear','commit_pending_element_editors','configure','create_png_html_gallery',
    'ensure_export_preflight','ensure_export_state_unchanged','ensure_openscad_helper_files_silent',
    'exact_cache_parts_var','exact_cache_status_var','export_mode','f6_profile_status_var','file_name_entry',
    'generate_print_package_basic','get_clean_project_params','get_openscad_executable',
    'get_openscad_gui_executable','get_output_dir','get_output_dir_safe','is_two_halves_mode',
    'lid_display_bezel_enabled_var','lid_display_enabled_var','log_exception',
    'openscad_assembly_f6_quality_var','openscad_camera_distance_var','openscad_img_h_var',
    'openscad_img_w_var','openscad_path_var','openscad_runtime_status_var','png_html_auto_var',
    'png_preview_mode_var','png_preview_open_var','png_preview_quality_var','png_preview_viewall_var',
    'prepare_project_assets_for_save','project_controller','read_params','refresh_export_diagnostics',
    'refresh_export_png_list','refresh_export_ready_table','run_project_audit_log','save_app_config',
    'scad_service','schedule_autosave','set_status_message','show_log_panel_for_audit',
    'stl_export_mode_status_var','stl_selected_parts_summary_var','update_idletasks','update_top_status_bar',
    'winfo_height','winfo_rootx','winfo_rooty','winfo_width','write_audit_report_files','write_log',
    'APP_VERSION','APP_VERSION_LABEL','get_png_preview_imgsize','get_base_filename',
    'generate_assembly_side_png_views','run_openscad_png_preview','_read_process_log_bounded',
    '_validate_stl_file','_atomic_write_text_file','generate_scad_file','openscad_supports_manifold_backend'
})


class NullExportUI:
    """Headless fallback dla testów i środowisk bez Tk."""
    def __getattr__(self, name: str):
        if name == 'askopenfilename':
            return lambda *a, **k: ''
        if name.startswith('ask'):
            return lambda *a, **k: False
        return lambda *a, **k: None


@dataclass
class ExportExecutionContext:
    host: Any
    ui: Any = field(default_factory=NullExportUI)
    fs: ExportFileSystemPort = field(default_factory=ExportFileSystemPort)
    local_state: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_host(cls, host: Any, *, ui: Any = None, fs: ExportFileSystemPort | None = None):
        return cls(host=host, ui=ui or NullExportUI(), fs=fs or ExportFileSystemPort())

    def get(self, name: str) -> Any:
        if name in self.local_state:
            return self.local_state[name]
        if name not in EXPORT_HOST_DEPENDENCIES:
            raise AttributeError(f'ExportExecutionContext: niedozwolona zależność {name!r}')
        return getattr(self.host, name)

    def set(self, name: str, value: Any) -> None:
        if name not in EXPORT_HOST_DEPENDENCIES:
            # stan prywatny kontrolera pozostaje lokalny w kontekście
            if name.startswith('_'):
                self.local_state[name] = value
                return
            raise AttributeError(f'ExportExecutionContext: niedozwolona mutacja {name!r}')
        if hasattr(self.host, name):
            setattr(self.host, name, value)
        else:
            self.local_state[name] = value


class ExportRuntimeFacade:
    """Fasada zgodności: dostęp wyłącznie przez jawny ExportExecutionContext."""
    def __init__(self, context_or_host: Any, *, ui: Any = None) -> None:
        if isinstance(context_or_host, ExportExecutionContext):
            object.__setattr__(self, 'context', context_or_host)
        else:
            object.__setattr__(self, 'context', ExportExecutionContext.from_host(context_or_host, ui=ui))

    @property
    def fs(self) -> ExportFileSystemPort:
        return object.__getattribute__(self, 'context').fs

    @property
    def ui(self) -> Any:
        return object.__getattribute__(self, 'context').ui

    @property
    def scad_process_runner(self) -> ScadEngineProcessRunner:
        """Wspólny boundary procesu OpenSCAD dla kontrolerów runtime."""
        context = object.__getattribute__(self, 'context')
        runner = context.local_state.get('_scad_process_runner')
        if runner is None:
            runner = ScadEngineProcessRunner()
            context.local_state['_scad_process_runner'] = runner
        return runner

    def __getattr__(self, name: str) -> Any:
        return object.__getattribute__(self, 'context').get(name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in {'context'}:
            object.__setattr__(self, name, value)
            return
        object.__getattribute__(self, 'context').set(name, value)
