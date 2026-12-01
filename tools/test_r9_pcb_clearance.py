"""Testy nominalnych luzów PCB i zgodności karty zaznaczenia."""
import unittest
from types import SimpleNamespace
from caselab_core.pcb_clearance import pcb_wall_clearances, clearance_warning
from caselab_ui.preview.selected_dimension_overlay import _describe


class PcbClearanceTests(unittest.TestCase):
    def test_loaded_model_nominal_clearances(self):
        values = pcb_wall_clearances(71, 87, 66, 80, 0, -1, 2.2, 2.2, 2.8, 2.8)
        for actual, expected in zip(values, (0.3, 0.3, -0.3, 1.7)):
            self.assertAlmostEqual(actual, expected)
        self.assertIn("przód: 0.30 mm", clearance_warning(values))

    def test_asymmetric_walls(self):
        self.assertEqual(pcb_wall_clearances(100, 120, 60, 80, 3, -4, 2, 5, 3, 6),
                         (21, 12, 13, 18))

    def test_touching_is_not_penetration(self):
        self.assertNotIn("KOLIZJA", clearance_warning((0, 2, 3, 4)))
        self.assertEqual(clearance_warning((2, 2, 2, 2)), "")

    def test_selected_card_uses_inner_walls(self):
        values = dict(case_w=71, case_l=87, pcb_board_w=66, pcb_board_l=80,
                      pcb_board_x=0, pcb_board_y=-1, wall_left=2.2, wall_right=2.2,
                      wall_front=2.8, wall_back=2.8)
        app = SimpleNamespace(get_entry_float=lambda k, d=0: values.get(k, d))
        title, lines, category = _describe(app, {"kind": "pcb_board"})
        self.assertIn("-0.3 mm", lines[3])
        self.assertIn("0.3 mm / 0.3 mm", lines[2])


if __name__ == "__main__":
    unittest.main()
