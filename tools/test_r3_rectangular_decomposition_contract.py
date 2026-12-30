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
    "assembly": "30156b8de25299b31e1bec6207fc12f345091e9fa0184f7243e0a1c24ed2d60a",
    "body": "bdce13f79d919a89069ec1060c0daf718078381f27a04e191a040df3ac5aff3f",
    "lid": "0a00e8b484169fefa0c529cba1c54754ae0f21ad21b3c3fef1760ff634b2bd96",
    "half_upper": "b46168d021d10e9c473c66e72cc000218aafecbe518766ba73341ce8e346ff05",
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
