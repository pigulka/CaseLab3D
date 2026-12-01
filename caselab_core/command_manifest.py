from __future__ import annotations

"""R7.1 — kanoniczny kontrakt komend mutacyjnych Desktop ↔ Web.

Ten moduł NIE wykonuje jeszcze mutacji projektu. Definiuje stabilny protokół:
- nazwę komendy,
- payload JSON Schema,
- zakres mutacji i zdarzenie domenowe,
- walidację envelope/payloadu,
- canonical project snapshot i fingerprint,
- standardowy kształt odpowiedzi po wykonaniu komendy.

R7.2 podłączy do manifestu realne headless handlery. Dzięki temu Desktop i Web
mogą już teraz uzgodnić identyczny język komend bez dublowania semantyki.
"""

import copy
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Mapping

from .text_aliases import merge_text_aliases


COMMAND_MANIFEST_VERSION = "1.0"
COMMAND_RESULT_VERSION = "1.0"

_JSON_TYPES = {"object", "array", "string", "integer", "number", "boolean", "null"}


def _object_schema(
    properties: Mapping[str, Any],
    *,
    required: tuple[str, ...] = (),
    additional: bool = False,
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": copy.deepcopy(dict(properties)),
        "required": list(required),
        "additionalProperties": bool(additional),
    }


def _selector_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "id": {"type": "string", "minLength": 1},
            "index": {"type": "integer", "minimum": 0},
        },
        "additionalProperties": False,
        "anyOf": [
            {"required": ["id"]},
            {"required": ["index"]},
        ],
    }


def _vector_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "x": {"type": "number"},
            "y": {"type": "number"},
            "z": {"type": "number"},
            "dx": {"type": "number"},
            "dy": {"type": "number"},
            "dz": {"type": "number"},
        },
        "additionalProperties": False,
        "minProperties": 1,
    }


_SELECTOR = _selector_schema()
_VECTOR = _vector_schema()
_FREE_OBJECT = {"type": "object", "additionalProperties": True}


@dataclass(frozen=True, slots=True)
class CommandSpec:
    """Jedna pozycja kanonicznego manifestu komend R7."""

    name: str
    category: str
    summary: str
    payload_schema: Mapping[str, Any]
    mutation_scope: tuple[str, ...]
    event_topic: str
    desktop_binding: str = ""
    web_binding: str = "future:shared-command-api"
    result_schema: Mapping[str, Any] = field(default_factory=lambda: {
        "type": "object",
        "required": ["contract_version", "command", "changed", "snapshot", "fingerprint"],
        "properties": {
            "contract_version": {"type": "string"},
            "command": {"type": "string"},
            "changed": {"type": "boolean"},
            "snapshot": {"type": "object"},
            "fingerprint": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        },
        "additionalProperties": False,
    })

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "summary": self.summary,
            "payload_schema": copy.deepcopy(dict(self.payload_schema)),
            "mutation_scope": list(self.mutation_scope),
            "event_topic": self.event_topic,
            "desktop_binding": self.desktop_binding,
            "web_binding": self.web_binding,
            "result_schema": copy.deepcopy(dict(self.result_schema)),
        }


@dataclass(frozen=True, slots=True)
class CommandEnvelope:
    command: str
    payload: Mapping[str, Any]
    source: str = "unknown"

    def normalized_payload(self) -> dict[str, Any]:
        return validate_command_payload(self.command, self.payload)

    def to_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "payload": self.normalized_payload(),
            "source": str(self.source or "unknown"),
        }


def _spec(
    name: str,
    category: str,
    summary: str,
    payload_schema: Mapping[str, Any],
    mutation_scope: tuple[str, ...],
    event_topic: str,
    desktop_binding: str,
) -> CommandSpec:
    return CommandSpec(
        name=name,
        category=category,
        summary=summary,
        payload_schema=copy.deepcopy(dict(payload_schema)),
        mutation_scope=mutation_scope,
        event_topic=event_topic,
        desktop_binding=desktop_binding,
    )


COMMAND_MANIFEST: dict[str, CommandSpec] = {
    "project.patch_params": _spec(
        "project.patch_params", "project", "Atomowa aktualizacja pól parametrów projektu.",
        _object_schema({"changes": _FREE_OBJECT}, required=("changes",)),
        ("params",), "project.model.changed", "ProjectState.replace_params / read_params adapters",
    ),

    "hole.add": _spec(
        "hole.add", "holes", "Dodanie pojedynczego otworu/elementu powierzchniowego.",
        _object_schema({"item": _FREE_OBJECT}, required=("item",)),
        ("holes",), "project.model.changed", "ProjectController holes.add / model.add",
    ),
    "hole.update": _spec(
        "hole.update", "holes", "Aktualizacja pól istniejącego otworu.",
        _object_schema({"selector": _SELECTOR, "changes": _FREE_OBJECT}, required=("selector", "changes")),
        ("holes",), "project.model.changed", "ProjectCommandService.patch/update",
    ),
    "hole.delete": _spec(
        "hole.delete", "holes", "Usunięcie otworu.",
        _object_schema({"selector": _SELECTOR}, required=("selector",)),
        ("holes",), "project.model.changed", "ProjectCommandService.remove",
    ),
    "hole.duplicate": _spec(
        "hole.duplicate", "holes", "Duplikacja otworu z opcjonalnym przesunięciem.",
        _object_schema({"selector": _SELECTOR, "offset": _VECTOR}, required=("selector",)),
        ("holes",), "project.model.changed", "surface_elements.hole_presets duplicate",
    ),
    "hole.move": _spec(
        "hole.move", "holes", "Przesunięcie otworu absolutne lub względne.",
        _object_schema({"selector": _SELECTOR, "coordinates": _VECTOR}, required=("selector", "coordinates")),
        ("holes",), "project.model.changed", "ProjectCommandService.move",
    ),
    "hole.mirror": _spec(
        "hole.mirror", "holes", "Odbicie otworu względem osi z opcjonalnym utworzeniem kopii.",
        _object_schema({"selector": _SELECTOR, "axis": {"type": "string", "enum": ["x", "y", "z"]}, "make_copy": {"type": "boolean"}}, required=("selector", "axis")),
        ("holes",), "project.model.changed", "surface_elements.hole_presets mirror",
    ),
    "hole.series": _spec(
        "hole.series", "holes", "Utworzenie deterministycznej serii na bazie wskazanego otworu.",
        _object_schema({"selector": _SELECTOR, "count": {"type": "integer", "minimum": 2}, "step": _VECTOR}, required=("selector", "count", "step")),
        ("holes",), "project.model.changed", "web createHoleSeries / desktop series tools",
    ),
    "hole.reorder": _spec(
        "hole.reorder", "holes", "Zmiana kolejności otworu w kolekcji.",
        _object_schema({"selector": _SELECTOR, "target_index": {"type": "integer", "minimum": 0}}, required=("selector", "target_index")),
        ("holes",), "project.model.changed", "ProjectCommandService.reorder",
    ),

    "placement.apply": _spec(
        "placement.apply", "placement", "Transakcyjne zastosowanie intencji Smart Placement wyliczonej przez Core.",
        _object_schema({
            "collection": {"type": "string", "enum": ["holes", "texts", "displays"]},
            "selector": _SELECTOR,
            "intent": {"type": "string", "enum": [
                "center", "edge_left", "edge_right", "edge_top", "edge_bottom",
                "corner_top_left", "corner_top_right", "corner_bottom_left", "corner_bottom_right"
            ]},
            "margin": {"type": "number", "minimum": 0},
            "allow_collision": {"type": "boolean"},
            "resolved_changes": _FREE_OBJECT,
            "placement_meta": _FREE_OBJECT,
        }, required=("collection", "selector", "intent")),
        ("holes", "texts", "displays"), "project.model.changed", "ProjectController Smart Placement",
    ),

    "text.add": _spec(
        "text.add", "texts", "Dodanie napisu.",
        _object_schema({"item": _FREE_OBJECT}, required=("item",)),
        ("texts",), "project.model.changed", "ProjectCommandService.add_many(texts)",
    ),
    "text.update": _spec(
        "text.update", "texts", "Aktualizacja napisu.",
        _object_schema({"selector": _SELECTOR, "changes": _FREE_OBJECT}, required=("selector", "changes")),
        ("texts",), "project.model.changed", "surface_elements.text_editor update",
    ),
    "text.delete": _spec(
        "text.delete", "texts", "Usunięcie napisu.",
        _object_schema({"selector": _SELECTOR}, required=("selector",)),
        ("texts",), "project.model.changed", "ProjectCommandService.remove(texts)",
    ),
    "text.duplicate": _spec(
        "text.duplicate", "texts", "Duplikacja napisu.",
        _object_schema({"selector": _SELECTOR, "offset": _VECTOR}, required=("selector",)),
        ("texts",), "project.model.changed", "surface_elements.text_editor duplicate",
    ),
    "text.move": _spec(
        "text.move", "texts", "Przesunięcie napisu.",
        _object_schema({"selector": _SELECTOR, "coordinates": _VECTOR}, required=("selector", "coordinates")),
        ("texts",), "project.model.changed", "ProjectCommandService.move(texts)",
    ),
    "text.mirror": _spec(
        "text.mirror", "texts", "Odbicie napisu względem osi.",
        _object_schema({"selector": _SELECTOR, "axis": {"type": "string", "enum": ["x", "y", "z"]}, "make_copy": {"type": "boolean"}}, required=("selector", "axis")),
        ("texts",), "project.model.changed", "surface_elements.text_editor mirror",
    ),
    "text.reorder": _spec(
        "text.reorder", "texts", "Zmiana kolejności napisu.",
        _object_schema({"selector": _SELECTOR, "target_index": {"type": "integer", "minimum": 0}}, required=("selector", "target_index")),
        ("texts",), "project.model.changed", "ProjectCommandService.reorder(texts)",
    ),

    "display.add": _spec(
        "display.add", "displays", "Dodanie modułu wyświetlacza (stałego lub parametrycznego).",
        _object_schema({"item": _FREE_OBJECT}, required=("item",)),
        ("displays", "params"), "project.model.changed", "display controllers / preview modules",
    ),
    "display.update": _spec(
        "display.update", "displays", "Aktualizacja modułu wyświetlacza.",
        _object_schema({"selector": _SELECTOR, "changes": _FREE_OBJECT}, required=("selector", "changes")),
        ("displays", "params"), "project.model.changed", "display controllers",
    ),
    "display.delete": _spec(
        "display.delete", "displays", "Usunięcie modułu wyświetlacza.",
        _object_schema({"selector": _SELECTOR}, required=("selector",)),
        ("displays", "params"), "project.model.changed", "display controllers",
    ),
    "display.duplicate": _spec(
        "display.duplicate", "displays", "Duplikacja modułu wyświetlacza.",
        _object_schema({"selector": _SELECTOR, "offset": _VECTOR}, required=("selector",)),
        ("displays", "params"), "project.model.changed", "display controllers",
    ),
    "display.move": _spec(
        "display.move", "displays", "Przesunięcie modułu wyświetlacza.",
        _object_schema({"selector": _SELECTOR, "coordinates": _VECTOR}, required=("selector", "coordinates")),
        ("displays", "params"), "project.model.changed", "display controllers / preview drag",
    ),
    "display.lock": _spec(
        "display.lock", "displays", "Zmiana blokady modułu wyświetlacza.",
        _object_schema({"selector": _SELECTOR, "locked": {"type": "boolean"}}, required=("selector", "locked")),
        ("displays", "params"), "project.model.changed", "display lock controller",
    ),
    "display.reorder": _spec(
        "display.reorder", "displays", "Zmiana kolejności modułu wyświetlacza.",
        _object_schema({"selector": _SELECTOR, "target_index": {"type": "integer", "minimum": 0}}, required=("selector", "target_index")),
        ("displays",), "project.model.changed", "display controllers",
    ),

    "constraint.add": _spec(
        "constraint.add", "constraints", "Dodanie constraintu projektu.",
        _object_schema({"item": _FREE_OBJECT}, required=("item",)),
        ("constraints",), "project.model.changed", "ProjectCommandService.add_many(constraints)",
    ),
    "constraint.update": _spec(
        "constraint.update", "constraints", "Aktualizacja constraintu projektu.",
        _object_schema({"selector": _SELECTOR, "changes": _FREE_OBJECT}, required=("selector", "changes")),
        ("constraints",), "project.model.changed", "ProjectCommandService.patch(constraints)",
    ),
    "constraint.delete": _spec(
        "constraint.delete", "constraints", "Usunięcie constraintu projektu.",
        _object_schema({"selector": _SELECTOR}, required=("selector",)),
        ("constraints",), "project.model.changed", "ProjectCommandService.remove(constraints)",
    ),

    "preset.instantiate": _spec(
        "preset.instantiate", "presets", "Instancjonowanie presetu i zastosowanie jego elementów do projektu.",
        _object_schema({"name": {"type": "string", "minLength": 1}, "overrides": _FREE_OBJECT}, required=("name",)),
        ("holes", "texts", "params"), "project.model.changed", "PresetService / SharedCoreAPI.instantiate_preset",
    ),
    "preset.user_save": _spec(
        "preset.user_save", "presets", "Zapis zwalidowanego presetu użytkownika w snapshotcie projektu.",
        _object_schema({
            "key": {"type": "string", "minLength": 1},
            "definition": _FREE_OBJECT,
            "normalized_definition": _FREE_OBJECT,
        }, required=("key",)),
        ("user_presets",), "project.model.changed", "PresetManager.validate_user_definition",
    ),
    "preset.fast_apply": _spec(
        "preset.fast_apply", "presets", "Atomowe zastosowanie szybkiego presetu z pozycjonowaniem Core.",
        _object_schema({
            "key": {"type": "string", "minLength": 1},
            "wall": {"type": "string", "minLength": 1},
            "placement_intent": {"type": "string", "minLength": 1},
            "margin": {"type": "number", "minimum": 0},
            "allow_collision": {"type": "boolean"},
            "resolved_items": {"type": "array", "items": _FREE_OBJECT},
            "preset_definition": _FREE_OBJECT,
            "source_name": {"type": "string"},
            "user": {"type": "boolean"},
            "placement_meta": _FREE_OBJECT,
        }, required=("key",)),
        ("holes",), "project.model.changed", "PresetManager + PlacementEngine",
    ),
    "repair.apply": _spec(
        "repair.apply", "validation", "Zastosowanie bezpiecznej naprawy projektu wskazanej przez walidator.",
        _object_schema({"repair_id": {"type": "string", "minLength": 1}, "options": _FREE_OBJECT}, required=("repair_id",)),
        ("params", "holes", "texts", "constraints", "displays"), "project.model.changed", "preflight/control-center repair actions",
    ),
    "history.undo": _spec(
        "history.undo", "history", "Cofnięcie jednej lub wielu transakcji projektu.",
        _object_schema({"steps": {"type": "integer", "minimum": 1}}, required=("steps",)),
        ("project",), "project.history.changed", "undo transaction stack",
    ),
    "history.redo": _spec(
        "history.redo", "history", "Ponowienie jednej lub wielu cofniętych transakcji.",
        _object_schema({"steps": {"type": "integer", "minimum": 1}}, required=("steps",)),
        ("project",), "project.history.changed", "redo transaction stack",
    ),
}


def command_names() -> tuple[str, ...]:
    """Zwraca stabilną kolejność kanonicznych nazw komend."""
    return tuple(COMMAND_MANIFEST.keys())


def command_spec(name: str) -> CommandSpec:
    try:
        return COMMAND_MANIFEST[str(name)]
    except KeyError as exc:
        raise KeyError(f"Nieznana komenda Shared Command Contract: {name}") from exc


def _path_text(path: tuple[str, ...]) -> str:
    return ".".join(path) if path else "payload"


def _error(command: str, path: tuple[str, ...], message: str) -> ValueError:
    return ValueError(f"{command}: {_path_text(path)}: {message}")


def _matches_type(value: Any, type_name: str) -> bool:
    if type_name == "object":
        return isinstance(value, Mapping)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "null":
        return value is None
    return False


def _validate_schema(command: str, value: Any, schema: Mapping[str, Any], path: tuple[str, ...]) -> None:
    if not isinstance(schema, Mapping):
        raise TypeError("Schema komendy musi być mapowaniem")

    if "anyOf" in schema:
        alternatives = list(schema.get("anyOf") or [])
        matched = False
        for alternative in alternatives:
            try:
                _validate_schema(command, value, alternative, path)
                matched = True
                break
            except ValueError:
                pass
        if not matched:
            raise _error(command, path, "wartość nie spełnia żadnego wariantu anyOf")

    expected = schema.get("type")
    if expected:
        types = [expected] if isinstance(expected, str) else list(expected)
        unknown = [item for item in types if item not in _JSON_TYPES]
        if unknown:
            raise TypeError(f"Nieobsługiwany typ JSON Schema: {unknown[0]}")
        if not any(_matches_type(value, item) for item in types):
            raise _error(command, path, f"oczekiwano typu {'/'.join(types)}, otrzymano {type(value).__name__}")

    if "enum" in schema and value not in list(schema.get("enum") or []):
        raise _error(command, path, f"niedozwolona wartość {value!r}; dozwolone: {schema['enum']}")

    if isinstance(value, str):
        min_length = schema.get("minLength")
        if min_length is not None and len(value) < int(min_length):
            raise _error(command, path, f"minimalna długość to {min_length}")

    if isinstance(value, int) and not isinstance(value, bool):
        minimum = schema.get("minimum")
        if minimum is not None and value < minimum:
            raise _error(command, path, f"wartość musi być >= {minimum}")

    if isinstance(value, Mapping):
        required = [str(item) for item in schema.get("required") or []]
        for key in required:
            if key not in value:
                raise _error(command, path + (key,), "brak wymaganego pola")

        properties = dict(schema.get("properties") or {})
        if schema.get("additionalProperties") is False:
            extras = [str(key) for key in value.keys() if str(key) not in properties]
            if extras:
                raise _error(command, path + (extras[0],), "pole nie jest dozwolone")

        min_properties = schema.get("minProperties")
        if min_properties is not None and len(value) < int(min_properties):
            raise _error(command, path, f"wymagane co najmniej {min_properties} pole/pola")

        for key, child_schema in properties.items():
            if key in value:
                _validate_schema(command, value[key], child_schema, path + (str(key),))

    if isinstance(value, list):
        minimum = schema.get("minItems")
        if minimum is not None and len(value) < int(minimum):
            raise _error(command, path, f"wymagane co najmniej {minimum} elementy")
        item_schema = schema.get("items")
        if isinstance(item_schema, Mapping):
            for index, item in enumerate(value):
                _validate_schema(command, item, item_schema, path + (str(index),))


def validate_command_payload(name: str, payload: Mapping[str, Any] | None) -> dict[str, Any]:
    """Waliduje payload komendy bez wykonywania mutacji.

    Zwrócony słownik jest deep-copy, więc warstwa transportowa nie może
    późniejszą mutacją zmienić danych już zaakceptowanego żądania.
    """
    spec = command_spec(name)
    if not isinstance(payload, Mapping):
        raise _error(name, (), "payload musi być obiektem JSON")
    value = copy.deepcopy(dict(payload))
    _validate_schema(name, value, spec.payload_schema, ())
    return value


def canonical_project_snapshot(project: Mapping[str, Any] | None) -> dict[str, Any]:
    """Tworzy wspólną migawkę projektu dla Desktop/Web.

    Funkcja nie usuwa danych domenowych i nie sortuje list (kolejność elementów
    jest częścią stanu). Normalizuje wyłącznie historyczne aliasy kolekcji,
    które w Desktop i Web mogły dotąd różnić się nazwą.
    """
    if project is None:
        source: dict[str, Any] = {}
    elif isinstance(project, Mapping):
        source = copy.deepcopy(dict(project))
    else:
        raise TypeError("Projekt musi być obiektem JSON.")

    texts = copy.deepcopy(merge_text_aliases(source))
    source["texts"] = copy.deepcopy(texts)
    source["text_items"] = copy.deepcopy(texts)

    if "constraints" in source:
        constraints = copy.deepcopy(list(source.get("constraints") or []))
    else:
        constraints = copy.deepcopy(list(source.get("_project_constraints") or []))
    source["constraints"] = copy.deepcopy(constraints)
    source["_project_constraints"] = copy.deepcopy(constraints)

    source.setdefault("holes", [])
    if not isinstance(source["holes"], list):
        raise TypeError("Pole holes musi być listą.")
    if not isinstance(source["texts"], list):
        raise TypeError("Pole texts musi być listą.")
    if not isinstance(source["constraints"], list):
        raise TypeError("Pole constraints musi być listą.")
    return source


def fingerprint_canonical_project_snapshot(snapshot: Mapping[str, Any]) -> str:
    """Hash an already canonical, caller-owned snapshot without cloning it.

    R6.2: this is the low-level primitive used by state owners that already
    guarantee canonical aliases and mutation isolation.  Public callers should
    normally keep using :func:`project_fingerprint`, which canonicalizes first.
    """
    if not isinstance(snapshot, Mapping):
        raise TypeError("Projekt musi być obiektem JSON.")
    raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def project_fingerprint(project: Mapping[str, Any] | None) -> str:
    snapshot = canonical_project_snapshot(project)
    return fingerprint_canonical_project_snapshot(snapshot)


def build_command_result(
    name: str,
    payload: Mapping[str, Any] | None,
    project_after: Mapping[str, Any] | None,
    *,
    changed: bool,
) -> dict[str, Any]:
    """Buduje kanoniczną odpowiedź transportową po wykonaniu komendy.

    Funkcja celowo nie uruchamia handlera. R7.2 dostarczy wykonawcę; ten helper
    gwarantuje, że Desktop REST/WebSocket i testy otrzymają taki sam snapshot
    oraz fingerprint niezależnie od transportu.
    """
    validate_command_payload(name, payload)
    snapshot = canonical_project_snapshot(project_after)
    fingerprint = project_fingerprint(snapshot)
    return {
        "contract_version": COMMAND_RESULT_VERSION,
        "command": str(name),
        "changed": bool(changed),
        "snapshot": snapshot,
        "fingerprint": fingerprint,
    }


def manifest_as_json() -> dict[str, Any]:
    return {
        "version": COMMAND_MANIFEST_VERSION,
        "commands": [COMMAND_MANIFEST[name].to_dict() for name in command_names()],
    }
