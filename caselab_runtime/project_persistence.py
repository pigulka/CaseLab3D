"""Kontroler zapisu i odczytu projektów CaseLab 3D.

FIX278W1240: wydziela trwałość projektu, zasoby zarządzane i rollback
z głównej klasy aplikacji bez zmiany publicznego API CaseLabApp.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
import hashlib
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox

from caselab_core.project_repository import ProjectRepository


class ProjectPersistenceController:
    """Obsługuje trwałość projektu, delegując stan do CaseLabApp."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)
        module = sys.modules.get(app.__class__.__module__)
        if module is None:
            raise RuntimeError("Nie można odnaleźć modułu głównego CaseLabApp.")
        object.__setattr__(self, "_app_module", module)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name in {"app", "_app_module"}:
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_constant(self, name, default=None):
        """Pobiera jawną stałą z modułu głównego aplikacji."""
        return getattr(self._app_module, name, default)

    def save_project_variant(self):
        """FIX253I: zapisuje kopię wariantu bez przełączania aktualnego projektu."""
        try:
            variant_dir = self.get_project_variant_dir()
            variant_dir.mkdir(parents=True, exist_ok=True)
            base = self.get_project_variant_base_name()
            out_path = None
            for idx in range(1, 10000):
                candidate = variant_dir / f"{base}_v{idx:03d}.caselab.json"
                if not candidate.exists():
                    out_path = candidate
                    break
            if out_path is None:
                raise RuntimeError("Nie udało się znaleźć wolnej nazwy wariantu v001..v9999.")

            if not self.commit_pending_element_editors("Zapis wariantu", parent=self, interactive=False):
                return None
            params = self.get_clean_project_params()
            params["_variant_saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            params["_variant_source_path"] = str(getattr(self, "current_project_path", "") or "")
            params["_variant_note"] = "Wariant zapisany z przycisku Wariant; nie zmienia aktualnie otwartego pliku projektu."
            params["_app_version"] = self._app_constant("APP_VERSION", "")
            params["_app_version_label"] = self._app_constant("APP_VERSION_LABEL", "")

            # FIX278W53: wariant znajduje się w innym katalogu niż projekt główny.
            # Względna ścieżka obrazu PCB musi więc zostać przygotowana ponownie
            # względem pliku wariantu. Nie zmieniamy przy tym pola ścieżki w GUI,
            # ponieważ zapis wariantu nie przełącza aktualnie otwartego projektu.
            params = self.prepare_project_assets_for_save(params, out_path, update_ui=False)

            # Wariant jest pełnoprawnym plikiem projektu, dlatego korzysta z tej
            # samej atomowej procedury co zwykły zapis. Przerwanie zapisu nie
            # pozostawi uciętego lub pustego JSON-u.
            self._atomic_write_json_file(out_path, params)
            self.write_log(f"FIX278W53: zapisano atomowy wariant projektu wraz z zasobami: {out_path}")
            try:
                messagebox.showinfo(
                    "Zapisano wariant",
                    f"Zapisano wariant projektu:\n{out_path}\n\nAktualnie otwarty projekt nie został przełączony.",
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return out_path
        except Exception as e:
            self.log_exception("save_project_variant", e)
            messagebox.showerror("Błąd zapisu wariantu", str(e))
            return None

    def save_project(self):
        """Zapisuje do aktualnego pliku projektu bez pytania. Gdy brak pliku, robi Zapisz jako."""
        if not self.current_project_path:
            return self.save_project_as()
        return self.write_project_to_path(self.current_project_path, show_message=False)

    def save_project_as(self):
        """Pyta o nazwę i zapisuje projekt jako nowy plik."""
        try:
            projects_dir = self._app_constant("PROJECTS_DIR", Path.cwd() / "projekty")
            projects_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            suggested = "projekt_caselab3d"
            if self.current_project_path:
                suggested = Path(self.current_project_path).name
            elif hasattr(self, "get_base_filename"):
                suggested = self.get_base_filename() or suggested
                if not str(suggested).endswith(".caselab.json"):
                    suggested = f"{suggested}.caselab.json"
        except Exception:
            suggested = "projekt_caselab3d.caselab.json"

        path = filedialog.asksaveasfilename(
            title="Zapisz jako",
            initialdir=self.get_project_dialog_initialdir(),
            initialfile=str(suggested),
            defaultextension=".json",
            filetypes=[
                ("Projekt CaseLab 3D", "*.caselab.json"),
                ("Projekt JSON", "*.json"),
                ("Wszystkie pliki", "*.*"),
            ],
        )
        if not path:
            return

        return self.write_project_to_path(path, show_message=True)

    def get_project_assets_dir_for_path(self, project_path):
        """Zwraca folder zasobów zapisywany obok pliku projektu."""
        p = Path(project_path)
        name = p.name
        suffix = ".caselab.json"
        if name.lower().endswith(suffix):
            base = name[:-len(suffix)]
        else:
            base = p.stem
        base = re.sub(r"[^A-Za-z0-9_.-]+", "_", base).strip("._") or "projekt"
        return p.parent / f"{base}_assets"

    def prepare_project_assets_for_save(self, params, project_path, update_ui=True):
        """Kopiuje obraz PCB obok projektu i zapisuje w JSON ścieżkę względną."""
        try:
            if not bool(params.get("pcb_image_enabled", False)):
                return params
            raw = str(params.get("pcb_image_path", "") or "").strip()
            if not raw:
                return params

            project_path = Path(project_path)
            project_dir = project_path.parent
            src = Path(raw)
            if not src.is_absolute():
                src = (project_dir / src).resolve()
            if not src.exists() or not src.is_file():
                self.write_log(f"UWAGA: obraz PCB nie zostal skopiowany, brak pliku: {raw}")
                return params

            assets_dir = self.get_project_assets_dir_for_path(project_path)
            assets_dir.mkdir(parents=True, exist_ok=True)
            safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", src.stem).strip("._") or "pcb_image"
            # Gdy źródłem jest już zasób zarządzany przez CaseLab, nie dokładamy
            # kolejnego skrótu przy każdym następnym zapisie projektu.
            safe_stem = re.sub(r"_[0-9a-fA-F]{12}$", "", safe_stem) or "pcb_image"
            safe_suffix = src.suffix.lower() if src.suffix else ".png"

            # FIX278W58: zasób nie może być nadpisywany przed zatwierdzeniem JSON.
            # Nazwa zależna od zawartości sprawia, że stary plik projektu nadal
            # wskazuje stary obraz, gdy późniejszy zapis JSON zakończy się błędem.
            digest = hashlib.sha256()
            with open(src, "rb") as source_handle:
                for chunk in iter(lambda: source_handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            content_tag = digest.hexdigest()[:12]
            dst = assets_dir / f"{safe_stem}_{content_tag}{safe_suffix}"

            if src.resolve() != dst.resolve() and not dst.exists():
                tmp_asset = dst.with_name(
                    f".{dst.name}.{os.getpid()}.{int(time.time() * 1000)}.tmp"
                )
                try:
                    shutil.copy2(src, tmp_asset)
                    # Kontrola, czy kopia jest kompletna przed atomową publikacją.
                    if tmp_asset.stat().st_size != src.stat().st_size:
                        raise IOError("Niepełna kopia zasobu PCB.")
                    os.replace(tmp_asset, dst)
                finally:
                    try:
                        if tmp_asset.exists():
                            tmp_asset.unlink()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            rel = os.path.relpath(dst, project_dir)
            params["pcb_image_path"] = rel.replace("\\", "/")
            params["pcb_image_embedded"] = True
            params["pcb_image_assets_dir"] = assets_dir.name
            if update_ui:
                try:
                    if hasattr(self, "pcb_image_path_var"):
                        self.pcb_image_path_var.set(str(dst))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.write_log(f"OK: obraz PCB zapisany razem z projektem: {params['pcb_image_path']}")
        except Exception as e:
            try:
                self.write_log(f"UWAGA: nie udalo sie zapisac obrazu PCB razem z projektem: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return params

    def cleanup_unreferenced_pcb_assets(self, project_path, referenced_path):
        """Usuwa wyłącznie starsze wersje tego samego zasobu PCB po udanym zapisie.

        FIX278W58: pliki z nazwą zawierającą 12-znakowy skrót SHA-256 są wersjami
        zarządzanymi przez CaseLab. Innych plików w katalogu assets nie usuwamy.
        """
        try:
            assets_dir = self.get_project_assets_dir_for_path(project_path)
            if not assets_dir.exists() or not assets_dir.is_dir():
                return 0
            keep = Path(referenced_path).resolve() if referenced_path else None
            removed = 0
            managed_re = re.compile(r"^.+_[0-9a-f]{12}\.[A-Za-z0-9]+$")
            for candidate in assets_dir.iterdir():
                if not candidate.is_file() or not managed_re.match(candidate.name):
                    continue
                try:
                    if keep and candidate.resolve() == keep:
                        continue
                    candidate.unlink()
                    removed += 1
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if removed:
                self.write_log(f"PORZĄDEK: usunięto stare wersje zasobu PCB: {removed}")
            return removed
        except Exception as e:
            try:
                self.write_log(f"UWAGA: nie udało się posprzątać starszych zasobów PCB: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return 0

    def resolve_project_asset_paths_after_load(self, params, project_path):
        """Zamienia ścieżki względne z projektu na pełne ścieżki lokalne."""
        try:
            raw = str(params.get("pcb_image_path", "") or "").strip()
            if raw and not Path(raw).is_absolute():
                candidate = (Path(project_path).parent / raw).resolve()
                if candidate.exists():
                    params["pcb_image_path"] = str(candidate)
                else:
                    self.write_log(f"UWAGA: nie znaleziono obrazu PCB z projektu: {candidate}")
        except Exception as e:
            try:
                self.write_log(f"UWAGA: nie udalo sie odczytac sciezki obrazu PCB: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return params

    def _atomic_write_json_file(self, out_path, data):
        """W330: centralny, atomowy zapis JSON przez ProjectRepository."""
        try:
            controller = getattr(self, "project_controller", None)
            if controller is not None:
                return controller.save_project_dict(data, out_path)
            repository = getattr(getattr(self, "project_core", None), "repository", None)
            if repository is None:
                from caselab_core.project_repository import ProjectRepository
                repository = ProjectRepository()
            return repository.save_project_dict(data, out_path)
        except Exception:
            raise

    def _snapshot_managed_project_assets(self, project_path):
        """Zwraca zbiór zarządzanych zasobów istniejących przed rozpoczęciem zapisu."""
        try:
            assets_dir = self.get_project_assets_dir_for_path(project_path)
            managed_re = re.compile(r"^.+_[0-9a-f]{12}\.[A-Za-z0-9]+$")
            if not assets_dir.exists() or not assets_dir.is_dir():
                return set()
            return {
                candidate.resolve()
                for candidate in assets_dir.iterdir()
                if candidate.is_file() and managed_re.match(candidate.name)
            }
        except Exception:
            return set()

    def _rollback_new_project_assets(self, project_path, assets_before):
        """Usuwa zasoby utworzone podczas nieudanego zapisu projektu.

        FIX278W68: przygotowanie obrazu PCB odbywa się przed zatwierdzeniem JSON.
        Gdy zapis JSON zawiedzie, nowy plik obrazu nie może pozostać jako
        osierocony zasób. Pliki istniejące przed zapisem nigdy nie są usuwane.
        """
        removed = 0
        try:
            assets_dir = self.get_project_assets_dir_for_path(project_path)
            managed_re = re.compile(r"^.+_[0-9a-f]{12}\.[A-Za-z0-9]+$")
            before = {Path(p).resolve() for p in (assets_before or set())}
            if assets_dir.exists() and assets_dir.is_dir():
                for candidate in list(assets_dir.iterdir()):
                    if not candidate.is_file() or not managed_re.match(candidate.name):
                        continue
                    try:
                        resolved = candidate.resolve()
                        if resolved not in before:
                            candidate.unlink()
                            removed += 1
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    if not any(assets_dir.iterdir()):
                        assets_dir.rmdir()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if removed:
                self.write_log(f"ROLLBACK: usunięto nowe zasoby po nieudanym zapisie: {removed}")
        except Exception as e:
            try:
                self.write_log(f"UWAGA: nie udało się wycofać nowych zasobów po błędzie zapisu: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return removed

    def write_project_to_path(self, path, show_message=False):
        """Właściwy, atomowy zapis projektu do wskazanej ścieżki."""
        out_path = Path(path)
        assets_before = set()
        json_committed = False
        try:
            old_project_path = getattr(self, "current_project_path", None)
            if not self.commit_pending_element_editors("Zapis projektu", parent=self, interactive=False):
                return None
            params = self.get_clean_project_params()
            params["_project_edit_locked"] = bool(self.project_edit_locked_var.get()) if hasattr(self, "project_edit_locked_var") else False
            out_path.parent.mkdir(parents=True, exist_ok=True)

            # FIX278W68: zapamiętujemy stan katalogu zasobów przed przygotowaniem
            # nowej wersji obrazu. Pozwala to usunąć wyłącznie pliki utworzone
            # przez bieżącą, nieudaną próbę zapisu.
            assets_before = self._snapshot_managed_project_assets(out_path)
            params = self.prepare_project_assets_for_save(params, out_path)

            # FIX230: przy nadpisywaniu istniejącego projektu najpierw robimy kopię zapasową.
            try:
                if out_path.exists() and out_path.is_file():
                    self.make_project_backup_copy(out_path, reason="before_save")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self._atomic_write_json_file(out_path, params)
            json_committed = True

            # Dopiero po poprawnym zatwierdzeniu JSON można usunąć starsze,
            # nieużywane wersje obrazu PCB z katalogu zasobów projektu.
            try:
                saved_pcb = str(params.get("pcb_image_path", "") or "").strip()
                saved_pcb_abs = (out_path.parent / saved_pcb).resolve() if saved_pcb and not Path(saved_pcb).is_absolute() else Path(saved_pcb).resolve() if saved_pcb else None
                self.cleanup_unreferenced_pcb_assets(out_path, saved_pcb_abs)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.set_current_project_path(out_path)
            self.add_recent_project(out_path)
            self.mark_project_snapshot_saved_for_status()
            self.remove_project_recovery_file(out_path)
            if not old_project_path:
                self.remove_project_recovery_file("__UNTITLED__")
            self.write_log(f"OK: zapisano projekt: {out_path}")
            if show_message:
                messagebox.showinfo("Zapis projektu", f"Zapisano projekt:\n{out_path}")
            return out_path
        except Exception as e:
            if not json_committed:
                self._rollback_new_project_assets(out_path, assets_before)
            self.log_exception("write_project_to_path", e)
            messagebox.showerror("Błąd zapisu projektu", str(e))
            return None

    def open_project(self):
        """Otwiera projekt z pliku JSON."""
        try:
            projects_dir = self._app_constant("PROJECTS_DIR", Path.cwd() / "projekty")
            projects_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        path = filedialog.askopenfilename(
            title="Otwórz",
            initialdir=self.get_project_dialog_initialdir(),
            filetypes=[
                ("Projekt CaseLab 3D", "*.caselab.json"),
                ("Projekt JSON", "*.json"),
                ("Wszystkie pliki", "*.*"),
            ],
        )
        if not path:
            return

        return self.load_project_from_path(path)

    def load_project(self):
        """Zgodność z wcześniejszym przyciskiem: Wczytaj."""
        return self.open_project()

    def _capture_project_load_guard_state(self):
        """Zapisuje stan potrzebny do bezpiecznego wycofania nieudanego otwarcia.

        FIX278W58: samo poprawne parsowanie JSON nie gwarantuje, że wszystkie
        dane dadzą się zastosować. Jeżeli apply_params przerwie się w połowie,
        aplikacja musi odtworzyć poprzedni projekt wraz z metadanymi i historią.
        """
        try:
            snapshot = self.make_project_snapshot()
        except Exception:
            snapshot = None
        return {
            "snapshot": snapshot,
            "current_project_path": getattr(self, "current_project_path", None),
            "current_project_name": self.current_project_name_var.get() if hasattr(self, "current_project_name_var") else "",
            "project_title": self.get_project_title() if hasattr(self, "get_project_title") else "",
            "project_edit_locked": bool(self.project_edit_locked_var.get()) if hasattr(self, "project_edit_locked_var") else False,
            "project_views": dict(getattr(self, "project_preview_camera_bookmarks", {}) or {}),
            "project_last_view": dict(getattr(self, "project_preview_last_view", {}) or {}) if isinstance(getattr(self, "project_preview_last_view", None), dict) else None,
            "release_branch_origin": dict(getattr(self, "project_release_branch_origin", {}) or {}),
            "undo_stack": list(getattr(self, "undo_stack", []) or []),
            "redo_stack": list(getattr(self, "redo_stack", []) or []),
            "param_undo_stack": list(getattr(self, "param_value_undo_stack", []) or []),
            "param_redo_stack": list(getattr(self, "param_value_redo_stack", []) or []),
            "last_saved_hash": getattr(self, "_last_saved_project_hash", None),
            "last_saved_snapshot": getattr(self, "_last_saved_project_snapshot", None),
            "wizard2_bridge_manifest": copy.deepcopy(getattr(self, "_wizard2_bridge_manifest", None)),
            "wizard2_edit_state": copy.deepcopy(getattr(self, "_wizard2_edit_state", None)),
            "wizard2_persistent_report": copy.deepcopy(getattr(self, "_wizard2_last_persistent_bridge_report", None)),
        }

    def _restore_project_load_guard_state(self, state):
        """Przywraca projekt po błędzie podczas stosowania danych z pliku."""
        if not isinstance(state, dict):
            return False
        restored = False
        try:
            snapshot = state.get("snapshot")
            if snapshot:
                restored = bool(self.restore_project_snapshot(snapshot))
            self.project_preview_camera_bookmarks = dict(state.get("project_views") or {})
            last_view = state.get("project_last_view")
            self.project_preview_last_view = dict(last_view) if isinstance(last_view, dict) else None
            self.project_release_branch_origin = dict(state.get("release_branch_origin") or {})
            self.set_current_project_path(state.get("current_project_path"))
            if hasattr(self, "current_project_name_var"):
                self.current_project_name_var.set(state.get("current_project_name", ""))
            if hasattr(self, "set_project_title"):
                self.set_project_title(state.get("project_title", ""))
            try:
                self.refresh_project_edit_lock_state(bool(state.get("project_edit_locked")))
            except Exception:
                # Fallback zachowuje dotychczasowe API, ale nie kasuje mapy
                # stanów przed próbą przywrócenia poprzedniego UI.
                try:
                    if hasattr(self, "project_edit_locked_var"):
                        self.project_edit_locked_var.set(1 if state.get("project_edit_locked") else 0)
                    self.apply_project_edit_lock()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.undo_stack = list(state.get("undo_stack") or [])
            self.redo_stack = list(state.get("redo_stack") or [])
            if hasattr(self, "param_value_undo_stack"):
                self.param_value_undo_stack = list(state.get("param_undo_stack") or [])
            if hasattr(self, "param_value_redo_stack"):
                self.param_value_redo_stack = list(state.get("param_redo_stack") or [])
            self._last_saved_project_hash = state.get("last_saved_hash")
            self._last_saved_project_snapshot = state.get("last_saved_snapshot")
            self._wizard2_bridge_manifest = copy.deepcopy(state.get("wizard2_bridge_manifest"))
            self._wizard2_edit_state = copy.deepcopy(state.get("wizard2_edit_state"))
            self._wizard2_last_persistent_bridge_report = copy.deepcopy(state.get("wizard2_persistent_report"))
            try:
                self.update_undo_status_bar()
                self.refresh_project_preview_camera_bookmark_menu()
                self.draw_preview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return restored
        except Exception as rollback_error:
            try:
                self.log_exception("restore_project_load_guard_state", rollback_error)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False

    def load_project_from_path(self, path):
        """Wczytuje projekt transakcyjnie, bez uszkodzenia bieżącego stanu.

        FIX278W58:
        - plik jest sprawdzany i parsowany przed pytaniem o odrzucenie zmian,
        - pełny stan bieżącego projektu jest zapamiętywany przed apply_params,
        - błąd podczas stosowania danych automatycznie przywraca poprzedni projekt.
        """
        target_path = Path(path)
        discard_target_recovery_after_load = False
        recovery_path = None
        load_path = target_path
        guard_state = None
        old_project_path = getattr(self, "current_project_path", None)
        try:
            if not target_path.exists() or not target_path.is_file():
                raise FileNotFoundError(f"Plik projektu nie istnieje:\n{target_path}")

            recovery_path = self.get_project_recovery_path(target_path)
            if recovery_path and recovery_path.exists():
                try:
                    source_mtime = target_path.stat().st_mtime
                    recovery_mtime = recovery_path.stat().st_mtime
                except Exception:
                    source_mtime = 0
                    recovery_mtime = 1
                if recovery_mtime > source_mtime:
                    use_recovery = messagebox.askyesnocancel(
                        "Znaleziono nowszy autosave",
                        "Program znalazł nowszy plik odzyskiwania dla tego projektu.\n\n"
                        "Tak — otwórz odzyskany stan roboczy\n"
                        "Nie — otwórz ostatni ręcznie zapisany projekt\n"
                        "Anuluj — nie otwieraj projektu",
                        parent=self,
                    )
                    if use_recovery is None:
                        return None
                    if use_recovery:
                        load_path = recovery_path
                    else:
                        discard_target_recovery_after_load = True

            # Najpierw pełne sprawdzenie źródła. Uszkodzony JSON nie może wywołać
            # pytania o odrzucenie bieżącej pracy ani częściowo zmienić interfejsu.
            controller = getattr(self, "project_controller", None)
            if controller is not None:
                params = controller.load_project_dict(load_path)
            else:
                repository = getattr(getattr(self, "project_core", None), "repository", None)
                if repository is None:
                    from caselab_core.project_repository import ProjectRepository
                    repository = ProjectRepository()
                params = repository.load_project_dict(load_path)
            params = self.resolve_project_asset_paths_after_load(params, load_path)

            if not self.confirm_replace_current_project("otwarciem innego projektu"):
                return None

            guard_state = self._capture_project_load_guard_state()
            loaded_edit_lock = bool(params.get("_project_edit_locked", False))
            raw_project_views = params.get("_preview_project_camera_bookmarks", {})
            raw_last_view = params.get("_preview_last_view", None)
            raw_constraints = params.get("_project_constraints", [])
            self.project_core.replace_constraints(
                copy.deepcopy(raw_constraints) if isinstance(raw_constraints, list) else [], modified=False
            )
            raw_assembly_acceptances = params.get("_assembly_warning_acceptances", {})
            raw_release_branch_origin = params.get("_release_branch_origin", {})

            try:
                self.project_preview_camera_bookmarks = dict(raw_project_views) if isinstance(raw_project_views, dict) else {}
                self.project_preview_last_view = dict(raw_last_view) if isinstance(raw_last_view, dict) else None
                self.project_assembly_warning_acceptances = dict(raw_assembly_acceptances) if isinstance(raw_assembly_acceptances, dict) else {}
                self.project_release_branch_origin = dict(raw_release_branch_origin) if isinstance(raw_release_branch_origin, dict) else {}
                self.apply_params(params)
                # R9.9.1: najpierw odtwórz stany poprzedniej blokady, dopiero
                # potem zastosuj flagę wczytanego projektu. Nie wolno kasować
                # _project_lock_widget_states przed tym przejściem.
                self.refresh_project_edit_lock_state(loaded_edit_lock)
                self.update_idletasks()

                # W1746B3Z1A30: kontrola trwałej migawki po pełnym apply_params.
                # Nie blokuje otwarcia projektu — raportuje zmiany względem stanu
                # utworzonego przez Kreator 2.0.
                _manifest = getattr(self, "_wizard2_bridge_manifest", None)
                _wizard2_reload_report = None
                if isinstance(_manifest, dict):
                    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
                    audit_bridge_manifest = _runtime_ui_symbol("caselab_ui.wizards.wizard2_bridge_manifest", "audit_bridge_manifest")
                    display_param_keys = _runtime_ui_symbol("caselab_ui.wizards.wizard2_bridge_manifest", "display_param_keys")
                    _display_params = {}
                    for _key in display_param_keys(_manifest):
                        try:
                            _display_params[_key] = self.entries[_key].get()
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    try:
                        _display_enabled = bool(self.lid_display_enabled_var.get())
                    except Exception:
                        _display_enabled = False
                    _wizard2_reload_report = audit_bridge_manifest(
                        _manifest, self.holes,
                        display_actual_params=_display_params,
                        display_enabled=_display_enabled,
                    )
                    self._wizard2_last_persistent_bridge_report = _wizard2_reload_report.to_dict()
                    self.write_log(_wizard2_reload_report.summary())
                    for _issue in _wizard2_reload_report.issues:
                        self.write_log(f"Kreator 2.0 trwały most [{_issue.code}]: {_issue.message}")
                else:
                    self._wizard2_last_persistent_bridge_report = None
            except Exception:
                self._restore_project_load_guard_state(guard_state)
                raise

            self.undo_stack.clear()
            self.redo_stack.clear()
            try:
                self.param_value_undo_stack.clear()
                self.param_value_redo_stack.clear()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.set_current_project_path(target_path)
            self.add_recent_project(target_path)
            if recovery_path and load_path == recovery_path:
                self._last_saved_project_hash = "__RECOVERY_REQUIRES_MANUAL_SAVE__"
                self.write_log(f"ODZYSKIWANIE: otwarto nowszy autosave: {recovery_path}")
            else:
                self.mark_project_snapshot_saved_for_status()

            try:
                self.refresh_holes_tree()
                if hasattr(self, "texts_tree"):
                    self.refresh_texts_tree()
                if self.project_preview_last_view:
                    view = self.project_preview_last_view
                    self.main_preview_zoom_factor = max(0.25, min(4.0, float(view.get("zoom", 1.0))))
                    self.main_preview_pan_x = float(view.get("pan_x", 0.0))
                    self.main_preview_pan_y = float(view.get("pan_y", 0.0))
                    self.main_preview_pan_start = None
                    self.update_main_preview_zoom_label()
                self.refresh_project_preview_camera_bookmark_menu()
                self.draw_preview()
                # Z104: przełączenie pliku projektu zawsze publikuje nową rewizję
                # Mini3D. Zwykły sync mógł zostać pominięty, gdy dwa projekty
                # miały identyczny payload, pozostawiając manifest/cache poprzedniej
                # tożsamości. force=True nie uruchamia exact OpenSCAD; jedynie
                # zapisuje aktualny szybki WebGL i odpina stary exact overlay.
                try:
                    if hasattr(self, "schedule_desktop_web_sync"):
                        self.schedule_desktop_web_sync(80, force=True)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.after(50, self.apply_project_edit_lock)
                self.after(250, self.apply_project_edit_lock)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if old_project_path and Path(old_project_path).resolve() != target_path.resolve():
                self.remove_project_recovery_file(old_project_path)
            elif not old_project_path:
                self.remove_project_recovery_file("__UNTITLED__")
            if discard_target_recovery_after_load and (not recovery_path or load_path != recovery_path):
                self.remove_project_recovery_file(target_path)
            self.write_log(f"OK: otwarto projekt transakcyjnie: {target_path}")
            try:
                if _wizard2_reload_report is not None:
                    self.set_status_message(_wizard2_reload_report.summary())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return target_path
        except Exception as e:
            # Jeśli błąd nastąpił po rozpoczęciu apply_params, rollback został już
            # wykonany w bloku wewnętrznym. Stan bieżącego projektu pozostaje bez zmian.
            self.log_exception("load_project_from_path", e)
            messagebox.showerror("Błąd otwierania projektu", str(e))
            self.write_log(f"BŁĄD otwierania projektu — poprzedni stan zachowany: {e}")
            return None

    def clamp_panel_positions_in_params(self, params):
        """FIX190A: pilnuje, żeby panel front/back mieścił się na wysokości ściany."""
        try:
            case_h = float(params.get("case_h", 30) or 30)
            clearance = float(params.get("panel_clearance", 0.25) or 0.25)
            margin = max(clearance, 0.0)

            for side in ["front", "back"]:
                enabled_key = f"{side}_panel_enabled"
                if enabled_key in params and not bool(params.get(enabled_key, False)):
                    continue

                h_key = f"{side}_panel_h"
                z_key = f"{side}_panel_z"
                if h_key not in params or z_key not in params:
                    continue

                panel_h = max(float(params.get(h_key, 0) or 0), 0.0)
                if panel_h <= 0:
                    continue

                min_z = panel_h / 2 + margin
                max_z = max(case_h - panel_h / 2 - margin, min_z)
                z = float(params.get(z_key, min_z) or min_z)
                params[z_key] = max(min_z, min(z, max_z))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return params
