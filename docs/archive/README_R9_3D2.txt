R9.3D2 — MOVABLE TFT LEGACY LOCK FIX

Problem reproduced from the supplied project:
- active mode is movable/tilting TFT,
- the project still preserves legacy fixed-TFT lock targets (frame/posts/bezel),
- R9.3D1 incorrectly treated those preserved fixed-mode locks as active blockers
  because the corresponding fixed-TFT enable flags are intentionally retained
  for roundtrip mode switching.

Fix:
- in movable TFT mode, active movement/constraint targets are only:
  * tilting_display_flap
  * lid_inside_tft_zero_pocket
- preserved locks for fixed TFT frame/posts/bezel no longer block the movable assembly,
- a real lock on tilting_display_flap still blocks motion,
- stored fixed-TFT settings and locks are not deleted, so switching back to fixed TFT
  keeps the user's previous configuration.

Validation:
- R9.3D2 regression: PASS
- TFT interaction/roundtrip regression group: 16 PASS
- all Python R9 tests under Xvfb: 204 PASS + 7 subtests PASS
- Z160 release smoke: PASS
- compileall: PASS
- node --check live_viewer.js / viewport.js: PASS

No geometry generator change.
