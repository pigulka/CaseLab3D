"""Jawny kontrakt zależności generatora OpenSCAD.

``GeometryContext`` przenosi wyłącznie te elementy, które należą do
warstwy aplikacji/uruchomienia: rozwiązywanie zasobów oraz kompatybilność
referencyjnych brył LID. Sam moduł geometrii nie importuje ``caselab_app``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping


ResourcePathResolver = Callable[..., Path]
PrepareReference = Callable[[Mapping[str, Any], Path], Path | None]
ReferencePredicate = Callable[[Mapping[str, Any]], bool]


@dataclass(frozen=True, slots=True)
class GeometryContext:
    """Jawne zależności aplikacyjne wymagane przez generator prostokątny."""

    resource_path: ResourcePathResolver
    prepare_reference_for_params: PrepareReference
    usb_pocket_fallback_required: ReferencePredicate
    approved_half_upper_available: ReferencePredicate
    approved_reference_center_x: float
    approved_reference_center_y: float


def round_post_circle_safe_diameter(
    round_d: Any,
    round_wall: Any,
    post_d: Any,
    clearance: Any = 0.25,
) -> float:
    """Maksymalna bezpieczna średnica okręgu środków słupków.

    To czysta zależność geometryczna przeniesiona z ``caselab_app.foundation``.
    Zachowuje dokładnie dotychczasową semantykę i wartości awaryjne.
    """
    try:
        round_d = float(round_d)
        round_wall = float(round_wall)
        post_d = float(post_d)
        clearance = float(clearance)
    except Exception:
        return 10.0

    inner_d = max(round_d - 2.0 * round_wall, 1.0)
    safe_d = inner_d - post_d - 2.0 * clearance
    return max(safe_d, 1.0)


__all__ = [
    "GeometryContext",
    "round_post_circle_safe_diameter",
]
