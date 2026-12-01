"""FIX278W1630 — centralny rejestr i jawne kontrakty kontrolerów runtime."""

from caselab_runtime.controller_contracts import (
    format_contract_failures,
    get_controller_contract,
    validate_all_controller_contracts,
    validate_controller_contract,
)


class _TkControllerParentProxy:
    """Udostępnia kontroler runtime jako poprawnego rodzica dialogów Tkinter.

    Historyczne kontrolery wywołują ``tk.Toplevel(self)``, ``win.transient(self)``
    i ``messagebox(..., parent=self)``. Kontroler nie jest widżetem Tk, dlatego
    Tcl otrzymywał jego reprezentację obiektową zamiast ścieżki głównego okna.
    Proxy przekazuje wymagane właściwości oraz reprezentację tekstową do
    rzeczywistej instancji CaseLabApp.
    """

    def _runtime_host(self):
        context = getattr(self, "context", None)
        if context is not None and hasattr(context, "host"):
            return context.host
        return getattr(self, "app")

    @property
    def tk(self):
        return self._runtime_host().tk

    @property
    def _w(self):
        return self._runtime_host()._w

    @property
    def master(self):
        # Dla potrzeb Tk kontroler jest syntetycznym dzieckiem głównego okna.
        # Dzięki temu Misc._root() przechodzi controller -> CaseLabApp -> None
        # zamiast próbować rozwiązywać ``master`` przez allowlistę runtime.
        return self._runtime_host()

    @property
    def children(self):
        # Tkinter traktuje ``parent`` jak pełny obiekt Misc/Widget. Samo tk/_w
        # nie wystarcza: Toplevel korzysta również z children/_last_child_ids.
        return self._runtime_host().children

    @property
    def _last_child_ids(self):
        return self._runtime_host()._last_child_ids

    def _options(self, cnf, kw=None):
        # messagebox/simpledialog/commondialog wywołują master._options(...).
        # Delegujemy wyłącznie wymagany fragment protokołu Tk do prawdziwego
        # CaseLabApp, nie otwierając ogólnego __getattr__ i nie obchodząc
        # allowlist zależności kontrolerów runtime.
        return self._runtime_host()._options(cnf, kw)

    def _register(self, func, subst=None, needcleanup=1):
        # Potrzebne, gdy _options napotka callback przekazany w opcjach Tk.
        return self._runtime_host()._register(func, subst, needcleanup)

    def _root(self):
        return self._runtime_host()._root()

    def __setattr__(self, name, value):
        # BaseWidget._setup może aktualizować licznik nazw dzieci na obiekcie
        # przekazanym jako master. Ten jeden stan należy do hosta Tk, nie do
        # ExportExecutionContext ani innego kontrolera runtime.
        if name == "_last_child_ids":
            setattr(self._runtime_host(), name, value)
            return
        super().__setattr__(name, value)

    def __str__(self):
        return str(self._runtime_host())


class RuntimeControllerRegistryMixin:
    """Leniwe tworzenie i dostęp do wszystkich kontrolerów CaseLabApp."""

    _tk_parent_safe_controller_classes = {}

    @classmethod
    def _tk_parent_safe_controller_class(cls, controller_class):
        """Zwraca buforowaną podklasę kontrolera działającą jako rodzic Tk."""
        safe_class = cls._tk_parent_safe_controller_classes.get(controller_class)
        if safe_class is None:
            safe_class = type(
                f"{controller_class.__name__}TkParentSafe",
                (_TkControllerParentProxy, controller_class),
                {"__module__": controller_class.__module__},
            )
            cls._tk_parent_safe_controller_classes[controller_class] = safe_class
        return safe_class

    def _get_runtime_controller(self, attr_name, module_name, class_name):
        """Centralny, walidowany rejestr leniwie tworzonych kontrolerów runtime."""
        controller = getattr(self, attr_name, None)
        if controller is None:
            # Kontrakt metod można sprawdzić jeszcze przed zbudowaniem pełnego UI.
            # Atrybuty widżetów są walidowane po zakończeniu bootstrapu.
            contract = get_controller_contract(class_name)
            if contract is not None:
                result = validate_controller_contract(
                    self, contract, include_attributes=False
                )
                if not result.ok:
                    raise RuntimeError(
                        "Niespełniony kontrakt kontrolera przed inicjalizacją:\n"
                        + format_contract_failures([result])
                    )

            module = __import__(module_name, fromlist=[class_name])
            controller_class = getattr(module, class_name)
            controller_class = self._tk_parent_safe_controller_class(controller_class)
            if class_name in {"ExportExecutionController", "OpenScadRuntimeController", "PrintPackageController"}:
                from caselab_runtime.export_context import ExportExecutionContext
                from caselab_ui.export_ui_bridge import TkExportUIBridge
                context = getattr(self, "export_execution_context", None)
                if context is None:
                    context = ExportExecutionContext.from_host(self, ui=TkExportUIBridge())
                    self.export_execution_context = context
                controller = controller_class(context)
            else:
                controller = controller_class(self)
            setattr(self, attr_name, controller)
        return controller

    def validate_runtime_controller_contracts(self, *, strict=False):
        """Waliduje jawne zależności kluczowych kontrolerów.

        Zwraca raport słownikowy. W trybie ``strict`` brak dowolnej wymaganej
        metody lub właściwości przerywa działanie czytelnym ``RuntimeError``.
        """
        results = validate_all_controller_contracts(
            self, include_attributes=True
        )
        report = {item.controller_class: item.as_dict() for item in results}
        self.runtime_controller_contract_report = report
        failures = [item for item in results if not item.ok]
        if strict and failures:
            raise RuntimeError(
                "Niespełnione kontrakty kontrolerów runtime:\n"
                + format_contract_failures(failures)
            )
        return report


    def _get_openscad_runtime(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_openscad_runtime_controller', 'caselab_runtime.openscad_runtime', 'OpenScadRuntimeController')


    def _get_app_bootstrap_workspace_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_app_bootstrap_workspace_controller', 'caselab_runtime.app_bootstrap_workspace', 'AppBootstrapWorkspaceController')


    def _get_app_workflow_actions_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_app_workflow_actions_controller', 'caselab_runtime.app_workflow_actions', 'AppWorkflowActionsController')


    def _get_workspace_lifecycle_shortcuts_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_workspace_lifecycle_shortcuts_controller', 'caselab_runtime.workspace_lifecycle_shortcuts', 'WorkspaceLifecycleShortcutsController')


    def _get_app_config_workspace_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_app_config_workspace_controller', 'caselab_runtime.app_config_workspace', 'AppConfigWorkspaceController')


    def _get_preview_state_refresh_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_preview_state_refresh_controller', 'caselab_runtime.preview_state_refresh', 'PreviewStateRefreshController')


    def _get_app_ui_infrastructure_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_app_ui_infrastructure_controller', 'caselab_runtime.app_ui_infrastructure', 'AppUiInfrastructureController')


    def _get_parameter_edit_history_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_parameter_edit_history_controller', 'caselab_runtime.parameter_edit_history', 'ParameterEditHistoryController')


    def _get_case_design_assistant_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_case_design_assistant_controller', 'caselab_runtime.case_design_assistant', 'CaseDesignAssistantController')


    def _get_project_center_constraints_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_center_constraints_controller', 'caselab_runtime.project_center_constraints', 'ProjectCenterConstraintsController')


    def _get_project_reports_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_reports_diagnostics_controller', 'caselab_runtime.project_reports', 'ProjectReportsDiagnosticsController')


    def _get_smart_tooltips_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_smart_tooltips_controller', 'caselab_runtime.smart_tooltips', 'SmartTooltipsController')


    def _get_preview_interaction_core_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_preview_interaction_core_controller', 'caselab_runtime.preview_interaction_core', 'PreviewInteractionCoreController')


    def _get_preview_tools_overlays_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_preview_tools_overlays_controller', 'caselab_runtime.preview_tools_overlays', 'PreviewToolsOverlaysController')


    def _get_preview_interaction_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_preview_interaction_controller', 'caselab_ui.preview.interaction_controller', 'PreviewInteractionController')


    def _get_preview_selection_edit_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_preview_selection_edit_controller', 'caselab_runtime.preview_selection_edit', 'PreviewSelectionEditController')


    def _get_preview_navigation_camera_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_preview_navigation_camera_controller', 'caselab_runtime.preview_navigation_camera', 'PreviewNavigationCameraController')


    def _get_shell_dimensions_sync_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_shell_dimensions_sync_controller', 'caselab_runtime.shell_dimensions_sync', 'ShellDimensionsSyncController')


    def _get_project_recovery_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_recovery_controller', 'caselab_runtime.project_recovery', 'ProjectRecoveryController')


    def _get_display_mount_divider_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_display_mount_divider_controller', 'caselab_runtime.display_mount_divider', 'DisplayMountDividerController')


    def _get_surface_elements_editor_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_surface_elements_editor_controller', 'caselab_runtime.surface_elements_editor', 'SurfaceElementsEditorController')


    def _get_project_audit_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_audit_controller', 'caselab_runtime.project_audit', 'ProjectAuditController')


    def _get_panel_design_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_panel_design_controller', 'caselab_runtime.panel_design', 'PanelDesignController')


    def _get_project_preflight_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_preflight_controller', 'caselab_runtime.project_preflight', 'ProjectPreflightController')


    def _get_calibration_control_center_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_calibration_control_center_controller', 'caselab_runtime.calibration_control_center', 'CalibrationControlCenterController')


    def _get_export_workspace_readiness_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_export_workspace_readiness_controller', 'caselab_runtime.export_workspace_readiness', 'ExportWorkspaceReadinessController')


    def _get_context_help_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_context_help_controller', 'caselab_runtime.context_help', 'ContextHelpController')


    def _get_selected_element_inspector_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_selected_element_inspector_controller', 'caselab_runtime.selected_element_inspector', 'SelectedElementInspectorController')


    def _get_project_parameters_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_parameters_controller', 'caselab_runtime.project_parameters', 'ProjectParametersController')


    def _get_export_execution_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_export_execution_controller', 'caselab_runtime.export_execution', 'ExportExecutionController')


    def _get_validation_tests_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_validation_tests_controller', 'caselab_runtime.validation_tests', 'ValidationTestsController')


    def _get_project_release_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_release_controller', 'caselab_runtime.project_releases', 'ProjectReleaseController')


    def _get_print_planning_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_print_planning_controller', 'caselab_runtime.print_planning', 'PrintPlanningController')


    def _get_png_gallery_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_png_gallery_controller', 'caselab_runtime.png_gallery', 'PngGalleryController')


    def _get_print_package_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_print_package_controller', 'caselab_runtime.print_package', 'PrintPackageController')


    def _get_app_status_search_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_app_status_search_controller', 'caselab_runtime.app_status_search', 'AppStatusSearchController')


    def _get_project_templates_history_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_templates_history_controller', 'caselab_runtime.project_templates_history', 'ProjectTemplatesHistoryController')


    def _get_project_configurations_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_configurations_controller', 'caselab_runtime.project_configurations', 'ProjectConfigurationsController')


    def _get_project_persistence_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_project_persistence_controller', 'caselab_runtime.project_persistence', 'ProjectPersistenceController')


    def _get_technical_documentation_controller(self):
        """Zwraca jedną, leniwie tworzoną instancję kontrolera."""
        return self._get_runtime_controller('_technical_documentation_controller', 'caselab_runtime.technical_documentation', 'TechnicalDocumentationController')

