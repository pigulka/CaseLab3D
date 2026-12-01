# CaseLab 3D — R9.6M Mini3D regression rollback / toolbar visibility restore

## Decision
R9.6L is rejected as a visual regression on Windows 150% scaling.

Observed in the user's startup and post-refresh screenshots:
- the embedded Mini3D toolbar is visually scaled a second time,
- the right side of the visibility controls is clipped (several checkboxes are not visible),
- the 3D model is enlarged/cropped relative to the accepted R9.6E/K appearance,
- refresh does not correct the layout.

## Root cause
R9.6L added `transform: scale(embedScale)` to the entire `.app` after the existing
logical `width/height = 100/embedScale` compensation. In this embedding model the
native Chromium HWND is already sized for the physical DPI scale. Applying a CSS
transform therefore double-scales the visible Mini3D surface.

## Fix / rollback strategy
R9.6M is rebuilt from the last non-regressed R9.6E production tree.

Production behavior:
- keep `appRoot.style.width=(100/embedScale)+"%"`,
- keep `appRoot.style.height=(100/embedScale)+"%"`,
- **no** `.app` CSS transform,
- **no** CSS zoom,
- no R9.6F–L native HWND/scrollbar/region experiments,
- retain the accepted R9.6E compact progress-card alignment only.

This intentionally restores the Mini3D toolbar, visibility checkboxes, camera sizing,
and first/refresh rendering behavior before any further work on the bottom strip.

## Regression guard
The existing R9.1B5 DPI test is hardened so `applyEmbedScale()` may not introduce:
- `style.transform`,
- `style.transformOrigin`,
- `style.zoom`.

It also verifies that all Mini3D visibility controls remain present:
BODY, LID, PCB, TFT, Ramka, Słupki, Light-pipe, Model do druku, Panele, LiPo,
Klapka dolna.

## Production delta
Production files vs R9.6E: **0 changed**.
Only the regression test and this report differ.

## Scope
No geometry, SCAD, STL, export, TFT interaction, startup lifecycle, project state,
or native Chromium embedding code is changed from R9.6E.

## Validation
- Focused Mini3D/toolbar/footer regression set: **34/34 PASS**.
- R9.4C + R9.5A/B + R9.6A-E regression set: **50/50 PASS**.
- Collection/environment boundary: **8/8 PASS**.
- Canonical collection: **592 tests**.
- `release_smoke_test.py`: **PASS**.
- `node --check web/live_viewer.js`: **PASS**.
- `py_compile` for embedded Mini3D UI modules: **PASS**.
- Critical production files (`desktop_viewer.html`, `embedded_webview2.py`, `mini_3d_preview.py`, `live_viewer.js`, `viewport.js`) are SHA256-identical to R9.6E.
