"""Jawny kontekst układu automatycznego podglądu CaseLab 3D.

Moduł nie rysuje modelu. Wylicza wyłącznie rozmiary pól, skalę,
transformacje model↔canvas i pozycję widoku LID względem BODY.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping, Any


@dataclass(frozen=True)
class AutoPreviewLayout:
    canvas_w: float
    canvas_h: float
    drawing_left: float
    drawing_right: float
    drawing_top: float
    drawing_bottom: float
    top_view_top: float
    top_view_bottom: float
    body_view_left: float
    body_view_right: float
    top_view_left: float
    top_view_right: float
    center_left: float
    center_right: float
    scale: float
    cx: float
    cy: float
    sx: Callable[[float], float]
    sy: Callable[[float], float]
    rect_from_center: Callable[[float, float, float, float], tuple[float, float, float, float]]
    body_bbox: tuple[float, float, float, float]
    tight_body_left: float
    tight_body_right: float
    tight_body_top: float
    tight_body_bottom: float
    preview_view_offsets: Mapping[str, Any]
    apply_preview_view_offset: Callable[[str, float, float, float, float], tuple[float, float, float, float]]
    lid_view_left: float
    lid_view_right: float
    lid_view_top: float
    lid_view_bottom: float
    lid_preview_pad: float
    lid_preview_label_h: float


def build_auto_preview_layout(app, canvas, case_w: float, case_l: float, case_h: float) -> AutoPreviewLayout:
    """Zbuduj niezmienny układ głównego automatycznego podglądu."""
    from caselab_ui.preview.transform_projection_helpers import (
        apply_preview_view_offset as _apply_preview_view_offset,
        rect_from_center as _rect_from_center,
    )

    canvas_w = max(canvas.winfo_width(), 560)
    canvas_h = max(canvas.winfo_height(), 560)
    header_h = 90
    legend_h = 12
    margin_x = 58
    margin_top = 18
    margin_bottom = 18

    drawing_left = margin_x
    drawing_right = canvas_w - margin_x
    drawing_top = header_h + margin_top
    drawing_bottom = canvas_h - legend_h - margin_bottom
    drawing_w = max(drawing_right - drawing_left, 50)
    drawing_h = max(drawing_bottom - drawing_top, 50)

    side_gap = 8
    top_band_h = max(drawing_h * 0.18, 54)
    bottom_band_h = max(drawing_h * 0.18, 54)
    left_band_w = max(drawing_w * 0.16, 72)
    right_band_w = max(drawing_w * 0.15, 70)
    lid_band_w = max(drawing_w * 0.22, 105)

    top_view_top = drawing_top + top_band_h + side_gap
    top_view_bottom = drawing_bottom - bottom_band_h - side_gap
    body_view_left = drawing_left + left_band_w + side_gap
    lid_view_right_initial = drawing_right
    lid_view_left_initial = lid_view_right_initial - lid_band_w
    right_view_right = lid_view_left_initial - side_gap
    right_view_left = right_view_right - right_band_w
    body_view_right = right_view_left - side_gap

    if body_view_right - body_view_left < 90:
        body_view_right = body_view_left + 90

    top_view_left = body_view_left
    top_view_right = body_view_right
    center_left = top_view_left
    center_right = top_view_right
    top_view_w = max(top_view_right - top_view_left, 50)
    top_view_h = max(top_view_bottom - top_view_top, 50)

    body_scale_limit = min(top_view_w / max(case_w, 1e-9), top_view_h / max(case_l, 1e-9))
    scale = body_scale_limit * 0.66 * app.get_main_preview_zoom_factor()
    if scale <= 0:
        scale = 1.0
    try:
        app.preview_ruler_scale = float(scale)
    except Exception:
        app.preview_ruler_scale = 1.0

    pan_x, pan_y = app.get_main_preview_pan()
    cx = (top_view_left + top_view_right) / 2 + pan_x
    cy = (top_view_top + top_view_bottom) / 2 + pan_y
    try:
        app.preview_ruler_origin = (float(cx), float(cy))
    except Exception:
        app.preview_ruler_origin = (0.0, 0.0)

    def sx(x_mm: float) -> float:
        return cx + x_mm * scale

    def sy(y_mm: float) -> float:
        return cy - y_mm * scale

    def rect_from_center(x: float, y: float, w: float, h: float):
        return _rect_from_center(x, y, w, h, sx=sx, sy=sy)

    body_bbox = rect_from_center(0, 0, case_w, case_l)
    body_px1, body_py1, body_px2, body_py2 = body_bbox
    tight_pad = 8
    tight_body_left = max(top_view_left, body_px1 - tight_pad)
    tight_body_right = min(top_view_right, body_px2 + tight_pad)
    tight_body_top = max(top_view_top, body_py1 - tight_pad)
    tight_body_bottom = min(top_view_bottom, body_py2 + tight_pad)

    preview_view_offsets = app.get_preview_view_offsets_config()

    def apply_preview_view_offset(name: str, x0: float, y0: float, x1: float, y1: float):
        return _apply_preview_view_offset(preview_view_offsets, name, x0, y0, x1, y1)

    lid_layout_gap_px = max(10.0 * scale, 12)
    lid_layout_pad_px = max(10, min(22, 8 + int(scale * 0.05)))
    lid_layout_header_px = 24
    lid_layout_right_wall_w = case_h * scale + 2 * lid_layout_pad_px
    lid_layout_field_w = case_w * scale + 2 * lid_layout_pad_px
    lid_layout_field_h = case_l * scale + lid_layout_header_px + 2 * lid_layout_pad_px

    body_real_right_for_lid = max(body_px1, body_px2)
    body_real_cy_for_lid = (min(body_py1, body_py2) + max(body_py1, body_py2)) / 2
    lid_view_left = body_real_right_for_lid + lid_layout_gap_px + lid_layout_right_wall_w + lid_layout_gap_px
    lid_view_right = lid_view_left + lid_layout_field_w
    lid_view_top = body_real_cy_for_lid - lid_layout_field_h / 2
    lid_view_bottom = body_real_cy_for_lid + lid_layout_field_h / 2
    lid_view_left, lid_view_top, lid_view_right, lid_view_bottom = apply_preview_view_offset(
        "lid", lid_view_left, lid_view_top, lid_view_right, lid_view_bottom
    )

    return AutoPreviewLayout(
        canvas_w=canvas_w,
        canvas_h=canvas_h,
        drawing_left=drawing_left,
        drawing_right=drawing_right,
        drawing_top=drawing_top,
        drawing_bottom=drawing_bottom,
        top_view_top=top_view_top,
        top_view_bottom=top_view_bottom,
        body_view_left=body_view_left,
        body_view_right=body_view_right,
        top_view_left=top_view_left,
        top_view_right=top_view_right,
        center_left=center_left,
        center_right=center_right,
        scale=scale,
        cx=cx,
        cy=cy,
        sx=sx,
        sy=sy,
        rect_from_center=rect_from_center,
        body_bbox=body_bbox,
        tight_body_left=tight_body_left,
        tight_body_right=tight_body_right,
        tight_body_top=tight_body_top,
        tight_body_bottom=tight_body_bottom,
        preview_view_offsets=preview_view_offsets,
        apply_preview_view_offset=apply_preview_view_offset,
        lid_view_left=lid_view_left,
        lid_view_right=lid_view_right,
        lid_view_top=lid_view_top,
        lid_view_bottom=lid_view_bottom,
        lid_preview_pad=lid_layout_pad_px,
        lid_preview_label_h=lid_layout_header_px,
    )
