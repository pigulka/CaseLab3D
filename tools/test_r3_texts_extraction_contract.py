"""R3.6 Safety-Net: wydzielenie generatora tekstów OpenSCAD."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_geometry import scad_generation

EXPECTED_TEXTS_SHA256 = "dbb9ac5b1e7b6fbbe9882074a744084f2a4a8ef90db0297b02afc39e60e024f1"


def _hash_mapping(value: dict[str, str]) -> str:
    payload = "\n@@\n".join(f"{key}={value[key]}" for key in sorted(value))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class TextsExtractionContractTests(unittest.TestCase):
    def _load_scad_texts(self):
        self.assertIsNotNone(
            importlib.util.find_spec("caselab_geometry.scad_texts"),
            "R3.6 wymaga wydzielonego modułu caselab_geometry.scad_texts",
        )
        return importlib.import_module("caselab_geometry.scad_texts")

    def test_scad_generation_reexports_text_functions(self) -> None:
        scad_texts = self._load_scad_texts()
        self.assertIs(scad_generation.texts_to_scad, scad_texts.texts_to_scad)
        self.assertIs(scad_generation.scad_escape_text, scad_texts.scad_escape_text)

    def test_representative_text_output_remains_bit_identical(self) -> None:
        scad_texts = self._load_scad_texts()
        text_items = [
            {
                "enabled": True,
                "text": 'R3 "TEST" \\ PATH',
                "wall": "lid",
                "mode": "raised",
                "x": 2.0,
                "y": -1.0,
                "size": 5.0,
                "depth": 0.8,
                "rotate": 15.0,
                "font": "Liberation Sans",
                "align": "center",
            },
            {
                "enabled": True,
                "text": "FRONT",
                "wall": "front",
                "mode": "cut",
                "x": 1.5,
                "z": 12.0,
                "size": 4.0,
                "depth": 0.6,
                "rotate": 0.0,
                "font": "Liberation Sans",
                "align": "left",
            },
            {
                "enabled": True,
                "text": "BOTTOM",
                "wall": "bottom",
                "mode": "raised",
                "x": -2.0,
                "y": 3.0,
                "size": 3.5,
                "depth": 0.5,
                "rotate": -10.0,
                "font": "Liberation Sans",
                "align": "right",
            },
            {
                "enabled": True,
                "text": "PANEL",
                "wall": "panel_front",
                "mode": "recess",
                "x": 5.0,
                "z": 18.0,
                "size": 4.5,
                "depth": 0.7,
                "rotate": 2.0,
                "font": "Liberation Sans",
                "align": "center",
            },
        ]
        params = {
            "front_panel_mount": "osobny",
            "front_panel_x": 1.0,
            "front_panel_z": 10.0,
        }
        result = scad_texts.texts_to_scad(text_items, params)
        self.assertEqual(_hash_mapping(result), EXPECTED_TEXTS_SHA256)
        self.assertEqual(
            scad_texts.scad_escape_text('R3 "TEST" \\ PATH'),
            'R3 \\"TEST\\" \\\\ PATH',
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
