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
    "01_esp32_usb_panel_start.caselab.json": "2fb4c3734daaa4fcccc98882d64b4138df943422ff6386af27ac9dd48301c841",
    "02_modul_zasilania_18650.caselab.json": "86b0965681dca1f91bf95adf59116ba573d038efe44fcd61be631cfd5472f013",
    "03_panel_wsuwany_od_gory_demo.caselab.json": "a1c0541aeed64683a527e25b34f25155c87e3d9571da2a8af9f6904516747fc2",
    "04_pokrywka_z_wyswietlaczem_oled.caselab.json": "3aecba7a8441db41de34ea39285d30247c6e9b4b5fd1e3274f6642bb923a978a",
    "05_mala_obudowa_czujnika.caselab.json": "11134ed0b45ceaad9a4c87794252f176ea505f4627c4bb88ef8750ca87e1958a",
    "06_pudelko_serwisowe_z_przegrodami.caselab.json": "4dd8b67bed0b25b5d6ef2d067ed0bd6a1a75d9358afded258317b5209123aac7",
    "07_okragle_pudelko_60mm.caselab.json": "4d4ea216d31f7ac301279bfbb3c72d5c5ec6226fc188fa1907ffc00c5bfc72a6",
    "08_okragly_organizer_90mm.caselab.json": "4163b87e84d1aa6e31da21fb4464b934c11ff851523582816d3ffb34c3089c1c",
    "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json": "998c1633073593c2ea98366b43dc73266148d08d23cbf06fa518fefb99d2a0fd",
    "TEST3_Z160": "83ca772826040d725e601fddb2ae99b3292c3ea7be1b3586c5aa9381ad57a3d5",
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
