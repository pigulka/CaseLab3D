from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import RLock
from time import perf_counter
from typing import Any, Callable
import itertools
import traceback
import weakref


@dataclass(frozen=True)
class AppEvent:
    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    source: str = ""
    sequence: int = 0
    created_utc: str = ""


@dataclass(frozen=True)
class SubscriptionToken:
    topic: str
    identifier: int


class EventBus:
    """W390: synchroniczna, bezpieczna magistrala zdarzeń domenowych.

    Obsługuje temat dokładny i wildcard ``*``. Wyjątek pojedynczego odbiorcy
    jest rejestrowany i nie przerywa pozostałych subskrypcji.
    """

    def __init__(self, history_limit: int = 300) -> None:
        self._lock = RLock()
        self._subs: dict[str, dict[int, Any]] = defaultdict(dict)
        self._ids = itertools.count(1)
        self._sequences = itertools.count(1)
        self._history = deque(maxlen=max(10, int(history_limit)))
        self._errors = deque(maxlen=100)
        self._published = 0
        self._delivered = 0

    def subscribe(self, topic: str, callback: Callable[[AppEvent], Any], *, weak: bool = True) -> SubscriptionToken:
        if not callable(callback):
            raise TypeError("callback musi być wywoływalny")
        topic = str(topic or "").strip()
        if not topic:
            raise ValueError("topic nie może być pusty")
        ident = next(self._ids)
        stored: Any = callback
        if weak:
            try:
                stored = weakref.WeakMethod(callback) if getattr(callback, "__self__", None) is not None else weakref.ref(callback)
            except TypeError:
                stored = callback
        with self._lock:
            self._subs[topic][ident] = stored
        return SubscriptionToken(topic, ident)

    def unsubscribe(self, token: SubscriptionToken) -> bool:
        with self._lock:
            bucket = self._subs.get(token.topic)
            if not bucket or token.identifier not in bucket:
                return False
            del bucket[token.identifier]
            if not bucket:
                self._subs.pop(token.topic, None)
            return True

    def publish(self, topic: str, payload: dict[str, Any] | None = None, *, source: str = "") -> AppEvent:
        topic = str(topic or "").strip()
        if not topic:
            raise ValueError("topic nie może być pusty")
        event = AppEvent(
            topic=topic, payload=dict(payload or {}), source=str(source or ""),
            sequence=next(self._sequences),
            created_utc=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        )
        with self._lock:
            self._published += 1
            self._history.append(event)
            targets = list(self._subs.get(topic, {}).items()) + list(self._subs.get("*", {}).items())
        dead=[]
        for ident, stored in targets:
            callback = stored() if isinstance(stored, (weakref.ReferenceType, weakref.WeakMethod)) else stored
            if callback is None:
                dead.append(ident); continue
            started=perf_counter()
            try:
                callback(event)
                with self._lock: self._delivered += 1
            except Exception as exc:
                # R9.8D: zachowujemy pełny kontekst awarii subskrybenta bez
                # przerywania dostarczania zdarzenia do pozostałych odbiorców.
                # Wpis pozostaje kompatybilny wstecznie (sequence/topic/error/
                # duration_ms), a dodatkowe pola zwiększają obserwowalność.
                callback_name = getattr(callback, "__qualname__", None) or getattr(callback, "__name__", None)
                if callback_name:
                    callback_module = getattr(callback, "__module__", "")
                    callback_repr = f"{callback_module}.{callback_name}" if callback_module else str(callback_name)
                else:
                    callback_repr = repr(callback)

                error_entry = {
                    "sequence": event.sequence,
                    "topic": topic,
                    "event_name": event.topic,
                    "source": event.source,
                    "callback": callback_repr,
                    "error": repr(exc),
                    "traceback": traceback.format_exc(),
                    "duration_ms": (perf_counter() - started) * 1000.0,
                }
                with self._lock:
                    self._errors.append(error_entry)
        if dead:
            with self._lock:
                for bucket in self._subs.values():
                    for ident in dead: bucket.pop(ident, None)
        return event

    def history(self, limit: int | None = None) -> list[AppEvent]:
        with self._lock:
            values=list(self._history)
        return values[-int(limit):] if limit else values

    def clear_history(self) -> None:
        with self._lock:
            self._history.clear(); self._errors.clear()

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "published": self._published, "delivered": self._delivered,
                "history_count": len(self._history), "error_count": len(self._errors),
                "subscriptions": {topic: len(bucket) for topic, bucket in self._subs.items()},
                "errors": list(self._errors),
            }
