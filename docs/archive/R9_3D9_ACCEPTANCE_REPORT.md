# R9.3D9 — Safe Sketch + Mini3D Arrow Route

## Problem reproduced from user feedback
R9.3D8 could terminate the Windows process on the first arrow key. The low-level Win32 keyboard hook has therefore been removed from the active design.

## Production changes
1. `caselab_ui/preview/interaction_controller.py`
   - after selecting or releasing a DISPLAY on the Tk Sketch canvas, the canvas receives normal Tk focus with `focus_set()`;
   - no `focus_force()`, no Win32 `SetFocus` in this D9 path.
2. `web/desktop_viewer.html`
   - ArrowLeft/Right/Up/Down are captured inside Mini3D and POSTed to `/api/desktop/arrow`;
   - Shift and Ctrl modifiers are preserved.
3. `caselab_web_server.py`
   - local-only endpoint `/api/desktop/arrow` validates four arrow names;
   - command is atomically written to `web/runtime/desktop_arrow_command.json`.
4. `caselab_runtime/app_bootstrap_workspace.py`
   - Tk main loop polls the command file every 35 ms;
   - movable TFT defaults to `tilting_display_flap` if Mini3D owns keyboard context;
   - final movement still goes through existing `move_selected_preview_element_by_arrow()` so lock, bounds, snap, undo and grouped TFT movement remain authoritative;
   - D6/D7 physical keyboard polling is no longer installed.

## Safety
- No `WH_KEYBOARD_LL` / `SetWindowsHookExW` code is active in D9.
- No Tk call is made from a native Windows keyboard callback.
- Mini3D communication uses the existing localhost server/runtime directory boundary.

## Validation
- Modified Python files `py_compile`: PASS.
- Inline JavaScript extracted from `desktop_viewer.html`, `node --check`: PASS.
- `/api/desktop/arrow` helper: valid command written atomically; invalid key rejected: PASS.
- Desktop runtime command poller simulation: Right+Shift delivered to `tilting_display_flap`: PASS.
- R9.3 D1–D7 + lock + roundtrip tests: 23/23 PASS.
- Collection/environment tests: 8/8 PASS.
- All `tools/test_r9*.py` under Xvfb: 215 PASS + 7 subtests PASS.
- Pytest collection boundary unchanged: 536 tests.
- Full suite under Xvfb was started and reached 34% without a failure before the execution timeout; no claim of 536/536 is made.

## Scope
No geometry generator, SCAD contract or STL export change.
