"""R9.13: poprawki z audytu 2026-12-30 (C, A, D).

C – XSS przez ``text_items[].wall`` w edytorze tekstów (web/app.js).
A – metoda ``enclosure_selector_from_theme`` wołała samą siebie.
D – zduplikowane klucze w słowniku podpowiedzi.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _js_function(source: str, name: str) -> str:
    match = re.search(r"^function " + re.escape(name) + r"\(.*$", source, re.M)
    if not match:
        raise AssertionError(f"brak funkcji {name} w web/app.js")
    return match.group(0)


class TextWallXssTests(unittest.TestCase):
    def setUp(self):
        self.app_js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")

    def test_text_wall_label_escapes_unknown_walls(self):
        line = _js_function(self.app_js, "textWallLabel")
        self.assertIn("engEsc(", line)

    def test_snapshot_id_is_escaped(self):
        self.assertNotIn('data-snapshot-id="${x.id}"', self.app_js)

    @unittest.skipUnless(shutil.which("node"), "brak node")
    def test_text_wall_label_runtime(self):
        script = "\n".join([
            _js_function(self.app_js, "engEsc"),
            _js_function(self.app_js, "textWallLabel"),
            "const evil = '<img src=x onerror=&#x61;lert(1)>';",
            "console.log(JSON.stringify([textWallLabel('front'), textWallLabel(evil), textWallLabel('')]));",
        ])
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
        front, evil, empty = json.loads(out)
        self.assertEqual(front, "FRONT")
        self.assertNotIn("<", evil)
        self.assertNotIn(">", evil)
        self.assertEqual(empty, "—")


class EnclosureSelectorRecursionTests(unittest.TestCase):
    def test_method_delegates_to_core(self):
        from caselab_core import enclosure_theme_system as core
        from caselab_ui.tabs.hardware import surface_themes

        theme = next(iter(core._THEMES))
        expected = core.selector_from_theme(theme)
        got = surface_themes.enclosure_selector_from_theme(object(), theme)
        self.assertEqual(got, expected)
        self.assertTrue(got.get("preset"))


class TooltipDuplicateKeyTests(unittest.TestCase):
    FILES = (
        "caselab_ui/tooltips.py",
    )

    def test_no_duplicate_literal_keys(self):
        for rel in self.FILES:
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Dict):
                    continue
                keys = [k.value for k in node.keys if isinstance(k, ast.Constant)]
                dups = sorted({k for k in keys if keys.count(k) > 1})
                self.assertEqual(dups, [], f"{rel}:{node.lineno} zdublowane klucze")


if __name__ == "__main__":
    unittest.main()
