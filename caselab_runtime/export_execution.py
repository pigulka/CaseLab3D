# -*- coding: utf-8 -*-
"""FIX278W1670 — modułowa fasada wykonania eksportu SCAD/STL/PNG."""
from __future__ import annotations

from .export_execution_parts.base import ExportExecutionBase
from .export_execution_parts.stl_selection import StlSelectionMixin
from .export_execution_parts.scad_openscad import ScadOpenScadMixin
from .export_execution_parts.export_presets import ExportPresetsMixin
from .export_execution_parts.process_validation import ProcessValidationMixin
from .export_execution_parts.png_generation import PngGenerationMixin


class ExportExecutionController(
    StlSelectionMixin,
    ScadOpenScadMixin,
    ExportPresetsMixin,
    ProcessValidationMixin,
    PngGenerationMixin,
    ExportExecutionBase,
):
    """Zgodna fasada publicznego API eksportu po podziale W1660."""

    @staticmethod
    def _export_module_namespaces():
        from .export_execution_parts import (
            stl_selection, scad_openscad, export_presets,
            process_validation, png_generation,
        )
        return [
            stl_selection.__dict__, scad_openscad.__dict__,
            export_presets.__dict__, process_validation.__dict__,
            png_generation.__dict__,
        ]
