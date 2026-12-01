"""Renderer milimetrowej siatki podglądu CaseLab 3D."""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math
from typing import Any, Callable


def draw_preview_grid_mm(
    app: Any,
    canvas: Any,
    sx_func: Callable[[float], float],
    sy_func: Callable[[float], float],
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    step_mm: float | None = None,
    minor: bool = True,
) -> None:
    """Rysuje siatkę w układzie milimetrowym pod elementami modelu."""
    try:
        if not app.get_preview_grid_enabled():
            return

        step = float(step_mm if step_mm is not None else app.get_preview_grid_step())
        if step <= 0:
            step = 5.0

        x_min = float(x_min)
        x_max = float(x_max)
        y_min = float(y_min)
        y_max = float(y_max)
        if x_max < x_min:
            x_min, x_max = x_max, x_min
        if y_max < y_min:
            y_min, y_max = y_max, y_min

        def draw_line_safe(x1: float, y1: float, x2: float, y2: float, fill: str, width: int = 1) -> None:
            try:
                canvas.create_line(x1, y1, x2, y2, fill=fill, width=width)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        minor_step = step / 2.0 if bool(minor) and step >= 2 else 0.0
        if minor_step > 0:
            x = math.floor(x_min / minor_step) * minor_step
            guard = 0
            while x <= x_max + 1e-6 and guard < 2000:
                if abs((x / step) - round(x / step)) > 1e-5:
                    draw_line_safe(sx_func(x), sy_func(y_min), sx_func(x), sy_func(y_max), "#f3f3f3")
                x += minor_step
                guard += 1

            y = math.floor(y_min / minor_step) * minor_step
            guard = 0
            while y <= y_max + 1e-6 and guard < 2000:
                if abs((y / step) - round(y / step)) > 1e-5:
                    draw_line_safe(sx_func(x_min), sy_func(y), sx_func(x_max), sy_func(y), "#f3f3f3")
                y += minor_step
                guard += 1

        x = math.floor(x_min / step) * step
        guard = 0
        while x <= x_max + 1e-6 and guard < 1000:
            is_axis = abs(x) < 1e-6
            draw_line_safe(
                sx_func(x), sy_func(y_min), sx_func(x), sy_func(y_max),
                "#dddddd" if is_axis else "#e8e8e8", width=2 if is_axis else 1,
            )
            x += step
            guard += 1

        y = math.floor(y_min / step) * step
        guard = 0
        while y <= y_max + 1e-6 and guard < 1000:
            is_axis = abs(y) < 1e-6
            draw_line_safe(
                sx_func(x_min), sy_func(y), sx_func(x_max), sy_func(y),
                "#dddddd" if is_axis else "#e8e8e8", width=2 if is_axis else 1,
            )
            y += step
            guard += 1
    except Exception:
        # Podgląd nie może przerwać działania aplikacji przez błąd pomocniczej siatki.
        pass
