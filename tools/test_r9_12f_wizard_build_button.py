"""R9.12F: przycisk „Wykonaj obudowę” w Kreatorze 2.0."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "caselab_ui" / "wizards" / "new_case_wizard_v2.py").read_text(encoding="utf-8")


def _function(name):
    for node in ast.walk(ast.parse(SRC)):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(name)


def test_build_button_is_in_wizard_button_bar():
    assert 'text="Wykonaj obudowę", command=apply_wizard_and_build' in SRC


def test_apply_wizard_reports_success_explicitly():
    returns = [n for n in ast.walk(_function("apply_wizard")) if isinstance(n, ast.Return)]
    assert any(isinstance(r.value, ast.Constant) and r.value.value is True for r in returns)


def test_export_starts_only_after_successful_apply():
    body = ast.get_source_segment(SRC, _function("apply_wizard_and_build"))
    assert "if apply_wizard() is not True:" in body
    assert body.index("apply_wizard()") < body.index("generate_stl_file")
    assert "app.after(" in body


def test_wizard_fits_windows_work_area_after_zoom():
    from caselab_ui.window_geometry import (
        WindowBounds, fit_geometry_to_work_area, window_overflows_work_area,
    )
    work = WindowBounds(0, 0, 1389, 820)  # 868 px ekranu - pasek zadań 48 px
    # Okno "zoomed" na całą wysokość ekranu: klient od y=31 do 868.
    assert window_overflows_work_area(root_x=0, root_y=31, width=1389, height=837, work=work)
    # Poprawnie zmaksymalizowane okno mieści się w obszarze roboczym.
    assert not window_overflows_work_area(root_x=0, root_y=31, width=1389, height=789, work=work)
    assert fit_geometry_to_work_area(work, border=8, title=31) == "1373x781+0+0"


def test_wizard_maximize_schedules_work_area_fit():
    body = ast.get_source_segment(SRC, _function("_maximize_wizard_window"))
    assert body.count("win.after(150, _fit_wizard_into_work_area)") == 2
    assert 'win.state("zoomed")' in body
    assert "app._wizard2_fit_work_area = _fit_wizard_into_work_area" in SRC
