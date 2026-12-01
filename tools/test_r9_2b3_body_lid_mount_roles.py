"""R9.2B3 — BODY post role / LID mounting alignment contract."""
from __future__ import annotations

import unittest

from caselab_core.default_project import BLANK_OPTIONAL_FEATURE_FLAGS
from caselab_ui.tabs.case_lid_tabs import (
    _r9_2b3_apply_body_post_auto_height,
    _r9_2b3_on_link_changed,
    _r9_2b3_sync_body_posts_from_lid_holes,
    _r9_2b3_sync_lid_holes_from_body,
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
            "post_fl_x": -30.0, "post_fl_y": -40.0,
            "post_fr_x": 30.0, "post_fr_y": -40.0,
            "post_bl_x": -30.0, "post_bl_y": 40.0,
            "post_br_x": 30.0, "post_br_y": 40.0,
            "lid_hole_fl_x": -24.1, "lid_hole_fl_y": -40.0,
            "lid_hole_fr_x": 24.1, "lid_hole_fr_y": -40.0,
            "lid_hole_bl_x": -24.1, "lid_hole_bl_y": 40.0,
            "lid_hole_br_x": 24.1, "lid_hole_br_y": 40.0,
        }
        self.post_position_mode = Var("auto narożniki")
        self.body_posts_var = Var(0)
        self.lid_mount_holes_var = Var(0)
        self.body_lid_mount_link_var = Var(1)
        self.body_lid_mount_auto_height_var = Var(0)
        self.preview_calls = 0

    def get_entry_float(self, key, default=0.0):
        return float(self.values.get(key, default))

    def set_entry_value(self, key, value):
        self.values[key] = float(value)

    def schedule_preview_update(self, *args, **kwargs):
        self.preview_calls += 1


class BodyLidMountRoleTests(unittest.TestCase):
    def test_existing_body_posts_are_authority_when_link_is_enabled(self):
        app = App()
        app.body_posts_var.set(1)
        app.lid_mount_holes_var.set(1)
        _r9_2b3_on_link_changed(app)
        # Auto BODY positions: +/- (60/2-9) and +/- (120/2-9).
        self.assertEqual(app.values["lid_hole_fl_x"], -21.0)
        self.assertEqual(app.values["lid_hole_fr_x"], 21.0)
        self.assertEqual(app.values["lid_hole_fl_y"], -51.0)
        self.assertEqual(app.values["lid_hole_bl_y"], 51.0)
        self.assertEqual(app.post_position_mode.get(), "auto narożniki")

    def test_lid_holes_are_authority_when_body_posts_do_not_exist_yet(self):
        app = App()
        app.body_posts_var.set(0)
        app.lid_mount_holes_var.set(1)
        _r9_2b3_on_link_changed(app)
        self.assertEqual(app.body_posts_var.get(), 1)
        self.assertEqual(app.post_position_mode.get(), "ręczne XY")
        self.assertEqual(app.values["post_fl_x"], -24.1)
        self.assertEqual(app.values["post_fr_x"], 24.1)
        self.assertEqual(app.values["post_bl_y"], 40.0)

    def test_manual_sync_buttons_have_clear_direction(self):
        app = App()
        app.body_posts_var.set(1)
        app.post_position_mode.set("ręczne XY")
        app.values["post_fl_x"] = -19.5
        _r9_2b3_sync_lid_holes_from_body(app)
        self.assertEqual(app.values["lid_hole_fl_x"], -19.5)

        app.values["lid_hole_fr_x"] = 18.25
        _r9_2b3_sync_body_posts_from_lid_holes(app)
        self.assertEqual(app.values["post_fr_x"], 18.25)
        self.assertEqual(app.post_position_mode.get(), "ręczne XY")

    def test_optional_auto_height_reaches_lid_with_fdm_clearance(self):
        app = App()
        app.body_lid_mount_auto_height_var.set(1)
        changed = _r9_2b3_apply_body_post_auto_height(app)
        self.assertTrue(changed)
        self.assertAlmostEqual(app.values["body_post_h"], 32.45, places=3)

    def test_blank_project_keeps_linkage_features_off(self):
        self.assertFalse(BLANK_OPTIONAL_FEATURE_FLAGS["body_lid_mount_link"])
        self.assertFalse(BLANK_OPTIONAL_FEATURE_FLAGS["body_lid_mount_auto_height"])


if __name__ == "__main__":
    unittest.main()
