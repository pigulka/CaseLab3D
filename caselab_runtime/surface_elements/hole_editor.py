# -*- coding: utf-8 -*-
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import traceback
from datetime import datetime
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

from caselab_core.hole_geometry_limits import corner_radius_exceeds_limit

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_geometry.hole_shapes import ALL_HOLE_SHAPES
from caselab_runtime.app_port import app_symbols
(
    parse_float,
    positive_number,
) = app_symbols(
    __name__,
    "parse_float",
    "positive_number",
)

class HoleEditorMixin:
    """W1640 — wydzielony fragment edytora powierzchniowego."""

    def apply_entry_values(self, values):
        for key, value in values.items():
            if key in self.entries:
                self.entries[key].delete(0, "end")
                self.entries[key].insert(0, value)

    def on_hole_type_changed(self, event=None):
        """Ułatwia edycję koła: dla circle pokazuje jedną wartość średnicy/promienia."""
        if not hasattr(self, "hole_type"):
            return

        # Z133: jawna zmiana typu rozpoczyna nowy kontekst wymiarów.
        # Przy wejściu w koło szerokość staje się średnicą, także po
        # prostokącie o nierównych bokach. Model zmieni dopiero zapis.
        self._circle_editor_diameter = None
        if hasattr(self, "circle_value"):
            self.circle_value.delete(0, "end")
        if self.hole_type.get() == "circle":
            try:
                diameter = positive_number(self.hole_w.get(), "Szerokość / średnica")
                self.set_circle_ui_from_diameter(diameter)
                self.hole_h.delete(0, "end")
                self.hole_h.insert(0, str(diameter))
            except ValueError:
                # Niepełna liczba podczas edycji pozostaje do poprawienia.
                pass
        self.schedule_preview_update()

    def get_circle_diameter_from_ui(self):
        """Zwraca średnicę koła na podstawie trybu średnica/promień."""
        # Z132: trzy pola opisują tę samą średnicę. Porównujemy je ze
        # stanem wczytanym do edytora, aby stare pole koła nie kasowało
        # zmiany szerokości/wysokości. Sam odczyt nie zmienia formularza.
        baseline = getattr(self, "_circle_editor_diameter", None)
        if isinstance(baseline, (int, float)):
            candidates = []
            for widget, label in ((self.hole_w, "Szerokość"),
                                  (self.hole_h, "Wysokość / długość")):
                value = positive_number(widget.get(), label)
                if not math.isclose(value, baseline, rel_tol=1e-9, abs_tol=1e-9):
                    candidates.append(value)
            if hasattr(self, "circle_value") and self.circle_value.get().strip():
                value = positive_number(self.circle_value.get(), "Wartość koła")
                if self.circle_mode.get() == "promień":
                    value *= 2
                if not math.isclose(value, baseline, rel_tol=1e-9, abs_tol=1e-9):
                    candidates.append(value)
            if candidates:
                diameter = candidates[0]
                if any(not math.isclose(v, diameter, rel_tol=1e-9, abs_tol=1e-9)
                       for v in candidates[1:]):
                    raise ValueError(
                        "Sprzeczne wymiary koła. Wpisz jednakową średnicę w zmienianych "
                        "polach szerokości i wysokości; w trybie promienia wpisz jej połowę."
                    )
                return diameter

        if hasattr(self, "circle_value") and self.circle_value.get().strip():
            value = positive_number(self.circle_value.get(), "Wartość koła")
            mode = self.circle_mode.get() if hasattr(self, "circle_mode") else "średnica"
            if mode == "promień":
                return value * 2
            return value

        # Zgodność wsteczna: jeśli nowe pole jest puste, używamy szerokości jako średnicy.
        return positive_number(self.hole_w.get(), "Szerokość / średnica")

    def set_circle_ui_from_diameter(self, diameter):
        """Ustawia pola dla koła w trybie średnicy."""
        self._circle_editor_diameter = float(diameter)
        if hasattr(self, "circle_mode"):
            self.circle_mode.set("średnica")
        if hasattr(self, "circle_value"):
            self.circle_value.delete(0, "end")
            self.circle_value.insert(0, str(diameter))

    def get_hole_feature_mode_code(self):
        """Zwraca kod trybu elementu: cut / recess / raised."""
        try:
            txt = str(self.hole_feature_mode.get()).strip().lower()
        except Exception:
            txt = "otwór na wylot"

        if "wgł" in txt:
            return "recess"
        if "wyp" in txt:
            return "raised"
        return "cut"

    def set_hole_feature_mode_from_code(self, code):
        """Ustawia combobox trybu elementu na podstawie kodu."""
        if not hasattr(self, "hole_feature_mode"):
            return
        code = str(code or "cut").strip().lower()
        if code == "recess":
            self.hole_feature_mode.set("wgłębienie")
        elif code == "raised":
            self.hole_feature_mode.set("wypukłe")
        else:
            self.hole_feature_mode.set("otwór na wylot")

    def clamp_hole_position(self, hole):
        """Zabezpiecza pozycję otworu przed wartościami spoza obudowy.

        FIX135:
        Przy niektórych operacjach podglądu/presetów otwór na ścianie back
        mógł dostać w polu Z wartość pikselową z Canvas, np. -403.
        Taki otwór był widoczny tylko jako znacznik na body top, a znikał z widoku back.
        """
        try:
            item = dict(hole or {})
            wall = str(item.get("wall", "front")).strip().lower()
            item["wall"] = wall if wall in ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"] else "front"

            case_h = max(float(self.get_entry_float("case_h", 0)), 0.0)
            if item["wall"] in ["front", "back", "left", "right", "panel_front", "panel_back"]:
                z = float(item.get("z", 0))
                if case_h > 0:
                    z = max(0.0, min(z, case_h))
                else:
                    z = max(0.0, z)
                item["z"] = self.snap_preview_value(z) if hasattr(self, "preview_snap_enabled") else z
            return item
        except Exception:
            return dict(hole or {})

    def repair_all_hole_positions(self):
        """Naprawia zapisane otwory z niepoprawnym Z, bez zmiany poprawnych elementów."""
        try:
            changed = False
            repaired = []
            for hole in getattr(self, "holes", []):
                fixed = self.clamp_hole_position(hole)
                if fixed.get("z") != hole.get("z"):
                    changed = True
                repaired.append(fixed)
            if changed:
                self.project_core.replace_holes(repaired, modified=False)
                try:
                    self.refresh_holes_tree()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.write_log("FIX135: skorygowano pozycję Z otworów poza zakresem obudowy.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            self.log_exception("repair_all_hole_positions", e)

    def read_hole_fields(self):
        """Pobiera dane otworu z pól edycji."""
        hole = {
            "name": self.hole_name.get().strip() or "otwor",
            "wall": self.hole_wall.get(),
            "type": self.hole_type.get() or "rect",
            "feature_mode": self.get_hole_feature_mode_code(),
            "feature_depth": positive_number(self.hole_feature_depth.get() or "1", "Głębokość / wysokość"),
            "panel_feature_side": (
                str(self.hole_panel_side.get() or "outside").strip().lower()
                if hasattr(self, "hole_panel_side") else "outside"
            ),
            "radius": parse_float(self.hole_radius.get() or "0", "Promień narożnika"),
            "x": parse_float(self.hole_x.get(), "X"),
            "y": parse_float(self.hole_y.get(), "Y"),
            "z": parse_float(self.hole_z.get(), "Z"),
            "w": positive_number(self.hole_w.get(), "Szerokość"),
            "h": positive_number(self.hole_h.get(), "Wysokość / długość"),
            "enabled": True,
        }

        if hole["type"] == "circle":
            diameter = self.get_circle_diameter_from_ui()
            hole["w"] = diameter
            hole["h"] = diameter
            hole["radius"] = 0

        if hole["wall"] not in ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]:
            raise ValueError("Wybierz ścianę otworu.")
        if hole["type"] not in ALL_HOLE_SHAPES:
            raise ValueError("Wybierz poprawny typ otworu z listy.")
        if hole["radius"] < 0:
            raise ValueError("Promień narożnika nie może być ujemny.")
        # FIX278W1745A1: R == min(W,H)/2 jest poprawną geometrią szczeliny/kapsuły.
        # Odrzucamy dopiero wartości rzeczywiście większe od połowy; mała tolerancja
        # chroni przed artefaktami zapisu liczb zmiennoprzecinkowych.
        if hole["type"] == "rounded" and corner_radius_exceeds_limit(
            hole["radius"], hole["w"], hole["h"]
        ):
            raise ValueError("Promień narożnika nie może być większy niż połowa mniejszego wymiaru otworu.")
        if hole.get("panel_feature_side") not in ["outside", "inside"]:
            hole["panel_feature_side"] = "outside"

        return self.clamp_hole_position(hole)

    def set_hole_fields(self, hole):
        """Wpisuje dane istniejącego otworu do pól edycji."""
        # Z130: ładowanie formularza ma pokazać dokładny stan modelu/migawki.
        # Clamp należy do zatwierdzania edycji, nie do odczytu zaznaczenia.
        self.hole_name.delete(0, "end")
        self.hole_name.insert(0, str(hole.get("name", "")))

        self.hole_wall.set(hole.get("wall", "front"))
        self.hole_type.set(hole.get("type", "rect"))
        self.set_hole_feature_mode_from_code(hole.get("feature_mode", "cut"))
        if hasattr(self, "hole_panel_side"):
            side = str(hole.get("panel_feature_side", "outside") or "outside").strip().lower()
            self.hole_panel_side.set(side if side in ["outside", "inside"] else "outside")

        if hasattr(self, "hole_feature_depth"):
            self.hole_feature_depth.delete(0, "end")
            self.hole_feature_depth.insert(0, str(hole.get("feature_depth", hole.get("depth", 1.0))))

        for widget, key in [
            (self.hole_x, "x"),
            (self.hole_y, "y"),
            (self.hole_z, "z"),
            (self.hole_w, "w"),
            (self.hole_h, "h"),
            (self.hole_radius, "radius"),
        ]:
            widget.delete(0, "end")
            widget.insert(0, str(hole.get(key, 0)))

        if hole.get("type") == "circle":
            self.set_circle_ui_from_diameter(hole.get("w", 0))
        elif hasattr(self, "circle_value"):
            self._circle_editor_diameter = None
            self.circle_value.delete(0, "end")


    def update_hole_editor_context(self):
        """W1734: aktualizuje status i główną akcję edytora otworów."""
        index = getattr(self, "editing_hole_index", None)
        try:
            index = int(index) if index is not None else None
        except Exception:
            index = None
        editing = index is not None and 0 <= index < len(getattr(self, "holes", []))

        if editing:
            hole = self.holes[index]
            name = str(hole.get("name", "otwór") or "otwór")
            wall = str(hole.get("wall", "") or "")
            text = f"EDYCJA OTWORU #{index + 1} — {name} / {wall}"
            primary = "✓ Zapisz zmiany zaznaczonego"
        else:
            try:
                wall = str(self.hole_wall.get() or "front")
            except Exception:
                wall = "front"
            text = f"NOWY OTWÓR — docelowa ściana: {wall}"
            primary = "＋ Dodaj nowy otwór"

        try:
            self.hole_editor_context_var.set(text)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.hole_primary_action_button.configure(text=primary)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            wall_now = str(self.hole_wall.get() or "front")
            self.hole_target_wall_var.set(f"Docelowa powierzchnia 2D: {wall_now.upper()}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.hole_add_as_new_button.configure(state=("normal" if editing else "disabled"))
            self.hole_cancel_edit_button.configure(state=("normal" if editing else "disabled"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # W1735C: czytelny status aktywnego celu przesuwania.
        try:
            status_var = getattr(self, "hole_move_status_var", None)
            if status_var is not None:
                if editing:
                    hole = self.holes[index]
                    wall_code = str(hole.get("wall", "front") or "front").lower()
                    if wall_code in ("front", "back"):
                        coords = f"X={float(hole.get('x', 0)):.2f}, Z={float(hole.get('z', 0)):.2f}"
                    elif wall_code in ("left", "right"):
                        coords = f"Y={float(hole.get('y', 0)):.2f}, Z={float(hole.get('z', 0)):.2f}"
                    else:
                        coords = f"X={float(hole.get('x', 0)):.2f}, Y={float(hole.get('y', 0)):.2f}"
                    if bool(self.preview_snap_enabled.get()):
                        raw_step = str(self.preview_snap_step.get()).replace(",", ".").strip() or "1"
                        step = float(raw_step)
                        step_text = (f"{step:.3f}").rstrip("0").rstrip(".").replace(".", ",") + " mm"
                    else:
                        step_text = "płynnie"
                    status_var.set(
                        f"Aktywny #{index + 1}: {wall_code.upper()} | {coords} | krok {step_text} | strzałki gotowe"
                    )
                else:
                    status_var.set(
                        "Sterowanie: wybierz otwór — strzałki przesuwają zgodnie z wybranym krokiem"
                    )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def execute_hole_primary_action(self):
        """W1734: główna akcja zależna od kontekstu edytora."""
        index = getattr(self, "editing_hole_index", None)
        try:
            index = int(index) if index is not None else None
        except Exception:
            index = None
        if index is not None and 0 <= index < len(getattr(self, "holes", [])):
            return self.update_selected_hole()
        return self.add_hole()

    def focus_hole_from_list_in_2d(self, index):
        """Z118: lista otworów -> właściwy rzut 2D -> zaznaczony otwór.

        Pojedyncze kliknięcie w Treeview ma zachowywać się jak wybór obiektu
        bezpośrednio na Canvas: ustawia pojedyncze zaznaczenie CAD, przełącza
        projekcję na powierzchnię otworu i oddaje fokus podglądowi. Nie zmienia
        filtra listy, dzięki czemu w trybie ``all`` użytkownik może dalej
        przechodzić kolejno między otworami z różnych ścian.
        """
        try:
            index = int(index)
        except Exception:
            return False
        if index < 0 or index >= len(getattr(self, "holes", [])):
            return False

        hole = self.holes[index]
        wall = self.normalize_text_wall_name(hole.get("wall", ""))

        # Lista obsługuje wielozaznaczenie do operacji grupowych, ale aktywny
        # wiersz nawigacyjny jest pojedynczym celem Canvas/strzałek. Czyścimy
        # niezależną grupę utworzoną wcześniej bezpośrednio na Canvas, aby nie
        # mieszać dwóch różnych źródeł zaznaczenia.
        try:
            self.clear_preview_multi_selection()
        except Exception:
            try:
                self.preview_multi_selection = []
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
        self._preview_arrow_capture_active = True
        self._preview_arrow_capture_selection = {"kind": "hole", "data": {"index": index}}

        # Używamy istniejącej, wspólnej mapy powierzchnia -> projekcja. Obsługuje
        # również LID INSIDE, BOTTOM INSIDE i pseudo-panele FRONT/BACK.
        if wall:
            try:
                self.apply_text_surface_preview_mode(wall)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            self.write_log(
                f"Lista otworów -> 2D: #{index + 1} "
                f"{hole.get('name', '')} / {wall or hole.get('wall', '')}"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            self.after_idle(self.preview_canvas.focus_set)
        except Exception:
            try:
                self.preview_canvas.focus_set()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True


    def get_active_hole_index(self):
        """Z122: zwraca aktywny indeks otworu spójny z Treeview i formularzem.

        Przy ``selectmode=extended`` ``selection()[0]`` nie oznacza ostatnio
        klikniętego wiersza. Najpierw używamy focus() (aktywny wiersz), potem
        kontekstu ``editing_hole_index`` i dopiero na końcu pojedynczego wyboru.
        """
        tree = getattr(self, "holes_tree", None)
        if tree is None:
            return None
        try:
            selected = tuple(tree.selection() or ())
        except Exception:
            selected = ()
        try:
            focused = str(tree.focus() or "")
        except Exception:
            focused = ""
        if focused and focused in selected:
            try:
                idx = int(focused)
                if 0 <= idx < len(getattr(self, "holes", [])):
                    return idx
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        editing = getattr(self, "editing_hole_index", None)
        try:
            editing = int(editing) if editing is not None else None
        except Exception:
            editing = None
        if editing is not None and 0 <= editing < len(getattr(self, "holes", [])):
            if not selected or str(editing) in selected:
                return editing
        if len(selected) == 1:
            try:
                idx = int(selected[0])
                if 0 <= idx < len(getattr(self, "holes", [])):
                    return idx
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def on_hole_selected(self, event=None):
        """Po zaznaczeniu otworu na liście przechodzi do jego rzutu 2D i edycji.

        Z118: pojedynczy klik w wiersz ustawia zaznaczenie CAD i właściwą
        projekcję 2D dla powierzchni wybranego otworu.

        FIX278W303: blokada ponownego wejścia usuwa pętlę zdarzeń Treeview.
        Poprzednio callback ponownie wykonywał ``select_hole_index(index)``,
        co na części systemów generowało następne ``<<TreeviewSelect>>`` i
        wielokrotnie uruchamiało kosztowny ``draw_preview()``.
        """
        if getattr(self, "_suppress_hole_select", False):
            return
        if getattr(self, "_handling_hole_selection", False):
            return

        index = self.get_active_hole_index()
        if index is None:
            return

        self._handling_hole_selection = True
        try:
            if not self.guard_pending_editors_before_selection_change("hole", index, parent=self):
                return

            # Nie zaznaczamy ponownie aktywnego wiersza. Treeview już przekazał
            # prawidłowy indeks i ponowne selection_set() może wywołać pętlę.
            self.editing_hole_index = index
            self._remember_active_hole_identity(index)
            # Z120: samo zaznaczenie wiersza jest operacją wyłącznie nawigacyjną.
            # Nie wolno tu naprawiać/clampować modelu, bo zwykły klik nie ma
            # historii Undo i nie może po cichu zmieniać współrzędnych projektu.
            # Walidacja/clamp pozostaje w jawnych ścieżkach Aktualizuj/Napraw.
            selected_hole = self.holes[index]
            self.set_hole_fields(selected_hole)
            self.update_hole_editor_context()

            # Z118: wybór w tabeli jest jednocześnie nawigacją do rzutu 2D
            # oraz zaznaczeniem tego samego obiektu na Canvas.
            self.focus_hole_from_list_in_2d(index)

            if hasattr(self, "preview_draft_hole"):
                self.preview_draft_hole.set(0)
            self.reset_hole_preset_to_custom()
            # Jedno odświeżenie po zakończeniu callbacku, zamiast rysowania
            # synchronicznego wewnątrz zdarzenia zaznaczenia.
            try:
                self.after_idle(self.schedule_preview_update)
            except Exception:
                self.schedule_preview_update()
            self.refresh_hole_info_panel()
            self.update_context_highlight()
            # FIX278W1734I: kliknięcie wiersza listy wybiera otwór, ale nie może
            # pozostawić fokusu w Treeview, bo jego klasowe bindy przejmują
            # strzałki przed globalnym ruchem CAD. Po obsłużeniu wyboru fokus
            # wraca do Canvas. Pola Entry nadal zachowują własne strzałki.
            try:
                self.after_idle(self.preview_canvas.focus_set)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        finally:
            self._handling_hole_selection = False

    def on_hole_wall_combobox_changed(self, event=None):
        """FIX270T: natychmiast zapamiętuje zmianę front/back/panel_front/panel_back.

        Dotyczy wyłącznie aktualnie zaznaczonego otworu. Gdy otwór należy do
        presetu złożonego (np. DB9 ze śrubami), cała grupa otrzymuje tę samą
        powierzchnię. Dla pustego formularza zmiana nadal działa tylko jako
        wybór miejsca dla nowego otworu.
        """
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (on hole wall combobox changed).")
            return
        try:
            self.refresh_smart_xyz_tooltips()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        index = self.get_active_hole_index()

        if index is None or not (0 <= index < len(self.holes)):
            self.update_hole_editor_context()
            try:
                self.apply_text_surface_preview_mode(self.hole_wall.get())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.schedule_preview_update(event=event, delay=30, live=False)
            except Exception:
                self.draw_preview()
            return

        try:
            new_wall = self.normalize_text_wall_name(self.hole_wall.get())
            allowed = ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]
            if new_wall not in allowed:
                return
            old_hole = dict(self.holes[index])
            old_wall = str(old_hole.get("wall", "") or "front")
            if old_wall == new_wall:
                self.update_hole_editor_context()
                return

            # FIX278W1735: zmiana powierzchni istniejącego otworu jest operacją
            # konstrukcyjną, bo zmienia aktywne osie i zeruje jedną współrzędną.
            # Wymagamy jawnego potwierdzenia, aby przypadkowe kliknięcie listy
            # powierzchni nie przeniosło otworu na inną ścianę.
            try:
                accepted = messagebox.askyesno(
                    "Zmiana ściany otworu",
                    f"Przenieść zaznaczony otwór z {old_wall.upper()} na {new_wall.upper()}?\n\n"
                    "Pozycja zostanie dopasowana do osi nowej ściany.",
                    parent=self,
                )
            except Exception:
                accepted = False
            if not accepted:
                self.hole_wall.set(old_wall)
                try:
                    self.apply_text_surface_preview_mode(old_wall)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.update_hole_editor_context()
                try:
                    self.schedule_preview_update(event=event, delay=0, live=False)
                except Exception:
                    self.draw_preview()
                return

            self.push_undo_state(f"przypisanie otworu do {new_wall}")
            changed_hole = dict(old_hole)
            changed_hole["wall"] = new_wall
            if new_wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                changed_hole["y"] = 0
            elif new_wall in ["left", "left_inside", "right", "right_inside"]:
                changed_hole["x"] = 0
            elif new_wall in ["bottom", "bottom_inside", "lid", "lid_inside"]:
                changed_hole["z"] = 0
            changed_hole = self.clamp_hole_position(changed_hole)
            self.holes[index] = changed_hole
            moved = self.update_group_after_hole_field_edit(index, old_hole, changed_hole)
            self.editing_hole_index = index
            self.refresh_holes_tree()
            self.select_hole_index(index)
            self.set_hole_fields(self.holes[index])
            self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
            try:
                self._activate_hole_keyboard_target([index])
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.apply_text_surface_preview_mode(new_wall)
            self.update_hole_editor_context()
            # R9.8C: legacy wall-change mutates holes directly; close constraints
            # here at the user-action boundary instead of relying on render().
            self.project_controller.normalize_after_geometry_mutation(
                self, source="hole_wall_change"
            )
            self.draw_preview()
            if moved:
                self.write_log(f"FIX270T: zapamiętano powierzchnię {new_wall} dla grupy '{changed_hole.get('group_name', changed_hole.get('name', ''))}' ({moved + 1} elem.).")
            else:
                self.write_log(f"FIX270T: zapamiętano powierzchnię {new_wall} dla otworu '{changed_hole.get('name', '')}'.")
        except Exception as e:
            self.log_exception("on_hole_wall_combobox_changed", e)

    def update_selected_hole(self):
        """Ręcznie aktualizuje zaznaczony otwór danymi z pól edycji."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (update selected hole).")
            return
        index = self.get_active_hole_index()
        if index is None:
            self.write_log("Nie zaznaczono aktywnego otworu do aktualizacji.")
            return

        if index < 0 or index >= len(self.holes):
            self.write_log("Nieprawidłowy indeks otworu do aktualizacji.")
            return

        # W1734: nie nadpisuj innego elementu, gdy zaznaczenie i kontekst edycji się rozjechały.
        editing_index = getattr(self, "editing_hole_index", None)
        if editing_index is not None and int(editing_index) != int(index):
            messagebox.showwarning(
                "Zmiana zaznaczenia",
                "Aktywny formularz dotyczy innego otworu. Zaznacz element ponownie albo anuluj edycję.",
                parent=self,
            )
            return

        try:
            from caselab_core.element_edit import merge_element_fields
            hole = merge_element_fields(self.holes[index], self.read_hole_fields(), "hole")
            # Z132: błędny formularz nie tworzy pustego kroku Cofnij.
            self.push_undo_state("aktualizacja otworu")
            self.warn_surface_context_mismatch("otwór", hole.get("wall", ""), "holes_surface_filter_var", "aktualizacja")
            self.warn_projection_context_mismatch("otwór", hole.get("wall", ""), "aktualizacja")
        except Exception as e:
            messagebox.showerror("Błąd otworu", str(e))
            return

        old_hole = dict(self.holes[index])
        self.holes[index] = hole
        moved_in_group = self.update_group_after_hole_field_edit(index, old_hole, hole)
        # Z132: od razu pokaż zapisany wymiar we wszystkich polach koła.
        self.set_hole_fields(self.holes[index])
        self.editing_hole_index = index
        self.refresh_holes_tree()
        self.select_hole_index(index)
        try:
            self._activate_hole_keyboard_target([index])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.update_hole_editor_context()

        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)

        self.reset_hole_preset_to_custom()
        # R9.8C: ręczna edycja pojedynczego otworu może nadal korzystać z
        # legacy listy. Więzy domykamy jawnie po zatwierdzeniu formularza.
        self.project_controller.normalize_after_geometry_mutation(
            self, source="hole_update"
        )
        self.draw_preview()
        if moved_in_group:
            self.write_log(f"Zaktualizowano grupę otworów: {hole.get('group_name', hole['name'])} / {hole['wall']} ({moved_in_group + 1} elem.)")
        else:
            self.write_log(f"Zaktualizowano otwór: {hole['name']} / {hole['wall']}")
        self.log_hole_operation_details("zaktualizowano", hole)
        self.warn_operation_can_be_undone("zaktualizowano otwór", f"{hole.get('name', '')} / {hole.get('wall', '')}")

    def _clear_active_hole_selection_state(self):
        """Z124: atomowo czyści aktywny otwór we wszystkich warstwach UI.

        Czyścimy formularz/listę, Canvas, capture strzałek i stabilną tożsamość.
        Dzięki temu po Delete/Anuluj/zmianie projektu późniejszy refresh listy
        nie może wskrzesić starego otworu pod nowym indeksem.
        """
        self.editing_hole_index = None
        self._active_hole_identity = None
        try:
            selected = getattr(self, "preview_selected_element", None)
            if isinstance(selected, dict) and str(selected.get("kind", "")) == "hole":
                self.preview_selected_element = None
        except Exception:
            self.preview_selected_element = None
        try:
            capture = getattr(self, "_preview_arrow_capture_selection", None)
            if isinstance(capture, dict) and str(capture.get("kind", "")) == "hole":
                self._preview_arrow_capture_selection = None
                self._preview_arrow_capture_active = False
        except Exception:
            self._preview_arrow_capture_selection = None
            self._preview_arrow_capture_active = False
        try:
            self.clear_preview_multi_selection()
        except Exception:
            try:
                self.preview_multi_selection = []
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.holes_tree.selection_remove(self.holes_tree.selection())
            self.holes_tree.focus("")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def cancel_hole_edit(self):
        """Kończy edycję zaznaczonego otworu bez zmian."""
        self._clear_active_hole_selection_state()
        self.update_hole_editor_context()
        self.draw_preview()
        self.refresh_hole_info_panel()
        self.update_context_highlight()
        self.write_log("Anulowano edycję otworu.")

    def select_hole_index(self, index):
        """Z126: zaznacza tylko rzeczywiście widoczny wiersz Treeview.

        Stabilna tożsamość jest zapamiętywana dopiero po potwierdzeniu, że IID
        istnieje w aktualnie przefiltrowanej tabeli. Dzięki temu wywołanie tej
        funkcji po ``refresh_holes_tree()`` nie może wskrzesić otworu ukrytego
        filtrem ani przeniesionego właśnie na inną powierzchnię.
        """
        if not hasattr(self, "holes_tree"):
            return False
        iid = str(index)
        try:
            if not self.holes_tree.exists(iid):
                return False

            # Dopiero widoczny wiersz może przejąć stabilną tożsamość.
            self._remember_active_hole_identity(index)
            self._suppress_hole_select = True
            self.holes_tree.selection_set(iid)
            self.holes_tree.focus(iid)
            try:
                self.holes_tree.see(iid)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            token = int(getattr(self, "_hole_select_release_token", 0) or 0) + 1
            self._hole_select_release_token = token

            def release_selection_guard(expected_token=token):
                if int(getattr(self, "_hole_select_release_token", 0) or 0) == expected_token:
                    self._suppress_hole_select = False

            try:
                self.after_idle(release_selection_guard)
            except Exception:
                self._suppress_hole_select = False
            return True
        except Exception:
            self._suppress_hole_select = False
            return False

    def select_text_index(self, index):
        """Zaznacza tekst w tabeli bez uruchamiania kosztownego callbacku.

        FIX278W1705E: ``Treeview.selection_set`` może dostarczyć
        ``<<TreeviewSelect>>`` dopiero w kolejnej iteracji Tkinter. Podczas
        przeciągania lub ruchu strzałkami prowadziło to do lawiny ponownych
        renderów i pozornego zawieszenia programu. Blokada pozostaje aktywna
        do chwili opróżnienia bieżącej kolejki zdarzeń.
        """
        try:
            if not hasattr(self, "texts_tree"):
                return
            iid = str(index)
            if not self.texts_tree.exists(iid):
                return

            self._suppress_text_select = True
            self.texts_tree.selection_set(iid)
            self.texts_tree.focus(iid)
            try:
                self.texts_tree.see(iid)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            token = int(getattr(self, "_text_select_release_token", 0) or 0) + 1
            self._text_select_release_token = token

            def release_selection_guard(expected_token=token):
                if int(getattr(self, "_text_select_release_token", 0) or 0) == expected_token:
                    self._suppress_text_select = False

            try:
                self.after_idle(release_selection_guard)
            except Exception:
                self._suppress_text_select = False
        except Exception:
            self._suppress_text_select = False

    def clear_hole_fields(self):
        """Czyści pola edycji otworu i wyłącza roboczy podgląd otworu."""
        for widget in [
            self.hole_name,
            self.hole_x,
            self.hole_y,
            self.hole_z,
            self.hole_w,
            self.hole_h,
            self.hole_radius,
            self.hole_feature_depth,
        ]:
            widget.delete(0, "end")

        # Z133: Wyczyść pola obejmuje również pomocniczy edytor koła.
        self._circle_editor_diameter = None
        if hasattr(self, "circle_value"):
            self.circle_value.delete(0, "end")
        if hasattr(self, "circle_mode"):
            self.circle_mode.set("średnica")
        self.hole_wall.set("front")
        self.hole_type.set("rect")
        self.set_hole_feature_mode_from_code("cut")
        if hasattr(self, "hole_feature_depth"):
            self.hole_feature_depth.insert(0, "1.0")

        self._clear_active_hole_selection_state()

        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)

        self.reset_hole_preset_to_custom()
        self.update_hole_editor_context()
        self.draw_preview()
        self.write_log("Wyczyszczono pola roboczego otworu.")

    def add_hole(self):
        """Dodaje otwór ręczny albo aktualnie wybrany preset.

        FIX278W303: główny przycisk „+ Dodaj otwór” respektuje wybór z pola
        Preset. Gdy aktywny jest gotowy preset, używa tej samej kompletnej
        ścieżki co „Dodaj z biblioteki” (również dla presetów złożonych).
        Dla „Własny / custom” zachowuje dotychczasowe dodawanie z pól.
        """
        selected_preset = ""
        try:
            selected_preset = str(self.hole_preset.get() or "").strip() if hasattr(self, "hole_preset") else ""
        except Exception:
            selected_preset = ""
        if selected_preset and selected_preset != "Własny / custom":
            self.write_log(f"+ Dodaj otwór: przekazano aktywny preset do biblioteki: {selected_preset}")
            return self.add_hole_from_preset(selected_preset)

        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (add hole).")
            return
        try:
            # FIX241B: jeśli lista otworów jest filtrowana po konkretnej ścianie,
            # nowy otwór dodajemy od razu na tę ścianę.
            self.apply_hole_filter_add_target()
            self.push_undo_state("dodanie otworu")
            hole = self.read_hole_fields()
            self.warn_surface_context_mismatch("otwór", hole.get("wall", ""), "holes_surface_filter_var", "dodawanie")
            self.warn_projection_context_mismatch("otwór", hole.get("wall", ""), "dodawanie")
        except Exception as e:
            messagebox.showerror("Błąd otworu", str(e))
            return

        result = self.project_controller.add_holes(self, [hole], source="manual")
        self.editing_hole_index = result.indices[0]
        hole = result.items[0]
        self._remember_active_hole_identity(self.editing_hole_index)
        self.refresh_holes_tree()
        self.select_hole_index(self.editing_hole_index)
        self.update_hole_editor_context()

        # Po dodaniu otworu wyłączamy roboczy podgląd, żeby ten sam otwór
        # nie był widoczny drugi raz jako "USB-C *".
        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)

        self.reset_hole_preset_to_custom()
        self.draw_preview()
        self.write_log(f"Dodano otwór: {hole['name']} / {hole['wall']}")
        self.log_hole_operation_details("dodano", hole)
        self.warn_operation_can_be_undone("dodano otwór", f"{hole.get('name', '')} / {hole.get('wall', '')}")

    def sync_project_core(self):
        """Synchronizuje eksperymentalny rdzeń W310 z bieżącymi strukturami legacy."""
        try:
            return self.project_controller.bind(self)
        except Exception as exc:
            self.write_log(f"W320 Project Core: błąd synchronizacji: {exc}")
            return None

    def delete_selected_hole(self):
        """Usuwa jeden albo wiele zaznaczonych otworów."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (delete selected hole).")
            return
        indices = self.get_selected_hole_indices()
        if not indices:
            self.write_log("Nie zaznaczono otworu do usunięcia.")
            return

        # W1745A3: jeżeli zaznaczony wiersz należy do złożonej instancji presetu,
        # Delete usuwa całą instancję, a nie zmusza użytkownika do kasowania
        # szczelin/otworów pojedynczo. ``preset_instance_id`` ma pierwszeństwo;
        # ``group_id`` jest fallbackiem dla projektów zapisanych przed W1745A.
        requested_indices = list(indices)
        expanded_indices = set()
        compound_groups = set()
        for selected_index in requested_indices:
            members = []
            try:
                instance_id = self.get_hole_preset_instance_id_for_index(selected_index)
                if instance_id:
                    members = self.get_preset_instance_indices(instance_id)
                    if len(members) > 1:
                        compound_groups.add(("instance", instance_id))
            except Exception:
                members = []
            if len(members) < 2:
                try:
                    group_id = str(self.holes[selected_index].get("group_id", "") or "")
                    members = self.get_hole_group_indices(group_id) if group_id else []
                    if len(members) > 1:
                        compound_groups.add(("group", group_id))
                except Exception:
                    members = []
            if len(members) > 1:
                expanded_indices.update(members)
            else:
                expanded_indices.add(selected_index)
        indices = sorted(i for i in expanded_indices if 0 <= i < len(self.holes))

        # FIX278W1718E: usuwanie nie może próbować zatwierdzać formularza.
        # Delete ma skasować zaznaczony modelowy element nawet wtedy, gdy pola
        # formularza zawierają niedokończoną lub błędną wartość. Walidacja
        # pozostaje wyłącznie dla operacji Aktualizuj/Zastosuj.
        undo_label = "usunięcie presetu złożonego" if compound_groups else "usunięcie otworu"
        self.push_undo_state(undo_label)
        self.log_batch_operation_details("usunięcie", "otwory", self.holes, indices)
        names = [self.holes[i].get("name", "") for i in indices if 0 <= i < len(self.holes)]

        # Usuwamy od końca, żeby indeksy nie przesuwały się w trakcie operacji.
        for index in sorted(indices, reverse=True):
            if 0 <= index < len(self.holes):
                self.holes.pop(index)

        try:
            self.clear_hole_fields()
        except Exception:
            self._clear_active_hole_selection_state()

        # Gdy użytkownik usuwa otwory z listy, nie pokazujemy roboczego otworu,
        # bo wyglądałby jak element, którego nie da się skasować.
        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)

        self.refresh_holes_tree()
        self.draw_preview()

        if compound_groups:
            self.write_log(
                f"Usunięto cały preset złożony / grupę: {len(indices)} elementów "
                f"({len(compound_groups)} instancja/grupa)."
            )
        elif len(indices) == 1:
            self.write_log(f"Usunięto otwór: {names[0] if names else ''}")
        else:
            self.write_log(f"Usunięto zaznaczone otwory: {len(indices)}")
        self.warn_operation_can_be_undone("usunięto otwory", f"liczba: {len(indices)}")

    def clear_all_holes(self):
        """Czyści całą listę otworów po potwierdzeniu."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (clear all holes).")
            return
        if not self.holes:
            self.write_log("Lista otworów jest już pusta.")
            return

        if not messagebox.askyesno(
            "Wyczyścić listę otworów?",
            f"Usunąć wszystkie otwory z listy?\nLiczba otworów: {len(self.holes)}"
        ):
            return

        if not self.prepare_pending_editors_for_mutation("czyszczenie listy otworów", parent=self):
            return
        self.push_undo_state("wyczyszczenie otworów")
        count = len(self.holes)
        self.holes.clear()
        self._clear_active_hole_selection_state()

        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)

        self.refresh_holes_tree()
        self.draw_preview()
        self.write_log(f"Wyczyszczono listę otworów: {count}")

    def _remember_active_hole_identity(self, index):
        """Z126: zapamiętuje modelowy obiekt oraz indeks z chwili aktywacji.

        Referencja obiektu i ``_core_id`` przeżywają reorder/insert/delete.
        Indeks z chwili aktywacji pozwala dodatkowo rozpoznać jawną zmianę
        celu A -> B/C wykonaną programowo przed ``refresh_holes_tree()``.
        """
        try:
            index = int(index)
        except Exception:
            return None
        if not (0 <= index < len(getattr(self, "holes", []))):
            return None
        hole = self.holes[index]
        identity = {
            "object": hole,
            "core_id": str(hole.get("_core_id", "") or ""),
            "index": index,
        }
        self._active_hole_identity = identity
        return identity

    def _capture_active_hole_identity(self):
        """Z126: scala lifecycle Z125 z pełnym routingiem aktywnego otworu.

        Reguły:
        - brak aktywnego edytora => niczego nie odtwarzamy,
        - aktywny inny typ obiektu => kasujemy wyłącznie warstwę active-hole,
        - reorder/insert/delete zachowuje zapamiętany modelowy obiekt,
        - jawna zmiana ``editing_hole_index`` A -> B/C przejmuje nowy cel,
          nawet gdy konkretna ścieżka wywołująca nie zdążyła jawnie zapamiętać ID.
        """
        # Gdy Canvas wskazuje tekst/panel/inny typ, stary otwór nie może zostać
        # wskrzeszony przez odbudowę Treeview. Nie ruszamy zaznaczenia innego typu.
        selected_element = getattr(self, "preview_selected_element", None)
        if isinstance(selected_element, dict):
            selected_kind = str(selected_element.get("kind", "") or "").strip().lower()
            if selected_kind and selected_kind != "hole":
                self.editing_hole_index = None
                self._active_hole_identity = None
                try:
                    capture = getattr(self, "_preview_arrow_capture_selection", None)
                    if isinstance(capture, dict) and str(capture.get("kind", "") or "") == "hole":
                        self._preview_arrow_capture_selection = None
                        self._preview_arrow_capture_active = False
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    selected_rows = self.holes_tree.selection()
                    if selected_rows:
                        self.holes_tree.selection_remove(selected_rows)
                    self.holes_tree.focus("")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return None

        holes = getattr(self, "holes", [])
        editing = getattr(self, "editing_hole_index", None)
        try:
            editing = int(editing) if editing is not None else None
        except Exception:
            editing = None
        if editing is None:
            return None

        remembered = getattr(self, "_active_hole_identity", None)
        if remembered:
            remembered_index = self._find_hole_index_by_identity(remembered)
            if remembered_index is not None:
                # Reorder: editing zwykle pozostaje równy indeksowi z chwili
                # aktywacji, mimo że obiekt przesunął się na inny indeks.
                # Jawna programowa zmiana celu zmienia editing na inny indeks.
                try:
                    remembered_activation_index = int(remembered.get("index"))
                except Exception:
                    remembered_activation_index = remembered_index

                if 0 <= editing < len(holes):
                    candidate = holes[editing]
                    remembered_obj = remembered.get("object")
                    remembered_core_id = str(remembered.get("core_id", "") or "")
                    candidate_core_id = str(candidate.get("_core_id", "") or "")
                    candidate_is_remembered = (
                        candidate is remembered_obj
                        or bool(remembered_core_id and candidate_core_id == remembered_core_id)
                    )
                    if editing != remembered_activation_index and not candidate_is_remembered:
                        return self._remember_active_hole_identity(editing)
                return remembered

            # Z127: jeżeli stabilna tożsamość istniała, ale jej obiektu nie ma już
            # w modelu (np. usunięto aktywny B z [A, B, C]), stary indeks nie może
            # zostać użyty jako fallback. Element C mógł właśnie przesunąć się na
            # dawny indeks B. Zwracamy niedopasowaną identity do refreshu, który
            # atomowo wyczyści active-hole zamiast adoptować sąsiada.
            return remembered

        if not (0 <= editing < len(holes)):
            return None
        return self._remember_active_hole_identity(editing)

    def _find_hole_index_by_identity(self, identity):
        if not identity:
            return None
        obj = identity.get("object")
        core_id = str(identity.get("core_id", "") or "")
        for idx, hole in enumerate(getattr(self, "holes", [])):
            if hole is obj:
                return idx
        if core_id:
            for idx, hole in enumerate(getattr(self, "holes", [])):
                if str(hole.get("_core_id", "") or "") == core_id:
                    return idx
        return None

    def refresh_holes_tree(self):
        if not hasattr(self, "holes_tree"):
            return
        active_identity = self._capture_active_hole_identity()
        old_suppress = getattr(self, "_suppress_hole_select", False)
        self._suppress_hole_select = True
        visible_indices = set()
        try:
            for item in self.holes_tree.get_children():
                self.holes_tree.delete(item)

            surface_filter = self.get_current_surface_filter_value("holes_surface_filter_var")
            for idx, h in enumerate(self.holes):
                if bool(h.get("_ui_hidden", False)):
                    continue
                if not self.element_matches_surface_filter(h, surface_filter):
                    continue
                visible_indices.add(idx)
                self.holes_tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    h.get("name", ""),
                    {"cut": "otwór", "recess": "wgłęb.", "raised": "wypukłe"}.get(str(h.get("feature_mode", "cut")), "otwór"),
                    h.get("feature_depth", ""),
                    h.get("wall", ""),
                    h.get("type", "rect"),
                    h.get("radius", 0),
                    h.get("x", ""),
                    h.get("y", ""),
                    h.get("z", ""),
                    h.get("w", ""),
                    h.get("h", ""),
                ),
            )
        finally:
            self._suppress_hole_select = old_suppress

        active_index = self._find_hole_index_by_identity(active_identity)
        if active_index is not None and active_index in visible_indices:
            self.editing_hole_index = active_index
            self._remember_active_hole_identity(active_index)
            self.preview_selected_element = {"kind": "hole", "data": {"index": active_index}}
            self.select_hole_index(active_index)
        elif active_identity is not None:
            # Aktywny element został usunięty albo ukryty przez filtr. Czyścimy
            # cały stan, żeby stary indeks/capture nie przeszedł na sąsiada.
            self._clear_active_hole_selection_state()

        self.refresh_hole_info_panel()
        self.refresh_element_filter_counters()
