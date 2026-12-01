from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ProjectEventBridgeStats:
    received: int = 0
    flushes: int = 0
    preview_requests: int = 0
    validation_invalidations: int = 0
    refreshed_collections: dict[str, int] = field(default_factory=dict)


class ProjectEventBridge:
    """Łączy zdarzenia zmian modelu z lekkimi aktualizacjami desktopowego UI.

    Rdzeń publikuje ``project.model.changed``. Most nie wykonuje ciężkiej pracy
    bezpośrednio w callbacku magistrali: zbiera kolekcje i planuje jeden flush
    przez ``after_idle``. Dzięki temu operacja grupowa nie powoduje serii
    kosztownych odświeżeń podglądu i drzew elementów.
    """

    TOPIC = "project.model.changed"

    def __init__(self, event_bus: Any, app: Any) -> None:
        self.event_bus = event_bus
        self.app = app
        self.stats = ProjectEventBridgeStats()
        self._pending_collections: set[str] = set()
        self._pending_operations: list[str] = []
        self._scheduled = False
        self._closed = False
        self._idle_handle: Any = None
        self._token = event_bus.subscribe(self.TOPIC, self._on_model_changed, weak=False)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.event_bus.unsubscribe(self._token)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        idle_handle = self._idle_handle
        self._idle_handle = None
        if idle_handle is not None:
            cancel = getattr(self.app, "after_cancel", None)
            if callable(cancel):
                try:
                    cancel(idle_handle)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._pending_collections.clear()
        self._pending_operations.clear()
        self._scheduled = False

    def _on_model_changed(self, event: Any) -> None:
        if self._closed:
            return
        payload = dict(getattr(event, "payload", {}) or {})
        collection = str(payload.get("collection") or "project")
        operation = str(payload.get("operation") or "changed")
        self.stats.received += 1
        self._pending_collections.add(collection)
        self._pending_operations.append(operation)
        self._invalidate_validation(payload)
        if self._scheduled:
            return
        self._scheduled = True
        after_idle = getattr(self.app, "after_idle", None)
        try:
            if callable(after_idle):
                self._idle_handle = after_idle(self.flush)
            else:
                self.flush()
        except Exception:
            # R9.8B: jeżeli Tk nie zdoła zaplanować callbacku, most nie może
            # pozostać permanentnie w stanie ``_scheduled = True``.
            # Bufory pending pozostają nienaruszone, więc następne zdarzenie
            # może ponowić scheduling i obsłużyć również wcześniejszą zmianę.
            self._scheduled = False
            raise

    def _invalidate_validation(self, payload: dict[str, Any]) -> None:
        cache = getattr(self.app, "_last_geometry_validation_cache", None)
        if not isinstance(cache, dict):
            return
        cache["invalidated"] = True
        cache["invalidated_reason"] = "project.model.changed"
        cache["invalidated_collection"] = str(payload.get("collection") or "project")
        cache["invalidated_revision"] = payload.get("revision_after")
        self.stats.validation_invalidations += 1

    def flush(self) -> None:
        self._idle_handle = None
        if self._closed:
            return
        collections = set(self._pending_collections)
        operations = list(self._pending_operations)
        self._pending_collections.clear()
        self._pending_operations.clear()
        self._scheduled = False
        if not collections:
            return

        self.stats.flushes += 1
        self._refresh_collections(collections)

        update_status = getattr(self.app, "update_top_status_bar", None)
        if callable(update_status):
            update_status()

        request_preview = getattr(self.app, "request_preview_refresh", None)
        if callable(request_preview):
            reason = "model:" + ",".join(sorted(collections))
            request_preview(reason=reason)
            self.stats.preview_requests += 1

        status_var = getattr(self.app, "top_status_hint_var", None)
        if status_var is not None and hasattr(status_var, "set"):
            operation = operations[-1] if operations else "changed"
            status_var.set(f"Zmieniono model: {operation} ({', '.join(sorted(collections))})")

    def _refresh_collections(self, collections: set[str]) -> None:
        refreshers = {
            "holes": "refresh_holes_tree",
            "texts": "refresh_texts_tree",
        }
        for collection in sorted(collections):
            method_name = refreshers.get(collection)
            method = getattr(self.app, method_name, None) if method_name else None
            if callable(method):
                method()
                self.stats.refreshed_collections[collection] = (
                    self.stats.refreshed_collections.get(collection, 0) + 1
                )
