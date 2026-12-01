"""R3.1 Safety-Net: kontrakt generatora geometrii OpenSCAD.

Ten test zamraża zachowanie istniejącego modułu:

    caselab_geometry/scad_generation.py

bez jakichkolwiek zmian w kodzie produkcyjnym.

Zakres kontraktu:
- deterministyczność generate_rectangular_scad(),
- podstawowe bloki strukturalne generowanego SCAD,
- deterministyczność i routing holes_to_scad(),
- deterministyczność i routing texts_to_scad(),
- poprawne escape tekstu OpenSCAD,
- brak wycieku stanu pomiędzy kolejnymi wywołaniami generatora.

Od R3.4 generator otrzymuje jawny ``ScadGenerationContext`` z warstwy aplikacji;
test nie mutuje globalnego namespace'u modułu geometrii.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_app import foundation
from caselab_geometry import scad_generation


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _deepcopy(value: Any) -> Any:
    return copy.deepcopy(value)


class ScadGenerationContractTests(unittest.TestCase):
    """R3.1 — Safety-Net generatora OpenSCAD."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._context = foundation.build_scad_generation_context()

        fixture_path = (
            PROJECT_ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json"
        )
        if not fixture_path.is_file():
            raise AssertionError(
                f"Brak bazowego projektu testowego: {fixture_path}"
            )

        cls._fixture = json.loads(
            fixture_path.read_text(encoding="utf-8")
        )

    @classmethod
    def _clean_rectangular_project(cls) -> dict[str, Any]:
        """Buduje kontrolowany, prosty projekt prostokątny.

        Bazujemy na istniejącym przykładzie projektu, aby zachować komplet
        historycznych parametrów wymaganych przez duży legacy generator.
        Wszystkie flagi bool są najpierw wyłączane, a następnie ustawiamy
        jawnie parametry istotne dla tego Safety-Netu.
        """
        project = _deepcopy(cls._fixture)

        for key, value in list(project.items()):
            if isinstance(value, bool):
                project[key] = False

        project.update(
            {
                "case_w": 74.0,
                "case_l": 92.4,
                "case_h": 42.0,
                "wall": 2.0,
                "wall_front": 2.0,
                "wall_back": 2.0,
                "wall_left": 2.0,
                "wall_right": 2.0,
                "bottom": 2.0,
                "lid_th": 2.0,
                "fn": 20,
                "shell_construction_mode": "klasyczna BODY + LID",
                "shell_two_halves": False,
                "tilting_display_enabled": False,
                "lid_mode": "plain",
                "holes": [],
                "hole_items": [],
                "texts": [],
                "text_items": [],
                "_web_displays": [],
            }
        )

        return project

    def test_generate_rectangular_scad_is_deterministic_and_has_core_structure(
        self,
    ) -> None:
        """Te same wejścia dają identyczny SCAD i identyczny SHA256."""
        project = self._clean_rectangular_project()
        original_project = _deepcopy(project)

        first = scad_generation.generate_rectangular_scad(
            _deepcopy(project),
            "assembly",
            context=self._context,
        )
        second = scad_generation.generate_rectangular_scad(
            _deepcopy(project),
            "assembly",
            context=self._context,
        )

        self.assertIsInstance(first, str)
        self.assertGreater(
            len(first),
            100_000,
            "Bazowy generator prostokątny powinien zwrócić pełny SCAD.",
        )

        self.assertEqual(first, second)
        self.assertEqual(
            _sha256_text(first),
            _sha256_text(second),
        )

        # Generator nie może modyfikować danych wejściowych testu.
        self.assertEqual(project, original_project)

        # Stabilne bloki strukturalne zamiast pełnego golden textu.
        required_blocks = (
            'export_mode = "assembly"',
            "module body",
            "module lid",
            "difference()",
            "body();",
            "lid();",
        )
        for block in required_blocks:
            with self.subTest(block=block):
                self.assertIn(block, first)

        # Parametry wejściowe muszą faktycznie trafić do wygenerowanego SCAD.
        self.assertIn("case_w = 74.0", first)
        self.assertIn("case_l = 92.4", first)
        self.assertIn("case_h = 42.0", first)

    def test_holes_to_scad_is_deterministic_and_routes_front_cut(
        self,
    ) -> None:
        """Otwór FRONT/CUT trafia do body_holes_scad w stabilnej postaci."""
        params = self._clean_rectangular_project()
        hole = {
            "id": "r3-hole-1",
            "enabled": True,
            "wall": "front",
            "x": 1.5,
            "z": 12.0,
            "w": 8.0,
            "h": 5.0,
            "type": "rect",
            "radius": 1.0,
            "feature_mode": "cut",
            "feature_depth": 1.0,
        }
        holes = [hole]

        original_holes = _deepcopy(holes)
        original_params = _deepcopy(params)

        first = scad_generation.holes_to_scad(
            _deepcopy(holes),
            _deepcopy(params),
        )
        second = scad_generation.holes_to_scad(
            _deepcopy(holes),
            _deepcopy(params),
        )

        self.assertEqual(first, second)
        self.assertEqual(holes, original_holes)
        self.assertEqual(params, original_params)

        expected_keys = {
            "body_holes_scad",
            "body_final_cuts_scad",
            "lid_holes_scad",
            "body_raised_scad",
            "lid_raised_scad",
            "front_panel_holes_scad",
            "back_panel_holes_scad",
            "panel_seam_hole_cuts_scad",
            "integrated_panel_final_cuts_scad",
            "front_panel_raised_scad",
            "back_panel_raised_scad",
        }
        self.assertEqual(set(first), expected_keys)

        body_scad = first["body_holes_scad"]
        self.assertIn("// element / otwór", body_scad)
        self.assertIn(
            'shaped_hole_front_back(1.5, 12.0, 8.0, 5.0, '
            '"rect", 1.0, false);',
            body_scad,
        )

        # FRONT cut nie powinien przypadkowo trafić do LID/raised.
        self.assertIn("brak", first["lid_holes_scad"])
        self.assertIn("brak", first["body_raised_scad"])
        self.assertIn("brak", first["lid_raised_scad"])

    def test_text_generation_and_escape_are_deterministic(
        self,
    ) -> None:
        """Tekst LID/raised zachowuje routing, parametry i escaping."""
        params = self._clean_rectangular_project()
        text_items = [
            {
                "id": "r3-text-1",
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
            }
        ]

        original_items = _deepcopy(text_items)

        first = scad_generation.texts_to_scad(
            _deepcopy(text_items),
            _deepcopy(params),
        )
        second = scad_generation.texts_to_scad(
            _deepcopy(text_items),
            _deepcopy(params),
        )

        self.assertEqual(first, second)
        self.assertEqual(text_items, original_items)

        escaped = scad_generation.scad_escape_text(
            'R3 "TEST" \\ PATH'
        )
        self.assertEqual(
            escaped,
            'R3 \\"TEST\\" \\\\ PATH',
        )

        lid_scad = first["lid_text_raised_scad"]
        self.assertIn('// tekst: R3 \\"TEST\\" \\\\ PATH / raised', lid_scad)
        self.assertIn(
            'text_raised_lid("R3 \\"TEST\\" \\\\ PATH", '
            '2.0, -1.0, 5.0, 0.8, 15.0, '
            '"Liberation Sans", "center");',
            lid_scad,
        )

        self.assertIn("brak", first["body_text_cut_scad"])
        self.assertIn("brak", first["body_text_raised_scad"])
        self.assertIn("brak", first["lid_text_cut_scad"])

    def test_repeated_generation_does_not_leak_geometry_state(
        self,
    ) -> None:
        """Wywołanie generatora z dodatkami nie zmienia kolejnego czystego wyniku."""
        clean_project = self._clean_rectangular_project()

        baseline_before = scad_generation.generate_rectangular_scad(
            _deepcopy(clean_project),
            "assembly",
            context=self._context,
        )
        baseline_hash_before = _sha256_text(baseline_before)

        decorated = _deepcopy(clean_project)
        decorated["holes"] = [
            {
                "id": "r3-state-hole",
                "enabled": True,
                "wall": "front",
                "x": 0.0,
                "z": 20.0,
                "w": 12.0,
                "h": 7.0,
                "type": "rect",
                "radius": 0.5,
                "feature_mode": "cut",
                "feature_depth": 1.0,
            }
        ]
        decorated["hole_items"] = _deepcopy(decorated["holes"])
        decorated["texts"] = [
            {
                "id": "r3-state-text",
                "enabled": True,
                "text": "STATE-CHECK",
                "wall": "lid",
                "mode": "raised",
                "x": 0.0,
                "y": 0.0,
                "size": 4.0,
                "depth": 0.6,
                "rotate": 0.0,
            }
        ]
        decorated["text_items"] = _deepcopy(decorated["texts"])

        decorated_scad = scad_generation.generate_rectangular_scad(
            _deepcopy(decorated),
            "assembly",
            context=self._context,
        )

        # Upewniamy się, że środkowe wywołanie naprawdę było inne.
        self.assertNotEqual(
            _sha256_text(decorated_scad),
            baseline_hash_before,
        )
        self.assertIn("STATE-CHECK", decorated_scad)

        baseline_after = scad_generation.generate_rectangular_scad(
            _deepcopy(clean_project),
            "assembly",
            context=self._context,
        )
        baseline_hash_after = _sha256_text(baseline_after)

        self.assertEqual(
            baseline_hash_before,
            baseline_hash_after,
            "Generator nie może przenosić geometrii/stanu z poprzedniego "
            "wywołania do kolejnej generacji.",
        )
        self.assertEqual(baseline_before, baseline_after)
        self.assertNotIn("STATE-CHECK", baseline_after)


if __name__ == "__main__":
    unittest.main(verbosity=2)
