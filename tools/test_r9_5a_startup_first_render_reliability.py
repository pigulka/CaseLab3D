from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_native_startup_waits_for_committed_scene_not_only_webgl_context():
    src = text("caselab_ui/embedded_webview2.py")
    start = src.index("def _find_viewer_window")
    end = src.index("def _make_external_profile_dir", start)
    block = src[start:end]
    assert '"gl=ready" in title.lower()' in block
    assert '"scene=ready" in title.lower()' in block
    assert 'frame=(\\d+)' in block
    assert "committed_frames >= 1" in block
    assert "heartbeat >= 2" in block


def test_browser_heartbeat_publishes_scene_commit_state():
    html = text("web/desktop_viewer.html")
    assert 'sceneReady=!!(viewer&&viewer.sceneReady' in html
    assert ' gl=ready scene="+(sceneReady?"ready":"wait")' in html
    assert '" frame="+sceneFrame' in html
    assert '" rev="+revision' in html


def test_full_rebuild_commits_frame_immediately():
    src = text("web/live_viewer.js")
    assert "commitFrame(){" in src
    start = src.index("commitFrame(){")
    end = src.index("draw(){", start)
    assert "this.drawNow();" in src[start:end]
    start = src.index("rebuild(p,vis={})")
    end = src.index("updateInfo(){", start)
    assert "this.commitFrame();" in src[start:end]


def test_commit_frame_marks_scene_ready_and_has_immediate_plus_raf_draw():
    script = r'''
const fs=require('fs');
const vm=require('vm');
global.CaseLabWebGL={createContext:()=>({gl:null,profile:'test',attributes:{}})};
let rafCalls=0;
global.requestAnimationFrame=(cb)=>{rafCalls++;cb();return rafCalls};
const source=fs.readFileSync(process.argv[1],'utf8')+'\nglobalThis.CaseLabLiveViewer=CaseLabLiveViewer;';
vm.runInThisContext(source,{filename:'live_viewer.js'});
const v=Object.create(CaseLabLiveViewer.prototype);
v.contextLost=false;
v.meshes=[{count:3}];
v.sceneReady=false;
v.sceneFrameSerial=0;
let draws=0,flushes=0;
v.drawNow=()=>{draws++};
v.gl={isContextLost:()=>false,flush:()=>{flushes++}};
const ok=v.commitFrame();
console.log(JSON.stringify({ok,draws,flushes,rafCalls,sceneReady:v.sceneReady,serial:v.sceneFrameSerial}));
'''
    cp = subprocess.run(
        ["node", "-e", script, str(WEB / "live_viewer.js")],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert cp.returncode == 0, cp.stderr
    data = json.loads(cp.stdout.strip())
    assert data == {
        "ok": True,
        "draws": 2,
        "flushes": 2,
        "rafCalls": 1,
        "sceneReady": True,
        "serial": 1,
    }


def test_splash_reveal_accepts_scene_ready_or_explicit_failure_with_timeout_guard():
    app = text("caselab_app/application.py")
    block = app[app.index("def _poll_startup_reveal"):app.index("def _finish_startup_reveal")]
    assert 'mini_failed = bool(getattr(self, "_startup_mini3d_failed", False))' in block
    assert 'viewer_timeout = float(getattr(viewer, "START_TIMEOUT_S", 10.0) or 10.0)' in block
    assert "reveal_timeout = max(7.0, viewer_timeout + 0.75)" in block
    assert "if mini_ready or mini_failed or elapsed >= reveal_timeout:" in block
    mini = text("caselab_ui/mini_3d_preview.py")
    assert "app._startup_mini3d_failed = True" in mini
    assert "app._startup_mini3d_failed = False" in mini


def test_live_viewer_cache_token_is_shared_after_r95a_change():
    import re
    desktop = text("web/desktop_viewer.html")
    index = text("web/index.html")
    dm = re.search(r'src="live_viewer\.js\?v=([^"]+)"', desktop)
    im = re.search(r'src="live_viewer\.js\?v=([^"]+)"', index)
    assert dm and im
    assert dm.group(1) == im.group(1) == "R7.8i"
