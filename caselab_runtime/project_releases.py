"""Kontroler wydań projektu CaseLab 3D.

FIX278W1270: numerowane wydania, manifesty, zatwierdzanie, porównania
i przywracanie wydania jako nowej gałęzi projektu.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import importlib

from caselab_core.io_port import application_io as io_fs
import copy
import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog


class ProjectReleaseController:
    """Obsługuje cykl życia wydań bez zmiany publicznego API aplikacji."""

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
        module = importlib.import_module(self.app.__class__.__module__)
        return getattr(module, name, default)

    def _project_release_fingerprint(self, params=None):
        """Stabilny SHA-256 projektu używany w dokumentacji wydania.

        Nie obejmuje ścieżki output ani ścieżki OpenSCAD. Odcisk identyfikuje
        geometrię, elementy, ustawienia montażowe i projektowe akceptacje.
        """
        if params is None:
            try:
                params = self.get_clean_project_params()
            except Exception:
                params = self.read_params()
        payload = dict(params or {}) if isinstance(params, dict) else {"project": params}
        for key in ("_app_version", "_app_version_label", "_print_package_saved_at", "_release_revision", "_release_sha256", "_release_created_at", "_release_note"):
            payload.pop(key, None)
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8", errors="replace")
        return hashlib.sha256(raw).hexdigest()

    def _serializable_assembly_rows(self, rows):
        """Usuwa callbacki GUI z wyników złożenia przed zapisem JSON."""
        safe = []
        for row in rows or []:
            item = {}
            for key, value in dict(row or {}).items():
                if key in ("action", "fix") or callable(value):
                    continue
                if key == "marker" and isinstance(value, dict):
                    item[key] = {k: v for k, v in value.items() if not callable(v)}
                else:
                    item[key] = value
            safe.append(item)
        return safe

    def _build_project_release_documentation(self, params=None):
        """Buduje spójny komplet danych wydania bez modyfikowania projektu."""
        if params is None:
            params = self.read_params()
        rows = self._assembly_validation_rows(params)
        assembly_report, assembly_status, counts = self._format_assembly_validation_report(rows)
        fingerprint = self._project_release_fingerprint(params)
        accepted = [r for r in rows if r.get("status") == "AKCEPTOWANO"]
        warnings = [r for r in rows if r.get("status") == "UWAGA"]
        errors = [r for r in rows if r.get("status") == "BŁĄD"]
        active_parts = []
        try:
            active_parts = [{"mode": mode, "label": label} for mode, label in self.get_complete_stl_export_modes(params)]
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if errors:
            release_status = "NIEGOTOWY"
        elif warnings:
            release_status = "WYMAGA_KONTROLI"
        elif accepted:
            release_status = "GOTOWY_Z_AKCEPTACJAMI"
        else:
            release_status = "GOTOWY"
        created = datetime.now().isoformat(timespec="seconds")
        project_name = self.get_base_filename() or self.safe_project_file_stem() or "projekt"
        data = {
            "format": "caselab3d_project_release_v1",
            "created_at": created,
            "application_version": self._app_constant("APP_VERSION_LABEL", "CaseLab 3D"),
            "project_name": project_name,
            "project_file": str(getattr(self, "current_project_path", "") or ""),
            "project_sha256": fingerprint,
            "release_status": release_status,
            "assembly_status": assembly_status,
            "assembly_counts": counts,
            "accepted_warnings": self._serializable_assembly_rows(accepted),
            "unaccepted_warnings": self._serializable_assembly_rows(warnings),
            "errors": self._serializable_assembly_rows(errors),
            "assembly_results": self._serializable_assembly_rows(rows),
            "active_parts": active_parts,
            "core_dimensions_mm": {
                "case_w": params.get("case_w"), "case_l": params.get("case_l"), "case_h": params.get("case_h"),
                "bottom": params.get("bottom"), "lid_th": params.get("lid_th"),
            },
        }
        lines = [
            f"CASELAB 3D {self._app_constant('APP_VERSION_LABEL', 'CaseLab 3D')}",
            "MEGA — DOKUMENTACJA WYDANIA PROJEKTU",
            "=" * 72,
            f"Data: {created.replace('T', ' ')}",
            f"Projekt: {project_name}",
            f"Plik projektu: {data['project_file'] or '(projekt bez zapisanej ścieżki)'}",
            f"SHA-256 projektu: {fingerprint}",
            f"STATUS WYDANIA: {release_status}",
            f"Status złożenia: {assembly_status}",
            "",
            "AKTYWNE CZĘŚCI:",
        ]
        if active_parts:
            lines.extend(f"- {item['label']} ({item['mode']})" for item in active_parts)
        else:
            lines.append("- brak rozpoznanych aktywnych części")
        lines += ["", "AKCEPTOWANE OSTRZEŻENIA POTWIERDZONE WYDRUKIEM:"]
        if accepted:
            for row in accepted:
                lines.append(f"- {row.get('area')} — {row.get('title')}: {row.get('detail')}")
                lines.append(f"  {row.get('acceptance_note', 'Potwierdzone fizycznym wydrukiem')}")
        else:
            lines.append("- brak")
        if warnings:
            lines += ["", "OSTRZEŻENIA WYMAGAJĄCE DECYZJI:"]
            lines.extend(f"- {r.get('area')} — {r.get('title')}: {r.get('detail')}" for r in warnings)
        if errors:
            lines += ["", "BŁĘDY BLOKUJĄCE WYDANIE:"]
            lines.extend(f"- {r.get('area')} — {r.get('title')}: {r.get('detail')}" for r in errors)
        lines += [
            "", "PODSUMOWANIE ZŁOŻENIA:",
            f"OK: {counts.get('OK', 0)} | Akceptowane: {counts.get('AKCEPTOWANO', 0)} | "
            f"Ostrzeżenia: {counts.get('UWAGA', 0)} | Błędy: {counts.get('BŁĄD', 0)}",
            "", "UWAGA:",
            "Dokument identyfikuje dokładny stan projektu przez SHA-256. Po zmianie parametrów należy wygenerować go ponownie.",
            "Walidacja złożenia nie zastępuje kontroli orientacji, podpór i profilu materiału w slicerze.",
        ]
        return data, "\n".join(lines) + "\n", assembly_report

    def _write_project_release_documentation(self, target_dir, params=None, base_name=None):
        """Zapisuje TXT, JSON i pełny raport złożenia atomowo."""
        target = Path(target_dir)
        io_fs.ensure_directory(target, parents=True, exist_ok=True)
        data, release_text, assembly_report = self._build_project_release_documentation(params)
        stem = re.sub(r"[^A-Za-z0-9._-]+", "_", str(base_name or data.get("project_name") or "projekt")).strip("_") or "projekt"
        txt_path = target / f"{stem}_DOKUMENTACJA_WYDANIA.txt"
        json_path = target / f"{stem}_DOKUMENTACJA_WYDANIA.json"
        assembly_path = target / f"{stem}_WALIDACJA_ZLOZENIA.txt"
        self._atomic_write_text_file(txt_path, release_text)
        self._atomic_write_json_file(json_path, data)
        self._atomic_write_text_file(assembly_path, assembly_report + ("\n" if not assembly_report.endswith("\n") else ""))
        return [txt_path, json_path, assembly_path], data, release_text

    def _project_release_root(self):
        """Folder numerowanych wydań bieżącego projektu."""
        stem = self.safe_project_file_stem() or self.get_base_filename() or "projekt"
        stem = re.sub(r"[^A-Za-z0-9._-]+", "_", str(stem)).strip("._") or "projekt"
        return self.get_output_dir_safe() / "RELEASES" / stem

    def _approved_project_release_path(self):
        return self._project_release_root() / "APPROVED_RELEASE.json"

    def _read_approved_project_release(self):
        path = self._approved_project_release_path()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _set_approved_project_release(self, item, parent=None):
        parent = parent or self
        if not item or str(item.get("release_status", "")).startswith("USZKODZONE"):
            messagebox.showerror("Wydania", "Nie można zatwierdzić uszkodzonego wydania.", parent=parent)
            return False
        payload = {
            "format": "caselab3d_approved_release_v1",
            "revision": item.get("revision"),
            "project_sha256": item.get("project_sha256"),
            "folder": Path(item.get("_folder", "")).name,
            "approved_at": datetime.now().isoformat(timespec="seconds"),
            "application_version": self._app_constant("APP_VERSION_LABEL", "CaseLab 3D"),
        }
        try:
            io_fs.ensure_directory(self._approved_project_release_path().parent, parents=True, exist_ok=True)
            self._atomic_write_json_file(self._approved_project_release_path(), payload)
            self.write_log(f"Zatwierdzono wydanie {payload['revision']} jako aktualne.")
            return True
        except Exception as exc:
            self.log_exception("set_approved_project_release", exc)
            messagebox.showerror("Wydania", str(exc), parent=parent)
            return False

    def _clear_approved_project_release(self, parent=None):
        try:
            path = self._approved_project_release_path()
            if path.exists(): io_fs.remove_path(path)
            self.write_log("Usunięto oznaczenie zatwierdzonego wydania.")
            return True
        except Exception as exc:
            messagebox.showerror("Wydania", str(exc), parent=parent or self)
            return False

    def _release_snapshot_path(self, item):
        if not item: return None
        p = Path(item.get("_folder", "")) / str(item.get("project_snapshot", ""))
        return p if p.is_file() else None

    def _load_release_snapshot_payload(self, item):
        p = self._release_snapshot_path(item)
        if not p:
            raise FileNotFoundError("Brak snapshotu projektu w wybranym wydaniu.")
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Snapshot wydania nie zawiera poprawnego obiektu JSON.")
        return self.resolve_project_asset_paths_after_load(data, p), p

    def restore_release_as_project_branch(self, item, parent=None):
        """Odtwarza niezmienny snapshot jako nową, niezapisaną gałąź roboczą."""
        parent = parent or self
        try:
            data, snapshot_path = self._load_release_snapshot_payload(item)
        except Exception as exc:
            messagebox.showerror("Gałąź projektu", str(exc), parent=parent)
            return False
        revision = str(item.get("revision") or "wydanie")
        if not messagebox.askyesno(
            "Utwórz gałąź z wydania",
            f"Odtworzyć {revision} jako nową, niezapisaną gałąź projektu?\n\n"
            "Snapshot wydania pozostanie nienaruszony. Bieżący projekt zostanie zabezpieczony kopią, "
            "a zapis gałęzi będzie wymagał użycia Zapisz jako.",
            parent=parent,
        ):
            return False
        if not self.confirm_replace_current_project(f"utworzeniem gałęzi z {revision}"):
            return False
        old_project_path = getattr(self, "current_project_path", None)
        try:
            self.make_current_project_state_backup(reason=f"before_branch_from_{revision}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        guard = self._capture_project_load_guard_state()
        try:
            raw_acceptances = data.get("_assembly_warning_acceptances", {})
            self.project_assembly_warning_acceptances = dict(raw_acceptances) if isinstance(raw_acceptances, dict) else {}
            self.project_release_branch_origin = {
                "revision": revision,
                "project_sha256": item.get("project_sha256", ""),
                "release_folder": str(item.get("_folder", "")),
                "snapshot_file": str(snapshot_path),
                "branched_at": datetime.now().isoformat(timespec="seconds"),
            }
            self.apply_params(data)
            self.set_current_project_path(None)
            branch_name = f"Gałąź {revision} — {item.get('project_name') or self.get_base_filename() or 'projekt'}"
            try: self.current_project_name_var.set(branch_name)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try: self.set_project_title(branch_name)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._last_saved_project_hash = "__RELEASE_BRANCH_REQUIRES_SAVE_AS__"
            self._last_saved_project_snapshot = None
            try: self.undo_stack.clear(); self.redo_stack.clear()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try: self.update_preview()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try: self.schedule_autosave(delay=100)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if old_project_path: self.remove_project_recovery_file(old_project_path)
            self.write_log(f"Utworzono gałąź roboczą z wydania {revision}: {snapshot_path}")
            messagebox.showinfo(
                "Gałąź projektu",
                f"Utworzono niezapisaną gałąź z {revision}.\n\nUżyj Zapisz jako, aby nadać jej własny plik projektu.",
                parent=parent,
            )
            return True
        except Exception as exc:
            self._restore_project_load_guard_state(guard)
            self.log_exception("restore_release_as_project_branch", exc)
            messagebox.showerror("Gałąź projektu", f"Nie udało się utworzyć gałęzi.\n\n{exc}", parent=parent)
            return False

    def _scan_project_releases(self):
        root = self._project_release_root()
        entries = []
        if not root.exists():
            return entries
        for meta_path in sorted(root.glob("R*/RELEASE_META.json")):
            try:
                data = json.loads(meta_path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                data["_meta_path"] = str(meta_path)
                data["_folder"] = str(meta_path.parent)
                entries.append(data)
            except Exception as exc:
                entries.append({
                    "revision": meta_path.parent.name,
                    "created_at": "",
                    "release_status": "USZKODZONE_METADANE",
                    "project_sha256": "",
                    "note": str(exc),
                    "_meta_path": str(meta_path),
                    "_folder": str(meta_path.parent),
                })
        approved = self._read_approved_project_release()
        for item in entries:
            item["is_approved"] = bool(
                approved
                and str(item.get("revision", "")) == str(approved.get("revision", ""))
                and str(item.get("project_sha256", "")) == str(approved.get("project_sha256", ""))
            )
        def rev_no(item):
            m = re.search(r"(\d+)", str(item.get("revision", "")))
            return int(m.group(1)) if m else -1
        entries.sort(key=rev_no)
        return entries

    def _next_project_release_revision(self):
        highest = 0
        for item in self._scan_project_releases():
            m = re.search(r"(\d+)", str(item.get("revision", "")))
            if m:
                highest = max(highest, int(m.group(1)))
        return f"R{highest + 1:03d}"

    def _release_manifest_lines(self, folder):
        folder = Path(folder)
        rows = []
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.name == "RELEASE_MANIFEST_SHA256.txt":
                continue
            digest = hashlib.sha256()
            with open(path, "rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            rows.append(f"{digest.hexdigest()}  {path.stat().st_size:12d}  {path.relative_to(folder).as_posix()}")
        return ["CASELAB 3D — MANIFEST WYDANIA SHA-256", "=" * 72] + rows + [""]

    def _flatten_release_payload(self, value, prefix=""):
        """Spłaszcza projekt do czytelnego porównania rewizji."""
        result = {}
        if isinstance(value, dict):
            for key in sorted(value):
                if key in ("_app_version", "_app_version_label", "_print_package_saved_at"):
                    continue
                p = f"{prefix}.{key}" if prefix else str(key)
                result.update(self._flatten_release_payload(value[key], p))
        elif isinstance(value, list):
            for idx, item in enumerate(value):
                result.update(self._flatten_release_payload(item, f"{prefix}[{idx}]"))
            result[f"{prefix}.__count__"] = len(value)
        else:
            result[prefix] = value
        return result

    def _compare_release_payloads(self, left, right):
        a = self._flatten_release_payload(left or {})
        b = self._flatten_release_payload(right or {})
        rows = []
        for key in sorted(set(a) | set(b)):
            av = a.get(key, "<BRAK>")
            bv = b.get(key, "<BRAK>")
            if av != bv:
                rows.append((key, av, bv))
        return rows

    def create_numbered_project_release(self, parent=None):
        """Tworzy niezmienny, przenośny snapshot wydania projektu."""
        parent = parent or self
        if not self.commit_pending_element_editors("Utworzenie wydania", parent=parent, interactive=True):
            return False
        params = self.read_params()
        release_data, _release_text, _assembly_report = self._build_project_release_documentation(params)
        status = str(release_data.get("release_status", "NIEGOTOWY"))
        if status == "NIEGOTOWY":
            messagebox.showerror("Wydanie projektu", "Projekt ma błędy blokujące. Najpierw popraw walidację złożenia.", parent=parent)
            return False
        if status == "WYMAGA_KONTROLI":
            if not messagebox.askyesno("Wydanie projektu", "Projekt ma niezaakceptowane ostrzeżenia. Utworzyć rewizję kontrolną mimo to?", parent=parent):
                return False
        note = simpledialog.askstring("Opis wydania", "Krótki opis zmian / celu rewizji:", parent=parent) or ""
        revision = self._next_project_release_revision()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sha = self._project_release_fingerprint(params)
        root = self._project_release_root()
        final_dir = root / f"{revision}_{stamp}_{sha[:8]}"
        work_dir = root / f".{revision}_{stamp}_{sha[:8]}.tmp"
        try:
            io_fs.ensure_directory(root, parents=True, exist_ok=True)
            if work_dir.exists(): io_fs.remove_tree(work_dir)
            io_fs.ensure_directory(work_dir, parents=True)
            project_dir = work_dir / "PROJECT"; io_fs.ensure_directory(project_dir)
            reports_dir = work_dir / "REPORTS"; io_fs.ensure_directory(reports_dir)
            project_stem = self.safe_project_file_stem() or self.get_base_filename() or "projekt"
            project_path = project_dir / f"{project_stem}_{revision}.caselab.json"
            snapshot = copy.deepcopy(params)
            snapshot["_release_revision"] = revision
            snapshot["_release_sha256"] = sha
            snapshot["_release_created_at"] = datetime.now().isoformat(timespec="seconds")
            snapshot["_release_note"] = note
            snapshot = self.prepare_project_assets_for_save(snapshot, project_path, update_ui=False)
            self._atomic_write_json_file(project_path, snapshot)
            doc_paths, doc_data, _ = self._write_project_release_documentation(reports_dir, snapshot, f"{project_stem}_{revision}")
            meta = {
                "format": "caselab3d_numbered_release_v1",
                "revision": revision,
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "application_version": self._app_constant("APP_VERSION_LABEL", "CaseLab 3D"),
                "project_name": project_stem,
                "source_project_file": str(getattr(self, "current_project_path", "") or ""),
                "project_sha256": sha,
                "release_status": doc_data.get("release_status"),
                "assembly_status": doc_data.get("assembly_status"),
                "note": note,
                "branch_origin": dict(getattr(self, "project_release_branch_origin", {}) or {}),
                "project_snapshot": project_path.relative_to(work_dir).as_posix(),
                "documentation_files": [Path(p).relative_to(work_dir).as_posix() for p in doc_paths],
            }
            self._atomic_write_json_file(work_dir / "RELEASE_META.json", meta)
            self._atomic_write_text_file(work_dir / "RELEASE_MANIFEST_SHA256.txt", "\n".join(self._release_manifest_lines(work_dir)))
            if final_dir.exists():
                raise FileExistsError(f"Folder wydania już istnieje: {final_dir}")
            io_fs.atomic_replace(work_dir, final_dir)
            self.write_log(f"Utworzono wydanie {revision}: {final_dir}")
            messagebox.showinfo("Wydanie projektu", f"Utworzono {revision}\nStatus: {meta['release_status']}\nSHA-256: {sha}\n\n{final_dir}", parent=parent)
            return True
        except Exception as exc:
            try:
                if work_dir.exists(): io_fs.remove_tree(work_dir)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.log_exception("create_numbered_project_release", exc)
            messagebox.showerror("Wydanie projektu", str(exc), parent=parent)
            return False

    def show_project_release_manager(self):
        """Historia rewizji, porównania, zatwierdzanie i tworzenie gałęzi roboczych."""
        win = tk.Toplevel(self)
        win.title(f"Centrum wydań projektu — {self._app_constant('APP_VERSION_LABEL', 'CaseLab 3D')}")
        win.geometry("1260x760")
        win.transient(self)
        head = ttk.Frame(win, padding=10); head.pack(fill="x")
        ttk.Label(head, text="CENTRUM WYDAŃ PROJEKTU", font=("Segoe UI", 15, "bold")).pack(side="left")
        status_var = tk.StringVar(value="")
        ttk.Label(head, textvariable=status_var).pack(side="right")
        cols=("approved","rev","date","status","sha","note")
        tree=ttk.Treeview(win,columns=cols,show="headings",height=16,selectmode="extended")
        labels={"approved":"Aktualne","rev":"Rewizja","date":"Data","status":"Status","sha":"SHA-256","note":"Opis"}
        widths={"approved":75,"rev":80,"date":155,"status":180,"sha":150,"note":480}
        for c in cols:
            tree.heading(c,text=labels[c]); tree.column(c,width=widths[c],anchor="w")
        tree.pack(fill="both",expand=True,padx=10,pady=(0,8))
        detail=tk.Text(win,height=10,wrap="word",font=("Consolas",9)); detail.pack(fill="x",padx=10,pady=(0,8))
        entries=[]
        def selected_items():
            out=[]
            for iid in tree.selection():
                try: out.append(entries[int(iid)])
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return out
        def selected_one():
            items=selected_items(); return items[0] if items else None
        def refresh(select_revision=None):
            nonlocal entries
            entries=self._scan_project_releases()
            tree.delete(*tree.get_children())
            approved = next((i for i in entries if i.get("is_approved")), None)
            for i,item in enumerate(entries):
                tree.insert("", "end", iid=str(i), values=("TAK" if item.get("is_approved") else "", item.get("revision",""), str(item.get("created_at",""))[:19].replace("T"," "), item.get("release_status",""), str(item.get("project_sha256",""))[:16], item.get("note","")))
                if select_revision and str(item.get("revision")) == str(select_revision): tree.selection_set(str(i))
            status_var.set(f"Wydania: {len(entries)} | Zatwierdzone: {approved.get('revision') if approved else 'brak'} | Następne: {self._next_project_release_revision()}")
            detail.delete("1.0","end")
        def show_detail(event=None):
            items=selected_items(); detail.delete("1.0","end")
            if not items: return
            if len(items)==1:
                item=items[0]
                view={k:v for k,v in item.items() if not str(k).startswith("_")}
                view["approved"] = bool(item.get("is_approved"))
                detail.insert("1.0", json.dumps(view,ensure_ascii=False,indent=2,default=str))
            else:
                detail.insert("1.0", "Wybrano wydania: " + ", ".join(str(i.get("revision")) for i in items) + "\n\nUżyj „Porównaj dwa wydania”.")
        def open_folder():
            item=selected_one(); self.open_path_default(Path(item["_folder"]) if item else self._project_release_root())
        def open_project():
            item=selected_one()
            if not item: return
            p=self._release_snapshot_path(item)
            if p: self.open_path_default(p)
            else: messagebox.showerror("Wydania", "Brak snapshotu projektu.", parent=win)
        def show_compare(left_item,right_item,left_title,right_title):
            try:
                left,_=self._load_release_snapshot_payload(left_item) if left_item else (self.read_params(),None)
                right,_=self._load_release_snapshot_payload(right_item) if right_item else (self.read_params(),None)
                diffs=self._compare_release_payloads(left,right)
            except Exception as exc:
                messagebox.showerror("Porównanie",str(exc),parent=win); return
            cwin=tk.Toplevel(win); cwin.title(f"Porównanie {left_title} ↔ {right_title}"); cwin.geometry("1220x740")
            cols2=("field","left","right"); tv=ttk.Treeview(cwin,columns=cols2,show="headings")
            for c,t,w in (("field","Pole",420),("left",left_title,370),("right",right_title,370)):
                tv.heading(c,text=t); tv.column(c,width=w,anchor="w")
            tv.pack(fill="both",expand=True,padx=10,pady=10)
            for idx,(key,a,b) in enumerate(diffs[:5000]): tv.insert("","end",iid=str(idx),values=(key,str(a),str(b)))
            ttk.Label(cwin,text=f"Różnice: {len(diffs)}" + (" (pokazano pierwsze 5000)" if len(diffs)>5000 else "")).pack(anchor="w",padx=10,pady=(0,10))
        def compare_current():
            item=selected_one()
            if item: show_compare(item,None,str(item.get("revision","Wydanie")),"Bieżący projekt")
        def compare_two():
            items=selected_items()
            if len(items)!=2:
                messagebox.showinfo("Porównanie wydań","Zaznacz dokładnie dwa wydania, używając Ctrl+klik.",parent=win); return
            items=sorted(items,key=lambda x:int(re.search(r"(\d+)",str(x.get("revision","0"))).group(1)) if re.search(r"(\d+)",str(x.get("revision","0"))) else 0)
            show_compare(items[0],items[1],str(items[0].get("revision")),str(items[1].get("revision")))
        def approve():
            item=selected_one()
            if not item: return
            if messagebox.askyesno("Zatwierdź wydanie",f"Oznaczyć {item.get('revision')} jako aktualnie zatwierdzone wydanie projektu?",parent=win):
                if self._set_approved_project_release(item,parent=win): refresh(item.get("revision"))
        def clear_approved():
            if messagebox.askyesno("Wydania","Usunąć oznaczenie aktualnie zatwierdzonego wydania?",parent=win):
                if self._clear_approved_project_release(parent=win): refresh()
        def branch():
            item=selected_one()
            if item and self.restore_release_as_project_branch(item,parent=win): win.destroy()
        def create_release():
            if self.create_numbered_project_release(parent=win): refresh()
        tree.bind("<<TreeviewSelect>>",show_detail); tree.bind("<Double-1>",lambda e:open_folder())
        bar=ttk.Frame(win,padding=(10,0,10,10)); bar.pack(fill="x")
        ttk.Button(bar,text="Utwórz wydanie",command=create_release).pack(side="left")
        ttk.Button(bar,text="Porównaj z bieżącym",command=compare_current).pack(side="left",padx=4)
        ttk.Button(bar,text="Porównaj dwa wydania",command=compare_two).pack(side="left",padx=4)
        ttk.Button(bar,text="Utwórz gałąź",command=branch).pack(side="left",padx=4)
        ttk.Button(bar,text="Zatwierdź jako aktualne",command=approve).pack(side="left",padx=4)
        ttk.Button(bar,text="Usuń zatwierdzenie",command=clear_approved).pack(side="left",padx=4)
        ttk.Button(bar,text="Otwórz snapshot",command=open_project).pack(side="left",padx=4)
        ttk.Button(bar,text="Otwórz folder",command=open_folder).pack(side="left",padx=4)
        ttk.Button(bar,text="Odśwież",command=refresh).pack(side="left",padx=4)
        ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")
        refresh()
        return True

    def show_project_release_documentation(self):
        """Interaktywne Centrum dokumentacji wydania projektu."""
        if not self.commit_pending_element_editors("Dokumentacja wydania", parent=self, interactive=True):
            return False
        try:
            params = self.read_params()
            reports = self.get_output_dir_safe() / "REPORTS"
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            base = f"{self.get_base_filename() or 'projekt'}_{stamp}"
            paths, data, release_text = self._write_project_release_documentation(reports, params, base)
        except Exception as exc:
            self.log_exception("show_project_release_documentation", exc)
            messagebox.showerror("Dokumentacja wydania", str(exc))
            return False
        win = tk.Toplevel(self)
        win.title(f"Dokumentacja wydania projektu — {self._app_constant('APP_VERSION_LABEL', 'CaseLab 3D')}")
        win.geometry("1040x760")
        win.transient(self)
        head = ttk.Frame(win, padding=10); head.pack(fill="x")
        ttk.Label(head, text=f"STATUS: {data.get('release_status')}", font=("Segoe UI", 15, "bold")).pack(side="left")
        ttk.Label(head, text=f"  SHA-256: {data.get('project_sha256', '')[:20]}…").pack(side="left", padx=12)
        txt = tk.Text(win, wrap="word", font=("Consolas", 9))
        txt.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        txt.insert("1.0", release_text)
        txt.configure(state="disabled")
        bar = ttk.Frame(win, padding=(10, 0, 10, 10)); bar.pack(fill="x")
        ttk.Button(bar, text="Kopiuj", command=lambda:(self.clipboard_clear(), self.clipboard_append(release_text))).pack(side="left")
        ttk.Button(bar, text="Otwórz TXT", command=lambda:self.open_path_default(paths[0])).pack(side="left", padx=6)
        ttk.Button(bar, text="Otwórz folder", command=lambda:self.open_path_default(reports)).pack(side="left", padx=6)
        ttk.Button(bar, text="Walidacja złożenia", command=lambda:(win.destroy(), self.after(100, self.run_assembly_validation))).pack(side="left", padx=6)
        ttk.Button(bar, text="Utwórz wydanie", command=lambda:self.create_numbered_project_release(parent=win)).pack(side="left", padx=6)
        ttk.Button(bar, text="Historia wydań", command=lambda:self.show_project_release_manager()).pack(side="left", padx=6)
        ttk.Button(bar, text="Zamknij", command=win.destroy).pack(side="right")
        self.write_log(f"Dokumentacja wydania: {data.get('release_status')}; {paths[0]}")
        return True

