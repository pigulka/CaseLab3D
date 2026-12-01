from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def text(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_root_is_mapped_invisibly_for_webview2_startup():
    src = text("caselab_app/application.py")
    assert 'self.attributes("-alpha", 0.0)' in src
    assert "self._startup_root_alpha_hidden = True" in src
    assert 'self.state("zoomed")' in src
    assert "self.deiconify()" in src


def test_root_is_revealed_only_in_finish_phase():
    src = text("caselab_app/application.py")
    start = src.index("def _finish_startup_reveal")
    finish = src[start:]
    assert 'self.attributes("-alpha", 1.0)' in finish
    assert 'self.state("zoomed")' in finish
    assert "splash.close()" in finish
    assert finish.index('self.attributes("-alpha", 1.0)') < finish.index("splash.close()")


def test_splash_is_compact_with_full_cover_fallback():
    src = text("caselab_ui/startup_splash.py")
    assert "self._full_cover = False" in src
    assert "def set_full_cover" in src
    assert "width = min(570" in src
    assert "height = min(280" in src
    assert "width = max(900, sw)" in src
    assert "height = max(650, sh)" in src


def test_alpha_fallback_uses_full_cover_before_reveal():
    src = text("caselab_app/application.py")
    assert "if not self._startup_root_alpha_hidden:" in src
    assert "self._startup_splash.set_full_cover(True)" in src
