from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseGateTests(unittest.TestCase):
    def test_z160_version_and_release_smoke(self):
        from caselab_app.version import APP_VERSION

        self.assertEqual(APP_VERSION, "Z160")
        smoke = ROOT / "tools" / "release_smoke_test.py"
        cp = subprocess.run(
            [sys.executable, "-B", str(smoke), "--pytest-gate"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=180,
            check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertIn("OK - Z160 test wydania zakonczony powodzeniem.", cp.stdout + cp.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
