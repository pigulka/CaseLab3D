"""W1745H — pure helpers for multi-selection transforms in the preset designer.

The UI keeps drawing and selection state in Tk widgets, while the actual geometry
operations live here so they are deterministic and easy to regression-test.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable, Mapping, Sequence


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def normalize_indices(children: Sequence[Mapping[str, Any]], indices: Iterable[int]) -> list[int]:
    """Return sorted, unique indices that are valid for ``children``."""
    out: set[int] = set()
    for raw in indices:
        try:
            idx = int(raw)
        except (TypeError, ValueError):
            continue
        if 0 <= idx < len(children):
            out.add(idx)
    return sorted(out)


def child_bounds(child: Mapping[str, Any]) -> tuple[float, float, float, float]:
    """Return ``(left, bottom, right, top)`` in designer A/B coordinates."""
    x = _f(child.get("x"))
    y = _f(child.get("y"))
    w = max(0.0, _f(child.get("w"), 1.0))
    h = max(0.0, _f(child.get("h"), 1.0))
    return x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0


def selection_bounds(children: Sequence[Mapping[str, Any]], indices: Iterable[int]) -> tuple[float, float, float, float] | None:
    """Return the bounding box of the selected children or ``None`` for no selection."""
    valid = normalize_indices(children, indices)
    if not valid:
        return None
    boxes = [child_bounds(children[i]) for i in valid]
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def move_children(
    children: Sequence[Mapping[str, Any]],
    indices: Iterable[int],
    dx: float,
    dy: float,
) -> list[dict[str, Any]]:
    """Move selected children by one rigid A/B delta and return a copied list."""
    out = [deepcopy(dict(item)) for item in children]
    for idx in normalize_indices(children, indices):
        out[idx]["x"] = _f(out[idx].get("x")) + float(dx)
        out[idx]["y"] = _f(out[idx].get("y")) + float(dy)
    return out


def align_children(
    children: Sequence[Mapping[str, Any]],
    indices: Iterable[int],
    mode: str,
) -> list[dict[str, Any]]:
    """Align selected children to the outside or centre of their joint bounds.

    Supported modes: ``left``, ``hcenter``, ``right``, ``bottom``, ``vcenter``,
    ``top``.  Width and height remain unchanged.
    """
    valid = normalize_indices(children, indices)
    out = [deepcopy(dict(item)) for item in children]
    if len(valid) < 2:
        return out

    bounds = selection_bounds(children, valid)
    if bounds is None:
        return out
    left, bottom, right, top = bounds
    center_x = (left + right) / 2.0
    center_y = (bottom + top) / 2.0

    for idx in valid:
        item = out[idx]
        w = max(0.0, _f(item.get("w"), 1.0))
        h = max(0.0, _f(item.get("h"), 1.0))
        if mode == "left":
            item["x"] = left + w / 2.0
        elif mode == "hcenter":
            item["x"] = center_x
        elif mode == "right":
            item["x"] = right - w / 2.0
        elif mode == "bottom":
            item["y"] = bottom + h / 2.0
        elif mode == "vcenter":
            item["y"] = center_y
        elif mode == "top":
            item["y"] = top - h / 2.0
        else:
            raise ValueError(f"Nieznany tryb wyrównania: {mode}")
    return out


def distribute_children(
    children: Sequence[Mapping[str, Any]],
    indices: Iterable[int],
    axis: str,
) -> list[dict[str, Any]]:
    """Distribute selected children with equal physical gaps on A or B.

    The outer edge of the first and last selected element remains fixed.  This is
    more useful for enclosure cut-outs than distributing only element centres,
    because different element sizes still receive the same clear spacing.
    """
    valid = normalize_indices(children, indices)
    out = [deepcopy(dict(item)) for item in children]
    if len(valid) < 3:
        return out

    axis = str(axis).lower()
    if axis not in ("a", "b", "x", "y"):
        raise ValueError(f"Nieznana oś rozkładu: {axis}")
    horizontal = axis in ("a", "x")

    # Keep the geometric ordering that the user already sees on the canvas.
    key_name = "x" if horizontal else "y"
    size_name = "w" if horizontal else "h"
    ordered = sorted(valid, key=lambda idx: (_f(children[idx].get(key_name)), idx))

    first = ordered[0]
    last = ordered[-1]
    first_center = _f(children[first].get(key_name))
    last_center = _f(children[last].get(key_name))
    first_size = max(0.0, _f(children[first].get(size_name), 1.0))
    last_size = max(0.0, _f(children[last].get(size_name), 1.0))
    start_edge = first_center - first_size / 2.0
    end_edge = last_center + last_size / 2.0

    sizes = [max(0.0, _f(children[idx].get(size_name), 1.0)) for idx in ordered]
    gap = (end_edge - start_edge - sum(sizes)) / float(len(ordered) - 1)

    cursor = start_edge
    for idx, size in zip(ordered, sizes):
        out[idx][key_name] = cursor + size / 2.0
        cursor += size + gap
    return out
