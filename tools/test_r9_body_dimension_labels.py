"""Regresja opisów wymiarów obudowy w podglądzie zbiorczym."""
import ast
import inspect
from types import SimpleNamespace
import unittest

from caselab_ui.preview import body_top_view_renderer


class BodyDimensionLabelTests(unittest.TestCase):
    def run_dimension_section(self, enabled=True, width=80, length=120):
        tree = ast.parse(inspect.getsource(body_top_view_renderer))
        sections = [node for node in ast.walk(tree)
                    if isinstance(node, ast.If)
                    and isinstance(node.test, ast.Name)
                    and node.test.id == "show_body_dimensions"]
        self.assertEqual(len(sections), 1)
        module = ast.fix_missing_locations(ast.Module(body=[sections[0]], type_ignores=[]))
        app = SimpleNamespace(preview_fixed_dimension_panel_data={"pcb": {"title": "PCB"}})
        context = dict(self=app, show_body_dimensions=enabled, cw=width, cl=length,
                       inner_w=width-4.8, inner_l=length-4.8,
                       wall_front=2.4, wall_back=2.4, wall_left=2.4, wall_right=2.4)
        # Brak obiektu Canvas: sekcja nie może tworzyć nakładających się etykiet.
        exec(compile(module, "<dimension-section>", "exec"), context)
        return app.preview_fixed_dimension_panel_data

    def test_dimensions_remain_available_without_canvas_labels(self):
        data = self.run_dimension_section()
        self.assertIn("80 x 120 mm", data["body"]["lines"][0])
        self.assertIn("75.2 x 115.2 mm", data["body"]["lines"][1])
        self.assertIn("2.4/2.4/2.4/2.4", data["body"]["lines"][2])
        self.assertEqual(data["pcb"], {"title": "PCB"})

    def test_disabled_dimensions_remain_hidden(self):
        self.assertNotIn("body", self.run_dimension_section(enabled=False))

    def test_large_dimensions_are_not_lost(self):
        data = self.run_dimension_section(width=1250, length=2300)
        self.assertIn("1250 x 2300 mm", data["body"]["lines"][0])


if __name__ == "__main__":
    unittest.main()
