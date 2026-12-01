# -*- coding: utf-8 -*-
"""FIX278W1480 — narzędzia pomiarowe i nakładki podglądu.

Implementacje otrzymują bezpośrednio instancję CaseLabApp, dzięki czemu
zachowują istniejący stan Canvas, zmienne Tkinter i kolejność rysowania.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import importlib
import math
import os
import re
import time
import traceback
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_geometry.scad_context import round_post_circle_safe_diameter

def _impl_set_preview_ruler_button_visual(self, active=None):
    """FIX236C: wyróżnia przyciski narzędzi pomiarowych Liniał / A-B."""
    try:
        mode = getattr(self, "preview_ruler_mode", "off") or "off"
        buttons = getattr(self, "preview_selected_toolbar_buttons", {}) or {}

        def _set_btn(btn, is_active):
            if btn is None:
                return
            if is_active:
                btn.configure(bg="#ffd966", activebackground="#ffcc33", fg="#000000", relief="sunken")
            else:
                btn.configure(
                    bg=getattr(self, "preview_ruler_button_default_bg", "SystemButtonFace"),
                    activebackground=getattr(self, "preview_ruler_button_default_active_bg", "SystemButtonFace"),
                    fg="#000000",
                    relief="raised",
                )

        _set_btn(buttons.get("ruler_line"), mode == "line")
        _set_btn(buttons.get("ruler_ab"), mode == "points")
        # FIX238F: przycisk ML jest aktywny, gdy zostawiamy wiele pomiarów.
        _set_btn(buttons.get("ruler_multi"), bool(getattr(self, "preview_ruler_multi_var", tk.IntVar(value=0)).get()))
        # Zgodność z ewentualną starszą paczką/układem.
        if "ruler" in buttons:
            _set_btn(buttons.get("ruler"), bool(self.preview_ruler_active_var.get()))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_set_preview_ruler_mode(self, mode):
    """FIX236C: ustawia tryb pomiaru: off / line / points."""
    try:
        mode = mode if mode in ("off", "line", "points") else "off"
        self.preview_ruler_mode = mode
        self.preview_ruler_active_var.set(0 if mode == "off" else 1)
        self.preview_ruler_points = []
        self.preview_ruler_last_mode = "line" if mode == "line" else "points"
        if mode == "line":
            self.preview_ruler_status_var.set("Liniał: kliknij istniejącą linię. ESC kończy pomiar.")
            self.write_log("Liniał: włączony — kliknij istniejącą linię. ESC wyłącza pomiar.")
        elif mode == "points":
            self.preview_ruler_status_var.set("A-B: kliknij punkt A i punkt B. ESC kończy pomiar.")
            self.write_log("A-B: włączony — kliknij dwa punkty. ESC wyłącza pomiar.")
        else:
            self.preview_ruler_status_var.set("Pomiar: wyłączony")
            self.write_log("Pomiar: wyłączony.")
        self.set_preview_ruler_button_visual()
        self.draw_preview()
    except Exception as e:
        try:
            self.write_log(f"Pomiar: błąd przełączania: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_ruler_line(self):
    """FIX236C: narzędzie Liniał — pomiar istniejącego odcinka/linii."""
    try:
        if getattr(self, "preview_ruler_mode", "off") == "line":
            self.set_preview_ruler_mode("off")
        else:
            self.set_preview_ruler_mode("line")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_ruler_ab(self):
    """FIX236C: narzędzie A-B — klasyczny pomiar dwóch punktów."""
    try:
        if getattr(self, "preview_ruler_mode", "off") == "points":
            self.set_preview_ruler_mode("off")
        else:
            self.set_preview_ruler_mode("points")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_ruler_multi(self):
    """FIX238F: przełącznik ML — pojedynczy pomiar albo wiele pomiarów na ekranie."""
    try:
        var = getattr(self, "preview_ruler_multi_var", None)
        if var is None:
            self.preview_ruler_multi_var = tk.IntVar(value=0)
            var = self.preview_ruler_multi_var
        var.set(0 if bool(var.get()) else 1)
        if bool(var.get()):
            self.preview_ruler_status_var.set("ML: włączony — nowe pomiary zostają na ekranie.")
            self.write_log("Pomiar ML: włączony — wiele pomiarów zostaje na ekranie.")
        else:
            self.preview_ruler_status_var.set("ML: wyłączony — nowy pomiar zastępuje poprzedni.")
            self.write_log("Pomiar ML: wyłączony — pojedynczy pomiar.")
        self.set_preview_ruler_button_visual()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_ruler(self):
    """Zgodność wsteczna: dawny przycisk Linijka działa jak A-B."""
    self.toggle_preview_ruler_ab()

def _impl_exit_preview_ruler(self, event=None):
    """ESC wyłącza aktywne narzędzie pomiarowe i czyści bieżący pomiar."""
    try:
        if not bool(self.preview_ruler_active_var.get()):
            return None
        self.preview_ruler_mode = "off"
        self.preview_ruler_active_var.set(0)
        self.preview_ruler_points = []
        self.preview_ruler_status_var.set("Pomiar: wyłączony — zapisane pomiary zostają na podglądzie.")
        self.set_preview_ruler_button_visual()
        self.write_log("Pomiar: wyłączony klawiszem ESC — zapisane pomiary zostają.")
        self.draw_preview()
        return "break"
    except Exception:
        return "break"

def _impl_clear_preview_ruler(self):
    """Czyści pomiary Liniał/A-B bez wyłączania aktywnego narzędzia."""
    try:
        self.preview_ruler_points = []
        self.preview_ruler_measurements = []
        mode = getattr(self, "preview_ruler_mode", "off")
        if mode == "line":
            self.preview_ruler_status_var.set("Liniał: wyczyszczono pomiary. Kliknij istniejącą linię.")
        elif mode == "points":
            self.preview_ruler_status_var.set("A-B: wyczyszczono pomiary. Kliknij punkt A i punkt B.")
        else:
            self.preview_ruler_status_var.set("Pomiar: wyczyszczono Liniał / A-B.")
        try:
            self.write_log("Pomiar: wyczyszczono Liniał / A-B z menu kontekstowego.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__distance_point_to_segment_px(self, px, py, x1, y1, x2, y2):
    """FIX236C: odległość punktu od odcinka w pikselach canvasu."""
    try:
        import math
        vx = float(x2) - float(x1)
        vy = float(y2) - float(y1)
        wx = float(px) - float(x1)
        wy = float(py) - float(y1)
        seg2 = vx * vx + vy * vy
        if seg2 <= 0.0001:
            return math.sqrt(wx * wx + wy * wy), (float(x1), float(y1)), (float(x2), float(y2))
        t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg2))
        projx = float(x1) + t * vx
        projy = float(y1) + t * vy
        dx = float(px) - projx
        dy = float(py) - projy
        return math.sqrt(dx * dx + dy * dy), (float(x1), float(y1)), (float(x2), float(y2))
    except Exception:
        return 999999.0, (0.0, 0.0), (0.0, 0.0)

def _impl_find_preview_line_segment_near(self, x, y, tolerance=8):
    """Szuka najbliższego mierzalnego odcinka albo osi kształtu na canvasie."""
    try:
        import math
        c = getattr(self, "preview_canvas", None)
        if c is None:
            return None
        x = float(x); y = float(y)
        best = None
        best_dist = float(tolerance)
        items = list(c.find_overlapping(x - tolerance, y - tolerance, x + tolerance, y + tolerance))
        if not items:
            items = list(c.find_all())
        ignored_colors = {"#005bbb", "#ffffff", "#eaf3ff", "#eeeeee", "#dddddd", "#cccccc", ""}

        def item_segments(item):
            kind = c.type(item)
            coords = [float(v) for v in c.coords(item)]
            if kind == "line" and len(coords) >= 4:
                return [(coords[i], coords[i+1], coords[i+2], coords[i+3]) for i in range(0, len(coords) - 3, 2)]
            if kind == "rectangle" and len(coords) >= 4:
                x1, y1, x2, y2 = coords[:4]
                left, right = sorted([x1, x2])
                top, bottom = sorted([y1, y2])
                return [
                    (left, top, right, top),
                    (right, top, right, bottom),
                    (right, bottom, left, bottom),
                    (left, bottom, left, top),
                ]
            if kind == "polygon" and len(coords) >= 6:
                pts = [(coords[i], coords[i+1]) for i in range(0, len(coords) - 1, 2)]
                return [(pts[i][0], pts[i][1], pts[(i + 1) % len(pts)][0], pts[(i + 1) % len(pts)][1]) for i in range(len(pts))]
            return []

        def oval_axis_measure(item):
            coords = [float(v) for v in c.coords(item)]
            if len(coords) < 4:
                return None
            x1, y1, x2, y2 = coords[:4]
            left, right = sorted([x1, x2])
            top, bottom = sorted([y1, y2])
            cx = (left + right) / 2.0
            cy = (top + bottom) / 2.0
            rx = max((right - left) / 2.0, 0.0001)
            ry = max((bottom - top) / 2.0, 0.0001)
            nx = (x - cx) / rx
            ny = (y - cy) / ry
            edge_dist = abs(math.sqrt(nx * nx + ny * ny) - 1.0) * max(rx, ry)
            if edge_dist > float(tolerance):
                return None
            if abs(nx) >= abs(ny):
                pts = [(left, cy), (right, cy)]
                shape = "circle" if abs(rx - ry) <= 1.0 else "oval-x"
            else:
                pts = [(cx, top), (cx, bottom)]
                shape = "circle" if abs(rx - ry) <= 1.0 else "oval-y"
            return {"points": pts, "distance": edge_dist, "item": item, "fill": "", "outline": "", "type": c.type(item), "shape_measure": shape}

        for item in items:
            try:
                kind = c.type(item)
                if kind not in {"line", "rectangle", "polygon", "oval", "arc"}:
                    continue
                fill = str(c.itemcget(item, "fill") or "").lower()
                outline = str(c.itemcget(item, "outline") or "").lower()
                color = outline or fill
                if color in ignored_colors and fill in ignored_colors:
                    continue
                try:
                    width = float(c.itemcget(item, "width") or 1)
                except Exception:
                    width = 1.0

                if kind in {"oval", "arc"}:
                    picked_oval = oval_axis_measure(item)
                    if picked_oval is not None:
                        score = max(0.0, float(picked_oval.get("distance", 0.0)) - max(0.0, width - 1.0) * 0.7)
                        if score <= best_dist:
                            picked_oval["fill"] = fill
                            picked_oval["outline"] = outline
                            best_dist = score
                            best = picked_oval
                    continue

                for x1, y1, x2, y2 in item_segments(item):
                    seg_len = math.hypot(x2 - x1, y2 - y1)
                    if seg_len < 4:
                        continue
                    dist, p1, p2 = self._distance_point_to_segment_px(x, y, x1, y1, x2, y2)
                    score = max(0.0, dist - max(0.0, width - 1.0) * 0.7)
                    if score <= best_dist:
                        best_dist = score
                        best = {"points": [p1, p2], "distance": dist, "item": item, "fill": fill, "outline": outline, "type": kind}
            except Exception:
                continue
        return best
    except Exception:
        return None

def _impl_preview_ruler_canvas_to_model(self, p):
    """Przelicza punkt z canvasa na współrzędne modelu w mm."""
    try:
        x, y = p
        scale = float(getattr(self, "preview_ruler_scale", 1.0) or 1.0)
        if scale <= 0:
            scale = 1.0
        origin = getattr(self, "preview_ruler_origin", (0.0, 0.0)) or (0.0, 0.0)
        cx, cy = origin
        return ((float(x) - float(cx)) / scale, (float(cy) - float(y)) / scale)
    except Exception:
        return (0.0, 0.0)

def _impl_preview_ruler_model_to_canvas(self, p):
    """Przelicza punkt modelu w mm na aktualne położenie na canvasie."""
    try:
        x_mm, y_mm = p
        scale = float(getattr(self, "preview_ruler_scale", 1.0) or 1.0)
        if scale <= 0:
            scale = 1.0
        origin = getattr(self, "preview_ruler_origin", (0.0, 0.0)) or (0.0, 0.0)
        cx, cy = origin
        return (float(cx) + float(x_mm) * scale, float(cy) - float(y_mm) * scale)
    except Exception:
        return (0.0, 0.0)

def _impl_snap_preview_ruler_point(self, x, y, tolerance=None):
    """Przyciąga punkt A-B do najbliższej krawędzi lub końca odcinka podglądu."""
    try:
        import math
        tol = float(tolerance if tolerance is not None else getattr(self, "preview_ruler_snap_tolerance", 10.0))
        picked = self.find_preview_line_segment_near(float(x), float(y), tolerance=tol)
        if picked is None:
            return (float(x), float(y))
        pts = picked.get("points") or []
        if len(pts) < 2:
            return (float(x), float(y))
        (x1, y1), (x2, y2) = pts[:2]
        vx = float(x2) - float(x1)
        vy = float(y2) - float(y1)
        seg2 = vx * vx + vy * vy
        if seg2 <= 0.000001:
            return (float(x1), float(y1))
        wx = float(x) - float(x1)
        wy = float(y) - float(y1)
        t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg2))
        proj = (float(x1) + t * vx, float(y1) + t * vy)
        # Jeśli klik jest blisko końca, łapiemy dokładny koniec odcinka.
        end_tol = max(5.0, tol * 0.75)
        d1 = math.hypot(float(x) - float(x1), float(y) - float(y1))
        d2 = math.hypot(float(x) - float(x2), float(y) - float(y2))
        if d1 <= end_tol:
            return (float(x1), float(y1))
        if d2 <= end_tol:
            return (float(x2), float(y2))
        return proj
    except Exception:
        return (float(x), float(y))

def _impl_handle_preview_ruler_click(self, event):
    """FIX236C: obsługuje dwa oddzielne tryby: Liniał albo A-B."""
    try:
        if not bool(self.preview_ruler_active_var.get()):
            return False
        mode = getattr(self, "preview_ruler_mode", "off") or "off"
        x = float(event.x)
        y = float(event.y)

        if mode == "line":
            picked = self.find_preview_line_segment_near(x, y, tolerance=10)
            if picked is not None:
                pts = picked.get("points") or []
                if len(pts) >= 2:
                    model_pts = [self.preview_ruler_canvas_to_model(pts[0]), self.preview_ruler_canvas_to_model(pts[1])]
                    count = self.add_preview_ruler_measurement("line", model_pts)
                    self.preview_ruler_points = []
                    self.preview_ruler_last_mode = "line"
                    text = self.format_preview_ruler_measurement(model_pts[0], model_pts[1]).replace("Pomiar:", "Liniał:", 1)
                    if count:
                        text = f"{text}  (pomiar #{count})"
                    self.preview_ruler_status_var.set(text)
                    self.write_log(text)
                    self.draw_preview()
                    return True
            self.preview_ruler_status_var.set("Liniał: nie trafiono w linię — kliknij bliżej krawędzi. ESC kończy pomiar.")
            try:
                self.write_log("Liniał: nie trafiono w linię.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True

        if mode == "points":
            points = list(getattr(self, "preview_ruler_points", []) or [])
            if len(points) >= 2:
                points = []
            snapped = self.snap_preview_ruler_point(x, y)
            points.append(self.preview_ruler_canvas_to_model(snapped))
            self.preview_ruler_points = points
            self.preview_ruler_last_mode = "points"
            if len(points) == 1:
                self.preview_ruler_status_var.set("A-B: punkt A — kliknij punkt B. ESC kończy pomiar.")
            else:
                count = self.add_preview_ruler_measurement("points", points)
                self.preview_ruler_points = []
                text = self.format_preview_ruler_measurement(points[0], points[1]).replace("Pomiar:", "A-B:", 1)
                if count:
                    text = f"{text}  (pomiar #{count})"
                self.preview_ruler_status_var.set(text)
                self.write_log(text)
            self.draw_preview()
            return True

        return False
    except Exception as e:
        try:
            self.write_log(f"Pomiar: błąd kliknięcia: {e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

def _impl_format_preview_ruler_measurement(self, p1, p2):
    """Zwraca opis pomiaru dwóch punktów zapisanych w mm modelu."""
    try:
        import math
        x1, y1 = p1
        x2, y2 = p2
        dx_mm = float(x2) - float(x1)
        dy_mm = float(y2) - float(y1)
        dist_mm = math.sqrt(dx_mm * dx_mm + dy_mm * dy_mm)
        return f"Pomiar: L={dist_mm:.2f} mm  ΔX={dx_mm:.2f}  ΔY={dy_mm:.2f}"
    except Exception:
        return "Pomiar: błąd obliczenia"

def _impl_clear_preview_ruler_measurement(self, number):
    """Czyści pojedynczy zapisany pomiar Liniał/A-B, numerowany od 1."""
    try:
        idx = int(number) - 1
        measurements = list(getattr(self, "preview_ruler_measurements", []) or [])
        if idx < 0 or idx >= len(measurements):
            self.preview_ruler_status_var.set("Pomiar: nie ma takiego numeru do wyczyszczenia.")
            return
        removed = measurements.pop(idx)
        self.preview_ruler_measurements = measurements
        self.preview_ruler_points = []
        mode = "Liniał" if isinstance(removed, dict) and removed.get("mode") == "line" else "A-B"
        self.preview_ruler_status_var.set(f"Pomiar: wyczyszczono {mode} #{number}.")
        try:
            self.write_log(f"Pomiar: wyczyszczono pojedynczy pomiar {mode} #{number}.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_add_preview_ruler_clear_menu_items(self, menu):
    """Dodaje do menu czyszczenie wszystkich albo pojedynczych pomiarów."""
    try:
        measurements = list(getattr(self, "preview_ruler_measurements", []) or [])
        current_points = list(getattr(self, "preview_ruler_points", []) or [])
        has_any = bool(measurements or current_points)
        menu.add_command(label="Wyczyść Liniał / A-B", command=self.clear_preview_ruler, state=("normal" if has_any else "disabled"))
        if measurements:
            submenu = tk.Menu(menu, tearoff=0)
            for i, item in enumerate(measurements, start=1):
                mode = "Liniał" if isinstance(item, dict) and item.get("mode") == "line" else "A-B"
                submenu.add_command(label=f"Wyczyść {mode} {i}", command=lambda n=i: self.clear_preview_ruler_measurement(n))
            menu.add_cascade(label="Wyczyść pojedynczy pomiar", menu=submenu)
        else:
            menu.add_command(label="Wyczyść pojedynczy pomiar", state="disabled")
    except Exception:
        menu.add_command(label="Wyczyść Liniał / A-B", command=self.clear_preview_ruler)

def _impl_add_preview_ruler_measurement(self, mode, points):
    """Dodaje zakończony pomiar do trwałej warstwy podglądu."""
    try:
        pts = list(points or [])[:2]
        if len(pts) < 2:
            return 0
        fixed = []
        for p in pts:
            x, y = p
            fixed.append((float(x), float(y)))
        # FIX238F: ML=0 -> pojedynczy pomiar, ML=1 -> wiele pomiarów zostaje na ekranie.
        multi = bool(getattr(self, "preview_ruler_multi_var", tk.IntVar(value=0)).get())
        if multi:
            measurements = list(getattr(self, "preview_ruler_measurements", []) or [])
        else:
            measurements = []
        measurements.append({"mode": "line" if mode == "line" else "points", "points": fixed})
        max_count = 20
        if len(measurements) > max_count:
            measurements = measurements[-max_count:]
        self.preview_ruler_measurements = measurements
        return len(measurements)
    except Exception:
        return 0

def _impl_draw_preview_ruler_overlay(self):
    """Delegat renderowania linijki i pomiarów A-B."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    draw_preview_ruler_overlay = _runtime_ui_symbol("caselab_ui.preview.ruler_renderer", "draw_preview_ruler_overlay")
    return draw_preview_ruler_overlay(self)

def _impl_find_preview_ruler_label_hitbox(self, x, y):
    """FIX238F: sprawdza, czy kliknięto opis wartości pomiaru Liniał/A-B."""
    try:
        x = float(x)
        y = float(y)
        hitboxes = list(getattr(self, "preview_ruler_label_hitboxes", []) or [])
        # Od końca: ostatni narysowany opis ma pierwszeństwo, gdy etykiety się nakładają.
        for hb in reversed(hitboxes):
            x1, y1, x2, y2 = hb.get("bbox", (0, 0, 0, 0))
            if float(x1) <= x <= float(x2) and float(y1) <= y <= float(y2):
                return hb
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_find_preview_guide_info_box_hitbox(self, x, y):
    """FIX238F: sprawdza, czy kliknięto ramkę informacji prowadnic."""
    try:
        hb = getattr(self, "preview_guide_info_box_hitbox", None)
        if not isinstance(hb, dict):
            return None
        x1, y1, x2, y2 = hb.get("bbox", (0, 0, 0, 0))
        if float(x1) <= float(x) <= float(x2) and float(y1) <= float(y) <= float(y2):
            return hb
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_find_preview_position_hud_hitbox(self, x, y):
    """FIX238F: sprawdza, czy kliknięto opis współrzędnych zaznaczonego obiektu."""
    try:
        hb = getattr(self, "preview_position_hud_hitbox", None)
        if not hb:
            return None
        x1, y1, x2, y2 = hb.get("bbox", (0, 0, 0, 0))
        x = float(x)
        y = float(y)
        if float(x1) <= x <= float(x2) and float(y1) <= y <= float(y2):
            return hb
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_find_body_space_overlay_hitbox(self, x, y):
    """FIX253R: sprawdza kliknięcie w ramkę BODY / miejsce na elektronikę."""
    try:
        for attr in ("body_space_overlay_toggle_hitbox", "body_space_overlay_hitbox"):
            hb = getattr(self, attr, None)
            if not isinstance(hb, dict):
                continue
            x1, y1, x2, y2 = hb.get("bbox", (0, 0, 0, 0))
            if float(x1) <= float(x) <= float(x2) and float(y1) <= float(y) <= float(y2):
                kind = "body_space_overlay_toggle" if attr.endswith("toggle_hitbox") else "body_space_overlay"
                return {"kind": kind, "data": {}, "bbox": hb.get("bbox")}
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_toggle_body_space_overlay_collapsed(self):
    """FIX278W19: zwija/rozwija ramkę BODY i zapamiętuje jej stan."""
    try:
        current = bool(self.body_space_overlay_collapsed_var.get())
        self.body_space_overlay_collapsed_var.set(0 if current else 1)
        self.save_app_config()
        self.draw_preview()
        try:
            self.write_log("Podgląd: " + ("rozwinięto" if current else "zwinięto") + " ramkę BODY / miejsce na elektronikę.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        self.log_exception("toggle_body_space_overlay_collapsed", e)

def _impl_apply_preview_info_visibility(self):
    """FIX200B: pokazuje/ukrywa długi opis podglądu."""
    try:
        visible = bool(self.preview_info_visible_var.get())
        if hasattr(self, "preview_info_label") and self.preview_info_label is not None:
            if visible:
                self.preview_info_label.grid()
                self.preview_info_toggle_var.set("? ukryj")
            else:
                self.preview_info_label.grid_remove()
                self.preview_info_toggle_var.set("?")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_info(self):
    """FIX200B: przełącznik długiego opisu podglądu."""
    try:
        self.preview_info_visible_var.set(0 if self.preview_info_visible_var.get() else 1)
        self.apply_preview_info_visibility()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_apply_preview_controls_visibility(self):
    """FIX249H: prawy przycisk Ukryj/Pokaż dla paska sterowania podglądem.

    Ukrycie chowa cały właściwy pasek Plik/Odśw/PNG/Cofnij/Ponów,
    ale zostawia mały przycisk Pokaż po prawej stronie, żeby dało się
    natychmiast przywrócić pasek.
    """
    try:
        visible = bool(self.preview_controls_visible_var.get())

        if hasattr(self, "preview_controls_content_frame") and self.preview_controls_content_frame is not None:
            try:
                self.preview_controls_content_frame.pack_forget()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if hasattr(self, "preview_controls_payload_frame") and self.preview_controls_payload_frame is not None:
            if visible:
                self.preview_controls_payload_frame.grid()
                self.preview_controls_toggle_var.set("Ukryj")
            else:
                self.preview_controls_payload_frame.grid_remove()
                self.preview_controls_toggle_var.set("Pokaż")

        if hasattr(self, "preview_secondary_toolbar_frame") and self.preview_secondary_toolbar_frame is not None:
            self.preview_secondary_toolbar_frame.grid()
        self.schedule_preview_update()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_controls_visibility(self):
    """FIX249H: zwija/pokazuje pasek sterowania podglądem."""
    try:
        self.close_all_field_tooltips()
        self.preview_controls_visible_var.set(0 if self.preview_controls_visible_var.get() else 1)
        self.apply_preview_controls_visibility()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_apply_preview_selected_toolbar_visibility(self):
    """FIX249H: zwija/pokazuje pasek Zaznaczone bez gubienia przycisku powrotu."""
    try:
        visible = bool(self.preview_selected_toolbar_visible_var.get())
        if hasattr(self, "preview_selected_toolbar_label") and self.preview_selected_toolbar_label is not None:
            if visible and bool(self.get_current_preview_selection()):
                self.preview_selected_toolbar_label.grid()
            else:
                self.preview_selected_toolbar_label.grid_remove()
        if hasattr(self, "preview_selected_actions_bar") and self.preview_selected_actions_bar is not None:
            if visible:
                self.preview_selected_actions_bar.grid()
                self.preview_selected_toolbar_toggle_var.set("Ukryj")
            else:
                self.preview_selected_actions_bar.grid_remove()
                self.preview_selected_toolbar_toggle_var.set("Pokaż")
        self.schedule_preview_update()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_selected_toolbar_visibility(self):
    """FIX249H: prawy przycisk Ukryj/Pokaż dla paska Zaznaczone."""
    try:
        self.close_all_field_tooltips()
        self.preview_selected_toolbar_visible_var.set(0 if self.preview_selected_toolbar_visible_var.get() else 1)
        self.apply_preview_selected_toolbar_visibility()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_apply_preview_compact_bars_visibility(self, schedule_update=True, persist=True):
    """Zarządza ręcznym i automatycznym zwijaniem pasków zaznaczenia.

    FIX278W8:
    - stan ręczny nadal jest zapisywany w konfiguracji,
    - przy braku zaznaczenia całe puste ramki znikają z układu,
    - po zaznaczeniu elementu paski wracają automatycznie,
    - automatyczne ukrycie nie nadpisuje wyboru użytkownika.
    """
    try:
        no_selection = not bool(self.get_current_preview_selection())

        quick_frame = getattr(self, "preview_selected_quick_actions_frame", None)
        props_frame = getattr(self, "preview_selected_properties_frame", None)
        if no_selection:
            if quick_frame is not None:
                quick_frame.grid_remove()
            if props_frame is not None:
                props_frame.grid_remove()
            self.preview_quick_actions_toggle_var.set("Auto")
            self.preview_properties_toggle_var.set("Auto")
        else:
            if quick_frame is not None:
                quick_frame.grid()
            if props_frame is not None:
                props_frame.grid()

            quick_manual = bool(self.preview_quick_actions_collapsed_var.get())
            for widget in getattr(self, "preview_quick_actions_content_widgets", []):
                if quick_manual:
                    widget.pack_forget()
                elif not widget.winfo_manager():
                    widget.pack(side="left", padx=getattr(widget, "_caselab_pack_padx", 1))
            self.preview_quick_actions_toggle_var.set("Rozwiń" if quick_manual else "Zwiń")

            properties_manual = bool(self.preview_properties_collapsed_var.get())
            for widget in getattr(self, "preview_properties_content_widgets", []):
                if properties_manual:
                    widget.grid_remove()
                else:
                    widget.grid()
            self.preview_properties_toggle_var.set("Rozwiń" if properties_manual else "Zwiń")

        if schedule_update:
            self.schedule_preview_update()
        if persist:
            self.save_app_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_quick_actions_collapse(self):
    try:
        self.preview_quick_actions_collapsed_var.set(0 if self.preview_quick_actions_collapsed_var.get() else 1)
        self.apply_preview_compact_bars_visibility()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_toggle_preview_properties_collapse(self):
    try:
        self.preview_properties_collapsed_var.set(0 if self.preview_properties_collapsed_var.get() else 1)
        self.apply_preview_compact_bars_visibility()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_get_preview_3d_config(self):
    """FIX239O: stary pseudo-3D nie zapisuje już konfiguracji."""
    try:
        layout = self.get_window_layout_config()
        if isinstance(layout, dict):
            layout.pop("preview_3d", None)
        if isinstance(getattr(self, "app_config", None), dict):
            self.app_config.pop("preview_3d", None)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return {}

def _impl_load_preview_3d_angle(self):
    """FIX239O: pseudo-3D wyłączony; kąt zostaje tylko wartością zgodności."""
    try:
        self.preview_3d_angle_var.set(35.0)
        self.get_preview_3d_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_save_preview_3d_angle(self):
    """FIX239O: pseudo-3D wyłączony; nie zapisujemy już jego ustawień."""
    try:
        self.get_preview_3d_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_rotate_preview_3d(self, delta):
    """FIX239P: legacy pseudo-3D jest nieaktywne; obrót ignorowany."""
    try:
        self.preview_3d_angle_var.set(35.0)
        self.save_preview_3d_angle()
        self.draw_preview()
        self.write_log("Podgląd 3D jest wyłączony — używam stabilnych rzutów 2D.")
    except Exception as e:
        self.log_exception("rotate_preview_3d_disabled", e)

def _impl_reset_preview_3d_rotation(self):
    """FIX239P: reset legacy pseudo-3D zostaje tylko dla zgodności skrótów."""
    try:
        self.preview_3d_angle_var.set(35.0)
        self.save_preview_3d_angle()
        self.draw_preview()
    except Exception as e:
        self.log_exception("reset_preview_3d_rotation_disabled", e)

def _impl_draw_preview_3d(self, params):
    """FIX239P: zabezpieczenie awaryjne — nie rysujemy już starego pseudo-3D."""
    try:
        if hasattr(self, "preview_3d_enabled"):
            self.preview_3d_enabled.set(0)
        c = self.preview_canvas
        c.delete("all")
        self.preview_hitboxes = []
        self._preview_image_refs = []
        c.create_text(
            12, 12,
            text="Podgląd 3D został wyłączony — użyj rzutów TOP / SPÓD / LID / FRONT / BACK.",
            anchor="nw",
            font=("Segoe UI", 11, "bold"),
            fill="#555555",
            tags="preview_3d_disabled",
        )
    except Exception as e:
        self.log_exception("draw_preview_3d_disabled", e)

def _impl_draw_round_preview(self, params):
    """Delegat renderowania podglądu obudowy okrągłej."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    draw_round_preview = _runtime_ui_symbol("caselab_ui.preview.round_preview_renderer", "draw_round_preview")
    return draw_round_preview(self, params, round_post_circle_safe_diameter)

def _impl_get_preview_grid_enabled(self):
    """FIX196: czy rysować siatkę pomocniczą w podglądzie."""
    try:
        return bool(self.preview_grid_enabled_var.get())
    except Exception:
        return False

def _impl_get_preview_grid_step(self):
    """FIX196: krok siatki w mm."""
    try:
        raw = str(self.preview_grid_step_var.get()).replace(",", ".").strip()
        step = float(raw)
        if step <= 0:
            return 5.0
        return step
    except Exception:
        return 5.0

def _impl_get_preview_grid_minor_enabled(self):
    """FIX196: czy pokazywać drobniejsze linie pomocnicze."""
    try:
        return bool(self.preview_grid_minor_var.get())
    except Exception:
        return True

def _impl_draw_preview_grid_mm(self, c, sx_func, sy_func, x_min, x_max, y_min, y_max, step_mm=None, minor=True):
    """Delegat renderowania siatki milimetrowej podglądu."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    draw_preview_grid_mm = _runtime_ui_symbol("caselab_ui.preview.grid_renderer", "draw_preview_grid_mm")
    return draw_preview_grid_mm(
        self, c, sx_func, sy_func, x_min, x_max, y_min, y_max,
        step_mm=step_mm, minor=minor,
    )

def _impl_set_snap_step_from_grid(self):
    """FIX197: ustawia krok Snap taki sam jak krok siatki."""
    try:
        step = str(self.preview_grid_step_var.get())
        if hasattr(self, "preview_snap_step") and self.preview_snap_step is not None:
            self.preview_snap_step.set(step)
        self.write_log(f"Snap: krok ustawiony z siatki = {step} mm.")
        self.draw_preview()
    except Exception as e:
        self.log_exception("set_snap_step_from_grid", e)

def _impl_toggle_preview_position_hud(self):
    """FIX197: przełącza HUD pozycji z menu kontekstowego."""
    try:
        self.preview_position_hud_enabled_var.set(0 if self.preview_position_hud_enabled_var.get() else 1)
        self.draw_preview()
    except Exception as e:
        self.log_exception("toggle_preview_position_hud", e)

def _impl_toggle_preview_selected_guides(self):
    """FIX199: przełącza prowadnice X/Y zaznaczonego elementu."""
    try:
        self.preview_selected_guides_enabled_var.set(0 if self.preview_selected_guides_enabled_var.get() else 1)
        self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_format_preview_hud_mm(self, value):
    """FIX197: format liczby mm w HUD."""
    try:
        v = float(value)
        if abs(v) < 0.0005:
            v = 0.0
        return f"{v:.2f}".rstrip("0").rstrip(".")
    except Exception:
        return str(value)

def _impl_build_preview_position_hud_text(self):
    """FIX197: buduje tekst HUD dla aktualnie zaznaczonego elementu."""
    try:
        selected = self.get_current_preview_selection()
        if not selected:
            return ""
        kind = str(selected.get("kind", ""))
        data = selected.get("data", {}) or {}

        if kind == "hole":
            idx = data.get("index")
            if idx is not None and 0 <= idx < len(self.holes):
                h = self.holes[idx]
                wall = str(h.get("wall", "?"))
                name = str(h.get("name", f"otwór {idx + 1}"))
                enabled = bool(h.get("enabled", True))
                locked = bool(h.get("locked", False))
                hole_type = str(h.get("type", "rect"))
                x_txt = self.format_preview_hud_mm(h.get("x", 0))
                y_txt = self.format_preview_hud_mm(h.get("y", 0))
                z_txt = self.format_preview_hud_mm(h.get("z", 0))
                w_txt = self.format_preview_hud_mm(h.get("w", h.get("d", 0)))
                h_txt = self.format_preview_hud_mm(h.get("h", h.get("d", 0)))
                radius_txt = self.format_preview_hud_mm(h.get("radius", 0))
                wall_key = wall.strip().lower()
                if wall_key in {"front", "back", "panel_front", "panel_back"}:
                    position_line = f"Pozycja: X={x_txt} mm   Z={z_txt} mm"
                elif wall_key in {"left", "right"}:
                    position_line = f"Pozycja: Y={y_txt} mm   Z={z_txt} mm"
                elif wall_key in {"lid", "lid_inside", "bottom", "bottom_inside"}:
                    position_line = f"Pozycja: X={x_txt} mm   Y={y_txt} mm"
                else:
                    position_line = f"Pozycja: X={x_txt} mm   Y={y_txt} mm   Z={z_txt} mm"
                size_line = f"Rozmiar: W={w_txt} mm   H={h_txt} mm"
                if hole_type in {"rounded", "rounded_rect", "roundrect"}:
                    size_line += f"   R={radius_txt} mm"
                state = []
                if not enabled:
                    state.append("UKRYTY")
                if locked:
                    state.append("ZABLOKOWANY")
                state_line = ("\nStan: " + ", ".join(state)) if state else ""
                return (
                    f"Otwór {idx + 1} — {hole_type} ({name})\n"
                    f"Ściana: {wall}\n"
                    f"{position_line}\n"
                    f"{size_line}"
                    f"{state_line}"
                )

        if kind == "text":
            idx = data.get("index")
            if idx is not None and 0 <= idx < len(self.text_items):
                item = self.text_items[idx]
                wall = str(item.get("wall", "?"))
                label = str(item.get("text", "TEXT"))
                enabled = bool(item.get("enabled", True))
                locked = bool(item.get("locked", False))
                return (
                    f"TEKST {idx + 1}: {label} | {wall} | "
                    f"X={self.format_preview_hud_mm(item.get('x', 0))} mm "
                    f"Y={self.format_preview_hud_mm(item.get('y', 0))} mm "
                    f"Z={self.format_preview_hud_mm(item.get('z', 0))} mm | "
                    f"rozm.={self.format_preview_hud_mm(item.get('size', 0))} mm"
                    + (" | hidden" if not enabled else "")
                    + (" | LOCK" if locked else "")
                )

        if kind == "panel":
            side = str(data.get("side", "front")).strip().lower()
            if side in ["front", "back"]:
                x = self.get_entry_float(f"{side}_panel_x", 0)
                z = self.get_entry_float(f"{side}_panel_z", 0)
                w = self.get_entry_float(f"{side}_panel_w", 0)
                h = self.get_entry_float(f"{side}_panel_h", 0)
                locked = side in getattr(self, "preview_locked_panels", set()) or self.get_preview_panel_lock_enabled()
                return (
                    f"PANEL {side.upper()} | "
                    f"X={self.format_preview_hud_mm(x)} mm Z={self.format_preview_hud_mm(z)} mm | "
                    f"{self.format_preview_hud_mm(w)}×{self.format_preview_hud_mm(h)} mm"
                    + (" | LOCK" if locked else "")
                )

        if kind == "pcb_board":
            return (
                "PCB | "
                f"X={self.format_preview_hud_mm(self.get_entry_float('pcb_board_x', 0))} mm "
                f"Y={self.format_preview_hud_mm(self.get_entry_float('pcb_board_y', 0))} mm | "
                f"{self.format_preview_hud_mm(self.get_entry_float('pcb_board_w', 0))}×{self.format_preview_hud_mm(self.get_entry_float('pcb_board_l', 0))} mm"
                + (" | LOCK" if bool(getattr(self, "pcb_board_locked_var", tk.IntVar(value=0)).get()) else "")
            )

        if kind == "pcb_clip":
            clip_id = int(data.get("clip_id", 1) or 1)
            return (
                f"PCB CLIP {clip_id} | "
                f"X={self.format_preview_hud_mm(self.get_entry_float(f'pcb_edge_holder_{clip_id}_x', 0))} mm "
                f"Y={self.format_preview_hud_mm(self.get_entry_float(f'pcb_edge_holder_{clip_id}_y', 0))} mm"
                + (" | LOCK" if clip_id in getattr(self, "preview_locked_pcb_clips", set()) else "")
            )

        if kind == "preview_view":
            view = str(data.get("view", "?"))
            locked = self.get_preview_side_locked(view)
            return f"RZUT: {view} | widoczność/blokada dostępna z prawego menu" + (" | LOCK" if locked else "")

        if kind == "edge_label":
            edge = str(data.get("edge", "?"))
            return f"OPIS KRAWĘDZI: {edge} | przeciągnij myszą, Reset widoków przywraca pozycję"

        if kind == "body_area":
            return "BODY/TOP | główny rzut obudowy"
        if kind == "lid_area":
            return "LID | rzut pokrywki"
        if kind == "display":
            target = str(data.get("target", "lid_display_window") or "lid_display_window").strip().lower()
            if target == "lid_display":
                target = "lid_display_window"
            fields = {
                "lid_display_window": ("lid_display_x", "lid_display_y", "OKNO LCD"),
                "lid_display_frame": ("lid_display_frame_x", "lid_display_frame_y", "RAMKA/KIESZEŃ LCD"),
                "lid_display_bezel": ("lid_display_bezel_x", "lid_display_bezel_y", "RAMKA WCISKANA"),
                "lid_display_posts": ("lid_display_posts_x", "lid_display_posts_y", "SŁUPKI LCD"),
            }.get(target)
            if fields is None and (target.startswith("lid_post_") or target.startswith("lid_hole_")):
                fields = (f"{target}_x", f"{target}_y", target.upper())
            if fields is None:
                fields = ("lid_display_x", "lid_display_y", target.upper())
            x_key, y_key, label = fields
            locked = target in getattr(self, "preview_locked_display_targets", set())
            return (
                f"{label} | "
                f"X={self.format_preview_hud_mm(self.get_entry_float(x_key, 0))} mm "
                f"Y={self.format_preview_hud_mm(self.get_entry_float(y_key, 0))} mm"
                + (" | LOCK" if locked else "")
            )
        if kind == "post":
            post_id = str(data.get("post_id", "?"))
            return f"SŁUPEK {post_id} | pozycja wg ustawień słupków"

        return f"Zaznaczone: {kind}"
    except Exception:
        return ""

def _impl_draw_preview_position_hud(self, canvas_w, canvas_h):
    """Delegat opcjonalnego HUD pozycji zaznaczonego elementu."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    draw_preview_position_hud = _runtime_ui_symbol("caselab_ui.preview.position_hud_renderer", "draw_preview_position_hud")
    return draw_preview_position_hud(self, canvas_w, canvas_h)

def _impl_build_body_space_overlay_lines(self, params):
    """FIX253Q: rozszerzony opis miejsca w BODY obok podglądu.

    Pokazuje nie tylko wymiary zewnętrzne i wnętrze, ale też:
    - bezpieczną wysokość do wpuszczonej pokrywki,
    - rzeczywiste luzy PCB L/P/F/B,
    - zakres paneli FRONT/BACK względem dna i rantu LID,
    - liczbę otworów/napisów po ścianach.
    """
    def f(value):
        try:
            value = float(value)
            return f"{value:.1f}".rstrip("0").rstrip(".")
        except Exception:
            return "?"

    def onoff(value):
        try:
            return bool(value.get())
        except Exception:
            return bool(value)

    def entry_float(key, default=0.0):
        try:
            return float(params.get(key, default) or default)
        except Exception:
            return float(default)

    def enabled_var(name, fallback=False):
        try:
            var = getattr(self, name, None)
            if var is not None:
                return bool(var.get())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return bool(params.get(name.replace("_var", ""), fallback))

    try:
        shape = str(params.get("case_shape", "prostokatna") or "prostokatna").lower()
        case_w = entry_float("case_w")
        case_l = entry_float("case_l")
        case_h = entry_float("case_h")
        bottom = entry_float("bottom")
        lid_style = str(params.get("lid_style", "flat") or "flat")
        lid_rim_h = entry_float("lid_rim_h")
        panel_top_clear = entry_float("panel_guide_top_clearance", 0.8)
        top_block = lid_rim_h if lid_style == "inner_rim" else 0.0
        z_limit_electronics = max(case_h - top_block, bottom)
        z_limit_panel = max(case_h - top_block - max(panel_top_clear, 0.0), bottom)
        usable_z = max(z_limit_electronics - bottom, 0.0)

        lines = ["BODY / miejsce na elektronikę"]

        if shape in ["okrągła", "okragla", "round", "circle"]:
            d = float(params.get("round_d", case_w) or case_w)
            wall = float(params.get("round_wall", params.get("wall_front", 0)) or 0)
            inner_d = max(d - 2 * wall, 0.0)
            lines.append(f"Zewn.: Ø{f(d)} x H{f(case_h)} | wewn.: Ø{f(inner_d)}")
            lines.append(f"Ścianka {f(wall)} | dno {f(bottom)} | Z użyteczne {f(bottom)}..{f(z_limit_electronics)}")
            if top_block > 0:
                lines.append(f"LID wpuszczony: zabiera {f(top_block)} mm od góry")
            else:
                lines.append("LID: nie zabiera miejsca wewnątrz BODY")
            return lines

        wall_front = entry_float("wall_front")
        wall_back = entry_float("wall_back")
        wall_left = entry_float("wall_left")
        wall_right = entry_float("wall_right")
        inner_w = max(case_w - wall_left - wall_right, 0.0)
        inner_l = max(case_l - wall_front - wall_back, 0.0)
        inner_x0 = -case_w / 2.0 + wall_left
        inner_x1 = case_w / 2.0 - wall_right
        inner_y0 = -case_l / 2.0 + wall_front
        inner_y1 = case_l / 2.0 - wall_back

        lines.append(f"Zewn.: X{f(case_w)} Y{f(case_l)} H{f(case_h)} | wewn.: X{f(inner_w)} Y{f(inner_l)}")
        lines.append(f"Ścianki F/B/L/P: {f(wall_front)}/{f(wall_back)}/{f(wall_left)}/{f(wall_right)} | dno {f(bottom)}")
        if top_block > 0:
            lines.append(f"Z użyteczne: {f(bottom)}..{f(z_limit_electronics)} mm | LID zabiera {f(top_block)}")
            lines.append(f"Limit paneli: {f(bottom)}..{f(z_limit_panel)} mm (luz {f(panel_top_clear)})")
        else:
            lines.append(f"Z użyteczne: {f(bottom)}..{f(z_limit_electronics)} mm | LID nie wchodzi")
            lines.append(f"Limit paneli: {f(bottom)}..{f(z_limit_panel)} mm")

        # PCB i rzeczywiste luzy względem wnętrza.
        try:
            pcb_enabled = bool(params.get("pcb_board_enabled", False))
            try:
                v = getattr(self, "pcb_board_enabled_var", None)
                if v is not None:
                    pcb_enabled = bool(v.get())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if pcb_enabled:
                pcb_w = entry_float("pcb_board_w")
                pcb_l = entry_float("pcb_board_l")
                pcb_x = entry_float("pcb_board_x")
                pcb_y = entry_float("pcb_board_y")
                pcb_z = entry_float("pcb_board_z")
                pcb_th = entry_float("pcb_board_th")
                px0, px1 = pcb_x - pcb_w / 2.0, pcb_x + pcb_w / 2.0
                py0, py1 = pcb_y - pcb_l / 2.0, pcb_y + pcb_l / 2.0
                clr_l = px0 - inner_x0
                clr_r = inner_x1 - px1
                clr_f = py0 - inner_y0
                clr_b = inner_y1 - py1
                under = pcb_z - bottom
                above = z_limit_electronics - (pcb_z + pcb_th)
                pcb_stat = "OK" if min(clr_l, clr_r, clr_f, clr_b, under, above) >= -0.01 else "!"
                lines.append(f"PCB {f(pcb_w)}x{f(pcb_l)} Z{f(pcb_z)}..{f(pcb_z+pcb_th)} | {pcb_stat}")
                lines.append(f"Luzy PCB L/P/F/B: {f(clr_l)}/{f(clr_r)}/{f(clr_f)}/{f(clr_b)} mm")
                lines.append(f"Pod PCB {f(under)} mm | nad PCB do LID {f(above)} mm")
            else:
                lines.append("PCB: wyłączona")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # Panele FRONT/BACK: zakres pionowy i tryb montażu.
        try:
            panel_parts = []
            for side_l, label in [("front", "F"), ("back", "B")]:
                enabled = True
                try:
                    var = getattr(self, f"{side_l}_panel_enabled_var", None)
                    if var is not None:
                        enabled = bool(var.get())
                    else:
                        enabled = bool(params.get(f"{side_l}_panel_enabled", False))
                except Exception:
                    enabled = bool(params.get(f"{side_l}_panel_enabled", False))
                if not enabled:
                    continue
                z = entry_float(f"{side_l}_panel_z")
                h = entry_float(f"{side_l}_panel_h")
                w = entry_float(f"{side_l}_panel_w")
                bot = z - h / 2.0
                top = z + h / 2.0
                status = "OK" if bot >= bottom - 0.01 and top <= z_limit_panel + 0.01 else "!"
                mount = str(params.get(f"{side_l}_panel_mount", "") or "")
                panel_parts.append(f"{label}:{f(bot)}-{f(top)} {status} W{f(w)} {mount[:10]}")
            if panel_parts:
                lines.append("Panele: " + " | ".join(panel_parts))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # Elementy po ścianach — krótkie zestawienie, żeby od razu widzieć co zabiera miejsce.
        try:
            holes = list(getattr(self, "holes", []) or params.get("holes", []) or [])
            texts = list(getattr(self, "text_items", []) or params.get("text_items", []) or params.get("texts", []) or [])
            counts = {}
            for h in holes:
                if not isinstance(h, dict) or h.get("enabled", True) is False:
                    continue
                wall = str(h.get("wall", h.get("surface", "?")) or "?")
                counts[wall] = counts.get(wall, 0) + 1
            if counts:
                short = ", ".join(f"{k}:{v}" for k, v in sorted(counts.items()))
                lines.append(f"Otwory: {len(holes)} ({short})")
            else:
                lines.append(f"Otwory: {len(holes)}")
            if texts:
                lines.append(f"Napisy: {len(texts)}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        return lines
    except Exception:
        return ["BODY / miejsce na elektronikę", "Brak danych wymiarowych"]

def _impl_draw_body_space_overlay(self, params, canvas_w, canvas_h):
    """Delegat renderowania nakładki BODY / miejsce na elektronikę."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    draw_body_space_overlay = _runtime_ui_symbol("caselab_ui.preview.body_space_overlay_renderer", "draw_body_space_overlay")
    return draw_body_space_overlay(self, params, canvas_w, canvas_h)

def _impl_draw_section_preview(self, params, axis="x"):
    """Delegat renderowania technicznego przekroju X/Y."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    draw_section_preview = _runtime_ui_symbol("caselab_ui.preview.section_preview_renderer", "draw_section_preview")
    return draw_section_preview(self, params, axis=axis)

def _impl_toggle_preview_floating_legend(self, event=None):
    """FIX278W18: zwija lub rozwija legendę bez jej całkowitego ukrywania."""
    try:
        collapsed = bool(self.preview_legend_collapsed_var.get())
        self.preview_legend_collapsed_var.set(0 if collapsed else 1)
        self.save_app_config()
        self.draw_preview()
    except Exception as e:
        try:
            self.log_exception("toggle_preview_floating_legend", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return "break"

def _impl_draw_preview_floating_legend(self, params, canvas_w, canvas_h):
    """Delegat renderowania pływającej legendy podglądu."""
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    draw_preview_floating_legend = _runtime_ui_symbol("caselab_ui.preview.floating_legend_renderer", "draw_preview_floating_legend")
    return draw_preview_floating_legend(self, params, canvas_w, canvas_h)


class PreviewToolsOverlaysController:
    """Obsługa linijki, siatki, HUD, legendy i pomocniczych nakładek podglądu."""
    def __init__(self, app):
        self.app = app

    def _sync_globals(self):
        module = importlib.import_module(self.app.__class__.__module__)
        current = globals()
        for name, value in vars(module).items():
            if name.startswith("__"):
                continue
            current[name] = value

    def _call(self, name, *args, **kwargs):
        self._sync_globals()
        return globals()["_impl_" + name](self.app, *args, **kwargs)

    def set_preview_ruler_button_visual(self, active=None):
        return self._call("set_preview_ruler_button_visual", active)

    def set_preview_ruler_mode(self, mode):
        return self._call("set_preview_ruler_mode", mode)

    def toggle_preview_ruler_line(self):
        return self._call("toggle_preview_ruler_line")

    def toggle_preview_ruler_ab(self):
        return self._call("toggle_preview_ruler_ab")

    def toggle_preview_ruler_multi(self):
        return self._call("toggle_preview_ruler_multi")

    def toggle_preview_ruler(self):
        return self._call("toggle_preview_ruler")

    def exit_preview_ruler(self, event=None):
        return self._call("exit_preview_ruler", event)

    def clear_preview_ruler(self):
        return self._call("clear_preview_ruler")

    def _distance_point_to_segment_px(self, px, py, x1, y1, x2, y2):
        return self._call("_distance_point_to_segment_px", px, py, x1, y1, x2, y2)

    def find_preview_line_segment_near(self, x, y, tolerance=8):
        return self._call("find_preview_line_segment_near", x, y, tolerance)

    def preview_ruler_canvas_to_model(self, p):
        return self._call("preview_ruler_canvas_to_model", p)

    def preview_ruler_model_to_canvas(self, p):
        return self._call("preview_ruler_model_to_canvas", p)

    def snap_preview_ruler_point(self, x, y, tolerance=None):
        return self._call("snap_preview_ruler_point", x, y, tolerance)

    def handle_preview_ruler_click(self, event):
        return self._call("handle_preview_ruler_click", event)

    def format_preview_ruler_measurement(self, p1, p2):
        return self._call("format_preview_ruler_measurement", p1, p2)

    def clear_preview_ruler_measurement(self, number):
        return self._call("clear_preview_ruler_measurement", number)

    def add_preview_ruler_clear_menu_items(self, menu):
        return self._call("add_preview_ruler_clear_menu_items", menu)

    def add_preview_ruler_measurement(self, mode, points):
        return self._call("add_preview_ruler_measurement", mode, points)

    def draw_preview_ruler_overlay(self):
        return self._call("draw_preview_ruler_overlay")

    def find_preview_ruler_label_hitbox(self, x, y):
        return self._call("find_preview_ruler_label_hitbox", x, y)

    def find_preview_guide_info_box_hitbox(self, x, y):
        return self._call("find_preview_guide_info_box_hitbox", x, y)

    def find_preview_position_hud_hitbox(self, x, y):
        return self._call("find_preview_position_hud_hitbox", x, y)

    def find_body_space_overlay_hitbox(self, x, y):
        return self._call("find_body_space_overlay_hitbox", x, y)

    def toggle_body_space_overlay_collapsed(self):
        return self._call("toggle_body_space_overlay_collapsed")

    def apply_preview_info_visibility(self):
        return self._call("apply_preview_info_visibility")

    def toggle_preview_info(self):
        return self._call("toggle_preview_info")

    def apply_preview_controls_visibility(self):
        return self._call("apply_preview_controls_visibility")

    def toggle_preview_controls_visibility(self):
        return self._call("toggle_preview_controls_visibility")

    def apply_preview_selected_toolbar_visibility(self):
        return self._call("apply_preview_selected_toolbar_visibility")

    def toggle_preview_selected_toolbar_visibility(self):
        return self._call("toggle_preview_selected_toolbar_visibility")

    def apply_preview_compact_bars_visibility(self, schedule_update=True, persist=True):
        return self._call("apply_preview_compact_bars_visibility", schedule_update, persist)

    def toggle_preview_quick_actions_collapse(self):
        return self._call("toggle_preview_quick_actions_collapse")

    def toggle_preview_properties_collapse(self):
        return self._call("toggle_preview_properties_collapse")

    def get_preview_3d_config(self):
        return self._call("get_preview_3d_config")

    def load_preview_3d_angle(self):
        return self._call("load_preview_3d_angle")

    def save_preview_3d_angle(self):
        return self._call("save_preview_3d_angle")

    def rotate_preview_3d(self, delta):
        return self._call("rotate_preview_3d", delta)

    def reset_preview_3d_rotation(self):
        return self._call("reset_preview_3d_rotation")

    def draw_preview_3d(self, params):
        return self._call("draw_preview_3d", params)

    def draw_round_preview(self, params):
        return self._call("draw_round_preview", params)

    def get_preview_grid_enabled(self):
        return self._call("get_preview_grid_enabled")

    def get_preview_grid_step(self):
        return self._call("get_preview_grid_step")

    def get_preview_grid_minor_enabled(self):
        return self._call("get_preview_grid_minor_enabled")

    def draw_preview_grid_mm(self, c, sx_func, sy_func, x_min, x_max, y_min, y_max, step_mm=None, minor=True):
        return self._call("draw_preview_grid_mm", c, sx_func, sy_func, x_min, x_max, y_min, y_max, step_mm, minor)

    def set_snap_step_from_grid(self):
        return self._call("set_snap_step_from_grid")

    def toggle_preview_position_hud(self):
        return self._call("toggle_preview_position_hud")

    def toggle_preview_selected_guides(self):
        return self._call("toggle_preview_selected_guides")

    def format_preview_hud_mm(self, value):
        return self._call("format_preview_hud_mm", value)

    def build_preview_position_hud_text(self):
        return self._call("build_preview_position_hud_text")

    def draw_preview_position_hud(self, canvas_w, canvas_h):
        return self._call("draw_preview_position_hud", canvas_w, canvas_h)

    def build_body_space_overlay_lines(self, params):
        return self._call("build_body_space_overlay_lines", params)

    def draw_body_space_overlay(self, params, canvas_w, canvas_h):
        return self._call("draw_body_space_overlay", params, canvas_w, canvas_h)

    def draw_section_preview(self, params, axis="x"):
        return self._call("draw_section_preview", params, axis)

    def toggle_preview_floating_legend(self, event=None):
        return self._call("toggle_preview_floating_legend", event)

    def draw_preview_floating_legend(self, params, canvas_w, canvas_h):
        return self._call("draw_preview_floating_legend", params, canvas_w, canvas_h)
