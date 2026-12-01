from __future__ import annotations

import tempfile
import unittest
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from unittest.mock import patch

from caselab_runtime.export_execution_parts.export_presets import ExportPresetsMixin


class ReleaseBlockerRegressionTests(unittest.TestCase):
    def _make_reference(self, root: Path, name: str, payload: bytes) -> Path:
        path = root / name
        path.write_bytes(payload)
        return path

    def test_copy_exact_z46_lid_static_helper_uses_io_adapter_without_self(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reference = self._make_reference(root, "z46-reference.stl", b"Z46\x00REFERENCE\n")
            destination = root / "nested" / "lid.stl"

            with patch.object(
                ExportPresetsMixin,
                "_exact_z46_lid_reference_path",
                return_value=reference,
            ):
                returned = ExportPresetsMixin._copy_exact_z46_lid_to(destination)

            self.assertEqual(returned, reference)
            self.assertTrue(destination.is_file())
            self.assertEqual(destination.read_bytes(), reference.read_bytes())

    def test_copy_exact_lid_reference_static_helper_uses_io_adapter_without_self(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reference = self._make_reference(root, "test3-reference.stl", b"TEST3\x00BACK-FLUSH\n")
            destination = root / "nested" / "half_upper.stl"
            params = {"fixture": "test3"}

            with (
                patch(
                    "caselab_runtime.export_execution_parts.export_presets.approved_test3_half_upper_reference_available",
                    return_value=True,
                ),
                patch.object(
                    ExportPresetsMixin,
                    "_approved_test3_half_upper_reference_path",
                    return_value=reference,
                ),
            ):
                returned, label = ExportPresetsMixin._copy_exact_lid_reference_to(params, destination)

            self.assertEqual(returned, reference)
            self.assertEqual(label, "TEST3 BACK-FLUSH")
            self.assertTrue(destination.is_file())
            self.assertEqual(destination.read_bytes(), reference.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
