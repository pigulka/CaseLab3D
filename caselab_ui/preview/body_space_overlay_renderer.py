"""Renderer pływającej nakładki BODY / miejsce na elektronikę.

Warstwa UI; nie modyfikuje geometrii ani parametrów projektu.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D


def draw_body_space_overlay(app, params, canvas_w, canvas_h):
    """Rysuje ruchomą i zwijaną nakładkę informacji BODY."""
    self = app
    try:
        c = self.preview_canvas
        self.body_space_overlay_hitbox = None
        self.body_space_overlay_toggle_hitbox = None
        self.body_space_overlay_bbox = None
        try:
            if not bool(self.body_space_overlay_visible_var.get()):
                return
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        lines = self.build_body_space_overlay_lines(params)
        if not lines:
            return

        try:
            collapsed = bool(self.body_space_overlay_collapsed_var.get())
        except Exception:
            collapsed = False

        title = lines[0] if lines else "BODY"
        body_text = "\n".join(lines[1:])
        font_title = ("Segoe UI", 8, "bold")
        font_body = ("Segoe UI", 8)
        header_h = 25.0

        # Mierzymy zawsze pełną treść. Dolna krawędź jest dzięki temu
        # wspólną kotwicą dla stanu rozwiniętego i zwiniętego.
        title_tmp = c.create_text(0, 0, text=title, anchor="nw", font=font_title)
        title_bbox = c.bbox(title_tmp)
        c.delete(title_tmp)
        body_bbox = None
        if body_text:
            body_tmp = c.create_text(
                0, 0, text=body_text, anchor="nw",
                font=font_body, justify="left"
            )
            body_bbox = c.bbox(body_tmp)
            c.delete(body_tmp)

        title_w = float((title_bbox[2] - title_bbox[0]) if title_bbox else 0)
        body_w = float((body_bbox[2] - body_bbox[0]) if body_bbox else 0)
        body_h = float((body_bbox[3] - body_bbox[1]) if body_bbox else 0)
        box_w = max(235.0, title_w + 50.0, body_w + 20.0)
        expanded_h = header_h + (body_h + 13.0 if body_text else 0.0)

        # FIX278W21: domyślne położenie jest po lewej, w pionowej linii
        # z niebieskim przyciskiem SCAD. Dolna krawędź jest na tej samej
        # wysokości co dolna krawędź legendy po prawej stronie.
        scad_pos = getattr(self, "preview_quick_scad_button_pos", None)
        if not isinstance(scad_pos, dict):
            try:
                scad_pos = (
                    (getattr(self, "app_config", {}) or {})
                    .get("preview_quick_scad_button_pos", {})
                ) or {}
            except Exception:
                scad_pos = {}
        try:
            base_x = float(scad_pos.get("x", 12.0))
        except Exception:
            base_x = 12.0
        base_bottom = float(canvas_h) - 18.0
        off = getattr(
            self, "body_space_overlay_offset", {"dx": 0.0, "dy": 0.0}
        ) or {"dx": 0.0, "dy": 0.0}
        try:
            expanded_x0 = base_x + float(off.get("dx", 0.0) or 0.0)
            expanded_y1 = base_bottom + float(off.get("dy", 0.0) or 0.0)
            expanded_y0 = expanded_y1 - expanded_h
        except Exception:
            expanded_x0 = base_x
            expanded_y1 = base_bottom
            expanded_y0 = expanded_y1 - expanded_h
        if collapsed:
            # Zwinięty nagłówek opada do dolnej krawędzi pełnej ramki.
            box = [
                expanded_x0, expanded_y1 - header_h,
                expanded_x0 + box_w, expanded_y1,
            ]
        else:
            # Rozwinięta treść rośnie w górę od tej samej dolnej krawędzi.
            box = [
                expanded_x0, expanded_y0,
                expanded_x0 + box_w, expanded_y1,
            ]

        # FIX278W28: cała ramka BODY pozostaje w obrębie podglądu.
        # Po zmniejszeniu okna lub zmianie układu nie może zostać poza canvasem
        # ani pozostawić jedynie małego, trudnego do złapania fragmentu.
        corr_x = 0.0
        corr_y = 0.0
        margin = 2.0
        box_w_now = float(box[2] - box[0])
        box_h_now = float(box[3] - box[1])
        if box_w_now <= float(canvas_w) - 2.0 * margin:
            if box[0] < margin:
                corr_x = margin - box[0]
            elif box[2] > float(canvas_w) - margin:
                corr_x = (float(canvas_w) - margin) - box[2]
        else:
            corr_x = margin - box[0]
        if box_h_now <= float(canvas_h) - 2.0 * margin:
            if box[1] < margin:
                corr_y = margin - box[1]
            elif box[3] > float(canvas_h) - margin:
                corr_y = (float(canvas_h) - margin) - box[3]
        else:
            corr_y = margin - box[1]
        if corr_x or corr_y:
            try:
                self.body_space_overlay_offset = {
                    "dx": float(off.get("dx", 0.0) or 0.0) + corr_x,
                    "dy": float(off.get("dy", 0.0) or 0.0) + corr_y,
                }
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            box = [
                box[0] + corr_x, box[1] + corr_y,
                box[2] + corr_x, box[3] + corr_y,
            ]

        # Kolory, obramowanie i nagłówek są identyczne jak w legendzie.
        outline = "#7f9db9"
        c.create_rectangle(*box, outline=outline, fill="#ffffff", width=1)
        c.create_rectangle(
            box[0], box[1], box[2], box[1] + header_h,
            outline=outline, fill="#eaf2ff", width=1
        )
        c.create_text(
            box[0] + 8, box[1] + header_h / 2,
            text=title, anchor="w", font=font_title, fill="#17365d"
        )
        c.create_text(
            box[2] - 10, box[1] + header_h / 2,
            text=("+" if collapsed else "−"), anchor="e",
            font=("Segoe UI", 11, "bold"), fill="#17365d"
        )

        if not collapsed and body_text:
            c.create_text(
                box[0] + 10, box[1] + header_h + 6,
                text=body_text, anchor="nw", font=font_body,
                justify="left", fill="#222222"
            )

        self.body_space_overlay_bbox = tuple(box)
        self.body_space_overlay_hitbox = {"bbox": tuple(box)}
        # Brak widocznego prostokąta: klikany jest obszar wokół znaku +/-.
        self.body_space_overlay_toggle_hitbox = {
            "bbox": (
                float(box[2] - 34), float(box[1]),
                float(box[2]), float(box[1] + header_h),
            )
        }
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
