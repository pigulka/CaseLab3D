"""R3.7 Safety-Net: dekompozycja generate_rectangular_scad bez zmiany SCAD."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_app import foundation
from caselab_geometry import scad_generation

EXPECTED_SHA256 = {
    "assembly": "998c1633073593c2ea98366b43dc73266148d08d23cbf06fa518fefb99d2a0fd",
    "body": "ba92fadc6f18d109b477c570f59b7a3c753d125365317b9e9f725c055b6966f1",
    "lid": "8f81feb63675ba270f3c851313a565853a4439f9f66be184b22bc5a661c295e6",
    "half_upper": "0a3f7fcc3af66de2f81bb6f714d18160618888d3947d5e3d9528a52d9b80ddb5",
}

EXPECTED_RENDER_HELPERS = (
    "_render_rectangular_common_scad",
    "_render_rectangular_body_scad",
    "_render_rectangular_lid_scad",
    "_render_rectangular_halves_scad",
    "_render_rectangular_export_scad",
    "_prepare_rectangular_feature_scad",
)


class RectangularScadDecompositionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        fixture_path = PROJECT_ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json"
        cls.fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        cls.context = foundation.build_scad_generation_context()

    def test_renderer_is_split_into_named_geometry_blocks(self) -> None:
        for name in EXPECTED_RENDER_HELPERS:
            with self.subTest(helper=name):
                helper = getattr(scad_generation, name, None)
                self.assertTrue(callable(helper), f"Brak helpera R3.7: {name}")

    def test_reference_project_remains_bit_identical_for_core_export_modes(self) -> None:
        for mode, expected_hash in EXPECTED_SHA256.items():
            with self.subTest(export_mode=mode):
                scad = scad_generation.generate_rectangular_scad(
                    dict(self.fixture),
                    mode,
                    context=self.context,
                )
                digest = hashlib.sha256(scad.encode("utf-8")).hexdigest()
                self.assertEqual(digest, expected_hash)


if __name__ == "__main__":
    unittest.main(verbosity=2)
