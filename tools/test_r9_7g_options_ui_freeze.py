from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "verification" / "R9_7G_OPTIONS_UI_FREEZE_MANIFEST.json"
SRC = ROOT / "caselab_ui" / "top_status_bar.py"

def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def test_r97g_manifest_matches_manually_accepted_r97f_toolbar():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["release"] == "R9.7G"
    assert data["baseline"] == "R9.7F_OPTIONS_TABS_STABLE_GEOMETRY"
    expected = data["files"]["caselab_ui/top_status_bar.py"]
    # R9.10C: aktualnym punktem odniesienia jest pełny manifest produkcji R9.10.
    r910 = ROOT / "verification" / "R9_10_PRODUCTION_BASELINE.json"
    if r910.is_file():
        baseline = json.loads(r910.read_text(encoding="utf-8"))["production_files"]
        assert _sha256(SRC) == baseline["caselab_ui/top_status_bar.py"]["sha256"]
        return
    assert SRC.stat().st_size == expected["size"]
    assert _sha256(SRC) == expected["sha256"]

def test_r97g_toolbar_keeps_common_geometry_for_all_options_tabs():
    text = SRC.read_text(encoding="utf-8")
    assert "natural = max((measure() for _arrange, measure in page_layouts.values()), default=1)" in text
    assert "stable_height = max(heights.values(), default=120)" in text
    assert "options.configure(width=target_width, height=stable_height)" in text
    assert "height = heights.get(options.select(), 120)" not in text

def test_r97g_flow_layout_uses_real_control_widths_and_wraps_only_when_needed():
    text = SRC.read_text(encoding="utf-8")
    assert "req_w = max(1, child.winfo_reqwidth())" in text
    assert "if x > inset_x and (x - inset_x) + req_w > usable:" in text
    assert "child.place(x=x, y=y)" in text
    assert "cell_width = max(" not in text

def test_r97g_tab_switch_is_geometry_neutral():
    text = SRC.read_text(encoding="utf-8")
    assert 'options.bind("<<NotebookTabChanged>>", fit_options, add="+")' in text
    # Tab change may recompute, but the dimensions must remain common across pages.
    assert "stable_height = max(heights.values(), default=120)" in text
