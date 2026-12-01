"""R9.7B — final release audit for the accepted R9.7A release candidate.

This suite is deliberately read-only.  R9.7B is a packaging/freeze step: the
production payload must remain byte-for-byte identical to R9.7A while release
metadata and package hygiene are verified separately by the final packager.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINAL_MANIFEST = ROOT / "verification" / "R9_7B_FINAL_RELEASE_MANIFEST.json"
UI_MANIFEST = ROOT / "verification" / "R9_7A_UI_FREEZE_MANIFEST.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest() -> dict:
    return json.loads(FINAL_MANIFEST.read_text(encoding="utf-8"))


def test_r97b_manifest_identifies_the_accepted_rc_baseline():
    data = _manifest()
    assert data["schema"] == 1
    assert data["release"] == "R9.7B"
    assert data["baseline_archive"] == "R9_7A_RELEASE_CANDIDATE_HARDENING.zip"
    assert data["baseline_archive_sha256"] == (
        "93a67a1a025d8195ceb3619fe33161c1984430a118ac66355bbd24410f356519"
    )
    assert data["production_file_count"] >= 300


def test_r97b_production_payload_is_byte_frozen():
    data = _manifest()
    files = data["production_files"]
    assert len(files) == data["production_file_count"]

    # R9.10C: aktualnym punktem odniesienia jest pełny manifest R9.10
    # (caselab_tools/production_baseline.py). Dane użytkownika, jak
    # caselab3d_config.json, nie są już zamrażane.
    r910 = ROOT / "verification" / "R9_10_PRODUCTION_BASELINE.json"
    if r910.is_file():
        import sys
        sys.path.insert(0, str(ROOT))
        from caselab_tools import production_baseline
        diff = production_baseline.compare(ROOT)
        assert diff == {"changed": [], "missing": [], "unexpected": []}, diff
        return

    # R9.7C jest świadomym następcą UI i może zmienić wyłącznie układ
    # górnego panelu „Opcje”. Pozostała produkcja nadal musi być identyczna
    # z zamrożonym R9.7B.
    successor = ROOT / "verification" / "R9_7C_PRODUCTION_MANIFEST.json"
    allowed = set()
    if successor.is_file():
        successor_data = json.loads(successor.read_text(encoding="utf-8"))
        assert successor_data["release"] == "R9.7C"
        allowed = set(successor_data.get("changed_vs_r97b", []))
        assert allowed == {"caselab_ui/top_status_bar.py"}

    # R9.7H is a narrowly scoped runtime hotfix discovered by manual Windows
    # testing after the UI freeze.  It may change only the release controller.
    hotfix = ROOT / "verification" / "R9_7H_PRODUCTION_HOTFIX_MANIFEST.json"
    if hotfix.is_file():
        hotfix_data = json.loads(hotfix.read_text(encoding="utf-8"))
        assert hotfix_data["release"] == "R9.7H"
        hotfix_allowed = set(hotfix_data.get("changed_vs_r97g", []))
        assert hotfix_allowed == {"caselab_runtime/project_releases.py"}
        allowed |= hotfix_allowed

    # R9.7I hardens three additional runtime paths whose missing stdlib imports
    # could surface only after entering the corresponding dialogs/actions.
    namespace_hotfix = ROOT / "verification" / "R9_7I_PRODUCTION_HOTFIX_MANIFEST.json"
    if namespace_hotfix.is_file():
        namespace_data = json.loads(namespace_hotfix.read_text(encoding="utf-8"))
        assert namespace_data["release"] == "R9.7I"
        namespace_allowed = set(namespace_data.get("changed_vs_r97h", []))
        assert namespace_allowed == {
            "caselab_runtime/app_workflow_actions.py",
            "caselab_runtime/calibration_control_center.py",
            "caselab_runtime/project_center_constraints.py",
            "caselab_ui/wizards/new_case_wizard.py",
        }
        allowed |= namespace_allowed

    # R9.7J removes latent NameError defects from rarely used dialogs and
    # preview/report paths.  Only the explicitly audited files may drift.
    rare_path_hotfix = ROOT / "verification" / "R9_7J_PRODUCTION_HOTFIX_MANIFEST.json"
    if rare_path_hotfix.is_file():
        rare_data = json.loads(rare_path_hotfix.read_text(encoding="utf-8"))
        assert rare_data["release"] == "R9.7J"
        rare_allowed = set(rare_data.get("changed_vs_r97i", []))
        assert rare_allowed == {
            "caselab_runtime/export_execution_parts/export_presets.py",
            "caselab_runtime/export_execution_parts/png_generation.py",
            "caselab_runtime/export_execution_parts/process_validation.py",
            "caselab_runtime/export_execution_parts/stl_selection.py",
            "caselab_runtime/preview_tools_overlays.py",
            "caselab_runtime/print_package.py",
            "caselab_runtime/project_reports.py",
            "caselab_ui/preview/lid_top_view_renderer.py",
            "caselab_ui/preview/selected_dimension_overlay.py",
            "caselab_ui/tooltips.py",
        }
        allowed |= rare_allowed

    # R9.7K completes the minimal Tk master protocol of runtime-controller
    # parent proxies after Windows/Python 3.14 exposed missing _options().
    tk_parent_hotfix = ROOT / "verification" / "R9_7K_PRODUCTION_HOTFIX_MANIFEST.json"
    if tk_parent_hotfix.is_file():
        tk_parent_data = json.loads(tk_parent_hotfix.read_text(encoding="utf-8"))
        assert tk_parent_data["release"] == "R9.7K"
        tk_parent_allowed = set(tk_parent_data.get("changed_vs_r97j", []))
        assert tk_parent_allowed == {"caselab_app/runtime_controller_registry.py"}
        allowed |= tk_parent_allowed

    # R9.7M fixes a runtime NameError in audit-report generation discovered
    # during real print-package preparation on Windows.
    audit_version_hotfix = ROOT / "verification" / "R9_7M_PRODUCTION_HOTFIX_MANIFEST.json"
    if audit_version_hotfix.is_file():
        audit_version_data = json.loads(audit_version_hotfix.read_text(encoding="utf-8"))
        assert audit_version_data["release"] == "R9.7M"
        audit_version_allowed = set(audit_version_data.get("changed_vs_r97l", []))
        assert audit_version_allowed == {"caselab_runtime/project_audit.py"}
        allowed |= audit_version_allowed

    aggregate = hashlib.sha256()
    for rel in sorted(files):
        path = ROOT / rel
        expected = files[rel]
        assert path.is_file(), f"missing frozen production file: {rel}"
        digest = _sha256(path)
        if rel not in allowed:
            assert path.stat().st_size == expected["size"], f"size drift: {rel}"
            assert digest == expected["sha256"], f"production drift: {rel}"
        aggregate.update(rel.encode("utf-8"))
        aggregate.update(b"\0")
        aggregate.update(digest.encode("ascii"))
        aggregate.update(b"\n")

    if not allowed:
        assert aggregate.hexdigest() == data["production_tree_sha256"]


def test_r97b_keeps_the_manually_accepted_r96n_ui_freeze():
    data = _manifest()
    assert _sha256(UI_MANIFEST) == data["accepted_ui_manifest_sha256"]
    ui = json.loads(UI_MANIFEST.read_text(encoding="utf-8"))
    assert ui["baseline"] == "R9.6N_MINI3D_PROGRESS_VERTICAL_ALIGNMENT"

    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    rule = re.search(r"body\.embedded \.progress-panel\{([^}]*)\}", html)
    assert rule, "accepted embedded progress-card rule missing"
    compact = rule.group(1).replace(" ", "")
    assert "left:7px" in compact
    assert "right:7px" in compact
    assert "bottom:24px" in compact


def test_r97b_rejected_mini3d_scaling_experiments_stay_out():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    fn = re.search(r"function applyEmbedScale\(raw,requestFit=false\)\{(.*?)\n\}", html, re.S)
    assert fn, "applyEmbedScale function missing"
    body = fn.group(1)
    assert ".style.transform" not in body
    assert ".style.transformOrigin" not in body
    assert ".style.zoom" not in body

    ui_python = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in (ROOT / "caselab_ui").rglob("*.py")
    )
    assert "SetWindowRgn" not in ui_python


def test_r97b_keeps_r97a_architecture_hardening():
    body = (ROOT / "caselab_ui" / "preview" / "body_top_view_renderer.py").read_text(encoding="utf-8")
    overlay = (ROOT / "caselab_ui" / "preview" / "selected_dimension_overlay.py").read_text(encoding="utf-8")
    embedded = (ROOT / "caselab_ui" / "embedded_webview2.py").read_text(encoding="utf-8")
    bootstrap = (ROOT / "caselab_runtime" / "app_bootstrap_workspace.py").read_text(encoding="utf-8")
    history = (ROOT / "caselab_runtime" / "parameter_edit_history.py").read_text(encoding="utf-8")

    assert "from caselab_core.pcb_clearance import" not in body
    assert "from caselab_core.pcb_clearance import" not in overlay
    assert "tmp.write_text(" not in embedded
    assert "os.replace(tmp, target)" not in embedded
    assert "from caselab_runtime.runtime_paths import web_runtime_dir" in bootstrap
    assert "from caselab_runtime.ui_bridge import tk, ttk, messagebox" in history


def test_r97b_final_release_audit_documents_are_packaged():
    assert (ROOT / "docs" / "archive" / "R9_7B_FINAL_RELEASE_AUDIT_REPORT.md").is_file()
    assert (ROOT / "docs" / "archive" / "R9_7B_PACKAGE_INTEGRITY.txt").is_file()
