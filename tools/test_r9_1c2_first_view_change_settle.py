from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def text(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_startup_reveal_schedules_two_mini3d_settle_pulses():
    src = text("caselab_app/application.py")
    finish = src[src.index("def _finish_startup_reveal"):src.index("def positive_number")]
    assert "viewer.refresh_after_parent_reveal()" in finish
    assert "self.after(70, _settle_startup_mini3d)" in finish
    assert "self.after(260, _settle_startup_mini3d)" in finish
    assert finish.index('self.attributes("-alpha", 1.0)') < finish.index("viewer.refresh_after_parent_reveal()")


def test_embedded_viewer_reveal_refresh_is_non_mutating_surface_wakeup():
    src = text("caselab_ui/embedded_webview2.py")
    start = src.index("def refresh_after_parent_reveal")
    end = src.index("def restore_tk_focus_if_unowned", start)
    method = src[start:end]
    assert "self.resize(force=True)" in method
    assert "self._force_repaint()" in method
    assert "self.fit()" in method
    assert "sync_desktop_web_viewer" not in method
    assert "reload(" not in method
    assert "start(" not in method


def test_existing_b12_atomic_reveal_contract_is_preserved():
    src = text("caselab_app/application.py")
    finish = src[src.index("def _finish_startup_reveal"):src.index("def positive_number")]
    assert 'self.attributes("-alpha", 1.0)' in finish
    assert "splash.close()" in finish
    assert finish.index('self.attributes("-alpha", 1.0)') < finish.index("splash.close()")
