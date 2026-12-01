"""Czyste, współdzielone helpery geometrii 2D dla warstwy runtime."""

from __future__ import annotations

from typing import TypeAlias

RectBounds: TypeAlias = tuple[float, float, float, float]


def rect_from_center(
    center_x: float,
    center_y: float,
    width: float,
    height: float,
) -> RectBounds:
    """Zwraca ``(x1, y1, x2, y2)`` dla środka i wymiarów prostokąta."""
    half_width = width / 2.0
    half_height = height / 2.0
    return (
        center_x - half_width,
        center_y - half_height,
        center_x + half_width,
        center_y + half_height,
    )
