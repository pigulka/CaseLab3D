# CaseLab 3D — R9.6C Final Workspace Balance

## Scope
Production UI-only refinement based on R9.6B. No geometry, OpenSCAD or export semantics changed.

## Changes
- Mini3D balanced default width: legacy implicit 410 px migrates to 380 px.
- Explicit/manual Mini3D widths are preserved across upgrades via `mini_3d_width_user_set`.
- Double-click Mini3D width reset now restores 380 px.
- TFT generation actions use full-width stacked buttons instead of cramped two-column actions.
- Long TFT checkbox/option labels were shortened without changing their canonical variables/actions.
- TFT help/status text wraps dynamically to the actual width of the scrollable left panel.
- Scrollable tab inner padding reduced to reclaim horizontal workspace without changing the saved left-pane width.
- No CaseLab widget responsible for the translucent bottom `1–0` overlay was found; no speculative product change was made for that external-looking overlay.

## Regression contracts
New `tools/test_r9_6c_final_workspace_balance.py` covers:
- fresh/default Mini3D width,
- migration from legacy implicit 410 px,
- preservation of manual legacy widths,
- explicit-width clamping,
- stacked TFT actions and dynamic text wrapping,
- compact scroll padding and persistent user-width marker.

## Validation
- R9 block: 259 passed + 7 subtests passed.
- R9.6C contract: 6/6 passed.
- Collection/environment: 8/8 passed.
- Canonical collection: 580 tests.
- Release smoke: PASS.
- `py_compile`: 428/428 PASS.
- JavaScript syntax: 12 standalone files + desktop_viewer inline script PASS.
- Full pytest suite was started under Xvfb and made progress with no reported failures before the execution environment timeout; it is not claimed as a complete full-suite PASS.
- `caselab_core`: bit-identical to R9.6B (66 files).
- `caselab_geometry`: bit-identical to R9.6B (11 files).
- `reference_geometry`: bit-identical to R9.6B (2 files).

## Release decision
Ready for manual Windows workspace/layout acceptance test. If accepted, freeze R9.6 UI appearance and proceed to release-candidate hardening.
