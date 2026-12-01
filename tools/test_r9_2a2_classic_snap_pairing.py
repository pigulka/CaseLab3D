from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_lid_classic_snap_checkbox_pairs_body_receiver():
    source = (ROOT / "caselab_ui" / "tabs" / "case_lid_tabs.py").read_text(encoding="utf-8")
    assert 'snaps_enabled = bool(self.lid_snaps_var.get())' in source
    assert 'receiver_var = getattr(self, "body_snap_receivers_var", None)' in source
    assert 'receiver_var.set(1 if snaps_enabled else 0)' in source
    assert 'Klasyczne zatrzaski pokrywki + gniazda BODY' in source


def test_fast_webgl_cuts_body_receiver_slots():
    source = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")
    assert "showBodySnapReceivers=this.enabled(p,'body_snap_receivers',false)" in source
    assert "if(showBodySnapReceivers&&!isRoundCase)" in source
    assert "frontHoles.push(mk('x'))" in source
    assert "backHoles.push(mk('x'))" in source
    assert "leftHoles.push(mk('y'))" in source
    assert "rightHoles.push(mk('y'))" in source


def test_exact_scad_still_has_matching_body_receiver_cuts():
    source = (ROOT / "caselab_geometry" / "scad_generation.py").read_text(encoding="utf-8")
    assert "module body_snap_receiver_cuts()" in source
    assert "if (body_snap_receivers)" in source
    assert "snap_cut_w = lid_snap_w + 2 * body_snap_clearance" in source
