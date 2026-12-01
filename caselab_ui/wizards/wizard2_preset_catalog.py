"""Kreator 2.0 — graficzny katalog aktywnej biblioteki presetów.

A39 buduje neutralną scenę 2D z tych samych definicji, których używa
Kreator i główny CaseLab. Moduł nie importuje Tkintera: GUI tylko projektuje
punkty sceny na Canvas.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any, Mapping

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
PresetService = _domain_symbol("caselab_core.preset_service", "PresetService")
from .wizard2_preset_library import (
    display_preset_names,
    ventilation_preset_names,
    decorative_preset_names,
    preset_definition,
)
from .wizard2_theme_kit import (
    CASE_THEME_ROLES,
    case_theme_kit_names,
    case_theme_kit_components,
)

CATEGORY_DISPLAY = "OLED/TFT"
CATEGORY_VENT = "Wentylacja"
CATEGORY_DECOR = "Ozdobniki"
CATEGORY_THEME = "Zestawy motywu"
CATALOG_CATEGORIES = (CATEGORY_DISPLAY, CATEGORY_VENT, CATEGORY_DECOR, CATEGORY_THEME)


def catalog_names(category: str, *, service: PresetService | None = None) -> tuple[str, ...]:
    category = str(category or "")
    if category == CATEGORY_DISPLAY:
        return tuple(display_preset_names())
    if category == CATEGORY_VENT:
        return tuple(ventilation_preset_names(service=service))
    if category == CATEGORY_DECOR:
        return tuple(decorative_preset_names(service=service))
    if category == CATEGORY_THEME:
        return tuple(case_theme_kit_names(service=service))
    return ()


def _primitive_from_mapping(item: Mapping[str, Any], *, parent: Mapping[str, Any] | None = None) -> dict[str, Any]:
    parent = parent or {}
    shape = str(item.get("type", parent.get("type", "rect")) or "rect").strip().lower()
    if shape == "ellipse":
        shape = "oval"
    w = max(0.01, float(item.get("w", parent.get("w", 1.0)) or 1.0))
    h = max(0.01, float(item.get("h", parent.get("h", w)) or w))
    mode = str(item.get("feature_mode", parent.get("feature_mode", "cut")) or "cut").strip().lower()
    return {
        "type": shape,
        "x": float(item.get("x", 0.0) or 0.0),
        "y": float(item.get("y", 0.0) or 0.0),
        "w": w,
        "h": h,
        "radius": max(0.0, float(item.get("radius", parent.get("radius", 0.0)) or 0.0)),
        "rotate": float(item.get("rotate", item.get("rotation", 0.0)) or 0.0),
        "feature_mode": mode,
        "depth": float(item.get("depth", parent.get("depth", 0.0)) or 0.0),
        "role": str(item.get("role", "") or ""),
    }


def _rotate(points: list[tuple[float, float]], angle_deg: float) -> list[tuple[float, float]]:
    if abs(float(angle_deg)) < 1e-12:
        return points
    a = math.radians(float(angle_deg)); ca = math.cos(a); sa = math.sin(a)
    return [(x * ca - y * sa, x * sa + y * ca) for x, y in points]


def primitive_outline_points(primitive: Mapping[str, Any], *, steps: int = 28) -> tuple[tuple[float, float], ...]:
    """Zwraca zamknięty obrys prymitywu w lokalnych mm, z uwzględnieniem obrotu."""
    shape = str(primitive.get("type", "rect") or "rect").lower()
    w = max(0.01, float(primitive.get("w", 1.0) or 1.0)); h = max(0.01, float(primitive.get("h", w) or w))
    hw, hh = w / 2.0, h / 2.0
    if shape == "circle":
        r = min(w, h) / 2.0
        pts = [(r * math.cos(2 * math.pi * i / steps), r * math.sin(2 * math.pi * i / steps)) for i in range(steps)]
    elif shape in {"oval", "ellipse"}:
        pts = [(hw * math.cos(2 * math.pi * i / steps), hh * math.sin(2 * math.pi * i / steps)) for i in range(steps)]
    elif shape == "diamond":
        pts = [(0.0, hh), (hw, 0.0), (0.0, -hh), (-hw, 0.0)]
    elif shape == "hexagon":
        pts = [(0.0, hh), (hw, hh * 0.5), (hw, -hh * 0.5), (0.0, -hh), (-hw, -hh * 0.5), (-hw, hh * 0.5)]
    elif shape == "cross":
        # SCAD/renderer CaseLab: poprzeczki mają 34% wysokości/szerokości.
        ax = hw * 0.34; ay = hh * 0.34
        pts = [
            (-ax, hh), (ax, hh), (ax, ay), (hw, ay), (hw, -ay), (ax, -ay),
            (ax, -hh), (-ax, -hh), (-ax, -ay), (-hw, -ay), (-hw, ay), (-ax, ay),
        ]
    elif shape in {"rounded", "slot"}:
        radius = min(hw, hh) if shape == "slot" else min(max(0.0, float(primitive.get("radius", 0.0) or 0.0)), hw, hh)
        if radius <= 1e-6:
            pts = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        else:
            pts = []
            quarter = max(3, steps // 4)
            for cx, cy, start in ((hw-radius, hh-radius, 0), (-hw+radius, hh-radius, 90), (-hw+radius, -hh+radius, 180), (hw-radius, -hh+radius, 270)):
                for i in range(quarter + 1):
                    a = math.radians(start + 90.0 * i / quarter)
                    pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
    else:
        pts = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    pts = _rotate(pts, float(primitive.get("rotate", 0.0) or 0.0))
    cx = float(primitive.get("x", 0.0) or 0.0); cy = float(primitive.get("y", 0.0) or 0.0)
    return tuple((x + cx, y + cy) for x, y in pts)


def _scene_bounds(primitives: list[dict[str, Any]], declared_w: float = 0.0, declared_h: float = 0.0) -> tuple[float, float, float, float]:
    points: list[tuple[float, float]] = []
    for primitive in primitives:
        points.extend(primitive_outline_points(primitive))
    if points:
        min_x = min(x for x, _ in points); max_x = max(x for x, _ in points)
        min_y = min(y for _, y in points); max_y = max(y for _, y in points)
    else:
        min_x = max_x = min_y = max_y = 0.0
    dw = max(0.0, float(declared_w or 0.0)); dh = max(0.0, float(declared_h or 0.0))
    if dw > 0:
        min_x = min(min_x, -dw/2); max_x = max(max_x, dw/2)
    if dh > 0:
        min_y = min(min_y, -dh/2); max_y = max(max_y, dh/2)
    if abs(max_x-min_x) < 1e-9: min_x -= 0.5; max_x += 0.5
    if abs(max_y-min_y) < 1e-9: min_y -= 0.5; max_y += 0.5
    return (min_x, min_y, max_x, max_y)


def build_preset_preview(name: str, *, service: PresetService | None = None) -> dict[str, Any]:
    definition = preset_definition(name, service=service)
    children = definition.get("children") if isinstance(definition.get("children"), list) else None
    if children is None and isinstance(definition.get("items"), list):
        children = definition.get("items")
    if children:
        primitives = [_primitive_from_mapping(child, parent=definition) for child in children if isinstance(child, Mapping)]
    else:
        primitives = [_primitive_from_mapping(definition)]
        primitives[0]["x"] = 0.0; primitives[0]["y"] = 0.0
    bounds = _scene_bounds(primitives, definition.get("w", 0.0), definition.get("h", 0.0))
    modes = sorted({str(p.get("feature_mode", "cut") or "cut") for p in primitives})
    return {
        "name": str(name),
        "category": str(definition.get("category", "") or ""),
        "subcategory": str(definition.get("subcategory", "") or ""),
        "note": str(definition.get("note", "") or ""),
        "design_theme": str(definition.get("design_theme", "") or ""),
        "case_kit_role": str(definition.get("case_kit_role", "") or ""),
        "declared_w": float(definition.get("w", 0.0) or 0.0),
        "declared_h": float(definition.get("h", definition.get("w", 0.0)) or 0.0),
        "bounds": bounds,
        "primitives": primitives,
        "modes": tuple(modes),
        "members": len(primitives),
    }


def build_theme_preview(theme: str, *, service: PresetService | None = None) -> dict[str, Any]:
    components = case_theme_kit_components(theme, service=service)
    scenes = {
        role: build_preset_preview(components[role], service=service)
        for role in CASE_THEME_ROLES if role in components
    }
    return {
        "theme": str(theme),
        "components": deepcopy(components),
        "scenes": scenes,
        "members": sum(int(scene.get("members", 0)) for scene in scenes.values()),
    }
