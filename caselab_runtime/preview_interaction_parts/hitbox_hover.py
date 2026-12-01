# -*- coding: utf-8 -*-
"""FIX278W1670 — moduł rdzenia interakcji podglądu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import copy, importlib, math, os, re, time, traceback
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

def _impl_find_preview_hitbox_at(self, x, y, prefer_panel=False):
    """Zwraca klikalny obszar podglądu dla punktu x/y.

    FIX92:
    Oprócz kolejności rysowania wprowadzamy też priorytety elementów.
    Dzięki temu, gdy tekst leży nad panelem albo nad większym obszarem,
    można nadal kliknąć dokładnie w tekst, a otwór ma pierwszeństwo nad
    tekstem i panelem.
    """
    hitboxes = getattr(self, "preview_hitboxes", [])

    if prefer_panel:
        for hb in reversed(hitboxes):
            try:
                if hb.get("kind") != "panel":
                    continue
                x1, y1, x2, y2 = hb.get("bbox", (0, 0, 0, 0))
                if x1 <= x <= x2 and y1 <= y <= y2:
                    return hb
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    priority = {
        "hole": 100,
        "text": 90,
        "display": 85,
        "pcb_clip": 84,
        # FIX250V:
        # PCB jest dużym pomocniczym obrysem i nie może zabierać kliknięć
        # słupkom znajdującym się pod/nad płytką. Słupki dostają wyższy
        # priorytet niż pcb_board, żeby dało się w nie trafić nawet wtedy,
        # gdy obrys PCB leży dokładnie na nich.
        "post": 83,
        "pcb_board": 82,
        "panel": 70,
        "lid_area": 20,
        "body_area": 20,
        "preview_view": 10,
    }

    best = None
    best_score = -1
    for hb in reversed(hitboxes):
        try:
            x1, y1, x2, y2 = hb.get("bbox", (0, 0, 0, 0))
            if not (x1 <= x <= x2 and y1 <= y <= y2):
                continue
            score = priority.get(hb.get("kind"), 0)
            if score > best_score:
                best = hb
                best_score = score
            elif score == best_score and score >= 0 and hb.get("kind") == "display" and best and best.get("kind") == "display":
                # FIX271P: gdy okno, ramka i słupki nakładają się, wybieramy
                # najmniejszy trafiony obrys. Ramkę nadal można złapać za jej pas,
                # a słupki mają osobne małe hitboxy w narożnikach.
                bx1, by1, bx2, by2 = best.get("bbox", (0, 0, 0, 0))
                old_area = abs((bx2 - bx1) * (by2 - by1))
                new_area = abs((x2 - x1) * (y2 - y1))
                if new_area < old_area:
                    best = hb
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return best

def _impl_get_panel_holes_to_move(self, side, panel_x, panel_z, panel_w, panel_h, copy_enabled=True):
    """Zwraca otwory, które powinny iść razem z panelem.

    FIX81B:
    Generator SCAD kopiuje do panelu wszystkie otwory z tej samej ściany,
    gdy włączona jest opcja `Kopiuj otwory ... do panelu`. Dlatego podczas
    przeciągania panelu przesuwamy ten sam zestaw otworów: wszystkie aktywne
    otwory z wall=front dla panelu front oraz wall=back dla panelu back.

    Gdy kopiowanie jest wyłączone, zachowujemy awaryjny tryb z FIX81A:
    bierzemy tylko otwory, których środek/obrys leży w obrysie panelu.
    """
    result = []
    try:
        side = str(side).strip().lower()
        panel_x = float(panel_x)
        panel_z = float(panel_z)
        panel_w = float(panel_w)
        panel_h = float(panel_h)

        x1 = panel_x - panel_w / 2
        x2 = panel_x + panel_w / 2
        z1 = panel_z - panel_h / 2
        z2 = panel_z + panel_h / 2

        for index, hole in enumerate(self.holes):
            if not hole.get("enabled", True):
                continue

            hole_wall = str(hole.get("wall", "front")).strip().lower()

            # FIX239B BACK PANEL RECESS ATTACH FIX:
            # Elementy jawnie przypisane do panelu (panel_front/panel_back),
            # w tym wgłębienia, muszą iść razem z panelem podczas przeciągania.
            # Wcześniej lista obejmowała tylko wall=front/back, więc np.
            # wgłębienie dodane bezpośrednio na panel_back zostawało w miejscu.
            if hole_wall == f"panel_{side}":
                result.append((index, dict(hole)))
                continue

            if hole_wall != side:
                continue

            if copy_enabled:
                result.append((index, dict(hole)))
                continue

            hx = float(hole.get("x", 0))
            hz = float(hole.get("z", 0))
            hw = float(hole.get("w", 0))
            hh = float(hole.get("h", 0))

            if (
                hx >= x1 - hw / 2
                and hx <= x2 + hw / 2
                and hz >= z1 - hh / 2
                and hz <= z2 + hh / 2
            ):
                result.append((index, dict(hole)))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return result

def _impl_get_panel_texts_to_move(self, side, panel_x, panel_z, panel_w, panel_h, copy_enabled=True):
    """Zwraca napisy, które powinny iść razem z panelem front/back."""
    result = []
    try:
        side = str(side).strip().lower()
        panel_x = float(panel_x)
        panel_z = float(panel_z)
        panel_w = float(panel_w)
        panel_h = float(panel_h)

        x1 = panel_x - panel_w / 2
        x2 = panel_x + panel_w / 2
        z1 = panel_z - panel_h / 2
        z2 = panel_z + panel_h / 2

        for index, item in enumerate(getattr(self, "text_items", [])):
            if not item.get("enabled", True):
                continue
            wall = str(item.get("wall", "front")).strip().lower()

            # FIX125:
            # Napisy jawnie przypisane do panelu idą zawsze z tym panelem.
            # Napisy zwykłe front/back idą tylko wtedy, gdy faktycznie leżą w obrysie panelu.
            if wall == f"panel_{side}":
                result.append((index, dict(item)))
                continue
            if wall != side:
                continue

            tx = float(item.get("x", 0))
            tz = float(item.get("z", 0))
            size = max(float(item.get("size", 6)), 1)
            content_len = max(len(str(item.get("text", ""))), 1)
            approx_w = size * 0.62 * content_len
            approx_h = size * 1.1

            if (
                tx >= x1 - approx_w / 2
                and tx <= x2 + approx_w / 2
                and tz >= z1 - approx_h / 2
                and tz <= z2 + approx_h / 2
            ):
                result.append((index, dict(item)))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return result

def _draw_preview_element_hover(self, hitbox):
    """Rysuje lekką ramkę hover bez pełnego przerysowania podglądu."""
    try:
        c=self.preview_canvas; c.delete("preview_element_hover")
        if not hitbox or not bool(self.preview_selection_hover_enabled_var.get()): return
        kind=str(hitbox.get("kind", ""))
        if kind in {"preview_view"}: return
        x1,y1,x2,y2=hitbox.get("bbox",(0,0,0,0)); x1,x2=sorted((float(x1),float(x2))); y1,y2=sorted((float(y1),float(y2)))
        pad=2
        c.create_rectangle(x1-pad,y1-pad,x2+pad,y2+pad,outline="#60a5fa",width=1,dash=(2,3),tags=("preview_element_hover",))
        if bool(self.preview_selection_label_enabled_var.get()):
            from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
            draw_label = _runtime_ui_symbol("caselab_ui.preview.selection_visuals", "draw_label")
            selection_label = _runtime_ui_symbol("caselab_ui.preview.selection_visuals", "selection_label")
            text=selection_label(kind,hitbox.get("data",{}),self)
            if text: draw_label(c,x1+2,y1-2,text,color="#3b82f6",tag="preview_element_hover")
        c.tag_raise("preview_element_hover")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_on_preview_motion(self, event):
    """FIX278W1700: subtelny hover elementu oraz istniejący hover SCAD."""
    try:
        quick=self.is_preview_quick_scad_button_at(event.x,event.y)
        old_quick=bool(getattr(self,"preview_quick_scad_button_hover",False))
        if quick != old_quick:
            self.preview_quick_scad_button_hover=quick
            self.draw_preview()
        hb=None if quick else self.find_preview_hitbox_at(event.x,event.y,prefer_panel=False)
        old=getattr(self,"preview_hover_hitbox",None)
        old_key=(old or {}).get("kind"), tuple((old or {}).get("bbox",()))
        new_key=(hb or {}).get("kind"), tuple((hb or {}).get("bbox",()))
        if old_key != new_key:
            self.preview_hover_hitbox=hb
            _draw_preview_element_hover(self,hb)
        try:
            self.preview_canvas.configure(cursor="hand2" if (quick or hb) else "")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_on_preview_leave(self, event=None):
    """Czyści wszystkie warstwy hover po opuszczeniu Canvasu."""
    try:
        self.preview_hover_hitbox=None
        self.preview_canvas.delete("preview_element_hover")
        changed=bool(getattr(self,"preview_quick_scad_button_hover",False))
        self.preview_quick_scad_button_hover=False; self.preview_quick_scad_button_pressed=False
        try: self.preview_canvas.configure(cursor="")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if changed: self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

class HitboxHoverMixin:
    def find_preview_hitbox_at(self, x, y, prefer_panel=False):
            return _impl_find_preview_hitbox_at(self.app, x, y, prefer_panel)

    def get_panel_holes_to_move(self, side, panel_x, panel_z, panel_w, panel_h, copy_enabled=True):
            return _impl_get_panel_holes_to_move(self.app, side, panel_x, panel_z, panel_w, panel_h, copy_enabled)

    def get_panel_texts_to_move(self, side, panel_x, panel_z, panel_w, panel_h, copy_enabled=True):
            return _impl_get_panel_texts_to_move(self.app, side, panel_x, panel_z, panel_w, panel_h, copy_enabled)

    def on_preview_motion(self, event):
            return _impl_on_preview_motion(self.app, event)

    def on_preview_leave(self, event=None):
            return _impl_on_preview_leave(self.app, event)
