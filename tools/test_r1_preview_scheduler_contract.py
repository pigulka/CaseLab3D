"""R1.3.1 — Safety-Net kontraktu caselab_core.preview_scheduler.

Test działa bez prawdziwego Tkintera. FakeWidget implementuje wyłącznie
minimalny kontrakt widżetu Tkintera: after(), after_cancel() oraz
winfo_exists(). W R1.3 FakeWidget jest opakowany prawdziwym adapterem UI,
a sam PreviewScheduler widzi już wyłącznie neutralny kontrakt pętli zdarzeń.

Celem jest zamrożenie zachowania R1.2 przed wydzieleniem adaptera pętli
zdarzeń w R1.3. Kod produkcyjny nie jest tutaj modyfikowany.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any, Callable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.preview_cache import PreviewCache
from caselab_core.preview_scheduler import PreviewScheduler
from caselab_ui.preview_event_loop_adapter import TkPreviewEventLoopAdapter


class FakeWidget:
    """Deterministyczny zamiennik minimalnego API timera Tkintera."""

    def __init__(self) -> None:
        self.exists = True
        self.after_calls: list[tuple[int, str]] = []
        self.after_cancel_calls: list[str] = []
        self._next_id = 1
        self._callbacks: dict[str, Callable[[], Any]] = {}
        self._cancelled: set[str] = set()

    def after(self, delay_ms: int, callback: Callable[[], Any]) -> str:
        token = f"after-{self._next_id}"
        self._next_id += 1
        self.after_calls.append((int(delay_ms), token))
        self._callbacks[token] = callback
        return token

    def after_cancel(self, token: str) -> None:
        self.after_cancel_calls.append(token)
        self._cancelled.add(token)

    def winfo_exists(self) -> bool:
        return bool(self.exists)

    @property
    def pending_tokens(self) -> list[str]:
        return [
            token
            for token in self._callbacks
            if token not in self._cancelled
        ]

    def fire_next(self) -> Any:
        """Uruchamia dokładnie jeden najstarszy nieanulowany callback."""
        for token in list(self._callbacks):
            callback = self._callbacks.pop(token)
            if token in self._cancelled:
                self._cancelled.remove(token)
                continue
            return callback()
        raise AssertionError("FakeWidget: brak oczekującego callbacku")

    def fire_all(self, *, limit: int = 100) -> None:
        """Uruchamia wszystkie oczekujące callbacki, z ochroną przed pętlą."""
        fired = 0
        while self.pending_tokens:
            if fired >= limit:
                raise AssertionError("FakeWidget: przekroczono limit callbacków")
            self.fire_next()
            fired += 1


class PreviewSchedulerContractTests(unittest.TestCase):
    def test_multiple_requests_are_coalesced_into_one_render(self) -> None:
        widget = FakeWidget()
        renders: list[str] = []

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(
            event_loop=event_loop,
            render_callback=lambda: renders.append("render"),
            delay_ms=28,
        )

        scheduler.request("model.changed")
        scheduler.request("selection.changed")
        scheduler.request("model.changed")

        self.assertEqual(len(widget.after_calls), 1)
        self.assertEqual(len(widget.pending_tokens), 1)

        before = scheduler.get_stats()
        self.assertEqual(before["requests"], 3)
        self.assertEqual(before["renders"], 0)
        self.assertEqual(before["coalesced"], 2)
        self.assertTrue(before["pending"])
        self.assertEqual(
            dict(before["reasons"]),
            {
                "model.changed": 2,
                "selection.changed": 1,
            },
        )

        widget.fire_next()

        after = scheduler.get_stats()
        self.assertEqual(renders, ["render"])
        self.assertEqual(after["renders"], 1)
        self.assertFalse(after["pending"])
        self.assertEqual(after["coalesced"], 2)

    def test_flush_cancels_pending_timer_and_renders_immediately(self) -> None:
        widget = FakeWidget()
        renders: list[str] = []

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(
            event_loop=event_loop,
            render_callback=lambda: renders.append("render") or "render-result",
            delay_ms=28,
        )

        scheduler.request("queued")
        scheduled_token = widget.pending_tokens[0]

        result = scheduler.flush("forced")

        self.assertEqual(result, "render-result")
        self.assertEqual(widget.after_cancel_calls, [scheduled_token])
        self.assertEqual(renders, ["render"])
        self.assertEqual(widget.pending_tokens, [])

        stats = scheduler.get_stats()
        self.assertEqual(stats["requests"], 2)
        self.assertEqual(stats["renders"], 1)
        self.assertFalse(stats["pending"])
        self.assertEqual(
            dict(stats["reasons"]),
            {
                "queued": 1,
                "forced": 1,
            },
        )

    def test_cancel_cancels_pending_callback_without_rendering(self) -> None:
        widget = FakeWidget()
        renders: list[str] = []

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(
            event_loop=event_loop,
            render_callback=lambda: renders.append("render"),
            delay_ms=28,
        )

        scheduler.request("queued")
        scheduled_token = widget.pending_tokens[0]

        scheduler.cancel()
        widget.fire_all()

        self.assertEqual(widget.after_cancel_calls, [scheduled_token])
        self.assertEqual(renders, [])

        stats = scheduler.get_stats()
        self.assertEqual(stats["requests"], 1)
        self.assertEqual(stats["renders"], 0)
        self.assertFalse(stats["pending"])

    def test_request_during_render_is_deferred_without_recursion(self) -> None:
        widget = FakeWidget()
        call_depth = 0
        max_depth = 0
        renders: list[int] = []
        scheduler: PreviewScheduler

        def render() -> None:
            nonlocal call_depth, max_depth
            call_depth += 1
            max_depth = max(max_depth, call_depth)
            try:
                renders.append(len(renders) + 1)
                if len(renders) == 1:
                    scheduler.request("during-render")
            finally:
                call_depth -= 1

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(event_loop=event_loop, render_callback=render, delay_ms=28)
        scheduler.request("initial")

        # Pierwszy callback wykonuje pierwszy render. Żądanie z wnętrza renderu
        # nie może wejść rekurencyjnie — ma tylko zaplanować drugi przebieg.
        widget.fire_next()

        self.assertEqual(renders, [1])
        self.assertEqual(max_depth, 1)
        self.assertEqual(len(widget.pending_tokens), 1)

        mid = scheduler.get_stats()
        self.assertEqual(mid["requests"], 2)
        self.assertEqual(mid["renders"], 1)
        self.assertEqual(mid["coalesced"], 1)
        self.assertTrue(mid["pending"])

        widget.fire_next()

        final = scheduler.get_stats()
        self.assertEqual(renders, [1, 2])
        self.assertEqual(max_depth, 1)
        self.assertEqual(final["renders"], 2)
        self.assertEqual(final["coalesced"], 1)
        self.assertFalse(final["pending"])
        self.assertEqual(
            dict(final["reasons"]),
            {
                "initial": 1,
                "during-render": 1,
            },
        )

    def test_missing_widget_skips_render(self) -> None:
        widget = FakeWidget()
        widget.exists = False
        renders: list[str] = []

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(
            event_loop=event_loop,
            render_callback=lambda: renders.append("render"),
            delay_ms=28,
        )

        scheduler.request("widget-gone")
        widget.fire_next()

        self.assertEqual(renders, [])
        stats = scheduler.get_stats()
        self.assertEqual(stats["requests"], 1)
        self.assertEqual(stats["renders"], 0)
        self.assertEqual(stats["errors"], 0)

    def test_render_callback_error_is_counted_and_reraised(self) -> None:
        widget = FakeWidget()

        def render() -> None:
            raise RuntimeError("synthetic render failure")

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(event_loop=event_loop, render_callback=render, delay_ms=28)
        scheduler.request("failing-render")

        with self.assertRaisesRegex(RuntimeError, "synthetic render failure"):
            widget.fire_next()

        stats = scheduler.get_stats()
        self.assertEqual(stats["requests"], 1)
        self.assertEqual(stats["errors"], 1)
        # Obecny kontrakt R1.2 liczy próbę renderu także wtedy,
        # gdy callback zakończył się wyjątkiem.
        self.assertEqual(stats["renders"], 1)
        self.assertFalse(stats["rendering"])

    def test_preview_cache_skips_unchanged_second_render(self) -> None:
        widget = FakeWidget()
        snapshot = {"revision": 1, "geometry": [1, 2, 3]}
        cache = PreviewCache(lambda: snapshot)
        renders: list[str] = []

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(
            event_loop=event_loop,
            render_callback=lambda: renders.append("render"),
            delay_ms=28,
            preview_cache=cache,
        )

        scheduler.request("model.changed")
        widget.fire_next()

        scheduler.request("model.changed")
        widget.fire_next()

        self.assertEqual(renders, ["render"])

        stats = scheduler.get_stats()
        self.assertEqual(stats["requests"], 2)
        self.assertEqual(stats["renders"], 1)
        self.assertEqual(stats["cache_skips"], 1)

        cache_stats = stats["cache"]
        self.assertEqual(cache_stats["checks"], 2)
        self.assertEqual(cache_stats["hits"], 1)
        self.assertEqual(cache_stats["misses"], 1)
        self.assertEqual(cache_stats["renders"], 1)

    def test_reset_stats_zeros_counters_without_changing_configuration(self) -> None:
        widget = FakeWidget()
        cache = PreviewCache(lambda: {"revision": 1})
        render_callback = lambda: None

        event_loop = TkPreviewEventLoopAdapter(widget)
        scheduler = PreviewScheduler(
            event_loop=event_loop,
            render_callback=render_callback,
            delay_ms=37,
            preview_cache=cache,
        )

        scheduler.request("before-reset")
        widget.fire_next()

        before = scheduler.get_stats()
        self.assertEqual(before["requests"], 1)
        self.assertEqual(before["renders"], 1)

        scheduler.reset_stats()

        after = scheduler.get_stats()
        self.assertEqual(after["requests"], 0)
        self.assertEqual(after["renders"], 0)
        self.assertEqual(after["coalesced"], 0)
        self.assertEqual(after["errors"], 0)
        self.assertEqual(after["cache_skips"], 0)
        self.assertEqual(after["average_render_ms"], 0.0)
        self.assertEqual(after["last_render_ms"], 0.0)
        self.assertEqual(after["max_render_ms"], 0.0)
        self.assertEqual(after["reasons"], [])

        self.assertIs(scheduler.event_loop, event_loop)
        self.assertIs(event_loop.widget, widget)
        self.assertIs(scheduler.render_callback, render_callback)
        self.assertIs(scheduler.preview_cache, cache)
        self.assertEqual(scheduler.delay_ms, 37)


if __name__ == "__main__":
    unittest.main(verbosity=2)
