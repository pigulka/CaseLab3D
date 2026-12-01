from __future__ import annotations

import inspect
import unittest

from caselab_core.artifact_pipeline import ExportArtifactPipeline
from caselab_core.async_exporter import AsyncExporter
from caselab_runtime.export_execution_parts.export_presets import ExportPresetsMixin
from caselab_runtime.export_execution_parts.process_validation import ProcessValidationMixin
from caselab_runtime.openscad_runtime import OpenScadRuntimeController
from caselab_runtime.print_package import PrintPackageController


class R23ArtifactPipelineProcessConsolidationTests(unittest.TestCase):
    """R2.3 contract: all managed OpenSCAD render paths share one runner lifecycle."""

    def test_artifact_pipeline_render_uses_polled_tree_safe_runner(self):
        source = inspect.getsource(ExportArtifactPipeline._render_cli)
        async_source = inspect.getsource(AsyncExporter._run_command)
        self.assertIn("run_polled_capture", source)
        self.assertNotIn("process_runner.run(", source)
        self.assertIn("run_polled_capture", async_source)
        self.assertNotIn(".popen(", async_source)

    def test_quiet_runtime_export_no_longer_owns_popen_lifecycle(self):
        source = inspect.getsource(ProcessValidationMixin._run_process_quiet_safe)
        self.assertNotIn("subprocess.Popen(", source)
        self.assertIn("scad_process_runner.run_polled_capture", source)

    def test_exact_cache_worker_no_longer_owns_popen_lifecycle(self):
        source = inspect.getsource(ExportPresetsMixin._run_exact_cache_worker)
        self.assertNotIn("subprocess.Popen(", source)
        self.assertIn("scad_process_runner.run_polled_capture", source)

    def test_print_package_progress_no_longer_owns_popen_lifecycle(self):
        source = inspect.getsource(PrintPackageController._run_process_with_print_progress)
        self.assertNotIn("subprocess.Popen(", source)
        self.assertIn("scad_process_runner.run_polled_capture", source)

    def test_runtime_openscad_probes_use_shared_runner_boundary(self):
        manifold_source = inspect.getsource(ProcessValidationMixin.openscad_supports_manifold_backend)
        runtime_source = inspect.getsource(OpenScadRuntimeController.get_openscad_runtime_info)
        self.assertNotIn("subprocess.run(", manifold_source)
        self.assertNotIn("subprocess.run(", runtime_source)
        self.assertIn("scad_process_runner.run", manifold_source)
        self.assertIn("scad_process_runner.run", runtime_source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
