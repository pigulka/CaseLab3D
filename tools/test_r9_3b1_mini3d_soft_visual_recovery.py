"""R9.3B1 — pojedynczy przejściowy blank Mini3D nie może reparentować Chromium."""
from caselab_ui.embedded_webview2 import EmbeddedWebViewer


def _viewer():
    w = EmbeddedWebViewer.__new__(EmbeddedWebViewer)
    events, actions, scheduled = [], [], []
    w._visual_blank_count = 0
    w._visual_next_probe_at = 0.0
    w._visual_last_detail = ""
    w._visual_recovery_due_at = 0.0
    w.hwnd = 123
    w._record_health_event = lambda event, detail="": events.append((event, str(detail)))
    w._notify_lost = lambda message: actions.append(("notify", message))
    w._embed = lambda hwnd: actions.append(("embed", hwnd))
    w.restore = lambda: actions.append(("restore", None))
    w.resize = lambda **kw: actions.append(("resize", kw))
    w._force_repaint = lambda: actions.append(("repaint", None))
    w.fit = lambda: actions.append(("fit", None))
    w.reload = lambda: actions.append(("reload", None))
    w._restart_native = lambda reason, **kw: actions.append(("restart", reason)) or True
    w._schedule_health = lambda delay=None: scheduled.append(delay)
    return w, events, actions, scheduled


def test_first_blank_is_soft_repaint_only():
    w, events, actions, scheduled = _viewer()
    w._recover_visual_surface("white=0.95 transient")
    assert w._visual_blank_count == 1
    assert any(a[0] == "repaint" for a in actions)
    assert any(a[0] == "fit" for a in actions)
    assert not any(a[0] == "embed" for a in actions)
    assert not any(a[0] == "reload" for a in actions)
    assert not any(a[0] == "restart" for a in actions)
    assert scheduled[-1] == w.VISUAL_SOFT_REPAINT_DELAY_MS
    assert any(e[0] == "visual_soft_repaint" for e in events)


def test_persistent_blank_escalates_after_soft_stage():
    w, events, actions, scheduled = _viewer()
    w._recover_visual_surface("blank1")
    w._visual_surface_probe = lambda: (True, "blank2")
    w._visual_recovery_due_at = 0.0
    assert w._continue_visual_recovery() is True
    assert w._visual_blank_count == 2
    assert any(a[0] == "embed" for a in actions)


def test_recovered_frame_cancels_escalation():
    w, events, actions, scheduled = _viewer()
    w._recover_visual_surface("blank1")
    w._visual_surface_probe = lambda: (False, "model visible")
    w._visual_recovery_due_at = 0.0
    assert w._continue_visual_recovery() is True
    assert w._visual_blank_count == 0
    assert not any(a[0] == "embed" for a in actions)
    assert any(e[0] == "visual_recovered" for e in events)
