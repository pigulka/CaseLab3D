"""R4.1 Safety-Net: kontrakt publicznych delegatów kontrolerów UI.

Test zamraża istniejące punkty wejścia w
``caselab_app.controller_delegates.ApplicationControllerDelegatesMixin``
przed dalszą refaktoryzacją warstwy UI/Event Bus.

Zakres:
- odczyt parametrów projektu z warstwy UI i przekazanie tego samego payloadu
  do generatora SCAD/slotu eksportowego,
- routing zdarzeń zmiany wymiarów i odświeżeń 2D/WebGL,
- publiczne komendy eksportu PNG/STL/Paczka,
- brak lokalnej mutacji stanu aplikacji przez cienkie delegaty.

Test nie otwiera Tkintera, nie uruchamia OpenSCAD i nie zapisuje plików.
"""

from __future__ import annotations

import copy
import sys
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_app.controller_delegates import ApplicationControllerDelegatesMixin


@dataclass
class Call:
    name: str
    args: tuple[Any, ...]
    kwargs: dict[str, Any]


@dataclass
class RecordingController:
    """Minimalny kontroler testowy zapisujący wywołania metod."""

    returns: dict[str, Any] = field(default_factory=dict)
    calls: list[Call] = field(default_factory=list)

    def __getattr__(self, name: str):
        def invoke(*args: Any, **kwargs: Any) -> Any:
            self.calls.append(Call(name, args, kwargs))
            return self.returns.get(name)

        return invoke

    def calls_for(self, name: str) -> list[Call]:
        return [call for call in self.calls if call.name == name]


class DelegateHarness(ApplicationControllerDelegatesMixin):
    """Headless harness udostępniający wyłącznie provider-y kontrolerów."""

    def __init__(self) -> None:
        self.project_parameters = RecordingController()
        self.print_package = RecordingController()
        self.shell_dimensions = RecordingController()
        self.preview_state = RecordingController()
        self.preview_tools = RecordingController()
        self.export_execution = RecordingController()
        self.workflow_actions = RecordingController()

        # Stan domenowy/UI, którego cienkie delegaty nie powinny zmieniać.
        self.project_state = {
            "case_w": 74.0,
            "case_l": 92.4,
            "case_h": 42.0,
            "dirty": False,
        }
        self.ui_state = {
            "selected_tab": "Obudowa",
            "preview_mode": "AUTO",
        }
        self.selection_state = ["hole-1"]

    def _get_project_parameters_controller(self):
        return self.project_parameters

    def _get_print_package_controller(self):
        return self.print_package

    def _get_shell_dimensions_sync_controller(self):
        return self.shell_dimensions

    def _get_preview_state_refresh_controller(self):
        return self.preview_state

    def _get_preview_tools_overlays_controller(self):
        return self.preview_tools

    def _get_export_execution_controller(self):
        return self.export_execution

    def _get_app_workflow_actions_controller(self):
        return self.workflow_actions


class ControllerDelegatesContractTests(unittest.TestCase):
    """R4.1 — Safety-Net cienkich delegatów warstwy aplikacji/UI."""

    def setUp(self) -> None:
        self.app = DelegateHarness()

    def _business_state(self) -> dict[str, Any]:
        return copy.deepcopy(
            {
                "project_state": self.app.project_state,
                "ui_state": self.app.ui_state,
                "selection_state": self.app.selection_state,
            }
        )

    def test_project_params_flow_to_scad_export_preserves_same_payload(self) -> None:
        """Payload z read_params trafia 1:1 do generate_scad_for_mode."""
        params = {
            "case_w": 80.0,
            "case_l": 120.0,
            "case_h": 36.0,
            "holes": [{"wall": "front", "type": "rect"}],
        }
        self.app.project_parameters.returns["read_params"] = params
        self.app.print_package.returns["generate_scad_for_mode"] = "SCAD-OK"

        before = self._business_state()

        read_back = self.app.read_params()
        result = self.app.generate_scad_for_mode(
            read_back,
            "half_upper",
            Path("output") / "half_upper.scad",
        )

        self.assertIs(read_back, params)
        self.assertEqual(result, "SCAD-OK")

        read_calls = self.app.project_parameters.calls_for("read_params")
        self.assertEqual(len(read_calls), 1)
        self.assertEqual(read_calls[0].args, ())
        self.assertEqual(read_calls[0].kwargs, {})

        scad_calls = self.app.print_package.calls_for("generate_scad_for_mode")
        self.assertEqual(len(scad_calls), 1)
        self.assertIs(scad_calls[0].args[0], params)
        self.assertEqual(scad_calls[0].args[1], "half_upper")
        self.assertEqual(
            scad_calls[0].args[2],
            Path("output") / "half_upper.scad",
        )
        self.assertEqual(scad_calls[0].kwargs, {})

        self.assertEqual(self._business_state(), before)

    def test_project_params_snapshot_is_transparent_controller_boundary(self) -> None:
        """Snapshot projektu jest przekazywany bez kopiowania lub dopisywania danych."""
        snapshot = {
            "case_w": 74.0,
            "case_l": 92.4,
            "case_h": 42.0,
            "texts": [{"text": "R4"}],
        }
        self.app.project_parameters.returns["get_project_params_snapshot"] = snapshot
        before = self._business_state()

        result = self.app.get_project_params_snapshot()

        self.assertIs(result, snapshot)
        calls = self.app.project_parameters.calls_for("get_project_params_snapshot")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].args, ())
        self.assertEqual(calls[0].kwargs, {})
        self.assertEqual(self._business_state(), before)

    def test_dimension_change_and_preview_refresh_entry_points_preserve_arguments(self) -> None:
        """Zdarzenie wymiarów i refresh 2D/WebGL zachowują routing oraz argumenty."""
        dimension_event = object()
        preview_event = object()
        params = {
            "case_w": 95.0,
            "case_l": 130.0,
            "case_h": 48.0,
        }

        self.app.shell_dimensions.returns["_on_total_case_height_changed"] = "DIM-OK"
        self.app.preview_state.returns["schedule_preview_update"] = "2D-SCHEDULED"
        self.app.preview_state.returns["draw_preview"] = "2D-DRAWN"
        self.app.preview_state.returns["schedule_desktop_web_sync"] = "WEB-SCHEDULED"
        self.app.preview_tools.returns["draw_preview_3d"] = "3D-DRAWN"

        before = self._business_state()

        self.assertEqual(
            self.app._on_total_case_height_changed(dimension_event),
            "DIM-OK",
        )
        self.assertEqual(
            self.app.schedule_preview_update(preview_event, delay=35, live=False),
            "2D-SCHEDULED",
        )
        self.assertEqual(
            self.app.draw_preview(reason="dimension_change", immediate=True),
            "2D-DRAWN",
        )
        self.assertEqual(
            self.app.schedule_desktop_web_sync(delay=90, force=True),
            "WEB-SCHEDULED",
        )
        self.assertEqual(self.app.draw_preview_3d(params), "3D-DRAWN")

        dim_call = self.app.shell_dimensions.calls_for(
            "_on_total_case_height_changed"
        )
        self.assertEqual(len(dim_call), 1)
        self.assertIs(dim_call[0].args[0], dimension_event)

        schedule_call = self.app.preview_state.calls_for("schedule_preview_update")
        self.assertEqual(len(schedule_call), 1)
        self.assertIs(schedule_call[0].args[0], preview_event)
        self.assertEqual(schedule_call[0].args[1:], (35, False))
        self.assertEqual(schedule_call[0].kwargs, {})

        draw_call = self.app.preview_state.calls_for("draw_preview")
        self.assertEqual(len(draw_call), 1)
        self.assertEqual(draw_call[0].args, ("dimension_change", True))
        self.assertEqual(draw_call[0].kwargs, {})

        web_call = self.app.preview_state.calls_for("schedule_desktop_web_sync")
        self.assertEqual(len(web_call), 1)
        self.assertEqual(web_call[0].args, (90, True))

        draw3d_call = self.app.preview_tools.calls_for("draw_preview_3d")
        self.assertEqual(len(draw3d_call), 1)
        self.assertIs(draw3d_call[0].args[0], params)

        self.assertEqual(self._business_state(), before)

    def test_export_commands_route_to_expected_controllers_without_app_state_mutation(self) -> None:
        """PNG/STL/Paczka są cienkimi komendami i nie modyfikują stanu delegata."""
        self.app.export_execution.returns["generate_png_preview_file"] = Path(
            "output/preview.png"
        )
        self.app.export_execution.returns["generate_complete_stl_set"] = [
            Path("output/body.stl"),
            Path("output/lid.stl"),
        ]
        self.app.print_package.returns["generate_print_package_basic"] = Path(
            "output/package.zip"
        )

        before = self._business_state()

        png = self.app.generate_png_preview_file()
        stl = self.app.generate_complete_stl_set()
        package = self.app.generate_print_package_basic()

        self.assertEqual(png, Path("output/preview.png"))
        self.assertEqual(
            stl,
            [Path("output/body.stl"), Path("output/lid.stl")],
        )
        self.assertEqual(package, Path("output/package.zip"))

        self.assertEqual(
            len(self.app.export_execution.calls_for("generate_png_preview_file")),
            1,
        )
        self.assertEqual(
            len(self.app.export_execution.calls_for("generate_complete_stl_set")),
            1,
        )
        self.assertEqual(
            len(self.app.print_package.calls_for("generate_print_package_basic")),
            1,
        )

        for name in ("generate_png_preview_file", "generate_complete_stl_set"):
            call = self.app.export_execution.calls_for(name)[0]
            self.assertEqual(call.args, ())
            self.assertEqual(call.kwargs, {})

        package_call = self.app.print_package.calls_for(
            "generate_print_package_basic"
        )[0]
        self.assertEqual(package_call.args, ())
        self.assertEqual(package_call.kwargs, {})

        self.assertEqual(self._business_state(), before)

    def test_export_argument_contracts_are_transparent_for_png_and_stl_helpers(self) -> None:
        """Parametry helperów eksportowych przechodzą bez translacji w delegacie."""
        params = {"case_w": 74.0, "case_l": 92.4}
        output_dir = Path("output")
        scad_dir = Path("output/scad")
        openscad = Path("OpenSCAD.exe")
        scad_path = Path("output/case.scad")
        stl_path = Path("output/case.stl")

        self.app.export_execution.returns["generate_assembly_side_png_views"] = "PNG-SET"
        self.app.export_execution.returns["run_openscad_stl_export"] = "STL-OK"

        before = self._business_state()

        png_result = self.app.generate_assembly_side_png_views(
            params,
            output_dir,
            "case",
            1280,
            720,
            scad_dir,
            "R4 PNG",
        )
        stl_result = self.app.run_openscad_stl_export(
            openscad,
            scad_path,
            stl_path,
            321,
            "R4 STL",
        )

        self.assertEqual(png_result, "PNG-SET")
        self.assertEqual(stl_result, "STL-OK")

        png_call = self.app.export_execution.calls_for(
            "generate_assembly_side_png_views"
        )[0]
        self.assertIs(png_call.args[0], params)
        self.assertEqual(
            png_call.args[1:],
            (output_dir, "case", 1280, 720, scad_dir, "R4 PNG"),
        )
        self.assertEqual(png_call.kwargs, {})

        stl_call = self.app.export_execution.calls_for(
            "run_openscad_stl_export"
        )[0]
        self.assertEqual(
            stl_call.args,
            (openscad, scad_path, stl_path, 321, "R4 STL"),
        )
        self.assertEqual(stl_call.kwargs, {})

        self.assertEqual(self._business_state(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
