"""FIX278W1650: moduł clipboard toolbar kontrolera zaznaczenia podglądu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

class PreviewClipboardToolbarMixin:
    """Tematyczny zestaw metod zachowujący publiczne API CaseLabApp."""

    def paste_edit_elements(self, offset_mm=5.0):
        """W1745A: wkleja kopię z nową tożsamością instancji/grupy."""
        if self._project_edit_is_locked():
            self.write_log("Wklejanie zablokowane: projekt jest zablokowany przed zmianami.")
            return 0
        clipboard = list(getattr(self, "edit_elements_clipboard", []) or [])
        if not clipboard:
            self.write_log("Wklej: schowek edycji jest pusty.")
            return 0

        prepared = []
        prepared_holes = []
        for rec in clipboard:
            kind = rec.get("kind")
            item = copy.deepcopy(rec.get("item", {}))
            item["locked"] = False
            item["enabled"] = True
            self._offset_copied_edit_item(item, float(offset_mm))
            if kind == "hole":
                item["name"] = f"{item.get('name', 'otwor')}_copy"
                prepared_holes.append(item)
            elif kind == "text":
                item["text"] = f"{item.get('text', 'tekst')}_copy"
            prepared.append((kind, item))

        copy_stats = self.project_core.presets.reidentify_copied_holes(prepared_holes)
        self.push_undo_state("wklejanie otworów i napisów")
        new_selection = []
        for kind, item in prepared:
            if kind == "hole":
                item = self.clamp_hole_position(item)
                self.holes.append(item)
                new_selection.append({"kind": "hole", "data": {"index": len(self.holes) - 1}})
            elif kind == "text":
                self.text_items.append(item)
                new_selection.append({"kind": "text", "data": {"index": len(self.text_items) - 1}})
        if not new_selection:
            return 0
        self.preview_multi_selection = new_selection if len(new_selection) > 1 else []
        self.preview_selected_element = new_selection[-1]
        self.refresh_holes_tree()
        self.refresh_texts_tree()
        self.sync_preview_multi_selection_to_trees()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.schedule_autosave()
        self.write_log(
            f"Wklejono elementów: {len(new_selection)}; przesunięcie {float(offset_mm):g} mm; "
            f"nowe instancje presetów={copy_stats['instances']}, grupy={copy_stats['groups']}."
        )
        return len(new_selection)

    def duplicate_selected_edit_elements(self):
        if not self.copy_selected_edit_elements():
            return 0
        return self.paste_edit_elements(5.0)

    def copy_selected_edit_elements_shortcut(self, event=None):
        if self._edit_shortcut_native_widget_active():
            return None
        self.copy_selected_edit_elements()
        return "break"

    def paste_edit_elements_shortcut(self, event=None):
        if self._edit_shortcut_native_widget_active():
            return None
        self.paste_edit_elements(5.0)
        return "break"

    def duplicate_selected_edit_elements_shortcut(self, event=None):
        if self._edit_shortcut_native_widget_active():
            return None
        self.duplicate_selected_edit_elements()
        return "break"

    def get_selected_preview_toolbar_summary(self):
        """FIX198: krótki opis zaznaczenia do paska nad podglądem."""
        try:
            selected = self.get_current_preview_selection()
            if not selected:
                return "Zaznaczone: brak"
            text = self.build_preview_position_hud_text()
            if text:
                first = str(text).splitlines()[0]
                return "Zaznaczone: " + first
            return "Zaznaczone: " + str(selected.get("kind", "?"))
        except Exception:
            return "Zaznaczone: błąd odczytu"

    def update_selected_preview_toolbar(self):
        """FIX198: aktualizuje opis i aktywność przycisków paska Zaznaczone."""
        try:
            selected = self.get_current_preview_selection()
            self.preview_selected_toolbar_var.set(self.get_selected_preview_toolbar_summary())
            # FIX278W17: komunikat „Zaznaczone: brak” powtarzał stan
            # „Brak zaznaczenia” z paneli kontekstowych. Pusta etykieta znika,
            # a po zaznaczeniu elementu wraca automatycznie.
            label = getattr(self, "preview_selected_toolbar_label", None)
            if label is not None:
                try:
                    toolbar_visible = bool(self.preview_selected_toolbar_visible_var.get())
                    if selected and toolbar_visible:
                        label.grid()
                    else:
                        label.grid_remove()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            buttons = getattr(self, "preview_selected_toolbar_buttons", {}) or {}
            kind = selected.get("kind", "") if selected else ""

            can_select = bool(selected)
            can_copy_delete = kind in ["hole", "text"]
            can_center = kind in ["hole", "text", "panel", "pcb_board", "pcb_clip", "display", "post"]
            can_snap = can_center
            multi_edit_count = len(self.get_editable_multi_selection_items())
            can_multi_align = multi_edit_count >= 2
            can_multi_distribute = multi_edit_count >= 3
            can_hide = kind in ["hole", "text", "panel", "pcb_board", "pcb_clip", "display", "lid_area", "body_area", "preview_view"]
            can_lock = kind in ["hole", "text", "panel", "pcb_board", "pcb_clip", "display", "lid_area", "body_area", "preview_view"]

            # W1745B: osobny stan grup logicznych (group_id/preset instance),
            # niezależny od chwilowego zaznaczenia wieloelementowego podglądu.
            manual_group_indices = []
            compound_indices = []
            try:
                manual_group_indices = self._selected_hole_indices_for_manual_group()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            can_group_holes = len(manual_group_indices) >= 2
            if can_group_holes:
                try:
                    can_group_holes = len({str(self.holes[i].get("wall", "front") or "front").lower() for i in manual_group_indices}) == 1
                except Exception:
                    can_group_holes = False
            try:
                compound_indices = self._selected_compound_indices_quiet()
            except Exception:
                compound_indices = []
            can_ungroup = len(compound_indices) >= 2
            can_shape_fit = can_ungroup and kind == "hole"
            can_shape_restore = can_shape_fit and any(
                bool(self.holes[i].get("shape_fit_active", False))
                for i in compound_indices if 0 <= i < len(self.holes)
            )
            can_corner_wrap = can_shape_fit
            can_corner_restore = can_shape_fit and any(
                bool(self.holes[i].get("corner_wrap_active", False))
                for i in compound_indices if 0 <= i < len(self.holes)
            )
            # W1745D: kopiowanie na ścianę działa dla pojedynczego otworu,
            # pełnej instancji presetu lub ręcznej grupy leżącej na jednej
            # z sześciu głównych powierzchni.
            try:
                wall_copy_source = str(self.get_selected_wall_copy_source() or "")
            except Exception:
                wall_copy_source = ""
            can_copy_wall = bool(wall_copy_source)

            def set_state(key, enabled):
                btn = buttons.get(key)
                if btn is not None:
                    try:
                        btn.configure(state=("normal" if enabled else "disabled"))
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            set_state("hide", can_select and can_hide)
            set_state("lock", can_select and can_lock)
            set_state("copy", can_select and can_copy_delete)
            set_state("delete", can_select and can_copy_delete)
            set_state("center", can_select and can_center)
            set_state("snap", can_select and can_snap)
            # FIX272T: aktywność pozycji w rozwijanym menu „Grupa”.
            group_states = {
                "group_create": can_group_holes,
                "group_ungroup": can_ungroup,
                "group_edit_instance": kind == "hole" and (can_ungroup or can_copy_wall),
                "group_shape_fit": can_shape_fit,
                "group_shape_restore": can_shape_restore,
                "group_corner_wrap": can_corner_wrap,
                "group_corner_margin": can_corner_restore,
                "group_corner_restore": can_corner_restore,
                "group_copy_wall": can_copy_wall,
                "group_align_a": can_multi_align,
                "group_align_b": can_multi_align,
                "group_move_a": multi_edit_count >= 1,
                "group_move_b": multi_edit_count >= 1,
                "group_series_a": multi_edit_count >= 1,
                "group_series_b": multi_edit_count >= 1,
                "group_grid_2d": multi_edit_count >= 1,
                "group_properties": multi_edit_count >= 1,
                "group_center_a": multi_edit_count >= 1,
                "group_center_b": multi_edit_count >= 1,
                "group_mirror_a": multi_edit_count >= 1,
                "group_mirror_b": multi_edit_count >= 1,
                "group_opposite": multi_edit_count >= 1,
                "group_opposite_mirror": multi_edit_count >= 1,
                "group_dist_a": can_multi_distribute,
                "group_dist_b": can_multi_distribute,
                "group_lock": multi_edit_count >= 1,
                "group_hide": multi_edit_count >= 1,
                "group_copy": multi_edit_count >= 1 or can_copy_delete,
                "group_paste": bool(getattr(self, "edit_elements_clipboard", [])),
                "group_duplicate": multi_edit_count >= 1 or can_copy_delete,
            }
            menu = getattr(self, "group_edit_menu", None)
            indexes = getattr(self, "group_edit_menu_indexes", {}) or {}
            if menu is not None:
                for menu_key, enabled in group_states.items():
                    menu_index = indexes.get(menu_key)
                    if menu_index is not None:
                        try:
                            menu.entryconfigure(menu_index, state=("normal" if enabled else "disabled"))
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            # W1745D: w podmenu wyłącz bieżącą ścianę źródłową, pozostałe
            # sześć kierunków pozostaw dostępne tylko przy poprawnym presecie.
            copy_wall_menu = getattr(self, "group_copy_wall_menu", None)
            copy_wall_indexes = getattr(self, "group_copy_wall_menu_indexes", {}) or {}
            if copy_wall_menu is not None:
                for wall_name, menu_index in copy_wall_indexes.items():
                    try:
                        enabled = can_copy_wall and str(wall_name) != wall_copy_source
                        copy_wall_menu.entryconfigure(menu_index, state=("normal" if enabled else "disabled"))
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            # FIX273F: menu Grupa musi być dostępne także bez zaznaczenia,
            # ponieważ zawiera przełącznik trwałego trybu wielokrotnego wyboru.
            set_state("group_menu", True)
            set_state("group_quick_align_a", can_multi_align)
            set_state("group_quick_align_b", can_multi_align)
            set_state("group_quick_dist_a", can_multi_distribute)
            set_state("group_quick_dist_b", can_multi_distribute)
            try:
                if buttons.get("group_menu") is not None:
                    persistent = bool(getattr(self, "preview_multi_select_mode_var", None) is not None and self.preview_multi_select_mode_var.get())
                    count = len(self.get_preview_multi_selection())
                    if count:
                        buttons["group_menu"].configure(text=f"Grupa {count} ▼", state="normal")
                    else:
                        buttons["group_menu"].configure(text=("Grupa V" if persistent else "Grupa ▼"), state="normal")

                plane_var = getattr(self, "preview_group_plane_var", None)
                if plane_var is not None:
                    group_items = self.get_editable_multi_selection_items()
                    planes = {tuple(rec.get("fields", ())) for rec in group_items}
                    if len(group_items) >= 2 and len(planes) == 1:
                        fields = tuple(group_items[0].get("fields", ()))
                        plane_var.set(f"{len(group_items)} • {fields[0].upper()}/{fields[1].upper()}")
                    elif group_items:
                        plane_var.set(f"{len(group_items)} • różne płaszczyzny")
                    else:
                        plane_var.set("")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # Etykieta blokady pokazuje aktualną akcję.
            try:
                locked = self.is_selected_preview_locked_for_menu(selected) if selected else False
                if buttons.get("lock") is not None:
                    buttons["lock"].configure(text=("Odblokuj" if locked else "Zablokuj"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.update_selected_element_quick_actions()
            self.update_selected_preview_properties()
            # FIX278W8: bez zaznaczenia oba stałe paski oddają wysokość
            # płótnu. Po wybraniu elementu wracają zgodnie z ręcznie
            # zapamiętanym stanem Zwiń/Rozwiń.
            self.apply_preview_compact_bars_visibility(
                schedule_update=False,
                persist=False,
            )
            self.update_context_highlight()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def toolbar_hide_selected_preview_element(self):
        """FIX198: szybkie ukrywanie zaznaczonego elementu z paska."""
        try:
            self.set_selected_preview_visibility(False)
            self.update_selected_preview_toolbar()
        except Exception as e:
            self.log_exception("toolbar_hide_selected_preview_element", e)

    def toolbar_lock_selected_preview_element(self):
        """FIX198: szybkie blokowanie/odblokowanie zaznaczonego elementu z paska."""
        try:
            selected = self.get_current_preview_selection()
            locked = self.is_selected_preview_locked_for_menu(selected) if selected else False
            self.set_selected_preview_lock(not locked)
            self.update_selected_preview_toolbar()
        except Exception as e:
            self.log_exception("toolbar_lock_selected_preview_element", e)

    def snap_value_force(self, value, step=None):
        """FIX198: wymuszone przyciągnięcie do kroku, niezależnie od przełącznika Snap."""
        try:
            if step is None:
                step = self.get_preview_snap_step()
                if step <= 0:
                    step = self.get_preview_grid_step()
            step = float(step)
            if step <= 0:
                return round(float(value), 3)
            return round(round(float(value) / step) * step, 3)
        except Exception:
            return value

    def snap_selected_preview_element_now(self):
        """FIX198: jednorazowo przyciąga zaznaczony element do aktualnego kroku Snap/siatki."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (snap selected preview element now).")
            return
        selected = self.get_current_preview_selection()
        if not selected:
            self.write_log("Snap teraz: brak zaznaczonego elementu.")
            return
        if self.preview_position_edit_is_blocked(selected, "Snap teraz"):
            return

        kind = selected.get("kind", "")
        data = selected.get("data", {}) or {}
        step = self.get_preview_snap_step()
        if step <= 0:
            step = self.get_preview_grid_step()

        try:
            if kind == "hole":
                index = data.get("index")
                if index is None or index < 0 or index >= len(self.holes):
                    return
                self.push_undo_state("snap teraz: otwór")
                item = dict(self.holes[index])
                wall = str(item.get("wall", "front")).lower()
                for field in ["x", "y", "z"]:
                    if field in item:
                        item[field] = self.snap_value_force(item.get(field, 0), step)
                item = self.clamp_hole_position(item)
                self.holes[index] = item
                self.editing_hole_index = index
                self._remember_active_hole_identity(index)
                self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
                self.refresh_holes_tree()
                self.select_hole_index(index)
                self.set_hole_fields(item)
                self.draw_preview()
                self.write_log(f"Snap teraz: otwór {index + 1} przyciągnięty do kroku {step:g} mm.")
                return

            if kind == "text":
                index = data.get("index")
                if index is None or index < 0 or index >= len(self.text_items):
                    return
                self.push_undo_state("snap teraz: tekst")
                item = dict(self.text_items[index])
                for field in ["x", "y", "z"]:
                    if field in item:
                        item[field] = self.snap_value_force(item.get(field, 0), step)
                self.text_items[index] = item
                self.editing_text_index = index
                self.preview_selected_element = {"kind": "text", "data": {"index": index}}
                self.refresh_texts_tree()
                self.select_text_index(index)
                self.set_text_fields(item)
                self.draw_preview()
                self.write_log(f"Snap teraz: tekst {index + 1} przyciągnięty do kroku {step:g} mm.")
                return

            if kind == "panel":
                side = str(data.get("side", "front")).lower()
                if side in ["front", "back"]:
                    self.push_undo_state(f"snap teraz: panel {side}")
                    self.set_entry_value(f"{side}_panel_x", self.snap_value_force(self.get_entry_float(f"{side}_panel_x", 0), step))
                    self.set_entry_value(f"{side}_panel_z", self.snap_value_force(self.get_entry_float(f"{side}_panel_z", 0), step))
                    self.preview_selected_element = {"kind": "panel", "data": {"side": side}}
                    self.draw_preview()
                    self.write_log(f"Snap teraz: panel {side} przyciągnięty do kroku {step:g} mm.")
                return

            if kind == "pcb_board":
                self.push_undo_state("snap teraz: PCB")
                self.set_entry_value("pcb_board_x", self.snap_value_force(self.get_entry_float("pcb_board_x", 0), step))
                self.set_entry_value("pcb_board_y", self.snap_value_force(self.get_entry_float("pcb_board_y", 0), step))
                self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
                self.draw_preview()
                self.write_log(f"Snap teraz: PCB przyciągnięte do kroku {step:g} mm.")
                return

            if kind == "pcb_clip":
                clip_id = int(data.get("clip_id", 1) or 1)
                if clip_id in [1, 2]:
                    self.push_undo_state(f"snap teraz: PCB clip {clip_id}")
                    self.set_entry_value(f"pcb_edge_holder_{clip_id}_x", self.snap_value_force(self.get_entry_float(f"pcb_edge_holder_{clip_id}_x", 0), step))
                    self.set_entry_value(f"pcb_edge_holder_{clip_id}_y", self.snap_value_force(self.get_entry_float(f"pcb_edge_holder_{clip_id}_y", 0), step))
                    self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
                    self.draw_preview()
                    self.write_log(f"Snap teraz: PCB clip {clip_id} przyciągnięty do kroku {step:g} mm.")
                return

            if kind == "display":
                target = self.normalize_preview_display_target(data.get("target", "lid_display_window"))
                fields = self.get_preview_display_position_fields(target)
                if fields is None:
                    self.write_log(f"Snap teraz: brak pól pozycji dla {target}.")
                    return
                x_key, y_key = fields
                label = self.get_preview_display_target_label(target)
                self.push_undo_state(f"snap teraz: {label}")
                self.set_entry_value(x_key, self.snap_value_force(self.get_entry_float(x_key, 0), step))
                self.set_entry_value(y_key, self.snap_value_force(self.get_entry_float(y_key, 0), step))
                self.preview_selected_element = {"kind": "display", "data": {"target": target}}
                self.draw_preview()
                self.write_log(f"Snap teraz: {label} przyciągnięty do kroku {step:g} mm.")
                return

            if kind == "post":
                post_id = str(data.get("post_id", "")).lower()
                if post_id in ["fl", "fr", "bl", "br"]:
                    self.push_undo_state(f"snap teraz: słupek {post_id.upper()}")
                    self.set_entry_value(f"post_{post_id}_x", self.snap_value_force(self.get_entry_float(f"post_{post_id}_x", 0), step))
                    self.set_entry_value(f"post_{post_id}_y", self.snap_value_force(self.get_entry_float(f"post_{post_id}_y", 0), step))
                    self.preview_selected_element = {"kind": "post", "data": {"post_id": post_id.upper()}}
                    self.draw_preview()
                    self.write_log(f"Snap teraz: słupek {post_id.upper()} przyciągnięty do kroku {step:g} mm.")
                return

            self.write_log(f"Snap teraz: element typu {kind} nie ma pozycji do przyciągnięcia.")
        except Exception as e:
            self.log_exception("snap_selected_preview_element_now", e)

    def get_current_preview_selection(self):
        """Zwraca aktualne zaznaczenie elementu z podglądu."""
        try:
            selected = getattr(self, "preview_selected_element", None)
            if isinstance(selected, dict) and selected.get("kind"):
                return selected
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_preview_side_var(self, side, prefix="visible"):
        """FIX194: zwraca IntVar widoczności/blokady dla strony podglądu."""
        try:
            side = str(side or "").strip().lower()
            if side.endswith("_inside"):
                side = side[:-7]
            aliases = {
                "top": "body",
                "body_top": "body",
                "round_body": "body",
                "case_bottom": "body",
                "bottom": "body",
                "lid_top": "lid",
            }
            side = aliases.get(side, side)
            attr = f"preview_{prefix}_{side}_var"
            var = getattr(self, attr, None)
            return var
        except Exception:
            return None
