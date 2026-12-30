"""R3.3 — kontrakt wejściowy domeny geometrii CaseLab.

Test naprowadzający dla deterministycznego snapshotu parametrów, walidacji
wymiarowej i bitowej niezmienności kanonicznych profili SCAD.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_geometry.scad_context import GeometryContext
from caselab_geometry.scad_generation import generate_rectangular_scad, generate_round_scad


EXPECTED_CANONICAL_SCAD_SHA256 = {
    "01_esp32_usb_panel_start.caselab.json": "ebd259912db0b870c48814f3e6510c7f9cf80be819054ae3b2cc706eaffbb77e",
    "02_modul_zasilania_18650.caselab.json": "cdbb39e2a87c3d876884e89772ddef86bf359bf5a8d6ba855d1dbc7d199eba16",
    "03_panel_wsuwany_od_gory_demo.caselab.json": "65fee51979dd525e037af2cb3c8232912b1bc2ef4a8a8b92bb0d22fe5fb860f9",
    "04_pokrywka_z_wyswietlaczem_oled.caselab.json": "69daa9228d76cc2c5a0b3babecaab11fcd5d113e64c2babd92b0e9fde6544369",
    "05_mala_obudowa_czujnika.caselab.json": "8e6b819f97e212931143311b4f138c2424dd337ab9941ceae67b3da3ed008a10",
    "06_pudelko_serwisowe_z_przegrodami.caselab.json": "316943f483d36c16a23f1ac9b16cf04c9b204b9ee44ca79abf6b7e3562cf0c38",
    "07_okragle_pudelko_60mm.caselab.json": "4d549982eed181a10bf0527131cbd138ccc3ff9664970bba732510249cb089b0",
    "08_okragly_organizer_90mm.caselab.json": "f9f42d7aeea5a301fbacd8b62f2a05ff9bd9b2bd5a132db5966821ac8889d172",
    "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json": "30156b8de25299b31e1bec6207fc12f345091e9fa0184f7243e0a1c24ed2d60a",
    "TEST3_Z160": "5b408012f7717449eb76afbd8fb1698a14db09a6659dc48272b2247957d30bca",
}


def _context() -> GeometryContext:
    return GeometryContext(
        resource_path=lambda *parts: PROJECT_ROOT.joinpath(*parts),
        prepare_reference_for_params=lambda _params, _path: None,
        usb_pocket_fallback_required=lambda _params: False,
        approved_half_upper_available=lambda _params: False,
        approved_reference_center_x=0.0,
        approved_reference_center_y=0.0,
    )


class R33GeometryInterfaceContractTests(unittest.TestCase):
    def _prepare(self, params, *, shape="rectangular"):
        from caselab_geometry.parameter_contract import prepare_geometry_params
        return prepare_geometry_params(params, shape=shape)

    def test_parameter_snapshot_is_deep_and_caller_mutation_cannot_leak(self) -> None:
        source = {
            "case_w": 80, "case_l": 120, "case_h": 35,
            "holes": [{"name": "A", "w": 5.0}],
            "texts": [{"text": "X", "meta": {"locked": False}}],
        }
        snapshot = self._prepare(source)
        source["case_w"] = 999
        source["holes"][0]["w"] = 999
        source["texts"][0]["meta"]["locked"] = True
        source["holes"].append({"name": "B"})

        self.assertEqual(snapshot["case_w"], 80)
        self.assertEqual(snapshot["holes"], [{"name": "A", "w": 5.0}])
        self.assertFalse(snapshot["texts"][0]["meta"]["locked"])

    def test_boundary_defaults_are_deterministic_and_do_not_mutate_input(self) -> None:
        source = {"case_w": 90, "case_l": 130, "case_h": 40}
        before = copy.deepcopy(source)
        a = self._prepare(source)
        b = self._prepare(source)

        self.assertEqual(source, before)
        self.assertEqual(a, b)
        self.assertEqual(a["wall_front"], 2.4)
        self.assertEqual(a["wall_back"], 2.4)
        self.assertEqual(a["wall_left"], 2.4)
        self.assertEqual(a["wall_right"], 2.4)
        self.assertEqual(a["bottom"], 2.4)
        self.assertEqual(a["lid_th"], 2.4)
        self.assertEqual(a["corner_r"], 5.0)
        self.assertEqual(a["pcb_board_w"], 50.0)
        self.assertEqual(a["pcb_board_l"], 80.0)
        self.assertEqual(a["fn"], 64)

    def test_dimension_boundary_rejects_invalid_case_walls_pcb_and_corner_radius(self) -> None:
        valid = {
            "case_w": 80, "case_l": 120, "case_h": 35,
            "wall_front": 2.4, "wall_back": 2.4,
            "wall_left": 2.4, "wall_right": 2.4,
            "bottom": 2.4, "lid_th": 2.4, "corner_r": 5,
            "pcb_board_enabled": True, "pcb_board_w": 50, "pcb_board_l": 80,
        }
        bad_variants = [
            {"case_w": 0},
            {"case_h": float("nan")},
            {"wall_left": 40, "wall_right": 40},
            {"wall_front": 60, "wall_back": 60},
            {"bottom": 35},
            {"corner_r": -0.01},
            {"corner_r": 41},
            {"pcb_board_w": 0},
            {"pcb_board_l": -1},
        ]
        for patch in bad_variants:
            candidate = dict(valid)
            candidate.update(patch)
            with self.subTest(patch=patch):
                with self.assertRaises(ValueError):
                    self._prepare(candidate)

    def test_generators_are_wired_through_public_parameter_boundary(self) -> None:
        source = (PROJECT_ROOT / "caselab_geometry" / "scad_generation.py").read_text(encoding="utf-8")
        self.assertIn("prepare_geometry_params(params, shape=\"round\")", source)
        self.assertIn("prepare_geometry_params(params, shape=\"rectangular\")", source)

    def test_canonical_z160_caselab_profiles_remain_bit_identical(self) -> None:
        base_path = PROJECT_ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json"
        base = json.loads(base_path.read_text(encoding="utf-8"))
        ctx = _context()
        observed = {}

        for path in sorted((PROJECT_ROOT / "templates").glob("*.caselab.json")):
            template = json.loads(path.read_text(encoding="utf-8"))
            params = dict(base)
            params.update(template)
            if template.get("round_d") is not None or "okrąg" in str(template.get("case_shape", "")).lower():
                scad = generate_round_scad(params, "assembly")
            else:
                scad = generate_rectangular_scad(params, "assembly", context=ctx)
            observed[path.name] = hashlib.sha256(scad.encode("utf-8")).hexdigest()

        base_scad = generate_rectangular_scad(base, "assembly", context=ctx)
        observed[base_path.name] = hashlib.sha256(base_scad.encode("utf-8")).hexdigest()

        # Repozytorium: stały fixture zamiast kopii z projekty/backups (dane użytkownika).
        test3_path = PROJECT_ROOT / "verification" / "R3_3_TEST3_Z160_FIXTURE.caselab.json"
        test3 = json.loads(test3_path.read_text(encoding="utf-8"))
        test3_scad = generate_rectangular_scad(test3, "assembly", context=ctx)
        observed["TEST3_Z160"] = hashlib.sha256(test3_scad.encode("utf-8")).hexdigest()

        self.assertEqual(observed, EXPECTED_CANONICAL_SCAD_SHA256)


if __name__ == "__main__":
    unittest.main()
