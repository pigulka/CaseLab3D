# -*- coding: utf-8 -*-
"""R9.6B — kontrakty proporcji i gęstości produkcyjnego UI."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class R96BUILayoutProportionPolishTests(unittest.TestCase):
    def test_embedded_mini3d_sync_is_compact_single_line(self):
        html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
        self.assertIn("body.embedded #sync", html)
        self.assertRegex(html, r"body\.embedded #sync\{[^}]*font-size:9px")
        self.assertRegex(html, r"body\.embedded #sync\{[^}]*white-space:nowrap")
        self.assertRegex(html, r"body\.embedded #sync\{[^}]*text-overflow:ellipsis")

    def test_embedded_exact_status_uses_compact_summary_with_full_tooltip(self):
        html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
        self.assertIn("function compactPartStateText", html)
        self.assertIn("embeddedMode?compactPartStateText(d):fullDetail", html)
        self.assertIn("sync.title=fullDetail", html)

    def test_embedded_controls_use_compact_density(self):
        html = (ROOT / "web" / "desktop_viewer.html").read_text(encoding="utf-8")
        self.assertIn("font-size:10px;line-height:1.15;padding:2px 3px", html)
        self.assertIn("width:12px;height:12px", html)

    def test_global_ttk_controls_share_balanced_padding(self):
        source = (ROOT / "caselab_ui" / "theme_manager.py").read_text(encoding="utf-8")
        self.assertIn('style.configure("TButton",', source)
        self.assertIn('padding=(7, 4)', source)
        self.assertIn('style.configure("TEntry",', source)
        self.assertIn('padding=(5, 3)', source)
        self.assertIn('style.configure("TCombobox",', source)
        self.assertIn('padding=(4, 2)', source)

    def test_mini3d_native_toolbar_has_dedicated_compact_styles(self):
        theme = (ROOT / "caselab_ui" / "theme_manager.py").read_text(encoding="utf-8")
        toolbar = (ROOT / "caselab_ui" / "mini_3d_toolbar.py").read_text(encoding="utf-8")
        self.assertIn('Mini3D.Tool.TButton', theme)
        self.assertIn('Mini3D.Tool.TMenubutton', theme)
        self.assertIn('style="Mini3D.Tool.TButton"', toolbar)
        self.assertIn('style="Mini3D.Tool.TMenubutton"', toolbar)

    def test_left_navigation_uses_compact_but_readable_spacing(self):
        source = (ROOT / "caselab_ui" / "tab_navigation_bar.py").read_text(encoding="utf-8")
        self.assertIn('padding=(10, 8)', source)
        self.assertIn('font=("Segoe UI", 9)', source)
        self.assertIn('padx=9, pady=5', source)


if __name__ == "__main__":
    unittest.main()
