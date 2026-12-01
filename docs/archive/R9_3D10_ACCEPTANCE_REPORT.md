# R9.3D10 — TFT arrow target parity with working presets

## Root cause
Preset/hole arrow movement already used an authoritative selected model item. The movable TFT could lose that authoritative target between hit-testing and keyboard handling, while the generic movement function still returned `break`. A second silent-no-op was possible when grouped TFT capture did not contain the selected anchor fields.

## Fix
- Arrow handling now prefers the last real Sketch display hitbox (`preview_press_hitbox`) or an explicit Mini3D display target.
- Mini3D runtime commands pass `_caselab_forced_display_target` to the existing arrow movement function.
- The selected TFT anchor fields are guaranteed to be present in the grouped movement snapshot.
- After grouped TFT movement, the canonical X/Y anchor is verified; if a requested axis did not move, the existing per-target field path is used as a safe fallback.
- No low-level Windows keyboard hook is used.

## Validation
- `tools/test_r9_3d10_tft_uses_clicked_hitbox.py`: 2/2 PASS.
- TFT/lock/roundtrip focused package: 25/25 PASS.
- `tools/test_r9_*.py` under Xvfb: 217 PASS + 7 subtests PASS.
- `py_compile` for modified production modules: PASS.
