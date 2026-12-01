from __future__ import annotations

import copy
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .project_model import ProjectModel
from .text_aliases import sync_text_aliases


class ProjectRepositoryError(RuntimeError):
    """Błąd warstwy zapisu/odczytu projektu."""


class ProjectRepository:
    """W330: jedyne miejsce odpowiedzialne za trwały JSON projektu.

    Repozytorium nie zna Tkintera. Zapewnia walidację struktury, migrację
    wrapperów, zapis atomowy i odczyt bez modyfikowania danych źródłowych.
    """

    FORMAT_VERSION = 1

    def validate_project_dict(self, data: Any) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise ProjectRepositoryError("Projekt musi być obiektem JSON.")
        def check_finite(value, path):
            if isinstance(value, float) and not math.isfinite(value):
                raise ProjectRepositoryError(f"Pole '{path}' zawiera NaN lub nieskończoność.")
            if isinstance(value, dict):
                for key, item in value.items():
                    check_finite(item, f"{path}.{key}")
            elif isinstance(value, (list, tuple)):
                for index, item in enumerate(value):
                    check_finite(item, f"{path}[{index}]")
        check_finite(data, "projekt")
        result = copy.deepcopy(data)
        for key in ("holes", "texts", "text_items"):
            if key in result and not isinstance(result[key], list):
                raise ProjectRepositoryError(f"Pole '{key}' musi być listą.")
            for index, item in enumerate(result.get(key, [])):
                if not isinstance(item, dict):
                    raise ProjectRepositoryError(f"Pole '{key}[{index}]' musi być obiektem JSON.")
        if "texts" in result or "text_items" in result:
            sync_text_aliases(result)
        if "_project_constraints" in result and not isinstance(result["_project_constraints"], list):
            raise ProjectRepositoryError("Pole '_project_constraints' musi być listą.")
        return result

    def migrate_project_dict(self, data: Any) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise ProjectRepositoryError("Plik nie zawiera poprawnego obiektu JSON.")
        current = copy.deepcopy(data)
        if current.get("_type") == "CaseLab3D_project_wrapper":
            wrapped = current.get("params")
            if not isinstance(wrapped, dict):
                raise ProjectRepositoryError("Wrapper projektu nie zawiera sekcji 'params'.")
            current = copy.deepcopy(wrapped)
        # Obsługa przyszłych migracji jest scentralizowana tutaj.
        current.setdefault("_repository_format_version", self.FORMAT_VERSION)
        return self.validate_project_dict(current)

    def serialize_project_dict(self, data: Any) -> str:
        clean = self.validate_project_dict(data)
        clean.setdefault("_repository_format_version", self.FORMAT_VERSION)
        clean["_repository_saved_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            payload = json.dumps(clean, ensure_ascii=False, indent=2, allow_nan=False)
            json.loads(payload)
            return payload
        except (TypeError, ValueError) as exc:
            raise ProjectRepositoryError(f"Projekt zawiera dane niemożliwe do zapisania w JSON: {exc}") from exc

    def save_project_dict(self, data: Any, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = self.serialize_project_dict(data)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            # Kontrola pliku tymczasowego przed publikacją.
            self.migrate_project_dict(json.loads(tmp.read_text(encoding="utf-8")))
            os.replace(tmp, target)
            try:
                if hasattr(os, "O_DIRECTORY"):
                    dir_fd = os.open(str(target.parent), os.O_RDONLY | os.O_DIRECTORY)
                    try:
                        os.fsync(dir_fd)
                    finally:
                        os.close(dir_fd)
            except OSError:
                pass
            return target
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            raise
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

    def load_project_dict(self, path: str | Path) -> dict[str, Any]:
        source = Path(path)
        if not source.exists() or not source.is_file():
            raise FileNotFoundError(f"Plik projektu nie istnieje: {source}")
        try:
            raw = json.loads(source.read_text(encoding="utf-8"))
        except UnicodeDecodeError as exc:
            raise ProjectRepositoryError("Plik projektu nie jest zapisany w UTF-8.") from exc
        except json.JSONDecodeError as exc:
            raise ProjectRepositoryError(f"Uszkodzony JSON projektu: linia {exc.lineno}, kolumna {exc.colno}.") from exc
        return self.migrate_project_dict(raw)

    def save_core_snapshot(self, model: ProjectModel, path: str | Path) -> Path:
        return self.save_project_dict(model.to_json(), path)

    def load_core_snapshot(self, path: str | Path) -> ProjectModel:
        return ProjectModel.from_json(self.load_project_dict(path))
