from __future__ import annotations

import copy
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _base_project():
    return {
        "case_shape": "prostokątna",
        "case_w": 50.0,
        "case_l": 120.0,
        "case_h": 35.0,
        "wall_front": 2.4,
        "wall_back": 2.4,
        "wall_left": 2.4,
        "wall_right": 2.4,
        "bottom": 2.4,
        "lid_th": 2.4,
        "corner_r": 5.0,
        "body_posts": True,
        "body_post_d": 7.0,
        "body_post_h": 10.0,
        "post_offset": 9.0,
        "post_enabled_fl": True,
        "post_enabled_fr": True,
        "post_enabled_bl": True,
        "post_enabled_br": True,
        # Deliberately stale coordinates from a wider enclosure.
        "post_fl_x": -30.0, "post_fl_y": -50.0,
        "post_fr_x": 30.0, "post_fr_y": -50.0,
        "post_bl_x": -30.0, "post_bl_y": 50.0,
        "post_br_x": 30.0, "post_br_y": 50.0,
        "holes": [],
        "texts": [],
        "text_items": [],
        "displays": [],
    }


def test_bounds_audit_detects_stale_body_posts_after_case_shrink():
    from caselab_core.project_bounds_audit import ProjectBoundsAuditor

    project = _base_project()
    report = ProjectBoundsAuditor().audit(project)
    post_issues = [row for row in report["issues"] if row["kind"] == "body_post"]
    assert len(post_issues) == 4
    assert {row["label"] for row in post_issues} == {"BODY FL", "BODY FR", "BODY BL", "BODY BR"}
    assert all(set(row["actions"]) >= {"center", "clamp", "delete"} for row in post_issues)


def test_bounds_audit_detects_surface_element_outside_wall():
    from caselab_core.project_bounds_audit import ProjectBoundsAuditor

    project = _base_project()
    project["holes"] = [{
        "_core_id": "h1", "name": "USB-C", "wall": "front",
        "type": "rect", "x": 24.0, "y": 0.0, "z": 17.0, "w": 12.0, "h": 6.0,
        "enabled": True,
    }]
    report = ProjectBoundsAuditor().audit(project)
    matches = [row for row in report["issues"] if row["collection"] == "holes"]
    assert len(matches) == 1
    assert matches[0]["element_id"] == "h1"
    assert matches[0]["wall"] == "front"


def test_bounds_audit_is_read_only():
    from caselab_core.project_bounds_audit import ProjectBoundsAuditor

    project = _base_project()
    before = copy.deepcopy(project)
    ProjectBoundsAuditor().audit(project)
    assert project == before


def test_clamp_repair_moves_posts_and_holes_inside_without_changing_dimensions():
    from caselab_core.project_bounds_audit import ProjectBoundsAuditor

    project = _base_project()
    project["holes"] = [{
        "_core_id": "h1", "name": "USB-C", "wall": "front",
        "type": "rect", "x": 24.0, "y": 0.0, "z": 17.0, "w": 12.0, "h": 6.0,
        "enabled": True,
    }]
    auditor = ProjectBoundsAuditor()
    repaired = auditor.repair(project, "clamp")
    assert repaired["project"]["case_w"] == 50.0
    assert repaired["changed"] is True
    assert auditor.audit(repaired["project"])["issue_count"] == 0


def test_project_controller_exposes_read_only_bounds_audit_and_repair():
    from caselab_core.project_controller import ProjectController

    assert hasattr(ProjectController, "audit_project_bounds")
    assert hasattr(ProjectController, "repair_project_bounds")

def test_desktop_dimension_commit_is_wired_to_bounds_audit():
    source = (ROOT / "caselab_runtime" / "parameter_edit_history.py").read_text(encoding="utf-8")
    assert "_run_post_dimension_bounds_audit(self, param_key)" in source
    assert "Elementy poza obrysem po zmianie wymiarów" in source
    assert "Auto-centruj" in source and "Przesuń do krawędzi" in source

def test_bounds_audit_detects_stale_lid_mount_holes_after_case_shrink():
    from caselab_core.project_bounds_audit import ProjectBoundsAuditor

    project = _base_project()
    project.update({
        "lid_mount_holes": True,
        "body_post_hole_d": 2.8,
        "lid_hole_fl_x": -30.0, "lid_hole_fl_y": -40.0,
        "lid_hole_fr_x": 30.0, "lid_hole_fr_y": -40.0,
        "lid_hole_bl_x": -30.0, "lid_hole_bl_y": 40.0,
        "lid_hole_br_x": 30.0, "lid_hole_br_y": 40.0,
    })
    report = ProjectBoundsAuditor().audit(project)
    holes = [row for row in report["issues"] if row["kind"] == "lid_mount_hole"]
    assert len(holes) == 4
    repaired = ProjectBoundsAuditor().repair(project, "clamp")
    assert not [row for row in repaired["after"]["issues"] if row["kind"] == "lid_mount_hole"]


def test_lid_mount_hole_clamp_uses_wall_safe_body_post_centres():
    from caselab_core.project_bounds_audit import ProjectBoundsAuditor

    project = _base_project()
    project.update({
        "lid_mount_holes": True,
        "body_post_hole_d": 2.8,
        "lid_hole_fl_x": -30.0, "lid_hole_fl_y": -50.0,
        "lid_hole_fr_x": 30.0, "lid_hole_fr_y": -50.0,
        "lid_hole_bl_x": -30.0, "lid_hole_bl_y": 50.0,
        "lid_hole_br_x": 30.0, "lid_hole_br_y": 50.0,
    })
    repaired = ProjectBoundsAuditor().repair(project, "clamp")["project"]
    for suffix in ("fl", "fr", "bl", "br"):
        assert repaired[f"lid_hole_{suffix}_x"] == repaired[f"post_{suffix}_x"]
        assert repaired[f"lid_hole_{suffix}_y"] == repaired[f"post_{suffix}_y"]

    # For W=50, wall=2.4 and BODY post diameter=7.0, centre must stay
    # at least 5.9 mm from the outer edge (2.4 + 3.5).
    max_abs_x = 25.0 - 2.4 - 3.5
    assert max(abs(repaired[f"lid_hole_{s}_x"]) for s in ("fl","fr","bl","br")) <= max_abs_x + 1e-9
