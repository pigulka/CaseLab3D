from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Iterable, Mapping
from uuid import uuid4

from .domain_types import HoleDict, HoleRecord, VALID_WALL_VALUES
from .project_model import ProjectModel


@dataclass(frozen=True, slots=True)
class AddManyResult:
    indices: list[int]
    items: list[HoleDict]


class HoleService:
    """Business rules for adding and removing holes, independent of Tkinter."""

    VALID_WALLS: frozenset[str] = VALID_WALL_VALUES

    def validate(self, hole: Mapping[str, Any]) -> bool:
        if not isinstance(hole, Mapping):
            raise TypeError("Dane otworu muszą być słownikiem")
        record = HoleRecord.from_mapping(hole)
        if not record.name.strip():
            raise ValueError("Otwór musi mieć nazwę")
        wall = record.wall.strip().lower()
        if not wall:
            raise ValueError("Otwór musi mieć powierzchnię")
        if wall not in self.VALID_WALLS:
            raise ValueError(f"Nieobsługiwana powierzchnia otworu: {wall}")
        if not record.type.strip():
            raise ValueError("Otwór musi mieć typ geometrii")
        if record.w <= 0:
            raise ValueError("Pole w musi być większe od zera")
        if record.h <= 0:
            raise ValueError("Pole h musi być większe od zera")
        return True

    def prepare_many(self, holes: Iterable[Mapping[str, Any]] | None) -> list[HoleDict]:
        prepared: list[HoleDict] = []
        for source in list(holes or []):
            self.validate(source)
            item: HoleDict = deepcopy(dict(source))
            item.setdefault("_core_id", f"hole_{uuid4().hex[:16]}")
            prepared.append(item)
        if not prepared:
            raise ValueError("Brak otworów do dodania")
        ids = [str(item["_core_id"]) for item in prepared]
        if len(ids) != len(set(ids)):
            raise ValueError("Preset zawiera zduplikowane identyfikatory otworów")
        return prepared

    def add_many(self, project: ProjectModel, holes: Iterable[Mapping[str, Any]]) -> AddManyResult:
        prepared = self.prepare_many(holes)
        start = len(project.holes)
        project.holes.extend(prepared)
        project.modified = True
        return AddManyResult(list(range(start, start + len(prepared))), prepared)

    def add_hole(self, project: ProjectModel, hole: Mapping[str, Any]) -> tuple[int, HoleDict]:
        result = self.add_many(project, [hole])
        return result.indices[0], result.items[0]

    def remove_holes(self, project: ProjectModel, indices: Iterable[int]) -> list[HoleDict]:
        removed: list[HoleDict] = []
        for index in sorted(set(indices), reverse=True):
            if 0 <= index < len(project.holes):
                removed.append(project.holes.pop(index))
        if removed:
            project.modified = True
        return list(reversed(removed))
