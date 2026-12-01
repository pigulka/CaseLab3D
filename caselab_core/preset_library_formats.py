"""Portable preset-library format helpers for CaseLab 3D.

W1745E keeps the file format independent from Tkinter so import/export can be
validated and regression-tested without opening the desktop UI.
"""
from __future__ import annotations

from caselab_core.io_port import application_io as io_fs
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

PRESET_FILE_FORMAT = "CaseLab3D.Preset"
PRESET_LIBRARY_FORMAT = "CaseLab3D.PresetLibrary"
PRESET_OVERRIDE_FORMAT = "CaseLab3D.PresetOverrides"
PRESET_FORMAT_VERSION = 1

# Runtime-only fields that must never leak into portable libraries.
_RUNTIME_KEYS = {
    "_plugin_path", "_plugin_id", "_legacy_user_preset", "_library_override",
    "_editor_dirty", "_editor_source_key",
}


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def clean_definition(definition: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return a JSON-safe deep copy without CaseLab runtime bookkeeping."""
    src = deepcopy(dict(definition or {}))
    for key in list(src):
        if key in _RUNTIME_KEYS:
            src.pop(key, None)
    children = src.get("children")
    if isinstance(children, list):
        clean_children = []
        for child in children:
            if not isinstance(child, Mapping):
                continue
            item = deepcopy(dict(child))
            for key in list(item):
                if key in _RUNTIME_KEYS:
                    item.pop(key, None)
            clean_children.append(item)
        src["children"] = clean_children
    return src


def canonical_definition(definition: Mapping[str, Any] | None) -> str:
    return json.dumps(clean_definition(definition), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def definitions_equal(left: Mapping[str, Any] | None, right: Mapping[str, Any] | None) -> bool:
    return canonical_definition(left) == canonical_definition(right)


def validate_definition(
    key: str,
    definition: Mapping[str, Any] | None,
    *,
    allowed_shapes: Iterable[str] | None = None,
) -> list[str]:
    """Validate a simple or compound preset definition.

    Unknown metadata is intentionally preserved; only geometry required by the
    current CaseLab schema is checked here.
    """
    errors: list[str] = []
    name = str(key or "").strip() or "<bez nazwy>"
    if not isinstance(definition, Mapping):
        return [f"{name}: definicja nie jest obiektem JSON"]
    allowed = set(str(x) for x in (allowed_shapes or ()))
    ptype = str(definition.get("type", "rect") or "rect")
    if ptype == "compound":
        children = definition.get("children")
        if not isinstance(children, list) or not children:
            errors.append(f"{name}: preset złożony nie ma elementów")
            return errors
        for index, child in enumerate(children):
            prefix = f"{name} / element {index + 1}"
            if not isinstance(child, Mapping):
                errors.append(f"{prefix}: nie jest obiektem")
                continue
            shape = str(child.get("type", "rect") or "rect")
            if allowed and shape not in allowed:
                errors.append(f"{prefix}: nieobsługiwany typ {shape!r}")
            for dim in ("w", "h"):
                try:
                    if float(child.get(dim, 0) or 0) <= 0:
                        errors.append(f"{prefix}: {dim} musi być > 0")
                except Exception:
                    errors.append(f"{prefix}: {dim} nie jest liczbą")
            try:
                if float(child.get("radius", 0) or 0) < 0:
                    errors.append(f"{prefix}: radius nie może być ujemny")
            except Exception:
                errors.append(f"{prefix}: radius nie jest liczbą")
    else:
        if allowed and ptype not in allowed:
            errors.append(f"{name}: nieobsługiwany typ {ptype!r}")
        for dim in ("w", "h"):
            try:
                if float(definition.get(dim, 0) or 0) <= 0:
                    errors.append(f"{name}: {dim} musi być > 0")
            except Exception:
                errors.append(f"{name}: {dim} nie jest liczbą")
        try:
            if float(definition.get("radius", 0) or 0) < 0:
                errors.append(f"{name}: radius nie może być ujemny")
        except Exception:
            errors.append(f"{name}: radius nie jest liczbą")
    return errors


def make_preset_document(key: str, definition: Mapping[str, Any], *, source: str = "effective") -> dict[str, Any]:
    return {
        "format": PRESET_FILE_FORMAT,
        "version": PRESET_FORMAT_VERSION,
        "exported_at": utc_timestamp(),
        "preset": {
            "key": str(key),
            "source": str(source),
            "definition": clean_definition(definition),
        },
    }


def make_library_document(
    entries: Iterable[Mapping[str, Any]],
    *,
    library_name: str = "CaseLab 3D preset library",
    scope: str = "full",
) -> dict[str, Any]:
    normalized = []
    for entry in entries:
        key = str(entry.get("key", "") or "").strip()
        definition = entry.get("definition")
        if not key or not isinstance(definition, Mapping):
            continue
        normalized.append({
            "key": key,
            "source": str(entry.get("source", "effective") or "effective"),
            "definition": clean_definition(definition),
        })
    return {
        "format": PRESET_LIBRARY_FORMAT,
        "version": PRESET_FORMAT_VERSION,
        "exported_at": utc_timestamp(),
        "library_name": str(library_name or "CaseLab 3D preset library"),
        "scope": str(scope or "full"),
        "presets": normalized,
    }


def parse_import_document(data: Any) -> list[dict[str, Any]]:
    """Normalize .clpreset/.clpresetlib and old plain JSON libraries.

    Returned records contain ``key``, ``source`` and ``definition``.
    """
    if not isinstance(data, Mapping):
        raise ValueError("Plik biblioteki musi zawierać obiekt JSON.")
    fmt = str(data.get("format", "") or "")
    if fmt == PRESET_FILE_FORMAT:
        version = int(data.get("version", 0) or 0)
        if version > PRESET_FORMAT_VERSION:
            raise ValueError(f"Plik presetu używa nowszej wersji formatu: {version}.")
        preset = data.get("preset")
        if not isinstance(preset, Mapping):
            raise ValueError("Brak sekcji preset w pliku .clpreset.")
        key = str(preset.get("key", "") or "").strip()
        definition = preset.get("definition")
        if not key or not isinstance(definition, Mapping):
            raise ValueError("Niepoprawny preset w pliku .clpreset.")
        return [{"key": key, "source": str(preset.get("source", "import") or "import"), "definition": clean_definition(definition)}]
    if fmt == PRESET_LIBRARY_FORMAT:
        version = int(data.get("version", 0) or 0)
        if version > PRESET_FORMAT_VERSION:
            raise ValueError(f"Biblioteka używa nowszej wersji formatu: {version}.")
        presets = data.get("presets")
        if not isinstance(presets, list):
            raise ValueError("Brak listy presets w pliku .clpresetlib.")
        result = []
        for record in presets:
            if not isinstance(record, Mapping):
                continue
            key = str(record.get("key", "") or "").strip()
            definition = record.get("definition")
            if key and isinstance(definition, Mapping):
                result.append({"key": key, "source": str(record.get("source", "import") or "import"), "definition": clean_definition(definition)})
        return result

    # Legacy CaseLab export: {"Preset name": {definition}, ...}.  Historical
    # exports omitted the USER prefix, therefore add it only when the key does
    # not already carry an explicit namespace.
    result = []
    for key, definition in data.items():
        if not isinstance(definition, Mapping):
            continue
        text_key = str(key or "").strip()
        if not text_key:
            continue
        if not text_key.startswith("USER: "):
            text_key = f"USER: {text_key}"
        result.append({"key": text_key, "source": "legacy-json", "definition": clean_definition(definition)})
    if not result:
        raise ValueError("Plik nie zawiera żadnych rozpoznanych presetów.")
    return result


def load_json_file(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json_file(path: str | Path, data: Any) -> None:
    io_fs.save_text(Path(path), json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')


def load_override_store(path: str | Path) -> dict[str, dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return {}
    data = load_json_file(p)
    if not isinstance(data, Mapping):
        raise ValueError("Niepoprawny plik nadpisań presetów.")
    if str(data.get("format", "") or "") == PRESET_OVERRIDE_FORMAT:
        if int(data.get("version", 0) or 0) > PRESET_FORMAT_VERSION:
            raise ValueError("Plik nadpisań został utworzony przez nowszą wersję CaseLab.")
        raw = data.get("overrides", {})
    else:
        # Short-lived development format compatibility.
        raw = data.get("overrides", data)
    if not isinstance(raw, Mapping):
        raise ValueError("Sekcja overrides nie jest obiektem JSON.")
    return {str(k): clean_definition(v) for k, v in raw.items() if isinstance(v, Mapping)}


def save_override_store(path: str | Path, overrides: Mapping[str, Mapping[str, Any]]) -> None:
    p = Path(path)
    io_fs.ensure_directory(p.parent, parents=True, exist_ok=True)
    payload = {
        "format": PRESET_OVERRIDE_FORMAT,
        "version": PRESET_FORMAT_VERSION,
        "saved_at": utc_timestamp(),
        "overrides": {str(k): clean_definition(v) for k, v in overrides.items()},
    }
    write_json_file(p, payload)
