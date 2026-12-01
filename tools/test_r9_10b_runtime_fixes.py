"""R9.10B: regresje dla funkcji, które wcześniej po cichu nie działały.

F1 most strzałek Mini3D -> TFT (SimpleNamespace), F2 kalibracja nakrętek HEX
(cos w stopniach), M1 wymuszenie trybu TFT H8, M2 raport korekt
kalibracyjnych (import html), M3 podsumowanie Kreatora 2.0, F4 zgodność
z Pythonem 3.11, F5 import modułu aplikacji przez importlib.
"""
from __future__ import annotations

import ast
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _app_stub_class(**attrs):
    """Klasa atrapy aplikacji, która udaje moduł caselab_app.application."""
    namespace = {"__module__": "caselab_app.application"}
    namespace.update(attrs)
    return type("CaseLabAppStub", (), namespace)


class MiniArrowBridgeTests(unittest.TestCase):
    def test_runtime_command_moves_selected_tft(self):
        import caselab_runtime.app_bootstrap_workspace as bootstrap
        import caselab_runtime.runtime_paths as runtime_paths

        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            calls, errors = [], []

            class Controller:
                def _activate_display_arrow_capture(self, target):
                    calls.append(("capture", target))

                def _primary_tft_moving_enabled(self):
                    return True

            class Stub:
                _closing = False
                preview_selected_element = {"kind": "display", "data": {"target": "tilting_display_flap"}}

                def __init__(self):
                    self.poll = None

                def after(self, _ms, callback):
                    self.poll = callback
                    return 1

                def _get_preview_interaction_controller(self):
                    return Controller()

                def move_selected_preview_element_by_arrow(self, event):
                    calls.append(("move", event.keysym, event.state))
                    return "break"

                def write_log(self, _message):
                    pass

                def log_exception(self, context, exc):
                    errors.append((context, repr(exc)))

            with patch.object(runtime_paths, "web_runtime_dir", return_value=runtime):
                app = Stub()
                bootstrap.install_mini3d_arrow_key_bridge(app)
                time.sleep(0.01)
                (runtime / "desktop_arrow_command.json").write_text(json.dumps({
                    "sequence": time.time_ns(), "updated_at": time.time(),
                    "key": "Left", "shift": True, "ctrl": False,
                }), encoding="utf-8")
                app.poll()

            self.assertEqual(errors, [])
            self.assertIn(("move", "Left", 0x0001), calls)


class CalibrationTests(unittest.TestCase):
    def _controller(self, **attrs):
        from caselab_runtime.calibration_control_center import CalibrationControlCenterController
        return CalibrationControlCenterController(_app_stub_class(**attrs)())

    def test_hex_nut_chamfer_uses_degrees(self):
        ctl = self._controller()
        scad = ctl.build_hex_nut_pocket_test_scad()
        pairs = re.findall(r"cylinder\(d1=([0-9.]+),d2=([0-9.]+),h=0\.6,\$fn=6\)", scad)
        self.assertTrue(pairs, "brak fazy kieszeni w SCAD")
        afs = [float(v) for v in re.findall(r"hex_prism\(([0-9.]+),", scad)]
        self.assertEqual(len(afs), len(pairs))
        for af, (d1, d2) in zip(afs, pairs):
            expected = af / math.cos(math.radians(30))
            self.assertAlmostEqual(float(d2), expected, places=3)
            self.assertAlmostEqual(float(d1), expected + 0.45, places=3)

    def test_full_calibration_suite_without_stl(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctl = self._controller()
            suite_dir, html_path, generated = ctl.generate_full_calibration_suite(
                tmp, [], "Test", {}, 3.0, 4.0, 3, 0.15, 8.0, 6.0, make_stl=False)
            self.assertTrue(html_path.is_file())
            names = [path.name for _title, path, _stl, _status in generated]
            self.assertIn("TEST_NAKRETKI_HEX.scad", names)
            self.assertTrue(all(path.is_file() for _t, path, _s, _st in generated))

    def test_adjustments_report_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            logs = []
            ctl = self._controller(output_dir=Path(tmp), write_log=lambda self, m: logs.append(m),
                                   log_exception=lambda self, ctx, exc: logs.append(("ERR", ctx, repr(exc))))
            row = dict(name="USB <C>", wall="front", category="hole", profile="PLA",
                       correction=0.2, base_w=9.0, base_h=3.2, cur_w=9.2, cur_h=3.4)
            with patch("webbrowser.open"):
                path = ctl.export_calibration_adjustments_report([row])
            self.assertIsNotNone(path, logs)
            text = Path(path).read_text(encoding="utf-8")
            self.assertIn("USB &lt;C&gt;", text)
            self.assertNotIn("ERR", str(logs))


class LegacyTftFlushTests(unittest.TestCase):
    def test_helper_and_both_call_sites(self):
        from caselab_runtime import project_parameters as pp

        class App:
            _z80_last_tft_project_repairs = ("legacy_h7_to_h8",)

        self.assertTrue(pp.project_needs_legacy_tft_flush_mode(App()))
        self.assertFalse(pp.project_needs_legacy_tft_flush_mode(object()))
        source = (ROOT / "caselab_runtime" / "project_parameters.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("project_needs_legacy_tft_flush_mode(self)"), 2)


class WizardSummaryTests(unittest.TestCase):
    def test_wizard_v2_has_no_undefined_refresh_summary(self):
        source = (ROOT / "caselab_ui" / "wizards" / "new_case_wizard_v2.py").read_text(encoding="utf-8")
        called = {node.func.id for node in ast.walk(ast.parse(source))
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertNotIn("refresh_summary", called)
        self.assertIn("update_summary", called)


class AppModuleImportTests(unittest.TestCase):
    def test_app_constants_come_from_application_module(self):
        import caselab_app.application as application
        from caselab_runtime.technical_documentation import TechnicalDocumentationController

        ctl = TechnicalDocumentationController.__new__(TechnicalDocumentationController)
        object.__setattr__(ctl, "app", _app_stub_class()())
        self.assertEqual(ctl._app_constant("APP_VERSION_LABEL"), application.APP_VERSION_LABEL)
        self.assertEqual(ctl._app_constant("PROJECTS_DIR"), application.PROJECTS_DIR)

    def test_no_bare_dunder_import_of_app_module(self):
        offenders = []
        for path in (ROOT / "caselab_runtime").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r"__import__\(([^)]*)\)", text):
                if "fromlist" not in match.group(1):
                    offenders.append(f"{path.relative_to(ROOT)}: {match.group(0)}")
        self.assertEqual(offenders, [])


class Python311CompatibilityTests(unittest.TestCase):
    def test_sources_compile_on_python_311(self):
        exe = shutil.which("python3.11")
        cmd = [exe] if exe else None
        if cmd is None and sys.platform.startswith("win") and shutil.which("py"):
            probe = subprocess.run(["py", "-3.11", "-c", "print(1)"], capture_output=True, text=True)
            cmd = ["py", "-3.11"] if probe.returncode == 0 else None
        if cmd is None:
            self.skipTest("Python 3.11 nie jest zainstalowany")
        targets = [str(ROOT / name) for name in (
            "caselab_app", "caselab_core", "caselab_geometry", "caselab_runtime",
            "caselab_ui", "caselab_tools", "caselab_web_server.py", "CaseLab3D_Z160.pyw")]
        with tempfile.TemporaryDirectory() as tmp:
            # Kompilacja do osobnego katalogu, bez zaśmiecania __pycache__ projektu.
            result = subprocess.run(
                cmd + ["-c", (
                    "import sys, pathlib, py_compile\n"
                    "bad=[]\n"
                    "for t in sys.argv[2:]:\n"
                    "  p=pathlib.Path(t); files=[p] if p.is_file() else sorted(p.rglob('*.py'))\n"
                    "  for f in files:\n"
                    "    try: py_compile.compile(str(f), cfile=sys.argv[1]+'/x.pyc', doraise=True)\n"
                    "    except py_compile.PyCompileError as e: bad.append(str(e).splitlines()[0])\n"
                    "print('\\n'.join(bad)); sys.exit(1 if bad else 0)\n"), tmp] + targets,
                capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_launcher_declares_minimum_python(self):
        text = (ROOT / "CaseLab3D_Z160.pyw").read_text(encoding="utf-8")
        self.assertIn("MIN_PYTHON = (3, 11)", text)
        self.assertLess(text.index("MIN_PYTHON = (3, 11)"), text.index("from caselab_app import application"))


if __name__ == "__main__":
    unittest.main()
