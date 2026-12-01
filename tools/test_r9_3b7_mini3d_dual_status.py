from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_embedded_status_has_migrated_to_native_tk_rows():
    html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
    assert "body.embedded .status{display:none!important" in html
    src = (ROOT / "caselab_ui" / "mini_3d_preview.py").read_text(encoding="utf-8")
    assert "textvariable=app.mini_3d_telemetry_var" in src
    assert "textvariable=app.mini_3d_footer_var" in src


def test_native_construction_footer_remains_separate():
    src = (ROOT / "caselab_ui" / "mini_3d_preview.py").read_text(encoding="utf-8")
    assert 'mini_3d_footer_var = tk.StringVar(value="Podgląd konstrukcyjny · model wycentrowany")' in src
    assert 'textvariable=app.mini_3d_footer_var' in src


def test_embedded_footer_contains_compact_metrics_and_time():
    js = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")
    assert "Podgląd konstrukcyjny · ${this.meshes.length}b" in js
    assert "${Math.round(this.lastBuildMs)}ms" in js
    assert "${zoom}%" in js
