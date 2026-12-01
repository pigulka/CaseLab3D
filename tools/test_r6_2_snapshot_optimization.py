"""R6.2 — snapshot/clone/fingerprint optimization contract.

The suite protects two things simultaneously:
* performance: a warm patch command must not rebuild/fingerprint the full project repeatedly,
* isolation: no cached/private snapshot may leak a mutable reference to callers.
"""
from __future__ import annotations

import copy
import json
import sys
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import caselab_core.command_dispatcher as dispatcher_module
import caselab_core.command_manifest as manifest_module
import caselab_core.shared_api as shared_api_module
from caselab_core.command_dispatcher import ProjectCommandDispatcher
from caselab_core.command_manifest import CommandEnvelope, canonical_project_snapshot
from tools.test_r6_1_performance_benchmark import _complex_project, _make_shared_core_api

R6_1_SHARED_CORE_MEAN_MS = 18.487
TARGET_MAX_MEAN_MS = R6_1_SHARED_CORE_MEAN_MS * 0.80  # minimum 20% gain
PATCH_ITERATIONS = 1000


def _patch_request(project: dict, value: float) -> dict:
    return {
        "project": project,
        "command": "project.patch_params",
        "payload": {"changes": {"case_w": float(value)}},
        "source": "r6.2-contract",
    }


def _instrument_calls(api, project: dict) -> tuple[int, int, dict]:
    """Count all module-local references used by the command path."""
    # Warm the session before measuring one normal command.
    warm = api.dispatch_command(_patch_request(project, float(project.get("case_w", 80.0)) + 0.125))
    current = warm["result"]["snapshot"]

    canonical_original = manifest_module.canonical_project_snapshot
    fingerprint_original = manifest_module.project_fingerprint
    direct_fingerprint_original = manifest_module.fingerprint_canonical_project_snapshot
    counts = {"canonical": 0, "fingerprint": 0}

    def canonical_wrapper(value):
        counts["canonical"] += 1
        return canonical_original(value)

    def fingerprint_wrapper(value):
        counts["fingerprint"] += 1
        return fingerprint_original(value)

    def direct_fingerprint_wrapper(value):
        counts["fingerprint"] += 1
        return direct_fingerprint_original(value)

    with ExitStack() as stack:
        # command_dispatcher imported the functions directly.
        if hasattr(dispatcher_module, "canonical_project_snapshot"):
            stack.enter_context(patch.object(dispatcher_module, "canonical_project_snapshot", side_effect=canonical_wrapper))
        if hasattr(dispatcher_module, "project_fingerprint"):
            stack.enter_context(patch.object(dispatcher_module, "project_fingerprint", side_effect=fingerprint_wrapper))
        if hasattr(dispatcher_module, "fingerprint_canonical_project_snapshot"):
            stack.enter_context(patch.object(dispatcher_module, "fingerprint_canonical_project_snapshot", side_effect=direct_fingerprint_wrapper))
        # shared_api also imported project_fingerprint directly in R6.1.
        if hasattr(shared_api_module, "canonical_project_snapshot"):
            stack.enter_context(patch.object(shared_api_module, "canonical_project_snapshot", side_effect=canonical_wrapper))
        if hasattr(shared_api_module, "project_fingerprint"):
            stack.enter_context(patch.object(shared_api_module, "project_fingerprint", side_effect=fingerprint_wrapper))
        if hasattr(shared_api_module, "fingerprint_canonical_project_snapshot"):
            stack.enter_context(patch.object(shared_api_module, "fingerprint_canonical_project_snapshot", side_effect=direct_fingerprint_wrapper))
        # build_command_result resolves names in command_manifest itself.
        stack.enter_context(patch.object(manifest_module, "canonical_project_snapshot", side_effect=canonical_wrapper))
        stack.enter_context(patch.object(manifest_module, "project_fingerprint", side_effect=fingerprint_wrapper))
        stack.enter_context(patch.object(manifest_module, "fingerprint_canonical_project_snapshot", side_effect=direct_fingerprint_wrapper))

        result = api.dispatch_command(_patch_request(current, float(current.get("case_w", 80.0)) + 0.125))

    return counts["canonical"], counts["fingerprint"], result


class R62SnapshotOptimizationContract(unittest.TestCase):
    def test_01_warm_patch_uses_at_most_two_snapshot_and_fingerprint_passes(self):
        api = _make_shared_core_api()
        canonical_calls, fingerprint_calls, result = _instrument_calls(api, _complex_project())
        self.assertTrue(result["ok"])
        self.assertLessEqual(canonical_calls, 2, f"canonical_project_snapshot calls={canonical_calls}")
        self.assertLessEqual(fingerprint_calls, 2, f"project_fingerprint calls={fingerprint_calls}")

    def test_02_dispatcher_snapshot_and_result_remain_isolated(self):
        project = _complex_project()
        dispatcher = ProjectCommandDispatcher(project)
        result = dispatcher.execute(CommandEnvelope(
            "project.patch_params", {"changes": {"case_w": 91.25}}, source="r6.2-contract"
        ))
        expected_fp = dispatcher.fingerprint
        external = result.snapshot
        external["case_w"] = -9999
        external.setdefault("holes", []).append({"name": "MUTATION-LEAK-PROBE"})
        self.assertEqual(dispatcher.fingerprint, expected_fp)
        self.assertNotEqual(dispatcher.snapshot.get("case_w"), -9999)
        self.assertFalse(any(h.get("name") == "MUTATION-LEAK-PROBE" for h in dispatcher.snapshot.get("holes", [])))

    def test_03_cache_changes_only_after_real_model_change(self):
        project = _complex_project()
        dispatcher = ProjectCommandDispatcher(project)
        original_fp = dispatcher.fingerprint
        same = dispatcher.execute(CommandEnvelope(
            "project.patch_params", {"changes": {"case_w": project["case_w"]}}, source="r6.2-contract"
        ))
        self.assertFalse(same.changed)
        self.assertEqual(dispatcher.fingerprint, original_fp)
        changed = dispatcher.execute(CommandEnvelope(
            "project.patch_params", {"changes": {"case_w": float(project["case_w"]) + 0.5}}, source="r6.2-contract"
        ))
        self.assertTrue(changed.changed)
        self.assertNotEqual(dispatcher.fingerprint, original_fp)
        self.assertEqual(changed.fingerprint, dispatcher.fingerprint)

    def test_04_shared_core_result_isolation_survives_cached_session(self):
        api = _make_shared_core_api()
        project = _complex_project()
        first = api.dispatch_command(_patch_request(project, float(project["case_w"]) + 0.25))
        canonical = copy.deepcopy(first["result"]["snapshot"])
        first["result"]["snapshot"]["case_w"] = -12345
        second = api.dispatch_command(_patch_request(canonical, float(canonical["case_w"]) + 0.25))
        self.assertTrue(second["ok"])
        self.assertNotEqual(second["result"]["snapshot"]["case_w"], -12345)
        self.assertEqual(
            second["result"]["fingerprint"],
            ProjectCommandDispatcher(second["result"]["snapshot"]).fingerprint,
        )

    def test_05_shared_core_1000_patch_params_beats_r6_1_by_twenty_percent(self):
        api = _make_shared_core_api()
        project = _complex_project()
        base_w = float(project.get("case_w", 80.0))
        samples = []
        current = project
        last = None
        for index in range(PATCH_ITERATIONS):
            value = base_w + (0.125 if index % 2 == 0 else 0.250)
            start = time.perf_counter()
            last = api.dispatch_command(_patch_request(current, value))
            samples.append(time.perf_counter() - start)
            current = last["result"]["snapshot"]
        mean_ms = sum(samples) * 1000.0 / len(samples)
        self.assertTrue(last and last["ok"])
        self.assertLess(
            mean_ms,
            TARGET_MAX_MEAN_MS,
            f"R6.2 mean={mean_ms:.3f} ms/op; target<{TARGET_MAX_MEAN_MS:.3f}; baseline={R6_1_SHARED_CORE_MEAN_MS:.3f}",
        )


if __name__ == "__main__":
    unittest.main()
