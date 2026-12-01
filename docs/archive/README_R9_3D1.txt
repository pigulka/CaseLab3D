R9.3D1 — MOVABLE TFT INTERACTION FIX

Base: R9_3D_TFT_ROUNDTRIP_COHERENCE

Fixes:
- clicking any draggable display/TFT target now arms the priority arrow-key capture;
- moving TFT can be nudged immediately with keyboard after selection, even if focus shifts to a form control;
- stale locks belonging to inactive fixed-TFT elements (e.g. disabled bezel/posts) no longer freeze the whole moving TFT assembly;
- active locks (flap/receiver/active frame etc.) still block movement as intended;
- mouse drag and keyboard movement retain the unified TFT-group contract from R9.3A1-A3.

Validation:
- R9.3D1 + TFT interaction/roundtrip targeted suite: 29 PASS;
- release_smoke_test.py: PASS;
- compileall: PASS.

No SCAD/STL geometry changes.
