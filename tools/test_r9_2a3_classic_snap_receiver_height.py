from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_exact_scad_leaves_structural_bridge_above_body_snap_receiver():
    source = (ROOT / "caselab_geometry" / "scad_generation.py").read_text(encoding="utf-8")
    assert "snap_top_bridge = max(1.2, lid_snap_h / 2 + 0.2);" in source
    assert "snap_z = case_h - snap_top_bridge - snap_cut_h / 2;" in source
    assert "snap_z = case_h - snap_cut_h / 2 + 0.1;" not in source


def test_fast_webgl_uses_same_lower_receiver_height():
    source = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")
    assert "snapBridge=Math.max(1.2,sh/2+.2)" in source
    assert "cutZ=H-snapBridge-cutH/2" in source
    assert "cutZ=H-cutH/2+.1" not in source


def test_fast_lid_snap_vertical_position_matches_exact_scad_contract():
    source = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")
    assert "const zc=lidBaseZ-sh,col=[.14,.36,.60];" in source
    assert "const zc=lidBaseZ-sh/2,col=[.14,.36,.60];" not in source
