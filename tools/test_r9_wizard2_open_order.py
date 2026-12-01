"""Regresja: Kreator 2.0 nie może wywołać update_summary przed jego definicją."""
from pathlib import Path


def test_initial_selector_refresh_happens_after_update_summary_definition():
    source = (Path(__file__).resolve().parents[1] / "caselab_ui" / "wizards" / "new_case_wizard_v2.py").read_text(encoding="utf-8")
    marker_def = "    def update_summary(*_args):"
    marker_refresh = "    _refresh_simple_motif(reset_surfaces=False)"
    def_pos = source.index(marker_def)
    refresh_positions = []
    start = 0
    while True:
        pos = source.find(marker_refresh, start)
        if pos < 0:
            break
        refresh_positions.append(pos)
        start = pos + 1
    assert refresh_positions, "Brak inicjalizacji selektora PRESET/MOTYW/STYL"
    assert min(refresh_positions) > def_pos, (
        "_refresh_simple_motif() uruchamia update_summary(); inicjalizacja musi nastąpić "
        "dopiero po zdefiniowaniu update_summary()."
    )
