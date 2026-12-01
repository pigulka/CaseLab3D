"""R9.12I: podział hardware_tabs.py na caselab_ui/tabs/hardware/*.py."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / "caselab_ui" / "tabs" / "hardware_tabs.py"
PARTS = sorted((ROOT / "caselab_ui" / "tabs" / "hardware").glob("*.py"))


def _defs(path):
    return [n.name for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef)]


def test_every_function_defined_exactly_once():
    names = [name for path in [HW, *PARTS] for name in _defs(path)]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    assert duplicates == []
    assert len(names) >= 215


def test_part_modules_do_not_import_hardware_tabs():
    # Części zależą tylko od _common i od siebie nawzajem - brak cyklu z hardware_tabs.
    for path in PARTS:
        text = path.read_text(encoding="utf-8")
        assert "caselab_ui.tabs.hardware_tabs" not in text.replace("caselab_ui/tabs/hardware_tabs.py", ""), path.name


def test_install_covers_methods_from_parts():
    from caselab_ui.tabs import hardware_tabs

    class Probe:
        pass

    installed = set(hardware_tabs.install_hardware_tab_methods(Probe))
    for expected in (
        "draw_pcb_image_overlay",              # pcb_image
        "apply_universal_enclosure_theme",     # surface_themes
        "setup_child_window_geometry",         # child_windows
        "wrap_selected_compound_preset_around_corner",  # compound_groups
        "edit_selected_switch_module",         # module_editors
        "add_hole_from_preset",                # hardware_tabs
    ):
        assert expected in installed, expected
    assert len(installed) >= 196


def test_configure_pushes_dependencies_into_parts():
    from caselab_ui.tabs import hardware_tabs
    presets = {"R9.12I": {"shape": "circle"}}
    hardware_tabs.configure_hardware_tab_dependencies(
        custom_presets_path="x.json",
        preset_user_plugin_dir="presets/user",
        preset_rejected_report_path="r.txt",
        all_hole_shapes=("circle",),
        hole_presets=presets,
        pil_available=True,
        image_module="IMG",
        image_tk_module="IMGTK",
    )
    for part in hardware_tabs.HARDWARE_PART_MODULES:
        for name, value in (("HOLE_PRESETS", presets), ("PIL_AVAILABLE", True), ("Image", "IMG")):
            if hasattr(part, name):
                assert getattr(part, name) == value, (part.__name__, name)
    assert hardware_tabs.HARDWARE_PART_MODULES[0].Image == "IMG"  # pcb_image używa Image


def test_theme_changes_refresh_mini3d_through_existing_sync():
    """R9.12J: motyw/pancerz/panele odświeżają Mini3D istniejącą metodą."""
    from unittest.mock import Mock
    from caselab_ui.tabs.hardware import surface_themes

    for helper in ("_riveted_theme_after_change", "_edge_armor_after_change", "_panel_seam_after_change"):
        app = Mock(spec=["refresh_holes_tree", "refresh_element_filter_counters", "draw_preview",
                         "schedule_autosave", "schedule_desktop_web_sync"])
        getattr(surface_themes, helper)(app)
        app.schedule_desktop_web_sync.assert_called_once_with(120, force=False)
    source = (ROOT / "caselab_ui" / "tabs" / "hardware" / "surface_themes.py").read_text(encoding="utf-8")
    assert 'for name in ("schedule_desktop_web_refresh"' not in source
