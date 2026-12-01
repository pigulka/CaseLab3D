from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from .text_aliases import merge_text_aliases
from typing import Any, Mapping

from .domain_types import HoleDict


@dataclass(frozen=True)
class ProjectStateSnapshot:
    """Niezmienna migawka stanu domenowego, bez zależności od Tkintera."""

    params: dict[str, Any]
    holes: tuple[dict[str, Any], ...]
    texts: tuple[dict[str, Any], ...]
    constraints: tuple[dict[str, Any], ...]
    current_path: str
    modified: bool
    revision: int

    def to_json(self) -> dict[str, Any]:
        return {
            "params": copy.deepcopy(self.params),
            "holes": [copy.deepcopy(item) for item in self.holes],
            "texts": [copy.deepcopy(item) for item in self.texts],
            "constraints": [copy.deepcopy(item) for item in self.constraints],
        }

    def fingerprint(self) -> str:
        raw = json.dumps(self.to_json(), ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass
class ProjectState:
    """W720: jedno źródło prawdy dla danych projektu niezależnych od GUI.

    Listy zachowują swoją tożsamość. Wczytanie projektu wymienia ich zawartość
    metodami ``replace_*`` zamiast przepinać atrybuty CaseLabApp na nowe obiekty.
    Dzięki temu UI, kontrolery i usługi zawsze obserwują ten sam stan.
    """

    params: dict[str, Any] = field(default_factory=dict)
    holes: list[HoleDict] = field(default_factory=list)
    texts: list[dict[str, Any]] = field(default_factory=list)
    constraints: list[dict[str, Any]] = field(default_factory=list)
    current_path: Path | None = None
    modified: bool = False
    revision: int = 0

    def _touch(self, *, modified: bool = True) -> None:
        self.revision += 1
        if modified:
            self.modified = True

    @staticmethod
    def _replace_list(target: list, values) -> None:
        target[:] = copy.deepcopy(list(values or []))

    def replace_params(self, values: Mapping[str, Any] | None, *, modified: bool = True) -> dict[str, Any]:
        self.params.clear()
        self.params.update(copy.deepcopy(dict(values or {})))
        self._touch(modified=modified)
        return self.params

    def replace_holes(self, values, *, modified: bool = True) -> list[HoleDict]:
        self._replace_list(self.holes, values)
        self._touch(modified=modified)
        return self.holes

    def replace_texts(self, values, *, modified: bool = True) -> list[dict[str, Any]]:
        self._replace_list(self.texts, values)
        self._touch(modified=modified)
        return self.texts

    def replace_constraints(self, values, *, modified: bool = True) -> list[dict[str, Any]]:
        self._replace_list(self.constraints, values)
        self._touch(modified=modified)
        return self.constraints

    def bind_legacy(
        self,
        *,
        holes: list[HoleDict],
        texts: list[dict[str, Any]],
        constraints: list[dict[str, Any]],
        current_path: str | Path | None = None,
    ) -> "ProjectState":
        # Pierwsze wiązanie może przejąć istniejące listy GUI. Kolejne nie mogą
        # przepinać stanu, dlatego synchronizują tylko zawartość.
        if not self.holes and holes is not self.holes:
            self.holes = holes
        elif holes is not self.holes:
            self.replace_holes(holes, modified=False)
        if not self.texts and texts is not self.texts:
            self.texts = texts
        elif texts is not self.texts:
            self.replace_texts(texts, modified=False)
        if not self.constraints and constraints is not self.constraints:
            self.constraints = constraints
        elif constraints is not self.constraints:
            self.replace_constraints(constraints, modified=False)
        self.current_path = Path(current_path) if current_path else None
        return self

    def snapshot(self) -> ProjectStateSnapshot:
        return ProjectStateSnapshot(
            params=copy.deepcopy(self.params),
            holes=tuple(copy.deepcopy(self.holes)),
            texts=tuple(copy.deepcopy(self.texts)),
            constraints=tuple(copy.deepcopy(self.constraints)),
            current_path=str(self.current_path or ""),
            modified=bool(self.modified),
            revision=int(self.revision),
        )

    def to_json(self) -> dict[str, Any]:
        return self.snapshot().to_json()

    @classmethod
    def from_json(cls, data: Mapping[str, Any] | None) -> "ProjectState":
        source = data if isinstance(data, Mapping) else {}
        return cls(
            params=copy.deepcopy(dict(source.get("params", {}))),
            holes=copy.deepcopy(list(source.get("holes", []))),
            texts=copy.deepcopy(merge_text_aliases(source)),
            constraints=copy.deepcopy(list(source.get("constraints", []))),
        )

    def get_parameter(self, key: str, default: Any = None) -> Any:
        return self.params.get(key, default)


# Zgodność publicznego API wcześniejszych wersji.
ProjectModel = ProjectState
