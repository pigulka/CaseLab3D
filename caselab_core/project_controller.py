from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping
import math

from .facade import ProjectCoreFacade
from .hole_controller import HoleController, HoleCommitResult
from .scad_service import ScadService
from .event_bus import EventBus
from .command_layer import CommandDispatcher
from .transaction_layer import TransactionManager
from .command_dispatcher import ProjectCommandDispatcher
from .validation_services import (
    ProjectValidationService,
    AssemblyValidationService,
    GeometryValidationService,
)
from .placement_engine import PlacementEngine
from .preset_manager import PresetManager
from .project_bounds_audit import ProjectBoundsAuditor


class DimensionValidationError(ValueError):
    """R8.1: geometry-contract rejection before a dimension patch mutates Core."""


class PlacementCollisionError(ValueError):
    """R8.2: requested snap would violate an edge/feature keepout."""


@dataclass
class ControllerState:
    bound: bool
    hole_count: int
    text_count: int
    constraint_count: int
    current_path: str


class ProjectController:
    """W380: koordynator modelu, usług i warstwy legacy CaseLabApp.

    Kontroler nie tworzy widoków Tkinter. Przyjmuje aplikację tylko jako adapter
    przejściowy, dzięki czemu kolejne moduły mogą stopniowo przestać zależeć od
    ogromnej klasy CaseLabApp bez jednorazowego przepisywania programu.
    """

    def __init__(
        self,
        *,
        core: ProjectCoreFacade,
        scad_service: ScadService,
        project_validation: ProjectValidationService,
        assembly_validation: AssemblyValidationService,
        geometry_validation: GeometryValidationService,
        event_bus: EventBus | None = None,
    ) -> None:
        self.core = core
        self.holes = HoleController(core)
        self.scad = scad_service
        self.project_validation = project_validation
        self.assembly_validation = assembly_validation
        self.geometry_validation = geometry_validation
        self.placement = PlacementEngine()
        self.preset_manager = PresetManager(core.presets, self.placement)
        self.bounds_audit = ProjectBoundsAuditor(self.placement)
        self.events = event_bus or EventBus()
        self.commands = CommandDispatcher(event_bus=self.events, history_limit=400)
        self.transactions = TransactionManager(event_bus=self.events, history_limit=400)
        self._register_commands()
        self._app = None

    def _register_commands(self) -> None:
        self.commands.register("holes.add", self._command_add_holes)
        self.commands.register("holes.batch", self._command_hole_batch)
        self.commands.register("model.add", self._command_model_add)
        self.commands.register("model.update", self._command_model_update)
        self.commands.register("model.replace", self._command_model_replace)
        self.commands.register("model.move", self._command_model_move)
        self.commands.register("model.remove", self._command_model_remove)
        self.commands.register("model.reorder", self._command_model_reorder)
        self.commands.register("project.save", self._command_save_project)
        self.commands.register("project.load", self._command_load_project)
        self.commands.register("scad.generate", self._command_generate_scad)
        self.commands.register("validation.project", self._command_validate_project)
        self.commands.register("validation.assembly", self._command_validate_assembly)

    def _command_add_holes(self, request):
        app = request.payload["app"]
        holes = list(request.payload.get("holes") or [])
        source = str(request.payload.get("operation_source") or request.source)
        self.bind(app)
        if source.startswith("wallpaper:"):
            label = "dodanie tapety ściany"
        elif source.startswith("preset:"):
            label = "dodanie presetu otworu"
        else:
            label = "dodanie otworu"
        def operation():
            revision_after = self.core.state.revision
            result = self.holes.commit_many(app, holes, source=source)
            # R9.8C: preset/manual add kończy mutację wraz z rozwiązaniem więzów.
            self.normalize_after_geometry_mutation(app, source=source)
            self.events.publish("holes.added", {"count": len(result.items), "indices": list(result.indices), "source": source, "revision": self.core.state.revision}, source="ProjectController")
            if self.core.state.revision != revision_after:
                self.events.publish("project.model.changed", {"operation": "add", "collection": "holes", "indices": list(result.indices), "revision_after": self.core.state.revision, "source": source}, source="ProjectController")
            return result
        return self.transactions.execute(app, label, operation, source=source)


    def _command_hole_batch(self, request):
        app = request.payload["app"]
        self.bind(app)
        result = self.core.commands.batch(
            "holes", updates=request.payload.get("updates") or {},
            additions=request.payload.get("additions") or [],
            removals=request.payload.get("removals") or [],
        )
        self._publish_model_mutation(result, source=request.source)
        return result

    def normalize_after_geometry_mutation(
        self,
        app: Any | None = None,
        *,
        params: Mapping[str, Any] | None = None,
        repair_holes: bool = False,
        source: str = "controller",
    ) -> dict[str, Any]:
        """R9.8C: domyka geometrię na granicy mutacji, nigdy podczas renderu.

        Solver więzów pozostaje w warstwie legacy/runtime, ale jego lifecycle jest
        kontrolowany przez ProjectController. Błędy normalizacji są logowane i nie
        cofają już poprawnie wykonanego polecenia domenowego.
        """
        target = app or self._app
        report: dict[str, Any] = {
            "source": str(source or "controller"),
            "constraint_changed": 0,
            "conflicts": [],
            "holes_repaired": False,
            "errors": [],
        }
        if target is None:
            return report

        solver = getattr(target, "solve_project_constraints", None)
        if callable(solver):
            try:
                resolved_params = dict(params) if isinstance(params, Mapping) else None
                result = solver(
                    params=resolved_params,
                    refresh=False,
                    record_undo=False,
                )
                if isinstance(result, Mapping):
                    report["constraint_changed"] = int(result.get("changed", 0) or 0)
                    report["conflicts"] = list(result.get("conflicts") or [])
            except Exception as exc:
                report["errors"].append(repr(exc))
                logger = getattr(target, "log_exception", None)
                if callable(logger):
                    try:
                        logger(f"R9.8C geometry normalization ({source})", exc)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if repair_holes:
            repair = getattr(target, "repair_all_hole_positions", None)
            if callable(repair):
                before_revision = int(self.core.state.revision)
                try:
                    repair()
                    report["holes_repaired"] = int(self.core.state.revision) != before_revision
                except Exception as exc:
                    report["errors"].append(repr(exc))
                    logger = getattr(target, "log_exception", None)
                    if callable(logger):
                        try:
                            logger(f"R9.8C hole repair ({source})", exc)
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return report

    def _publish_model_mutation(self, result, *, source: str) -> None:
        if not result.changed:
            return
        # R9.8C: każda kanoniczna mutacja holes/texts/constraints domyka więzy
        # przed publikacją zdarzenia odświeżenia. Preview pozostaje konsumentem.
        self.normalize_after_geometry_mutation(source=source)
        self.events.publish(
            "project.model.changed",
            {
                "operation": result.operation,
                "collection": result.collection,
                "indices": list(result.indices),
                "revision_before": result.revision_before,
                "revision_after": result.revision_after,
                "source": source,
            },
            source="ProjectController",
        )

    def _command_model_add(self, request):
        collection = str(request.payload["collection"])
        result = self.core.commands.add_many(
            collection, request.payload.get("items") or [], id_prefix=request.payload.get("id_prefix")
        )
        self._publish_model_mutation(result, source=request.source)
        return result

    def _command_model_replace(self, request):
        app = request.payload.get("app")
        if app is not None:
            self.bind(app)
        result = self.core.commands.replace(
            str(request.payload["collection"]), request.payload.get("items") or []
        )
        self._publish_model_mutation(result, source=request.source)
        return result

    def _command_model_update(self, request):
        result = self.core.commands.update(
            str(request.payload["collection"]), int(request.payload["index"]), request.payload["item"]
        )
        self._publish_model_mutation(result, source=request.source)
        return result

    def _command_model_move(self, request):
        payload = dict(request.payload)
        collection = str(payload.pop("collection"))
        index = int(payload.pop("index"))
        result = self.core.commands.move(collection, index, **payload)
        self._publish_model_mutation(result, source=request.source)
        return result

    def _command_model_remove(self, request):
        result = self.core.commands.remove(
            str(request.payload["collection"]), request.payload.get("indices") or []
        )
        self._publish_model_mutation(result, source=request.source)
        return result

    def _command_model_reorder(self, request):
        result = self.core.commands.reorder(
            str(request.payload["collection"]), int(request.payload["index"]), int(request.payload["target_index"])
        )
        self._publish_model_mutation(result, source=request.source)
        return result

    def _command_generate_scad(self, request):
        params = dict(request.payload.get("params") or {})
        mode = str(request.payload.get("mode") or "assembly")
        code = self.scad.generate(params, mode)
        self.events.publish("scad.generated", {"mode": mode, "length": len(code)}, source="ProjectController")
        return code

    def _command_save_project(self, request):
        path = request.payload["path"]
        result = self.repository.save_project_dict(dict(request.payload.get("data") or {}), path)
        self.events.publish("project.saved", {"path": str(path)}, source="ProjectController")
        return result

    def _command_load_project(self, request):
        path = request.payload["path"]
        result = self.repository.load_project_dict(path)
        self.events.publish("project.loaded", {"path": str(path)}, source="ProjectController")
        return result

    def _command_validate_project(self, request):
        p = request.payload
        report = self.project_validation.validate(
            params=dict(p.get("params") or {}), holes=list(p.get("holes") or []),
            texts=list(p.get("texts") or []), constraints=list(p.get("constraints") or []),
            external_constraint_issues=p.get("external_constraint_issues"),
        )
        self.events.publish("validation.project.completed", {"status": report.max_severity, "issues": len(report.issues)}, source="ProjectController")
        return report

    def _command_validate_assembly(self, request):
        report = self.assembly_validation.validate(dict(request.payload.get("params") or {}))
        self.events.publish("validation.assembly.completed", {"status": report.max_severity, "issues": len(report.issues)}, source="ProjectController")
        return report

    _MIN_WALL_THICKNESS_MM = 0.8

    _DIMENSION_PATCH_FIELDS = frozenset({
        "case_w", "case_l", "case_h", "wall", "wall_front", "wall_back",
        "wall_left", "wall_right", "round_wall", "bottom", "lid_th", "corner_r",
    })

    @staticmethod
    def _dimension_fast_number(value: Any, key: str) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise DimensionValidationError(
                f"Parametr geometrii {key!r} musi być liczbą, otrzymano {value!r}."
            ) from exc
        if not math.isfinite(number):
            raise DimensionValidationError(
                f"Parametr geometrii {key!r} musi być liczbą skończoną."
            )
        return number

    @classmethod
    def _dimension_fast_positive(cls, value: Any, key: str) -> float:
        number = cls._dimension_fast_number(value, key)
        if number <= 0.0:
            raise DimensionValidationError(
                f"Parametr geometrii {key!r} musi być większy od zera."
            )
        return number

    @classmethod
    def _dimension_fast_wall_thickness(cls, value: Any, key: str) -> float:
        number = cls._dimension_fast_positive(value, key)
        if number < cls._MIN_WALL_THICKNESS_MM:
            raise DimensionValidationError(
                f"Parametr geometrii {key!r} musi mieć co najmniej "
                f"{cls._MIN_WALL_THICKNESS_MM:.1f} mm."
            )
        return number

    @staticmethod
    def _dimension_candidate_value(
        project: Mapping[str, Any], changes: Mapping[str, Any], key: str, default: Any
    ) -> Any:
        if key in changes:
            return changes[key]
        return project.get(key, default)

    def validate_dimension_patch(
        self, project: Mapping[str, Any], changes: Mapping[str, Any]
    ) -> None:
        """R8.4P1: validate dimension patches without cloning the full project.

        This is a deliberately small, allocation-light mirror of the geometric
        range/invariant checks used by ``prepare_geometry_params``.  It reads
        only scalar fields touched by the enclosure contract and never mutates
        either caller mapping.  Full geometry preparation remains the authority
        at SCAD/export boundaries; this fast path protects command mutation.
        """
        if not isinstance(project, Mapping) or not isinstance(changes, Mapping):
            raise TypeError("Projekt i zmiany wymiarów muszą być mapowaniami.")
        if not self._DIMENSION_PATCH_FIELDS.intersection(changes):
            return

        get = lambda key, default: self._dimension_candidate_value(project, changes, key, default)
        shape_value = changes.get("case_shape", project.get("case_shape", "prostokątna"))
        is_round = self.scad.is_round_shape({"case_shape": shape_value})

        if is_round:
            case_h = self._dimension_fast_positive(get("case_h", 35.0), "case_h")
            bottom = self._dimension_fast_wall_thickness(get("bottom", 2.4), "bottom")
            self._dimension_fast_wall_thickness(get("lid_th", 2.4), "lid_th")

            # Preserve ParameterContract setdefault semantics: explicit round_d /
            # round_wall win; otherwise they inherit case_w / wall_front.
            if "round_d" in project:
                round_d_value = project["round_d"]
            else:
                round_d_value = get("case_w", 80.0)
            if "round_wall" in changes:
                round_wall_value = changes["round_wall"]
            elif "round_wall" in project:
                round_wall_value = project["round_wall"]
            else:
                round_wall_value = get("wall_front", 2.4)
            round_d = self._dimension_fast_positive(round_d_value, "round_d")
            round_wall = self._dimension_fast_wall_thickness(round_wall_value, "round_wall")
            if 2.0 * round_wall >= round_d:
                raise DimensionValidationError(
                    "Podwójna grubość ściany obudowy okrągłej musi być mniejsza od jej średnicy."
                )
            if bottom >= case_h:
                raise DimensionValidationError(
                    "Grubość dna musi być mniejsza od wysokości obudowy."
                )
            return

        case_w = self._dimension_fast_positive(get("case_w", 80.0), "case_w")
        case_l = self._dimension_fast_positive(get("case_l", 120.0), "case_l")
        case_h = self._dimension_fast_positive(get("case_h", 35.0), "case_h")
        if "wall" in changes:
            self._dimension_fast_wall_thickness(changes["wall"], "wall")
        wall_front = self._dimension_fast_wall_thickness(get("wall_front", 2.4), "wall_front")
        wall_back = self._dimension_fast_wall_thickness(get("wall_back", 2.4), "wall_back")
        wall_left = self._dimension_fast_wall_thickness(get("wall_left", 2.4), "wall_left")
        wall_right = self._dimension_fast_wall_thickness(get("wall_right", 2.4), "wall_right")
        bottom = self._dimension_fast_wall_thickness(get("bottom", 2.4), "bottom")
        self._dimension_fast_wall_thickness(get("lid_th", 2.4), "lid_th")

        if wall_left + wall_right >= case_w:
            raise DimensionValidationError(
                "Suma grubości ścian LEFT+RIGHT musi być mniejsza od szerokości obudowy."
            )
        if wall_front + wall_back >= case_l:
            raise DimensionValidationError(
                "Suma grubości ścian FRONT+BACK musi być mniejsza od długości obudowy."
            )
        if bottom >= case_h:
            raise DimensionValidationError(
                "Grubość dna musi być mniejsza od wysokości obudowy."
            )

        corner_r = self._dimension_fast_number(get("corner_r", 5.0), "corner_r")
        if corner_r < 0.0:
            raise DimensionValidationError("Promień narożnika nie może być ujemny.")
        if corner_r > min(case_w, case_l) / 2.0:
            raise DimensionValidationError(
                "Promień narożnika nie może przekraczać połowy krótszego wymiaru obudowy."
            )

        # ParameterContract validates these public geometry dimensions even when
        # PCB preview is disabled.  Keep identical acceptance semantics.
        self._dimension_fast_positive(project.get("pcb_board_w", 50.0), "pcb_board_w")
        self._dimension_fast_positive(project.get("pcb_board_l", 80.0), "pcb_board_l")

    @staticmethod
    def _placement_target_item(project: Mapping[str, Any], target: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
        if not isinstance(project, Mapping) or not isinstance(target, Mapping):
            raise TypeError("Projekt i target pozycjonowania muszą być mapowaniami.")
        collection = str(target.get("collection") or "holes")
        if collection not in {"holes", "texts", "displays"}:
            raise ValueError(f"Nieobsługiwana kolekcja pozycjonowania: {collection}")
        if isinstance(target.get("item"), Mapping):
            return collection, dict(target["item"])
        selector = target.get("selector")
        if not isinstance(selector, Mapping):
            raise ValueError("Target wymaga selector lub item.")
        items = project.get(collection, [])
        if not isinstance(items, list):
            raise TypeError(f"Pole {collection} musi być listą.")
        if "id" in selector:
            wanted = str(selector["id"])
            for item in items:
                if str(item.get("id") or "") == wanted or str(item.get("_core_id") or "") == wanted:
                    return collection, dict(item)
            raise KeyError(f"Nie znaleziono elementu: {wanted}")
        index = int(selector.get("index", -1))
        if not 0 <= index < len(items):
            raise IndexError(f"Indeks poza zakresem: {index}")
        return collection, dict(items[index])

    def audit_project_bounds(self, project: Mapping[str, Any]) -> dict[str, Any]:
        """R9.1B: read-only audit of elements against current enclosure bounds."""
        return self.bounds_audit.audit(project)

    def repair_project_bounds(
        self, project: Mapping[str, Any], action: str
    ) -> dict[str, Any]:
        """R9.1B: calculate a detached repaired snapshot; never mutate caller state."""
        return self.bounds_audit.repair(project, action)

    def placement_suggestions(
        self,
        project: Mapping[str, Any],
        *,
        target: Mapping[str, Any],
        intents: Iterable[str] | None = None,
        margin: float | None = None,
    ) -> dict[str, Any]:
        """R8.2 read-only snap proposals for any supported surface item."""
        collection, item = self._placement_target_item(project, target)
        suggestions = self.placement.suggest(project, item, intents, margin=margin)
        return {
            "collection": collection,
            "wall": str(item.get("wall") or "front"),
            "suggestions": [row.to_dict() for row in suggestions],
        }

    def resolve_placement_command(
        self, project: Mapping[str, Any], payload: Mapping[str, Any]
    ) -> dict[str, Any]:
        """Resolve UI placement intent into Core-owned coordinate changes.

        The caller cannot inject coordinates: any external ``resolved_changes``
        value is ignored and overwritten here before the command dispatcher sees
        the payload.  That keeps placement math behind ProjectController.
        """
        collection = str(payload.get("collection") or "holes")
        selector = payload.get("selector")
        if not isinstance(selector, Mapping):
            raise ValueError("placement.apply wymaga selector.")
        _, item = self._placement_target_item(
            project, {"collection": collection, "selector": selector}
        )
        if bool(item.get("locked", False)):
            raise ValueError("Element jest zablokowany i nie może zostać przesunięty.")
        result = self.placement.resolve(
            project, item, str(payload.get("intent") or "center"),
            margin=payload.get("margin"),
        )
        if result.collisions and not bool(payload.get("allow_collision", False)):
            details = "; ".join(row.message for row in result.collisions)
            raise PlacementCollisionError(details or "Kolizja pozycjonowania.")
        resolved = dict(payload)
        resolved["collection"] = collection
        resolved["resolved_changes"] = dict(result.changes)
        resolved["placement_meta"] = result.to_dict()
        return resolved

    def fast_preset_catalog(self, project: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """R8.3 read-only catalog of stable built-in aliases + project USER presets."""
        return self.preset_manager.catalog(project or {})

    def resolve_user_preset_save(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Validate a project-local preset before the command dispatcher mutates state."""
        key, definition = self.preset_manager.validate_user_definition(
            payload.get("key"), payload.get("definition") or {}
        )
        return {"key": key, "normalized_definition": definition}

    def resolve_fast_preset_command(
        self, project: Mapping[str, Any], payload: Mapping[str, Any]
    ) -> dict[str, Any]:
        """Resolve preset definition and PlacementEngine intent entirely in Core."""
        return self.preset_manager.resolve_apply(project, payload)

    def create_headless_command_dispatcher(
        self,
        project: dict[str, Any],
        *,
        owned_canonical: bool = False,
        fingerprint: str | None = None,
        history_limit: int = 200,
    ) -> ProjectCommandDispatcher:
        """Create the canonical headless command session behind controller ownership.

        R6.2 keeps snapshot/fingerprint caching in the actual state owner
        (ProjectCommandDispatcher), while ProjectController remains the public
        composition boundary that supplies the preset service.  ``owned_canonical``
        is reserved for a fresh snapshot created inside Core and avoids cloning it
        a second time.
        """
        if owned_canonical:
            return ProjectCommandDispatcher._from_owned_canonical_snapshot(
                project,
                preset_service=self.core.presets,
                history_limit=history_limit,
                fingerprint=fingerprint,
            )
        return ProjectCommandDispatcher(
            project, preset_service=self.core.presets, history_limit=history_limit
        )

    @property
    def repository(self):
        return self.core.repository

    def bind(self, app: Any):
        first = self._app is None
        self._app = app
        model = self.core.bind_legacy(app)
        if first:
            self.events.publish("controller.bound", {"hole_count": len(model.holes)}, source="ProjectController")
        return model

    def state(self, app: Any | None = None) -> ControllerState:
        app = app or self._app
        if app is not None:
            model = self.bind(app)
        else:
            model = self.core.model
        return ControllerState(
            bound=app is not None,
            hole_count=len(model.holes),
            text_count=len(model.texts),
            constraint_count=len(model.constraints),
            current_path=str(model.current_path or ""),
        )

    def add_holes(self, app: Any, holes: Iterable[dict[str, Any]], *, source: str = "ui") -> HoleCommitResult:
        return self.commands.execute_or_raise(
            "holes.add", {"app": app, "holes": list(holes), "operation_source": source}, source=source
        )

    def apply_hole_batch(self, app: Any, *, updates=None, additions=None, removals=None, source: str = "ui:hardware"):
        return self.commands.execute_or_raise(
            "holes.batch",
            {"app": app, "updates": dict(updates or {}), "additions": list(additions or []), "removals": list(removals or [])},
            source=source,
        )

    def add_model_items(self, collection: str, items, *, source: str = "controller", id_prefix: str | None = None):
        return self.commands.execute_or_raise(
            "model.add", {"collection": collection, "items": list(items), "id_prefix": id_prefix}, source=source
        )

    def replace_model_collection(self, collection: str, items, *, app: Any | None = None, source: str = "controller"):
        """R4.3: publiczny boundary do atomowej podmiany holes/texts/constraints."""
        return self.commands.execute_or_raise(
            "model.replace", {"collection": collection, "items": list(items), "app": app}, source=source
        )

    def update_model_item(self, collection: str, index: int, item, *, source: str = "controller"):
        return self.commands.execute_or_raise(
            "model.update", {"collection": collection, "index": index, "item": item}, source=source
        )

    def move_model_item(self, collection: str, index: int, *, source: str = "controller", **coordinates):
        return self.commands.execute_or_raise(
            "model.move", {"collection": collection, "index": index, **coordinates}, source=source
        )

    def remove_model_items(self, collection: str, indices, *, source: str = "controller"):
        return self.commands.execute_or_raise(
            "model.remove", {"collection": collection, "indices": list(indices)}, source=source
        )

    def reorder_model_item(self, collection: str, index: int, target_index: int, *, source: str = "controller"):
        return self.commands.execute_or_raise(
            "model.reorder", {"collection": collection, "index": index, "target_index": target_index}, source=source
        )

    def generate_scad(self, params: dict[str, Any], mode: str) -> str:
        return self.commands.execute_or_raise("scad.generate", {"params": params, "mode": mode}, source="controller")

    def generate_scad_for_worker(self, params: dict[str, Any], mode: str) -> str:
        """R6.3: read-only generator for export workers.

        The caller owns an isolated parameter snapshot.  We deliberately skip
        CommandDispatcher/EventBus here so a background export never invokes
        UI-facing command events from the worker thread.
        """
        return self.scad.generate(params, mode)

    def migrate_project_dict(self, data: dict[str, Any]) -> dict[str, Any]:
        """Publiczna granica migracji/walidacji projektu dla adapterów (np. Web)."""
        return self.repository.migrate_project_dict(data)

    def save_project_dict(self, data: dict[str, Any], path: str | Path):
        return self.commands.execute_or_raise("project.save", {"data": data, "path": path}, source="controller")

    def load_project_dict(self, path: str | Path) -> dict[str, Any]:
        return self.commands.execute_or_raise("project.load", {"path": path}, source="controller")

    def validate_project(
        self, *, params: dict[str, Any], holes: list[dict[str, Any]],
        texts: list[dict[str, Any]], constraints: list[dict[str, Any]],
        external_constraint_issues=None,
    ):
        return self.commands.execute_or_raise(
            "validation.project",
            {"params": params, "holes": holes, "texts": texts, "constraints": constraints,
             "external_constraint_issues": external_constraint_issues},
            source="controller",
        )

    def validate_assembly(self, params: dict[str, Any]):
        return self.commands.execute_or_raise("validation.assembly", {"params": params}, source="controller")
