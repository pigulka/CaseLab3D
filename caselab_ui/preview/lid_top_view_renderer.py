"""Renderer kompletnego rzutu LID od góry.

Moduł zawiera wyłącznie warstwę renderowania. Dane projektu, callbacki,
stan zaznaczenia i transformacje są przekazywane jawnie przez kontekst.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math
import os
from typing import Any, Mapping


def draw_lid_top_view(app: Any, context: Mapping[str, Any]) -> Any:
    """Rysuje widok LID, zachowując dotychczasowy kontrakt podglądu."""
    self = app
    lid_inside_preview = context['lid_inside_preview']
    is_preview_selected = context['is_preview_selected']
    c = context['c']
    lid_view_left = context['lid_view_left']
    lid_view_top = context['lid_view_top']
    lid_view_right = context['lid_view_right']
    lid_view_bottom = context['lid_view_bottom']
    add_preview_hitbox = context['add_preview_hitbox']
    lid_preview_pad = context['lid_preview_pad']
    lid_preview_label_h = context['lid_preview_label_h']
    scale = context['scale']
    cw = context['cw']
    cl = context['cl']
    lid_style = context['lid_style']
    inner_w = context['inner_w']
    lid_gap = context['lid_gap']
    inner_l = context['inner_l']
    lid_rim_wall = context['lid_rim_wall']
    inner_x = context['inner_x']
    inner_y = context['inner_y']
    lid_mount_holes = context['lid_mount_holes']
    lid_posts = context['lid_posts']
    lid_snaps = context['lid_snaps']
    lid_top_edge = context['lid_top_edge']
    post_d = context['post_d']
    params = context['params']
    post_offset = context['post_offset']
    lid_snap_d = context['lid_snap_d']
    lid_snap_w = context['lid_snap_w']
    preview_holes = context['preview_holes']
    selected_hole_index = context['selected_hole_index']
    selected_hole_group_id = context['selected_hole_group_id']
    normalize_feature_mode = context['normalize_feature_mode']
    preview_layer_kind = context['preview_layer_kind']
    apply_preview_layer_style = context['apply_preview_layer_style']
    preview_feature_style = context['preview_feature_style']
    draw_lid_hole_in_top_view = context['draw_lid_hole_in_top_view']
    draw_feature_tag = context['draw_feature_tag']
    draw_selected_overlay = context['draw_selected_overlay']
    draw_preview_layer_badge = context['draw_preview_layer_badge']
    selected_text_index = context['selected_text_index']
    preview_layer_text_color = context['preview_layer_text_color']
    estimate_preview_text_box = context['estimate_preview_text_box']
    rotate_preview_points = context['rotate_preview_points']
    preview_points_bbox = context['preview_points_bbox']
    flatten_preview_points = context['flatten_preview_points']
    corner_style = context['corner_style']
    corner_r = context['corner_r']
    """Rysuje pełniejszy widok pokrywki obok widoku dolnej części."""
    inside_mode = lid_inside_preview
    lid_area_selected = (
        is_preview_selected("lid_area", area="lid_top")
        or is_preview_selected("preview_view", view="lid")
    )
    lid_locked = bool(self.get_preview_side_locked("lid"))
    lid_lock_color = "#d97706"
    lid_area_outline = lid_lock_color if lid_locked else "#0057b8"
    c.create_rectangle(
        lid_view_left,
        lid_view_top,
        lid_view_right,
        lid_view_bottom,
        outline=lid_area_outline,
        fill=("#fff7ed" if lid_locked else "#ffffff"),
        width=(4 if lid_locked else 2)
    )
    add_preview_hitbox(
        "preview_view",
        {"view": "lid"},
        (lid_view_left, lid_view_top, lid_view_right, lid_view_bottom),
        "przesuń widok pokrywki",
        pad=0
    )
    c.create_text(
        lid_view_left + 6,
        lid_view_top + 4,
        text=("LID / środek" if inside_mode else "LID / pokrywka") + ("  |  LOCK" if lid_locked else ""),
        anchor="nw",
        font=("Segoe UI", 8, "bold"),
        fill=(lid_lock_color if lid_locked else "#333333")
    )

    show_rim = not hasattr(self, "show_lid_rim_preview") or bool(self.show_lid_rim_preview.get())
    show_mount = not hasattr(self, "show_lid_mount_preview") or bool(self.show_lid_mount_preview.get())
    show_snaps = hasattr(self, "show_lid_snap_preview") and bool(self.show_lid_snap_preview.get())
    show_edge = hasattr(self, "show_lid_edge_preview") and bool(self.show_lid_edge_preview.get())

    c.create_text(lid_view_right - 6, lid_view_top + 4, text=("widok od środka" if inside_mode else "widok od góry"), anchor="ne", font=("Segoe UI", 7), fill="#555555")

    pad = lid_preview_pad
    label_h = lid_preview_label_h
    view_w = max(lid_view_right - lid_view_left - 2 * pad, 20)
    view_h = max(lid_view_bottom - lid_view_top - 2 * pad - label_h, 20)

    # FIX100: pokrywka ma taką samą skalę jak większy widok body top.
    # Jeżeli prawy panel jest węższy, pokrywka może wyjść poza jego ramkę,
    # ale zachowuje prawdziwą relację wymiarów względem body.
    s_lid = scale
    lid_w_px = cw * s_lid
    lid_h_px = cl * s_lid

    lcx = (lid_view_left + lid_view_right) / 2
    lcy = lid_view_top + label_h + pad + view_h / 2

    bx1 = lcx - lid_w_px / 2
    by1 = lcy - lid_h_px / 2
    bx2 = lcx + lid_w_px / 2
    by2 = lcy + lid_h_px / 2

    lid_x_sign = -1.0 if inside_mode else 1.0
    lid_drag_x = (-1.0 if inside_mode else 1.0) / s_lid  # FIX274R: LID outside ma przeciwną orientację X niż LID inside

    def lid_sx(x_mm):
        return lcx + x_mm * lid_x_sign * s_lid

    def lid_sy(y_mm):
        return lcy - y_mm * s_lid

    def lid_rect_from_center(x, y, w, h):
        return (
            lid_sx(x - w / 2),
            lid_sy(y + h / 2),
            lid_sx(x + w / 2),
            lid_sy(y - h / 2),
        )

    def lid_rounded_rect_points(x, y, w, h, r, steps=6):
        """Punkty zaokrąglonego prostokąta pokrywki w pikselach."""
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
        for cx0, cy0, a1, a2 in centers:
            for i in range(steps + 1):
                a = math.radians(a1 + (a2 - a1) * i / steps)
                pts.extend([lid_sx(cx0 + r * math.cos(a)), lid_sy(cy0 + r * math.sin(a))])
        return pts

    def lid_chamfer_rect_points(x, y, w, h, r):
        """Punkty prostokąta pokrywki ze skosami w pikselach."""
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

    def draw_lid_case_shape(outline="#0057b8", width=2, dash=None):
        """Rysuje właściwy kształt pokrywki zgodny z narożnikami obudowy."""
        if lid_style == "outer_skirt":
            lid_shape_w = cw + 2 * lid_rim_wall
            lid_shape_l = cl + 2 * lid_rim_wall
            lid_shape_r = corner_r + lid_rim_wall
        else:
            lid_shape_w = cw
            lid_shape_l = cl
            lid_shape_r = corner_r

        if corner_style == "round" and lid_shape_r > 0:
            c.create_polygon(
                lid_rounded_rect_points(0, 0, lid_shape_w, lid_shape_l, lid_shape_r),
                outline=outline,
                fill="",
                width=width,
                smooth=False,
                dash=dash
            )
        elif corner_style == "chamfer" and lid_shape_r > 0:
            c.create_polygon(
                lid_chamfer_rect_points(0, 0, lid_shape_w, lid_shape_l, lid_shape_r),
                outline=outline,
                fill="",
                width=width,
                dash=dash
            )
        else:
            c.create_rectangle(*lid_rect_from_center(0, 0, lid_shape_w, lid_shape_l), outline=outline, width=width, dash=dash)

    # FIX196: siatka tła dla rzutu lid.
    self.draw_preview_grid_mm(c, lid_sx, lid_sy, -cw / 2, cw / 2, -cl / 2, cl / 2, self.get_preview_grid_step(), self.get_preview_grid_minor_enabled())

    # Obrys pokrywki zgodny z ustawieniem narożników: round/chamfer/sharp.
    # FIX58: bez przerywania, żeby panel pokrywki był czytelniejszy.
    draw_lid_case_shape(outline="#0057b8", width=3, dash=None)
    # A42: czytelna dwuliniowa rama EDGE ARMOR w rzucie LID.
    edge_lid_cfg = next((h for h in getattr(self, "holes", []) if isinstance(h, dict) and h.get("edge_armor_config") and str(h.get("edge_armor_scope", "")).lower() == "lid" and h.get("enabled", True) is not False), None)
    if edge_lid_cfg and not inside_mode:
        try:
            ew = max(float(edge_lid_cfg.get("edge_armor_width", 5.0)), 0.8)
            dep = max(float(edge_lid_cfg.get("edge_armor_depth", 0.7)), 0.1)
            ins = max(0.45, dep * 0.35)
            color = "#475569"
            lw = max(2, min(5, int(round(dep * s_lid + 1))))
            if corner_style == "round" and corner_r > 0:
                outer = lid_rounded_rect_points(0, 0, max(cw-2*ins,1), max(cl-2*ins,1), max(corner_r-ins,0))
                inner = lid_rounded_rect_points(0, 0, max(cw-2*(ins+ew),1), max(cl-2*(ins+ew),1), max(corner_r-ins-ew,0))
                c.create_polygon(outer, outline=color, fill="", width=lw, smooth=False)
                c.create_polygon(inner, outline=color, fill="", width=max(1,lw-1), smooth=False)
            else:
                c.create_rectangle(*lid_rect_from_center(0,0,max(cw-2*ins,1),max(cl-2*ins,1)), outline=color, width=lw)
                c.create_rectangle(*lid_rect_from_center(0,0,max(cw-2*(ins+ew),1),max(cl-2*(ins+ew),1)), outline=color, width=max(1,lw-1))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Podgląd rantu pokrywki — opcjonalny, żeby nie zasłaniał otworów.
    if show_rim and lid_style == "inner_rim":
        rim_w = max(inner_w - 2 * lid_gap, 1)
        rim_l = max(inner_l - 2 * lid_gap, 1)
        rim_inner_w_prev = max(rim_w - 2 * lid_rim_wall, 1)
        rim_inner_l_prev = max(rim_l - 2 * lid_rim_wall, 1)

        c.create_rectangle(
            lid_sx(inner_x - rim_w / 2),
            lid_sy(inner_y + rim_l / 2),
            lid_sx(inner_x + rim_w / 2),
            lid_sy(inner_y - rim_l / 2),
            outline="#008a2e",
            width=2
        )
        c.create_rectangle(
            lid_sx(inner_x - rim_inner_w_prev / 2),
            lid_sy(inner_y + rim_inner_l_prev / 2),
            lid_sx(inner_x + rim_inner_w_prev / 2),
            lid_sy(inner_y - rim_inner_l_prev / 2),
            outline="#52b788",
            width=1
        )
        rim_text = "zielony = rant do środka"

    elif show_rim and lid_style == "outer_skirt":
        skirt_outer_w = cw + 2 * lid_rim_wall
        skirt_outer_l = cl + 2 * lid_rim_wall
        skirt_inner_w = cw + 2 * lid_gap
        skirt_inner_l = cl + 2 * lid_gap

        c.create_rectangle(
            lid_sx(-skirt_outer_w / 2),
            lid_sy(skirt_outer_l / 2),
            lid_sx(skirt_outer_w / 2),
            lid_sy(-skirt_outer_l / 2),
            outline="#008a2e",
            width=2
        )
        c.create_rectangle(
            lid_sx(-skirt_inner_w / 2),
            lid_sy(skirt_inner_l / 2),
            lid_sx(skirt_inner_w / 2),
            lid_sy(-skirt_inner_l / 2),
            outline="#52b788",
            width=1
        )
        rim_text = "zielony = rant zewnętrzny"
    else:
        rim_text = ""

    lid_status_parts = []
    if show_rim and rim_text:
        lid_status_parts.append("rant")
    if show_mount and (lid_mount_holes or lid_posts):
        lid_status_parts.append("montaż")
    if show_snaps and lid_snaps:
        lid_status_parts.append("zatrzaski")
    if show_edge and lid_top_edge > 0:
        lid_status_parts.append("górna krawędź")
    status_txt = "widoczne: " + (", ".join(lid_status_parts) if lid_status_parts else "tylko obrys i otwory") + " | skala = body"
    c.create_text(
        lid_view_left + 6,
        lid_view_top + 17,
        text=status_txt,
        anchor="nw",
        font=("Segoe UI", 6),
        fill="#666666"
    )

    # FIX271R: podgląd używa dokładnie tych samych pozycji co geometria.
    # W trybie ręcznym pokazuje zapisane X/Y, a w automatycznym uwzględnia
    # średnicę słupka, pogłębienie łba oraz luz pokrywki.
    if show_mount and (lid_mount_holes or lid_posts):
        mount_locked_targets = getattr(self, "preview_locked_display_targets", set())
        mount_lock_color = "#dc2626"
        safe_r = max(post_d, float(params.get("lid_post_d", post_d)), float(params.get("screw_head_d", post_d)) + float(params.get("clearance", 0.25))) / 2
        safe_edge = max(post_offset, safe_r + lid_gap + 0.25)
        auto_x = max(cw / 2 - safe_edge, 0)
        auto_y = max(cl / 2 - safe_edge, 0)
        corner_defaults = {"fl": (-auto_x,-auto_y), "fr": (auto_x,-auto_y), "bl": (-auto_x,auto_y), "br": (auto_x,auto_y)}
        enabled_map = {"fl": bool(params.get("post_enabled_fl", True)), "fr": bool(params.get("post_enabled_fr", True)), "bl": bool(params.get("post_enabled_bl", True)), "br": bool(params.get("post_enabled_br", True))}
        for cid in ("fl", "fr", "bl", "br"):
            if not enabled_map[cid]:
                continue
            dx0,dy0=corner_defaults[cid]
            if lid_posts:
                mx=float(params.get(f"lid_post_{cid}_x",dx0)); my=float(params.get(f"lid_post_{cid}_y",dy0))
                pxp=lid_sx(mx); pyp=lid_sy(my); rr=max(float(params.get("lid_post_d",post_d))*s_lid/2,2)
                post_target = f"lid_post_{cid}"
                post_selected = is_preview_selected("display", target=post_target)
                post_locked = post_target in mount_locked_targets
                post_width = 5 if post_locked else (4 if post_selected else 2)
                post_outline = mount_lock_color if post_locked else ("#ff7a00" if post_selected else "#a06a00")
                c.create_oval(pxp-rr,pyp-rr,pxp+rr,pyp+rr,outline=post_outline,width=post_width)
                if post_locked:
                    c.create_text(pxp, pyp-rr-3, text="LOCK", anchor="s", font=("Segoe UI", 6, "bold"), fill=mount_lock_color)
                post_hit_r = max(rr, 7.0)
                add_preview_hitbox(
                    "display",
                    {
                        "target": post_target,
                        "locked": post_locked,
                        "drag_axes": [
                            {"field": f"lid_post_{cid}_x", "dx": lid_drag_x, "dy": 0.0},
                            {"field": f"lid_post_{cid}_y", "dx": 0.0, "dy": -1.0 / s_lid},
                        ],
                    },
                    (pxp-post_hit_r, pyp-post_hit_r, pxp+post_hit_r, pyp+post_hit_r),
                    f"słupek LID {cid.upper()}",
                    pad=0,
                )
            if lid_mount_holes:
                hx=float(params.get(f"lid_hole_{cid}_x",dx0)); hy=float(params.get(f"lid_hole_{cid}_y",dy0))
                pxp=lid_sx(hx); pyp=lid_sy(hy); rrh=max(float(params.get("body_post_hole_d",params.get("post_hole_d",2.8)))*s_lid/2,1.5)
                hole_target = f"lid_hole_{cid}"
                hole_selected = is_preview_selected("display", target=hole_target)
                hole_locked = hole_target in mount_locked_targets
                hole_width = 5 if hole_locked else (4 if hole_selected else 2)
                hole_outline = mount_lock_color if hole_locked else ("#ff0000" if hole_selected else "#d00000")
                c.create_oval(pxp-rrh,pyp-rrh,pxp+rrh,pyp+rrh,outline=hole_outline,width=hole_width)
                if hole_locked:
                    c.create_text(pxp, pyp+rrh+3, text="LOCK", anchor="n", font=("Segoe UI", 6, "bold"), fill=mount_lock_color)
                hole_hit_r = max(rrh, 6.0)
                add_preview_hitbox(
                    "display",
                    {
                        "target": hole_target,
                        "locked": hole_locked,
                        "drag_axes": [
                            {"field": f"lid_hole_{cid}_x", "dx": lid_drag_x, "dy": 0.0},
                            {"field": f"lid_hole_{cid}_y", "dx": 0.0, "dy": -1.0 / s_lid},
                        ],
                    },
                    (pxp-hole_hit_r, pyp-hole_hit_r, pxp+hole_hit_r, pyp+hole_hit_r),
                    f"otwór LID {cid.upper()}",
                    pad=0,
                )

    # Podgląd zatrzasków — domyślnie ukryty, bo robił za dużo przerywanych linii.
    if show_snaps and lid_snaps:
        snap_color = "#8a2be2"
        # front/back
        c.create_rectangle(*lid_rect_from_center(0, -cl/2 + lid_snap_d/2, lid_snap_w, lid_snap_d), outline=snap_color, width=2)
        c.create_rectangle(*lid_rect_from_center(0, cl/2 - lid_snap_d/2, lid_snap_w, lid_snap_d), outline=snap_color, width=2)
        # left/right
        c.create_rectangle(*lid_rect_from_center(-cw/2 + lid_snap_d/2, 0, lid_snap_d, lid_snap_w), outline=snap_color, width=2)
        c.create_rectangle(*lid_rect_from_center(cw/2 - lid_snap_d/2, 0, lid_snap_d, lid_snap_w), outline=snap_color, width=2)

    if show_edge and lid_top_edge > 0:
        inset = lid_top_edge
        c.create_rectangle(
            lid_sx(-cw/2 + inset),
            lid_sy(cl/2 - inset),
            lid_sx(cw/2 - inset),
            lid_sy(-cl/2 + inset),
            outline="#ff9900",
            width=2
        )

    # Delikatny obrys pola roboczego, dużo jaśniejszy od właściwej pokrywki.
    c.create_rectangle(bx1, by1, bx2, by2, outline="#edf2ff", width=1)

    # Oś X/Y dla pokrywki.
    if hasattr(self, "show_axes") and self.show_axes.get():
        c.create_line(bx1, lcy, bx2, lcy, fill="#eeeeee")
        c.create_line(lcx, by1, lcx, by2, fill="#eeeeee")
        c.create_text(bx2 - 4, lcy - 4, text="+X", anchor="se", font=("Segoe UI", 6), fill="#777777")
        c.create_text(lcx + 4, by1 + 4, text="+Y", anchor="nw", font=("Segoe UI", 6), fill="#777777")

    # Z57: rzeczywista kuweta odbiorcza pozycji 0° TFT jest osobnym elementem
    # LID INSIDE i musi być widoczna w rzutach niezależnie od obrysu klapki.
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

    tft_cover_bbox = None  # Z92: obszar klapki zasłania elementy leżące na LID.

    # A50C: ruchomy TFT jest nowym typem LID. W 2D pokazujemy klapkę i oś
    # zawiasu zamiast starej statycznej kieszeni/okna LCD.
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
            hinge_y = disp_y - panel_h/2
            # Rzut z góry klapki obróconej wokół osi X skraca jej wymiar Y
            # przez cos(kąta). Pełny obrys pozostaje jako pozycja spoczynkowa 0°.
            plan_factor = max(0.06, math.cos(math.radians(angle_deg))) if flap_is_raised else 1.0
            panel_draw_h = panel_h * plan_factor
            panel_draw_y = hinge_y + panel_draw_h/2
            win_draw_h = win_h * plan_factor
            win_draw_y = hinge_y + (disp_y - hinge_y) * plan_factor
            rest_box = (lid_sx(disp_x-panel_w/2), lid_sy(disp_y+panel_h/2), lid_sx(disp_x+panel_w/2), lid_sy(disp_y-panel_h/2))
            pbox = (lid_sx(disp_x-panel_w/2), lid_sy(panel_draw_y+panel_draw_h/2), lid_sx(disp_x+panel_w/2), lid_sy(panel_draw_y-panel_draw_h/2))
            wbox = (lid_sx(disp_x-win_w/2), lid_sy(win_draw_y+win_draw_h/2), lid_sx(disp_x+win_w/2), lid_sy(win_draw_y-win_draw_h/2))
            kbox = (lid_sx(disp_x-pocket_w/2), lid_sy(disp_y+pocket_h/2), lid_sx(disp_x+pocket_w/2), lid_sy(disp_y-pocket_h/2))
            if flap_is_raised:
                c.create_rectangle(*rest_box, outline="#7b5ea7", width=1, dash=(5,3))
            flap_selected = bool(is_preview_selected("display", target="tilting_display_flap"))
            flap_locked = "tilting_display_flap" in getattr(self, "preview_locked_display_targets", set())
            flap_color = "#dc2626" if flap_locked else ("#0f766e" if flap_selected else "#1261a0")
            c.create_rectangle(*pbox, outline=flap_color, fill=("" if inside_mode else "#eef6ff"), width=(4 if (flap_selected or flap_locked) else 3))
            tft_cover_bbox = tuple(pbox)
            # R9.3A2: ruchomy TFT dostaje prawdziwy hitbox całej klapki oraz
            # mniejszy hitbox ekranu. Oba prowadzą do tego samego anchoru X/Y,
            # więc drag klapki przesuwa też kieszeń 0°, moduł i mocowania.
            _flap_drag = [
                {"field": "lid_display_x", "dx": lid_drag_x, "dy": 0.0},
                {"field": "lid_display_y", "dx": 0.0, "dy": -1.0 / max(s_lid, 1e-9)},
            ]
            add_preview_hitbox(
                "display", {"target": "tilting_display_flap", "locked": flap_locked, "drag_axes": _flap_drag},
                tuple(pbox), "klapka ruchomego TFT", pad=4,
            )
            add_preview_hitbox(
                "display", {"target": "tilting_display_flap", "locked": flap_locked, "drag_axes": _flap_drag},
                tuple(wbox), "ekran ruchomego TFT", pad=5,
            )
            c.create_rectangle(*kbox, outline="#7b5ea7", width=1, dash=(3,2))
            c.create_rectangle(*wbox, outline="#003049", width=2)
            pocket_bottom_y = disp_y - pocket_h/2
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
            c.create_text((pbox[0]+pbox[2])/2, pbox[1]+5, text=flap_label, anchor="n", font=("Segoe UI",7,"bold"), fill="#1261a0")
            c.create_text((wbox[0]+wbox[2])/2, (wbox[1]+wbox[3])/2, text="WYCIĘCIE EKRANU", font=("Segoe UI",6,"bold"), fill="#003049")
            if inside_mode:
                c.create_text((kbox[0]+kbox[2])/2, kbox[3]-3, text="KIESZEŃ MODUŁU W KLAPCE", anchor="s", font=("Segoe UI",6), fill="#7b5ea7")
            c.create_text((pbox[0]+pbox[2])/2, pbox[3]+9, text=("MOCOWANIE: RAMKA DOCISKOWA" if mount_actual=="retainer" else "MOCOWANIE: ŚRUBY TFT"), anchor="n", font=("Segoe UI",6,"bold"), fill="#7b2cbf")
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
            win_w = float(params.get("lid_display_window_w", 0))
            win_h = float(params.get("lid_display_window_h", 0))
            pocket_w = float(params.get("lid_display_pocket_w", 0))
            pocket_h = float(params.get("lid_display_pocket_h", 0))
            screw_x = float(params.get("lid_display_screw_spacing_x", 0))
            screw_y = float(params.get("lid_display_screw_spacing_y", 0))
            post_d_preview = float(params.get("lid_display_post_d", 4))
            screw_d_preview = float(params.get("lid_display_screw_d", 2))
            clamp_w = float(params.get("lid_display_clamp_w", 0))
            clamp_h = float(params.get("lid_display_clamp_h", 0))
            clamp_win_w = float(params.get("lid_display_clamp_window_w", 0))
            clamp_win_h = float(params.get("lid_display_clamp_window_h", 0))

            def lid_box_px(cx_mm, cy_mm, w_mm, h_mm):
                return (
                    lid_sx(cx_mm - w_mm / 2),
                    lid_sy(cy_mm + h_mm / 2),
                    lid_sx(cx_mm + w_mm / 2),
                    lid_sy(cy_mm - h_mm / 2),
                )

            # Kieszeń modułu pod spodem — większy, przerywany obrys.
            if pocket_w > 0 and pocket_h > 0:
                pbox = lid_box_px(frame_x, frame_y, pocket_w, pocket_h)
                frame_locked = "lid_display_frame" in locked_display_targets
                c.create_rectangle(
                    *pbox,
                    outline=(display_lock_color if frame_locked else "#7b2cbf"),
                    width=(4 if frame_locked else 2),
                    dash=(5, 3)
                )
                c.create_text(
                    pbox[0] + 4,
                    pbox[1] + 4,
                    text="KIESZEŃ / MOCOWANIE LCD" + ("  LOCK" if frame_locked else ""),
                    anchor="nw",
                    font=("Segoe UI", 6, "bold"),
                    fill=(display_lock_color if frame_locked else "#7b2cbf")
                )

            # Okno ekranu — właściwe wycięcie w pokrywce.
            if win_w > 0 and win_h > 0:
                wbox = lid_box_px(disp_x, disp_y, win_w, win_h)
                window_locked = "lid_display_window" in locked_display_targets
                c.create_rectangle(
                    *wbox,
                    outline=(display_lock_color if window_locked else "#d00000"),
                    fill="#fff2f2",
                    width=(4 if window_locked else 3)
                )
                c.create_line(wbox[0], wbox[1], wbox[2], wbox[3], fill="#d00000", width=1)
                c.create_line(wbox[0], wbox[3], wbox[2], wbox[1], fill="#d00000", width=1)
                c.create_text(
                    (wbox[0] + wbox[2]) / 2,
                    (wbox[1] + wbox[3]) / 2,
                    text="OKNO\nLCD" + ("\nLOCK" if window_locked else ""),
                    anchor="center",
                    font=("Segoe UI", 7, "bold"),
                    fill=(display_lock_color if window_locked else "#d00000")
                )

            # FIX278N: osobna wciskana ramka wyświetlacza w rzucie 2D LID.
            # Pokazujemy kołnierz, światło ramki oraz tuleję osadczą wchodzącą w otwór.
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

                # Zewnętrzny kołnierz ozdobny.
                c.create_polygon(
                    lid_rounded_rect_points(bezel_x, bezel_y, bezel_outer_w, bezel_outer_h, bezel_r),
                    outline=bezel_color, fill="", width=bezel_width, smooth=False
                )
                # Światło ramki.
                c.create_polygon(
                    lid_rounded_rect_points(
                        bezel_x, bezel_y, bezel_inner_w, bezel_inner_h,
                        min(bezel_r, max(min(bezel_inner_w, bezel_inner_h) / 2 - 0.01, 0))
                    ),
                    outline=bezel_color, fill="", width=2, smooth=False
                )
                # Tuleja wciskana — przerywany obrys, żeby odróżnić ją od kołnierza.
                c.create_polygon(
                    lid_rounded_rect_points(
                        bezel_x, bezel_y, bezel_sleeve_w, bezel_sleeve_h,
                        min(bezel_r, max(min(bezel_sleeve_w, bezel_sleeve_h) / 2 - 0.01, 0))
                    ),
                    outline="#8a2be2", fill="", width=2, dash=(4, 2), smooth=False
                )
                bezel_bbox = lid_box_px(bezel_x, bezel_y, bezel_outer_w, bezel_outer_h)
                c.create_text(
                    (bezel_bbox[0] + bezel_bbox[2]) / 2, bezel_bbox[1] - 5,
                    text="RAMKA WCISKANA" + ("  LOCK" if bezel_locked else ""), anchor="s",
                    font=("Segoe UI", 6, "bold"), fill=bezel_color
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
                    bezel_bbox, "wciskana ramka wyświetlacza", pad=5
                )

            # Słupki/punkty mocowania wyświetlacza lub osłony.
            if bool(params.get("lid_display_posts_enabled", True)) and screw_x > 0 and screw_y > 0:
                for sx0 in [-1, 1]:
                    for sy0 in [-1, 1]:
                        pxp = lid_sx(posts_x + sx0 * screw_x / 2)
                        pyp = lid_sy(posts_y + sy0 * screw_y / 2)
                        rr = max(post_d_preview * s_lid / 2, 2)
                        rrh = max(screw_d_preview * s_lid / 2, 1)
                        c.create_oval(pxp - rr, pyp - rr, pxp + rr, pyp + rr, outline="#a06a00", width=2)
                        c.create_oval(pxp - rrh, pyp - rrh, pxp + rrh, pyp + rrh, outline="#d00000", width=1)

            # Dolna osłona / ramka dociskowa — jeżeli włączona.
            if bool(params.get("lid_display_clamp_enabled", False)) and clamp_w > 0 and clamp_h > 0:
                cbox = lid_box_px(frame_x, frame_y, clamp_w, clamp_h)
                c.create_rectangle(
                    *cbox,
                    outline="#008a2e",
                    width=2,
                    dash=(2, 2)
                )
                c.create_text(
                    cbox[0] + 4,
                    cbox[3] - 4,
                    text="OSŁONA",
                    anchor="sw",
                    font=("Segoe UI", 6, "bold"),
                    fill="#008a2e"
                )
                if params.get("lid_display_clamp_mode", "ramka z oknem") != "osłona pełna" and clamp_win_w > 0 and clamp_win_h > 0:
                    cwbox = lid_box_px(frame_x, frame_y, clamp_win_w, clamp_win_h)
                    c.create_rectangle(
                        *cwbox,
                        outline="#008a2e",
                        width=1,
                        dash=(3, 2)
                    )

            # FIX271P: trzy niezależne hitboxy — okno, ramka/kieszeń i słupki.
            window_bbox = lid_box_px(disp_x, disp_y, max(win_w, 1), max(win_h, 1))
            frame_bbox = lid_box_px(frame_x, frame_y, max(pocket_w, clamp_w, 1), max(pocket_h, clamp_h, 1))
            posts_bbox = lid_box_px(posts_x, posts_y, max(screw_x + post_d_preview, 1), max(screw_y + post_d_preview, 1))
            for target, bbox, label, fx, fy, color in [
                ("lid_display_window", window_bbox, "okno wyświetlacza", "lid_display_x", "lid_display_y", "#d00000"),
                ("lid_display_frame", frame_bbox, "ramka / kieszeń wyświetlacza", "lid_display_frame_x", "lid_display_frame_y", "#7b2cbf"),
            ]:
                selected = is_preview_selected("display", target=target)
                target_locked = target in locked_display_targets
                if selected or target_locked:
                    c.create_rectangle(*bbox, outline=(display_lock_color if target_locked else color), width=(4 if target_locked else 3), dash=(3, 2))
                add_preview_hitbox("display", {"target": target, "locked": target_locked, "drag_axes": [
                    {"field": fx, "dx": lid_drag_x, "dy": 0.0},
                    {"field": fy, "dx": 0.0, "dy": -1.0 / s_lid},
                ]}, bbox, label, pad=5)
            if bool(params.get("lid_display_posts_enabled", True)) and screw_x > 0 and screw_y > 0:
                post_hit_d = max(post_d_preview, 3.0)
                for sx0 in [-1, 1]:
                    for sy0 in [-1, 1]:
                        post_bbox = lid_box_px(posts_x + sx0 * screw_x / 2, posts_y + sy0 * screw_y / 2, post_hit_d, post_hit_d)
                        selected = is_preview_selected("display", target="lid_display_posts")
                        posts_locked = "lid_display_posts" in locked_display_targets
                        if selected or posts_locked:
                            c.create_rectangle(*post_bbox, outline=(display_lock_color if posts_locked else "#a06a00"), width=(3 if posts_locked else 2), dash=(2, 2))
                        add_preview_hitbox("display", {"target": "lid_display_posts", "locked": posts_locked, "drag_axes": [
                            {"field": "lid_display_posts_x", "dx": lid_drag_x, "dy": 0.0},
                            {"field": "lid_display_posts_y", "dx": 0.0, "dy": -1.0 / s_lid},
                        ]}, post_bbox, "słupki wyświetlacza", pad=5)

            display_selected = any(
                bool(is_preview_selected("display", target=target))
                for target in ("lid_display_window", "lid_display_frame", "lid_display_posts", "lid_display_bezel")
            )

            c.create_text(
                lid_sx(disp_x),
                lid_sy(disp_y) + max(14, win_h * s_lid / 2 + 12),
                text=f"LCD X={disp_x:g} Y={disp_y:g}",
                anchor="n",
                font=("Segoe UI", 6),
                fill="#d00000" if display_selected else "#555555"
            )
        except Exception as e:
            c.create_text(
                lid_view_left + 6,
                lid_view_bottom - 8,
                text=f"Błąd podglądu LCD: {e}",
                anchor="sw",
                font=("Segoe UI", 6),
                fill="#a00000"
            )

    # Z59: wnęka płytki USB-C jest elementem LID INSIDE, ale jej footprint
    # musi być widoczny na obu rzutach. Od zewnątrz rysujemy ją przerywanie jako
    # geometrię ukrytą, a od środka jako pełny obrys. SAFE Z46 pokazuje swój
    # referencyjny footprint także przy wyłączonym checkboxie parametrycznej kieszeni.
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
    # A41B: tapeta ma w normalnym widoku jeden zbiorczy obrys zamiast
    # dziesiątek znaczników WGŁ/WYP i OUT przy każdym członie.
    wallpaper_preview_groups = {}
    for hole_index, hole in enumerate(preview_holes):
        if bool(hole.get("_ui_hidden", False)):
            continue
        if not hole.get("enabled", True):
            continue
        hole_wall = str(hole.get("wall", "front")).lower()
        feature_mode = normalize_feature_mode(hole.get("feature_mode", hole.get("mode", "cut")))

        # FIX278W1738E:
        # Otwory przelotowe LID są fizycznie widoczne z obu stron pokrywki.
        # Elementy jednostronne (raised / recess) pozostają widoczne tylko
        # po stronie, do której zostały przypisane. Ta sama zasada działa
        # już w rendererze pojedynczej projekcji i tutaj musi być identyczna.
        same_surface = hole_wall in target_lid_walls
        opposite_through_hole = (
            feature_mode == "cut"
            and hole_wall in {"lid", "lid_inside"}
            and hole_wall not in target_lid_walls
        )
        if not same_surface and not opposite_through_hole:
            continue
        is_inside_hole = hole_wall == "lid_inside"

        source_index = hole.get("_source_index", hole_index)
        direct_selected = (selected_hole_index is not None and source_index == selected_hole_index and source_index is not None)
        is_selected = (
            direct_selected
            or self.is_hole_index_in_group(source_index, selected_hole_group_id)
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

        if hole_type == "circle":
            hh = hw

        px = lid_sx(hx)
        py = lid_sy(hy)
        base_pw = max(hw * s_lid, 6)
        base_ph = max(hh * s_lid, 6)
        a = math.radians(hole_rotate)
        bbox_pw = abs(math.cos(a)) * base_pw + abs(math.sin(a)) * base_ph
        bbox_ph = abs(math.sin(a)) * base_pw + abs(math.cos(a)) * base_ph
        bbox = (px - bbox_pw / 2, py - bbox_ph / 2, px + bbox_pw / 2, py + bbox_ph / 2)
        under_tft_flap = False
        if (not inside_mode) and tft_cover_bbox is not None:
            ax1, ay1, ax2, ay2 = tft_cover_bbox
            bx1, by1, bx2, by2 = bbox
            under_tft_flap = not (bx2 < ax1 or bx1 > ax2 or by2 < ay1 or by1 > ay2)
            if under_tft_flap and not is_selected:
                feature_style = dict(feature_style)
                feature_style.update({"outline": "#a8b2bf", "fill": "", "dash": (2, 2), "width": 1})

        draw_lid_hole_in_top_view(
            px,
            py,
            hw * s_lid,
            hh * s_lid,
            hole_type,
            radius_mm * s_lid,
            feature_style["outline"],
            width=feature_style["width"],
            dash=feature_style["dash"],
            fill=feature_style["fill"],
            rotate_deg=-hole_rotate,
        )
        compact_wallpaper = bool(hole.get("wallpaper_generated") and hole.get("wallpaper_compact_preview", True))
        if compact_wallpaper:
            key = str(hole.get("wallpaper_instance_id") or hole.get("group_id") or "wallpaper")
            info = wallpaper_preview_groups.setdefault(key, {
                "pattern": str(hole.get("wallpaper_pattern") or "Tapeta"),
                "count": 0, "bbox": [bbox[0], bbox[1], bbox[2], bbox[3]],
            })
            info["count"] += 1
            info["bbox"][0] = min(info["bbox"][0], bbox[0]); info["bbox"][1] = min(info["bbox"][1], bbox[1])
            info["bbox"][2] = max(info["bbox"][2], bbox[2]); info["bbox"][3] = max(info["bbox"][3], bbox[3])
        show_member_detail = (not compact_wallpaper) or direct_selected
        if show_member_detail and (not under_tft_flap or is_selected):
            draw_feature_tag(px, py, feature_style, selected=is_selected)
        if (not compact_wallpaper and is_selected) or direct_selected:
            draw_selected_overlay(bbox)
        if show_member_detail and (not under_tft_flap or is_selected):
            draw_preview_layer_badge(bbox, layer_kind)
        if source_index is not None:
            add_preview_hitbox(
                "hole",
                {
                    "index": source_index,
                    "drag_axes": [
                        {"field": "x", "dx": lid_drag_x, "dy": 0.0},
                        {"field": "y", "dx": 0.0, "dy": -1.0 / s_lid},
                    ],
                },
                bbox,
                f"{feature_style['label']} lid {source_index + 1}",
                pad=5
            )

    # A41B: jeden czytelny obrys i jedna etykieta na instancję tapety.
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

    # Teksty na pokrywce / od środka.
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
            angle=-rotate,
            anchor={"left": "w", "right": "e"}.get(align.lower(), "center")
        )
        add_preview_hitbox(
            "text",
            {
                "index": text_index,
                "drag_axes": [
                    {"field": "x", "dx": lid_drag_x, "dy": 0.0},
                    {"field": "y", "dx": 0.0, "dy": -1.0 / s_lid},
                ],
            },
            bbox,
            f"tekst lid {text_index + 1}",
            pad=6
        )
