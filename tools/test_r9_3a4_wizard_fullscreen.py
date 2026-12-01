"""R9.3A4 — Kreator 2.0 otwiera się zmaksymalizowany."""
from pathlib import Path


def test_wizard_requests_maximized_window_after_idle():
    source = (Path(__file__).resolve().parents[1] / "caselab_ui" / "wizards" / "new_case_wizard_v2.py").read_text(encoding="utf-8")
    assert 'def _maximize_wizard_window():' in source
    assert 'win.state("zoomed")' in source
    assert 'win.after_idle(_maximize_wizard_window)' in source


def test_existing_wizard_is_remaximized_when_reopened():
    source = (Path(__file__).resolve().parents[1] / "caselab_ui" / "wizards" / "new_case_wizard_v2.py").read_text(encoding="utf-8")
    assert 'existing.state("zoomed")' in source
