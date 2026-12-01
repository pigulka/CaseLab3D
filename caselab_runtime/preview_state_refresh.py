# -*- coding: utf-8 -*-
"""FIX278W1540 — tryby, stan i odświeżanie podglądu.

Centralizuje projekcje, przekroje, AUTO, aktywną powierzchnię, cache,
scheduler oraz lekkie adaptery podglądu bez zmiany rendererów.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.ui_bridge import messagebox
from caselab_runtime.app_port import app_symbols
(
    parse_float,
    positive_number,
) = app_symbols(
    __name__,
    "parse_float",
    "positive_number",
)

def _impl_on_preview_ui_changed(self):
    """FIX239Q: wspólna obsługa zmian na stałym pasku podglądu."""
    try:
        self.save_app_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl__preview_projection_value(self):
    try:
        return str(self.main_preview_projection.get() or "auto").strip().lower()
    except Exception:
        return "auto"


def _impl__set_projection_if_available(self, value):
    try:
        if hasattr(self, "main_preview_projection"):
            current = str(self.main_preview_projection.get() or "auto").strip().lower()
            requested = str(value or "auto").strip().lower()
            if current != requested:
                try:
                    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
                    clear_partial_2d_drag_overlay = _runtime_ui_symbol("caselab_ui.preview.partial_2d_drag_overlay", "clear_partial_2d_drag_overlay")
                    clear_partial_2d_drag_overlay(self, reason=f"projection:{current}->{requested}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
                    clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
                    clear_live_mini3d_interaction(self, reason=f"projection:{current}->{requested}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.main_preview_projection.set(value)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_on_section_position_changed(self, value=None):
    """FIX261: odświeża techniczny przekrój po przesunięciu płaszczyzny cięcia."""
    try:
        v = float(self.section_position_var.get() if value is None else value)
        self.section_position_text_var.set(f"{v:.1f} mm")
    except Exception:
        return
    try:
        self.save_app_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_reset_section_position(self):
    try:
        self.section_position_var.set(0.0)
        self.section_position_text_var.set("0.0 mm")
        self.save_app_config()
        self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_open_section_position_control(self):
    """FIX278W3A: kompaktowe okno sterowania płaszczyzną przekroju."""
    try:
        existing = getattr(self, "_section_position_window", None)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_force()
            return
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    win = tk.Toplevel(self)
    self._section_position_window = win
    win.title("Pozycja przekroju")
    win.resizable(False, False)
    try:
        win.transient(self)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(
        body,
        text="Przesuń płaszczyznę przekroju X/Y",
        font=("Segoe UI", 9, "bold"),
    ).pack(anchor="w", pady=(0, 7))

    # Zakres jest korygowany przez draw_section_preview do rzeczywistego
    # rozmiaru obudowy. Początkowy zakres zachowuje zgodność starego paska.
    self.section_position_scale = ttk.Scale(
        body,
        from_=-100.0,
        to=100.0,
        variable=self.section_position_var,
        orient="horizontal",
        length=320,
        command=self.on_section_position_changed,
    )
    self.section_position_scale.pack(fill="x", pady=(0, 5))
    ttk.Label(
        body,
        textvariable=self.section_position_text_var,
        anchor="center",
        font=("Segoe UI", 9, "bold"),
    ).pack(fill="x", pady=(0, 8))

    buttons = ttk.Frame(body)
    buttons.pack(fill="x")
    ttk.Button(
        buttons, text="Wyzeruj", width=10,
        command=self.reset_section_position
    ).pack(side="left")
    ttk.Button(
        buttons, text="Zamknij", width=10,
        command=win.destroy
    ).pack(side="right")


def _impl_on_preview_projection_changed(self):
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_partial_2d_drag_overlay = _runtime_ui_symbol("caselab_ui.preview.partial_2d_drag_overlay", "clear_partial_2d_drag_overlay")
        clear_partial_2d_drag_overlay(self, reason="projection_combo")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        clear_live_mini3d_interaction = _runtime_ui_symbol("caselab_ui.preview.live_mini3d_interaction", "clear_live_mini3d_interaction")
        clear_live_mini3d_interaction(self, reason="projection_combo")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    """FIX239T: wybór rzutu synchronizuje pary TOP/SPÓD oraz LID/LID inside."""
    try:
        projection = self._preview_projection_value()
        bottom_values = ["spód", "spod", "case_bottom", "case bottom", "body bottom", "dno", "bottom inside", "bottom_inside", "spód inside", "spod inside"]
        lid_inside_values = ["lid inside", "lid_inside", "lid od środka", "lid od srodka", "pokrywka od środka", "pokrywka od srodka"]
        if hasattr(self, "show_body_bottom_preview"):
            self.show_body_bottom_preview.set(1 if projection in bottom_values else 0)
        if hasattr(self, "show_lid_inside_preview"):
            self.show_lid_inside_preview.set(1 if projection in lid_inside_values else 0)
        # FIX275K: jawny wybór rzutu TOP musi zawsze pokazać BODY.
        # Wcześniej zapamiętane wyłączenie warstwy Body powodowało pusty widok TOP.
        if projection == "top" and hasattr(self, "preview_visible_body_var"):
            self.preview_visible_body_var.set(1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.warn_projection_context_mismatch("kontekst", None, "zmiana rzutu")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.on_preview_ui_changed()


def _impl_on_preview_body_bottom_toggled(self):
    """FIX239T: Sp przełącza parę widoku body: TOP <-> SPÓD."""
    try:
        enabled = bool(self.show_body_bottom_preview.get()) if hasattr(self, "show_body_bottom_preview") else False
        if enabled:
            self._set_projection_if_available("spód")
            if hasattr(self, "preview_visible_body_var"):
                self.preview_visible_body_var.set(1)
        else:
            # Po wyłączeniu spodu wracamy na TOP, nie na AUTO.
            # Dzięki temu Body działa jak para: top/spód, tak jak Lid działa jako lid/lid inside.
            if self._preview_projection_value() in ["spód", "spod", "case_bottom", "case bottom", "body bottom", "dno"]:
                self._set_projection_if_available("top")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.on_preview_ui_changed()


def _impl_on_preview_lid_inside_toggled(self):
    """FIX239T: In przełącza parę widoku pokrywki: LID <-> LID inside."""
    try:
        enabled = bool(self.show_lid_inside_preview.get()) if hasattr(self, "show_lid_inside_preview") else False
        if enabled:
            self._set_projection_if_available("lid inside")
            if hasattr(self, "preview_visible_lid_var"):
                self.preview_visible_lid_var.set(1)
        else:
            if self._preview_projection_value() in ["lid inside", "lid_inside", "lid od środka", "lid od srodka", "pokrywka od środka", "pokrywka od srodka"]:
                self._set_projection_if_available("lid")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.on_preview_ui_changed()


def _impl_on_preview_auto_requested(self, event=None):
    """W513: powrót do głównego ekranu AUTO i dopasowanie całego modelu.

    Przycisk przywraca zbiorczy rzut AUTO, wyłącza pomocnicze widoki
    TOP/SPÓD i LID inside, zeruje zoom oraz przesunięcie kamery i ponownie
    dopasowuje model do dostępnego obszaru Canvas. Nie zmienia widoczności
    Body/Lid/FR/BK/L/R.
    """
    try:
        self._set_projection_if_available("auto")
        if hasattr(self, "show_body_bottom_preview"):
            self.show_body_bottom_preview.set(0)
        if hasattr(self, "show_lid_inside_preview"):
            self.show_lid_inside_preview.set(0)
        # Powrót do ekranu ma być pełny, a nie tylko zmianą projekcji.
        self.main_preview_zoom_factor = 1.0
        self.main_preview_pan_x = 0.0
        self.main_preview_pan_y = 0.0
        self.main_preview_pan_start = None
        # W513: AUTO oznacza także powrót ręcznie przesuniętych kafli/rzutów
        # FRONT/BACK/LEFT/RIGHT/LID do ich pozycji wyliczonych automatycznie.
        self.reset_preview_view_offsets(redraw=False, save=False)
        try:
            if hasattr(self, "preview_3d_angle_var"):
                self.preview_3d_angle_var.set(35.0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.update_main_preview_zoom_label()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.save_app_config()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self, "preview_cache") and self.preview_cache is not None:
                self.preview_cache.invalidate("auto_return_full_reset")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview(reason="auto_return_full_reset", immediate=True)
        self.write_log("Podgląd: AUTO — przywrócono cały model do ekranu.")
    except Exception as e:
        self.log_exception("on_preview_auto_requested", e)
    return "break" if event is not None else None


def _impl_active_projection_surface_wall(self):
    """FIX239X: zwraca powierzchnię edycji odpowiadającą aktualnemu rzutowi.

    Używane przez szybkie przyciski „aktywny rzut” w otworach i napisach.
    Rzut TOP/AUTO nie wskazuje jednoznacznej powierzchni dla otworu/napisu,
    więc zwracamy None i niczego nie przestawiamy przypadkiem.
    """
    try:
        value = self._preview_projection_value()
        aliases = {
            "front": "front",
            "front inside": "front_inside",
            "front_inside": "front_inside",
            "back": "back",
            "back inside": "back_inside",
            "back_inside": "back_inside",
            "left": "left",
            "left inside": "left_inside",
            "left_inside": "left_inside",
            "right": "right",
            "right inside": "right_inside",
            "right_inside": "right_inside",
            "panel front": "panel_front",
            "panel_front": "panel_front",
            "panel front inside": "panel_front",
            "panel_front_inside": "panel_front",
            "panel back": "panel_back",
            "panel_back": "panel_back",
            "panel back inside": "panel_back",
            "panel_back_inside": "panel_back",
            "lid": "lid",
            "pokrywka": "lid",
            "lid inside": "lid_inside",
            "lid_inside": "lid_inside",
            "lid od środka": "lid_inside",
            "lid od srodka": "lid_inside",
            "pokrywka od środka": "lid_inside",
            "pokrywka od srodka": "lid_inside",
            "spód": "bottom",
            "spod": "bottom",
            "dno": "bottom",
            "case_bottom": "bottom",
            "case bottom": "bottom",
            "body bottom": "bottom",
            "bottom body": "bottom",
            "bottom inside": "bottom_inside",
            "bottom_inside": "bottom_inside",
            "spód inside": "bottom_inside",
            "spod inside": "bottom_inside",
        }
        return aliases.get(value)
    except Exception:
        return None


def _impl_set_active_surface_from_projection(self):
    """FIX244B: ręcznie ustawia aktywną ścianę na podstawie aktualnego rzutu podglądu."""
    try:
        wall = self.active_projection_surface_wall()
        if not wall:
            try:
                self.write_log("Z rzutu: aktualny rzut AUTO/TOP nie wskazuje jednej ściany. Wybierz konkretny rzut.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                messagebox.showinfo(
                    "Z rzutu",
                    "Aktualny rzut nie wskazuje jednej ściany.\n\n"
                    "Wybierz np. front, back, left, right, spód, lid, lid inside, panel front albo panel back."
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
        self.set_active_surface_context(wall, refresh=True)
        try:
            self.write_log(f"Z rzutu: aktywna ściana ustawiona na {wall}.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        try:
            self.log_exception("set_active_surface_from_projection", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_set_hole_wall_to_active_projection(self):
    """FIX239X: ustawia otwór/preset na powierzchnię wynikającą z aktywnego rzutu."""
    wall = self.active_projection_surface_wall()
    if not wall:
        try:
            self.write_log("Aktywny rzut AUTO/TOP nie wskazuje jednoznacznej powierzchni otworu. Wybierz front/back/lid/lid inside/spód albo użyj przycisku powierzchni.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return
    self.set_hole_wall_to_surface(wall)


def _impl_set_text_wall_to_active_projection(self):
    """FIX239X: ustawia napis na powierzchnię wynikającą z aktywnego rzutu."""
    wall = self.active_projection_surface_wall()
    if not wall:
        try:
            self.write_log("Aktywny rzut AUTO/TOP nie wskazuje jednoznacznej powierzchni tekstu. Wybierz front/back/lid/lid inside/spód albo użyj przycisku powierzchni.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return
    self.set_text_wall_to_surface(wall)


def _impl_add_text_on_active_projection(self):
    """FIX239X: dodaje napis na powierzchni aktualnie wybranego rzutu."""
    wall = self.active_projection_surface_wall()
    if not wall:
        try:
            self.write_log("Nie dodano tekstu: aktywny rzut AUTO/TOP nie wskazuje jednej powierzchni. Wybierz konkretny rzut albo użyj Dodaj front/back/spód/LID.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return
    self.add_text_on_surface(wall)


def _impl__preview_cache_snapshot(self):
    """Zwraca stabilny stan wpływający na główny Canvas.

    Pełne dane projektu gwarantują bezpieczeństwo geometrii; osobno dodajemy
    stan kamery i widoczności, który nie zawsze jest częścią pliku projektu.
    """
    try:
        project = self.get_clean_project_params()
    except Exception:
        project = {
            "holes": list(getattr(self, "holes", []) or []),
            "texts": list(getattr(self, "text_items", []) or []),
            "constraints": list(getattr(self, "project_constraints", []) or []),
            "vars": {k: v.get() for k, v in getattr(self, "vars", {}).items() if hasattr(v, "get")},
        }
    def value(name, default=None):
        obj = getattr(self, name, None)
        try:
            return obj.get() if hasattr(obj, "get") else obj if obj is not None else default
        except Exception:
            return default
    return {
        "project": project,
        "view": {
            "projection": value("main_preview_projection", "auto"),
            "zoom": float(getattr(self, "main_preview_zoom_factor", 1.0) or 1.0),
            "pan_x": float(getattr(self, "main_preview_pan_x", 0.0) or 0.0),
            "pan_y": float(getattr(self, "main_preview_pan_y", 0.0) or 0.0),
            "section": value("section_position_var", 0.0),
            "angle_3d": value("preview_3d_angle_var", 35.0),
            "canvas_size": (
                int(getattr(getattr(self, "preview_canvas", None), "winfo_width", lambda: 0)()),
                int(getattr(getattr(self, "preview_canvas", None), "winfo_height", lambda: 0)()),
            ),
            # W515: położenia rzutów AUTO wpływają bezpośrednio na Canvas.
            # Wcześniej nie były częścią fingerprintu, więc cache pomijał
            # render podczas przeciągania FRONT/BACK/LEFT/RIGHT.
            "auto_view_offsets": {
                name: {
                    "dx": float((item or {}).get("dx", 0.0) or 0.0),
                    "dy": float((item or {}).get("dy", 0.0) or 0.0),
                }
                for name, item in self.get_preview_view_offsets_config().items()
            },
            # W1697A: przełączniki części widoku AUTO i legenda wpływają
            # bezpośrednio na zawartość Canvasu. Muszą należeć do fingerprintu
            # cache, inaczej pierwsze kliknięcie może zostać pominięte.
            "auto_part_visibility": {
                "legend": bool(value("preview_auto_legend_visible_var", 1)),
                "body": bool(value("preview_visible_body_var", 1)),
                "left": bool(value("preview_visible_left_var", 1)),
                "right": bool(value("preview_visible_right_var", 1)),
                "front": bool(value("preview_visible_front_var", 1)),
                "back": bool(value("preview_visible_back_var", 1)),
                "lid": bool(value("preview_visible_lid_var", 1)),
            },
        },
        # W514: zaznaczenie wpływa na obrys/highlight Canvas, więc musi być
        # częścią fingerprintu. W513 cache widział tę samą geometrię i
        # pomijał render aż do zmiany zoomu lub innego parametru widoku.
        "selection": {
            "primary": getattr(self, "preview_selected_element", None),
            "multi": list(getattr(self, "preview_multi_selection", []) or []),
            "hover_scad": bool(getattr(self, "preview_quick_scad_button_hover", False)),
        },
    }


def _impl_invalidate_preview_cache(self, reason="manual"):
    try:
        self.preview_cache.invalidate(str(reason or "manual"))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_schedule_preview_update(self, event=None, delay=220, live=True):
    """W450/W513: publikuje jedno scalone żądanie odświeżenia.

    W513 ignoruje techniczne zdarzenia Entry generowane podczas przeciągania
    panelu. Sama obsługa drag publikuje wtedy dokładnie jedno szybkie żądanie.
    """
    if bool(getattr(self, "_panel_drag_entry_update_guard", False)):
        return None
    # FIX278W1744A: podczas geometrycznego B1-Motion aktualizujemy wyłącznie
    # lokalny overlay Canvas. Trace pól Entry i bindy nie mogą w tym czasie
    # wstawić do schedulera kosztownego pełnego draw_preview().
    if bool(getattr(self, "_preview_geometry_drag_in_progress", False)):
        try:
            from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
            record_suppressed_full_redraw = _runtime_ui_symbol("caselab_ui.preview.partial_2d_drag_overlay", "record_suppressed_full_redraw")
            record_suppressed_full_redraw(self, "schedule_preview_update")
        except Exception:
            self._partial_2d_suppressed_full_redraws = int(
                getattr(self, "_partial_2d_suppressed_full_redraws", 0) or 0
            ) + 1
        return None
    try:
        follow_var = getattr(self, "lid_display_bezel_follow_window_var", None)
        if follow_var is not None and bool(follow_var.get()):
            self.sync_display_bezel_to_window(force=False)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    reason = "ui.bind"
    try:
        if event is not None:
            reason = f"ui.{getattr(event, 'type', 'event')}"
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # R9.2A / R9.0-002: lekki Mini3D ma reagować bezpośrednio na zmianę
    # pola/parametru, a nie dopiero jako efekt uboczny zakończonego redraw 2D.
    # Dzięki temu pominięcie lub scalenie renderu Canvas przez cache/scheduler
    # nie pozostawia WebGL ze starym stanem. Dokładny OpenSCAD nadal NIE jest
    # uruchamiany automatycznie — schedule_desktop_web_sync(force=False) zapisuje
    # tylko lekki payload WebGL. Podczas drag używany jest osobny kanał LIVE,
    # więc pełną synchronizację nadal tłumimy.
    try:
        hole_drag = bool(getattr(self, "_preview_hole_drag_in_progress", False))
        if not hole_drag:
            requested_delay = max(1, int(delay))
            mini_delay = max(20, min(120, requested_delay))
            web_delay = max(40, min(180, requested_delay + 40))
            if hasattr(self, "schedule_mini_3d_refresh"):
                self.schedule_mini_3d_refresh(mini_delay)
            if hasattr(self, "schedule_desktop_web_sync"):
                self.schedule_desktop_web_sync(web_delay, force=False)
    except Exception:
        # Podgląd 2D nie może być blokowany przez awarię lekkiego Mini3D.
        pass

    try:
        return self.reactive_ui.request_preview(
            reason=reason, delay=delay, live=live, immediate=False, source="CaseLabApp.schedule_preview_update"
        )
    except Exception:
        # Bardzo wczesny start lub awaryjna zgodność.
        return self.preview_scheduler.request(reason=reason)


def _impl_schedule_fast_preview_update(self, event=None):
    """FIX265C: szybkie, scalone odświeżanie podczas przeciągania na podglądzie."""
    return self.schedule_preview_update(event=event, delay=16, live=False)


def _impl_redraw_preview_scheduled(self):
    """FIX265C: rysuje podgląd z kolejki bez dodatkowego live-zapisu pól."""
    self._preview_after_id = None
    self.draw_preview()


def _impl_live_update_preview(self):
    """Odświeża podgląd.

    Domyślnie zaznaczony otwór nie jest zapisywany przy każdym znaku.
    Dzięki temu można spokojnie skasować starą współrzędną i wpisać nową.
    Zapis na żywo działa tylko po zaznaczeniu opcji:
    `Aktualizuj zaznaczony na żywo`.
    """
    if (
        hasattr(self, "live_edit_hole")
        and self.live_edit_hole.get()
        and not self._project_edit_is_locked()
        and self.editing_hole_index is not None
        and 0 <= self.editing_hole_index < len(self.holes)
    ):
        try:
            index = int(self.editing_hole_index)
            old_hole = dict(self.holes[index])
            edited_fields = self.read_hole_fields()

            # Z127: read_hole_fields() zawiera tylko pola formularza. Nie wolno
            # zastępować nimi całego słownika modelu, bo zniknęłyby _core_id,
            # group_id, provenance presetu, blokady i metadane shape-fit/wrap.
            from caselab_core.element_edit import merge_element_fields
            hole = merge_element_fields(old_hole, edited_fields, "hole")
            self.holes[index] = hole

            # Live-edit ma stosować te same reguły sztywnej grupy co jawny zapis.
            try:
                self.update_group_after_hole_field_edit(index, old_hole, hole)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # update_group_after_hole_field_edit() może podmienić słownik aktywnego
            # członu, dlatego identity zapamiętujemy dopiero po tej operacji.
            self.editing_hole_index = index
            try:
                self._remember_active_hole_identity(index)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.refresh_holes_tree()
            self.select_hole_index(index)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self._preview_after_id = None
    self.draw_preview()


def _impl__hole_from_current_fields_or_none(self):
    """Zwraca roboczy otwór z aktualnie wpisanych pól, aby podgląd pokazał go jeszcze przed dodaniem do listy."""
    try:
        name = self.hole_name.get().strip() or "otwor roboczy"
        wall_name = self.hole_wall.get()
        hole_type = self.hole_type.get() or "rect"
        if wall_name not in ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]:
            return None
        if hole_type not in ["rect", "rounded", "circle", "oval", "slot"]:
            return None

        hole = {
            "name": name + " *",
            "wall": wall_name,
            "type": hole_type,
            "feature_mode": self.get_hole_feature_mode_code(),
            "feature_depth": positive_number(self.hole_feature_depth.get() or "1", "Głębokość / wysokość") if hasattr(self, "hole_feature_depth") else 1.0,
            "radius": max(0, parse_float(self.hole_radius.get() or "0", "Promień narożnika")),
            "x": parse_float(self.hole_x.get() or "0", "X"),
            "y": parse_float(self.hole_y.get() or "0", "Y"),
            "z": parse_float(self.hole_z.get() or "0", "Z"),
            "w": positive_number(self.hole_w.get() or "1", "Szerokość"),
            "h": positive_number(self.hole_h.get() or "1", "Wysokość / długość"),
            "enabled": True,
            "_draft": True,
        }
        return self.clamp_hole_position(hole)
    except Exception:
        return None



def _impl_schedule_desktop_web_sync(self, delay=420, force=False):
    """Scal synchronizacje Mini 3D bez utraty żądań wymuszonych.

    Zwykłe odświeżenia mogą zastępować starsze zwykłe odświeżenia, ale raz
    zgłoszone ``force=True`` ma pierwszeństwo aż do wykonania callbacku. Dzięki
    temu pełna synchronizacja po kreatorze, wczytaniu projektu lub ręcznym
    odświeżeniu nie zostanie osłabiona przez późniejsze ``force=False``.
    """
    pending_force = bool(getattr(self, "_desktop_web_sync_pending_force", False))
    self._desktop_web_sync_pending_force = pending_force or bool(force)

    try:
        pending = getattr(self, "_desktop_web_sync_after_id", None)
        if pending is not None:
            self.after_cancel(pending)
            try:
                from caselab_core.performance_profiler import increment
                increment(self, "Mini 3D — odświeżenia scalone")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def run_sync():
        self._desktop_web_sync_after_id = None
        effective_force = bool(getattr(self, "_desktop_web_sync_pending_force", False))
        self._desktop_web_sync_pending_force = False
        try:
            if hasattr(self, "sync_desktop_web_viewer"):
                self.sync_desktop_web_viewer(force=effective_force)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    try:
        # Żądanie wymuszone wykonujemy szybciej, ale nadal w jednym callbacku.
        effective_delay = min(int(delay), 80) if self._desktop_web_sync_pending_force else int(delay)
        self._desktop_web_sync_after_id = self.after(max(1, effective_delay), run_sync)
        return self._desktop_web_sync_after_id
    except Exception:
        run_sync()
        return None

def _impl_draw_preview(self, reason="legacy", immediate=False):
    """Zgłasza odświeżenie podglądu do centralnego schedulera W340.

    Zachowuje zgodność ze starymi callbackami. ``immediate=True`` służy
    wyłącznie operacjom, które naprawdę wymagają gotowego Canvas przed
    powrotem z funkcji.

    """
    try:
        # FIX278W1711: Mini 3D ma własny debounce i nie blokuje technicznego Canvas 2D.
        try:
            # FIX278W1740B: ruch otworu odświeża wyłącznie techniczny Canvas 2D.
            # Synchronizacja lekkiego WebGL nastąpi raz po ButtonRelease, a dokładny
            # OpenSCAD wyłącznie po ręcznym „Odśwież 3D”.
            geometry_drag = bool(getattr(self, "_preview_geometry_drag_in_progress", False))
            hole_drag = bool(getattr(self, "_preview_hole_drag_in_progress", False))
            if not geometry_drag and not hole_drag:
                if hasattr(self, "schedule_mini_3d_refresh"):
                    self.schedule_mini_3d_refresh(120 if immediate else 360)
                    if hasattr(self, "sync_desktop_web_viewer"):
                        self.schedule_desktop_web_sync(160 if immediate else 420, force=False)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if immediate:
            return self.reactive_ui.request_preview(reason=str(reason or "immediate"), immediate=True, source="CaseLabApp.draw_preview")
        return self.reactive_ui.request_preview(reason=str(reason or "legacy"), source="CaseLabApp.draw_preview")
    except Exception:
        # Warstwa zgodności na bardzo wczesnym etapie startu aplikacji.
        return self._draw_preview_now()


def _impl_request_preview_refresh(self, reason="ui_change", immediate=False):
    return self.draw_preview(reason=reason, immediate=immediate)


def _impl__on_architecture_event(self, event):
    """Lekki adapter UI dla zdarzeń W390; nie uruchamia ciężkich operacji."""
    try:
        topic = str(getattr(event, "topic", ""))
        labels = {
            "holes.added": "Dodano elementy otworów",
            "project.saved": "Projekt zapisany",
            "project.loaded": "Projekt odczytany",
            "scad.generated": "Kod SCAD wygenerowany",
            "validation.project.completed": "Walidacja projektu zakończona",
            "validation.assembly.completed": "Walidacja złożenia zakończona",
        }
        label = labels.get(topic)
        if label and hasattr(self, "top_status_hint_var"):
            self.top_status_hint_var.set(label)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


class PreviewStateRefreshController:
    """Steruje trybem widoku i publikowaniem odświeżeń podglądu."""

    def __init__(self, app):
        self.app = app
        # R9.11C: symbole aplikacji wiąże jawny port (app_symbols w nagłówku).
        from caselab_runtime.app_port import ensure_app_symbols_bound

        ensure_app_symbols_bound(app)

    def on_preview_ui_changed(self):
        return _impl_on_preview_ui_changed(self.app)

    def _preview_projection_value(self):
        return _impl__preview_projection_value(self.app)

    def _set_projection_if_available(self, value):
        return _impl__set_projection_if_available(self.app, value)

    def on_section_position_changed(self, value=None):
        return _impl_on_section_position_changed(self.app, value)

    def reset_section_position(self):
        return _impl_reset_section_position(self.app)

    def open_section_position_control(self):
        return _impl_open_section_position_control(self.app)

    def on_preview_projection_changed(self):
        return _impl_on_preview_projection_changed(self.app)

    def on_preview_body_bottom_toggled(self):
        return _impl_on_preview_body_bottom_toggled(self.app)

    def on_preview_lid_inside_toggled(self):
        return _impl_on_preview_lid_inside_toggled(self.app)

    def on_preview_auto_requested(self, event=None):
        return _impl_on_preview_auto_requested(self.app, event)

    def active_projection_surface_wall(self):
        return _impl_active_projection_surface_wall(self.app)

    def set_active_surface_from_projection(self):
        return _impl_set_active_surface_from_projection(self.app)

    def set_hole_wall_to_active_projection(self):
        return _impl_set_hole_wall_to_active_projection(self.app)

    def set_text_wall_to_active_projection(self):
        return _impl_set_text_wall_to_active_projection(self.app)

    def add_text_on_active_projection(self):
        return _impl_add_text_on_active_projection(self.app)

    def _preview_cache_snapshot(self):
        return _impl__preview_cache_snapshot(self.app)

    def invalidate_preview_cache(self, reason='manual'):
        return _impl_invalidate_preview_cache(self.app, reason)

    def schedule_preview_update(self, event=None, delay=220, live=True):
        return _impl_schedule_preview_update(self.app, event, delay, live)

    def schedule_fast_preview_update(self, event=None):
        return _impl_schedule_fast_preview_update(self.app, event)

    def redraw_preview_scheduled(self):
        return _impl_redraw_preview_scheduled(self.app)

    def live_update_preview(self):
        return _impl_live_update_preview(self.app)

    def _hole_from_current_fields_or_none(self):
        return _impl__hole_from_current_fields_or_none(self.app)

    def schedule_desktop_web_sync(self, delay=420, force=False):
        return _impl_schedule_desktop_web_sync(self.app, delay, force)

    def draw_preview(self, reason='legacy', immediate=False):
        return _impl_draw_preview(self.app, reason, immediate)

    def request_preview_refresh(self, reason='ui_change', immediate=False):
        return _impl_request_preview_refresh(self.app, reason, immediate)

    def _on_architecture_event(self, event):
        return _impl__on_architecture_event(self.app, event)

    def _on_preview_canvas_configure(self, event=None):
        """Dopasowuje opis podglądu i odświeża rysunek po zmianie rozmiaru."""
        try:
            # R9.12: etykieta należy do aplikacji, nie do kontrolera.
            label = getattr(self.app, "preview_info_label", None)
            if label is not None and event is not None:
                label.configure(wraplength=min(max(event.width - 20, 420), 900))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.schedule_preview_update(event)

