"""Most parametrów panelu wsuwanego Kreator 2.0 -> główny CaseLab.

W głównym modelu CaseLab:
- ``front/back_panel_z`` oznacza środek fizycznego panelu,
- ``front/back_slide_pocket_z`` oznacza dolny start kieszeni/prowadnic.

Kreator 2.0 operuje położeniem panelu przez jego środek. Ten moduł jawnie
konwertuje oba układy, żeby nie pomylić semantyki Z przy apply.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SlidePanelVerticalGeometry:
    """Pionowa geometria panelu wsuwanego w układzie CaseLab (mm)."""

    panel_center_z: float
    panel_h: float
    pocket_start_z: float
    pocket_top_z: float


def slide_panel_vertical_geometry(panel_center_z: float, panel_h: float) -> SlidePanelVerticalGeometry:
    """Przelicz środek panelu na start kieszeni.

    ``panel_h`` jest również wysokością kieszeni tworzonej przez Kreator 2.0,
    dlatego górna krawędź kieszeni jest równa górnej krawędzi panelu.
    """
    center = float(panel_center_z)
    height = float(panel_h)
    if height <= 0.0:
        raise ValueError("Wysokość panelu wsuwanego musi być większa od zera.")
    start = center - height / 2.0
    return SlidePanelVerticalGeometry(
        panel_center_z=center,
        panel_h=height,
        pocket_start_z=start,
        pocket_top_z=start + height,
    )


def slide_panel_vertical_issues(
    panel_center_z: float,
    panel_h: float,
    *,
    safe_bottom_z: float,
    safe_top_z: float,
    label: str,
    tolerance: float = 1e-6,
) -> tuple[str, ...]:
    """Zwróć komunikaty preflight dla panelu/kieszeni poza bezpiecznym zakresem."""
    geom = slide_panel_vertical_geometry(panel_center_z, panel_h)
    bottom = float(safe_bottom_z)
    top = float(safe_top_z)
    issues: list[str] = []
    if geom.pocket_start_z < bottom - tolerance:
        issues.append(
            f"{label}: dół panelu/kieszeni {geom.pocket_start_z:.2f} mm jest poniżej "
            f"bezpiecznego minimum {bottom:.2f} mm."
        )
    if geom.pocket_top_z > top + tolerance:
        issues.append(
            f"{label}: góra panelu/kieszeni {geom.pocket_top_z:.2f} mm przekracza "
            f"bezpieczne maksimum {top:.2f} mm (pokrywka/rant)."
        )
    return tuple(issues)
