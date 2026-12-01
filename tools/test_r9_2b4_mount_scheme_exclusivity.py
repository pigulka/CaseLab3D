"""R9.2B4 — rozdzielenie dwóch alternatywnych systemów mocowania LID."""
from __future__ import annotations

import unittest

from caselab_ui.tabs.case_lid_tabs import (
    _r9_2b3_on_link_changed,
    _r9_2b4_enforce_mount_scheme_exclusivity,
)


class Var:
    def __init__(self, value=0): self.value = value
    def get(self): return self.value
    def set(self, value): self.value = value


class App:
    def __init__(self):
        self.values = {
            "case_w": 60.0, "case_l": 120.0, "case_h": 35.0, "bottom": 2.4,
            "post_offset": 9.0, "body_post_h": 12.0,
            "post_fl_x": -21.0, "post_fl_y": -51.0,
            "post_fr_x": 21.0, "post_fr_y": -51.0,
            "post_bl_x": -21.0, "post_bl_y": 51.0,
            "post_br_x": 21.0, "post_br_y": 51.0,
            "lid_hole_fl_x": -24.1, "lid_hole_fl_y": -40.0,
            "lid_hole_fr_x": 24.1, "lid_hole_fr_y": -40.0,
            "lid_hole_bl_x": -24.1, "lid_hole_bl_y": 40.0,
            "lid_hole_br_x": 24.1, "lid_hole_br_y": 40.0,
        }
        self.post_position_mode = Var("auto narożniki")
        self.body_posts_var = Var(1)
        self.lid_mount_holes_var = Var(1)
        self.lid_posts_var = Var(1)
        self.body_lid_mount_link_var = Var(1)
        self.body_lid_mount_auto_height_var = Var(0)
        self.preview_calls = 0

    def get_entry_float(self, key, default=0.0):
        return float(self.values.get(key, default))

    def set_entry_value(self, key, value):
        self.values[key] = float(value)

    def schedule_preview_update(self, *args, **kwargs):
        self.preview_calls += 1


class MountSchemeExclusivityTests(unittest.TestCase):
    def test_enabling_body_lid_link_disables_independent_lid_posts(self):
        app = App()
        _r9_2b3_on_link_changed(app)
        self.assertEqual(app.body_lid_mount_link_var.get(), 1)
        self.assertEqual(app.lid_posts_var.get(), 0)
        # BODY remains the authority: LID hole axes follow BODY posts.
        self.assertEqual(app.values["lid_hole_fl_x"], -21.0)
        self.assertEqual(app.values["lid_hole_fr_x"], 21.0)

    def test_explicit_lid_posts_choice_turns_off_body_lid_link(self):
        app = App()
        changed = _r9_2b4_enforce_mount_scheme_exclusivity(app, prefer="lid_posts")
        self.assertTrue(changed)
        self.assertEqual(app.lid_posts_var.get(), 1)
        self.assertEqual(app.body_lid_mount_link_var.get(), 0)
        # Independent BODY posts are preserved; only the linkage is removed.
        self.assertEqual(app.body_posts_var.get(), 1)

    def test_no_change_when_only_one_mount_scheme_is_active(self):
        app = App()
        app.lid_posts_var.set(0)
        self.assertFalse(_r9_2b4_enforce_mount_scheme_exclusivity(app, prefer="body_lid"))
        self.assertEqual(app.body_lid_mount_link_var.get(), 1)


if __name__ == "__main__":
    unittest.main()
