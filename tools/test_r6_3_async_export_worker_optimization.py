from __future__ import annotations

import inspect
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from caselab_core.async_exporter import AsyncExporter, AsyncExportJob
from caselab_core.artifact_pipeline import ExportArtifactPipeline
from caselab_core.command_manifest import canonical_project_snapshot, project_fingerprint


class _Loop:
    def call_later(self, delay_ms, callback):
        return None


class R63AsyncExportWorkerOptimizationTests(unittest.TestCase):
    def test_async_job_supports_worker_side_prepare_without_blocking_submit(self):
        exporter = AsyncExporter(_Loop())
        started = threading.Event()
        release = threading.Event()
        done = threading.Event()
        try:
            def prepare():
                started.set()
                release.wait(1.0)

            with tempfile.TemporaryDirectory() as td:
                target = Path(td) / "x.stl"
                job = AsyncExportJob(
                    "stl", [["openscad", "-o", str(target), "x.scad"]], target, 1.0,
                    lambda _r: done.set(), prepare=prepare,
                )
                t0 = time.perf_counter()
                exporter.submit(job)
                submit_ms = (time.perf_counter() - t0) * 1000.0
                self.assertLess(submit_ms, 25.0)
                self.assertTrue(started.wait(0.5), "prepare nie wystartował w workerze")
                self.assertFalse(done.is_set(), "submit nie może czekać na ciężkie prepare")
                release.set()
                # Worker may still enter the export command after prepare returns.
                # Wait for the queued job before TemporaryDirectory cleanup so the
                # test cannot race with a late worker-side write/open.
                exporter.queue.join()
        finally:
            release.set()
            exporter.shutdown()
            exporter.worker.join(timeout=2.0)

    def test_prepare_runs_on_export_worker_not_caller_thread(self):
        exporter = AsyncExporter(_Loop())
        caller = threading.get_ident()
        observed = []
        try:
            with tempfile.TemporaryDirectory() as td:
                target = Path(td) / "x.stl"
                def prepare():
                    observed.append(threading.get_ident())
                    raise RuntimeError("stop-after-prepare")
                job = AsyncExportJob(
                    "stl", [["openscad", "-o", str(target), "x.scad"]], target, 1.0,
                    lambda _r: None, prepare=prepare,
                )
                exporter.submit(job)
                exporter.queue.join()
                self.assertTrue(observed)
                self.assertNotEqual(observed[0], caller)
        finally:
            exporter.shutdown()
            exporter.worker.join(timeout=2.0)

    def test_artifact_pipeline_canonicalizes_project_once_per_export(self):
        project = {"name": "R63", "case_w": 70, "case_l": 90, "case_h": 30, "holes": [], "texts": [], "constraints": []}
        with tempfile.TemporaryDirectory() as td:
            pipeline = ExportArtifactPipeline(
                output_root=Path(td) / "out", cache_root=Path(td) / "cache", openscad="openscad",
                scad_generator=lambda _p, _m: "cube([1,1,1]);\n",
                renderer=lambda _cmd, target, _kind: ((target.write_bytes(b"123456789"), 0)[1], "", ""),
            )
            import caselab_core.artifact_pipeline as module
            original = module.canonical_project_snapshot
            calls = 0
            def counted(value):
                nonlocal calls
                calls += 1
                return original(value)
            with mock.patch.object(module, "canonical_project_snapshot", side_effect=counted):
                pipeline.export_profile(project, "TEST")
            self.assertLessEqual(calls, 1, f"projekt kanonizowany {calls} razy")

    def test_artifact_fingerprint_remains_identical_to_public_contract(self):
        project = {"name": "R63", "case_w": 70, "case_l": 90, "case_h": 30, "holes": [], "texts": [], "constraints": []}
        snapshot = canonical_project_snapshot(project)
        expected = project_fingerprint(snapshot)
        with tempfile.TemporaryDirectory() as td:
            pipeline = ExportArtifactPipeline(
                output_root=Path(td) / "out", cache_root=Path(td) / "cache", openscad="openscad",
                scad_generator=lambda _p, _m: "cube([1,1,1]);\n",
                renderer=lambda _cmd, target, _kind: ((target.write_bytes(b"123456789"), 0)[1], "", ""),
            )
            result = pipeline.export_profile(project, "TEST")
        self.assertEqual(result["fingerprint"], expected)

    def test_desktop_stl_and_png_use_worker_side_scad_preparation(self):
        from caselab_runtime.export_execution_parts import export_presets, png_generation
        stl_source = inspect.getsource(export_presets.ExportPresetsMixin.generate_stl_file)
        png_source = inspect.getsource(png_generation.PngGenerationMixin.generate_png_preview_file)
        self.assertIn("prepare=", stl_source)
        self.assertIn("prepare=", png_source)
        self.assertIn("capture_async_scad_generation", stl_source)
        self.assertIn("capture_async_scad_generation", png_source)


if __name__ == "__main__":
    unittest.main()
