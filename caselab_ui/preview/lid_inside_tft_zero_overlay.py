"""Nakładka 2D rzeczywistej kieszeni pozycji 0° ruchomego TFT w LID."""

from __future__ import annotations

from typing import Any, Callable, Mapping


def draw_lid_inside_tft_zero_pocket_overlay(
    app: Any,
    canvas: Any,
    params: Mapping[str, Any],
    lid_sx: Callable[[float], float],
    lid_sy: Callable[[float], float],
    scale: float,
    lid_drag_x: float,
    add_preview_hitbox: Callable[..., Any],
    is_preview_selected: Callable[..., bool],
    *,
    inside_mode: bool,
) -> tuple[float, float, float, float] | None:
    """Rysuje footprint *faktycznej* kieszeni 0° z parametrów LID INSIDE.

    Wcześniejszy rzut ruchomego TFT pokazywał tylko obrys modułu/kieszeni
    znajdującej się w samej klapce. To nie jest to samo co kuweta odbiorcza
    ``KIESZEŃ POZYCJI 0° TFT`` zespolona z LID. Ten overlay korzysta dokładnie
    z pól edytora: X/Y, wymiar zewnętrzny, grubość ścian, głębokość i dno.

    Od zewnątrz element jest geometrią ukrytą (linie przerywane). W widoku
    LID inside jest rysowany mocniej, bo to właśnie ta strona jest drukowana
    z kieszenią.
    """
    if not bool(params.get("lid_inside_tft_zero_enabled", True)):
        return None

    # Z95: renderer NIE ma już własnej migracji ani "efektywnej" kopii.
    # Dostaje już kanoniczne X/Y/W/H z read_params(), dokładnie te same, które
    # zobaczy Mini3D, generator SCAD/STL i zapis projektu.
    try:
        x = float(params.get("lid_inside_tft_zero_x", params.get("lid_display_x", 0.0)) or 0.0)
        y = float(params.get("lid_inside_tft_zero_y", params.get("lid_display_y", 0.0)) or 0.0)
        outer_w = max(float(params.get("lid_inside_tft_zero_outer_w", 56.8) or 56.8), 1.0)
        outer_h = max(float(params.get("lid_inside_tft_zero_outer_h", 47.2) or 47.2), 1.0)
        wall = max(float(params.get("lid_inside_tft_zero_wall", 1.6) or 1.6), 0.2)
        depth = max(float(params.get("lid_inside_tft_zero_depth", 8.4) or 8.4), 0.2)
        floor_th = max(float(params.get("lid_inside_tft_zero_floor_th", 1.5) or 1.5), 0.2)
        top_gap = max(float(params.get("lid_inside_tft_zero_top_gap", 0.9) or 0.9), 0.0)
    except (TypeError, ValueError):
        return None

    inner_w = max(outer_w - 2.0 * wall, 0.2)
    inner_h = max(outer_h - 2.0 * wall, 0.2)

    def _box(cx: float, cy: float, w: float, h: float) -> tuple[float, float, float, float]:
        x1 = lid_sx(cx - w / 2.0)
        x2 = lid_sx(cx + w / 2.0)
        y1 = lid_sy(cy + h / 2.0)
        y2 = lid_sy(cy - h / 2.0)
        return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)

    selected = bool(is_preview_selected("display", target="lid_inside_tft_zero_pocket"))
    locked = "lid_inside_tft_zero_pocket" in getattr(app, "preview_locked_display_targets", set())
    outer_box = _box(x, y, outer_w, outer_h)
    inner_box = _box(x, y, inner_w, inner_h)

    if inside_mode:
        outer_color = "#dc2626" if selected else "#6d28d9"
        canvas.create_rectangle(
            *outer_box,
            outline=outer_color,
            fill="#f5f3ff",
            width=4 if selected else 3,
        )
        canvas.create_rectangle(
            *inner_box,
            outline="#8b5cf6",
            fill="#ffffff",
            width=2,
            dash=(4, 2),
        )
    else:
        # Rzut od zewnątrz: kieszeń jest po drugiej stronie LID, więc pokazujemy
        # ją jak linię niewidoczną zamiast udawać element na wierzchu.
        outer_color = "#dc2626" if selected else "#7c3aed"
        canvas.create_rectangle(
            *outer_box,
            outline=outer_color,
            width=4 if selected else 2,
            dash=(7, 3),
        )
        canvas.create_rectangle(
            *inner_box,
            outline="#a78bfa",
            width=1,
            dash=(3, 3),
        )

    label_x = (outer_box[0] + outer_box[2]) / 2.0
    if inside_mode:
        canvas.create_text(
            label_x,
            outer_box[1] + 4,
            text="KIESZEŃ 0° TFT",
            anchor="n",
            font=("Segoe UI", 7, "bold"),
            fill=outer_color,
        )
        canvas.create_text(
            label_x,
            outer_box[3] - 4,
            text=f"{outer_w:g}×{outer_h:g} | śc. {wall:g} | gł. {depth:g}",
            anchor="s",
            font=("Segoe UI", 6),
            fill="#5b21b6",
        )
        canvas.create_text(
            label_x,
            outer_box[3] + 3,
            text=f"dno {floor_th:g} | luz nad klapką {top_gap:g}",
            anchor="n",
            font=("Segoe UI", 6),
            fill="#6d28d9",
        )
    else:
        # Z92: od zewnątrz wystarczy krótka etykieta geometrii ukrytej.
        # Pełny opis wcześniej nachodził na klapkę, okno TFT i elementy LID.
        canvas.create_text(
            outer_box[0] + 4,
            outer_box[1] + 4,
            text="KIESZEŃ 0°",
            anchor="nw",
            font=("Segoe UI", 6, "bold"),
            fill=outer_color,
        )

    add_preview_hitbox(
        "display",
        {
            "target": "lid_inside_tft_zero_pocket",
            "locked": locked,
            "drag_axes": [
                {"field": "lid_inside_tft_zero_x", "dx": lid_drag_x, "dy": 0.0},
                {"field": "lid_inside_tft_zero_y", "dx": 0.0, "dy": -1.0 / max(scale, 1e-9)},
            ],
        },
        outer_box,
        "kieszeń pozycji 0° TFT w LID inside",
        pad=5,
    )
    return outer_box
