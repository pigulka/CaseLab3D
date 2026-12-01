"""R9.2B1 — newly enabled LID mount partner inherits repaired coordinates.

Regression: after Bounds Audit moved active LID screw holes inward following an
enclosure resize, enabling LID posts later resurrected their old default X/Y.
The newly enabled member of the pair must start coaxial with the member that is
already active, while the two coordinate sets remain independently editable
thereafter.
"""
from __future__ import annotations


class _Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class _App:
    def __init__(self, *, holes=True, posts=True):
        self.lid_mount_holes_var = _Var(holes)
        self.lid_posts_var = _Var(posts)
        self.values = {}
        for cid, sx, sy in (
            ("fl", -24.1, -40.0),
            ("fr", 24.1, -40.0),
            ("bl", -24.1, 40.0),
            ("br", 24.1, 40.0),
        ):
            self.values[f"lid_hole_{cid}_x"] = sx
            self.values[f"lid_hole_{cid}_y"] = sy
            # stale pre-resize defaults — this is the bug reproduced by the test
            self.values[f"lid_post_{cid}_x"] = -30.0 if "l" in cid else 30.0
            self.values[f"lid_post_{cid}_y"] = -40.0 if cid in ("fl", "fr") else 40.0

    def get_entry_float(self, key, default=0.0):
        return float(self.values.get(key, default))

    def set_entry_value(self, key, value):
        self.values[key] = float(value)


def test_enabling_posts_after_repaired_holes_copies_hole_coordinates_to_posts():
    from caselab_ui.tabs.case_lid_tabs import _r9_2b1_sync_new_lid_mount_partner

    app = _App(holes=True, posts=True)
    assert _r9_2b1_sync_new_lid_mount_partner(app, "posts") is True
    for cid in ("fl", "fr", "bl", "br"):
        assert app.values[f"lid_post_{cid}_x"] == app.values[f"lid_hole_{cid}_x"]
        assert app.values[f"lid_post_{cid}_y"] == app.values[f"lid_hole_{cid}_y"]


def test_enabling_holes_after_existing_posts_copies_post_coordinates_to_holes():
    from caselab_ui.tabs.case_lid_tabs import _r9_2b1_sync_new_lid_mount_partner

    app = _App(holes=True, posts=True)
    for cid in ("fl", "fr", "bl", "br"):
        app.values[f"lid_post_{cid}_x"] = -21.0 if "l" in cid else 21.0
        app.values[f"lid_post_{cid}_y"] = -35.0 if cid in ("fl", "fr") else 35.0
    assert _r9_2b1_sync_new_lid_mount_partner(app, "holes") is True
    for cid in ("fl", "fr", "bl", "br"):
        assert app.values[f"lid_hole_{cid}_x"] == app.values[f"lid_post_{cid}_x"]
        assert app.values[f"lid_hole_{cid}_y"] == app.values[f"lid_post_{cid}_y"]


def test_sync_does_not_run_when_counterpart_is_disabled():
    from caselab_ui.tabs.case_lid_tabs import _r9_2b1_sync_new_lid_mount_partner

    app = _App(holes=False, posts=True)
    before = dict(app.values)
    assert _r9_2b1_sync_new_lid_mount_partner(app, "posts") is False
    assert app.values == before


def test_ui_routes_each_checkbox_with_explicit_source():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "caselab_ui" / "tabs" / "case_lid_tabs.py").read_text(encoding="utf-8")
    assert '_on_lid_hardware_option_changed("holes")' in source
    assert '_on_lid_hardware_option_changed("posts")' in source
    assert '_on_lid_hardware_option_changed("snaps")' in source
