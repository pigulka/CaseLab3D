from __future__ import annotations

"""R8.3 — Core-owned fast preset orchestration.

The existing :class:`PresetService` remains the canonical library/instance
service.  PresetManager adds only the R8.3 concerns: a small stable fast-preset
catalog, project-local USER definitions, validation and PlacementEngine-based
placement preparation.  It is deliberately UI-free.
"""

import copy
import re
from hashlib import sha256
from typing import Any, Mapping

from .placement_engine import PlacementEngine
from .preset_service import PresetService


_ALLOWED_WALLS = {"front", "back", "left", "right", "lid", "bottom", "panel_front", "panel_back"}
_ALLOWED_SNAP = {
    "center", "edge_left", "edge_right", "edge_top", "edge_bottom",
    "corner_top_left", "corner_top_right", "corner_bottom_left", "corner_bottom_right",
}


class PresetManager:
    """Unified fast-preset facade over the existing CaseLab preset library."""

    FAST_PRESETS: dict[str, dict[str, Any]] = {
        "usb_c": {"source": "USB-C", "default_snap": "center"},
        "rj45": {"source": "RJ45", "default_snap": "center"},
        "dc_jack": {"source": "DC Jack 5.5", "default_snap": "center"},
        "oled_096": {"source": "OLED 0.96 — okno 23.5×12.5", "default_snap": "center"},
        "lcd_1602": {"source": "LCD 1602 — okno 72×25", "default_snap": "center"},
        "fan_20": {"source": "Zestaw FAN 20 — krzyż + słupki", "default_snap": "center"},
        "fan_30": {"source": "Zestaw FAN 30 — krzyż + słupki", "default_snap": "center"},
        "fan_40": {"source": "Zestaw FAN 40 — krzyż + słupki", "default_snap": "center"},
    }

    def __init__(self, preset_service: PresetService, placement: PlacementEngine) -> None:
        self.service = preset_service
        self.placement = placement

    @staticmethod
    def _safe_key(value: Any) -> str:
        key = str(value or "").strip().lower().replace(" ", "_")
        if not re.fullmatch(r"[a-z0-9_\-]{1,64}", key):
            raise ValueError("Klucz presetu USER może zawierać tylko a-z, 0-9, '_' i '-'.")
        return key

    @staticmethod
    def _positive_number(value: Any, label: str) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{label} musi być liczbą.") from exc
        if number <= 0:
            raise ValueError(f"{label} musi być większe od 0.")
        return number

    def validate_user_definition(self, key: Any, definition: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
        if not isinstance(definition, Mapping):
            raise ValueError("Definicja presetu USER musi być obiektem.")
        key = self._safe_key(key)
        data = copy.deepcopy(dict(definition))
        data["name"] = str(data.get("name") or key).strip()
        if not data["name"]:
            raise ValueError("Preset USER wymaga nazwy.")
        preset_type = str(data.get("type") or "rect").strip().lower()
        data["type"] = preset_type

        compound = preset_type == "compound" or isinstance(data.get("children"), list) or isinstance(data.get("items"), list)
        if compound:
            children = data.get("children") if isinstance(data.get("children"), list) else data.get("items")
            if not children:
                raise ValueError("Preset złożony USER musi zawierać elementy.")
            normalized_children: list[dict[str, Any]] = []
            for index, raw in enumerate(children):
                if not isinstance(raw, Mapping):
                    raise ValueError(f"Element {index + 1} presetu USER nie jest obiektem.")
                item = copy.deepcopy(dict(raw))
                item["w"] = self._positive_number(item.get("w"), f"Element {index + 1}: w")
                item["h"] = self._positive_number(item.get("h", item["w"]), f"Element {index + 1}: h")
                item["type"] = str(item.get("type") or "rect")
                normalized_children.append(item)
            data["type"] = "compound"
            data["children"] = normalized_children
            data.pop("items", None)
            data["w"] = self._positive_number(data.get("w", max(item["w"] for item in normalized_children)), "w")
            data["h"] = self._positive_number(data.get("h", max(item["h"] for item in normalized_children)), "h")
        else:
            data["w"] = self._positive_number(data.get("w"), "w")
            data["h"] = self._positive_number(data.get("h", data["w"]), "h")

        walls = data.get("recommended_walls") or data.get("recommended_surfaces") or ["front", "back", "left", "right", "lid"]
        if not isinstance(walls, (list, tuple)):
            raise ValueError("recommended_walls musi być listą.")
        normalized_walls = [str(w).strip().lower() for w in walls if str(w).strip()]
        if not normalized_walls or any(w not in _ALLOWED_WALLS for w in normalized_walls):
            raise ValueError("Preset USER zawiera nieobsługiwaną ścianę.")
        data["recommended_walls"] = normalized_walls
        data.pop("recommended_surfaces", None)

        default_snap = str(data.get("default_snap") or "center").strip().lower()
        if default_snap not in _ALLOWED_SNAP:
            raise ValueError("Nieobsługiwana domyślna intencja snapowania presetu USER.")
        data["default_snap"] = default_snap
        data["category"] = str(data.get("category") or "USER")
        data["library_pack"] = "project_user"
        data["preset_id"] = str(data.get("preset_id") or f"clpreset:project:{sha256(key.encode('utf-8')).hexdigest()[:20]}")
        return key, data

    @staticmethod
    def _catalog_row(key: str, source_name: str, definition: Mapping[str, Any], *, user: bool, default_snap: str | None = None) -> dict[str, Any]:
        return {
            "key": key,
            "source_name": source_name,
            "name": str(definition.get("name") or source_name),
            "category": str(definition.get("category") or ("USER" if user else "")),
            "subcategory": str(definition.get("subcategory") or ""),
            "type": str(definition.get("type") or "rect"),
            "w": float(definition.get("w") or 0.0),
            "h": float(definition.get("h") or definition.get("w") or 0.0),
            "description": str(definition.get("note") or definition.get("description") or ""),
            "recommended_walls": list(definition.get("recommended_walls") or definition.get("recommended_surfaces") or []),
            "default_snap": str(default_snap or definition.get("default_snap") or "center"),
            "compound": bool(str(definition.get("type") or "") == "compound" or isinstance(definition.get("children"), list) or isinstance(definition.get("items"), list)),
            "user": bool(user),
        }

    def catalog(self, project: Mapping[str, Any] | None = None) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for key, meta in self.FAST_PRESETS.items():
            source = str(meta["source"])
            definition = copy.deepcopy(self.service.get(source) or {})
            if not definition:
                continue
            items.append(self._catalog_row(key, source, definition, user=False, default_snap=str(meta.get("default_snap") or "center")))

        user_presets = (project or {}).get("user_presets") or {}
        if isinstance(user_presets, Mapping):
            for raw_key in sorted(user_presets):
                try:
                    key, definition = self.validate_user_definition(raw_key, user_presets[raw_key])
                except (TypeError, ValueError):
                    continue
                items.append(self._catalog_row(key, str(definition.get("name") or key), definition, user=True))
        return {"count": len(items), "items": items, "keys": [row["key"] for row in items]}

    def definition(self, project: Mapping[str, Any], key: str) -> tuple[str, dict[str, Any], bool]:
        key = self._safe_key(key)
        user_presets = project.get("user_presets") or {}
        if isinstance(user_presets, Mapping) and key in user_presets:
            _, definition = self.validate_user_definition(key, user_presets[key])
            return str(definition.get("name") or key), definition, True
        meta = self.FAST_PRESETS.get(key)
        if not meta:
            raise KeyError(f"Nieznany szybki preset: {key}")
        source = str(meta["source"])
        definition = copy.deepcopy(self.service.get(source) or {})
        if not definition:
            raise KeyError(f"Brak definicji bibliotecznej presetu: {source}")
        definition.setdefault("default_snap", str(meta.get("default_snap") or "center"))
        return source, definition, False

    def resolve_apply(self, project: Mapping[str, Any], payload: Mapping[str, Any]) -> dict[str, Any]:
        key = self._safe_key(payload.get("key"))
        source_name, definition, user = self.definition(project, key)
        wall = str(payload.get("wall") or (definition.get("recommended_walls") or ["front"])[0]).strip().lower()
        if wall not in _ALLOWED_WALLS:
            raise ValueError(f"Nieobsługiwana ściana presetu: {wall}")
        intent = str(payload.get("placement_intent") or definition.get("default_snap") or "center").strip().lower()
        if intent not in _ALLOWED_SNAP:
            raise ValueError(f"Nieobsługiwana intencja snapowania: {intent}")
        margin = max(0.0, float(payload.get("margin", PlacementEngine.DEFAULT_MARGIN)))

        compound = str(definition.get("type") or "") == "compound" or isinstance(definition.get("children"), list) or isinstance(definition.get("items"), list)
        if compound:
            raw = definition.get("children") if isinstance(definition.get("children"), list) else definition.get("items")
            items = [copy.deepcopy(dict(item)) for item in (raw or [])]
        else:
            item = copy.deepcopy(dict(definition))
            for meta_key in PresetService.META_KEYS | {"description", "default_snap", "recommended_surfaces", "recommended_walls", "library_pack"}:
                item.pop(meta_key, None)
            item.setdefault("name", source_name)
            items = [item]
        if not items:
            raise ValueError(f"Preset {source_name} nie zawiera elementów.")

        proxy = {
            "wall": wall,
            "type": "rect",
            "w": float(definition.get("w") or max(float(item.get("w") or 1.0) for item in items)),
            "h": float(definition.get("h") or max(float(item.get("h") or item.get("w") or 1.0) for item in items)),
            "x": 0.0, "y": 0.0, "z": 0.0,
        }
        placement = self.placement.resolve(project, proxy, intent, margin=margin)
        if placement.collisions and not bool(payload.get("allow_collision", False)):
            details = "; ".join(row.message for row in placement.collisions)
            raise ValueError(details or "Kolizja szybkiego presetu.")

        frame = self.placement.surface_frame(project, wall)
        anchor_u = float(placement.changes[frame.axis_u])
        anchor_v = float(placement.changes[frame.axis_v])
        for item in items:
            item["wall"] = wall
            item[frame.axis_u] = float(item.get(frame.axis_u, 0.0) or 0.0) + anchor_u
            item[frame.axis_v] = float(item.get(frame.axis_v, 0.0) or 0.0) + anchor_v

        return {
            "key": key,
            "wall": wall,
            "placement_intent": intent,
            "margin": margin,
            "resolved_items": items,
            "preset_definition": copy.deepcopy(definition),
            "source_name": source_name,
            "user": user,
            "placement_meta": placement.to_dict(),
        }
