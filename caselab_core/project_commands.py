from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Iterable, Literal, Mapping
from uuid import uuid4

from .project_model import ProjectState

CollectionName = Literal["holes", "texts", "constraints"]


@dataclass(frozen=True, slots=True)
class ProjectMutationResult:
    """Wynik jednej zmiany domenowej, niezależny od GUI i Tkintera."""

    operation: str
    collection: CollectionName
    indices: tuple[int, ...]
    items: tuple[dict[str, Any], ...]
    revision_before: int
    revision_after: int
    changed: bool


class ProjectCommandService:
    """W730: wspólna ścieżka modyfikacji ``ProjectState``.

    Usługa nie zarządza widgetami, odświeżaniem ani oknami dialogowymi. Każda
    skuteczna zmiana zachowuje tożsamość listy, zwiększa rewizję dokładnie raz
    i oznacza projekt jako zmodyfikowany. Warstwa UI może opakować wywołanie
    istniejącą transakcją Undo/Redo.
    """

    _COLLECTIONS: frozenset[str] = frozenset({"holes", "texts", "constraints"})

    def __init__(self, state: ProjectState) -> None:
        self.state = state

    def _collection(self, name: CollectionName) -> list[dict[str, Any]]:
        if name not in self._COLLECTIONS:
            raise ValueError(f"Nieobsługiwana kolekcja projektu: {name}")
        value = getattr(self.state, name)
        if not isinstance(value, list):
            raise TypeError(f"Kolekcja {name} nie jest listą")
        return value

    @staticmethod
    def _prepared_items(values: Iterable[Mapping[str, Any]] | None, *, prefix: str) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for source in list(values or []):
            if not isinstance(source, Mapping):
                raise TypeError("Element projektu musi być słownikiem")
            item = copy.deepcopy(dict(source))
            item.setdefault("_core_id", f"{prefix}_{uuid4().hex[:16]}")
            result.append(item)
        if not result:
            raise ValueError("Brak elementów do zapisania")
        return result

    def _finish(
        self,
        *,
        operation: str,
        collection: CollectionName,
        indices: Iterable[int],
        items: Iterable[Mapping[str, Any]],
        revision_before: int,
        changed: bool,
    ) -> ProjectMutationResult:
        if changed:
            self.state._touch(modified=True)
        return ProjectMutationResult(
            operation=operation,
            collection=collection,
            indices=tuple(int(index) for index in indices),
            items=tuple(copy.deepcopy(dict(item)) for item in items),
            revision_before=int(revision_before),
            revision_after=int(self.state.revision),
            changed=bool(changed),
        )

    def add_many(
        self,
        collection: CollectionName,
        values: Iterable[Mapping[str, Any]],
        *,
        id_prefix: str | None = None,
    ) -> ProjectMutationResult:
        target = self._collection(collection)
        prepared = self._prepared_items(values, prefix=id_prefix or collection.rstrip("s"))
        revision = self.state.revision
        start = len(target)
        target.extend(prepared)
        return self._finish(
            operation="add",
            collection=collection,
            indices=range(start, start + len(prepared)),
            items=prepared,
            revision_before=revision,
            changed=True,
        )

    def update(self, collection: CollectionName, index: int, value: Mapping[str, Any]) -> ProjectMutationResult:
        target = self._collection(collection)
        if not 0 <= int(index) < len(target):
            raise IndexError(f"Indeks poza zakresem kolekcji {collection}: {index}")
        if not isinstance(value, Mapping):
            raise TypeError("Nowa wartość elementu musi być słownikiem")
        revision = self.state.revision
        updated = copy.deepcopy(dict(value))
        old_id = target[int(index)].get("_core_id") if isinstance(target[int(index)], Mapping) else None
        if old_id:
            updated.setdefault("_core_id", old_id)
        if updated == target[int(index)]:
            return self._finish(
                operation="update", collection=collection, indices=(int(index),), items=(updated,),
                revision_before=revision, changed=False,
            )
        target[int(index)] = updated
        return self._finish(
            operation="update", collection=collection, indices=(int(index),), items=(updated,),
            revision_before=revision, changed=True,
        )

    def batch(self, collection: CollectionName, *, updates=None, additions=None, removals=None) -> ProjectMutationResult:
        """R4.2 atomowy batch bez zmiany formatu payloadu."""
        target = self._collection(collection)
        revision = self.state.revision
        candidate = copy.deepcopy(target)
        prepared_updates = {}
        for raw_index, raw_value in dict(updates or {}).items():
            index = int(raw_index)
            if not 0 <= index < len(candidate):
                raise IndexError(f"Indeks poza zakresem kolekcji {collection}: {index}")
            if not isinstance(raw_value, Mapping):
                raise TypeError("Nowa wartość elementu musi być słownikiem")
            value = copy.deepcopy(dict(raw_value))
            old_id = candidate[index].get("_core_id") if isinstance(candidate[index], Mapping) else None
            if old_id:
                value.setdefault("_core_id", old_id)
            prepared_updates[index] = value
        remove_indices = sorted({int(i) for i in list(removals or []) if 0 <= int(i) < len(candidate)}, reverse=True)
        prepared_additions = []
        for raw_value in list(additions or []):
            if not isinstance(raw_value, Mapping):
                raise TypeError("Dodawany element projektu musi być słownikiem")
            prepared_additions.append(copy.deepcopy(dict(raw_value)))
        for index, value in prepared_updates.items(): candidate[index] = value
        for index in remove_indices: del candidate[index]
        candidate.extend(prepared_additions)
        changed = candidate != target
        if changed:
            target[:] = candidate
            self.state._touch(modified=True)
        affected = sorted(set(prepared_updates) | set(remove_indices))
        if prepared_additions:
            affected.extend(range(len(candidate)-len(prepared_additions), len(candidate)))
        return ProjectMutationResult(
            operation="batch", collection=collection, indices=tuple(affected),
            items=tuple(copy.deepcopy(candidate)) if changed else tuple(),
            revision_before=revision, revision_after=self.state.revision, changed=changed,
        )

    def replace(self, collection: CollectionName, values: Iterable[Mapping[str, Any]]) -> ProjectMutationResult:
        """R4.3: atomowa podmiana całej kolekcji przy zachowaniu tożsamości listy."""
        target = self._collection(collection)
        replacement: list[dict[str, Any]] = []
        for raw_value in list(values or []):
            if not isinstance(raw_value, Mapping):
                raise TypeError("Element projektu musi być słownikiem")
            replacement.append(copy.deepcopy(dict(raw_value)))
        revision = self.state.revision
        if replacement == target:
            return self._finish(
                operation="replace", collection=collection, indices=range(len(target)), items=target,
                revision_before=revision, changed=False,
            )
        target[:] = replacement
        return self._finish(
            operation="replace", collection=collection, indices=range(len(target)), items=target,
            revision_before=revision, changed=True,
        )

    def patch(self, collection: CollectionName, index: int, changes: Mapping[str, Any]) -> ProjectMutationResult:
        target = self._collection(collection)
        if not 0 <= int(index) < len(target):
            raise IndexError(f"Indeks poza zakresem kolekcji {collection}: {index}")
        if not isinstance(changes, Mapping):
            raise TypeError("Zmiany elementu muszą być słownikiem")
        updated = copy.deepcopy(dict(target[int(index)]))
        updated.update(copy.deepcopy(dict(changes)))
        result = self.update(collection, int(index), updated)
        return ProjectMutationResult(
            operation="patch", collection=result.collection, indices=result.indices, items=result.items,
            revision_before=result.revision_before, revision_after=result.revision_after, changed=result.changed,
        )

    def move(self, collection: CollectionName, index: int, **coordinates: float) -> ProjectMutationResult:
        allowed = {key: value for key, value in coordinates.items() if key in {"x", "y", "z", "dx", "dy", "dz"}}
        if not allowed:
            raise ValueError("Brak współrzędnych do zmiany")
        target = self._collection(collection)
        current = copy.deepcopy(dict(target[int(index)]))
        for axis in ("x", "y", "z"):
            if axis in allowed:
                current[axis] = float(allowed[axis])
            delta_key = f"d{axis}"
            if delta_key in allowed:
                current[axis] = float(current.get(axis, 0.0) or 0.0) + float(allowed[delta_key])
        result = self.update(collection, int(index), current)
        return ProjectMutationResult(
            operation="move", collection=result.collection, indices=result.indices, items=result.items,
            revision_before=result.revision_before, revision_after=result.revision_after, changed=result.changed,
        )

    def remove(self, collection: CollectionName, indices: Iterable[int]) -> ProjectMutationResult:
        target = self._collection(collection)
        valid = sorted({int(index) for index in indices if 0 <= int(index) < len(target)})
        revision = self.state.revision
        removed = [copy.deepcopy(dict(target[index])) for index in valid]
        for index in reversed(valid):
            del target[index]
        return self._finish(
            operation="remove", collection=collection, indices=valid, items=removed,
            revision_before=revision, changed=bool(valid),
        )

    def reorder(self, collection: CollectionName, index: int, target_index: int) -> ProjectMutationResult:
        target = self._collection(collection)
        index = int(index)
        target_index = int(target_index)
        if not 0 <= index < len(target) or not 0 <= target_index < len(target):
            raise IndexError("Indeks zmiany kolejności poza zakresem")
        revision = self.state.revision
        if index == target_index:
            return self._finish(
                operation="reorder", collection=collection, indices=(index,), items=(target[index],),
                revision_before=revision, changed=False,
            )
        item = target.pop(index)
        target.insert(target_index, item)
        return self._finish(
            operation="reorder", collection=collection, indices=(index, target_index), items=(item,),
            revision_before=revision, changed=True,
        )
