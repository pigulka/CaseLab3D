"""Centralny scheduler renderowania podglądu — CaseLab 3D W340 / R1.3."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from collections import Counter
import time
from typing import Any, Callable, Protocol


class PreviewEventLoop(Protocol):
    """Neutralny kontrakt pętli zdarzeń używany przez PreviewScheduler.

    Implementacja może opierać się na Tkinterze, asyncio lub dowolnym innym
    mechanizmie, ale caselab_core zna wyłącznie te trzy operacje.
    """

    def call_later(self, delay_ms: int, callback: Callable[[], Any]) -> Any:
        """Zaplanuj callback i zwróć uchwyt pozwalający go anulować."""
        ...

    def cancel_call(self, handle: Any) -> None:
        """Anuluj wcześniej zaplanowany callback."""
        ...

    def is_alive(self) -> bool:
        """Zwróć False, gdy właściciel pętli nie może już renderować."""
        ...


class PreviewScheduler:
    """Łączy wiele żądań w jeden bezpieczny render niezależnie od UI."""

    def __init__(
        self,
        event_loop: PreviewEventLoop,
        render_callback: Callable[[], Any],
        delay_ms: int = 28,
        preview_cache: Any = None,
    ):
        self.event_loop = event_loop
        self.render_callback = render_callback
        self.delay_ms = max(0, int(delay_ms))
        self.preview_cache = preview_cache
        self._scheduled_handle = None
        self._rendering = False
        self._rerun_requested = False
        self._pending_reasons: set[str] = set()
        self._reason_counts: Counter[str] = Counter()
        self.reset_stats()

    def request(self, reason: str = "unspecified") -> None:
        reason = str(reason or "unspecified")
        self._requests += 1
        self._reason_counts[reason] += 1
        if self._rendering:
            self._rerun_requested = True
            self._pending_reasons.add(reason)
            self._coalesced += 1
            return
        self._pending_reasons.add(reason)
        if self._scheduled_handle is not None:
            self._coalesced += 1
            return
        try:
            self._scheduled_handle = self.event_loop.call_later(self.delay_ms, self._run)
        except Exception:
            self._scheduled_handle = None
            self.flush(reason)

    def flush(self, reason: str = "forced") -> Any:
        reason = str(reason or "forced")
        self._requests += 1
        self._reason_counts[reason] += 1
        if self._scheduled_handle is not None:
            try:
                self.event_loop.cancel_call(self._scheduled_handle)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._scheduled_handle = None
        self._pending_reasons.add(reason)
        if self._rendering:
            self._rerun_requested = True
            self._coalesced += 1
            return None
        return self._run()

    def _run(self) -> Any:
        self._scheduled_handle = None
        if self._rendering:
            self._rerun_requested = True
            self._coalesced += 1
            return None
        try:
            if not self.event_loop.is_alive():
                return None
        except Exception:
            return None

        reasons = tuple(sorted(self._pending_reasons)) or ("unspecified",)
        self._pending_reasons.clear()
        cache_decision = None
        if self.preview_cache is not None:
            cache_decision = self.preview_cache.decide(reasons, force=False)
            if not cache_decision.render:
                self._cache_skips += 1
                return None

        self._rendering = True
        started = time.perf_counter()
        result = None
        try:
            result = self.render_callback()
            if self.preview_cache is not None:
                self.preview_cache.mark_rendered(getattr(cache_decision, "fingerprint", None))
            return result
        except Exception:
            self._errors += 1
            raise
        finally:
            elapsed = (time.perf_counter() - started) * 1000.0
            self._renders += 1
            self._total_render_ms += elapsed
            self._last_render_ms = elapsed
            self._max_render_ms = max(self._max_render_ms, elapsed)
            self._rendering = False
            if self._rerun_requested or self._pending_reasons:
                self._rerun_requested = False
                if self._scheduled_handle is None:
                    try:
                        self._scheduled_handle = self.event_loop.call_later(self.delay_ms, self._run)
                    except Exception:
                        self._scheduled_handle = None

    def cancel(self) -> None:
        if self._scheduled_handle is not None:
            try:
                self.event_loop.cancel_call(self._scheduled_handle)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._scheduled_handle = None
        self._pending_reasons.clear()
        self._rerun_requested = False

    def get_stats(self) -> dict[str, Any]:
        average = self._total_render_ms / self._renders if self._renders else 0.0
        return {
            "requests": self._requests,
            "renders": self._renders,
            "coalesced": self._coalesced,
            "errors": self._errors,
            "rendering": self._rendering,
            "pending": bool(self._scheduled_handle is not None or self._pending_reasons),
            "average_render_ms": average,
            "last_render_ms": self._last_render_ms,
            "max_render_ms": self._max_render_ms,
            "reasons": self._reason_counts.most_common(30),
            "cache_skips": self._cache_skips,
            "cache": self.preview_cache.get_stats() if self.preview_cache is not None else {},
        }

    def reset_stats(self) -> None:
        self._requests = 0
        self._renders = 0
        self._coalesced = 0
        self._errors = 0
        self._total_render_ms = 0.0
        self._last_render_ms = 0.0
        self._max_render_ms = 0.0
        self._cache_skips = 0
        self._reason_counts = Counter()
