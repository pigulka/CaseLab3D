"""FIX278W1650: moduł element info kontrolera zaznaczenia podglądu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

class PreviewElementInfoMixin:
    """Tematyczny zestaw metod zachowujący publiczne API CaseLabApp."""

    def on_preview_double_click_info(self, event):
        """FIX277W: dwuklik otwiera dokładne ustawienia wskazanego elementu."""
        try:
            if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_active = False
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            # FIX278W31: przy aktywnej blokadzie dwuklik nie resetuje ramek.
            # Nadal blokujemy zdarzenie na samej ramce, aby nie otwierać ustawień
            # elementu leżącego pod półprzezroczystą nakładką.
            if self.preview_floating_overlays_locked():
                if (self.find_body_space_overlay_hitbox(event.x, event.y) is not None or
                        self.find_preview_guide_info_box_hitbox(event.x, event.y) is not None or
                        self.find_preview_position_hud_hitbox(event.x, event.y) is not None):
                    return "break"
            # FIX278W27: reset ruchomych ramek jest wykonywany wyłącznie
            # dwuklikiem lewego przycisku. Prawy przycisk pozostaje przeznaczony
            # dla menu kontekstowego podglądu.
            if self.find_body_space_overlay_hitbox(event.x, event.y) is not None:
                self.reset_preview_floating_overlay_position("body_space_overlay")
                return "break"
            if self.find_preview_guide_info_box_hitbox(event.x, event.y) is not None:
                self.reset_preview_floating_overlay_position("guide_info_box")
                return "break"
            if self.find_preview_position_hud_hitbox(event.x, event.y) is not None:
                self.reset_preview_floating_overlay_position("position_hud")
                return "break"

            hb = self.find_preview_hitbox_at(event.x, event.y, prefer_panel=False)
            if hb is None:
                return "break"
            kind = hb.get("kind")
            data = dict(hb.get("data", {}) or {})
            self.preview_selected_element = {"kind": kind, "data": data}
            # Załaduj element do jego formularza, a następnie ponownie wymuś
            # dokładne przewinięcie/fokus. Dzięki temu dwuklik zawsze prowadzi
            # do właściwej sekcji, nawet gdy poprzednio aktywna była inna karta.
            self.select_preview_element(kind, data)
            try:
                self.jump_to_selected_element_settings(kind, data)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.write_log("Podgląd: dwuklik — otwarto ustawienia zaznaczonego elementu.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break"
        except Exception as e:
            self.write_log(f"Podgląd: błąd dwukliku do ustawień: {e}")
            return "break"

    def show_selected_preview_element_info(self):
        """Pokazuje / aktualizuje pływające okno informacji o obiekcie."""
        selected = self.get_current_preview_selection()
        if not selected:
            self.write_log("Info: brak zaznaczonego obiektu.")
            return
        try:
            title, body = self.build_preview_element_info(selected.get("kind"), selected.get("data", {}))
            self.show_floating_preview_object_info(title, body)
        except Exception as e:
            self.write_log(f"Info: nie udało się pokazać informacji: {e}")

    def show_floating_preview_object_info(self, title, body):
        """Tworzy pływające okno informacji albo aktualizuje już otwarte."""
        try:
            win = getattr(self, "preview_object_info_window", None)
            if win is None or not win.winfo_exists():
                win = tk.Toplevel(self)
                win.title("CaseLab 3D — informacje o obiekcie")
                win.geometry("520x560")
                win.minsize(420, 320)
                win.transient(self)

                self.preview_object_info_window = win
                self.preview_object_info_title_var = tk.StringVar(value=str(title or "Informacje o obiekcie"))

                header = ttk.Frame(win, padding=(10, 8))
                header.pack(fill="x")
                ttk.Label(
                    header,
                    textvariable=self.preview_object_info_title_var,
                    font=("Segoe UI", 11, "bold")
                ).pack(side="left", fill="x", expand=True)

                ttk.Button(header, text="Odśwież", command=self.refresh_floating_preview_object_info).pack(side="right", padx=(6, 0))
                ttk.Button(header, text="Zamknij", command=self.close_floating_preview_object_info).pack(side="right")

                body_frame = ttk.Frame(win, padding=(10, 0, 10, 10))
                body_frame.pack(fill="both", expand=True)

                scroll = ttk.Scrollbar(body_frame, orient="vertical")
                scroll.pack(side="right", fill="y")

                txt = tk.Text(
                    body_frame,
                    wrap="word",
                    height=22,
                    width=64,
                    yscrollcommand=scroll.set,
                    font=("Consolas", 10)
                )
                txt.pack(side="left", fill="both", expand=True)
                scroll.configure(command=txt.yview)

                self.preview_object_info_text = txt

                def _on_close():
                    self.preview_object_info_window = None
                    self.preview_object_info_text = None
                    self.preview_object_info_title_var = None
                    try:
                        win.destroy()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                win.protocol("WM_DELETE_WINDOW", _on_close)

            self.preview_object_info_title_var.set(str(title or "Informacje o obiekcie"))
            txt = self.preview_object_info_text
            if txt is not None:
                txt.configure(state="normal")
                txt.delete("1.0", "end")
                txt.insert("1.0", str(body or ""))
                txt.configure(state="disabled")

            try:
                win.deiconify()
                win.lift()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            self.write_log(f"Info: błąd pływającego okna: {e}")

    def refresh_floating_preview_object_info(self):
        """Odświeża zawartość pływającego okna dla aktualnie zaznaczonego obiektu."""
        self.show_selected_preview_element_info()

    def close_floating_preview_object_info(self):
        """Zamyka pływające okno informacji."""
        try:
            win = getattr(self, "preview_object_info_window", None)
            self.preview_object_info_window = None
            self.preview_object_info_text = None
            self.preview_object_info_title_var = None
            after_id = getattr(self, "preview_object_info_after_id", None)
            if after_id:
                try:
                    self.after_cancel(after_id)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.preview_object_info_after_id = None
            if win is not None and win.winfo_exists():
                win.destroy()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def update_floating_preview_object_info_if_open(self):
        """Aktualizuje pływające info po zmianie zaznaczonego obiektu."""
        try:
            win = getattr(self, "preview_object_info_window", None)
            if win is not None and win.winfo_exists():
                selected = self.get_current_preview_selection()
                if selected:
                    title, body = self.build_preview_element_info(selected.get("kind"), selected.get("data", {}))
                    self.show_floating_preview_object_info(title, body)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def schedule_floating_preview_object_info_update(self, delay=120):
        """Lekko opóźnione odświeżanie pływającego info, bez migania podczas wpisywania/przeciągania."""
        try:
            win = getattr(self, "preview_object_info_window", None)
            if win is None or not win.winfo_exists():
                return
            after_id = getattr(self, "preview_object_info_after_id", None)
            if after_id:
                try:
                    self.after_cancel(after_id)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.preview_object_info_after_id = self.after(int(delay), self._run_floating_preview_object_info_update)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _run_floating_preview_object_info_update(self):
        self.preview_object_info_after_id = None
        self.update_floating_preview_object_info_if_open()

    def _fmt_mm(self, value):
        try:
            return f"{float(value):.3f}".rstrip("0").rstrip(".") + " mm"
        except Exception:
            return f"{value} mm"

    def _edge_info_rect(self, center_x, center_y, width_x, height_y, total_w, total_h, label_x="X", label_y="Y"):
        """Odległości prostokąta od krawędzi obszaru w mm."""
        try:
            x = float(center_x); y = float(center_y)
            w = abs(float(width_x)); h = abs(float(height_y))
            tw = abs(float(total_w)); th = abs(float(total_h))
            left = x - w / 2
            right = x + w / 2
            bottom = y - h / 2
            top = y + h / 2
            return [
                f"Od lewej krawędzi {label_x}: {self._fmt_mm(left + tw / 2)}",
                f"Od prawej krawędzi {label_x}: {self._fmt_mm(tw / 2 - right)}",
                f"Od dolnej/przedniej krawędzi {label_y}: {self._fmt_mm(bottom + th / 2)}",
                f"Od górnej/tylnej krawędzi {label_y}: {self._fmt_mm(th / 2 - top)}",
            ]
        except Exception:
            return []

    def build_preview_element_info(self, kind, data):
        """Buduje opis pozycji/wymiarów obiektu z podglądu."""
        kind = str(kind or "")
        data = dict(data or {})
        cw = self.get_entry_float("case_w", 0)
        cl = self.get_entry_float("case_l", 0)
        ch = self.get_entry_float("case_h", 0)

        lines = []
        title = "Informacje o obiekcie"

        if kind == "hole":
            index = int(data.get("index", -1))
            if index < 0 or index >= len(self.holes):
                return title, "Nieprawidłowy otwór."
            h = self.holes[index]
            wall = str(h.get("wall", "front")).lower()
            name = h.get("name", "")
            typ = h.get("type", "")
            x = float(h.get("x", 0)); y = float(h.get("y", 0)); z = float(h.get("z", 0))
            w = float(h.get("w", 0)); hh = float(h.get("h", 0))
            title = f"Info: otwór / preset {index + 1}"
            lines += [
                f"Typ obiektu: otwór / preset",
                f"Indeks: {index + 1}",
                f"Nazwa: {name}",
                f"Ściana: {wall}",
                f"Kształt: {typ}",
                f"Pozycja środka: X={self._fmt_mm(x)}   Y={self._fmt_mm(y)}   Z={self._fmt_mm(z)}",
                "Uwaga: X/Y/Z oznacza środek presetu/otworu.",
                f"Wymiary presetu/otworu: W={self._fmt_mm(w)}   H={self._fmt_mm(hh)}",
            ]
            instance = self.project_core.presets.instance_summary(h)
            if instance["is_instance"]:
                lines += [
                    "",
                    "Instancja presetu W1745A:",
                    f"Źródło biblioteczne: {instance['source_name']}",
                    f"ID definicji: {instance['source_id']}",
                    f"ID instancji: {instance['instance_id']}",
                    f"Typ instancji: {instance['kind']}",
                    f"Element instancji: {instance['member_id']}",
                ]
            if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                lines += ["", "Odległości od krawędzi ściany:"]
                lines += self._edge_info_rect(x, z, w, hh, cw, ch, "obudowy", "wysokości")
            elif wall in ["left", "left_inside", "right", "right_inside"]:
                lines += ["", "Odległości od krawędzi ściany bocznej:"]
                lines += self._edge_info_rect(y, z, w, hh, cl, ch, "długości", "wysokości")
            elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                label = "pokrywki" if wall in ["lid", "lid_inside"] else "spodu"
                lines += ["", f"Odległości od krawędzi {label}:"]
                lines += self._edge_info_rect(x, y, w, hh, cw, cl, f"{label} X", f"{label} Y")
            return title, "\n".join(lines)

        if kind == "text":
            index = int(data.get("index", -1))
            if index < 0 or index >= len(self.text_items):
                return title, "Nieprawidłowy tekst."
            t = self.text_items[index]
            wall = str(t.get("wall", "lid")).lower()
            content = t.get("text", "")
            x = float(t.get("x", 0)); y = float(t.get("y", 0)); z = float(t.get("z", 0))
            size = float(t.get("size", 0)); depth = float(t.get("depth", 0)); rot = float(t.get("rotate", 0))
            approx_w = max(size * 0.62 * max(len(str(content)), 1), 0)
            approx_h = max(size * 1.1, 0)
            title = f"Info: tekst {index + 1}"
            lines += [
                "Typ obiektu: tekst",
                f"Indeks: {index + 1}",
                f"Treść: {content}",
                f"Ściana: {wall}",
                f"Pozycja środka/zakotwiczenia: X={self._fmt_mm(x)}   Y={self._fmt_mm(y)}   Z={self._fmt_mm(z)}",
                "Uwaga: dla tekstu X/Y/Z to punkt zakotwiczenia tekstu, a odległości od krawędzi są szacowane z obrysu tekstu.",
                f"Wysokość fontu: {self._fmt_mm(size)}",
                f"Szacowany obrys tekstu: {self._fmt_mm(approx_w)} x {self._fmt_mm(approx_h)}",
                f"Głębokość/wypukłość: {self._fmt_mm(depth)}",
                f"Obrót: {rot:g}°",
            ]
            if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                lines += ["", "Szacowane odległości od krawędzi:"]
                lines += self._edge_info_rect(x, z, approx_w, approx_h, cw, ch, "X", "Z")
            elif wall in ["left", "left_inside", "right", "right_inside"]:
                lines += ["", "Szacowane odległości od krawędzi:"]
                lines += self._edge_info_rect(y, z, approx_w, approx_h, cl, ch, "Y", "Z")
            elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                label = "pokrywki" if wall in ["lid", "lid_inside"] else "spodu"
                lines += ["", f"Szacowane odległości od krawędzi {label}:"]
                lines += self._edge_info_rect(x, y, approx_w, approx_h, cw, cl, "X", "Y")
            return title, "\n".join(lines)

        if kind == "pcb_board":
            x = self.get_entry_float("pcb_board_x", 0)
            y = self.get_entry_float("pcb_board_y", 0)
            z = self.get_entry_float("pcb_board_z", 0)
            w = self.get_entry_float("pcb_board_w", 0)
            l = self.get_entry_float("pcb_board_l", 0)
            th = self.get_entry_float("pcb_board_th", 0)
            locked = bool(self.pcb_board_locked_var.get()) if hasattr(self, "pcb_board_locked_var") else False
            title = "Info: obrys PCB"
            lines += [
                "Typ obiektu: pomocniczy obrys PCB",
                f"Lock: {'TAK' if locked else 'NIE'}",
                f"Pozycja środka: X={self._fmt_mm(x)}   Y={self._fmt_mm(y)}   Z={self._fmt_mm(z)}",
                "Uwaga: X/Y/Z oznacza środek obrysu PCB.",
                f"Wymiary PCB: {self._fmt_mm(w)} x {self._fmt_mm(l)}",
                f"Grubość PCB: {self._fmt_mm(th)}",
                "",
                "Odległości od krawędzi obudowy:",
            ]
            lines += self._edge_info_rect(x, y, w, l, cw, cl, "X", "Y")
            return title, "\n".join(lines)

        if kind == "pcb_clip":
            clip_id = int(data.get("clip_id", 1) or 1)
            side = self.pcb_edge_holder_side.get() if hasattr(self, "pcb_edge_holder_side") else "front"
            x = self.get_entry_float(f"pcb_edge_holder_{clip_id}_x", 0)
            y = self.get_entry_float(f"pcb_edge_holder_{clip_id}_y", 0)
            z = self.get_entry_float(f"pcb_edge_holder_{clip_id}_z", 0)
            length = self.get_entry_float("pcb_edge_holder_len", 0)
            depth = self.get_entry_float("pcb_edge_holder_depth", 0)
            slot = self.get_entry_float("pcb_edge_holder_slot_h", 0)
            wall = self.get_entry_float("pcb_edge_holder_wall", 0)
            lip = self.get_entry_float("pcb_edge_holder_lip", 0)
            if side in ["front", "back"]:
                w_x, l_y = length, depth
            else:
                w_x, l_y = depth, length
            title = f"Info: PCB clip {clip_id}"
            lines += [
                f"Typ obiektu: uchwyt PCB clip {clip_id}",
                f"Kierunek wsuwania: {side}",
                f"Pozycja środka: X={self._fmt_mm(x)}   Y={self._fmt_mm(y)}   Z={self._fmt_mm(z)}",
                "Uwaga: X/Y/Z oznacza środek rzutu uchwytu PCB.",
                f"Wymiary rzutu XY: {self._fmt_mm(w_x)} x {self._fmt_mm(l_y)}",
                f"Długość uchwytu: {self._fmt_mm(length)}",
                f"Głębokość uchwytu: {self._fmt_mm(depth)}",
                f"Szczelina PCB: {self._fmt_mm(slot)}",
                f"Ścianka: {self._fmt_mm(wall)}",
                f"Górna warga: {self._fmt_mm(lip)}",
                "",
                "Odległości od krawędzi obudowy:",
            ]
            lines += self._edge_info_rect(x, y, w_x, l_y, cw, cl, "X", "Y")
            return title, "\n".join(lines)

        if kind == "display":
            x = self.get_entry_float("lid_display_x", 0)
            y = self.get_entry_float("lid_display_y", 0)
            ww = self.get_entry_float("lid_display_window_w", 0)
            wh = self.get_entry_float("lid_display_window_h", 0)
            pw = self.get_entry_float("lid_display_pocket_w", 0)
            ph = self.get_entry_float("lid_display_pocket_h", 0)
            title = "Info: wyświetlacz/TFT"
            lines += [
                "Typ obiektu: wyświetlacz/TFT na pokrywce",
                f"Pozycja środka: X={self._fmt_mm(x)}   Y={self._fmt_mm(y)}",
                "Uwaga: X/Y oznacza środek okna wyświetlacza.",
                f"Okno: {self._fmt_mm(ww)} x {self._fmt_mm(wh)}",
                f"Kieszeń: {self._fmt_mm(pw)} x {self._fmt_mm(ph)}",
                "",
                "Odległości okna od krawędzi pokrywki:",
            ]
            lines += self._edge_info_rect(x, y, ww, wh, cw, cl, "X", "Y")
            return title, "\n".join(lines)

        if kind == "panel":
            side = str(data.get("side", "front")).lower()
            x = self.get_entry_float(f"{side}_panel_x", 0)
            z = self.get_entry_float(f"{side}_panel_z", 0)
            w = self.get_entry_float(f"{side}_panel_w", 0)
            h = self.get_entry_float(f"{side}_panel_h", 0)
            title = f"Info: panel {side}"
            lines += [
                f"Typ obiektu: panel {side}",
                f"Pozycja środka: X={self._fmt_mm(x)}   Z={self._fmt_mm(z)}",
                "Uwaga: X/Z oznacza środek panelu.",
                f"Wymiary: {self._fmt_mm(w)} x {self._fmt_mm(h)}",
                "",
                "Odległości od krawędzi ściany:",
            ]
            lines += self._edge_info_rect(x, z, w, h, cw, ch, "X", "Z")
            return title, "\n".join(lines)

        if kind == "post":
            post_id = str(data.get("post_id", "")).lower()
            x = self.get_entry_float(f"post_{post_id}_x", 0)
            y = self.get_entry_float(f"post_{post_id}_y", 0)
            d = self.get_entry_float("body_post_d", 0)
            h = self.get_entry_float("body_post_h", 0)
            mode = getattr(self, f"post_{post_id}_mode").get() if hasattr(self, f"post_{post_id}_mode") else ""
            title = f"Info: słupek {post_id.upper()}"
            lines += [
                f"Typ obiektu: słupek {post_id.upper()}",
                f"Tryb: {mode}",
                f"Pozycja środka: X={self._fmt_mm(x)}   Y={self._fmt_mm(y)}   Z=0 mm",
                "Uwaga: X/Y oznacza środek słupka.",
                f"Średnica: {self._fmt_mm(d)}",
                f"Wysokość: {self._fmt_mm(h)}",
                "",
                "Odległości od krawędzi obudowy:",
            ]
            lines += self._edge_info_rect(x, y, d, d, cw, cl, "X", "Y")
            return title, "\n".join(lines)

        return title, f"Typ obiektu: {kind}\nDane: {data}"

    def copy_selected_preview_element(self):
        """Kopiuje zaznaczony otwór albo tekst z lekkim przesunięciem."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (copy selected preview element).")
            return
        selected = self.get_current_preview_selection()
        if not selected:
            self.write_log("Edycja: brak zaznaczonego elementu do kopiowania.")
            return

        kind = selected.get("kind")
        data = selected.get("data", {})
        offset = self.get_preview_snap_step() or 1.0

        if kind == "hole":
            index = data.get("index")
            if index is None or index < 0 or index >= len(self.holes):
                self.write_log("Edycja: nie można skopiować otworu.")
                return

            self.push_undo_state("kopiowanie otworu")
            item = dict(self.holes[index])
            item["name"] = f"{item.get('name', 'otwor')}_copy"
            wall = str(item.get("wall", "front")).lower()
            if wall in ["front", "back", "lid"]:
                item["x"] = self.snap_preview_value(float(item.get("x", 0)) + offset)
            elif wall in ["left", "left_inside", "right", "right_inside"]:
                item["y"] = self.snap_preview_value(float(item.get("y", 0)) + offset)
            self.project_core.presets.reidentify_copied_holes([item])
            item = self.clamp_hole_position(item)
            self.holes.append(item)
            new_index = len(self.holes) - 1
            self.editing_hole_index = new_index
            self._remember_active_hole_identity(new_index)
            self.preview_selected_element = {"kind": "hole", "data": {"index": new_index}}
            self.refresh_holes_tree()
            self.select_hole_index(new_index)
            self.set_hole_fields(item)
            self.select_app_tab("tab_holes")
            self.draw_preview()
            self.write_log(f"Edycja: skopiowano otwór {index + 1} jako {new_index + 1}.")
            return

        if kind == "text":
            index = data.get("index")
            if index is None or index < 0 or index >= len(self.text_items):
                self.write_log("Edycja: nie można skopiować tekstu.")
                return

            self.push_undo_state("kopiowanie tekstu")
            item = dict(self.text_items[index])
            item["text"] = f"{item.get('text', '')}_copy"
            wall = str(item.get("wall", "lid")).lower()
            if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                item["x"] = self.snap_preview_value(float(item.get("x", 0)) + offset)
            elif wall in ["left", "right", "lid"]:
                item["y"] = self.snap_preview_value(float(item.get("y", 0)) + offset)
            self.text_items.append(item)
            new_index = len(self.text_items) - 1
            self.editing_text_index = new_index
            self.preview_selected_element = {"kind": "text", "data": {"index": new_index}}
            self.refresh_texts_tree()
            self.select_text_index(new_index)
            self.set_text_fields(item)
            self.select_app_tab("tab_text")
            self.draw_preview()
            self.write_log(f"Edycja: skopiowano tekst {index + 1} jako {new_index + 1}.")
            return

        self.write_log("Edycja: kopiowanie jest dostępne dla otworów i tekstów.")

    def snap_selected_pcb_clip_to_board(self, mode):
        """Przyciąga zaznaczony uchwyt PCB do krawędzi pomocniczego obrysu PCB.

        FIX155:
        Krawędź PCB nie oznacza środka uchwytu. Uchwyt ma własny wymiar,
        więc ustawiamy jego środek z odsunięciem o połowę szerokości/głębokości.
        Dzięki temu cały clip zostaje wewnątrz obrysu PCB.
        """
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (snap selected pcb clip to board).")
            return
        selected = self.get_current_preview_selection()
        if not selected or selected.get("kind") != "pcb_clip":
            self.write_log("PCB: najpierw zaznacz uchwyt PCB clip 1/2.")
            return
        if self.preview_position_edit_is_blocked(selected, "Przyciąganie PCB"):
            return

        data = selected.get("data", {})
        try:
            clip_id = int(data.get("clip_id", 1) or 1)
        except Exception:
            clip_id = 1

        if clip_id not in [1, 2]:
            self.write_log("PCB: nieprawidłowy uchwyt PCB.")
            return

        try:
            pcb_x = self.get_entry_float("pcb_board_x", 0)
            pcb_y = self.get_entry_float("pcb_board_y", 0)
            pcb_w = self.get_entry_float("pcb_board_w", 0)
            pcb_l = self.get_entry_float("pcb_board_l", 0)
            clip_len = self.get_entry_float("pcb_edge_holder_len", 0)
            clip_depth = self.get_entry_float("pcb_edge_holder_depth", 0)
            clip_side = self.pcb_edge_holder_side.get() if hasattr(self, "pcb_edge_holder_side") else "front"
        except Exception as e:
            self.write_log(f"PCB: nie można odczytać obrysu PCB: {e}")
            return

        if pcb_w <= 0 or pcb_l <= 0:
            self.write_log("PCB: obrys PCB ma niepoprawny wymiar.")
            return

        # Wymiary prostokąta uchwytu w rzucie X/Y zależą od kierunku wsuwania.
        if clip_side in ["front", "back"]:
            clip_w_x = clip_len
            clip_l_y = clip_depth
        else:
            clip_w_x = clip_depth
            clip_l_y = clip_len

        half_x = max(float(clip_w_x), 0) / 2
        half_y = max(float(clip_l_y), 0) / 2

        mode = str(mode or "").lower()
        x_key = f"pcb_edge_holder_{clip_id}_x"
        y_key = f"pcb_edge_holder_{clip_id}_y"

        self.push_undo_state(f"przyciągnięcie PCB clip {clip_id} do obrysu PCB")

        if mode == "left":
            self.set_entry_value(x_key, self.snap_preview_value(pcb_x - pcb_w / 2 + half_x))
        elif mode == "right":
            self.set_entry_value(x_key, self.snap_preview_value(pcb_x + pcb_w / 2 - half_x))
        elif mode == "front":
            self.set_entry_value(y_key, self.snap_preview_value(pcb_y - pcb_l / 2 + half_y))
        elif mode == "back":
            self.set_entry_value(y_key, self.snap_preview_value(pcb_y + pcb_l / 2 - half_y))
        elif mode == "center_x":
            self.set_entry_value(x_key, self.snap_preview_value(pcb_x))
        elif mode == "center_y":
            self.set_entry_value(y_key, self.snap_preview_value(pcb_y))
        else:
            self.write_log(f"PCB: nieznany tryb przyciągania: {mode}")
            return

        self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
        self.select_app_tab("tab_screws")
        self.draw_preview()
        self.write_log(f"PCB: ustawiono PCB clip {clip_id} wewnątrz obrysu płytki: {mode}.")
