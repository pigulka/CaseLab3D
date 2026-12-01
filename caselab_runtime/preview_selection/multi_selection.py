"""FIX278W1650: moduł multi selection kontrolera zaznaczenia podglądu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

from caselab_core.preset_wall_copy import (
    COPY_WALLS, COPY_WALL_LABELS, apply_local_ab, fit_local_group_to_wall,
    item_to_local_ab, normalize_copy_wall, restore_full_single_wall_geometry,
    wall_copy_collision_report,
)

class PreviewMultiSelectionMixin:
    """Tematyczny zestaw metod zachowujący publiczne API CaseLabApp."""

    def distribute_multi_selection_axis(self, axis_index):
        """Rozmieszcza środki grupy równomiernie między skrajnymi elementami."""
        # FIX278W45: operacja grupowa nie może omijać globalnej blokady projektu.
        if self._project_edit_is_locked():
            self.write_log("Rozmieszczanie grupy zablokowane: projekt jest zablokowany przed zmianami.")
            return
        items = self.validate_multi_selection_common_plane(3)
        if not items:
            return
        axis_index = 0 if int(axis_index) == 0 else 1
        field = items[0]["fields"][axis_index]
        ordered = sorted(items, key=lambda rec: float(rec["item"].get(field, 0) or 0))
        first = float(ordered[0]["item"].get(field, 0) or 0)
        last = float(ordered[-1]["item"].get(field, 0) or 0)
        if abs(last - first) < 1e-9:
            self.write_log(f"Rozmieść {field.upper()}: skrajne elementy mają tę samą pozycję.")
            return
        step = (last - first) / (len(ordered) - 1)
        editable = [rec for rec in ordered if not bool(rec["item"].get("locked", False))]
        if not editable:
            self.write_log("Rozmieszczanie grupy: wszystkie zaznaczone elementy są zablokowane.")
            return
        self.push_undo_state(f"Grupa: rozmieść {field.upper()}")
        changed = 0
        for pos, rec in enumerate(ordered):
            if rec["item"].get("locked", False):
                continue
            rec["item"][field] = self.snap_preview_value(first + step * pos)
            if rec["kind"] == "hole":
                self.holes[rec["index"]] = self.clamp_hole_position(dict(rec["item"]))
            changed += 1
        self.finish_multi_selection_edit(f"Grupa rozmieszczona równomiernie w osi {field.upper()}", changed)

    def move_multi_selection_axis_exact(self, axis_index):
        """FIX273J: przesuwa zaznaczoną grupę o dokładną wartość w mm w osi A albo B."""
        if self._project_edit_is_locked():
            self.write_log("Dokładne przesuwanie grupy zablokowane: projekt jest zablokowany przed zmianami.")
            return
        items = self.validate_multi_selection_common_plane(1)
        if not items:
            return
        axis_index = 0 if int(axis_index) == 0 else 1
        field = items[0]["fields"][axis_index]
        axis_label = "A" if axis_index == 0 else "B"
        delta = simpledialog.askfloat(
            "Dokładne przesunięcie grupy",
            f"Oś {axis_label} odpowiada współrzędnej {field.upper()}.\n\n"
            f"Podaj przesunięcie w mm.\n"
            f"Wartość dodatnia przesuwa w +{field.upper()}, ujemna w -{field.upper()}:",
            parent=self,
            initialvalue=1.0,
        )
        if delta is None:
            return
        try:
            delta = float(delta)
        except Exception:
            return
        if abs(delta) < 1e-12:
            self.write_log("Dokładne przesunięcie grupy: wartość 0 mm — brak zmian.")
            return

        editable = [rec for rec in items if not bool(rec["item"].get("locked", False))]
        if not editable:
            self.write_log("Dokładne przesunięcie grupy: wszystkie zaznaczone elementy są zablokowane.")
            return

        self.push_undo_state(f"Grupa: przesunięcie {field.upper()} o {delta:g} mm")
        changed = 0
        for rec in editable:
            old_value = float(rec["item"].get(field, 0) or 0)
            rec["item"][field] = self.snap_preview_value(old_value + delta)
            if rec["kind"] == "hole":
                self.holes[rec["index"]] = self.clamp_hole_position(dict(rec["item"]))
            changed += 1

        self.finish_multi_selection_edit(
            f"Grupa przesunięta w osi {field.upper()} o {self.format_preview_value(delta)} mm",
            changed,
        )

    def edit_multi_selection_properties(self):
        """FIX273N: wspólna edycja wymiarów i parametrów zaznaczonych otworów/napisów."""
        if self._project_edit_is_locked():
            self.write_log("Edycja parametrów grupy zablokowana: projekt jest zablokowany przed zmianami.")
            return
        items = self.validate_multi_selection_common_plane(1)
        if not items:
            return
        editable = [rec for rec in items if not bool(rec["item"].get("locked", False))]
        if not editable:
            self.write_log("Edycja parametrów grupy: wszystkie zaznaczone elementy są zablokowane.")
            return

        dlg = tk.Toplevel(self)
        dlg.title("Parametry zaznaczonej grupy")
        dlg.transient(self)
        dlg.resizable(False, False)
        try:
            dlg.grab_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        outer = ttk.Frame(dlg, padding=12)
        outer.grid(row=0, column=0, sticky="nsew")
        ttk.Label(
            outer,
            text=f"Zaznaczono {len(items)} elementów; edytowalnych: {len(editable)}.",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Label(
            outer,
            text="Włącz wybrany parametr i wpisz wartość. Niewłączone parametry pozostaną bez zmian.",
            wraplength=470,
            justify="left",
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))

        defs = [
            ("scale", "Skala całej geometrii", "100", "%"),
            ("width", "Szerokość otworów W", "", "mm"),
            ("height", "Wysokość otworów H", "", "mm"),
            ("diameter", "Średnica otworów okrągłych", "", "mm"),
            ("depth", "Głębokość elementu", "", "mm"),
            ("rotate", "Obrót otworów i napisów", "", "°"),
            ("text_size", "Rozmiar napisów", "", "mm"),
        ]
        enabled_vars = {}
        value_vars = {}
        for row, (key, label, initial, unit) in enumerate(defs, start=2):
            enabled_vars[key] = tk.BooleanVar(value=False)
            value_vars[key] = tk.StringVar(value=initial)
            ttk.Checkbutton(outer, text=label, variable=enabled_vars[key]).grid(row=row, column=0, sticky="w", pady=2)
            ent = ttk.Entry(outer, textvariable=value_vars[key], width=12)
            ent.grid(row=row, column=1, sticky="ew", padx=(8, 4), pady=2)
            ttk.Label(outer, text=unit).grid(row=row, column=2, sticky="w", pady=2)

        mode_enabled = tk.BooleanVar(value=False)
        mode_var = tk.StringVar(value="cut")
        mode_row = 2 + len(defs)
        ttk.Checkbutton(outer, text="Tryb geometrii", variable=mode_enabled).grid(row=mode_row, column=0, sticky="w", pady=2)
        mode_combo = ttk.Combobox(outer, textvariable=mode_var, values=("cut", "recess", "raised"), state="readonly", width=10)
        mode_combo.grid(row=mode_row, column=1, sticky="ew", padx=(8, 4), pady=2)
        ttk.Label(outer, text="otwór / wgłębienie / wypukły").grid(row=mode_row, column=2, sticky="w", pady=2)

        result = {"apply": False}

        def _parse_optional(key, positive=False):
            if not enabled_vars[key].get():
                return None
            raw = str(value_vars[key].get() or "").strip().replace(",", ".")
            if not raw:
                raise ValueError(f"Pole „{dict((k,l) for k,l,_,_ in defs)[key]}” jest puste.")
            val = float(raw)
            if positive and val <= 0:
                raise ValueError("Wartość musi być większa od 0.")
            return val

        def _apply():
            try:
                values = {
                    "scale": _parse_optional("scale", positive=True),
                    "width": _parse_optional("width", positive=True),
                    "height": _parse_optional("height", positive=True),
                    "diameter": _parse_optional("diameter", positive=True),
                    "depth": _parse_optional("depth", positive=True),
                    "rotate": _parse_optional("rotate", positive=False),
                    "text_size": _parse_optional("text_size", positive=True),
                    "mode": mode_var.get() if mode_enabled.get() else None,
                }
                if not any(v is not None for v in values.values()):
                    messagebox.showinfo("Parametry grupy", "Włącz przynajmniej jeden parametr.", parent=dlg)
                    return
                result.update(values)
                result["apply"] = True
                dlg.destroy()
            except Exception as e:
                messagebox.showerror("Parametry grupy", str(e), parent=dlg)

        buttons = ttk.Frame(outer)
        buttons.grid(row=mode_row + 1, column=0, columnspan=3, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Anuluj", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(buttons, text="Zastosuj", command=_apply).pack(side="right")
        try:
            dlg.bind("<Escape>", lambda _e: dlg.destroy())
            dlg.bind("<Return>", lambda _e: _apply())
            dlg.update_idletasks()
            x = self.winfo_rootx() + max((self.winfo_width() - dlg.winfo_width()) // 2, 0)
            y = self.winfo_rooty() + max((self.winfo_height() - dlg.winfo_height()) // 2, 0)
            dlg.geometry(f"+{x}+{y}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.wait_window(dlg)
        if not result.get("apply"):
            return

        self.push_undo_state("Grupa: wspólna edycja parametrów")
        changed = 0
        scale = result.get("scale")
        scale_factor = (float(scale) / 100.0) if scale is not None else None
        for rec in editable:
            item = rec["item"]
            if rec["kind"] == "hole":
                if scale_factor is not None:
                    for key in ("w", "h", "radius", "depth"):
                        if key in item:
                            item[key] = max(float(item.get(key, 0) or 0) * scale_factor, 0.01)
                if result.get("width") is not None:
                    item["w"] = float(result["width"])
                if result.get("height") is not None:
                    item["h"] = float(result["height"])
                if result.get("diameter") is not None:
                    diameter = float(result["diameter"])
                    item["w"] = diameter
                    item["h"] = diameter
                    item["radius"] = diameter / 2.0
                if result.get("depth") is not None:
                    item["depth"] = float(result["depth"])
                if result.get("rotate") is not None:
                    item["rotate"] = float(result["rotate"])
                if result.get("mode") is not None:
                    item["feature_mode"] = str(result["mode"])
                    item["mode"] = str(result["mode"])
                self.holes[rec["index"]] = self.clamp_hole_position(dict(item))
                changed += 1
            elif rec["kind"] == "text":
                if scale_factor is not None:
                    item["size"] = max(float(item.get("size", 6) or 6) * scale_factor, 0.1)
                    if "depth" in item:
                        item["depth"] = max(float(item.get("depth", 0) or 0) * scale_factor, 0.01)
                if result.get("text_size") is not None:
                    item["size"] = float(result["text_size"])
                if result.get("depth") is not None:
                    item["depth"] = float(result["depth"])
                if result.get("rotate") is not None:
                    item["rotate"] = float(result["rotate"])
                if result.get("mode") is not None:
                    item["mode"] = str(result["mode"])
                changed += 1

        self.finish_multi_selection_edit("Wspólne parametry grupy zastosowane", changed)

    def create_multi_selection_linear_series(self, axis_index):
        """FIX273L: tworzy serię liniową kopii zaznaczonej grupy w osi A albo B."""
        if self._project_edit_is_locked():
            self.write_log("Seria liniowa zablokowana: projekt jest zablokowany przed zmianami.")
            return 0
        items = self.validate_multi_selection_common_plane(1)
        if not items:
            return 0
        axis_index = 0 if int(axis_index) == 0 else 1
        field = items[0]["fields"][axis_index]
        axis_label = "A" if axis_index == 0 else "B"

        copies = simpledialog.askinteger(
            "Seria liniowa grupy",
            f"Oś {axis_label} odpowiada współrzędnej {field.upper()}.\n\n"
            "Podaj liczbę NOWYCH kopii grupy (1–100):",
            parent=self,
            initialvalue=3,
            minvalue=1,
            maxvalue=100,
        )
        if copies is None:
            return 0
        spacing = simpledialog.askfloat(
            "Seria liniowa grupy",
            f"Podaj odstęp między kolejnymi kopiami w osi {field.upper()} [mm].\n\n"
            "Wartość ujemna tworzy serię w przeciwnym kierunku:",
            parent=self,
            initialvalue=5.0,
        )
        if spacing is None:
            return 0
        try:
            copies = int(copies)
            spacing = float(spacing)
        except Exception:
            return 0
        if copies < 1 or abs(spacing) < 1e-12:
            self.write_log("Seria liniowa: liczba kopii musi być większa od 0, a odstęp różny od 0 mm.")
            return 0

        source = []
        for rec in items:
            source.append({
                "kind": rec["kind"],
                "item": copy.deepcopy(rec["item"]),
                "index": rec["index"],
            })

        self.push_undo_state(f"Grupa: seria liniowa {field.upper()}, {copies} kopii")
        new_selection = [
            {"kind": rec["kind"], "data": {"index": rec["index"]}}
            for rec in items
        ]
        created = 0
        for series_no in range(1, copies + 1):
            delta = spacing * series_no
            for src in source:
                item = copy.deepcopy(src["item"])
                item["locked"] = False
                item["enabled"] = True
                item[field] = self.snap_preview_value(float(item.get(field, 0) or 0) + delta)
                if src["kind"] == "hole":
                    base_name = str(item.get("name", "otwor") or "otwor")
                    item["name"] = f"{base_name}_S{series_no}"
                    item = self.clamp_hole_position(item)
                    self.holes.append(item)
                    new_selection.append({"kind": "hole", "data": {"index": len(self.holes) - 1}})
                    created += 1
                elif src["kind"] == "text":
                    # Treść napisu pozostaje identyczna; seria zmienia tylko położenie.
                    self.text_items.append(item)
                    new_selection.append({"kind": "text", "data": {"index": len(self.text_items) - 1}})
                    created += 1

        self.preview_multi_selection = new_selection
        self.preview_selected_element = new_selection[-1] if new_selection else None
        self.refresh_holes_tree()
        self.refresh_texts_tree()
        self.sync_preview_multi_selection_to_trees()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.schedule_autosave()
        self.write_log(
            f"Seria liniowa: utworzono {created} elementów; "
            f"kopii grupy={copies}, odstęp={spacing:g} mm, oś={field.upper()}."
        )
        return created

    def create_multi_selection_grid_series(self):
        """FIX273M: tworzy dwuwymiarową siatkę kopii zaznaczonej grupy w osiach A i B."""
        if self._project_edit_is_locked():
            self.write_log("Siatka 2D zablokowana: projekt jest zablokowany przed zmianami.")
            return 0
        items = self.validate_multi_selection_common_plane(1)
        if not items:
            return 0

        field_a, field_b = items[0]["fields"][:2]
        cols = simpledialog.askinteger(
            "Siatka 2D grupy",
            f"Oś A odpowiada {field_a.upper()}, oś B odpowiada {field_b.upper()}.\n\n"
            "Podaj liczbę KOLUMN całego układu (łącznie z oryginałem):",
            parent=self,
            initialvalue=3,
            minvalue=1,
            maxvalue=50,
        )
        if cols is None:
            return 0
        rows = simpledialog.askinteger(
            "Siatka 2D grupy",
            "Podaj liczbę WIERSZY całego układu (łącznie z oryginałem):",
            parent=self,
            initialvalue=3,
            minvalue=1,
            maxvalue=50,
        )
        if rows is None:
            return 0
        if int(cols) == 1 and int(rows) == 1:
            self.write_log("Siatka 2D: układ 1 × 1 nie tworzy nowych elementów.")
            return 0

        spacing_a = simpledialog.askfloat(
            "Siatka 2D grupy",
            f"Podaj odstęp kolumn w osi {field_a.upper()} [mm].\n"
            "Wartość ujemna odwraca kierunek:",
            parent=self,
            initialvalue=5.0,
        )
        if spacing_a is None:
            return 0
        spacing_b = simpledialog.askfloat(
            "Siatka 2D grupy",
            f"Podaj odstęp wierszy w osi {field_b.upper()} [mm].\n"
            "Wartość ujemna odwraca kierunek:",
            parent=self,
            initialvalue=5.0,
        )
        if spacing_b is None:
            return 0

        try:
            cols = int(cols)
            rows = int(rows)
            spacing_a = float(spacing_a)
            spacing_b = float(spacing_b)
        except Exception:
            return 0
        if cols > 1 and abs(spacing_a) < 1e-12:
            self.write_log("Siatka 2D: przy wielu kolumnach odstęp osi A nie może wynosić 0 mm.")
            return 0
        if rows > 1 and abs(spacing_b) < 1e-12:
            self.write_log("Siatka 2D: przy wielu wierszach odstęp osi B nie może wynosić 0 mm.")
            return 0

        copies_per_item = cols * rows - 1
        total_new = copies_per_item * len(items)
        if total_new > 2000:
            if not messagebox.askyesno(
                "Duża siatka 2D",
                f"Operacja utworzy {total_new} nowych elementów.\n\nKontynuować?",
                parent=self,
            ):
                return 0

        source = [
            {"kind": rec["kind"], "item": copy.deepcopy(rec["item"]), "index": rec["index"]}
            for rec in items
        ]
        self.push_undo_state(f"Grupa: siatka 2D {cols}x{rows}")
        new_selection = [
            {"kind": rec["kind"], "data": {"index": rec["index"]}}
            for rec in items
        ]
        created = 0
        for row in range(rows):
            for col in range(cols):
                if row == 0 and col == 0:
                    continue
                delta_a = spacing_a * col
                delta_b = spacing_b * row
                for src in source:
                    item = copy.deepcopy(src["item"])
                    item["locked"] = False
                    item["enabled"] = True
                    item[field_a] = self.snap_preview_value(float(item.get(field_a, 0) or 0) + delta_a)
                    item[field_b] = self.snap_preview_value(float(item.get(field_b, 0) or 0) + delta_b)
                    if src["kind"] == "hole":
                        base_name = str(item.get("name", "otwor") or "otwor")
                        item["name"] = f"{base_name}_G{col+1}_{row+1}"
                        item = self.clamp_hole_position(item)
                        self.holes.append(item)
                        new_selection.append({"kind": "hole", "data": {"index": len(self.holes) - 1}})
                        created += 1
                    elif src["kind"] == "text":
                        self.text_items.append(item)
                        new_selection.append({"kind": "text", "data": {"index": len(self.text_items) - 1}})
                        created += 1

        self.preview_multi_selection = new_selection
        self.preview_selected_element = new_selection[-1] if new_selection else None
        self.refresh_holes_tree()
        self.refresh_texts_tree()
        self.sync_preview_multi_selection_to_trees()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.schedule_autosave()
        self.write_log(
            f"Siatka 2D: utworzono {created} elementów; układ={cols}x{rows}, "
            f"odstęp {field_a.upper()}={spacing_a:g} mm, {field_b.upper()}={spacing_b:g} mm."
        )
        return created

    def mirror_multi_selection_axis(self, axis_index):
        """FIX273K: odbija zaznaczoną grupę względem środka aktualnej powierzchni."""
        if self._project_edit_is_locked():
            self.write_log("Odbicie grupy zablokowane: projekt jest zablokowany przed zmianami.")
            return
        items = self.validate_multi_selection_common_plane(1)
        if not items:
            return
        axis_index = 0 if int(axis_index) == 0 else 1
        field = items[0]["fields"][axis_index]
        editable = [rec for rec in items if not bool(rec["item"].get("locked", False))]
        if not editable:
            self.write_log("Odbicie grupy: wszystkie zaznaczone elementy są zablokowane.")
            return
        self.push_undo_state(f"Grupa: odbicie osi {field.upper()}")
        changed = 0
        for rec in editable:
            rec["item"][field] = self.snap_preview_value(-float(rec["item"].get(field, 0) or 0))
            if rec["kind"] == "hole":
                self.holes[rec["index"]] = self.clamp_hole_position(dict(rec["item"]))
            changed += 1
        self.finish_multi_selection_edit(f"Grupa odbita względem osi {field.upper()}=0", changed)

    def center_multi_selection_axis(self, axis_index):
        """FIX273K: przesuwa całą grupę tak, aby jej zakres środków był wycentrowany na powierzchni."""
        if self._project_edit_is_locked():
            self.write_log("Centrowanie grupy zablokowane: projekt jest zablokowany przed zmianami.")
            return
        items = self.validate_multi_selection_common_plane(1)
        if not items:
            return
        axis_index = 0 if int(axis_index) == 0 else 1
        field = items[0]["fields"][axis_index]
        editable = [rec for rec in items if not bool(rec["item"].get("locked", False))]
        if not editable:
            self.write_log("Centrowanie grupy: wszystkie zaznaczone elementy są zablokowane.")
            return
        values = [float(rec["item"].get(field, 0) or 0) for rec in editable]
        delta = -((min(values) + max(values)) / 2.0)
        if abs(delta) < 1e-12:
            self.write_log(f"Grupa jest już wyśrodkowana w osi {field.upper()}.")
            return
        self.push_undo_state(f"Grupa: wyśrodkuj oś {field.upper()}")
        changed = 0
        for rec in editable:
            rec["item"][field] = self.snap_preview_value(float(rec["item"].get(field, 0) or 0) + delta)
            if rec["kind"] == "hole":
                self.holes[rec["index"]] = self.clamp_hole_position(dict(rec["item"]))
            changed += 1
        self.finish_multi_selection_edit(f"Grupa wyśrodkowana względem osi {field.upper()}=0", changed)

    def _selected_hole_records_for_wall_copy(self):
        """W1745D: zwróć pełny logiczny preset/grupę dla kopiowania na ścianę.

        Pojedyncze kliknięcie członu presetu złożonego rozszerzamy do całej
        instancji/grupy. Dzięki temu użytkownik nie musi ręcznie zaznaczać
        wszystkich członów przed poleceniem PPM -> Kopiuj na ścianę.
        """
        indices = []
        try:
            for rec in self.get_editable_multi_selection_items():
                if rec.get("kind") == "hole":
                    indices.append(int(rec.get("index", -1)))
        except Exception:
            indices = []

        if not indices:
            try:
                selected = self.get_current_preview_selection() or {}
                if selected.get("kind") == "hole":
                    idx = int((selected.get("data", {}) or {}).get("index", -1))
                    if 0 <= idx < len(self.holes):
                        indices = [idx]
            except Exception:
                indices = []

        indices = [i for i in dict.fromkeys(indices) if 0 <= i < len(self.holes)]
        if len(indices) == 1:
            idx = indices[0]
            item = self.holes[idx]
            instance_id = str(item.get("preset_instance_id", "") or "").strip()
            group_id = str(item.get("group_id", "") or "").strip()
            try:
                if instance_id:
                    expanded = list(self.get_preset_instance_indices(instance_id))
                    if expanded:
                        indices = expanded
                elif group_id:
                    expanded = list(self.get_hole_group_indices(group_id))
                    if expanded:
                        indices = expanded
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        return [
            {"kind": "hole", "index": int(i), "item": self.holes[int(i)], "wall": str(self.holes[int(i)].get("wall", "") or "").lower()}
            for i in sorted(set(indices))
        ]

    def get_selected_wall_copy_source(self):
        """Zwraca wspólną ścianę źródłową zaznaczonego presetu albo pusty tekst."""
        records = self._selected_hole_records_for_wall_copy()
        walls = {normalize_copy_wall(rec.get("wall", "")) for rec in records}
        walls.discard("")
        return next(iter(walls)) if len(walls) == 1 else ""

    def copy_multi_selection_to_wall(self, target_wall):
        """W1745D: kopiuje preset/grupę na dowolną inną ścianę CaseLab.

        Pozycja jest transformowana w lokalnym układzie A/B względem środka
        powierzchni. Cała grupa jest dopasowywana do target wall jedną wspólną
        deltą, więc rozstaw członów nie może się zmienić.
        """
        if self._project_edit_is_locked():
            self.write_log("Kopiowanie presetu na ścianę zablokowane: projekt jest zablokowany.")
            return 0
        target = normalize_copy_wall(target_wall)
        if not target:
            self.write_log(f"Kopiowanie presetu: nieobsługiwana ściana docelowa: {target_wall!r}.")
            return 0

        records = self._selected_hole_records_for_wall_copy()
        if not records:
            self.write_log("Kopiowanie presetu na ścianę: zaznacz otwór albo preset złożony.")
            return 0
        source_walls = {normalize_copy_wall(rec.get("wall", "")) for rec in records}
        source_walls.discard("")
        if len(source_walls) != 1:
            messagebox.showwarning(
                "Kopiuj preset na ścianę",
                "Źródłowy preset musi leżeć na jednej obsługiwanej ścianie: FRONT/BACK/LEFT/RIGHT/LID/BOTTOM.",
                parent=self,
            )
            return 0
        source = next(iter(source_walls))
        if source == target:
            self.write_log(f"Kopiowanie presetu: {COPY_WALL_LABELS[target]} jest już ścianą źródłową.")
            return 0

        try:
            case_w = float(self.get_entry_float("case_w", 0.0))
            case_l = float(self.get_entry_float("case_l", 0.0))
            case_h = float(self.get_entry_float("case_h", 0.0))
        except Exception:
            case_w = case_l = case_h = 0.0
        if min(case_w, case_l, case_h) <= 0:
            messagebox.showwarning("Kopiuj preset na ścianę", "Nie można odczytać wymiarów obudowy.", parent=self)
            return 0

        local = []
        restored_modes = False
        for rec in records:
            original = dict(rec["item"])
            cleaned = restore_full_single_wall_geometry(original)
            restored_modes = restored_modes or bool(original.get("corner_wrap_active", False)) or bool(original.get("shape_fit_active", False))
            a, b = item_to_local_ab(cleaned, source, case_h=case_h)
            local.append((cleaned, a, b))

        fitted = fit_local_group_to_wall(
            local, target,
            case_w=case_w, case_l=case_l, case_h=case_h,
            edge_margin=0.0,
        )
        if not bool(fitted.get("ok", False)):
            messagebox.showwarning(
                "Preset nie mieści się na ścianie",
                f"Cały preset ({len(records)} elem.) jest większy niż dostępny obszar {COPY_WALL_LABELS[target]}.\n"
                "Program nie będzie ściskał ani rozsuwał jego elementów.",
                parent=self,
            )
            return 0

        prepared = []
        for item, a, b in fitted.get("items", []):
            copy_item = apply_local_ab(item, target, a, b, case_h=case_h)
            copy_item["locked"] = False
            copy_item["enabled"] = True
            base_name = str(copy_item.get("name", "otwór") or "otwór")
            copy_item["name"] = f"{base_name}_{COPY_WALL_LABELS[target]}"
            prepared.append(copy_item)

        # Nie kopiujemy w obszar zajęty przez istniejące otwory. Dla FRONT/BACK
        # doliczamy także główne wycięcie panelu jako pseudo-otwór. Kontrola jest
        # konserwatywna AABB i celowo nie modyfikuje pozycji członów.
        existing_cutouts = [dict(h) for h in self.holes]
        if target in {"front", "back"}:
            try:
                panel_enabled_var = getattr(self, f"{target}_panel_enabled_var", None)
                if panel_enabled_var is not None and bool(panel_enabled_var.get()):
                    panel_w = max(float(self.get_entry_float(f"{target}_panel_w", 0.0)), 0.0)
                    panel_h = max(float(self.get_entry_float(f"{target}_panel_h", 0.0)), 0.0)
                    if panel_w > 1e-9 and panel_h > 1e-9:
                        existing_cutouts.append({
                            "name": f"Wycięcie panelu {target.upper()}",
                            "wall": target, "type": "rect", "feature_mode": "cut", "enabled": True,
                            "x": float(self.get_entry_float(f"{target}_panel_x", 0.0)),
                            "y": 0.0,
                            "z": float(self.get_entry_float(f"{target}_panel_z", 0.0)),
                            "w": panel_w, "h": panel_h,
                        })
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        conflict = wall_copy_collision_report(
            prepared,
            existing_cutouts,
            target,
            case_h=case_h,
            margin=0.0,
        )
        if not bool(conflict.get("ok", True)):
            pairs = []
            for row in conflict.get("conflicts", [])[:4]:
                pairs.append(f"• {row.get('candidate', 'kopia')} ↔ {row.get('existing', 'otwór')}")
            extra = max(int(conflict.get("count", 0)) - len(pairs), 0)
            detail = "\n".join(pairs)
            if extra:
                detail += f"\n• ... i jeszcze {extra} konfliktów"
            messagebox.showwarning(
                "Konflikt na ścianie docelowej",
                f"Nie utworzono kopii na {COPY_WALL_LABELS[target]}, ponieważ nakładałaby się na istniejące wycięcia.\n\n{detail}",
                parent=self,
            )
            self.write_log(f"Kopiowanie presetu {source.upper()}→{target.upper()}: konfliktów={conflict.get('count', 0)}; anulowano.")
            return 0

        copy_stats = self.project_core.presets.reidentify_copied_holes(prepared)
        self.push_undo_state(f"Preset: kopiuj {source.upper()} -> {target.upper()}")
        start_index = len(self.holes)
        self.holes.extend(prepared)
        new_indices = list(range(start_index, len(self.holes)))
        self.preview_multi_selection = [
            {"kind": "hole", "data": {"index": i}} for i in new_indices
        ]
        self.preview_selected_element = (
            {"kind": "hole", "data": {"index": new_indices[-1]}} if new_indices else None
        )
        if new_indices:
            try:
                self.editing_hole_index = new_indices[-1]
                self._remember_active_hole_identity(new_indices[-1])
                self.set_hole_fields(self.holes[new_indices[-1]])
                self.update_hole_editor_context()
                self.refresh_hole_info_panel()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.refresh_holes_tree()
        try:
            self.sync_preview_multi_selection_to_trees()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
        try:
            self.schedule_preview_update()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.update_selected_preview_toolbar()
        self.schedule_autosave()

        da = float(fitted.get("delta_a", 0.0) or 0.0)
        db = float(fitted.get("delta_b", 0.0) or 0.0)
        fit_note = ""
        if abs(da) > 1e-9 or abs(db) > 1e-9:
            fit_note = f"; wspólne dopasowanie do granic ΔA={da:.3f}, ΔB={db:.3f} mm"
        restore_note = "; kopia przywrócona do pełnej geometrii jednej ściany" if restored_modes else ""
        self.write_log(
            f"Kopiuj preset {source.upper()}→{target.upper()}: {len(new_indices)} elem.; "
            f"nowa instancja={copy_stats['instances']}, nowa grupa={copy_stats['groups']}"
            f"{fit_note}{restore_note}."
        )
        return len(new_indices)

    def copy_multi_selection_to_opposite_wall(self, mirror_axis_a=False):
        """W1745A: kopiuje zaznaczenie na przeciwległą ścianę jako nową instancję."""
        if self._project_edit_is_locked():
            self.write_log("Kopiowanie na przeciwległą ścianę zablokowane: projekt jest zablokowany.")
            return 0
        items = self.get_editable_multi_selection_items()
        if not items:
            self.write_log("Kopiowanie na przeciwległą ścianę: zaznacz otwory lub napisy.")
            return 0
        opposite = {
            "front": "back", "back": "front",
            "front_inside": "back_inside", "back_inside": "front_inside",
            "panel_front": "panel_back", "panel_back": "panel_front",
            "left": "right", "right": "left",
            "left_inside": "right_inside", "right_inside": "left_inside",
            "lid": "bottom", "bottom": "lid",
            "lid_inside": "bottom_inside", "bottom_inside": "lid_inside",
        }
        eligible = [rec for rec in items if rec["wall"] in opposite]
        if not eligible:
            self.write_log("Kopiowanie na przeciwległą ścianę: brak obsługiwanej powierzchni.")
            return 0

        prepared = []
        prepared_holes = []
        for rec in eligible:
            item = copy.deepcopy(rec["item"])
            item["wall"] = opposite[rec["wall"]]
            item["locked"] = False
            item["enabled"] = True
            if mirror_axis_a:
                field_a = rec["fields"][0]
                item[field_a] = self.snap_preview_value(-float(item.get(field_a, 0) or 0))
            if rec["kind"] == "hole":
                item["name"] = f"{item.get('name', 'otwor')}_opp"
                prepared_holes.append(item)
            else:
                item["text"] = str(item.get("text", "tekst"))
            prepared.append((rec["kind"], item))

        copy_stats = self.project_core.presets.reidentify_copied_holes(prepared_holes)
        self.push_undo_state("Grupa: kopiowanie na przeciwległą ścianę")
        new_selection = []
        for kind, item in prepared:
            if kind == "hole":
                item = self.clamp_hole_position(item)
                self.holes.append(item)
                new_selection.append({"kind": "hole", "data": {"index": len(self.holes) - 1}})
            else:
                self.text_items.append(item)
                new_selection.append({"kind": "text", "data": {"index": len(self.text_items) - 1}})
        self.preview_multi_selection = list(new_selection)
        self.preview_selected_element = new_selection[-1] if new_selection else None
        self.refresh_holes_tree()
        self.refresh_texts_tree()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.schedule_autosave()
        mode = "z odbiciem osi A" if mirror_axis_a else "bez odbicia"
        self.write_log(
            f"Skopiowano na przeciwległą powierzchnię: {len(new_selection)} elementów, {mode}; "
            f"nowe instancje={copy_stats['instances']}, grupy={copy_stats['groups']}."
        )
        return len(new_selection)

    def set_multi_selection_lock(self, locked):
        # FIX278W45: również zmiana blokady elementów respektuje blokadę całego projektu.
        if self._project_edit_is_locked():
            self.write_log("Zmiana blokady grupy zablokowana: projekt jest zablokowany przed zmianami.")
            return
        items = self.get_editable_multi_selection_items()
        if not items:
            self.write_log("Blokada grupy: brak zaznaczonych otworów lub napisów.")
            return
        self.push_undo_state("Grupa: blokada" if locked else "Grupa: odblokowanie")
        for rec in items:
            rec["item"]["locked"] = bool(locked)
        self.finish_multi_selection_edit("Zablokowano grupę" if locked else "Odblokowano grupę", len(items))

    def hide_multi_selection(self):
        # FIX278W45: ukrycie zmienia dane projektu, więc musi respektować blokadę projektu.
        if self._project_edit_is_locked():
            self.write_log("Ukrywanie grupy zablokowane: projekt jest zablokowany przed zmianami.")
            return
        items = self.get_editable_multi_selection_items()
        if not items:
            self.write_log("Ukryj grupę: brak zaznaczonych otworów lub napisów.")
            return
        self.push_undo_state("Grupa: ukryj")
        for rec in items:
            rec["item"]["enabled"] = False
        count = len(items)
        self.clear_preview_multi_selection()
        self.preview_selected_element = None
        self.finish_multi_selection_edit("Ukryto grupę", count)

    def _edit_shortcut_native_widget_active(self):
        """Nie przechwytuje Ctrl+C/V/D podczas edycji zwykłego pola tekstowego."""
        try:
            widget = self.focus_get()
            if widget is None:
                return False
            cls = str(widget.winfo_class()).lower()
            return cls in {"entry", "tentry", "text", "spinbox", "tspinbox", "combobox", "tcombobox"}
        except Exception:
            return False

    def _project_edit_is_locked(self):
        try:
            return bool(self.project_edit_locked_var.get())
        except Exception:
            return False

    def get_selected_edit_elements_for_clipboard(self):
        """Zwraca unikalne zaznaczone otwory i napisy, także przy pojedynczym zaznaczeniu."""
        records = []
        seen = set()
        for rec in self.get_editable_multi_selection_items():
            key = (rec["kind"], rec["index"])
            if key not in seen:
                seen.add(key)
                records.append(rec)
        if not records:
            selected = self.get_current_preview_selection()
            if selected:
                kind = str(selected.get("kind", ""))
                data = selected.get("data", {}) or {}
                try:
                    index = int(data.get("index", -1))
                except Exception:
                    index = -1
                if kind == "hole" and 0 <= index < len(self.holes):
                    records.append({"kind": "hole", "index": index, "item": self.holes[index]})
                elif kind == "text" and 0 <= index < len(self.text_items):
                    records.append({"kind": "text", "index": index, "item": self.text_items[index]})
        return records

    def copy_selected_edit_elements(self):
        records = self.get_selected_edit_elements_for_clipboard()
        if not records:
            self.write_log("Kopiuj: zaznacz otwór, napis albo grupę otworów/napisów.")
            return 0
        self.edit_elements_clipboard = [
            {"kind": rec["kind"], "item": copy.deepcopy(rec["item"])} for rec in records
        ]
        holes = sum(1 for rec in self.edit_elements_clipboard if rec["kind"] == "hole")
        texts = sum(1 for rec in self.edit_elements_clipboard if rec["kind"] == "text")
        self.write_log(f"Skopiowano do schowka edycji: otwory={holes}, napisy={texts}.")
        return len(self.edit_elements_clipboard)

    def _offset_copied_edit_item(self, item, offset_mm):
        wall = str(item.get("wall", "")).strip().lower()
        if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back", "lid", "lid_inside", "bottom", "bottom_inside"]:
            item["x"] = round(float(item.get("x", 0) or 0) + offset_mm, 3)
        elif wall in ["left", "left_inside", "right", "right_inside"]:
            item["y"] = round(float(item.get("y", 0) or 0) + offset_mm, 3)
        else:
            item["x"] = round(float(item.get("x", 0) or 0) + offset_mm, 3)
