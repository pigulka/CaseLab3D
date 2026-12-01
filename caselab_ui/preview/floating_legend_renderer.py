"""Renderer pływającej, zwijanej legendy podglądu CaseLab 3D."""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any, Mapping


def draw_preview_floating_legend(
    app: Any,
    params: Mapping[str, Any],
    canvas_w: int,
    canvas_h: int,
) -> None:
    """Rysuje stałą legendę podglądu w prawym dolnym rogu Canvas."""
    try:
        canvas = app.preview_canvas
        app.preview_floating_legend_bbox = None
        if canvas is None:
            return
        if hasattr(app, "preview_legend_visible_var") and not bool(app.preview_legend_visible_var.get()):
            canvas.delete("floating_preview_legend")
            return
        # FIX278W1697: dodatkowy przełącznik legendy dotyczy wyłącznie układu AUTO.
        try:
            projection = str(app.main_preview_projection.get() or "auto").strip().lower()
        except Exception:
            projection = "auto"
        if projection == "auto" and hasattr(app, "preview_auto_legend_visible_var"):
            if not bool(app.preview_auto_legend_visible_var.get()):
                canvas.delete("floating_preview_legend")
                return
        if canvas_w < 900 or canvas_h < 520:
            canvas.delete("floating_preview_legend")
            return

        front_mount = str(params.get("front_panel_mount", "wpuszczany od przodu")).strip().lower()
        back_mount = str(params.get("back_panel_mount", "wpuszczany od przodu")).strip().lower()
        front_stop = bool(params.get("front_slide_bottom_stop", True))
        back_stop = bool(params.get("back_slide_bottom_stop", True))
        front_enabled = bool(params.get("front_panel_enabled", False))
        back_enabled = bool(params.get("back_panel_enabled", False))

        rows = [
            ("#d9f7df", "#17823b", "PCB / stos płytki"),
            ("#ffffff", "#173f8a", "BODY / obrys obudowy"),
            ("#f4eaff", "#7b2cbf", "Panel"),
            ("#eadcff", "#7b2cbf", "Szyny panelu"),
            ("#dbeafe", "#2563eb", "Belka prowadnic"),
            ("#ffedd5", "#c2410c", "STOP / ogranicznik"),
            ("#ffe0e0", "#b42318", "Otwór / wycięcie"),
            ("#ffffff", "#2f8f46", "LID / pokrywka"),
        ]

        status_rows = []
        if front_enabled and front_mount == "wsuwany od góry":
            status_rows.append(("FRONT STOP", "ON" if front_stop else "OFF"))
        if back_enabled and back_mount == "wsuwany od góry":
            status_rows.append(("BACK STOP", "ON" if back_stop else "OFF"))

        box_w = 205
        row_h = 18
        header_h = 25
        status_h = len(status_rows) * 17 + (7 if status_rows else 0)
        collapsed = bool(
            hasattr(app, "preview_legend_collapsed_var")
            and app.preview_legend_collapsed_var.get()
        )
        box_h = header_h if collapsed else header_h + len(rows) * row_h + status_h + 10
        x1 = canvas_w - 14
        y1 = canvas_h - 18
        x0 = x1 - box_w
        y0 = y1 - box_h

        tag = "floating_preview_legend"
        toggle_tag = "floating_preview_legend_toggle"
        canvas.delete(tag)
        app.preview_floating_legend_bbox = (float(x0), float(y0), float(x1), float(y1))
        canvas.create_rectangle(x0, y0, x1, y1, fill="#ffffff", outline="#7f9db9", width=1, tags=tag)
        canvas.create_rectangle(
            x0, y0, x1, y0 + header_h, fill="#eaf2ff", outline="#7f9db9",
            width=1, tags=(tag, toggle_tag),
        )
        canvas.create_text(
            x0 + 8, y0 + header_h / 2, text="LEGENDA PODGLĄDU", anchor="w",
            font=("Segoe UI", 8, "bold"), fill="#17365d", tags=(tag, toggle_tag),
        )
        canvas.create_text(
            x1 - 10, y0 + header_h / 2, text=("+" if collapsed else "−"), anchor="e",
            font=("Segoe UI", 11, "bold"), fill="#17365d", tags=(tag, toggle_tag),
        )
        canvas.tag_bind(toggle_tag, "<Button-1>", app.toggle_preview_floating_legend)

        if collapsed:
            canvas.tag_raise(tag)
            return

        y = y0 + header_h + 5
        for fill, outline, label in rows:
            canvas.create_rectangle(
                x0 + 9, y + 3, x0 + 25, y + 14,
                fill=fill, outline=outline, width=2, tags=tag,
            )
            canvas.create_text(
                x0 + 32, y + 9, text=label, anchor="w",
                font=("Segoe UI", 8), fill="#222222", tags=tag,
            )
            y += row_h

        if status_rows:
            canvas.create_line(x0 + 8, y + 1, x1 - 8, y + 1, fill="#ccd6e0", tags=tag)
            y += 7
            for label, state in status_rows:
                state_color = "#17823b" if state == "ON" else "#9a3412"
                canvas.create_text(
                    x0 + 10, y + 7, text=f"{label}:", anchor="w",
                    font=("Segoe UI", 8, "bold"), fill="#333333", tags=tag,
                )
                canvas.create_text(
                    x1 - 10, y + 7, text=state, anchor="e",
                    font=("Segoe UI", 8, "bold"), fill=state_color, tags=tag,
                )
                y += 17

        canvas.tag_raise(tag)
    except Exception as exc:
        try:
            app.log_exception("draw_preview_floating_legend", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
