"""R9.11A (M4): niepełne projekty (szablony, /api/default-project, klienci
API) generują SCAD zamiast kończyć się KeyError, a pełne projekty i
generatory z własnymi wartościami domyślnymi pozostają bez zmian.
"""
from __future__ import annotations

import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import caselab_web_server as web  # noqa: E402
from caselab_core import web_form_defaults as wfd  # noqa: E402
from caselab_core.default_project import BLANK_OPTIONAL_FEATURE_FLAGS  # noqa: E402

TEMPLATES = sorted((ROOT / "templates").glob("*.caselab.json"))
PARTS = ("body", "lid", "assembly")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class FormDefaultsTests(unittest.TestCase):
    def test_always_sent_fields_have_form_defaults(self):
        ids = wfd.always_sent_field_ids()
        defaults = wfd.web_form_defaults()
        self.assertGreaterEqual(len(ids), 60)
        self.assertEqual([i for i in ids if i not in defaults], [])
        self.assertIsInstance(defaults["shell_split_z"], (int, float))
        self.assertIsInstance(defaults["pcb_enabled"], bool)
        self.assertIsInstance(defaults["front_panel_mount"], str)

    def test_desktop_defaults_keep_optional_modules_off(self):
        data = wfd.desktop_construction_defaults()
        self.assertGreaterEqual(len(data), 300)
        self.assertIn("shell_upper_top_th", data)
        for flag in BLANK_OPTIONAL_FEATURE_FLAGS:
            if flag in data:
                self.assertIs(data[flag], BLANK_OPTIONAL_FEATURE_FLAGS[flag], flag)
        self.assertFalse(any(key.endswith("_scad") for key in data))

    def test_feature_flags_are_never_switched_on_by_filling(self):
        for flag in ("pcb_enabled", "pcb_board_enabled", "battery_lipo_enabled", "tilting_display_enabled"):
            found, value = wfd.required_parameter_default(flag)
            self.assertTrue(found, flag)
            self.assertIs(value, False, flag)


class ScadGenerationTests(unittest.TestCase):
    def test_every_template_generates_every_part(self):
        self.assertGreaterEqual(len(TEMPLATES), 8)
        for path in TEMPLATES:
            for part in PARTS:
                with self.subTest(template=path.name, part=part):
                    scad = web.generate_scad_via_core(_load(path), part)
                    self.assertIn("module", scad)

    def test_default_project_from_api_generates(self):
        scad = web.generate_scad_via_core(json.loads(json.dumps(web.DEFAULT_PROJECT)), "assembly")
        self.assertIn("module", scad)

    def test_complete_project_is_never_filled(self):
        project = _load(ROOT / "verification" / "TEST3_Z115_VARIANT_BASE.caselab.json")

        def forbidden(key):
            raise AssertionError(f"pełny projekt nie powinien być uzupełniany: {key}")

        with patch.object(web, "required_parameter_default", side_effect=forbidden):
            for part in PARTS:
                web.generate_scad_via_core(dict(project), part)

    def test_round_template_keeps_its_own_split_height(self):
        filled = []
        original = web.required_parameter_default

        def spy(key):
            filled.append(key)
            return original(key)

        project = _load(ROOT / "templates" / "07_okragle_pudelko_60mm.caselab.json")
        self.assertNotIn("shell_split_z", project)
        with patch.object(web, "required_parameter_default", side_effect=spy):
            web.generate_scad_via_core(project, "assembly")
        self.assertNotIn("shell_split_z", filled)

    def test_unknown_missing_key_is_still_reported(self):
        engine = web.load_desktop_engine()

        def broken(params, part):
            raise KeyError("parametr_ktorego_nie_ma_nigdzie")

        with patch.object(engine, "generate_scad", side_effect=broken):
            with self.assertRaises(KeyError):
                web.generate_full_scad(dict(web.DEFAULT_PROJECT), "body")


class DesktopDefaultsDriftTests(unittest.TestCase):
    """Plik desktop_construction_defaults.json musi odpowiadać desktopowi."""

    def test_stored_defaults_match_fresh_desktop_project(self):
        try:
            import tkinter
            tkinter.Tk().destroy()
        except Exception as exc:  # pragma: no cover - zależne od środowiska
            self.skipTest(f"Tk niedostępny: {exc}")
        from caselab_tools import export_desktop_defaults as exporter

        # Start aplikacji zapisuje konfigurację; test nie może jej zmieniać.
        saved = {}
        for name in ("caselab3d_config.json", "caselab3d_config.backup.json"):
            path = ROOT / name
            if path.is_file():
                saved[path] = path.read_bytes()
        try:
            fresh = exporter.collect_desktop_defaults()
        finally:
            for path, data in saved.items():
                path.write_bytes(data)
            for name in ("caselab3d_config.json", "caselab3d_config.backup.json"):
                path = ROOT / name
                if path not in saved and path.exists():
                    path.unlink()
        stored = wfd.desktop_construction_defaults()
        diff = sorted(k for k in set(stored) | set(fresh) if stored.get(k) != fresh.get(k))
        self.assertEqual(diff, [], "uruchom: python -m caselab_tools.export_desktop_defaults")


if __name__ == "__main__":
    unittest.main()
