"""Czyste transformacje i normalizacja wyboru rzutu podglądu."""

from __future__ import annotations

from typing import Any, Callable, Mapping, Tuple

BBox = Tuple[float, float, float, float]


def rect_from_center(
    x: float, y: float, w: float, h: float, *,
    sx: Callable[[float], float], sy: Callable[[float], float],
) -> BBox:
    """Zwraca bbox canvasu dla prostokąta podanego środkiem i wymiarami modelu."""
    return (
        sx(x - w / 2),
        sy(y + h / 2),
        sx(x + w / 2),
        sy(y - h / 2),
    )


def apply_preview_view_offset(
    offsets: Mapping[str, Any] | None,
    name: str,
    x0: float, y0: float, x1: float, y1: float,
) -> BBox:
    """Przesuwa pole widoku o zapisany offset pikselowy; błędne dane ignoruje."""
    try:
        item = (offsets or {}).get(name, {})
        dx = float(item.get("dx", 0.0) or 0.0)
        dy = float(item.get("dy", 0.0) or 0.0)
        return x0 + dx, y0 + dy, x1 + dx, y1 + dy
    except Exception:
        return x0, y0, x1, y1


def normalize_single_projection_mode(value: Any) -> str:
    """Normalizuje etykiety UI do kanonicznego identyfikatora pojedynczego rzutu."""
    try:
        key = str(value or "auto").strip().lower()
    except Exception:
        key = "auto"

    if key in {"", "auto", "domyślny", "domyslny"}:
        return "auto"
    aliases = {
        "case_bottom": "case_bottom",
        "spód": "case_bottom", "spod": "case_bottom", "dno": "case_bottom",
        "case bottom": "case_bottom", "body bottom": "case_bottom",
        "bottom body": "case_bottom", "spód body": "case_bottom",
        "spod body": "case_bottom", "spód obudowy": "case_bottom",
        "spod obudowy": "case_bottom", "bottom inside": "case_bottom",
        "bottom_inside": "case_bottom", "spód inside": "case_bottom",
        "spod inside": "case_bottom",
        "lid inside": "lid_inside", "lid_inside": "lid_inside",
        "lid od środka": "lid_inside", "lid od srodka": "lid_inside",
        "pokrywka od środka": "lid_inside", "pokrywka od srodka": "lid_inside",
        "środek lid": "lid_inside", "srodek lid": "lid_inside",
        "bottom": "bottom", "bottom / lid": "bottom", "lid": "bottom",
        "pokrywka": "bottom",
        "panel front inside": "panel_front_inside",
        "panel_front_inside": "panel_front_inside",
        "front panel inside": "panel_front_inside",
        "panel przód inside": "panel_front_inside",
        "panel przod inside": "panel_front_inside",
        "panel back inside": "panel_back_inside",
        "panel_back_inside": "panel_back_inside",
        "back panel inside": "panel_back_inside",
        "panel tył inside": "panel_back_inside",
        "panel tyl inside": "panel_back_inside",
        "panel front": "panel_front", "panel_front": "panel_front",
        "front panel": "panel_front", "panel przód": "panel_front",
        "panel przod": "panel_front",
        "panel back": "panel_back", "panel_back": "panel_back",
        "back panel": "panel_back", "panel tył": "panel_back",
        "panel tyl": "panel_back",
        "section_x": "section_x",
        "przekrój x": "section_x", "przekroj x": "section_x",
        "section x": "section_x",
        "section_y": "section_y",
        "przekrój y": "section_y", "przekroj y": "section_y",
        "section y": "section_y",
        "front inside": "front_inside", "front_inside": "front_inside",
        "przód inside": "front_inside", "przod inside": "front_inside",
        "back inside": "back_inside", "back_inside": "back_inside",
        "tył inside": "back_inside", "tyl inside": "back_inside",
        "left inside": "left_inside", "left_inside": "left_inside",
        "lewa inside": "left_inside",
        "right inside": "right_inside", "right_inside": "right_inside",
        "prawa inside": "right_inside",
        "top": "top", "front": "front", "back": "back",
        "left": "left", "right": "right",
    }
    return aliases.get(key, "auto")
