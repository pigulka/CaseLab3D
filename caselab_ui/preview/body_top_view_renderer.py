"""Renderer kompletnego automatycznego rzutu BODY od góry.

Warstwa renderowania otrzymuje wszystkie dane i funkcje pomocnicze przez jawny
kontekst. Nie modyfikuje geometrii projektu ani generatora SCAD.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math
import os
import tkinter as tk
from typing import Any, Mapping

from .dimension_options import dimension_layer_enabled
from .reference_layers import lipo_hatch_reference_state, lipo_reference_state, pcb_reference_state
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
expand_corner_wrap_preview_holes = _domain_symbol("caselab_core.compound_preset_tools", "expand_corner_wrap_preview_holes")


def draw_body_top_view(app: Any, context: Mapping[str, Any]) -> dict[str, Any]:
    """Rysuje główny automatyczny widok BODY i zwraca artefakty dla kolejnych warstw."""
    self = app
    add_preview_hitbox = context['add_preview_hitbox']
    back_panel_enabled = context['back_panel_enabled']
    body_bottom_preview = context['body_bottom_preview']
    body_snap_clearance = context['body_snap_clearance']
    body_snap_receivers = context['body_snap_receivers']
    c = context['c']
    cl = context['cl']
    corner_r = context['corner_r']
    corner_style = context['corner_style']
    cw = context['cw']
    draw_case_shape = context['draw_case_shape']
    draw_feature_tag = context['draw_feature_tag']
    draw_hole_shape = context['draw_hole_shape']
    draw_preview_layer_badge = context['draw_preview_layer_badge']
    draw_selected_overlay = context['draw_selected_overlay']
    estimate_preview_text_box = context['estimate_preview_text_box']
    flatten_preview_points = context['flatten_preview_points']
    front_panel_enabled = context['front_panel_enabled']
    is_preview_selected = context['is_preview_selected']
    lid_snap_d = context['lid_snap_d']
    lid_snap_w = context['lid_snap_w']
    max_wall = context['max_wall']
    normalize_feature_mode = context['normalize_feature_mode']
    params = context['params']
    preview_feature_style = context['preview_feature_style']
    preview_layer_kind = context['preview_layer_kind']
    preview_layer_text_color = context['preview_layer_text_color']
    preview_points_bbox = context['preview_points_bbox']
    rect_from_center = context['rect_from_center']
    rotate_preview_points = context['rotate_preview_points']
    scale = context['scale']
    selected_text_index = context['selected_text_index']
    sx = context['sx']
    sy = context['sy']
    tight_body_bottom = context['tight_body_bottom']
    tight_body_left = context['tight_body_left']
    tight_body_right = context['tight_body_right']
    tight_body_top = context['tight_body_top']
    wall_back = context['wall_back']
    wall_front = context['wall_front']
    wall_left = context['wall_left']
    wall_right = context['wall_right']
    back_panel_mount = context['back_panel_mount']
    back_panel_w = context['back_panel_w']
    back_panel_x = context['back_panel_x']
    back_slide_bottom_stop = context['back_slide_bottom_stop']
    back_slide_left_rail = context['back_slide_left_rail']
    back_slide_left_rail_d = context['back_slide_left_rail_d']
    back_slide_left_rail_w = context['back_slide_left_rail_w']
    back_slide_pocket_w = context['back_slide_pocket_w']
    back_slide_pocket_x = context['back_slide_pocket_x']
    back_slide_right_rail = context['back_slide_right_rail']
    back_slide_right_rail_d = context['back_slide_right_rail_d']
    back_slide_right_rail_w = context['back_slide_right_rail_w']
    back_slide_stop_w = context['back_slide_stop_w']
    back_slide_stop_x = context['back_slide_stop_x']
    body_posts = context['body_posts']
    front_panel_mount = context['front_panel_mount']
    front_panel_w = context['front_panel_w']
    front_panel_x = context['front_panel_x']
    front_slide_bottom_stop = context['front_slide_bottom_stop']
    front_slide_left_rail = context['front_slide_left_rail']
    front_slide_left_rail_d = context['front_slide_left_rail_d']
    front_slide_left_rail_w = context['front_slide_left_rail_w']
    front_slide_pocket_w = context['front_slide_pocket_w']
    front_slide_pocket_x = context['front_slide_pocket_x']
    front_slide_right_rail = context['front_slide_right_rail']
    front_slide_right_rail_d = context['front_slide_right_rail_d']
    front_slide_right_rail_w = context['front_slide_right_rail_w']
    front_slide_stop_w = context['front_slide_stop_w']
    front_slide_stop_x = context['front_slide_stop_x']
    panel_rail_w = context['panel_rail_w']
    post_d = context['post_d']
    post_offset = context['post_offset']
    # Osie pomocnicze i siatka współrzędnych.
    if hasattr(self, "show_axes") and self.show_axes.get():
        # Główne osie X/Y przechodzą przez środek obudowy.
        c.create_line(sx(-cw / 2), sy(0), sx(cw / 2), sy(0), fill="#dddddd", width=1)
        c.create_line(sx(0), sy(-cl / 2), sx(0), sy(cl / 2), fill="#dddddd", width=1)

        # Strzałki kierunku osi.
        c.create_line(sx(0), sy(0), sx(min(cw / 2, 30)), sy(0), arrow="last", fill="#555555", width=2)
        c.create_text(sx(min(cw / 2, 30)) + 10, sy(0), text="+X", fill="#555555", font=("Segoe UI", 9, "bold"))

        c.create_line(sx(0), sy(0), sx(0), sy(min(cl / 2, 30)), arrow="last", fill="#555555", width=2)
        c.create_text(sx(0) + 16, sy(min(cl / 2, 30)), text="+Y", fill="#555555", font=("Segoe UI", 9, "bold"))

        # Opis osi Z jako przypomnienie, bo Z nie widać w rzucie z góry.
        c.create_text(
            12,
            56,
            text="Z = wysokość środka otworu od dna obudowy",
            anchor="nw",
            font=("Segoe UI", 8),
            fill="#555555"
        )

        # Podziałki co 10 mm, jeśli nie zrobi się zbyt gęsto.
        grid_step = 10
        if scale * grid_step >= 12:
            x_tick = -int(cw / 2 // grid_step) * grid_step
            while x_tick <= cw / 2:
                if abs(x_tick) > 0.001:
                    c.create_line(sx(x_tick), sy(-cl / 2), sx(x_tick), sy(cl / 2), fill="#eeeeee")
                    c.create_text(sx(x_tick), sy(-cl / 2) + 28, text=f"{x_tick:g}", fill="#999999", font=("Segoe UI", 7))
                x_tick += grid_step

            y_tick = -int(cl / 2 // grid_step) * grid_step
            while y_tick <= cl / 2:
                if abs(y_tick) > 0.001:
                    c.create_line(sx(-cw / 2), sy(y_tick), sx(cw / 2), sy(y_tick), fill="#eeeeee")
                    c.create_text(sx(-cw / 2) - 20, sy(y_tick), text=f"{y_tick:g}", fill="#999999", font=("Segoe UI", 7))
                y_tick += grid_step

    # Główne pole widoku z góry dolnej części.
    # FIX114/FIX115:
    # Ramka środka jest ciasno dopasowana do rzeczywistej obudowy,
    # ale pola widoków ścian pozostają stabilne, żeby nie rozciągać paneli front/back.
    body_area_selected = is_preview_selected("body_area", area="body_top")
    body_locked = bool(self.get_preview_side_locked("body"))
    body_lock_color = "#d97706"
    body_area_outline = body_lock_color if body_locked else "#d8d8d8"
    c.create_rectangle(
        tight_body_left,
        tight_body_top,
        tight_body_right,
        tight_body_bottom,
        outline=body_area_outline,
        fill=("#fff7ed" if body_locked else "#ffffff"),
        width=(4 if body_locked else 1)
    )
    add_preview_hitbox(
        "body_area",
        {"area": "body_top"},
        (tight_body_left, tight_body_top, tight_body_right, tight_body_bottom),
        "body top / obudowa",
        pad=0
    )
    c.create_text(
        tight_body_left + 6, tight_body_top + 4,
        text="DÓŁ / body top" + ("  |  LOCK" if body_locked else ""),
        anchor="nw", font=("Segoe UI", 8, "bold"),
        fill=(body_lock_color if body_locked else "#333333")
    )

    # FIX196: siatka tła dla głównego rzutu body/top.
    self.draw_preview_grid_mm(c, sx, sy, -cw / 2, cw / 2, -cl / 2, cl / 2, self.get_preview_grid_step(), self.get_preview_grid_minor_enabled())

    # Obrys zewnętrzny zgodny z wybranym typem narożników.
    draw_case_shape(0, 0, cw, cl, corner_style, corner_r, (body_lock_color if body_locked else "black"), width=(4 if body_locked else 3))
    # A42: uproszczony rzut EDGE ARMOR. Nie tworzymy dodatkowych
    # hitboxów — to warstwa informacyjna nad rzeczywistą parametryczną geometrią.
    edge_cfg = next((h for h in getattr(self, "holes", []) if isinstance(h, dict) and h.get("edge_armor_config") and str(h.get("edge_armor_scope", "")).lower() == "body" and h.get("enabled", True) is not False), None)
    if edge_cfg and corner_style == "round" and corner_r > 0:
        try:
            aw = max(float(edge_cfg.get("edge_armor_width", 5.0)), 0.8)
            dep = max(float(edge_cfg.get("edge_armor_depth", 0.7)), 0.1)
            color = "#475569"
            lw = max(2, min(6, int(round(dep * scale + 1))))
            rr = corner_r + dep / 2.0
            specs = [
                (-cw/2+corner_r, -cl/2+corner_r, 180, "fl"),
                ( cw/2-corner_r, -cl/2+corner_r, 270, "fr"),
                (-cw/2+corner_r,  cl/2-corner_r,  90, "bl"),
                ( cw/2-corner_r,  cl/2-corner_r,   0, "br"),
            ]
            for cx0, cy0, start, tag in specs:
                x1, x2 = sorted((sx(cx0-rr), sx(cx0+rr)))
                y1, y2 = sorted((sy(cy0-rr), sy(cy0+rr)))
                c.create_arc(x1, y1, x2, y2, start=start, extent=90, style="arc", outline=color, width=lw)
                # krótkie skrzydła na obu stycznych ścianach
                if tag == "fl":
                    c.create_line(sx(cx0), sy(-cl/2), sx(cx0+aw), sy(-cl/2), fill=color, width=lw)
                    c.create_line(sx(-cw/2), sy(cy0), sx(-cw/2), sy(cy0+aw), fill=color, width=lw)
                elif tag == "fr":
                    c.create_line(sx(cx0-aw), sy(-cl/2), sx(cx0), sy(-cl/2), fill=color, width=lw)
                    c.create_line(sx(cw/2), sy(cy0), sx(cw/2), sy(cy0+aw), fill=color, width=lw)
                elif tag == "bl":
                    c.create_line(sx(cx0), sy(cl/2), sx(cx0+aw), sy(cl/2), fill=color, width=lw)
                    c.create_line(sx(-cw/2), sy(cy0-aw), sx(-cw/2), sy(cy0), fill=color, width=lw)
                else:
                    c.create_line(sx(cx0-aw), sy(cl/2), sx(cx0), sy(cl/2), fill=color, width=lw)
                    c.create_line(sx(cw/2), sy(cy0-aw), sx(cw/2), sy(cy0), fill=color, width=lw)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # FIX200: napisy LEWA/PRAWA usunięte; front/back mają przesuwalne opisy.
    label_offsets = self.get_preview_view_offsets_config()
    back_off = label_offsets.get("edge_back_label", {"dx": 0.0, "dy": 0.0})
    front_off = label_offsets.get("edge_front_label", {"dx": 0.0, "dy": 0.0})
    back_px = sx(0) + float(back_off.get("dx", 0.0) or 0.0)
    back_py = sy(cl / 2) - 14 + float(back_off.get("dy", 0.0) or 0.0)
    front_px = sx(0) + float(front_off.get("dx", 0.0) or 0.0)
    front_py = sy(-cl / 2) + 14 + float(front_off.get("dy", 0.0) or 0.0)
    c.create_text(back_px, back_py, text="TYŁ / back", font=("Segoe UI", 9, "bold"), fill="#333333")
    c.create_text(front_px, front_py, text="PRZÓD / front", font=("Segoe UI", 9, "bold"), fill="#333333")
    add_preview_hitbox("edge_label", {"edge": "back"}, (back_px - 42, back_py - 11, back_px + 42, back_py + 11), "opis TYŁ / back", pad=3)
    add_preview_hitbox("edge_label", {"edge": "front"}, (front_px - 50, front_py - 11, front_px + 50, front_py + 11), "opis PRZÓD / front", pad=3)

    # Obrys wewnętrzny.
    inner_w = max(cw - wall_left - wall_right, 1)
    inner_l = max(cl - wall_front - wall_back, 1)
    inner_x = (wall_left - wall_right) / 2
    inner_y = (wall_front - wall_back) / 2
    draw_case_shape(
        inner_x,
        inner_y,
        inner_w,
        inner_l,
        corner_style,
        max(corner_r - max_wall, 0),
        "#777777",
        width=1,
        dash=(4, 3)
    )
    c.create_text(sx(0), sy(0), text="wnętrze obudowy", fill="#777777", font=("Segoe UI", 9))

    # FIX250P: ramka/szyny paneli są zawsze widoczne na BODY TOP, gdy panel istnieje.
    # To jest podgląd kontrolny kolizji — nie zmienia SCAD/STL.
    def draw_auto_panel_footprint(side_name):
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
                wall_y = -cl / 2 + max(wall_front, 0.1)
                direction = 1.0
                panel_y = -cl / 2 + max(wall_front, 0.1) / 2
                panel_depth = max(wall_front + 2.0, 3.0)
                label = "ramka/szyny FRONT"
                label_y = sy(wall_y + 5.0)
                label_anchor = "s"
                drag_axes = [{"field": "front_panel_x", "dx": 1.0 / scale, "dy": 0.0}]
                selected_panel = is_preview_selected("panel", side="front")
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
                wall_y = cl / 2 - max(wall_back, 0.1)
                direction = -1.0
                panel_y = cl / 2 - max(wall_back, 0.1) / 2
                panel_depth = max(wall_back + 2.0, 3.0)
                label = "ramka/szyny BACK"
                label_y = sy(wall_y - 5.0)
                label_anchor = "n"
                drag_axes = [{"field": "back_panel_x", "dx": 1.0 / scale, "dy": 0.0}]
                selected_panel = is_preview_selected("panel", side="back")

            outline = "#d00000" if selected_panel else "#7b2cbf"
            width = 3 if selected_panel else 2
            panel_bbox = rect_from_center(panel_x, panel_y, panel_w, panel_depth)
            c.create_rectangle(*panel_bbox, outline=outline, fill="", width=width, dash=(4, 2))

            # FIX270K: główny BODY używa dokładnie tych samych współrzędnych
            # prowadnic co pełny TOP i generator SCAD. W FIX270J pozostała tu
            # stara logika rysująca szyny poza obrysem kieszeni.
            left_x = pocket_x - pocket_w / 2 + rail_left_w / 2
            right_x = pocket_x + pocket_w / 2 - rail_right_w / 2
            left_y = wall_y + direction * (rail_left_d / 2)
            right_y = wall_y + direction * (rail_right_d / 2)
            left_enabled = ((side_name == "front" and front_slide_left_rail) or (side_name == "back" and back_slide_left_rail) or not is_slide)
            right_enabled = ((side_name == "front" and front_slide_right_rail) or (side_name == "back" and back_slide_right_rail) or not is_slide)
            if left_enabled:
                c.create_rectangle(*rect_from_center(left_x, left_y, rail_left_w, rail_left_d), outline="#5b21b6", fill="#c4b5fd", width=3)
            if right_enabled:
                c.create_rectangle(*rect_from_center(right_x, right_y, rail_right_w, rail_right_d), outline="#5b21b6", fill="#c4b5fd", width=3)

            stop_enabled = ((side_name == "front" and front_slide_bottom_stop) or (side_name == "back" and back_slide_bottom_stop) or not is_slide)
            if stop_enabled:
                stop_w = max(float((front_slide_stop_w if side_name == "front" else back_slide_stop_w) if is_slide else pocket_w), 0.1)
                stop_x = float((front_slide_stop_x if side_name == "front" else back_slide_stop_x) if is_slide else pocket_x)
                stop_d = max(float(params.get(("front" if side_name == "front" else "back") + "_slide_stop_d", params.get("panel_rail_d", 1.6))), 0.4)
                stop_y = wall_y + direction * (stop_d / 2)
                c.create_rectangle(*rect_from_center(stop_x, stop_y, stop_w, stop_d), outline="#9a3412", fill="#fdba74", width=3)
                if selected_panel:
                    c.create_text(sx(stop_x), sy(stop_y), text="STOP", font=("Segoe UI", 6, "bold"), fill="#9a3412")

            if is_slide:
                # Wewnętrzna belka prowadnic występuje w SCAD zarówno dla FRONT,
                # jak i BACK. Pokazujemy ją również w głównym rysunku BODY.
                inner_depth = max(rail_left_d, rail_right_d, 0.4)
                inner_y_bar = wall_y + direction * (
                    float(params.get("panel_th", 1.2))
                    + 2.0 * float(params.get("panel_pocket_clearance", 0.25))
                    + inner_depth / 2.0
                )
                c.create_rectangle(*rect_from_center(pocket_x, inner_y_bar, pocket_w, inner_depth), outline="#1d4ed8", fill="#93c5fd", width=3)
                if selected_panel:
                    c.create_text(sx(pocket_x), sy(inner_y_bar), text="BELKA", font=("Segoe UI", 6, "bold"), fill="#1d4ed8")

            stop_state = "STOP ON" if stop_enabled else "STOP OFF"
            # Szczegóły prowadnic pokazuj przy zaznaczeniu, nie na wszystkich
            # nakładających się warstwach złożonego modelu.
            if selected_panel:
                c.create_text(
                    (panel_bbox[0] + panel_bbox[2]) / 2, label_y,
                    text=f"{label}\n{stop_state}", width=max(60, panel_bbox[2] - panel_bbox[0]),
                    anchor=label_anchor, font=("Segoe UI", 8, "bold"), fill="#7b2cbf")
            add_preview_hitbox(
                "panel",
                {"side": side_name, "locked": self.get_preview_panel_lock_enabled(), "drag_axes": [] if self.get_preview_panel_lock_enabled() else drag_axes},
                panel_bbox,
                f"panel {side_name} + ramka/szyny na body",
                pad=5
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX270N: prowadnice BODY będą dorysowane po PCB, żeby nie ginęły pod jego warstwą.

    # Przegrody wewnętrzne / organizer.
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
                    c.create_rectangle(
                        *rect_from_center(x_pos, inner_y, div_th, usable_l),
                        outline="#8a5a00",
                        fill="#fff0c7",
                        width=1
                    )
                for j in range(1, div_y_count + 1):
                    y_pos = inner_y - usable_l / 2 + j * usable_l / (div_y_count + 1)
                    c.create_rectangle(
                        *rect_from_center(inner_x, y_pos, usable_w, div_th),
                        outline="#8a5a00",
                        fill="#fff0c7",
                        width=1
                    )
                if div_x_count or div_y_count:
                    try:
                        div_info = self.calculate_internal_divider_cell_info(params)
                        self.update_internal_divider_cell_info_label(params)
                        show_labels = bool(params.get("internal_divider_show_cell_labels", True))
                        label_txt = (
                            f"przegrody X={div_x_count} Y={div_y_count}  "
                            f"komórka {div_info['cell_w']:.1f}x{div_info['cell_l']:.1f} mm"
                        )
                        c.create_text(
                            sx(inner_x),
                            sy(inner_y) + 14,
                            text=label_txt,
                            fill="#8a5a00",
                            font=("Segoe UI", 8, "bold")
                        )
                        if show_labels:
                            c.create_text(
                                sx(inner_x),
                                sy(inner_y) + 30,
                                text=f"komórki: {div_info['cells_x']}x{div_info['cells_y']} = {div_info['cell_count']} szt.",
                                fill="#8a5a00",
                                font=("Segoe UI", 7)
                            )
                    except Exception:
                        c.create_text(
                            sx(inner_x),
                            sy(inner_y) + 14,
                            text=f"przegrody X={div_x_count} Y={div_y_count}",
                            fill="#8a5a00",
                            font=("Segoe UI", 8, "bold")
                        )
                else:
                    self.update_internal_divider_cell_info_label(params)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    else:
        self.update_internal_divider_cell_info_label(params)

    def draw_body_posts_preview(add_hitboxes=True):
        """FIX198B: rysowanie słupków dolnej części; można powtórzyć na wierzchu PCB."""
        if not body_posts:
            return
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
            try:
                px = float(px)
                py = float(py)
            except Exception:
                continue
            selected_post = is_preview_selected("post", post_id=post_id)
            post_outline = "#d00000" if selected_post else "#000000"
            post_width = 3 if selected_post else 2
            # FIX198C: po przeniesieniu rysowania słupków do funkcji helpera
            # promień musi być liczony lokalnie, inaczej draw_preview kończy się NameError.
            r = post_d / 2
            bbox = (sx(px - r), sy(py + r), sx(px + r), sy(py - r))
            c.create_oval(*bbox, outline=post_outline, width=post_width)
            c.create_oval(sx(px - 1.2), sy(py + 1.2), sx(px + 1.2), sy(py - 1.2), fill=post_outline)
            if add_hitboxes:
                post_hitbox_data = {"post_id": post_id}
                if params.get("post_position_mode") == "ręczne XY":
                    post_key = str(post_id).lower()
                    post_hitbox_data["drag_axes"] = [
                        {"field": f"post_{post_key}_x", "dx": 1.0 / scale, "dy": 0.0},
                        {"field": f"post_{post_key}_y", "dx": 0.0, "dy": -1.0 / scale},
                    ]
                add_preview_hitbox("post", post_hitbox_data, bbox, f"słupek {post_id}", pad=6)

    # Słupki dolnej części.
    draw_body_posts_preview(add_hitboxes=True)
    # Opis słupków został przeniesiony do legendy, żeby nie nachodził na rysunek/legendę.

    # Gniazda/wcięcia pod zatrzaski pokrywki.
    if body_snap_receivers:
        recv_color = "#8a2be2"
        recv_w = lid_snap_w + 2 * body_snap_clearance
        recv_d_front = wall_front + lid_snap_d + 2 * body_snap_clearance
        recv_d_back = wall_back + lid_snap_d + 2 * body_snap_clearance
        recv_d_left = wall_left + lid_snap_d + 2 * body_snap_clearance
        recv_d_right = wall_right + lid_snap_d + 2 * body_snap_clearance

        c.create_rectangle(*rect_from_center(0, -cl / 2 + wall_front / 2, recv_w, recv_d_front), outline=recv_color, width=2, dash=(4, 2))
        c.create_rectangle(*rect_from_center(0, cl / 2 - wall_back / 2, recv_w, recv_d_back), outline=recv_color, width=2, dash=(4, 2))
        c.create_rectangle(*rect_from_center(-cw / 2 + wall_left / 2, 0, recv_d_left, recv_w), outline=recv_color, width=2, dash=(4, 2))
        c.create_rectangle(*rect_from_center(cw / 2 - wall_right / 2, 0, recv_d_right, recv_w), outline=recv_color, width=2, dash=(4, 2))

    # Z100: skonfigurowane wyposażenie pozostaje widoczne jako REFERENCJA także
    # przy master switch OFF. To jest wyłącznie warstwa 2D — nie włącza
    # geometrii ani eksportu STL.
    lipo_configured, lipo_enabled = lipo_reference_state(params)
    hatch_configured, hatch_enabled = lipo_hatch_reference_state(params)
    if lipo_configured:
        try:
            bx = float(params.get("battery_lipo_x", 0))
            by = float(params.get("battery_lipo_y", 0))
            bw = float(params.get("battery_lipo_w", 35))
            bl = float(params.get("battery_lipo_l", 50))
            bh = float(params.get("battery_lipo_h", 6))
            bc = float(params.get("battery_lipo_clearance", 0.8))
            lipo_ref = not lipo_enabled
            bbox_bat = rect_from_center(bx, by, bw, bl)
            c.create_rectangle(
                *bbox_bat,
                outline="#a78bfa" if lipo_ref else "#8b5cf6",
                fill="#f5f3ff" if lipo_ref else "#ede9fe",
                width=2,
                dash=(3, 3) if lipo_ref else (5, 2),
                stipple="gray25",
            )

            # Klapkę pokazujemy również przy OFF, jeśli projekt jawnie przechowuje
            # jej konfigurację. Dzięki temu nie znika z projektu tylko dlatego,
            # że aktualnie nie jest generowana do druku.
            if hatch_enabled or hatch_configured:
                hm = float(params.get("battery_lipo_hatch_margin", 3))
                hatch_bbox = rect_from_center(bx, by, bw + 2 * hm, bl + 2 * hm)
                c.create_rectangle(
                    *hatch_bbox,
                    outline="#6b7280" if not hatch_enabled else "#111827",
                    fill="",
                    width=2,
                    dash=(2, 3) if not hatch_enabled else (6, 3),
                )
                c.create_text(
                    hatch_bbox[2] - 4, hatch_bbox[1] + 3,
                    text="KLAPKA OFF / REF" if not hatch_enabled else "KLAPKA",
                    anchor="ne", font=("Segoe UI", 6, "bold"),
                    fill="#6b7280" if not hatch_enabled else "#111827",
                )

            tray_enabled = bool(params.get("battery_lipo_tray_enabled", False))
            pocket_enabled = bool(params.get("battery_lipo_pocket_enabled", False))

            # Niska ramka LiPo. Przy master OFF nadal jest referencją, ale nie
            # udaje aktywnej geometrii produkcyjnej.
            if tray_enabled and not pocket_enabled:
                tray_gap = float(params.get("battery_lipo_tray_gap", 0.6))
                tray_wall = float(params.get("battery_lipo_tray_wall", 1.2))
                tray_bbox = rect_from_center(
                    bx, by,
                    bw + 2 * tray_gap + 2 * tray_wall,
                    bl + 2 * tray_gap + 2 * tray_wall,
                )
                c.create_rectangle(
                    *tray_bbox, outline="#a78bfa" if lipo_ref else "#6d28d9",
                    fill="", width=2, dash=(3, 3) if lipo_ref else (),
                )
                if bool(params.get("battery_lipo_wire_channel", False)):
                    side_txt = str(params.get("battery_lipo_wire_channel_side", "BACK")).strip().upper()
                    ww = float(params.get("battery_lipo_wire_channel_w", 6))
                    wl = float(params.get("battery_lipo_wire_channel_l", 12))
                    if side_txt in ["BACK", "TYŁ", "TYL", "B"]:
                        ch = rect_from_center(bx, by + bl / 2 + tray_gap + tray_wall / 2, ww, max(wl, tray_wall))
                    elif side_txt in ["FRONT", "PRZÓD", "PRZOD", "F"]:
                        ch = rect_from_center(bx, by - bl / 2 - tray_gap - tray_wall / 2, ww, max(wl, tray_wall))
                    elif side_txt in ["LEFT", "LEWA", "L"]:
                        ch = rect_from_center(bx - bw / 2 - tray_gap - tray_wall / 2, by, max(wl, tray_wall), ww)
                    else:
                        ch = rect_from_center(bx + bw / 2 + tray_gap + tray_wall / 2, by, max(wl, tray_wall), ww)
                    c.create_rectangle(*ch, outline="#c084fc" if lipo_ref else "#a855f7", fill="#faf5ff", width=1, dash=(2, 2))

            # Z100: naprawa starego martwego warunku. W Z98 rysowanie kieszeni
            # znajdowało się wewnątrz `if ... and not pocket_enabled`, więc przy
            # pocket_enabled=True ten kod był nieosiągalny.
            if pocket_enabled:
                p_gap = float(params.get("battery_lipo_pocket_gap", 0.6))
                p_wall = float(params.get("battery_lipo_pocket_wall", 1.2))
                pocket_bbox = rect_from_center(
                    bx, by,
                    bw + 2 * p_gap + 2 * p_wall,
                    bl + 2 * p_gap + 2 * p_wall,
                )
                c.create_rectangle(
                    *pocket_bbox, outline="#5eead4" if lipo_ref else "#0f766e",
                    fill="", width=2, dash=(3, 3) if lipo_ref else (),
                )
                if bool(params.get("battery_lipo_pocket_wire_holes", False)):
                    side_txt = str(params.get("battery_lipo_pocket_wire_hole_side", "BACK")).strip().upper()
                    hd = float(params.get("battery_lipo_pocket_wire_hole_d", 2.2))
                    hs = float(params.get("battery_lipo_pocket_wire_hole_spacing", 6)) / 2
                    hole_r = max(hd / 2, 0.8)
                    if side_txt in ["RIGHT", "PRAWA", "P"]:
                        coords = [(bx + bw / 2 + p_gap + p_wall / 2, by - hs), (bx + bw / 2 + p_gap + p_wall / 2, by + hs)]
                    else:
                        coords = [(bx - bw / 2 - p_gap - p_wall / 2, by - hs), (bx - bw / 2 - p_gap - p_wall / 2, by + hs)]
                    for hx, hy in coords:
                        oval = rect_from_center(hx, hy, hole_r * 2, hole_r * 2)
                        c.create_oval(*oval, outline="#5eead4" if lipo_ref else "#115e59", fill="#f0fdfa", width=1)

            if bool(params.get("battery_lipo_top_clips_enabled", False)):
                clip_w = float(params.get("battery_lipo_top_clip_w", 6))
                clip_d = float(params.get("battery_lipo_top_clip_d", 4))
                for sign_x in [-1, 1]:
                    for sign_y in [-1, 1]:
                        cb = rect_from_center(
                            bx + sign_x * (bw / 2 - clip_w / 2),
                            by + sign_y * (bl / 2 - clip_d / 2),
                            clip_w, clip_d,
                        )
                        c.create_rectangle(*cb, outline="#c4b5fd" if lipo_ref else "#7c3aed", fill="#f5f3ff", width=1)

            c.create_text(
                (bbox_bat[0] + bbox_bat[2]) / 2,
                (bbox_bat[1] + bbox_bat[3]) / 2,
                text=f"LiPo {bw:g}x{bl:g}x{bh:g}\nluz {bc:g}" + ("\nOFF — REFERENCJA" if lipo_ref else ""),
                anchor="center",
                font=("Segoe UI", 7, "bold"),
                fill="#7c3aed" if lipo_ref else "#5b21b6",
            )
        except Exception as e:
            try:
                self.log_exception("draw_preview_lipo_reference", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Obrys PCB / pomocniczy podgląd płytki - nie jest drukowany.
    pcb_configured, pcb_enabled = pcb_reference_state(params)
    if pcb_configured:
        try:
            pcb_ref = not pcb_enabled
            pcb_x = float(params.get("pcb_board_x", 0))
            pcb_y = float(params.get("pcb_board_y", 0))
            pcb_w = float(params.get("pcb_board_w", 50))
            pcb_l = float(params.get("pcb_board_l", params.get("pcb_board_h", 80)))
            pcb_z = float(params.get("pcb_board_z", 0))
            pcb_th = float(params.get("pcb_board_th", 1.6))
            pcb_selected = is_preview_selected("pcb_board", target="pcb_board")
            pcb_has_image = bool(params.get("pcb_image_enabled", False)) and bool(str(params.get("pcb_image_path", "") or "").strip())
            pcb_locked = bool(params.get("pcb_board_locked", False))
            is_round_case = str(params.get("case_shape", "") or "").strip().lower() in {"okrągła", "okragla", "round", "circle"}

            if is_round_case:
                pcb_d = max(min(pcb_w, pcb_l), 0.1)
                bbox_raw = rect_from_center(pcb_x, pcb_y, pcb_d, pcb_d)
                bbox = tuple(int(round(v)) for v in bbox_raw)
                c.create_oval(*bbox, outline="", fill="" if pcb_ref else ("#dcfce7" if pcb_has_image else "#bbf7d0"), width=0, stipple="gray25")
                try:
                    if pcb_has_image:
                        self.draw_pcb_image_overlay(c, params.get("pcb_image_path", ""), bbox, params)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                c.create_oval(
                    *bbox,
                    outline="#9ca3af" if pcb_ref else ("#d00000" if pcb_selected else "#15803d"),
                    fill="",
                    width=2 if pcb_ref else (3 if pcb_selected else 2),
                    dash=(2, 3) if pcb_ref else (6, 3)
                )
                cx = (bbox[0] + bbox[2]) / 2
                cy = (bbox[1] + bbox[3]) / 2
                c.create_line(bbox[0], cy, bbox[2], cy, fill="#9ca3af" if pcb_ref else ("#16a34a" if not pcb_has_image else "#86efac"), dash=(3, 3))
                c.create_line(cx, bbox[1], cx, bbox[3], fill="#9ca3af" if pcb_ref else ("#16a34a" if not pcb_has_image else "#86efac"), dash=(3, 3))
                label_text = f"PCB Ø{pcb_d:g}  Z laminatu={pcb_z:g}  laminat={pcb_th:g}  dół={float(params.get('pcb_components_bottom_h',0)):g}  góra={float(params.get('pcb_components_top_h',0)):g}"
            else:
                bbox_raw = rect_from_center(pcb_x, pcb_y, pcb_w, pcb_l)
                # FIX270ZO: raster i linie PCB używają identycznej ramki całkowitopikselowej.
                bbox = tuple(int(round(v)) for v in bbox_raw)
                c.create_rectangle(
                    *bbox,
                    outline="",
                    fill="" if pcb_ref else ("#dcfce7" if pcb_has_image else "#bbf7d0"),
                    width=0,
                    stipple="gray25"
                )
                try:
                    if pcb_has_image:
                        self.draw_pcb_image_overlay(c, params.get("pcb_image_path", ""), bbox, params)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                c.create_rectangle(
                    *bbox,
                    outline="#9ca3af" if pcb_ref else ("#d00000" if pcb_selected else "#15803d"),
                    fill="",
                    width=2 if pcb_ref else (3 if pcb_selected else 2),
                    dash=(2, 3) if pcb_ref else (6, 3)
                )
                # Przekątne są pomocnicze. Gdy jest obraz, rysujemy je bardzo delikatnie.
                c.create_line(bbox[0], bbox[1], bbox[2], bbox[3], fill="#9ca3af" if pcb_ref else ("#16a34a" if not pcb_has_image else "#86efac"), dash=(3, 3))
                c.create_line(bbox[0], bbox[3], bbox[2], bbox[1], fill="#9ca3af" if pcb_ref else ("#16a34a" if not pcb_has_image else "#86efac"), dash=(3, 3))
                label_text = f"PCB {pcb_w:g}x{pcb_l:g}  Z laminatu={pcb_z:g}  laminat={pcb_th:g}  dół={float(params.get('pcb_components_bottom_h',0)):g}  góra={float(params.get('pcb_components_top_h',0)):g}"

            if pcb_enabled:
                board_hitbox_data = {"target": "pcb_board", "locked": pcb_locked}
                if not pcb_locked:
                    board_hitbox_data["drag_axes"] = [
                        {"field": "pcb_board_x", "dx": 1.0 / scale, "dy": 0.0},
                        {"field": "pcb_board_y", "dx": 0.0, "dy": -1.0 / scale},
                    ]
                add_preview_hitbox(
                    "pcb_board",
                    board_hitbox_data,
                    bbox,
                    "obrys PCB zablokowany" if pcb_locked else "obrys PCB",
                    pad=5
                )
            c.create_text(
                (bbox[0] + bbox[2]) / 2,
                bbox[1] + 4,
                text=label_text + ("  IMG" if bool(params.get("pcb_image_enabled", False)) else "") + ("  LOCK" if pcb_locked else "") + ("  OFF — REFERENCJA" if pcb_ref else ""),
                anchor="n",
                font=("Segoe UI", 7, "bold"),
                fill="#6b7280" if pcb_ref else "#166534"
            )
            # FIX198B/FIX250V:
            # Dorysuj słupki jeszcze raz na wierzchu PCB, żeby nie znikały pod
            # podglądem płytki. Hitboxy zostają dodane tylko w pierwszym
            # rysowaniu, a priorytet kliknięcia słupka jest wyższy od PCB.
            draw_body_posts_preview(add_hitboxes=False)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX270N: prowadnice, BELKA i STOP na samym wierzchu widoku BODY/całość.
    draw_auto_panel_footprint("front")
    draw_auto_panel_footprint("back")

    # Uchwyt krawędziowy PCB / wsuwany bez śrub.
    if bool(params.get("pcb_edge_holder_enabled", False)):
        try:
            hlen = float(params.get("pcb_edge_holder_len", 20))
            hdepth = float(params.get("pcb_edge_holder_depth", 8))
            side = str(params.get("pcb_edge_holder_side", "front"))

            def draw_pcb_clip_preview(hx, hy, label, clip_id):
                if side in ["front", "back"]:
                    bbox = rect_from_center(hx, hy, hlen, hdepth)
                else:
                    bbox = rect_from_center(hx, hy, hdepth, hlen)
                clip_selected = is_preview_selected("pcb_clip", clip_id=clip_id)
                c.create_rectangle(
                    *bbox,
                    outline="#d00000" if clip_selected else "#006400",
                    fill="#dff5df",
                    width=3 if clip_selected else 2,
                    dash=(3, 2)
                )
                add_preview_hitbox(
                    "pcb_clip",
                    {
                        "clip_id": clip_id,
                        "drag_axes": [
                            {"field": f"pcb_edge_holder_{clip_id}_x", "dx": 1.0 / scale, "dy": 0.0},
                            {"field": f"pcb_edge_holder_{clip_id}_y", "dx": 0.0, "dy": -1.0 / scale},
                        ],
                    },
                    bbox,
                    f"PCB clip {clip_id}",
                    pad=5
                )
                c.create_text(
                    (bbox[0] + bbox[2]) / 2,
                    (bbox[1] + bbox[3]) / 2,
                    text=label,
                    anchor="center",
                    font=("Segoe UI", 6, "bold"),
                    fill="#006400"
                )

            draw_pcb_clip_preview(
                float(params.get("pcb_edge_holder_1_x", 0)),
                float(params.get("pcb_edge_holder_1_y", 0)),
                "PCB\nclip 1",
                1
            )
            if bool(params.get("pcb_edge_holder_2_enabled", False)):
                draw_pcb_clip_preview(
                    float(params.get("pcb_edge_holder_2_x", 0)),
                    float(params.get("pcb_edge_holder_2_y", 0)),
                    "PCB\nclip 2",
                    2
                )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Otwory zapisane + roboczy otwór z pól edycji.
    # Każdy otwór dostaje _source_index, żeby kolor zaznaczenia był zgodny
    # z tabelą otworów, nawet gdy podgląd pokazuje roboczą edycję.
    preview_holes = []
    for i, original_hole in enumerate(self.holes):
        copied_hole = dict(original_hole)
        copied_hole["_source_index"] = i
        preview_holes.append(copied_hole)
    selected_hole_index = self.get_selected_hole_index()
    selected_hole_group_id = self.get_hole_group_id_for_index(selected_hole_index)

    # Podgląd edycji zaznaczonego otworu bez natychmiastowego zapisu.
    # To pozwala spokojnie zmieniać X/Y/Z, a zapis zrobić Enterem lub przyciskiem.
    if (
        self.editing_hole_index is not None
        and 0 <= self.editing_hole_index < len(preview_holes)
        and (not hasattr(self, "live_edit_hole") or not self.live_edit_hole.get())
        # W1745C: aktywna szczelina owinięta ma w modelu geometrię logiczną
        # oraz wirtualny fragment drugiej ściany. Roboczy formularz zawiera
        # tylko płaski fragment źródłowy, więc nie może zastąpić tego modelu
        # przed zatwierdzeniem edycji.
        and not bool(preview_holes[self.editing_hole_index].get("corner_wrap_active", False))
        # FIX278W1740X: podczas przeciągania w AUTO pozycja w self.holes jest
        # nowsza niż wartości pól edytora. Nie wolno zastępować jej roboczym
        # otworem z pól, bo graficznie pozostawał on w starej pozycji aż do
        # ButtonRelease. Po zakończeniu drag zwykły podgląd pól działa dalej.
        and not bool(getattr(self, "_preview_hole_drag_in_progress", False))
    ):
        draft_edit = self._hole_from_current_fields_or_none()
        if draft_edit is not None:
            draft_edit["name"] = draft_edit.get("name", "otwor").replace(" *", "") + " edycja"
            draft_edit["_source_index"] = self.editing_hole_index
            preview_holes[self.editing_hole_index] = draft_edit

    # Roboczy otwór z aktualnie wpisanych pól pokazujemy tylko po zaznaczeniu opcji.
    # Dzięki temu po usunięciu wszystkich otworów nie zostaje "duch" USB-C na froncie.
    if hasattr(self, "preview_draft_hole") and self.preview_draft_hole.get() and self.editing_hole_index is None:
        draft_hole = self._hole_from_current_fields_or_none()
        if draft_hole is not None:
            draft_hole["_source_index"] = None
            preview_holes.append(draft_hole)

    # W1745C: dopiero po nałożeniu roboczej edycji rozszerzamy listę o
    # wirtualne fragmenty drugiej ściany. Dzięki temu indeksy realnych otworów
    # pozostają zgodne z editing_hole_index.
    preview_holes = expand_corner_wrap_preview_holes(preview_holes)

    hole_label_rows = []

    for hole_index, hole in enumerate(preview_holes):
        if bool(hole.get("_ui_hidden", False)):
            continue
        if not hole.get("enabled", True):
            continue

        source_index = hole.get("_source_index", hole_index)
        direct_selected = (selected_hole_index is not None and source_index == selected_hole_index and source_index is not None)
        is_selected = (
            direct_selected
            or self.is_hole_index_in_group(source_index, selected_hole_group_id)
        )
        compact_wallpaper = bool(hole.get("wallpaper_generated") and hole.get("wallpaper_compact_preview", True))

        feature_mode = normalize_feature_mode(hole.get("feature_mode", hole.get("mode", "cut")))
        feature_style = preview_feature_style(feature_mode, selected=is_selected)
        hole_outline = feature_style["outline"]
        hole_fill = feature_style["fill"]
        hole_dash = feature_style["dash"]
        hole_width = feature_style["width"]

        name = str(hole.get("name", "otwor"))
        wall_name = hole.get("wall", "front")
        x = float(hole.get("x", 0))
        y = float(hole.get("y", 0))
        z = float(self.clamp_hole_position(hole).get("z", hole.get("z", 0)))
        w = float(hole.get("w", 10))
        h = float(hole.get("h", 5))
        hole_type = hole.get("type", "rect")
        radius = float(hole.get("radius", 0))
        radius_txt = " R" + str(hole.get("radius", "")) if hole_type == "rounded" else ""

        if wall_name == "front":
            yy = -cl / 2 + wall_front / 2
            bbox = rect_from_center(x, yy, max(w, 3), max(wall_front * 1.6, 3))
            draw_hole_shape(x, yy, w, wall_front * 1.6, hole_type, radius, hole_outline, width=hole_width, dash=hole_dash, fill=hole_fill)
            if (not compact_wallpaper) or direct_selected:
                draw_feature_tag(sx(x), sy(yy), feature_style, selected=is_selected)
            if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                add_preview_hitbox("hole", {"index": source_index, "drag_axes": [{"field": "x", "dx": 1.0 / scale, "dy": 0.0}]}, bbox, f"otwór {name}", pad=5)
            if (not compact_wallpaper and is_selected) or direct_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or direct_selected:
                hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  front  X={x:g} Z={z:g}", x, yy, source_index))

        elif wall_name == "back":
            yy = cl / 2 - wall_back / 2
            bbox = rect_from_center(x, yy, max(w, 3), max(wall_back * 1.6, 3))
            draw_hole_shape(x, yy, w, wall_back * 1.6, hole_type, radius, hole_outline, width=hole_width, dash=hole_dash, fill=hole_fill)
            if (not compact_wallpaper) or direct_selected:
                draw_feature_tag(sx(x), sy(yy), feature_style, selected=is_selected)
            if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                add_preview_hitbox("hole", {"index": source_index, "drag_axes": [{"field": "x", "dx": 1.0 / scale, "dy": 0.0}]}, bbox, f"otwór {name}", pad=5)
            if (not compact_wallpaper and is_selected) or direct_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or direct_selected:
                hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  back  X={x:g} Z={z:g}", x, yy, source_index))

        elif wall_name == "left":
            xx = -cw / 2 + wall_left / 2
            bbox = rect_from_center(xx, y, max(wall_left * 1.6, 3), max(w, 3))
            draw_hole_shape(xx, y, wall_left * 1.6, w, hole_type, radius, hole_outline, width=hole_width, dash=hole_dash, fill=hole_fill)
            if (not compact_wallpaper) or direct_selected:
                draw_feature_tag(sx(xx), sy(y), feature_style, selected=is_selected)
            if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                add_preview_hitbox("hole", {"index": source_index, "drag_axes": [{"field": "y", "dx": 0.0, "dy": -1.0 / scale}]}, bbox, f"otwór {name}", pad=5)
            if (not compact_wallpaper and is_selected) or direct_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or direct_selected:
                hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  left  Y={y:g} Z={z:g}", xx, y, source_index))

        elif wall_name == "right":
            xx = cw / 2 - wall_right / 2
            bbox = rect_from_center(xx, y, max(wall_right * 1.6, 3), max(w, 3))
            draw_hole_shape(xx, y, wall_right * 1.6, w, hole_type, radius, hole_outline, width=hole_width, dash=hole_dash, fill=hole_fill)
            if (not compact_wallpaper) or direct_selected:
                draw_feature_tag(sx(xx), sy(y), feature_style, selected=is_selected)
            if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                add_preview_hitbox("hole", {"index": source_index, "drag_axes": [{"field": "y", "dx": 0.0, "dy": -1.0 / scale}]}, bbox, f"otwór {name}", pad=5)
            if (not compact_wallpaper and is_selected) or direct_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or direct_selected:
                hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  right  Y={y:g} Z={z:g}", xx, y, source_index))

        elif str(wall_name).lower() in ["bottom", "bottom_inside"]:
            is_bottom_inside = str(wall_name).lower() == "bottom_inside"
            guide_w = max(w, 3)
            guide_h = max((w if hole_type == "circle" else h), 3)
            bbox = rect_from_center(x, y, guide_w, guide_h)
            if is_bottom_inside:
                guide_dash = (4, 2)
                draw_hole_shape(x, y, guide_w, guide_h, hole_type, radius, "#ffffff", width=5 if not is_selected else 6, dash=guide_dash, fill="")
                draw_hole_shape(x, y, guide_w, guide_h, hole_type, radius, "#6d28d9", width=2 if not is_selected else 3, dash=guide_dash, fill="")
                c.create_text(sx(x), sy(y) - guide_h * scale / 2 - 8, text="B-IN", anchor="s", font=("Segoe UI", 7, "bold"), fill="#6d28d9")
            else:
                draw_hole_shape(x, y, guide_w, guide_h, hole_type, radius, hole_outline, width=hole_width, dash=hole_dash, fill=hole_fill)
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(sx(x), sy(y), feature_style, selected=is_selected)
            if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                add_preview_hitbox(
                    "hole",
                    {"index": source_index, "drag_axes": [{"field": "x", "dx": 1.0 / scale, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / scale}]},
                    bbox,
                    f"otwór {name} / {wall_name}",
                    pad=7
                )
            if (not compact_wallpaper and is_selected) or direct_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or direct_selected:
                hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  {wall_name}  X={x:g} Y={y:g}", x, y, source_index))

        elif wall_name == "panel_front":
            if front_panel_enabled:
                yy = -cl / 2 + max(wall_front, 1.0) + 5
                px = x
                pz = z
                bbox = rect_from_center(px, yy, max(w, 3), max(h, 3))
                draw_hole_shape(px, yy, w, h, hole_type, radius, hole_outline, width=hole_width, dash=hole_dash, fill=hole_fill)
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(sx(px), sy(yy), feature_style, selected=is_selected)
                if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                    add_preview_hitbox(
                        "hole",
                        {
                            "index": source_index,
                            "drag_axes": [
                                {"field": "x", "dx": 1.0 / scale, "dy": 0.0},
                                {"field": "z", "dx": 0.0, "dy": -1.0 / scale},
                            ],
                        },
                        bbox,
                        f"panel_front {name}",
                        pad=5
                    )
                if (not compact_wallpaper and is_selected) or direct_selected:
                    draw_selected_overlay(bbox)
                if (not compact_wallpaper) or direct_selected:
                    hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  panel_front  X={x:g} Z={z:g}", px, yy, source_index))

        elif wall_name == "panel_back":
            if back_panel_enabled:
                yy = cl / 2 - max(wall_back, 1.0) - 5
                px = x
                pz = z
                bbox = rect_from_center(px, yy, max(w, 3), max(h, 3))
                draw_hole_shape(px, yy, w, h, hole_type, radius, hole_outline, width=hole_width, dash=hole_dash, fill=hole_fill)
                if (not compact_wallpaper) or direct_selected:
                    draw_feature_tag(sx(px), sy(yy), feature_style, selected=is_selected)
                if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                    add_preview_hitbox(
                        "hole",
                        {
                            "index": source_index,
                            "drag_axes": [
                                {"field": "x", "dx": 1.0 / scale, "dy": 0.0},
                                {"field": "z", "dx": 0.0, "dy": -1.0 / scale},
                            ],
                        },
                        bbox,
                        f"panel_back {name}",
                        pad=5
                    )
                if (not compact_wallpaper and is_selected) or direct_selected:
                    draw_selected_overlay(bbox)
                if (not compact_wallpaper) or direct_selected:
                    hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  panel_back  X={x:g} Z={z:g}", px, yy, source_index))

        elif wall_name == "bottom" and body_bottom_preview:
            bx = x
            by = y
            bbox = rect_from_center(bx, by, max(w, 3), max((w if hole_type == "circle" else h), 3))
            draw_hole_shape(bx, by, w, (w if hole_type == "circle" else h), hole_type, radius, hole_outline, width=hole_width, dash=hole_dash or (2, 2), fill=hole_fill)
            if (not compact_wallpaper) or direct_selected:
                draw_feature_tag(sx(bx), sy(by), feature_style, selected=is_selected)
            if source_index is not None and not bool(hole.get("corner_wrap_virtual", False)):
                add_preview_hitbox("hole", {"index": source_index, "drag_axes": [{"field": "x", "dx": 1.0 / scale, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / scale}]}, bbox, f"bottom {name}", pad=5)
            if (not compact_wallpaper and is_selected) or direct_selected:
                draw_selected_overlay(bbox)
            if (not compact_wallpaper) or direct_selected:
                hole_label_rows.append(("wall", f"{name}{radius_txt}  [{feature_style['short']}]  bottom  X={x:g} Y={y:g}", bx, by, source_index))

        elif wall_name in ["lid", "lid_inside"]:
            # Otwory pokrywki nie są rysowane na głównym widoku BODY.
            # Są widoczne w panelu LID / pokrywka albo LID / środek po prawej.
            pass
    # Opisy dodanych otworów zostały przeniesione do prawego panelu
    # w zakładce "Otwory", żeby rysunek poglądowy był czystszy.

    if body_bottom_preview:
        for text_index, item in enumerate(getattr(self, "text_items", [])):
            if not item.get("enabled", True):
                continue
            item_wall = self.normalize_text_wall_name(item.get("wall", ""))
            is_inside_text = item_wall == "bottom_inside"
            if item_wall not in ["bottom", "bottom_inside"]:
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
            size_px = max(size_mm * scale, 8)
            px = sx(tx)
            py = sy(ty)
            box_points = estimate_preview_text_box(px, py, content, size_px, align)
            rot_points = rotate_preview_points(box_points, px, py, rotate)
            bbox = preview_points_bbox(rot_points)
            c.create_polygon(flatten_preview_points(rot_points), outline=color, fill="", dash=(3, 2), width=2 if is_selected else 1)
            c.create_text(px, py, text=content, fill=color, font=("Segoe UI", max(int(size_px), 8), "bold" if is_selected else "normal"), angle=-rotate, anchor={"left": "w", "right": "e"}.get(align.lower(), "center"))
            draw_preview_layer_badge(bbox, layer_kind)
            if is_inside_text:
                c.create_text(bbox[2] + 3, bbox[1] - 2, text="IN", anchor="sw", font=("Segoe UI", 6, "bold"), fill="#7b2cbf")
            add_preview_hitbox("text", {"index": text_index, "drag_axes": [{"field": "x", "dx": 1.0 / scale, "dy": 0.0}, {"field": "y", "dx": 0.0, "dy": -1.0 / scale}]}, bbox, f"tekst {item_wall} {text_index + 1}", pad=6)

    def draw_dimension_mode_overlay():
        # FIX278W1693: dane paneli są budowane od zera przy każdym renderze AUTO.
        self.preview_fixed_dimension_panel_data = {}
        show_body_dimensions = dimension_layer_enabled(
            self, "body", relevant_kinds=("body", "wall", "case")
        )
        show_pcb_dimensions = dimension_layer_enabled(
            self, "pcb", relevant_kinds=("pcb", "pcb_post", "pcb_clip")
        )
        if not show_body_dimensions and not show_pcb_dimensions:
            return

        dim_color = "#1d4ed8"
        ok_color = "#166534"
        warn_color = "#dc2626"

        # W1692: pozycje okien są kotwiczone względem aktualnego obrysu modelu,
        # a nie jako stałe przesunięcia pikselowe Canvasu. Dzięki temu zoom i
        # zmiana rozmiaru widoku nie wciągają okien na rysunek.
        model_x1, model_x2 = sorted((float(sx(-cw / 2)), float(sx(cw / 2))))
        model_y1, model_y2 = sorted((float(sy(-cl / 2)), float(sy(cl / 2))))
        model_bbox = (model_x1, model_y1, model_x2, model_y2)

        def _infer_overlay_anchor(box, default_side):
            bx1, by1, bx2, by2 = map(float, box)
            mx1, my1, mx2, my2 = model_bbox
            positive = {
                "left": mx1 - bx2,
                "right": bx1 - mx2,
                "top": my1 - by2,
                "bottom": by1 - my2,
            }
            outside = [(gap, side) for side, gap in positive.items() if gap >= 0.0]
            if outside:
                gap, side = min(outside, key=lambda item: item[0])
            else:
                cx = (bx1 + bx2) / 2.0
                cy = (by1 + by2) / 2.0
                mcx = (mx1 + mx2) / 2.0
                mcy = (my1 + my2) / 2.0
                nx = (cx - mcx) / max(1.0, (mx2 - mx1) / 2.0)
                ny = (cy - mcy) / max(1.0, (my2 - my1) / 2.0)
                if abs(nx) >= abs(ny):
                    side = "right" if nx >= 0 else "left"
                else:
                    side = "bottom" if ny >= 0 else "top"
                if side not in {"left", "right", "top", "bottom"}:
                    side = default_side
                gap = 12.0
            if side in {"left", "right"}:
                span = max(1.0, (my2 - my1) - (by2 - by1))
                along = (by1 - my1) / span
            else:
                span = max(1.0, (mx2 - mx1) - (bx2 - bx1))
                along = (bx1 - mx1) / span
            return {"side": side, "gap": max(8.0, min(240.0, float(gap))), "along": max(0.0, min(1.0, float(along)))}

        def _anchored_overlay_position(key, width, height, default_side, legacy_x, legacy_y):
            cfg = getattr(self, "app_config", {}) or {}
            anchors = cfg.get("preview_dimension_overlay_anchors", {}) or {}
            anchor = anchors.get(key) if isinstance(anchors, dict) else None
            if not isinstance(anchor, dict):
                # Jednorazowa migracja starego zapisu dx/dy do kotwicy modelowej.
                offsets = cfg.get("preview_dimension_overlay_offsets", {}) or {}
                raw = offsets.get(key, {}) if isinstance(offsets, dict) else {}
                try:
                    old_x = float(legacy_x) + float((raw or {}).get("dx", 0.0) or 0.0)
                    old_y = float(legacy_y) + float((raw or {}).get("dy", 0.0) or 0.0)
                except Exception:
                    old_x, old_y = float(legacy_x), float(legacy_y)
                anchor = _infer_overlay_anchor((old_x, old_y, old_x + width, old_y + height), default_side)
                if not isinstance(getattr(self, "app_config", None), dict):
                    self.app_config = {}
                target = self.app_config.setdefault("preview_dimension_overlay_anchors", {})
                if isinstance(target, dict):
                    target[key] = dict(anchor)
            side = str(anchor.get("side", default_side) or default_side).lower()
            if side not in {"left", "right", "top", "bottom"}:
                side = default_side
            try:
                gap = max(8.0, min(240.0, float(anchor.get("gap", 12.0) or 12.0)))
                along = max(0.0, min(1.0, float(anchor.get("along", 0.0) or 0.0)))
            except Exception:
                gap, along = 12.0, 0.0
            mx1, my1, mx2, my2 = model_bbox
            canvas_w = max(1.0, float(c.winfo_width()))
            canvas_h = max(1.0, float(c.winfo_height()))

            # Jeżeli po zoomie wybrana strona nie ma już miejsca, automatycznie
            # wybieramy największy wolny margines. Zapobiega to wciskaniu okna
            # na model przez późniejsze ograniczenie do krawędzi Canvasu.
            free_space = {
                "left": max(0.0, mx1 - 6.0),
                "right": max(0.0, canvas_w - mx2 - 6.0),
                "top": max(0.0, my1 - 54.0),
                "bottom": max(0.0, canvas_h - my2 - 6.0),
            }
            required = {
                "left": width + gap,
                "right": width + gap,
                "top": height + gap,
                "bottom": height + gap,
            }
            if free_space.get(side, 0.0) < required.get(side, 0.0):
                fitting = [name for name in ("left", "right", "top", "bottom")
                           if free_space[name] >= required[name]]
                if fitting:
                    side = max(fitting, key=lambda name: free_space[name] - required[name])
                else:
                    side = max(free_space, key=free_space.get)
                    max_gap = free_space[side] - (width if side in {"left", "right"} else height)
                    gap = max(4.0, min(gap, max_gap))

            if side == "left":
                x = mx1 - gap - width
                y = my1 + along * max(0.0, (my2 - my1) - height)
            elif side == "right":
                x = mx2 + gap
                y = my1 + along * max(0.0, (my2 - my1) - height)
            elif side == "top":
                x = mx1 + along * max(0.0, (mx2 - mx1) - width)
                y = my1 - gap - height
            else:
                x = mx1 + along * max(0.0, (mx2 - mx1) - width)
                y = my2 + gap

            x = max(6.0, min(canvas_w - width - 6.0, x))
            y = max(54.0, min(canvas_h - height - 6.0, y))

            # Ostatnia kontrola: przy dostępnej alternatywnej stronie nie wolno
            # pozostawić okna nachodzącego na model.
            overlaps = not (x + width <= mx1 or x >= mx2 or y + height <= my1 or y >= my2)
            if overlaps:
                candidates = sorted(free_space, key=free_space.get, reverse=True)
                for candidate in candidates:
                    if candidate in {"left", "right"} and free_space[candidate] < width + 4.0:
                        continue
                    if candidate in {"top", "bottom"} and free_space[candidate] < height + 4.0:
                        continue
                    side = candidate
                    gap = max(4.0, min(gap, free_space[candidate] - (width if candidate in {"left", "right"} else height)))
                    if side == "left":
                        x, y = mx1 - gap - width, my1 + along * max(0.0, (my2 - my1) - height)
                    elif side == "right":
                        x, y = mx2 + gap, my1 + along * max(0.0, (my2 - my1) - height)
                    elif side == "top":
                        x, y = mx1 + along * max(0.0, (mx2 - mx1) - width), my1 - gap - height
                    else:
                        x, y = mx1 + along * max(0.0, (mx2 - mx1) - width), my2 + gap
                    x = max(6.0, min(canvas_w - width - 6.0, x))
                    y = max(54.0, min(canvas_h - height - 6.0, y))
                    if x + width <= mx1 or x >= mx2 or y + height <= my1 or y >= my2:
                        break

            effective_anchor = {"side": side, "gap": gap, "along": along}
            try:
                target = self.app_config.setdefault("preview_dimension_overlay_anchors", {})
                if isinstance(target, dict):
                    target[key] = dict(effective_anchor)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return x, y, effective_anchor

        def label_box(x, y, text, *, color=dim_color, anchor="center", angle=0, font=("Segoe UI", 8, "bold")):
            item = c.create_text(x, y, text=text, anchor=anchor, angle=angle, font=font, fill=color)
            try:
                bbox = c.bbox(item)
                if bbox:
                    bg = c.create_rectangle(bbox[0] - 2, bbox[1] - 2, bbox[2] + 2, bbox[3] + 2, fill="#ffffff", outline="#bfdbfe", width=1)
                    c.tag_lower(bg, item)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return item

        if show_body_dimensions:
            # Wymiary zbiorcze pokazujemy wyłącznie w panelu informacyjnym.
            # Powielone strzałki i etykiety nachodziły na nazwy sąsiednich
            # rzutów oraz opisy krawędzi przy małej skali podglądu.
            # Pomiary elementów i luzy PCB zachowują własne oznaczenia.
            fixed_data = getattr(self, "preview_fixed_dimension_panel_data", None)
            if not isinstance(fixed_data, dict):
                fixed_data = {}
                self.preview_fixed_dimension_panel_data = fixed_data
            fixed_data["body"] = {
                "title": "WYMIAROWANIE BODY",
                "lines": [
                    f"zewn.: {cw:g} x {cl:g} mm",
                    f"wewn.: {inner_w:g} x {inner_l:g} mm",
                    f"ścianki F/B/L/P: {wall_front:g}/{wall_back:g}/{wall_left:g}/{wall_right:g} mm",
                ],
            }

        if not show_pcb_dimensions or not bool(params.get("pcb_board_enabled", False)):
            return
        try:
            pcb_x = float(params.get("pcb_board_x", 0))
            pcb_y = float(params.get("pcb_board_y", 0))
            pcb_w = float(params.get("pcb_board_w", 50))
            pcb_l = float(params.get("pcb_board_l", 80))
        except Exception:
            return

        inner_left = inner_x - inner_w / 2
        inner_right = inner_x + inner_w / 2
        inner_front = inner_y - inner_l / 2
        inner_back = inner_y + inner_l / 2
        clear_left = pcb_x - pcb_w / 2 - inner_left
        clear_right = inner_right - (pcb_x + pcb_w / 2)
        clear_front = pcb_y - pcb_l / 2 - inner_front
        clear_back = inner_back - (pcb_y + pcb_l / 2)
        clearances = [
            ("L", clear_left, (inner_left, pcb_y), (pcb_x - pcb_w / 2, pcb_y)),
            ("P", clear_right, (pcb_x + pcb_w / 2, pcb_y), (inner_right, pcb_y)),
            ("F", clear_front, (pcb_x, inner_front), (pcb_x, pcb_y - pcb_l / 2)),
            ("B", clear_back, (pcb_x, pcb_y + pcb_l / 2), (pcb_x, inner_back)),
        ]
        for mark, value, a, b in clearances:
            color = warn_color if value < 1.0 else ok_color
            c.create_line(sx(a[0]), sy(a[1]), sx(b[0]), sy(b[1]), arrow="both", fill=color, width=2, dash=(3, 2))
            label_box((sx(a[0]) + sx(b[0])) / 2, (sy(a[1]) + sy(b[1])) / 2 - 9, f"{mark} {value:.1f}", color=color, font=("Segoe UI", 7, "bold"))

        # FIX278W1693: luzy PCB trafiają do stałego panelu po prawej.
        fixed_data = getattr(self, "preview_fixed_dimension_panel_data", None)
        if not isinstance(fixed_data, dict):
            fixed_data = {}
            self.preview_fixed_dimension_panel_data = fixed_data
        pcb_lines = [
            f"PCB: {pcb_w:g} x {pcb_l:g} mm  X={pcb_x:g} Y={pcb_y:g}",
            f"L/P: {clear_left:.1f} / {clear_right:.1f} mm",
            f"FRONT/BACK: {clear_front:.1f} / {clear_back:.1f} mm",
        ]
        from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
        clearance_warning = _domain_symbol("caselab_core.pcb_clearance", "clearance_warning")
        warning = clearance_warning((clear_left, clear_right, clear_front, clear_back))
        if warning:
            pcb_lines.append(warning)
        pcb_lines.append("Kontrola XY ścian, bez kieszeni i osi Z")
        fixed_data["pcb"] = {
            "title": "LUZY PCB DO WNĘTRZA",
            "lines": pcb_lines,
            "warning": min(clear_left, clear_right, clear_front, clear_back) < 1.0,
        }


    draw_dimension_mode_overlay()

    # Linie wymiarowe.
    # Wymiar X.
    y_dim = -cl / 2 - 6
    if not (hasattr(self, "preview_dimension_mode_enabled_var") and bool(self.preview_dimension_mode_enabled_var.get())):
        c.create_line(sx(-cw / 2), sy(y_dim), sx(cw / 2), sy(y_dim), arrow="both")
        c.create_text(sx(0), sy(y_dim) + 9, text=f"{cw:g} mm", font=("Segoe UI", 9))

    # Wymiar Y.
    x_dim = cw / 2 + 10
    if not (hasattr(self, "preview_dimension_mode_enabled_var") and bool(self.preview_dimension_mode_enabled_var.get())):
        c.create_line(sx(x_dim), sy(-cl / 2), sx(x_dim), sy(cl / 2), arrow="both")
        c.create_text(sx(x_dim) + 25, sy(0), text=f"{cl:g} mm", angle=270, font=("Segoe UI", 9))


    return {
        "preview_holes": locals().get("preview_holes", []),
        "inner_w": locals().get("inner_w", 0.0),
        "inner_l": locals().get("inner_l", 0.0),
        "inner_x": locals().get("inner_x", 0.0),
        "inner_y": locals().get("inner_y", 0.0),
        "selected_hole_index": locals().get("selected_hole_index"),
        "selected_hole_group_id": locals().get("selected_hole_group_id"),
    }
