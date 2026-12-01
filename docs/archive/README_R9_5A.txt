CaseLab 3D R9.5A — STARTUP & FIRST-RENDER RELIABILITY

Baseline: R9.4C PASS.

Main change:
Mini3D startup readiness is now based on a committed project scene, not merely a live WebGL context. Full viewer rebuilds perform an immediate framebuffer commit plus a follow-up RAF frame, preventing the first post-start view change from exposing a blank/black WebGL surface while HTML labels remain visible.

Geometry/SCAD/STL: unchanged.
See R9_5A_STARTUP_FIRST_RENDER_RELIABILITY_REPORT.md for validation and manual acceptance steps.
