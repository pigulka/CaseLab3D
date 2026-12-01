"""Stan runtime UI zarządzany poza cienkimi delegatami aplikacji."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable
from weakref import WeakKeyDictionary


@dataclass(frozen=True)
class PreviewWebGLState:
    """Niemutowalna migawka danych istotnych dla viewportu WebGL."""

    two_halves: bool
    shell_construction_mode: str
    shell_split_z: float
    preview_style: str
    body_color: tuple[float, float, float]
    lid_color: tuple[float, float, float]
    body_alpha: float
    lid_alpha: float


class UIStateManager:
    """Przechowuje stan runtime podglądu poza ApplicationControllerDelegatesMixin."""

    def __init__(self) -> None:
        self._preview_orchestrators: WeakKeyDictionary[Any, Any] = WeakKeyDictionary()
        self._preview_render_contexts: WeakKeyDictionary[Any, Any] = WeakKeyDictionary()
        self._preview_webgl_states: WeakKeyDictionary[Any, PreviewWebGLState] = WeakKeyDictionary()
        self._webgl_sync_handlers: WeakKeyDictionary[Any, Callable[..., Any]] = WeakKeyDictionary()

    @staticmethod
    def preview_geometry_drag_in_progress(app: Any) -> bool:
        return bool(getattr(app, "_preview_geometry_drag_in_progress", False))

    def get_preview_orchestrator(
        self,
        app: Any,
        factory: Callable[[Any], Any] | None = None,
    ) -> Any:
        orchestrator = self._preview_orchestrators.get(app)
        if orchestrator is None:
            if factory is None:
                from caselab_ui.preview.preview_orchestrator import PreviewOrchestrator
                factory = PreviewOrchestrator
            orchestrator = factory(app)
            self._preview_orchestrators[app] = orchestrator
        return orchestrator

    def set_preview_render_context(self, app: Any, context: Any) -> Any:
        self._preview_render_contexts[app] = context
        return context

    def get_preview_render_context(self, app: Any) -> Any:
        return self._preview_render_contexts.get(app)

    def capture_webgl_payload(self, app: Any, payload: dict[str, Any]) -> PreviewWebGLState:
        mode = str(payload.get("shell_construction_mode", "") or "").strip()
        mode_lower = mode.lower()
        two_halves = bool(payload.get("shell_two_halves", False)) or (
            "2 połówki" in mode_lower or "2 polowki" in mode_lower
        )
        try:
            split_z = float(payload.get("shell_split_z", payload.get("split_z", 0.0)) or 0.0)
        except (TypeError, ValueError):
            split_z = 0.0
        state = PreviewWebGLState(
            two_halves=two_halves,
            shell_construction_mode=mode,
            shell_split_z=split_z,
            preview_style=str(payload.get("scad_preview_style", "Techniczny kolorowy") or "Techniczny kolorowy"),
            body_color=(0.14, 0.42, 0.72),
            lid_color=(0.20, 0.52, 0.82),
            body_alpha=1.0,
            lid_alpha=1.0,
        )
        self._preview_webgl_states[app] = state
        return state

    def get_preview_webgl_state(self, app: Any) -> PreviewWebGLState | None:
        return self._preview_webgl_states.get(app)

    def register_webgl_sync_handler(self, app: Any, handler: Callable[..., Any]) -> None:
        self._webgl_sync_handlers[app] = handler

    def release(self, app: Any) -> None:
        """Zwalnia cały stan runtime UI powiązany z instancją aplikacji.

        R9.8A: WeakKeyDictionary nie wystarcza, jeśli wartość słownika trzyma
        bezpośrednią lub pośrednią silną referencję do klucza ``app``.
        Jawny teardown sprawia również, że zamknięcie GUI jest deterministyczne.

        Metoda jest idempotentna i może być bezpiecznie wywołana więcej niż raz.
        """
        self._preview_orchestrators.pop(app, None)
        self._preview_render_contexts.pop(app, None)
        self._preview_webgl_states.pop(app, None)
        self._webgl_sync_handlers.pop(app, None)

    def invoke_webgl_sync(self, app: Any, *, force: bool = False, request_exact: bool = False) -> Any:
        handler = self._webgl_sync_handlers.get(app)
        if handler is None:
            return False
        return handler(force=force, request_exact=request_exact)

    @staticmethod
    def record_full_redraw_completed(app: Any, source: str) -> Any:
        from caselab_ui.preview.partial_2d_drag_overlay import record_full_redraw_completed
        return record_full_redraw_completed(app, source)

    @staticmethod
    def record_suppressed_full_redraw(app: Any, source: str, *, hard_guard: bool) -> Any:
        from caselab_ui.preview.partial_2d_drag_overlay import record_suppressed_full_redraw
        return record_suppressed_full_redraw(app, source, hard_guard=hard_guard)


# R6.2 — gateway warstwy GUI do domeny/runtime i do zarejestrowanego I/O.
def domain_module(module_name: str) -> Any:
    from importlib import import_module
    return import_module(module_name)


def domain_symbol(module_name: str, symbol: str) -> Any:
    return getattr(domain_module(module_name), symbol)


def io_adapter() -> Any:
    from caselab_core.io_port import application_io
    return application_io


ui_state_manager = UIStateManager()
