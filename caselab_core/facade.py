from __future__ import annotations

from typing import Any, Mapping

from .project_model import ProjectModel, ProjectState, ProjectStateSnapshot
from .hole_service import HoleService
from .preset_service import PresetService
from .project_repository import ProjectRepository
from .project_commands import ProjectCommandService


class ProjectCoreFacade:
    """Fasada stanu i usług niezależnych od GUI."""

    def __init__(self, presets=None):
        self.model: ProjectState = ProjectState()
        self.holes = HoleService()
        self.presets = PresetService(presets)
        self.repository = ProjectRepository()
        self.commands = ProjectCommandService(self.model)

    @property
    def state(self) -> ProjectState:
        return self.model

    def bind_legacy(self, app):
        texts = getattr(app, "text_items", getattr(app, "texts", []))
        self.model.bind_legacy(
            holes=getattr(app, "holes", []),
            texts=texts,
            constraints=getattr(app, "project_constraints", []),
            current_path=getattr(app, "current_project_path", None),
        )
        # Po pierwszym przejęciu kolekcji odtwórz jawne aliasy kompatybilności.
        app.holes = self.model.holes
        app.text_items = self.model.texts
        app.project_constraints = self.model.constraints
        return self.model

    def replace_holes(self, values, *, modified: bool = True):
        return self.model.replace_holes(values, modified=modified)

    def replace_texts(self, values, *, modified: bool = True):
        return self.model.replace_texts(values, modified=modified)

    def replace_constraints(self, values, *, modified: bool = True):
        return self.model.replace_constraints(values, modified=modified)

    def replace_params(self, values: Mapping[str, Any] | None, *, modified: bool = True):
        return self.model.replace_params(values, modified=modified)

    def snapshot(self) -> ProjectStateSnapshot:
        return self.model.snapshot()

    def add_hole(self, app, hole):
        self.bind_legacy(app)
        return self.holes.add_hole(self.model, hole)
