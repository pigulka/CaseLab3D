"""Renderer opcjonalnego HUD pozycji zaznaczenia w podglądzie CaseLab 3D.

Moduł nie oblicza geometrii modelu. Odpowiada wyłącznie za końcową
nakładkę informacyjną i jej przeciągalny hitbox.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D


def draw_preview_position_hud(app, canvas_w, canvas_h):
    """Rysuje HUD współrzędnych poza modelem, przy lewej stronie canvasu."""
    try:
        app.preview_position_hud_hitbox = None
        if not bool(app.preview_position_hud_enabled_var.get()):
            return
        canvas = app.preview_canvas
        selected_text = app.build_preview_position_hud_text()

        # FIX278W1742A: stan siatki i Snap jest stale widoczny na pasku Status
        # (przełączniki + wartości kroku). Nie rysujemy już osobnego pływającego
        # okna z zielonym paskiem i tekstem "Grid ON / Snap ON". HUD pojawia się
        # tylko po świadomym włączeniu opcji "Pozycja" i wyłącznie wtedy, gdy
        # istnieje zaznaczony element wymagający opisu współrzędnych.
        if not selected_text:
            return
        hud_text = selected_text

        pad_x = 8
        pad_y = 6
        try:
            offset = getattr(app, "preview_position_hud_offset", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            dx_off = float(offset.get("dx", 0.0) or 0.0)
            dy_off = float(offset.get("dy", 0.0) or 0.0)
        except Exception:
            dx_off = 0.0
            dy_off = 0.0

        x = 12 + dx_off
        y = 54 + dy_off
        try:
            temp = canvas.create_text(
                x + pad_x, y + pad_y, text=hud_text, anchor="nw",
                font=("Segoe UI", 8), justify="left"
            )
            bbox = canvas.bbox(temp)
            canvas.delete(temp)
            if bbox:
                x0, y0, x1, y1 = bbox
                correction_x = 0.0
                correction_y = 0.0
                if x0 - 6 < 2:
                    correction_x = 2 - (x0 - 6)
                elif x1 + 6 > canvas_w - 2:
                    correction_x = (canvas_w - 2) - (x1 + 6)
                if y0 - 4 < 2:
                    correction_y = 2 - (y0 - 4)
                elif y1 + 4 > canvas_h - 2:
                    correction_y = (canvas_h - 2) - (y1 + 4)
                if correction_x or correction_y:
                    x += correction_x
                    y += correction_y
                    try:
                        app.preview_position_hud_offset = {
                            "dx": dx_off + correction_x,
                            "dy": dy_off + correction_y,
                        }
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    temp = canvas.create_text(
                        x + pad_x, y + pad_y, text=hud_text, anchor="nw",
                        font=("Segoe UI", 8), justify="left"
                    )
                    bbox = canvas.bbox(temp)
                    canvas.delete(temp)
                    x0, y0, x1, y1 = bbox

                box = (float(x0 - 6), float(y0 - 4), float(x1 + 6), float(y1 + 4))
                canvas.create_rectangle(*box, outline="#d7d7d7", fill="#ffffff")
                canvas.create_line(
                    box[0] + 3, box[1] + 3, box[0] + 3, box[3] - 3,
                    fill="#008000", width=2
                )
                canvas.create_text(
                    x + pad_x, y + pad_y, text=hud_text, anchor="nw",
                    font=("Segoe UI", 8), justify="left", fill="#333333"
                )
                app.preview_position_hud_hitbox = {"bbox": box}
        except Exception:
            canvas.create_text(
                12, 54, text=hud_text, anchor="nw",
                font=("Segoe UI", 8), justify="left", fill="#333333"
            )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
