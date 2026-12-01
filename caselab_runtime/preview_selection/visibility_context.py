"""FIX278W1650: moduł visibility context kontrolera zaznaczenia podglądu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk


PREVIEW_LOCK_SIDES = ("body", "lid", "front", "back", "left", "right")
PREVIEW_LOCK_PANELS = frozenset({"front", "back"})
PREVIEW_LOCK_LID_MOUNT_TARGETS = frozenset(
    f"lid_{element}_{corner}"
    for element in ("post", "hole")
    for corner in ("fl", "fr", "bl", "br")
)
PREVIEW_LOCK_DISPLAY_TARGETS = frozenset(
    {
        "tilting_display_flap",
        "lid_display_window",
        "lid_display_frame",
        "lid_display_bezel",
        "lid_display_posts",
        # Z117: elementy LID INSIDE są pełnoprawnymi elementami TFT.
        # Muszą korzystać z tego samego kontraktu blokad, zapisu projektu,
        # wyrównania i dokładnej edycji pozycji co okno/ramka wyświetlacza.
        "lid_inside_tft_zero_pocket",
        "lid_inside_usb_pocket",
    }
) | PREVIEW_LOCK_LID_MOUNT_TARGETS

PREVIEW_DISPLAY_POSITION_FIELDS = {
    "tilting_display_flap": ("lid_display_x", "lid_display_y"),
    "lid_display_window": ("lid_display_x", "lid_display_y"),
    "lid_display_frame": ("lid_display_frame_x", "lid_display_frame_y"),
    "lid_display_bezel": ("lid_display_bezel_x", "lid_display_bezel_y"),
    "lid_display_posts": ("lid_display_posts_x", "lid_display_posts_y"),
    "lid_inside_tft_zero_pocket": ("lid_inside_tft_zero_x", "lid_inside_tft_zero_y"),
    "lid_inside_usb_pocket": ("lid_inside_usb_x", "lid_inside_usb_y"),
}

PREVIEW_DISPLAY_TARGET_LABELS = {
    "tilting_display_flap": "klapka ruchomego TFT",
    "lid_display_window": "okno wyświetlacza",
    "lid_display_frame": "ramka/kieszeń wyświetlacza",
    "lid_display_bezel": "ramka wciskana",
    "lid_display_posts": "grupa słupków wyświetlacza",
    "lid_inside_tft_zero_pocket": "kieszeń pozycji 0° TFT",
    "lid_inside_usb_pocket": "wnęka płytki USB-C",
}


class PreviewVisibilityContextMixin:
    """Tematyczny zestaw metod zachowujący publiczne API CaseLabApp."""

    def normalize_preview_display_target(self, target):
        """Zwraca kanoniczny identyfikator ruchomego elementu LID/LCD."""
        normalized = str(target or "lid_display_window").strip().lower()
        if normalized == "lid_display":
            normalized = "lid_display_window"
        return normalized

    def get_preview_display_position_fields(self, target):
        """Zwraca parę pól X/Y dla elementu LID/LCD albo ``None``."""
        normalized = self.normalize_preview_display_target(target)
        fields = PREVIEW_DISPLAY_POSITION_FIELDS.get(normalized)
        if fields is not None:
            return fields
        if normalized in PREVIEW_LOCK_LID_MOUNT_TARGETS:
            return (f"{normalized}_x", f"{normalized}_y")
        return None

    def get_preview_display_target_label(self, target):
        """Czytelna nazwa elementu używana w logach i komunikatach blokady."""
        normalized = self.normalize_preview_display_target(target)
        label = PREVIEW_DISPLAY_TARGET_LABELS.get(normalized)
        if label is not None:
            return label
        if normalized in PREVIEW_LOCK_LID_MOUNT_TARGETS:
            parts = normalized.split("_")
            element_name = "słupek LID" if parts[1] == "post" else "otwór LID"
            return f"{element_name} {parts[2].upper()}"
        return normalized

    def preview_position_edit_is_blocked(self, selected=None, action="Zmiana pozycji"):
        """Wspólny bezpiecznik dla wszystkich narzędzi zmieniających pozycję.

        FIX278W1742H: blokada elementu nie może być omijana przez polecenia
        Wyrównaj, Snap teraz, dokładną pozycję ani przyciąganie PCB.
        """
        selected = selected or self.get_current_preview_selection()
        if not selected or not self.is_selected_preview_locked_for_menu(selected):
            return False
        kind = str(selected.get("kind", "") or "")
        data = selected.get("data", {}) or {}
        label = kind or "element"
        if kind == "display":
            label = self.get_preview_display_target_label(data.get("target"))
        elif kind == "panel":
            label = f"panel {str(data.get('side', '')).upper()}"
        elif kind == "pcb_clip":
            label = f"PCB clip {data.get('clip_id', '')}".strip()
        elif kind == "pcb_board":
            label = "obrys PCB"
        elif kind == "hole":
            label = "otwór"
        elif kind == "text":
            label = "napis"
        self.write_log(f"{action}: {label} jest zablokowany. Najpierw użyj polecenia Odblokuj.")
        return True

    def capture_preview_lock_state(self):
        """Zwraca walidowany, JSON-owy stan blokad elementów podglądu.

        FIX278W1742G: zestawy i IntVar używane przez interakcje podglądu nie są
        częścią ``read_params()``. Ten mały kontrakt dopisuje je do projektu,
        autosave oraz snapshotów Cofnij/Ponów bez serializowania obiektów Tk.
        """
        walls = []
        for side in PREVIEW_LOCK_SIDES:
            var = self.get_preview_side_var(side, "locked")
            try:
                if var is not None and bool(var.get()):
                    walls.append(side)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        panels = sorted(
            side
            for side in getattr(self, "preview_locked_panels", set())
            if side in PREVIEW_LOCK_PANELS
        )

        pcb_clips = []
        for raw_clip_id in getattr(self, "preview_locked_pcb_clips", set()):
            try:
                clip_id = int(raw_clip_id)
            except (TypeError, ValueError):
                continue
            if clip_id > 0:
                pcb_clips.append(clip_id)

        display_targets = sorted(
            target
            for target in getattr(self, "preview_locked_display_targets", set())
            if target in PREVIEW_LOCK_DISPLAY_TARGETS
        )

        return {
            "schema": 1,
            "walls": walls,
            "panels": panels,
            "pcb_clips": sorted(set(pcb_clips)),
            "display_targets": display_targets,
        }

    def restore_preview_lock_state(self, payload):
        """Odtwarza blokady z projektu, ignorując nieznane lub błędne dane."""
        data = payload if isinstance(payload, dict) else {}

        raw_walls = data.get("walls", [])
        walls = {
            str(side).strip().lower()
            for side in raw_walls
            if isinstance(side, str) and str(side).strip().lower() in PREVIEW_LOCK_SIDES
        } if isinstance(raw_walls, (list, tuple, set)) else set()

        for side in PREVIEW_LOCK_SIDES:
            var = self.get_preview_side_var(side, "locked")
            try:
                if var is not None:
                    var.set(1 if side in walls else 0)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        raw_panels = data.get("panels", [])
        panels = {
            str(side).strip().lower()
            for side in raw_panels
            if isinstance(side, str) and str(side).strip().lower() in PREVIEW_LOCK_PANELS
        } if isinstance(raw_panels, (list, tuple, set)) else set()
        self.preview_locked_panels = panels

        raw_clips = data.get("pcb_clips", [])
        clips = set()
        if isinstance(raw_clips, (list, tuple, set)):
            for raw_clip_id in raw_clips:
                try:
                    clip_id = int(raw_clip_id)
                except (TypeError, ValueError):
                    continue
                if clip_id > 0:
                    clips.add(clip_id)
        self.preview_locked_pcb_clips = clips

        raw_targets = data.get("display_targets", [])
        targets = {
            str(target).strip().lower()
            for target in raw_targets
            if isinstance(target, str)
            and str(target).strip().lower() in PREVIEW_LOCK_DISPLAY_TARGETS
        } if isinstance(raw_targets, (list, tuple, set)) else set()
        self.preview_locked_display_targets = targets

    def get_preview_side_locked(self, side):
        """FIX194: czy strona/rzut jest zablokowany do przesuwania."""
        var = self.get_preview_side_var(side, "locked")
        try:
            return bool(var.get()) if var is not None else False
        except Exception:
            return False

    def set_preview_side_visibility(self, side, visible):
        """FIX194: pokaż/ukryj całą stronę/rzut z menu kontekstowego."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (set preview side visibility).")
            return
        side = str(side or "").strip().lower()
        if side in ["top", "body_top", "body", "round_body"]:
            side = "body"
        if side in ["bottom", "lid_top", "lid"]:
            side = "lid"
        var = self.get_preview_side_var(side, "visible")
        if var is None:
            self.write_log(f"Podgląd: brak przełącznika widoczności dla {side}.")
            return
        self.push_undo_state(f"widoczność podglądu: {side}")
        var.set(1 if visible else 0)
        self.draw_preview()
        self.write_log(f"Podgląd: {side} visible = {bool(visible)}.")

    def set_preview_side_lock(self, side, locked):
        """FIX194: zablokuj/odblokuj przesuwanie całej strony/rzutu."""
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (set preview side lock).")
            return
        side = str(side or "").strip().lower()
        if side in ["top", "body_top", "body", "round_body"]:
            side = "body"
        if side in ["bottom", "lid_top", "lid"]:
            side = "lid"
        var = self.get_preview_side_var(side, "locked")
        if var is None:
            self.write_log(f"Podgląd: brak blokady dla {side}.")
            return
        try:
            current = bool(var.get())
        except Exception:
            current = False
        requested = bool(locked)
        if current == requested:
            return
        self.push_undo_state(f"blokada widoku {side}")
        var.set(1 if requested else 0)
        self.draw_preview()
        self.write_log(f"Podgląd: {side} locked = {requested}.")

    def set_selected_preview_visibility(self, visible):
        """FIX194: pokaż/ukryj zaznaczony obiekt z prawego menu."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (set selected preview visibility).")
            return
        selected = self.get_current_preview_selection()
        if not selected:
            return
        kind = selected.get("kind", "")
        data = selected.get("data", {}) or {}

        try:
            if kind == "preview_view":
                self.set_preview_side_visibility(data.get("view", ""), visible)
                return

            if kind == "lid_area":
                self.set_preview_side_visibility("lid", visible)
                return

            if kind == "body_area":
                self.set_preview_side_visibility("body", visible)
                return

            if kind == "hole":
                index = data.get("index")
                if index is not None and 0 <= index < len(self.holes):
                    self.push_undo_state("widoczność otworu z menu")
                    self.holes[index]["enabled"] = bool(visible)
                    self.refresh_holes_tree()
                    self.draw_preview()
                    self.write_log(f"Otwór {index + 1}: enabled = {bool(visible)}.")
                return

            if kind == "text":
                index = data.get("index")
                if index is not None and 0 <= index < len(self.text_items):
                    self.push_undo_state("widoczność tekstu z menu")
                    self.text_items[index]["enabled"] = bool(visible)
                    self.refresh_texts_tree()
                    self.draw_preview()
                    self.write_log(f"Tekst {index + 1}: enabled = {bool(visible)}.")
                return

            if kind == "panel":
                side = str(data.get("side", "front")).strip().lower()
                if side in ["front", "back"]:
                    var = getattr(self, f"{side}_panel_enabled_var", None)
                    if var is not None:
                        self.push_undo_state(f"widoczność panelu {side}")
                        var.set(1 if visible else 0)
                        self.draw_preview()
                        self.write_log(f"Panel {side}: enabled = {bool(visible)}.")
                return

            if kind == "pcb_board":
                var = getattr(self, "pcb_board_enabled_var", None)
                if var is not None:
                    self.push_undo_state("widoczność PCB")
                    var.set(1 if visible else 0)
                    self.draw_preview()
                    self.write_log(f"PCB: enabled = {bool(visible)}.")
                return

            if kind == "pcb_clip":
                clip_id = int(data.get("clip_id", 1) or 1)
                if clip_id == 1:
                    # Clip 1 jest głównym uchwytem — ukrywamy cały edge holder.
                    var = getattr(self, "pcb_edge_holder_enabled_var", None)
                else:
                    var = getattr(self, "pcb_edge_holder_2_enabled_var", None)
                if var is not None:
                    self.push_undo_state(f"widoczność PCB clip {clip_id}")
                    var.set(1 if visible else 0)
                    self.draw_preview()
                    self.write_log(f"PCB clip {clip_id}: enabled = {bool(visible)}.")
                return

            self.write_log(f"Pokaż: typ {kind} nie ma jeszcze obsługi widoczności.")
        except Exception as e:
            self.log_exception("set_selected_preview_visibility", e)

    def set_selected_preview_lock(self, locked):
        """FIX194: zablokuj/odblokuj zaznaczony obiekt z prawego menu."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (set selected preview lock).")
            return
        selected = self.get_current_preview_selection()
        if not selected:
            return
        kind = selected.get("kind", "")
        data = selected.get("data", {}) or {}

        try:
            if kind == "preview_view":
                self.set_preview_side_lock(data.get("view", ""), locked)
                return

            if kind == "lid_area":
                self.set_preview_side_lock("lid", locked)
                return

            if kind == "body_area":
                self.set_preview_side_lock("body", locked)
                return

            if kind == "hole":
                index = data.get("index")
                if index is not None and 0 <= index < len(self.holes):
                    self.push_undo_state("blokada otworu z menu")
                    self.holes[index]["locked"] = bool(locked)
                    self.refresh_holes_tree()
                    self.draw_preview()
                    self.write_log(f"Otwór {index + 1}: locked = {bool(locked)}.")
                return

            if kind == "text":
                index = data.get("index")
                if index is not None and 0 <= index < len(self.text_items):
                    self.push_undo_state("blokada tekstu z menu")
                    self.text_items[index]["locked"] = bool(locked)
                    self.refresh_texts_tree()
                    self.draw_preview()
                    self.write_log(f"Tekst {index + 1}: locked = {bool(locked)}.")
                return

            if kind == "panel":
                side = str(data.get("side", "front")).strip().lower()
                if side in ["front", "back"]:
                    current = side in self.preview_locked_panels
                    if current == bool(locked):
                        return
                    self.push_undo_state(f"blokada panelu {side}")
                    if locked:
                        self.preview_locked_panels.add(side)
                    else:
                        self.preview_locked_panels.discard(side)
                    self.draw_preview()
                    self.write_log(f"Panel {side}: locked = {bool(locked)}.")
                return

            if kind == "pcb_board":
                var = getattr(self, "pcb_board_locked_var", None)
                if var is not None:
                    self.push_undo_state("blokada PCB")
                    var.set(1 if locked else 0)
                    self.draw_preview()
                    self.write_log(f"PCB: locked = {bool(locked)}.")
                return

            if kind == "pcb_clip":
                clip_id = int(data.get("clip_id", 1) or 1)
                current = clip_id in self.preview_locked_pcb_clips
                if current == bool(locked):
                    return
                self.push_undo_state(f"blokada PCB clip {clip_id}")
                if locked:
                    self.preview_locked_pcb_clips.add(clip_id)
                else:
                    self.preview_locked_pcb_clips.discard(clip_id)
                self.draw_preview()
                self.write_log(f"PCB clip {clip_id}: locked = {bool(locked)}.")
                return

            if kind == "display":
                target = self.normalize_preview_display_target(data.get("target", "lid_display_window"))
                if target not in PREVIEW_LOCK_DISPLAY_TARGETS:
                    self.write_log(f"Zablokuj/odblokuj: nieznany element LID/LCD: {target}.")
                    return
                locked_targets = getattr(self, "preview_locked_display_targets", None)
                if locked_targets is None:
                    self.preview_locked_display_targets = set()
                    locked_targets = self.preview_locked_display_targets
                current = target in locked_targets
                if current == bool(locked):
                    return
                self.push_undo_state(f"blokada elementu LCD: {target}")
                if locked:
                    locked_targets.add(target)
                else:
                    locked_targets.discard(target)
                self.draw_preview()
                self.write_log(f"{self.get_preview_display_target_label(target)}: locked = {bool(locked)}.")
                return

            self.write_log(f"Zablokuj/odblokuj: typ {kind} nie ma jeszcze obsługi blokady.")
        except Exception as e:
            self.log_exception("set_selected_preview_lock", e)

    def is_selected_preview_locked_for_menu(self, selected=None):
        """FIX194: stan blokady do etykiety menu."""
        selected = selected or self.get_current_preview_selection()
        if not selected:
            return False
        kind = selected.get("kind", "")
        data = selected.get("data", {}) or {}
        try:
            if kind == "preview_view":
                return self.get_preview_side_locked(data.get("view", ""))
            if kind == "body_area":
                return self.get_preview_side_locked("body")
            if kind == "lid_area":
                return self.get_preview_side_locked("lid")
            if kind == "hole":
                idx = data.get("index")
                return bool(idx is not None and 0 <= idx < len(self.holes) and self.holes[idx].get("locked", False))
            if kind == "text":
                idx = data.get("index")
                return bool(idx is not None and 0 <= idx < len(self.text_items) and self.text_items[idx].get("locked", False))
            if kind == "panel":
                return str(data.get("side", "")).lower() in getattr(self, "preview_locked_panels", set())
            if kind == "pcb_board":
                var = getattr(self, "pcb_board_locked_var", None)
                return bool(var.get()) if var is not None else False
            if kind == "pcb_clip":
                return int(data.get("clip_id", 1) or 1) in getattr(self, "preview_locked_pcb_clips", set())
            if kind == "display":
                target = self.normalize_preview_display_target(data.get("target", "lid_display_window"))
                return target in getattr(self, "preview_locked_display_targets", set())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def show_all_preview_sides_from_context(self):
        """FIX194: pokaż wszystkie główne rzuty z menu kontekstowego."""
        try:
            for side in PREVIEW_LOCK_SIDES:
                var = self.get_preview_side_var(side, "visible")
                if var is not None:
                    var.set(1)
            self.draw_preview()
            self.write_log("Podgląd: pokazano BODY/LID/FRONT/BACK/LEFT/RIGHT.")
        except Exception as e:
            self.log_exception("show_all_preview_sides_from_context", e)

    def show_all_preview_elements_from_context(self):
        """FIX195: przywraca widoczność elementów, które zniknęły przez enabled=false."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (show all preview elements from context).")
            return
        try:
            self.push_undo_state("pokaż wszystkie elementy z menu")
            changed = 0

            for hole in getattr(self, "holes", []):
                if not hole.get("enabled", True):
                    hole["enabled"] = True
                    changed += 1

            for item in getattr(self, "text_items", []):
                if not item.get("enabled", True):
                    item["enabled"] = True
                    changed += 1

            for side in ["front", "back"]:
                var = getattr(self, f"{side}_panel_enabled_var", None)
                if var is not None and not bool(var.get()):
                    var.set(1)
                    changed += 1

            # FIX197E:
            # "Pokaż wszystkie elementy" nie może włączać całych modułów opcjonalnych,
            # których użytkownik świadomie nie używa, np. PCB board, uchwyty krawędziowe,
            # drugi clip albo display/LCD. To ma przywracać elementy ukryte przez menu,
            # a nie aktywować nowe funkcje projektu.
            # Dlatego zostawiamy tu tylko obiekty, które mają własne enabled w listach
            # oraz panele front/back powiązane z edycją ścian. Moduły opcjonalne włącza
            # się wyłącznie ich checkboxami w zakładkach ustawień.

            try:
                self.refresh_holes_tree()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.refresh_texts_tree()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview()
            self.write_log(f"Podgląd: pokazano wszystkie elementy/panele/PCB. Zmieniono: {changed}.")
        except Exception as e:
            self.log_exception("show_all_preview_elements_from_context", e)

    def unlock_all_preview_items_from_context(self):
        """FIX195: usuwa wszystkie blokady edycyjne z podglądu i elementów."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (unlock all preview items from context).")
            return
        try:
            self.push_undo_state("odblokuj wszystko z menu")
            changed = 0

            for side in ["body", "lid", "front", "back", "left", "right"]:
                var = self.get_preview_side_var(side, "locked")
                if var is not None:
                    try:
                        if bool(var.get()):
                            var.set(0)
                            changed += 1
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            for hole in getattr(self, "holes", []):
                if hole.get("locked", False):
                    hole["locked"] = False
                    changed += 1

            for item in getattr(self, "text_items", []):
                if item.get("locked", False):
                    item["locked"] = False
                    changed += 1

            try:
                if getattr(self, "preview_panel_lock_enabled", None) is not None and bool(self.preview_panel_lock_enabled.get()):
                    self.preview_panel_lock_enabled.set(0)
                    changed += 1
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                if getattr(self, "pcb_board_locked_var", None) is not None and bool(self.pcb_board_locked_var.get()):
                    self.pcb_board_locked_var.set(0)
                    changed += 1
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                locked_panels = getattr(self, "preview_locked_panels", set())
                changed += len(locked_panels)
                locked_panels.clear()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                locked_clips = getattr(self, "preview_locked_pcb_clips", set())
                changed += len(locked_clips)
                locked_clips.clear()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                locked_display = getattr(self, "preview_locked_display_targets", set())
                changed += len(locked_display)
                locked_display.clear()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                self.refresh_holes_tree()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.refresh_texts_tree()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview()
            self.write_log(f"Podgląd: odblokowano wszystkie obsługiwane obiekty. Zmieniono: {changed}.")
        except Exception as e:
            self.log_exception("unlock_all_preview_items_from_context", e)

    def on_preview_selected_dimension_editor_visibility_changed(self):
        """Zapisuje i stosuje widoczność karty parametrów zaznaczenia."""
        try:
            visible = bool(self.preview_selected_dimension_editor_visible_var.get())
        except Exception:
            visible = False
        try:
            self.save_app_config()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.draw_preview()
        except Exception as exc:
            try:
                self.log_exception("on_preview_selected_dimension_editor_visibility_changed", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.write_log(
                "Podgląd: pokazano kartę parametrów zaznaczenia."
                if visible else
                "Podgląd: ukryto kartę parametrów zaznaczenia."
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _add_selected_dimension_editor_menu_item(self, menu):
        """Dodaje wspólny przełącznik karty parametrów do menu podglądu."""
        variable = getattr(self, "preview_selected_dimension_editor_visible_var", None)
        if variable is None:
            return
        menu.add_checkbutton(
            label="Pokaż panel parametrów zaznaczenia",
            variable=variable,
            command=self.on_preview_selected_dimension_editor_visibility_changed,
        )

    def on_preview_context_menu(self, event):
        """Menu kontekstowe podglądu po prawym kliknięciu."""
        # FIX272I: zablokowany projekt nie może zmieniać zaznaczenia ani geometrii z podglądu.
        try:
            if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_active = False
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            hb = self.find_preview_hitbox_at(event.x, event.y, prefer_panel=False)
            if hb is not None:
                kind = hb.get("kind")
                data = hb.get("data", {})
                previous_multi = self.get_preview_multi_selection()
                clicked_was_in_group = self.is_preview_element_in_multi_selection(kind, **dict(data or {}))
                self.preview_selected_element = {"kind": kind, "data": dict(data)}
                # FIX272U: prawy klik na elemencie należącym do grupy nie może kasować grupy.
                if kind != "text":
                    self.clear_text_selection_from_preview()
                if kind != "hole":
                    self.clear_hole_selection_from_preview()

                if kind == "hole":
                    idx = data.get("index")
                    if idx is not None and 0 <= idx < len(self.holes):
                        self.editing_hole_index = idx
                        self.select_hole_index(idx)
                        self.set_hole_fields(self.holes[idx])
                elif kind == "text":
                    idx = data.get("index")
                    if idx is not None and 0 <= idx < len(self.text_items):
                        self.editing_text_index = idx
                        self.select_text_index(idx)
                        self.set_text_fields(self.text_items[idx])
                if clicked_was_in_group and len(previous_multi) >= 2:
                    self.preview_multi_selection = previous_multi
                    self.sync_preview_multi_selection_to_trees()
                elif kind == "pcb_clip":
                    clip_id = int(data.get("clip_id", 1) or 1)
                    self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
                self.draw_preview()

            selected = self.get_current_preview_selection()
            menu = tk.Menu(self, tearoff=0)
            if selected is None:
                menu.add_command(label="Brak elementu pod kursorem", state="disabled")
                menu.add_separator()
                menu.add_command(label="Pokaż wszystkie strony/rzuty", command=self.show_all_preview_sides_from_context)
                menu.add_command(label="Pokaż wszystkie elementy", command=self.show_all_preview_elements_from_context)
                menu.add_command(label="Odblokuj wszystko", command=self.unlock_all_preview_items_from_context)
                menu.add_separator()
                menu.add_command(label="Siatka: włącz/wyłącz", command=lambda: (self.preview_grid_enabled_var.set(0 if self.preview_grid_enabled_var.get() else 1), self.draw_preview()))
                menu.add_command(label="Snap: krok = siatka", command=self.set_snap_step_from_grid)
                menu.add_command(label="HUD pozycji: włącz/wyłącz", command=self.toggle_preview_position_hud)
                menu.add_command(label="Guide: włącz/wyłącz", command=self.toggle_preview_selected_guides)
                self._add_selected_dimension_editor_menu_item(menu)
                menu.add_separator()
                self.add_preview_ruler_clear_menu_items(menu)
                menu.add_command(label="Odśw.", command=self.draw_preview)
            else:
                kind = selected.get("kind", "")
                editable_multi_items = self.get_editable_multi_selection_items()
                multi_count = len(editable_multi_items)
                menu.add_command(label=(f"Zaznaczone: grupa {multi_count} elementów" if multi_count >= 2 else f"Zaznaczone: {kind}"), state="disabled")
                menu.add_separator()

                # W1745B: grupowanie/rozgrupowanie jest dostępne bezpośrednio z PPM.
                # To logiczna grupa projektu (group_id), a nie tylko chwilowe
                # zaznaczenie wielu elementów w Canvas.
                manual_group_indices = []
                compound_indices = []
                if kind == "hole":
                    try:
                        manual_group_indices = self._selected_hole_indices_for_manual_group()
                    except Exception:
                        manual_group_indices = []
                    try:
                        compound_indices = self._selected_compound_indices_quiet()
                    except Exception:
                        compound_indices = []
                multi_holes_only = bool(
                    multi_count >= 2
                    and all(isinstance(rec, dict) and rec.get("kind") == "hole" for rec in editable_multi_items)
                )
                if multi_holes_only and len(manual_group_indices) >= 2:
                    menu.add_command(label=f"Grupuj zaznaczone ({len(manual_group_indices)})...", command=self.group_selected_holes)
                if len(compound_indices) >= 2:
                    menu.add_command(label=f"Rozgrupuj preset / grupę ({len(compound_indices)})", command=self.ungroup_selected_compound_preset)
                    menu.add_command(label="Dopasuj preset do zaokrąglonego obrysu...", command=self.fit_selected_compound_preset_to_outline)
                    shape_fit_active = any(
                        bool(self.holes[i].get("shape_fit_active", False))
                        for i in compound_indices if 0 <= i < len(self.holes)
                    )
                    menu.add_command(
                        label="Przywróć wymiary przed dopasowaniem",
                        command=self.restore_selected_compound_preset_shape_fit,
                        state=("normal" if shape_fit_active else "disabled"),
                    )
                    menu.add_command(label="Owiń przez najbliższy narożnik...", command=self.wrap_selected_compound_preset_around_corner)
                    corner_wrap_active = any(
                        bool(self.holes[i].get("corner_wrap_active", False))
                        for i in compound_indices if 0 <= i < len(self.holes)
                    )
                    menu.add_command(
                        label="Margines bezpieczeństwa owijania...",
                        command=self.set_selected_compound_preset_corner_wrap_margin,
                        state=("normal" if corner_wrap_active else "disabled"),
                    )
                    menu.add_command(
                        label="Wyłącz owijanie narożnika",
                        command=self.restore_selected_compound_preset_corner_wrap,
                        state=("normal" if corner_wrap_active else "disabled"),
                    )

                # W1745G: instancję można otworzyć bezpośrednio w graficznym
                # projektancie; callback sam rozszerza jeden człon do całej instancji.
                if kind == "hole":
                    menu.add_command(label="Edytuj preset złożony...", command=self.open_selected_preset_instance_editor)

                # W1745D: PPM -> Kopiuj preset na ścianę. Działa także po
                # kliknięciu jednego członu złożonej instancji — komenda sama
                # rozszerza zaznaczenie do całego presetu/grupy.
                if kind == "hole":
                    try:
                        wall_copy_source = str(self.get_selected_wall_copy_source() or "")
                    except Exception:
                        wall_copy_source = ""
                    if wall_copy_source:
                        wall_copy_menu = tk.Menu(menu, tearoff=0)
                        for _wall, _label in (("front", "FRONT"), ("back", "BACK"), ("left", "LEFT"), ("right", "RIGHT"), ("lid", "LID"), ("bottom", "BOTTOM")):
                            wall_copy_menu.add_command(
                                label=_label,
                                command=lambda wall=_wall: self.copy_multi_selection_to_wall(wall),
                                state=("disabled" if _wall == wall_copy_source else "normal"),
                            )
                        menu.add_cascade(label="Kopiuj preset na ścianę ▶", menu=wall_copy_menu)

                if (multi_holes_only and len(manual_group_indices) >= 2) or len(compound_indices) >= 2 or (kind == "hole" and wall_copy_source):
                    menu.add_separator()

                if multi_count >= 2:
                    group_menu = tk.Menu(menu, tearoff=0)
                    group_menu.add_command(label="Wyrównaj — oś A", command=lambda: self.align_multi_selection_axis(0))
                    group_menu.add_command(label="Wyrównaj — oś B", command=lambda: self.align_multi_selection_axis(1))
                    group_menu.add_separator()
                    group_menu.add_command(label="Przesuń dokładnie — oś A...", command=lambda: self.move_multi_selection_axis_exact(0))
                    group_menu.add_command(label="Przesuń dokładnie — oś B...", command=lambda: self.move_multi_selection_axis_exact(1))
                    group_menu.add_command(label="Seria liniowa — oś A...", command=lambda: self.create_multi_selection_linear_series(0))
                    group_menu.add_command(label="Seria liniowa — oś B...", command=lambda: self.create_multi_selection_linear_series(1))
                    group_menu.add_command(label="Siatka 2D — osie A × B...", command=self.create_multi_selection_grid_series)
                    group_menu.add_command(label="Edytuj parametry grupy...", command=self.edit_multi_selection_properties)
                    group_menu.add_separator()
                    group_menu.add_command(label="Rozmieść równo — oś A", command=lambda: self.distribute_multi_selection_axis(0), state=("normal" if multi_count >= 3 else "disabled"))
                    group_menu.add_command(label="Rozmieść równo — oś B", command=lambda: self.distribute_multi_selection_axis(1), state=("normal" if multi_count >= 3 else "disabled"))
                    group_menu.add_separator()
                    group_menu.add_command(label="Kopiuj grupę   Ctrl+C", command=self.copy_selected_edit_elements)
                    group_menu.add_command(label="Duplikuj grupę   Ctrl+D", command=self.duplicate_selected_edit_elements)
                    group_menu.add_command(label="Wklej kopię   Ctrl+V", command=lambda: self.paste_edit_elements(5.0), state=("normal" if bool(getattr(self, "edit_elements_clipboard", [])) else "disabled"))
                    group_menu.add_separator()
                    group_menu.add_command(label="Zablokuj grupę", command=lambda: self.set_multi_selection_lock(True))
                    group_menu.add_command(label="Odblokuj grupę", command=lambda: self.set_multi_selection_lock(False))
                    group_menu.add_command(label="Ukryj grupę", command=self.hide_multi_selection)
                    menu.add_cascade(label=f"Operacje grupowe ({multi_count})", menu=group_menu)
                    menu.add_separator()
                menu.add_command(label="Fokus na zaznaczeniu   F", command=self.focus_selected_preview)
                menu.add_command(label="Wróć do poprzedniego kadru   Alt+←", command=self.restore_previous_preview_view)
                menu.add_command(label="Informacje o obiekcie", command=self.show_selected_preview_element_info)
                menu.add_separator()
                locked_now = self.is_selected_preview_locked_for_menu(selected)
                menu.add_command(label="Ukryj zaznaczone", command=lambda: self.set_selected_preview_visibility(False))
                menu.add_command(label="Pokaż zaznaczone", command=lambda: self.set_selected_preview_visibility(True))
                menu.add_command(label="Pokaż wszystkie strony/rzuty", command=self.show_all_preview_sides_from_context)
                menu.add_command(label="Pokaż wszystkie elementy", command=self.show_all_preview_elements_from_context)
                menu.add_command(label="Odblokuj wszystko", command=self.unlock_all_preview_items_from_context)
                menu.add_command(label="Siatka: włącz/wyłącz", command=lambda: (self.preview_grid_enabled_var.set(0 if self.preview_grid_enabled_var.get() else 1), self.draw_preview()))
                menu.add_command(label="Snap: krok = siatka", command=self.set_snap_step_from_grid)
                menu.add_command(label="HUD pozycji: włącz/wyłącz", command=self.toggle_preview_position_hud)
                menu.add_command(label="Guide: włącz/wyłącz", command=self.toggle_preview_selected_guides)
                self._add_selected_dimension_editor_menu_item(menu)
                menu.add_separator()
                self.add_preview_ruler_clear_menu_items(menu)
                if locked_now:
                    menu.add_command(label="Odblokuj zaznaczone", command=lambda: self.set_selected_preview_lock(False))
                else:
                    menu.add_command(label="Zablokuj zaznaczone", command=lambda: self.set_selected_preview_lock(True))
                menu.add_separator()
                if kind in ["hole", "text"]:
                    if multi_count >= 2:
                        menu.add_command(label="Kopiuj całą grupę", command=self.copy_selected_edit_elements)
                        menu.add_command(label="Duplikuj całą grupę", command=self.duplicate_selected_edit_elements)
                        menu.add_command(label="Usuń preset / element pod kursorem", command=self.delete_selected_preview_element)
                    else:
                        menu.add_command(label="Kopiuj / duplikuj", command=self.copy_selected_preview_element)
                        menu.add_command(label="Usuń", command=self.delete_selected_preview_element)
                else:
                    menu.add_command(label="Kopiuj / duplikuj", state="disabled")
                    menu.add_command(label="Usuń", state="disabled")
                menu.add_separator()
                menu.add_command(label="Wyrównaj do środka X", command=lambda: self.align_selected_preview_element("x"))
                menu.add_command(label="Wyrównaj do środka Y/Z", command=lambda: self.align_selected_preview_element("yz"))
                menu.add_command(label="Wyrównaj do środka X oraz Y/Z", command=lambda: self.align_selected_preview_element("both"))
                if kind == "pcb_clip":
                    menu.add_separator()
                    menu.add_command(label="PCB: do lewej krawędzi", command=lambda: self.snap_selected_pcb_clip_to_board("left"))
                    menu.add_command(label="PCB: do prawej krawędzi", command=lambda: self.snap_selected_pcb_clip_to_board("right"))
                    menu.add_command(label="PCB: do przedniej krawędzi", command=lambda: self.snap_selected_pcb_clip_to_board("front"))
                    menu.add_command(label="PCB: do tylnej krawędzi", command=lambda: self.snap_selected_pcb_clip_to_board("back"))
                    menu.add_separator()
                    menu.add_command(label="PCB: na środek X", command=lambda: self.snap_selected_pcb_clip_to_board("center_x"))
                    menu.add_command(label="PCB: na środek Y", command=lambda: self.snap_selected_pcb_clip_to_board("center_y"))
                menu.add_separator()
                menu.add_command(label="Cofnij", command=self.undo_project_change)
                menu.add_command(label="Ponów", command=self.redo_project_change)
                menu.add_separator()
                menu.add_command(label="Odśw.", command=self.draw_preview)

            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()
        except Exception as e:
            try:
                self.write_log(f"Błąd menu podglądu: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def delete_selected_preview_element(self):
        """Usuwa zaznaczony obiekt z podglądu, jeśli jest realnym obiektem listowym."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (delete selected preview element).")
            return
        selected = self.get_current_preview_selection()
        if not selected:
            self.write_log("Usuń: brak zaznaczonego obiektu.")
            return

        kind = selected.get("kind")
        data = selected.get("data", {})

        if kind == "hole":
            index = data.get("index")
            if index is None or index < 0 or index >= len(self.holes):
                self.write_log("Usuń: nieprawidłowy otwór.")
                return

            hole = self.holes[index]
            name = hole.get("name", "")
            members = []
            source_name = str(hole.get("preset_source_name", "") or hole.get("group_name", "") or name)
            try:
                instance_id = self.get_hole_preset_instance_id_for_index(index)
                if instance_id:
                    members = self.get_preset_instance_indices(instance_id)
            except Exception:
                members = []
            if len(members) < 2:
                try:
                    group_id = str(hole.get("group_id", "") or "")
                    members = self.get_hole_group_indices(group_id) if group_id else []
                except Exception:
                    members = []

            if len(members) > 1:
                question = (
                    "Usunąć CAŁY preset złożony z podglądu?\n\n"
                    f"{source_name}\nElementów: {len(members)}"
                )
                if not messagebox.askyesno("Usuń preset złożony", question):
                    return
                self.push_undo_state("usunięcie całego presetu złożonego z podglądu")
                for member_index in sorted(set(members), reverse=True):
                    if 0 <= member_index < len(self.holes):
                        self.holes.pop(member_index)
                deleted_count = len(set(members))
                log_text = f"Usuń: usunięto cały preset złożony „{source_name}” ({deleted_count} elementów)."
                undo_detail = f"{source_name} / {deleted_count} elementów"
            else:
                if not messagebox.askyesno("Usuń obiekt", f"Usunąć otwór / preset z podglądu?\n\n{index + 1}. {name}"):
                    return
                self.push_undo_state("usunięcie obiektu z podglądu: otwór")
                self.holes.pop(index)
                log_text = f"Usuń: usunięto otwór/preset {index + 1}: {name}."
                undo_detail = f"{name}"

            self.editing_hole_index = None
            self._active_hole_identity = None
            self.preview_selected_element = None
            try:
                capture = getattr(self, "_preview_arrow_capture_selection", None)
                if isinstance(capture, dict) and str(capture.get("kind", "")) == "hole":
                    self._preview_arrow_capture_selection = None
                    self._preview_arrow_capture_active = False
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.clear_preview_multi_selection()
            if hasattr(self, "preview_draft_hole"):
                self.preview_draft_hole.set(0)
            self.refresh_holes_tree()
            self.draw_preview()
            self.write_log(log_text)
            self.warn_operation_can_be_undone("usunięto otwór/preset z podglądu", undo_detail)
            self.update_selected_preview_toolbar()
            return

        if kind == "text":
            index = data.get("index")
            if index is None or index < 0 or index >= len(self.text_items):
                self.write_log("Usuń: nieprawidłowy tekst.")
                return
            label = self.text_items[index].get("text", "")
            if not messagebox.askyesno("Usuń obiekt", f"Usunąć tekst z podglądu?\n\n{index + 1}. {label}"):
                return
            self.push_undo_state("usunięcie obiektu z podglądu: tekst")
            self.text_items.pop(index)
            self.editing_text_index = None
            self.preview_selected_element = None
            self.clear_preview_multi_selection()
            self.refresh_texts_tree()
            self.draw_preview()
            self.write_log(f"Usuń: usunięto tekst {index + 1}: {label}.")
            self.warn_operation_can_be_undone("usunięto tekst z podglądu", f"{label}")
            return

        self.write_log("Usuń: ten element jest parametrem konstrukcyjnym. Usuwanie z prawego menu jest dostępne dla otworów/presetów i tekstów.")

    def on_preview_floating_overlays_lock_changed(self):
        """FIX278W31: zapisuje wspólną blokadę ruchomych ramek podglądu."""
        try:
            locked = bool(self.preview_floating_overlays_locked_var.get())
            # Przerwij ewentualny rozpoczęty chwyt, aby włączenie blokady
            # nie pozwoliło dokończyć przeciągania.
            if locked and str((getattr(self, "preview_press_hitbox", {}) or {}).get("kind", "")) in {
                "body_space_overlay", "guide_info_box", "position_hud"
            }:
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_active = False
            self.save_app_config()
            self.draw_preview()
            self.write_log(
                "Podgląd: zablokowano przesuwanie ramek BODY, HUD i informacji o prowadnicach."
                if locked else
                "Podgląd: odblokowano przesuwanie ramek BODY, HUD i informacji o prowadnicach."
            )
        except Exception as e:
            self.log_exception("on_preview_floating_overlays_lock_changed", e)

    def preview_floating_overlays_locked(self):
        """Zwraca stan blokady bez zgłaszania błędu podczas startu programu."""
        try:
            return bool(self.preview_floating_overlays_locked_var.get())
        except Exception:
            return False

    def on_preview_floating_overlays_edge_snap_changed(self):
        """FIX278W31: zapisuje ustawienie magnetycznego przyciągania ramek."""
        try:
            self.save_app_config()
            enabled = bool(self.preview_floating_overlays_edge_snap_var.get())
            self.write_log(
                "Podgląd: włączono przyciąganie ruchomych ramek do krawędzi."
                if enabled else
                "Podgląd: wyłączono przyciąganie ruchomych ramek do krawędzi."
            )
        except Exception as e:
            self.log_exception("on_preview_floating_overlays_edge_snap_changed", e)

    def snap_preview_floating_overlay_to_edges(self, overlay_kind, threshold=18.0, margin=8.0):
        """FIX278W31: wyrównuje przesuniętą ramkę do bliskiej krawędzi płótna."""
        try:
            if not bool(self.preview_floating_overlays_edge_snap_var.get()):
                return False
            mapping = {
                "body_space_overlay": ("body_space_overlay_hitbox", "body_space_overlay_offset"),
                "guide_info_box": ("preview_guide_info_box_hitbox", "preview_guide_info_box_offset"),
                "position_hud": ("preview_position_hud_hitbox", "preview_position_hud_offset"),
            }
            hitbox_attr, offset_attr = mapping.get(str(overlay_kind), (None, None))
            if not hitbox_attr:
                return False
            hb = getattr(self, hitbox_attr, None)
            if not isinstance(hb, dict):
                return False
            x1, y1, x2, y2 = [float(v) for v in hb.get("bbox", (0, 0, 0, 0))]
            cw = float(max(1, self.preview_canvas.winfo_width()))
            ch = float(max(1, self.preview_canvas.winfo_height()))
            dx = dy = 0.0
            distances_x = [(abs(x1 - margin), margin - x1), (abs((cw - margin) - x2), (cw - margin) - x2)]
            distances_y = [(abs(y1 - margin), margin - y1), (abs((ch - margin) - y2), (ch - margin) - y2)]
            best_x = min(distances_x, key=lambda item: item[0])
            best_y = min(distances_y, key=lambda item: item[0])
            if best_x[0] <= float(threshold):
                dx = best_x[1]
            if best_y[0] <= float(threshold):
                dy = best_y[1]
            if not dx and not dy:
                return False
            current = getattr(self, offset_attr, {}) or {}
            setattr(self, offset_attr, {
                "dx": float(current.get("dx", 0.0) or 0.0) + dx,
                "dy": float(current.get("dy", 0.0) or 0.0) + dy,
            })
            self.draw_preview()
            return True
        except Exception as e:
            self.log_exception("snap_preview_floating_overlay_to_edges", e)
            return False

    def reset_all_preview_floating_overlays(self):
        """FIX278W29: przywraca domyślne położenie wszystkich ruchomych ramek podglądu."""
        try:
            self.body_space_overlay_offset = {"dx": 0.0, "dy": 0.0}
            self.preview_guide_info_box_offset = {"dx": 0.0, "dy": 0.0}
            self.preview_position_hud_offset = {"dx": 0.0, "dy": 0.0}
            self.save_app_config()
            self.draw_preview()
            try:
                self.write_log("Podgląd: przywrócono domyślne położenie wszystkich ruchomych ramek.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            self.log_exception("reset_all_preview_floating_overlays", e)

    def show_all_preview_overlays(self):
        """FIX278W29: pokazuje podstawowe nakładki i rozwija ramki zwijane."""
        try:
            self.preview_legend_visible_var.set(1)
            self.body_space_overlay_visible_var.set(1)
            self.preview_position_hud_enabled_var.set(1)
            self.preview_legend_collapsed_var.set(0)
            self.body_space_overlay_collapsed_var.set(0)
            self.save_app_config()
            self.draw_preview()
            try:
                self.write_log("Podgląd: pokazano i rozwinięto wszystkie podstawowe nakładki.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            self.log_exception("show_all_preview_overlays", e)

    def reset_preview_floating_overlay_position(self, overlay_kind, redraw=True):
        """FIX278W26: przywraca domyślne położenie wskazanej ruchomej ramki podglądu."""
        try:
            names = {
                "body_space_overlay": "BODY / miejsce na elektronikę",
                "guide_info_box": "informacji o prowadnicach",
                "position_hud": "współrzędnych zaznaczenia",
            }
            attr_map = {
                "body_space_overlay": "body_space_overlay_offset",
                "guide_info_box": "preview_guide_info_box_offset",
                "position_hud": "preview_position_hud_offset",
            }
            attr = attr_map.get(str(overlay_kind))
            if not attr:
                return False
            setattr(self, attr, {"dx": 0.0, "dy": 0.0})
            self.save_app_config()
            if redraw:
                self.draw_preview()
            try:
                self.write_log(f"Podgląd: przywrócono domyślne położenie ramki {names.get(str(overlay_kind), str(overlay_kind))}.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True
        except Exception as e:
            self.log_exception("reset_preview_floating_overlay_position", e)
            return False
