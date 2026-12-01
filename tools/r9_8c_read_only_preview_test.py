from __future__ import annotations

from caselab_core.event_bus import EventBus
from caselab_core.facade import ProjectCoreFacade
from caselab_core.project_controller import ProjectController
from caselab_ui.preview.preview_orchestrator import PreviewOrchestrator


class _Canvas:
    def delete(self, *_args, **_kwargs):
        return None


class _ReadOnlyPreviewApp:
    """Minimalny host renderera, który ujawnia każdą próbę mutacji R9.8C."""

    def __init__(self) -> None:
        self.project_core = ProjectCoreFacade()
        self.project_core.replace_holes(
            [
                {
                    "name": "legacy-out-of-range",
                    "wall": "front",
                    "type": "circle",
                    "x": 0.0,
                    "y": 0.0,
                    "z": 999.0,
                    "w": 3.0,
                    "h": 3.0,
                    "enabled": True,
                }
            ],
            modified=False,
        )
        self.holes = self.project_core.model.holes
        self.text_items = self.project_core.model.texts
        self.project_constraints = self.project_core.model.constraints
        self.preview_canvas = _Canvas()
        self.preview_hitboxes = []
        self._preview_image_refs = []
        self.solve_calls = 0
        self.repair_calls = 0
        self.round_draw_calls = 0

    def read_params(self):
        # Okrągły wariant kończy render wcześnie, ale dopiero po miejscu, w którym
        # R9.7M wykonywał solve_project_constraints/repair_all_hole_positions.
        return {
            "case_shape": "okrągła",
            "case_h": 35.0,
            "round_d": 80.0,
            "round_wall": 2.4,
        }

    def update_case_dimension_summary(self):
        return None

    def draw_round_preview(self, _params):
        self.round_draw_calls += 1

    def solve_project_constraints(self, *_args, **_kwargs):
        self.solve_calls += 1
        raise AssertionError("render() nie może rozwiązywać więzów")

    def repair_all_hole_positions(self, *_args, **_kwargs):
        self.repair_calls += 1
        raise AssertionError("render() nie może naprawiać modelu")


class _MutationBoundaryApp:
    def __init__(self, core: ProjectCoreFacade) -> None:
        self.project_core = core
        self.solve_calls = 0
        self.repair_calls = 0
        self.logged = []

    def solve_project_constraints(self, *, params=None, refresh=False, record_undo=False):
        self.solve_calls += 1
        assert refresh is False
        assert record_undo is False
        return {"changed": 2, "conflicts": []}

    def repair_all_hole_positions(self):
        self.repair_calls += 1

    def log_exception(self, where, exc):
        self.logged.append((where, repr(exc)))


def _controller(core: ProjectCoreFacade) -> ProjectController:
    # Te usługi nie są używane w badanym hooku; ProjectController wymaga ich
    # jedynie jako zależności konstrukcyjne.
    return ProjectController(
        core=core,
        scad_service=object(),
        project_validation=object(),
        assembly_validation=object(),
        geometry_validation=object(),
        event_bus=EventBus(),
    )


def test_preview_orchestrator_render_does_not_mutate_project_state() -> None:
    app = _ReadOnlyPreviewApp()
    orchestrator = PreviewOrchestrator(app)

    before = app.project_core.snapshot()
    before_json = before.to_json()
    before_revision = before.revision

    orchestrator.render()

    after = app.project_core.snapshot()

    assert app.round_draw_calls == 1
    assert app.solve_calls == 0
    assert app.repair_calls == 0
    assert after.revision == before_revision
    assert after.to_json() == before_json
    assert after.fingerprint() == before.fingerprint()


def test_geometry_normalization_lives_on_mutation_boundary() -> None:
    core = ProjectCoreFacade()
    controller = _controller(core)
    app = _MutationBoundaryApp(core)

    report = controller.normalize_after_geometry_mutation(
        app,
        params={"case_h": 35.0},
        repair_holes=True,
        source="r9.8c-test",
    )

    assert app.solve_calls == 1
    assert app.repair_calls == 1
    assert report["constraint_changed"] == 2
    assert report["conflicts"] == []
    assert report["errors"] == []
