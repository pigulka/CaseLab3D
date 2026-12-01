"""R9.7A — release-candidate freeze for the manually accepted R9.6N UI.

This is intentionally a read-only production contract.  It does not redesign the
workspace; it makes accidental visual drift in the accepted UI explicit.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "verification" / "R9_7A_UI_FREEZE_MANIFEST.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _html() -> str:
    return (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")


def test_r97a_manifest_matches_accepted_r96n_ui_files():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["schema"] == 1
    assert data["baseline"] == "R9.6N_MINI3D_PROGRESS_VERTICAL_ALIGNMENT"
    assert len(data["files"]) >= 8

    # R9.10C: łańcuch manifestów R9.7x zastąpiono pełnym manifestem R9.10
    # (pliki UI zmieniały się w R9.8/R9.9 bez aktualizacji tego manifestu).
    r910 = ROOT / "verification" / "R9_10_PRODUCTION_BASELINE.json"
    if r910.is_file():
        baseline = json.loads(r910.read_text(encoding="utf-8"))["production_files"]
        for rel in data["files"]:
            path = ROOT / rel
            assert path.is_file(), f"missing frozen UI file: {rel}"
            assert rel in baseline, f"UI file not frozen in R9.10: {rel}"
            assert _sha256(path) == baseline[rel]["sha256"], f"R9.10 UI drift: {rel}"
        return

    # R9.7C świadomie zmienia wyłącznie top_status_bar.py, aby skompaktować
    # rozwijany panel „Opcje”. Mini3D i pozostałe zaakceptowane pliki UI
    # nadal muszą być byte-identical względem R9.6N.
    successor = ROOT / "verification" / "R9_7C_PRODUCTION_MANIFEST.json"
    allowed = set()
    if successor.is_file():
        successor_data = json.loads(successor.read_text(encoding="utf-8"))
        allowed = set(successor_data.get("changed_vs_r97b", []))
        assert allowed == {"caselab_ui/top_status_bar.py"}

    for rel, expected in data["files"].items():
        path = ROOT / rel
        assert path.is_file(), f"missing frozen UI file: {rel}"
        if rel in allowed:
            continue
        assert path.stat().st_size == expected["size"], f"size drift: {rel}"
        assert _sha256(path) == expected["sha256"], f"R9.6N UI drift: {rel}"


def test_r97a_progress_card_keeps_manually_accepted_position():
    html = _html()
    m = re.search(r"body\.embedded \.progress-panel\{([^}]*)\}", html)
    assert m, "embedded exact-render progress panel rule missing"
    rule = m.group(1).replace(" ", "")
    assert "left:7px" in rule
    assert "right:7px" in rule
    assert "bottom:24px" in rule
    assert "padding:6px7px5px" in rule
    assert "border-radius:5px" in rule


def test_r97a_mini3d_dpi_regression_experiments_stay_removed():
    html = _html()
    m = re.search(r"function applyEmbedScale\(raw,requestFit=false\)\{(.*?)\n\}", html, re.S)
    assert m, "applyEmbedScale function missing"
    body = m.group(1)
    assert ".style.transform" not in body
    assert ".style.transformOrigin" not in body
    assert ".style.zoom" not in body
    # The accepted R9.6N baseline must not revive native window-region experiments.
    py_sources = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in (ROOT / "caselab_ui").rglob("*.py")
    )
    assert "SetWindowRgn" not in py_sources


def test_r97a_all_mini3d_visibility_controls_are_still_present():
    html = _html()
    for label in (
        "BODY", "LID", "PCB", "TFT", "Ramka", "Słupki", "Light-pipe",
        "Model do druku", "Panele", "LiPo", "Klapka dolna",
    ):
        assert label in html, f"missing Mini3D visibility control: {label}"


def test_r97a_workspace_balance_contract_is_still_packaged():
    required = (
        "test_r9_6a_status_action_feedback.py",
        "test_r9_6b_ui_layout_proportion_polish.py",
        "test_r9_6c_final_workspace_balance.py",
        "test_r9_6d_responsive_left_panel.py",
        "test_r9_6e_mini3d_progress_panel_alignment.py",
        "test_r9_6n_mini3d_progress_vertical_alignment.py",
        "test_r9_4c_interaction_regression_freeze.py",
        "test_r9_5b_cold_start_native_attach_barrier.py",
    )
    for name in required:
        assert (ROOT / "tools" / name).is_file(), f"missing regression contract: {name}"


def test_r97a_geometry_boundaries_are_not_part_of_ui_freeze_manifest():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    frozen = tuple(data["files"])
    assert not any(name.startswith("caselab_core/") for name in frozen)
    assert not any(name.startswith("caselab_geometry/") for name in frozen)
    assert not any(name.startswith("reference_geometry/") for name in frozen)

    # RC hardening closes the architecture drift discovered by the full-system
    # guardrail without changing the accepted R9.6N visual constants.
    body = (ROOT / "caselab_ui" / "preview" / "body_top_view_renderer.py").read_text(encoding="utf-8")
    overlay = (ROOT / "caselab_ui" / "preview" / "selected_dimension_overlay.py").read_text(encoding="utf-8")
    embedded = (ROOT / "caselab_ui" / "embedded_webview2.py").read_text(encoding="utf-8")
    bootstrap = (ROOT / "caselab_runtime" / "app_bootstrap_workspace.py").read_text(encoding="utf-8")
    history = (ROOT / "caselab_runtime" / "parameter_edit_history.py").read_text(encoding="utf-8")
    paths = (ROOT / "caselab_runtime" / "runtime_paths.py").read_text(encoding="utf-8")

    assert "from caselab_core.pcb_clearance import" not in body
    assert "from caselab_core.pcb_clearance import" not in overlay
    assert "tmp.write_text(" not in embedded
    assert "os.replace(tmp, target)" not in embedded
    assert "from caselab_ui.desktop_web_viewer import _runtime_dir" not in bootstrap
    assert "from caselab_runtime.runtime_paths import web_runtime_dir" in bootstrap
    assert "import tkinter as tk" not in history
    assert "from tkinter import ttk" not in history
    assert "from caselab_runtime.ui_bridge import tk, ttk, messagebox" in history
    assert "def web_runtime_dir()" in paths
