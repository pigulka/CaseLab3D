"""R9.7J: regresja dla latentnych NameError w rzadziej używanych ścieżkach UI/runtime."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TSELF_FILES = [
    "caselab_runtime/print_package.py",
    "caselab_runtime/export_execution_parts/export_presets.py",
    "caselab_runtime/export_execution_parts/stl_selection.py",
]


def _source(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8-sig")


def test_no_tself_typo_remains_in_production_dialog_paths():
    for relative in TSELF_FILES:
        assert "tself." not in _source(relative), f"Pozostał latentny NameError tself w {relative}"


def test_tooltip_identity_checks_use_app_not_undefined_self():
    source = _source("caselab_ui/tooltips.py")
    for attr in (
        "section_position_scale",
        "printer_tolerance_profile_combo",
        "active_surface_context_combo",
        "top_projection_combo",
        "top_grid_step_combo",
        "top_snap_step_combo",
        "preview_pan_mode_combo",
    ):
        assert f'getattr(app, "{attr}", None)' in source
        assert f'getattr(self, "{attr}", None)' not in source


def test_selected_dimension_hole_description_has_no_undefined_override():
    source = _source("caselab_ui/preview/selected_dimension_overlay.py")
    tree = ast.parse(source)
    describe = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_describe")
    names = {node.id for node in ast.walk(describe) if isinstance(node, ast.Name)}
    assert "holes_override" not in names

    # Dynamic smoke: describing a selected hole must work with the project's real holes list.
    import caselab_ui.preview.selected_dimension_overlay as mod

    class App:
        holes = [{"wall": "front", "x": 1.0, "z": 2.0, "w": 6.0, "h": 4.0, "type": "rect"}]
        entries = {}

        @staticmethod
        def get_entry_float(key, default=0.0):
            return default

    out = mod._describe(App(), {"kind": "hole", "data": {"index": 0}})
    assert out and out[0].startswith("OTWÓR")


def test_lid_renderer_defines_display_selected_before_use():
    source = _source("caselab_ui/preview/lid_top_view_renderer.py")
    assert "display_selected = any(" in source
    assert 'fill="#d00000" if display_selected else "#555555"' in source


def test_disabled_preview_uses_literal_tag_not_undefined_name():
    source = _source("caselab_runtime/preview_tools_overlays.py")
    assert 'tags="preview_3d_disabled"' in source
    assert "tags=tag," not in source


def test_project_report_clamp_has_defined_display_center():
    source = _source("caselab_runtime/project_reports.py")
    marker = 'if _flag("lid_display_enabled_var", False):'
    block = source[source.index(marker):source.index("# Ręczne wypukłości/teksty", source.index(marker))]
    assert 'dx = self.get_entry_float("lid_display_x", 0)' in block
    assert 'dy = self.get_entry_float("lid_display_y", 0)' in block
    assert '"docisk/osłona wyświetlacza LID", dx, dy' in block


def test_export_mixins_have_explicit_runtime_dependencies():
    requirements = {
        "caselab_runtime/export_execution_parts/export_presets.py": {"AsyncExportJob", "PrintExportCancelled"},
        "caselab_runtime/export_execution_parts/png_generation.py": {"AsyncExportJob", "PrintExportCancelled"},
        "caselab_runtime/export_execution_parts/process_validation.py": {"PrintExportCancelled", "zlib", "PIL_AVAILABLE"},
    }
    for relative, required in requirements.items():
        source = _source(relative)
        tree = ast.parse(source)
        defined = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                defined.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                defined.update(alias.asname or alias.name for alias in node.names)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name):
                        defined.add(target.id)
        assert required <= defined, f"Brak jawnych zależności w {relative}: {required - defined}"


if __name__ == "__main__":
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
    print("R9.7J rare-path NameError hardening: PASS")
