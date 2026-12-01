"""Okno A31: manager zmian mostu Kreatora 2.0."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Mapping

from .wizard2_bridge_manifest import audit_bridge_manifest, display_param_keys
from .wizard2_bridge_drift import (
    DriftItem,
    accept_current_bridge_state,
    collect_bridge_drift,
    display_restore_values,
    restore_all_bridge_members,
    restore_bridge_member,
    reopen_acceptance_issues,
)


def _display_state(app, manifest: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
    params: dict[str, Any] = {}
    for key in display_param_keys(manifest):
        try:
            params[key] = app.entries[key].get()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        enabled = bool(app.lid_display_enabled_var.get())
    except Exception:
        enabled = False
    return params, enabled


def _refresh_persistent_report(app) -> Any:
    manifest = getattr(app, "_wizard2_bridge_manifest", None)
    if not isinstance(manifest, dict):
        app._wizard2_last_persistent_bridge_report = None
        return None
    display_params, enabled = _display_state(app, manifest)
    report = audit_bridge_manifest(
        manifest, app.holes,
        display_actual_params=display_params,
        display_enabled=enabled,
    )
    app._wizard2_last_persistent_bridge_report = report.to_dict()
    try:
        app.set_status_message(report.summary())
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        app.write_log(report.summary())
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return report


def _after_model_change(app) -> None:
    try:
        app.refresh_holes_tree()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        app.refresh_element_filter_counters()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        app.draw_preview()
    except Exception:
        try:
            app.schedule_preview_update()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        app.schedule_autosave()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def open_wizard2_bridge_drift_manager(app):
    """Otwiera nie-modalny manager stanu Kreator 2.0 → CaseLab."""
    existing = getattr(app, "_wizard2_bridge_drift_manager_window", None)
    try:
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_force()
            return existing
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    manifest = getattr(app, "_wizard2_bridge_manifest", None)
    if not isinstance(manifest, dict):
        messagebox.showinfo(
            "Kreator 2.0 — stan mostu",
            "Bieżący projekt nie zawiera trwałego manifestu Kreatora 2.0.\n\n"
            "Manager jest dostępny dla projektów utworzonych przez Kreator 2.0 od linii A30/A31.",
            parent=app,
        )
        return None

    win = tk.Toplevel(app)
    app._wizard2_bridge_drift_manager_window = win
    win.title("Kreator 2.0 — kontrola zmian projektu")
    win.geometry("1180x620")
    win.minsize(900, 480)
    try:
        win.transient(app)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    outer = ttk.Frame(win, padding=10)
    outer.pack(fill="both", expand=True)
    outer.columnconfigure(0, weight=1)
    outer.rowconfigure(2, weight=1)

    title_var = tk.StringVar(value="")
    ttk.Label(outer, text="Kreator 2.0 — zgodność z utworzonym projektem", font=("Segoe UI", 14, "bold")).grid(
        row=0, column=0, sticky="w"
    )
    status_label = ttk.Label(outer, textvariable=title_var, font=("Segoe UI", 10, "bold"))
    status_label.grid(row=1, column=0, sticky="ew", pady=(3, 8))

    columns = ("state", "element", "member", "field", "baseline", "current", "description")
    tree_frame = ttk.Frame(outer)
    tree_frame.grid(row=2, column=0, sticky="nsew")
    tree_frame.columnconfigure(0, weight=1)
    tree_frame.rowconfigure(0, weight=1)
    tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
    widths = {"state": 90, "element": 150, "member": 75, "field": 150, "baseline": 130, "current": 130, "description": 360}
    labels = {"state": "Stan", "element": "Element", "member": "Człon", "field": "Pole", "baseline": "Kreator", "current": "Teraz", "description": "Opis"}
    for col in columns:
        tree.heading(col, text=labels[col])
        tree.column(col, width=widths[col], minwidth=60, stretch=(col == "description"))
    tree.grid(row=0, column=0, sticky="nsew")
    ybar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
    xbar = ttk.Scrollbar(tree_frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
    ybar.grid(row=0, column=1, sticky="ns")
    xbar.grid(row=1, column=0, sticky="ew")

    hint_var = tk.StringVar(value="")
    ttk.Label(outer, textvariable=hint_var, foreground="#475569").grid(row=3, column=0, sticky="w", pady=(6, 4))

    buttons = ttk.Frame(outer)
    buttons.grid(row=4, column=0, sticky="ew", pady=(4, 0))
    buttons.columnconfigure(8, weight=1)

    state: dict[str, Any] = {"items": {}}

    def current_items() -> tuple[DriftItem, ...]:
        m = getattr(app, "_wizard2_bridge_manifest", None)
        if not isinstance(m, dict):
            return ()
        display_params, enabled = _display_state(app, m)
        return collect_bridge_drift(m, app.holes, display_actual_params=display_params, display_enabled=enabled)

    def refresh(*_args):
        for iid in tree.get_children():
            tree.delete(iid)
        state["items"] = {}
        m = getattr(app, "_wizard2_bridge_manifest", None)
        if not isinstance(m, dict):
            title_var.set("Brak manifestu Kreatora 2.0")
            hint_var.set("")
            return
        report = _refresh_persistent_report(app)
        items = current_items()
        if report is not None and report.ok and not items:
            title_var.set(report.summary())
            hint_var.set("Projekt jest zgodny z bazą Kreatora 2.0. Możesz zaakceptować późniejsze celowe zmiany jako nową bazę.")
        else:
            title_var.set(report.summary() if report is not None else f"ZMIANY: {len(items)}")
            hint_var.set("Dwuklik lub „Pokaż element” lokalizuje element. „Przywróć element” cofa cały człon/wyświetlacz do migawki.")
        for n, item in enumerate(items):
            iid = f"d{n}"
            state["items"][iid] = item
            if item.kind == "member_missing":
                status = "BRAK"
            elif item.kind == "member_extra":
                status = "DODANY"
            elif item.kind == "member_duplicate":
                status = "DUPLIKAT"
            elif item.kind == "display":
                status = "LCD/TFT"
            elif item.kind == "global":
                status = "MANIFEST"
            else:
                status = "ZMIENIONO"
            member = "—" if item.member_index is None else f"#{item.member_index}"
            tree.insert("", "end", iid=iid, values=(
                status,
                item.preset_name or item.feature_key,
                member,
                item.field,
                str(item.baseline),
                str(item.current),
                item.message,
            ))
        if items:
            tree.selection_set("d0")
            tree.focus("d0")

    def selected_item() -> DriftItem | None:
        sel = tree.selection()
        return state["items"].get(sel[0]) if sel else None

    def show_selected(*_args):
        item = selected_item()
        if item is None:
            return
        if item.kind == "global":
            messagebox.showwarning("Kreator 2.0 — manifest", item.message, parent=win)
            return
        if item.kind == "display":
            try:
                app.select_tab_by_title("Pokrywka")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                app.set_active_surface_context("lid", refresh=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                app.draw_preview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
        # Najpierw szukamy aktualnego członu. Przy brakującym pokażemy inny
        # człon tej samej instancji albo samą powierzchnię z migawki.
        found_idx = None
        found_wall = None
        for idx, row in enumerate(app.holes):
            if str(row.get("preset_instance_id", "") or "") != item.instance_id:
                continue
            try:
                mi = int(row.get("preset_member_index", -1))
            except Exception:
                mi = -1
            if found_idx is None:
                found_idx, found_wall = idx, row.get("wall")
            if item.member_index is not None and mi == item.member_index:
                found_idx, found_wall = idx, row.get("wall")
                break
        if found_wall is None:
            m = getattr(app, "_wizard2_bridge_manifest", {})
            for inst in m.get("instances", []):
                if str(inst.get("instance_id", "")) != item.instance_id:
                    continue
                for row in inst.get("members", []):
                    if item.member_index is None or int(row.get("preset_member_index", -1)) == item.member_index:
                        found_wall = row.get("wall")
                        break
        try:
            app.select_tab_by_title("Otwory")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if found_wall:
            try:
                app.set_active_surface_context(str(found_wall), refresh=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                app.set_holes_filter_to_wall(str(found_wall), select_index=found_idx)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if found_idx is not None:
            try:
                app.holes_tree.selection_set(str(found_idx))
                app.holes_tree.focus(str(found_idx))
                app.on_hole_selected()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            app.draw_preview()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def guard_edit(label: str) -> bool:
        try:
            if app._project_edit_is_locked():
                messagebox.showwarning("Kreator 2.0 — projekt zablokowany", "Najpierw odblokuj projekt.", parent=win)
                return False
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            app.push_undo_state(label)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    def restore_selected():
        item = selected_item()
        m = getattr(app, "_wizard2_bridge_manifest", None)
        if item is None or not isinstance(m, dict) or item.kind == "global":
            return
        if not guard_edit("Kreator 2.0: przywróć element z manifestu"):
            return
        if item.kind == "display":
            values = display_restore_values(m)
            if values is not None:
                params, enabled = values
                for key, value in params.items():
                    try:
                        app.set_entry_value(key, value)
                    except Exception:
                        try:
                            app.entries[key].delete(0, "end")
                            app.entries[key].insert(0, str(value))
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    app.lid_display_enabled_var.set(1 if enabled else 0)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        elif item.member_index is not None:
            new_holes = restore_bridge_member(
                m, app.holes,
                feature_key=item.feature_key, index=item.index,
                instance_id=item.instance_id, member_index=item.member_index,
            )
            app.project_controller.replace_model_collection(
                "holes", new_holes, app=app, source="wizard2:bridge_drift:restore_selected"
            )
        _after_model_change(app)
        _refresh_persistent_report(app)
        refresh()

    def restore_all():
        m = getattr(app, "_wizard2_bridge_manifest", None)
        if not isinstance(m, dict):
            return
        if not messagebox.askyesno(
            "Kreator 2.0 — przywróć wszystko",
            "Przywrócić wszystkie elementy śledzone przez Kreator 2.0 do stanu z manifestu?\n\n"
            "Operację można cofnąć przez Ctrl+Z.", parent=win,
        ):
            return
        if not guard_edit("Kreator 2.0: przywróć cały most"):
            return
        new_holes = restore_all_bridge_members(m, app.holes)
        app.project_controller.replace_model_collection(
            "holes", new_holes, app=app, source="wizard2:bridge_drift:restore_all"
        )
        values = display_restore_values(m)
        if values is not None:
            params, enabled = values
            for key, value in params.items():
                try:
                    app.set_entry_value(key, value)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                app.lid_display_enabled_var.set(1 if enabled else 0)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        _after_model_change(app)
        _refresh_persistent_report(app)
        refresh()

    def accept_current():
        m = getattr(app, "_wizard2_bridge_manifest", None)
        if not isinstance(m, dict):
            return
        items = current_items()
        if not items:
            messagebox.showinfo("Kreator 2.0", "Nie ma zmian do zaakceptowania.", parent=win)
            return

        # A34/RC: nie tworzymy baseline, którego A32 nie potrafiłby później
        # odtworzyć 1:1. Sztywne przesunięcie presetu jest bezpieczne, ale
        # usunięcie śruby DB9, zmiana wymiaru USB-C czy rozjazd części LCD/TFT
        # należy wykonać w Kreatorze 2.0 albo przywrócić z manifestu.
        display_params, enabled = _display_state(app, m)
        unsafe = reopen_acceptance_issues(
            m, app.holes, display_actual_params=display_params, display_enabled=enabled,
        )
        if unsafe:
            details = "\n".join(f"• {line}" for line in unsafe[:8])
            if len(unsafe) > 8:
                details += f"\n• ... oraz {len(unsafe) - 8} kolejnych problemów"
            messagebox.showwarning(
                "Kreator 2.0 — zmiana nie jest bezpieczna dla ponownej edycji",
                "Tego stanu nie zapiszę jako nowej bazy, ponieważ po późniejszym „Edytuj 2.0” "
                "część zmian zostałaby odtworzona z biblioteki i mogłaby zniknąć.\n\n"
                + details +
                "\n\nUżyj „Edytuj w Kreatorze 2.0”, aby zmienić skład/geometrię, albo „Przywróć” dla tego elementu.",
                parent=win,
            )
            return
        if any(i.kind == "global" for i in items):
            if not messagebox.askyesno(
                "Kreator 2.0 — manifest zmieniony",
                "Suma kontrolna manifestu nie zgadza się.\n\n"
                "Czy mimo to zbudować nową bazę z aktualnego modelu projektu?",
                parent=win,
            ):
                return
        elif not messagebox.askyesno(
            "Kreator 2.0 — zaakceptuj stan",
            "Uznać aktualne pozycje/wymiary i skład elementów za nową poprawną bazę Kreatora 2.0?\n\n"
            "Po tej operacji obecne różnice przestaną być zgłaszane. Operację można cofnąć przez Ctrl+Z.",
            parent=win,
        ):
            return
        if not guard_edit("Kreator 2.0: zaakceptuj nową bazę mostu"):
            return
        app._wizard2_bridge_manifest = accept_current_bridge_state(
            m, app.holes, display_actual_params=display_params, display_enabled=enabled,
        )
        _refresh_persistent_report(app)
        try:
            app.schedule_autosave()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        refresh()

    ttk.Button(buttons, text="Odśwież", command=refresh).grid(row=0, column=0, padx=(0, 5))
    ttk.Button(buttons, text="Pokaż element", command=show_selected).grid(row=0, column=1, padx=5)
    ttk.Button(buttons, text="Przywróć element", command=restore_selected).grid(row=0, column=2, padx=5)
    ttk.Button(buttons, text="Przywróć wszystko", command=restore_all).grid(row=0, column=3, padx=5)
    ttk.Button(buttons, text="Zaakceptuj obecny stan", command=accept_current).grid(row=0, column=4, padx=5)
    ttk.Button(
        buttons, text="Edytuj w Kreatorze 2.0",
        command=lambda: app.edit_current_project_in_wizard_v2(),
    ).grid(row=0, column=5, padx=5)
    ttk.Button(buttons, text="Zamknij", command=win.destroy).grid(row=0, column=9, padx=(5, 0))

    tree.bind("<Double-1>", show_selected)
    win.bind("<F5>", refresh)
    win.protocol("WM_DELETE_WINDOW", win.destroy)

    refresh()
    return win
