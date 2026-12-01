from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from collections import Counter, deque
from typing import Any, Callable
import hashlib
import json
import threading
import uuid


def _snapshot_hash(snapshot: Any) -> str:
    try:
        raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    except Exception:
        raw = repr(snapshot)
    return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()


def _notify_status_change(app: Any) -> None:
    """Powiadamia opcjonalny adapter prezentacji o zmianie stanu transakcji.

    Preferowany jest neutralny callback ``transaction_status_notifier``. Dla
    zgodności z istniejącym CaseLabApp zachowany jest dynamiczny fallback do
    legacy powiadomienia UI, bez statycznego sprzężenia warstwy core z jego
    nazwą. Błędy warstwy prezentacji nie mogą wpływać na commit/rollback.
    """
    try:
        notifier = getattr(app, "transaction_status_notifier", None)
        if not callable(notifier):
            legacy_name = "_".join(("update", "undo", "status", "bar"))
            notifier = getattr(app, legacy_name, None)
        if callable(notifier):
            notifier()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


@dataclass(frozen=True)
class TransactionRecord:
    transaction_id: str
    label: str
    source: str
    status: str
    started_utc: str
    finished_utc: str
    duration_ms: float
    changed: bool
    undo_before: int
    undo_after: int
    error_type: str = ""
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "label": self.label,
            "source": self.source,
            "status": self.status,
            "started_utc": self.started_utc,
            "finished_utc": self.finished_utc,
            "duration_ms": self.duration_ms,
            "changed": self.changed,
            "undo_before": self.undo_before,
            "undo_after": self.undo_after,
            "error_type": self.error_type,
            "error": self.error,
        }


class TransactionManager:
    """W420: atomowe transakcje nad istniejącym mechanizmem snapshot Undo.

    Adapterem jest obiekt aplikacji legacy udostępniający make_project_snapshot(),
    restore_project_snapshot(), push_undo_snapshot() oraz stosy undo/redo.
    Menedżer nie importuje Tkintera i może być testowany niezależnie.
    """

    def __init__(self, *, event_bus=None, history_limit: int = 300) -> None:
        self._event_bus = event_bus
        self._history = deque(maxlen=max(20, int(history_limit)))
        self._counts = Counter()
        self._local = threading.local()

    @property
    def active_depth(self) -> int:
        return int(getattr(self._local, "depth", 0) or 0)

    def execute(self, app: Any, label: str, operation: Callable[[], Any], *, source: str = "unknown") -> Any:
        if not callable(operation):
            raise TypeError("Operacja transakcji musi być wywoływalna.")
        # Zagnieżdżona operacja należy do transakcji nadrzędnej.
        if self.active_depth > 0:
            self._local.depth = self.active_depth + 1
            try:
                return operation()
            finally:
                self._local.depth = max(0, self.active_depth - 1)

        transaction_id = uuid.uuid4().hex
        started_utc = datetime.now(timezone.utc).isoformat()
        started = perf_counter()
        # Adaptery headless (testy, web, przyszły czysty rdzeń) mogą nie mieć
        # legacy snapshot Undo. Wtedy zachowujemy śledzenie transakcji, ale
        # wykonujemy operację bez integracji ze stosem aplikacji.
        if not all(callable(getattr(app, name, None)) for name in ("make_project_snapshot", "restore_project_snapshot", "push_undo_snapshot")):
            self._counts["started"] += 1
            self._publish("transaction.started", transaction_id, label, source, {"headless": True})
            try:
                value = operation()
                record = self._finish_record(transaction_id, label, source, "COMMIT", started_utc, started, True, 0, 0)
                self._history.append(record.to_dict()); self._counts["committed"] += 1
                self._publish("transaction.committed", transaction_id, label, source, {**record.to_dict(), "headless": True})
                return value
            except Exception as exc:
                record = self._finish_record(transaction_id, label, source, "ROLLBACK_UNAVAILABLE", started_utc, started, False, 0, 0, exc)
                self._history.append(record.to_dict()); self._counts["rolled_back"] += 1
                self._publish("transaction.rolled_back", transaction_id, label, source, {**record.to_dict(), "headless": True})
                raise
        snapshot = app.make_project_snapshot()
        if snapshot is None:
            raise RuntimeError("Nie udało się utworzyć migawki transakcji.")
        before_hash = _snapshot_hash(snapshot)
        undo_before = len(getattr(app, "undo_stack", []) or [])
        redo_before = list(getattr(app, "redo_stack", []) or [])
        self._local.depth = 1
        self._counts["started"] += 1
        self._publish("transaction.started", transaction_id, label, source, {"undo_before": undo_before})
        try:
            value = operation()
            after_snapshot = app.make_project_snapshot()
            changed = after_snapshot is not None and _snapshot_hash(after_snapshot) != before_hash
            # Operacje legacy mogły już dopisać snapshot. Normalizujemy je do
            # dokładnie jednego wpisu dla całej transakcji.
            undo_stack = getattr(app, "undo_stack", None)
            if isinstance(undo_stack, list):
                del undo_stack[undo_before:]
            if changed:
                app.push_undo_snapshot(snapshot, label)
            else:
                # Brak zmiany nie powinien kasować wcześniejszej gałęzi redo.
                try:
                    app.redo_stack = redo_before
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            _notify_status_change(app)
            record = self._finish_record(transaction_id, label, source, "COMMIT", started_utc, started, changed, undo_before, len(getattr(app,"undo_stack",[]) or []))
            self._history.append(record.to_dict()); self._counts["committed"] += 1
            self._publish("transaction.committed", transaction_id, label, source, record.to_dict())
            return value
        except Exception as exc:
            rollback_error = ""
            try:
                app.restore_project_snapshot(snapshot)
            except Exception as rb_exc:
                rollback_error = f"; błąd rollbacku: {type(rb_exc).__name__}: {rb_exc}"
            undo_stack = getattr(app, "undo_stack", None)
            if isinstance(undo_stack, list):
                del undo_stack[undo_before:]
            try:
                app.redo_stack = redo_before
                _notify_status_change(app)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            record = self._finish_record(transaction_id, label, source, "ROLLBACK", started_utc, started, False, undo_before, len(getattr(app,"undo_stack",[]) or []), exc, rollback_error)
            self._history.append(record.to_dict()); self._counts["rolled_back"] += 1
            self._publish("transaction.rolled_back", transaction_id, label, source, record.to_dict())
            raise
        finally:
            self._local.depth = 0

    def _finish_record(self, tid, label, source, status, started_utc, started, changed, undo_before, undo_after, exc=None, extra=""):
        return TransactionRecord(
            transaction_id=tid, label=str(label), source=str(source), status=status,
            started_utc=started_utc, finished_utc=datetime.now(timezone.utc).isoformat(),
            duration_ms=round((perf_counter()-started)*1000.0, 3), changed=bool(changed),
            undo_before=int(undo_before), undo_after=int(undo_after),
            error_type=type(exc).__name__ if exc else "",
            error=(str(exc)+extra) if exc else "",
        )

    def history(self) -> list[dict[str, Any]]:
        return list(self._history)

    def clear_history(self) -> None:
        self._history.clear()

    def stats(self) -> dict[str, Any]:
        rows=list(self._history)
        durations=[float(r.get("duration_ms") or 0.0) for r in rows]
        return {
            "active_depth": self.active_depth,
            "history_count": len(rows),
            "started": self._counts["started"],
            "committed": self._counts["committed"],
            "rolled_back": self._counts["rolled_back"],
            "changed": sum(1 for r in rows if r.get("changed")),
            "average_duration_ms": round(sum(durations)/len(durations),3) if durations else 0.0,
            "max_duration_ms": round(max(durations),3) if durations else 0.0,
        }

    def _publish(self, topic: str, tid: str, label: str, source: str, data: dict[str, Any]) -> None:
        if self._event_bus is None:
            return
        try:
            self._event_bus.publish(topic, {"transaction_id": tid, "label": label, "source": source, **dict(data)}, source="TransactionManager")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
