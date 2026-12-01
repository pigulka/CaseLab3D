"""Jawne kontrakty zależności kluczowych kontrolerów CaseLab 3D.

FIX278W1630: kontrolery nadal otrzymują instancję ``CaseLabApp`` dla pełnej
zgodności z Tkinterem, ale ich minimalne wymagania są opisane i walidowane
centralnie. Dzięki temu brak metody lub stanu aplikacji jest wykrywany przy
starcie, zamiast dopiero w rzadko używanym callbacku.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping


@dataclass(frozen=True)
class ControllerDependencyContract:
    """Minimalny, jawny kontrakt jednego kontrolera runtime."""

    controller_class: str
    required_methods: tuple[str, ...] = ()
    required_attributes: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True)
class ContractValidationResult:
    controller_class: str
    missing_methods: tuple[str, ...]
    missing_attributes: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.missing_methods and not self.missing_attributes

    def as_dict(self) -> dict[str, object]:
        return {
            "controller": self.controller_class,
            "ok": self.ok,
            "missing_methods": list(self.missing_methods),
            "missing_attributes": list(self.missing_attributes),
        }


# Pierwszy etap obejmuje kontrolery najbardziej krytyczne dla integralności
# projektu: parametry, zapis, podgląd, eksport i runtime OpenSCAD.
CONTROLLER_DEPENDENCY_CONTRACTS: Mapping[str, ControllerDependencyContract] = {
    "ProjectParametersController": ControllerDependencyContract(
        controller_class="ProjectParametersController",
        required_methods=(
            "sync_auto_pcb_z_over_lipo",
            "log_exception",
            "request_preview_refresh",
        ),
        required_attributes=("entries", "holes", "text_items"),
        description="Odczyt i nakładanie pełnego modelu parametrów projektu.",
    ),
    "ProjectPersistenceController": ControllerDependencyContract(
        controller_class="ProjectPersistenceController",
        required_methods=(
            "read_params",
            "apply_params",
            "get_project_dialog_initialdir",
            "log_exception",
            "write_log",
        ),
        required_attributes=("current_project_path", "holes", "text_items"),
        description="Atomowy zapis, otwieranie i rollback projektu.",
    ),
    "PreviewStateRefreshController": ControllerDependencyContract(
        controller_class="PreviewStateRefreshController",
        required_methods=(
            "save_app_config",
            "_draw_preview_now",
            "set_status_message",
        ),
        required_attributes=(
            "main_preview_projection",
            "preview_scheduler",
            "preview_cache",
        ),
        description="Tryby widoku, cache i centralny scheduler podglądu.",
    ),
    "ExportExecutionController": ControllerDependencyContract(
        controller_class="ExportExecutionController",
        required_methods=(
            "read_params",
            "set_status_message",
            "log_exception",
        ),
        required_attributes=("file_name_entry", "output_dir_var"),
        description="Generowanie i walidacja SCAD/STL/PNG.",
    ),
    "OpenScadRuntimeController": ControllerDependencyContract(
        controller_class="OpenScadRuntimeController",
        required_methods=("set_status_message", "write_log", "log_exception"),
        required_attributes=("openscad_path_var", "output_dir_var"),
        description="Wykrywanie, konfiguracja i uruchamianie OpenSCAD.",
    ),
}


def get_controller_contract(controller_class: str) -> ControllerDependencyContract | None:
    return CONTROLLER_DEPENDENCY_CONTRACTS.get(str(controller_class))


def validate_controller_contract(
    app: object,
    contract: ControllerDependencyContract,
    *,
    include_attributes: bool = True,
) -> ContractValidationResult:
    """Waliduje wymagania kontrolera bez tworzenia jego instancji."""

    missing_methods = tuple(
        name for name in contract.required_methods
        if not callable(getattr(app, name, None))
    )
    missing_attributes = tuple(
        name for name in contract.required_attributes
        if include_attributes and not hasattr(app, name)
    )
    return ContractValidationResult(
        controller_class=contract.controller_class,
        missing_methods=missing_methods,
        missing_attributes=missing_attributes,
    )


def validate_all_controller_contracts(
    app: object,
    *,
    include_attributes: bool = True,
    controller_names: Iterable[str] | None = None,
) -> list[ContractValidationResult]:
    names = tuple(controller_names or CONTROLLER_DEPENDENCY_CONTRACTS.keys())
    results: list[ContractValidationResult] = []
    for name in names:
        contract = get_controller_contract(name)
        if contract is not None:
            results.append(
                validate_controller_contract(
                    app,
                    contract,
                    include_attributes=include_attributes,
                )
            )
    return results


def format_contract_failures(results: Iterable[ContractValidationResult]) -> str:
    rows: list[str] = []
    for result in results:
        if result.ok:
            continue
        details: list[str] = []
        if result.missing_methods:
            details.append("metody: " + ", ".join(result.missing_methods))
        if result.missing_attributes:
            details.append("atrybuty: " + ", ".join(result.missing_attributes))
        rows.append(f"{result.controller_class} — " + "; ".join(details))
    return "\n".join(rows)
