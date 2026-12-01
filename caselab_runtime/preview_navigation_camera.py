"""Kontroler nawigacji i kamery głównego podglądu CaseLab 3D.

FIX278W1310: wydzielenie zoomu, panoramowania, trybu dużego podglądu,
zakładek kamery i historii widoku bez zmiany publicznego API aplikacji.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog


class PreviewNavigationCameraController:
    """Obsługuje kamerę, zoom, pan i zapisane widoki podglądu."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def toggle_max_preview_mode(self):
        """FIX236C: przełącza tryb dużego podglądu bez zmiany geometrii projektu."""
        try:
            new_state = 0 if int(self.max_preview_mode_var.get() or 0) else 1
            self.max_preview_mode_var.set(new_state)
            self.apply_max_preview_mode()
            self.draw_preview()
            self.write_log("Podgląd: tryb duży ON." if new_state else "Podgląd: tryb duży OFF.")
        except Exception as e:
            self.log_exception("toggle_max_preview_mode", e)

    def toggle_left_side_panel(self):
        """FIX278W8: lekki tryb pracy z większym rysunkiem bez pełnego Max podglądu."""
        try:
            pane = getattr(self, "main_paned", None)
            if pane is None:
                return
            try:
                current = int(pane.sashpos(0))
            except Exception:
                current = 380
            collapsed = current <= 90
            if collapsed:
                restore = getattr(self, "_side_panel_restore_sash_pos", None)
                if restore is None:
                    restore = 380
                restore = max(330, int(restore))
                self.after(20, lambda: pane.sashpos(0, restore))
                self.after(140, lambda: pane.sashpos(0, restore))
                if hasattr(self, "side_panel_toggle_var"):
                    self.side_panel_toggle_var.set("Panel boczny")
                self.write_log("UI: przywrócono panel boczny.")
            else:
                if current > 140:
                    self._side_panel_restore_sash_pos = current
                self.after(20, lambda: pane.sashpos(0, 42))
                self.after(140, lambda: pane.sashpos(0, 42))
                if hasattr(self, "side_panel_toggle_var"):
                    self.side_panel_toggle_var.set("Pokaż panel")
                self.write_log("UI: zwinięto panel boczny, rysunek ma więcej miejsca.")
            try:
                self.save_window_layout()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.schedule_preview_update()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("toggle_left_side_panel", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def apply_max_preview_mode(self):
        """FIX249G: działający tryb dużego podglądu.
    
        Po zmianach pasków z FIX249A-F stara logika wywoływała
        apply_preview_controls_visibility(), która wymuszała stały pasek
        i kasowała efekt przycisku Max podgląd. Teraz tryb Max:
        - chowa lewą kolumnę parametrów do wąskiego paska,
        - chowa nagłówek Sterowanie podglądem oraz długi opis,
        - zostawia widoczny pasek zaznaczenia z przyciskiem Normalny.
        Nie zmienia żadnej geometrii projektu ani eksportu.
        """
        try:
            pane = getattr(self, "main_paned", None)
            if pane is None:
                return
    
            active = bool(int(self.max_preview_mode_var.get() or 0))
    
            def _set_button_text(text):
                self.max_preview_toggle_var.set(text)
                try:
                    btn = self.preview_selected_toolbar_buttons.get("max_preview")
                    if btn is not None:
                        btn.configure(text=text)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
            if active:
                try:
                    current = pane.sashpos(0)
                    if current and current > 80:
                        self._normal_preview_sash_pos = current
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
                _set_button_text("Normalny")
    
                # Chowanie górnej sekcji sterowania podglądem daje realny zysk wysokości.
                try:
                    if hasattr(self, "preview_controls_top_frame") and self.preview_controls_top_frame is not None:
                        self.preview_controls_top_frame.grid_remove()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
                # Długi opis podglądu w trybie Max tylko zabiera miejsce.
                try:
                    if hasattr(self, "preview_info_label") and self.preview_info_label is not None:
                        self.preview_info_label.grid_remove()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
                # Zwijamy lewy panel do minimum; wcześniej 300-360 px często wyglądało jak brak działania.
                try:
                    for widget_name in ("tab_button_bar", "notebook"):
                        widget = getattr(self, widget_name, None)
                        if widget is not None:
                            widget.grid_remove()
                    self.after(30, lambda: pane.sashpos(0, 36))
                    self.after(160, lambda: pane.sashpos(0, 36))
                except Exception:
                    try:
                        pane.sashpos(0, 36)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
            else:
                _set_button_text("Max podgląd")
    
                try:
                    if hasattr(self, "preview_controls_top_frame") and self.preview_controls_top_frame is not None:
                        self.preview_controls_top_frame.grid()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
                try:
                    self.apply_preview_info_visibility()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
                try:
                    if hasattr(self, "tab_button_bar") and self.tab_button_bar is not None:
                        self.tab_button_bar.grid()
                    if hasattr(self, "notebook") and self.notebook is not None:
                        self.notebook.grid()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
                try:
                    restore = getattr(self, "_normal_preview_sash_pos", None)
                    if restore is None:
                        restore = max(380, int(self.winfo_width() * 0.33))
                    self.after(30, lambda: pane.sashpos(0, int(restore)))
                    self.after(160, lambda: pane.sashpos(0, int(restore)))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
            self.schedule_preview_update()
        except Exception as e:
            self.log_exception("apply_max_preview_mode", e)

    def get_main_preview_zoom_factor(self):
        """FIX181: aktualny mnożnik zoomu głównego rysunku poglądowego."""
        try:
            return max(0.25, min(4.0, float(getattr(self, "main_preview_zoom_factor", 1.0) or 1.0)))
        except Exception:
            return 1.0

    def update_main_preview_zoom_label(self):
        """FIX181: odświeża opis zoomu głównego podglądu."""
        try:
            factor = self.get_main_preview_zoom_factor()
            value = f"{int(round(factor * 100))}%"
            self.main_preview_zoom_var.set(value)
            if hasattr(self, "main_preview_zoom_preset_var"):
                self.main_preview_zoom_preset_var.set(value)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def set_main_preview_zoom_percent(self, percent, redraw=True):
        """FIX278W34: ustawia dokładny zoom podglądu w zakresie 25–400%."""
        try:
            value = float(str(percent).strip().replace("%", "").replace(",", "."))
            value = max(25.0, min(400.0, value))
            self.main_preview_zoom_factor = value / 100.0
            self.update_main_preview_zoom_label()
            if redraw:
                self.draw_preview()
        except Exception as e:
            self.log_exception("set_main_preview_zoom_percent", e)

    def on_main_preview_zoom_preset_changed(self, event=None):
        """FIX278W34: obsługuje wybór dokładnej skali z listy."""
        try:
            self.set_main_preview_zoom_percent(self.main_preview_zoom_preset_var.get())
            return "break" if event is not None else None
        except Exception:
            return "break" if event is not None else None

    def zoom_main_preview_keyboard_in(self, event=None):
        self.zoom_main_preview_in()
        return "break"

    def zoom_main_preview_keyboard_out(self, event=None):
        self.zoom_main_preview_out()
        return "break"

    def zoom_main_preview_keyboard_reset(self, event=None):
        self.zoom_main_preview_reset()
        return "break"

    def capture_main_preview_view(self):
        """FIX278W35: zwraca bieżący kadr podglądu jako mały, bezpieczny snapshot."""
        try:
            pan_x, pan_y = self.get_main_preview_pan()
            return {
                "zoom": self.get_main_preview_zoom_factor(),
                "pan_x": float(pan_x),
                "pan_y": float(pan_y),
                "projection": self._preview_projection_value(),
            }
        except Exception:
            return {"zoom": 1.0, "pan_x": 0.0, "pan_y": 0.0}

    def capture_preview_scene_state(self):
        """FIX278W45: zapisuje stan warstw i rzutu razem z kadrem kamery."""
        try:
            bool_attrs = {
                "body": "preview_visible_body_var",
                "lid": "preview_visible_lid_var",
                "front": "preview_visible_front_var",
                "back": "preview_visible_back_var",
                "left": "preview_visible_left_var",
                "right": "preview_visible_right_var",
                "body_bottom": "show_body_bottom_preview",
                "lid_inside": "show_lid_inside_preview",
                "grid": "preview_grid_enabled_var",
            }
            state = {}
            for key, attr in bool_attrs.items():
                var = getattr(self, attr, None)
                if var is not None:
                    state[key] = bool(var.get())
            projection = getattr(self, "main_preview_projection", None)
            if projection is not None:
                state["projection"] = str(projection.get() or "auto")
            return state
        except Exception:
            return {}

    def apply_preview_scene_state(self, state):
        """FIX278W45: odtwarza rzut i widoczność zapisane w scenie podglądu."""
        try:
            if not isinstance(state, dict):
                return
            bool_attrs = {
                "body": "preview_visible_body_var",
                "lid": "preview_visible_lid_var",
                "front": "preview_visible_front_var",
                "back": "preview_visible_back_var",
                "left": "preview_visible_left_var",
                "right": "preview_visible_right_var",
                "body_bottom": "show_body_bottom_preview",
                "lid_inside": "show_lid_inside_preview",
                "grid": "preview_grid_enabled_var",
            }
            for key, attr in bool_attrs.items():
                if key in state and hasattr(self, attr):
                    getattr(self, attr).set(1 if bool(state[key]) else 0)
            if "projection" in state and hasattr(self, "main_preview_projection"):
                self.main_preview_projection.set(str(state.get("projection") or "auto"))
        except Exception as e:
            self.log_exception("apply_preview_scene_state", e)

    def get_preview_camera_bookmark(self, slot):
        """FIX278W41: zwraca poprawny zapis kadru albo None."""
        try:
            key = str(int(slot))
            item = dict((getattr(self, "preview_camera_bookmarks", {}) or {}).get(key, {}) or {})
            if not item:
                return None
            return {
                "zoom": max(0.25, min(4.0, float(item.get("zoom", 1.0)))),
                "pan_x": float(item.get("pan_x", 0.0)),
                "pan_y": float(item.get("pan_y", 0.0)),
                "name": str(item.get("name", "") or "").strip(),
                "scene": dict(item.get("scene", {}) or {}),
            }
        except Exception:
            return None

    def get_preview_camera_bookmark_label(self, slot):
        """FIX278W41: czytelny opis slotu używany w menu."""
        item = self.get_preview_camera_bookmark(slot)
        if not item:
            return f"Scena {int(slot)} — pusta"
        name = item.get("name") or f"Scena {int(slot)}"
        return f"{name} — {int(round(item['zoom'] * 100))}%"

    def save_preview_camera_bookmark(self, slot, ask_name=True):
        """FIX278W41: zapisuje bieżący zoom i pan do wybranego slotu."""
        try:
            slot = max(1, min(4, int(slot)))
            current = self.capture_main_preview_view()
            previous = self.get_preview_camera_bookmark(slot)
            default_name = (previous or {}).get("name") or f"Scena {slot}"
            name = default_name
            if ask_name:
                value = simpledialog.askstring(
                    "Zapisz scenę podglądu",
                    f"Nazwa dla sceny {slot}:",
                    initialvalue=default_name,
                    parent=self,
                )
                if value is None:
                    return
                name = str(value).strip() or f"Scena {slot}"
            item = dict(current)
            item["scene"] = self.capture_preview_scene_state()
            item["name"] = name
            self.preview_camera_bookmarks[str(slot)] = item
            self.app_config["preview_camera_bookmarks"] = dict(self.preview_camera_bookmarks)
            self.save_app_config()
            self.refresh_preview_camera_bookmark_menu()
            self.write_log(f"Podgląd: zapisano '{name}' w slocie kadru {slot}.")
        except Exception as e:
            self.log_exception("save_preview_camera_bookmark", e)

    def restore_preview_camera_bookmark(self, slot):
        """FIX278W41: przywraca zapisany kadr i odkłada bieżący widok do historii."""
        try:
            slot = max(1, min(4, int(slot)))
            item = self.get_preview_camera_bookmark(slot)
            if not item:
                self.write_log(f"Podgląd: slot kadru {slot} jest pusty.")
                return
            self.push_main_preview_view_history()
            self.main_preview_zoom_factor = item["zoom"]
            self.main_preview_pan_x = item["pan_x"]
            self.main_preview_pan_y = item["pan_y"]
            self.main_preview_pan_start = None
            self.apply_preview_scene_state(item.get("scene", {}))
            self.update_main_preview_zoom_label()
            self.draw_preview()
            self.write_log(f"Podgląd: przywrócono '{item.get('name') or f'Kadr {slot}'}'.")
        except Exception as e:
            self.log_exception("restore_preview_camera_bookmark", e)

    def clear_preview_camera_bookmark(self, slot):
        """FIX278W41: usuwa pojedynczy zapis kadru po potwierdzeniu."""
        try:
            slot = max(1, min(4, int(slot)))
            item = self.get_preview_camera_bookmark(slot)
            if not item:
                return
            label = item.get("name") or f"Scena {slot}"
            if not messagebox.askyesno("Usuń kadr", f"Usunąć zapisany kadr „{label}”?", parent=self):
                return
            self.preview_camera_bookmarks.pop(str(slot), None)
            self.app_config["preview_camera_bookmarks"] = dict(self.preview_camera_bookmarks)
            self.save_app_config()
            self.refresh_preview_camera_bookmark_menu()
            self.write_log(f"Podgląd: usunięto zapis kadru {slot}.")
        except Exception as e:
            self.log_exception("clear_preview_camera_bookmark", e)

    def clear_all_preview_camera_bookmarks(self):
        """FIX278W41: usuwa wszystkie zapisane kadry."""
        try:
            if not getattr(self, "preview_camera_bookmarks", {}):
                return
            if not messagebox.askyesno("Usuń kadry", "Usunąć wszystkie zapisane kadry podglądu?", parent=self):
                return
            self.preview_camera_bookmarks = {}
            self.app_config["preview_camera_bookmarks"] = {}
            self.save_app_config()
            self.refresh_preview_camera_bookmark_menu()
            self.write_log("Podgląd: usunięto wszystkie zapisane kadry.")
        except Exception as e:
            self.log_exception("clear_all_preview_camera_bookmarks", e)

    def refresh_preview_camera_bookmark_menu(self):
        """FIX278W41: przebudowuje menu kadrów po zapisie, zmianie nazwy lub usunięciu."""
        try:
            menu = getattr(self, "preview_camera_bookmark_menu", None)
            if menu is None:
                return
            menu.delete(0, "end")
            for slot in range(1, 5):
                item = self.get_preview_camera_bookmark(slot)
                submenu = tk.Menu(menu, tearoff=False)
                if item:
                    submenu.add_command(label="Przywróć", command=lambda n=slot: self.restore_preview_camera_bookmark(n))
                    submenu.add_command(label="Nadpisz bieżącą sceną…", command=lambda n=slot: self.save_preview_camera_bookmark(n, ask_name=True))
                    submenu.add_command(label="Usuń", command=lambda n=slot: self.clear_preview_camera_bookmark(n))
                else:
                    submenu.add_command(label="Zapisz bieżącą scenę…", command=lambda n=slot: self.save_preview_camera_bookmark(n, ask_name=True))
                menu.add_cascade(label=self.get_preview_camera_bookmark_label(slot), menu=submenu)
            menu.add_separator()
            menu.add_command(label="Usuń wszystkie zapisane sceny", command=self.clear_all_preview_camera_bookmarks)
        except Exception as e:
            self.log_exception("refresh_preview_camera_bookmark_menu", e)

    def get_project_preview_camera_bookmark(self, slot):
        """FIX278W45: zwraca kadr zapisany wewnątrz aktualnego projektu."""
        try:
            key = str(int(slot))
            item = dict((getattr(self, "project_preview_camera_bookmarks", {}) or {}).get(key, {}) or {})
            if not item:
                return None
            return {
                "zoom": max(0.25, min(4.0, float(item.get("zoom", 1.0)))),
                "pan_x": float(item.get("pan_x", 0.0)),
                "pan_y": float(item.get("pan_y", 0.0)),
                "name": str(item.get("name", "") or "").strip(),
                "scene": dict(item.get("scene", {}) or {}),
            }
        except Exception:
            return None

    def get_project_preview_camera_bookmark_label(self, slot):
        item = self.get_project_preview_camera_bookmark(slot)
        if not item:
            return f"Scena projektu {int(slot)} — pusta"
        name = item.get("name") or f"Scena projektu {int(slot)}"
        return f"{name} — {int(round(item['zoom'] * 100))}%"

    def mark_project_camera_change(self):
        """Oznacza projekt jako zmieniony po edycji jego kadrów."""
        try:
            self.refresh_project_save_status()
        except Exception:
            try:
                self.update_project_save_status()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def save_project_preview_camera_bookmark(self, slot, ask_name=True):
        """FIX278W45: zapisuje bieżący kadr do danych aktualnego projektu."""
        try:
            slot = max(1, min(4, int(slot)))
            current = self.capture_main_preview_view()
            previous = self.get_project_preview_camera_bookmark(slot)
            default_name = (previous or {}).get("name") or f"Scena projektu {slot}"
            name = default_name
            if ask_name:
                value = simpledialog.askstring(
                    "Zapisz scenę projektu",
                    f"Nazwa dla sceny projektu {slot}:",
                    initialvalue=default_name,
                    parent=self,
                )
                if value is None:
                    return
                name = str(value).strip() or f"Scena projektu {slot}"
            item = dict(current)
            item["scene"] = self.capture_preview_scene_state()
            item["name"] = name
            self.project_preview_camera_bookmarks[str(slot)] = item
            self.project_preview_last_view = dict(current)
            self.refresh_project_preview_camera_bookmark_menu()
            self.mark_project_camera_change()
            self.write_log(f"Podgląd: zapisano kadr projektu '{name}' w slocie {slot}.")
        except Exception as e:
            self.log_exception("save_project_preview_camera_bookmark", e)

    def restore_project_preview_camera_bookmark(self, slot):
        """FIX278W45: przywraca kadr należący do aktualnego projektu."""
        try:
            slot = max(1, min(4, int(slot)))
            item = self.get_project_preview_camera_bookmark(slot)
            if not item:
                self.write_log(f"Podgląd: slot projektu {slot} jest pusty.")
                return
            self.push_main_preview_view_history()
            self.main_preview_zoom_factor = item["zoom"]
            self.main_preview_pan_x = item["pan_x"]
            self.main_preview_pan_y = item["pan_y"]
            self.main_preview_pan_start = None
            self.project_preview_last_view = self.capture_main_preview_view()
            self.update_main_preview_zoom_label()
            self.draw_preview()
            self.write_log(f"Podgląd: przywrócono kadr projektu '{item.get('name') or f'Kadr {slot}'}'.")
        except Exception as e:
            self.log_exception("restore_project_preview_camera_bookmark", e)

    def restore_project_last_preview_view(self):
        """FIX278W45: przywraca ostatni widok zapisany razem z projektem."""
        try:
            item = dict(getattr(self, "project_preview_last_view", None) or {})
            if not item:
                self.write_log("Podgląd: projekt nie ma zapisanego ostatniego widoku.")
                return
            self.push_main_preview_view_history()
            self.main_preview_zoom_factor = max(0.25, min(4.0, float(item.get("zoom", 1.0))))
            self.main_preview_pan_x = float(item.get("pan_x", 0.0))
            self.main_preview_pan_y = float(item.get("pan_y", 0.0))
            self.main_preview_pan_start = None
            self.apply_preview_scene_state(item.get("scene", {}))
            self.update_main_preview_zoom_label()
            self.draw_preview()
            self.write_log("Podgląd: przywrócono ostatni widok zapisany z projektem.")
        except Exception as e:
            self.log_exception("restore_project_last_preview_view", e)

    def clear_project_preview_camera_bookmark(self, slot):
        try:
            slot = max(1, min(4, int(slot)))
            item = self.get_project_preview_camera_bookmark(slot)
            if not item:
                return
            label = item.get("name") or f"Scena projektu {slot}"
            if not messagebox.askyesno("Usuń kadr projektu", f"Usunąć zapisany kadr „{label}” z projektu?", parent=self):
                return
            self.project_preview_camera_bookmarks.pop(str(slot), None)
            self.refresh_project_preview_camera_bookmark_menu()
            self.mark_project_camera_change()
            self.write_log(f"Podgląd: usunięto kadr projektu {slot}.")
        except Exception as e:
            self.log_exception("clear_project_preview_camera_bookmark", e)

    def clear_all_project_preview_camera_bookmarks(self):
        try:
            if not getattr(self, "project_preview_camera_bookmarks", {}):
                return
            if not messagebox.askyesno("Usuń kadry projektu", "Usunąć wszystkie kadry zapisane w aktualnym projekcie?", parent=self):
                return
            self.project_preview_camera_bookmarks = {}
            self.refresh_project_preview_camera_bookmark_menu()
            self.mark_project_camera_change()
            self.write_log("Podgląd: usunięto wszystkie kadry aktualnego projektu.")
        except Exception as e:
            self.log_exception("clear_all_project_preview_camera_bookmarks", e)

    def refresh_project_preview_camera_bookmark_menu(self):
        """FIX278W45: odświeża menu kadrów należących do projektu."""
        try:
            menu = getattr(self, "project_preview_camera_bookmark_menu", None)
            if menu is None:
                return
            menu.delete(0, "end")
            has_last = bool(getattr(self, "project_preview_last_view", None))
            menu.add_command(
                label="Przywróć ostatni widok zapisany z projektem",
                command=self.restore_project_last_preview_view,
                state="normal" if has_last else "disabled",
            )
            menu.add_separator()
            for slot in range(1, 5):
                item = self.get_project_preview_camera_bookmark(slot)
                submenu = tk.Menu(menu, tearoff=False)
                if item:
                    submenu.add_command(label="Przywróć", command=lambda n=slot: self.restore_project_preview_camera_bookmark(n))
                    submenu.add_command(label="Nadpisz bieżącą sceną…", command=lambda n=slot: self.save_project_preview_camera_bookmark(n, ask_name=True))
                    submenu.add_command(label="Usuń z projektu", command=lambda n=slot: self.clear_project_preview_camera_bookmark(n))
                else:
                    submenu.add_command(label="Zapisz bieżącą scenę w projekcie…", command=lambda n=slot: self.save_project_preview_camera_bookmark(n, ask_name=True))
                menu.add_cascade(label=self.get_project_preview_camera_bookmark_label(slot), menu=submenu)
            menu.add_separator()
            menu.add_command(label="Usuń wszystkie sceny projektu", command=self.clear_all_project_preview_camera_bookmarks)
        except Exception as e:
            self.log_exception("refresh_project_preview_camera_bookmark_menu", e)

    def push_main_preview_view_history(self):
        """FIX278W35: zapamiętuje kadr przed automatyczną zmianą widoku."""
        try:
            snapshot = self.capture_main_preview_view()
            history = list(getattr(self, "main_preview_view_history", []) or [])
            if history:
                last = history[-1]
                if (abs(float(last.get("zoom", 1.0)) - snapshot["zoom"]) < 1e-9 and
                        abs(float(last.get("pan_x", 0.0)) - snapshot["pan_x"]) < 0.5 and
                        abs(float(last.get("pan_y", 0.0)) - snapshot["pan_y"]) < 0.5):
                    return
            history.append(snapshot)
            limit = max(1, int(getattr(self, "main_preview_view_history_limit", 20) or 20))
            self.main_preview_view_history = history[-limit:]
        except Exception as e:
            self.log_exception("push_main_preview_view_history", e)

    def restore_previous_preview_view(self, event=None):
        """FIX278W35: wraca do kadru zapamiętanego przed Fokus/Dopasuj."""
        try:
            # Nie przechwytujemy Alt+Left podczas edycji tekstu lub wartości pola.
            widget = getattr(event, "widget", None) if event is not None else None
            if widget is not None and widget.winfo_class() in ("Entry", "TEntry", "Text", "TCombobox", "Spinbox", "TSpinbox"):
                return None
            history = list(getattr(self, "main_preview_view_history", []) or [])
            if not history:
                try:
                    self.write_log("Podgląd: brak wcześniejszego kadru do przywrócenia.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return "break" if event is not None else None
            snapshot = history.pop()
            self.main_preview_view_history = history
            self.main_preview_zoom_factor = max(0.25, min(4.0, float(snapshot.get("zoom", 1.0))))
            self.main_preview_pan_x = float(snapshot.get("pan_x", 0.0))
            self.main_preview_pan_y = float(snapshot.get("pan_y", 0.0))
            if hasattr(self, "main_preview_projection") and snapshot.get("projection"):
                self.main_preview_projection.set(str(snapshot.get("projection")))
            self.main_preview_pan_start = None
            self.update_main_preview_zoom_label()
            self.draw_preview()
            return "break" if event is not None else None
        except Exception as e:
            self.log_exception("restore_previous_preview_view", e)
            return "break" if event is not None else None

    def get_selected_preview_canvas_bbox(self):
        """FIX278W35: oblicza wspólny bbox zaznaczonego elementu lub całej grupy."""
        try:
            selected_items = self.get_preview_multi_selection()
            if len(selected_items) < 2:
                current = self.get_current_preview_selection()
                selected_items = [current] if current else []
            if not selected_items:
                return None, 0
    
            boxes = []
            for hb in list(getattr(self, "preview_hitboxes", []) or []):
                candidate = {"kind": hb.get("kind"), "data": dict(hb.get("data", {}) or {})}
                if not any(self.preview_elements_equal(candidate, item) for item in selected_items if item):
                    continue
                try:
                    x1, y1, x2, y2 = [float(v) for v in hb.get("bbox", (0, 0, 0, 0))]
                    if x2 > x1 and y2 > y1:
                        boxes.append((x1, y1, x2, y2))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if not boxes:
                return None, len(selected_items)
            return (
                min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes)
            ), len(selected_items)
        except Exception as e:
            self.log_exception("get_selected_preview_canvas_bbox", e)
            return None, 0

    def focus_selected_preview(self, event=None):
        """FIX278W35: centruje i dopasowuje skalę do zaznaczenia, jak polecenie Focus w CAD."""
        try:
            widget = getattr(event, "widget", None) if event is not None else None
            if widget is not None and widget.winfo_class() in ("Entry", "TEntry", "Text", "TCombobox", "Spinbox", "TSpinbox"):
                return None
    
            bbox, count = self.get_selected_preview_canvas_bbox()
            if bbox is None:
                try:
                    self.write_log("Podgląd: Fokus wymaga zaznaczenia widocznego elementu.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return "break" if event is not None else None
    
            canvas = getattr(self, "preview_canvas", None)
            if canvas is None:
                return "break" if event is not None else None
            canvas_w = max(float(canvas.winfo_width()), 1.0)
            canvas_h = max(float(canvas.winfo_height()), 1.0)
            x1, y1, x2, y2 = bbox
            box_w = max(x2 - x1, 8.0)
            box_h = max(y2 - y1, 8.0)
            old_factor = self.get_main_preview_zoom_factor()
    
            # Zostawiamy wygodny margines, aby obrys zaznaczenia i uchwyty nie dotykały krawędzi.
            margin = 70.0 if count <= 1 else 50.0
            available_w = max(canvas_w - 2.0 * margin, 80.0)
            available_h = max(canvas_h - 2.0 * margin, 80.0)
            ratio = min(available_w / box_w, available_h / box_h)
            new_factor = max(0.25, min(4.0, old_factor * ratio))
            actual_ratio = new_factor / old_factor
    
            old_pan_x, old_pan_y = self.get_main_preview_pan()
            old_center_x = (x1 + x2) / 2.0
            old_center_y = (y1 + y2) / 2.0
            canvas_center_x = canvas_w / 2.0
            canvas_center_y = canvas_h / 2.0
    
            self.push_main_preview_view_history()
            self.main_preview_pan_x = -actual_ratio * (old_center_x - canvas_center_x - old_pan_x)
            self.main_preview_pan_y = -actual_ratio * (old_center_y - canvas_center_y - old_pan_y)
            self.main_preview_zoom_factor = new_factor
            self.main_preview_pan_start = None
            self.update_main_preview_zoom_label()
            self.draw_preview()
            try:
                label = "grupie" if count >= 2 else "elemencie"
                self.write_log(f"Podgląd: Fokus na {label}; skala {int(round(new_factor * 100))}%.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break" if event is not None else None
        except Exception as e:
            self.log_exception("focus_selected_preview", e)
            return "break" if event is not None else None

    def focus_selected_preview_keyboard(self, event=None):
        return self.focus_selected_preview(event)

    def zoom_main_preview_in(self):
        """FIX181: powiększa główny rysunek poglądowy."""
        current_percent = int(round(self.get_main_preview_zoom_factor() * 100.0))
        new_percent = min(400, current_percent + 10)
        self.main_preview_zoom_factor = new_percent / 100.0
        self.update_main_preview_zoom_label()
        if getattr(self, "_preview_after_id", None):
            try:
                self.after_cancel(self._preview_after_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._preview_after_id = None
        self.draw_preview()

    def zoom_main_preview_out(self):
        """FIX181: pomniejsza główny rysunek poglądowy."""
        current_percent = int(round(self.get_main_preview_zoom_factor() * 100.0))
        new_percent = max(25, current_percent - 10)
        self.main_preview_zoom_factor = new_percent / 100.0
        self.update_main_preview_zoom_label()
        if getattr(self, "_preview_after_id", None):
            try:
                self.after_cancel(self._preview_after_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._preview_after_id = None
        self.draw_preview()

    def zoom_main_preview_reset(self):
        """FIX181: resetuje zoom głównego rysunku do 100%."""
        self.main_preview_zoom_factor = 1.0
        self.update_main_preview_zoom_label()
        self.draw_preview()

    def fit_main_preview(self, event=None):
        """FIX278W32: dopasowuje podgląd przez jednoczesny reset zoomu i przesunięcia."""
        try:
            self.push_main_preview_view_history()
            self.main_preview_zoom_factor = 1.0
            self.main_preview_pan_x = 0.0
            self.main_preview_pan_y = 0.0
            self.main_preview_pan_start = None
            self.update_main_preview_zoom_label()
            self.draw_preview()
            return "break" if event is not None else None
        except Exception as e:
            self.log_exception("fit_main_preview", e)
            return "break" if event is not None else None

    def zoom_main_preview_at_pointer(self, event, zoom_in=True):
        """FIX278W32: zmienia zoom wokół punktu wskazanego kursorem, bez uciekania modelu."""
        try:
            old_factor = self.get_main_preview_zoom_factor()
            old_percent = int(round(old_factor * 100.0))
            new_percent = min(400, old_percent + 10) if zoom_in else max(25, old_percent - 10)
            new_factor = new_percent / 100.0
            if abs(new_factor - old_factor) < 1e-9:
                return
    
            canvas = getattr(self, "preview_canvas", None)
            if canvas is None:
                self.main_preview_zoom_factor = new_factor
                self.update_main_preview_zoom_label()
                self.draw_preview()
                return
    
            canvas_w = max(float(canvas.winfo_width()), 1.0)
            canvas_h = max(float(canvas.winfo_height()), 1.0)
            cursor_x = float(getattr(event, "x", canvas_w / 2.0))
            cursor_y = float(getattr(event, "y", canvas_h / 2.0))
            center_x = canvas_w / 2.0
            center_y = canvas_h / 2.0
            old_pan_x, old_pan_y = self.get_main_preview_pan()
            ratio = new_factor / old_factor
    
            # Punkt modelu znajdujący się pod kursorem ma pozostać w tym samym miejscu ekranu.
            self.main_preview_pan_x = (cursor_x - center_x) - ratio * (cursor_x - center_x - old_pan_x)
            self.main_preview_pan_y = (cursor_y - center_y) - ratio * (cursor_y - center_y - old_pan_y)
            self.main_preview_zoom_factor = new_factor
            self.update_main_preview_zoom_label()
            self.draw_preview()
        except Exception as e:
            self.log_exception("zoom_main_preview_at_pointer", e)

    def get_preview_pan_mode(self):
        """FIX238F: zwraca tryb przesuwania podglądu wybrany w UI."""
        try:
            mode = str(self.preview_pan_mode_var.get()).strip()
        except Exception:
            mode = "Rolka"
        if mode not in ["Rolka", "Alt+LPM", "Ctrl+LPM", "LPM tło"]:
            mode = "Rolka"
        return mode

    def on_preview_pan_mode_changed(self, event=None):
        """FIX238F: zapisuje wybór sposobu przesuwania podglądu."""
        try:
            mode = self.get_preview_pan_mode()
            self.preview_pan_mode_var.set(mode)
            self.save_app_config()
            self.write_log(f"Podgląd: tryb przesuwania ustawiony na {mode}.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def is_alt_event(self, event):
        """Rozpoznaje Alt w zdarzeniu Tk na Windows/Linux."""
        try:
            state = int(getattr(event, "state", 0) or 0)
            return bool(state & 0x0008 or state & 0x20000)
        except Exception:
            return False

    def should_start_preview_left_pan(self, event, background_only=False, hitbox=None):
        """FIX238F: czy LPM ma rozpocząć przesuwanie podglądu zamiast edycji elementu."""
        mode = self.get_preview_pan_mode()
        if mode == "Alt+LPM":
            return self.is_alt_event(event)
        if mode == "Ctrl+LPM":
            return self.is_ctrl_event(event)
        if mode == "LPM tło":
            return bool(background_only and hitbox is None)
        return False

    def get_main_preview_pan(self):
        """FIX182: zwraca przesunięcie głównego rysunku w pikselach."""
        try:
            return float(getattr(self, "main_preview_pan_x", 0.0) or 0.0), float(getattr(self, "main_preview_pan_y", 0.0) or 0.0)
        except Exception:
            return 0.0, 0.0

    def center_main_preview(self):
        """FIX182: centruje główny rysunek bez zmiany zoomu."""
        self.main_preview_pan_x = 0.0
        self.main_preview_pan_y = 0.0
        self.main_preview_pan_start = None
        self.draw_preview()

    def on_main_preview_pan_start(self, event):
        """FIX182: start przesuwania głównego rysunku środkowym przyciskiem myszy."""
        try:
            self.main_preview_pan_start = (
                int(getattr(event, "x", 0)),
                int(getattr(event, "y", 0)),
                float(getattr(self, "main_preview_pan_x", 0.0) or 0.0),
                float(getattr(self, "main_preview_pan_y", 0.0) or 0.0),
            )
            return "break"
        except Exception:
            self.main_preview_pan_start = None
            return "break"

    def on_main_preview_pan_drag(self, event):
        """FIX182: przesuwanie głównego rysunku środkowym przyciskiem myszy."""
        try:
            if not self.main_preview_pan_start:
                self.on_main_preview_pan_start(event)
                return "break"
    
            sx, sy, start_pan_x, start_pan_y = self.main_preview_pan_start
            self.main_preview_pan_x = start_pan_x + (int(getattr(event, "x", 0)) - sx)
            self.main_preview_pan_y = start_pan_y + (int(getattr(event, "y", 0)) - sy)
            self.draw_preview()
            return "break"
        except Exception as e:
            self.write_log(f"UWAGA: błąd przesuwania podglądu: {e}")
            return "break"

    def on_main_preview_pan_end(self, event):
        """FIX182: koniec przesuwania głównego rysunku."""
        self.main_preview_pan_start = None
        return "break"

    def set_preview_modifier_key(self, key, pressed):
        """FIX273B: zapisuje rzeczywisty stan Ctrl/Shift z klawiatury."""
        try:
            if key == "ctrl":
                self.preview_ctrl_key_down = bool(pressed)
            elif key == "shift":
                self.preview_shift_key_down = bool(pressed)
            elif key == "space":
                self.preview_space_key_down = bool(pressed)
                canvas = getattr(self, "preview_canvas", None)
                if canvas is not None:
                    try:
                        # Kursor dłoni tylko podczas świadomego użycia Spacji nad podglądem.
                        canvas.configure(cursor="fleur" if pressed else "")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def reset_preview_modifier_keys_if_app_lost_focus(self, event=None):
        """Czyści zapamiętane klawisze tylko po utracie fokusu przez główne okno."""
        try:
            widget = getattr(event, "widget", None)
            if widget is self:
                self.preview_ctrl_key_down = False
                self.preview_shift_key_down = False
                self.preview_space_key_down = False
                try:
                    if hasattr(self, "preview_canvas"):
                        self.preview_canvas.configure(cursor="")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def is_space_event(self, event=None):
        """FIX278W33: zwraca stan chwilowego narzędzia Pan uruchamianego spacją."""
        try:
            return bool(getattr(self, "preview_space_key_down", False))
        except Exception:
            return False

    def is_ctrl_event(self, event):
        try:
            state_ctrl = bool(int(getattr(event, "state", 0) or 0) & 0x0004)
        except Exception:
            state_ctrl = False
        return bool(state_ctrl or getattr(self, "preview_ctrl_key_down", False))

    def on_preview_mousewheel(self, event):
        """FIX181: kółko myszy zoomuje główny rysunek; Shift+kółko obraca aktywny tekst."""
        try:
            delta = 0
            if hasattr(event, "delta") and event.delta:
                delta = 1 if event.delta > 0 else -1
            elif getattr(event, "num", None) == 4:
                delta = 1
            elif getattr(event, "num", None) == 5:
                delta = -1
            if delta == 0:
                return "break"
    
            # Zachowanie starej funkcji: Shift + kółko obraca zaznaczony tekst.
            if self.is_shift_event(event):
                index = self.get_selected_text_index_from_preview()
                if index is not None and 0 <= index < len(self.text_items):
                    step = 5.0
                    try:
                        if self.is_ctrl_event(event):
                            step = 1.0
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    
                    item = dict(self.text_items[index])
                    item["rotate"] = round(float(item.get("rotate", 0)) + delta * step, 3)
                    self.text_items[index] = item
                    self.editing_text_index = index
                    self.preview_selected_element = {"kind": "text", "data": {"index": index}}
                    self.set_text_fields(item)
                    self.refresh_texts_tree()
                    self.select_text_index(index)
                    self.select_app_tab("tab_text")
                    self.draw_preview()
                    self.write_log(
                        f"Podgląd: obrót tekstu {index + 1} ustawiony na {item.get('rotate', 0)}° "
                        f"(krok {step}°)."
                    )
                    return "break"
    
            self.zoom_main_preview_at_pointer(event, zoom_in=(delta > 0))
            return "break"
        except Exception as e:
            self.write_log(f"Błąd obsługi kółka podglądu: {e}")
            return "break"
