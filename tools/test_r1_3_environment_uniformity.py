from __future__ import annotations

import configparser
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
PYTEST_INI = ROOT / "pytest.ini"
CWD_PROBE = TOOLS / "test_r1_reactive_ui_bridge_boundary.py"
ENV_PROBE_KEY = "CASELAB_R1_3_ENV_LEAK_PROBE"
MIN_NATIVE_TESTS = 646  # R9.10C: dolna granica zamiast stałej liczby (R9.9.3B: 646).


def _sanitized_env() -> dict[str, str]:
    """Return a predictable subprocess environment for pytest probes."""

    env = dict(os.environ)
    # Test discovery and CaseLab test behavior must not depend on user/session
    # overrides from the shell running the suite.
    for name in (
        "PYTHONPATH",
        "PYTEST_ADDOPTS",
        "PYTEST_PLUGINS",
        "CASELAB_OPENSCAD",
        "OPENSCAD",
        "OPENSCAD_EXE",
        ENV_PROBE_KEY,
    ):
        env.pop(name, None)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return env


class EnvironmentUniformityTests(unittest.TestCase):
    def test_zero_warnings_policy_is_strict_with_only_documented_production_exception(self):
        """New warnings are errors; only the frozen ast.Num debt may be ignored."""

        config = configparser.ConfigParser()
        config.read(PYTEST_INI, encoding="utf-8")
        filters = [
            line.strip()
            for line in config["pytest"].get("filterwarnings", "").splitlines()
            if line.strip()
        ]

        self.assertIn("error", filters, "R1.3 requires warnings-as-errors by default")
        self.assertEqual(
            1,
            sum("ast\\.Num is deprecated" in line for line in filters),
            "Only the documented read-only production deprecation may be suppressed",
        )

    def test_cwd_probe_passes_from_external_working_directory(self):
        """A representative path-sensitive test must not rely on process CWD."""

        with tempfile.TemporaryDirectory(prefix="caselab_r13_cwd_") as foreign_cwd:
            cp = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", str(CWD_PROBE)],
                cwd=foreign_cwd,
                env=_sanitized_env(),
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )

        output = cp.stdout + cp.stderr
        self.assertEqual(cp.returncode, 0, output)
        self.assertIn("1 passed", output)
        self.assertNotIn("warning", output.lower())

    def test_environment_isolation_guard_and_r1_2_collection_are_preserved(self):
        """Direct os.environ writes cannot leak to the next test in the same process."""

        conftest = TOOLS / "conftest.py"
        self.assertTrue(conftest.is_file(), "R1.3 requires a tools/conftest.py environment guard")

        # R1.3a: every HTTP test server must use the same bounded teardown.
        # A direct server.shutdown() can wait forever if serve_forever() or a
        # request handler is in an unexpected lifecycle state.
        helper_source = (TOOLS / "_pytest_server_helpers.py").read_text(encoding="utf-8")
        self.assertIn("def stop_server_thread", helper_source)
        self.assertIn("shutdown_done.wait", helper_source)
        self.assertIn("thread.join", helper_source)

        conftest_source = conftest.read_text(encoding="utf-8")
        self.assertIn("CUA_DD_", conftest_source)
        self.assertIn("PYTHONSTARTUP", conftest_source)
        self.assertIn("PYTEST_ADDOPTS", conftest_source)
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
            self.assertIn("stop_server_thread", source, rel)


        # Run a two-test probe below tools/ so it inherits the real conftest.
        # The first test deliberately leaks an env var; the second must still
        # observe a clean environment if the guard is working correctly.
        with tempfile.TemporaryDirectory(prefix="_r13_env_probe_", dir=TOOLS) as probe_dir:
            probe_path = Path(probe_dir) / "test_r1_3_env_probe.py"
            probe_path.write_text(
                textwrap.dedent(
                    f"""
                    import os

                    KEY = {ENV_PROBE_KEY!r}

                    def test_01_direct_environment_mutation():
                        os.environ[KEY] = "leaked"

                    def test_02_environment_is_restored_before_next_test():
                        assert KEY not in os.environ
                    """
                ),
                encoding="utf-8",
            )
            cp = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", str(probe_path)],
                cwd=ROOT,
                env=_sanitized_env(),
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )

        output = cp.stdout + cp.stderr
        self.assertEqual(cp.returncode, 0, output)
        self.assertIn("2 passed", output)
        self.assertNotIn("warning", output.lower())

        collected = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=ROOT,
            env=_sanitized_env(),
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        collection_output = collected.stdout + collected.stderr
        self.assertEqual(collected.returncode, 0, collection_output)
        match = re.search(r"(\d+) tests collected", collection_output)
        self.assertIsNotNone(match, collection_output)
        self.assertGreaterEqual(int(match.group(1)), MIN_NATIVE_TESTS, collection_output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
