"""Renderer pełnych pojedynczych rzutów podglądu CaseLab 3D."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
expand_corner_wrap_preview_holes = _domain_symbol("caselab_core.compound_preset_tools", "expand_corner_wrap_preview_holes")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
cantilever_safe_runs = _domain_symbol("caselab_geometry.cantilever_snap_planner", "safe_runs")
cantilever_y_limits = _domain_symbol("caselab_geometry.cantilever_snap_planner", "y_limits")
cantilever_snap_geometry = _domain_symbol("caselab_geometry.cantilever_snap_planner", "snap_geometry")

from .dimension_options import dimension_layer_enabled
from .dimension_layout import DimensionLayout, create_text_box, create_dimension_line_with_gap
from .reference_layers import bool_value, lipo_hatch_reference_state, lipo_reference_state, pcb_reference_state

def draw_single_projection(app, context, view_name):
    """Pełny pojedynczy rzut jako powiększona kopia rysunku poglądowego."""
    self = app
    add_preview_hitbox = context['add_preview_hitbox']
    apply_preview_layer_style = context['apply_preview_layer_style']
    back_panel_enabled = context['back_panel_enabled']
    back_panel_h = context['back_panel_h']
    back_panel_mount = context['back_panel_mount']
    back_panel_w = context['back_panel_w']
    back_panel_x = context['back_panel_x']
    back_panel_z = context['back_panel_z']
    back_slide_bottom_stop = context['back_slide_bottom_stop']
    back_slide_left_rail = context['back_slide_left_rail']
    back_slide_left_rail_d = context['back_slide_left_rail_d']
    back_slide_left_rail_w = context['back_slide_left_rail_w']
    back_slide_pocket_h = context['back_slide_pocket_h']
    back_slide_pocket_w = context['back_slide_pocket_w']
    back_slide_pocket_x = context['back_slide_pocket_x']
    back_slide_pocket_z = context['back_slide_pocket_z']
    back_slide_right_rail = context['back_slide_right_rail']
    back_slide_right_rail_d = context['back_slide_right_rail_d']
    back_slide_right_rail_w = context['back_slide_right_rail_w']
    back_slide_stop_h = context['back_slide_stop_h']
    back_slide_stop_w = context['back_slide_stop_w']
    back_slide_stop_x = context['back_slide_stop_x']
    back_slide_stop_z_offset = context['back_slide_stop_z_offset']
    body_posts = context['body_posts']
    bottom_th = context['bottom_th']
    c = context['c']
    canvas_h = context['canvas_h']
    canvas_w = context['canvas_w']
    case_h = context['case_h']
    cl = context['cl']
    corner_r = context['corner_r']
    corner_style = context['corner_style']
    cw = context['cw']
    draw_feature_tag = context['draw_feature_tag']
    draw_full_wall_legend = context['draw_full_wall_legend']
    draw_preview_layer_badge = context['draw_preview_layer_badge']
    draw_selected_overlay = context['draw_selected_overlay']
    drawing_bottom = context['drawing_bottom']
    drawing_left = context['drawing_left']
    drawing_right = context['drawing_right']
    drawing_top = context['drawing_top']
    estimate_preview_text_box = context['estimate_preview_text_box']
    flatten_preview_points = context['flatten_preview_points']
    front_panel_enabled = context['front_panel_enabled']
    front_panel_h = context['front_panel_h']
    front_panel_mount = context['front_panel_mount']
    front_panel_w = context['front_panel_w']
    front_panel_x = context['front_panel_x']
    front_panel_z = context['front_panel_z']
    front_slide_bottom_stop = context['front_slide_bottom_stop']
    front_slide_left_rail = context['front_slide_left_rail']
    front_slide_left_rail_d = context['front_slide_left_rail_d']
    front_slide_left_rail_w = context['front_slide_left_rail_w']
    front_slide_pocket_h = context['front_slide_pocket_h']
    front_slide_pocket_w = context['front_slide_pocket_w']
    front_slide_pocket_x = context['front_slide_pocket_x']
    front_slide_pocket_z = context['front_slide_pocket_z']
    front_slide_right_rail = context['front_slide_right_rail']
    front_slide_right_rail_d = context['front_slide_right_rail_d']
    front_slide_right_rail_w = context['front_slide_right_rail_w']
    front_slide_stop_h = context['front_slide_stop_h']
    front_slide_stop_w = context['front_slide_stop_w']
    front_slide_stop_x = context['front_slide_stop_x']
    front_slide_stop_z_offset = context['front_slide_stop_z_offset']
    is_preview_selected = context['is_preview_selected']
    legend_h = context['legend_h']
    lid_inside_preview = context['lid_inside_preview']
    max_wall = context['max_wall']
    normalize_feature_mode = context['normalize_feature_mode']
    panel_clearance = context['panel_clearance']
    panel_rail_w = context['panel_rail_w']
    params = context['params']
    post_d = context['post_d']
    post_offset = context['post_offset']
    preview_feature_style = context['preview_feature_style']
    preview_layer_kind = context['preview_layer_kind']
    preview_layer_text_color = context['preview_layer_text_color']
    preview_points_bbox = context['preview_points_bbox']
    preview_text_color = context['preview_text_color']
    rotate_preview_points = context['rotate_preview_points']
    show_body_preview = context['show_body_preview']
    wall_back = context['wall_back']
    wall_front = context['wall_front']
    wall_left = context['wall_left']
    wall_right = context['wall_right']
    panel_left = drawing_left + 8
    panel_top = drawing_top + 8
    panel_right = drawing_right - 8
    panel_bottom = drawing_bottom - 8
    panel_w = max(panel_right - panel_left, 60)
    panel_h = max(panel_bottom - panel_top, 60)
    pan_dx, pan_dy = self.get_main_preview_pan()
    zoom_factor = self.get_main_preview_zoom_factor()
    selected_hole_index = self.get_selected_hole_index()
    selected_hole_group_id = self.get_hole_group_id_for_index(selected_hole_index)
    # FIX185A: w programie nie ma metody get_selected_text_index().
    # Pobieramy aktywny tekst tak samo jak reszta aplikacji: z editing_text_index
    # albo z aktualnego zaznaczenia preview.
    selected_text_index = None
    try:
        selected_text_index = self.editing_text_index
    except Exception:
        selected_text_index = None
    try:
        if isinstance(getattr(self, "preview_selected_element", None), dict):
            if self.preview_selected_element.get("kind") == "text":
                data = self.preview_selected_element.get("data", {}) or {}
                selected_text_index = data.get("index", selected_text_index)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if selected_text_index is not None:
            selected_text_index = int(selected_text_index)
            if selected_text_index < 0 or selected_text_index >= len(getattr(self, "text_items", [])):
                selected_text_index = None
    except Exception:
        selected_text_index = None

    def draw_side_orientation_markers(side_name, box_x1, box_y1, box_x2, box_y2):
        """Dodaj czytelne znaczniki orientacji dla rzutów FRONT/BACK/LEFT/RIGHT.

        Użytkownik ma od razu widzieć, która krawędź odpowiada pokrywce LID
        (górze obudowy), a która dnu BOTTOM. Dla FRONT/BACK jest to opis pionowy,
        a dla LEFT/RIGHT opis poziomy, bo w tych rzutach oś Z jest rysowana w poziomie.
        """
        tag_fill = "#1d4ed8"
        guide_fill = "#64748b"
        lid_fill = "#0f766e"
        bottom_fill = "#b45309"
        if side_name in {"front", "back"}:
            # Rzut FRONT ma technicznie odwróconą oś Z: Z=0 jest u góry,
            # dlatego górna krawędź rysunku odpowiada BOTTOM, a dolna LID.
            # BACK używa klasycznej orientacji: LID u góry, BOTTOM na dole.
            top_role = "bottom" if side_name == "front" else "lid"
            bottom_role = "lid" if side_name == "front" else "bottom"

            def role_label(role):
                return "↑ GÓRA / LID" if role == "lid" else "↓ DÓŁ / BOTTOM"

            def role_color(role):
                return lid_fill if role == "lid" else bottom_fill

            top_y = box_y1
            bottom_y = box_y2
            label_x = max(18, box_x1 - 66)
            for edge_y, role, anchor, text_y in [
                (top_y, top_role, "e", top_y),
                (bottom_y, bottom_role, "e", bottom_y),
            ]:
                c.create_line(label_x + 6, edge_y, box_x1 - 4, edge_y, fill=guide_fill, width=1, arrow="last")
                c.create_text(label_x, text_y, text=role_label(role), anchor=anchor, font=("Segoe UI", 8, "bold"), fill=role_color(role))
        else:
            left_role = "lid" if side_name == "left" else "bottom"
            right_role = "bottom" if side_name == "left" else "lid"

            def role_label(role):
                return "GÓRA / LID" if role == "lid" else "DÓŁ / BOTTOM"

            def role_color(role):
                return lid_fill if role == "lid" else bottom_fill

            label_y = max(18, box_y1 - 16)
            for edge_x, role, align, arrow_dir in [
                (box_x1, left_role, "n", "first"),
                (box_x2, right_role, "n", "last"),
            ]:
                c.create_line(edge_x, label_y + 10, edge_x, box_y1 - 3, fill=guide_fill, width=1, arrow="last")
                c.create_text(edge_x, label_y, text=role_label(role), anchor=align, font=("Segoe UI", 8, "bold"), fill=role_color(role))

    def draw_panel_orientation_markers(box_x1, box_y1, box_x2, box_y2):
        """Orientacja samodzielnego rzutu PANEL FRONT/BACK.

        Rzut panelu używa klasycznej osi Z: większe Z jest wyżej na ekranie,
        więc LID znajduje się przy górnej krawędzi, a BOTTOM przy dolnej.
        Widok INSIDE zmienia tylko lustro X i nie odwraca góry z dołem.
        """
        guide_fill = "#64748b"
        label_x = max(18, box_x1 - 66)
        markers = (
            (box_y1, "↑ GÓRA / LID", "#0f766e"),
            (box_y2, "↓ DÓŁ / BOTTOM", "#b45309"),
        )
        for edge_y, label, color in markers:
            c.create_line(label_x + 6, edge_y, box_x1 - 4, edge_y, fill=guide_fill, width=1, arrow="last")
            c.create_text(label_x, edge_y, text=label, anchor="e", font=("Segoe UI", 8, "bold"), fill=color)

    def draw_px_hole_shape(px, py, pw, ph, hole_type, radius_px, outline, width=2, dash=None, fill="", rotate_deg=0.0):
        """Rysuje kształt w pikselach; W1745K obsługuje obrót elementów presetów."""
        x1 = px - pw / 2
        y1 = py - ph / 2
        x2 = px + pw / 2
        y2 = py + ph / 2
        hole_type = str(hole_type or "rect").strip().lower()
        angle = float(rotate_deg or 0.0)

        # Nowe motywy używają obróconych rounded/slot. Rysujemy polygon,
        # aby 2D, Mini3D i dokładny SCAD miały tę samą orientację.
        if abs(angle) > 1e-9 and hole_type in {"rounded", "slot"}:
            rr = min(pw, ph) / 2 if hole_type == "slot" else max(0, min(radius_px, min(pw, ph) / 2))
            rr = max(0.0, rr)
            pts = [
                (x1 + rr, y1), (x2 - rr, y1),
                (x2, y1 + rr), (x2, y2 - rr),
                (x2 - rr, y2), (x1 + rr, y2),
                (x1, y2 - rr), (x1, y1 + rr),
            ]
            rotated = rotate_preview_points(pts, px, py, angle)
            c.create_polygon(
                flatten_preview_points(rotated), outline=outline, fill=fill or "",
                width=width, smooth=bool(rr > 1), dash=dash,
            )
            return preview_points_bbox(rotated)

        if hole_type == "circle":
            d = min(pw, ph)
            c.create_oval(px - d / 2, py - d / 2, px + d / 2, py + d / 2, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "oval":
            c.create_oval(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type in ["rounded", "slot"]:
            rr = min(pw, ph) / 2 if hole_type == "slot" else max(0, min(radius_px, min(pw, ph) / 2))
            if rr <= 1:
                c.create_rectangle(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)
            else:
                pts = [x1 + rr, y1, x2 - rr, y1, x2, y1 + rr, x2, y2 - rr, x2 - rr, y2, x1 + rr, y2, x1, y2 - rr, x1, y1 + rr]
                c.create_polygon(pts, outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
        elif hole_type == "hexagon":
            pts = [px, y1, x2, py-ph/4, x2, py+ph/4, px, y2, x1, py+ph/4, x1, py-ph/4]
            c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "diamond":
            c.create_polygon([px,y1,x2,py,px,y2,x1,py], outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "cross":
            c.create_rectangle(x1, py-ph*0.17, x2, py+ph*0.17, outline=outline, fill=fill or "", width=width, dash=dash)
            c.create_rectangle(px-pw*0.17, y1, px+pw*0.17, y2, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "keyhole":
            d=min(pw,ph*0.58)
            c.create_oval(px-d/2, py-ph*0.22-d/2, px+d/2, py-ph*0.22+d/2, outline=outline, fill=fill or "", width=width, dash=dash)
            c.create_rectangle(px-pw*0.19, py-ph*0.075, px+pw*0.19, y2, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type in ["fan_post_ring", "fan_support_ring", "fan_air_duct", "fan_filter_frame", "fan_filter_seat"]:
            d=min(pw,ph)
            inner=max(radius_px*2,d*0.25)
            c.create_oval(px-d/2,py-d/2,px+d/2,py+d/2,outline=outline,fill=fill or "",width=max(width,2),dash=dash)
            c.create_oval(px-inner/2,py-inner/2,px+inner/2,py+inner/2,outline=outline,fill="",width=max(width,2),dash=dash)
        elif hole_type in ["fan_grill_cross", "fan_grill_rings", "fan_grill_honeycomb", "fan_grill_slats"]:
            d=min(pw,ph)
            c.create_oval(px-d/2,py-d/2,px+d/2,py+d/2,outline=outline,fill="",width=max(width,2),dash=dash)
            if hole_type == "fan_grill_cross":
                bar=max(d*0.10,2)
                c.create_rectangle(px-bar/2,py-d/2,px+bar/2,py+d/2,outline=outline,fill=fill or "",width=width)
                c.create_rectangle(px-d/2,py-bar/2,px+d/2,py+bar/2,outline=outline,fill=fill or "",width=width)
                hub=max(d*0.20,4)
                c.create_oval(px-hub/2,py-hub/2,px+hub/2,py+hub/2,outline=outline,fill=fill or "",width=width)
            elif hole_type == "fan_grill_rings":
                for frac in (0.72,0.43,0.18):
                    dd=d*frac
                    c.create_oval(px-dd/2,py-dd/2,px+dd/2,py+dd/2,outline=outline,fill="",width=max(width,2))
                c.create_line(px,py-d/2,px,py+d/2,fill=outline,width=max(width,2))
                c.create_line(px-d/2,py,px+d/2,py,fill=outline,width=max(width,2))
            elif hole_type == "fan_grill_honeycomb":
                import math
                cell=max(d/6.2,5); pitch_x=cell*1.55; pitch_y=cell*1.34
                for row in range(-4,5):
                    for col in range(-4,5):
                        cx=px+col*pitch_x+(0 if row%2==0 else pitch_x/2); cy=py+row*pitch_y
                        if (cx-px)**2+(cy-py)**2 <= (d/2-cell/2)**2:
                            pts=[]
                            for k in range(6):
                                a=math.radians(60*k)
                                pts.extend([cx+(cell/2)*math.cos(a),cy+(cell/2)*math.sin(a)])
                            c.create_polygon(pts,outline=outline,fill="",width=1)
            else:
                slot_h=max(d*0.095,2); pitch=slot_h*2.05; yy=-d/2
                while yy<=d/2:
                    half=(max((d/2)**2-yy**2,0))**0.5
                    if half>slot_h:
                        c.create_line(px-half,py+yy,px+half,py+yy,fill=outline,width=max(int(slot_h),1))
                    yy+=pitch
        elif hole_type == "usb_b":
            cut = min(pw, ph) * 0.22
            pts = [x1, y2, x2, y2, x2, y1 + cut, x2 - cut, y1, x1 + cut, y1, x1, y1 + cut]
            c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "mini_usb":
            top_w = pw
            bottom_w = pw * 0.82
            pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
            c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "micro_usb":
            top_w = pw
            bottom_w = pw * 0.76
            pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
            c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type in ["hdmi", "mini_hdmi", "micro_hdmi"]:
            top_w = pw
            bottom_w = pw * 0.72
            pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
            c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "db9":
            top_w = pw
            bottom_w = pw * 0.78
            pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
            c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
        elif hole_type == "rj45":
            c.create_rectangle(x1, y1 + ph * 0.07, x2, y2 - ph * 0.07, outline=outline, fill=fill or "", width=width, dash=dash)
            c.create_rectangle(px - pw * 0.21, y2 - ph * 0.24, px + pw * 0.21, y2, outline=outline, width=width)
        else:
            c.create_rectangle(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)
        return (x1, y1, x2, y2)

    if view_name == "top":
        if not show_body_preview:
            c.create_text(12, 12, text="CaseLab 3D — pełny rzut TOP / BODY ukryty", anchor="nw", font=("Segoe UI", 11, "bold"))
            self.draw_preview_position_hud(canvas_w, canvas_h)
            try:
                self.update_selected_preview_toolbar()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True
        s_top = min((panel_w - 40) / max(cw, 1), (panel_h - 40) / max(cl, 1)) * zoom_factor
        s_top = max(s_top, 0.5)
        ox = (panel_left + panel_right) / 2 + pan_dx
        oy = (panel_top + panel_bottom) / 2 + pan_dy

        def tsx(x_mm):
            return ox + x_mm * s_top

        def tsy(y_mm):
            return oy - y_mm * s_top

        def top_rect_from_center(x, y, w, h):
            return (tsx(x - w / 2), tsy(y + h / 2), tsx(x + w / 2), tsy(y - h / 2))

        def top_rounded_rect_points(x, y, w, h, r, steps=6):
            """FIX238ZM: lokalny obrys TOP. Nie wolno używać globalnego sx/sy,
            bo pojedynczy rzut TOP ma własną skalę s_top i środek ox/oy."""
            import math
            r = max(0, min(r, min(w, h) / 2 - 0.01))
            if r <= 0:
                return [
                    tsx(x - w / 2), tsy(y - h / 2),
                    tsx(x + w / 2), tsy(y - h / 2),
                    tsx(x + w / 2), tsy(y + h / 2),
                    tsx(x - w / 2), tsy(y + h / 2),
                ]
            centers = [
                (x + w / 2 - r, y - h / 2 + r, -90, 0),
                (x + w / 2 - r, y + h / 2 - r, 0, 90),
                (x - w / 2 + r, y + h / 2 - r, 90, 180),
                (x - w / 2 + r, y - h / 2 + r, 180, 270),
            ]
            pts = []
            for cx0, cy0, a0, a1 in centers:
                for i in range(steps + 1):
                    a = math.radians(a0 + (a1 - a0) * i / steps)
                    px0 = cx0 + r * math.cos(a)
                    py0 = cy0 + r * math.sin(a)
                    pts.extend([tsx(px0), tsy(py0)])
            return pts

        def top_chamfer_rect_points(x, y, w, h, r):
            r = max(0, min(r, min(w, h) / 2 - 0.01))
            return [
                tsx(x - w / 2 + r), tsy(y - h / 2),
                tsx(x + w / 2 - r), tsy(y - h / 2),
                tsx(x + w / 2), tsy(y - h / 2 + r),
                tsx(x + w / 2), tsy(y + h / 2 - r),
                tsx(x + w / 2 - r), tsy(y + h / 2),
                tsx(x - w / 2 + r), tsy(y + h / 2),
                tsx(x - w / 2), tsy(y + h / 2 - r),
                tsx(x - w / 2), tsy(y - h / 2 + r),
            ]

        def top_draw_case_shape(x, y, w, h, style, r, outline, width=2, dash=None, fill=""):
            """Rysuje obrys w pojedynczym TOP w tej samej skali co body i footprint paneli."""
            if style == "round" and r > 0:
                c.create_polygon(
                    top_rounded_rect_points(x, y, w, h, r),
                    outline=outline,
                    fill=fill or "",
                    width=width,
                    smooth=True,
                    dash=dash
                )
            elif style == "chamfer" and r > 0:
                c.create_polygon(
                    top_chamfer_rect_points(x, y, w, h, r),
                    outline=outline,
                    fill=fill or "",
                    width=width,
                    dash=dash
                )
            else:
                c.create_rectangle(*top_rect_from_center(x, y, w, h), outline=outline, fill=fill or "", width=width, dash=dash)

        c.create_text(12, 12, text="CaseLab 3D — pełny rzut TOP / kopia podglądu", anchor="nw", font=("Segoe UI", 11, "bold"))
        c.create_text(canvas_w - 12, 12, text="kółko = zoom, środkowy przycisk = przesuwanie widoku", anchor="ne", font=("Segoe UI", 8), fill="#555555")
        c.create_text(12, 34, text=f"Pełny rzut edycyjny TOP | {cw:g} x {cl:g} x {case_h:g} mm", anchor="nw", font=("Segoe UI", 9))

        body_area_selected = is_preview_selected("body_area", area="body_top")
        body_locked = bool(self.get_preview_side_locked("body"))
        body_lock_color = "#d97706"
        body_area_outline = body_lock_color if body_locked else "#d8d8d8"
        body_bbox = top_rect_from_center(0, 0, cw, cl)
        tight_pad = 8
        tight_body_left = max(panel_left, body_bbox[0] - tight_pad)
        tight_body_right = min(panel_right, body_bbox[2] + tight_pad)
        tight_body_top = max(panel_top, body_bbox[1] - tight_pad)
        tight_body_bottom = min(panel_bottom, body_bbox[3] + tight_pad)
        c.create_rectangle(tight_body_left, tight_body_top, tight_body_right, tight_body_bottom, outline=body_area_outline, fill=("#fff7ed" if body_locked else "#ffffff"), width=(4 if body_locked else 1))
        if body_locked:
            c.create_text(tight_body_right - 6, tight_body_top + 6, text="BODY LOCK", anchor="ne", font=("Segoe UI", 7, "bold"), fill=body_lock_color)
        add_preview_hitbox("body_area", {"area": "body_top"}, (tight_body_left, tight_body_top, tight_body_right, tight_body_bottom), "body top / obudowa", pad=0)
        c.create_text(tight_body_left + 6, tight_body_top + 4, text="DÓŁ / body top", anchor="nw", font=("Segoe UI", 8, "bold"), fill="#333333")

        top_draw_case_shape(0, 0, cw, cl, corner_style, corner_r, "black", width=3)
        # FIX200: napisy LEWA/PRAWA usunięte; front/back mają przesuwalne opisy.
        label_offsets = self.get_preview_view_offsets_config()
        back_off = label_offsets.get("edge_back_label", {"dx": 0.0, "dy": 0.0})
        front_off = label_offsets.get("edge_front_label", {"dx": 0.0, "dy": 0.0})
        back_px = tsx(0) + float(back_off.get("dx", 0.0) or 0.0)
        back_py = tsy(cl / 2) - 14 + float(back_off.get("dy", 0.0) or 0.0)
        front_px = tsx(0) + float(front_off.get("dx", 0.0) or 0.0)
        front_py = tsy(-cl / 2) + 14 + float(front_off.get("dy", 0.0) or 0.0)
        c.create_text(back_px, back_py, text="TYŁ / back", font=("Segoe UI", 9, "bold"), fill="#333333")
        c.create_text(front_px, front_py, text="PRZÓD / front", font=("Segoe UI", 9, "bold"), fill="#333333")
        add_preview_hitbox("edge_label", {"edge": "back"}, (back_px - 42, back_py - 11, back_px + 42, back_py + 11), "opis TYŁ / back", pad=3)
        add_preview_hitbox("edge_label", {"edge": "front"}, (front_px - 50, front_py - 11, front_px + 50, front_py + 11), "opis PRZÓD / front", pad=3)

        inner_w = max(cw - wall_left - wall_right, 1)
        inner_l = max(cl - wall_front - wall_back, 1)
        inner_x = (wall_left - wall_right) / 2
        inner_y = (wall_front - wall_back) / 2
        top_draw_case_shape(inner_x, inner_y, inner_w, inner_l, corner_style, max(corner_r - max_wall, 0), "#777777", width=1, dash=(4, 3))
        c.create_text(tsx(0), tsy(0), text="wnętrze obudowy", fill="#777777", font=("Segoe UI", 9))

        # FIX250P: TOP pokazuje zawsze ramkę/szyny panelu na BODY, gdy panel istnieje.
        # To jest wyłącznie podgląd kontrolny — pomaga sprawdzić kolizję PCB z kieszenią/szynami panelu.
        def draw_top_panel_body_rails(side_name):
            try:
                if side_name == "front":
                    if not front_panel_enabled:
                        return
                    is_slide = str(front_panel_mount).strip().lower() == "wsuwany od góry"
                    panel_x = float(front_panel_x)
                    panel_w = max(float(front_panel_w), 1.0)
                    pocket_x = float(front_slide_pocket_x if is_slide else front_panel_x)
                    pocket_w = max(float(front_slide_pocket_w if is_slide else front_panel_w), 1.0)
                    rail_left_w = max(float(front_slide_left_rail_w if is_slide else panel_rail_w), 0.4)
                    rail_right_w = max(float(front_slide_right_rail_w if is_slide else panel_rail_w), 0.4)
                    rail_left_d = max(float(front_slide_left_rail_d if is_slide else params.get("panel_rail_d", 1.6)), 0.4)
                    rail_right_d = max(float(front_slide_right_rail_d if is_slide else params.get("panel_rail_d", 1.6)), 0.4)
                    y_wall = -cl / 2 + max(wall_front, 0.1)
                    y_dir = 1.0
                    label = "ramka/szyny FRONT"
                    label_anchor = "s"
                    label_y = tsy(y_wall + 5.0)
                    panel_y = -cl / 2 + max(wall_front, 0.1) / 2
                    selected_panel = is_preview_selected("panel", side="front")
                    drag_axes = [{"field": "front_panel_x", "dx": 1.0 / max(s_top, 0.0001), "dy": 0.0}]
                else:
                    if not back_panel_enabled:
                        return
                    is_slide = str(back_panel_mount).strip().lower() == "wsuwany od góry"
                    panel_x = float(back_panel_x)
                    panel_w = max(float(back_panel_w), 1.0)
                    pocket_x = float(back_slide_pocket_x if is_slide else back_panel_x)
                    pocket_w = max(float(back_slide_pocket_w if is_slide else back_panel_w), 1.0)
                    rail_left_w = max(float(back_slide_left_rail_w if is_slide else panel_rail_w), 0.4)
                    rail_right_w = max(float(back_slide_right_rail_w if is_slide else panel_rail_w), 0.4)
                    rail_left_d = max(float(back_slide_left_rail_d if is_slide else params.get("panel_rail_d", 1.6)), 0.4)
                    rail_right_d = max(float(back_slide_right_rail_d if is_slide else params.get("panel_rail_d", 1.6)), 0.4)
                    y_wall = cl / 2 - max(wall_back, 0.1)
                    y_dir = -1.0
                    label = "ramka/szyny BACK"
                    label_anchor = "n"
                    label_y = tsy(y_wall - 5.0)
                    panel_y = cl / 2 - max(wall_back, 0.1) / 2
                    selected_panel = is_preview_selected("panel", side="back")
                    drag_axes = [{"field": "back_panel_x", "dx": 1.0 / max(s_top, 0.0001), "dy": 0.0}]

                outline = "#d00000" if selected_panel else "#7b2cbf"
                width = 3 if selected_panel else 2
                panel_depth = max((wall_front if side_name == "front" else wall_back) + 2.0, 3.0)
                panel_box = top_rect_from_center(panel_x, panel_y, panel_w, panel_depth)
                c.create_rectangle(*panel_box, outline=outline, fill="", width=width, dash=(4, 2))

                rail_y_l = y_wall + y_dir * (rail_left_d / 2)
                rail_y_r = y_wall + y_dir * (rail_right_d / 2)
                # FIX270J: szyny leżą wewnątrz szerokości kieszeni,
                # dokładnie tak samo jak w generatorze SCAD.
                left_x = pocket_x - pocket_w / 2 + rail_left_w / 2
                right_x = pocket_x + pocket_w / 2 - rail_right_w / 2
                left_enabled = ((side_name == "front" and front_slide_left_rail) or (side_name == "back" and back_slide_left_rail) or not is_slide)
                right_enabled = ((side_name == "front" and front_slide_right_rail) or (side_name == "back" and back_slide_right_rail) or not is_slide)
                if left_enabled:
                    c.create_rectangle(*top_rect_from_center(left_x, rail_y_l, rail_left_w, rail_left_d), outline="#5b21b6", fill="#c4b5fd", width=3)
                if right_enabled:
                    c.create_rectangle(*top_rect_from_center(right_x, rail_y_r, rail_right_w, rail_right_d), outline="#5b21b6", fill="#c4b5fd", width=3)

                def draw_split_top_bar(cx, cy, total_w, depth, relief_w, outline="#a04b00", fill="#fff1d6"):
                    # FIX251T: podgląd 2D musi pokazywać ten sam wolny środek,
                    # który generuje SCAD. Wcześniej STL mógł być odciążony,
                    # ale podgląd TOP nadal rysował pełną poprzeczkę, więc użytkownik
                    # nie widział różnicy.
                    safe_w = max(float(total_w), 0.1)
                    safe_relief = min(max(float(relief_w or 0), 0.0), max(safe_w - 0.2, 0.0))
                    side_w = max((safe_w - safe_relief) / 2.0, 0.0)
                    if safe_relief <= 0.05 or side_w <= 0.05:
                        c.create_rectangle(*top_rect_from_center(cx, cy, safe_w, depth), outline=outline, fill=fill, width=1, dash=(2, 2))
                    else:
                        left_cx = cx - safe_w / 2.0 + side_w / 2.0
                        right_cx = cx + safe_w / 2.0 - side_w / 2.0
                        c.create_rectangle(*top_rect_from_center(left_cx, cy, side_w, depth), outline=outline, fill=fill, width=1, dash=(2, 2))
                        c.create_rectangle(*top_rect_from_center(right_cx, cy, side_w, depth), outline=outline, fill=fill, width=1, dash=(2, 2))
                        relief_box = top_rect_from_center(cx, cy, safe_relief, depth + 1.2)
                        c.create_rectangle(*relief_box, outline="#00897b", width=1, dash=(5, 3))
                        c.create_text(tsx(cx), tsy(cy + y_dir * (depth + 2.5)), text="wolny środek", anchor="s" if y_dir > 0 else "n", font=("Segoe UI", 6), fill="#00897b")

                near_pcb_preview = bool(params.get(f"{side_name}_panel_near_pcb", False))
                relief_preview_w = float(params.get(f"{side_name}_panel_center_relief_w", 0) or 0) if near_pcb_preview else 0.0

                stop_enabled = ((side_name == "front" and front_slide_bottom_stop) or (side_name == "back" and back_slide_bottom_stop) or not is_slide)
                if stop_enabled:
                    stop_w = max(float((front_slide_stop_w if side_name == "front" else back_slide_stop_w) if is_slide else pocket_w), 0.1)
                    stop_x = float((front_slide_stop_x if side_name == "front" else back_slide_stop_x) if is_slide else pocket_x)
                    stop_d = max(float(params.get(("front" if side_name == "front" else "back") + "_slide_stop_d", params.get("panel_rail_d", 1.6))), 0.4)
                    stop_y = y_wall + y_dir * (stop_d / 2)
                    draw_split_top_bar(stop_x, stop_y, stop_w, stop_d, relief_preview_w, outline="#c2410c", fill="#ffedd5")
                    c.create_text(tsx(stop_x), tsy(stop_y), text="STOP", font=("Segoe UI", 6, "bold"), fill="#9a3412")

                if is_slide:
                    # Druga poprzeczka/belka prowadnic, obecna w SCAD dla FRONT i BACK.
                    rail_d_max_preview = max(rail_left_d, rail_right_d)
                    inner_depth = max(rail_d_max_preview, 0.4)
                    inner_y = y_wall + y_dir * (float(params.get("panel_th", 1.2)) + 2.0 * float(params.get("panel_pocket_clearance", 0.25)) + inner_depth / 2.0)
                    draw_split_top_bar(pocket_x, inner_y, pocket_w, inner_depth, relief_preview_w, outline="#2563eb", fill="#dbeafe")
                    c.create_text(tsx(pocket_x), tsy(inner_y), text="BELKA", font=("Segoe UI", 6, "bold"), fill="#1d4ed8")

                stop_state = "STOP ON" if stop_enabled else "STOP OFF"
                c.create_text(tsx(pocket_x), label_y, text=f"{label} | {stop_state} | FIOLET=SZYNY NIEBIESKI=BELKA", anchor=label_anchor, font=("Segoe UI", 7, "bold"), fill="#7b2cbf")
                add_preview_hitbox(
                    "panel",
                    {"side": side_name, "locked": self.get_preview_panel_lock_enabled(), "drag_axes": [] if self.get_preview_panel_lock_enabled() else drag_axes},
                    panel_box,
                    f"panel {side_name} + ramka/szyny na body",
                    pad=5
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX270N: prowadnice rysujemy po PCB, aby nie ginęły pod zieloną warstwą płytki.

        # FIX270L: pełny rzut TOP musi pokazywać PCB tak samo jak główny podgląd BODY.
        # PCB jest rysowana po szynach, aby kolizje z prowadnicami były widoczne.
        pcb_configured, pcb_enabled = pcb_reference_state(params)
        if pcb_configured:
            try:
                pcb_ref = not pcb_enabled
                pcb_w_preview = max(float(params.get("pcb_board_w", 0) or 0), 0.1)
                pcb_l_preview = max(float(params.get("pcb_board_l", 0) or 0), 0.1)
                pcb_x_preview = float(params.get("pcb_board_x", 0) or 0)
                pcb_y_preview = float(params.get("pcb_board_y", 0) or 0)
                pcb_z_preview = float(params.get("pcb_board_z", 0) or 0)
                pcb_th_preview = max(float(params.get("pcb_board_th", 0) or 0), 0.0)
                pcb_under_preview = max(float(params.get("pcb_components_bottom_h", 0) or 0), 0.0)
                pcb_top_preview = max(float(params.get("pcb_components_top_h", 0) or 0), 0.0)
                pcb_selected = is_preview_selected("pcb_board")
                pcb_outline = "#9ca3af" if pcb_ref else ("#d00000" if pcb_selected else "#16803a")
                pcb_width = 2 if pcb_ref else (3 if pcb_selected else 2)
                pcb_box = top_rect_from_center(
                    pcb_x_preview, pcb_y_preview, pcb_w_preview, pcb_l_preview
                )
                c.create_rectangle(
                    *pcb_box, outline=pcb_outline, fill="#f0fdf4" if pcb_ref else "#dcfce7",
                    width=pcb_width, dash=(2, 3) if pcb_ref else (6, 3)
                )
                c.create_line(
                    tsx(pcb_x_preview - pcb_w_preview / 2), tsy(pcb_y_preview),
                    tsx(pcb_x_preview + pcb_w_preview / 2), tsy(pcb_y_preview),
                    fill="#9ca3af" if pcb_ref else "#4ca36b", dash=(2, 3)
                )
                c.create_line(
                    tsx(pcb_x_preview), tsy(pcb_y_preview - pcb_l_preview / 2),
                    tsx(pcb_x_preview), tsy(pcb_y_preview + pcb_l_preview / 2),
                    fill="#9ca3af" if pcb_ref else "#4ca36b", dash=(2, 3)
                )
                total_stack = pcb_under_preview + pcb_th_preview + pcb_top_preview
                c.create_text(
                    tsx(pcb_x_preview), tsy(pcb_y_preview),
                    text=f"PCB {pcb_w_preview:g}×{pcb_l_preview:g} mm\nZ={pcb_z_preview:g} | stos={total_stack:g} mm" + ("\nOFF — REFERENCJA" if pcb_ref else ""),
                    font=("Segoe UI", 8, "bold"), fill="#6b7280" if pcb_ref else "#14532d", justify="center"
                )
                if pcb_enabled:
                    add_preview_hitbox(
                        "pcb_board",
                        {
                            "locked": bool(params.get("pcb_board_locked", False)),
                            "drag_axes": [] if bool(params.get("pcb_board_locked", False)) else [
                                {"field": "pcb_board_x", "dx": 1.0 / max(s_top, 0.0001), "dy": 0.0},
                                {"field": "pcb_board_y", "dx": 0.0, "dy": -1.0 / max(s_top, 0.0001)},
                            ],
                        },
                        pcb_box, "PCB / pełny rzut TOP", pad=4
                    )
            except Exception as e:
                self.log_exception("draw_preview_top_pcb", e)

        # FIX270N: szyny, BELKA i STOP jako ostatnia warstwa konstrukcyjna.
        draw_top_panel_body_rails("front")
        draw_top_panel_body_rails("back")

        if bool(params.get("internal_dividers_enabled", False)):
            try:
                div_x_count = max(0, int(params.get("internal_dividers_x", 0)))
                div_y_count = max(0, int(params.get("internal_dividers_y", 0)))
                div_th = max(float(params.get("internal_divider_th", 1.6)), 0.1)
                div_margin = max(float(params.get("internal_divider_margin", 0)), 0)
                usable_w = max(inner_w - 2 * div_margin, 0.1)
                usable_l = max(inner_l - 2 * div_margin, 0.1)
                if usable_w > div_th and usable_l > div_th:
                    for i in range(1, div_x_count + 1):
                        x_pos = inner_x - usable_w / 2 + i * usable_w / (div_x_count + 1)
                        c.create_rectangle(*top_rect_from_center(x_pos, inner_y, div_th, usable_l), outline="#8a5a00", fill="#fff0c7", width=1)
                    for j in range(1, div_y_count + 1):
                        y_pos = inner_y - usable_l / 2 + j * usable_l / (div_y_count + 1)
                        c.create_rectangle(*top_rect_from_center(inner_x, y_pos, usable_w, div_th), outline="#8a5a00", fill="#fff0c7", width=1)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if body_posts:
            if params.get("post_position_mode") == "ręczne XY":
                post_positions = [
                    ("FL", params.get("post_fl_x", 0), params.get("post_fl_y", 0), params.get("post_enabled_fl", True)),
                    ("FR", params.get("post_fr_x", 0), params.get("post_fr_y", 0), params.get("post_enabled_fr", True)),
                    ("BL", params.get("post_bl_x", 0), params.get("post_bl_y", 0), params.get("post_enabled_bl", True)),
                    ("BR", params.get("post_br_x", 0), params.get("post_br_y", 0), params.get("post_enabled_br", True)),
                ]
            else:
                post_positions = [
                    ("FL", -(cw / 2 - post_offset), -(cl / 2 - post_offset), params.get("post_enabled_fl", True)),
                    ("FR",  (cw / 2 - post_offset), -(cl / 2 - post_offset), params.get("post_enabled_fr", True)),
                    ("BL", -(cw / 2 - post_offset),  (cl / 2 - post_offset), params.get("post_enabled_bl", True)),
                    ("BR",  (cw / 2 - post_offset),  (cl / 2 - post_offset), params.get("post_enabled_br", True)),
                ]
            for post_id, px, py, enabled in post_positions:
                if not enabled:
                    continue
                px = float(px)
                py = float(py)
                r = post_d / 2
                selected_post = is_preview_selected("post", post_id=post_id)
                post_outline = "#d00000" if selected_post else "#000000"
                post_width = 3 if selected_post else 2
                bbox = (tsx(px - r), tsy(py + r), tsx(px + r), tsy(py - r))
                c.create_oval(*bbox, outline=post_outline, width=post_width)
                c.create_oval(tsx(px - 1.2), tsy(py + 1.2), tsx(px + 1.2), tsy(py - 1.2), fill=post_outline)
                post_hitbox_data = {"post_id": post_id}
                if params.get("post_position_mode") == "ręczne XY":
                    post_key = str(post_id).lower()
                    post_hitbox_data["drag_axes"] = [
                        {"field": f"post_{post_key}_x", "dx": 1.0 / s_top, "dy": 0.0},
                        {"field": f"post_{post_key}_y", "dx": 0.0, "dy": -1.0 / s_top},
                    ]
                add_preview_hitbox("post", post_hitbox_data, bbox, f"słupek {post_id}", pad=6)

        for hole_index, original_hole in enumerate(self.holes):
            hole = dict(original_hole)
            if not hole.get("enabled", True):
                continue
            source_index = hole_index
            direct_selected = (selected_hole_index is not None and source_index == selected_hole_index)
            is_selected = (
                direct_selected
                or self.is_hole_index_in_group(source_index, selected_hole_group_id)
            )
            feature_mode = normalize_feature_mode(hole.get("feature_mode", hole.get("mode", "cut")))
            feature_style = preview_feature_style(feature_mode, selected=is_selected)
            compact_wallpaper = bool(hole.get("wallpaper_generated") and hole.get("wallpaper_compact_preview", True))
            wall_name = str(hole.get("wall", "front")).lower()
            x = float(hole.get("x", 0))
            y = float(hole.get("y", 0))
            z = float(self.clamp_hole_position(hole).get("z", hole.get("z", 0)))
            w = float(hole.get("w", 10))
            h = float(hole.get("h", 5))
            hole_type = hole.get("type", "rect")
            radius_mm = float(hole.get("radius", 0))
            bbox = None
            drag_axes = None
            if wall_name == "front":
                yy = -cl / 2 + wall_front / 2
                bbox = draw_px_hole_shape(tsx(x), tsy(yy), max(w, 3) * s_top, max(wall_front * 1.6, 3) * s_top, hole_type, radius_mm * s_top, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"])
                drag_axes = [{"field": "x", "dx": 1.0 / s_top, "dy": 0.0}]
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(tsx(x), tsy(yy), feature_style, selected=is_selected)
            elif wall_name == "back":
                yy = cl / 2 - wall_back / 2
                bbox = draw_px_hole_shape(tsx(x), tsy(yy), max(w, 3) * s_top, max(wall_back * 1.6, 3) * s_top, hole_type, radius_mm * s_top, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"])
                drag_axes = [{"field": "x", "dx": 1.0 / s_top, "dy": 0.0}]
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(tsx(x), tsy(yy), feature_style, selected=is_selected)
            elif wall_name == "left":
                xx = -cw / 2 + wall_left / 2
                bbox = draw_px_hole_shape(tsx(xx), tsy(y), max(wall_left * 1.6, 3) * s_top, max(w, 3) * s_top, hole_type, radius_mm * s_top, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"])
                drag_axes = [{"field": "y", "dx": 0.0, "dy": -1.0 / s_top}]
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(tsx(xx), tsy(y), feature_style, selected=is_selected)
            elif wall_name == "right":
                xx = cw / 2 - wall_right / 2
                bbox = draw_px_hole_shape(tsx(xx), tsy(y), max(wall_right * 1.6, 3) * s_top, max(w, 3) * s_top, hole_type, radius_mm * s_top, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"])
                drag_axes = [{"field": "y", "dx": 0.0, "dy": -1.0 / s_top}]
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(tsx(xx), tsy(y), feature_style, selected=is_selected)
            elif wall_name in ["bottom", "bottom_inside"]:
                bottom_style = dict(feature_style)
                if wall_name == "bottom_inside":
                    bottom_style["outline"] = "#7c3aed" if not is_selected else bottom_style["outline"]
                    bottom_style["dash"] = bottom_style.get("dash") or (2, 2)
                bbox = draw_px_hole_shape(tsx(x), tsy(y), max(w, 3) * s_top, max(h, 3) * s_top, hole_type, radius_mm * s_top, bottom_style["outline"], width=bottom_style["width"], dash=bottom_style["dash"], fill=bottom_style["fill"], rotate_deg=-float(hole.get("rotate", hole.get("rotation", 0.0)) or 0.0))
                if wall_name == "bottom_inside":
                    guide_w = max(w, 3) * s_top
                    guide_h = max(h, 3) * s_top
                    guide_r = radius_mm * s_top
                    guide_dash = (4, 2)
                    draw_px_hole_shape(tsx(x), tsy(y), guide_w, guide_h, hole_type, guide_r, "#ffffff", width=5 if not is_selected else 6, dash=guide_dash, fill="")
                    bbox = draw_px_hole_shape(tsx(x), tsy(y), guide_w, guide_h, hole_type, guide_r, "#6d28d9", width=2 if not is_selected else 3, dash=guide_dash, fill="")
                    c.create_text(tsx(x), tsy(y) - guide_h / 2 - 8, text="B-IN", anchor="s", font=("Segoe UI", 7, "bold"), fill="#6d28d9")
                drag_axes = [{"field": "x", "dx": 1.0 / s_top, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / s_top}]
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(tsx(x), tsy(y), bottom_style, selected=is_selected)
            elif wall_name == "panel_front" and front_panel_enabled:
                yy = -cl / 2 + max(wall_front, 1.0) + 5
                bbox = draw_px_hole_shape(tsx(x), tsy(yy), max(w, 3) * s_top, max(h, 3) * s_top, hole_type, radius_mm * s_top, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"])
                drag_axes = [{"field": "x", "dx": 1.0 / s_top, "dy": 0.0}, {"field": "z", "dx": 0.0, "dy": -1.0 / s_top}]
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(tsx(x), tsy(yy), feature_style, selected=is_selected)
            elif wall_name == "panel_back" and back_panel_enabled:
                yy = cl / 2 - max(wall_back, 1.0) - 5
                bbox = draw_px_hole_shape(tsx(x), tsy(yy), max(w, 3) * s_top, max(h, 3) * s_top, hole_type, radius_mm * s_top, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"])
                drag_axes = [{"field": "x", "dx": 1.0 / s_top, "dy": 0.0}, {"field": "z", "dx": 0.0, "dy": -1.0 / s_top}]
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(tsx(x), tsy(yy), feature_style, selected=is_selected)
            if bbox is not None:
                if (not compact_wallpaper and is_selected) or direct_selected:
                    draw_selected_overlay(bbox)
                add_preview_hitbox("hole", {"index": source_index, "drag_axes": drag_axes or []}, bbox, f"otwór {source_index + 1}", pad=5)

        y_dim = -cl / 2 - 6
        c.create_line(tsx(-cw / 2), tsy(y_dim), tsx(cw / 2), tsy(y_dim), arrow="both")
        c.create_text(tsx(0), tsy(y_dim) + 9, text=f"{cw:g} mm", font=("Segoe UI", 9))
        x_dim = cw / 2 + 10
        c.create_line(tsx(x_dim), tsy(-cl / 2), tsx(x_dim), tsy(cl / 2), arrow="both")
        c.create_text(tsx(x_dim) + 25, tsy(0), text=f"{cl:g} mm", angle=270, font=("Segoe UI", 9))

        legend_y = canvas_h - legend_h + 24
        c.create_line(12, canvas_h - legend_h, canvas_w - 12, canvas_h - legend_h, fill="#cccccc")
        c.create_text(16, legend_y, text="TOP = powiększona kopia głównego rzutu obudowy do wygodnej edycji.", anchor="nw", font=("Segoe UI", 9), fill="#555555")
        self.draw_preview_position_hud(canvas_w, canvas_h)
        try:
            self.update_selected_preview_toolbar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    if view_name == "case_bottom":
        projection_label = str(self.main_preview_projection.get() or "").strip().lower()
        bottom_inside_view = projection_label in ["bottom inside", "bottom_inside", "spód inside", "spod inside"]
        if not show_body_preview:
            c.create_text(12, 12, text="CaseLab 3D — rzut BOTTOM / spód — BODY ukryty", anchor="nw", font=("Segoe UI", 11, "bold"))
            self.draw_preview_position_hud(canvas_w, canvas_h)
            try:
                self.update_selected_preview_toolbar()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True

        # FIX239E BODY BOTTOM PREVIEW:
        # Osobny rzut zewnętrznej dolnej strony obudowy. To nie jest LID.
        # Rysunek pokazuje obrys spodu, linię wewnętrznego obrysu ścian oraz pozycje słupków jako orientacyjne punkty ukryte.
        s_bottom = min((panel_w - 50) / max(cw, 1), (panel_h - 70) / max(cl, 1)) * zoom_factor
        s_bottom = max(s_bottom, 0.5)
        ox = (panel_left + panel_right) / 2 + pan_dx
        oy = (panel_top + panel_bottom) / 2 + pan_dy + 8

        def bsx(x_mm):
            return ox + x_mm * s_bottom

        def bsy(y_mm):
            # Widok od spodu traktujemy jak odbicie przez przezroczysty stół:
            # przód zostaje na dole rysunku, żeby orientacja była zgodna z TOP.
            return oy - y_mm * s_bottom

        def bottom_rect_from_center(x, y, w, h):
            return (
                bsx(x - w / 2),
                bsy(y + h / 2),
                bsx(x + w / 2),
                bsy(y - h / 2),
            )

        def bottom_rounded_rect_points(x, y, w, h, r, steps=8):
            import math
            r = max(0, min(r, min(w, h) / 2 - 0.01))
            if r <= 0:
                return [
                    bsx(x - w / 2), bsy(y - h / 2),
                    bsx(x + w / 2), bsy(y - h / 2),
                    bsx(x + w / 2), bsy(y + h / 2),
                    bsx(x - w / 2), bsy(y + h / 2),
                ]
            centers = [
                (x + w / 2 - r, y - h / 2 + r, -90, 0),
                (x + w / 2 - r, y + h / 2 - r, 0, 90),
                (x - w / 2 + r, y + h / 2 - r, 90, 180),
                (x - w / 2 + r, y - h / 2 + r, 180, 270),
            ]
            pts = []
            for cx0, cy0, a0, a1 in centers:
                for i in range(steps + 1):
                    a = math.radians(a0 + (a1 - a0) * i / steps)
                    pts.extend([bsx(cx0 + r * math.cos(a)), bsy(cy0 + r * math.sin(a))])
            return pts

        def bottom_chamfer_rect_points(x, y, w, h, r):
            r = max(0, min(r, min(w, h) / 2 - 0.01))
            return [
                bsx(x - w / 2 + r), bsy(y - h / 2),
                bsx(x + w / 2 - r), bsy(y - h / 2),
                bsx(x + w / 2), bsy(y - h / 2 + r),
                bsx(x + w / 2), bsy(y + h / 2 - r),
                bsx(x + w / 2 - r), bsy(y + h / 2),
                bsx(x - w / 2 + r), bsy(y + h / 2),
                bsx(x - w / 2), bsy(y + h / 2 - r),
                bsx(x - w / 2), bsy(y - h / 2 + r),
            ]

        def bottom_draw_case_shape(x, y, w, h, style, r, outline, width=2, dash=None, fill=""):
            if style == "round" and r > 0:
                c.create_polygon(bottom_rounded_rect_points(x, y, w, h, r), outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
            elif style == "chamfer" and r > 0:
                c.create_polygon(bottom_chamfer_rect_points(x, y, w, h, r), outline=outline, fill=fill or "", width=width, dash=dash)
            else:
                c.create_rectangle(*bottom_rect_from_center(x, y, w, h), outline=outline, fill=fill or "", width=width, dash=dash)

        c.create_text(12, 12, text=("CaseLab 3D — pełny rzut BOTTOM INSIDE / wnętrze dna" if bottom_inside_view else "CaseLab 3D — pełny rzut BOTTOM / spód"), anchor="nw", font=("Segoe UI", 11, "bold"))
        c.create_text(canvas_w - 12, 12, text="kółko = zoom, środkowy przycisk = przesuwanie widoku", anchor="ne", font=("Segoe UI", 8), fill="#555555")
        c.create_text(12, 34, text=((f"Wnętrze dna BODY: {cw:g} x {cl:g} mm | grubość dna: {bottom_th:g} mm") if bottom_inside_view else (f"BOTTOM / spód obudowy: {cw:g} x {cl:g} mm | grubość dna: {bottom_th:g} mm")), anchor="nw", font=("Segoe UI", 9))

        body_bbox = bottom_rect_from_center(0, 0, cw, cl)
        tight_pad = 10
        bottom_card = (
            max(panel_left, body_bbox[0] - tight_pad),
            max(panel_top, body_bbox[1] - tight_pad),
            min(panel_right, body_bbox[2] + tight_pad),
            min(panel_bottom, body_bbox[3] + tight_pad),
        )
        body_locked = bool(self.get_preview_side_locked("body"))
        body_lock_color = "#d97706"
        c.create_rectangle(*bottom_card, outline=(body_lock_color if body_locked else "#9ec9ff"), fill=("#fff7ed" if body_locked else "#ffffff"), width=(4 if body_locked else 1))
        add_preview_hitbox("preview_view", {"view": "case_bottom", "locked": body_locked}, bottom_card, "widok BOTTOM / spód", pad=0)
        add_preview_hitbox("body_area", {"area": "body_bottom", "locked": body_locked}, body_bbox, "BOTTOM / spód obudowy", pad=6)
        c.create_text(bottom_card[0] + 6, bottom_card[1] + 4, text=("BOTTOM INSIDE / wnętrze dna" if bottom_inside_view else "BOTTOM / spód") + ("  |  LOCK" if body_locked else ""), anchor="nw", font=("Segoe UI", 8, "bold"), fill=(body_lock_color if body_locked else "#0057b8"))

        bottom_draw_case_shape(0, 0, cw, cl, corner_style, corner_r, "#003b73", width=3, fill="#f8fbff")

        # W1738D: BOTTOM oraz BOTTOM INSIDE są osobnymi rzutami.
        # Obrys wnętrza i elementy wewnętrzne rysujemy wyłącznie w BOTTOM INSIDE.
        inner_w = max(cw - wall_left - wall_right, 1)
        inner_l = max(cl - wall_front - wall_back, 1)
        inner_x = (wall_left - wall_right) / 2
        inner_y = (wall_front - wall_back) / 2
        if bottom_inside_view:
            bottom_draw_case_shape(inner_x, inner_y, inner_w, inner_l, corner_style, max(corner_r - max_wall, 0), "#2563a8", width=2, fill="#eef7ff")
            c.create_text(bsx(0), bsy(0), text="WNĘTRZE DNA", fill="#2563a8", font=("Segoe UI", 8, "bold"))

        # Słupki należą do wnętrza i nie mogą pojawiać się w zewnętrznym BOTTOM.
        if bottom_inside_view and body_posts:
            if params.get("post_position_mode") == "ręczne XY":
                post_positions = [
                    ("FL", params.get("post_fl_x", 0), params.get("post_fl_y", 0), params.get("post_enabled_fl", True)),
                    ("FR", params.get("post_fr_x", 0), params.get("post_fr_y", 0), params.get("post_enabled_fr", True)),
                    ("BL", params.get("post_bl_x", 0), params.get("post_bl_y", 0), params.get("post_enabled_bl", True)),
                    ("BR", params.get("post_br_x", 0), params.get("post_br_y", 0), params.get("post_enabled_br", True)),
                ]
            else:
                post_positions = [
                    ("FL", -(cw / 2 - post_offset), -(cl / 2 - post_offset), params.get("post_enabled_fl", True)),
                    ("FR",  (cw / 2 - post_offset), -(cl / 2 - post_offset), params.get("post_enabled_fr", True)),
                    ("BL", -(cw / 2 - post_offset),  (cl / 2 - post_offset), params.get("post_enabled_bl", True)),
                    ("BR",  (cw / 2 - post_offset),  (cl / 2 - post_offset), params.get("post_enabled_br", True)),
                ]
            for post_id, px0, py0, enabled in post_positions:
                if not enabled:
                    continue
                px0 = float(px0)
                py0 = float(py0)
                r = max(post_d / 2, 0.5)
                bbox = (bsx(px0 - r), bsy(py0 + r), bsx(px0 + r), bsy(py0 - r))
                c.create_oval(*bbox, outline="#9a9a9a", width=1, dash=(2, 2))
                c.create_text(bsx(px0), bsy(py0), text=post_id, anchor="center", font=("Segoe UI", 6), fill="#777777")

        # Z100: BOTTOM INSIDE pokazuje także zapisane referencje OFF.
        lipo_configured, lipo_enabled = lipo_reference_state(params)
        hatch_configured, hatch_enabled = lipo_hatch_reference_state(params)
        if bottom_inside_view and lipo_configured:
            try:
                lipo_ref = not lipo_enabled
                bx = float(params.get("battery_lipo_x", 0))
                by = float(params.get("battery_lipo_y", 0))
                bw = max(float(params.get("battery_lipo_w", 35)), 0.5)
                bl = max(float(params.get("battery_lipo_l", 50)), 0.5)
                bh = max(float(params.get("battery_lipo_h", 6)), 0.0)
                clearance = max(float(params.get("battery_lipo_clearance", 0.8)), 0.0)

                battery_bbox = bottom_rect_from_center(bx, by, bw, bl)
                c.create_rectangle(*battery_bbox, outline="#a78bfa" if lipo_ref else "#8b5cf6", fill="#f5f3ff" if lipo_ref else "#ede9fe", width=2, dash=(3, 3) if lipo_ref else (5, 2), stipple="gray25")
                c.create_text((battery_bbox[0] + battery_bbox[2]) / 2, (battery_bbox[1] + battery_bbox[3]) / 2,
                              text=f"LiPo {bw:g}×{bl:g}×{bh:g} mm\nluz {clearance:g} mm" + ("\nOFF — REFERENCJA" if lipo_ref else ""),
                              anchor="center", font=("Segoe UI", 7, "bold"), fill="#7c3aed" if lipo_ref else "#5b21b6")

                # Niska ramka/uchwyt LiPo na dnie.
                if bool(params.get("battery_lipo_tray_enabled", False)):
                    tray_gap = max(float(params.get("battery_lipo_tray_gap", 0.6)), 0.0)
                    tray_wall = max(float(params.get("battery_lipo_tray_wall", 1.2)), 0.1)
                    tray_bbox = bottom_rect_from_center(
                        bx, by,
                        bw + 2 * (tray_gap + tray_wall),
                        bl + 2 * (tray_gap + tray_wall)
                    )
                    c.create_rectangle(*tray_bbox, outline="#a78bfa" if lipo_ref else "#6d28d9", fill="", width=2, dash=(3, 3) if lipo_ref else ())
                    c.create_text(tray_bbox[0] + 4, tray_bbox[1] + 3, text="RAMKA LiPo" + (" / REF" if lipo_ref else ""), anchor="nw", font=("Segoe UI", 6, "bold"), fill="#7c3aed" if lipo_ref else "#6d28d9")

                    if bool(params.get("battery_lipo_wire_channel", False)):
                        side_txt = str(params.get("battery_lipo_wire_channel_side", "BACK")).strip().upper()
                        ww = max(float(params.get("battery_lipo_wire_channel_w", 6)), 0.5)
                        wl = max(float(params.get("battery_lipo_wire_channel_l", 12)), 0.5)
                        if side_txt in ["BACK", "TYŁ", "TYL", "B"]:
                            channel_bbox = bottom_rect_from_center(bx, by + bl / 2 + tray_gap + tray_wall / 2, ww, max(wl, tray_wall))
                        elif side_txt in ["FRONT", "PRZÓD", "PRZOD", "F"]:
                            channel_bbox = bottom_rect_from_center(bx, by - bl / 2 - tray_gap - tray_wall / 2, ww, max(wl, tray_wall))
                        elif side_txt in ["LEFT", "LEWA", "L"]:
                            channel_bbox = bottom_rect_from_center(bx - bw / 2 - tray_gap - tray_wall / 2, by, max(wl, tray_wall), ww)
                        else:
                            channel_bbox = bottom_rect_from_center(bx + bw / 2 + tray_gap + tray_wall / 2, by, max(wl, tray_wall), ww)
                        c.create_rectangle(*channel_bbox, outline="#a855f7", fill="#f5d0fe", width=1, dash=(2, 2))
                        c.create_text((channel_bbox[0] + channel_bbox[2]) / 2, (channel_bbox[1] + channel_bbox[3]) / 2,
                                      text="PRZEWODY", anchor="center", font=("Segoe UI", 5, "bold"), fill="#86198f")

                # Pełna wnęka/kieszeń LiPo od spodu.
                if bool(params.get("battery_lipo_pocket_enabled", False)):
                    pocket_gap = max(float(params.get("battery_lipo_pocket_gap", 0.6)), 0.0)
                    pocket_wall = max(float(params.get("battery_lipo_pocket_wall", 3.0)), 0.1)
                    pocket_h = max(float(params.get("battery_lipo_pocket_h", 8.0)), 0.0)
                    pocket_bbox = bottom_rect_from_center(
                        bx, by,
                        bw + 2 * (pocket_gap + pocket_wall),
                        bl + 2 * (pocket_gap + pocket_wall)
                    )
                    c.create_rectangle(*pocket_bbox, outline="#0f766e", fill="#ccfbf1", width=3, dash=(6, 2), stipple="gray25")
                    c.create_text(pocket_bbox[0] + 4, pocket_bbox[1] + 3,
                                  text=f"WNĘKA LiPo H={pocket_h:g}", anchor="nw", font=("Segoe UI", 6, "bold"), fill="#0f766e")

                    if bool(params.get("battery_lipo_pocket_wire_holes", False)):
                        side_txt = str(params.get("battery_lipo_pocket_wire_hole_side", "LEFT")).strip().upper()
                        hd = max(float(params.get("battery_lipo_pocket_wire_hole_d", 2.2)), 0.5)
                        hs = max(float(params.get("battery_lipo_pocket_wire_hole_spacing", 6)), 0.0) / 2
                        px_wire = bx + (bw / 2 + pocket_gap + pocket_wall / 2) * (1 if side_txt in ["RIGHT", "PRAWA", "P"] else -1)
                        for py_wire in [by - hs, by + hs]:
                            wire_bbox = bottom_rect_from_center(px_wire, py_wire, hd, hd)
                            c.create_oval(*wire_bbox, outline="#115e59", fill="#99f6e4", width=1)

                # Klapka serwisowa: konfiguracja OFF pozostaje widoczna jako REF.
                if hatch_enabled or hatch_configured:
                    hatch_margin = max(float(params.get("battery_lipo_hatch_margin", 3.0)), 0.0)
                    hatch_bbox = bottom_rect_from_center(bx, by, bw + 2 * hatch_margin, bl + 2 * hatch_margin)
                    c.create_rectangle(*hatch_bbox, outline="#6b7280" if not hatch_enabled else "#111827", fill="", width=2, dash=(2, 3) if not hatch_enabled else (7, 3))
                    c.create_text(hatch_bbox[2] - 4, hatch_bbox[1] + 3, text="KLAPKA OFF / REF" if not hatch_enabled else "KLAPKA", anchor="ne", font=("Segoe UI", 6, "bold"), fill="#6b7280" if not hatch_enabled else "#111827")

                    lip_gap = max(float(params.get("battery_lipo_hatch_lip_gap", 0.25)), 0.0)
                    lip_bbox = bottom_rect_from_center(
                        bx, by,
                        max(bw + 2 * hatch_margin - 2 * lip_gap, 0.5),
                        max(bl + 2 * hatch_margin - 2 * lip_gap, 0.5)
                    )
                    c.create_rectangle(*lip_bbox, outline="#4b5563", fill="", width=1, dash=(2, 2))

                    if bool(params.get("battery_lipo_hatch_screw_enabled", True)):
                        screw_d = max(float(params.get("battery_lipo_hatch_screw_d", 2.2)), 0.5)
                        screw_x = bx
                        screw_y = by - (bl / 2 + hatch_margin / 2)
                        screw_bbox = bottom_rect_from_center(screw_x, screw_y, screw_d, screw_d)
                        c.create_oval(*screw_bbox, outline="#b91c1c", fill="#fee2e2", width=1)

                # Membrana drukowana na dnie wnęki.
                if bool(params.get("battery_lipo_print_membrane_enabled", False)):
                    membrane_bbox = bottom_rect_from_center(bx, by, bw + 2 * clearance, bl + 2 * clearance)
                    membrane_th = max(float(params.get("battery_lipo_print_membrane_th", 0.2)), 0.0)
                    c.create_rectangle(*membrane_bbox, outline="#2563eb", fill="", width=1, dash=(1, 2))
                    c.create_text(membrane_bbox[0] + 4, membrane_bbox[3] - 3,
                                  text=f"MEMBRANA {membrane_th:g}", anchor="sw", font=("Segoe UI", 5, "bold"), fill="#2563eb")

                # Górne łapki przytrzymujące akumulator.
                if bool(params.get("battery_lipo_top_clips_enabled", False)):
                    clip_w = max(float(params.get("battery_lipo_top_clip_w", 6)), 0.5)
                    clip_d = max(float(params.get("battery_lipo_top_clip_d", 4)), 0.5)
                    for sign_x in [-1, 1]:
                        for sign_y in [-1, 1]:
                            clip_bbox = bottom_rect_from_center(
                                bx + sign_x * (bw / 2 - clip_w / 2),
                                by + sign_y * (bl / 2 - clip_d / 2),
                                clip_w, clip_d
                            )
                            c.create_rectangle(*clip_bbox, outline="#7c3aed", fill="#ddd6fe", width=1)
            except Exception as e:
                c.create_text(16, canvas_h - legend_h - 8, text=f"Błąd podglądu LiPo: {e}", anchor="sw", font=("Segoe UI", 7), fill="#a00000")

        for source_index, source in enumerate(getattr(self, "holes", [])):
            if not source.get("enabled", True):
                continue
            source_wall = str(source.get("wall", "front")).strip().lower()
            expected_bottom_wall = "bottom_inside" if bottom_inside_view else "bottom"
            if source_wall != expected_bottom_wall:
                continue
            x = float(source.get("x", 0))
            y = float(source.get("y", 0))
            w = max(float(source.get("w", 3)), 0.5)
            h = max(float(source.get("h", 3)), 0.5)
            hole_type = str(source.get("type", "rect"))
            if hole_type == "circle":
                h = w
            radius_mm = max(float(source.get("radius", 0)), 0.0)
            hole_rotate = float(source.get("rotate", source.get("rotation", 0.0)) or 0.0)
            feature_mode = str(source.get("feature_mode", source.get("mode", "cut"))).strip().lower()
            is_selected = (
                (selected_hole_index is not None and source_index == selected_hole_index)
                or self.is_hole_index_in_group(source_index, selected_hole_group_id)
            )
            is_inside_hole = source_wall == "bottom_inside"
            layer_kind = preview_layer_kind(source_wall, "bottom")
            feature_style = apply_preview_layer_style(preview_feature_style(feature_mode, is_selected), layer_kind, selected=is_selected)
            if is_inside_hole and not is_selected and not feature_style.get("dash"):
                feature_style["dash"] = (2, 2)
            bbox = draw_px_hole_shape(bsx(x), bsy(y), max(w, 3) * s_bottom, max(h, 3) * s_bottom, hole_type, radius_mm * s_bottom, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"], rotate_deg=-hole_rotate)
            if is_inside_hole:
                guide_w = max(w, 3) * s_bottom
                guide_h = max(h, 3) * s_bottom
                guide_r = radius_mm * s_bottom
                guide_dash = (4, 2)
                draw_px_hole_shape(bsx(x), bsy(y), guide_w, guide_h, hole_type, guide_r, "#ffffff", width=5 if not is_selected else 6, dash=guide_dash, fill="", rotate_deg=-hole_rotate)
                bbox = draw_px_hole_shape(bsx(x), bsy(y), guide_w, guide_h, hole_type, guide_r, "#6d28d9", width=2 if not is_selected else 3, dash=guide_dash, fill="", rotate_deg=-hole_rotate)
                c.create_text(bsx(x), bsy(y) - guide_h / 2 - 8, text="B-IN", anchor="s", font=("Segoe UI", 7, "bold"), fill="#6d28d9")
            compact_wallpaper = bool(source.get("wallpaper_generated") and source.get("wallpaper_compact_preview", True))
            if (not compact_wallpaper) or (selected_hole_index is not None and source_index == selected_hole_index):
                draw_feature_tag(bsx(x), bsy(y), feature_style, selected=is_selected)
            if is_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or (selected_hole_index is not None and source_index == selected_hole_index):
                draw_preview_layer_badge(bbox, layer_kind)
            add_preview_hitbox("hole", {"index": source_index, "drag_axes": [{"field": "x", "dx": 1.0 / s_bottom, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / s_bottom}]}, bbox, f"otwór {source_wall} {source_index + 1}", pad=5)

        for text_index, item in enumerate(getattr(self, "text_items", [])):
            if not item.get("enabled", True):
                continue
            item_wall = self.normalize_text_wall_name(item.get("wall", ""))
            is_inside_text = item_wall == "bottom_inside"
            expected_bottom_wall = "bottom_inside" if bottom_inside_view else "bottom"
            if item_wall != expected_bottom_wall:
                continue
            content = str(item.get("text", "")).strip()
            if not content:
                continue
            tx = float(item.get("x", 0))
            ty = float(item.get("y", 0))
            size_mm = max(float(item.get("size", 6)), 1)
            rotate = float(item.get("rotate", 0))
            align = str(item.get("align", "center"))
            is_selected = (
            (selected_text_index is not None and text_index == selected_text_index)
            or self.is_preview_element_in_multi_selection("text", index=text_index)
        )
            layer_kind = preview_layer_kind(item_wall, "bottom")
            color = preview_layer_text_color(layer_kind, item.get("mode", "raised"), is_selected)
            size_px = max(size_mm * s_bottom, 8)
            px = bsx(tx)
            py = bsy(ty)
            box_points = estimate_preview_text_box(px, py, content, size_px, align)
            rot_points = rotate_preview_points(box_points, px, py, rotate)
            bbox = preview_points_bbox(rot_points)
            c.create_polygon(flatten_preview_points(rot_points), outline=color, fill="", dash=(3, 2), width=2 if is_selected else 1)
            c.create_text(px, py, text=content, fill=color, font=("Segoe UI", max(int(size_px), 8), "bold" if is_selected else "normal"), angle=-rotate, anchor={"left": "w", "right": "e"}.get(align.lower(), "center"))
            draw_preview_layer_badge(bbox, layer_kind)
            add_preview_hitbox("text", {"index": text_index, "drag_axes": [{"field": "x", "dx": 1.0 / s_bottom, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / s_bottom}]}, bbox, f"tekst {item_wall} {text_index + 1}", pad=6)

        c.create_text(bsx(0), bsy(cl / 2) - 14, text="TYŁ / back", font=("Segoe UI", 9, "bold"), fill="#003b73")
        c.create_text(bsx(0), bsy(-cl / 2) + 14, text="PRZÓD / front", font=("Segoe UI", 9, "bold"), fill="#003b73")
        c.create_text(bsx(-cw / 2) + 14, bsy(0), text="LEWA", angle=90, font=("Segoe UI", 8), fill="#003b73")
        c.create_text(bsx(cw / 2) - 14, bsy(0), text="PRAWA", angle=270, font=("Segoe UI", 8), fill="#003b73")

        y_dim = -cl / 2 - 6
        c.create_line(bsx(-cw / 2), bsy(y_dim), bsx(cw / 2), bsy(y_dim), arrow="both")
        c.create_text(bsx(0), bsy(y_dim) + 9, text=f"{cw:g} mm", font=("Segoe UI", 9))
        x_dim = cw / 2 + 10
        c.create_line(bsx(x_dim), bsy(-cl / 2), bsx(x_dim), bsy(cl / 2), arrow="both")
        c.create_text(bsx(x_dim) + 25, bsy(0), text=f"{cl:g} mm", angle=270, font=("Segoe UI", 9))

        legend_y = canvas_h - legend_h + 24
        c.create_line(12, canvas_h - legend_h, canvas_w - 12, canvas_h - legend_h, fill="#cccccc")
        c.create_text(16, legend_y, text=("BOTTOM INSIDE = pełny pakiet dna BODY." if bottom_inside_view else "BOTTOM / spód = zewnętrzna strona dna BODY."), anchor="nw", font=("Segoe UI", 9), fill="#555555")
        draw_full_wall_legend(16, legend_y + 18)
        self.draw_preview_position_hud(canvas_w, canvas_h)
        try:
            self.update_selected_preview_toolbar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    if view_name in ["bottom", "lid_inside"]:
        inside_mode = (view_name == "lid_inside") or lid_inside_preview
        # FIX239D: LID może być pokazany także od środka.
        # FIX238ZO: LID jako czysty pojedynczy rzut pokrywki.
        # Skala liczona od rzeczywistych wymiarów pokrywki/rantu,
        # a nie od pełnej ramki canvasu.
        lid_gap_local = float(params.get("lid_gap", 0))
        lid_style_local = str(params.get("lid_style", "inner_rim"))
        rim_wall_local = float(params.get("lid_rim_wall", 1.6))
        inner_w_lid = max(cw - wall_left - wall_right, 1)
        inner_l_lid = max(cl - wall_front - wall_back, 1)
        if lid_style_local == "outer_skirt":
            lid_outer_w_view = max(cw + 2 * rim_wall_local, 1)
            lid_outer_l_view = max(cl + 2 * rim_wall_local, 1)
        else:
            lid_outer_w_view = max(cw - 2 * lid_gap_local, 1)
            lid_outer_l_view = max(cl - 2 * lid_gap_local, 1)
        rim_outer_w_view = max(inner_w_lid - 2 * lid_gap_local, 1)
        rim_outer_l_view = max(inner_l_lid - 2 * lid_gap_local, 1)
        lid_view_w = max(lid_outer_w_view, rim_outer_w_view, cw * 0.65, 1)
        lid_view_l = max(lid_outer_l_view, rim_outer_l_view, cl * 0.65, 1)
        s_lid = min((panel_w - 54) / max(lid_view_w, 1), (panel_h - 64) / max(lid_view_l, 1)) * zoom_factor
        s_lid = max(s_lid, 0.5)
        lcx = (panel_left + panel_right) / 2 + pan_dx
        lcy = (panel_top + panel_bottom) / 2 + pan_dy + 8

        lid_x_sign = -1.0 if inside_mode else 1.0
        lid_drag_x = (-1.0 if inside_mode else 1.0) / s_lid  # FIX274R: LID outside ma przeciwną orientację X niż LID inside

        def lid_sx(x_mm):
            return lcx + x_mm * lid_x_sign * s_lid

        def lid_sy(y_mm):
            return lcy - y_mm * s_lid

        def lid_box_px(x, y, w, h):
            return (lid_sx(x - w / 2), lid_sy(y + h / 2), lid_sx(x + w / 2), lid_sy(y - h / 2))

        def lid_rounded_rect_points(x, y, w, h, r, steps=8):
            # FIX238ZO: prawdziwy zaokrąglony prostokąt, bez wygładzania typu smooth,
            # bo smooth z 8 punktów robił „jajowatą/mydelniczkową” pokrywkę.
            import math
            r = max(0, min(r, min(w, h) / 2 - 0.01))
            if r <= 0:
                return [
                    lid_sx(x - w / 2), lid_sy(y - h / 2),
                    lid_sx(x + w / 2), lid_sy(y - h / 2),
                    lid_sx(x + w / 2), lid_sy(y + h / 2),
                    lid_sx(x - w / 2), lid_sy(y + h / 2),
                ]
            centers = [
                (x + w / 2 - r, y - h / 2 + r, -90, 0),
                (x + w / 2 - r, y + h / 2 - r, 0, 90),
                (x - w / 2 + r, y + h / 2 - r, 90, 180),
                (x - w / 2 + r, y - h / 2 + r, 180, 270),
            ]
            pts = []
            for cx0, cy0, a0, a1 in centers:
                for i in range(steps + 1):
                    a = math.radians(a0 + (a1 - a0) * i / steps)
                    pts.extend([lid_sx(cx0 + r * math.cos(a)), lid_sy(cy0 + r * math.sin(a))])
            return pts

        def lid_chamfer_rect_points(x, y, w, h, r):
            r = max(0, min(r, min(w, h) / 2 - 0.01))
            return [
                lid_sx(x - w / 2 + r), lid_sy(y - h / 2),
                lid_sx(x + w / 2 - r), lid_sy(y - h / 2),
                lid_sx(x + w / 2), lid_sy(y - h / 2 + r),
                lid_sx(x + w / 2), lid_sy(y + h / 2 - r),
                lid_sx(x + w / 2 - r), lid_sy(y + h / 2),
                lid_sx(x - w / 2 + r), lid_sy(y + h / 2),
                lid_sx(x - w / 2), lid_sy(y + h / 2 - r),
                lid_sx(x - w / 2), lid_sy(y - h / 2 + r),
            ]

        def lid_draw_case_shape(x, y, w, h, style, r, outline, width=2, dash=None, fill=""):
            # FIX191: lokalny obrys pokrywki musi używać skali lid_sx/lid_sy.
            if style == "round" and r > 0:
                c.create_polygon(lid_rounded_rect_points(x, y, w, h, r), outline=outline, fill=fill or "", width=width, smooth=False, dash=dash)
            elif style == "chamfer" and r > 0:
                c.create_polygon(lid_chamfer_rect_points(x, y, w, h, r), outline=outline, fill=fill or "", width=width, dash=dash)
            else:
                c.create_rectangle(*lid_box_px(x, y, w, h), outline=outline, fill=fill or "", width=width, dash=dash)

        def lid_dim_text(x, y, text, anchor="center", color="#0f172a"):
            c.create_text(x + 1, y + 1, text=text, anchor=anchor, font=("Segoe UI", 8, "bold"), fill="#ffffff")
            c.create_text(x, y, text=text, anchor=anchor, font=("Segoe UI", 8, "bold"), fill=color)

        def lid_dim_line(x1, y1, x2, y2, text, tx, ty, anchor="center", color="#0f766e"):
            c.create_line(x1, y1, x2, y2, fill=color, width=1, arrow="both")
            lid_dim_text(tx, ty, text, anchor=anchor, color=color)

        def lid_inside_edge_note(cx_mm, cy_mm, w_mm, h_mm, label, color="#334155"):
            left = cx_mm - w_mm / 2 + lid_outer_w_view / 2
            right = lid_outer_w_view / 2 - (cx_mm + w_mm / 2)
            front = cy_mm - h_mm / 2 + lid_outer_l_view / 2
            back = lid_outer_l_view / 2 - (cy_mm + h_mm / 2)
            lid_dim_text(
                lid_sx(cx_mm),
                lid_sy(cy_mm) - max(h_mm * s_lid / 2, 8) - 10,
                f"{label}: X={cx_mm:g} Y={cy_mm:g} | L/P={left:g}/{right:g} F/B={front:g}/{back:g} mm",
                anchor="s",
                color=color,
            )

        def draw_lid_inside_dimensions():
            if not inside_mode:
                return
            dim_color = "#0f766e"
            x_bottom = -lid_outer_l_view / 2 - 7
            y_right = lid_outer_w_view / 2 + 8
            lid_dim_line(
                lid_sx(-lid_outer_w_view / 2), lid_sy(x_bottom),
                lid_sx(lid_outer_w_view / 2), lid_sy(x_bottom),
                f"LID W {lid_outer_w_view:g} mm",
                lid_sx(0), lid_sy(x_bottom) + 11,
                color=dim_color,
            )
            lid_dim_line(
                lid_sx(y_right), lid_sy(-lid_outer_l_view / 2),
                lid_sx(y_right), lid_sy(lid_outer_l_view / 2),
                f"LID L {lid_outer_l_view:g} mm",
                lid_sx(y_right) + 25, lid_sy(0),
                color=dim_color,
            )
            if show_rim:
                lid_dim_text(
                    lid_sx(0),
                    lid_sy(0) + 16,
                    f"rant zewn. {rim_outer_w_view:g} x {rim_outer_l_view:g} mm | ścianka rantu {rim_wall_local:g} mm | luz {lid_gap_local:g} mm",
                    color="#166534",
                )
                try:
                    rim_inner_w = max(rim_outer_w_view - 2 * rim_wall_local, 1)
                    rim_inner_l = max(rim_outer_l_view - 2 * rim_wall_local, 1)
                    lid_dim_text(
                        lid_sx(0),
                        lid_sy(0) + 30,
                        f"światło rantu ok. {rim_inner_w:g} x {rim_inner_l:g} mm",
                        color="#166534",
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


        lid_inside_dimension_rows = []

        def lid_inside_edge_note(cx_mm, cy_mm, w_mm, h_mm, label, color="#334155", kind="", index=-1):
            # FIX278W1714V: kind/index muszą być jawnie przekazane. W1714U
            # odwoływał się tu do nieistniejących zmiennych lokalnych, co po
            # przełączeniu na LID inside kończyło podgląd błędem NameError.
            left = cx_mm - w_mm / 2 + lid_outer_w_view / 2
            right = lid_outer_w_view / 2 - (cx_mm + w_mm / 2)
            front = cy_mm - h_mm / 2 + lid_outer_l_view / 2
            back = lid_outer_l_view / 2 - (cy_mm + h_mm / 2)
            lid_inside_dimension_rows.append({
                "label": str(label),
                "cx": float(cx_mm),
                "cy": float(cy_mm),
                "w": float(w_mm),
                "h": float(h_mm),
                "left": float(left),
                "right": float(right),
                "front": float(front),
                "back": float(back),
                "color": color,
                "kind": str(kind or "").lower(),
                "index": int(index) if str(index).lstrip("-").isdigit() else -1,
            })

        def draw_lid_inside_dimensions():
            if not inside_mode:
                if not dimension_layer_enabled(
                    self,
                    "lid",
                    relevant_kinds=("lid", "hole", "text", "display", "display_bezel", "lid_post"),
                ):
                    return
                dim_color = "#0f766e"
                x_bottom = -lid_outer_l_view / 2 - 7
                y_right = lid_outer_w_view / 2 + 8
                lid_dim_line(
                    lid_sx(-lid_outer_w_view / 2), lid_sy(x_bottom),
                    lid_sx(lid_outer_w_view / 2), lid_sy(x_bottom),
                    f"LID W {lid_outer_w_view:g} mm",
                    lid_sx(0), lid_sy(x_bottom) + 11,
                    color=dim_color,
                )
                lid_dim_line(
                    lid_sx(y_right), lid_sy(-lid_outer_l_view / 2),
                    lid_sx(y_right), lid_sy(lid_outer_l_view / 2),
                    f"LID L {lid_outer_l_view:g} mm",
                    lid_sx(y_right) + 25, lid_sy(0),
                    color=dim_color,
                )
                return
            if not dimension_layer_enabled(
                self,
                "lid_inside",
                relevant_kinds=("lid", "hole", "text", "display", "display_bezel", "lid_post"),
            ):
                return
            try:
                if hasattr(self, "preview_lid_inside_dimensions_enabled_var") and not bool(self.preview_lid_inside_dimensions_enabled_var.get()):
                    return
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            dim_color = "#0f766e"
            warn_color = "#dc2626"
            guide_color = "#64748b"

            def fmt_mm(value):
                try:
                    value = float(value)
                except Exception:
                    return "?"
                text = f"{value:.1f}"
                return text[:-2] if text.endswith(".0") else text

            def clearance_color(*values):
                try:
                    return warn_color if min(float(v) for v in values) < 1.0 else dim_color
                except Exception:
                    return dim_color

            x_bottom = -lid_outer_l_view / 2 - 7
            y_right = lid_outer_w_view / 2 + 8
            lid_dim_line(
                lid_sx(-lid_outer_w_view / 2), lid_sy(x_bottom),
                lid_sx(lid_outer_w_view / 2), lid_sy(x_bottom),
                f"LID W {fmt_mm(lid_outer_w_view)} mm",
                lid_sx(0), lid_sy(x_bottom) + 11,
                color=dim_color,
            )
            lid_dim_line(
                lid_sx(y_right), lid_sy(-lid_outer_l_view / 2),
                lid_sx(y_right), lid_sy(lid_outer_l_view / 2),
                f"LID L {fmt_mm(lid_outer_l_view)} mm",
                lid_sx(y_right) + 25, lid_sy(0),
                color=dim_color,
            )
            if show_rim:
                lid_dim_text(
                    lid_sx(0),
                    lid_sy(0) + 16,
                    f"rant zewn. {fmt_mm(rim_outer_w_view)} x {fmt_mm(rim_outer_l_view)} mm | ścianka {fmt_mm(rim_wall_local)} mm | luz {fmt_mm(lid_gap_local)} mm",
                    color="#166534",
                )
                try:
                    rim_inner_w = max(rim_outer_w_view - 2 * rim_wall_local, 1)
                    rim_inner_l = max(rim_outer_l_view - 2 * rim_wall_local, 1)
                    lid_dim_text(
                        lid_sx(0),
                        lid_sy(0) + 30,
                        f"światło rantu ok. {fmt_mm(rim_inner_w)} x {fmt_mm(rim_inner_l)} mm",
                        color="#166534",
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            rows = list(lid_inside_dimension_rows)
            if not rows:
                return

            # FIX278W1714W: lokalny tag nakładki LID inside. W1714V używał
            # nazwy overlay_canvas_tag bez jej zdefiniowania, przez co rysowanie
            # pierwszego wiersza tabeli kończyło się NameError.
            overlay_canvas_tag = "dimension_overlay_lid_inside"

            table_x = max(lid_card[0] + 8, min(canvas_w - 350, lid_card[2] + 16))
            table_y = max(46, lid_card[1] + 8)
            table_w = 330
            row_h = 17
            visible_rows = rows[:8]
            table_h = 42 + row_h * len(visible_rows) + (18 if len(rows) > len(visible_rows) else 0)
            if table_x + table_w > canvas_w - 12:
                table_x = max(12, canvas_w - table_w - 12)
                table_y = min(canvas_h - table_h - 24, max(46, lid_card[3] + 12))
            table_y = max(42, table_y)
            c.create_rectangle(table_x + 2, table_y + 2, table_x + table_w + 2, table_y + table_h + 2, outline="", fill="#dbeafe", tags=(overlay_canvas_tag,))
            c.create_rectangle(table_x, table_y, table_x + table_w, table_y + table_h, outline="#2563eb", fill="#f8fbff", width=1, tags=(overlay_canvas_tag,))
            c.create_text(table_x + 8, table_y + 6, text="WYMIARY LID INSIDE", anchor="nw", font=("Segoe UI", 8, "bold"), fill="#1d4ed8", tags=(overlay_canvas_tag,))
            c.create_text(table_x + 8, table_y + 22, text="element | X/Y środka | L/P | przód/tył [mm]", anchor="nw", font=("Segoe UI", 7), fill="#475569", tags=(overlay_canvas_tag,))
            for idx, row in enumerate(visible_rows):
                y = table_y + 40 + idx * row_h
                color = clearance_color(row["left"], row["right"], row["front"], row["back"])
                label = row["label"]
                if len(label) > 12:
                    label = label[:11] + "…"
                text = (
                    f"{label}: X{fmt_mm(row['cx'])} Y{fmt_mm(row['cy'])} | "
                    f"{fmt_mm(row['left'])}/{fmt_mm(row['right'])} | "
                    f"{fmt_mm(row['front'])}/{fmt_mm(row['back'])}"
                )
                c.create_text(table_x + 8, y, text=text, anchor="nw", font=("Segoe UI", 7, "bold" if color == warn_color else "normal"), fill=color, tags=(overlay_canvas_tag,))
                px = lid_sx(row["cx"])
                py = lid_sy(row["cy"])
                c.create_oval(px - 2, py - 2, px + 2, py + 2, outline=color, fill=color, width=1)
                if idx < 4:
                    c.create_oval(px - 4, py - 4, px + 4, py + 4, outline=color, width=1)
            if len(rows) > len(visible_rows):
                c.create_text(
                    table_x + 8,
                    table_y + 40 + len(visible_rows) * row_h + 2,
                    text=f"+ {len(rows) - len(visible_rows)} kolejnych elementów; użyj Liniał/A-B dla szczegółów",
                    anchor="nw",
                    font=("Segoe UI", 7),
                    fill="#64748b",
                    tags=(overlay_canvas_tag,),
                )

        lid_mode_label = "od środka" if inside_mode else "od góry"
        c.create_text(12, 12, text=f"CaseLab 3D — pojedynczy rzut LID / pokrywka ({lid_mode_label})", anchor="nw", font=("Segoe UI", 11, "bold"))
        c.create_text(canvas_w - 12, 12, text="kółko = zoom, środkowy przycisk = przesuwanie widoku", anchor="ne", font=("Segoe UI", 8), fill="#555555")
        c.create_text(12, 34, text=f"Pokrywka: {lid_outer_w_view:g} x {lid_outer_l_view:g} mm | styl: {lid_style_local} | widok: {lid_mode_label}", anchor="nw", font=("Segoe UI", 9))

        lid_area_selected = is_preview_selected("lid_area", area="lid_top") or is_preview_selected("preview_view", view="lid")
        outer_bbox = lid_box_px(0, 0, lid_outer_w_view, lid_outer_l_view)
        tight_pad = 10
        lid_card = (
            max(panel_left, outer_bbox[0] - tight_pad),
            max(panel_top, outer_bbox[1] - tight_pad),
            min(panel_right, outer_bbox[2] + tight_pad),
            min(panel_bottom, outer_bbox[3] + tight_pad),
        )
        lid_locked = bool(self.get_preview_side_locked("lid"))
        lid_lock_color = "#d97706"
        c.create_rectangle(*lid_card, outline=(lid_lock_color if lid_locked else "#9ec9ff"), fill=("#fff7ed" if lid_locked else "#ffffff"), width=(4 if lid_locked else 1))
        add_preview_hitbox("preview_view", {"view": "lid", "locked": lid_locked}, lid_card, "widok LID / pokrywka", pad=0)
        c.create_text(lid_card[0] + 6, lid_card[1] + 4, text=("LID / środek" if inside_mode else "LID / pokrywka") + ("  |  LOCK" if lid_locked else ""), anchor="nw", font=("Segoe UI", 8, "bold"), fill=(lid_lock_color if lid_locked else "#0057b8"))

        lid_draw_case_shape(0, 0, lid_outer_w_view, lid_outer_l_view, corner_style, max(corner_r - lid_gap_local, 0), "#0057b8", width=3, fill="#f8fbff")
        c.create_text(lid_sx(0), lid_sy(lid_outer_l_view / 2) - 14, text="TYŁ / back", font=("Segoe UI", 9, "bold"), fill="#0057b8")
        c.create_text(lid_sx(0), lid_sy(-lid_outer_l_view / 2) + 14, text="PRZÓD / front", font=("Segoe UI", 9, "bold"), fill="#0057b8")

        show_rim = not hasattr(self, "show_lid_rim_preview") or bool(self.show_lid_rim_preview.get())
        show_mount = not hasattr(self, "show_lid_mount_preview") or bool(self.show_lid_mount_preview.get())
        show_snaps = hasattr(self, "show_lid_snap_preview") and bool(self.show_lid_snap_preview.get())
        show_edge = hasattr(self, "show_lid_edge_preview") and bool(self.show_lid_edge_preview.get())
        if show_rim:
            rim_w = rim_outer_w_view
            rim_l = rim_outer_l_view
            lid_draw_case_shape(0, 0, rim_w, rim_l, corner_style, max(corner_r - wall_front - lid_gap_local, 0), "#2f7d32", width=2, dash=(4, 2))
            try:
                rim_inner_w = max(rim_w - 2 * rim_wall_local, 1)
                rim_inner_l = max(rim_l - 2 * rim_wall_local, 1)
                lid_draw_case_shape(0, 0, rim_inner_w, rim_inner_l, corner_style, max(corner_r - wall_front - lid_gap_local - rim_wall_local, 0), "#6aa56a", width=1, dash=(2, 2))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            c.create_text(lid_sx(0), lid_sy(0), text=("rant od środka" if inside_mode else "rant pokrywki"), fill="#2f7d32", font=("Segoe UI", 8))
        if show_mount:
            try:
                # FIX191: rzut BOTTOM/LID pokazuje punkty mocowania pokrywki niezależnie od starego pola lid_mode.
                mount_enabled = bool(params.get("lid_mount_holes", True)) or bool(params.get("lid_posts", False))
                if mount_enabled:
                    screw_y = max(cl / 2 - float(params.get("post_offset", 8)), 0)
                    screw_x = max(cw / 2 - float(params.get("post_offset", 8)), 0)
                    d = max(float(params.get("post_d", 6)), 3)
                    hole_d = max(float(params.get("post_hole_d", 3.0)), 1.0)

                    corner_defaults = {"FL": (-screw_x, -screw_y), "FR": (screw_x, -screw_y), "BL": (-screw_x, screw_y), "BR": (screw_x, screw_y)}
                    enabled_map = {"FL": params.get("post_enabled_fl", True), "FR": params.get("post_enabled_fr", True), "BL": params.get("post_enabled_bl", True), "BR": params.get("post_enabled_br", True)}
                    for post_id, cid in (("FL", "fl"), ("FR", "fr"), ("BL", "bl"), ("BR", "br")):
                        if not enabled_map[post_id]:
                            continue
                        dx0, dy0 = corner_defaults[post_id]
                        pxm = float(params.get(f"lid_post_{cid}_x", dx0)); pym = float(params.get(f"lid_post_{cid}_y", dy0))
                        hxm = float(params.get(f"lid_hole_{cid}_x", dx0)); hym = float(params.get(f"lid_hole_{cid}_y", dy0))
                        r = max(float(params.get("lid_post_d", d)), 1.0) / 2
                        hr = max(float(params.get("body_post_hole_d", hole_d)), 0.8) / 2
                        if bool(params.get("lid_posts", False)):
                            pb = (lid_sx(pxm-r), lid_sy(pym+r), lid_sx(pxm+r), lid_sy(pym-r))
                            post_target = f"lid_post_{cid}"
                            post_locked = post_target in getattr(self, "preview_locked_display_targets", set())
                            c.create_oval(*pb, outline=("#dc2626" if post_locked else "#a06a00"), width=(4 if post_locked else 2))
                            add_preview_hitbox("display", {"target": post_target, "locked": post_locked, "drag_axes": [{"field": f"lid_post_{cid}_x", "dx": lid_drag_x, "dy": 0.0}, {"field": f"lid_post_{cid}_y", "dx": 0.0, "dy": -1.0/s_lid}]}, pb, f"słupek LID {post_id}", pad=6)
                        if bool(params.get("lid_mount_holes", True)):
                            hb = (lid_sx(hxm-hr), lid_sy(hym+hr), lid_sx(hxm+hr), lid_sy(hym-hr))
                            hole_target = f"lid_hole_{cid}"
                            hole_locked = hole_target in getattr(self, "preview_locked_display_targets", set())
                            c.create_oval(*hb, outline=("#dc2626" if hole_locked else "#d00000"), fill="#fff0f0", width=(4 if hole_locked else 2))
                            add_preview_hitbox("display", {"target": hole_target, "locked": hole_locked, "drag_axes": [{"field": f"lid_hole_{cid}_x", "dx": lid_drag_x, "dy": 0.0}, {"field": f"lid_hole_{cid}_y", "dx": 0.0, "dy": -1.0/s_lid}]}, hb, f"otwór LID {post_id}", pad=6)
                            if inside_mode:
                                lid_inside_edge_note(hxm, hym, hr * 2, hr * 2, f"{post_id} Ø{hr * 2:g}", "#dc2626")
                        c.create_text(lid_sx((pxm+hxm)/2), lid_sy((pym+hym)/2) - max(r,hr)*s_lid - 4, text=post_id, anchor="s", font=("Segoe UI", 6), fill="#5b3a00")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if show_edge:
            edge_gap = max(lid_gap_local + 1.5, 0)
            edge_w = max(cw - 2 * edge_gap, 1)
            edge_l = max(cl - 2 * edge_gap, 1)
            lid_draw_case_shape(0, 0, edge_w, edge_l, corner_style, max(corner_r - edge_gap, 0), "#008a2e", width=1, dash=(3, 2))
        if show_snaps and bool(params.get("lid_snaps", params.get("lid_snap_enabled", False))):
            snap_w = max(float(params.get("lid_snap_w", 8)), 2)
            snap_l = max(float(params.get("lid_snap_l", 3)), 2)
            snap_off = max(float(params.get("lid_snap_offset", 10)), 0)
            for sym in [-(cl / 2 - snap_off), (cl / 2 - snap_off)]:
                c.create_rectangle(*lid_box_px(0, sym, snap_w, snap_l), outline="#008a2e", width=1, dash=(2, 2))
            for sxm in [-(cw / 2 - snap_off), (cw / 2 - snap_off)]:
                c.create_rectangle(*lid_box_px(sxm, 0, snap_l, snap_w), outline="#008a2e", width=1, dash=(2, 2))

        # Z57: footprint rzeczywistej kieszeni odbiorczej 0° TFT.
        # W widoku zewnętrznym jako linie ukryte, w LID inside jako pełny obrys.
        from caselab_ui.preview.lid_inside_tft_zero_overlay import (
            draw_lid_inside_tft_zero_pocket_overlay,
        )
        draw_lid_inside_tft_zero_pocket_overlay(
            self,
            c,
            params,
            lid_sx,
            lid_sy,
            s_lid,
            lid_drag_x,
            add_preview_hitbox,
            is_preview_selected,
            inside_mode=inside_mode,
        )

        if str(params.get("lid_mode", "classic") or "classic") == "tilting_tft" and bool(params.get("tilting_display_enabled", False)):
            try:
                disp_x = float(params.get("lid_display_x", 0))
                disp_y = float(params.get("lid_display_y", 0))
                win_w = float(params.get("tilting_display_window_w", params.get("lid_display_window_w", 0)))
                win_h = float(params.get("tilting_display_window_h", params.get("lid_display_window_h", 0)))
                panel_w = max(float(params.get("tilting_display_panel_w", win_w + 8)), float(params.get("lid_display_pocket_w", win_w)) + 3.2)
                panel_h = max(float(params.get("tilting_display_panel_h", win_h + 8)), float(params.get("lid_display_pocket_h", win_h)) + 3.2)
                pocket_w = max(float(params.get("tilting_display_source_module_w", 0) or 0), float(params.get("lid_display_pocket_w", win_w) or win_w), win_w)
                pocket_h = max(float(params.get("tilting_display_source_module_h", 0) or 0), float(params.get("lid_display_pocket_h", win_h) or win_h), win_h)
                cable_w = max(float(params.get("tilting_display_cable_slot_w", 8.0) or 8.0), 1.0)
                mount_actual = str(params.get("tilting_display_mount_actual", "retainer") or "retainer")
                ret_screw_d = max(float(params.get("tilting_display_retainer_screw_d", 2.0) or 2.0), 1.2)
                ret_boss_d = max(ret_screw_d + 3.2, 5.0)
                ret_pocket_w = pocket_w + 0.70
                ret_pocket_h = pocket_h + 0.70
                ret_boss_x = ret_pocket_w/2.0 + 1.0 + ret_boss_d/2.0
                ret_boss_y = ret_pocket_h/2.0 + 1.0 + ret_boss_d/2.0
                angle_deg = max(0.0, min(90.0, float(params.get("tilting_display_angle_deg", 0.0) or 0.0)))
                display_mode = str(params.get("tilting_display_mode", "raised") or "raised").strip().lower()
                flap_is_raised = (
                    not inside_mode
                    and angle_deg > 0.05
                    and display_mode not in {"closed", "zamkniety", "zamknięty", "off", "wylaczony", "wyłączony"}
                )
                hinge_y = disp_y - panel_h / 2
                plan_factor = max(0.06, math.cos(math.radians(angle_deg))) if flap_is_raised else 1.0
                panel_draw_h = panel_h * plan_factor
                panel_draw_y = hinge_y + panel_draw_h / 2
                win_draw_h = win_h * plan_factor
                win_draw_y = hinge_y + (disp_y - hinge_y) * plan_factor
                rest_box = lid_box_px(disp_x, disp_y, panel_w, panel_h)
                panel_box = lid_box_px(disp_x, panel_draw_y, panel_w, panel_draw_h)
                win_box = lid_box_px(disp_x, win_draw_y, win_w, win_draw_h)
                pocket_box = lid_box_px(disp_x, disp_y, pocket_w, pocket_h)
                if flap_is_raised:
                    c.create_rectangle(*rest_box, outline="#7b5ea7", width=1, dash=(5,3))
                flap_selected = bool(is_preview_selected("display", target="tilting_display_flap"))
                flap_locked = "tilting_display_flap" in getattr(self, "preview_locked_display_targets", set())
                flap_color = "#dc2626" if flap_locked else ("#0f766e" if flap_selected else "#1261a0")
                c.create_rectangle(*panel_box, outline=flap_color, fill=("" if inside_mode else "#eef6ff"), width=(4 if (flap_selected or flap_locked) else 3))
                _flap_drag = [
                    {"field": "lid_display_x", "dx": lid_drag_x, "dy": 0.0},
                    {"field": "lid_display_y", "dx": 0.0, "dy": -1.0 / max(s_lid, 1e-9)},
                ]
                add_preview_hitbox(
                    "display", {"target": "tilting_display_flap", "locked": flap_locked, "drag_axes": _flap_drag},
                    tuple(panel_box), "klapka ruchomego TFT", pad=4,
                )
                add_preview_hitbox(
                    "display", {"target": "tilting_display_flap", "locked": flap_locked, "drag_axes": _flap_drag},
                    tuple(win_box), "ekran ruchomego TFT", pad=5,
                )
                c.create_rectangle(*pocket_box, outline="#7b5ea7", width=1, dash=(3,2))
                c.create_rectangle(*win_box, outline="#003049", width=2)
                pocket_bottom_y = disp_y - pocket_h / 2
                c.create_rectangle(lid_sx(disp_x-cable_w/2), lid_sy(pocket_bottom_y), lid_sx(disp_x+cable_w/2), lid_sy(hinge_y), outline="#c06a00", width=1, dash=(2,2))
                c.create_line(lid_sx(disp_x-panel_w/2), lid_sy(hinge_y), lid_sx(disp_x+panel_w/2), lid_sy(hinge_y), fill="#ff7a00", width=4)
                if mount_actual == "retainer":
                    rr = max(abs(lid_sx(ret_screw_d/2)-lid_sx(0)), 2)
                    for sx in (-1,1):
                        for sy in (-1,1):
                            boss_y = disp_y + sy*ret_boss_y
                            if flap_is_raised:
                                boss_y = hinge_y + (boss_y - hinge_y) * plan_factor
                            cx = lid_sx(disp_x + sx*ret_boss_x); cy = lid_sy(boss_y)
                            c.create_oval(cx-rr,cy-rr,cx+rr,cy+rr,outline="#7b2cbf",width=2)
                flap_label = (
                    f"KLAPKA TFT {angle_deg:g}°"
                    if flap_is_raised else
                    ("KLAPKA TFT — OBRYS 0°" if inside_mode else "KLAPKA TFT 0°")
                )
                c.create_text((panel_box[0]+panel_box[2])/2, panel_box[1]+5, text=flap_label, anchor="n", font=("Segoe UI",7,"bold"), fill="#1261a0")
                c.create_text((win_box[0]+win_box[2])/2, (win_box[1]+win_box[3])/2, text="WYCIĘCIE EKRANU", font=("Segoe UI",6,"bold"), fill="#003049")
                c.create_text((panel_box[0]+panel_box[2])/2, panel_box[3]+8, text=("DOCISK TFT" if mount_actual=="retainer" else "ŚRUBY TFT"), anchor="n", font=("Segoe UI",6,"bold"), fill="#7b2cbf")
                c.create_text(lid_sx(disp_x), lid_sy(hinge_y)-4, text="OŚ ZAWIASU", anchor="s", font=("Segoe UI",6,"bold"), fill="#ff7a00")
                if flap_is_raised:
                    c.create_text(rest_box[2]-3, rest_box[1]+3, text="OBRYS 0°", anchor="ne", font=("Segoe UI",6,"bold"), fill="#7b5ea7")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        elif bool(params.get("lid_display_enabled", False)):
            try:
                locked_display_targets = getattr(self, "preview_locked_display_targets", set())
                display_lock_color = "#dc2626"
                disp_x = float(params.get("lid_display_x", 0))
                disp_y = float(params.get("lid_display_y", 0))
                frame_x = float(params.get("lid_display_frame_x", disp_x))
                frame_y = float(params.get("lid_display_frame_y", disp_y))
                posts_x = float(params.get("lid_display_posts_x", disp_x))
                posts_y = float(params.get("lid_display_posts_y", disp_y))
                pocket_w = float(params.get("lid_display_pocket_w", 30))
                pocket_h = float(params.get("lid_display_pocket_h", 20))
                win_w = float(params.get("lid_display_window_w", pocket_w))
                win_h = float(params.get("lid_display_window_h", pocket_h))
                pocket_box = lid_box_px(frame_x, frame_y, pocket_w, pocket_h)
                frame_locked = "lid_display_frame" in locked_display_targets
                c.create_rectangle(*pocket_box, outline=(display_lock_color if frame_locked else "#7b2cbf"), width=(4 if frame_locked else 2), dash=(4, 2))
                c.create_text(pocket_box[0] + 4, pocket_box[1] + 4, text="KIESZEŃ" + ("  LOCK" if frame_locked else ""), anchor="nw", font=("Segoe UI", 6, "bold"), fill=(display_lock_color if frame_locked else "#7b2cbf"))
                if bool(params.get("lid_display_window_enabled", True)):
                    win_box = lid_box_px(disp_x, disp_y, win_w, win_h)
                    window_locked = "lid_display_window" in locked_display_targets
                    c.create_rectangle(*win_box, outline=(display_lock_color if window_locked else "#d00000"), width=(4 if window_locked else 2))
                    c.create_text((win_box[0] + win_box[2]) / 2, (win_box[1] + win_box[3]) / 2, text="LCD" + ("\nLOCK" if window_locked else ""), anchor="center", font=("Segoe UI", 7, "bold"), fill=(display_lock_color if window_locked else "#d00000"))
                    if inside_mode:
                        lid_inside_edge_note(disp_x, disp_y, win_w, win_h, f"LCD {win_w:g}x{win_h:g}", "#b91c1c")
                # FIX278Q: wciskana ramka wyświetlacza także w pojedynczym,
                # powiększonym rzucie LID. Zachowuje ten sam wygląd,
                # zaznaczanie i przesuwanie co ramka w rzucie zbiorczym.
                if bool(params.get("lid_display_bezel_enabled", False)):
                    bezel_x = float(params.get("lid_display_bezel_x", disp_x))
                    bezel_y = float(params.get("lid_display_bezel_y", disp_y))
                    bezel_outer_w = max(float(params.get("lid_display_bezel_outer_w", win_w + 8.0)), 0.2)
                    bezel_outer_h = max(float(params.get("lid_display_bezel_outer_h", win_h + 8.0)), 0.2)
                    bezel_inner_w = max(float(params.get("lid_display_bezel_window_w", win_w + 0.4)), 0.1)
                    bezel_inner_h = max(float(params.get("lid_display_bezel_window_h", win_h + 0.4)), 0.1)
                    bezel_fit = max(float(params.get("lid_display_bezel_fit_clearance", 0.2)), 0.0)
                    bezel_sleeve_w = max(win_w - 2.0 * bezel_fit, 0.2)
                    bezel_sleeve_h = max(win_h - 2.0 * bezel_fit, 0.2)
                    bezel_r = max(float(params.get("lid_display_bezel_corner_r", 2.0)), 0.0)
                    bezel_selected = is_preview_selected("display", target="lid_display_bezel")
                    bezel_locked = "lid_display_bezel" in locked_display_targets
                    bezel_color = display_lock_color if bezel_locked else ("#ff7a00" if bezel_selected else "#e36b00")
                    bezel_width = 5 if bezel_locked else (4 if bezel_selected else 3)

                    lid_draw_case_shape(
                        bezel_x, bezel_y, bezel_outer_w, bezel_outer_h,
                        "round" if bezel_r > 0 else "sharp", bezel_r,
                        bezel_color, width=bezel_width
                    )
                    lid_draw_case_shape(
                        bezel_x, bezel_y, bezel_inner_w, bezel_inner_h,
                        "round" if bezel_r > 0 else "sharp",
                        min(bezel_r, max(min(bezel_inner_w, bezel_inner_h) / 2 - 0.01, 0)),
                        bezel_color, width=2
                    )
                    lid_draw_case_shape(
                        bezel_x, bezel_y, bezel_sleeve_w, bezel_sleeve_h,
                        "round" if bezel_r > 0 else "sharp",
                        min(bezel_r, max(min(bezel_sleeve_w, bezel_sleeve_h) / 2 - 0.01, 0)),
                        "#8a2be2", width=2, dash=(4, 2)
                    )
                    bezel_bbox = lid_box_px(bezel_x, bezel_y, bezel_outer_w, bezel_outer_h)
                    c.create_text(
                        (bezel_bbox[0] + bezel_bbox[2]) / 2, bezel_bbox[1] - 6,
                        text="RAMKA WCISKANA" + ("  LOCK" if bezel_locked else ""), anchor="s",
                        font=("Segoe UI", 7, "bold"), fill=bezel_color
                    )
                    add_preview_hitbox(
                        "display",
                        {
                            "target": "lid_display_bezel",
                            "locked": bezel_locked,
                            "drag_axes": [
                                {"field": "lid_display_bezel_x", "dx": lid_drag_x, "dy": 0.0},
                                {"field": "lid_display_bezel_y", "dx": 0.0, "dy": -1.0 / s_lid},
                            ],
                        },
                        bezel_bbox, "wciskana ramka wyświetlacza", pad=6
                    )

                if bool(params.get("lid_display_posts_enabled", True)):
                    spx = float(params.get("lid_display_screw_spacing_x", params.get("lid_display_post_spacing_x", max(pocket_w + 8, 30))))
                    spy = float(params.get("lid_display_screw_spacing_y", params.get("lid_display_post_spacing_y", max(pocket_h + 8, 18))))
                    pd = max(float(params.get("lid_display_post_d", 4.5)), 1.5)
                    sd = max(float(params.get("lid_display_screw_d", 2.0)), 0.8)
                    for dxp in [-spx / 2, spx / 2]:
                        for dyp in [-spy / 2, spy / 2]:
                            cxp = posts_x + dxp
                            cyp = posts_y + dyp
                            c.create_oval(lid_sx(cxp - pd/2), lid_sy(cyp + pd/2), lid_sx(cxp + pd/2), lid_sy(cyp - pd/2), outline="#7b2cbf", width=1)
                            c.create_oval(lid_sx(cxp - sd/2), lid_sy(cyp + sd/2), lid_sx(cxp + sd/2), lid_sy(cyp - sd/2), outline="#d00000", fill="#fff0f0", width=1)
                            if inside_mode:
                                lid_inside_edge_note(cxp, cyp, pd, pd, f"LCD sł. Ø{pd:g}", "#7b2cbf")

                for target, bbox, label, fx, fy in [
                    ("lid_display_window", lid_box_px(disp_x, disp_y, max(win_w, 1), max(win_h, 1)), "okno wyświetlacza", "lid_display_x", "lid_display_y"),
                    ("lid_display_frame", lid_box_px(frame_x, frame_y, max(pocket_w, 1), max(pocket_h, 1)), "ramka / kieszeń wyświetlacza", "lid_display_frame_x", "lid_display_frame_y"),
                ]:
                    selected = is_preview_selected("display", target=target)
                    target_locked = target in locked_display_targets
                    if selected or target_locked:
                        c.create_rectangle(*bbox, outline=(display_lock_color if target_locked else "#d00000"), width=(4 if target_locked else 3), dash=(3, 2))
                    add_preview_hitbox("display", {"target": target, "locked": target_locked, "drag_axes": [{"field": fx, "dx": lid_drag_x, "dy": 0.0}, {"field": fy, "dx": 0.0, "dy": -1.0 / s_lid}]}, bbox, label, pad=5)
                if bool(params.get("lid_display_posts_enabled", True)) and spx > 0 and spy > 0:
                    for dxp in [-spx / 2, spx / 2]:
                        for dyp in [-spy / 2, spy / 2]:
                            post_bbox = lid_box_px(posts_x + dxp, posts_y + dyp, max(pd, 3.0), max(pd, 3.0))
                            posts_locked = "lid_display_posts" in locked_display_targets
                            if posts_locked:
                                c.create_rectangle(*post_bbox, outline=display_lock_color, width=3, dash=(2, 2))
                            add_preview_hitbox("display", {"target": "lid_display_posts", "locked": posts_locked, "drag_axes": [{"field": "lid_display_posts_x", "dx": lid_drag_x, "dy": 0.0}, {"field": "lid_display_posts_y", "dx": 0.0, "dy": -1.0 / s_lid}]}, post_bbox, "słupki wyświetlacza", pad=5)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # Z59: pojedynczy rzut LID/LID inside pokazuje tę samą wnękę USB-C.
        # Na stronie zewnętrznej jest to linia ukryta; od środka pełny footprint.
        from caselab_ui.preview.lid_inside_usb_overlay import (
            draw_lid_inside_usb_pocket_overlay,
        )

        draw_lid_inside_usb_pocket_overlay(
            self,
            c,
            params,
            lid_sx,
            lid_sy,
            s_lid,
            lid_drag_x,
            add_preview_hitbox,
            is_preview_selected,
            inside_mode=inside_mode,
        )

        target_lid_walls = {"lid_inside"} if inside_mode else {"lid"}
        for hole_index, original_hole in enumerate(self.holes):
            hole = dict(original_hole)
            hole_wall = str(hole.get("wall", "front")).lower()
            if not hole.get("enabled", True):
                continue

            feature_mode = normalize_feature_mode(hole.get("feature_mode", hole.get("mode", "cut")))

            # FIX278W1714Y:
            # Otwór przelotowy w dachu LID jest fizycznie widoczny z obu stron.
            # Wcześniej rzut „LID inside” pokazywał wyłącznie elementy zapisane
            # jako lid_inside, dlatego otwory typu cut przypisane do zwykłego
            # lid znikały od spodu. Wgłębienia i wypukłości nadal pozostają
            # widoczne tylko po stronie, do której zostały przypisane.
            same_surface = hole_wall in target_lid_walls
            opposite_through_hole = (
                feature_mode == "cut"
                and hole_wall in {"lid", "lid_inside"}
                and hole_wall not in target_lid_walls
            )
            if not same_surface and not opposite_through_hole:
                continue

            is_inside_hole = hole_wall == "lid_inside"
            is_selected = (
                (selected_hole_index is not None and hole_index == selected_hole_index)
                or self.is_hole_index_in_group(hole_index, selected_hole_group_id)
            )
            hx = float(hole.get("x", 0))
            hy = float(hole.get("y", 0))
            hw = float(hole.get("w", 10))
            hh = float(hole.get("h", 5))
            hole_type = hole.get("type", "rect")
            radius_mm = float(hole.get("radius", 0))
            hole_rotate = float(hole.get("rotate", hole.get("rotation", 0.0)) or 0.0)
            layer_kind = preview_layer_kind(hole_wall, "lid")
            feature_style = apply_preview_layer_style(preview_feature_style(feature_mode, selected=is_selected), layer_kind, selected=is_selected)
            if is_inside_hole and not is_selected and not feature_style.get("dash"):
                feature_style["dash"] = (2, 2)
            bbox = draw_px_hole_shape(lid_sx(hx), lid_sy(hy), max(hw, 3) * s_lid, max((hw if hole_type == "circle" else hh), 3) * s_lid, hole_type, radius_mm * s_lid, feature_style["outline"], width=feature_style["width"], dash=feature_style["dash"], fill=feature_style["fill"], rotate_deg=-hole_rotate)
            compact_wallpaper = bool(hole.get("wallpaper_generated") and hole.get("wallpaper_compact_preview", True))
            if (not compact_wallpaper) or (selected_hole_index is not None and hole_index == selected_hole_index):
                draw_feature_tag(lid_sx(hx), lid_sy(hy), feature_style, selected=is_selected)
            if inside_mode:
                note_h = hw if hole_type == "circle" else hh
                lid_inside_edge_note(hx, hy, hw, note_h, f"O{hole_index + 1} {hw:g}x{note_h:g}", feature_style["outline"], "hole", hole_index)
            if is_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or (selected_hole_index is not None and hole_index == selected_hole_index):
                draw_preview_layer_badge(bbox, layer_kind)
            add_preview_hitbox("hole", {"index": hole_index, "drag_axes": [{"field": "x", "dx": lid_drag_x, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / s_lid}]}, bbox, f"lid hole {hole_index + 1}", pad=5)

        for text_index, item in enumerate(getattr(self, "text_items", [])):
            if not item.get("enabled", True):
                continue
            item_wall = str(item.get("wall", "lid")).lower()
            text_mode = normalize_feature_mode(item.get("mode", "raised"))

            # FIX278W1714Z — wyłącznie podgląd 2D.
            # Napis wycinany na wylot jest fizycznie widoczny z obu stron LID.
            # Wypukły oraz wklęsły/grawer pozostają tylko po swojej stronie.
            same_surface = item_wall in target_lid_walls
            opposite_through_text = (
                text_mode == "cut"
                and item_wall in {"lid", "lid_inside"}
                and item_wall not in target_lid_walls
            )
            if not same_surface and not opposite_through_text:
                continue
            is_inside_text = item_wall == "lid_inside"
            content = str(item.get("text", "")).strip()
            if not content:
                continue
            tx = float(item.get("x", 0))
            ty = float(item.get("y", 0))
            size_mm = max(float(item.get("size", 6)), 1)
            rotate = float(item.get("rotate", 0))
            align = str(item.get("align", "center"))
            is_selected = (
            (selected_text_index is not None and text_index == selected_text_index)
            or self.is_preview_element_in_multi_selection("text", index=text_index)
        )
            layer_kind = preview_layer_kind(item_wall, "lid")
            color = preview_layer_text_color(layer_kind, item.get("mode", "raised"), is_selected)
            size_px = max(size_mm * s_lid, 8)
            px = lid_sx(tx)
            py = lid_sy(ty)
            box_points = estimate_preview_text_box(px, py, content, size_px, align)
            rot_points = rotate_preview_points(box_points, px, py, rotate)
            bbox = preview_points_bbox(rot_points)
            c.create_polygon(flatten_preview_points(rot_points), outline=color, fill="", dash=(3, 2), width=2 if is_selected else 1)
            c.create_text(px, py, text=content, fill=color, font=("Segoe UI", max(int(size_px), 8), "bold" if is_selected else "normal"), angle=-rotate, anchor={"left": "w", "right": "e"}.get(align.lower(), "center"))
            if inside_mode:
                try:
                    text_w_mm = max(len(content) * size_mm * 0.55, size_mm)
                    text_h_mm = max(size_mm, 1.0)
                    lid_inside_edge_note(tx, ty, text_w_mm, text_h_mm, f"T{text_index + 1} {content[:8]}", color, "text", text_index)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            draw_preview_layer_badge(bbox, layer_kind)
            add_preview_hitbox("text", {"index": text_index, "drag_axes": [{"field": "x", "dx": lid_drag_x, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / s_lid}]}, bbox, f"tekst lid {text_index + 1}", pad=6)

        legend_y = canvas_h - legend_h + 24
        c.create_line(12, canvas_h - legend_h, canvas_w - 12, canvas_h - legend_h, fill="#cccccc")
        legend_text = (
            "LID od środka = wnętrze pokrywki: obrys, rant, mocowania, LCD/TFT oraz elementy lid_inside."
            if inside_mode else
            "LID = zewnętrzna strona pokrywki: obrys, okna, otwory i napisy przypisane do lid."
        )
        c.create_text(16, legend_y, text=legend_text, anchor="nw", font=("Segoe UI", 9), fill="#555555")
        draw_lid_inside_dimensions()
        draw_full_wall_legend(16, legend_y + 18)
        self.draw_preview_position_hud(canvas_w, canvas_h)
        try:
            self.update_selected_preview_toolbar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    # FIX238ZM: osobny pojedynczy rzut samego panelu FRONT/BACK.
    if view_name in ["panel_front", "panel_back", "panel_front_inside", "panel_back_inside"]:
        panel_inside_view = str(view_name).endswith("_inside")
        panel_side = "front" if str(view_name).startswith("panel_front") else "back"
        panel_enabled = front_panel_enabled if panel_side == "front" else back_panel_enabled
        panel_w_mm = float(front_panel_w if panel_side == "front" else back_panel_w)
        panel_h_mm = float(front_panel_h if panel_side == "front" else back_panel_h)
        # FIX274Z: otwory panel_front/panel_back przechowują współrzędne globalne
        # takie jak w widoku AUTO. W osobnym rzucie panelu odejmujemy środek panelu,
        # żeby panel i wszystkie wcześniejsze otwory zachowały wzajemne położenie.
        panel_center_x = float(front_panel_x if panel_side == "front" else back_panel_x)
        panel_center_z = float(front_panel_z if panel_side == "front" else back_panel_z)
        panel_label = "PANEL FRONT" if panel_side == "front" else "PANEL BACK"
        if panel_inside_view:
            panel_label += " INSIDE"
        c.create_text(12, 12, text=f"CaseLab 3D — pojedynczy rzut {panel_label}", anchor="nw", font=("Segoe UI", 11, "bold"))
        c.create_text(canvas_w - 12, 12, text="kółko = zoom, środkowy przycisk = przesuwanie widoku", anchor="ne", font=("Segoe UI", 8), fill="#555555")
        if not panel_enabled:
            c.create_text(12, 40, text=f"{panel_label}: panel wyłączony w ustawieniach", anchor="nw", font=("Segoe UI", 10, "bold"), fill="#a04b00")
            self.draw_preview_position_hud(canvas_w, canvas_h)
            try:
                self.update_selected_preview_toolbar()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True

        s_panel = min((panel_w - 60) / max(panel_w_mm, 1), (panel_h - 80) / max(panel_h_mm, 1)) * zoom_factor
        s_panel = max(s_panel, 0.5)
        ox = (panel_left + panel_right) / 2 + pan_dx
        oy = (panel_top + panel_bottom) / 2 + pan_dy + 8

        def panel_local_x(global_x_mm):
            # FIX275J: prawdziwe lustro widoku inside względem osi pionowej panelu.
            local = float(global_x_mm)
            return -local if panel_inside_view else local

        def psx(x_mm):
            return ox + panel_local_x(x_mm) * s_panel

        def psz(z_mm):
            return oy - z_mm * s_panel

        def panel_box_from_center(x, z, w, h):
            x1 = psx(x - w / 2)
            x2 = psx(x + w / 2)
            y1 = psz(z + h / 2)
            y2 = psz(z - h / 2)
            return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))

        outer_box = panel_box_from_center(0, 0, panel_w_mm, panel_h_mm)
        add_preview_hitbox("preview_view", {"view": view_name}, outer_box, f"widok {view_name}", pad=0)
        add_preview_hitbox("panel", {"side": panel_side}, outer_box, f"panel {panel_side}", pad=5)
        c.create_rectangle(*outer_box, outline="#7b2cbf", fill="#f4edff", width=3)
        c.create_text(outer_box[0] + 6, outer_box[1] + 6, text=f"{panel_label}  {panel_w_mm:g} x {panel_h_mm:g} mm", anchor="nw", font=("Segoe UI", 8, "bold"), fill="#7b2cbf")
        draw_panel_orientation_markers(*outer_box)
        c.create_line(psx(-panel_w_mm/2), psz(-panel_h_mm/2), psx(panel_w_mm/2), psz(-panel_h_mm/2), fill="#999999")
        c.create_text(outer_box[0] + 4, outer_box[3] - 4, text="Z=0", anchor="sw", font=("Segoe UI", 6), fill="#777777")

        panel_dimension_rows = []

        def panel_dim_enabled():
            return dimension_layer_enabled(
                self,
                "panels",
                relevant_kinds=("panel", "hole", "text"),
            )

        def panel_fmt(value):
            try:
                text = f"{float(value):.1f}"
                return text[:-2] if text.endswith(".0") else text
            except Exception:
                return "?"

        def panel_clearance_color(*values):
            try:
                return "#dc2626" if min(float(v) for v in values) < 1.0 else "#0f766e"
            except Exception:
                return "#0f766e"

        def add_panel_dimension_row(label, cx_mm, cz_mm, w_mm, h_mm, color="#334155", *, kind="", index=None):
            left = cx_mm - w_mm / 2 + panel_w_mm / 2
            right = panel_w_mm / 2 - (cx_mm + w_mm / 2)
            bottom = cz_mm - h_mm / 2 + panel_h_mm / 2
            top = panel_h_mm / 2 - (cz_mm + h_mm / 2)
            panel_dimension_rows.append({
                "label": str(label),
                "cx": cx_mm,
                "cz": cz_mm,
                "left": left,
                "right": right,
                "bottom": bottom,
                "top": top,
                "color": color,
            })

        def draw_panel_dimension_overlay():
            if not panel_dim_enabled():
                return

            dim_color = "#1d4ed8"
            warn_color = "#dc2626"

            def get_overlay_offset(key):
                try:
                    cfg = getattr(self, "app_config", {}) or {}
                    offsets = cfg.get("preview_dimension_overlay_offsets", {}) or {}
                    raw = offsets.get(key, {}) or {}
                    return {
                        "dx": max(-5000.0, min(5000.0, float(raw.get("dx", 0.0) or 0.0))),
                        "dy": max(-5000.0, min(5000.0, float(raw.get("dy", 0.0) or 0.0))),
                    }
                except Exception:
                    return {"dx": 0.0, "dy": 0.0}

            layout = DimensionLayout(canvas_w, canvas_h, margin=8, gap=5)
            layout.reserve(tuple(outer_box), padding=4)

            # Szerokość i wysokość są układane poza modelem. Linie mają przerwę pod tekstem.
            width_text = f"W {panel_fmt(panel_w_mm)} mm"
            width_box = layout.place_near(tuple(outer_box), (92, 22), preferred=("bottom", "top"), offset=12)
            wx = (width_box[0] + width_box[2]) / 2
            wy = (width_box[1] + width_box[3]) / 2
            _, _, actual_wbox = create_text_box(c, wx, wy, width_text, fill=dim_color)
            line_y = wy
            create_dimension_line_with_gap(c, psx(-panel_w_mm / 2), line_y, psx(panel_w_mm / 2), line_y, actual_wbox, fill=dim_color, width=1)
            c.create_line(psx(-panel_w_mm / 2), outer_box[3] + 4, psx(-panel_w_mm / 2), line_y, fill=dim_color, width=1)
            c.create_line(psx(panel_w_mm / 2), outer_box[3] + 4, psx(panel_w_mm / 2), line_y, fill=dim_color, width=1)

            height_text = f"H {panel_fmt(panel_h_mm)} mm"
            height_box = layout.place_near(tuple(outer_box), (86, 22), preferred=("right", "left"), offset=12)
            hx = (height_box[0] + height_box[2]) / 2
            hy = (height_box[1] + height_box[3]) / 2
            _, _, actual_hbox = create_text_box(c, hx, hy, height_text, fill=dim_color)
            line_x = hx
            create_dimension_line_with_gap(c, line_x, psz(-panel_h_mm / 2), line_x, psz(panel_h_mm / 2), actual_hbox, fill=dim_color, width=1)
            c.create_line(outer_box[2] + 4, psz(-panel_h_mm / 2), line_x, psz(-panel_h_mm / 2), fill=dim_color, width=1)
            c.create_line(outer_box[2] + 4, psz(panel_h_mm / 2), line_x, psz(panel_h_mm / 2), fill=dim_color, width=1)

            rows = list(panel_dimension_rows)
            try:
                selected_only = bool(getattr(self, "preview_dimension_selected_only_var").get())
            except Exception:
                selected_only = False
            if selected_only:
                selected = getattr(self, "preview_selected_element", None) or {}
                selected_kind = str(selected.get("kind", "")).strip().lower() if isinstance(selected, dict) else ""
                selected_data = selected.get("data", {}) if isinstance(selected, dict) else {}
                if selected_kind in ("hole", "text"):
                    try:
                        selected_index = int(selected_data.get("index", -1))
                    except Exception:
                        selected_index = -1
                    rows = [
                        row for row in rows
                        if row.get("kind") == selected_kind and int(row.get("index", -2)) == selected_index
                    ]
                elif selected_kind == "panel":
                    rows = []
            table_w = 330
            row_h = 17
            visible_rows = rows[:9]
            table_h = 42 + row_h * len(visible_rows) + (18 if len(rows) > len(visible_rows) else 0)
            table_box = layout.place_near(tuple(outer_box), (table_w, table_h), preferred=("right", "left", "bottom", "top"), offset=28)
            table_x, table_y = table_box[0], table_box[1]
            overlay_key = f"panel_dimensions_{view_name}"
            overlay_canvas_tag = f"dimension_overlay_{overlay_key}"
            overlay_offset = get_overlay_offset(overlay_key)
            table_x += overlay_offset["dx"]
            table_y += overlay_offset["dy"]
            table_x = max(8, min(table_x, max(8, canvas_w - table_w - 8)))
            table_y = max(32, min(table_y, max(32, canvas_h - table_h - 8)))

            c.create_rectangle(table_x + 2, table_y + 2, table_x + table_w + 2, table_y + table_h + 2, outline="", fill="#dbeafe", tags=(overlay_canvas_tag,))
            c.create_rectangle(table_x, table_y, table_x + table_w, table_y + table_h, outline="#2563eb", fill="#f8fbff", width=1, tags=(overlay_canvas_tag,))
            c.create_text(table_x + 8, table_y + 6, text="WYMIARY PANELU", anchor="nw", font=("Segoe UI", 8, "bold"), fill=dim_color, tags=(overlay_canvas_tag,))
            c.create_text(table_x + table_w - 8, table_y + 6, text="przeciągnij", anchor="ne", font=("Segoe UI", 7), fill="#64748b", tags=(overlay_canvas_tag,))
            c.create_text(table_x + 8, table_y + 22, text="element | X/Z środka | L/P | dół/góra [mm]", anchor="nw", font=("Segoe UI", 7), fill="#475569", tags=(overlay_canvas_tag,))
            add_preview_hitbox(
                "dimension_overlay",
                {"key": overlay_key, "label": "WYMIARY PANELU", "canvas_tag": overlay_canvas_tag},
                (table_x, table_y, table_x + table_w, table_y + table_h),
                "wymiary panelu",
                pad=4,
            )
            for idx, row in enumerate(visible_rows):
                y = table_y + 40 + idx * row_h
                color = panel_clearance_color(row["left"], row["right"], row["bottom"], row["top"])
                label = row["label"]
                if len(label) > 12:
                    label = label[:11] + "…"
                text = (
                    f"{label}: X{panel_fmt(row['cx'])} Z{panel_fmt(row['cz'])} | "
                    f"{panel_fmt(row['left'])}/{panel_fmt(row['right'])} | "
                    f"{panel_fmt(row['bottom'])}/{panel_fmt(row['top'])}"
                )
                c.create_text(table_x + 8, y, text=text, anchor="nw", font=("Segoe UI", 7, "bold" if color == warn_color else "normal"), fill=color, tags=(overlay_canvas_tag,))
                if idx < 5:
                    px = psx(row["cx"])
                    py = psz(row["cz"])
                    c.create_oval(px - 3, py - 3, px + 3, py + 3, outline=color, fill=color, width=1)
            if len(rows) > len(visible_rows):
                c.create_text(
                    table_x + 8,
                    table_y + 40 + len(visible_rows) * row_h + 2,
                    text=f"+ {len(rows) - len(visible_rows)} kolejnych elementów; użyj Liniał/A-B dla szczegółów",
                    anchor="nw",
                    font=("Segoe UI", 7),
                    fill="#64748b",
                )

        # FIX271ZJ: wypustki wciskane panelu widoczne również na samym rzucie panelu FRONT/BACK.
        try:
            tab_count = int(round(float(params.get("panel_press_tab_count", 0) or 0)))
            panel_mount_mode = front_panel_mount if panel_side == "front" else back_panel_mount
            if tab_count > 0 and panel_mount_mode == "wpuszczany od przodu":
                frame = max(float(params.get("panel_body_cut_margin", 1.2) or 1.2), float(params.get("panel_recess_frame_min", 1.6) or 1.6), 0.6)
                tab_w_eff = min(max(float(params.get("panel_press_tab_w", 2.4) or 2.4), 0.4), max(frame - 2 * float(params.get("panel_press_tab_clearance", 0.25) or 0.25), 0.4))
                tab_h_eff = min(max(float(params.get("panel_press_tab_h", 2.4) or 2.4), 0.4), max(frame - 2 * float(params.get("panel_press_tab_clearance", 0.25) or 0.25), 0.4))
                x_abs = max(panel_w_mm / 2 - frame / 2, 0)
                z_abs = max(panel_h_mm / 2 - frame / 2, 0)
                tab_positions = [(-x_abs, 0), (x_abs, 0)] if tab_count <= 2 else [(-x_abs, -z_abs), (x_abs, -z_abs), (-x_abs, z_abs), (x_abs, z_abs)]
                for tx0, tz0 in tab_positions:
                    tb = panel_box_from_center(tx0, tz0, tab_w_eff, tab_h_eff)
                    c.create_rectangle(*tb, outline="#0b6e4f", fill="#8ef0c8", width=2)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # Otwory przypisane bezpośrednio do panelu.
        for hole_index, hole in enumerate(self.holes):
            if not hole.get("enabled", True):
                continue
            if str(hole.get("wall", "")).lower() != f"panel_{panel_side}":
                continue
            is_selected = (
                (selected_hole_index is not None and hole_index == selected_hole_index)
                or self.is_hole_index_in_group(hole_index, selected_hole_group_id)
            )
            hole_type = hole.get("type", "rect")
            hw = float(hole.get("w", 10))
            hh = float(hole.get("h", 5))
            hx = float(hole.get("x", 0)) - panel_center_x
            hz = float(self.clamp_hole_position(hole).get("z", hole.get("z", 0))) - panel_center_z
            radius_mm = float(hole.get("radius", 0))
            hole_rotate = float(hole.get("rotate", hole.get("rotation", 0.0)) or 0.0)
            style = preview_feature_style(normalize_feature_mode(hole.get("feature_mode", hole.get("mode", "cut"))), selected=is_selected)
            bbox = draw_px_hole_shape(psx(hx), psz(hz), max(hw, 3) * s_panel, max((hw if hole_type == "circle" else hh), 3) * s_panel, hole_type, radius_mm * s_panel, style["outline"], width=style["width"], dash=style["dash"], fill=style["fill"], rotate_deg=(-hole_rotate if not panel_inside_view else hole_rotate))
            compact_wallpaper = bool(hole.get("wallpaper_generated") and hole.get("wallpaper_compact_preview", True))
            if (not compact_wallpaper) or (selected_hole_index is not None and hole_index == selected_hole_index):
                draw_feature_tag(psx(hx), psz(hz), style, selected=is_selected)
            note_h = hw if hole_type == "circle" else hh
            add_panel_dimension_row(
                f"O{hole_index + 1} {hw:g}x{note_h:g}", hx, hz, hw, note_h,
                style["outline"], kind="hole", index=hole_index,
            )
            if is_selected:
                draw_selected_overlay(bbox)
            add_preview_hitbox("hole", {"index": hole_index, "drag_axes": [{"field": "x", "dx": (-1.0 if panel_inside_view else 1.0) / s_panel, "dy": 0.0}, {"field": "z", "dx": 0.0, "dy": -1.0 / s_panel}]}, bbox, f"otwór {hole_index + 1} / panel {panel_side}", pad=5)

        # Napisy przypisane do panelu.
        for text_index, item in enumerate(getattr(self, "text_items", [])):
            if not item.get("enabled", True):
                continue
            if str(item.get("wall", "")).lower() != f"panel_{panel_side}":
                continue
            content = str(item.get("text", "")).strip()
            if not content:
                continue
            size_mm = max(float(item.get("size", 6)), 1)
            rotate = float(item.get("rotate", 0))
            align = str(item.get("align", "center"))
            tx = float(item.get("x", 0)) - panel_center_x
            tz = float(item.get("z", 0)) - panel_center_z
            is_selected = (
            (selected_text_index is not None and text_index == selected_text_index)
            or self.is_preview_element_in_multi_selection("text", index=text_index)
        )
            color = preview_text_color(item.get("mode", "raised"), is_selected)
            size_px = max(size_mm * s_panel, 8)
            px = psx(tx)
            py = psz(tz)
            box_points = estimate_preview_text_box(px, py, content, size_px, align)
            rot_points = rotate_preview_points(box_points, px, py, rotate)
            bbox = preview_points_bbox(rot_points)
            c.create_polygon(flatten_preview_points(rot_points), outline=color, fill="", dash=(3, 2), width=2 if is_selected else 1)
            c.create_text(px, py, text=content, fill=color, font=("Segoe UI", max(int(size_px), 8), "bold" if is_selected else "normal"), angle=-rotate, anchor={"left": "w", "right": "e"}.get(align.lower(), "center"))
            text_w_mm = max(len(content) * size_mm * 0.55, size_mm)
            text_h_mm = max(size_mm, 1.0)
            add_panel_dimension_row(
                f"T{text_index + 1} {content[:8]}", tx, tz, text_w_mm, text_h_mm,
                color, kind="text", index=text_index,
            )
            add_preview_hitbox("text", {"index": text_index, "drag_axes": [{"field": "x", "dx": (-1.0 if panel_inside_view else 1.0) / s_panel, "dy": 0.0}, {"field": "z", "dx": 0.0, "dy": -1.0 / s_panel}]}, bbox, f"tekst panel {panel_side} {text_index + 1}", pad=6)

        draw_panel_dimension_overlay()

        legend_y = canvas_h - legend_h + 24
        c.create_line(12, canvas_h - legend_h, canvas_w - 12, canvas_h - legend_h, fill="#cccccc")
        c.create_text(16, legend_y, text=("Widok PANEL INSIDE jest lustrzany. " if panel_inside_view else "") + "Pojedynczy rzut panelu: panel, otwory, napisy i wypustki.", anchor="nw", font=("Segoe UI", 9), fill="#555555")
        self.draw_preview_position_hud(canvas_w, canvas_h)
        try:
            self.update_selected_preview_toolbar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    # Front / back / left / right — zewnętrzny lub osobny wewnętrzny rzut ściany.
    side_inside_view = str(view_name).endswith("_inside")
    side_name = str(view_name).replace("_inside", "")
    # FIX275M: widoki FRONT/BACK od strony inside są rzeczywistym
    # lustrzanym spojrzeniem przez ścianę. Odwracamy wyłącznie oś X;
    # geometria modelu i zapisane współrzędne pozostają bez zmian.
    side_x_sign = -1.0 if (side_inside_view and side_name in ["front", "back"]) else 1.0
    view_caption = f"{side_name.upper()} INSIDE" if side_inside_view else side_name.upper()
    c.create_text(12, 12, text=f"CaseLab 3D — pełny rzut {view_caption}", anchor="nw", font=("Segoe UI", 11, "bold"))
    c.create_text(canvas_w - 12, 12, text=("wewnętrzna powierzchnia ściany" if side_inside_view else "powiększona kopia rzutu ściany do edycji"), anchor="ne", font=("Segoe UI", 8), fill="#555555")
    c.create_text(12, 34, text=f"Pełny rzut edycyjny: {view_caption} | niezależne otwory i napisy", anchor="nw", font=("Segoe UI", 9))

    title_map = {
        "front": "PRZÓD / front",
        "back": "TYŁ / back",
        "left": "LEWA / left",
        "right": "PRAWA / right",
    }
    x0 = panel_left
    y0 = panel_top + 8
    x1 = panel_right
    y1 = panel_bottom
    wall_locked = bool(self.get_preview_side_locked(view_name))
    wall_lock_color = "#d97706"
    wall_fill = "#fff7ed" if wall_locked else ""
    add_preview_hitbox("preview_view", {"view": view_name, "locked": wall_locked}, (x0, y0, x1, y1), f"widok {view_name}", pad=0)
    c.create_text(
        x0 + 6, y0 + 4,
        text=(title_map.get(side_name, side_name) + (" — INSIDE" if side_inside_view else "") + ("  |  LOCK" if wall_locked else "")),
        anchor="nw", font=("Segoe UI", 8, "bold"),
        fill=(wall_lock_color if wall_locked else ("#7b2cbf" if side_inside_view else "#333333"))
    )

    pad_x = 10
    pad_top = 22
    pad_bottom = 10
    if side_name in ["front", "back"]:
        s = min((x1 - x0 - 2 * pad_x) / max(cw, 1), (y1 - y0 - pad_top - pad_bottom) / max(case_h, 1)) * 0.9 * zoom_factor
        s = max(s, 0.5)
        wall_px_w = cw * s
        wall_px_h = case_h * s
        ox = (x0 + x1) / 2 + pan_dx
        oy = y0 + pad_top + (y1 - y0 - pad_top - pad_bottom) / 2 + pan_dy
        def side_sx(value_mm):
            return ox + side_x_sign * float(value_mm) * s
        wx1 = ox - wall_px_w / 2
        wy1 = oy - wall_px_h / 2
        wx2 = ox + wall_px_w / 2
        wy2 = oy + wall_px_h / 2
        c.create_rectangle(wx1, wy1, wx2, wy2, outline=(wall_lock_color if wall_locked else "#444444"), fill=wall_fill, width=(4 if wall_locked else 2))
        if wall_locked:
            c.create_text(wx2 - 5, wy1 + 5, text="LOCK", anchor="ne", font=("Segoe UI", 7, "bold"), fill=wall_lock_color)
        # FIX196: siatka tła dla rzutów ścian.
        # FIX238ZX: FRONT jest rozwinięty jako lustrzane odbicie BACK.
        # FRONT: Z=0 przy krawędzi bliżej body/top-view, +Z odchodzi na zewnątrz.
        # BACK: klasycznie Z=0 na dole widoku, +Z do góry.
        if side_name in ["front", "back"]:
            self.draw_preview_grid_mm(
                c,
                lambda _x: side_sx(_x),
                lambda _z: wy1 + _z * s if side_name == "front" else wy2 - _z * s,
                -cw / 2,
                cw / 2,
                0,
                case_h,
                self.get_preview_grid_step(),
                self.get_preview_grid_minor_enabled()
            )
        else:
            self.draw_preview_grid_mm(
                c,
                lambda _z: wx2 - _z * s if side_name == "left" else wx1 + _z * s,
                lambda _y: oy - _y * s,
                0,
                case_h,
                -cl / 2,
                cl / 2,
                self.get_preview_grid_step(),
                self.get_preview_grid_minor_enabled()
            )
        c.create_text(x1 - 6, y0 + 4, text="X / Z", anchor="ne", font=("Segoe UI", 7), fill="#777777")
        if side_name == "front":
            # FIX238ZX: FRONT jest lustrzany względem BACK w rzucie rozwiniętym.
            c.create_line(wx1, wy1, wx2, wy1, fill="#999999")
            c.create_text(wx1 + 4, wy1 + 4, text="Z=0", anchor="nw", font=("Segoe UI", 6), fill="#777777")
            c.create_text((wx2 - 4) if side_x_sign > 0 else (wx1 + 4), wy1 + 4, text="+X", anchor="ne" if side_x_sign > 0 else "nw", font=("Segoe UI", 6), fill="#777777")
        else:
            c.create_line(wx1, wy2, wx2, wy2, fill="#999999")
            c.create_text(wx1 + 4, wy2 - 4, text="Z=0", anchor="sw", font=("Segoe UI", 6), fill="#777777")
            c.create_text((wx2 - 4) if side_x_sign > 0 else (wx1 + 4), wy2 - 4, text="+X", anchor="se" if side_x_sign > 0 else "sw", font=("Segoe UI", 6), fill="#777777")
    else:
        s = min((x1 - x0 - 2 * pad_x) / max(case_h, 1), (y1 - y0 - pad_top - pad_bottom) / max(cl, 1)) * 0.9 * zoom_factor
        s = max(s, 0.5)
        wall_px_w = case_h * s
        wall_px_h = cl * s
        ox = (x0 + x1) / 2 + pan_dx
        oy = y0 + pad_top + (y1 - y0 - pad_top - pad_bottom) / 2 + pan_dy
        wx1 = ox - wall_px_w / 2
        wy1 = oy - wall_px_h / 2
        wx2 = ox + wall_px_w / 2
        wy2 = oy + wall_px_h / 2
        c.create_rectangle(wx1, wy1, wx2, wy2, outline=(wall_lock_color if wall_locked else "#444444"), fill=wall_fill, width=(4 if wall_locked else 2))
        if wall_locked:
            c.create_text(wx2 - 5, wy1 + 5, text="LOCK", anchor="ne", font=("Segoe UI", 7, "bold"), fill=wall_lock_color)
        # FIX196: siatka tła dla rzutów ścian.
        # FIX238ZX: FRONT jest rozwinięty jako lustrzane odbicie BACK.
        # FRONT: Z=0 przy krawędzi bliżej body/top-view, +Z odchodzi na zewnątrz.
        # BACK: klasycznie Z=0 na dole widoku, +Z do góry.
        if side_name in ["front", "back"]:
            self.draw_preview_grid_mm(
                c,
                lambda _x: ox + _x * s,
                lambda _z: wy1 + _z * s if side_name == "front" else wy2 - _z * s,
                -cw / 2,
                cw / 2,
                0,
                case_h,
                self.get_preview_grid_step(),
                self.get_preview_grid_minor_enabled()
            )
        else:
            self.draw_preview_grid_mm(
                c,
                lambda _z: wx2 - _z * s if side_name == "left" else wx1 + _z * s,
                lambda _y: oy - _y * s,
                0,
                case_h,
                -cl / 2,
                cl / 2,
                self.get_preview_grid_step(),
                self.get_preview_grid_minor_enabled()
            )
        c.create_text(x1 - 6, y0 + 4, text="Y / Z", anchor="ne", font=("Segoe UI", 7), fill="#777777")
        if side_name == "left":
            c.create_text(wx2 - 4, wy2 - 4, text="Z=0", anchor="se", font=("Segoe UI", 6), fill="#777777")
            c.create_text(wx2 - 4, wy1 + 4, text="+Y", anchor="ne", font=("Segoe UI", 6), fill="#777777")
        else:
            c.create_text(wx1 + 4, wy2 - 4, text="Z=0", anchor="sw", font=("Segoe UI", 6), fill="#777777")
            c.create_text(wx1 + 4, wy1 + 4, text="+Y", anchor="nw", font=("Segoe UI", 6), fill="#777777")

    # W1746B3: pas bezpieczeństwa zewnętrznych zatrzasków LID w pełnym rzucie LEFT/RIGHT.
    # Zielone odcinki = środek zatrzasku może być ustawiony bez kolizji;
    # czerwone = otwór, słupek, PCB albo margines narożnika blokuje pozycję.
    if side_name in ("left", "right") and not side_inside_view and bool(params.get("shell_cantilever_enabled", False)):
        try:
            holes_for_snaps = list(params.get("holes") or [])
            runs = cantilever_safe_runs(params, holes_for_snaps, side_name, step=0.5)
            ylo, yhi = cantilever_y_limits(params)
            cg = cantilever_snap_geometry(params)
            zlo = max(cg["z0"], 0.0)
            zhi = min(cg["z1"], case_h)
            if side_name == "left":
                zx1, zx2 = sorted((wx2 - zhi * s, wx2 - zlo * s))
            else:
                zx1, zx2 = sorted((wx1 + zlo * s, wx1 + zhi * s))

            # Complement runów wewnątrz dopuszczalnego zakresu Y = strefy czerwone.
            blocked = []
            cursor = ylo
            for a, b in runs:
                if a > cursor + 0.05:
                    blocked.append((cursor, a))
                cursor = max(cursor, b)
            if cursor < yhi - 0.05:
                blocked.append((cursor, yhi))

            for a, b in blocked:
                yy1, yy2 = sorted((oy - a * s, oy - b * s))
                c.create_rectangle(zx1, yy1, zx2, yy2, outline="#b42318", fill="#fdecec", stipple="gray50", width=1, dash=(2, 2))
            for a, b in runs:
                yy1, yy2 = sorted((oy - a * s, oy - b * s))
                c.create_rectangle(zx1, yy1, zx2, yy2, outline="#16803c", fill="#e9f8ee", stipple="gray50", width=1)
            if runs:
                c.create_text(zx1 + 2, wy1 + 3, text="SNAP: zielone=OK", anchor="nw", font=("Segoe UI", 6, "bold"), fill="#16803c")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    draw_side_orientation_markers(side_name, wx1, wy1, wx2, wy2)

    # FIX278W1740C: rzut FRONT pokazuje wyłącznie ścianę obudowy.
    # Osobny panel wsuwany/wpuszczany jest dostępny w rzucie panel_front
    # oraz w pełnym AUTO, ale nie może zasłaniać ściany FRONT.
    show_separate_panel_in_wall_view = False
    if show_separate_panel_in_wall_view and side_name == "front" and front_panel_enabled:
        px1, px2 = sorted((
            side_sx(front_panel_x - front_panel_w / 2 - panel_clearance),
            side_sx(front_panel_x + front_panel_w / 2 + panel_clearance),
        ))
        if front_panel_mount == "wsuwany od góry":
            # FIX186: właściwy panel ma swój realny obrys, a prowadnica jest rysowana osobno.
            # FIX238N: FRONT w podglądzie używa tej samej osi Z co BACK: Z=0 od dołu.
            py1 = wy1 + (front_panel_z - front_panel_h / 2 - panel_clearance) * s
            py2 = wy1 + (front_panel_z + front_panel_h / 2 + panel_clearance) * s
            guide_py1 = wy1 + (bottom_th + front_slide_pocket_z) * s
            guide_py2 = wy1 + (bottom_th + front_slide_pocket_z + front_slide_pocket_h) * s
            label = "panel front / wsuwany"
        else:
            # FIX238N: FRONT w podglądzie używa tej samej osi Z co BACK: Z=0 od dołu.
            py1 = wy1 + (front_panel_z - front_panel_h / 2 - panel_clearance) * s
            py2 = wy1 + (front_panel_z + front_panel_h / 2 + panel_clearance) * s
            guide_py1 = None
            guide_py2 = None
            label = "panel front"
        selected_panel = is_preview_selected("panel", side="front")
        panel_outline = "#d00000" if selected_panel else "#7b2cbf"
        panel_decor_ids = []
        panel_rect_id = c.create_rectangle(px1, py1, px2, py2, outline=panel_outline, fill="#f4edff", width=3 if selected_panel else 2)
        hitbox_data = {"side": "front", "locked": self.get_preview_panel_lock_enabled()}
        if not self.get_preview_panel_lock_enabled():
            hitbox_data["drag_axes"] = [{"field": "front_panel_x", "dx": side_x_sign / s, "dy": 0.0}, {"field": "front_panel_z", "dx": 0.0, "dy": 1.0 / s}]
        add_preview_hitbox("panel", hitbox_data, (px1, py1, px2, py2), "panel front", pad=5)
        c.create_text(px1 + 3, py1 + 3, text=label, anchor="nw", font=("Segoe UI", 6), fill=panel_outline)
        # FIX271ZJ: wypustki wciskane panelu FRONT widoczne na pełnym rzucie ściany.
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
                    cx = side_sx(front_panel_x + tx0)
                    cy = wy1 + (front_panel_z + tz0) * s
                    bbox = (cx - (tab_w_eff * s) / 2, cy - (tab_h_eff * s) / 2, cx + (tab_w_eff * s) / 2, cy + (tab_h_eff * s) / 2)
                    panel_decor_ids.append(c.create_rectangle(*bbox, outline="#0b6e4f", fill="#8ef0c8", width=2))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if front_panel_mount == "wsuwany od góry":
            rail_left_px = max(front_slide_left_rail_w * s, 2)
            rail_right_px = max(front_slide_right_rail_w * s, 2)
            guide_py1 = locals().get("guide_py1", wy1)
            guide_py2 = locals().get("guide_py2", max(py1, py2))
            rail_y1 = min(guide_py1, guide_py2)
            rail_y2 = max(guide_py1, guide_py2)
            guide_px1, guide_px2 = sorted((
                side_sx(front_slide_pocket_x - front_slide_pocket_w / 2),
                side_sx(front_slide_pocket_x + front_slide_pocket_w / 2),
            ))
            if front_slide_left_rail:
                panel_decor_ids.append(c.create_rectangle(guide_px1 - rail_left_px, rail_y1, guide_px1, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))
            if front_slide_right_rail:
                panel_decor_ids.append(c.create_rectangle(guide_px2, rail_y1, guide_px2 + rail_right_px, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))

            # FIX212: widoczny podgląd dolnej poprzeczki stop panelu front.
            if front_slide_bottom_stop:
                stop_x1, stop_x2 = sorted((
                    side_sx(front_slide_stop_x - front_slide_stop_w / 2),
                    side_sx(front_slide_stop_x + front_slide_stop_w / 2),
                ))
                stop_y1 = wy1 + (bottom_th + front_slide_pocket_z + front_slide_stop_z_offset) * s
                stop_y2 = stop_y1 + max(front_slide_stop_h * s, 2)
                panel_decor_ids.append(c.create_rectangle(stop_x1, stop_y1, stop_x2, stop_y2, outline="#a04b00", fill="#fff1d6", width=2))
                c.create_text(stop_x2 + 4, (stop_y1 + stop_y2) / 2, text="stop", anchor="w", font=("Segoe UI", 6, "bold"), fill="#a04b00")

            c.create_line((px1 + px2) / 2, rail_y1 - 8, (px1 + px2) / 2, rail_y1 + 16, fill="#7b2cbf", arrow="last", width=2)
            c.create_text(px2 + max(rail_left_px, rail_right_px) + 4, (py1 + py2) / 2, text="PANEL", anchor="w", font=("Segoe UI", 6, "bold"), fill=panel_outline)
            c.create_text(px1 - max(rail_left_px, rail_right_px) - 4, (rail_y1 + rail_y2) / 2, text="prowadnice", anchor="e", font=("Segoe UI", 6), fill="#7b2cbf")
            c.create_text((px1 + px2) / 2, rail_y1 - 12, text="wsuwanie od góry", anchor="s", font=("Segoe UI", 6), fill="#7b2cbf")
            for _decor_id in panel_decor_ids:
                c.tag_lower(_decor_id, panel_rect_id)

    # FIX278W1740C: analogicznie rzut BACK nie pokazuje osobnego panelu BACK.
    if show_separate_panel_in_wall_view and side_name == "back" and back_panel_enabled:
        px1, px2 = sorted((
            side_sx(back_panel_x - back_panel_w / 2 - panel_clearance),
            side_sx(back_panel_x + back_panel_w / 2 + panel_clearance),
        ))
        if back_panel_mount == "wsuwany od góry":
            # FIX186: właściwy panel ma swój realny obrys, a prowadnica jest rysowana osobno.
            py1 = wy2 - (back_panel_z + back_panel_h / 2 + panel_clearance) * s
            py2 = wy2 - (back_panel_z - back_panel_h / 2 - panel_clearance) * s
            guide_py1 = wy2 - (bottom_th + back_slide_pocket_z + back_slide_pocket_h) * s
            guide_py2 = wy2 - (bottom_th + back_slide_pocket_z) * s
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
        hitbox_data = {"side": "back", "locked": self.get_preview_panel_lock_enabled()}
        if not self.get_preview_panel_lock_enabled():
            hitbox_data["drag_axes"] = [{"field": "back_panel_x", "dx": side_x_sign / s, "dy": 0.0}, {"field": "back_panel_z", "dx": 0.0, "dy": -1.0 / s}]
        add_preview_hitbox("panel", hitbox_data, (px1, py1, px2, py2), "panel back", pad=5)
        c.create_text(px1 + 3, py1 + 3, text=label, anchor="nw", font=("Segoe UI", 6), fill=panel_outline)
        # FIX271ZJ: wypustki wciskane panelu BACK widoczne na pełnym rzucie ściany.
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
                    cx = side_sx(back_panel_x + tx0)
                    cy = wy2 - (back_panel_z + tz0) * s
                    bbox = (cx - (tab_w_eff * s) / 2, cy - (tab_h_eff * s) / 2, cx + (tab_w_eff * s) / 2, cy + (tab_h_eff * s) / 2)
                    panel_tab_ids.append(c.create_rectangle(*bbox, outline="#0b6e4f", fill="#8ef0c8", width=2))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if back_panel_mount == "wsuwany od góry":
            rail_left_px = max(back_slide_left_rail_w * s, 2)
            rail_right_px = max(back_slide_right_rail_w * s, 2)
            guide_py1 = locals().get("guide_py1", wy1)
            guide_py2 = locals().get("guide_py2", max(py1, py2))
            rail_y1 = min(guide_py1, guide_py2)
            rail_y2 = max(guide_py1, guide_py2)
            guide_px1, guide_px2 = sorted((
                side_sx(back_slide_pocket_x - back_slide_pocket_w / 2),
                side_sx(back_slide_pocket_x + back_slide_pocket_w / 2),
            ))
            if back_slide_left_rail:
                panel_decor_ids.append(c.create_rectangle(guide_px1 - rail_left_px, rail_y1, guide_px1, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))
            if back_slide_right_rail:
                panel_decor_ids.append(c.create_rectangle(guide_px2, rail_y1, guide_px2 + rail_right_px, rail_y2, outline="#7b2cbf", fill="", width=2, dash=(4, 2)))

            # FIX238N: podgląd dolnej poprzeczki stop panelu back musi używać
            # parametrów BACK i osi odwróconej względem frontu. Wcześniej w tym
            # miejscu użyte były zmienne front_slide_*, więc przy tych samych
            # ustawieniach panelu/back rysunek potrafił pokazywać inną wysokość.
            if back_slide_bottom_stop:
                stop_x1, stop_x2 = sorted((
                    side_sx(back_slide_stop_x - back_slide_stop_w / 2),
                    side_sx(back_slide_stop_x + back_slide_stop_w / 2),
                ))
                stop_y2 = wy2 - (bottom_th + back_slide_pocket_z + back_slide_stop_z_offset) * s
                stop_y1 = stop_y2 - max(back_slide_stop_h * s, 2)
                panel_decor_ids.append(c.create_rectangle(stop_x1, stop_y1, stop_x2, stop_y2, outline="#a04b00", fill="#fff1d6", width=2))
                c.create_text(stop_x2 + 4, (stop_y1 + stop_y2) / 2, text="stop", anchor="w", font=("Segoe UI", 6, "bold"), fill="#a04b00")

            c.create_line((px1 + px2) / 2, rail_y1 - 8, (px1 + px2) / 2, rail_y1 + 16, fill="#7b2cbf", arrow="last", width=2)
            c.create_text(px2 + max(rail_left_px, rail_right_px) + 4, (py1 + py2) / 2, text="PANEL", anchor="w", font=("Segoe UI", 6, "bold"), fill=panel_outline)
            c.create_text(px1 - max(rail_left_px, rail_right_px) - 4, (rail_y1 + rail_y2) / 2, text="prowadnice", anchor="e", font=("Segoe UI", 6), fill="#7b2cbf")
            c.create_text((px1 + px2) / 2, rail_y1 - 12, text="wsuwanie od góry", anchor="s", font=("Segoe UI", 6), fill="#7b2cbf")
            for _decor_id in panel_decor_ids:
                c.tag_lower(_decor_id, panel_rect_id)
        for _tab_id in panel_tab_ids:
            c.tag_raise(_tab_id, panel_rect_id)

    # FIX278W1740C: elementy panel_front/panel_back należą wyłącznie do
    # dedykowanych rzutów paneli. Rzut ściany nie dziedziczy ich otworów,
    # napisów ani hitboxów.
    related_side_walls = {side_name, f"{side_name}_inside"}

    projection_holes = []
    for _source_index, _source_hole in enumerate(self.holes):
        _hole = dict(_source_hole)
        _hole["_source_index"] = _source_index
        projection_holes.append(_hole)
    projection_holes = expand_corner_wrap_preview_holes(projection_holes)

    for hole in projection_holes:
        hole_index = hole.get("_source_index")
        if hole_index is None or not hole.get("enabled", True):
            continue
        hole_index = int(hole_index)
        hole_wall = str(hole.get("wall", "front")).strip().lower()
        if hole_wall not in related_side_walls:
            continue
        effective_side_name = side_name
        is_inside_hole = hole_wall == f"{side_name}_inside"
        is_direct_panel_hole = hole_wall == f"panel_{side_name}"
        is_selected = (
            (selected_hole_index is not None and hole_index == selected_hole_index)
            or self.is_hole_index_in_group(hole_index, selected_hole_group_id)
        )
        hole_type = hole.get("type", "rect")
        hw = float(hole.get("w", 10))
        hh = float(hole.get("h", 5))
        hz = float(self.clamp_hole_position(hole).get("z", hole.get("z", 0)))
        radius_mm = float(hole.get("radius", 0))
        hole_rotate = float(hole.get("rotate", hole.get("rotation", 0.0)) or 0.0)
        local_x = float(hole.get("x", 0))
        local_y = float(hole.get("y", 0))
        layer_kind = preview_layer_kind(hole_wall, side_name)
        style = apply_preview_layer_style(
            preview_feature_style(normalize_feature_mode(hole.get("feature_mode", hole.get("mode", "cut"))), selected=is_selected),
            layer_kind,
            selected=is_selected,
        )
        if is_inside_hole and not is_selected and not style.get("dash"):
            style["dash"] = (2, 2)
        if effective_side_name in ["front", "back"]:
            px = side_sx(local_x)
            py = wy1 + hz * s if effective_side_name == "front" else wy2 - hz * s
            pw = hw * s
            ph = (hw if hole_type == "circle" else hh) * s
            bbox = draw_px_hole_shape(px, py, pw, ph, hole_type, radius_mm * s, style["outline"], width=style["width"], dash=style["dash"], fill=style["fill"], rotate_deg=((hole_rotate if effective_side_name == "front" else -hole_rotate) * side_x_sign))
            z_dy = 1.0 / s if effective_side_name == "front" else -1.0 / s
            drag_axes = [{"field": "x", "dx": side_x_sign / s, "dy": 0.0}, {"field": "z", "dx": 0.0, "dy": z_dy}]
        else:
            px = wx2 - hz * s if effective_side_name == "left" else wx1 + hz * s
            py = oy - local_y * s
            pw = (hh if hole_type != "circle" else hw) * s
            ph = hw * s
            bbox = draw_px_hole_shape(px, py, pw, ph, hole_type, radius_mm * s, style["outline"], width=style["width"], dash=style["dash"], fill=style["fill"], rotate_deg=(-hole_rotate if effective_side_name == "left" else hole_rotate))
            drag_axes = [{"field": "y", "dx": 0.0, "dy": -1.0 / s}, {"field": "z", "dx": (-1.0 if effective_side_name == "left" else 1.0) / s, "dy": 0.0}]
        compact_wallpaper = bool(hole.get("wallpaper_generated") and hole.get("wallpaper_compact_preview", True))
        if (not compact_wallpaper) or (selected_hole_index is not None and hole_index == selected_hole_index):
            draw_feature_tag(px, py, style, selected=is_selected)
        if is_selected:
            draw_selected_overlay(bbox)
        if (not compact_wallpaper) or (selected_hole_index is not None and hole_index == selected_hole_index):
            draw_preview_layer_badge(bbox, layer_kind)
        hitbox_data = {"index": hole_index, "drag_axes": drag_axes}
        if bool(hole.get("corner_wrap_virtual", False)):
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
        add_preview_hitbox("hole", hitbox_data, bbox, f"otwór {hole_index + 1} / {hole_wall}", pad=5)

    for text_index, item in enumerate(getattr(self, "text_items", [])):
        if not item.get("enabled", True):
            continue
        item_wall = self.normalize_text_wall_name(item.get("wall", ""))
        if item_wall not in related_side_walls:
            continue
        is_inside_text = item_wall == f"{side_name}_inside"
        is_panel_text = item_wall == f"panel_{side_name}"
        content = str(item.get("text", "")).strip()
        if not content:
            continue
        size_mm = max(float(item.get("size", 6)), 1)
        rotate = float(item.get("rotate", 0))
        align = str(item.get("align", "center"))
        is_selected = (
            (selected_text_index is not None and text_index == selected_text_index)
            or self.is_preview_element_in_multi_selection("text", index=text_index)
        )
        layer_kind = preview_layer_kind(item_wall, side_name)
        color = preview_layer_text_color(layer_kind, item.get("mode", "raised"), is_selected)
        size_px = max(size_mm * s, 8)
        if side_name in ["front", "back"]:
            local_x = float(item.get("x", 0))
            hz = float(item.get("z", 0))
            px = side_sx(local_x)
            py = wy1 + hz * s if side_name == "front" else wy2 - hz * s
            z_dy = 1.0 / s if side_name == "front" else -1.0 / s
            drag_axes = [{"field": "x", "dx": side_x_sign / s, "dy": 0.0}, {"field": "z", "dx": 0.0, "dy": z_dy}]
            preview_text_angle = (-rotate if side_x_sign > 0 else rotate)
            preview_box_rotate = (rotate if side_x_sign > 0 else -rotate)
        else:
            local_y = float(item.get("y", 0))
            hz = float(item.get("z", 0))
            px = wx2 - hz * s if side_name == "left" else wx1 + hz * s
            py = oy - local_y * s
            drag_axes = [{"field": "y", "dx": 0.0, "dy": -1.0 / s}, {"field": "z", "dx": (-1.0 if side_name == "left" else 1.0) / s, "dy": 0.0}]
            preview_text_angle = 90 - rotate if side_name == "left" else -90 - rotate
            preview_box_rotate = rotate - 90 if side_name == "left" else rotate + 90
        box_points = estimate_preview_text_box(px, py, content, size_px, align)
        rot_points = rotate_preview_points(box_points, px, py, preview_box_rotate)
        bbox = preview_points_bbox(rot_points)
        c.create_polygon(flatten_preview_points(rot_points), outline=color, fill="", dash=(3, 2), width=2 if is_selected else 1)
        c.create_text(px, py, text=content, fill=color, font=("Segoe UI", max(int(size_px), 8), "bold" if is_selected else "normal"), angle=preview_text_angle, anchor={"left": "w", "right": "e"}.get(align.lower(), "center"))
        draw_preview_layer_badge(bbox, layer_kind)
        add_preview_hitbox("text", {"index": text_index, "drag_axes": drag_axes}, bbox, f"tekst {text_index + 1} / {item_wall}", pad=6)

    legend_y = canvas_h - legend_h + 24
    c.create_line(12, canvas_h - legend_h, canvas_w - 12, canvas_h - legend_h, fill="#cccccc")
    self.draw_body_space_overlay(params, canvas_w, canvas_h)
    c.create_text(16, legend_y, text=(f"{side_name.upper()} INSIDE = pełny pakiet ściany: wszystkie elementy powiązane z {side_name}." if side_inside_view else f"{side_name.upper()} = pełny pakiet ściany: wszystkie elementy powiązane z {side_name}."), anchor="nw", font=("Segoe UI", 9), fill="#555555")
    draw_full_wall_legend(16, legend_y + 18)
    self.draw_preview_position_hud(canvas_w, canvas_h)
    try:
        self.update_selected_preview_toolbar()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True
