# -*- coding: utf-8 -*-
"""FIX278W1680 — fasada modułowej walidacji i testów projektu."""
from __future__ import annotations
import importlib

from caselab_runtime.validation_parts.base import ValidationBaseMixin
from caselab_runtime.validation_parts.geometry_diagnostics import GeometryDiagnosticsMixin
from caselab_runtime.validation_parts.assembly_guide import AssemblyGuideMixin
from caselab_runtime.validation_parts.digital_twin import DigitalTwinMixin
from caselab_runtime.validation_parts.assembly_validation import AssemblyValidationMixin
from caselab_runtime.validation_parts.project_test import ProjectTestMixin

_PART_MODULES = (
    "caselab_runtime.validation_parts.base",
    "caselab_runtime.validation_parts.geometry_diagnostics",
    "caselab_runtime.validation_parts.assembly_guide",
    "caselab_runtime.validation_parts.digital_twin",
    "caselab_runtime.validation_parts.assembly_validation",
    "caselab_runtime.validation_parts.project_test",
)

class ValidationTestsController(
    ValidationBaseMixin,
    GeometryDiagnosticsMixin,
    AssemblyGuideMixin,
    DigitalTwinMixin,
    AssemblyValidationMixin,
    ProjectTestMixin,
):
    """Fasada zachowująca kompletne publiczne API kontrolera walidacji."""

    def __init__(self, app):
        ValidationBaseMixin.__init__(self, app)
        main_module = importlib.import_module(app.__class__.__module__)
        namespace = {name: value for name, value in vars(main_module).items() if not name.startswith("__")}
        for module_name in _PART_MODULES:
            module = importlib.import_module(module_name)
            for name, value in namespace.items():
                if name not in module.__dict__:
                    module.__dict__[name] = value
