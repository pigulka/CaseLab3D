# CaseLab 3D — R9.5A Startup & First-Render Reliability

Baseline: R9.4C Interaction Regression Freeze (manual PASS).

## Goal
Remove the startup race where the embedded Mini3D host could be considered ready after WebGL context creation but before the first real project scene had been committed to the Chromium framebuffer. That race could leave the first post-start view-mode change (for example Assembly -> Exploded) showing the HTML/text layer while the WebGL surface was blank/black until a second change.

## Production changes
- `web/live_viewer.js`
  - adds `sceneReady` / `sceneFrameSerial`,
  - adds `commitFrame()` which draws synchronously, flushes WebGL and schedules a second RAF compositor frame,
  - every full `rebuild()` commits a frame after rebuilding GPU buffers.
- `web/desktop_viewer.html`
  - heartbeat now publishes `scene=ready|wait`, committed frame serial and revision,
  - live viewer cache token advanced to `R7.8i`.
- `web/index.html`
  - same `R7.8i` cache token so the updated viewer is not served from an older browser cache.
- `caselab_ui/embedded_webview2.py`
  - native startup readiness requires token + `gl=ready` + `scene=ready` + `frame>=1` + `hb>=2` before embedding/ready notification.
- `caselab_ui/mini_3d_preview.py`
  - explicit startup ready/failed state.
- `caselab_app/application.py`
  - splash reveal waits for committed Mini3D scene, explicit viewer failure, or hard safety timeout.

No geometry, SCAD, STL, project schema or interaction behavior was intentionally changed.

## Validation
- R9 test block: `233 passed, 7 subtests passed`.
- R7.8 viewport/WebGL + R9.5A/startup contracts: `41 passed, 15 subtests passed`.
- R1 collection/environment boundary: `8 passed`.
- Collection boundary: `554 tests collected`.
- Full `tools/release_smoke_test.py`: PASS.
- Python compile: `423/423`.
- Node syntax: `web/live_viewer.js` PASS; inline `desktop_viewer.html` script PASS.
- `caselab_core`: bit-identical to R9.4C.
- `caselab_geometry`: bit-identical to R9.4C.
- `reference_geometry`: bit-identical to R9.4C.

## Manual acceptance focus
1. Start CaseLab normally: splash should stay until the first Mini3D scene is actually ready; no partially-built main UI should flash through.
2. Immediately after startup change `Złożenie -> Rozstrzelony`: the model should render correctly on the first change, without a black WebGL area.
3. Repeat with `BODY`, `LID`, `Wnętrze`, then back to `Złożenie`.
4. Confirm R9.4C frozen interactions remain unchanged: movable TFT mouse/arrows/Shift/Ctrl/lock and preset arrow movement.
