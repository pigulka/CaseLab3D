from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class MultiStageViewportFitTests(unittest.TestCase):
    def test_live_viewer_refits_again_when_viewport_changes_after_first_recovery(self):
        """Startup can pass through several transient sizes before the final panel size."""
        script = r'''
const fs=require('fs');
const vm=require('vm');
const source=fs.readFileSync(process.argv[1],'utf8')+'\nglobalThis.CaseLabLiveViewer=CaseLabLiveViewer;';
vm.runInThisContext(source,{filename:'live_viewer.js'});
const v=Object.create(CaseLabLiveViewer.prototype);
v.bounds={W:80,L:120,H:30};
v.viewportMetrics={cssWidth:1,cssHeight:500,aspect:0.002,pixelWidth:1,pixelHeight:500,pixelRatio:1};
v._fitViewportCssSize=[1,500];
v._viewportRefitPending=true;
const sizes=[[4,500],[640,480],[640,480]];
let index=0,fits=0,draws=0;
v.resize=function(redraw=true){
  const [w,h]=sizes[Math.min(index++,sizes.length-1)];
  this.viewportMetrics={cssWidth:w,cssHeight:h,aspect:w/h,pixelWidth:w,pixelHeight:h,pixelRatio:1};
  this.viewportAspect=w/h;
  return true;
};
v.fit=function(){fits++;this._viewportRefitPending=false;this._fitViewportCssSize=[this.viewportMetrics.cssWidth,this.viewportMetrics.cssHeight]};
v.draw=function(){draws++};
v._handleViewportResize(); // 1x500 -> 4x500: still transient
v._handleViewportResize(); // 4x500 -> 640x480: final useful viewport
v._handleViewportResize(); // unchanged: no redundant fit
console.log(JSON.stringify({fits,draws,size:v._fitViewportCssSize}));
'''
        cp = subprocess.run(
            ["node", "-e", script, str(WEB / "live_viewer.js")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        data = json.loads(cp.stdout.strip())
        self.assertEqual(data["fits"], 2, data)
        self.assertEqual(data["size"], [640, 480], data)

    def test_r7_8c_or_newer_cachebuster_is_shared_by_both_viewer_pages(self):
        desktop = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        index = (WEB / "index.html").read_text(encoding="utf-8")
        import re
        dm = re.search(r'src="live_viewer\.js\?v=([^"]+)"', desktop)
        im = re.search(r'src="live_viewer\.js\?v=([^"]+)"', index)
        self.assertIsNotNone(dm)
        self.assertIsNotNone(im)
        self.assertEqual(dm.group(1), im.group(1))
        # R7.8c introduced multistage viewport fitting. Later releases may
        # legitimately advance the cache token while preserving that behavior.
        self.assertRegex(dm.group(1), r'^R7\.8[c-z](?:$|[-_.])')


if __name__ == "__main__":
    unittest.main(verbosity=2)
