"""Kontroler wariantów i konfiguracji projektu.

FIX278W1350: wydziela porównywanie wariantów, macierz zmian, walidację
wszystkich konfiguracji, ranking jakości oraz menedżer konfiguracji.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import copy
import hashlib
import json
import os
import re
import time
from pathlib import Path
from datetime import datetime
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk


class ProjectConfigurationsController:
    """Obsługuje warianty oraz konfiguracje projektu."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_constant(self, name, default=None):
        module = __import__(self.app.__class__.__module__, fromlist=[name])
        return getattr(module, name, default)

    @property
    def APP_VERSION(self):
        return self._app_constant("APP_VERSION", "FIX278W1350")

    @property
    def APP_VERSION_LABEL(self):
        return self._app_constant(
            "APP_VERSION_LABEL",
            "FIX278W1350 — KONTROLER WARIANTÓW I KONFIGURACJI PROJEKTU",
        )

    @property
    def PROJECTS_DIR(self):
        default = Path.home() / "Documents" / "CaseLab3D" / "Projects"
        return Path(self._app_constant("PROJECTS_DIR", default))

    def get_project_variant_base_name(self):
            """FIX253I: bazowa nazwa wariantu bez rozszerzeń .caselab/.json."""
            try:
                if getattr(self, "current_project_path", None):
                    name = Path(self.current_project_path).name
                elif hasattr(self, "get_base_filename"):
                    name = str(self.get_base_filename() or "projekt_caselab3d")
                else:
                    name = "projekt_caselab3d"
                if name.lower().endswith(".caselab.json"):
                    name = name[:-len(".caselab.json")]
                elif name.lower().endswith(".json"):
                    name = name[:-len(".json")]
                if not name.strip():
                    name = "projekt_caselab3d"
                # Bezpieczna nazwa pliku Windows.
                name = re.sub(r'[<>:"/\\|?*]+', "_", name).strip(" ._") or "projekt_caselab3d"
                return name
            except Exception:
                return "projekt_caselab3d"

    def get_project_variant_dir(self):
            """FIX253I: folder na warianty projektu."""
            try:
                if getattr(self, "current_project_path", None):
                    root = Path(self.current_project_path).parent
                else:
                    root = self.PROJECTS_DIR
                return root / "warianty"
            except Exception:
                return self.PROJECTS_DIR / "warianty"

    def get_current_project_folder_for_browser(self):
            """FIX254I: katalog projektu dla szybkiej listy projektów z tego samego folderu."""
            try:
                if getattr(self, "current_project_path", None):
                    return Path(self.current_project_path).parent
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                return Path(self.get_project_dialog_initialdir())
            except Exception:
                return self.PROJECTS_DIR

    def list_projects_in_current_folder(self):
            """FIX254I: zwraca pliki projektów z folderu aktualnego projektu."""
            folder = self.get_current_project_folder_for_browser()
            try:
                io_fs.ensure_directory(folder, parents=True, exist_ok=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            files = []
            try:
                for pattern in ["*.caselab.json", "*.json"]:
                    for p in folder.glob(pattern):
                        if p.is_file() and p not in files:
                            files.append(p)
                files.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
            except Exception:
                files = []
            return folder, files

    def open_current_folder_projects_dialog(self):
            """FIX254I: szybkie okno projektów zapisanych w katalogu aktualnego projektu."""
            try:
                folder, files = self.list_projects_in_current_folder()
                win = tk.Toplevel(self)
                win.title("Projekty w katalogu aktualnego projektu")
                win.geometry("720x420")
                win.transient(self)
                outer = ttk.Frame(win, padding=8)
                outer.pack(fill="both", expand=True)

                title = ttk.Label(
                    outer,
                    text=f"Projekty w folderze: {folder}",
                    font=("Segoe UI", 9, "bold"),
                )
                title.pack(anchor="w", pady=(0, 6))

                body = ttk.Frame(outer)
                body.pack(fill="both", expand=True)
                listbox = tk.Listbox(body, height=14, activestyle="dotbox")
                listbox.pack(side="left", fill="both", expand=True)
                scroll = ttk.Scrollbar(body, orient="vertical", command=listbox.yview)
                scroll.pack(side="right", fill="y")
                listbox.configure(yscrollcommand=scroll.set)

                paths = []
                current = str(Path(self.current_project_path).resolve()) if getattr(self, "current_project_path", None) else ""

                def _fill():
                    nonlocal folder, files, paths, current
                    folder, files = self.list_projects_in_current_folder()
                    paths = files
                    listbox.delete(0, "end")
                    if not paths:
                        listbox.insert("end", "Brak plików *.caselab.json / *.json w tym katalogu")
                        return
                    for p in paths:
                        try:
                            stamp = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                        except Exception:
                            stamp = ""
                        mark = "  [AKTUALNY]" if str(p.resolve()) == current else ""
                        listbox.insert("end", f"{p.name}{mark}    {stamp}")

                def _selected_path():
                    sel = listbox.curselection()
                    if not sel or not paths:
                        return None
                    idx = int(sel[0])
                    if 0 <= idx < len(paths):
                        return paths[idx]
                    return None

                def _open_selected(event=None):
                    p = _selected_path()
                    if not p:
                        return
                    if not p.exists():
                        messagebox.showwarning("Projekty", f"Plik nie istnieje:\n{p}")
                        return
                    try:
                        loaded_path = self.load_project_from_path(p)
                        if not loaded_path:
                            return
                        self.write_log(f"FIX278W47: otwarto projekt z katalogu aktualnego projektu: {p}")
                        win.destroy()
                    except Exception as e:
                        messagebox.showerror("Projekty", f"Nie udało się otworzyć projektu.\n\n{e}")

                def _reveal_selected():
                    p = _selected_path()
                    if p:
                        self.reveal_path_in_explorer(p, "Projekt")
                    else:
                        self.open_path_with_system(folder, "Folder projektów")

                btns = ttk.Frame(outer)
                btns.pack(fill="x", pady=(8, 0))
                ttk.Button(btns, text="Otwórz", command=_open_selected).pack(side="left", padx=(0, 4))
                ttk.Button(btns, text="Odśwież", command=_fill).pack(side="left", padx=(0, 4))
                ttk.Button(btns, text="Pokaż w folderze", command=_reveal_selected).pack(side="left", padx=(0, 4))
                ttk.Button(btns, text="Otwórz folder", command=lambda: self.open_path_with_system(folder, "Folder projektów")).pack(side="left", padx=(0, 4))
                ttk.Button(btns, text="Zamknij", command=win.destroy).pack(side="right")
                listbox.bind("<Double-Button-1>", _open_selected)
                _fill()
                if paths:
                    listbox.selection_set(0)
                    listbox.activate(0)
                try:
                    self.write_log(f"FIX254I: pokazano projekty z katalogu: {folder}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception as e:
                try:
                    self.log_exception("open_current_folder_projects_dialog", e)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                messagebox.showerror("Projekty", str(e))

    def _design_variant_payload_from_current(self):
            """Zwraca czysty stan konstrukcji bez biblioteki konfiguracji, aby uniknąć rekurencji."""
            payload = self.get_clean_project_params()
            for key in ["_design_variants", "_active_design_variant_id", "_preview_last_view", "_preview_project_camera_bookmarks"]:
                payload.pop(key, None)
            return json.loads(json.dumps(payload, ensure_ascii=False))

    def _design_variant_fingerprint(self, payload):
            return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()

    def _next_design_variant_id(self):
            used = set((getattr(self, "project_design_variants", {}) or {}).keys())
            for idx in range(1, 1000):
                key = f"K{idx:03d}"
                if key not in used:
                    return key
            return f"K{int(time.time())}"

    def _compare_design_variant_payloads(self, left, right, max_rows=500):
            rows = []
            def walk(a, b, path=""):
                if len(rows) >= max_rows:
                    return
                if isinstance(a, dict) and isinstance(b, dict):
                    for key in sorted(set(a) | set(b), key=str):
                        if str(key).startswith("_") and key not in {"_assembly_warning_acceptances"}:
                            continue
                        np = f"{path}.{key}" if path else str(key)
                        if key not in a:
                            rows.append((np, "—", b[key]))
                        elif key not in b:
                            rows.append((np, a[key], "—"))
                        else:
                            walk(a[key], b[key], np)
                elif isinstance(a, list) and isinstance(b, list):
                    if a != b:
                        rows.append((path, f"lista ({len(a)})", f"lista ({len(b)})"))
                elif a != b:
                    rows.append((path, a, b))
            walk(left or {}, right or {})
            return rows

    def _design_variant_area_for_key(self, key):
            """FIX278W180: przypisuje parametr projektu do logicznego obszaru konfiguracji."""
            key = str(key or "")
            if key in {"holes"}:
                return "Otwory"
            if key in {"texts", "front_panel_text_cut_scad", "front_panel_text_raised_scad", "back_panel_text_cut_scad", "back_panel_text_raised_scad"}:
                return "Napisy"
            if key.startswith("lid_display_"):
                return "Wyświetlacz LID"
            if key.startswith("battery_"):
                return "LiPo i klapka"
            if key.startswith("front_panel_") or key.startswith("back_panel_") or key.startswith("front_slide_") or key.startswith("back_slide_") or key.startswith("panel_") or key.startswith("connector_") or key.endswith("_connector_overhang") or key.endswith("_connector_target_gap"):
                return "Panele FRONT/BACK"
            if key.startswith("pcb_") and not key.startswith("pcb_clip_"):
                return "PCB i elektronika"
            if key.startswith("scad_preview_") or key.startswith("audit_") or key.startswith("export_") or key.startswith("png_") or key == "fn":
                return "Podgląd i eksport"
            if (key.startswith("body_") or key.startswith("lid_") or key.startswith("post_") or key.startswith("screw_") or
                    key.startswith("pcb_clip_") or key.startswith("internal_divider_") or key.startswith("internal_dividers_") or key in {"body_posts", "body_lid_mount_link", "body_lid_mount_auto_height", "lid_posts", "lid_mount_holes", "lid_snaps", "body_snap_receivers"}):
                return "BODY/LID i mocowania"
            if (key.startswith("case_") or key.startswith("round_") or key.startswith("shell_") or key.startswith("wall_") or
                    key in {"material", "bottom", "lid_th", "corner_r", "corner_style", "clearance"}):
                return "Obudowa i konstrukcja"
            return "Pozostałe"

    def _design_variant_area_names(self):
            return [
                "Obudowa i konstrukcja", "BODY/LID i mocowania", "Panele FRONT/BACK",
                "PCB i elektronika", "LiPo i klapka", "Wyświetlacz LID",
                "Otwory", "Napisy", "Podgląd i eksport", "Pozostałe"
            ]

    def _design_variant_area_keys(self, payload, area):
            return [key for key in (payload or {}) if not str(key).startswith("_") and self._design_variant_area_for_key(key) == area]

    def _design_variant_display_value(self, value, max_len=80):
            if isinstance(value, list):
                return f"lista ({len(value)})"
            if isinstance(value, dict):
                return f"obiekt ({len(value)})"
            if value is None:
                return "—"
            if isinstance(value, float):
                out = f"{value:.6g}"
            else:
                out = str(value)
            return out if len(out) <= max_len else out[:max_len-1] + "…"

    def _show_design_variant_matrix(self, parent):
            """Pokazuje macierz parametrów bieżącego projektu i wszystkich zapisanych konfiguracji."""
            variants = getattr(self, "project_design_variants", {}) or {}
            current = self._design_variant_payload_from_current()
            datasets = [("BIEŻĄCY", "Bieżący projekt", current)]
            for vid in sorted(variants):
                item = variants.get(vid) or {}
                datasets.append((vid, item.get("name", vid), item.get("params", {}) or {}))

            win = tk.Toplevel(parent)
            win.title(f"Macierz konfiguracji — {self.APP_VERSION_LABEL}")
            win.geometry("1380x760")
            win.minsize(980, 560)
            win.transient(parent)
            outer = ttk.Frame(win, padding=10); outer.pack(fill="both", expand=True)
            ttk.Label(outer, text="Macierz parametrów konfiguracji", font=("TkDefaultFont", 12, "bold")).pack(anchor="w")
            ttk.Label(outer, text="Różne wartości są oznaczone kolorem. Macierz nie zmienia projektu.").pack(anchor="w", pady=(2,8))

            filters = ttk.Frame(outer); filters.pack(fill="x", pady=(0,6))
            area_var = tk.StringVar(value="Wszystkie")
            search_var = tk.StringVar(value="")
            ttk.Label(filters, text="Obszar:").pack(side="left")
            area_box = ttk.Combobox(filters, textvariable=area_var, state="readonly", width=25,
                                    values=["Wszystkie"] + self._design_variant_area_names())
            area_box.pack(side="left", padx=(4,12))
            ttk.Label(filters, text="Szukaj parametru:").pack(side="left")
            search_entry = ttk.Entry(filters, textvariable=search_var, width=32); search_entry.pack(side="left", padx=(4,8))
            count_var = tk.StringVar(value=""); ttk.Label(filters, textvariable=count_var).pack(side="right")

            holder = ttk.Frame(outer); holder.pack(fill="both", expand=True)
            columns = ["parameter", "area"] + [d[0] for d in datasets]
            tree = ttk.Treeview(holder, columns=columns, show="headings", selectmode="browse")
            tree.heading("parameter", text="Parametr"); tree.column("parameter", width=270, minwidth=180, anchor="w", stretch=False)
            tree.heading("area", text="Obszar"); tree.column("area", width=180, minwidth=140, anchor="w", stretch=False)
            for ident, name, _payload in datasets:
                label = "Bieżący projekt" if ident == "BIEŻĄCY" else f"{ident} — {name}"
                tree.heading(ident, text=label); tree.column(ident, width=190, minwidth=120, anchor="w", stretch=False)
            ysb = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
            xsb = ttk.Scrollbar(holder, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
            tree.grid(row=0, column=0, sticky="nsew"); ysb.grid(row=0, column=1, sticky="ns"); xsb.grid(row=1, column=0, sticky="ew")
            holder.rowconfigure(0, weight=1); holder.columnconfigure(0, weight=1)
            tree.tag_configure("different", background="#fff3cd")
            tree.tag_configure("same", background="#eef7ee")

            def refill(*_args):
                tree.delete(*tree.get_children())
                all_keys = sorted(set().union(*(set((d[2] or {}).keys()) for d in datasets)))
                wanted_area = area_var.get(); query = search_var.get().strip().lower(); shown = 0
                for key in all_keys:
                    if str(key).startswith("_"):
                        continue
                    area = self._design_variant_area_for_key(key)
                    if wanted_area != "Wszystkie" and area != wanted_area:
                        continue
                    if query and query not in str(key).lower() and query not in area.lower():
                        continue
                    raw = [(payload or {}).get(key, None) for _ident, _name, payload in datasets]
                    normalized = [json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str) for v in raw]
                    different = len(set(normalized)) > 1
                    vals = [key, area] + [self._design_variant_display_value(v) for v in raw]
                    tree.insert("", "end", values=vals, tags=("different" if different else "same",))
                    shown += 1
                count_var.set(f"Parametry: {shown}")

            area_box.bind("<<ComboboxSelected>>", refill)
            search_var.trace_add("write", refill)
            btns = ttk.Frame(outer); btns.pack(fill="x", pady=(8,0))
            ttk.Button(btns, text="Tylko różnice", command=lambda: _set_only_differences()).pack(side="left", padx=(0,4))
            ttk.Button(btns, text="Wszystkie", command=lambda: _set_all()).pack(side="left", padx=(0,4))
            ttk.Button(btns, text="Zamknij", command=win.destroy).pack(side="right")
            only_diff = {"value": False}
            def _set_only_differences():
                only_diff["value"] = True
                for iid in tree.get_children():
                    if "different" not in tree.item(iid, "tags"):
                        tree.detach(iid)
                count_var.set(f"Różnice: {len(tree.get_children())}")
            def _set_all():
                only_diff["value"] = False; refill()
            refill(); search_entry.focus_set()

    def _merge_design_variant_areas(self, parent, variant_id):
            """Scal wybrane logiczne obszary konfiguracji z bieżącym projektem."""
            variants = getattr(self, "project_design_variants", {}) or {}
            item = variants.get(variant_id) or {}
            source = copy.deepcopy(item.get("params", {}) or {})
            if not source:
                messagebox.showwarning("Scalanie konfiguracji", "Wybrana konfiguracja nie zawiera danych.", parent=parent)
                return
            current = self._design_variant_payload_from_current()
            win = tk.Toplevel(parent)
            win.title(f"Scal obszary z {variant_id} — {item.get('name', variant_id)}")
            win.geometry("760x650"); win.minsize(650,520); win.transient(parent); win.grab_set()
            outer = ttk.Frame(win, padding=12); outer.pack(fill="both", expand=True)
            ttk.Label(outer, text=f"Scal wybrane obszary z konfiguracji {variant_id} — {item.get('name', variant_id)}", font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
            ttk.Label(outer, text="Tylko zaznaczone obszary zastąpią bieżące wartości. Pozostała część projektu pozostanie bez zmian.", wraplength=720).pack(anchor="w", pady=(3,10))
            area_vars = {}
            summary = tk.Text(outer, height=10, wrap="word", state="disabled")
            checks = ttk.Frame(outer); checks.pack(fill="x")
            for row, area in enumerate(self._design_variant_area_names()):
                keys = sorted(set(self._design_variant_area_keys(source, area)) | set(self._design_variant_area_keys(current, area)))
                changed = [k for k in keys if source.get(k, None) != current.get(k, None)]
                var = tk.BooleanVar(value=False); area_vars[area] = var
                ttk.Checkbutton(checks, text=f"{area} — zmian: {len(changed)} / parametrów: {len(keys)}", variable=var).grid(row=row, column=0, sticky="w", pady=2)
            summary.pack(fill="both", expand=True, pady=(10,8))

            def update_summary(*_args):
                lines=[]
                for area,var in area_vars.items():
                    if not var.get(): continue
                    keys=sorted(set(self._design_variant_area_keys(source,area)) | set(self._design_variant_area_keys(current,area)))
                    changed=[k for k in keys if source.get(k,None)!=current.get(k,None)]
                    lines.append(f"{area}: {len(changed)} zmian")
                    for k in changed[:8]:
                        lines.append(f"  • {k}: {self._design_variant_display_value(current.get(k))} → {self._design_variant_display_value(source.get(k))}")
                    if len(changed)>8: lines.append(f"  • … oraz {len(changed)-8} kolejnych")
                if not lines: lines=["Zaznacz co najmniej jeden obszar."]
                summary.configure(state="normal"); summary.delete("1.0","end"); summary.insert("1.0","\n".join(lines)); summary.configure(state="disabled")
            for var in area_vars.values(): var.trace_add("write", update_summary)

            def select_all(value=True):
                for var in area_vars.values(): var.set(value)
            def apply_merge():
                chosen=[a for a,v in area_vars.items() if v.get()]
                if not chosen:
                    messagebox.showinfo("Scalanie konfiguracji", "Zaznacz co najmniej jeden obszar.", parent=win); return
                changed_keys=[]
                merged=copy.deepcopy(current)
                for area in chosen:
                    keys=set(self._design_variant_area_keys(source,area)) | set(self._design_variant_area_keys(current,area))
                    for key in keys:
                        before=merged.get(key,None)
                        if key in source: merged[key]=copy.deepcopy(source[key])
                        else: merged.pop(key,None)
                        if before != merged.get(key,None): changed_keys.append(key)
                if not changed_keys:
                    messagebox.showinfo("Scalanie konfiguracji", "Wybrane obszary są już identyczne z bieżącym projektem.", parent=win); return
                if not messagebox.askyesno("Scalanie konfiguracji", f"Zastosować {len(changed_keys)} zmian z {len(chosen)} obszarów?\n\nCałość będzie jednym krokiem Cofnij.", parent=win): return
                snapshot=self.make_project_snapshot(); library=copy.deepcopy(self.project_design_variants); active=self.active_project_design_variant_id
                try:
                    self.push_undo_snapshot(snapshot, f"scalenie obszarów konfiguracji {variant_id}")
                    merged["_design_variants"]=library; merged["_active_design_variant_id"]=active
                    self.apply_params(merged); self.refresh_holes_tree()
                    if hasattr(self,"texts_tree"): self.refresh_texts_tree()
                    self.draw_preview(); self.schedule_autosave(delay=100)
                    win.destroy()
                    messagebox.showinfo("Scalanie konfiguracji", f"Zastosowano {len(changed_keys)} zmian.\nŹródło: {variant_id} — {item.get('name',variant_id)}\nObszary: {', '.join(chosen)}", parent=parent)
                except Exception as exc:
                    self.restore_project_snapshot(snapshot)
                    messagebox.showerror("Scalanie konfiguracji", f"Nie udało się zastosować zmian.\n\n{exc}", parent=win)

            btns=ttk.Frame(outer); btns.pack(fill="x")
            ttk.Button(btns,text="Zaznacz wszystko",command=lambda:select_all(True)).pack(side="left",padx=(0,4))
            ttk.Button(btns,text="Wyczyść",command=lambda:select_all(False)).pack(side="left",padx=(0,4))
            ttk.Button(btns,text="Scal wybrane obszary",command=apply_merge).pack(side="right",padx=(4,0))
            ttk.Button(btns,text="Anuluj",command=win.destroy).pack(side="right")
            update_summary()

    def _configuration_validation_payload_fingerprint(self, payload):
            """Stabilny odcisk konfiguracji używany do wykrywania nieaktualnych kontroli."""
            clean = copy.deepcopy(payload or {})
            if isinstance(clean, dict):
                clean.pop("_configuration_validation", None)
                clean.pop("_design_variants", None)
                clean.pop("_active_design_variant_id", None)
                clean.pop("_preview_last_view", None)
                clean.pop("_preview_project_camera_bookmarks", None)
            return self._design_variant_fingerprint(clean)

    def _assembly_validation_rows_for_configuration(self, payload):
            """Waliduje zapisany payload z jego własnymi akceptacjami, bez zmiany bieżącego projektu."""
            previous = copy.deepcopy(getattr(self, "project_assembly_warning_acceptances", {}) or {})
            try:
                accepted = payload.get("_assembly_warning_acceptances", {}) if isinstance(payload, dict) else {}
                self.project_assembly_warning_acceptances = copy.deepcopy(accepted) if isinstance(accepted, dict) else {}
                return self._assembly_validation_rows(copy.deepcopy(payload or {}))
            finally:
                self.project_assembly_warning_acceptances = previous

    def _configuration_validation_summary(self, payload):
            rows = self._assembly_validation_rows_for_configuration(payload)
            report, final_status, counts = self._format_assembly_validation_report(rows)
            return {
                "fingerprint": self._configuration_validation_payload_fingerprint(payload),
                "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "status": final_status,
                "counts": {
                    "ok": int(counts.get("OK", 0)),
                    "accepted": int(counts.get("AKCEPTOWANO", 0)),
                    "warnings": int(counts.get("UWAGA", 0)),
                    "errors": int(counts.get("BŁĄD", 0)),
                },
                "rows": self._serializable_assembly_rows(rows),
                "report": report,
            }

    def _configuration_validation_state(self, item):
            payload = (item or {}).get("params", {}) or {}
            result = (item or {}).get("validation", {}) or {}
            if not result:
                return "Brak kontroli"
            if str(result.get("fingerprint", "")) != self._configuration_validation_payload_fingerprint(payload):
                return "NIEAKTUALNA"
            status = str(result.get("status", "") or "")
            if "NIEGOTOWE" in status:
                return "BŁĘDY"
            if "WYMAGA" in status:
                return "UWAGI"
            if "GOTOWE" in status:
                return "GOTOWA"
            return status or "Brak kontroli"

    def _format_all_configurations_validation_report(self, entries):
            lines = [
                f"CASELAB 3D {self.APP_VERSION_LABEL}",
                "MEGA — ZBIORCZA WALIDACJA KONFIGURACJI PROJEKTU",
                "=" * 78,
                f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                "",
            ]
            total = {"ok": 0, "accepted": 0, "warnings": 0, "errors": 0}
            ready = attention = blocked = 0
            for entry in entries:
                result = entry["result"]
                counts = result.get("counts", {})
                for key in total:
                    total[key] += int(counts.get(key, 0) or 0)
                status = result.get("status", "")
                if "NIEGOTOWE" in status:
                    blocked += 1
                elif "WYMAGA" in status:
                    attention += 1
                else:
                    ready += 1
                lines += [
                    f"[{entry['id']}] {entry['name']}",
                    f"  Status: {status}",
                    f"  OK={counts.get('ok',0)} | Akceptowane={counts.get('accepted',0)} | Ostrzeżenia={counts.get('warnings',0)} | Błędy={counts.get('errors',0)}",
                    f"  SHA-256: {result.get('fingerprint','')}",
                    "",
                ]
                for row in result.get("rows", []):
                    if row.get("status") in ("UWAGA", "BŁĄD"):
                        lines.append(f"    - [{row.get('status')}] {row.get('area')} — {row.get('title')}: {row.get('detail')}")
                if any(row.get("status") in ("UWAGA", "BŁĄD") for row in result.get("rows", [])):
                    lines.append("")
            lines += [
                "=" * 78,
                "PODSUMOWANIE KONFIGURACJI",
                f"Gotowe: {ready} | Wymagają kontroli: {attention} | Z błędami: {blocked}",
                f"Łączne kontrole: OK={total['ok']} | Akceptowane={total['accepted']} | Ostrzeżenia={total['warnings']} | Błędy={total['errors']}",
            ]
            return "\n".join(lines)

    def _show_all_configurations_validation_results(self, entries, report, report_path, parent=None):
            win = tk.Toplevel(parent or self)
            win.title(f"Zbiorcza walidacja konfiguracji — {self.APP_VERSION_LABEL}")
            win.geometry("1280x760")
            win.minsize(980, 560)
            win.transient(parent or self)
            outer = ttk.Frame(win, padding=10); outer.pack(fill="both", expand=True)
            ttk.Label(outer, text="Zbiorcza walidacja konfiguracji projektu", font=("TkDefaultFont", 13, "bold")).pack(anchor="w")
            ttk.Label(outer, text="Wyniki są zapisane przy każdej konfiguracji. Zmiana jej parametrów automatycznie oznaczy kontrolę jako nieaktualną.").pack(anchor="w", pady=(2,8))
            cols=("id","name","status","ok","accepted","warn","errors","checked")
            tree=ttk.Treeview(outer,columns=cols,show="headings",height=18)
            defs=[("id","ID",75),("name","Konfiguracja",260),("status","Status",210),("ok","OK",65),("accepted","Akcept.",75),("warn","Uwagi",65),("errors","Błędy",65),("checked","Sprawdzono",150)]
            for c,t,w in defs:
                tree.heading(c,text=t); tree.column(c,width=w,anchor="w")
            tree.pack(fill="both",expand=True)
            entry_map={}
            for idx,entry in enumerate(entries):
                result=entry["result"]; counts=result.get("counts",{})
                iid=str(idx); entry_map[iid]=entry
                tree.insert("","end",iid=iid,values=(entry["id"],entry["name"],result.get("status",""),counts.get("ok",0),counts.get("accepted",0),counts.get("warnings",0),counts.get("errors",0),result.get("checked_at","")))
            details=tk.Text(outer,height=12,wrap="word"); details.pack(fill="x",pady=(8,6))
            def show_detail(_event=None):
                sel=tree.selection()
                if not sel: return
                entry=entry_map.get(sel[0]); text=(entry or {}).get("result",{}).get("report","")
                details.delete("1.0","end"); details.insert("1.0",text)
            tree.bind("<<TreeviewSelect>>",show_detail)
            if tree.get_children(): tree.selection_set(tree.get_children()[0]); show_detail()
            bar=ttk.Frame(outer); bar.pack(fill="x")
            ttk.Button(bar,text="Kopiuj raport zbiorczy",command=lambda:(self.clipboard_clear(),self.clipboard_append(report))).pack(side="left")
            ttk.Button(bar,text="Otwórz raport",command=lambda:self.open_path_default(report_path)).pack(side="left",padx=6)
            ttk.Button(bar,text="Ranking jakości",command=lambda:self.show_configuration_quality_ranking(win)).pack(side="left",padx=6)
            ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")

    def run_all_project_configurations_validation(self, parent=None):
            """FIX278W190: sprawdza bieżący projekt i wszystkie zapisane konfiguracje jednym poleceniem."""
            parent = parent or self
            try:
                if not self.commit_pending_element_editors("Zbiorcza walidacja konfiguracji", parent=parent, interactive=True):
                    return False
                sources=[("BIEŻĄCY","Bieżący projekt",self._design_variant_payload_from_current(),None)]
                variants=getattr(self,"project_design_variants",{}) or {}
                for vid in sorted(variants):
                    item=variants.get(vid) or {}
                    sources.append((vid,item.get("name",vid),copy.deepcopy(item.get("params",{}) or {}),item))
                progress=tk.Toplevel(parent); progress.title("Kontrola konfiguracji"); progress.geometry("620x190"); progress.resizable(False,False); progress.transient(parent); progress.grab_set()
                frame=ttk.Frame(progress,padding=16); frame.pack(fill="both",expand=True)
                title_var=tk.StringVar(value="Przygotowanie..."); ttk.Label(frame,textvariable=title_var,font=("TkDefaultFont",11,"bold")).pack(anchor="w")
                info_var=tk.StringVar(value=""); ttk.Label(frame,textvariable=info_var).pack(anchor="w",pady=(8,8))
                pb=ttk.Progressbar(frame,maximum=max(1,len(sources)),mode="determinate"); pb.pack(fill="x")
                results=[]
                for idx,(vid,name,payload,item) in enumerate(sources,1):
                    title_var.set(f"Sprawdzanie: {vid} — {name}")
                    info_var.set(f"Konfiguracja {idx}/{len(sources)}")
                    pb["value"]=idx-1; progress.update_idletasks()
                    result=self._configuration_validation_summary(payload)
                    results.append({"id":vid,"name":name,"result":result})
                    if item is not None:
                        item["validation"]=copy.deepcopy(result)
                    pb["value"]=idx; progress.update_idletasks()
                progress.grab_release(); progress.destroy()
                self.schedule_autosave(delay=100)
                report=self._format_all_configurations_validation_report(results)
                out_dir=self.get_output_dir_safe(); reports=out_dir/"REPORTS"; io_fs.ensure_directory(reports, parents=True, exist_ok=True)
                base=re.sub(r"[^A-Za-z0-9_.-]+","_",str(self.get_project_title() or "projekt")).strip("._") or "projekt"
                report_path=reports/f"{base}_CONFIGURATIONS_VALIDATION_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                self._atomic_write_text_file(report_path, report)
                self.write_log(f"Konfiguracje: wykonano zbiorczą walidację {len(results)} stanów; raport: {report_path}")
                self._show_all_configurations_validation_results(results,report,report_path,parent=parent)
                return True
            except Exception as exc:
                try:
                    if 'progress' in locals() and progress.winfo_exists(): progress.destroy()
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.log_exception("run_all_project_configurations_validation",exc)
                messagebox.showerror("Zbiorcza walidacja konfiguracji",str(exc),parent=parent)
                return False

    def _configuration_quality_score(self, result, state=""):
            """Techniczna ocena jakości konfiguracji, bez oceniania jej przeznaczenia.

            Wynik 0..100 zależy wyłącznie od aktualnej walidacji złożenia:
            - błąd: -50 pkt,
            - aktywne ostrzeżenie: -12 pkt,
            - zaakceptowane ostrzeżenie: -2 pkt.
            Brak lub nieaktualna kontrola nie jest klasyfikowana.
            """
            if state in ("Brak kontroli", "NIEAKTUALNA") or not result:
                return None
            counts=(result or {}).get("counts",{}) or {}
            errors=max(0,int(counts.get("errors",0) or 0))
            warnings=max(0,int(counts.get("warnings",0) or 0))
            accepted=max(0,int(counts.get("accepted",0) or 0))
            score=100-(errors*50)-(warnings*12)-(accepted*2)
            return max(0,min(100,int(score)))

    def _configuration_quality_grade(self, score, state=""):
            if state=="NIEAKTUALNA": return "NIEAKTUALNA"
            if state=="Brak kontroli" or score is None: return "BRAK DANYCH"
            if score>=98: return "A+"
            if score>=90: return "A"
            if score>=80: return "B"
            if score>=65: return "C"
            if score>=40: return "D"
            return "E"

    def _collect_configuration_quality_ranking(self, include_current=True):
            entries=[]
            if include_current:
                payload=self._design_variant_payload_from_current()
                result=self._configuration_validation_summary(payload)
                state="BŁĘDY" if int(result.get("counts",{}).get("errors",0) or 0)>0 else ("UWAGI" if int(result.get("counts",{}).get("warnings",0) or 0)>0 else "GOTOWA")
                entries.append({"id":"BIEŻĄCY","name":"Bieżący projekt","payload":payload,"result":result,"state":state,"current":True})
            for vid in sorted((getattr(self,"project_design_variants",{}) or {})):
                item=(self.project_design_variants or {}).get(vid) or {}
                payload=copy.deepcopy(item.get("params",{}) or {})
                result=copy.deepcopy(item.get("validation",{}) or {})
                state=self._configuration_validation_state(item)
                score=self._configuration_quality_score(result,state)
                entries.append({"id":vid,"name":item.get("name",vid),"note":item.get("note",""),"payload":payload,"result":result,"state":state,"current":False,"score":score})
            for entry in entries:
                if "score" not in entry:
                    entry["score"]=self._configuration_quality_score(entry.get("result",{}),entry.get("state",""))
                entry["grade"]=self._configuration_quality_grade(entry.get("score"),entry.get("state",""))
            ranked=[e for e in entries if e.get("score") is not None]
            ranked.sort(key=lambda e:(-int(e.get("score",0)), int((e.get("result",{}).get("counts",{}) or {}).get("errors",0) or 0), int((e.get("result",{}).get("counts",{}) or {}).get("warnings",0) or 0), int((e.get("result",{}).get("counts",{}) or {}).get("accepted",0) or 0), -int((e.get("result",{}).get("counts",{}) or {}).get("ok",0) or 0), str(e.get("id",""))))
            unranked=[e for e in entries if e.get("score") is None]
            for idx,e in enumerate(ranked,1): e["rank"]=idx
            for e in unranked: e["rank"]="—"
            return ranked+unranked

    def _format_configuration_quality_ranking_report(self, entries):
            lines=[f"CASELAB 3D {self.APP_VERSION_LABEL}","MEGA — RANKING JAKOŚCI KONFIGURACJI","="*78,f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}","", "ZASADY PUNKTACJI:","100 pkt - 50 pkt za każdy błąd - 12 pkt za aktywne ostrzeżenie - 2 pkt za zaakceptowane ostrzeżenie.","Brak i nieaktualna kontrola nie są klasyfikowane. Ranking nie ocenia przeznaczenia ani rozmiaru konstrukcji.",""]
            for e in entries:
                counts=(e.get("result",{}).get("counts",{}) or {})
                score="—" if e.get("score") is None else str(e.get("score"))
                lines.append(f"{e.get('rank','—')}. [{e.get('grade','')}] {e.get('id')} — {e.get('name')} | {score}/100 | {e.get('state','')}")
                lines.append(f"   OK={counts.get('ok',0)} | Akceptowane={counts.get('accepted',0)} | Ostrzeżenia={counts.get('warnings',0)} | Błędy={counts.get('errors',0)}")
                rows=e.get("result",{}).get("rows",[]) or []
                issues=[r for r in rows if r.get("status") in ("UWAGA","BŁĄD")]
                for row in issues[:8]:
                    lines.append(f"   - [{row.get('status')}] {row.get('area')} — {row.get('title')}: {row.get('detail')}")
                if len(issues)>8: lines.append(f"   - ... oraz {len(issues)-8} kolejnych pozycji")
                if e.get("note"): lines.append(f"   Opis: {e.get('note')}")
                lines.append("")
            ranked=[e for e in entries if e.get("score") is not None]
            if ranked:
                top_score=ranked[0].get("score")
                top=[e for e in ranked if e.get("score")==top_score]
                lines += ["="*78, "REKOMENDACJA TECHNICZNA"]
                if len(top)==1:
                    lines.append(f"Najwyżej oceniona: {top[0].get('id')} — {top[0].get('name')} ({top_score}/100, klasa {top[0].get('grade')}).")
                else:
                    lines.append(f"Remis {len(top)} konfiguracji z wynikiem {top_score}/100: "+", ".join(f"{e.get('id')} — {e.get('name')}" for e in top)+".")
                lines.append("Ostateczny wybór nadal zależy od funkcji urządzenia, wymiarów i wymagań montażowych.")
            return "\n".join(lines)

    def _apply_ranked_configuration(self, entry, parent=None):
            parent=parent or self
            if not entry or entry.get("current"):
                messagebox.showinfo("Ranking konfiguracji","Bieżący projekt jest już aktywny.",parent=parent); return False
            if bool(getattr(self,"project_edit_locked_var",None) and self.project_edit_locked_var.get()):
                messagebox.showwarning("Ranking konfiguracji","Projekt jest zablokowany.",parent=parent); return False
            vid=entry.get("id"); item=(getattr(self,"project_design_variants",{}) or {}).get(vid) or {}
            payload=copy.deepcopy(item.get("params",{}) or {})
            if not payload: return False
            if not messagebox.askyesno("Zastosuj konfigurację",f"Zastosować {vid} — {entry.get('name')}?\n\nBieżący stan pozostanie w historii Cofnij.",parent=parent): return False
            snapshot=self.make_project_snapshot(); variants=copy.deepcopy(self.project_design_variants)
            try:
                self.push_undo_snapshot(snapshot,"zastosowanie konfiguracji z rankingu")
                payload["_design_variants"]=variants; payload["_active_design_variant_id"]=vid
                self.apply_params(payload); self.refresh_holes_tree()
                if hasattr(self,"texts_tree"): self.refresh_texts_tree()
                self.draw_preview(); self.schedule_autosave(delay=100)
                self.write_log(f"Konfiguracje: zastosowano z rankingu {vid} — {entry.get('name')}")
                return True
            except Exception as exc:
                self.restore_project_snapshot(snapshot)
                messagebox.showerror("Ranking konfiguracji",str(exc),parent=parent)
                return False

    def show_configuration_quality_ranking(self, parent=None, refresh_validation=False):
            """FIX278W200: ranking technicznej jakości bieżącego projektu i zapisanych konfiguracji."""
            parent=parent or self
            try:
                if refresh_validation:
                    if not self.run_all_project_configurations_validation(parent): return
                entries=self._collect_configuration_quality_ranking(include_current=True)
                report=self._format_configuration_quality_ranking_report(entries)
                report_dir=Path(self.get_output_dir())/"REPORTS"; io_fs.ensure_directory(report_dir, parents=True, exist_ok=True)
                report_path=report_dir/f"RANKING_KONFIGURACJI_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.txt"
                self._atomic_write_text_file(report_path,report)
                win=tk.Toplevel(parent); win.title(f"Ranking jakości konfiguracji — {self.APP_VERSION_LABEL}"); win.geometry("1320x790"); win.minsize(1040,600); win.transient(parent)
                outer=ttk.Frame(win,padding=10); outer.pack(fill="both",expand=True)
                ttk.Label(outer,text="Ranking jakości konfiguracji projektu",font=("TkDefaultFont",13,"bold")).pack(anchor="w")
                ttk.Label(outer,text="Ocena techniczna 0–100 opiera się wyłącznie na aktualnej walidacji. Nie ocenia przeznaczenia ani wielkości obudowy.").pack(anchor="w",pady=(2,8))
                cols=("rank","id","name","score","grade","state","ok","accepted","warn","errors")
                tree=ttk.Treeview(outer,columns=cols,show="headings",selectmode="extended",height=18)
                defs=[("rank","Miejsce",65),("id","ID",80),("name","Konfiguracja",280),("score","Punkty",70),("grade","Klasa",70),("state","Kontrola",130),("ok","OK",55),("accepted","Akcept.",70),("warn","Uwagi",60),("errors","Błędy",60)]
                for c,t,w in defs: tree.heading(c,text=t); tree.column(c,width=w,anchor="w")
                tree.pack(fill="both",expand=True)
                entry_map={}
                for idx,e in enumerate(entries):
                    iid=str(idx); entry_map[iid]=e; counts=(e.get("result",{}).get("counts",{}) or {})
                    tree.insert("","end",iid=iid,values=(e.get("rank","—"),e.get("id"),e.get("name"),"—" if e.get("score") is None else e.get("score"),e.get("grade"),e.get("state"),counts.get("ok",0),counts.get("accepted",0),counts.get("warnings",0),counts.get("errors",0)))
                details=tk.Text(outer,height=12,wrap="word"); details.pack(fill="x",pady=(8,6))
                def selected_entries(): return [entry_map[i] for i in tree.selection() if i in entry_map]
                def show_detail(_event=None):
                    sel=selected_entries(); details.delete("1.0","end")
                    if not sel: return
                    e=sel[0]; details.insert("1.0",self._format_configuration_quality_ranking_report([e]))
                def apply_selected():
                    sel=selected_entries()
                    if len(sel)!=1: messagebox.showinfo("Ranking konfiguracji","Wybierz jedną konfigurację.",parent=win); return
                    if self._apply_ranked_configuration(sel[0],win): win.destroy()
                def compare_selected():
                    sel=selected_entries()
                    if len(sel)!=2: messagebox.showinfo("Ranking konfiguracji","Zaznacz dokładnie dwie pozycje przez Ctrl.",parent=win); return
                    rows=self._compare_design_variant_payloads(sel[0].get("payload",{}),sel[1].get("payload",{}))
                    cw=tk.Toplevel(win); cw.title(f"Porównanie — {sel[0].get('id')} ↔ {sel[1].get('id')}"); cw.geometry("1050x650")
                    tv=ttk.Treeview(cw,columns=("path","a","b"),show="headings"); tv.heading("path",text="Parametr"); tv.heading("a",text=sel[0].get("id")); tv.heading("b",text=sel[1].get("id")); tv.column("path",width=380); tv.column("a",width=320); tv.column("b",width=320); tv.pack(fill="both",expand=True,padx=8,pady=8)
                    for i,(path,a,b) in enumerate(rows): tv.insert("","end",iid=str(i),values=(path,str(a),str(b)))
                    ttk.Label(cw,text=f"Różnice: {len(rows)}" if rows else "Brak różnic.").pack(anchor="w",padx=8,pady=(0,8))
                tree.bind("<<TreeviewSelect>>",show_detail); tree.bind("<Double-Button-1>",lambda e:apply_selected())
                if tree.get_children(): tree.selection_set(tree.get_children()[0]); show_detail()
                bar=ttk.Frame(outer); bar.pack(fill="x")
                ttk.Button(bar,text="Zastosuj wybraną",command=apply_selected).pack(side="left")
                ttk.Button(bar,text="Porównaj dwie",command=compare_selected).pack(side="left",padx=5)
                ttk.Button(bar,text="Odśwież walidację i ranking",command=lambda:(win.destroy(),self.show_configuration_quality_ranking(parent,True))).pack(side="left",padx=5)
                ttk.Button(bar,text="Kopiuj raport",command=lambda:(self.clipboard_clear(),self.clipboard_append(report))).pack(side="left",padx=5)
                ttk.Button(bar,text="Otwórz raport",command=lambda:self.open_path_default(report_path)).pack(side="left",padx=5)
                ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")
            except Exception as exc:
                self.log_exception("show_configuration_quality_ranking",exc)
                messagebox.showerror("Ranking konfiguracji",str(exc),parent=parent)

    def show_project_configurations_manager(self):
            """FIX278W190: zarządza konfiguracjami, macierzą, scalaniem i zbiorczą walidacją."""
            try:
                if not self.commit_pending_element_editors("Konfiguracje projektu", parent=self, interactive=True):
                    return
                win = tk.Toplevel(self)
                win.title(f"Konfiguracje projektu — {self.APP_VERSION_LABEL}")
                win.geometry("1120x650")
                win.minsize(900, 520)
                win.transient(self)

                outer = ttk.Frame(win, padding=10)
                outer.pack(fill="both", expand=True)
                ttk.Label(outer, text="Konfiguracje konstrukcji w jednym projekcie", font=("TkDefaultFont", 12, "bold")).pack(anchor="w")
                ttk.Label(outer, text="Każda konfiguracja przechowuje pełny stan parametrów, otworów, napisów, paneli, PCB, LiPo i ustawień montażowych.").pack(anchor="w", pady=(2, 8))

                cols=("id","name","active","date","status","validation","note")
                tree=ttk.Treeview(outer, columns=cols, show="headings", selectmode="extended", height=15)
                heads={"id":"ID","name":"Nazwa","active":"Aktywna","date":"Zmodyfikowano","status":"Zgodność","validation":"Walidacja","note":"Opis"}
                widths={"id":65,"name":195,"active":70,"date":140,"status":105,"validation":125,"note":330}
                for c in cols:
                    tree.heading(c,text=heads[c]); tree.column(c,width=widths[c],anchor="w")
                tree.pack(fill="both",expand=True)

                status_var=tk.StringVar(value="")
                ttk.Label(outer,textvariable=status_var).pack(fill="x",pady=(5,2))

                def selected_ids():
                    return [str(i) for i in tree.selection()]

                def refresh(select_id=None):
                    tree.delete(*tree.get_children())
                    current_fp=self._design_variant_fingerprint(self._design_variant_payload_from_current())
                    variants=getattr(self,"project_design_variants",{}) or {}
                    active=str(getattr(self,"active_project_design_variant_id","") or "")
                    for vid in sorted(variants):
                        item=variants[vid] or {}; payload=item.get("params",{}) or {}
                        fp=str(item.get("sha256") or self._design_variant_fingerprint(payload))
                        same="Bieżąca" if fp==current_fp else "Różna"
                        tree.insert("", "end", iid=vid, values=(vid,item.get("name",vid),"TAK" if vid==active else "",item.get("modified_at",item.get("created_at","")),same,self._configuration_validation_state(item),item.get("note","")))
                    valid=sum(1 for item in variants.values() if self._configuration_validation_state(item)=="GOTOWA")
                    stale=sum(1 for item in variants.values() if self._configuration_validation_state(item)=="NIEAKTUALNA")
                    status_var.set(f"Konfiguracje: {len(variants)} | Aktywna: {active or 'brak'} | Gotowe: {valid} | Nieaktualne: {stale}")
                    if select_id and tree.exists(select_id):
                        tree.selection_set(select_id); tree.focus(select_id); tree.see(select_id)

                def add_new():
                    if bool(getattr(self,"project_edit_locked_var",None) and self.project_edit_locked_var.get()):
                        messagebox.showwarning("Konfiguracje","Projekt jest zablokowany.",parent=win); return
                    name=simpledialog.askstring("Nowa konfiguracja","Nazwa konfiguracji:",parent=win)
                    if not name: return
                    note=simpledialog.askstring("Opis","Krótki opis lub przeznaczenie:",parent=win) or ""
                    self.push_undo_state("dodanie konfiguracji projektu")
                    vid=self._next_design_variant_id(); payload=self._design_variant_payload_from_current(); now=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    self.project_design_variants[vid]={"name":name.strip(),"note":note.strip(),"created_at":now,"modified_at":now,"sha256":self._design_variant_fingerprint(payload),"params":payload}
                    self.active_project_design_variant_id=vid
                    self.schedule_autosave(); refresh(vid)

                def update_selected():
                    ids=selected_ids()
                    if len(ids)!=1: messagebox.showinfo("Konfiguracje","Wybierz jedną konfigurację.",parent=win); return
                    if bool(getattr(self,"project_edit_locked_var",None) and self.project_edit_locked_var.get()):
                        messagebox.showwarning("Konfiguracje","Projekt jest zablokowany.",parent=win); return
                    vid=ids[0]; item=self.project_design_variants.get(vid)
                    if not item: return
                    if not messagebox.askyesno("Aktualizuj konfigurację",f"Zastąpić zawartość „{item.get('name',vid)}” aktualnym stanem projektu?",parent=win): return
                    self.push_undo_state("aktualizacja konfiguracji projektu")
                    payload=self._design_variant_payload_from_current(); item["params"]=payload; item["sha256"]=self._design_variant_fingerprint(payload); item["modified_at"]=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    self.active_project_design_variant_id=vid; self.schedule_autosave(); refresh(vid)

                def apply_selected():
                    ids=selected_ids()
                    if len(ids)!=1: messagebox.showinfo("Konfiguracje","Wybierz jedną konfigurację.",parent=win); return
                    if bool(getattr(self,"project_edit_locked_var",None) and self.project_edit_locked_var.get()):
                        messagebox.showwarning("Konfiguracje","Projekt jest zablokowany.",parent=win); return
                    vid=ids[0]; item=self.project_design_variants.get(vid) or {}; payload=copy.deepcopy(item.get("params",{}))
                    if not payload: return
                    if not messagebox.askyesno("Przełącz konfigurację",f"Zastosować konfigurację „{item.get('name',vid)}”?\n\nBieżący stan pozostaje w historii Cofnij.",parent=win): return
                    snapshot=self.make_project_snapshot(); variants=copy.deepcopy(self.project_design_variants)
                    try:
                        self.push_undo_snapshot(snapshot,"przełączenie konfiguracji projektu")
                        payload["_design_variants"]=variants; payload["_active_design_variant_id"]=vid
                        self.apply_params(payload); self.refresh_holes_tree();
                        if hasattr(self,"texts_tree"): self.refresh_texts_tree()
                        self.draw_preview(); self.schedule_autosave(delay=100); refresh(vid)
                    except Exception as exc:
                        self.restore_project_snapshot(snapshot); messagebox.showerror("Konfiguracje",str(exc),parent=win)

                def rename_selected():
                    ids=selected_ids()
                    if len(ids)!=1: return
                    vid=ids[0]; item=self.project_design_variants.get(vid) or {}
                    name=simpledialog.askstring("Nazwa konfiguracji","Nowa nazwa:",initialvalue=item.get("name",vid),parent=win)
                    if not name: return
                    note=simpledialog.askstring("Opis","Opis:",initialvalue=item.get("note",""),parent=win)
                    self.push_undo_state("zmiana opisu konfiguracji")
                    item["name"]=name.strip(); item["note"]=(note or "").strip(); item["modified_at"]=datetime.now().strftime("%Y-%m-%d %H:%M:%S"); self.schedule_autosave(); refresh(vid)

                def delete_selected():
                    ids=selected_ids()
                    if not ids: return
                    if not messagebox.askyesno("Usuń konfiguracje",f"Usunąć zaznaczone konfiguracje: {len(ids)}?",parent=win): return
                    self.push_undo_state("usunięcie konfiguracji projektu")
                    for vid in ids: self.project_design_variants.pop(vid,None)
                    if self.active_project_design_variant_id in ids: self.active_project_design_variant_id=""
                    self.schedule_autosave(); refresh()

                def compare_selected():
                    ids=selected_ids()
                    if len(ids)==1:
                        left=(self.project_design_variants.get(ids[0]) or {}).get("params",{}); right=self._design_variant_payload_from_current(); title=f"{ids[0]} ↔ bieżący projekt"
                    elif len(ids)==2:
                        left=(self.project_design_variants.get(ids[0]) or {}).get("params",{}); right=(self.project_design_variants.get(ids[1]) or {}).get("params",{}); title=f"{ids[0]} ↔ {ids[1]}"
                    else:
                        messagebox.showinfo("Porównanie","Zaznacz jedną konfigurację (porównanie z projektem) albo dwie konfiguracje.",parent=win); return
                    rows=self._compare_design_variant_payloads(left,right)
                    cw=tk.Toplevel(win); cw.title(f"Porównanie konfiguracji — {title}"); cw.geometry("1000x620")
                    tv=ttk.Treeview(cw,columns=("path","a","b"),show="headings"); tv.heading("path",text="Parametr"); tv.heading("a",text="Wartość A"); tv.heading("b",text="Wartość B"); tv.column("path",width=360); tv.column("a",width=300); tv.column("b",width=300); tv.pack(fill="both",expand=True,padx=8,pady=8)
                    for idx,(path,a,b) in enumerate(rows): tv.insert("","end",iid=str(idx),values=(path,str(a),str(b)))
                    ttk.Label(cw,text=f"Różnice: {len(rows)}" if rows else "Brak różnic — konfiguracje są identyczne.").pack(anchor="w",padx=8,pady=(0,8))

                def show_matrix():
                    self._show_design_variant_matrix(win)

                def merge_selected():
                    ids=selected_ids()
                    if len(ids)!=1:
                        messagebox.showinfo("Scalanie konfiguracji","Wybierz jedną konfigurację źródłową.",parent=win); return
                    if bool(getattr(self,"project_edit_locked_var",None) and self.project_edit_locked_var.get()):
                        messagebox.showwarning("Scalanie konfiguracji","Projekt jest zablokowany.",parent=win); return
                    self._merge_design_variant_areas(win, ids[0])
                    refresh(ids[0])

                buttons=ttk.Frame(outer); buttons.pack(fill="x",pady=(8,0))
                for text,cmd in [("Nowa",add_new),("Zastosuj całą",apply_selected),("Scal obszary",merge_selected),("Macierz",show_matrix),("Kontrola wszystkich",lambda:self.run_all_project_configurations_validation(win)),("Ranking jakości",lambda:self.show_configuration_quality_ranking(win)),("Aktualizuj",update_selected),("Porównaj",compare_selected),("Nazwa / opis",rename_selected),("Usuń",delete_selected),("Odśwież",refresh)]:
                    ttk.Button(buttons,text=text,command=cmd).pack(side="left",padx=(0,4))
                ttk.Button(buttons,text="Zamknij",command=win.destroy).pack(side="right")
                tree.bind("<Double-Button-1>",lambda e: apply_selected())
                refresh()
            except Exception as exc:
                self.log_exception("show_project_configurations_manager",exc)
                messagebox.showerror("Konfiguracje projektu",str(exc),parent=self)
