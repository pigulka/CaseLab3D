# -*- coding: utf-8 -*-
"""Mapowanie klawiszy strzałek na osie modelu zgodnie z kierunkiem ekranu.

FIX278W1745D1: preset złożony ma reagować na strzałki tak samo jak na drag
myszą w aktualnym rzucie. Szczególnie LEFT/RIGHT mają w AUTO obrócone osie:
pion ekranu = Y, poziom ekranu = Z.
"""
from __future__ import annotations

from typing import Iterable, Mapping


def _sign(value: float) -> float:
    value = float(value or 0.0)
    if value > 0:
        return 1.0
    if value < 0:
        return -1.0
    return 0.0


def compound_arrow_model_deltas(
    wall: str,
    keysym: str,
    step: float,
    drag_axes: Iterable[Mapping[str, object]] | None = None,
) -> tuple[float, float, float]:
    """Zwraca ``(dx, dy, dz)`` w modelu dla wizualnego kierunku strzałki.

    Gdy dostępne są ``drag_axes`` z hitboxa, są źródłem prawdy. Dzięki temu
    klawiatura dziedziczy dokładnie orientację aktualnego rzutu, łącznie z
    wirtualnym fragmentem corner-wrap. Przy zaznaczeniu z listy stosowany jest
    bezpieczny fallback zgodny z rendererami FRONT/BACK/LEFT/RIGHT/LID/BOTTOM.
    """
    key = str(keysym or "").strip().lower()
    step = abs(float(step or 0.0))
    if key not in {"left", "right", "up", "down"} or step <= 0:
        return (0.0, 0.0, 0.0)

    result = {"x": 0.0, "y": 0.0, "z": 0.0}
    axes = list(drag_axes or [])
    found = False
    if axes:
        if key in {"left", "right"}:
            screen_sign = -1.0 if key == "left" else 1.0
            coeff_name = "dx"
        else:
            # W Tk/Canvas dodatni ekranowy Y jest w dół.
            screen_sign = -1.0 if key == "up" else 1.0
            coeff_name = "dy"

        for spec in axes:
            if not isinstance(spec, Mapping):
                continue
            field = str(spec.get("field", "") or "").strip().lower()
            if field not in result:
                continue
            coeff = _sign(float(spec.get(coeff_name, 0.0) or 0.0))
            if coeff == 0.0:
                continue
            result[field] += screen_sign * coeff * step
            found = True
        if found:
            return (result["x"], result["y"], result["z"])

    wall = str(wall or "front").strip().lower()

    # Fallback zgodny z drag_axes rendererów.
    if wall in {"front", "front_inside", "panel_front"}:
        if key == "left":
            result["x"] = -step
        elif key == "right":
            result["x"] = step
        elif key == "up":
            result["z"] = -step
        else:
            result["z"] = step
    elif wall in {"back", "back_inside", "panel_back"}:
        if key == "left":
            result["x"] = -step
        elif key == "right":
            result["x"] = step
        elif key == "up":
            result["z"] = step
        else:
            result["z"] = -step
    elif wall in {"left", "left_inside"}:
        # LEFT: ekranowy pion = Y; ekranowy poziom = odwrócone Z.
        if key == "left":
            result["z"] = step
        elif key == "right":
            result["z"] = -step
        elif key == "up":
            result["y"] = step
        else:
            result["y"] = -step
    elif wall in {"right", "right_inside"}:
        # RIGHT: ekranowy pion = Y; ekranowy poziom = Z.
        if key == "left":
            result["z"] = -step
        elif key == "right":
            result["z"] = step
        elif key == "up":
            result["y"] = step
        else:
            result["y"] = -step
    else:  # LID/BOTTOM i bezpieczny fallback płaski X/Y.
        if key == "left":
            result["x"] = -step
        elif key == "right":
            result["x"] = step
        elif key == "up":
            result["y"] = step
        else:
            result["y"] = -step

    return (result["x"], result["y"], result["z"])
