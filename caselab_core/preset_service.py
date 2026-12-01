from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Iterable, Mapping, MutableMapping
from uuid import uuid4


PRESET_INSTANCE_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class PresetInstanceDescriptor:
    """Validated provenance attached to one instantiated preset member.

    W1745A keeps the library definition and project instance separate.  The
    descriptor is deliberately small and JSON-safe because it is persisted
    together with the normal hole dictionary in project files and snapshots.
    """

    source_id: str
    source_name: str
    instance_id: str
    kind: str
    member_index: int
    member_id: str
    schema_version: int = PRESET_INSTANCE_SCHEMA_VERSION

    def apply_to(self, item: MutableMapping[str, Any]) -> None:
        item["preset_source_id"] = self.source_id
        item["preset_source_name"] = self.source_name
        item["preset_instance_id"] = self.instance_id
        item["preset_instance_kind"] = self.kind
        item["preset_member_index"] = int(self.member_index)
        item["preset_member_id"] = self.member_id
        item["preset_instance_schema"] = int(self.schema_version)


class PresetService:
    META_KEYS = {
        "note", "tags", "category", "subcategory", "recommended_surfaces",
        "recommended_walls", "source", "favorite", "library_pack",
        "preset_id", "derived_from_preset_id", "derived_from_preset_name",
    }

    def __init__(self, presets=None):
        self.presets = presets or {}

    def get(self, name):
        return self.presets.get(name)

    def names(self):
        return list(self.presets)

    def is_compound(self, name):
        p = self.get(name) or {}
        return p.get("type") == "compound" or isinstance(p.get("items"), list) or isinstance(p.get("children"), list)

    @staticmethod
    def _source_namespace(name: str, preset: Mapping[str, Any] | None = None) -> str:
        preset = preset or {}
        pack = str(preset.get("library_pack", "") or "").strip().lower()
        if str(name or "").startswith("USER: ") or pack in {"user", "użytkownika", "uzytkownika"}:
            return "user"
        if pack:
            return pack.replace(" ", "_")
        return "builtin"

    @classmethod
    def derive_definition_id(cls, name: str, preset: Mapping[str, Any] | None = None) -> str:
        """Return a deterministic ID for legacy definitions without ``preset_id``.

        USER definitions persist this ID on the next save, so a later display
        name change does not have to break instance provenance.
        """
        namespace = cls._source_namespace(name, preset)
        key = f"{namespace}\0{str(name or '').strip()}".encode("utf-8", "replace")
        digest = sha256(key).hexdigest()[:20]
        return f"clpreset:{namespace}:{digest}"

    @classmethod
    def definition_id(cls, name: str, preset: Mapping[str, Any] | None = None) -> str:
        explicit = str((preset or {}).get("preset_id", "") or "").strip()
        return explicit or cls.derive_definition_id(name, preset)

    @classmethod
    def ensure_definition_id(cls, name: str, preset: MutableMapping[str, Any]) -> str:
        preset_id = cls.definition_id(name, preset)
        preset["preset_id"] = preset_id
        return preset_id

    @staticmethod
    def new_instance_id(prefix: str = "pi") -> str:
        return f"{prefix}_{uuid4().hex[:20]}"

    @staticmethod
    def new_group_id(prefix: str = "grp_copy") -> str:
        return f"{prefix}_{uuid4().hex[:16]}"

    @staticmethod
    def new_core_hole_id() -> str:
        return f"hole_{uuid4().hex[:16]}"

    def stamp_instance(
        self,
        name: str,
        items: Iterable[MutableMapping[str, Any]],
        *,
        preset: Mapping[str, Any] | None = None,
        instance_id: str | None = None,
    ) -> str:
        """Attach one instance identity to all project holes created by a preset."""
        definition = preset if preset is not None else (self.get(name) or {})
        source_id = self.definition_id(name, definition)
        instance_id = str(instance_id or self.new_instance_id()).strip()
        kind = "compound" if (
            str(definition.get("type", "")) == "compound"
            or isinstance(definition.get("children"), list)
            or isinstance(definition.get("items"), list)
        ) else "single"

        members = list(items)
        source_children = definition.get("children")
        if not isinstance(source_children, list):
            source_children = definition.get("items") if isinstance(definition.get("items"), list) else []

        for index, item in enumerate(members):
            role = str(item.get("group_role", "") or "").strip()
            if not role and index < len(source_children) and isinstance(source_children[index], Mapping):
                role = str(source_children[index].get("role", "") or "").strip()
            member_id = f"{index}:{role or 'main'}"
            PresetInstanceDescriptor(
                source_id=source_id,
                source_name=str(name or ""),
                instance_id=instance_id,
                kind=kind,
                member_index=index,
                member_id=member_id,
            ).apply_to(item)
        return instance_id

    def reidentify_copied_holes(self, items: Iterable[MutableMapping[str, Any]]) -> dict[str, int]:
        """Make copied holes independent from their source instance/group.

        Existing W1744 copy paths deep-copied ``group_id`` and ``_core_id``.
        That could merge a copy back into the original compound group and could
        duplicate core identifiers.  W1745A assigns fresh IDs while preserving
        source-preset provenance.
        """
        holes = list(items)
        instance_map: dict[str, str] = {}
        group_map: dict[str, str] = {}
        instance_count = 0
        group_count = 0

        for item in holes:
            item["_core_id"] = self.new_core_hole_id()

            old_instance = str(item.get("preset_instance_id", "") or "").strip()
            if old_instance:
                if old_instance not in instance_map:
                    instance_map[old_instance] = self.new_instance_id()
                    instance_count += 1
                item["preset_instance_id"] = instance_map[old_instance]
                item["preset_instance_schema"] = PRESET_INSTANCE_SCHEMA_VERSION

            old_group = str(item.get("group_id", "") or "").strip()
            if old_group:
                if old_group not in group_map:
                    group_map[old_group] = self.new_group_id()
                    group_count += 1
                item["group_id"] = group_map[old_group]

        return {
            "holes": len(holes),
            "instances": instance_count,
            "groups": group_count,
        }

    @staticmethod
    def instance_summary(item: Mapping[str, Any] | None) -> dict[str, Any]:
        item = item or {}
        instance_id = str(item.get("preset_instance_id", "") or "").strip()
        return {
            "is_instance": bool(instance_id),
            "source_id": str(item.get("preset_source_id", "") or ""),
            "source_name": str(item.get("preset_source_name", "") or ""),
            "instance_id": instance_id,
            "kind": str(item.get("preset_instance_kind", "") or ""),
            "member_index": item.get("preset_member_index"),
            "member_id": str(item.get("preset_member_id", "") or ""),
            "schema_version": int(item.get("preset_instance_schema", 0) or 0),
        }

    def build_single_hole(self, name, overrides=None):
        p = self.get(name)
        if not p:
            raise KeyError(f"Nie znaleziono presetu: {name}")
        if self.is_compound(name):
            raise ValueError("Preset jest złożony")
        h = deepcopy(p)
        for key in self.META_KEYS:
            h.pop(key, None)
        h.setdefault("name", name)
        if overrides:
            h.update(overrides)
        return h

    def validate_catalog(self):
        errors = []
        for name, preset in self.presets.items():
            if not isinstance(preset, dict):
                errors.append(f"{name}: definicja nie jest słownikiem")
                continue
            if self.is_compound(name):
                children = preset.get("items") if isinstance(preset.get("items"), list) else preset.get("children")
                if not isinstance(children, list) or not children:
                    errors.append(f"{name}: pusty preset złożony")
            else:
                for key in ("w", "h"):
                    try:
                        if float(preset.get(key, 0)) <= 0:
                            errors.append(f"{name}: {key} <= 0")
                    except Exception:
                        errors.append(f"{name}: {key} nie jest liczbą")
        return errors
