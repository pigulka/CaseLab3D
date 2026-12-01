"""Renderer responsywnego nagłówka podglądu CaseLab 3D.

Moduł nie oblicza geometrii modelu. Otrzymuje gotowe dane opisowe i rysuje
wyłącznie końcową warstwę informacyjną canvasu.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any, Mapping


def draw_responsive_preview_header(
    app: Any,
    *,
    canvas: Any,
    canvas_w: float,
    visible_title: str,
    two_halves_preview: bool,
    shell_split_z_preview: float,
    case_w: float,
    case_l: float,
    wall_front: float,
    wall_back: float,
    wall_left: float,
    wall_right: float,
    params: Mapping[str, Any],
) -> None:
    """Narysuj responsywny nagłówek jako ostatnią warstwę podglądu."""
    del app  # Jawny element kontraktu renderera; obecnie nie jest potrzebny.
    tag = "preview_header_overlay"
    try:
        canvas.delete(tag)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    left = 12
    right = max(canvas_w - 18, left + 120)
    bg_bottom = 84 if canvas_w >= 650 else 62
    canvas.create_rectangle(0, 0, canvas_w, bg_bottom, fill="#ffffff", outline="", tags=tag)
    canvas.create_line(0, bg_bottom, canvas_w, bg_bottom, fill="#e5e7eb", tags=tag)

    if canvas_w >= 900:
        mode_text = f"CaseLab 3D — podgląd: {visible_title}"
    elif canvas_w >= 700:
        mode_text = f"Podgląd: {visible_title}"
    else:
        mode_text = "Podgląd techniczny"

    if two_halves_preview:
        halves_text = f"2 POŁÓWKI — Z={shell_split_z_preview:g} mm"
        if canvas_w >= 760:
            mode_text += f"  |  {halves_text}"
        else:
            mode_text = halves_text

    canvas.create_text(
        left,
        8,
        text=mode_text,
        anchor="nw",
        width=max(right - left, 120),
        font=("Segoe UI", 11, "bold"),
        fill="#b34700" if two_halves_preview else "#202020",
        tags=tag,
    )

    mouse_text = (
        "Mysz: klik/przeciągnij — elementy; kółko — obrót tekstu"
        if canvas_w >= 720
        else "Mysz: przeciągnij element; kółko — obrót"
    )
    canvas.create_text(
        left,
        30,
        text=mouse_text,
        anchor="nw",
        width=max(right - left - 240, 220) if canvas_w >= 1040 else max(right - left, 120),
        font=("Segoe UI", 8),
        fill="#555555",
        tags=tag,
    )
    if canvas_w >= 1040:
        canvas.create_text(
            right,
            30,
            text="Widoki F/B/L/P/LID: przeciąganie z zapisem pozycji",
            anchor="ne",
            font=("Segoe UI", 8),
            fill="#555555",
            tags=tag,
        )

    if canvas_w >= 900:
        dimensions_text = (
            f"Wymiary: {case_w:g} × {case_l:g} mm  |  "
            f"ściany F/B/L/P: {wall_front:g}/{wall_back:g}/{wall_left:g}/{wall_right:g} mm  |  "
            f"narożniki: {params['corner_style']} R={params['corner_r']:g}  |  "
            f"pokrywa: {params['lid_th']:g} mm"
        )
    elif canvas_w >= 650:
        dimensions_text = (
            f"Wymiary: {case_w:g} × {case_l:g} mm  |  "
            f"ściany: {wall_front:g}/{wall_back:g}/{wall_left:g}/{wall_right:g} mm"
        )
    else:
        dimensions_text = f"Wymiary: {case_w:g} × {case_l:g} mm"

    canvas.create_text(
        left,
        49,
        text=dimensions_text,
        anchor="nw",
        width=max(right - left, 120),
        font=("Segoe UI", 8),
        fill="#444444",
        tags=tag,
    )
