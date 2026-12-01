from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
ReactiveUiStats = _domain_symbol("caselab_core.reactive_events", "ReactiveUiStats")


class ReactiveUiBridge:
    """W450: translates domain/UI events into a single preview scheduler subscriber.

    Existing Tk callbacks may continue calling compatibility methods, but they no
    longer know the preview scheduler directly. The EventBus becomes the only
    routing point for preview refresh requests.
    """

    PREVIEW_REQUEST = "ui.preview.request"
    PARAM_CHANGED = "project.param.changed"
    HOLES_CHANGED = "project.holes.changed"
    SELECTION_CHANGED = "ui.selection.changed"

    def __init__(self, event_bus: Any, preview_scheduler: Any) -> None:
        self.event_bus = event_bus
        self.preview_scheduler = preview_scheduler
        self.stats = ReactiveUiStats()
        self._tokens = [
            event_bus.subscribe(self.PREVIEW_REQUEST, self._on_preview_request, weak=False),
            event_bus.subscribe(self.PARAM_CHANGED, self._on_param_changed, weak=False),
            event_bus.subscribe(self.HOLES_CHANGED, self._on_holes_changed, weak=False),
            event_bus.subscribe(self.SELECTION_CHANGED, self._on_selection_changed, weak=False),
        ]

    def close(self) -> None:
        for token in list(self._tokens):
            try:
                self.event_bus.unsubscribe(token)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._tokens.clear()

    def request_preview(self, *, reason: str = "ui_change", delay: int = 28, live: bool = True, immediate: bool = False, source: str = "ui") -> Any:
        return self.event_bus.publish(self.PREVIEW_REQUEST, {
            "reason": str(reason or "ui_change"),
            "delay": max(1, int(delay)),
            "live": bool(live),
            "immediate": bool(immediate),
        }, source=source)

    def publish_param_changed(self, key: str = "", value: Any = None, *, source: str = "ui") -> Any:
        return self.event_bus.publish(self.PARAM_CHANGED, {"key": str(key or ""), "value": value}, source=source)

    def publish_holes_changed(self, action: str = "changed", count: int | None = None, *, source: str = "ui") -> Any:
        payload={"action": str(action or "changed")}
        if count is not None: payload["count"] = int(count)
        return self.event_bus.publish(self.HOLES_CHANGED, payload, source=source)

    def publish_selection_changed(self, kind: str = "", identifier: Any = None, *, source: str = "ui") -> Any:
        return self.event_bus.publish(self.SELECTION_CHANGED, {"kind": str(kind or ""), "identifier": identifier}, source=source)

    def _schedule(self, event: Any, fallback_reason: str) -> Any:
        payload=dict(getattr(event, "payload", {}) or {})
        reason=str(payload.get("reason") or fallback_reason)
        immediate=bool(payload.get("immediate", False))
        if immediate:
            self.stats.preview_immediate += 1
            return self.preview_scheduler.flush(reason=reason)
        self.stats.preview_requests += 1
        # PreviewScheduler already coalesces requests. Delay remains diagnostic
        # metadata for now; one scheduler policy avoids many competing timers.
        return self.preview_scheduler.request(reason=reason)

    def _on_preview_request(self, event: Any) -> Any:
        return self._schedule(event, "ui.preview.request")

    def _on_param_changed(self, event: Any) -> Any:
        self.stats.param_changes += 1
        payload=dict(getattr(event, "payload", {}) or {})
        key=str(payload.get("key") or "parameter")
        return self.request_preview(reason=f"param:{key}", source="ReactiveUiBridge")

    def _on_holes_changed(self, event: Any) -> Any:
        self.stats.holes_changes += 1
        payload=dict(getattr(event, "payload", {}) or {})
        action=str(payload.get("action") or "changed")
        return self.request_preview(reason=f"holes:{action}", source="ReactiveUiBridge")

    def _on_selection_changed(self, event: Any) -> Any:
        self.stats.selection_changes += 1
        return self.request_preview(reason="selection.changed", source="ReactiveUiBridge")

    def snapshot(self) -> dict[str, int]:
        return {
            "preview_requests": self.stats.preview_requests,
            "preview_immediate": self.stats.preview_immediate,
            "param_changes": self.stats.param_changes,
            "holes_changes": self.stats.holes_changes,
            "selection_changes": self.stats.selection_changes,
        }
