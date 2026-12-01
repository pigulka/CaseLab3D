from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "web" / "desktop_viewer.html"
GUARD = ROOT / "web" / "mini3d_print_guard.js"
NATIVE = ROOT / "caselab_ui" / "embedded_webview2.py"


class Mini3DPrintGuardContract(unittest.TestCase):
    def test_guard_script_exists_and_loads_before_viewer(self):
        self.assertTrue(GUARD.exists(), "R9.0-015 requires dedicated Mini3D print guard")
        html = HTML.read_text(encoding="utf-8")
        guard_pos = html.find("mini3d_print_guard.js")
        viewer_pos = html.find('<script src="live_viewer.js' )
        self.assertGreaterEqual(guard_pos, 0)
        self.assertGreater(viewer_pos, guard_pos, "print guard must load before Mini3D viewer code")

    def test_guard_blocks_ctrl_p_and_meta_p(self):
        source = GUARD.read_text(encoding="utf-8")
        self.assertIn('key === "p"', source)
        self.assertIn("event.ctrlKey || event.metaKey", source)
        self.assertIn("event.preventDefault()", source)
        self.assertIn("event.stopImmediatePropagation()", source)
        self.assertIn('addEventListener("keydown"', source)

    def test_guard_disables_context_menu_and_window_print(self):
        source = GUARD.read_text(encoding="utf-8")
        self.assertIn('addEventListener("contextmenu"', source)
        self.assertIn("window.print", source)
        self.assertIn("blockPrintRequest", source)

    def test_beforeprint_marks_session_for_native_recovery(self):
        source = GUARD.read_text(encoding="utf-8")
        self.assertIn('addEventListener("beforeprint"', source)
        self.assertIn("print=blocked", source)
        self.assertIn("embed_id", source)

    def test_native_watchdog_immediately_recovers_print_preview_marker(self):
        source = NATIVE.read_text(encoding="utf-8")
        self.assertIn("def _print_preview_trap_detected", source)
        self.assertIn('"print=blocked"', source)
        health_pos = source.find("def _health_check")
        marker_pos = source.find("_print_preview_trap_detected", health_pos)
        identity_pos = source.find("_viewer_identity_ok(identity_title)", health_pos)
        self.assertGreater(marker_pos, health_pos)
        self.assertGreater(identity_pos, marker_pos, "print trap recovery must run before ordinary identity grace")
        self.assertIn('self._restart_native("zablokowany Print Preview Mini3D"', source[marker_pos:identity_pos])


if __name__ == "__main__":
    unittest.main()
