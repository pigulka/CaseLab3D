"""Jawna szyna zdarzeń UI/kontrolerów CaseLab 3D."""

from __future__ import annotations

from typing import Any

from caselab_app.ui_state_manager import ui_state_manager


_PREVIEW_CONTROLLER_ROUTES = {
    "preview.schedule_2d": ("_get_preview_state_refresh_controller", "schedule_preview_update"),
    "preview.draw_2d": ("_get_preview_state_refresh_controller", "draw_preview"),
    "preview.request_2d": ("_get_preview_state_refresh_controller", "request_preview_refresh"),
    "preview.schedule_webgl": ("_get_preview_state_refresh_controller", "schedule_desktop_web_sync"),
    "preview.draw_3d": ("_get_preview_tools_overlays_controller", "draw_preview_3d"),
}


class UIEventDispatcher:
    """Stateless dispatcher zachowujący historyczne kontrakty delegatów."""

    def dispatch(
        self,
        app: Any,
        controller_provider_name: str,
        method_name: str,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        provider = getattr(app, controller_provider_name)
        controller = provider()
        method = getattr(controller, method_name)
        return method(*args, **kwargs)

    def preview_event_names(self) -> tuple[str, ...]:
        return tuple(sorted((*_PREVIEW_CONTROLLER_ROUTES.keys(), "preview.sync_webgl_now")))

    def dispatch_preview(self, app: Any, event_name: str, *args: Any, **kwargs: Any) -> Any:
        if event_name == "preview.sync_webgl_now":
            return ui_state_manager.invoke_webgl_sync(app, **kwargs)
        try:
            provider_name, method_name = _PREVIEW_CONTROLLER_ROUTES[event_name]
        except KeyError as exc:
            raise ValueError(f"Nieznane zdarzenie preview: {event_name}") from exc
        return self.dispatch(app, provider_name, method_name, *args, **kwargs)


ui_event_dispatcher = UIEventDispatcher()
