"""Nakładka 2D kieszeni płytki USB-C na rzucie LID inside."""

from __future__ import annotations

from typing import Any, Callable, Mapping

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
safe_z46_reference_available = _domain_symbol("caselab_app.reference_lid_compat", "safe_z46_reference_available")
procedural_usb_pocket_fallback_required = _domain_symbol("caselab_app.reference_lid_compat", "procedural_usb_pocket_fallback_required")


def draw_lid_inside_usb_pocket_overlay(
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
    inside_mode: bool = True,
) -> tuple[float, float, float, float] | None:
    """Rysuje rzeczywisty footprint kieszeni USB-C i lewy kanał przewodów.

    Widok X jest celowo transformowany przez ``lid_sx`` — w rzucie od środka
    LID jest lustrzany względem strony zewnętrznej. Pozycja Y/BACK odpowiada
    płaszczyźnie ściany BACK, a głębokość kieszeni biegnie w stronę FRONT.
    """
    # Z61: footprint wnęki USB-C pozostaje widoczny po przełączeniu
    # „EDYTOWALNY LID INSIDE + TFT”. W Z60 overlay znikał, jeśli osobna
    # opcjonalna OBUDOWA płytki USB-C była WYŁ. To są dwie różne rzeczy:
    # położenie/wnękę można edytować zawsze w trybie parametrycznym, natomiast
    # checkbox lid_inside_usb_pocket_enabled nadal steruje wyłącznie dodatkową
    # geometrią obudowy/półki 3D i pozostaje domyślnie WYŁ.
    parametric_mode = bool(params.get("z47_parametric_tft_pocket_enabled", False))
    pocket_enabled = bool(params.get("lid_inside_usb_pocket_enabled", False))
    safe_reference = (not parametric_mode) and safe_z46_reference_available(params)
    procedural_fallback = (not parametric_mode) and procedural_usb_pocket_fallback_required(params)

    # R9.1C1: a pristine blank project may keep useful numeric USB-pocket
    # defaults in the editor, but they are not an intentionally configured
    # reference.  Legacy projects (marker absent), SAFE Z46 and procedural
    # fallbacks keep their previous behavior unchanged.
    if (
        "lid_inside_usb_reference_configured" in params
        and not bool(params.get("lid_inside_usb_reference_configured", False))
        and not pocket_enabled
        and not parametric_mode
        and not safe_reference
        and not procedural_fallback
    ):
        return None

    inactive_parametric = (parametric_mode and not pocket_enabled) or ((not parametric_mode) and not safe_reference and not procedural_fallback and not pocket_enabled)

    try:
        x = float(params.get("lid_inside_usb_x", -14.0) or 0.0)
        back_y = float(params.get("lid_inside_usb_y", 40.7) or 0.0)
        inner_w = max(float(params.get("lid_inside_usb_inner_w", 21.0) or 21.0), 0.2)
        inner_h = max(float(params.get("lid_inside_usb_inner_h", 8.0) or 8.0), 0.2)
        depth = max(float(params.get("lid_inside_usb_depth", 15.5) or 15.5), 0.2)
        wall = max(float(params.get("lid_inside_usb_wall", 1.4) or 1.4), 0.2)
        wire_w = max(float(params.get("lid_inside_usb_wire_w", 5.0) or 5.0), 0.2)
        wire_h = max(float(params.get("lid_inside_usb_wire_h", 3.0) or 3.0), 0.2)
        z_from_roof = max(float(params.get("lid_inside_usb_z_from_roof", 8.4) or 8.4), 0.0)
    except (TypeError, ValueError):
        return None

    outer_w = inner_w + 2.0 * wall
    outer_depth = depth + wall
    outer_cy = back_y - depth / 2.0 + wall / 2.0
    cavity_cy = back_y - depth / 2.0

    def _box(cx: float, cy: float, w: float, h: float) -> tuple[float, float, float, float]:
        x1 = lid_sx(cx - w / 2.0)
        x2 = lid_sx(cx + w / 2.0)
        y1 = lid_sy(cy + h / 2.0)
        y2 = lid_sy(cy - h / 2.0)
        return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)

    selected = bool(is_preview_selected("display", target="lid_inside_usb_pocket"))
    locked = "lid_inside_usb_pocket" in getattr(app, "preview_locked_display_targets", set())
    outer_box = _box(x, outer_cy, outer_w, outer_depth)
    cavity_box = _box(x, cavity_cy, inner_w, depth)

    # Kanał czterech przewodów w fizycznie LEWEJ ściance kieszeni.
    channel_depth = min(wire_w, max(depth - wall, 0.2))
    channel_y = back_y - depth + max(wire_w / 2.0, wall)
    channel_box = _box(
        x - inner_w / 2.0 - wall / 2.0,
        channel_y,
        wall + 0.8,
        channel_depth,
    )

    if inside_mode:
        if inactive_parametric:
            outer_color = "#6b7280"
            canvas.create_rectangle(*outer_box, outline=outer_color, width=2, dash=(6, 4))
            canvas.create_rectangle(*cavity_box, outline="#9ca3af", width=1, dash=(3, 3))
            canvas.create_rectangle(*channel_box, outline="#94a3b8", width=1, dash=(3, 3))
            back_color = "#9ca3af"
            back_dash = (4, 3)
        else:
            outer_color = "#dc2626" if selected else "#c2410c"
            canvas.create_rectangle(*outer_box, outline=outer_color, fill="#ffedd5", width=4 if selected else 3)
            canvas.create_rectangle(*cavity_box, outline="#f97316", fill="#fff7ed", width=2, dash=(4, 2))
            canvas.create_rectangle(*channel_box, outline="#0284c7", fill="#e0f2fe", width=2)
            back_color = "#7c3aed"
            back_dash = None
    else:
        # Od zewnątrz wnęka leży po drugiej stronie LID, więc pokazujemy ją
        # jako geometrię ukrytą. Dzięki temu jest widoczna również na zwykłym
        # rzucie LID, ale nie udaje elementu powierzchni zewnętrznej.
        outer_color = "#dc2626" if selected else "#c2410c"
        canvas.create_rectangle(
            *outer_box, outline=outer_color, width=4 if selected else 2, dash=(7, 3),
        )
        canvas.create_rectangle(
            *cavity_box, outline="#fb923c", width=1, dash=(3, 3),
        )
        canvas.create_rectangle(
            *channel_box, outline="#0284c7", width=1, dash=(3, 3),
        )
        back_color = "#7c3aed"
        back_dash = (4, 2)

    # Płaszczyzna BACK, do której wnęka jest zakotwiona.
    back_x1 = lid_sx(x - outer_w / 2.0)
    back_x2 = lid_sx(x + outer_w / 2.0)
    line_kwargs = {"fill": back_color, "width": 3 if inside_mode else 1}
    if back_dash is not None:
        line_kwargs["dash"] = back_dash
    canvas.create_line(back_x1, lid_sy(back_y), back_x2, lid_sy(back_y), **line_kwargs)

    label_x = (outer_box[0] + outer_box[2]) / 2.0
    if safe_reference:
        mode_suffix = " Z46"
    elif procedural_fallback:
        mode_suffix = " — FALLBACK 3D"
    elif inactive_parametric:
        mode_suffix = " — WYŁ."
    else:
        mode_suffix = " — EDYCJA"
    canvas.create_text(
        label_x, outer_box[1] + 4,
        text=f"WNĘKA USB-C{mode_suffix}",
        anchor="n", font=("Segoe UI", 7, "bold"), fill=outer_color,
    )
    canvas.create_text(
        label_x, outer_box[3] - 4,
        text=f"{inner_w:g}×{depth:g} | H {inner_h:g} | Z {z_from_roof:g}",
        anchor="s", font=("Segoe UI", 6), fill="#9a3412",
    )
    if inside_mode:
        canvas.create_text(
            (channel_box[0] + channel_box[2]) / 2.0, channel_box[3] + 3,
            text=f"4 przewody {wire_w:g}×{wire_h:g}",
            anchor="n", font=("Segoe UI", 6, "bold"), fill="#0369a1",
        )

    # Z61: po włączeniu edytora hitbox ma istnieć niezależnie od checkboxa
    # dodatkowej obudowy 3D. Dzięki temu kliknięcie „EDYTOWALNY...” nie usuwa
    # wnęki z rzutu i od razu można zmieniać jej X/Y myszą lub strzałkami.
    # SAFE Z46 pozostaje tylko informacyjny — referencyjnego STL nie przesuwamy.
    if parametric_mode and pocket_enabled:
        add_preview_hitbox(
            "display",
            {
                "target": "lid_inside_usb_pocket",
                "locked": locked,
                "drag_axes": [
                    {"field": "lid_inside_usb_x", "dx": lid_drag_x, "dy": 0.0},
                    {"field": "lid_inside_usb_y", "dx": 0.0, "dy": -1.0 / max(scale, 1e-9)},
                ],
            },
            outer_box,
            "wnęka płytki USB-C w LID inside",
            pad=5,
        )
    return outer_box
