from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class WebGLCompatibilityTests(unittest.TestCase):
    def test_safe_context_uses_primary_profile_then_no_msaa_fallback(self):
        helper = WEB / "webgl_context.js"
        self.assertTrue(helper.exists(), "R7.8h requires shared webgl_context.js helper")
        script = r'''
const api=require(process.argv[1]);
const calls=[];
const fakeGL={tag:'fallback-gl'};
const canvas={
  getContext(type, attrs){
    calls.push({type, attrs:Object.assign({}, attrs)});
    if(calls.length===1) return null; // primary MSAA profile rejected
    if(type==='webgl') return fakeGL;
    return null;
  }
};
const result=api.createContext(canvas);
console.log(JSON.stringify({calls, profile:result.profile, ok:result.gl===fakeGL}));
'''
        cp = subprocess.run(
            ["node", "-e", script, str(helper)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        result = json.loads(cp.stdout.strip())
        self.assertTrue(result["ok"])
        self.assertEqual(result["profile"], "compat-no-msaa")
        self.assertGreaterEqual(len(result["calls"]), 2)

        primary = result["calls"][0]
        self.assertEqual(primary["type"], "webgl")
        self.assertTrue(primary["attrs"]["antialias"])
        self.assertFalse(primary["attrs"]["alpha"])
        self.assertTrue(primary["attrs"]["depth"])
        self.assertFalse(primary["attrs"]["stencil"])
        self.assertEqual(primary["attrs"]["powerPreference"], "default")
        self.assertFalse(primary["attrs"]["failIfMajorPerformanceCaveat"])
        self.assertTrue(primary["attrs"]["preserveDrawingBuffer"])

        fallback = result["calls"][1]
        self.assertEqual(fallback["type"], "webgl")
        self.assertFalse(fallback["attrs"]["antialias"])
        self.assertFalse(fallback["attrs"]["alpha"])
        self.assertTrue(fallback["attrs"]["depth"])
        self.assertFalse(fallback["attrs"]["stencil"])
        self.assertFalse(fallback["attrs"]["failIfMajorPerformanceCaveat"])
        self.assertTrue(fallback["attrs"]["preserveDrawingBuffer"])
        self.assertNotIn("powerPreference", fallback["attrs"])

    def test_live_and_stl_viewers_use_shared_context_factory_and_restore_resources(self):
        live = (WEB / "live_viewer.js").read_text(encoding="utf-8")
        stl = (WEB / "stl_viewer.js").read_text(encoding="utf-8")
        for source, name in ((live, "live"), (stl, "stl")):
            self.assertIn("CaseLabWebGL.createContext(this.canvas)", source, name)
            self.assertIn("webglcontextlost", source, name)
            self.assertIn("webglcontextrestored", source, name)
            self.assertIn("_restoreContextResources", source, name)
        self.assertIn("this._lastProjectData", live)
        self.assertIn("this.lastBuildSignature=''", live)
        self.assertIn("bufferData", stl)

    def test_live_rebuild_defers_gpu_uploads_while_context_is_lost(self):
        live = (WEB / "live_viewer.js").read_text(encoding="utf-8")
        self.assertIn("if(this.contextLost||(this.gl&&typeof this.gl.isContextLost==='function'&&this.gl.isContextLost()))return;", live)

    def test_desktop_fast_and_exact_viewers_keep_separate_canvases_and_contexts(self):
        html = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        self.assertIn('<canvas id="viewer"></canvas>', html)
        self.assertIn('<canvas id="exactViewer" class="exact-canvas"></canvas>', html)
        self.assertIn('new CaseLabLiveViewer($("viewer")', html)
        self.assertIn('new CaseLabSTLViewer($("exactViewer")', html)
        import re
        m = re.search(r'live_viewer\.js\?v=R7\.8[h-z]', html)
        self.assertIsNotNone(m)
        self.assertLess(html.index('webgl_context.js?v=R7.8h'), m.start())
        self.assertLess(html.index('webgl_context.js?v=R7.8h'), html.index('stl_viewer.js?v=R7.8h'))

    def test_r7_8h_helper_is_loaded_before_live_viewer_in_web_app(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertIn('webgl_context.js?v=R7.8h', html)
        import re
        m = re.search(r'live_viewer\.js\?v=R7\.8[h-z]', html)
        self.assertIsNotNone(m)
        self.assertLess(html.index('webgl_context.js?v=R7.8h'), m.start())


if __name__ == "__main__":
    unittest.main(verbosity=2)
