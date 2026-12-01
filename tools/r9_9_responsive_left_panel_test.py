"""R9.9.2 — kontrakty stabilnego Canvas lewego panelu.

Uruchamiany jawnie; nie zmienia historycznej kolekcji test_*.py.
"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from caselab_ui.responsive_layout import ResponsiveLayoutManager
from caselab_ui.responsive_sidebar import (
    SIDEBAR_CONTENT_MIN_WIDTH, SIDEBAR_MIN_WIDTH, SIDEBAR_RATIO_MIN,
    clamp_sidebar_ratio, install_responsive_section,
)
from caselab_runtime.app_ui_infrastructure import _impl_create_scrollable_tab
from caselab_ui.workspace_snapshot import normalize_workspace_snapshot


def _pump(root, rounds=8):
    for _ in range(rounds):
        root.update_idletasks(); root.update(); time.sleep(0.003)


class _Theme:
    def color(self, _key, default): return default


class _DummyApp:
    def __init__(self):
        self.theme_manager = _Theme()
        self._notebook_tab_base_titles = {}
    def _bind_mousewheel_to_canvas(self, _canvas): return None


def test_sidebar_bounds_keep_narrow_panel_without_reflow():
    assert SIDEBAR_MIN_WIDTH == 210
    assert SIDEBAR_RATIO_MIN == 0.12
    assert SIDEBAR_CONTENT_MIN_WIDTH == 190
    assert ResponsiveLayoutManager._clamp_ratio(0.05) == 0.12
    assert clamp_sidebar_ratio(0.80) == 0.46


def test_workspace_snapshot_preserves_narrow_sidebar_ratio():
    snap = normalize_workspace_snapshot({"geometry":"1600x900", "main_sash_ratio":0.13})
    assert snap is not None and snap["main_sash_ratio"] == 0.13


def test_section_adapter_is_noop_and_never_wraps_or_regrids():
    root=tk.Tk(); root.withdraw()
    try:
        host=ttk.LabelFrame(root, text="Parametry")
        host.pack(fill="x")
        label=ttk.Label(host, text="Długi opis", width=20)
        entry=ttk.Entry(host, width=12)
        label.grid(row=0,column=0,sticky="w",padx=4,pady=2)
        entry.grid(row=0,column=1,sticky="w",padx=4,pady=2)
        before=(dict(label.grid_info()), dict(entry.grid_info()), str(label.cget("wraplength")))
        assert install_responsive_section(host) is None
        root.geometry("240x180"); root.deiconify(); _pump(root)
        after=(dict(label.grid_info()), dict(entry.grid_info()), str(label.cget("wraplength")))
        assert before == after
        assert int(entry.grid_info()["row"]) == 0
        assert int(entry.grid_info()["column"]) == 1
    finally:
        root.destroy()


def test_canvas_keeps_standard_compact_panel_without_horizontal_scroll():
    root=tk.Tk(); root.withdraw()
    try:
        root.geometry("300x340")
        nb=ttk.Notebook(root); nb.pack(fill="both",expand=True)
        inner=_impl_create_scrollable_tab(_DummyApp(), nb, "Test")
        section=ttk.LabelFrame(inner,text="Pozycja")
        section.pack(fill="x",padx=2,pady=2)
        label_x=ttk.Label(section,text="X",width=4)
        entry_x=ttk.Entry(section,width=10)
        label_y=ttk.Label(section,text="Y",width=4)
        entry_y=ttk.Entry(section,width=10)
        label_x.grid(row=0,column=0,sticky="w",padx=2,pady=2)
        entry_x.grid(row=0,column=1,sticky="w",padx=2,pady=2)
        label_y.grid(row=0,column=2,sticky="w",padx=2,pady=2)
        entry_y.grid(row=0,column=3,sticky="w",padx=2,pady=2)
        for i in range(24):
            ttk.Label(inner,text=f"Wiersz {i}").pack(anchor="w",padx=2,pady=2)
        root.deiconify(); _pump(root,12)
        canvas=inner._scroll_canvas
        assert inner.winfo_width() >= SIDEBAR_CONTENT_MIN_WIDTH - 2
        assert inner._scroll_horizontal_visible is False
        assert inner._scroll_horizontal.winfo_manager() != "grid"
        assert int(entry_x.grid_info()["row"]) == 0
        assert int(entry_y.grid_info()["row"]) == 0
        bbox=canvas.bbox("all")
        assert bbox is not None and bbox[3] > canvas.winfo_height()
    finally:
        root.destroy()
