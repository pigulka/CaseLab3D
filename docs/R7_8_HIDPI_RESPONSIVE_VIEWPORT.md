# R7.8 — HiDPI & Responsive 3D Viewport Fix

## Scope

R7.8 is a viewport-only fix. It does not change project geometry, SCAD generation,
command transport, export artifacts, or business rules.

The Mini3D viewer is a custom WebGL renderer rather than Three.js, so the Three.js
concepts `renderer.setPixelRatio()` and `camera.aspect` map to:

- a CSS viewport measured from the actual parent container,
- a WebGL drawing buffer scaled by a capped device pixel ratio,
- a stored `viewportAspect` used by the perspective projection matrix.

## Shared viewport contract

`web/viewport.js` owns the common responsive viewport behavior for both the FAST
construction viewer (`CaseLabLiveViewer`) and the exact STL viewer
(`CaseLabSTLViewer`).

For every resize it calculates:

- `cssWidth = container.clientWidth`,
- `cssHeight = container.clientHeight`,
- `pixelRatio = min(devicePixelRatio, 2)`,
- `pixelWidth = cssWidth * pixelRatio`,
- `pixelHeight = cssHeight * pixelRatio`,
- `aspect = cssWidth / cssHeight`.

The helper applies the physical drawing-buffer dimensions to the canvas while the
canvas remains `width: 100%; height: 100%` in CSS.

## Resize lifecycle

Both WebGL viewers register a `ResizeObserver` against their real parent container.
A window resize listener remains as a fallback / DPI-monitor-change signal.
Callbacks are coalesced through `requestAnimationFrame`.

This fixes resize cases where the Tk/WebView2 host or a desktop splitter changes the
embedded viewport without generating a useful canvas-local resize event.

## HiDPI

The physical rendering buffer uses the Windows/browser device pixel ratio, capped at
2.0. This gives a sharp image on 2560x1600/Retina-class panels while preventing very
large 3x/4x buffers from consuming unnecessary GPU fill rate and memory.

## Camera Fit

`fit()` in both FAST and STL viewers calls `resize(false)` before calculating the
camera distance. Fit therefore always uses the current responsive aspect ratio after
DPI, host-window, splitter, or panel-size changes.

Projection matrices use `viewportAspect`; a canvas-width/height fallback is retained
for compatibility with lightweight historical GPU tests that construct viewer
instances without the normal constructor.

## CSS

The embedded `.stage` and standalone `#viewerWrap` now explicitly fill and clip their
available layout cells. The WebGL canvases are block elements filling 100% width and
height with hidden overflow. The embedded canvas is absolutely pinned to the stage so
no intrinsic canvas dimensions can reserve stale layout space.

## Release smoke modernization

The release smoke test no longer requires historical hard-coded `live_viewer.js`
cache-buster strings. It checks the semantic contract instead:

1. exactly one `live_viewer.js` script tag,
2. a responsive `viewport.js` tag,
3. viewport helper loaded before the viewer,
4. a non-empty cache-buster.

This allows R7.8 to force browsers/WebView2 to load the corrected renderer rather than
reusing an old cached script.
