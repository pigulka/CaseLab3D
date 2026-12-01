from __future__ import annotations

"""W1745G — bridge between a project preset instance and the library designer.

The project stores absolute X/Y/Z holes.  The preset editor works in a local A/B
coordinate system.  This module converts in both directions while preserving one
instance anchor, provenance and rigid-group spacing.
"""

from copy import deepcopy
from typing import Any, Iterable, Mapping

from caselab_core.preset_wall_copy import (
    apply_local_ab,
    item_to_local_ab,
    normalize_copy_wall,
    restore_full_single_wall_geometry,
    wall_copy_collision_report,
)


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _source_key_for_items(items: list[Mapping[str, Any]], library: Mapping[str, Any]) -> str:
    names = {str(x.get("preset_source_name", "") or "").strip() for x in items}
    names.discard("")
    if len(names) == 1:
        name = next(iter(names))
        if name in library:
            return name
    ids = {str(x.get("preset_source_id", "") or "").strip() for x in items}
    ids.discard("")
    if len(ids) == 1:
        wanted = next(iter(ids))
        for key, definition in library.items():
            if str((definition or {}).get("preset_id", "") or "").strip() == wanted:
                return str(key)
    return ""


def _member_source_child(item: Mapping[str, Any], source: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    children = (source or {}).get("children", []) if isinstance(source, Mapping) else []
    if not isinstance(children, list):
        return None
    try:
        idx = int(item.get("preset_member_index"))
    except Exception:
        idx = -1
    if 0 <= idx < len(children) and isinstance(children[idx], Mapping):
        return children[idx]
    role = str(item.get("group_role", "") or "").strip()
    if role:
        matches = [c for c in children if isinstance(c, Mapping) and str(c.get("role", "") or "").strip() == role]
        if len(matches) == 1:
            return matches[0]
    return None


def _base_wall(value: Any) -> str:
    wall=str(value or "").strip().lower()
    mapping={
        "front_inside":"front", "back_inside":"back", "left_inside":"left", "right_inside":"right",
        "lid_inside":"lid", "bottom_inside":"bottom", "panel_front":"front", "panel_back":"back",
    }
    return normalize_copy_wall(mapping.get(wall, wall))


def _inside_wall(base_wall: str) -> str:
    return {
        "front": "front_inside", "back": "back_inside",
        "left": "left_inside", "right": "right_inside",
        "lid": "lid_inside", "bottom": "bottom_inside",
    }.get(base_wall, base_wall)


def _wall_mode_for_item(item: Mapping[str, Any], base_wall: str) -> str:
    actual = str(item.get("wall", "") or "").lower()
    return "inside" if actual == _inside_wall(base_wall) and actual != base_wall else ""


def build_instance_definition(
    holes: Iterable[Mapping[str, Any]],
    indices: Iterable[int],
    *,
    library: Mapping[str, Any],
    case_h: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return ``(definition, context)`` for one selected project instance/group."""
    all_holes = list(holes)
    idxs = sorted({int(i) for i in indices if 0 <= int(i) < len(all_holes)})
    if not idxs:
        raise ValueError("Brak elementów presetu do edycji.")
    raw = [all_holes[i] for i in idxs]
    walls = {_base_wall(x.get("wall", "")) for x in raw}
    walls.discard("")
    if len(walls) != 1:
        raise ValueError("Edytor instancji wymaga jednej ściany źródłowej. Wyłącz najpierw rozgrupowanie wielościenne.")
    wall = next(iter(walls))
    restored = [restore_full_single_wall_geometry(x) for x in raw]
    source_key = _source_key_for_items(raw, library)
    source = deepcopy(dict(library.get(source_key) or {})) if source_key else {}
    source_anchor_x = _f(source.get("anchor_x", 0.0))
    source_anchor_y = _f(source.get("anchor_y", 0.0))

    # Recover the actual project-space location of the preset anchor.  When the
    # source definition is known this keeps its original anchor meaningful even
    # after individual members have been manually moved.  Otherwise use the
    # geometric mean as a stable project-only anchor.
    candidates: list[tuple[float, float]] = []
    for item, restored_item in zip(raw, restored):
        a, b = item_to_local_ab(restored_item, wall, case_h=case_h)
        child = _member_source_child(item, source)
        if child is not None:
            candidates.append((
                a - (_f(child.get("x")) - source_anchor_x),
                b - (_f(child.get("y")) - source_anchor_y),
            ))
    if candidates:
        base_a = sum(x for x, _ in candidates) / len(candidates)
        base_b = sum(y for _, y in candidates) / len(candidates)
        anchor_x, anchor_y = source_anchor_x, source_anchor_y
    else:
        abs_ab = [item_to_local_ab(x, wall, case_h=case_h) for x in restored]
        base_a = sum(x for x, _ in abs_ab) / len(abs_ab)
        base_b = sum(y for _, y in abs_ab) / len(abs_ab)
        anchor_x = anchor_y = 0.0

    children: list[dict[str, Any]] = []
    templates: list[dict[str, Any]] = []
    for ordinal, (raw_item, item) in enumerate(zip(raw, restored)):
        a, b = item_to_local_ab(item, wall, case_h=case_h)
        child = {
            "name": str(item.get("name", f"Element {ordinal+1}") or f"Element {ordinal+1}"),
            "type": str(item.get("type", "rect") or "rect"),
            "x": a - base_a + anchor_x,
            "y": b - base_b + anchor_y,
            "z": 0.0,
            "w": max(_f(item.get("w", 1.0), 1.0), 0.001),
            "h": max(_f(item.get("h", item.get("w", 1.0)), 1.0), 0.001),
            "radius": max(_f(item.get("radius", 0.0)), 0.0),
            "role": str(item.get("group_role", "") or ""),
            "feature_mode": str(item.get("feature_mode", "cut") or "cut"),
            "depth": _f(item.get("feature_depth", item.get("depth", 1.0)), 1.0),
        }
        wm = _wall_mode_for_item(raw_item, wall)
        if wm:
            child["wall_mode"] = wm
        children.append(child)
        templates.append(deepcopy(dict(raw_item)))

    name = str((source or {}).get("name", "") or raw[0].get("group_name", "") or raw[0].get("preset_source_name", "") or "Preset z projektu")
    definition = deepcopy(source) if source else {}
    definition.update({
        "name": name,
        "type": "compound" if len(children) > 1 else str(children[0].get("type", "rect")),
        "grouped": bool(len(children) > 1 or raw[0].get("group_id")),
        "anchor_x": anchor_x,
        "anchor_y": anchor_y,
        "coordinate_schema": "local_xy_v1",
        "children": children,
        "recommended_walls": [wall],
    })
    if len(children) == 1:
        # The W1745F designer has a richer editing path for compound definitions;
        # keep even one-member project instances compound while in project mode.
        definition["type"] = "compound"
    definition["w"] = max((c["x"] + c["w"] / 2 for c in children), default=0) - min((c["x"] - c["w"] / 2 for c in children), default=0)
    definition["h"] = max((c["y"] + c["h"] / 2 for c in children), default=0) - min((c["y"] - c["h"] / 2 for c in children), default=0)

    instance_ids = {str(x.get("preset_instance_id", "") or "") for x in raw} - {""}
    group_ids = {str(x.get("group_id", "") or "") for x in raw} - {""}
    context = {
        "indices": idxs,
        "wall": wall,
        "base_a": base_a,
        "base_b": base_b,
        "source_key": source_key,
        "source_id": str(raw[0].get("preset_source_id", "") or (source or {}).get("preset_id", "") or ""),
        "source_name": str(raw[0].get("preset_source_name", "") or source_key),
        "instance_id": next(iter(instance_ids)) if len(instance_ids) == 1 else "",
        "group_id": next(iter(group_ids)) if len(group_ids) == 1 else "",
        "group_name": str(raw[0].get("group_name", "") or name),
        "templates": templates,
        "original_count": len(raw),
    }
    return definition, context


def prepare_instance_replacement(
    definition: Mapping[str, Any],
    context: Mapping[str, Any],
    *,
    case_h: float,
) -> list[dict[str, Any]]:
    """Build project holes for edited definition, preserving the instance anchor."""
    children = definition.get("children", [])
    if not isinstance(children, list) or not children:
        raise ValueError("Preset złożony musi zawierać co najmniej jeden element.")
    wall = _base_wall(context.get("wall", ""))
    if not wall:
        raise ValueError("Nieobsługiwana ściana instancji.")
    base_a = _f(context.get("base_a"))
    base_b = _f(context.get("base_b"))
    anchor_x = _f(definition.get("anchor_x", 0.0))
    anchor_y = _f(definition.get("anchor_y", 0.0))
    templates = list(context.get("templates", []) or [])
    group_id = str(context.get("group_id", "") or "")
    instance_id = str(context.get("instance_id", "") or "")
    source_id = str(context.get("source_id", "") or "")
    source_name = str(context.get("source_name", "") or "")
    grouped = bool(definition.get("grouped", True))

    out: list[dict[str, Any]] = []
    for i, child_raw in enumerate(children):
        if not isinstance(child_raw, Mapping):
            continue
        child = dict(child_raw)
        template = restore_full_single_wall_geometry(templates[i]) if i < len(templates) else {}
        for key in list(template):
            if str(key).startswith("corner_wrap_") or str(key).startswith("shape_fit_"):
                template.pop(key, None)
        a = base_a + _f(child.get("x")) - anchor_x
        b = base_b + _f(child.get("y")) - anchor_y
        item = apply_local_ab(template, wall, a, b, case_h=case_h)
        wall_mode = str(child.get("wall_mode", "") or "").strip().lower()
        if wall_mode == "inside":
            item["wall"] = _inside_wall(wall)
        item.update({
            "name": str(child.get("name", f"Element {i+1}") or f"Element {i+1}"),
            "type": str(child.get("type", "rect") or "rect"),
            "w": max(_f(child.get("w", 1.0), 1.0), 0.001),
            "h": max(_f(child.get("h", 1.0), 1.0), 0.001),
            "radius": max(_f(child.get("radius", 0.0)), 0.0),
            "feature_mode": str(child.get("feature_mode", "cut") or "cut"),
            "depth": _f(child.get("depth", 1.0), 1.0),
            "feature_depth": _f(child.get("depth", 1.0), 1.0),
            "enabled": True,
            "locked": False,
            "preset_instance_modified": True,
            "preset_member_index": i,
            "preset_member_id": f"{i}:{str(child.get('role', '') or 'main')}",
            "preset_instance_schema": 1,
        })
        if source_id:
            item["preset_source_id"] = source_id
        if source_name:
            item["preset_source_name"] = source_name
        if instance_id:
            item["preset_instance_id"] = instance_id
            item["preset_instance_kind"] = "compound"
        if grouped and group_id:
            item["group_id"] = group_id
            item["group_name"] = str(definition.get("name", context.get("group_name", "Preset")) or "Preset")
            item["group_role"] = str(child.get("role", "") or "part")
            item["rigid_group"] = True
        else:
            for key in ("group_id", "group_name", "group_role", "rigid_group"):
                item.pop(key, None)
        out.append(item)
    if not out:
        raise ValueError("Preset po edycji nie zawiera obsługiwanych elementów.")
    return out


def replacement_collision_report(
    candidates: Iterable[Mapping[str, Any]],
    existing: Iterable[Mapping[str, Any]],
    wall: str,
    *,
    case_h: float,
) -> dict[str, Any]:
    return wall_copy_collision_report(candidates, existing, wall, case_h=case_h, margin=0.0)
