"""Stałe stabilnego lewego panelu CaseLab 3D (R9.9.2).

R9.9.2 celowo NIE wykonuje dynamicznego reflow formularzy i NIE ustawia
wraplength w istniejących etykietach. Za brak miejsca odpowiada wyłącznie
Canvas + scrollbary w warstwie kontenera.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SIDEBAR_MIN_WIDTH = 290
SIDEBAR_RATIO_MIN = 0.16
SIDEBAR_RATIO_MAX = 0.46
# Minimalna szerokość treści pojedynczej karty. Przy węższym viewportcie
# Canvas nie ściska formularza, tylko uruchamia przewijanie poziome.
SIDEBAR_CONTENT_MIN_WIDTH = 260


@dataclass(frozen=True, slots=True)
class SidebarMetrics:
    width: int
    content_min_width: int
    horizontal_scroll_required: bool


def resolve_sidebar_metrics(width: int | float) -> SidebarMetrics:
    try:
        w = max(1, int(width))
    except Exception:
        w = SIDEBAR_MIN_WIDTH
    return SidebarMetrics(
        width=w,
        content_min_width=SIDEBAR_CONTENT_MIN_WIDTH,
        horizontal_scroll_required=w < SIDEBAR_CONTENT_MIN_WIDTH,
    )


def clamp_sidebar_ratio(value: float, fallback: float = 0.20) -> float:
    try:
        return max(SIDEBAR_RATIO_MIN, min(SIDEBAR_RATIO_MAX, float(value)))
    except Exception:
        return max(SIDEBAR_RATIO_MIN, min(SIDEBAR_RATIO_MAX, float(fallback)))


def install_responsive_section(section: Any) -> None:
    """R9.9.2 compatibility no-op.

    Pozostawione dla kompatybilności kodu/testów R9.9.1. Nie zmienia gridu,
    szerokości, wraplength ani state żadnego widgetu.
    """
    return None


def bind_responsive_parameter_row(*_args: Any, **_kwargs: Any) -> None:
    """R9.9.2 compatibility no-op — formularze pozostają dwukolumnowe."""
    return None
