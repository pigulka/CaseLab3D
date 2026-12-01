"""R9.3A6 — Wizard 2.0 layout integrity.

Prevents visual regressions where independent sections reuse the same Tk grid row
and physically overlap (FRONT/BACK panel sizing, Style, Engine 2.0, right-side
advanced parameters).
"""
from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "caselab_ui" / "wizards" / "new_case_wizard_v2.py"


def _source() -> str:
    return SRC.read_text(encoding="utf-8")


def _helper_rows(parent: str) -> dict[int, list[str]]:
    rows: dict[int, list[str]] = {}
    pat = re.compile(rf"\b(?:add_entry|add_check|add_combo)\({parent},\s*(\d+),")
    for line in _source().splitlines():
        m = pat.search(line)
        if m:
            rows.setdefault(int(m.group(1)), []).append(line.strip())
    return rows


def test_front_back_features_and_engine_have_distinct_grid_rows() -> None:
    src = _source()
    assert 'panel_size_quick.grid(row=5,' in src
    assert 'features.grid(row=6,' in src
    assert 'ttk.Separator(left, orient="horizontal").grid(row=7,' in src
    assert 'row=8, column=0, columnspan=2' in src  # Engine 2.0 heading
    assert 'tech_combo = add_combo(left, 9,' in src


def test_left_helper_controls_do_not_reuse_grid_rows() -> None:
    dup = {row: lines for row, lines in _helper_rows("left").items() if len(lines) > 1}
    assert dup == {}


def test_right_helper_controls_do_not_reuse_grid_rows() -> None:
    dup = {row: lines for row, lines in _helper_rows("right").items() if len(lines) > 1}
    assert dup == {}


def test_advanced_right_column_is_sequential_after_lipo_block() -> None:
    src = _source()
    assert 'add_check(right, 34, "Auto słupki wsuwanej PCB", "slide_posts_auto")' in src
    assert 'add_check(right, 35, "Auto offset PCB ze złączy", "connector_offset_auto")' in src
    assert 'add_entry(right, 66, "Margines słupków od krawędzi PCB", "pcb_post_edge_margin")' in src
