"""R9.12: błędy z CaseLab3D_POMINIETE_WYJATKI.log (Windows, Python 3.14).

1. openscad_runtime: po wykryciu OpenSCAD wołano nieistniejące
   update_top_status() — pasek statusu nie odświeżał stanu OpenSCAD.
2. pasek statusu liczył skrót projektu przed zbudowaniem formularza
   (KeyError 'round_d').
3. preview_state_refresh: .get() na brakującej zmiennej ramki TFT.
4. dymki podpinane pod StringVar (krok snap) i Path (folder wyjściowy).
5. get_hole_group_id_for_index(None) przy braku zaznaczenia.
"""
from __future__ import annotations

import logging
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class OpenScadStatusTests(unittest.TestCase):
    def test_detected_openscad_refreshes_top_status_bar(self):
        from caselab_runtime.openscad_runtime import OpenScadRuntimeController

        calls = []

        class Var:
            def set(self, value):
                calls.append(("path", value))

        class Host:
            openscad_path_var = Var()

            def save_app_config(self):
                calls.append(("save_config",))

            def update_top_status_bar(self):
                calls.append(("status_bar",))

        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "openscad.exe"
            exe.write_bytes(b"")
            ctl = OpenScadRuntimeController(Host())
            # Zapis ścieżki do plików konfiguracji nie jest przedmiotem testu.
            with patch.object(OpenScadRuntimeController, "save_openscad_exe_path", lambda self, path: None):
                result = ctl.apply_detected_openscad_path(str(exe))
        self.assertEqual(result, str(exe))
        self.assertIn(("status_bar",), calls)


class StartupSwallowedExceptionTests(unittest.TestCase):
    """Start aplikacji nie może pomijać wyjątków w miejscach z logu Windows."""

    def test_startup_has_no_swallowed_exceptions_from_windows_log(self):
        try:
            import tkinter
            tkinter.Tk().destroy()
        except Exception as exc:  # pragma: no cover - zależne od środowiska
            self.skipTest(f"Tk niedostępny: {exc}")

        records = []

        class Collector(logging.Handler):
            def emit(self, record):
                records.append(record)

        handler = Collector(level=logging.DEBUG)
        logger = logging.getLogger("caselab.swallowed")
        old_level, old_propagate = logger.level, logger.propagate
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        logger.propagate = False
        saved = {}
        for name in ("caselab3d_config.json", "caselab3d_config.backup.json"):
            path = ROOT / name
            if path.is_file():
                saved[path] = path.read_bytes()
        try:
            from caselab_app import application

            app = application.CaseLabApp()
            try:
                app.withdraw()
                for _ in range(20):
                    app.update()
                app.get_hole_group_id_for_index(None)
            finally:
                app.destroy()
        finally:
            logger.removeHandler(handler)
            logger.setLevel(old_level)
            logger.propagate = old_propagate
            for path, data in saved.items():
                path.write_bytes(data)

        watched = {
            ("caselab.swallowed.caselab_runtime.project_templates_history", "KeyError"),
            ("caselab.swallowed.caselab_runtime.preview_state_refresh", "AttributeError"),
            ("caselab.swallowed.caselab_runtime.smart_tooltips", "AttributeError"),
            ("caselab.swallowed.caselab_ui.tabs.hardware_tabs", "TypeError"),
            # R9.12I: get_hole_group_id_for_index przeniesione do części compound_groups.
            ("caselab.swallowed.caselab_ui.tabs.hardware.compound_groups", "TypeError"),
            ("caselab.swallowed.caselab_runtime.openscad_runtime", "AttributeError"),
        }
        hits = [f"{r.name}:{r.lineno} {r.exc_info[0].__name__}: {r.exc_info[1]}"
                for r in records if r.exc_info and (r.name, r.exc_info[0].__name__) in watched]
        self.assertEqual(hits, [])

    def test_manual_tooltips_target_widgets_only(self):
        from caselab_runtime import smart_tooltips

        source = Path(smart_tooltips.__file__).read_text(encoding="utf-8")
        self.assertIn("'top_snap_step_combo': ('preview_snap_step', 'Krok snap')", source)
        self.assertIn("'output_dir_entry': ('output_dir', 'Folder wyjściowy')", source)
        self.assertNotIn("'preview_snap_step': ('preview_snap_step'", source)

        attached = []

        class Ctl(smart_tooltips.SmartTooltipsController):
            def __init__(self):
                pass

            def __getattr__(self, name):
                raise AttributeError(name)

        ctl = Ctl.__new__(Ctl)
        object.__setattr__(ctl, "attach_field_tooltip", lambda widget, text: attached.append(widget))
        object.__setattr__(ctl, "get_field_tooltip_text", lambda key, label: "tekst")
        with patch.object(Ctl, "__getattr__", lambda self, name: {"var_attr": object(), "path_attr": Path(".")}[name]):
            ctl.attach_tooltip_to_widget_attr("var_attr", "x")
            ctl.attach_tooltip_to_widget_attr("path_attr", "x")
        self.assertEqual(attached, [])


if __name__ == "__main__":
    unittest.main()


class ShellHalvesSyncTests(unittest.TestCase):
    """R9.12B (drugi log Windows): przełączenie na „2 połówki poziome”
    nie ustawiało wysokości połówek — kontroler wołał metodę aplikacji na sobie."""

    def test_switching_to_two_halves_sets_both_heights(self):
        try:
            import tkinter
            tkinter.Tk().destroy()
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"Tk niedostępny: {exc}")
        saved = {p: p.read_bytes() for p in (ROOT / "caselab3d_config.json", ROOT / "caselab3d_config.backup.json") if p.is_file()}
        records = []

        class Collector(logging.Handler):
            def emit(self, record):
                records.append(record)

        handler = Collector(level=logging.DEBUG)
        logger = logging.getLogger("caselab.swallowed")
        logger.addHandler(handler)
        old_level = logger.level
        logger.setLevel(logging.DEBUG)
        try:
            from caselab_app import application

            app = application.CaseLabApp()
            try:
                app.withdraw()
                app.update()
                app.set_entry_value("case_h", 40)
                app.set_entry_value("shell_split_z", 13)
                app.shell_construction_mode.set("2 połówki poziome")
                app.on_shell_construction_mode_changed()
                app.update()
                self.assertTrue(app.is_two_halves_mode())
                lower = app.get_entry_float("shell_split_z", -1)
                upper = app.get_entry_float("shell_upper_h", -1)
                self.assertAlmostEqual(lower + upper, 40.0, places=3)
                self.assertAlmostEqual(lower, 13.0, places=3)
            finally:
                app.destroy()
        finally:
            logger.removeHandler(handler)
            logger.setLevel(old_level)
            for path, data in saved.items():
                path.write_bytes(data)
        hits = [r for r in records if r.name.endswith(("shell_dimensions_sync", "caselab_app.application"))
                and r.exc_info and r.exc_info[0] is AttributeError]
        self.assertEqual(hits, [])


class ControllerSelfAttributeTests(unittest.TestCase):
    """Strażnik: metoda kontrolera nie czyta self.X, którego kontroler nie ma
    (atrybuty i metody aplikacji są dostępne przez self.app)."""

    def test_controllers_do_not_read_app_attributes_from_self(self):
        import ast

        problems = []
        for path in sorted((ROOT / "caselab_runtime").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for cls in (n for n in tree.body if isinstance(n, ast.ClassDef)):
                init = [f for f in cls.body if isinstance(f, ast.FunctionDef) and f.name == "__init__"]
                if not init or cls.bases and not all(isinstance(b, ast.Name) and b.id == "object" for b in cls.bases):
                    continue
                if not any(isinstance(n, ast.Attribute) and n.attr == "app" and isinstance(n.ctx, ast.Store)
                           for n in ast.walk(init[0])):
                    continue
                if any(isinstance(f, ast.FunctionDef) and f.name in ("__getattr__", "__getattribute__") for f in cls.body):
                    continue
                defined = {f.name for f in cls.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
                defined |= {t.id for a in cls.body if isinstance(a, ast.Assign) for t in a.targets if isinstance(t, ast.Name)}
                stored = {n.attr for n in ast.walk(cls) if isinstance(n, ast.Attribute)
                          and isinstance(n.value, ast.Name) and n.value.id == "self" and isinstance(n.ctx, ast.Store)}
                allowed = defined | stored | {"app", "__class__", "__dict__"}
                for node in ast.walk(cls):
                    if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                            and node.value.id == "self" and isinstance(node.ctx, ast.Load)
                            and node.attr not in allowed):
                        problems.append(f"{path.relative_to(ROOT)}:{node.lineno} {cls.name}.{node.attr}")
        self.assertEqual(problems, [])


class WebView2NoSynchronousCrossProcessCallsTests(unittest.TestCase):
    """R9.12C: „Fatal Python error: PyEval_RestoreThread … GIL is released”
    w embedded_webview2._embed (SetWindowPos z SWP_FRAMECHANGED, Windows,
    Python 3.14). Synchroniczne wywołania na oknie innego procesu blokują
    wątek Tk, a Windows dostarcza wtedy do Tk komunikaty, które wywołują
    callback Pythona przy zwolnionym GIL."""

    def test_embedding_uses_only_asynchronous_window_calls(self):
        import re

        text = (ROOT / "caselab_ui" / "embedded_webview2.py").read_text(encoding="utf-8")
        helper_start = text.index("def _show_window_async")
        helper_end = text.index("class EmbeddedWebViewer")
        body = text[:helper_start] + text[helper_end:]
        # Komentarze opisują problem; sprawdzamy tylko kod.
        body = "\n".join(line.split("#", 1)[0] for line in body.splitlines())
        forbidden = {
            "MoveWindow(": r"\.MoveWindow\(",
            "user32.SetWindowPos(": r"user32\.SetWindowPos\(",
            "ShowWindow(": r"\.ShowWindow\(",
            "UpdateWindow": r"UpdateWindow",
            "RDW_UPDATENOW": r"RDW_UPDATENOW",
        }
        found = {name: len(re.findall(pattern, body)) for name, pattern in forbidden.items()}
        self.assertEqual({k: v for k, v in found.items() if v}, {})

    def test_async_helpers_set_async_flag(self):
        from caselab_ui import embedded_webview2 as embed

        calls = []

        class Fake:
            def SetWindowPos(self, *args):
                calls.append(("pos", args))
                return 1

            def ShowWindowAsync(self, hwnd, cmd):
                calls.append(("show_async", hwnd, cmd))
                return 1

        with patch.object(embed, "_embedding_user32", return_value=Fake()):
            self.assertTrue(embed._move_window_async(5, 1, 2, 300, 200))
            self.assertTrue(embed._show_window_async(5, 0))
        pos = calls[0][1]
        self.assertEqual(pos[:6], (5, None, 1, 2, 300, 200))
        self.assertTrue(pos[6] & embed.SWP_ASYNCWINDOWPOS)
        self.assertEqual(calls[1], ("show_async", 5, 0))


class Mini3DBlankClassifierTests(unittest.TestCase):
    """R9.12D: oddalona scena na białym tle nie jest "pustym compositorem"."""

    def _classify(self, pixels):
        from caselab_ui.embedded_webview2 import classify_visual_samples
        return classify_visual_samples(pixels)

    def test_rendered_scene_with_mostly_white_background_is_not_blank(self):
        # Odtworzenie próbek z logu: 165 punktów, ~91.5% bieli, model niebieski
        # z cieniowaniem + szare krawędzie (q=9, span=94).
        white = [(255, 255, 255)] * 151
        model = [(40, 90, 200), (30, 70, 170), (60, 110, 220), (20, 50, 140),
                 (80, 130, 230), (200, 200, 200), (150, 150, 150), (100, 100, 100),
                 (40, 90, 200), (30, 70, 170), (60, 110, 220), (20, 50, 140),
                 (80, 130, 230), (200, 200, 200)]
        blank, detail = self._classify(white + model)
        self.assertFalse(blank, detail)

    def test_uniform_white_surface_is_blank(self):
        blank, _ = self._classify([(255, 255, 255)] * 165)
        self.assertTrue(blank)

    def test_uniform_black_surface_is_blank(self):
        blank, _ = self._classify([(0, 0, 0)] * 160 + [(3, 3, 3)] * 5)
        self.assertTrue(blank)

    def test_white_with_only_faint_noise_is_blank(self):
        pixels = [(255, 255, 255)] * 155 + [(240, 240, 240)] * 10
        blank, _ = self._classify(pixels)
        self.assertTrue(blank)

    def test_ordinary_scene_is_not_blank(self):
        pixels = [(230, 235, 240)] * 100 + [(40, 90, 200)] * 40 + [(90, 90, 90)] * 25
        blank, _ = self._classify(pixels)
        self.assertFalse(blank)


class SwallowedNoiseRegressionTests(unittest.TestCase):
    """R9.12D: źródła wpisów z logu Windows 19:26-19:27."""

    def test_setting_search_uses_existing_write_log(self):
        src = (ROOT / "caselab_runtime" / "app_status_search.py").read_text(encoding="utf-8")
        self.assertNotIn("log_message(", src)
        self.assertIn("self.write_log(", src)

    def test_widget_search_text_only_queries_existing_options(self):
        from caselab_runtime.app_ui_infrastructure import _impl__widget_search_text

        class _Frame:
            def keys(self):
                return ["borderwidth", "relief"]
            def cget(self, name):
                raise AssertionError(f"cget({name!r}) na widgecie bez tej opcji")
            def winfo_class(self):
                return "TFrame"

        host = types.SimpleNamespace(getvar=lambda name: "", entries={})
        with self.assertNoLogs("caselab.swallowed", level="DEBUG"):
            result = _impl__widget_search_text(host, _Frame())
        self.assertIsInstance(result, str)

    def test_wizard_cards_do_not_set_font_on_ttk_radiobutton(self):
        src = (ROOT / "caselab_ui" / "wizards" / "new_case_wizard_v2.py").read_text(encoding="utf-8")
        self.assertNotIn("widgets[1].configure(font=", src)
        self.assertIn("CaseLabWizardCardActive.TRadiobutton", src)


class Mini3DColdStartQuietTests(unittest.TestCase):
    """R9.12H: zimny start Mini3D nie jest "utratą okna" w logu watchdoga."""

    def _viewer(self, *, embedded_once, candidate=0):
        from unittest.mock import Mock
        from caselab_ui.embedded_webview2 import EmbeddedWebViewer
        v = EmbeddedWebViewer.__new__(EmbeddedWebViewer)
        v._destroyed = False
        v.hwnd = 0
        v.process = None
        v._lost_since = 0.0
        v._embedded_once = embedded_once
        v._restart_times = []
        v._find_replacement_window = Mock(return_value=candidate)
        v._adopt_or_embed = Mock()
        v._process_alive = Mock(return_value=False)
        v._record_health_event = Mock()
        v._notify_lost = Mock()
        v._schedule_health = Mock()
        v._restart_native = Mock(return_value=True)
        return v

    def _events(self, v):
        return [c.args[0] for c in v._record_health_event.call_args_list]

    def test_cold_start_without_window_is_silent(self):
        from unittest.mock import patch
        v = self._viewer(embedded_once=False)
        with patch("caselab_ui.embedded_webview2.os.name", "nt"):
            v.ensure_healthy()
        self.assertNotIn("hwnd_lost", self._events(v))
        v._notify_lost.assert_not_called()

    def test_cold_start_attach_is_silent(self):
        from unittest.mock import patch
        v = self._viewer(embedded_once=False, candidate=205382)
        with patch("caselab_ui.embedded_webview2.os.name", "nt"):
            self.assertTrue(v.ensure_healthy())
        self.assertEqual(self._events(v), [])

    def test_real_loss_after_embed_is_still_logged(self):
        from unittest.mock import patch
        v = self._viewer(embedded_once=True)
        with patch("caselab_ui.embedded_webview2.os.name", "nt"):
            v.ensure_healthy()
        self.assertIn("hwnd_lost", self._events(v))
        v._notify_lost.assert_called_once()


class Mini3DStartupLaunchGraceTests(unittest.TestCase):
    """R9.12J: watchdog nie restartuje Mini3D w trakcie sekwencji startu."""

    def _viewer(self, *, started_ago):
        import time
        from unittest.mock import Mock
        from caselab_ui.embedded_webview2 import EmbeddedWebViewer
        v = EmbeddedWebViewer.__new__(EmbeddedWebViewer)
        v._destroyed = False
        v.hwnd = 0
        v.process = None
        v._starting = True
        v._start_called_at = time.time() - started_ago
        v._lost_since = 0.0
        v._embedded_once = False
        v._restart_times = []
        v._find_replacement_window = Mock(return_value=0)
        v._adopt_or_embed = Mock()
        v._process_alive = Mock(return_value=False)
        v._record_health_event = Mock()
        v._notify_lost = Mock()
        v._schedule_health = Mock()
        v._restart_native = Mock(return_value=True)
        return v

    def test_waits_while_server_and_browser_are_starting(self):
        from unittest.mock import patch
        v = self._viewer(started_ago=2.0)
        with patch("caselab_ui.embedded_webview2.os.name", "nt"):
            self.assertFalse(v.ensure_healthy())
            v._lost_since = 0.0
            self.assertFalse(v.ensure_healthy())
        v._restart_native.assert_not_called()
        v._schedule_health.assert_called()

    def test_recovers_when_startup_hangs_too_long(self):
        from unittest.mock import patch
        v = self._viewer(started_ago=60.0)
        with patch("caselab_ui.embedded_webview2.os.name", "nt"), patch(
            "caselab_ui.embedded_webview2.time.time", side_effect=[1000.0, 1000.0, 1000.0, 1002.0, 1002.0, 1002.0]
        ):
            v._start_called_at = 900.0
            v.ensure_healthy()
            v.ensure_healthy()
        v._restart_native.assert_called()

    def test_manual_restart_is_never_blocked(self):
        from unittest.mock import patch
        v = self._viewer(started_ago=1.0)
        with patch("caselab_ui.embedded_webview2.os.name", "nt"):
            v.ensure_healthy(manual=True)
        v._restart_native.assert_called()
