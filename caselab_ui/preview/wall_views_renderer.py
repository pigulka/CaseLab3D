"""Renderer rozwiniętych widoków ścian FRONT/BACK/LEFT/RIGHT."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from .dimension_options import dimension_layer_enabled
from .dimension_layout import DimensionLayout, create_text_box, create_dimension_line_with_gap


def _draw_side_hole_shape_px(canvas, px, py, pw, ph, hole_type, radius_px, outline, width=2, dash=None, fill="", rotate_deg=0.0):
    """Rysuje element ściany; W1745K uwzględnia kąt członu presetu."""
    import math
    x1, y1 = px - pw / 2, py - ph / 2
    x2, y2 = px + pw / 2, py + ph / 2
    hole_type = str(hole_type or "rect").strip().lower()
    angle = float(rotate_deg or 0.0)

    if abs(angle) > 1e-9 and hole_type in {"rounded", "rounded_rect", "roundrect", "slot"}:
        rr = min(pw, ph) / 2 if hole_type == "slot" else max(0.0, min(float(radius_px or 0.0), pw / 2, ph / 2))
        pts = [
            (x1 + rr, y1), (x2 - rr, y1),
            (x2, y1 + rr), (x2, y2 - rr),
            (x2 - rr, y2), (x1 + rr, y2),
            (x1, y2 - rr), (x1, y1 + rr),
        ]
        a = math.radians(angle); ca = math.cos(a); sa = math.sin(a)
        flat = []
        for x, y in pts:
            dx, dy = x - px, y - py
            flat.extend((px + dx * ca - dy * sa, py + dx * sa + dy * ca))
        canvas.create_polygon(flat, outline=outline, fill=fill or "", width=width, smooth=bool(rr > 1), dash=dash)
        return

    if hole_type in {"circle", "round", "okrąg", "okrag"}:
        canvas.create_oval(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)
    elif hole_type in {"rounded", "rounded_rect", "roundrect", "slot"}:
        rr = min(pw, ph) / 2 if hole_type == "slot" else max(0.0, min(float(radius_px or 0.0), pw / 2, ph / 2))
        if rr <= 1:
            canvas.create_rectangle(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)
        else:
            pts = [x1 + rr, y1, x2 - rr, y1, x2, y1 + rr, x2, y2 - rr, x2 - rr, y2, x1 + rr, y2, x1, y2 - rr, x1, y1 + rr]
            canvas.create_polygon(pts, outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
    else:
        canvas.create_rectangle(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)


def draw_wall_view(app, context, title, side_name, x0, y0, x1, y1):
    """Rysuje pojedynczy widok ściany.

    FIX26:
    front/back są rzutami normalnymi: poziomo X, pionowo Z.
    left/right są obrócone o 90 stopni:
    - pionowo pokazują oś Y,
    - poziomo pokazują oś Z,
    - czyli boczny rzut leży przy lewej/prawej stronie jak rozłożona ścianka pudełka.

    FIX112:
    Wszystkie widoki ścian mają wspólną skalę z głównym widokiem body top.
    Dzięki temu front/back/left/right są proporcjonalnie dopasowane do głównego
    rzutu obudowy i nie wyglądają jak niezależnie przeskalowane obrazki.
    """
    add_preview_hitbox = context['add_preview_hitbox']
    back_panel_enabled = context['back_panel_enabled']
    back_panel_h = context['back_panel_h']
    back_panel_mount = context['back_panel_mount']
    back_panel_w = context['back_panel_w']
    back_panel_x = context['back_panel_x']
    back_panel_z = context['back_panel_z']
    back_slide_bottom_stop = context['back_slide_bottom_stop']
    back_slide_floor_z = context['back_slide_floor_z']
    back_slide_left_rail = context['back_slide_left_rail']
    back_slide_left_rail_w = context['back_slide_left_rail_w']
    back_slide_pocket_w = context['back_slide_pocket_w']
    back_slide_pocket_x = context['back_slide_pocket_x']
    back_slide_right_rail = context['back_slide_right_rail']
    back_slide_right_rail_w = context['back_slide_right_rail_w']
    back_slide_stop_h = context['back_slide_stop_h']
    back_slide_stop_w = context['back_slide_stop_w']
    back_slide_stop_x = context['back_slide_stop_x']
    back_slide_stop_z_offset = context['back_slide_stop_z_offset']
    back_slide_top_z = context['back_slide_top_z']
    c = context['c']
    case_h = context['case_h']
    cl = context['cl']
    cw = context['cw']
    draw_feature_tag = context['draw_feature_tag']
    draw_lid_hole_in_top_view = context['draw_lid_hole_in_top_view']
    draw_selected_overlay = context['draw_selected_overlay']
    estimate_preview_text_box = context['estimate_preview_text_box']
    flatten_preview_points = context['flatten_preview_points']
    front_panel_enabled = context['front_panel_enabled']
    front_panel_h = context['front_panel_h']
    front_panel_mount = context['front_panel_mount']
    front_panel_w = context['front_panel_w']
    front_panel_x = context['front_panel_x']
    front_panel_z = context['front_panel_z']
    front_slide_bottom_stop = context['front_slide_bottom_stop']
    front_slide_floor_z = context['front_slide_floor_z']
    front_slide_left_rail = context['front_slide_left_rail']
    front_slide_left_rail_w = context['front_slide_left_rail_w']
    front_slide_pocket_w = context['front_slide_pocket_w']
    front_slide_pocket_x = context['front_slide_pocket_x']
    front_slide_right_rail = context['front_slide_right_rail']
    front_slide_right_rail_w = context['front_slide_right_rail_w']
    front_slide_stop_h = context['front_slide_stop_h']
    front_slide_stop_w = context['front_slide_stop_w']
    front_slide_stop_x = context['front_slide_stop_x']
    front_slide_stop_z_offset = context['front_slide_stop_z_offset']
    front_slide_top_z = context['front_slide_top_z']
    is_preview_selected = context['is_preview_selected']
    normalize_feature_mode = context['normalize_feature_mode']
    panel_clearance = context['panel_clearance']
    params = context['params']
    preview_feature_style = context['preview_feature_style']
    preview_holes = context['preview_holes']
    preview_points_bbox = context['preview_points_bbox']
    preview_text_color = context['preview_text_color']
    rotate_preview_points = context['rotate_preview_points']
    scale = context['scale']
    selected_hole_group_id = context['selected_hole_group_id']
    selected_hole_index = context['selected_hole_index']
    selected_text_index = context['selected_text_index']
    shell_split_z_preview = context['shell_split_z_preview']
    two_halves_preview = context['two_halves_preview']
    # FIX117:
    # Nie rysujemy już dużego prostokąta tła pola widoku ściany.
    # Ten prostokąt nie był rzeczywistą ścianą, tylko polem roboczym,
    # przez co wyglądał jak źle dopasowany element modelu.
    # Zostaje tylko podpis i właściwy obrys ściany rysowany niżej jako wx1/wy1/wx2/wy2.
    # FIX120: całe pole widoku można przeciągać i pozycja zapisuje się w konfiguracji.
    wall_locked = bool(app.get_preview_side_locked(side_name))
    wall_lock_color = "#d97706"
    wall_fill = "#fff7ed" if wall_locked else ""
    add_preview_hitbox(
        "preview_view",
        {"view": side_name, "locked": wall_locked},
        (x0, y0, x1, y1),
        f"przesuń widok {side_name}",
        pad=0
    )
    c.create_text(
        x0 + 6, y0 + 4,
        text=title + ("  |  LOCK" if wall_locked else ""),
        anchor="nw", font=("Segoe UI", 8, "bold"),
        fill=(wall_lock_color if wall_locked else "#333333")
    )

    pad_x = 10
    pad_top = 22
    pad_bottom = 10

    is_side_rotated = side_name in ["left", "right"]

    if side_name in ["front", "back"]:
        axis_label = "X / Z"
        view_w = max(x1 - x0 - 2 * pad_x, 20)
        view_h = max(y1 - y0 - pad_top - pad_bottom, 20)

        # FIX112:
        # Używamy tej samej skali co w głównym widoku body top.
        # Dzięki temu szerokość front/back odpowiada dokładnie szerokości
        # obudowy w widoku z góry.
        s = scale
        wall_px_w = cw * s
        wall_px_h = case_h * s

        ox = (x0 + x1) / 2
        oy = y0 + pad_top + view_h / 2

        wx1 = ox - wall_px_w / 2
        wy1 = oy - wall_px_h / 2
        wx2 = ox + wall_px_w / 2
        wy2 = oy + wall_px_h / 2

        c.create_rectangle(wx1, wy1, wx2, wy2, outline=(wall_lock_color if wall_locked else "#444444"), fill=wall_fill, width=(4 if wall_locked else 2))
        if wall_locked:
            c.create_text(wx2 - 5, wy1 + 5, text="LOCK", anchor="ne", font=("Segoe UI", 7, "bold"), fill=wall_lock_color)
        if two_halves_preview:
            split_px = (wx2 - shell_split_z_preview * s) if side_name == "left" else (wx1 + shell_split_z_preview * s)
            c.create_line(split_px, wy1, split_px, wy2, fill="#d35400", width=4, dash=(8, 4))
            c.create_text(split_px, wy1 - 3, text=f"PODZIAŁ Z={shell_split_z_preview:g}", anchor="s", font=("Segoe UI", 7, "bold"), fill="#b34700")
        if two_halves_preview:
            split_py = (wy1 + shell_split_z_preview * s) if side_name == "front" else (wy2 - shell_split_z_preview * s)
            c.create_line(wx1, split_py, wx2, split_py, fill="#d35400", width=4, dash=(8, 4))
            c.create_text(wx2 - 4, split_py - 4, text=f"PODZIAŁ Z={shell_split_z_preview:g} mm", anchor="se", font=("Segoe UI", 7, "bold"), fill="#b34700")
            lower_y = (wy1 + split_py) / 2 if side_name == "front" else (split_py + wy2) / 2
            upper_y = (split_py + wy2) / 2 if side_name == "front" else (wy1 + split_py) / 2
            c.create_text(wx1 + 5, lower_y, text="DOLNA POŁÓWKA", anchor="w", font=("Segoe UI", 7, "bold"), fill="#00659c")
            c.create_text(wx1 + 5, upper_y, text="GÓRNA POŁÓWKA", anchor="w", font=("Segoe UI", 7, "bold"), fill="#b34700")
        # FIX196: siatka tła dla rzutów ścian.
        if side_name in ["front", "back"]:
            app.draw_preview_grid_mm(
                c,
                lambda _x: ox + _x * s,
                lambda _z: wy1 + _z * s if side_name == "front" else wy2 - _z * s,
                -cw / 2,
                cw / 2,
                0,
                case_h,
                app.get_preview_grid_step(),
                app.get_preview_grid_minor_enabled()
            )
        else:
            app.draw_preview_grid_mm(
                c,
                lambda _z: wx2 - _z * s if side_name == "left" else wx1 + _z * s,
                lambda _y: oy - _y * s,
                0,
                case_h,
                -cl / 2,
                cl / 2,
                app.get_preview_grid_step(),
                app.get_preview_grid_minor_enabled()
            )
        c.create_text(x1 - 6, y0 + 4, text=axis_label, anchor="ne", font=("Segoe UI", 7), fill="#777777")

        def panel_dimensions_enabled():
            return dimension_layer_enabled(
                app,
                "panels",
                relevant_kinds=("panel", "hole", "text"),
            )

        def fmt_mm(value):
            try:
                text = f"{float(value):.1f}".rstrip("0").rstrip(".")
                return text if text else "0"
            except Exception:
                return str(value)

        def draw_panel_dimensions_on_wall(px1, py1, px2, py2, panel_w, panel_h, panel_x, panel_z, title, side):
            if not panel_dimensions_enabled():
                return
            try:
                selected = getattr(app, "preview_selected_element", None) or {}
                selected_data = selected.get("data", {}) if isinstance(selected, dict) else {}
                if selected.get("kind") != "panel" or str(selected_data.get("side", "")).lower() != str(side).lower():
                    return
            except Exception:
                return
            left, right = min(px1, px2), max(px1, px2)
            top, bottom = min(py1, py2), max(py1, py2)
            model_box = (left, top, right, bottom)
            color = "#1d4ed8"
            text_fill = "#0f172a"
            try:
                layout = DimensionLayout(x1, y1, margin=4, gap=4)
                layout.reserve(model_box, padding=3)

                width_box = layout.place_near(model_box, (82, 20), preferred=("bottom", "top"), offset=9)
                wx, wy = (width_box[0] + width_box[2]) / 2, (width_box[1] + width_box[3]) / 2
                _, _, actual_wbox = create_text_box(c, wx, wy, f"W {fmt_mm(panel_w)} mm", font=("Segoe UI", 7, "bold"), fill=text_fill, bg="#eff6ff", outline=color)
                create_dimension_line_with_gap(c, left, wy, right, wy, actual_wbox, fill=color, width=1)
                c.create_line(left, bottom + 3, left, wy, fill=color, width=1)
                c.create_line(right, bottom + 3, right, wy, fill=color, width=1)

                info = f"H {fmt_mm(panel_h)} mm\nX {fmt_mm(panel_x)}  Z {fmt_mm(panel_z)}"
                height_box = layout.place_near(model_box, (82, 34), preferred=("right", "left"), offset=9)
                hx, hy = (height_box[0] + height_box[2]) / 2, (height_box[1] + height_box[3]) / 2
                _, _, actual_hbox = create_text_box(c, hx, hy, info, font=("Segoe UI", 6, "bold"), fill=text_fill, bg="#eff6ff", outline=color)
                create_dimension_line_with_gap(c, hx, top, hx, bottom, actual_hbox, fill=color, width=1)
                c.create_line(right + 3, top, hx, top, fill=color, width=1)
                c.create_line(right + 3, bottom, hx, bottom, fill=color, width=1)

                title_box = layout.place_near(model_box, (96, 18), preferred=("top", "left", "right"), offset=5)
                create_text_box(c, (title_box[0] + title_box[2]) / 2, (title_box[1] + title_box[3]) / 2, title, font=("Segoe UI", 7, "bold"), fill=color, bg="#ffffff", outline="#bfdbfe")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX121:
        # Front jest rysowany poniżej środka. Żeby "najbliżej środka" oznaczało
        # dół obudowy, a nie górę, front ma odwrócony kierunek osi Z w podglądzie.
        if side_name == "front":
            # FIX238ZX: FRONT jest lustrzany względem BACK w rzucie rozwiniętym.
            c.create_line(wx1, wy1, wx2, wy1, fill="#999999")
            c.create_text(wx1 + 4, wy1 + 4, text="Z=0", anchor="nw", font=("Segoe UI", 6), fill="#777777")
            c.create_text(wx2 - 4, wy1 + 4, text="+X", anchor="ne", font=("Segoe UI", 6), fill="#777777")
        else:
            c.create_line(wx1, wy2, wx2, wy2, fill="#999999")
            c.create_text(wx1 + 4, wy2 - 4, text="Z=0", anchor="sw", font=("Segoe UI", 6), fill="#777777")
            c.create_text(wx2 - 4, wy2 - 4, text="+X", anchor="se", font=("Segoe UI", 6), fill="#777777")

        # Podgląd gniazda panelu front/back.
        if side_name == "front" and front_panel_enabled:
            px1 = ox + (front_panel_x - front_panel_w / 2 - panel_clearance) * s
            px2 = ox + (front_panel_x + front_panel_w / 2 + panel_clearance) * s
            if front_panel_mount == "wsuwany od góry":
                # FIX186B: obrys panelu zawsze pokazuje realny panel, nie całą prowadnicę.
                # FIX238ZX: FRONT w pełnym rzucie ściany jest lustrzany względem BACK.
                py1 = wy1 + (front_panel_z - front_panel_h / 2 - panel_clearance) * s
                py2 = wy1 + (front_panel_z + front_panel_h / 2 + panel_clearance) * s
                # FIX238N: rysuj prowadnice od podłogi body do górnego ograniczenia, tak jak SCAD.
                guide_py1 = wy1 + front_slide_floor_z * s
                guide_py2 = wy1 + front_slide_top_z * s
                label = "panel front / wsuwany"
            else:
                # FIX238ZX: FRONT w pełnym rzucie ściany jest lustrzany względem BACK.
                py1 = wy1 + (front_panel_z - front_panel_h / 2 - panel_clearance) * s
                py2 = wy1 + (front_panel_z + front_panel_h / 2 + panel_clearance) * s
                guide_py1 = None
                guide_py2 = None
                label = "panel front"
            selected_panel = is_preview_selected("panel", side="front")
            panel_outline = "#d00000" if selected_panel else "#7b2cbf"
            panel_decor_ids = []
            panel_rect_id = c.create_rectangle(px1, py1, px2, py2, outline=panel_outline, fill="#f4edff", width=3 if selected_panel else 2)
            panel_hitbox_data = {"side": "front", "locked": app.get_preview_panel_lock_enabled()}
            if not app.get_preview_panel_lock_enabled():
                panel_hitbox_data["drag_axes"] = [
                    {"field": "front_panel_x", "dx": 1.0 / s, "dy": 0.0},
                    {"field": "front_panel_z", "dx": 0.0, "dy": 1.0 / s},
                ]
            add_preview_hitbox(
                "panel",
                panel_hitbox_data,
                (px1, py1, px2, py2),
                "panel front",
                pad=5
            )
            c.create_text(px1 + 3, py1 + 3, text=label, anchor="nw", font=("Segoe UI", 6), fill=panel_outline)
            draw_panel_dimensions_on_wall(px1, py1, px2, py2, front_panel_w, front_panel_h, front_panel_x, front_panel_z, "FRONT panel", "front")
            # FIX271ZK: te same wypustki panelu FRONT są widoczne także w widoku AUTO.
            try:
                tab_count = int(round(float(params.get("panel_press_tab_count", 0) or 0)))
                if tab_count > 0 and front_panel_mount == "wpuszczany od przodu":
                    frame = max(float(params.get("panel_body_cut_margin", 1.2) or 1.2), float(params.get("panel_recess_frame_min", 1.6) or 1.6), 0.6)
                    tab_clear = max(float(params.get("panel_press_tab_clearance", 0.25) or 0.25), 0.0)
                    tab_w_eff = min(max(float(params.get("panel_press_tab_w", 2.4) or 2.4), 0.4), max(frame - 2 * tab_clear, 0.4))
                    tab_h_eff = min(max(float(params.get("panel_press_tab_h", 2.4) or 2.4), 0.4), max(frame - 2 * tab_clear, 0.4))
                    x_abs = max(front_panel_w / 2 - frame / 2, 0)
                    z_abs = max(front_panel_h / 2 - frame / 2, 0)
                    tab_positions = [(-x_abs, 0), (x_abs, 0)] if tab_count <= 2 else [(-x_abs, -z_abs), (x_abs, -z_abs), (-x_abs, z_abs), (x_abs, z_abs)]
                    for tx0, tz0 in tab_positions:
                        cx = ox + (front_panel_x + tx0) * s
                        cy = wy1 + (front_panel_z + tz0) * s
                        bbox = (cx - tab_w_eff * s / 2, cy - tab_h_eff * s / 2, cx + tab_w_eff * s / 2, cy + tab_h_eff * s / 2)
                        tab_id = c.create_rectangle(*bbox, outline="#0b6e4f", fill="#8ef0c8", width=2)
                        panel_decor_ids.append(tab_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if front_panel_mount == "wsuwany od góry":
                rail_left_px = max(front_slide_left_rail_w * s, 2)
                rail_right_px = max(front_slide_right_rail_w * s, 2)
                guide_py1 = locals().get("guide_py1", wy1)
                guide_py2 = locals().get("guide_py2", max(py1, py2))
                rail_y1 = min(guide_py1, guide_py2)
                rail_y2 = max(guide_py1, guide_py2)
                guide_px1 = ox + (front_slide_pocket_x - front_slide_pocket_w / 2) * s
                guide_px2 = ox + (front_slide_pocket_x + front_slide_pocket_w / 2) * s
                if front_slide_left_rail:
                    panel_decor_ids.append(c.create_rectangle(guide_px1 - rail_left_px, rail_y1, guide_px1, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))
                if front_slide_right_rail:
                    panel_decor_ids.append(c.create_rectangle(guide_px2, rail_y1, guide_px2 + rail_right_px, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))

                # FIX212: widoczny podgląd dolnej poprzeczki stop panelu front.
                if front_slide_bottom_stop:
                    stop_x1 = ox + (front_slide_stop_x - front_slide_stop_w / 2) * s
                    stop_x2 = ox + (front_slide_stop_x + front_slide_stop_w / 2) * s
                    stop_y1 = wy1 + (front_slide_floor_z + front_slide_stop_z_offset) * s
                    stop_y2 = stop_y1 + max(front_slide_stop_h * s, 2)
                    panel_decor_ids.append(c.create_rectangle(stop_x1, stop_y1, stop_x2, stop_y2, outline="#a04b00", fill="#fff1d6", width=2))
                    c.create_text(stop_x2 + 4, (stop_y1 + stop_y2) / 2, text="stop", anchor="w", font=("Segoe UI", 6, "bold"), fill="#a04b00")

                c.create_line((px1 + px2) / 2, rail_y1 - 8, (px1 + px2) / 2, rail_y1 + 16, fill="#7b2cbf", arrow="last", width=2)
                c.create_text(px2 + max(rail_left_px, rail_right_px) + 4, (py1 + py2) / 2, text="panel", anchor="w", font=("Segoe UI", 6), fill=panel_outline)
                for _decor_id in panel_decor_ids:
                    c.tag_lower(_decor_id, panel_rect_id)

        if side_name == "back" and back_panel_enabled:
            px1 = ox + (back_panel_x - back_panel_w / 2 - panel_clearance) * s
            px2 = ox + (back_panel_x + back_panel_w / 2 + panel_clearance) * s
            if back_panel_mount == "wsuwany od góry":
                # FIX186B: obrys panelu zawsze pokazuje realny panel, nie całą prowadnicę.
                py1 = wy2 - (back_panel_z + back_panel_h / 2 + panel_clearance) * s
                py2 = wy2 - (back_panel_z - back_panel_h / 2 - panel_clearance) * s
                # FIX238N: rysuj prowadnice od podłogi body do górnego ograniczenia, tak jak SCAD.
                guide_py1 = wy2 - back_slide_top_z * s
                guide_py2 = wy2 - back_slide_floor_z * s
                label = "panel back / wsuwany"
            else:
                py1 = wy2 - (back_panel_z + back_panel_h / 2 + panel_clearance) * s
                py2 = wy2 - (back_panel_z - back_panel_h / 2 - panel_clearance) * s
                guide_py1 = None
                guide_py2 = None
                label = "panel back"
            selected_panel = is_preview_selected("panel", side="back")
            panel_outline = "#d00000" if selected_panel else "#7b2cbf"
            panel_decor_ids = []
            panel_tab_ids = []
            panel_rect_id = c.create_rectangle(px1, py1, px2, py2, outline=panel_outline, fill="#f4edff", width=3 if selected_panel else 2)
            panel_hitbox_data = {"side": "back", "locked": app.get_preview_panel_lock_enabled()}
            if not app.get_preview_panel_lock_enabled():
                panel_hitbox_data["drag_axes"] = [
                    {"field": "back_panel_x", "dx": 1.0 / s, "dy": 0.0},
                    {"field": "back_panel_z", "dx": 0.0, "dy": -1.0 / s},
                ]
            add_preview_hitbox(
                "panel",
                panel_hitbox_data,
                (px1, py1, px2, py2),
                "panel back",
                pad=5
            )
            c.create_text(px1 + 3, py1 + 3, text=label, anchor="nw", font=("Segoe UI", 6), fill=panel_outline)
            draw_panel_dimensions_on_wall(px1, py1, px2, py2, back_panel_w, back_panel_h, back_panel_x, back_panel_z, "BACK panel", "back")
            # FIX271ZK: te same wypustki panelu BACK są widoczne także w widoku AUTO.
            try:
                tab_count = int(round(float(params.get("panel_press_tab_count", 0) or 0)))
                if tab_count > 0 and back_panel_mount == "wpuszczany od przodu":
                    frame = max(float(params.get("panel_body_cut_margin", 1.2) or 1.2), float(params.get("panel_recess_frame_min", 1.6) or 1.6), 0.6)
                    tab_clear = max(float(params.get("panel_press_tab_clearance", 0.25) or 0.25), 0.0)
                    tab_w_eff = min(max(float(params.get("panel_press_tab_w", 2.4) or 2.4), 0.4), max(frame - 2 * tab_clear, 0.4))
                    tab_h_eff = min(max(float(params.get("panel_press_tab_h", 2.4) or 2.4), 0.4), max(frame - 2 * tab_clear, 0.4))
                    x_abs = max(back_panel_w / 2 - frame / 2, 0)
                    z_abs = max(back_panel_h / 2 - frame / 2, 0)
                    tab_positions = [(-x_abs, 0), (x_abs, 0)] if tab_count <= 2 else [(-x_abs, -z_abs), (x_abs, -z_abs), (-x_abs, z_abs), (x_abs, z_abs)]
                    for tx0, tz0 in tab_positions:
                        cx = ox + (back_panel_x + tx0) * s
                        cy = wy2 - (back_panel_z + tz0) * s
                        bbox = (cx - tab_w_eff * s / 2, cy - tab_h_eff * s / 2, cx + tab_w_eff * s / 2, cy + tab_h_eff * s / 2)
                        tab_id = c.create_rectangle(*bbox, outline="#0b6e4f", fill="#8ef0c8", width=2)
                        panel_tab_ids.append(tab_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if back_panel_mount == "wsuwany od góry":
                rail_left_px = max(back_slide_left_rail_w * s, 2)
                rail_right_px = max(back_slide_right_rail_w * s, 2)
                guide_py1 = locals().get("guide_py1", wy1)
                guide_py2 = locals().get("guide_py2", max(py1, py2))
                rail_y1 = min(guide_py1, guide_py2)
                rail_y2 = max(guide_py1, guide_py2)
                guide_px1 = ox + (back_slide_pocket_x - back_slide_pocket_w / 2) * s
                guide_px2 = ox + (back_slide_pocket_x + back_slide_pocket_w / 2) * s
                if back_slide_left_rail:
                    panel_decor_ids.append(c.create_rectangle(guide_px1 - rail_left_px, rail_y1, guide_px1, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))
                if back_slide_right_rail:
                    panel_decor_ids.append(c.create_rectangle(guide_px2, rail_y1, guide_px2 + rail_right_px, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))

                # FIX212: widoczny podgląd dolnej poprzeczki stop panelu back.
                if back_slide_bottom_stop:
                    stop_x1 = ox + (back_slide_stop_x - back_slide_stop_w / 2) * s
                    stop_x2 = ox + (back_slide_stop_x + back_slide_stop_w / 2) * s
                    stop_y2 = wy2 - (back_slide_floor_z + back_slide_stop_z_offset) * s
                    stop_y1 = stop_y2 - max(back_slide_stop_h * s, 2)
                    panel_decor_ids.append(c.create_rectangle(stop_x1, stop_y1, stop_x2, stop_y2, outline="#a04b00", fill="#fff1d6", width=2))
                    c.create_text(stop_x2 + 4, (stop_y1 + stop_y2) / 2, text="stop", anchor="w", font=("Segoe UI", 6, "bold"), fill="#a04b00")

                c.create_line((px1 + px2) / 2, rail_y1 - 8, (px1 + px2) / 2, rail_y1 + 16, fill="#7b2cbf", arrow="last", width=2)
                c.create_text(px2 + max(rail_left_px, rail_right_px) + 4, (py1 + py2) / 2, text="panel", anchor="w", font=("Segoe UI", 6), fill=panel_outline)
            for _decor_id in panel_decor_ids:
                c.tag_lower(_decor_id, panel_rect_id)
            for _tab_id in panel_tab_ids:
                c.tag_raise(_tab_id, panel_rect_id)

        # FIX168:
        # Podgląd kopii elementów front/back na panelu.
        # Generator po FIX167 robi kopię wgłębień/wypukłości/otworów na panelu,
        # ale podgląd ściany pokazywał tylko element na body.
        try:
            copy_enabled = (
                (side_name == "front" and front_panel_enabled and bool(params.get("front_panel_copy_holes", True)))
                or
                (side_name == "back" and back_panel_enabled and bool(params.get("back_panel_copy_holes", True)))
            )
            if copy_enabled:
                if side_name == "front":
                    p_x = front_panel_x
                    p_z = front_panel_z
                    p_w = front_panel_w
                    p_h = front_panel_h
                else:
                    p_x = back_panel_x
                    p_z = back_panel_z
                    p_w = back_panel_w
                    p_h = back_panel_h

                p_margin = max(panel_clearance, 0.0) + 0.05
                for copy_idx, copy_hole in enumerate(preview_holes):
                    if bool(copy_hole.get("_ui_hidden", False)):
                        continue
                    try:
                        if not copy_hole.get("enabled", True):
                            continue
                        if str(copy_hole.get("wall", "")).lower() != side_name:
                            continue

                        cx = float(copy_hole.get("x", 0))
                        cz = float(copy_hole.get("z", 0))
                        cw_h = float(copy_hole.get("w", 10))
                        ch_h = float(copy_hole.get("h", 5))
                        ctype = copy_hole.get("type", "rect")
                        crad = float(copy_hole.get("radius", 0))
                        if ctype == "circle":
                            ch_h = cw_h

                        # Taka sama kontrola przynależności do panelu jak w generatorze:
                        hx1 = cx - cw_h / 2
                        hx2 = cx + cw_h / 2
                        hz1 = cz - ch_h / 2
                        hz2 = cz + ch_h / 2
                        px1_mm = p_x - p_w / 2 - p_margin
                        px2_mm = p_x + p_w / 2 + p_margin
                        pz1_mm = p_z - p_h / 2 - p_margin
                        pz2_mm = p_z + p_h / 2 + p_margin
                        if not (hx2 >= px1_mm and hx1 <= px2_mm and hz2 >= pz1_mm and hz1 <= pz2_mm):
                            continue

                        src = copy_hole.get("_source_index", copy_idx)
                        selected_copy = (
                            (selected_hole_index is not None and src == selected_hole_index and src is not None)
                            or app.is_hole_index_in_group(src, selected_hole_group_id)
                        )
                        fmode = normalize_feature_mode(copy_hole.get("feature_mode", copy_hole.get("mode", "cut")))
                        fstyle = preview_feature_style(fmode, selected=selected_copy)

                        # Mapping ściany X/Z -> piksele.
                        px_canvas = ox + cx * s
                        if side_name == "front":
                            # FIX238ZX: kopie elementów na panelu FRONT używają lustrzanej osi Z.
                            py_canvas = wy1 + cz * s
                        else:
                            py_canvas = wy2 - cz * s

                        # W widoku ściany wymiar Z ma taką samą skalę jak X.
                        bbox = (
                            px_canvas - max(cw_h * s, 3) / 2,
                            py_canvas - max(ch_h * s, 3) / 2,
                            px_canvas + max(cw_h * s, 3) / 2,
                            py_canvas + max(ch_h * s, 3) / 2,
                        )
                        draw_lid_hole_in_top_view(
                            px_canvas,
                            py_canvas,
                            max(cw_h * s, 3),
                            max(ch_h * s, 3),
                            ctype,
                            crad * s,
                            fstyle["outline"],
                            width=fstyle["width"],
                            dash=fstyle["dash"],
                            fill=fstyle["fill"]
                        )
                        draw_feature_tag(px_canvas, py_canvas, fstyle, selected=selected_copy)
                        if selected_copy:
                            draw_selected_overlay(bbox)
                        if src is not None:
                            add_preview_hitbox(
                                "hole",
                                {
                                    "index": src,
                                    "drag_axes": [
                                        {"field": "x", "dx": 1.0 / s, "dy": 0.0},
                                        {"field": "z", "dx": 0.0, "dy": (1.0 / s if side_name == "front" else -1.0 / s)},
                                    ],
                                },
                                bbox,
                                f"kopia na panelu {side_name}: {copy_hole.get('name', 'otwor')}",
                                pad=4
                            )
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    else:
        axis_label = "Z / Y"
        view_w = max(x1 - x0 - 2 * pad_x, 20)
        view_h = max(y1 - y0 - pad_top - pad_bottom, 20)

        # FIX112:
        # Widoki lewej/prawej ściany też mają tę samą skalę co body top.
        # Wysokość boku (oś Y) zgadza się więc z długością obudowy w rzucie z góry,
        # a szerokość odpowiada rzeczywistej wysokości obudowy.
        s = scale
        wall_px_w = case_h * s
        wall_px_h = cl * s

        ox = (x0 + x1) / 2
        oy = y0 + pad_top + view_h / 2

        wx1 = ox - wall_px_w / 2
        wy1 = oy - wall_px_h / 2
        wx2 = ox + wall_px_w / 2
        wy2 = oy + wall_px_h / 2

        c.create_rectangle(wx1, wy1, wx2, wy2, outline=(wall_lock_color if wall_locked else "#444444"), fill=wall_fill, width=(4 if wall_locked else 2))
        if wall_locked:
            c.create_text(wx2 - 5, wy1 + 5, text="LOCK", anchor="ne", font=("Segoe UI", 7, "bold"), fill=wall_lock_color)
        # FIX196: siatka tła dla rzutów ścian.
        if side_name in ["front", "back"]:
            app.draw_preview_grid_mm(
                c,
                lambda _x: ox + _x * s,
                lambda _z: wy1 + _z * s if side_name == "front" else wy2 - _z * s,
                -cw / 2,
                cw / 2,
                0,
                case_h,
                app.get_preview_grid_step(),
                app.get_preview_grid_minor_enabled()
            )
        else:
            app.draw_preview_grid_mm(
                c,
                lambda _z: wx2 - _z * s if side_name == "left" else wx1 + _z * s,
                lambda _y: oy - _y * s,
                0,
                case_h,
                -cl / 2,
                cl / 2,
                app.get_preview_grid_step(),
                app.get_preview_grid_minor_enabled()
            )
        c.create_text(x1 - 6, y0 + 4, text=axis_label, anchor="ne", font=("Segoe UI", 7), fill="#777777")

        # Po obrocie Z=0 jest przy krawędzi bliżej widoku z góry:
        # dla lewej strony po prawej, dla prawej strony po lewej.
        if side_name == "left":
            z0_x = wx2
            c.create_line(z0_x, wy1, z0_x, wy2, fill="#999999")
            c.create_text(z0_x - 4, wy2 - 4, text="Z=0", anchor="se", font=("Segoe UI", 6), fill="#777777")
            c.create_text(wx1 + 4, wy1 + 4, text="+Z", anchor="nw", font=("Segoe UI", 6), fill="#777777")
        else:
            z0_x = wx1
            c.create_line(z0_x, wy1, z0_x, wy2, fill="#999999")
            c.create_text(z0_x + 4, wy2 - 4, text="Z=0", anchor="sw", font=("Segoe UI", 6), fill="#777777")
            c.create_text(wx2 - 4, wy1 + 4, text="+Z", anchor="ne", font=("Segoe UI", 6), fill="#777777")

        c.create_text(wx2 - 4, wy1 + 4, text="+Y", anchor="ne", font=("Segoe UI", 6), fill="#777777")

    # A43: ciągłe łączenie blach. Na FRONT/BACK jest poziomą linią Z,
    # na obróconych LEFT/RIGHT tę samą wysokość pokazujemy jako pionową linię.
    seam_cfg = next((h for h in getattr(app, "holes", []) if isinstance(h, dict) and h.get("panel_seam_config") and h.get("enabled", True) is not False), None)
    if seam_cfg is not None:
        try:
            levels = seam_cfg.get("panel_seam_levels") or [float(seam_cfg.get("panel_seam_center_z", case_h/2))]
            sh = max(float(seam_cfg.get("panel_seam_height", 0.9)), 0.2)
            mode = str(seam_cfg.get("panel_seam_mode", "recess") or "recess").lower()
            fill = "#a8c5d8" if mode == "raised" else "#d9b36c"
            outline = "#2f6f91" if mode == "raised" else "#a66a00"
            for zc in levels:
                zc=float(zc)
                if side_name == "front":
                    py=wy1+zc*s; c.create_rectangle(wx1,py-sh*s/2,wx2,py+sh*s/2,outline=outline,fill=fill,width=1)
                elif side_name == "back":
                    py=wy2-zc*s; c.create_rectangle(wx1,py-sh*s/2,wx2,py+sh*s/2,outline=outline,fill=fill,width=1)
                elif side_name == "left":
                    px=wx2-zc*s; c.create_rectangle(px-sh*s/2,wy1,px+sh*s/2,wy2,outline=outline,fill=fill,width=1)
                elif side_name == "right":
                    px=wx1+zc*s; c.create_rectangle(px-sh*s/2,wy1,px+sh*s/2,wy2,outline=outline,fill=fill,width=1)
            c.create_text(wx1+4,wy2-4,text=f"A43 {str(seam_cfg.get('panel_seam_style','SEAM'))}",anchor="sw",font=("Segoe UI",6,"bold"),fill=outline)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # A41B: zbiorczy podgląd tapety bez etykiety na każdym członie.
    wallpaper_preview_groups = {}

    for hole_index, hole in enumerate(preview_holes):
        if bool(hole.get("_ui_hidden", False)):
            continue
        if not hole.get("enabled", True):
            continue

        # FIX171A:
        # Elementy z wybraną ścianą "panel_front" / "panel_back" muszą być
        # widoczne także na właściwym widoku ściany front/back. Wcześniej były
        # rysowane tylko jako mały znacznik w środkowym rzucie body top.
        hole_wall = str(hole.get("wall", "front")).strip().lower()
        effective_side_name = side_name
        is_direct_panel_hole = False
        if hole_wall == "panel_front" and side_name == "front":
            is_direct_panel_hole = True
            effective_side_name = "front"
        elif hole_wall == "panel_back" and side_name == "back":
            is_direct_panel_hole = True
            effective_side_name = "back"
        elif hole_wall != side_name:
            continue

        source_index = hole.get("_source_index", hole_index)
        direct_selected = (selected_hole_index is not None and source_index == selected_hole_index and source_index is not None)
        is_selected = (
            direct_selected
            or app.is_hole_index_in_group(source_index, selected_hole_group_id)
        )

        hole_type = hole.get("type", "rect")
        hw = float(hole.get("w", 10))
        hh = float(hole.get("h", 5))
        hz = float(app.clamp_hole_position(hole).get("z", hole.get("z", 0)))
        radius_mm = float(hole.get("radius", 0))
        hole_rotate = float(hole.get("rotate", hole.get("rotation", 0.0)) or 0.0)

        if hole_type == "circle":
            hh = hw

        if effective_side_name in ["front", "back"]:
            # Normalnie: poziomo X, pionowo Z.
            local_x = float(hole.get("x", 0))
            px = ox + local_x * s
            if effective_side_name == "front":
                # FIX238ZX: FRONT w rozwiniętym rzucie jest odbiciem BACK.
                py = wy1 + hz * s
            else:
                py = wy2 - hz * s
            pw = hw * s
            ph = hh * s
        else:
            # Obrócone o 90°:
            # pionowo Y, poziomo Z.
            local_y = float(hole.get("y", 0))

            if side_name == "left":
                # Z rośnie w lewo, Z=0 przy prawej krawędzi ścianki.
                px = wx2 - hz * s
            else:
                # Z rośnie w prawo, Z=0 przy lewej krawędzi ścianki.
                px = wx1 + hz * s

            # Y dodatnie do góry, zgodnie z głównym widokiem.
            py = oy - local_y * s

            # Po obrocie szerokość otworu w osi Y staje się wysokością na rysunku,
            # a wysokość otworu w osi Z staje się szerokością na rysunku.
            pw = hh * s
            ph = hw * s

        radius_px = radius_mm * s
        feature_mode = normalize_feature_mode(hole.get("feature_mode", hole.get("mode", "cut")))
        feature_style = preview_feature_style(feature_mode, selected=is_selected)

        if effective_side_name == "front":
            hole_screen_rotate = hole_rotate
        elif effective_side_name == "back":
            hole_screen_rotate = -hole_rotate
        elif effective_side_name == "left":
            hole_screen_rotate = -hole_rotate
        else:
            hole_screen_rotate = hole_rotate
        _draw_side_hole_shape_px(c, px, py, pw, ph, hole_type, radius_px, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"], rotate_deg=hole_screen_rotate)
        compact_wallpaper = bool(hole.get("wallpaper_generated") and hole.get("wallpaper_compact_preview", True))
        show_member_detail = (not compact_wallpaper) or direct_selected
        if show_member_detail:
            draw_feature_tag(px, py, feature_style, selected=is_selected)
        import math
        a = math.radians(hole_screen_rotate)
        bbox_pw = abs(math.cos(a)) * max(pw, 6) + abs(math.sin(a)) * max(ph, 6)
        bbox_ph = abs(math.sin(a)) * max(pw, 6) + abs(math.cos(a)) * max(ph, 6)
        bbox = (px - bbox_pw / 2, py - bbox_ph / 2, px + bbox_pw / 2, py + bbox_ph / 2)
        if compact_wallpaper:
            key = str(hole.get("wallpaper_instance_id") or hole.get("group_id") or "wallpaper")
            info = wallpaper_preview_groups.setdefault(key, {
                "pattern": str(hole.get("wallpaper_pattern") or "Tapeta"),
                "count": 0, "bbox": [bbox[0], bbox[1], bbox[2], bbox[3]],
            })
            info["count"] += 1
            info["bbox"][0] = min(info["bbox"][0], bbox[0]); info["bbox"][1] = min(info["bbox"][1], bbox[1])
            info["bbox"][2] = max(info["bbox"][2], bbox[2]); info["bbox"][3] = max(info["bbox"][3], bbox[3])
        if (not compact_wallpaper and is_selected) or direct_selected:
            draw_selected_overlay(bbox)
        if source_index is not None:
            if effective_side_name in ["front", "back"]:
                # FIX239A: w widoku Auto FRONT ma lustrzaną oś Z (py = wy1 + z*s).
                # Drag otworu przypisanego do panel_front musi więc mieć ten sam
                # kierunek pionowy co drag samego panelu front: mysz w dół -> Z rośnie.
                z_dy = (1.0 / s if effective_side_name == "front" else -1.0 / s)
                drag_axes = [
                    {"field": "x", "dx": 1.0 / s, "dy": 0.0},
                    {"field": "z", "dx": 0.0, "dy": z_dy},
                ]
            elif effective_side_name == "left":
                drag_axes = [
                    {"field": "y", "dx": 0.0, "dy": -1.0 / s},
                    {"field": "z", "dx": -1.0 / s, "dy": 0.0},
                ]
            else:
                drag_axes = [
                    {"field": "y", "dx": 0.0, "dy": -1.0 / s},
                    {"field": "z", "dx": 1.0 / s, "dy": 0.0},
                ]

            hitbox_data = {"index": source_index, "drag_axes": drag_axes}
            if bool(hole.get("corner_wrap_virtual", False)):
                # W1745C2: fragment na drugiej ścianie jest nadal tym samym
                # logicznym otworem. Przelicz jego oś styczną na oś ściany
                # źródłowej, aby po pełnym przejściu przez róg można go dalej
                # złapać i przesuwać bez "powrotu" do mikroskopijnego źródła.
                source_axis = str(hole.get("corner_wrap_source_axis", "") or "")
                target_axis = str(hole.get("corner_wrap_target_axis", "") or "")
                try:
                    source_sign = float(hole.get("corner_wrap_source_sign", 1.0) or 1.0)
                    target_sign = float(hole.get("corner_wrap_target_sign", 1.0) or 1.0)
                    factor = -(source_sign / target_sign)
                except Exception:
                    factor = 1.0
                mapped_axes = []
                for spec in drag_axes:
                    spec2 = dict(spec)
                    if str(spec2.get("field", "") or "") == target_axis and source_axis in ("x", "y"):
                        spec2["field"] = source_axis
                        spec2["dx"] = float(spec2.get("dx", 0.0) or 0.0) * factor
                        spec2["dy"] = float(spec2.get("dy", 0.0) or 0.0) * factor
                    mapped_axes.append(spec2)
                hitbox_data["drag_axes"] = mapped_axes
                hitbox_data["corner_wrap_virtual_target"] = True
            add_preview_hitbox(
                "hole",
                hitbox_data,
                bbox,
                f"{feature_style['label']} {source_index + 1} / {hole_wall if is_direct_panel_hole else side_name}",
                pad=5
            )

    # A41B: pojedynczy obrys/napis dla całej tapety na danej ścianie.
    for row, info in enumerate(wallpaper_preview_groups.values()):
        try:
            x1, y1, x2, y2 = info["bbox"]
            c.create_rectangle(x1, y1, x2, y2, outline="#4d6f87", width=1, dash=(5, 3))
            c.create_text(
                x1 + 3, y1 + 3 + row * 9,
                text=f"{info['pattern']} ({info['count']} elem.)",
                anchor="nw", font=("Segoe UI", 6, "bold"), fill="#34566d",
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Teksty na ścianach front/back/left/right.
    for text_index, item in enumerate(getattr(app, "text_items", [])):
        if not item.get("enabled", True):
            continue
        item_wall = app.normalize_text_wall_name(item.get("wall", ""))
        is_inside_text = item_wall == f"{side_name}_inside"
        if item_wall != side_name and not is_inside_text and item_wall != f"panel_{side_name}":
            continue

        content = str(item.get("text", "")).strip()
        if not content:
            continue

        size_mm = max(float(item.get("size", 6)), 1)
        rotate = float(item.get("rotate", 0))
        align = str(item.get("align", "center"))
        is_selected = (
            (selected_text_index is not None and text_index == selected_text_index)
            or app.is_preview_element_in_multi_selection("text", index=text_index)
        )
        color = preview_text_color(item.get("mode", "raised"), is_selected)
        size_px = max(size_mm * s, 8)

        if side_name in ["front", "back"]:
            local_x = float(item.get("x", 0))
            hz = float(item.get("z", 0))
            px = ox + local_x * s
            if side_name == "front":
                # FIX238ZX: FRONT w rozwiniętym rzucie jest odbiciem BACK.
                py = wy1 + hz * s
                z_dy = 1.0 / s
            else:
                py = wy2 - hz * s
                z_dy = -1.0 / s
            drag_axes = [
                {"field": "x", "dx": 1.0 / s, "dy": 0.0},
                {"field": "z", "dx": 0.0, "dy": z_dy},
            ]
        elif side_name == "left":
            local_y = float(item.get("y", 0))
            hz = float(item.get("z", 0))
            px = wx2 - hz * s
            py = oy - local_y * s
            drag_axes = [
                {"field": "y", "dx": 0.0, "dy": -1.0 / s},
                {"field": "z", "dx": -1.0 / s, "dy": 0.0},
            ]
        else:
            local_y = float(item.get("y", 0))
            hz = float(item.get("z", 0))
            px = wx1 + hz * s
            py = oy - local_y * s
            drag_axes = [
                {"field": "y", "dx": 0.0, "dy": -1.0 / s},
                {"field": "z", "dx": 1.0 / s, "dy": 0.0},
            ]

        preview_text_angle = -rotate
        preview_box_rotate = rotate
        if side_name == "left":
            preview_text_angle = 90 - rotate
            preview_box_rotate = rotate - 90
        elif side_name == "right":
            preview_text_angle = -90 - rotate
            preview_box_rotate = rotate + 90

        box_points = estimate_preview_text_box(px, py, content, size_px, align)
        rot_points = rotate_preview_points(box_points, px, py, preview_box_rotate)
        bbox = preview_points_bbox(rot_points)
        c.create_polygon(
            flatten_preview_points(rot_points),
            outline=color,
            fill="",
            dash=(3, 2),
            width=2 if is_selected else 1
        )
        c.create_text(
            px,
            py,
            text=content,
            fill=color,
            font=("Segoe UI", max(int(size_px), 8), "bold" if is_selected else "normal"),
            angle=preview_text_angle,
            anchor={"left": "w", "right": "e"}.get(align.lower(), "center")
        )
        if is_inside_text:
            c.create_text(bbox[2] + 3, bbox[1] - 2, text="IN", anchor="sw", font=("Segoe UI", 6, "bold"), fill="#7b2cbf")
        add_preview_hitbox(
            "text",
            {"index": text_index, "drag_axes": drag_axes},
            bbox,
            f"tekst {text_index + 1} / {item_wall}",
            pad=6
        )
