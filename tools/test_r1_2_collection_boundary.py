from __future__ import annotations

import configparser
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
# R9.10C: dolna granica kolekcji (R9.9.3B miał 646 testów).
MIN_NATIVE_TESTS = 646

HELPER_SCRIPTS = (
    "tools/test_z131_app_routing.py",
    "tools/test_z132_hole_dimensions.py",
    "tools/test_z133_circle_lifecycle.py",
    "tools/test_z156_display_export_contract.py",
    "tools/test_z158_text_alias_merge.py",
    "tools/test_z160_split_display_stl.py",
)


class PytestCollectionBoundaryTests(unittest.TestCase):
    def test_pytest_ini_declares_tools_boundary_and_ignores_legacy_helpers(self):
        ini_path = ROOT / "pytest.ini"
        self.assertTrue(ini_path.is_file(), "R1.2 requires an explicit pytest.ini at project root")

        config = configparser.ConfigParser()
        config.read(ini_path, encoding="utf-8")
        self.assertIn("pytest", config)
        section = config["pytest"]
        self.assertEqual(section.get("testpaths", "").split(), ["tools"])
        patterns = section.get("python_files", "").split()
        self.assertEqual(patterns, ["test_r*.py", "test_z*.py"])
        addopts = section.get("addopts", "")
        for rel in HELPER_SCRIPTS:
            self.assertIn(f"--ignore={rel}", addopts)
        filters = section.get("filterwarnings", "")
        self.assertIn("ast\\.Num is deprecated", filters)

    def test_release_gate_is_native_and_checks_z160_before_smoke(self):
        gate = TOOLS / "test_r1_2_release_gate.py"
        self.assertTrue(gate.is_file(), "release smoke must be represented by a native pytest gate")
        source = gate.read_text(encoding="utf-8")
        self.assertIn("APP_VERSION", source)
        self.assertIn('"Z160"', source)
        self.assertIn("release_smoke_test.py", source)
        self.assertIn("subprocess.run", source)
        self.assertIn("--pytest-gate", source)
        smoke_source = (TOOLS / "release_smoke_test.py").read_text(encoding="utf-8")
        self.assertIn("--pytest-gate", smoke_source)

    def test_collect_only_is_clean_and_exactly_225(self):
        # Historical R1.2 node id is retained for baseline continuity;
        # R1.3 adds three safety-net tests (228); R2.1 adds three IPC integration contracts (231); R2.2 adds five Mini3D EXACT lifecycle contracts (236); R2.3 adds five process consolidation contracts (241); R3.1 adds five async-exporter boundary contracts (246); R3.2 adds five public-boundary contracts (251); R3.3 adds five geometry-interface contracts (256); R4.1 adds five controller/state contracts (261); R4.2 adds five hardware-tabs boundary contracts (266); R4.3 adds five wizard/hardware contracts (271); R4.4 adds five preview/preset decoupling contracts (276); R5.1 adds five Web API diagnostic contracts (281); R5.2 adds five Web route decoupling contracts (286); R5.3 adds five frontend state/event contracts (291); R6.1 adds five performance/memory baseline contracts (296); R6.2 adds five snapshot/fingerprint optimization contracts (301); R6.3 adds five async-export/worker optimization contracts (306); R8.1 adds five dimension-editing UX contracts (311); R8.2 adds five Smart Placement contracts (316); R8.3 adds five Fast Preset Management contracts (321); R9 safety/UX contracts add 79 tests through R9.2B (400); R9.3 adds 142 contracts through R9.3D14 (542); R9.4C adds 6 frozen Future1 interaction regression contracts (548); R9.5A adds 6 startup/first-render reliability contracts (554); R9.5B adds 8 cold-start native attach barrier contracts (562); R9.6A adds 6 production status/action-feedback contracts (568); R9.6B adds 6 UI layout/proportion contracts (574); R9.6C adds 6 final workspace balance contracts (580); R9.6D adds 6 responsive-left-panel contracts (586); R9.6E adds 6 Mini3D progress-panel alignment contracts (592); R9.6N adds 4 accepted vertical-alignment contracts (596); R9.7A adds 6 release-candidate UI freeze contracts (602); R9.7B adds 6 final-release audit contracts (608); R9.7C adds 1 compact-options ergonomics contract (609); R9.7F adds 2 stable-options-geometry contracts (611); R9.7G adds 4 options UI freeze contracts (615); R9.7H adds 3 project-release runtime regression contracts (618); R9.7I adds 3 runtime namespace hardening contracts (621); R9.7J adds 7 rare-path NameError hardening contracts (628); R9.7K adds 5 Tk parent-proxy contracts (633); R9.7L adds 5 ttk export-dialog namespace/runtime contracts (638); R9.7M adds 2 audit-report namespace regression contracts (640).
        cp = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        output = cp.stdout + cp.stderr
        self.assertEqual(cp.returncode, 0, output)
        # R9.10C: stała liczba testów psuła bramkę przy każdym nowym etapie.
        # Pilnujemy dolnej granicy (żaden plik testów nie znika z kolekcji).
        match = re.search(r"(\d+) tests collected", output)
        self.assertIsNotNone(match, output)
        self.assertGreaterEqual(int(match.group(1)), MIN_NATIVE_TESTS, output)
        self.assertNotIn("release_smoke_test.py::", output)
        self.assertNotIn("warnings summary", output.lower())
        for rel in HELPER_SCRIPTS:
            self.assertNotIn(rel + "::", output)

    def test_r7_8_does_not_spawn_r7_3_as_a_nested_test_runner(self):
        source = (TOOLS / "test_r7_8_responsive_viewport.py").read_text(encoding="utf-8")
        self.assertNotIn(
            'str(ROOT / "tools" / "test_r7_3_event_gateway.py")',
            source,
            "R7.3 belongs to the canonical pytest collection and must not be spawned again by R7.8",
        )

    def test_legacy_http_tests_use_synchronized_server_helper(self):
        helper = TOOLS / "_pytest_server_helpers.py"
        self.assertTrue(helper.is_file(), "R1.2 needs a synchronized HTTP-server test helper")
        helper_source = helper.read_text(encoding="utf-8") if helper.is_file() else ""
        self.assertIn("serve_forever", helper_source)
        self.assertIn("started.wait", helper_source)
        z135 = (TOOLS / "test_z135_integrity.py").read_text(encoding="utf-8")
        self.assertIn("def run_job(self, scripts, timeout=8", z135)
        self.assertIn("0.1", z135, "the intentional timeout regression must remain strict")
        server_tests = (
            "test_r5_1_web_api_contract.py",
            "test_r5_2_web_route_decoupling.py",
            "test_r7_3_event_gateway.py",
            "test_r7_4_js_decoupling.py",
            "test_r7_5_advanced_geometry_ui.py",
            "test_r7_6_export_parity.py",
            "test_r7_7_parity_verification.py",
            "test_z136_web_ports.py",
            "test_z137_web_server.py",
        )
        for rel in server_tests:
            source = (TOOLS / rel).read_text(encoding="utf-8")
            self.assertIn("start_server_thread", source, rel)
            self.assertNotRegex(source, r"threading\.Thread\(target=.*serve_forever", rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
