from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import perf_counter
from typing import Any, Callable, Mapping
from uuid import uuid4
from collections import deque, Counter


@dataclass(frozen=True)
class CommandRequest:
    name: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    source: str = "unknown"
    request_id: str = field(default_factory=lambda: uuid4().hex)
    created_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class CommandResult:
    ok: bool
    name: str
    request_id: str
    value: Any = None
    error: str = ""
    error_type: str = ""
    duration_ms: float = 0.0
    source: str = "unknown"
    finished_utc: str = ""
    exception: BaseException | None = field(default=None, repr=False)

    def unwrap(self):
        if not self.ok:
            if self.exception is not None:
                raise self.exception
            raise CommandExecutionError(self)
        return self.value

    def to_dict(self, *, include_value: bool = False) -> dict[str, Any]:
        data = {
            "ok": self.ok, "name": self.name, "request_id": self.request_id,
            "error": self.error, "error_type": self.error_type,
            "duration_ms": self.duration_ms, "source": self.source,
            "finished_utc": self.finished_utc,
        }
        if include_value:
            data["value"] = self.value
        return data


class CommandExecutionError(RuntimeError):
    def __init__(self, result: CommandResult):
        self.result = result
        super().__init__(result.error or f"Komenda {result.name} nie powiodła się.")


class UnknownCommandError(KeyError):
    pass


def _summary(value: Any, depth: int = 0) -> Any:
    """Lekka, bezpieczna reprezentacja do historii — bez kodu SCAD i obiektów UI."""
    if depth > 2:
        return "…"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value if len(value) <= 160 else value[:157] + "…"
    if isinstance(value, Mapping):
        result = {}
        for index, (key, item) in enumerate(value.items()):
            if index >= 20:
                result["…"] = f"+{len(value)-20} pól"
                break
            key_s = str(key)
            if key_s in {"app", "code", "scad", "project"}:
                result[key_s] = f"<{type(item).__name__}>"
            else:
                result[key_s] = _summary(item, depth + 1)
        return result
    if isinstance(value, (list, tuple, set)):
        seq = list(value)
        return [_summary(item, depth + 1) for item in seq[:12]] + ([f"… +{len(seq)-12}"] if len(seq) > 12 else [])
    return f"<{type(value).__name__}>"


class CommandDispatcher:
    """W410: centralna warstwa wykonywania operacji aplikacji.

    Handler przyjmuje CommandRequest. Dispatcher gwarantuje wspólny wynik,
    pomiar czasu, historię, statystyki i zdarzenia started/completed/failed.
    """

    def __init__(self, *, event_bus=None, history_limit: int = 300) -> None:
        self._handlers: dict[str, Callable[[CommandRequest], Any]] = {}
        self._history = deque(maxlen=max(20, int(history_limit)))
        self._event_bus = event_bus
        self._counts = Counter()
        self._active: set[str] = set()

    def register(self, name: str, handler: Callable[[CommandRequest], Any], *, replace: bool = False) -> None:
        name = str(name).strip()
        if not name:
            raise ValueError("Nazwa komendy nie może być pusta.")
        if name in self._handlers and not replace:
            raise ValueError(f"Komenda jest już zarejestrowana: {name}")
        if not callable(handler):
            raise TypeError("Handler komendy musi być wywoływalny.")
        self._handlers[name] = handler

    def names(self) -> list[str]:
        return sorted(self._handlers)

    def execute(self, name: str, payload: Mapping[str, Any] | None = None, *, source: str = "unknown") -> CommandResult:
        if name not in self._handlers:
            raise UnknownCommandError(name)
        request = CommandRequest(name=name, payload=dict(payload or {}), source=source)
        started = perf_counter()
        self._active.add(request.request_id)
        self._counts["requested"] += 1
        self._publish("command.started", request, {"payload": _summary(request.payload)})
        try:
            value = self._handlers[name](request)
            result = CommandResult(True, name, request.request_id, value=value, source=source)
            self._counts["completed"] += 1
            self._counts[f"ok:{name}"] += 1
        except Exception as exc:
            result = CommandResult(False, name, request.request_id, error=str(exc), error_type=type(exc).__name__, source=source, exception=exc)
            self._counts["failed"] += 1
            self._counts[f"failed:{name}"] += 1
        finally:
            result.duration_ms = round((perf_counter() - started) * 1000.0, 3)
            result.finished_utc = datetime.now(timezone.utc).isoformat()
            self._active.discard(request.request_id)
            self._history.append({
                **result.to_dict(),
                "payload": _summary(request.payload),
                "value": _summary(result.value) if result.ok else None,
            })
        topic = "command.completed" if result.ok else "command.failed"
        self._publish(topic, request, result.to_dict())
        return result

    def execute_or_raise(self, name: str, payload: Mapping[str, Any] | None = None, *, source: str = "unknown"):
        return self.execute(name, payload, source=source).unwrap()

    def history(self) -> list[dict[str, Any]]:
        return list(self._history)

    def clear_history(self) -> None:
        self._history.clear()

    def stats(self) -> dict[str, Any]:
        durations = [float(row.get("duration_ms") or 0.0) for row in self._history]
        return {
            "registered": len(self._handlers),
            "commands": self.names(),
            "active": len(self._active),
            "history_count": len(self._history),
            "requested": self._counts["requested"],
            "completed": self._counts["completed"],
            "failed": self._counts["failed"],
            "average_duration_ms": round(sum(durations) / len(durations), 3) if durations else 0.0,
            "max_duration_ms": round(max(durations), 3) if durations else 0.0,
        }

    def _publish(self, topic: str, request: CommandRequest, data: Mapping[str, Any]) -> None:
        if self._event_bus is None:
            return
        try:
            self._event_bus.publish(topic, {"command": request.name, "request_id": request.request_id, "source": request.source, **dict(data)}, source="CommandDispatcher")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
