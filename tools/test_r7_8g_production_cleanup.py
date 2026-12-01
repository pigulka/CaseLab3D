from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class ProductionCleanupTests(unittest.TestCase):
    def test_temporary_render_diagnostics_are_not_shipped_in_viewer_page(self):
        html = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        self.assertNotIn('id="renderDiag"', html)
        self.assertNotIn(".render-diag", html)
        self.assertNotIn("refreshRenderDiagnostics", html)
        self.assertNotIn("renderDiagnostics(revision)", html)

    def test_framebuffer_probe_and_debug_draw_instrumentation_are_removed(self):
        js = (WEB / "live_viewer.js").read_text(encoding="utf-8")
        for marker in (
            "_probeFramebuffer(",
            "_classifyFramebufferPixels(",
            "renderDiagnostics(",
            "readPixels(",
            "lastFramebufferProbe",
            "drawFrameCount",
            "lastDrawCalls",
            "lastDrawVertices",
            "lastGLError",
            "lastCenterNdc",
            "programLinked",
            "lineProgramLinked",
        ):
            self.assertNotIn(marker, js, marker)

    def test_r7_8g_or_newer_cachebuster_is_shared_by_both_viewer_pages(self):
        desktop = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        index = (WEB / "index.html").read_text(encoding="utf-8")
        import re
        self.assertRegex(desktop, r'src="live_viewer\.js\?v=R7\.8[g-z]"')
        self.assertRegex(index, r'src="live_viewer\.js\?v=R7\.8[g-z]"')
        self.assertIn('src="viewport.js?v=R7.8g"', desktop)
        self.assertIn('src="viewport.js?v=R7.8g"', index)

    def test_r7_8f_hidden_canvas_fix_remains_present(self):
        viewport = (WEB / "viewport.js").read_text(encoding="utf-8")
        self.assertNotIn("canvas.style.display", viewport)
        html = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        self.assertIn(".exact-canvas{display:none}", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
