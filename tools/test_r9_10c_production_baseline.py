"""R9.10C: kod produkcyjny musi odpowiadać manifestowi R9.10.

Po świadomej zmianie produkcji uruchom:
    python -m caselab_tools.production_baseline --write
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from caselab_tools import production_baseline as pb  # noqa: E402


def test_baseline_exists_and_is_consistent():
    data = json.loads(pb.BASELINE_PATH.read_text(encoding="utf-8"))
    assert data["schema"] == 1
    assert data["release"] == "R9.10"
    assert data["production_file_count"] == len(data["production_files"]) >= 300


def test_production_tree_matches_baseline():
    diff = pb.compare(ROOT)
    assert diff == {"changed": [], "missing": [], "unexpected": []}, diff


def test_user_state_is_not_frozen():
    files = json.loads(pb.BASELINE_PATH.read_text(encoding="utf-8"))["production_files"]
    for rel in files:
        assert not rel.endswith(("caselab3d_config.json", "caselab_web_config.json")), rel
        assert ".bak" not in rel, rel
        assert not rel.startswith(("web/runtime/", "presets/user/", "projekty/", "output/")), rel
