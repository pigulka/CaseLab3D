from __future__ import annotations

from dataclasses import asdict
from typing import Any, Mapping
import copy

from .project_controller import ProjectController
from .command_dispatcher import ProjectCommandDispatcher
from .command_manifest import (
    CommandEnvelope,
    canonical_project_snapshot,
    fingerprint_canonical_project_snapshot,
    validate_command_payload,
)
from .text_aliases import merge_text_aliases
from .advanced_geometry_presets import system_preset_catalog, advanced_geometry_status


class SharedCoreAPI:
    """W400: wspólne, niezależne od Tkintera API dla desktopu i webu.

    Wejście i wyjście są zwykłymi słownikami JSON. Warstwa nie tworzy okien,
    nie importuje Tkintera i nie przechowuje stanu widoku.
    """

    API_VERSION = "1.0"

    def __init__(self, controller: ProjectController, *, app_version: str = "") -> None:
        self.controller = controller
        self.app_version = str(app_version or "")
        self._project_command_dispatcher = None

    def capabilities(self) -> dict[str, Any]:
        return {
            "api_version": self.API_VERSION,
            "app_version": self.app_version,
            "operations": [
                "status", "normalize_project", "validate_project",
                "preset_catalog", "instantiate_preset", "fast_preset_catalog", "generate_scad", "command_status", "dispatch_command", "advanced_geometry_status", "placement_suggest", "bounds_audit",
            ],
            "tkinter_free": True,
        }

    @staticmethod
    def normalize_project(project: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(project, Mapping):
            raise TypeError("Projekt musi być obiektem JSON.")
        data = copy.deepcopy(dict(project))
        data.setdefault("holes", [])
        merged_texts = merge_text_aliases(data)
        data["texts"] = copy.deepcopy(merged_texts)
        data["text_items"] = copy.deepcopy(merged_texts)
        data.setdefault("_project_constraints", data.get("constraints", []))
        if not isinstance(data["holes"], list):
            raise TypeError("Pole holes musi być listą.")
        if not isinstance(data["texts"], list):
            raise TypeError("Pole texts musi być listą.")
        if not isinstance(data["_project_constraints"], list):
            raise TypeError("Pole _project_constraints musi być listą.")
        return data

    def validate_project(self, project: Mapping[str, Any]) -> dict[str, Any]:
        data = self.normalize_project(project)
        report = self.controller.validate_project(
            params=data,
            holes=data["holes"],
            texts=data["texts"],
            constraints=data["_project_constraints"],
        )
        return report.to_dict() if hasattr(report, "to_dict") else asdict(report)

    def preset_catalog(self) -> dict[str, Any]:
        service = self.controller.core.presets
        names = service.names()
        items = []
        for name in names:
            preset = service.get(name) or {}
            items.append({
                "name": name,
                "compound": bool(service.is_compound(name)),
                "category": str(preset.get("category") or ""),
                "subcategory": str(preset.get("subcategory") or ""),
                "description": str(preset.get("note") or preset.get("description") or ""),
                "recommended_walls": copy.deepcopy(preset.get("recommended_walls") or preset.get("recommended_surfaces") or []),
                "system": False,
            })
        items.extend(system_preset_catalog())
        return {
            "count": len(names) + len(system_preset_catalog()),
            "names": names + [row["name"] for row in system_preset_catalog()],
            "items": items,
            "errors": service.validate_catalog(),
        }

    def instantiate_preset(self, name: str, overrides: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """W1745A: instantiate a library definition as an identifiable project instance."""
        service = self.controller.core.presets
        preset = copy.deepcopy(service.get(name) or {})
        if not preset:
            raise KeyError(f"Nie znaleziono presetu: {name}")
        if service.is_compound(name):
            source_items = preset.get("items") if isinstance(preset.get("items"), list) else preset.get("children")
            items = copy.deepcopy(source_items or [])
            if overrides:
                for item in items:
                    if isinstance(item, dict):
                        item.update(dict(overrides))
            instance_id = service.stamp_instance(name, items, preset=preset)
            return {
                "name": name, "compound": True, "items": items, "count": len(items),
                "preset_id": service.definition_id(name, preset), "instance_id": instance_id,
            }
        hole = service.build_single_hole(name, dict(overrides or {}))
        instance_id = service.stamp_instance(name, [hole], preset=preset)
        return {
            "name": name, "compound": False, "items": [hole], "count": 1,
            "preset_id": service.definition_id(name, preset), "instance_id": instance_id,
        }


    def dispatch_command(self, request: Mapping[str, Any]) -> dict[str, Any]:
        """Wykonaj kanoniczną komendę R7 na headless snapshotcie projektu.

        Dispatcher sesyjny jest zachowywany wyłącznie po to, aby history.undo/redo
        miały jednoznaczny stos historii. Jeśli caller przysyła snapshot inny niż
        bieżący, sesja zostaje bezpiecznie zainicjalizowana od tego snapshotu.
        """
        if not isinstance(request, Mapping):
            raise TypeError("Żądanie komendy musi być obiektem JSON.")
        raw_project = request.get("project") or {}
        if not isinstance(raw_project, Mapping):
            raise TypeError("Projekt musi być obiektem JSON.")
        command = str(request.get("command") or "")
        payload = request.get("payload") or {}
        source = str(request.get("source") or "shared-core-api")

        # R8.1: reject impossible enclosure dimensions before the session
        # dispatcher can mutate its authoritative snapshot/history.
        if command == "project.patch_params":
            self.controller.validate_dimension_patch(raw_project, dict(payload.get("changes") or {}))
        # R8.2: UI sends intent only.  ProjectController owns the geometry math
        # and overwrites any transport-supplied resolved coordinates.
        if command == "placement.apply":
            payload = validate_command_payload(command, payload)
            payload = self.controller.resolve_placement_command(raw_project, payload)
        if command == "preset.user_save":
            payload = validate_command_payload(command, payload)
            payload = self.controller.resolve_user_preset_save(payload)
        if command == "preset.fast_apply":
            payload = validate_command_payload(command, payload)
            payload = self.controller.resolve_fast_preset_command(raw_project, payload)

        dispatcher = self._project_command_dispatcher
        if dispatcher is None:
            # First command: canonicalize exactly once, then transfer ownership
            # of that fresh private snapshot to the dispatcher.
            canonical = canonical_project_snapshot(raw_project)
            incoming_fingerprint = fingerprint_canonical_project_snapshot(canonical)
            dispatcher = self.controller.create_headless_command_dispatcher(
                canonical, owned_canonical=True, fingerprint=incoming_fingerprint
            )
            self._project_command_dispatcher = dispatcher
        else:
            # Warm command fast path.  CommandResult snapshots are already
            # canonical, so hashing the supplied mapping is enough to prove it
            # is the same state without a deepcopy.  Non-canonical/external
            # inputs fall back to one canonicalization before session reset.
            incoming_fingerprint = fingerprint_canonical_project_snapshot(raw_project)
            if incoming_fingerprint != dispatcher.fingerprint:
                canonical = canonical_project_snapshot(raw_project)
                canonical_fingerprint = fingerprint_canonical_project_snapshot(canonical)
                if canonical_fingerprint != dispatcher.fingerprint:
                    dispatcher = self.controller.create_headless_command_dispatcher(
                        canonical, owned_canonical=True, fingerprint=canonical_fingerprint
                    )
                    self._project_command_dispatcher = dispatcher

        result = dispatcher.execute(CommandEnvelope(command=command, payload=payload, source=source))
        # CommandResult.snapshot is already detached from dispatcher state.
        return {"ok": True, "result": result.to_dict(copy_snapshot=False)}

    def generate_scad(self, project: Mapping[str, Any], mode: str = "assembly") -> dict[str, Any]:
        data = self.normalize_project(project)
        result = self.controller.scad.generate_result(data, mode)
        return {
            "mode": result.mode,
            "code": result.code,
            "project_fingerprint": result.project_fingerprint,
            "code_sha256": result.code_sha256,
            "duration_ms": result.duration_ms,
        }

    def dispatch(self, request: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(request, Mapping):
            raise TypeError("Żądanie API musi być obiektem JSON.")
        operation = str(request.get("operation") or "status")
        if operation == "status":
            return {"ok": True, **self.capabilities()}
        if operation == "normalize_project":
            return {"ok": True, "project": self.normalize_project(request.get("project") or {})}
        if operation == "validate_project":
            return {"ok": True, "report": self.validate_project(request.get("project") or {})}
        if operation == "preset_catalog":
            return {"ok": True, "catalog": self.preset_catalog()}
        if operation == "fast_preset_catalog":
            project = self.normalize_project(request.get("project") or {})
            return {"ok": True, "catalog": self.controller.fast_preset_catalog(project)}
        if operation == "instantiate_preset":
            return {"ok": True, "preset": self.instantiate_preset(str(request.get("name") or ""), request.get("overrides"))}
        if operation == "generate_scad":
            return {"ok": True, "result": self.generate_scad(request.get("project") or {}, str(request.get("mode") or "assembly"))}
        if operation == "command_status":
            return {"ok": True, "stats": self.controller.commands.stats(), "history": self.controller.commands.history()[-50:]}
        if operation == "dispatch_command":
            return self.dispatch_command(request)
        if operation == "advanced_geometry_status":
            return {"ok": True, "status": advanced_geometry_status(self.normalize_project(request.get("project") or {}))}
        if operation == "bounds_audit":
            project = self.normalize_project(request.get("project") or {})
            return {"ok": True, "report": self.controller.audit_project_bounds(project)}
        if operation == "placement_suggest":
            project = self.normalize_project(request.get("project") or {})
            return {"ok": True, **self.controller.placement_suggestions(
                project,
                target=request.get("target") or {},
                intents=request.get("intents"),
                margin=request.get("margin"),
            )}
        raise ValueError(f"Nieznana operacja wspólnego API: {operation}")
