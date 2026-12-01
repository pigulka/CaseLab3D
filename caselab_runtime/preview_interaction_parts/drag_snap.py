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

def _impl_get_preview_panel_lock_enabled(self):
    """Czy pozycja paneli jest zablokowana w podglądzie."""
    try:
        return bool(self.preview_panel_lock_enabled.get())
    except Exception:
        return False

def _impl_get_preview_snap_enabled(self):
    """Czy snap podczas przeciągania jest włączony."""
    try:
        return bool(self.preview_snap_enabled.get())
    except Exception:
        return False

def _impl_get_preview_snap_step(self):
    """Zwraca krok snapu w mm."""
    try:
        raw = str(self.preview_snap_step.get()).replace(",", ".").strip()
        step = float(raw)
        if step <= 0:
            return 0.0
        return step
    except Exception:
        return 0.0

def _impl_snap_preview_value(self, value):
    """Zaokrągla wartość do siatki snap, jeśli snap jest włączony."""
    try:
        value = float(value)
        step = self.get_preview_snap_step()
        if not self.get_preview_snap_enabled() or step <= 0:
            return round(value, 3)
        snapped = round(value / step) * step
        return round(snapped, 3)
    except Exception:
        return value

def _impl_clamp_preview_value(self, value, min_value, max_value):
    """Ogranicza wartość do zakresu min/max."""
    try:
        value = float(value)
        min_value = float(min_value)
        max_value = float(max_value)
        if min_value > max_value:
            mid = (min_value + max_value) / 2
            return round(mid, 3)
        return round(max(min_value, min(max_value, value)), 3)
    except Exception:
        return value

def _impl_get_display_drag_bounds(self, target="lid_display_window"):
    """Zakres przesuwania wyświetlacza po pokrywce.

    Używamy największego obrysu: okno, kieszeń, osłona albo rozstaw śrub.
    Dzięki temu razem z ekranem mieszczą się też elementy montażowe.
    """
    try:
        case_w = self.get_entry_float("case_w", 80)
        case_l = self.get_entry_float("case_l", 100)

        window_w = self.get_entry_float("lid_display_window_w", 0)
        window_h = self.get_entry_float("lid_display_window_h", 0)
        pocket_w = self.get_entry_float("lid_display_pocket_w", 0)
        pocket_h = self.get_entry_float("lid_display_pocket_h", 0)
        clamp_w = self.get_entry_float("lid_display_clamp_w", 0)
        clamp_h = self.get_entry_float("lid_display_clamp_h", 0)
        screw_x = self.get_entry_float("lid_display_screw_spacing_x", 0)
        screw_y = self.get_entry_float("lid_display_screw_spacing_y", 0)
        post_d = self.get_entry_float("lid_display_post_d", 0)

        target = str(target or "lid_display_window").strip().lower()
        margin = 1.0

        if target == "tilting_display_flap":
            # R9.3A2: drag widocznej klapki ruchomego TFT ograniczamy jej
            # pełnym obrysem mechanicznym, a nie samym małym oknem ekranu.
            panel_w = max(self.get_entry_float("tilting_display_panel_w", 0), pocket_w + 3.2, window_w, 1.0)
            panel_h = max(self.get_entry_float("tilting_display_panel_h", 0), pocket_h + 3.2, window_h, 1.0)
            min_x = -case_w / 2 + panel_w / 2 + margin
            max_x = case_w / 2 - panel_w / 2 - margin
            min_y = -case_l / 2 + panel_h / 2 + margin
            max_y = case_l / 2 - panel_h / 2 - margin
            if min_x > max_x:
                min_x = max_x = 0.0
            if min_y > max_y:
                min_y = max_y = 0.0
            return min_x, max_x, min_y, max_y

        if target == "lid_inside_tft_zero_pocket":
            # Z117: faktyczna kieszeń 0° jest znacznie większa od okna TFT.
            # Z116 ograniczał drag wymiarem okna, więc sama kuweta mogła
            # wyjechać poza LID mimo pozornie poprawnego clampu.
            elem_w = max(self.get_entry_float("lid_inside_tft_zero_outer_w", 56.8), 1.0)
            elem_h = max(self.get_entry_float("lid_inside_tft_zero_outer_h", 47.2), 1.0)
            min_x = -case_w / 2 + elem_w / 2 + margin
            max_x = case_w / 2 - elem_w / 2 - margin
            min_y = -case_l / 2 + elem_h / 2 + margin
            max_y = case_l / 2 - elem_h / 2 - margin
            if min_x > max_x:
                min_x = max_x = 0.0
            if min_y > max_y:
                min_y = max_y = 0.0
            return min_x, max_x, min_y, max_y

        if target == "lid_display_bezel":
            # Ramka wciskana ma własny obrys zewnętrzny; nie ograniczamy jej
            # rozmiarem samego światła wyświetlacza.
            elem_w = max(self.get_entry_float("lid_display_bezel_outer_w", window_w), 1.0)
            elem_h = max(self.get_entry_float("lid_display_bezel_outer_h", window_h), 1.0)
            min_x = -case_w / 2 + elem_w / 2 + margin
            max_x = case_w / 2 - elem_w / 2 - margin
            min_y = -case_l / 2 + elem_h / 2 + margin
            max_y = case_l / 2 - elem_h / 2 - margin
            if min_x > max_x:
                min_x = max_x = 0.0
            if min_y > max_y:
                min_y = max_y = 0.0
            return min_x, max_x, min_y, max_y

        if target == "lid_inside_usb_pocket":
            # Z60: lid_inside_usb_y nie jest środkiem prostokąta, tylko
            # płaszczyzną BACK wnęki. Jej footprint zajmuje Y od
            # (back_y - depth) do (back_y + wall), więc ma osobne granice.
            inner_w = max(self.get_entry_float("lid_inside_usb_inner_w", 21.0), 0.2)
            depth = max(self.get_entry_float("lid_inside_usb_depth", 15.5), 0.2)
            wall = max(self.get_entry_float("lid_inside_usb_wall", 1.4), 0.2)
            elem_w = inner_w + 2.0 * wall
            min_x = -case_w / 2 + elem_w / 2 + margin
            max_x = case_w / 2 - elem_w / 2 - margin
            min_y = -case_l / 2 + depth + margin
            max_y = case_l / 2 - wall - margin
            if min_x > max_x:
                min_x = max_x = 0.0
            if min_y > max_y:
                min_y = max_y = 0.0
            return min_x, max_x, min_y, max_y

        if target in ["lid_display_frame", "lid_display_clamp"]:
            elem_w = max(pocket_w, clamp_w, 1)
            elem_h = max(pocket_h, clamp_h, 1)
        elif target == "lid_display_posts":
            elem_w = max(screw_x + post_d, 1)
            elem_h = max(screw_y + post_d, 1)
        else:
            elem_w = max(window_w, 1)
            elem_h = max(window_h, 1)

        min_x = -case_w / 2 + elem_w / 2 + margin
        max_x = case_w / 2 - elem_w / 2 - margin
        min_y = -case_l / 2 + elem_h / 2 + margin
        max_y = case_l / 2 - elem_h / 2 - margin

        if min_x > max_x:
            min_x = max_x = 0.0
        if min_y > max_y:
            min_y = max_y = 0.0

        return min_x, max_x, min_y, max_y
    except Exception:
        return -9999.0, 9999.0, -9999.0, 9999.0

def _impl_get_panel_drag_bounds(self, side, panel_w, panel_h):
    """Zwraca zakres X/Z dla panelu, żeby nie wyjechał poza obudowę."""
    try:
        case_w = self.get_entry_float("case_w", 0)
        case_h = self.get_entry_float("case_h", 0)
        panel_w = float(panel_w)
        panel_h = float(panel_h)

        # Panel jest na ścianie front/back:
        # X musi zostać w szerokości obudowy,
        # Z musi zostać w wysokości dolnej części obudowy.
        min_x = -case_w / 2 + panel_w / 2
        max_x = case_w / 2 - panel_w / 2
        min_z = panel_h / 2
        max_z = case_h - panel_h / 2

        return min_x, max_x, min_z, max_z
    except Exception:
        return -999999, 999999, -999999, 999999

def _impl_apply_panel_preview_position(self, side, new_x, new_z, *, original_panel=None,
                                 original_holes=None, original_texts=None,
                                 refresh_lists=False):
    """W513: jedna ścieżka zmiany pozycji panelu FRONT/BACK.

    Ogranicza panel do obudowy, zapisuje pola X/Z i przesuwa elementy
    przypięte do panelu dokładnie o rzeczywisty delta X/Z. Kieszeń, szyny
    i belka pozostają niezależnymi elementami obudowy.
    """
    side = str(side or "front").strip().lower()
    if side not in ("front", "back"):
        return None
    if self.get_preview_panel_lock_enabled() or side in getattr(self, "preview_locked_panels", set()):
        return None

    base = original_panel if isinstance(original_panel, dict) else {}
    old_x = float(base.get("x", self.get_entry_float(f"{side}_panel_x", 0)))
    old_z = float(base.get("z", self.get_entry_float(f"{side}_panel_z", 0)))
    panel_w = float(base.get("w", self.get_entry_float(f"{side}_panel_w", 0)))
    panel_h = float(base.get("h", self.get_entry_float(f"{side}_panel_h", 0)))

    min_x, max_x, min_z, max_z = self.get_panel_drag_bounds(side, panel_w, panel_h)
    final_x = self.clamp_preview_value(self.snap_preview_value(new_x), min_x, max_x)
    final_z = self.clamp_preview_value(self.snap_preview_value(new_z), min_z, max_z)
    dx = float(final_x) - old_x
    dz = float(final_z) - old_z

    # W513: wpisanie dwóch pól Entry generuje trace/bind. Podczas drag nie
    # pozwalamy tym technicznym zdarzeniom uruchamiać dodatkowych renderów.
    self._panel_drag_entry_update_guard = True
    try:
        self.set_entry_value(f"{side}_panel_x", final_x)
        self.set_entry_value(f"{side}_panel_z", final_z)
    finally:
        self._panel_drag_entry_update_guard = False

    holes_to_move = original_holes if isinstance(original_holes, list) else []
    texts_to_move = original_texts if isinstance(original_texts, list) else []
    for hole_index, original_hole in holes_to_move:
        if 0 <= hole_index < len(self.holes):
            moved = dict(original_hole)
            moved["x"] = self.snap_preview_value(float(original_hole.get("x", 0)) + dx)
            moved["z"] = self.snap_preview_value(float(original_hole.get("z", 0)) + dz)
            self.holes[hole_index] = moved
    for text_index, original_text in texts_to_move:
        if 0 <= text_index < len(self.text_items):
            moved = dict(original_text)
            moved["x"] = self.snap_preview_value(float(original_text.get("x", 0)) + dx)
            moved["z"] = self.snap_preview_value(float(original_text.get("z", 0)) + dz)
            self.text_items[text_index] = moved

    if refresh_lists:
        try:
            self.refresh_holes_tree()
            self.refresh_texts_tree()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if hasattr(self, "preview_cache") and self.preview_cache is not None:
            self.preview_cache.invalidate(f"panel_{side}_moved")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.preview_selected_element = {"kind": "panel", "data": {"side": side}}
    return {"x": final_x, "z": final_z, "dx": dx, "dz": dz}

def _impl__flush_hole_drag_live_preview(self):
    """FIX278W1740U: rysuje najnowszą pozycję otworu podczas B1-Motion.

    Callback odroczony jest tylko klatką końcową ogranicznika FPS. Sam ruch
    myszy może wymusić wcześniejszą klatkę, dzięki czemu kolejka zdarzeń Motion
    nie blokuje graficznego przesuwania aż do ButtonRelease.
    """
    self._hole_drag_live_after_id = None
    try:
        self._hole_drag_live_last_render = time.perf_counter()
        if hasattr(self, "preview_cache") and self.preview_cache is not None:
            self.preview_cache.invalidate("hole_drag_live")
        self.draw_preview(reason="hole_drag_live", immediate=True)
    except Exception:
        try:
            self.preview_scheduler.flush(reason="hole_drag_live")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_schedule_hole_drag_live_preview(self, max_fps=30):
    """FIX278W1740U/W1744A: zgodny limiter przeciągania otworu.

    Od W1744A aktywny geometryczny drag korzysta z lokalnego overlay Canvas,
    więc historyczny pełny live-redraw jest wtedy celowo pomijany.
    """
    if bool(getattr(self, "_preview_geometry_drag_in_progress", False)):
        pending = getattr(self, "_hole_drag_live_after_id", None)
        if pending is not None:
            try:
                self.after_cancel(pending)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._hole_drag_live_after_id = None
        return None
    # Historyczna ścieżka W1740U pozostaje aktywna poza nowym trybem partial redraw.
    # Pierwsza klatka jest wykonywana synchronicznie, a dalsze są limitowane.
    try:
        fps = max(10.0, min(float(max_fps), 60.0))
    except Exception:
        fps = 30.0
    interval = 1.0 / fps
    now = time.perf_counter()
    last = float(getattr(self, "_hole_drag_live_last_render", 0.0) or 0.0)
    pending = getattr(self, "_hole_drag_live_after_id", None)

    # Otwór jest już zapisany w self.holes. Jawna invalidacja chroni klatki
    # pośrednie przed pominięciem przez cache podglądu.
    try:
        if hasattr(self, "preview_cache") and self.preview_cache is not None:
            self.preview_cache.invalidate("hole_drag_live")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    elapsed = max(0.0, now - last)
    if elapsed >= interval:
        if pending is not None:
            try:
                self.after_cancel(pending)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._hole_drag_live_after_id = None
        self._hole_drag_live_last_render = now
        try:
            return self.draw_preview(reason="hole_drag_live", immediate=True)
        except Exception:
            try:
                return self.preview_scheduler.flush(reason="hole_drag_live")
            except Exception:
                return None

    if pending is None:
        wait_ms = max(1, int(round((interval - elapsed) * 1000.0)))
        try:
            self._hole_drag_live_after_id = self.after(wait_ms, self._flush_hole_drag_live_preview)
        except Exception:
            self._hole_drag_live_after_id = None
            try:
                return self.draw_preview(reason="hole_drag_live", immediate=True)
            except Exception:
                return None
    return None


def _impl_finish_hole_drag_live_preview(self):
    """FIX278W1740U: kończy limiter i natychmiast rysuje pozycję końcową."""
    pending = getattr(self, "_hole_drag_live_after_id", None)
    if pending is not None:
        try:
            self.after_cancel(pending)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self._hole_drag_live_after_id = None
    self._hole_drag_live_last_render = time.perf_counter()
    try:
        if hasattr(self, "preview_cache") and self.preview_cache is not None:
            self.preview_cache.invalidate("hole_drag_finish")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        return self.draw_preview(reason="hole_drag_finish", immediate=True)
    except Exception:
        try:
            return self.preview_scheduler.flush(reason="hole_drag_finish")
        except Exception:
            return None


def _impl__flush_panel_drag_live_preview(self):
    """W513: wykonuje odroczone, wymuszone odświeżenie panelu podczas drag."""
    self._panel_drag_live_after_id = None
    try:
        self._panel_drag_live_last_render = time.perf_counter()
        self.draw_preview(reason="panel_drag_live", immediate=True)
    except Exception:
        try:
            self.preview_scheduler.flush(reason="panel_drag_live")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_schedule_panel_drag_live_preview(self, max_fps=28):
    """W513/W1744A: zgodny limiter panelu z partial redraw 2D."""
    if bool(getattr(self, "_preview_geometry_drag_in_progress", False)):
        pending = getattr(self, "_panel_drag_live_after_id", None)
        if pending is not None:
            try:
                self.after_cancel(pending)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._panel_drag_live_after_id = None
        return None
    # Historyczna ścieżka W513 pozostaje aktywna poza nowym trybem partial redraw.
    # Pierwszy ruch jest rysowany natychmiast, a kolejne są limitowane.
    try:
        fps = max(8.0, min(float(max_fps), 60.0))
    except Exception:
        fps = 28.0
    interval = 1.0 / fps
    now = time.perf_counter()
    last = float(getattr(self, "_panel_drag_live_last_render", 0.0) or 0.0)
    pending = getattr(self, "_panel_drag_live_after_id", None)

    if pending is None and (now - last) >= interval:
        self._panel_drag_live_last_render = now
        try:
            return self.draw_preview(reason="panel_drag_live", immediate=True)
        except Exception:
            return None

    if pending is None:
        wait_ms = max(1, int(round((interval - max(0.0, now - last)) * 1000.0)))
        try:
            self._panel_drag_live_after_id = self.after(wait_ms, self._flush_panel_drag_live_preview)
        except Exception:
            self._panel_drag_live_after_id = None
            return self.draw_preview(reason="panel_drag_live", immediate=True)
    return None

def _impl_finish_panel_drag_live_preview(self):
    """W513: kończy drag i natychmiast pokazuje ostateczną pozycję panelu."""
    pending = getattr(self, "_panel_drag_live_after_id", None)
    if pending is not None:
        try:
            self.after_cancel(pending)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self._panel_drag_live_after_id = None
    self._panel_drag_live_last_render = time.perf_counter()
    try:
        return self.draw_preview(reason="panel_drag_finish", immediate=True)
    except Exception:
        try:
            return self.preview_scheduler.flush(reason="panel_drag_finish")
        except Exception:
            return None

def _impl__flush_auto_view_drag_live_preview(self):
    """W515: rysuje najnowsze położenie rzutu ściany w układzie AUTO."""
    self._auto_view_drag_live_after_id = None
    try:
        self._auto_view_drag_live_last_render = time.perf_counter()
        self.draw_preview(reason="view_drag_live", immediate=True)
    except Exception:
        try:
            self.preview_scheduler.flush(reason="view_drag_live")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_schedule_auto_view_drag_live_preview(self, max_fps=32):
    """W515: płynne przeciąganie rzutów FRONT/BACK/LEFT/RIGHT w AUTO.

    Pierwszy ruch jest widoczny natychmiast. Następne zdarzenia Motion są
    scalane, ale zawsze renderują najnowszy offset zapisany w konfiguracji.
    """
    try:
        fps = max(10.0, min(float(max_fps), 60.0))
    except Exception:
        fps = 32.0
    interval = 1.0 / fps
    now = time.perf_counter()
    last = float(getattr(self, "_auto_view_drag_live_last_render", 0.0) or 0.0)
    pending = getattr(self, "_auto_view_drag_live_after_id", None)

    # Offset widoku jest częścią fingerprintu od W515, ale podczas drag
    # dodatkowo unieważniamy cache, aby nigdy nie zatrzymał klatki pośredniej.
    try:
        self.preview_cache.invalidate("auto_view_drag")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if pending is None and (now - last) >= interval:
        self._auto_view_drag_live_last_render = now
        return self.draw_preview(reason="view_drag_live", immediate=True)

    if pending is None:
        wait_ms = max(1, int(round((interval - max(0.0, now - last)) * 1000.0)))
        try:
            self._auto_view_drag_live_after_id = self.after(wait_ms, self._flush_auto_view_drag_live_preview)
        except Exception:
            self._auto_view_drag_live_after_id = None
            return self.draw_preview(reason="view_drag_live", immediate=True)
    return None

def _impl_finish_auto_view_drag_live_preview(self):
    """W515: końcowy, natychmiastowy render po puszczeniu rzutu ściany."""
    pending = getattr(self, "_auto_view_drag_live_after_id", None)
    if pending is not None:
        try:
            self.after_cancel(pending)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self._auto_view_drag_live_after_id = None
    self._auto_view_drag_live_last_render = time.perf_counter()
    try:
        self.preview_cache.invalidate("auto_view_drag_finish")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return self.draw_preview(reason="view_drag_finish", immediate=True)

def _impl_format_preview_value(self, value):
    """Format liczby do pól Entry po snapie / przeciąganiu."""
    try:
        return f"{float(value):.3f}".rstrip("0").rstrip(".")
    except Exception:
        return str(value)

def _impl_get_preview_view_offsets_config(self):
    """Zwraca zapisane przesunięcia pól podglądu: front/back/left/right/lid."""
    try:
        layout = self.get_window_layout_config()
        offsets = layout.get("preview_view_offsets")
        if not isinstance(offsets, dict):
            offsets = {}
            layout["preview_view_offsets"] = offsets
        for name in ["front", "back", "left", "right", "lid", "lid_inside", "case_bottom", "panel_front", "panel_back", "round_body", "edge_front_label", "edge_back_label"]:
            item = offsets.get(name)
            if not isinstance(item, dict):
                item = {"dx": 0.0, "dy": 0.0}
                offsets[name] = item
            item["dx"] = float(item.get("dx", 0.0) or 0.0)
            item["dy"] = float(item.get("dy", 0.0) or 0.0)
        return offsets
    except Exception as e:
        self.log_exception("get_preview_view_offsets_config", e)
        return {}

def _impl_reset_preview_view_offsets(self, redraw=True, save=True):
    """Resetuje ręcznie przesunięte rzuty podglądu.

    W513 pozwala użyć tej operacji jako części pełnego powrotu AUTO bez
    pośredniego zapisu i bez podwójnego renderowania.
    """
    try:
        layout = self.get_window_layout_config()
        layout["preview_view_offsets"] = {
            "front": {"dx": 0.0, "dy": 0.0},
            "back": {"dx": 0.0, "dy": 0.0},
            "left": {"dx": 0.0, "dy": 0.0},
            "right": {"dx": 0.0, "dy": 0.0},
            "lid": {"dx": 0.0, "dy": 0.0},
            "lid_inside": {"dx": 0.0, "dy": 0.0},
            "case_bottom": {"dx": 0.0, "dy": 0.0},
            "panel_front": {"dx": 0.0, "dy": 0.0},
            "panel_back": {"dx": 0.0, "dy": 0.0},
            "round_body": {"dx": 0.0, "dy": 0.0},
            "edge_front_label": {"dx": 0.0, "dy": 0.0},
            "edge_back_label": {"dx": 0.0, "dy": 0.0},
        }
        if save:
            self.save_app_config()
        if redraw:
            self.draw_preview(reason="reset_view_offsets", immediate=True)
        self.write_log("Podgląd: zresetowano pozycje wszystkich rzutów AUTO.")
    except Exception as e:
        self.log_exception("reset_preview_view_offsets", e)

def _impl_save_preview_view_offsets(self):
    """Zapisuje aktualne przesunięcia widoków podglądu."""
    try:
        self.get_preview_view_offsets_config()
        self.save_app_config()
    except Exception as e:
        self.log_exception("save_preview_view_offsets", e)

class DragSnapMixin:
    def get_preview_panel_lock_enabled(self):
            return _impl_get_preview_panel_lock_enabled(self.app)

    def get_preview_snap_enabled(self):
            return _impl_get_preview_snap_enabled(self.app)

    def get_preview_snap_step(self):
            return _impl_get_preview_snap_step(self.app)

    def snap_preview_value(self, value):
            return _impl_snap_preview_value(self.app, value)

    def clamp_preview_value(self, value, min_value, max_value):
            return _impl_clamp_preview_value(self.app, value, min_value, max_value)

    def get_display_drag_bounds(self, target='lid_display_window'):
            return _impl_get_display_drag_bounds(self.app, target)

    def get_panel_drag_bounds(self, side, panel_w, panel_h):
            return _impl_get_panel_drag_bounds(self.app, side, panel_w, panel_h)

    def apply_panel_preview_position(self, side, new_x, new_z, *, original_panel=None, original_holes=None, original_texts=None, refresh_lists=False):
            return _impl_apply_panel_preview_position(self.app, side, new_x, new_z, original_panel=original_panel, original_holes=original_holes, original_texts=original_texts, refresh_lists=refresh_lists)

    def _flush_hole_drag_live_preview(self):
            return _impl__flush_hole_drag_live_preview(self.app)

    def schedule_hole_drag_live_preview(self, max_fps=30):
            return _impl_schedule_hole_drag_live_preview(self.app, max_fps)

    def finish_hole_drag_live_preview(self):
            return _impl_finish_hole_drag_live_preview(self.app)

    def _flush_panel_drag_live_preview(self):
            return _impl__flush_panel_drag_live_preview(self.app)

    def schedule_panel_drag_live_preview(self, max_fps=28):
            return _impl_schedule_panel_drag_live_preview(self.app, max_fps)

    def finish_panel_drag_live_preview(self):
            return _impl_finish_panel_drag_live_preview(self.app)

    def _flush_auto_view_drag_live_preview(self):
            return _impl__flush_auto_view_drag_live_preview(self.app)

    def schedule_auto_view_drag_live_preview(self, max_fps=32):
            return _impl_schedule_auto_view_drag_live_preview(self.app, max_fps)

    def finish_auto_view_drag_live_preview(self):
            return _impl_finish_auto_view_drag_live_preview(self.app)

    def format_preview_value(self, value):
            return _impl_format_preview_value(self.app, value)

    def get_preview_view_offsets_config(self):
            return _impl_get_preview_view_offsets_config(self.app)

    def reset_preview_view_offsets(self, redraw=True, save=True):
            return _impl_reset_preview_view_offsets(self.app, redraw, save)

    def save_preview_view_offsets(self):
            return _impl_save_preview_view_offsets(self.app)
