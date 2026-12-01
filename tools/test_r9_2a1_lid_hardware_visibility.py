from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_blank_project_keeps_dormant_corner_selectors_ready():
    from caselab_core.default_project import make_blank_project, is_blank_project

    project = make_blank_project()
    assert is_blank_project(project)
    assert project["body_posts"] is False
    assert project["lid_mount_holes"] is False
    assert project["lid_posts"] is False
    # Secondary corner selectors are configuration, not geometry.  Keeping
    # them ready means enabling a master LID/BODY feature produces geometry
    # immediately instead of a checked-but-empty feature.
    for key in ("post_enabled_fl", "post_enabled_fr", "post_enabled_bl", "post_enabled_br"):
        assert project[key] is True


def test_fast_webgl_lid_mount_holes_do_not_depend_on_body_posts():
    source = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")
    assert "const showLidMountHoles=this.enabled(p,'lid_mount_holes',true);" in source
    assert "lid_mount_holes',true)&&this.enabled(p,'body_posts'" not in source


def test_fast_webgl_draws_general_lid_posts_and_classic_snaps():
    source = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")
    assert "showLidPosts=this.enabled(p,'lid_posts',false)" in source
    assert "showLidSnaps=this.enabled(p,'lid_snaps',false)" in source
    assert "lid_post_" in source
    assert "lid_snap_w" in source and "lid_snap_d" in source and "lid_snap_h" in source


def test_classic_snap_preview_is_visible_when_feature_is_enabled():
    source = (ROOT / "caselab_runtime" / "app_bootstrap_workspace.py").read_text(encoding="utf-8")
    assert "self.show_lid_snap_preview = tk.IntVar(value=1)" in source
