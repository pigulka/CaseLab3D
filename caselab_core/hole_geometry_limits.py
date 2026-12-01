"""Wspólne ograniczenia geometrii otworów.

FIX278W1745A1 centralizuje regułę promienia narożnika, aby edytor otworu
oraz edytor presetów nie różniły się na wartości granicznej R=min(W,H)/2.
"""
from __future__ import annotations

CORNER_RADIUS_EPSILON_MM = 1e-9


def max_corner_radius(width: float, height: float) -> float:
    """Zwraca geometrycznie dopuszczalny maksymalny promień narożnika."""
    return min(float(width), float(height)) / 2.0


def corner_radius_exceeds_limit(
    radius: float,
    width: float,
    height: float,
    *,
    epsilon: float = CORNER_RADIUS_EPSILON_MM,
) -> bool:
    """True tylko gdy promień rzeczywiście przekracza połowę mniejszego wymiaru.

    Równość jest prawidłowa: opisuje kapsułę/szczelinę z półokrągłymi końcami.
    Epsilon zabezpiecza wartości po round-tripie JSON/float.
    """
    return float(radius) > max_corner_radius(width, height) + float(epsilon)
