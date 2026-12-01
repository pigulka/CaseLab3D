"""Renderowanie linijki i pomiarów A-B w podglądzie CaseLab 3D.

Moduł nie zmienia geometrii ani stanu projektu. Odczytuje istniejące
pomiary z obiektu aplikacji i tworzy wyłącznie elementy canvasu oraz hitboxy etykiet.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D


def draw_preview_ruler_overlay(app) -> None:
    """Rysuje trwałą warstwę wielu pomiarów oraz bieżący punkt A-B."""
    try:
        import math
        c = getattr(app, "preview_canvas", None)
        if c is None:
            return
        measurements = list(getattr(app, "preview_ruler_measurements", []) or [])
        current_points = list(getattr(app, "preview_ruler_points", []) or [])
        # FIX238F: lista obszarów etykiet pomiarów, aby można było przeciągać sam opis wartości.
        app.preview_ruler_label_hitboxes = []
        app.preview_guide_info_box_hitbox = None
        if not measurements and not current_points:
            return

        palette = ["#005bbb", "#198754", "#b45f06", "#7b2cbf", "#c1121f", "#0f766e"]
        shadow = "#ffffff"
        point_fill = "#eaf3ff"
        text_bg = "#ffffff"

        def draw_point_marker(x, y, label, color):
            c.create_oval(x - 5, y - 5, x + 5, y + 5, outline=shadow, fill=point_fill, width=3)
            c.create_oval(x - 5, y - 5, x + 5, y + 5, outline=color, fill=point_fill, width=1)
            c.create_line(x - 7, y, x + 7, y, fill=color, width=1)
            c.create_line(x, y - 7, x, y + 7, fill=color, width=1)
            c.create_text(x + 9, y - 9, text=label, anchor="sw", fill=color, font=("Segoe UI", 8, "bold"))

        def draw_end_tick(x, y, dx, dy, color):
            length = math.sqrt(dx * dx + dy * dy)
            if length <= 0.001:
                return
            nx = -dy / length
            ny = dx / length
            tick = 9
            c.create_line(x - nx * tick, y - ny * tick, x + nx * tick, y + ny * tick, fill=shadow, width=4)
            c.create_line(x - nx * tick, y - ny * tick, x + nx * tick, y + ny * tick, fill=color, width=2)

        def draw_measurement(points, mode, index=None, is_current=False, label_offset=None):
            pts = list(points or [])[:2]
            if not pts:
                return
            color = palette[((index or 1) - 1) % len(palette)] if not is_current else "#005bbb"
            canvas_points = [app.preview_ruler_model_to_canvas(p) for p in pts]
            for idx, (x, y) in enumerate(canvas_points):
                if is_current and len(canvas_points) == 1:
                    label = "A"
                else:
                    suffix = "A" if idx == 0 else "B"
                    label = f"{index}{suffix}" if index is not None else suffix
                draw_point_marker(float(x), float(y), label, color)

            if len(pts) < 2 or len(canvas_points) < 2:
                return
            (x1, y1), (x2, y2) = canvas_points[:2]
            x1 = float(x1); y1 = float(y1); x2 = float(x2); y2 = float(y2)
            dx = x2 - x1
            dy = y2 - y1
            c.create_line(x1, y1, x2, y2, fill=shadow, width=5)
            c.create_line(x1, y1, x2, y2, fill=color, width=2)
            draw_end_tick(x1, y1, dx, dy, color)
            draw_end_tick(x2, y2, dx, dy, color)

            mx = (x1 + x2) / 2
            my = (y1 + y2) / 2
            # FIX238F: opis wartości można przesunąć niezależnie od odcinka pomiarowego.
            if isinstance(label_offset, dict):
                try:
                    mx += float(label_offset.get("dx", 0.0) or 0.0)
                    my += float(label_offset.get("dy", 0.0) or 0.0)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            prefix = "Liniał" if mode == "line" else "A-B"
            number = f" #{index}" if index is not None else ""
            text = f"{prefix}{number}: " + app.format_preview_ruler_measurement(pts[0], pts[1]).replace("Pomiar: ", "")
            box_w = max(150, len(text) * 6 + 14)
            box_h = 18
            box_x1 = mx - box_w / 2
            box_y1 = my - 26
            box_x2 = mx + box_w / 2
            box_y2 = my - 26 + box_h
            c.create_rectangle(box_x1, box_y1, box_x2, box_y2, outline=shadow, fill=text_bg, width=3)
            c.create_rectangle(box_x1, box_y1, box_x2, box_y2, outline=color, fill="", width=1)
            c.create_text(mx, my - 17, text=text, fill=color, font=("Segoe UI", 8, "bold"))
            if index is not None and not is_current:
                try:
                    app.preview_ruler_label_hitboxes.append({
                        "index": int(index) - 1,
                        "bbox": (float(box_x1), float(box_y1), float(box_x2), float(box_y2)),
                    })
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        for idx, item in enumerate(measurements, start=1):
            if isinstance(item, dict):
                draw_measurement(
                    item.get("points", []),
                    item.get("mode", "points"),
                    idx,
                    False,
                    item.get("label_offset", {"dx": 0.0, "dy": 0.0}),
                )
        if current_points:
            draw_measurement(current_points, getattr(app, "preview_ruler_mode", "points"), None, True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
