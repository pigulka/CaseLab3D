# -*- coding: utf-8 -*-
"""FIX278W1440 — inspektor i centrum akcji zaznaczonego elementu.

Implementacje otrzymują bezpośrednio instancję CaseLabApp. Zachowuje to
istniejące widżety Tkinter, hitboxy, zaznaczenie oraz kolejność odświeżania.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import ttk as ttk

def _impl__selected_element_action_definitions(self):
    """FIX278G: zwraca bezpieczne akcje dostępne dla aktualnego zaznaczenia."""
    kind, data = self._selected_preview_help_kind()
    aliases = {
        "panel_front": "panel", "panel_back": "panel",
        "label": "text", "text_label": "text",
        "lid_post": "display", "lid_hole": "display", "display_post": "display",
        "post": "pcb_clip", "pcb_mount": "pcb_clip",
        "body": "preview_view", "lid": "preview_view", "edge_label": "preview_view",
    }
    normalized = aliases.get(kind, kind)
    actions = [
        ("Ustawienia", "Przejdź do ustawień elementu", "Otwiera właściwą zakładkę i formularz parametrów zaznaczonego obiektu.", lambda: self._jump_selected_help_to_settings()),
        ("Pomoc", "Pokaż pomoc elementu", "Wyświetla opis, skróty i typowe problemy dotyczące aktualnego zaznaczenia.", self.open_context_help_for_selected_element),
    ]
    if normalized == "hole":
        actions.extend([
            ("Edycja", "Duplikuj element lub grupę", "Tworzy kopię zaznaczonego otworu albo wszystkich zaznaczonych części presetu.", self.duplicate_selected_edit_elements),
            ("Grupa", "Obróć grupę 90° w prawo", "Obraca cały preset złożony wokół środka grupy.", lambda: self.rotate_selected_compound_group_90(True)),
            ("Grupa", "Obróć grupę 90° w lewo", "Obraca cały preset złożony w przeciwnym kierunku.", lambda: self.rotate_selected_compound_group_90(False)),
            ("Grupa", "Odbij grupę w osi A", "Wykonuje lustrzane odbicie całej grupy w pierwszej osi powierzchni.", lambda: self.mirror_selected_compound_group(0)),
            ("Grupa", "Odbij grupę w osi B", "Wykonuje lustrzane odbicie całej grupy w drugiej osi powierzchni.", lambda: self.mirror_selected_compound_group(1)),
            ("Kopie", "Seria kopii grupy…", "Otwiera generator liniowej serii kopii całego presetu złożonego.", self.duplicate_selected_compound_group_array),
            ("Kopie", "Siatka kopii grupy…", "Otwiera generator rzędów i kolumn kopii całego presetu złożonego.", self.duplicate_selected_compound_group_grid),
        ])
    elif normalized == "text":
        actions.append(("Edycja", "Duplikuj napis", "Tworzy kopię zaznaczonego napisu z zachowaniem jego parametrów.", self.duplicate_selected_text))
    elif normalized in ("panel", "pcb_board", "pcb_clip", "display", "preview_view"):
        actions.append(("Nawigacja", "Dopasuj i pokaż w podglądzie", "Odświeża podgląd i pozostawia aktywny widok zaznaczonego elementu.", lambda: self.schedule_preview_update(delay=30, live=False)))
    return kind, data, actions

def _impl__format_selected_preview_properties(self):
    """FIX278K: buduje czytelny opis właściwości aktualnego zaznaczenia."""
    selected = self.get_current_preview_selection()
    if not selected:
        return "Brak zaznaczenia", "Kliknij element w podglądzie, aby zobaczyć jego typ, powierzchnię, pozycję i grupę."
    kind = str(selected.get("kind", "") or "")
    data = selected.get("data", {}) or {}
    labels = {
        "hole": "Otwór / preset", "text": "Napis", "panel": "Panel",
        "pcb_board": "PCB", "pcb_clip": "Mocowanie PCB", "post": "Słupek",
        "display": "Wyświetlacz / LID", "lid_post": "Słupek LID",
        "lid_hole": "Otwór LID", "preview_view": "Ściana / widok",
        "body_area": "BODY", "lid_area": "LID", "edge_label": "Ściana",
    }
    title = labels.get(kind, kind or "Element")
    details = []

    def add(label, value):
        if value is None or value == "":
            return
        if isinstance(value, float):
            value = f"{value:.3f}".rstrip("0").rstrip(".")
        details.append(f"{label}: {value}")

    try:
        if kind == "hole":
            idx = data.get("index")
            if isinstance(idx, int) and 0 <= idx < len(self.holes):
                item = self.holes[idx] or {}
                add("Nr", idx + 1)
                add("Nazwa", item.get("name") or item.get("preset") or item.get("type"))
                add("Powierzchnia", str(item.get("wall", "")).upper())
                for key, label in (("x", "X"), ("y", "Y"), ("z", "Z")):
                    if key in item:
                        add(label, item.get(key))
                gid = str(item.get("group_id", "") or "")
                if gid:
                    count = len(self.get_hole_group_indices(gid))
                    add("Grupa", f"{gid} ({count} elem.)")
                add("Tryb", item.get("feature_mode") or item.get("mode"))
        elif kind in ("text", "label", "text_label"):
            idx = data.get("index")
            if isinstance(idx, int) and 0 <= idx < len(self.text_items):
                item = self.text_items[idx] or {}
                add("Nr", idx + 1)
                add("Tekst", item.get("text") or item.get("label"))
                add("Powierzchnia", str(item.get("wall", item.get("side", ""))).upper())
                for key, label in (("x", "X"), ("y", "Y"), ("z", "Z")):
                    if key in item:
                        add(label, item.get(key))
        elif kind == "panel":
            side = str(data.get("side", "") or "").lower()
            add("Panel", side.upper())
            params = self.get_project_params_snapshot()
            if side in ("front", "back"):
                add("X", params.get(f"{side}_panel_x"))
                add("Z", params.get(f"{side}_panel_z"))
                add("Szerokość", params.get(f"{side}_panel_w"))
                add("Wysokość", params.get(f"{side}_panel_h"))
        elif kind == "pcb_board":
            params = self.get_project_params_snapshot()
            add("X", params.get("pcb_board_x")); add("Y", params.get("pcb_board_y")); add("Z", params.get("pcb_board_z"))
            add("Wymiary", f"{params.get('pcb_board_w', '?')} × {params.get('pcb_board_l', '?')} mm")
        elif kind in ("pcb_clip", "post", "display", "lid_post", "lid_hole"):
            for key, label in (("clip_id", "ID"), ("post_id", "ID"), ("index", "Nr"), ("side", "Powierzchnia"), ("target", "Element")):
                if key in data:
                    value = data.get(key)
                    if key == "index" and isinstance(value, int):
                        value += 1
                    add(label, value)
            for key, label in (("x", "X"), ("y", "Y"), ("z", "Z")):
                if key in data:
                    add(label, data.get(key))
        else:
            for key, label in (("side", "Powierzchnia"), ("view", "Widok"), ("edge", "Ściana"), ("target", "Element"), ("index", "Nr")):
                if key in data:
                    value = data.get(key)
                    if key == "index" and isinstance(value, int):
                        value += 1
                    add(label, value)
            for key, label in (("x", "X"), ("y", "Y"), ("z", "Z")):
                if key in data:
                    add(label, data.get(key))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if not details:
        details.append("Dane podstawowe dostępne po przejściu do ustawień elementu.")
    return title, "   |   ".join(details)

def _impl_update_selected_preview_properties(self):
    """FIX278K: odświeża stały panel właściwości nad podglądem."""
    try:
        title, detail = self._format_selected_preview_properties()
        title_var = getattr(self, "preview_selected_properties_title_var", None)
        detail_var = getattr(self, "preview_selected_properties_detail_var", None)
        if title_var is not None:
            title_var.set(title)
        if detail_var is not None:
            detail_var.set(detail)
        selection = self.get_current_preview_selection()
        button = getattr(self, "preview_selected_properties_copy_button", None)
        if button is not None:
            button.configure(state=("normal" if selection else "disabled"))
        edit_button = getattr(self, "preview_selected_properties_edit_button", None)
        if edit_button is not None:
            editable_kinds = {"hole", "text", "label", "text_label", "panel", "panel_front", "panel_back", "pcb_board"}
            locked = bool(selection and self.is_selected_preview_locked_for_menu(selection))
            edit_button.configure(
                state=(
                    "normal"
                    if selection and str(selection.get("kind", "")) in editable_kinds and not locked
                    else "disabled"
                )
            )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_open_selected_position_editor(self):
    """FIX278K: dokładna edycja pozycji zaznaczenia bez opuszczania podglądu."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (open selected position editor).")
        return
    selected = self.get_current_preview_selection()
    if not selected:
        return
    if self.preview_position_edit_is_blocked(selected, "Dokładna pozycja"):
        return
    kind = str(selected.get("kind", "") or "")
    data = dict(selected.get("data", {}) or {})
    axes = []
    current = {}
    title = "Element"
    target = None
    try:
        if kind == "hole":
            idx = data.get("index")
            if not isinstance(idx, int) or not (0 <= idx < len(self.holes)):
                return
            target = self.holes[idx]
            title = str(target.get("name") or target.get("preset") or f"Otwór {idx + 1}")
            axes = [a for a in ("x", "y", "z") if a in target]
            current = {a: float(target.get(a, 0) or 0) for a in axes}
        elif kind in ("text", "label", "text_label"):
            idx = data.get("index")
            if not isinstance(idx, int) or not (0 <= idx < len(self.text_items)):
                return
            target = self.text_items[idx]
            title = str(target.get("text") or target.get("label") or f"Napis {idx + 1}")
            axes = [a for a in ("x", "y", "z") if a in target]
            current = {a: float(target.get(a, 0) or 0) for a in axes}
        elif kind in ("panel", "panel_front", "panel_back"):
            side = str(data.get("side") or ("front" if kind == "panel_front" else "back" if kind == "panel_back" else "")).lower()
            if side not in ("front", "back"):
                return
            data["side"] = side
            title = f"Panel {side.upper()}"
            axes = ["x", "z"]
            current = {"x": self.get_entry_float(f"{side}_panel_x", 0), "z": self.get_entry_float(f"{side}_panel_z", 0)}
        elif kind == "pcb_board":
            title = "PCB"
            axes = ["x", "y", "z"]
            current = {a: self.get_entry_float(f"pcb_board_{a}", 0) for a in axes}
        else:
            return
    except Exception as exc:
        self.log_exception("open_selected_position_editor", exc)
        return

    win = tk.Toplevel(self)
    win.title(f"Dokładna pozycja — {title}")
    win.resizable(False, False)
    try:
        win.transient(self)
        win.grab_set()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    frame = ttk.Frame(win, padding=12)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=title, font=("Segoe UI", 11, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
    if kind == "hole" and target is not None and str(target.get("group_id", "") or ""):
        gid = str(target.get("group_id"))
        count = len(self.get_hole_group_indices(gid))
        ttk.Label(frame, text=f"Preset złożony: zmiana przesunie całą grupę ({count} elementów).", foreground="#0057b8").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        start_row = 2
    else:
        start_row = 1
    entries = {}
    for offset, axis in enumerate(axes):
        row = start_row + offset
        ttk.Label(frame, text=f"{axis.upper()} [mm]:").grid(row=row, column=0, sticky="e", padx=(0, 8), pady=3)
        var = tk.StringVar(value=f"{current[axis]:.3f}".rstrip("0").rstrip("."))
        ent = ttk.Entry(frame, textvariable=var, width=16)
        ent.grid(row=row, column=1, sticky="w", pady=3)
        entries[axis] = (var, ent)
    info_row = start_row + len(axes)
    ttk.Label(frame, text="Wartości mogą być ujemne. Zmianę można cofnąć przez Ctrl+Z.", foreground="#555555").grid(row=info_row, column=0, columnspan=2, sticky="w", pady=(8, 4))

    def apply_position():
        try:
            values = {}
            for axis, (var, _ent) in entries.items():
                values[axis] = float(str(var.get()).strip().replace(",", "."))
            self.push_undo_state("dokładna pozycja zaznaczenia")
            if kind == "hole":
                idx = data.get("index")
                item = self.holes[idx]
                delta = {a: values[a] - float(item.get(a, 0) or 0) for a in axes}
                gid = str(item.get("group_id", "") or "")
                indices = self.get_hole_group_indices(gid) if gid else [idx]
                for hole_index in indices:
                    hole = self.holes[hole_index]
                    for axis in axes:
                        if axis in hole:
                            hole[axis] = float(hole.get(axis, 0) or 0) + delta[axis]
                self.refresh_holes_tree()
            elif kind in ("text", "label", "text_label"):
                idx = data.get("index")
                for axis in axes:
                    self.text_items[idx][axis] = values[axis]
                if hasattr(self, "refresh_texts_tree"):
                    self.refresh_texts_tree()
            elif kind in ("panel", "panel_front", "panel_back"):
                side = data["side"]
                self.set_entry_value(f"{side}_panel_x", values["x"])
                self.set_entry_value(f"{side}_panel_z", values["z"])
            elif kind == "pcb_board":
                for axis in axes:
                    self.set_entry_value(f"pcb_board_{axis}", values[axis])
            self.draw_preview()
            self.update_selected_preview_toolbar()
            try:
                self.schedule_autosave()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.write_log(f"Dokładna pozycja: ustawiono {title}: " + ", ".join(f"{a.upper()}={values[a]:g}" for a in axes) + " mm.")
            win.destroy()
        except ValueError:
            messagebox.showerror("Dokładna pozycja", "Wpisz poprawne wartości liczbowe.", parent=win)
        except Exception as exc:
            self.log_exception("apply_selected_position", exc)
            messagebox.showerror("Dokładna pozycja", f"Nie udało się ustawić pozycji:\n{exc}", parent=win)

    buttons = ttk.Frame(frame)
    buttons.grid(row=info_row + 1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    ttk.Button(buttons, text="Zastosuj", command=apply_position).pack(side="left")
    ttk.Button(buttons, text="Anuluj", command=win.destroy).pack(side="right")
    try:
        first = entries[axes[0]][1]
        first.focus_set(); first.selection_range(0, "end")
        win.bind("<Return>", lambda _e: apply_position())
        win.bind("<Escape>", lambda _e: win.destroy())
        self.center_child_window_safe(win, 390, 250 + max(0, len(axes)-2)*30)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_copy_selected_preview_properties(self):
    """FIX278K: kopiuje aktualny opis zaznaczenia do schowka."""
    try:
        title, detail = self._format_selected_preview_properties()
        if not self.get_current_preview_selection():
            return
        self.clipboard_clear()
        self.clipboard_append(f"{title}\n{detail}")
        self.update_idletasks()
        self.write_log("Skopiowano właściwości zaznaczonego elementu.")
    except Exception as exc:
        try:
            self.log_exception("copy_selected_preview_properties", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_update_selected_element_quick_actions(self):
    """FIX278I: aktualizuje przyciski akcji widoczne bezpośrednio nad podglądem."""
    settings_button = getattr(self, "preview_selected_quick_settings_button", None)
    more_button = getattr(self, "preview_selected_quick_more_button", None)
    help_button = getattr(self, "preview_selected_quick_help_button", None)
    quick_buttons = getattr(self, "preview_selected_quick_action_buttons", []) or []
    try:
        kind, _data, actions = self._selected_element_action_definitions()
    except Exception:
        kind, actions = None, []

    enabled = bool(kind)
    status_var = getattr(self, "preview_selected_quick_status_var", None)
    if status_var is not None:
        try:
            kind_labels = {
                "hole": "Otwór / preset",
                "text": "Napis",
                "panel": "Panel",
                "pcb_board": "PCB",
                "pcb_clip": "Mocowanie PCB",
                "display": "Wyświetlacz / LID",
                "preview_view": "Ściana / widok",
            }
            status_var.set(
                "Zaznaczone: " + kind_labels.get(str(kind), str(kind))
                if enabled else "Brak zaznaczenia"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    for button in (settings_button, more_button, help_button):
        if button is not None:
            try:
                button.configure(state=("normal" if enabled else "disabled"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Ustawienia i Pomoc mają osobne stałe przyciski. Tutaj pokazujemy
    # maksymalnie dwie najważniejsze operacje właściwe dla typu elementu.
    contextual = [entry for entry in actions if entry[0] not in ("Ustawienia", "Pomoc")]
    self.preview_selected_quick_action_callbacks = [entry[3] for entry in contextual[:2]]
    for index, button in enumerate(quick_buttons):
        try:
            if index < len(contextual):
                _category, label, description, _callback = contextual[index]
                short_label = str(label)
                if len(short_label) > 25:
                    short_label = short_label[:22].rstrip() + "…"
                button.configure(text=short_label, state="normal")
                self.attach_field_tooltip(button, str(description))
            else:
                button.configure(text="—", state="disabled")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_execute_selected_element_quick_action(self, action_index):
    """FIX278I: wykonuje jedną z kontekstowych akcji paska podglądu."""
    try:
        # Odświeżamy definicje tuż przed wykonaniem, aby akcja zawsze
        # dotyczyła aktualnego zaznaczenia, a nie poprzedniego obiektu.
        kind, _data, actions = self._selected_element_action_definitions()
        if not kind:
            return
        contextual = [entry for entry in actions if entry[0] not in ("Ustawienia", "Pomoc")]
        index = int(action_index)
        if index < 0 or index >= len(contextual):
            return
        callback = contextual[index][3]
        callback()
        self.update_selected_preview_toolbar()
    except Exception as exc:
        try:
            self.log_exception("execute_selected_element_quick_action", exc)
            messagebox.showerror("Szybkie akcje", f"Nie udało się wykonać funkcji:\n{exc}", parent=self)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_open_selected_element_action_center(self, parent_window=None):
    """FIX278G/FIX278I: interaktywny panel operacji dla zaznaczonego elementu."""
    kind, data, actions = self._selected_element_action_definitions()
    if not kind:
        try:
            messagebox.showinfo("Dostępne akcje", "Najpierw zaznacz element w podglądzie.", parent=parent_window or self)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return
    win = tk.Toplevel(self)
    win.title("Co mogę zrobić z zaznaczonym elementem?")
    win.geometry("780x560")
    win.minsize(650, 430)
    try:
        win.transient(parent_window or self)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    head = ttk.Frame(win, padding=10)
    head.pack(fill="x")
    ttk.Label(head, text="Co mogę zrobić z zaznaczonym elementem?", font=("Segoe UI", 13, "bold")).pack(anchor="w")
    summary = f"Typ zaznaczenia: {kind}"
    if data:
        vals = []
        for key in ("side", "target", "view", "edge", "index", "clip_id"):
            if key in data:
                vals.append(f"{key}={data.get(key)}")
        if vals:
            summary += "   |   " + ", ".join(vals)
    ttk.Label(head, text=summary, wraplength=730, justify="left").pack(anchor="w", pady=(4, 0))

    content = ttk.Frame(win, padding=(10, 0, 10, 8))
    content.pack(fill="both", expand=True)
    tree = ttk.Treeview(content, columns=("category", "action"), show="headings", height=13)
    tree.heading("category", text="Kategoria")
    tree.heading("action", text="Funkcja")
    tree.column("category", width=120, stretch=False)
    tree.column("action", width=430, stretch=True)
    scroll = ttk.Scrollbar(content, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    action_map = {}
    for idx, (category, label, description, callback) in enumerate(actions):
        iid = tree.insert("", "end", values=(category, label))
        action_map[iid] = (label, description, callback)

    detail_var = tk.StringVar(value="Wybierz funkcję z listy.")
    detail = ttk.Label(win, textvariable=detail_var, wraplength=740, justify="left", padding=(12, 7))
    detail.pack(fill="x")

    def selection_changed(_event=None):
        selected = tree.selection()
        if selected and selected[0] in action_map:
            label, description, _callback = action_map[selected[0]]
            detail_var.set(f"{label}\n{description}")

    def execute_selected(_event=None):
        selected = tree.selection()
        if not selected or selected[0] not in action_map:
            return
        _label, _description, callback = action_map[selected[0]]
        try:
            callback()
        except Exception as exc:
            try:
                self.log_exception("open_selected_element_action_center", exc)
                messagebox.showerror("Dostępne akcje", f"Nie udało się wykonać funkcji:\n{exc}", parent=win)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    tree.bind("<<TreeviewSelect>>", selection_changed)
    tree.bind("<Double-1>", execute_selected)
    buttons = ttk.Frame(win, padding=(10, 0, 10, 10))
    buttons.pack(fill="x")
    ttk.Button(buttons, text="Wykonaj", command=execute_selected).pack(side="left")
    ttk.Button(buttons, text="Przejdź do ustawień", command=lambda: self._jump_selected_help_to_settings(win)).pack(side="left", padx=5)
    ttk.Button(buttons, text="Pomoc elementu", command=self.open_context_help_for_selected_element).pack(side="left", padx=5)
    ttk.Button(buttons, text="Zamknij", command=win.destroy).pack(side="right")
    if tree.get_children():
        first = tree.get_children()[0]
        tree.selection_set(first)
        tree.focus(first)
        selection_changed()
    win.bind("<Escape>", lambda _e: win.destroy())
    win.bind("<Return>", execute_selected)

class SelectedElementInspectorController:
    """Obsługuje właściwości, pozycję i akcje zaznaczonego elementu."""

    def __init__(self, app):
        self.app = app
        # R9.11C: symbole aplikacji wiąże jawny port (app_symbols w nagłówku).
        from caselab_runtime.app_port import ensure_app_symbols_bound

        ensure_app_symbols_bound(app)

    def _selected_element_action_definitions(self):
        return _impl__selected_element_action_definitions(self.app)

    def _format_selected_preview_properties(self):
        return _impl__format_selected_preview_properties(self.app)

    def update_selected_preview_properties(self):
        return _impl_update_selected_preview_properties(self.app)

    def open_selected_position_editor(self):
        return _impl_open_selected_position_editor(self.app)

    def copy_selected_preview_properties(self):
        return _impl_copy_selected_preview_properties(self.app)

    def update_selected_element_quick_actions(self):
        return _impl_update_selected_element_quick_actions(self.app)

    def execute_selected_element_quick_action(self, action_index):
        return _impl_execute_selected_element_quick_action(self.app, action_index)

    def open_selected_element_action_center(self, parent_window=None):
        return _impl_open_selected_element_action_center(self.app, parent_window)

