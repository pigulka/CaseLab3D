"""R5.1 Safety-Net: kontrakt pipeline'u eksportu CaseLab 3D.

Test charakterystyki istniejącej architektury R4.4. Nie uruchamia Tkintera,
OpenSCAD ani zewnętrznych procesów. Zamraża zachowanie na rzeczywistych
entry-pointach runtime:

* PrintPackageController — deterministyczny staging i struktura paczki,
* ScadOpenScadMixin — propagacja export_mode i profilu jakości F6,
* PngGenerationMixin — deterministyczny zestaw sześciu rzutów assembly,
* ProcessValidationMixin — kod błędu OpenSCAD oraz propagacja timeoutu.

R5.1 nie wymaga żadnej zmiany kodu produkcyjnego.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from datetime import datetime as RealDateTime
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_runtime import print_package as print_package_module
from caselab_runtime.print_package import PrintPackageController
from caselab_runtime.export_execution_parts.png_generation import PngGenerationMixin
from caselab_runtime.export_execution_parts.process_validation import ProcessValidationMixin
from caselab_runtime.export_execution_parts.scad_openscad import ScadOpenScadMixin


class _StopAfterPackageLayout(RuntimeError):
    """Kontrolowany stop po utworzeniu bazowego layoutu paczki."""


class _FixedDateTime:
    @classmethod
    def now(cls):
        return RealDateTime(2026, 1, 2, 3, 4, 5, 123456)


class _Var:
    def __init__(self, value):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class _PackageApp:
    """Minimalny app-adapter potrzebny tylko do fazy tworzenia layoutu."""

    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self._active_print_package_staging = None
        self._active_print_package_final = None

    def save_app_config(self):
        return None

    def read_params(self):
        return {"case_shape": "prostokątna", "fn": 48}

    def get_openscad_executable(self):
        return "openscad-test"

    def get_base_filename(self):
        return "R5 Project"

    def get_output_dir(self):
        return self.output_dir

    def get_png_preview_imgsize(self):
        return (1200, 900)


class _LayoutOnlyPrintPackageController(PrintPackageController):
    """Prawdziwy kontroler zatrzymany tuż po utworzeniu layoutu paczki."""

    def get_print_part_modes(self, _params):
        # W _generate_print_package_basic_impl() wywołanie następuje dopiero
        # po utworzeniu katalogów STL/PNG/SCAD/PROJECT/REPORTS. Celowo
        # zatrzymujemy test przed audytem, STL, PNG i GUI.
        raise _StopAfterPackageLayout("layout captured")


class _CaptureProjectController:
    def __init__(self):
        self.calls = []

    def generate_scad(self, params, mode):
        self.calls.append((params, mode))
        return f"// SCAD mode={mode}\n"


class _AtomicTextWriter:
    def __init__(self):
        self.calls = []

    def write_text_atomic(self, path, text):
        path = Path(path)
        self.calls.append((path, text))
        path.write_text(text, encoding="utf-8")
        return path


class _ScadExportHarness(ScadOpenScadMixin):
    def __init__(self, root: Path):
        self.root = Path(root)
        self.params = {"case_shape": "prostokątna", "holes": [], "fn": 96}
        self.export_mode = _Var("assembly")
        self.openscad_assembly_f6_quality_var = _Var("Zbalansowany 48")
        self.png_preview_quality_var = _Var("wysoka 1600x1200")
        self.project_controller = _CaptureProjectController()
        self.scad_service = _AtomicTextWriter()
        self.logs = []

    def commit_pending_element_editors(self, *args, **kwargs):
        return True

    def read_params(self):
        return self.params

    def get_output_dir(self):
        return self.root

    def get_base_filename(self):
        return "pipeline"

    def cleanup_openscad_viewset_png_outputs(self, _reason):
        return None

    def write_log(self, message):
        self.logs.append(str(message))


class _PngViewsHarness(PngGenerationMixin):
    def __init__(self):
        self.project_controller = _CaptureProjectController()
        self.render_calls = []
        self.logs = []

    def run_openscad_png_preview(self, scad_path, png_path, img_w, img_h):
        self.render_calls.append(
            (Path(scad_path), Path(png_path), int(img_w), int(img_h))
        )
        return True, ""

    def write_log(self, message):
        self.logs.append(str(message))


class _ProcessHarness(ProcessValidationMixin):
    def __init__(self, *, result=None, timeout_to_raise=None):
        self.result = result
        self.timeout_to_raise = timeout_to_raise
        self.run_calls = []
        self.prepared_targets = []
        self.logs = []

    def openscad_supports_manifold_backend(self, _openscad):
        return False

    def _prepare_export_target(self, path):
        path = Path(path)
        self.prepared_targets.append(path)
        return path

    def _run_process_with_print_progress(self, cmd, timeout, stage_text):
        self.run_calls.append((list(cmd), timeout, stage_text))
        if self.timeout_to_raise is not None:
            raise subprocess.TimeoutExpired(cmd, self.timeout_to_raise)
        return self.result

    def _validate_stl_file(self, _path):
        # Dla kodu procesu != 0 walidacja nie może zamienić błędu w sukces.
        return False, "STL nie powstał"

    def write_log(self, message):
        self.logs.append(str(message))


class ExportPipelineContractTests(unittest.TestCase):
    """R5.1 — Safety-Net wykonania eksportu."""

    def _capture_package_layout(self, root: Path):
        app = _PackageApp(root)
        controller = _LayoutOnlyPrintPackageController(app)

        with (
            patch.object(print_package_module, "datetime", _FixedDateTime),
            patch.object(print_package_module.os, "getpid", return_value=4242),
        ):
            with self.assertRaisesRegex(_StopAfterPackageLayout, "layout captured"):
                controller._generate_print_package_basic_impl()

        staging = Path(app._active_print_package_staging)
        final_path = Path(app._active_print_package_final)
        child_dirs = tuple(sorted(p.name for p in staging.iterdir() if p.is_dir()))
        return staging, final_path, child_dirs

    def test_print_package_layout_is_deterministic_and_separates_artifact_types(self):
        expected_final_name = "R5_Project_PRINT_PACKAGE_20260102_030405_123456"
        expected_staging_name = f".{expected_final_name}.building_4242"
        expected_dirs = ("PNG", "PROJECT", "REPORTS", "SCAD", "STL")

        with tempfile.TemporaryDirectory() as first_tmp, tempfile.TemporaryDirectory() as second_tmp:
            first = self._capture_package_layout(Path(first_tmp))
            second = self._capture_package_layout(Path(second_tmp))

        for staging, final_path, child_dirs in (first, second):
            self.assertEqual(staging.name, expected_staging_name)
            self.assertEqual(final_path.name, expected_final_name)
            self.assertEqual(child_dirs, expected_dirs)
            self.assertTrue(staging.name.startswith("."))
            self.assertIn(".building_", staging.name)

        # Dwa niezależne uruchomienia z tym samym zegarem/PID dają ten sam
        # względny kontrakt nazw, niezależnie od katalogu bazowego.
        self.assertEqual(first[0].name, second[0].name)
        self.assertEqual(first[1].name, second[1].name)
        self.assertEqual(first[2], second[2])

    def test_scad_export_propagates_mode_and_render_quality_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness = _ScadExportHarness(Path(tmp))
            result_path = harness.generate_scad_file(mode=None, for_stl=False)

            self.assertEqual(result_path, Path(tmp) / "pipeline.scad")
            self.assertEqual(len(harness.project_controller.calls), 1)

            passed_params, passed_mode = harness.project_controller.calls[0]
            self.assertIs(passed_params, harness.params)
            self.assertEqual(passed_mode, "assembly")
            self.assertEqual(passed_params["_assembly_f6_fn_cap"], 48)
            self.assertEqual(
                passed_params["_assembly_f6_quality_label"],
                "Zbalansowany 48",
            )
            self.assertEqual(passed_params["_assembly_f6_wallpaper_count"], 0)

            self.assertEqual(harness.get_png_preview_imgsize(), (1600, 1200))
            self.assertEqual(
                harness.scad_service.calls,
                [(Path(tmp) / "pipeline.scad", "// SCAD mode=assembly\n")],
            )

    def test_side_png_views_have_stable_order_rotation_and_image_size(self):
        params = {"project": "r5", "case_w": 80.0}
        expected = (
            ("przod", "rotate([0, 0, 0])"),
            ("tyl", "rotate([0, 0, 180])"),
            ("lewy", "rotate([0, 0, 90])"),
            ("prawy", "rotate([0, 0, -90])"),
            ("gora", "rotate([90, 0, 0])"),
            ("spod", "rotate([270, 0, 0])"),
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_dir = root / "PNG"
            scad_dir = root / "SCAD"
            output_dir.mkdir()
            scad_dir.mkdir()

            harness = _PngViewsHarness()
            ok_files, failed = harness.generate_assembly_side_png_views(
                params=params,
                output_dir=output_dir,
                base_name="demo",
                img_w=1600,
                img_h=1200,
                scad_dir=scad_dir,
                log_prefix="R5",
            )

            self.assertEqual(failed, [])
            self.assertEqual(len(harness.project_controller.calls), 1)
            passed_params, passed_mode = harness.project_controller.calls[0]
            self.assertIs(passed_params, params)
            self.assertEqual(passed_mode, "assembly")

            expected_png_names = [
                f"demo_calosc_{suffix}_preview.png" for suffix, _ in expected
            ]
            self.assertEqual([p.name for p in ok_files], expected_png_names)
            self.assertEqual(
                [call[1].name for call in harness.render_calls],
                expected_png_names,
            )
            self.assertTrue(
                all(call[2:] == (1600, 1200) for call in harness.render_calls)
            )

            for suffix, rotation in expected:
                wrapper = scad_dir / f"demo_calosc_{suffix}.scad"
                self.assertTrue(wrapper.is_file())
                text = wrapper.read_text(encoding="utf-8")
                self.assertIn(rotation, text)
                self.assertIn("generated_model();", text)

    def test_openscad_process_failure_preserves_command_flags_and_diagnostics(self):
        scad_path = Path("input.scad")
        stl_path = Path("output.stl")
        completed = subprocess.CompletedProcess(
            ["openscad-test"],
            17,
            stdout="OPENSCAD STDOUT",
            stderr="OPENSCAD STDERR",
        )
        harness = _ProcessHarness(result=completed)

        result = harness.run_openscad_stl_export(
            "openscad-test",
            scad_path,
            stl_path,
            timeout=321,
            stage_text="R5 render",
        )

        expected_cmd = [
            "openscad-test",
            "-o",
            str(stl_path),
            str(scad_path),
        ]
        self.assertEqual(harness.prepared_targets, [stl_path])
        self.assertEqual(
            harness.run_calls,
            [(expected_cmd, 321, "R5 render (klasyczny)")],
        )
        self.assertIs(result, completed)
        self.assertEqual(result.returncode, 17)
        self.assertEqual(result.stdout, "OPENSCAD STDOUT")
        self.assertEqual(result.stderr, "OPENSCAD STDERR")

    def test_openscad_timeout_is_not_swallowed_by_export_pipeline(self):
        scad_path = Path("timeout_input.scad")
        stl_path = Path("timeout_output.stl")
        harness = _ProcessHarness(timeout_to_raise=12.5)

        with self.assertRaises(subprocess.TimeoutExpired) as raised:
            harness.run_openscad_stl_export(
                "openscad-test",
                scad_path,
                stl_path,
                timeout=12.5,
                stage_text="R5 timeout",
            )

        expected_cmd = [
            "openscad-test",
            "-o",
            str(stl_path),
            str(scad_path),
        ]
        self.assertEqual(raised.exception.cmd, expected_cmd)
        self.assertEqual(raised.exception.timeout, 12.5)
        self.assertEqual(
            harness.run_calls,
            [(expected_cmd, 12.5, "R5 timeout (klasyczny)")],
        )
        self.assertEqual(harness.prepared_targets, [stl_path])


if __name__ == "__main__":
    unittest.main(verbosity=2)
