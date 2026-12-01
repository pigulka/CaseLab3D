R9.3D9 — SAFE SKETCH + MINI3D ARROW COMMAND ROUTE

Problem:
D8 used a WH_KEYBOARD_LL ctypes callback and could terminate the Windows process on the first arrow key.

Fix:
- BASE: R9.3D7 (D8 low-level hook is completely absent).
- Sketch: selecting/dragging a DISPLAY explicitly focuses preview_canvas using Tk focus_set only.
- Mini3D: ArrowLeft/Right/Up/Down are sent by desktop_viewer.html to local POST /api/desktop/arrow.
- The local server atomically writes web/runtime/desktop_arrow_command.json.
- The Tk main loop polls that tiny file every 35 ms and invokes the existing move_selected_preview_element_by_arrow().
- No global Windows keyboard hook, no Tk calls from foreign/native callbacks, no SetFocus/focus_force.
- Existing display lock and movement bounds remain authoritative because the final movement still goes through the original controller.

Expected:
Sketch: click/drag TFT -> release -> arrows move it.
Mini3D: with movable TFT project, arrows move the tilting TFT even though Edge owns keyboard focus.
