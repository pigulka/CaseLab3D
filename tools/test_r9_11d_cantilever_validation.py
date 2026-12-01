"""R9.11D (L1): walidacja zatrzasków wspornikowych w kontroli złożenia."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from caselab_runtime.validation_parts.assembly_validation import AssemblyValidationMixin  # noqa: E402


def _rows(**overrides):
    params = {
        "case_w": 80, "case_l": 100, "case_h": 40, "wall": 2.2, "bottom": 2, "lid_th": 2,
        "shell_two_halves": True, "shell_split_z": 20, "shell_joint_enabled": True,
        "shell_snap_enabled": True, "shell_cantilever_enabled": True, "holes": [],
    }
    params.update(overrides)
    return AssemblyValidationMixin()._assembly_validation_rows(params)


def _find(rows, title_part):
    return [r for r in rows if r["area"].startswith("Zatrzaski") and title_part in r["title"]]


class CantileverValidationTests(unittest.TestCase):
    def test_default_cantilever_is_ok_and_replaces_ball_snaps(self):
        rows = _rows()
        self.assertEqual([r["status"] for r in _find(rows, "Luz kieszeni haka")], ["OK"])
        bends = _find(rows, "Ugięcie zatrzasku")
        self.assertEqual(sorted(r["title"] for r in bends), ["Ugięcie zatrzasku LEFT", "Ugięcie zatrzasku RIGHT"])
        self.assertTrue(all(r["status"] == "OK" for r in bends), bends)
        self.assertEqual(_find(rows, "Pasowanie zatrzasków"), [])

    def test_ball_snaps_still_checked_without_cantilever(self):
        rows = _rows(shell_cantilever_enabled=False)
        self.assertEqual(len(_find(rows, "Pasowanie zatrzasków")), 1)
        self.assertEqual(_find(rows, "Ugięcie zatrzasku"), [])

    def test_short_tongue_warns_about_strain(self):
        bends = _find(_rows(shell_cantilever_len=3.0), "Ugięcie zatrzasku")
        self.assertTrue(bends)
        self.assertTrue(all(r["status"] == "UWAGA" for r in bends), bends)

    def test_hook_clipped_by_thin_wall(self):
        rows = _rows(wall=1.4, shell_cantilever_hook=1.2)
        clipped = _find(rows, "przycięty")
        self.assertEqual(len(clipped), 2, rows)

    def test_colliding_position_is_reported(self):
        # Na ścianach LEFT/RIGHT planer używa współrzędnych Y (wzdłuż ściany) i Z (wysokość).
        hole = {"name": "USB", "wall": "left", "y": -20, "z": 25, "w": 10, "h": 8, "enabled": True}
        rows = _rows(holes=[hole], shell_cantilever_left_y1=-20)
        skipped = _find(rows, "LEFT 1 zostanie pominięty")
        self.assertEqual(len(skipped), 1, [r["title"] for r in rows])
        self.assertIn("USB", skipped[0]["detail"])

    def test_cantilever_requires_joint(self):
        rows = _rows(shell_joint_enabled=False)
        self.assertEqual([r["status"] for r in _find(rows, "nie zostaną wygenerowane")], ["UWAGA"])

    def test_bad_clearance(self):
        self.assertEqual([r["status"] for r in _find(_rows(shell_cantilever_clearance=-0.1), "Luz kieszeni")], ["BŁĄD"])
        self.assertEqual([r["status"] for r in _find(_rows(shell_cantilever_clearance=0.6), "Luz kieszeni")], ["UWAGA"])

    def test_all_positions_disabled(self):
        rows = _rows(**{f"shell_cantilever_{s}_{i}_enabled": False for s in ("left", "right") for i in (1, 2)})
        self.assertEqual(len(_find(rows, "Brak aktywnych zatrzasków")), 1)


if __name__ == "__main__":
    unittest.main()
