"""W1745F — geometry helpers for the graphical compound-preset designer.

The helper is intentionally UI-independent so drawing gestures can be tested
without Tkinter.  Coordinates use the preset-local A/B plane where +A is
screen-right and +B is screen-up in the designer.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping

DRAW_TOOL_LABELS = {
    "select": "Wskaźnik",
    "rect": "Prostokąt",
    "square": "Kwadrat",
    "rounded": "Zaokrąglony",
    "oval": "Elipsa",
    "circle": "Okrąg",
    "slot": "Szczelina",
    "diamond": "Romb",
    "hexagon": "Sześciokąt",
}

DRAW_TOOL_TO_SHAPE = {
    "rect": "rect",
    "square": "rect",
    "rounded": "rounded",
    "oval": "oval",
    "circle": "circle",
    "slot": "slot",
    "diamond": "diamond",
    "hexagon": "hexagon",
}

POLISH_BASE_NAMES = {
    "rect": "Prostokąt",
    "square": "Kwadrat",
    "rounded": "Zaokrąglony prostokąt",
    "oval": "Elipsa",
    "circle": "Okrąg",
    "slot": "Szczelina",
    "diamond": "Romb",
    "hexagon": "Sześciokąt",
}


def snap_value(value: float, step: float) -> float:
    step = abs(float(step or 0.0))
    if step <= 1e-12:
        return float(value)
    return round(float(value) / step) * step


def _constrained_end(tool: str, x0: float, y0: float, x1: float, y1: float) -> tuple[float, float]:
    """Constrain square/circle gestures while preserving the drag quadrant."""
    if tool not in {"square", "circle"}:
        return float(x1), float(y1)
    dx = float(x1) - float(x0)
    dy = float(y1) - float(y0)
    side = max(abs(dx), abs(dy))
    if side <= 0:
        return float(x1), float(y1)
    sx = -1.0 if dx < 0 else 1.0
    sy = -1.0 if dy < 0 else 1.0
    return float(x0) + sx * side, float(y0) + sy * side


def drag_box(tool: str, start: tuple[float, float], end: tuple[float, float], *, snap: float = 0.0) -> dict[str, float]:
    """Return normalized center/size for a draw gesture.

    Both gesture endpoints are snapped before the square/circle constraint is
    applied.  This keeps dimensions and centers stable on the designer grid.
    """
    x0, y0 = map(float, start)
    x1, y1 = map(float, end)
    if snap and float(snap) > 0:
        x0, y0 = snap_value(x0, snap), snap_value(y0, snap)
        x1, y1 = snap_value(x1, snap), snap_value(y1, snap)
    x1, y1 = _constrained_end(str(tool), x0, y0, x1, y1)
    xmin, xmax = sorted((x0, x1))
    ymin, ymax = sorted((y0, y1))
    return {
        "x": (xmin + xmax) / 2.0,
        "y": (ymin + ymax) / 2.0,
        "w": xmax - xmin,
        "h": ymax - ymin,
        "x0": xmin,
        "x1": xmax,
        "y0": ymin,
        "y1": ymax,
    }


def make_drawn_child(
    tool: str,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    snap: float = 0.5,
    ordinal: int = 1,
    default_feature_mode: str = "cut",
    default_depth: float = 1.0,
) -> dict[str, Any]:
    """Create a compound-preset child from a graphical drag gesture."""
    tool = str(tool or "rect")
    if tool not in DRAW_TOOL_TO_SHAPE:
        raise ValueError(f"Nieobsługiwane narzędzie rysowania: {tool}")
    box = drag_box(tool, start, end, snap=snap)
    if box["w"] < 0.05 or box["h"] < 0.05:
        raise ValueError("Figura jest zbyt mała. Przeciągnij myszą większy obszar.")
    shape = DRAW_TOOL_TO_SHAPE[tool]
    w, h = float(box["w"]), float(box["h"])
    radius = 0.0
    if tool == "rounded":
        radius = min(w, h) * 0.20
    elif tool == "slot":
        radius = min(w, h) / 2.0
    name = f"{POLISH_BASE_NAMES.get(tool, 'Figura')} {max(1, int(ordinal))}"
    child = {
        "name": name,
        "type": shape,
        "x": float(box["x"]),
        "y": float(box["y"]),
        "z": 0.0,
        "w": w,
        "h": h,
        "radius": radius,
        "feature_mode": str(default_feature_mode or "cut"),
        "depth": float(default_depth),
        "role": "",
    }
    if shape == "circle":
        diameter = max(w, h)
        child["w"] = diameter
        child["h"] = diameter
    return child


def resized_child_from_corner(
    child: Mapping[str, Any],
    handle: str,
    pointer: tuple[float, float],
    *,
    snap: float = 0.5,
    min_size: float = 0.1,
) -> dict[str, Any]:
    """Resize an element by dragging a corner handle; opposite corner is fixed."""
    c = deepcopy(dict(child))
    x = float(c.get("x", 0.0)); y = float(c.get("y", 0.0))
    w = max(float(min_size), float(c.get("w", 1.0)))
    h = max(float(min_size), float(c.get("h", 1.0)))
    left, right = x - w / 2.0, x + w / 2.0
    bottom, top = y - h / 2.0, y + h / 2.0
    px, py = map(float, pointer)
    if snap and float(snap) > 0:
        px, py = snap_value(px, snap), snap_value(py, snap)
    handle = str(handle).lower()
    if handle == "nw":
        moving = (px, py); fixed = (right, bottom)
    elif handle == "ne":
        moving = (px, py); fixed = (left, bottom)
    elif handle == "se":
        moving = (px, py); fixed = (left, top)
    elif handle == "sw":
        moving = (px, py); fixed = (right, top)
    else:
        raise ValueError(f"Nieznany uchwyt rozmiaru: {handle}")

    shape = str(c.get("type", "rect") or "rect")
    constrain = shape == "circle"
    mx, my = moving; fx, fy = fixed
    if constrain:
        dx, dy = mx - fx, my - fy
        side = max(abs(dx), abs(dy), float(min_size))
        mx = fx + (-side if dx < 0 else side)
        my = fy + (-side if dy < 0 else side)
    xmin, xmax = sorted((fx, mx)); ymin, ymax = sorted((fy, my))
    nw = max(float(min_size), xmax - xmin); nh = max(float(min_size), ymax - ymin)
    c["x"] = (xmin + xmax) / 2.0; c["y"] = (ymin + ymax) / 2.0
    c["w"] = nw; c["h"] = nh
    if shape == "circle":
        d = max(nw, nh); c["w"] = d; c["h"] = d
    if shape == "rounded":
        c["radius"] = min(float(c.get("radius", 0.0) or 0.0), min(float(c["w"]), float(c["h"])) / 2.0)
    if shape == "slot":
        c["radius"] = min(float(c["w"]), float(c["h"])) / 2.0
    return c
