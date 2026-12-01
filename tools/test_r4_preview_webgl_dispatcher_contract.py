from __future__ import annotations
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXPECTED_PREVIEW_EVENTS = {
    "preview.schedule_2d",
    "preview.draw_2d",
    "preview.request_2d",
    "preview.schedule_webgl",
    "preview.draw_3d",
    "preview.sync_webgl_now",
}

class R4PreviewWebGLDispatcherContractTests(unittest.TestCase):
    def test_dispatcher_exposes_named_preview_routes(self):
        from caselab_app.ui_event_dispatcher import UIEventDispatcher
        dispatcher = UIEventDispatcher()
        self.assertTrue(EXPECTED_PREVIEW_EVENTS.issubset(set(dispatcher.preview_event_names())))

    def test_ui_state_manager_owns_orchestrator_render_context_and_webgl_state(self):
        from caselab_app.ui_state_manager import UIStateManager
        class App: pass
        app = App(); state = UIStateManager()
        marker = object(); payload = {"shell_construction_mode": "2 połówki poziome", "shell_split_z": 18.3, "scad_preview_style": "Półprzezroczysty"}
        state.set_preview_render_context(app, marker)
        snapshot = state.capture_webgl_payload(app, payload)
        self.assertIs(state.get_preview_render_context(app), marker)
        self.assertTrue(snapshot.two_halves)
        self.assertEqual(snapshot.shell_split_z, 18.3)
        self.assertEqual(snapshot.preview_style, "Półprzezroczysty")
        self.assertEqual(snapshot.body_color, (0.14, 0.42, 0.72))
        self.assertEqual(snapshot.lid_color, (0.20, 0.52, 0.82))
        self.assertEqual(snapshot.body_alpha, 1.0)
        self.assertEqual(snapshot.lid_alpha, 1.0)
        self.assertFalse(hasattr(app, "_last_preview_render_context"))

    def test_draw_preview_never_calls_private_webgl_scheduler_directly(self):
        path = ROOT / "caselab_runtime" / "preview_state_refresh.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_impl_draw_preview")
        direct = [n for n in ast.walk(fn) if isinstance(n, ast.Name) and n.id == "_impl_schedule_desktop_web_sync"]
        self.assertEqual(direct, [], "draw_preview must cross the public dispatcher boundary for WebGL sync")

    def test_embedded_webview_does_not_call_raw_sync_function(self):
        path = ROOT / "caselab_ui" / "embedded_webview2.py"
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = []
        calls = []
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module == "caselab_ui.desktop_web_viewer":
                imported.extend(a.name for a in n.names)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "sync_desktop_web_viewer":
                calls.append(n.lineno)
        self.assertNotIn("sync_desktop_web_viewer", imported)
        self.assertEqual(calls, [])

    def test_desktop_viewer_helpers_reenter_dispatcher_for_refresh_requests(self):
        path = ROOT / "caselab_ui" / "desktop_web_viewer.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name in ("request_exact_mini3d_refresh", "open_desktop_web_viewer"):
            fn = funcs[name]
            raw_calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "sync_desktop_web_viewer"]
            self.assertEqual(raw_calls, [], f"{name} bypasses UIEventDispatcher")

if __name__ == "__main__":
    unittest.main(verbosity=2)
