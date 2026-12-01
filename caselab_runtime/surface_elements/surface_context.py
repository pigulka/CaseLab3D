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

class SurfaceContextFiltersMixin:
    """W1640 — wydzielony fragment edytora powierzchniowego."""

    def get_element_surface_filter_values(self):
        """FIX241A: wspólna lista filtrów powierzchni dla otworów i napisów."""
        return [
            "all",
            "front", "front_inside",
            "back", "back_inside",
            "left", "left_inside",
            "right", "right_inside",
            "bottom", "bottom_inside",
            "lid", "lid_inside",
            "panel_front", "panel_back",
        ]

    def get_current_surface_filter_value(self, var_name):
        """FIX241A: bezpieczny odczyt filtra powierzchni."""
        try:
            var = getattr(self, var_name, None)
            value = str(var.get()).strip() if var is not None else "all"
            if value not in self.get_element_surface_filter_values():
                return "all"
            return value
        except Exception:
            return "all"

    def get_preview_selected_surface_context(self):
        """FIX244C: ręcznie pobiera ścianę z aktualnie zaznaczonego elementu w podglądzie."""
        try:
            selected = getattr(self, "preview_selected_element", None)
            if not selected:
                return None, None
            kind = str(selected.get("kind", "")).strip().lower()
            data = selected.get("data", {}) or {}

            if kind == "hole":
                idx = data.get("index")
                if idx is not None and 0 <= int(idx) < len(self.holes):
                    wall = self.normalize_text_wall_name(self.holes[int(idx)].get("wall", ""))
                    if wall in self.get_element_surface_filter_values() and wall != "all":
                        return wall, "otwór z podglądu"

            if kind == "text":
                idx = data.get("index")
                if idx is not None and 0 <= int(idx) < len(self.text_items):
                    wall = self.normalize_text_wall_name(self.text_items[int(idx)].get("wall", ""))
                    if wall in self.get_element_surface_filter_values() and wall != "all":
                        return wall, "napis z podglądu"

            if kind == "panel":
                side = str(data.get("side", "")).strip().lower()
                if side in ["front", "back"]:
                    return f"panel_{side}", f"panel {side} z podglądu"

            if kind == "preview_view":
                view_name = str(data.get("view", "")).strip().lower()
                aliases = {
                    "front": "front",
                    "back": "back",
                    "left": "left",
                    "right": "right",
                    "lid": "lid",
                    "lid inside": "lid_inside",
                    "lid_inside": "lid_inside",
                    "spód": "bottom",
                    "spod": "bottom",
                    "bottom": "bottom",
                    "body bottom": "bottom",
                    "panel front": "panel_front",
                    "panel_front": "panel_front",
                    "panel back": "panel_back",
                    "panel_back": "panel_back",
                }
                wall = aliases.get(view_name)
                if wall in self.get_element_surface_filter_values() and wall != "all":
                    return wall, f"widok {view_name} z podglądu"

            if kind == "display":
                return "lid", "wyświetlacz na pokrywce"

            if kind == "lid_area":
                return "lid", "obszar pokrywki"

            # body_area, pcb_board i post nie wskazują jednej ściany edycji otworów/napisów.
            return None, None
        except Exception:
            return None, None

    def set_active_surface_from_preview_selection(self):
        """FIX244C: ustawia aktywną ścianę z zaznaczenia w podglądzie — ręcznie i bez auto-przełączania."""
        try:
            wall, kind = self.get_preview_selected_surface_context()
            if not wall:
                try:
                    self.write_log("Z podgl.: zaznaczenie w podglądzie nie wskazuje jednej ściany.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    messagebox.showinfo(
                        "Z podgl.",
                        "Aktualne zaznaczenie w podglądzie nie wskazuje jednej ściany.\n\n"
                        "Kliknij w podglądzie otwór, napis, panel, lid/display albo konkretny widok ściany."
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return

            self.set_active_surface_context(wall, refresh=True)
            try:
                self.write_log(f"Z podgl.: aktywna ściana ustawiona z elementu ({kind}) na {wall}.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("set_active_surface_from_preview_selection", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_selected_element_surface_context(self):
        """FIX244A: ręcznie pobiera ścianę z zaznaczonego otworu albo napisu."""
        try:
            if hasattr(self, "holes_tree"):
                idx = self.get_active_hole_index()
                if idx is not None and 0 <= idx < len(self.holes):
                    wall = str(self.holes[idx].get("wall", "")).strip()
                    wall = self.normalize_text_wall_name(wall)
                    if wall in self.get_element_surface_filter_values() and wall != "all":
                        return wall, "otwór"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            if hasattr(self, "texts_tree"):
                sel = self.texts_tree.selection()
                if sel:
                    idx = int(sel[0])
                    if 0 <= idx < len(self.text_items):
                        wall = str(self.text_items[idx].get("wall", "")).strip()
                        wall = self.normalize_text_wall_name(wall)
                        if wall in self.get_element_surface_filter_values() and wall != "all":
                            return wall, "napis"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        return None, None

    def set_active_surface_from_selection(self):
        """FIX244A: ustawia aktywną ścianę z zaznaczonego elementu — tylko ręcznie, bez auto-przełączania."""
        try:
            wall, kind = self.get_selected_element_surface_context()
            if not wall:
                try:
                    self.write_log("Z elem.: zaznacz otwór albo napis z poprawną ścianą.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    messagebox.showinfo(
                        "Z elem.",
                        "Zaznacz otwór albo napis na liście.\n"
                        "Program ustawi aktywną ścianę na podstawie tego elementu."
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return

            self.set_active_surface_context(wall, refresh=True)
            try:
                self.write_log(f"Z elem.: aktywna ściana ustawiona z elementu ({kind}) na {wall}.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("set_active_surface_from_selection", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_active_surface_context(self):
        """FIX242A: bezpiecznie zwraca ręcznie wybraną aktywną powierzchnię."""
        try:
            value = str(getattr(self, "active_surface_context_var", tk.StringVar(value="all")).get()).strip()
            if value not in self.get_element_surface_filter_values():
                return "all"
            return value
        except Exception:
            return "all"

    def set_active_surface_context(self, value, refresh=True):
        """FIX242A: ustawia aktywną powierzchnię i opcjonalnie synchronizuje filtry."""
        try:
            value = str(value or "all").strip()
            if value not in self.get_element_surface_filter_values():
                value = "all"
            if not hasattr(self, "active_surface_context_var"):
                self.active_surface_context_var = tk.StringVar(value=value)
            else:
                self.active_surface_context_var.set(value)
            if refresh:
                self.sync_filters_from_active_surface_context()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def sync_filters_from_active_surface_context(self):
        """FIX242A: aktywna ściana steruje filtrami Otwory/Napisy bez klikania elementów."""
        if getattr(self, "_syncing_active_surface_context", False):
            return
        try:
            value = self.get_active_surface_context()
            self._syncing_active_surface_context = True

            if hasattr(self, "holes_surface_filter_var"):
                self.holes_surface_filter_var.set(value)
            if hasattr(self, "texts_surface_filter_var"):
                self.texts_surface_filter_var.set(value)

            self.apply_surface_context_preview_mode(value)

            if hasattr(self, "holes_tree"):
                old_hole_suppress = getattr(self, "_suppress_hole_select", False)
                self._suppress_hole_select = True
                try:
                    self.refresh_holes_tree()
                finally:
                    self._suppress_hole_select = old_hole_suppress

            if hasattr(self, "texts_tree"):
                old_text_suppress = getattr(self, "_suppress_text_select", False)
                self._suppress_text_select = True
                try:
                    self.refresh_texts_tree()
                finally:
                    self._suppress_text_select = old_text_suppress

            self.refresh_element_filter_counters()
            try:
                self.draw_preview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.write_log(f"Aktywna ściana: {value}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        finally:
            try:
                self._syncing_active_surface_context = False
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def on_active_surface_context_changed(self, event=None):
        """FIX242A: ręczna zmiana aktywnej ściany z górnego paska."""
        self.sync_filters_from_active_surface_context()

    def get_tab_surface_cycle_values(self):
        """FIX278W1740Q: kolejność AUTO (0), ścian i paneli dla Tab."""
        values = ["all", "front"]
        try:
            var = getattr(self, "front_panel_enabled_var", None)
            if var is not None and bool(var.get()):
                values.append("panel_front")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        values.append("back")
        try:
            var = getattr(self, "back_panel_enabled_var", None)
            if var is not None and bool(var.get()):
                values.append("panel_back")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        values.extend(["left", "right", "bottom", "lid"])
        return values

    def update_preview_surface_cycle_status(self, surface=None):
        """FIX277V: pokazuje aktywną ścianę/panel nad podglądem."""
        try:
            if surface is None:
                surface = self.get_active_surface_context()
            labels = {
                "front": "1 FRONT", "panel_front": "2 PANEL 1",
                "back": "3 BACK", "panel_back": "4 PANEL 2",
                "left": "5 LEFT", "right": "6 RIGHT",
                "bottom": "7 BOTTOM", "lid": "8 LID",
                "all": "AUTO / WSZYSTKIE",
            }
            var = getattr(self, "preview_surface_cycle_status_var", None)
            if var is not None:
                var.set(f"Aktywny: {labels.get(str(surface or '').lower(), str(surface or 'AUTO').upper())}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def select_single_preview_surface_by_number(self, number, event=None):
        """FIX277V: klawisze 1–8 wybierają konkretną ścianę lub panel."""
        try:
            if event is not None and getattr(event, "widget", None) is not getattr(self, "preview_canvas", None):
                return None
            mapping = {
                1: "front", 2: "panel_front", 3: "back", 4: "panel_back",
                5: "left", 6: "right", 7: "bottom", 8: "lid",
            }
            target = mapping.get(int(number))
            if target == "panel_front":
                var = getattr(self, "front_panel_enabled_var", None)
                if var is None or not bool(var.get()):
                    try:
                        self.set_status("Panel 1 / FRONT jest wyłączony w projekcie.")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    return "break" if event is not None else None
            if target == "panel_back":
                var = getattr(self, "back_panel_enabled_var", None)
                if var is None or not bool(var.get()):
                    try:
                        self.set_status("Panel 2 / BACK jest wyłączony w projekcie.")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    return "break" if event is not None else None
            if not target:
                return "break" if event is not None else None
            self.set_active_surface_context(target, refresh=True)
            self.update_preview_surface_cycle_status(target)
            try:
                self.jump_to_selected_element_settings_for_surface(target)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.preview_canvas.focus_set()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break" if event is not None else None
        except Exception as e:
            try:
                self.log_exception("select_single_preview_surface_by_number", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break" if event is not None else None

    def cycle_single_preview_surface(self, direction=1, event=None):
        """FIX277R: Tab/Shift+Tab przełącza pojedynczy rzut ścian i paneli."""
        try:
            # Nie przejmuj Tab w polach formularzy. Skrót działa, gdy fokus jest
            # na płótnie podglądu albo został wywołany przyciskiem paska.
            if event is not None:
                widget = getattr(event, "widget", None)
                if widget is not getattr(self, "preview_canvas", None):
                    return None

            values = self.get_tab_surface_cycle_values()
            if not values:
                return "break" if event is not None else None

            current = self.get_active_surface_context()
            if current not in values:
                projection = str(getattr(self, "main_preview_projection", tk.StringVar(value="auto")).get() or "").strip().lower()
                aliases = {
                    "panel front": "panel_front", "panel front inside": "panel_front",
                    "panel back": "panel_back", "panel back inside": "panel_back",
                    "spód": "bottom", "bottom inside": "bottom",
                    "lid inside": "lid",
                }
                current = aliases.get(projection, projection)

            step = 1 if int(direction or 1) >= 0 else -1
            try:
                idx = values.index(current)
                target = values[(idx + step) % len(values)]
            except ValueError:
                target = values[0] if step > 0 else values[-1]

            self.set_active_surface_context(target, refresh=True)
            self.update_preview_surface_cycle_status(target)
            if target == "all":
                # FIX278W1740Q: AUTO jest pełnoprawną pozycją cyklu Tab.
                # Używamy tej samej ścieżki co klawisz 0, aby wyzerować
                # przesunięcia kafli, zoom i pomocnicze widoki inside.
                try:
                    self.on_preview_auto_requested()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                try:
                    self.jump_to_selected_element_settings_for_surface(target)
                except Exception:
                    # Nawigacja do formularza jest pomocnicza; sam rzut musi działać
                    # także wtedy, gdy dany formularz nie ma osobnego celu przewijania.
                    pass
            try:
                labels = {
                    "all": "0 AUTO", "front": "FRONT", "panel_front": "PANEL 1 / FRONT",
                    "back": "BACK", "panel_back": "PANEL 2 / BACK",
                    "left": "LEFT", "right": "RIGHT", "bottom": "BOTTOM",
                    "lid": "LID",
                }
                self.write_log(f"TAB — widok: {labels.get(target, target)}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.preview_canvas.focus_set()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break" if event is not None else None
        except Exception as e:
            try:
                self.log_exception("cycle_single_preview_surface", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break" if event is not None else None

    def jump_to_selected_element_settings_for_surface(self, surface):
        """FIX277R: opcjonalnie kieruje Tab do ustawień aktualnej ściany/panelu."""
        try:
            surface = str(surface or "").strip().lower()
            # Korzystamy z istniejącej nawigacji FIX277Q, gdy jest dostępna.
            candidates = {
                "front": ["front_wall", "front"],
                "back": ["back_wall", "back"],
                "left": ["left_wall", "left"],
                "right": ["right_wall", "right"],
                "bottom": ["body", "bottom"],
                "lid": ["lid"],
                "panel_front": ["panel_front", "front_panel"],
                "panel_back": ["panel_back", "back_panel"],
            }.get(surface, [])
            navigator = getattr(self, "jump_to_settings_for_preview_kind", None)
            if callable(navigator):
                for kind in candidates:
                    try:
                        if navigator(kind):
                            return True
                    except Exception:
                        continue
            return False
        except Exception:
            return False

    def apply_surface_context_preview_mode(self, value):
        """FIX242J: filtr/aktywna ściana ustawia też sensowny rzut podglądu."""
        try:
            value = str(value or "all").strip()
            if value == "all":
                if hasattr(self, "main_preview_projection"):
                    self.main_preview_projection.set("auto")
                # all ma pokazać wszystko, więc nie zostawiamy rzutów pojedynczych po FRONT/BACK.
                if hasattr(self, "show_body_bottom_preview"):
                    self.show_body_bottom_preview.set(0)
                if hasattr(self, "show_lid_inside_preview"):
                    self.show_lid_inside_preview.set(0)
                return
            if value in self.get_element_surface_filter_values():
                self.apply_text_surface_preview_mode(value)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def sync_surface_filters_from_local_change(self, source_var_name):
        """FIX242J: lokalny filtr Otwory/Napisy synchronizuje drugi filtr i aktywną ścianę."""
        if getattr(self, "_syncing_surface_filters_from_local", False):
            return
        try:
            self._syncing_surface_filters_from_local = True
            value = self.get_current_surface_filter_value(source_var_name)
            if not value:
                value = "all"

            # Aktywna ściana pokazuje ten sam kontekst.
            try:
                if hasattr(self, "active_surface_context_var"):
                    self.active_surface_context_var.set(value)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # Oba filtry mają pokazywać ten sam kontekst, żeby np. Napisy FRONT
            # nie ukrywały otworów z tej samej ściany.
            try:
                if hasattr(self, "holes_surface_filter_var"):
                    self.holes_surface_filter_var.set(value)
                if hasattr(self, "texts_surface_filter_var"):
                    self.texts_surface_filter_var.set(value)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.apply_surface_context_preview_mode(value)

            old_hole_suppress = getattr(self, "_suppress_hole_select", False)
            old_text_suppress = getattr(self, "_suppress_text_select", False)
            try:
                self._suppress_hole_select = True
                self._suppress_text_select = True
                if hasattr(self, "holes_tree"):
                    self.refresh_holes_tree()
                if hasattr(self, "texts_tree"):
                    self.refresh_texts_tree()
            finally:
                self._suppress_hole_select = old_hole_suppress
                self._suppress_text_select = old_text_suppress

            self.refresh_element_filter_counters()
            try:
                self.draw_preview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.write_log(f"Kontekst ściany z filtra: {value}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        finally:
            try:
                self._syncing_surface_filters_from_local = False
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def run_project_audit_log(self, show_popup=True, show_panel=True, force=False):
        return self._get_project_audit_controller().run_project_audit_log(show_popup, show_panel, force)

    def safe_edit_enabled(self):
        """FIX253H: czy tryb bezpiecznej edycji jest włączony."""
        try:
            var = getattr(self, "safe_edit_mode_var", None)
            return bool(var.get()) if var is not None else False
        except Exception:
            return False

    def confirm_safe_edit(self, title, changes=None, extra=None):
        """FIX253H: potwierdzenie większej zmiany projektu w trybie bezpiecznym."""
        try:
            if not self.safe_edit_enabled():
                return True
            lines = []
            lines.append("Tryb bezpieczny jest włączony.")
            lines.append("Ta operacja może zmienić geometrię projektu.")
            if changes:
                lines.append("")
                lines.append("Planowana zmiana:")
                for item in changes:
                    lines.append(f"- {item}")
            if extra:
                lines.append("")
                if isinstance(extra, (list, tuple)):
                    lines.extend(str(x) for x in extra)
                else:
                    lines.append(str(extra))
            lines.append("")
            lines.append("Kontynuować?")
            return bool(messagebox.askyesno(title, "\n".join(lines)))
        except Exception:
            return True

    def adjust_recessed_panel_wall_thickness(self, silent=False, source="button"):
        """FIX252Q: zwiększa FRONT/BACK tylko do minimalnej grubości potrzebnej pod panel.

        Minimalna grubość to: realna grubość panelu wpuszczanego + minimalny
        materiał za wpustem. Nie używa pełnej zadanej głębokości wpustu 3.4 mm,
        bo przy panelu 1.2 mm nie trzeba robić ściany 4.6 mm.
        Nie dodaje ramki, szyn ani belek.
        """
        try:
            undo_snapshot = self.make_project_snapshot()
            undo_pushed = False
            def _push_repair_undo_once():
                nonlocal undo_pushed
                if not undo_pushed:
                    self.push_undo_snapshot(undo_snapshot, "naprawa wpustu panelu")
                    undo_pushed = True

            def _fmt(v):
                try:
                    return f"{float(v):.2f}".rstrip("0").rstrip(".")
                except Exception:
                    return str(v)

            depth = max(self.get_entry_float("panel_recess_depth", 3.4), 0.1)
            keep = max(self.get_entry_float("panel_recess_keep_wall", 1.2), 0.1)
            panel_th = max(self.get_entry_float("panel_th", 1.2), 0.1)
            desired_recess = min(depth, panel_th)
            needed_wall = desired_recess + keep

            changes = []
            total_delta_y = 0.0

            def panel_enabled(side):
                var = getattr(self, f"{side}_panel_enabled_var", None)
                try:
                    return bool(var.get()) if var is not None else False
                except Exception:
                    return False

            def panel_mount(side):
                var = getattr(self, f"{side}_panel_mount_mode", None)
                try:
                    return str(var.get()).strip() if var is not None else ""
                except Exception:
                    return ""

            # FIX253H: w trybie bezpiecznym najpierw pokaż dokładnie, co zostanie zmienione.
            planned_changes = []
            planned_total_delta_y = 0.0
            for side, wall_key, label in [("front", "wall_front", "FRONT"), ("back", "wall_back", "BACK")]:
                if not panel_enabled(side):
                    continue
                if panel_mount(side) != "wpuszczany od przodu":
                    continue
                current = self.get_entry_float(wall_key, 0.0)
                if current + 0.001 < needed_wall:
                    delta = needed_wall - current
                    planned_total_delta_y += delta
                    planned_changes.append(f"{label}: {_fmt(current)} → {_fmt(needed_wall)} mm")
            if planned_total_delta_y > 0.001 and "case_l" in getattr(self, "entries", {}):
                old_l_plan = self.get_entry_float("case_l", 0.0)
                if old_l_plan > 0:
                    planned_changes.append(f"Długość obudowy Y: {_fmt(old_l_plan)} → {_fmt(old_l_plan + planned_total_delta_y)} mm")
            if planned_changes and not silent:
                if not self.confirm_safe_edit(
                    "Napraw wpust",
                    planned_changes,
                    f"Wymagana ścianka = realny wpust {_fmt(desired_recess)} mm + materiał za wpustem {_fmt(keep)} mm = {_fmt(needed_wall)} mm."
                ):
                    self.write_log("FIX253H: anulowano naprawę wpustu w trybie bezpiecznym.")
                    return

            for side, wall_key, label in [("front", "wall_front", "FRONT"), ("back", "wall_back", "BACK")]:
                if not panel_enabled(side):
                    continue
                if panel_mount(side) != "wpuszczany od przodu":
                    continue
                current = self.get_entry_float(wall_key, 0.0)
                if current + 0.001 < needed_wall:
                    _push_repair_undo_once()
                    delta = needed_wall - current
                    self.set_entry_value(wall_key, needed_wall)
                    total_delta_y += delta
                    changes.append(f"{label}: {_fmt(current)} → {_fmt(needed_wall)} mm")

            if total_delta_y > 0.001 and "case_l" in getattr(self, "entries", {}):
                old_l = self.get_entry_float("case_l", 0.0)
                if old_l > 0:
                    self.set_entry_value("case_l", old_l + total_delta_y)
                    changes.append(f"Długość obudowy Y: {_fmt(old_l)} → {_fmt(old_l + total_delta_y)} mm")

            if changes:
                prefix = "FIX252Q"
                self.write_log(prefix + ": dostosowano ścianki pod panel wpuszczany od przodu: " + "; ".join(changes))
                self.write_log(
                    f"{prefix}: wymaganie wpustu = realny wpust {_fmt(desired_recess)} mm (min. z głębokości {_fmt(depth)} mm i panelu {_fmt(panel_th)} mm) + materiał za wpustem {_fmt(keep)} mm = {_fmt(needed_wall)} mm."
                )
                self.write_log("FIX252U: zmieniono parametry projektu — zapisz projekt, żeby nie stracić poprawek.")
                try:
                    if hasattr(self, "update_case_dimension_summary"):
                        self.update_case_dimension_summary()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.schedule_preview_update()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if not silent:
                    try:
                        messagebox.showinfo(
                            "Napraw wpust panelu",
                            "Dostosowano grubość ścianek pod panel wpuszczany od przodu.\n\n"
                            + "\n".join(changes)
                            + "\n\nRamka/geometria panelu nie została zmieniona.",
                        )
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                if not silent:
                    self.write_log(
                        f"FIX252Q: wpust panelu nie wymaga zmian — FRONT/BACK dla aktywnych paneli mają już min. {_fmt(needed_wall)} mm albo panel nie jest w trybie wpuszczanym od przodu."
                    )
                    try:
                        messagebox.showinfo(
                            "Napraw wpust panelu",
                            f"Nie trzeba nic zmieniać. Aktywne panele wpuszczane od przodu mają już wymaganą grubość ściany albo nie są w tym trybie.\n\nWymagane minimum: {_fmt(needed_wall)} mm."
                        )
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("adjust_recessed_panel_wall_thickness", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_panel_lid_clearance_limits(self):
        """FIX252S: zwraca bezpieczne limity Z dla paneli FRONT/BACK z uwzględnieniem LID.

        Panel jest liczony w osi Z jako: dół = Z - H/2, góra = Z + H/2.
        Przy pokrywce z rantem wewnętrznym (inner_rim) rant wchodzi do BODY i
        zabiera przestrzeń od góry. Limit górny panelu to wtedy case_h - lid_rim_h
        - panel_guide_top_clearance. Dolny limit przyjmujemy jako grubość dna,
        bo poniżej zaczyna się podłoga body.
        """
        def _fmt(v):
            try:
                return f"{float(v):.2f}".rstrip("0").rstrip(".")
            except Exception:
                return str(v)
        try:
            case_h = self.get_entry_float("case_h", 0.0)
            bottom = self.get_entry_float("bottom", 0.0)
            lid_rim_h = self.get_entry_float("lid_rim_h", 0.0)
            top_clear = self.get_entry_float("panel_guide_top_clearance", 0.0)
            try:
                lid_style = str(self.lid_style.get() or "flat") if hasattr(self, "lid_style") else "flat"
            except Exception:
                lid_style = "flat"
            two_halves_mode = self.is_two_halves_mode() if hasattr(self, "is_two_halves_mode") else False
            upper_roof = self.get_entry_float("shell_upper_top_th", 2.4) if two_halves_mode else 0.0
            lid_block = 0.0 if two_halves_mode else (lid_rim_h if lid_style == "inner_rim" else 0.0)
            z_min = max(bottom, 0.0)
            z_max = max(case_h - (upper_roof if two_halves_mode else lid_block) - max(top_clear, 0.0), z_min)
            return {
                "case_h": case_h,
                "bottom": bottom,
                "lid_style": lid_style,
                "lid_rim_h": lid_rim_h,
                "top_clear": top_clear,
                "lid_block": lid_block,
                "two_halves_mode": two_halves_mode,
                "upper_roof": upper_roof,
                "z_min": z_min,
                "z_max": z_max,
                "fmt": _fmt,
            }
        except Exception:
            return {"case_h": 0.0, "bottom": 0.0, "lid_style": "flat", "lid_rim_h": 0.0, "top_clear": 0.0, "lid_block": 0.0, "z_min": 0.0, "z_max": 0.0, "fmt": _fmt}

    def run_project_audit_panel_lid_clearance_checks(self):
        return self._get_project_audit_controller().run_project_audit_panel_lid_clearance_checks()

    def adjust_panel_size_to_lid_and_body_limits(self, silent=False):
        """FIX252S: naprawia panele względem dna BODY i wpuszczonej pokrywki.

        Przy pracy interaktywnej daje wybór:
        - TAK: zostaw panele bez skracania/obniżania i powiększ BODY,
        - NIE: dopasuj panele do aktualnego BODY, jak w FIX252R,
        - ANULUJ: nic nie zmieniaj.

        Tryb silent zachowuje bezpieczne dopasowanie paneli do aktualnego BODY,
        bez okien dialogowych.
        """
        try:
            undo_snapshot = self.make_project_snapshot()
            undo_pushed = False
            def _push_panel_repair_undo_once():
                nonlocal undo_pushed
                if not undo_pushed:
                    self.push_undo_snapshot(undo_snapshot, "naprawa panelu / obudowy")
                    undo_pushed = True

            lim = self.get_panel_lid_clearance_limits()
            _fmt = lim.get("fmt", lambda v: str(v))
            z_min = float(lim.get("z_min", 0.0) or 0.0)
            z_max = float(lim.get("z_max", 0.0) or 0.0)
            if z_max <= z_min:
                self.write_log("FIX252U: nie można naprawić wysokości paneli — brak dodatniego zakresu między dnem BODY a pokrywką.")
                return
            case_w = self.get_entry_float("case_w", 0.0)
            case_h = self.get_entry_float("case_h", 0.0)
            min_panel_h = 1.0

            def _enabled(side_l):
                try:
                    var = getattr(self, f"{side_l}_panel_enabled_var", None)
                    return bool(var.get()) if var is not None else False
                except Exception:
                    return False

            panels = []
            for side, side_l, z_key, h_key, w_key, x_key in [
                ("FRONT", "front", "front_panel_z", "front_panel_h", "front_panel_w", "front_panel_x"),
                ("BACK", "back", "back_panel_z", "back_panel_h", "back_panel_w", "back_panel_x"),
            ]:
                if not _enabled(side_l):
                    continue
                z = self.get_entry_float(z_key, 0.0)
                h = max(self.get_entry_float(h_key, 0.0), min_panel_h)
                w = self.get_entry_float(w_key, 0.0)
                x = self.get_entry_float(x_key, 0.0)
                p_bot = z - h / 2.0
                p_top = z + h / 2.0
                panels.append({
                    "side": side, "side_l": side_l,
                    "z_key": z_key, "h_key": h_key, "w_key": w_key, "x_key": x_key,
                    "z": z, "h": h, "w": w, "x": x, "bot": p_bot, "top": p_top,
                })

            if not panels:
                self.write_log("FIX252U: brak aktywnych paneli FRONT/BACK do naprawy.")
                return

            # Najpierw policz, czy da się naprawić przez powiększenie BODY bez ruszania paneli.
            grow_h = 0.0
            grow_w = 0.0
            for p in panels:
                if p["top"] > z_max:
                    grow_h = max(grow_h, p["top"] - z_max)
                # Panel poniżej dna wymaga przesunięcia panelu; samo podwyższenie body go nie naprawi.
                if case_w > 0 and p["w"] > 0 and abs(p["x"]) + p["w"] / 2.0 > case_w / 2.0:
                    needed_w = 2.0 * (abs(p["x"]) + p["w"] / 2.0) + 0.2
                    grow_w = max(grow_w, needed_w - case_w)

            needs_panel_or_body_repair = bool(grow_h > 0.001 or grow_w > 0.001)
            for p in panels:
                try:
                    if float(p.get("bot", 0.0)) < z_min - 0.001 or float(p.get("top", 0.0)) > z_max + 0.001:
                        needs_panel_or_body_repair = True
                    if case_w > 0 and float(p.get("w", 0.0)) > 0 and abs(float(p.get("x", 0.0))) + float(p.get("w", 0.0)) / 2.0 > case_w / 2.0 + 0.001:
                        needs_panel_or_body_repair = True
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if needs_panel_or_body_repair and not silent:
                planned = []
                if grow_h > 0.001:
                    planned.append(f"możliwe powiększenie BODY H: {_fmt(case_h)} → {_fmt(case_h + grow_h)} mm")
                if grow_w > 0.001:
                    planned.append(f"możliwe powiększenie BODY X: {_fmt(case_w)} → {_fmt(case_w + grow_w)} mm")
                planned.append(f"bezpieczny zakres Z paneli: {_fmt(z_min)}..{_fmt(z_max)} mm")
                if not self.confirm_safe_edit(
                    "Napraw panel / obudowę",
                    planned,
                    "Po potwierdzeniu wybierzesz, czy powiększyć obudowę, czy dopasować panele do obecnego BODY."
                ):
                    self.write_log("FIX253H: anulowano naprawę panelu/obudowy w trybie bezpiecznym.")
                    return

            wants_choice = (not silent) and (grow_h > 0.001 or grow_w > 0.001)
            grow_body_mode = False
            if wants_choice:
                lines = []
                if grow_h > 0.001:
                    lines.append(f"wysokość BODY H: {_fmt(case_h)} → {_fmt(case_h + grow_h)} mm")
                if grow_w > 0.001:
                    lines.append(f"szerokość BODY X: {_fmt(case_w)} → {_fmt(case_w + grow_w)} mm")
                try:
                    answer = messagebox.askyesnocancel(
                        "Napraw panel",
                        "Panel nie mieści się w bezpiecznym zakresie.\n\n"
                        "TAK = zostaw panel bez skracania/obniżania i powiększ obudowę:\n"
                        + "\n".join(lines)
                        + "\n\nNIE = dopasuj panel do obecnej obudowy.\nANULUJ = nic nie zmieniaj."
                    )
                except Exception:
                    answer = False
                if answer is None:
                    self.write_log("FIX252U: anulowano naprawę paneli.")
                    return
                grow_body_mode = bool(answer)

            changes = []
            if grow_body_mode:
                if grow_h > 0.001:
                    _push_panel_repair_undo_once()
                    old_h = case_h
                    self.set_entry_value("case_h", case_h + grow_h)
                    changes.append(f"BODY H {_fmt(old_h)} → {_fmt(case_h + grow_h)} mm")
                if grow_w > 0.001:
                    _push_panel_repair_undo_once()
                    old_w = case_w
                    self.set_entry_value("case_w", case_w + grow_w)
                    changes.append(f"BODY X {_fmt(old_w)} → {_fmt(case_w + grow_w)} mm")
                if changes:
                    self.write_log("FIX252U: powiększono obudowę zamiast zmieniać panele: " + "; ".join(changes))
                    self.write_log("FIX252U: Z/H/X/W paneli pozostawiono bez zmian.")
                    self.write_log("FIX252U: zmieniono parametry projektu — zapisz projekt, żeby nie stracić poprawek.")
                    try:
                        self.schedule_preview_update()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    if not silent:
                        try:
                            messagebox.showinfo(
                                "Napraw panel",
                                "Powiększono obudowę, panele zostawiono bez skracania i obniżania.\n\n" + "\n".join(changes),
                            )
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                else:
                    self.write_log("FIX252U: powiększenie obudowy nie było potrzebne.")
                return

            # Tryb zgodny z FIX252R: dopasuj panel do aktualnego BODY.
            for p in panels:
                side = p["side"]
                z_key, h_key, w_key, x_key = p["z_key"], p["h_key"], p["w_key"], p["x_key"]
                z, h = p["z"], p["h"]
                old_z, old_h = z, h
                p_bot = z - h / 2.0
                p_top = z + h / 2.0
                available_h = max(z_max - z_min, min_panel_h)
                if h <= available_h + 0.001:
                    if p_top > z_max:
                        z -= (p_top - z_max)
                    p_bot = z - h / 2.0
                    if p_bot < z_min:
                        z += (z_min - p_bot)
                else:
                    h = max(available_h, min_panel_h)
                    z = (z_min + z_max) / 2.0

                if abs(z - old_z) > 0.001:
                    _push_panel_repair_undo_once()
                    self.set_entry_value(z_key, z)
                if abs(h - old_h) > 0.001:
                    _push_panel_repair_undo_once()
                    self.set_entry_value(h_key, h)
                if abs(z - old_z) > 0.001 or abs(h - old_h) > 0.001:
                    changes.append(f"{side}: Z {_fmt(old_z)} → {_fmt(z)} mm, H {_fmt(old_h)} → {_fmt(h)} mm")

                if case_w > 0:
                    x, w = p["x"], p["w"]
                    old_x, old_w = x, w
                    max_w = max(case_w - 0.2, 1.0)
                    if w > max_w:
                        w = max_w
                    if abs(x) + w / 2.0 > case_w / 2.0:
                        x = max(min(x, case_w / 2.0 - w / 2.0), -case_w / 2.0 + w / 2.0)
                    if abs(w - old_w) > 0.001:
                        _push_panel_repair_undo_once()
                        self.set_entry_value(w_key, w)
                    if abs(x - old_x) > 0.001:
                        _push_panel_repair_undo_once()
                        self.set_entry_value(x_key, x)
                    if abs(w - old_w) > 0.001 or abs(x - old_x) > 0.001:
                        changes.append(f"{side}: X {_fmt(old_x)} → {_fmt(x)} mm, W {_fmt(old_w)} → {_fmt(w)} mm")

            if changes:
                self.write_log("FIX252U: naprawiono położenie/wymiary paneli względem aktualnego BODY: " + "; ".join(changes))
                self.write_log(f"FIX252U: bezpieczny zakres Z panelu: {_fmt(z_min)}..{_fmt(z_max)} mm.")
                self.write_log("FIX252U: zmieniono parametry projektu — zapisz projekt, żeby nie stracić poprawek.")
                try:
                    self.schedule_preview_update()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if not silent:
                    try:
                        messagebox.showinfo(
                            "Napraw panel",
                            "Dostosowano panel(e) do dostępnej wysokości pod pokrywką i szerokości body.\n\n"
                            + "\n".join(changes)
                            + "\n\nOtwory DB9/USB nie były automatycznie zmieniane.",
                        )
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                self.write_log("FIX252U: panele mieszczą się między dnem BODY a pokrywką; szerokość też mieści się w body.")
                if not silent:
                    try:
                        messagebox.showinfo("Napraw panel", "Nie trzeba nic zmieniać — aktywne panele mieszczą się w bezpiecznym zakresie.")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("adjust_panel_size_to_lid_and_body_limits", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def format_mm_log_value(self, value):
        """FIX246A: krótki format liczbowy do logu."""
        try:
            return f"{float(value):g}"
        except Exception:
            return str(value)

    def log_hole_operation_details(self, action, hole):
        """FIX246A: szczegółowy log faktycznie zapisanego otworu."""
        try:
            name = str(hole.get("name", ""))
            wall = str(hole.get("wall", ""))
            shape = str(hole.get("type", ""))
            mode = str(hole.get("feature_mode", ""))
            x = self.format_mm_log_value(hole.get("x", 0))
            y = self.format_mm_log_value(hole.get("y", 0))
            z = self.format_mm_log_value(hole.get("z", 0))
            w = self.format_mm_log_value(hole.get("w", 0))
            h = self.format_mm_log_value(hole.get("h", 0))
            depth = self.format_mm_log_value(hole.get("feature_depth", 0))
            self.write_log(
                f"DETAL: {action} otwór '{name}' | ściana={wall} | typ={shape} | tryb={mode} | "
                f"X={x} Y={y} Z={z} | W={w} H={h} | gł/wys={depth}"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def log_text_operation_details(self, action, item):
        """FIX246A: szczegółowy log faktycznie zapisanego napisu."""
        try:
            content = str(item.get("text", ""))
            wall = str(item.get("wall", ""))
            mode = str(item.get("mode", ""))
            x = self.format_mm_log_value(item.get("x", 0))
            y = self.format_mm_log_value(item.get("y", 0))
            z = self.format_mm_log_value(item.get("z", 0))
            size = self.format_mm_log_value(item.get("size", 0))
            depth = self.format_mm_log_value(item.get("depth", 0))
            rot = self.format_mm_log_value(item.get("rotate", 0))
            self.write_log(
                f"DETAL: {action} napis '{content}' | ściana={wall} | tryb={mode} | "
                f"X={x} Y={y} Z={z} | rozmiar={size} | gł/wys={depth} | obrót={rot}"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def summarize_surface_counts_for_log(self, items, indices):
        """FIX246B: podsumowuje ile elementów z jakich ścian brało udział w operacji."""
        try:
            counts = {}
            for idx in indices:
                if 0 <= int(idx) < len(items):
                    wall = self.normalize_text_wall_name(items[int(idx)].get("wall", ""))
                    if not wall:
                        wall = "?"
                    counts[wall] = counts.get(wall, 0) + 1
            if not counts:
                return "brak"
            return ", ".join(f"{wall}:{count}" for wall, count in sorted(counts.items()))
        except Exception:
            return "brak"

    def log_batch_operation_details(self, action, kind, items, indices, extra=""):
        """FIX246B: szczegółowy log operacji zbiorczej."""
        try:
            summary = self.summarize_surface_counts_for_log(items, indices)
            msg = f"DETAL: {action} | {kind}: {len(indices)} | ściany: {summary}"
            if extra:
                msg += f" | {extra}"
            self.write_log(msg)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_relevant_surface_contexts_for_warning(self, list_var_name):
        """FIX245A: zbiera aktywną ścianę i filtr listy do nieblokujących ostrzeżeń."""
        contexts = []
        try:
            active = self.get_active_surface_context()
            if active and active != "all":
                contexts.append(("aktywna Śc.", active))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            filt = self.get_current_surface_filter_value(list_var_name)
            if filt and filt != "all":
                contexts.append(("filtr listy", filt))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return contexts

    def warn_surface_context_mismatch(self, kind, form_wall, list_var_name, action=""):
        """FIX245A: ostrzega w logu, gdy formularz wskazuje inną ścianę niż aktywny kontekst/filtr."""
        try:
            wall = self.normalize_text_wall_name(form_wall)
            mismatches = []
            for label, value in self.get_relevant_surface_contexts_for_warning(list_var_name):
                value = self.normalize_text_wall_name(value)
                if value and value != "all" and wall and wall != value:
                    mismatches.append(f"{label}={value}")
            if mismatches:
                prefix = f"{action}: " if action else ""
                self.write_log(
                    f"UWAGA kontekst: {prefix}{kind} ma ścianę {wall}, "
                    f"ale {'; '.join(mismatches)}. Sprawdź, czy element trafia tam, gdzie chcesz."
                )
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def warn_projection_context_mismatch(self, kind="", form_wall=None, action=""):
        """FIX245B: ostrzega w logu, gdy aktualny rzut podglądu nie pasuje do aktywnej ściany/formularza."""
        try:
            projection_wall = None
            try:
                projection_wall = self.active_projection_surface_wall()
            except Exception:
                projection_wall = None

            # AUTO/TOP i rzuty niejednoznaczne nie powinny spamować ostrzeżeniami.
            if not projection_wall:
                return False

            active = None
            try:
                active = self.get_active_surface_context()
            except Exception:
                active = None

            form = None
            try:
                form = self.normalize_text_wall_name(form_wall) if form_wall else None
            except Exception:
                form = form_wall

            mismatches = []
            if active and active != "all" and active != projection_wall:
                mismatches.append(f"aktywna Śc.={active}")
            if form and form != "all" and form != projection_wall:
                mismatches.append(f"{kind or 'element'}={form}")

            if mismatches:
                prefix = f"{action}: " if action else ""
                try:
                    projection_name = self._preview_projection_value()
                except Exception:
                    projection_name = projection_wall
                self.write_log(
                    f"UWAGA rzut: {prefix}Rzut={projection_name} wskazuje {projection_wall}, "
                    f"ale {'; '.join(mismatches)}. Sprawdź, czy patrzysz na właściwą ścianę."
                )
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def warn_operation_can_be_undone(self, action, detail=""):
        """FIX245D: nieblokujące przypomnienie w logu po operacjach zmieniających projekt."""
        try:
            msg = f"UWAGA operacja: {action}"
            if detail:
                msg += f" — {detail}"
            msg += ". W razie pomyłki użyj Cofnij."
            self.write_log(msg)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def warn_surface_distribution(self, kind, indices, source_list, action):
        """FIX245D: ostrzega, gdy operacja obejmuje elementy z kilku ścian naraz."""
        try:
            walls = []
            for idx in indices:
                if 0 <= int(idx) < len(source_list):
                    w = self.normalize_text_wall_name(source_list[int(idx)].get("wall", ""))
                    if w and w not in walls:
                        walls.append(w)
            if len(walls) > 1:
                self.write_log(
                    f"UWAGA kontekst: {action} obejmuje {kind} z wielu ścian: {', '.join(walls)}. "
                    "Sprawdź podgląd po operacji."
                )
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def warn_filter_target_override(self, kind, current_wall, target_wall):
        """FIX245A: ostrzega, gdy aktywna ściana/filtr wymusi zmianę ściany formularza przed dodaniem."""
        try:
            current = self.normalize_text_wall_name(current_wall)
            target = self.normalize_text_wall_name(target_wall)
            if current and target and current != target:
                self.write_log(
                    f"UWAGA kontekst: {kind} w formularzu miał ścianę {current}, "
                    f"ale aktywna Śc./filtr wymusza dodanie na {target}."
                )
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def get_surface_filter_add_target(self, var_name):
        """FIX242A: cel dodawania z aktywnej ściany, a gdy all — z lokalnego filtra listy."""
        try:
            allowed = ["front", "back", "left", "right", "bottom", "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside", "lid", "lid_inside", "panel_front", "panel_back"]

            active = self.get_active_surface_context()
            if active in allowed:
                return active

            value = self.get_current_surface_filter_value(var_name)
            if not value or value == "all":
                return None
            return value if value in allowed else None
        except Exception:
            return None

    def apply_hole_filter_add_target(self):
        """FIX241B/FIX245A: gdy filtr otworów wskazuje ścianę, ustaw ją jako cel dodawania z ostrzeżeniem."""
        try:
            target = self.get_surface_filter_add_target("holes_surface_filter_var")
            if target:
                try:
                    current = self.hole_wall.get() if hasattr(self, "hole_wall") else ""
                    self.warn_filter_target_override("otwór", current, target)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.set_hole_wall_to_surface(target)
                return target
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def apply_text_filter_add_target(self):
        """FIX241B/FIX245A: gdy filtr napisów wskazuje ścianę, ustaw ją jako cel dodawania z ostrzeżeniem."""
        try:
            target = self.get_surface_filter_add_target("texts_surface_filter_var")
            if target:
                try:
                    current = self.text_wall.get() if hasattr(self, "text_wall") else ""
                    self.warn_filter_target_override("napis", current, target)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.set_text_wall_fields_defaults(target)
                return target
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def element_matches_surface_filter(self, item, filter_value):
        """FIX241A: sprawdza, czy element pasuje do filtra powierzchni."""
        try:
            if not filter_value or filter_value == "all":
                return True
            return str(item.get("wall", "")).strip().lower() == str(filter_value).strip().lower()
        except Exception:
            return True

    def refresh_element_filter_counters(self):
        """FIX241A: odświeża liczniki widoczne/wszystkie dla list otworów i napisów."""
        try:
            if hasattr(self, "holes_filter_info_var"):
                filt = self.get_current_surface_filter_value("holes_surface_filter_var")
                total = len(getattr(self, "holes", []))
                visible = sum(
                    1 for item in getattr(self, "holes", [])
                    if self.element_matches_surface_filter(item, filt)
                )
                self.holes_filter_info_var.set(f"widoczne: {visible} / {total}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            if hasattr(self, "texts_filter_info_var"):
                filt = self.get_current_surface_filter_value("texts_surface_filter_var")
                total = len(getattr(self, "text_items", []))
                visible = sum(
                    1 for item in getattr(self, "text_items", [])
                    if self.element_matches_surface_filter(item, filt)
                )
                self.texts_filter_info_var.set(f"widoczne: {visible} / {total}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def set_holes_filter_to_wall(self, wall, select_index=None):
        """FIX241E: wybór otworu ustawia filtr bez zapętlania eventów Treeview."""
        if getattr(self, "_changing_holes_surface_filter", False):
            return
        try:
            wall = str(wall or "").strip().lower()
            allowed = self.get_element_surface_filter_values()
            if wall not in allowed or wall == "all":
                return

            self._changing_holes_surface_filter = True
            self._suppress_hole_select = True
            try:
                if hasattr(self, "holes_surface_filter_var"):
                    if self.holes_surface_filter_var.get() != wall:
                        self.holes_surface_filter_var.set(wall)
                        self.refresh_holes_tree()
                    self.refresh_element_filter_counters()

                if select_index is not None and hasattr(self, "holes_tree"):
                    iid = str(select_index)
                    try:
                        if self.holes_tree.exists(iid):
                            self.holes_tree.selection_set(iid)
                            self.holes_tree.focus(iid)
                            try:
                                self.holes_tree.see(iid)
                            except Exception:
                                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            finally:
                self._suppress_hole_select = False
                self._changing_holes_surface_filter = False
        except Exception:
            try:
                self._suppress_hole_select = False
                self._changing_holes_surface_filter = False
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def set_texts_filter_to_wall(self, wall, select_index=None):
        """FIX241E: wybór napisu ustawia filtr bez zapętlania eventów Treeview."""
        if getattr(self, "_changing_texts_surface_filter", False):
            return
        try:
            wall = str(wall or "").strip().lower()
            allowed = self.get_element_surface_filter_values()
            if wall not in allowed or wall == "all":
                return

            self._changing_texts_surface_filter = True
            self._suppress_text_select = True
            try:
                if hasattr(self, "texts_surface_filter_var"):
                    if self.texts_surface_filter_var.get() != wall:
                        self.texts_surface_filter_var.set(wall)
                        self.refresh_texts_tree()
                    self.refresh_element_filter_counters()

                if select_index is not None and hasattr(self, "texts_tree"):
                    iid = str(select_index)
                    try:
                        if self.texts_tree.exists(iid):
                            self.texts_tree.selection_set(iid)
                            self.texts_tree.focus(iid)
                            try:
                                self.texts_tree.see(iid)
                            except Exception:
                                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            finally:
                self._suppress_text_select = False
                self._changing_texts_surface_filter = False
        except Exception:
            try:
                self._suppress_text_select = False
                self._changing_texts_surface_filter = False
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def on_holes_surface_filter_changed(self, event=None):
        """FIX242J: ręczna zmiana filtra Otwory ustawia wspólny kontekst ściany."""
        if getattr(self, "_changing_holes_surface_filter", False):
            return
        self.sync_surface_filters_from_local_change("holes_surface_filter_var")

    def on_texts_surface_filter_changed(self, event=None):
        """FIX242J: ręczna zmiana filtra Napisy ustawia wspólny kontekst ściany."""
        if getattr(self, "_changing_texts_surface_filter", False):
            return
        self.sync_surface_filters_from_local_change("texts_surface_filter_var")
