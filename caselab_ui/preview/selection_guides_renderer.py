"""Renderer prowadnic i informacji zaznaczenia w podglądzie CaseLab 3D.

Moduł nie wybiera elementów i nie modyfikuje geometrii projektu. Otrzymuje
wyłącznie gotowe transformacje oraz granice technicznego rzutu.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D


def draw_selected_alignment_guides(
    app,
    *,
    params,
    canvas_w,
    canvas_h,
    case_w,
    case_l,
    post_offset,
    wall_front,
    wall_back,
    wall_left,
    wall_right,
    body_view_left,
    body_view_right,
    top_view_top,
    top_view_bottom,
    sx,
    sy,
):
    """Rysuje prowadnice X/Y i ruchomą ramkę informacji zaznaczenia."""
    c = app.preview_canvas
    cw = case_w
    cl = case_l

    # FIX278W1704: jedna karta informacji o zaznaczeniu zastępuje dawną
    # ramkę „Guide zaznaczenia”. Slot jest wyznaczany zawsze, niezależnie
    # od tego, czy użytkownik włączył same prowadnice X/Y.
    try:
        app.preview_guide_info_box_hitbox = None
        preferred_width = 300.0
        left_free = max(0.0, float(body_view_left) - 16.0)
        if left_free >= 210.0:
            card_width = min(preferred_width, left_free - 8.0)
            card_x = max(8.0, float(body_view_left) - card_width - 12.0)
            card_y = max(8.0, float(top_view_top) + 8.0)
        else:
            right_x = float(body_view_right) + 12.0
            right_free = float(canvas_w) - right_x - 8.0
            if right_free >= 210.0:
                card_width = min(preferred_width, right_free)
                card_x = right_x
                card_y = max(8.0, float(top_view_top) + 8.0)
            else:
                card_width = min(preferred_width, max(210.0, float(canvas_w) - 16.0))
                card_x = 8.0
                card_y = max(8.0, float(top_view_top) - 150.0)
        app.preview_selected_dimension_slot = {
            "x": float(card_x),
            "y": float(card_y),
            "max_width": float(card_width),
            "body_bbox": (
                float(body_view_left), float(top_view_top),
                float(body_view_right), float(top_view_bottom),
            ),
        }
    except Exception:
        app.preview_selected_dimension_slot = None

    """FIX199: prowadnice X/Y dla zaznaczonego elementu na głównym rzucie BODY/TOP."""
    try:
        if not bool(app.preview_selected_guides_enabled_var.get()):
            return
        selected = app.get_current_preview_selection()
        if not selected:
            return
        kind = str(selected.get("kind", ""))
        data = selected.get("data", {}) or {}
        gx = None
        gy = None
        label = ""

        if kind == "hole":
            idx = data.get("index")
            if idx is None or idx < 0 or idx >= len(app.holes):
                return
            item = app.holes[idx]
            wall = str(item.get("wall", "front")).lower()
            if wall in ["front", "front_inside", "back", "back_inside", "lid", "lid_inside", "bottom", "bottom_inside", "panel_front", "panel_back"]:
                gx = float(item.get("x", 0))
            if wall in ["left", "left_inside", "right", "right_inside", "bottom", "bottom_inside", "lid", "lid_inside"]:
                gy = float(item.get("y", 0))
            if wall in ["front", "front_inside"]:
                gy = -cl / 2 + wall_front / 2
            elif wall in ["back", "back_inside"]:
                gy = cl / 2 - wall_back / 2
            elif wall == "panel_front":
                gy = -cl / 2 + max(wall_front, 1.0) + 5
            elif wall == "panel_back":
                gy = cl / 2 - max(wall_back, 1.0) - 5
            elif wall in ["left", "left_inside"]:
                gx = -cw / 2 + wall_left / 2
            elif wall in ["right", "right_inside"]:
                gx = cw / 2 - wall_right / 2
            label = f"otwór {idx + 1}"

        elif kind == "text":
            idx = data.get("index")
            if idx is None or idx < 0 or idx >= len(app.text_items):
                return
            item = app.text_items[idx]
            wall = str(item.get("wall", "lid")).lower()
            if wall in ["front", "back", "lid", "panel_front", "panel_back"]:
                gx = float(item.get("x", 0))
            if wall in ["left", "right"]:
                gy = float(item.get("y", 0))
            if wall == "lid":
                gy = float(item.get("y", 0))
            if wall == "front":
                gy = -cl / 2 + wall_front / 2
            elif wall == "back":
                gy = cl / 2 - wall_back / 2
            elif wall == "panel_front":
                gy = -cl / 2 + max(wall_front, 1.0) + 5
            elif wall == "panel_back":
                gy = cl / 2 - max(wall_back, 1.0) - 5
            elif wall == "left":
                gx = -cw / 2 + wall_left / 2
            elif wall == "right":
                gx = cw / 2 - wall_right / 2
            label = f"tekst {idx + 1}"

        elif kind == "pcb_board":
            gx = app.get_entry_float("pcb_board_x", 0)
            gy = app.get_entry_float("pcb_board_y", 0)
            label = "PCB"

        elif kind == "pcb_clip":
            clip_id = int(data.get("clip_id", 1) or 1)
            gx = app.get_entry_float(f"pcb_edge_holder_{clip_id}_x", 0)
            gy = app.get_entry_float(f"pcb_edge_holder_{clip_id}_y", 0)
            label = f"PCB clip {clip_id}"

        elif kind == "post":
            post_id = str(data.get("post_id", "")).lower()
            if post_id in ["fl", "fr", "bl", "br"]:
                if str(params.get("post_position_mode", "")).lower() == "ręczne xy":
                    gx = app.get_entry_float(f"post_{post_id}_x", 0)
                    gy = app.get_entry_float(f"post_{post_id}_y", 0)
                else:
                    positions = {
                        "fl": (-(cw / 2 - post_offset), -(cl / 2 - post_offset)),
                        "fr": ((cw / 2 - post_offset), -(cl / 2 - post_offset)),
                        "bl": (-(cw / 2 - post_offset), (cl / 2 - post_offset)),
                        "br": ((cw / 2 - post_offset), (cl / 2 - post_offset)),
                    }
                    gx, gy = positions.get(post_id, (None, None))
                label = f"słupek {post_id.upper()}"

        elif kind == "display":
            # FIX238F: prowadnice także dla wyświetlacza LCD na pokrywce.
            gx = app.get_entry_float("lid_display_x", 0)
            gy = app.get_entry_float("lid_display_y", 0)
            label = "wyświetlacz LCD"

        elif kind == "lid_area":
            # FIX238F: kliknięta pokrywka również pokazuje informację prowadnic.
            gx = 0.0
            gy = 0.0
            label = "pokrywka / lid"

        else:
            return

        color = "#0057b8"
        center_color = "#8bb7e8"
        # FIX238F: opisy prowadnic zbieramy w jednym miejscu,
        # zamiast rozrzucać X/Y/lewa/prawa/przód/tył po całym rysunku.
        guide_info_lines = []
        if label:
            guide_info_lines.append(str(label))
        try:
            c.create_line(sx(0), top_view_top, sx(0), top_view_bottom, fill=center_color, dash=(2, 4), width=1)
            c.create_line(body_view_left, sy(0), body_view_right, sy(0), fill=center_color, dash=(2, 4), width=1)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if gx is not None:
            px = sx(float(gx))
            c.create_line(px, top_view_top, px, top_view_bottom, fill=color, dash=(6, 3), width=2)
            guide_info_lines.append(f"X = {app.format_preview_hud_mm(gx)} mm")

            # FIX200F: odległość zaznaczenia od lewej/prawej krawędzi obudowy.
            try:
                left_dist = max(float(gx) + cw / 2, 0)
                right_dist = max(cw / 2 - float(gx), 0)
                guide_info_lines.append(
                    f"lewa = {app.format_preview_hud_mm(left_dist)} mm   prawa = {app.format_preview_hud_mm(right_dist)} mm"
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if gy is not None:
            py = sy(float(gy))
            c.create_line(body_view_left, py, body_view_right, py, fill=color, dash=(6, 3), width=2)
            guide_info_lines.append(f"Y = {app.format_preview_hud_mm(gy)} mm")

            # FIX200F: odległość zaznaczenia od przodu/tyłu obudowy.
            try:
                front_dist = max(float(gy) + cl / 2, 0)
                back_dist = max(cl / 2 - float(gy), 0)
                guide_info_lines.append(
                    f"tył = {app.format_preview_hud_mm(back_dist)} mm   przód = {app.format_preview_hud_mm(front_dist)} mm"
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if gx is not None and gy is not None:
            px = sx(float(gx))
            py = sy(float(gy))
            c.create_oval(px - 2, py - 2, px + 2, py + 2, outline=color, fill="#ffffff", width=1)

        # FIX278W1704: dawna ramka „Guide zaznaczenia” została usunięta.
        # W jej stałym miejscu renderer selected_dimension_overlay rysuje teraz
        # jedną kartę techniczną zaznaczonego elementu. Same prowadnice X/Y
        # pozostają opcjonalne i są sterowane przełącznikiem użytkownika.
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
