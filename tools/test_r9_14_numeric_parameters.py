"""R9.14: parametry liczbowe projektu nie mogą przenieść tekstu do SCAD.

Audyt 2026-12-30 (B): 203 z 316 parametrów liczbowych trafiało do SCAD
dosłownie, więc obcy plik projektu mógł wstrzyknąć kod OpenSCAD, a literówka
„12,5” dawała niezrozumiały błąd renderu.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import caselab_web_server as server  # noqa: E402

try:  # silnik bez Tk (od wersji online); w starszych kopiach go nie ma
    from caselab_core import headless_scad_engine  # noqa: E402
except ImportError:  # pragma: no cover
    headless_scad_engine = None
from caselab_core.web_form_defaults import desktop_construction_defaults  # noqa: E402
from caselab_geometry.parameter_contract import numeric_parameter_keys, prepare_geometry_params  # noqa: E402

MARK = "/*R914*/"
NUMERIC_TEXT = re.compile(r"^-?\d+(\.\d+)?$")


def _full_example() -> dict:
    base = json.loads((ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json").read_text(encoding="utf-8"))
    full = dict(desktop_construction_defaults())
    full.update(base)
    return server.prepare_full_project(full)


@unittest.skipIf(headless_scad_engine is None, "brak caselab_core/headless_scad_engine.py")
class NumericParameterInjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._old_engine = getattr(server, "_ENGINE", None)
        server._ENGINE = headless_scad_engine
        cls.full = _full_example()

    @classmethod
    def tearDownClass(cls):
        server._ENGINE = cls._old_engine

    def _generate(self, params: dict) -> str:
        return server.generate_scad_via_core(copy.deepcopy(params), "assembly")

    def test_no_numeric_parameter_reaches_scad_as_text(self):
        keys = [
            k for k, v in self.full.items()
            if (isinstance(v, (int, float)) and not isinstance(v, bool))
            or (isinstance(v, str) and NUMERIC_TEXT.match(v.strip()))
        ]
        self.assertGreater(len(keys), 250)
        leaked = []
        for key in keys:
            params = copy.deepcopy(self.full)
            params[key] = f"{self.full[key]} {MARK}"
            try:
                code = self._generate(params)
            except ValueError:
                continue
            if MARK in code:
                leaked.append(key)
        self.assertEqual(leaked, [], "parametry wstawiane do SCAD bez walidacji")

    def test_valid_project_scad_is_unchanged_by_string_numbers(self):
        # Poprawne liczby zapisane jako tekst (np. z formularza) nadal przechodzą.
        params = copy.deepcopy(self.full)
        params["case_w"] = str(params["case_w"])
        self.assertIn("module", self._generate(params))

    def test_decimal_comma_is_accepted(self):
        params = copy.deepcopy(self.full)
        params["clearance"] = "0,3"
        reference = copy.deepcopy(self.full)
        reference["clearance"] = 0.3
        self.assertEqual(self._generate(params), self._generate(reference))

    def test_error_names_the_field(self):
        params = copy.deepcopy(self.full)
        params["shell_split_z"] = "abc"
        with self.assertRaisesRegex(ValueError, "shell_split_z"):
            self._generate(params)


class SanitizerUnitTests(unittest.TestCase):
    def test_numeric_keys_cover_defaults(self):
        keys = numeric_parameter_keys()
        for key in ("case_w", "pcb_x", "pcb_th", "shell_split_z", "clearance", "battery_lipo_h"):
            self.assertIn(key, keys)

    def test_rejects_non_finite_and_garbage(self):
        for bad in ("nan", "inf", "1e999", "12 mm", "1;cube(9)", [1], {"a": 1}, float("nan")):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    prepare_geometry_params({"pcb_x": bad})

    def test_keeps_valid_values_as_given(self):
        out = prepare_geometry_params({"pcb_x": "12.50", "pcb_y": 3, "pcb_z": " 4 ", "clearance": "0,25"})
        self.assertEqual(out["pcb_x"], "12.50")
        self.assertEqual(out["pcb_y"], 3)
        self.assertEqual(out["pcb_z"], "4")
        self.assertEqual(out["clearance"], 0.25)

    def test_non_numeric_fields_untouched(self):
        out = prepare_geometry_params({"case_shape": "prostokątna", "name": "1 /* x */"})
        self.assertEqual(out["name"], "1 /* x */")


@unittest.skipUnless((ROOT / "online" / "engine-worker.js").is_file(), "brak warstwy online")
class OnlineCspTests(unittest.TestCase):
    def test_build_injects_csp_before_scripts(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import build_online_site as build

        self.assertIn("Content-Security-Policy", build.CSP_META)
        self.assertNotIn("'unsafe-eval'", build.CSP_META)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", build.CSP_META)
        index = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(index, r"<script>(?!\s*</script>)", "skrypty inline łamią CSP")
        self.assertNotRegex(index, r"\son[a-z]+=\"", "atrybuty on* łamią CSP")

    def test_worker_shortens_python_errors(self):
        worker = (ROOT / "online" / "engine-worker.js").read_text(encoding="utf-8")
        self.assertIn("function errorText(err)", worker)
        self.assertIn("error: errorText(err)", worker)


if __name__ == "__main__":
    unittest.main()
