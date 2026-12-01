"""R3.5 Safety-Net: bitowa zgodność wydzielonego generatora otworów."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_geometry import scad_generation
from caselab_geometry import scad_holes

EXPECTED_FIXTURE_SHA256 = "834e5ddb3273d83cdc37d6fa75cbd86d71ecc0a513e09a5a1940f30b93b39cd3"


def _hash_mapping(value: dict[str, str]) -> str:
    payload = "\n@@\n".join(f"{key}={value[key]}" for key in sorted(value))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class HolesExtractionContractTests(unittest.TestCase):
    def test_scad_generation_reexports_extracted_function(self) -> None:
        self.assertIs(scad_generation.holes_to_scad, scad_holes.holes_to_scad)

    def test_full_project_holes_output_remains_bit_identical(self) -> None:
        fixture_path = PROJECT_ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json"
        params = json.loads(fixture_path.read_text(encoding="utf-8"))
        holes = params.get("holes") or params.get("hole_items") or []
        result = scad_holes.holes_to_scad(holes, params)
        self.assertEqual(_hash_mapping(result), EXPECTED_FIXTURE_SHA256)


if __name__ == "__main__":
    unittest.main(verbosity=2)
