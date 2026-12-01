from __future__ import annotations

import time
from types import SimpleNamespace
from pathlib import Path

from caselab_ui.embedded_webview2 import EmbeddedWebViewer

ROOT = Path(__file__).resolve().parents[1]


def text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_cold_start_has_dedicated_attach_retry_interval():
    assert EmbeddedWebViewer.ATTACH_RETRY_MS == 90
    src = text("caselab_ui/embedded_webview2.py")
    assert "R9.5B" in src


def test_ready_top_level_window_is_quarantined_before_setparent():
    src = text("caselab_ui/embedded_webview2.py")
    start = src.index("def _quarantine_startup_window")
    end = src.index("def _schedule_poll", start)
    block = src[start:end]
    assert "SW_HIDE = 0" in block
    # R9.12C: ukrycie bez czekania na wątek Chromium (ShowWindowAsync).
    assert "_show_window_async(candidate, SW_HIDE)" in block
    poll = src[src.index("def _poll_window"):src.index("def _find_viewer_window")]
    assert "self._quarantine_startup_window(hwnd)" in poll
    assert poll.index("self._quarantine_startup_window(hwnd)") < poll.index("self._adopt_or_embed(hwnd)")


def test_first_embed_exception_retries_instead_of_immediate_fail():
    src = text("caselab_ui/embedded_webview2.py")
    poll = src[src.index("def _poll_window"):src.index("def _find_viewer_window")]
    assert '"startup_embed_retry"' in poll
    assert "self._schedule_poll(self.ATTACH_RETRY_MS)" in poll
    assert 'self._fail(f"Nie udało się osadzić okna WebGL: {exc}")' not in poll


def test_pending_hwnd_is_reused_without_searching_for_another_window():
    viewer = object.__new__(EmbeddedWebViewer)
    viewer._destroyed = False
    viewer._poll_after = None
    viewer._health_after = None
    viewer._deadline = time.time() + 5.0
    viewer._pending_embed_hwnd = 0
    viewer._embed_attempt_count = 0
    viewer._last_embed_error = ""
    viewer._recovering = False
    viewer.hwnd = 0
    calls = {"find": 0, "embed": 0, "mark": 0, "record": 0}
    delays = []

    viewer.app = SimpleNamespace(after=lambda *_args, **_kwargs: 1)
    viewer._is_window_valid = lambda hwnd=None: bool(hwnd)
    viewer._window_title = lambda hwnd=None: "token gl=ready scene=ready frame=1 hb=3"
    viewer._startup_mark = lambda *_args, **_kwargs: calls.__setitem__("mark", calls["mark"] + 1)
    viewer._record_health_event = lambda *_args, **_kwargs: calls.__setitem__("record", calls["record"] + 1)
    viewer._schedule_poll = lambda delay=None: delays.append(delay)
    viewer._quarantine_startup_window = lambda hwnd: setattr(viewer, "_pending_embed_hwnd", int(hwnd))
    viewer._find_replacement_window = lambda: (calls.__setitem__("find", calls["find"] + 1) or 321)

    def embed(hwnd):
        calls["embed"] += 1
        if calls["embed"] == 1:
            raise OSError("transient SetParent")

    viewer._adopt_or_embed = embed

    viewer._poll_window()
    assert viewer._pending_embed_hwnd == 321
    assert calls["find"] == 1
    assert calls["embed"] == 1
    assert delays == [EmbeddedWebViewer.ATTACH_RETRY_MS]

    viewer._poll_window()
    assert calls["find"] == 1, "second attempt must reuse the same quarantined HWND"
    assert calls["embed"] == 2
    assert viewer._pending_embed_hwnd == 0
    assert viewer._embed_attempt_count == 0
    assert viewer._last_embed_error == ""


def test_transient_embed_failure_records_attempt_and_error_until_success():
    viewer = object.__new__(EmbeddedWebViewer)
    viewer._destroyed = False
    viewer._poll_after = None
    viewer._health_after = None
    viewer._deadline = time.time() + 5.0
    viewer._pending_embed_hwnd = 777
    viewer._embed_attempt_count = 2
    viewer._last_embed_error = "old"
    viewer._recovering = False
    viewer.hwnd = 0
    events = []
    viewer.app = SimpleNamespace(after=lambda *_args, **_kwargs: 1)
    viewer._is_window_valid = lambda hwnd=None: bool(hwnd)
    viewer._record_health_event = lambda event, detail="": events.append((event, detail))
    viewer._schedule_poll = lambda delay=None: None
    viewer._adopt_or_embed = lambda hwnd: (_ for _ in ()).throw(OSError("FRAMECHANGED busy"))
    viewer._find_replacement_window = lambda: 0

    viewer._poll_window()
    assert viewer._embed_attempt_count == 3
    assert viewer._last_embed_error == "FRAMECHANGED busy"
    assert events and events[-1][0] == "startup_embed_retry"
    assert "attempt=3" in events[-1][1]


def test_successful_adoption_and_stop_clear_pending_cold_start_state():
    src = text("caselab_ui/embedded_webview2.py")
    adopt = src[src.index("def _adopt_or_embed"):src.index("def _terminate_native_for_restart")]
    assert "self._pending_embed_hwnd = 0" in adopt
    assert "self._embed_attempt_count = 0" in adopt
    assert 'self._last_embed_error = ""' in adopt
    stop = src[src.index("def stop(self)"):src.index("def _host_is_visible")]
    assert "self._pending_embed_hwnd = 0" in stop
    assert "self._embed_attempt_count = 0" in stop
    assert 'self._last_embed_error = ""' in stop


def test_cold_start_parks_technical_window_offscreen_without_hiding_it():
    src = text("caselab_ui/embedded_webview2.py")
    start = src.index("def _park_cold_start_window")
    end = src.index("def _pending_embed_window", start)
    block = src[start:end]
    assert "-32000, -32000" in block
    assert "_set_window_pos_async" in block  # R9.12C: SetWindowPos z SWP_ASYNCWINDOWPOS
    assert "ShowWindow(" not in block and "_show_window_async(" not in block
    poll = src[src.index("def _poll_window"):src.index("def _find_viewer_window")]
    assert "self._park_cold_start_window()" in poll


def test_startup_reveal_waits_past_native_viewer_deadline():
    app = text("caselab_app/application.py")
    block = app[app.index("def _poll_startup_reveal"):app.index("def _finish_startup_reveal")]
    assert 'viewer = getattr(self, "embedded_mini_3d_viewer", None)' in block
    assert 'viewer_timeout = float(getattr(viewer, "START_TIMEOUT_S", 10.0) or 10.0)' in block
    assert "reveal_timeout = max(7.0, viewer_timeout + 0.75)" in block
    assert "elapsed >= reveal_timeout" in block
