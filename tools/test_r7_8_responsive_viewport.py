from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class ResponsiveViewportContractTests(unittest.TestCase):
    def test_hidpi_metrics_cap_pixel_ratio_and_preserve_css_aspect(self):
        helper = WEB / "viewport.js"
        self.assertTrue(helper.is_file(), "web/viewport.js must own the shared responsive viewport contract")
        script = r'''
const viewport=require(process.argv[1]);
const container={clientWidth:1280,clientHeight:720};
const canvas={clientWidth:640,clientHeight:480,style:{}};
const m=viewport.measure(container,canvas,2.75);
console.log(JSON.stringify(m));
'''
        cp = subprocess.run(
            ["node", "-e", script, str(helper)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        metrics = json.loads(cp.stdout.strip())
        self.assertEqual(metrics["cssWidth"], 1280)
        self.assertEqual(metrics["cssHeight"], 720)
        self.assertEqual(metrics["pixelRatio"], 2)
        self.assertEqual(metrics["pixelWidth"], 2560)
        self.assertEqual(metrics["pixelHeight"], 1440)
        self.assertAlmostEqual(metrics["aspect"], 1280 / 720, places=9)

    def test_live_and_stl_viewers_use_shared_resize_observer_and_current_aspect(self):
        live = (WEB / "live_viewer.js").read_text(encoding="utf-8")
        stl = (WEB / "stl_viewer.js").read_text(encoding="utf-8")
        for name, source in (("live_viewer.js", live), ("stl_viewer.js", stl)):
            with self.subTest(file=name):
                self.assertIn("CaseLabViewport.observe", source)
                self.assertIn("CaseLabViewport.measure", source)
                self.assertIn("viewportAspect", source)
                self.assertIn("resize(false)", source, "fit() must synchronize viewport before camera fitting")
                self.assertNotIn("const d=devicePixelRatio||1", source)

    def test_embedded_and_standalone_canvas_fill_their_containers(self):
        desktop = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        index = (WEB / "index.html").read_text(encoding="utf-8")
        style = (WEB / "style.css").read_text(encoding="utf-8")
        self.assertLess(desktop.index('src="viewport.js'), desktop.index('src="live_viewer.js'))
        self.assertLess(index.index('src="viewport.js'), index.index('src="live_viewer.js'))
        self.assertIn("overflow:hidden", desktop.replace(" ", ""))
        self.assertRegex(desktop.replace(" ", ""), r"canvas\{[^}]*display:block;[^}]*width:100%;[^}]*height:100%")
        compact = style.replace(" ", "").replace("\n", "")
        self.assertRegex(compact, r"#viewerWrap\{[^}]*overflow:hidden")
        self.assertRegex(compact, r"#viewer3d\{[^}]*width:100%;[^}]*height:100%;[^}]*display:block")

    def test_backend_command_and_event_gateway_regression_is_in_canonical_collection(self):
        self.assertTrue((ROOT / "tools" / "test_r7_3_event_gateway.py").is_file())
        pytest_ini = (ROOT / "pytest.ini").read_text(encoding="utf-8")
        self.assertIn("python_files = test_r*.py test_z*.py", pytest_ini)

    def test_modified_javascript_passes_node_syntax_check(self):
        for rel in ("viewport.js", "live_viewer.js", "stl_viewer.js", "app.js"):
            with self.subTest(file=rel):
                cp = subprocess.run(
                    ["node", "--check", str(WEB / rel)],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(cp.returncode, 0, cp.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
