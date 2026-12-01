# -*- coding: utf-8 -*-
"""R9.6A — kontrakty semantyki statusu i informacji zwrotnej UI."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from caselab_runtime.app_status_search import _impl_update_top_status_bar


class _Var:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class _FakeApp:
    def __init__(self, out_dir: Path):
        self.current_project_path = None
        self._last_saved_project_hash = None
        self.top_status_project_var = _Var()
        self.top_status_save_var = _Var()
        self.top_status_png_var = _Var()
        self.top_status_preview_var = _Var()
        self.top_status_stl_var = _Var()
        self.top_status_openscad_var = _Var()
        self.top_status_panel_lid_var = _Var()
        self.top_status_hint_var = _Var()
        self.openscad_path_var = _Var("")
        self._out_dir = Path(out_dir)
        self._png_count = 0
        self._preview_count = 0
        self._scad_path = None
        self._openscad_path = None
        self._legacy_openscad = ""
        self.badge_states = {}

    def _short_file_label_for_status(self, value):
        return value

    def _project_hash_for_status(self):
        return "current"

    def _set_status_badge_color(self, key, state):
        self.badge_states[key] = state

    def get_png_output_category_status(self):
        return {
            "viewset_existing": [object()] * self._png_count,
            "preview_existing": [object()] * self._preview_count,
        }

    def get_latest_scad_file_for_png_bat(self):
        return self._scad_path

    def get_output_dir_safe(self):
        return self._out_dir

    def load_openscad_exe_path(self):
        return self._openscad_path

    def load_openscad_config_data(self):
        return {"openscad_exe": self._legacy_openscad} if self._legacy_openscad else {}

    def get_panel_lid_status_summary(self):
        return "Panele: OK", "ok"

    def update_context_highlight(self):
        return None


class R96AStatusActionFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.app = _FakeApp(self.out)

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_project_is_informational_not_warning(self):
        _impl_update_top_status_bar(self.app)
        self.assertEqual("Zapis: nowy", self.app.top_status_save_var.get())
        self.assertEqual("info", self.app.badge_states["save"])
        self.assertEqual("PNG: niewygenerowane", self.app.top_status_png_var.get())
        self.assertEqual("neutral", self.app.badge_states["png"])
        self.assertEqual("STL: niewygenerowany", self.app.top_status_stl_var.get())
        self.assertEqual("neutral", self.app.badge_states["stl"])
        self.assertIn("Nowy projekt", self.app.top_status_hint_var.get())

    def test_unconfigured_openscad_is_warning_not_failure(self):
        self.app.current_project_path = self.out / "projekt.caselab.json"
        _impl_update_top_status_bar(self.app)
        self.assertEqual("OpenSCAD: niewskazany", self.app.top_status_openscad_var.get())
        self.assertEqual("warn", self.app.badge_states["openscad"])
        self.assertIn("projektowanie działa normalnie", self.app.top_status_hint_var.get())

    def test_invalid_configured_openscad_is_error(self):
        self.app.current_project_path = self.out / "projekt.caselab.json"
        self.app.openscad_path_var.set(str(self.out / "missing" / "openscad.exe"))
        _impl_update_top_status_bar(self.app)
        self.assertEqual("OpenSCAD: ścieżka błędna", self.app.top_status_openscad_var.get())
        self.assertEqual("bad", self.app.badge_states["openscad"])
        self.assertIn("nieprawidłowa", self.app.top_status_hint_var.get())

    def test_existing_scad_without_stl_is_actionable_warning(self):
        self.app.current_project_path = self.out / "projekt.caselab.json"
        scad = self.out / "projekt.scad"
        scad.write_text("cube(1);", encoding="utf-8")
        self.app._scad_path = scad
        _impl_update_top_status_bar(self.app)
        self.assertEqual("STL: brak", self.app.top_status_stl_var.get())
        self.assertEqual("warn", self.app.badge_states["stl"])

    def test_zero_size_stl_is_error(self):
        self.app.current_project_path = self.out / "projekt.caselab.json"
        scad = self.out / "projekt.scad"
        stl = self.out / "projekt.stl"
        scad.write_text("cube(1);", encoding="utf-8")
        stl.write_bytes(b"")
        self.app._scad_path = scad
        _impl_update_top_status_bar(self.app)
        self.assertEqual("STL: błąd", self.app.top_status_stl_var.get())
        self.assertEqual("bad", self.app.badge_states["stl"])

    def test_complete_export_is_green_and_polish_preview_label(self):
        self.app.current_project_path = self.out / "projekt.caselab.json"
        self.app._last_saved_project_hash = "current"
        self.app._png_count = 6
        self.app._preview_count = 1
        scad = self.out / "projekt.scad"
        stl = self.out / "projekt.stl"
        exe = self.out / "openscad.exe"
        scad.write_text("cube(1);", encoding="utf-8")
        stl.write_bytes(b"solid ok")
        exe.write_bytes(b"MZ")
        self.app._scad_path = scad
        self.app._openscad_path = exe
        _impl_update_top_status_bar(self.app)
        self.assertEqual("Zapis: OK", self.app.top_status_save_var.get())
        self.assertEqual("PNG: 6/6", self.app.top_status_png_var.get())
        self.assertEqual("Podgląd: gotowy", self.app.top_status_preview_var.get())
        self.assertEqual("STL: OK", self.app.top_status_stl_var.get())
        self.assertEqual("OpenSCAD: OK", self.app.top_status_openscad_var.get())
        self.assertEqual("Eksport kompletny: PNG 6/6 i STL OK.", self.app.top_status_hint_var.get())
        for key in ("save", "png", "preview", "stl", "openscad"):
            self.assertEqual("ok", self.app.badge_states[key], key)


if __name__ == "__main__":
    unittest.main()
