"""Stałe, zwijane panele wymiarowania dla widoku AUTO."""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any, Mapping


def _toggle(app: Any, attr_name: str) -> None:
    try:
        var = getattr(app, attr_name)
        var.set(0 if bool(var.get()) else 1)
        try:
            app.save_app_config()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        app.request_preview_refresh("fixed_dimension_panel_toggle", immediate=True)
    except Exception as exc:
        try:
            app.log_exception("toggle_fixed_dimension_panel", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _draw_panel(
    app: Any,
    *,
    key: str,
    data: Mapping[str, Any],
    x0: float,
    bottom: float,
    width: float,
    collapsed_var: str,
    header_fill: str,
    border: str,
    title_color: str,
    body_fill: str,
) -> tuple[float, float, float, float]:
    canvas = app.preview_canvas
    tag = f"fixed_dimension_panel_{key}"
    toggle_tag = f"{tag}_toggle"
    canvas.delete(tag)

    title = str(data.get("title", key)).strip()
    lines = [str(v) for v in (data.get("lines", []) or [])]
    collapsed = bool(getattr(app, collapsed_var).get())
    header_h = 25.0
    from tkinter import font as tkfont
    text_font = tkfont.Font(root=canvas, family="Segoe UI", size=8)
    line_h = max(16.0, text_font.metrics("linespace") + 3)
    wrapped = []
    for line in lines:
        warning_line = line.startswith(("UWAGA", "KOLIZJA"))
        current = ""
        for word in line.split():
            candidate = (current + " " + word).strip()
            if current and text_font.measure(candidate) > max(40, width - 20):
                wrapped.append((current, warning_line))
                current = word
            else:
                current = candidate
        wrapped.append((current, warning_line))
    body_h = 0.0 if collapsed else max(10.0, len(wrapped) * line_h + 10.0)
    height = header_h + body_h
    y0 = bottom - height
    x1 = x0 + width
    y1 = bottom

    canvas.create_rectangle(x0, y0, x1, y1, fill=body_fill, outline=border, width=1, tags=tag)
    canvas.create_rectangle(
        x0, y0, x1, y0 + header_h, fill=header_fill, outline=border, width=1,
        tags=(tag, toggle_tag),
    )
    canvas.create_text(
        x0 + 8, y0 + header_h / 2, text=title, anchor="w",
        font=("Segoe UI", 8, "bold"), fill=title_color, tags=(tag, toggle_tag),
    )
    canvas.create_text(
        x1 - 10, y0 + header_h / 2, text=("+" if collapsed else "−"), anchor="e",
        font=("Segoe UI", 11, "bold"), fill=title_color, tags=(tag, toggle_tag),
    )
    canvas.tag_bind(toggle_tag, "<Button-1>", lambda _event, a=app, n=collapsed_var: _toggle(a, n))

    if not collapsed:
        y = y0 + header_h + 7
        warning = bool(data.get("warning", False))
        for line, warning_line in wrapped:
            color = "#b42318" if warning and warning_line else "#222222"
            canvas.create_text(
                x0 + 10, y, text=line, anchor="nw", font=("Segoe UI", 8),
                fill=color, tags=tag,
            )
            y += line_h

    canvas.tag_raise(tag)
    return (x0, y0, x1, y1)


def draw_fixed_dimension_panels(app: Any, params: Mapping[str, Any], canvas_w: int, canvas_h: int) -> None:
    """Rysuje stałe panele nad BODY po lewej i nad legendą po prawej."""
    try:
        canvas = app.preview_canvas
        canvas.delete("fixed_dimension_panel_body")
        canvas.delete("fixed_dimension_panel_pcb")
        app.preview_fixed_dimension_panel_bboxes = {}

        projection = str(getattr(getattr(app, "main_preview_projection", None), "get", lambda: "")()).strip().lower()
        if projection != "auto":
            return
        if not bool(getattr(app, "preview_dimension_mode_enabled_var").get()):
            return

        data = getattr(app, "preview_fixed_dimension_panel_data", {})
        if not isinstance(data, dict):
            return

        margin = 12.0
        gap = 8.0

        body_data = data.get("body")
        if body_data and bool(getattr(app, "preview_dimension_body_enabled_var").get()):
            body_bbox = getattr(app, "body_space_overlay_bbox", None)
            bottom = float(body_bbox[1]) - gap if body_bbox else float(canvas_h) - 18.0
            x0 = float(body_bbox[0]) if body_bbox else margin
            bbox = _draw_panel(
                app, key="body", data=body_data, x0=x0, bottom=bottom, width=235.0,
                collapsed_var="preview_body_dimensions_panel_collapsed_var",
                header_fill="#dbeafe", border="#60a5fa", title_color="#173f8a", body_fill="#f8fbff",
            )
            app.preview_fixed_dimension_panel_bboxes["body"] = bbox

        pcb_data = data.get("pcb")
        if pcb_data and bool(getattr(app, "preview_dimension_pcb_enabled_var").get()):
            legend_bbox = getattr(app, "preview_floating_legend_bbox", None)
            bottom = float(legend_bbox[1]) - gap if legend_bbox else float(canvas_h) - 18.0
            width = 235.0
            x0 = float(legend_bbox[2]) - width if legend_bbox else float(canvas_w) - margin - width
            bbox = _draw_panel(
                app, key="pcb", data=pcb_data, x0=x0, bottom=bottom, width=width,
                collapsed_var="preview_pcb_clearances_panel_collapsed_var",
                header_fill="#dcfce7", border="#22c55e", title_color="#166534", body_fill="#f7fff9",
            )
            app.preview_fixed_dimension_panel_bboxes["pcb"] = bbox
    except Exception as exc:
        try:
            app.log_exception("draw_fixed_dimension_panels", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
