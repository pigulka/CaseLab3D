from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def text(path):
    return (ROOT / path).read_text(encoding='utf-8')


def test_single_startup_splash_hides_root_until_bootstrap():
    src = text('caselab_app/application.py')
    assert 'self.withdraw()' in src
    assert 'StartupSplash(self' in src
    assert 'self.deiconify()' in src
    assert '_poll_startup_reveal' in src


def test_splash_has_one_full_cover_toplevel_not_second_workspace_frame():
    src = text('caselab_ui/startup_splash.py')
    assert 'tk.Toplevel(master)' in src
    assert 'self.window.geometry' in src
    assert 'card.place(relx=0.5, rely=0.5' in src
    assert 'ttk.Progressbar' in src


def test_bootstrap_reports_real_phases():
    src = text('caselab_runtime/app_bootstrap_workspace.py')
    assert 'Wczytywanie konfiguracji' in src
    assert 'Budowanie paneli i narzędzi' in src
    assert 'Stabilizacja układu' in src


def test_mini3d_ready_controls_reveal_and_timeout_exists():
    app_src = text('caselab_app/application.py')
    mini_src = text('caselab_ui/mini_3d_preview.py')
    assert '_startup_mini3d_ready = True' in mini_src
    assert '_startup_mini3d_failed' in app_src
    assert 'reveal_timeout = max(7.0, viewer_timeout + 0.75)' in app_src
    assert 'elapsed >= reveal_timeout' in app_src
    assert 'mini_ready or mini_failed or elapsed >= reveal_timeout' in app_src


def test_no_duplicate_startup_splash_implementation():
    app_src = text('caselab_app/application.py')
    # one construction site only; the splash module owns the UI itself
    assert app_src.count('StartupSplash(self') == 1
