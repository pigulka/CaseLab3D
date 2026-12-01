"""Kontroler odzyskiwania, autosave, kopii i ostatnich projektów CaseLab 3D.

FIX278W1240: wydziela operacje recovery z CaseLabApp bez zmiany publicznego API.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import hashlib
import json
import re
import shutil
import sys
import webbrowser
from datetime import datetime
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import ttk as ttk


class ProjectRecoveryController:
    """Obsługuje autosave, recovery, backupy i listę ostatnich projektów."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)
        module = sys.modules.get(app.__class__.__module__)
        object.__setattr__(self, "_app_module", module)
        init_method = getattr(app.__class__, "__init__", None)
        app_globals = getattr(init_method, "__globals__", {})
        object.__setattr__(self, "_app_globals", app_globals)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name in {"app", "_app_module", "_app_globals"}:
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_constant(self, name, default=None):
        """Pobiera jawną stałą z modułu głównego aplikacji."""
        if self._app_module is not None and hasattr(self._app_module, name):
            return getattr(self._app_module, name)
        return self._app_globals.get(name, default)

    def get_project_recovery_path(self, project_path=None):
        """Zwraca ścieżkę autosave dla zapisanego albo jeszcze nienazwanego projektu.

        FIX278W49: projekt bez current_project_path korzysta ze stałego pliku sesji,
        dzięki czemu praca wykonana przed pierwszym ręcznym zapisem też jest odzyskiwalna.
        """
        try:
            if project_path == "__UNTITLED__":
                return self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery") / self._app_constant("UNTITLED_RECOVERY_NAME", "untitled_recovery.caselab.json")
            raw = project_path or getattr(self, "current_project_path", None)
            if not raw:
                return self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery") / self._app_constant("UNTITLED_RECOVERY_NAME", "untitled_recovery.caselab.json")
            source = Path(raw).resolve()
            safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", source.stem).strip("._") or "projekt"
            digest = hashlib.sha1(str(source).encode("utf-8", errors="ignore")).hexdigest()[:10]
            return self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery") / f"{safe_stem}_{digest}.autosave.caselab.json"
        except Exception:
            return self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery") / self._app_constant("UNTITLED_RECOVERY_NAME", "untitled_recovery.caselab.json") if not project_path else None

    def remove_project_recovery_file(self, project_path=None):
        """Usuwa autosave odzyskiwania po świadomym zapisie lub odrzuceniu zmian."""
        try:
            recovery = self.get_project_recovery_path(project_path)
            removed = False
            if recovery and recovery.exists():
                recovery.unlink()
                removed = True
            # FIX278W55: autosave może mieć własny katalog zasobów (np. obraz PCB).
            # Po świadomym zapisie/odrzuceniu usuwamy również ten katalog, aby nie
            # zostawiać osieroconych kopii obrazów w autosave_recovery.
            if recovery:
                recovery_assets = self.get_project_assets_dir_for_path(recovery)
                if recovery_assets.exists() and recovery_assets.is_dir():
                    shutil.rmtree(recovery_assets, ignore_errors=False)
                    removed = True
            if removed:
                self.write_log(f"OK: usunięto autosave odzyskiwania i jego zasoby: {recovery}")
                return True
        except Exception as e:
            try:
                self.write_log(f"UWAGA: nie udało się usunąć autosave odzyskiwania: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def write_project_recovery_file(self, project_path=None):
        """Zapisuje stan roboczy do osobnego pliku, bez nadpisywania projektu.

        Plik odzyskiwania nie zmienia current_project_path, listy ostatnich projektów,
        znacznika ostatniego zapisu ani historii Cofnij/Ponów.
        """
        source = project_path or getattr(self, "current_project_path", None)
        recovery = self.get_project_recovery_path(source)
        if recovery is None:
            return None
        try:
            self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery").mkdir(parents=True, exist_ok=True)
            params = self.get_clean_project_params()
            params["_project_edit_locked"] = bool(self.project_edit_locked_var.get()) if hasattr(self, "project_edit_locked_var") else False
            params["_autosave_recovery"] = True
            params["_autosave_created"] = datetime.now().isoformat(timespec="seconds")
            params["_autosave_source_path"] = str(Path(source).resolve()) if source else ""
            params["_autosave_untitled"] = not bool(source)

            # FIX278W55: plik odzyskiwania leży w innym katalogu niż projekt.
            # Kopiujemy obraz PCB do katalogu zasobów autosave i zapisujemy ścieżkę
            # względną względem samego pliku odzyskiwania. Dzięki temu odzyskany
            # projekt jest samowystarczalny także po awarii lub przeniesieniu folderu.
            raw_pcb = str(params.get("pcb_image_path", "") or "").strip()
            if raw_pcb and source and not Path(raw_pcb).is_absolute():
                source_candidate = (Path(source).resolve().parent / raw_pcb).resolve()
                if source_candidate.exists():
                    params["pcb_image_path"] = str(source_candidate)
            params = self.prepare_project_assets_for_save(params, recovery, update_ui=False)

            self._atomic_write_json_file(recovery, params)
            self.write_log(f"AUTOZAPIS: zapisano plik odzyskiwania: {recovery}")
            return recovery
        except Exception as e:
            try:
                self.log_exception("write_project_recovery_file", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    def schedule_autosave(self, delay=1200):
        """Planowany autosave do osobnego pliku odzyskiwania.

        FIX278W48: autosave nie nadpisuje już właściwego projektu i nie oznacza
        niezapisanych zmian jako zapisanych. Oryginał zmienia wyłącznie jawne Zapisz.
        """
        try:
            pending = getattr(self, "_project_autosave_after_id", None)
            if pending:
                try:
                    self.after_cancel(pending)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._project_autosave_after_id = self.after(max(50, int(delay)), self._run_scheduled_autosave)
        except Exception:
            self._project_autosave_after_id = None

    def _run_scheduled_autosave(self):
        self._project_autosave_after_id = None
        try:
            project_path = getattr(self, "current_project_path", None)
            if not self.has_unsaved_project_changes():
                return
            self.write_project_recovery_file(project_path)
        except Exception as e:
            try:
                self.log_exception("schedule_autosave", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _unique_project_backup_path(self, stem, reason):
        """Zwraca nieistniejącą ścieżkę kopii zapasowej.

        FIX278W52: znacznik czasu zawiera mikrosekundy, a dodatkowy licznik
        zabezpiecza przed kolizją nawet przy kilku kopiach tworzonych niemal
        jednocześnie lub przy nietypowej rozdzielczości zegara systemowego.
        """
        self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").mkdir(parents=True, exist_ok=True)
        safe_stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", str(stem)).strip("_") or "projekt"
        safe_reason = re.sub(r"[^A-Za-z0-9_\-]+", "_", str(reason)).strip("_") or "backup"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        candidate = self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups") / f"{safe_stem}_{safe_reason}_{stamp}.caselab.json"
        counter = 1
        while candidate.exists():
            candidate = self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups") / f"{safe_stem}_{safe_reason}_{stamp}_{counter:02d}.caselab.json"
            counter += 1
        return candidate

    def _prepare_backup_payload_with_assets(self, payload, source_project_path, backup_path):
        """Przygotowuje samowystarczalny JSON kopii wraz z zasobami PCB.

        FIX278W56: kopia leży w innym katalogu niż projekt źródłowy, dlatego
        względna ścieżka obrazu PCB musi zostać najpierw rozwiązana względem
        projektu źródłowego, a następnie skopiowana do katalogu zasobów kopii.
        """
        data = dict(payload or {})
        try:
            raw = str(data.get("pcb_image_path", "") or "").strip()
            if raw:
                candidate = Path(raw)
                if not candidate.is_absolute() and source_project_path:
                    candidate = (Path(source_project_path).parent / candidate).resolve()
                if candidate.exists() and candidate.is_file():
                    data["pcb_image_path"] = str(candidate)
            data = self.prepare_project_assets_for_save(data, backup_path, update_ui=False)
        except Exception as e:
            self.write_log(f"UWAGA: nie udało się dołączyć zasobów do kopii: {e}")
        return data

    def make_project_backup_copy(self, source_path=None, reason="save"):
        """Tworzy unikalną, atomową i samowystarczalną kopię projektu.

        FIX278W56: kopia zawiera własny katalog zasobów, więc obraz PCB nie
        znika po przywróceniu projektu z katalogu backups.
        """
        backup_path = None
        try:
            path = source_path
            if path is None:
                path = getattr(self, "current_project_path", None)
            if not path:
                return None

            path = Path(path)
            if not path.exists() or not path.is_file():
                return None

            payload = json.loads(path.read_text(encoding="utf-8"))
            stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", path.stem).strip("_") or "projekt"
            backup_path = self._unique_project_backup_path(stem, reason)
            payload = self._prepare_backup_payload_with_assets(payload, path, backup_path)
            payload["_backup_reason"] = reason
            payload["_backup_created"] = datetime.now().isoformat(timespec="microseconds")
            payload["_backup_source_path"] = str(path.resolve())

            self._atomic_write_json_file(backup_path, payload)
            self.write_log(f"OK: przenośna kopia projektu z zasobami: {backup_path.resolve()}")
            self.cleanup_project_backups(max_files=100)
            return backup_path
        except Exception as e:
            try:
                if backup_path:
                    assets = self.get_project_assets_dir_for_path(backup_path)
                    if assets.exists() and assets.is_dir() and not Path(backup_path).exists():
                        shutil.rmtree(assets, ignore_errors=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.write_log(f"UWAGA: nie udało się zrobić kopii pliku projektu: {e}")
            return None

    def make_current_project_state_backup(self, reason="before_change"):
        """Zapisuje unikalną, atomową kopię aktualnego stanu z pamięci.

        Chroni także niezapisane zmiany. FIX278W52 usuwa możliwość nadpisania
        dwóch kopii utworzonych w tej samej sekundzie i zabezpiecza plik kopii
        przed przerwaniem zapisu.
        """
        backup_path = None
        try:
            self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").mkdir(parents=True, exist_ok=True)
            try:
                params = self.get_clean_project_params()
            except Exception:
                return None

            title = params.get("project_title") or "projekt"
            try:
                if getattr(self, "current_project_path", None):
                    title = Path(self.current_project_path).stem
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", str(title)).strip("_") or "projekt"
            backup_path = self._unique_project_backup_path(stem, reason)

            payload = dict(params)
            source_project_path = getattr(self, "current_project_path", None)
            payload = self._prepare_backup_payload_with_assets(payload, source_project_path, backup_path)
            payload["_backup_reason"] = reason
            payload["_backup_created"] = datetime.now().isoformat(timespec="microseconds")
            payload["_backup_source_path"] = str(source_project_path or "")

            # Korzystamy z tej samej atomowej procedury co przy zapisie projektu.
            self._atomic_write_json_file(backup_path, payload)
            self.write_log(f"OK: unikalna atomowa kopia stanu projektu: {backup_path.resolve()}")
            self.cleanup_project_backups(max_files=100)
            return backup_path
        except Exception as e:
            try:
                if backup_path and Path(backup_path).exists():
                    # Plik istnieje wyłącznie po udanej atomowej zamianie; nie usuwamy go.
                    pass
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.write_log(f"UWAGA: nie udało się zrobić kopii stanu projektu: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    def cleanup_project_backups(self, max_files=80):
        """FIX175: ogranicza liczbę kopii zapasowych, żeby folder nie rósł bez końca."""
        try:
            if not self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").exists():
                return
            files = sorted(
                [p for p in self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").glob("*.json") if p.is_file()],
                key=lambda p: p.stat().st_mtime if p.exists() else 0,
                reverse=True
            )
            for old_file in files[max_files:]:
                try:
                    old_assets = self.get_project_assets_dir_for_path(old_file)
                    old_file.unlink()
                    if old_assets.exists() and old_assets.is_dir():
                        shutil.rmtree(old_assets, ignore_errors=True)
                    self.write_log(f"OK: usunięto starą kopię projektu i jej zasoby: {old_file.name}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            self.write_log(f"UWAGA: cleanup_project_backups: {e}")

    def _recovery_entry_assets_dir(self, path):
        """Zwraca katalog zasobów powiązany z kopią lub autosave."""
        try:
            return self.get_project_assets_dir_for_path(Path(path))
        except Exception:
            p = Path(path)
            name = p.name
            if name.endswith(".caselab.json"):
                base = name[:-len(".caselab.json")]
            else:
                base = p.stem
            return p.parent / f"{base}_assets"

    def _validate_recovery_entry(self, path, kind="backup"):
        """Waliduje plik odzyskiwania bez modyfikowania bieżącego projektu."""
        p = Path(path)
        result = {
            "path": p, "kind": kind, "status": "USZKODZONY", "issues": [],
            "data": None, "title": p.stem, "created": "", "reason": "",
            "source": "", "holes": 0, "texts": 0, "size": 0, "mtime": 0,
        }
        try:
            st = p.stat()
            result["size"] = int(st.st_size)
            result["mtime"] = float(st.st_mtime)
            if st.st_size <= 2:
                raise ValueError("plik jest pusty lub zbyt mały")
            data = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("główny JSON nie jest obiektem")
            result["data"] = data
            result["title"] = str(data.get("project_title") or data.get("project_name") or p.stem)
            result["created"] = str(data.get("_backup_created") or data.get("_autosave_created") or "")
            result["reason"] = str(data.get("_backup_reason") or ("autosave" if kind == "autosave" else ""))
            result["source"] = str(data.get("_backup_source_path") or data.get("_autosave_source_path") or "")
            holes = data.get("holes", [])
            texts = data.get("text_items", data.get("texts", []))
            if holes is not None and not isinstance(holes, list):
                result["issues"].append("pole holes nie jest listą")
            if texts is not None and not isinstance(texts, list):
                result["issues"].append("pole text_items nie jest listą")
            result["holes"] = len(holes) if isinstance(holes, list) else 0
            result["texts"] = len(texts) if isinstance(texts, list) else 0

            # Sprawdź podstawowy zestaw danych projektu bez wymuszania starego formatu.
            known = {"case_width", "case_depth", "case_height", "holes", "text_items", "project_title"}
            if not any(k in data for k in known):
                result["issues"].append("brak rozpoznawalnych danych projektu")

            raw_asset = str(data.get("pcb_image_path", "") or "").strip()
            if raw_asset:
                asset = Path(raw_asset)
                if not asset.is_absolute():
                    asset = (p.parent / asset).resolve()
                if not asset.is_file():
                    result["issues"].append(f"brak zasobu PCB: {raw_asset}")

            # Katalog zasobów może istnieć, ale nie może zawierać plików tymczasowych.
            assets_dir = self._recovery_entry_assets_dir(p)
            if assets_dir.exists():
                temp_files = [x.name for x in assets_dir.rglob("*") if x.is_file() and (x.name.endswith(".tmp") or ".tmp." in x.name)]
                if temp_files:
                    result["issues"].append(f"pozostałe pliki tymczasowe zasobów: {len(temp_files)}")

            if not result["issues"]:
                result["status"] = "OK"
            else:
                # Brak zasobu jest ostrzeżeniem, błędna struktura JSON jest uszkodzeniem.
                structural = any(("nie jest listą" in x or "brak rozpoznawalnych" in x) for x in result["issues"])
                result["status"] = "USZKODZONY" if structural else "OSTRZEŻENIE"
        except Exception as exc:
            result["issues"].append(str(exc))
            result["status"] = "USZKODZONY"
        return result

    def collect_project_recovery_entries(self):
        """Zbiera wszystkie kopie i autosave wraz z walidacją."""
        entries = []
        try:
            self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").mkdir(parents=True, exist_ok=True)
            self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery").mkdir(parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        for p in sorted(self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").glob("*.json"), key=lambda x: x.stat().st_mtime if x.exists() else 0, reverse=True):
            if p.is_file():
                entries.append(self._validate_recovery_entry(p, "backup"))
        for p in sorted(self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery").glob("*.json"), key=lambda x: x.stat().st_mtime if x.exists() else 0, reverse=True):
            if p.is_file():
                entries.append(self._validate_recovery_entry(p, "autosave"))
        entries.sort(key=lambda e: e.get("mtime", 0), reverse=True)
        return entries

    def _format_recovery_entry_details(self, entry):
        if not entry:
            return "Wybierz wpis z listy."
        p = Path(entry["path"])
        try:
            dt = datetime.fromtimestamp(entry.get("mtime", 0)).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            dt = "—"
        lines = [
            f"Status: {entry.get('status')}",
            f"Typ: {'Autosave' if entry.get('kind') == 'autosave' else 'Kopia zapasowa'}",
            f"Projekt: {entry.get('title')}",
            f"Plik: {p}",
            f"Data pliku: {dt}",
            f"Rozmiar: {entry.get('size', 0) / 1024:.1f} kB",
            f"Otwory: {entry.get('holes', 0)} | Napisy: {entry.get('texts', 0)}",
        ]
        if entry.get("created"):
            lines.append(f"Utworzono: {entry.get('created')}")
        if entry.get("reason"):
            lines.append(f"Powód: {entry.get('reason')}")
        if entry.get("source"):
            lines.append(f"Projekt źródłowy: {entry.get('source')}")
        assets = self._recovery_entry_assets_dir(p)
        lines.append(f"Zasoby: {assets if assets.exists() else 'brak osobnego katalogu'}")
        issues = entry.get("issues") or []
        lines.append("")
        if issues:
            lines.append("Problemy:")
            lines.extend(f"- {x}" for x in issues)
        else:
            lines.append("Walidacja: plik i powiązane zasoby wyglądają poprawnie.")
        return "\n".join(lines)

    def _compare_recovery_entry_with_current(self, entry):
        data = (entry or {}).get("data")
        if not isinstance(data, dict):
            return "Nie można porównać: wpis nie zawiera poprawnego projektu."
        try:
            current = self.get_clean_project_params()
        except Exception as exc:
            return f"Nie można pobrać bieżącego projektu: {exc}"
        ignored = {
            "_backup_reason", "_backup_created", "_backup_source_path",
            "_autosave_recovery", "_autosave_created", "_autosave_source_path", "_autosave_untitled",
            "project_preview_camera_bookmarks", "project_last_preview_view",
        }
        keys = sorted((set(current) | set(data)) - ignored)
        changed = []
        for key in keys:
            a, b = current.get(key), data.get(key)
            try:
                same = json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)
            except Exception:
                same = a == b
            if not same:
                changed.append(key)
        cur_holes = len(current.get("holes", [])) if isinstance(current.get("holes", []), list) else 0
        rec_holes = len(data.get("holes", [])) if isinstance(data.get("holes", []), list) else 0
        cur_texts = len(current.get("text_items", [])) if isinstance(current.get("text_items", []), list) else 0
        rec_texts = len(data.get("text_items", [])) if isinstance(data.get("text_items", []), list) else 0
        lines = [
            "PORÓWNANIE Z BIEŻĄCYM PROJEKTEM",
            "",
            f"Różniące się pola: {len(changed)}",
            f"Otwory: bieżący {cur_holes} / odzyskiwany {rec_holes}",
            f"Napisy: bieżący {cur_texts} / odzyskiwany {rec_texts}",
        ]
        if changed:
            lines.append("")
            lines.append("Najważniejsze różnice:")
            for key in changed[:60]:
                av, bv = current.get(key), data.get(key)
                def short(v):
                    s = str(v)
                    return s if len(s) <= 90 else s[:87] + "..."
                lines.append(f"- {key}: {short(av)}  →  {short(bv)}")
            if len(changed) > 60:
                lines.append(f"- ... oraz {len(changed) - 60} kolejnych pól")
        else:
            lines.append("\nBrak różnic w danych projektu.")
        return "\n".join(lines)

    def restore_recovery_entry(self, entry, parent=None):
        """Bezpiecznie przywraca wybraną kopię/autosave jako niezapisany projekt."""
        parent = parent or self
        if not entry or entry.get("status") == "USZKODZONY":
            messagebox.showerror("Centrum odzyskiwania", "Wybrany wpis jest uszkodzony i nie może zostać przywrócony.", parent=parent)
            return False
        p = Path(entry["path"])
        if not p.is_file():
            messagebox.showerror("Centrum odzyskiwania", f"Plik już nie istnieje:\n{p}", parent=parent)
            return False
        if not messagebox.askyesno(
            "Przywróć projekt",
            f"Przywrócić wybrany stan jako niezapisany projekt?\n\n{p.name}\n\n"
            "Plik kopii/autosave pozostanie nienaruszony. Zapis projektu będzie wymagał wskazania pliku docelowego.",
            parent=parent,
        ):
            return False
        old_project_path = getattr(self, "current_project_path", None)
        if not self.confirm_replace_current_project("przywróceniem stanu z Centrum odzyskiwania"):
            return False
        try:
            self.make_current_project_state_backup(reason="before_recovery_center_restore")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data = self.resolve_project_asset_paths_after_load(data, p)
            if hasattr(self, "apply_project_data"):
                self.apply_project_data(data)
            elif hasattr(self, "load_project_data"):
                self.load_project_data(data)
            else:
                raise RuntimeError("Brak procedury zastosowania danych projektu.")
            self.set_current_project_path(None)
            prefix = "Autosave" if entry.get("kind") == "autosave" else "Kopia"
            recovered_name = f"Odzyskano {prefix} — {entry.get('title') or p.stem}"
            try: self.current_project_name_var.set(recovered_name)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try: self.set_project_title(recovered_name)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._last_saved_project_hash = "__RECOVERY_CENTER_REQUIRES_SAVE_AS__"
            self._last_saved_project_snapshot = None
            try: self.update_preview()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try: self.schedule_autosave(delay=100)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.remove_project_recovery_file(old_project_path)
            self.write_log(f"OK: Centrum odzyskiwania przywróciło stan: {p.resolve()}")
            messagebox.showinfo(
                "Centrum odzyskiwania",
                "Projekt został przywrócony jako niezapisany stan roboczy.\n\n"
                "Oryginalna kopia nie została zmieniona. Użyj Zapisz jako, aby utworzyć normalny plik projektu.",
                parent=parent,
            )
            return True
        except Exception as exc:
            self.log_exception("restore_recovery_entry", exc)
            messagebox.showerror("Centrum odzyskiwania", f"Nie udało się przywrócić projektu.\n\n{exc}", parent=parent)
            return False

    def _delete_recovery_entry(self, entry):
        p = Path(entry["path"])
        assets = self._recovery_entry_assets_dir(p)
        if p.exists():
            p.unlink()
        if assets.exists() and assets.is_dir():
            shutil.rmtree(assets, ignore_errors=True)

    def show_project_recovery_center(self):
        """Mega centrum autosave i kopii zapasowych projektu."""
        win = tk.Toplevel(self)
        win.title("CaseLab 3D — Centrum odzyskiwania projektu")
        win.geometry("1180x720")
        win.minsize(920, 560)
        try: win.transient(self)
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        toolbar = ttk.Frame(win, padding=(8, 8, 8, 4))
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Typ:").pack(side="left")
        type_var = tk.StringVar(value="Wszystkie")
        type_combo = ttk.Combobox(toolbar, textvariable=type_var, state="readonly", width=14,
                                  values=["Wszystkie", "Autosave", "Kopie"])
        type_combo.pack(side="left", padx=(4, 10))
        ttk.Label(toolbar, text="Status:").pack(side="left")
        status_var = tk.StringVar(value="Wszystkie")
        status_combo = ttk.Combobox(toolbar, textvariable=status_var, state="readonly", width=15,
                                    values=["Wszystkie", "OK", "OSTRZEŻENIE", "USZKODZONY"])
        status_combo.pack(side="left", padx=(4, 10))
        ttk.Label(toolbar, text="Szukaj:").pack(side="left")
        search_var = tk.StringVar(value="")
        search_entry = ttk.Entry(toolbar, textvariable=search_var, width=32)
        search_entry.pack(side="left", padx=(4, 10), fill="x", expand=True)
        count_var = tk.StringVar(value="0 wpisów")
        ttk.Label(toolbar, textvariable=count_var).pack(side="right")

        pane = ttk.Panedwindow(win, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=8, pady=4)
        left = ttk.Frame(pane)
        right = ttk.Frame(pane)
        pane.add(left, weight=3)
        pane.add(right, weight=2)

        cols = ("kind", "status", "date", "title", "reason", "holes", "texts", "size")
        tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        headings = {
            "kind":"Typ", "status":"Status", "date":"Data", "title":"Projekt",
            "reason":"Powód", "holes":"Otwory", "texts":"Napisy", "size":"kB",
        }
        widths = {"kind":75,"status":105,"date":140,"title":220,"reason":130,"holes":60,"texts":60,"size":70}
        for c in cols:
            tree.heading(c, text=headings[c])
            tree.column(c, width=widths[c], anchor="w" if c in {"title","reason"} else "center", stretch=c=="title")
        ysb = ttk.Scrollbar(left, orient="vertical", command=tree.yview)
        xsb = ttk.Scrollbar(left, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")
        left.rowconfigure(0, weight=1); left.columnconfigure(0, weight=1)
        tree.tag_configure("OK", foreground="#146b2d")
        tree.tag_configure("OSTRZEŻENIE", foreground="#9a6500")
        tree.tag_configure("USZKODZONY", foreground="#a00000")

        ttk.Label(right, text="Szczegóły / porównanie", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0,4))
        details = tk.Text(right, wrap="word", state="disabled", font=("Consolas", 9))
        dscroll = ttk.Scrollbar(right, orient="vertical", command=details.yview)
        details.configure(yscrollcommand=dscroll.set)
        details.pack(side="left", fill="both", expand=True)
        dscroll.pack(side="right", fill="y")

        buttons = ttk.Frame(win, padding=(8, 4, 8, 8))
        buttons.pack(fill="x")
        state = {"all": [], "visible": [], "map": {}}

        def selected_entry():
            sel = tree.selection()
            return state["map"].get(sel[0]) if sel else None

        def set_details(text_value):
            details.configure(state="normal")
            details.delete("1.0", "end")
            details.insert("1.0", text_value)
            details.configure(state="disabled")

        def refresh(*_args):
            state["all"] = self.collect_project_recovery_entries()
            q = search_var.get().strip().lower()
            typ = type_var.get()
            stat = status_var.get()
            visible = []
            for e in state["all"]:
                if typ == "Autosave" and e.get("kind") != "autosave": continue
                if typ == "Kopie" and e.get("kind") != "backup": continue
                if stat != "Wszystkie" and e.get("status") != stat: continue
                hay = " ".join([str(e.get("title","")), str(e.get("reason","")), str(e.get("source","")), Path(e["path"]).name]).lower()
                if q and q not in hay: continue
                visible.append(e)
            state["visible"] = visible
            tree.delete(*tree.get_children())
            state["map"].clear()
            for idx, e in enumerate(visible):
                try: dt = datetime.fromtimestamp(e.get("mtime",0)).strftime("%Y-%m-%d %H:%M")
                except Exception: dt = "—"
                iid = f"r{idx}"
                tree.insert("", "end", iid=iid, values=(
                    "Autosave" if e.get("kind")=="autosave" else "Kopia",
                    e.get("status"), dt, e.get("title"), e.get("reason"),
                    e.get("holes"), e.get("texts"), f"{e.get('size',0)/1024:.1f}"
                ), tags=(e.get("status"),))
                state["map"][iid] = e
            count_var.set(f"{len(visible)} / {len(state['all'])} wpisów")
            set_details("Wybierz wpis z listy.")

        def on_select(_event=None):
            set_details(self._format_recovery_entry_details(selected_entry()))

        def compare_selected():
            e = selected_entry()
            if e: set_details(self._compare_recovery_entry_with_current(e))

        def restore_selected():
            e = selected_entry()
            if e and self.restore_recovery_entry(e, win):
                refresh()

        def delete_selected():
            e = selected_entry()
            if not e: return
            if not messagebox.askyesno("Usuń wpis odzyskiwania", f"Trwale usunąć plik i jego zasoby?\n\n{e['path']}", parent=win): return
            try:
                self._delete_recovery_entry(e)
                self.write_log(f"OK: usunięto wpis Centrum odzyskiwania: {e['path']}")
                refresh()
            except Exception as exc:
                messagebox.showerror("Centrum odzyskiwania", f"Nie udało się usunąć wpisu.\n\n{exc}", parent=win)

        def delete_invalid():
            bad = [e for e in state["all"] if e.get("status") == "USZKODZONY"]
            if not bad:
                messagebox.showinfo("Centrum odzyskiwania", "Nie znaleziono uszkodzonych wpisów.", parent=win); return
            if not messagebox.askyesno("Usuń uszkodzone", f"Usunąć {len(bad)} uszkodzonych wpisów i ich zasoby?", parent=win): return
            errors=[]
            for e in bad:
                try: self._delete_recovery_entry(e)
                except Exception as exc: errors.append(f"{e['path']}: {exc}")
            refresh()
            if errors: messagebox.showwarning("Usuń uszkodzone", "Nie wszystkie wpisy udało się usunąć:\n\n"+"\n".join(errors[:10]), parent=win)

        def save_report():
            report = ["CASELAB 3D — RAPORT CENTRUM ODZYSKIWANIA", "", f"Wpisów: {len(state['all'])}", ""]
            for e in state["all"]:
                report.append(self._format_recovery_entry_details(e))
                report.append("\n" + "-"*78 + "\n")
            path = filedialog.asksaveasfilename(parent=win, title="Zapisz raport odzyskiwania", defaultextension=".txt",
                                                filetypes=[("Plik tekstowy", "*.txt"), ("Wszystkie pliki", "*.*")])
            if path:
                self._atomic_write_text_file(Path(path), "\n".join(report))
                messagebox.showinfo("Centrum odzyskiwania", "Raport został zapisany.", parent=win)

        ttk.Button(buttons, text="Odśwież", command=refresh).pack(side="left")
        ttk.Button(buttons, text="Porównaj z bieżącym", command=compare_selected).pack(side="left", padx=(6,0))
        ttk.Button(buttons, text="Przywróć wybrany", command=restore_selected).pack(side="left", padx=(6,0))
        ttk.Button(buttons, text="Usuń wybrany", command=delete_selected).pack(side="left", padx=(6,0))
        ttk.Button(buttons, text="Usuń uszkodzone", command=delete_invalid).pack(side="left", padx=(6,0))
        ttk.Button(buttons, text="Folder kopii", command=self.open_project_backups_folder).pack(side="left", padx=(16,0))
        ttk.Button(buttons, text="Folder autosave", command=lambda: webbrowser.open(self._app_constant("PROJECT_RECOVERY_DIR", Path.cwd() / "recovery").resolve().as_uri())).pack(side="left", padx=(6,0))
        ttk.Button(buttons, text="Zapisz raport", command=save_report).pack(side="left", padx=(16,0))
        ttk.Button(buttons, text="Zamknij", command=win.destroy).pack(side="right")

        tree.bind("<<TreeviewSelect>>", on_select)
        tree.bind("<Double-1>", lambda _e: restore_selected())
        type_combo.bind("<<ComboboxSelected>>", refresh)
        status_combo.bind("<<ComboboxSelected>>", refresh)
        search_var.trace_add("write", lambda *_: refresh())
        refresh()
        try: search_entry.focus_set()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def open_project_backups_folder(self):
        """FIX175: otwiera folder z kopiami zapasowymi projektów."""
        try:
            self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").mkdir(parents=True, exist_ok=True)
            webbrowser.open(self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").resolve().as_uri())
        except Exception as e:
            messagebox.showerror("Kopie projektów", f"Nie udało się otworzyć folderu kopii.\n\n{e}")

    def restore_project_backup(self):
        """Wczytuje kopię jako niezapisany projekt odzyskany.

        FIX278W52:
        - chroni bieżące niezapisane zmiany przed zastąpieniem,
        - nigdy nie ustawia pliku z katalogu backups jako bieżącego celu zapisu,
        - zwykłe Zapisz kieruje do Zapisz jako, więc kopia bezpieczeństwa pozostaje nietknięta.
        """
        try:
            self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups").mkdir(parents=True, exist_ok=True)
            path = filedialog.askopenfilename(
                title="Przywróć kopię projektu",
                initialdir=str(self._app_constant("PROJECT_BACKUPS_DIR", Path.cwd() / "backups")),
                filetypes=[
                    ("Projekt CaseLab JSON", "*.json"),
                    ("Wszystkie pliki", "*.*"),
                ],
            )
            if not path:
                return

            path = Path(path)
            if not path.exists():
                messagebox.showwarning("Przywróć kopię", f"Plik nie istnieje:\n{path}")
                return

            # FIX278W52: przywracanie wcześniej omijało strażnika z FIX278W47
            # i mogło bez pytania zastąpić niezapisany stan znajdujący się w pamięci.
            old_project_path = getattr(self, "current_project_path", None)
            if not self.confirm_replace_current_project("przywróceniem kopii zapasowej"):
                return

            # Dodatkowa kopia aktualnego, zapisanego pliku przed przełączeniem stanu.
            try:
                self.make_project_backup_copy(reason="before_restore")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            data = json.loads(path.read_text(encoding="utf-8"))
            # FIX278W56: zasoby kopii są względne wobec pliku w katalogu backups.
            data = self.resolve_project_asset_paths_after_load(data, path)

            if hasattr(self, "apply_project_data"):
                self.apply_project_data(data)
            elif hasattr(self, "load_project_data"):
                self.load_project_data(data)
            else:
                # Fallback dla struktury projektu używanej w starszych wersjach.
                if isinstance(data, dict):
                    values = data.get("params") or data.get("values") or data
                    if isinstance(values, dict):
                        for key, value in values.items():
                            if key in self.entries:
                                try:
                                    self.entries[key].delete(0, "end")
                                    self.entries[key].insert(0, str(value))
                                except Exception:
                                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                            if key in self.vars:
                                try:
                                    self.vars[key].set(value)
                                except Exception:
                                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                        if isinstance(data.get("holes", None), list):
                            self.project_core.replace_holes(data.get("holes"), modified=False)
                        if isinstance(data.get("text_items", None), list):
                            self.project_core.replace_texts(data.get("text_items"), modified=False)
                    else:
                        raise RuntimeError("Nie rozpoznano struktury projektu JSON.")
                else:
                    raise RuntimeError("Plik JSON nie zawiera obiektu projektu.")

            # FIX278W52: backup jest źródłem odzyskania, a nie plikiem roboczym.
            # Nie wolno dopuścić, aby Ctrl+S nadpisał plik w katalogu backups.
            self.set_current_project_path(None)
            recovered_name = f"Odzyskano — {path.stem}"
            try:
                self.current_project_name_var.set(recovered_name)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.set_project_title(recovered_name)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._last_saved_project_hash = "__RESTORED_BACKUP_REQUIRES_SAVE_AS__"
            self._last_saved_project_snapshot = None

            try:
                self.update_preview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.schedule_autosave(delay=100)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # Autosave poprzedniego projektu można usunąć dopiero po udanym
            # wczytaniu kopii. Odzyskany stan dostaje własny autosave BEZ_NAZWY.
            self.remove_project_recovery_file(old_project_path)
            self.write_log(f"OK: przywrócono kopię jako niezapisany projekt: {path.resolve()}")
            messagebox.showinfo(
                "Przywróć kopię",
                f"Wczytano kopię projektu:\n{path.resolve()}\n\n"
                "Kopia pozostaje chroniona przed nadpisaniem.\n"
                "Polecenie Zapisz otworzy teraz okno Zapisz jako."
            )
        except Exception as e:
            self.log_exception("restore_project_backup", e)
            messagebox.showerror("Przywróć kopię", f"Nie udało się przywrócić kopii projektu.\n\n{e}")

    def add_recent_project(self, path):
        """FIX174: dodaje projekt JSON do listy ostatnio używanych."""
        try:
            if not path:
                return
            p = str(Path(path).resolve())
            items = [str(x) for x in getattr(self, "recent_projects", []) if str(x).strip()]
            items = [x for x in items if x != p]
            items.insert(0, p)

            # Usuwamy wpisy nieistniejące dopiero po pierwszych 12, żeby nie zniknęły przez chwilowe odpięcie dysku.
            cleaned = []
            for item in items:
                if item not in cleaned:
                    cleaned.append(item)
            self.recent_projects = cleaned[:12]
            self.refresh_recent_projects_ui()
            self.save_app_config()
        except Exception as e:
            self.write_log(f"UWAGA: nie udało się dodać ostatniego projektu: {e}")

    def refresh_recent_projects_ui(self):
        """FIX174: odświeża combobox ostatnich projektów."""
        try:
            existing = []
            for p in getattr(self, "recent_projects", []):
                try:
                    path = Path(p)
                    label = path.name if path.exists() else f"{path.name}  [brak pliku]"
                    existing.append(label)
                except Exception:
                    existing.append(str(p))

            if hasattr(self, "recent_project_combo"):
                self.recent_project_combo["values"] = existing
            if existing and not self.recent_project_selected_var.get():
                self.recent_project_selected_var.set(existing[0])
            if not existing:
                self.recent_project_selected_var.set("")
        except Exception as e:
            self.write_log(f"UWAGA: refresh_recent_projects_ui: {e}")

    def get_selected_recent_project_path(self):
        """FIX174: zwraca ścieżkę wybranego projektu z comboboxa."""
        try:
            if not self.recent_projects:
                return None
            label = self.recent_project_selected_var.get()
            values = list(self.recent_project_combo["values"]) if hasattr(self, "recent_project_combo") else []
            try:
                idx = values.index(label)
            except ValueError:
                idx = 0
            if 0 <= idx < len(self.recent_projects):
                return Path(self.recent_projects[idx])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def on_recent_project_selected(self, event=None):
        """FIX174: wybór z listy tylko ustawia element; otwarcie robi osobny przycisk."""
        return

    def open_selected_recent_project(self):
        """FIX174: otwiera projekt wybrany z listy ostatnich."""
        path = self.get_selected_recent_project_path()
        if path is None:
            messagebox.showinfo("Ostatnie", "Brak wybranego projektu.")
            return
        if not path.exists():
            messagebox.showwarning(
                "Ostatnie",
                f"Ten plik już nie istnieje:\n{path}\n\nWpis możesz usunąć przyciskiem Wyczyść."
            )
            return

        try:
            loaded_path = self.load_project_from_path(path)
            if not loaded_path:
                return
            self.add_recent_project(path)
            self.write_log(f"OK: otwarto ostatni projekt: {path.resolve()}")
        except AttributeError:
            # Fallback dla starszej struktury kodu: ręczny odczyt JSON i użycie istniejącej metody apply_project_data, jeśli jest.
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if hasattr(self, "apply_project_data"):
                    self.apply_project_data(data)
                elif hasattr(self, "load_project_data"):
                    self.load_project_data(data)
                else:
                    raise RuntimeError("Brak metody wczytywania danych projektu w tej wersji programu.")
                self.current_project_path = path
                self.current_project_name_var.set(path.name)
                self.add_recent_project(path)
                self.update_preview()
                self.write_log(f"OK: otwarto ostatni projekt fallback: {path.resolve()}")
            except Exception as e:
                messagebox.showerror("Ostatnie", f"Nie udało się otworzyć projektu.\n\n{e}")
                self.write_log(f"BŁĄD otwierania ostatniego projektu: {e}")
        except Exception as e:
            messagebox.showerror("Ostatnie", f"Nie udało się otworzyć projektu.\n\n{e}")
            self.write_log(f"BŁĄD otwierania ostatniego projektu: {e}")

    def reveal_selected_recent_project(self):
        """FIX230: pokazuje wybrany ostatni projekt w folderze."""
        try:
            path = self.get_selected_recent_project_path()
            if not path:
                messagebox.showinfo("Ostatnie", "Brak wybranego ostatniego projektu.")
                return
            p = Path(path)
            if not p.exists():
                messagebox.showwarning("Ostatnie", f"Plik już nie istnieje:\n{p}")
                return
            self.reveal_path_in_explorer(p, "Ostatni projekt")
        except Exception as e:
            try:
                self.log_exception("reveal_selected_recent_project", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                messagebox.showerror("Ostatnie", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def clear_recent_projects(self):
        """FIX174: czyści listę ostatnich projektów."""
        self.recent_projects = []
        self.refresh_recent_projects_ui()
        self.save_app_config()
        self.write_log("OK: wyczyszczono listę ostatnich projektów.")
