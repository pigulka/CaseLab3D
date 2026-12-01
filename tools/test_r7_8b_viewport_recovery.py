from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from caselab_ui import embedded_webview2 as embed

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class _Host:
    def __init__(self, hwnd: int = 123):
        self._hwnd = hwnd

    def winfo_id(self):
        return self._hwnd

    def update_idletasks(self):
        return None


class _EmbeddedUser32:
    def __init__(self, *, parent: int):
        self.parent = int(parent)
        self.set_parent_calls = []
        self.set_window_pos_calls = []

    def GetWindowLongPtrW(self, _hwnd, _index):
        return 0

    def SetWindowLongPtrW(self, _hwnd, _index, _style):
        return 0

    def GetWindowLongW(self, _hwnd, _index):
        return 0

    def SetWindowLongW(self, _hwnd, _index, _style):
        return 0

    def GetParent(self, _hwnd):
        return self.parent

    def SetParent(self, hwnd, parent):
        self.set_parent_calls.append((int(hwnd), int(parent)))
        self.parent = int(parent)
        return parent

    def SetWindowPos(self, hwnd, _after, x, y, w, h, flags):
        self.set_window_pos_calls.append((int(hwnd), int(x), int(y), int(w), int(h), int(flags)))
        return 1

    def ShowWindow(self, _hwnd, _cmd):
        return 1


class R78BViewportRecoveryTests(unittest.TestCase):
    def _viewer_for_embed(self):
        viewer = embed.EmbeddedWebViewer.__new__(embed.EmbeddedWebViewer)
        viewer.host = _Host(123)
        viewer.hwnd = 999
        viewer._native_embed_scale = 1.5
        viewer._last_embedded_size = (0, 0)
        viewer._host_client_size = mock.Mock(return_value=(960, 720))
        viewer._force_repaint = mock.Mock()
        viewer._refresh_native_embed_scale = mock.Mock(return_value=1.5)
        return viewer

    def test_reembed_of_existing_child_preserves_captured_dpi_scale(self):
        """Watchdog re-embed must not overwrite the pre-SetParent DPI ratio."""
        viewer = self._viewer_for_embed()
        user32 = _EmbeddedUser32(parent=123)  # already embedded in the Tk host
        with mock.patch.object(embed, "_embedding_user32", return_value=user32):
            viewer._embed(999)
        viewer._refresh_native_embed_scale.assert_not_called()
        self.assertEqual(viewer._native_embed_scale, 1.5)
        self.assertEqual(user32.set_parent_calls, [])
        self.assertTrue(user32.set_window_pos_calls)
        self.assertEqual(user32.set_window_pos_calls[-1][3:5], (960, 720))

    def test_first_embed_still_captures_dpi_before_setparent(self):
        viewer = self._viewer_for_embed()
        user32 = _EmbeddedUser32(parent=0)
        with mock.patch.object(embed, "_embedding_user32", return_value=user32):
            viewer._embed(999)
        viewer._refresh_native_embed_scale.assert_called_once_with(999)
        self.assertEqual(user32.set_parent_calls, [(999, 123)])

    def test_live_viewer_refits_once_after_first_real_viewport_change(self):
        """A first build fitted on a transient layout must recover after ResizeObserver."""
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
let fits=0,draws=0,resizes=0;
v.resize=function(redraw=true){resizes++;this.viewportMetrics={cssWidth:900,cssHeight:600,aspect:1.5,pixelWidth:1350,pixelHeight:900,pixelRatio:1.5};this.viewportAspect=1.5;return true};
v.fit=function(){fits++;this._viewportRefitPending=false;this._fitViewportCssSize=[900,600]};
v.draw=function(){draws++};
v._handleViewportResize();
v._handleViewportResize();
console.log(JSON.stringify({fits,draws,resizes,pending:v._viewportRefitPending,size:v._fitViewportCssSize}));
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
        self.assertEqual(data["fits"], 1)
        self.assertEqual(data["resizes"], 2)
        self.assertFalse(data["pending"])
        self.assertEqual(data["size"], [900, 600])

    def test_modified_live_viewer_uses_matching_nonstale_cachebuster_in_both_pages(self):
        # R7.8c supersedes the exact R7.8b version token, but the original
        # contract remains: both entry pages must force the same non-stale JS.
        import re
        desktop = (WEB / "desktop_viewer.html").read_text(encoding="utf-8")
        index = (WEB / "index.html").read_text(encoding="utf-8")
        pattern = r'src="live_viewer\.js\?v=([^"]+)"'
        dm = re.search(pattern, desktop)
        im = re.search(pattern, index)
        self.assertIsNotNone(dm)
        self.assertIsNotNone(im)
        self.assertEqual(dm.group(1), im.group(1))
        self.assertTrue(dm.group(1).startswith("R7.8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
