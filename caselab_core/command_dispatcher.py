from __future__ import annotations

"""R7.2 — headless Project Command API.

Dispatcher wykonuje kanoniczne komendy z R7.1 bez zależności od GUI.
Stan projektu jest prywatną kopią przekazanego snapshotu; wszystkie mutacje są
atomowe z punktu widzenia caller-a. Undo/redo należy do jednej instancji
sesji dispatchera, a nie do globalnego stanu aplikacji.
"""

import copy
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Mapping

from .command_manifest import (
    COMMAND_RESULT_VERSION,
    CommandEnvelope,
    canonical_project_snapshot,
    command_names,
    fingerprint_canonical_project_snapshot,
    project_fingerprint,
    validate_command_payload,
)
from .preset_service import PresetService
from .project_commands import ProjectCommandService
from .project_model import ProjectState
from .advanced_geometry_presets import apply_system_preset, is_system_preset


@dataclass(frozen=True, slots=True)
class CommandResult:
    contract_version: str
    command: str
    changed: bool
    snapshot: dict[str, Any]
    fingerprint: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "CommandResult":
        return cls(
            contract_version=str(value.get("contract_version") or COMMAND_RESULT_VERSION),
            command=str(value.get("command") or ""),
            changed=bool(value.get("changed")),
            snapshot=copy.deepcopy(dict(value.get("snapshot") or {})),
            fingerprint=str(value.get("fingerprint") or ""),
        )

    def to_dict(self, *, copy_snapshot: bool = True) -> dict[str, Any]:
        # R6.2: SharedCoreAPI may transfer the already-isolated CommandResult
        # snapshot without cloning it a second time.  Public/default behaviour
        # remains defensive.
        snapshot = copy.deepcopy(self.snapshot) if copy_snapshot else self.snapshot
        return {
            "contract_version": self.contract_version,
            "command": self.command,
            "changed": self.changed,
            "snapshot": snapshot,
            "fingerprint": self.fingerprint,
        }


class ProjectCommandDispatcher:
    """Wykonuje R7.1 Shared Command Contract na headless snapshotcie projektu."""

    _ALIASES = {"texts": "text_items", "constraints": "_project_constraints"}
    _RESERVED_PATCH_KEYS = frozenset({"holes", "texts", "text_items", "constraints", "_project_constraints", "displays", "user_presets"})

    def __init__(
        self,
        project: Mapping[str, Any] | None,
        *,
        preset_service: PresetService | None = None,
        history_limit: int = 200,
    ) -> None:
        owned = canonical_project_snapshot(project)
        self._initialize_owned_snapshot(owned, preset_service=preset_service, history_limit=history_limit)

    @classmethod
    def _from_owned_canonical_snapshot(
        cls,
        snapshot: dict[str, Any],
        *,
        preset_service: PresetService | None = None,
        history_limit: int = 200,
        fingerprint: str | None = None,
    ) -> "ProjectCommandDispatcher":
        """Construct from a fresh canonical snapshot whose ownership is transferred.

        Internal R6.2 fast path.  The caller must not retain/mutate ``snapshot``.
        SharedCoreAPI uses it only with a snapshot it has just canonicalized.
        """
        if not isinstance(snapshot, dict):
            raise TypeError("Canonical snapshot musi być słownikiem.")
        obj = cls.__new__(cls)
        obj._initialize_owned_snapshot(
            snapshot, preset_service=preset_service, history_limit=history_limit, fingerprint=fingerprint
        )
        return obj

    def _initialize_owned_snapshot(
        self,
        snapshot: dict[str, Any],
        *,
        preset_service: PresetService | None,
        history_limit: int,
        fingerprint: str | None = None,
    ) -> None:
        self._project = snapshot
        had_displays = "displays" in self._project
        self._project.setdefault("displays", [])
        if not isinstance(self._project["displays"], list):
            raise TypeError("Pole displays musi być listą.")
        self._preset_service = preset_service or PresetService({})
        # History owns old immutable-by-convention snapshots together with the
        # fingerprint already computed for them.  No re-clone/re-hash on undo.
        self._undo: list[tuple[dict[str, Any], str]] = []
        self._redo: list[tuple[dict[str, Any], str]] = []
        self._history_limit = max(1, int(history_limit))
        # A supplied fingerprint belongs to the caller's pre-owned canonical
        # snapshot.  If R7 compatibility adds the missing displays collection
        # here, that snapshot changed and the fingerprint must be refreshed.
        self._fingerprint = fingerprint if (fingerprint and had_displays) else fingerprint_canonical_project_snapshot(self._project)

    @property
    def snapshot(self) -> dict[str, Any]:
        # Public isolation is preserved, but canonicalization is not repeated.
        return copy.deepcopy(self._project)

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    def execute(self, envelope: CommandEnvelope) -> CommandResult:
        if not isinstance(envelope, CommandEnvelope):
            raise TypeError("execute() wymaga CommandEnvelope")
        name = str(envelope.command)
        if name not in command_names():
            raise KeyError(f"Nieznana komenda Shared Command Contract: {name}")
        payload = validate_command_payload(name, envelope.payload)

        if name == "history.undo":
            return self._execute_history(name, payload, undo=True)
        if name == "history.redo":
            return self._execute_history(name, payload, undo=False)

        # ``self._project`` is private and canonical.  Mutate exactly one deep
        # copy, then hash that owned candidate directly.  This removes the R6.1
        # chain of snapshot -> deepcopy -> canonical snapshot -> re-snapshot.
        before = self._project
        before_fingerprint = self._fingerprint
        candidate = copy.deepcopy(before)
        self._dispatch_mutation(name, payload, candidate)
        candidate.setdefault("displays", [])
        after_fingerprint = fingerprint_canonical_project_snapshot(candidate)
        changed = after_fingerprint != before_fingerprint
        if changed:
            # Ownership of the previous private snapshot moves into history; it
            # will never be mutated again, so another deepcopy is unnecessary.
            self._undo.append((before, before_fingerprint))
            if len(self._undo) > self._history_limit:
                del self._undo[:-self._history_limit]
            self._redo.clear()
            self._project = candidate
            self._fingerprint = after_fingerprint
        return CommandResult(
            contract_version=COMMAND_RESULT_VERSION,
            command=name,
            changed=changed,
            snapshot=copy.deepcopy(self._project),
            fingerprint=self._fingerprint,
        )

    def _execute_history(self, name: str, payload: Mapping[str, Any], *, undo: bool) -> CommandResult:
        steps = int(payload["steps"])
        source = self._undo if undo else self._redo
        target = self._redo if undo else self._undo
        if not source:
            return CommandResult(
                contract_version=COMMAND_RESULT_VERSION, command=name, changed=False,
                snapshot=copy.deepcopy(self._project), fingerprint=self._fingerprint,
            )
        before_fp = self._fingerprint
        applied = 0
        while applied < steps and source:
            target.append((self._project, self._fingerprint))
            self._project, self._fingerprint = source.pop()
            self._project.setdefault("displays", [])
            applied += 1
        if len(target) > self._history_limit:
            del target[:-self._history_limit]
        changed = self._fingerprint != before_fp
        return CommandResult(
            contract_version=COMMAND_RESULT_VERSION, command=name, changed=changed,
            snapshot=copy.deepcopy(self._project), fingerprint=self._fingerprint,
        )

    def _dispatch_mutation(self, name: str, payload: Mapping[str, Any], project: dict[str, Any]) -> None:
        if name == "project.patch_params":
            self._patch_params(project, payload)
            return
        if name == "placement.apply":
            self._placement_apply(project, payload)
            return
        if name.startswith("hole."):
            self._collection_command(project, "holes", name.split(".", 1)[1], payload)
            return
        if name.startswith("text."):
            self._collection_command(project, "texts", name.split(".", 1)[1], payload)
            return
        if name.startswith("display."):
            self._display_command(project, name.split(".", 1)[1], payload)
            return
        if name.startswith("constraint."):
            self._collection_command(project, "constraints", name.split(".", 1)[1], payload)
            return
        if name == "preset.instantiate":
            self._preset_instantiate(project, payload)
            return
        if name == "preset.user_save":
            self._preset_user_save(project, payload)
            return
        if name == "preset.fast_apply":
            self._preset_fast_apply(project, payload)
            return
        if name == "repair.apply":
            self._apply_repair(project, payload)
            return
        raise KeyError(f"Brak headless handlera dla komendy: {name}")

    @staticmethod
    def _selector_index(items: list[dict[str, Any]], selector: Mapping[str, Any]) -> int:
        if "id" in selector:
            wanted = str(selector["id"])
            for index, item in enumerate(items):
                if str(item.get("id") or "") == wanted or str(item.get("_core_id") or "") == wanted:
                    return index
            raise KeyError(f"Nie znaleziono elementu: {wanted}")
        index = int(selector.get("index", -1))
        if not 0 <= index < len(items):
            raise IndexError(f"Indeks poza zakresem: {index}")
        return index

    @staticmethod
    def _stable_id(prefix: str, project: Mapping[str, Any], seed: Mapping[str, Any], ordinal: int) -> str:
        raw = json.dumps(
            {"project": fingerprint_canonical_project_snapshot(project), "seed": seed, "ordinal": int(ordinal)},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        return f"{prefix}_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"

    @staticmethod
    def _enabled(value: Any) -> bool:
        return value is not False and value != 0 and str(value).lower() != "false"

    @classmethod
    def _normalize_hole_item(cls, item: Mapping[str, Any], ordinal: int) -> dict[str, Any]:
        out = copy.deepcopy(dict(item))
        out["name"] = str(out.get("name") or out.get("label") or f"Otwór {ordinal + 1}")
        out["enabled"] = cls._enabled(out.get("enabled", True))
        out["wall"] = str(out.get("wall") or "panel_front")
        out["type"] = str(out.get("type") or "circle").lower()
        out["feature_mode"] = str(out.get("feature_mode") or "cut")
        out["feature_depth"] = float(out.get("feature_depth", out.get("depth", 1.0)) or 0.0)
        for key in ("x", "y", "z", "w", "h", "radius"):
            try:
                out[key] = float(out[key])
            except (KeyError, TypeError, ValueError):
                pass
        if "w" not in out:
            out["w"] = float(out.get("radius", 4.0) or 4.0) * 2.0
        if out["type"] == "circle":
            out["h"] = float(out["w"])
            out["radius"] = 0.0
        else:
            out.setdefault("h", float(out["w"]))
            out.setdefault("radius", float(out["w"]) / 2.0)
        for axis in ("x", "y", "z"):
            out.setdefault(axis, 0.0)
        return out

    @classmethod
    def _normalize_text_item(cls, item: Mapping[str, Any], ordinal: int) -> dict[str, Any]:
        out = copy.deepcopy(dict(item))
        out["text"] = str(out.get("text") or out.get("label") or f"Napis {ordinal + 1}")
        out["name"] = str(out.get("name") or out["text"] or f"Napis {ordinal + 1}")
        out["wall"] = str(out.get("wall") or "lid")
        out["mode"] = str(out.get("mode") or "engraved")
        defaults = {"x": 0.0, "y": 0.0, "z": 0.0, "size": 5.0, "depth": 0.5, "rotate": 0.0, "spacing": 1.0}
        for key, default in defaults.items():
            try:
                out[key] = float(out.get(key, default))
            except (TypeError, ValueError):
                out[key] = default
        out["font"] = str(out.get("font") or "Liberation Sans")
        out["align"] = str(out.get("align") or "center")
        out["enabled"] = cls._enabled(out.get("enabled", True))
        out["locked"] = bool(out.get("locked", False))
        return out

    @classmethod
    def _normalize_collection_item(cls, collection: str, item: Mapping[str, Any], ordinal: int) -> dict[str, Any]:
        if collection == "holes":
            return cls._normalize_hole_item(item, ordinal)
        if collection == "texts":
            return cls._normalize_text_item(item, ordinal)
        return copy.deepcopy(dict(item))

    def _prepare_new_item(self, project: Mapping[str, Any], collection: str, item: Mapping[str, Any], ordinal: int) -> dict[str, Any]:
        out = self._normalize_collection_item(collection, item, ordinal)
        singular = collection.rstrip("s")
        out.setdefault("id", self._stable_id(singular, project, out, ordinal))
        out.setdefault("_core_id", self._stable_id(f"{singular}_core", project, out, ordinal))
        return out

    @staticmethod
    def _state_for(project: dict[str, Any]) -> ProjectState:
        return ProjectState(
            params={},
            holes=project.setdefault("holes", []),
            texts=project.setdefault("texts", []),
            constraints=project.setdefault("constraints", []),
        )

    def _sync_alias(self, project: dict[str, Any], collection: str) -> None:
        alias = self._ALIASES.get(collection)
        if alias:
            project[alias] = copy.deepcopy(project[collection])

    def _collection_command(self, project: dict[str, Any], collection: str, operation: str, payload: Mapping[str, Any]) -> None:
        items = project.setdefault(collection, [])
        if not isinstance(items, list):
            raise TypeError(f"Pole {collection} musi być listą")
        service = ProjectCommandService(self._state_for(project))

        if operation == "add":
            item = self._prepare_new_item(project, collection, payload["item"], len(items))
            service.add_many(collection, [item], id_prefix=collection.rstrip("s"))
        elif operation == "update":
            index = self._selector_index(items, payload["selector"])
            original = copy.deepcopy(items[index])
            updated = copy.deepcopy(original)
            updated.update(copy.deepcopy(dict(payload["changes"])))
            updated = self._normalize_collection_item(collection, updated, index)
            if collection == "holes":
                db9_types = {"db9", "db9_module", "d-sub", "dsub"}
                if str(original.get("type") or "").lower() in db9_types and str(updated.get("type") or "").lower() not in db9_types:
                    updated.pop("group_id", None)
                    updated.pop("group_name", None)
                    updated.pop("group_role", None)
            service.update(collection, index, updated)
        elif operation == "delete":
            index = self._selector_index(items, payload["selector"])
            service.remove(collection, [index])
        elif operation == "move":
            index = self._selector_index(items, payload["selector"])
            service.move(collection, index, **dict(payload["coordinates"]))
        elif operation == "reorder":
            index = self._selector_index(items, payload["selector"])
            service.reorder(collection, index, int(payload["target_index"]))
        elif operation == "duplicate":
            index = self._selector_index(items, payload["selector"])
            duplicate = copy.deepcopy(items[index])
            for axis, delta in dict(payload.get("offset") or {}).items():
                if axis in {"x", "y", "z"}:
                    duplicate[axis] = float(duplicate.get(axis, 0.0) or 0.0) + float(delta)
            duplicate.pop("id", None)
            duplicate.pop("_core_id", None)
            if collection == "holes":
                duplicate.pop("preset_instance_id", None)
                duplicate.pop("group_id", None)
            duplicate = self._prepare_new_item(project, collection, duplicate, len(items))
            service.add_many(collection, [duplicate], id_prefix=collection.rstrip("s"))
        elif operation == "mirror":
            index = self._selector_index(items, payload["selector"])
            axis = str(payload["axis"])
            make_copy = bool(payload.get("make_copy", False))
            mirrored = copy.deepcopy(items[index])
            mirrored[axis] = -float(mirrored.get(axis, 0.0) or 0.0)
            if make_copy:
                mirrored.pop("id", None)
                mirrored.pop("_core_id", None)
                if collection == "holes":
                    mirrored.pop("preset_instance_id", None)
                    mirrored.pop("group_id", None)
                mirrored = self._prepare_new_item(project, collection, mirrored, len(items))
                service.add_many(collection, [mirrored], id_prefix=collection.rstrip("s"))
            else:
                service.update(collection, index, mirrored)
        elif operation == "series" and collection == "holes":
            index = self._selector_index(items, payload["selector"])
            source = copy.deepcopy(items[index])
            count = int(payload["count"])
            step = dict(payload["step"])
            copies: list[dict[str, Any]] = []
            for number in range(1, count + 1):
                item = copy.deepcopy(source)
                for axis in ("x", "y", "z"):
                    delta = float(step.get(axis, 0.0) or 0.0) + float(step.get(f"d{axis}", 0.0) or 0.0)
                    item[axis] = float(source.get(axis, 0.0) or 0.0) + delta * number
                item.pop("id", None)
                item.pop("_core_id", None)
                item.pop("preset_instance_id", None)
                item.pop("group_id", None)
                copies.append(self._prepare_new_item(project, collection, item, len(items) + len(copies)))
            service.add_many(collection, copies, id_prefix="hole")
        else:
            raise KeyError(f"Nieobsługiwana operacja {collection}.{operation}")
        self._sync_alias(project, collection)

    def _placement_apply(self, project: dict[str, Any], payload: Mapping[str, Any]) -> None:
        collection = str(payload.get("collection") or "holes")
        if collection not in {"holes", "texts", "displays"}:
            raise ValueError(f"Nieobsługiwana kolekcja pozycjonowania: {collection}")
        changes = payload.get("resolved_changes")
        if not isinstance(changes, Mapping) or not changes:
            raise ValueError("placement.apply wymaga współrzędnych wyliczonych przez ProjectController.")
        if collection == "displays":
            self._display_command(project, "update", {"selector": payload["selector"], "changes": dict(changes)})
        else:
            self._collection_command(project, collection, "update", {"selector": payload["selector"], "changes": dict(changes)})

    def _display_command(self, project: dict[str, Any], operation: str, payload: Mapping[str, Any]) -> None:
        displays = project.setdefault("displays", [])
        if not isinstance(displays, list):
            raise TypeError("Pole displays musi być listą")
        if operation == "add":
            displays.append(self._prepare_new_item(project, "displays", payload["item"], len(displays)))
            return
        index = self._selector_index(displays, payload["selector"])
        if operation == "update":
            displays[index].update(copy.deepcopy(dict(payload["changes"])))
        elif operation == "delete":
            del displays[index]
        elif operation == "duplicate":
            item = copy.deepcopy(displays[index])
            for axis, delta in dict(payload.get("offset") or {}).items():
                if axis in {"x", "y", "z"}:
                    item[axis] = float(item.get(axis, 0.0) or 0.0) + float(delta)
            item.pop("id", None)
            item.pop("_core_id", None)
            displays.insert(index + 1, self._prepare_new_item(project, "displays", item, len(displays)))
        elif operation == "move":
            for axis, value in dict(payload["coordinates"]).items():
                if axis in {"x", "y", "z"}:
                    displays[index][axis] = float(value)
                elif axis in {"dx", "dy", "dz"}:
                    base = axis[1]
                    displays[index][base] = float(displays[index].get(base, 0.0) or 0.0) + float(value)
        elif operation == "lock":
            displays[index]["locked"] = bool(payload["locked"])
        elif operation == "reorder":
            target = int(payload["target_index"])
            if not 0 <= target < len(displays):
                raise IndexError("Indeks zmiany kolejności display poza zakresem")
            item = displays.pop(index)
            displays.insert(target, item)
        else:
            raise KeyError(f"Nieobsługiwana operacja display.{operation}")

    def _patch_params(self, project: dict[str, Any], payload: Mapping[str, Any]) -> None:
        changes = copy.deepcopy(dict(payload["changes"]))
        reserved = sorted(self._RESERVED_PATCH_KEYS.intersection(changes))
        if reserved:
            raise ValueError(f"project.patch_params nie może modyfikować kolekcji: {', '.join(reserved)}")
        project.update(changes)

    def _preset_user_save(self, project: dict[str, Any], payload: Mapping[str, Any]) -> None:
        key = str(payload["key"])
        definition = copy.deepcopy(dict(payload.get("normalized_definition") or payload.get("definition") or {}))
        if not definition:
            raise ValueError("preset.user_save wymaga zwalidowanej definicji.")
        store = project.setdefault("user_presets", {})
        if not isinstance(store, dict):
            raise TypeError("Pole user_presets musi być obiektem.")
        store[key] = definition

    def _preset_fast_apply(self, project: dict[str, Any], payload: Mapping[str, Any]) -> None:
        items = [copy.deepcopy(dict(item)) for item in (payload.get("resolved_items") or [])]
        if not items:
            raise ValueError("preset.fast_apply wymaga elementów wyliczonych przez ProjectController.")
        key = str(payload["key"])
        source_name = str(payload.get("source_name") or key)
        definition = copy.deepcopy(dict(payload.get("preset_definition") or {}))
        instance_id = self._stable_id(
            "preset_instance", project,
            {"key": key, "wall": payload.get("wall"), "placement_intent": payload.get("placement_intent")},
            len(project.get("holes") or []),
        )
        self._preset_service.stamp_instance(source_name, items, preset=definition, instance_id=instance_id)
        prepared = [
            self._prepare_new_item(project, "holes", item, len(project.get("holes") or []) + i)
            for i, item in enumerate(items)
        ]
        ProjectCommandService(self._state_for(project)).add_many("holes", prepared, id_prefix="hole")

    def _preset_instantiate(self, project: dict[str, Any], payload: Mapping[str, Any]) -> None:
        name = str(payload["name"])
        overrides = copy.deepcopy(dict(payload.get("overrides") or {}))
        if is_system_preset(name):
            apply_system_preset(project, name, overrides)
            return
        preset = copy.deepcopy(self._preset_service.get(name) or {})
        if not preset:
            raise KeyError(f"Nie znaleziono presetu: {name}")
        if self._preset_service.is_compound(name):
            raw = preset.get("items") if isinstance(preset.get("items"), list) else preset.get("children")
            items = [copy.deepcopy(dict(item)) for item in (raw or [])]
            common_overrides = copy.deepcopy(overrides)
            translation = dict(common_overrides.pop("translate", {}) or {})
            for item in items:
                item.update(common_overrides)
                for axis in ("x", "y", "z"):
                    if axis in translation:
                        item[axis] = float(item.get(axis, 0.0) or 0.0) + float(translation[axis])
        else:
            items = [self._preset_service.build_single_hole(name, overrides)]
        if not items:
            raise ValueError(f"Preset {name} nie zawiera elementów")
        instance_id = self._stable_id("preset_instance", project, {"name": name, "overrides": overrides}, len(project.get("holes") or []))
        self._preset_service.stamp_instance(name, items, preset=preset, instance_id=instance_id)
        prepared = [self._prepare_new_item(project, "holes", item, len(project.get("holes") or []) + i) for i, item in enumerate(items)]
        service = ProjectCommandService(self._state_for(project))
        service.add_many("holes", prepared, id_prefix="hole")

    @staticmethod
    def _num(project: Mapping[str, Any], key: str, default: float = 0.0) -> float:
        try:
            return float(project.get(key, default))
        except (TypeError, ValueError):
            return float(default)

    def _safe_repair_ids(self, project: Mapping[str, Any]) -> list[str]:
        w = self._num(project, "case_w", 70.0)
        l = self._num(project, "case_l", 90.0)
        h = self._num(project, "case_h", 30.0)
        wall = self._num(project, "wall", 2.0)
        bottom = self._num(project, "bottom", 2.0)
        roof = self._num(project, "lid_th", 2.0)
        split = self._num(project, "split_z", h * 0.55)
        radius = self._num(project, "corner_r", 4.0)
        result: list[str] = []
        if w <= 0 or l <= 0 or h <= 0:
            result.append("dimensions")
        if wall < 1.2:
            result.append("wall")
        if bottom < 1.2 or roof < 1.2:
            result.append("plates")
        if radius < 0 or radius > min(max(w, 1.0), max(l, 1.0)) / 2.0:
            result.append("radius")
        if split <= bottom or split >= h - roof:
            result.append("split")
        inner_w = max(1.0, w - 2.0 * max(wall, 1.2))
        inner_l = max(1.0, l - 2.0 * max(wall, 1.2))
        for side in ("front", "back"):
            if not project.get(f"{side}_panel_enabled"):
                continue
            pw = self._num(project, f"{side}_panel_w")
            ph = self._num(project, f"{side}_panel_h")
            px = self._num(project, f"{side}_panel_x")
            pz = self._num(project, f"{side}_panel_z")
            if pw <= 0 or ph <= 0 or abs(px) + pw / 2.0 > w / 2.0 or pz - ph / 2.0 < 0 or pz + ph / 2.0 > h:
                result.append(f"panel_{side}")
        lipo_on = bool(project.get("lipo_enabled") or project.get("battery_enabled") or project.get("lipo_pocket_enabled") or project.get("battery_lipo_enabled"))
        if lipo_on:
            lw = self._num(project, "battery_lipo_w", self._num(project, "lipo_w", 35.0))
            ll = self._num(project, "battery_lipo_l", self._num(project, "lipo_l", 45.0))
            lx = self._num(project, "battery_lipo_x", self._num(project, "lipo_x", 0.0))
            ly = self._num(project, "battery_lipo_y", self._num(project, "lipo_y", 0.0))
            if abs(lx) + lw / 2.0 > inner_w / 2.0 or abs(ly) + ll / 2.0 > inner_l / 2.0:
                result.append("lipo")
        return result or ["normalize"]

    def _apply_repair(self, project: dict[str, Any], payload: Mapping[str, Any]) -> None:
        repair_id = str(payload["repair_id"])
        if repair_id == "all_safe":
            for item in self._safe_repair_ids(project):
                self._apply_repair(project, {"repair_id": item, "options": payload.get("options") or {}})
            return
        if repair_id in {"normalize_text_aliases", "normalize"}:
            canonical = canonical_project_snapshot(project)
            project.clear()
            project.update(canonical)
            if repair_id == "normalize":
                protected_prefixes = ("pcb_",)
                for key, value in list(project.items()):
                    if key.startswith(protected_prefixes):
                        continue
                    if isinstance(value, str) and value.strip():
                        try:
                            project[key] = float(value)
                        except ValueError:
                            pass
            return
        if repair_id == "dimensions":
            project["case_w"] = max(20.0, self._num(project, "case_w", 70.0))
            project["case_l"] = max(20.0, self._num(project, "case_l", 90.0))
            project["case_h"] = max(10.0, self._num(project, "case_h", 30.0))
            return
        if repair_id == "wall":
            project["wall"] = max(1.2, self._num(project, "wall", 2.0))
            return
        if repair_id == "plates":
            project["bottom"] = max(1.2, self._num(project, "bottom", 2.0))
            project["lid_th"] = max(1.2, self._num(project, "lid_th", 2.0))
            return
        if repair_id == "radius":
            w = max(1.0, self._num(project, "case_w", 70.0))
            l = max(1.0, self._num(project, "case_l", 90.0))
            project["corner_r"] = max(0.0, min(self._num(project, "corner_r", 4.0), min(w, l) / 2.0))
            return
        if repair_id == "split":
            h = max(10.0, self._num(project, "case_h", 30.0))
            bottom = max(0.5, self._num(project, "bottom", 2.0))
            roof = max(0.5, self._num(project, "lid_th", 2.0))
            project["split_z"] = max(bottom + 0.5, min(h - roof - 0.5, h * 0.55))
            return
        if repair_id == "lipo":
            w = max(1.0, self._num(project, "case_w", 70.0) - 2.0 * max(1.2, self._num(project, "wall", 2.0)) - 4.0)
            l = max(1.0, self._num(project, "case_l", 90.0) - 2.0 * max(1.2, self._num(project, "wall", 2.0)) - 4.0)
            project["battery_lipo_w"] = min(max(1.0, self._num(project, "battery_lipo_w", 35.0)), w)
            project["battery_lipo_l"] = min(max(1.0, self._num(project, "battery_lipo_l", 45.0)), l)
            project["battery_lipo_x"] = 0.0
            project["battery_lipo_y"] = 0.0
            return
        if repair_id.startswith("panel_") and repair_id[6:] in {"front", "back"}:
            side = repair_id[6:]
            case_w = max(20.0, self._num(project, "case_w", 70.0))
            case_h = max(10.0, self._num(project, "case_h", 30.0))
            max_w, max_h = max(1.0, case_w - 4.0), max(1.0, case_h - 2.0)
            pw = min(max(1.0, self._num(project, f"{side}_panel_w", max_w)), max_w)
            ph = min(max(1.0, self._num(project, f"{side}_panel_h", max_h)), max_h)
            px = max(-case_w / 2 + pw / 2, min(self._num(project, f"{side}_panel_x", 0.0), case_w / 2 - pw / 2))
            pz = max(ph / 2, min(self._num(project, f"{side}_panel_z", case_h / 2), case_h - ph / 2))
            project[f"{side}_panel_w"] = pw
            project[f"{side}_panel_h"] = ph
            project[f"{side}_panel_x"] = px
            project[f"{side}_panel_z"] = pz
            return
        raise KeyError(f"Nieznana bezpieczna naprawa: {repair_id}")
