from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class HiddenCanvasVisibilityRegressionTests(unittest.TestCase):
    def test_apply_canvas_preserves_intentionally_hidden_canvas(self):
        helper = WEB / "viewport.js"
        script = r'''
const viewport=require(process.argv[1]);
const canvas={
  width:300,
  height:150,
  style:{display:'none',width:'',height:''}
};
const metrics={pixelWidth:960,pixelHeight:720};
const changed=viewport.applyCanvas(canvas,metrics);
console.log(JSON.stringify({changed,width:canvas.width,height:canvas.height,style:canvas.style}));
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
        self.assertTrue(result["changed"])
        self.assertEqual(result["width"], 960)
        self.assertEqual(result["height"], 720)
        self.assertEqual(
            result["style"]["display"],
            "none",
            "viewport resize must not make the hidden exactViewer canvas visible over the FAST canvas",
        )

    def test_viewport_cache_buster_forces_corrected_helper(self):
        desktop = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        index = (WEB / "index.html").read_text(encoding="utf-8")
        import re
        self.assertRegex(desktop, r'src="viewport\.js\?v=R7\.8[f-z]"')
        self.assertRegex(index, r'src="viewport\.js\?v=R7\.8[f-z]"')


if __name__ == "__main__":
    unittest.main(verbosity=2)
