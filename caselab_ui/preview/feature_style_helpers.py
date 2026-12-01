"""Style and small visual helpers for preview features.

This module contains no enclosure geometry. It only normalizes feature modes,
selects colors/dashes, and draws compact badges and legends on a Tk canvas.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any, Iterable, Sequence


def estimate_preview_text_box(px: float, py: float, content: Any, size_px: float, align: str = "center"):
    """Return unrotated text-box corner points."""
    text_len = max(len(str(content or "")), 1)
    width = max(size_px * (0.62 * text_len), 12)
    height = max(size_px * 1.1, 10)
    align = str(align or "center").lower()
    if align == "left":
        x1, x2 = px, px + width
    elif align == "right":
        x1, x2 = px - width, px
    else:
        x1, x2 = px - width / 2, px + width / 2
    y1, y2 = py - height / 2, py + height / 2
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def rotate_preview_points(points: Iterable[Sequence[float]], cx0: float, cy0: float, angle_deg: float):
    """Rotate points around a center."""
    import math
    a = math.radians(float(angle_deg or 0))
    ca = math.cos(a)
    sa = math.sin(a)
    out = []
    for x0, y0 in points:
        dx0 = x0 - cx0
        dy0 = y0 - cy0
        out.append((cx0 + dx0 * ca - dy0 * sa, cy0 + dx0 * sa + dy0 * ca))
    return out


def preview_points_bbox(points: Iterable[Sequence[float]]):
    points = list(points)
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def flatten_preview_points(points: Iterable[Sequence[float]]):
    out = []
    for x0, y0 in points:
        out.extend([x0, y0])
    return out


def preview_text_color(mode: str, selected: bool = False) -> str:
    if selected:
        return "#1677c8"
    mode = str(mode or "raised").lower()
    if mode == "engraved":
        return "#9c6644"
    if mode == "cut":
        return "#7f0000"
    return "#0057b8"


def normalize_feature_mode(value: Any) -> str:
    value = str(value or "cut").strip().lower()
    if value not in ["cut", "recess", "raised"]:
        return "cut"
    return value


def preview_feature_style(feature_mode: Any, selected: bool = False) -> dict[str, Any]:
    feature_mode = normalize_feature_mode(feature_mode)
    if feature_mode == "recess":
        style = {"outline": "#b86f00", "fill": "#ffe5bf", "dash": (4, 2), "width": 2, "label": "wgłębienie", "short": "WGŁ"}
    elif feature_mode == "raised":
        style = {"outline": "#0057b8", "fill": "#dcebff", "dash": None, "width": 2, "label": "wypukłość", "short": "WYP"}
    else:
        style = {"outline": "#8a1c1c", "fill": "#ffe2e2", "dash": None, "width": 2, "label": "otwór", "short": ""}
    if selected:
        style = dict(style)
        style.update(
            outline="#1677c8",
            dash=(3, 2),
            width=max(int(style.get("width", 1)), 2),
        )
    return style


def preview_layer_kind(wall_name: Any, side_name: Any = None) -> str:
    """Return logical preview layer: external, inside, or panel."""
    del side_name
    wall_name = str(wall_name or "").strip().lower()
    if wall_name.startswith("panel_"):
        return "panel"
    if wall_name.endswith("_inside") or wall_name == "lid_inside":
        return "inside"
    return "external"


def apply_preview_layer_style(style: dict[str, Any], layer_kind: str, selected: bool = False) -> dict[str, Any]:
    style = dict(style)
    if selected:
        style.update(
            outline="#1677c8",
            dash=(3, 2),
            width=max(int(style.get("width", 1)), 2),
        )
        return style
    layer_colors = {"external": "#1565c0", "inside": "#7b2cbf", "panel": "#00897b"}
    style["outline"] = layer_colors.get(layer_kind, style.get("outline", "#333333"))
    return style


def preview_layer_text_color(layer_kind: str, mode: str, selected: bool = False) -> str:
    if selected:
        return "#1677c8"
    layer_colors = {"external": "#1565c0", "inside": "#7b2cbf", "panel": "#00897b"}
    return layer_colors.get(layer_kind, preview_text_color(mode, selected=False))


def draw_preview_layer_badge(canvas: Any, bbox: Sequence[float], layer_kind: str) -> None:
    labels = {"external": "OUT", "inside": "IN", "panel": "P"}
    colors = {"external": "#1565c0", "inside": "#7b2cbf", "panel": "#00897b"}
    label = labels.get(layer_kind, "")
    if not label:
        return
    try:
        canvas.create_text(bbox[2] + 3, bbox[1] - 2, text=label, anchor="sw", font=("Segoe UI", 6, "bold"), fill=colors.get(layer_kind, "#333333"))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def draw_full_wall_legend(canvas: Any, x: float, y: float) -> None:
    """Draw the layer and feature-type legend."""
    try:
        canvas.create_text(x, y, text="Warstwa:", anchor="nw", font=("Segoe UI", 7, "bold"), fill="#444444")
        xx = x + 48
        for label, color in [("OUT", "#1565c0"), ("IN", "#7b2cbf"), ("PANEL", "#00897b")]:
            canvas.create_rectangle(xx, y + 2, xx + 10, y + 10, outline=color, fill=color)
            canvas.create_text(xx + 14, y, text=label, anchor="nw", font=("Segoe UI", 7), fill=color)
            xx += 54 if label != "PANEL" else 70
        canvas.create_text(xx, y, text="Typ:", anchor="nw", font=("Segoe UI", 7, "bold"), fill="#444444")
        xx += 34
        for label, fill, dash in [("CUT", "#ffe2e2", None), ("WGŁ", "#ffe5bf", (4, 2)), ("WYP", "#dcebff", None)]:
            canvas.create_rectangle(xx, y + 2, xx + 12, y + 10, outline="#555555", fill=fill, dash=dash)
            canvas.create_text(xx + 16, y, text=label, anchor="nw", font=("Segoe UI", 7), fill="#444444")
            xx += 52
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def draw_feature_tag(canvas: Any, px: float, py: float, feature_style: dict[str, Any], selected: bool = False, anchor: str = "center") -> None:
    """Draw a compact WGŁ/WYP feature tag."""
    try:
        tag = str(feature_style.get("short", "")).strip()
        if not tag:
            return
        fill = "#1677c8" if selected else feature_style.get("outline", "#333333")
        font_size = 7 if len(tag) <= 3 else 6
        canvas.create_text(px, py, text=tag, anchor=anchor, font=("Segoe UI", font_size, "bold"), fill=fill)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
