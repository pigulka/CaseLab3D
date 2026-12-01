"""FIX278W1650: moduł alignment tools kontrolera zaznaczenia podglądu."""
from __future__ import annotations

import copy
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

class PreviewAlignmentToolsMixin:
    """Tematyczny zestaw metod zachowujący publiczne API CaseLabApp."""

    def move_selected_preview_element_by_arrow(self, event=None):
        controller = self._get_preview_interaction_controller()
        return controller.move_selected_preview_element_by_arrow(event)

    def align_selected_preview_element(self, axis="both"):
        """Wyrównuje zaznaczony element do osi środka."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (align selected preview element).")
            return
        selected = self.get_current_preview_selection()
        if not selected:
            self.write_log("Edycja: brak zaznaczonego elementu do wyrównania.")
            return
        if self.preview_position_edit_is_blocked(selected, "Wyrównanie"):
            return

        kind = selected.get("kind")
        data = selected.get("data", {})
        axis = str(axis or "both").lower()

        def want_x():
            return axis in ["x", "both"]

        def want_yz():
            return axis in ["y", "z", "yz", "both"]

        try:
            if kind == "hole":
                index = data.get("index")
                if index is None or index < 0 or index >= len(self.holes):
                    return
                self.push_undo_state("wyrównanie otworu")
                item = dict(self.holes[index])
                wall = str(item.get("wall", "front")).lower()
                if want_x() and wall in ["front", "back", "lid"]:
                    item["x"] = 0
                if want_x() and wall in ["left", "right"]:
                    item["y"] = 0
                if want_yz() and wall in ["front", "back", "left", "right"]:
                    item["z"] = self.snap_preview_value(self.get_entry_float("case_h", 0) / 2)
                if want_yz() and wall == "lid":
                    item["y"] = 0
                item = self.clamp_hole_position(item)
                self.holes[index] = item
                self.editing_hole_index = index
                self._remember_active_hole_identity(index)
                self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
                self.refresh_holes_tree()
                self.select_hole_index(index)
                self.set_hole_fields(item)
                self.select_app_tab("tab_holes")
                self.draw_preview()
                self.write_log(f"Edycja: wyrównano otwór {index + 1}.")
                return

            if kind == "text":
                index = data.get("index")
                if index is None or index < 0 or index >= len(self.text_items):
                    return
                self.push_undo_state("wyrównanie tekstu")
                item = dict(self.text_items[index])
                wall = str(item.get("wall", "lid")).lower()
                if want_x() and wall in ["front", "back", "lid", "panel_front", "panel_back"]:
                    item["x"] = 0
                if want_x() and wall in ["left", "right"]:
                    item["y"] = 0
                if want_yz() and wall in ["front", "back", "left", "right"]:
                    item["z"] = self.snap_preview_value(self.get_entry_float("case_h", 0) / 2)
                if want_yz() and wall == "lid":
                    item["y"] = 0
                if want_yz() and wall in ["panel_front", "panel_back"]:
                    side = "front" if wall == "panel_front" else "back"
                    item["z"] = self.snap_preview_value(self.get_entry_float(f"{side}_panel_z", 0))
                self.text_items[index] = item
                self.editing_text_index = index
                self.preview_selected_element = {"kind": "text", "data": {"index": index}}
                self.refresh_texts_tree()
                self.select_text_index(index)
                self.set_text_fields(item)
                self.select_app_tab("tab_text")
                self.draw_preview()
                self.write_log(f"Edycja: wyrównano tekst {index + 1}.")
                return

            if kind == "pcb_clip":
                clip_id = int(data.get("clip_id", 1) or 1)
                if clip_id in [1, 2]:
                    self.push_undo_state(f"wyrównanie PCB clip {clip_id}")
                    if want_x():
                        self.set_entry_value(f"pcb_edge_holder_{clip_id}_x", 0)
                    if want_yz():
                        self.set_entry_value(f"pcb_edge_holder_{clip_id}_y", 0)
                    self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
                    self.select_app_tab("tab_screws")
                    self.draw_preview()
                    self.write_log(f"Edycja: wyrównano PCB clip {clip_id}.")
                return

            if kind == "pcb_board":
                if hasattr(self, "pcb_board_locked_var") and bool(self.pcb_board_locked_var.get()):
                    self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
                    self.select_app_tab("tab_screws")
                    self.draw_preview()
                    self.write_log("Edycja: obrys PCB jest zablokowany. Odblokuj go, żeby wyrównać/przesunąć.")
                    return
                self.push_undo_state("wyrównanie obrysu PCB")
                if want_x():
                    self.set_entry_value("pcb_board_x", 0)
                if want_yz():
                    self.set_entry_value("pcb_board_y", 0)
                self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
                self.select_app_tab("tab_screws")
                self.draw_preview()
                self.write_log("Edycja: wyrównano obrys PCB.")
                return

            if kind == "display":
                target = self.normalize_preview_display_target(data.get("target", "lid_display_window"))
                fields = self.get_preview_display_position_fields(target)
                if fields is None:
                    self.write_log(f"Edycja: brak pól pozycji dla {target}.")
                    return
                x_key, y_key = fields
                label = self.get_preview_display_target_label(target)
                self.push_undo_state(f"wyrównanie: {label}")
                if want_x():
                    self.set_entry_value(x_key, 0)
                if want_yz():
                    self.set_entry_value(y_key, 0)
                self.preview_selected_element = {"kind": "display", "data": {"target": target}}
                _display_tab = "tab_lid" if (
                    target.startswith("lid_post_") or target.startswith("lid_hole_")
                ) else "tab_tft"
                self.select_app_tab(_display_tab)
                self.draw_preview()
                self.write_log(f"Edycja: wyrównano {label}.")
                return

            if kind == "panel":
                side = data.get("side", "front")
                if side in ["front", "back"]:
                    self.push_undo_state(f"wyrównanie panelu {side}")
                    if want_x():
                        self.set_entry_value(f"{side}_panel_x", 0)
                    if want_yz():
                        self.set_entry_value(f"{side}_panel_z", self.snap_preview_value(self.get_entry_float("case_h", 0) / 2))
                    self.preview_selected_element = {"kind": "panel", "data": {"side": side}}
                    self.select_app_tab("tab_panels")
                    self.draw_preview()
                    self.write_log(f"Edycja: wyrównano panel {side}.")
                return

            if kind == "post":
                post_id = str(data.get("post_id", "")).lower()
                if post_id in ["fl", "fr", "bl", "br"]:
                    self.push_undo_state(f"wyrównanie słupka {post_id.upper()}")
                    if want_x():
                        self.set_entry_value(f"post_{post_id}_x", 0)
                    if want_yz():
                        self.set_entry_value(f"post_{post_id}_y", 0)
                    self.preview_selected_element = {"kind": "post", "data": {"post_id": post_id.upper()}}
                    self.select_app_tab("tab_screws")
                    self.draw_preview()
                    self.write_log(f"Edycja: wyrównano słupek {post_id.upper()}.")
                return

            self.write_log(f"Edycja: wyrównanie nie jest dostępne dla elementu {kind}.")
        except Exception as e:
            self.write_log(f"Błąd wyrównania elementu: {e}")
