"""Silnik SCAD bez Tkinter (R9.13: CaseLab online w przeglądarce).

Ten sam łańcuch co ``caselab_app.foundation.generate_scad`` w aplikacji desktop:
ScadService + generatory z ``caselab_geometry`` + GeometryContext zbudowany z
funkcji ``caselab_core.reference_lid_compat``. Różnica: moduł nie importuje
warstwy UI, więc działa w Pyodide (przeglądarka) i w środowiskach bez Tk.
Zgodność bajt w bajt pilnuje tools/test_r9_13_headless_scad_engine.py.
"""
from __future__ import annotations

from caselab_core.reference_lid_compat import (
    TEST3_APPROVED_REFERENCE_CENTER_X,
    TEST3_APPROVED_REFERENCE_CENTER_Y,
    approved_test3_half_upper_reference_available,
    prepare_z46_reference_for_params,
    procedural_usb_pocket_fallback_required,
)
from caselab_core.resource_paths import bundled_resource_path
from caselab_core.scad_service import ScadGenerationContext, ScadService
from caselab_geometry import scad_generation as _scad_generation
from caselab_geometry.scad_context import GeometryContext


def build_scad_generation_context() -> GeometryContext:
    return GeometryContext(
        resource_path=bundled_resource_path,
        prepare_reference_for_params=prepare_z46_reference_for_params,
        usb_pocket_fallback_required=procedural_usb_pocket_fallback_required,
        approved_half_upper_available=approved_test3_half_upper_reference_available,
        approved_reference_center_x=TEST3_APPROVED_REFERENCE_CENTER_X,
        approved_reference_center_y=TEST3_APPROVED_REFERENCE_CENTER_Y,
    )


def generate_round_scad(params, export_mode="assembly"):
    return _scad_generation.generate_round_scad(params, export_mode)


def generate_rectangular_scad(params, export_mode="assembly"):
    return _scad_generation.generate_rectangular_scad(
        params, export_mode, context=build_scad_generation_context()
    )


_SERVICE = ScadService(
    rectangular_generator=generate_rectangular_scad,
    round_generator=generate_round_scad,
)


def generate_scad(params, export_mode="assembly"):
    """Odpowiednik ``caselab_app.foundation.generate_scad`` bez zależności od Tk."""
    return _SERVICE.generate(ScadGenerationContext.from_params(params, export_mode))
