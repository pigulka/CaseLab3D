"""R9.11D: wyjątki pomijane przez program są widoczne w trybie diagnostycznym.

Zamiast `except Exception: pass` moduły zapisują wyjątek na poziomie DEBUG
do loggera ``caselab.swallowed.<moduł>``. Normalnie nic nie jest zapisywane;
URUCHOM_CASELAB_DIAGNOSTYKA.bat (CASELAB_DIAGNOSTIC=1) kieruje je do pliku.
"""
from __future__ import annotations

import logging
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PACKAGES = ("caselab_runtime", "caselab_ui", "caselab_app", "caselab_core", "caselab_geometry", "caselab_tools")
_SILENT = re.compile(r"^([ \t]*)except Exception:[ \t]*(\n\1[ \t]+)?pass[ \t]*$", re.M)


def _production_files():
    for package in PACKAGES:
        yield from sorted((ROOT / package).rglob("*.py"))
    yield ROOT / "caselab_web_server.py"


class SwallowedExceptionTests(unittest.TestCase):
    def test_no_silent_except_pass_in_production_code(self):
        offenders = []
        for path in _production_files():
            text = path.read_text(encoding="utf-8")
            for match in _SILENT.finditer(text):
                offenders.append(f"{path.relative_to(ROOT)}:{text.count(chr(10), 0, match.start()) + 1}")
        self.assertEqual(offenders, [], "użyj _SWALLOWED.debug(..., exc_info=True) zamiast pass")

    def test_logger_is_defined_before_first_use(self):
        for path in _production_files():
            text = path.read_text(encoding="utf-8")
            if "_SWALLOWED.debug" not in text:
                continue
            with self.subTest(path=str(path.relative_to(ROOT))):
                definition = text.find("_SWALLOWED = ")
                self.assertGreaterEqual(definition, 0)
                self.assertLess(definition, text.find("_SWALLOWED.debug"))

    def test_swallowed_exception_is_logged_with_traceback(self):
        from caselab_core import transaction_layer

        class BrokenUi:
            def transaction_status_notifier(self):
                raise RuntimeError("awaria paska statusu")

        with self.assertLogs("caselab.swallowed.caselab_core.transaction_layer", level="DEBUG") as captured:
            transaction_layer._notify_status_change(BrokenUi())
        self.assertEqual(len(captured.records), 1)
        self.assertIn("awaria paska statusu", captured.output[0])
        self.assertIsNotNone(captured.records[0].exc_info)

    def test_silent_by_default(self):
        # Bez trybu diagnostycznego nikt nie konfiguruje loggera: DEBUG jest
        # odrzucany, a pominięty wyjątek nie pojawia się na konsoli ani w pliku.
        logger = logging.getLogger("caselab.swallowed.caselab_core.transaction_layer")
        self.assertFalse(logging.getLogger("caselab.swallowed").handlers)
        self.assertGreater(logger.getEffectiveLevel(), logging.DEBUG)

    def test_web_server_diagnostic_mode_writes_log_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = (
                "import caselab_web_server as w\n"
                "w._configure_swallowed_exception_log()\n"
                "from caselab_core import transaction_layer as t\n"
                "class U:\n"
                "    def transaction_status_notifier(self): raise ValueError('test-diagnostyki')\n"
                "t._notify_status_change(U())\n"
            )
            env = {"CASELAB_DIAGNOSTIC": "1", "CASELAB_APP_DATA_DIR": tmp, "PATH": "",
                   "CASELAB_WEB_RUNTIME_DIR": str(Path(tmp) / "runtime"), "SYSTEMROOT": ""}
            subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, check=True, timeout=120,
                           capture_output=True, text=True)
            log = Path(tmp) / "CaseLab3D_WEB_POMINIETE_WYJATKI.log"
            self.assertTrue(log.is_file())
            content = log.read_text(encoding="utf-8")
            self.assertIn("test-diagnostyki", content)
            self.assertIn("Traceback", content)


if __name__ == "__main__":
    unittest.main()
