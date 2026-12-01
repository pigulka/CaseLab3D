"""R3.2 Safety-Net: jawny kontrakt GeometryContext.

R3.4 usuwa legacy ``configure_namespace(globals())``. Ten test zamraża nową,
jawną granicę zależności generatora SCAD:

- ``GeometryContext`` ma dokładnie wymagane zależności aplikacyjne,
- ``foundation.build_scad_generation_context()`` mapuje je 1:1,
- brak dowolnego wymaganego pola kontekstu jest sygnalizowany czytelnym
  ``TypeError`` już podczas konstrukcji,
- stałe kształtów otworów i helper geometrii okrągłej należą do warstwy
  ``caselab_geometry``, a foundation jedynie je re-eksportuje dla kompatybilności,
- ``scad_generation`` nie udostępnia już mechanizmu mutacji namespace'u.
"""

from __future__ import annotations

from dataclasses import fields
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_app import foundation
from caselab_app import reference_lid_compat
from caselab_app.resource_paths import bundled_resource_path
from caselab_geometry import scad_generation
from caselab_geometry.hole_shapes import (
    ALL_HOLE_SHAPES,
    BASIC_HOLE_SHAPES,
    SPECIAL_HOLE_SHAPES,
)
from caselab_geometry.scad_context import (
    GeometryContext,
    round_post_circle_safe_diameter,
)


EXPECTED_CONTEXT_FIELDS = (
    "resource_path",
    "prepare_reference_for_params",
    "usb_pocket_fallback_required",
    "approved_half_upper_available",
    "approved_reference_center_x",
    "approved_reference_center_y",
)


class GeometryContextContractTests(unittest.TestCase):
    """R3.2 — jawne zależności app -> geometry."""

    def test_context_field_set_is_explicit_and_frozen(self) -> None:
        actual = tuple(field.name for field in fields(GeometryContext))
        self.assertEqual(actual, EXPECTED_CONTEXT_FIELDS)

    def test_foundation_builds_context_with_exact_application_dependencies(self) -> None:
        context = foundation.build_scad_generation_context()

        self.assertIsInstance(context, GeometryContext)
        self.assertIs(context.resource_path, bundled_resource_path)
        self.assertIs(
            context.prepare_reference_for_params,
            reference_lid_compat.prepare_z46_reference_for_params,
        )
        self.assertIs(
            context.usb_pocket_fallback_required,
            reference_lid_compat.procedural_usb_pocket_fallback_required,
        )
        self.assertIs(
            context.approved_half_upper_available,
            reference_lid_compat.approved_test3_half_upper_reference_available,
        )
        self.assertEqual(
            context.approved_reference_center_x,
            reference_lid_compat.TEST3_APPROVED_REFERENCE_CENTER_X,
        )
        self.assertEqual(
            context.approved_reference_center_y,
            reference_lid_compat.TEST3_APPROVED_REFERENCE_CENTER_Y,
        )

    def test_missing_required_context_field_is_reported_by_name(self) -> None:
        context = foundation.build_scad_generation_context()
        complete = {
            field_name: getattr(context, field_name)
            for field_name in EXPECTED_CONTEXT_FIELDS
        }

        for missing in EXPECTED_CONTEXT_FIELDS:
            with self.subTest(field=missing):
                kwargs = dict(complete)
                del kwargs[missing]

                with self.assertRaises(TypeError) as raised:
                    GeometryContext(**kwargs)

                self.assertIn(missing, str(raised.exception))

    def test_geometry_owned_shapes_and_round_helper_are_reexported_by_foundation(self) -> None:
        self.assertEqual(
            tuple(ALL_HOLE_SHAPES),
            tuple(BASIC_HOLE_SHAPES) + tuple(SPECIAL_HOLE_SHAPES),
        )
        self.assertIs(foundation.ALL_HOLE_SHAPES, ALL_HOLE_SHAPES)
        self.assertIs(
            foundation.round_post_circle_safe_diameter,
            round_post_circle_safe_diameter,
        )

        self.assertAlmostEqual(
            round_post_circle_safe_diameter(80.0, 2.4, 7.0, 0.25),
            67.7,
            places=6,
        )

    def test_legacy_namespace_mutator_is_gone(self) -> None:
        self.assertFalse(
            hasattr(scad_generation, "configure_namespace"),
            "R3.4 nie może pozostawić legacy configure_namespace().",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
