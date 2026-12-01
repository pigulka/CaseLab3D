# CaseLab 3D — R9.6E Mini3D Progress Panel Alignment

## Scope
UI-only refinement based on manual Windows feedback from R9.6D. The bottom progress/info panel inside embedded Mini3D was visually taller and less aligned than the rest of the right workspace. No geometry, OpenSCAD semantics, export behavior, interaction routing, startup lifecycle, or responsive left-panel logic was changed.

## Changes
- Mini3D progress panel now uses symmetric left/right/bottom margins.
- Reduced panel padding, corner radius, shadow strength and progress-bar height for a more compact CAD-style appearance.
- Header (`title / percent`) and footer (`stage / elapsed`) use the same two-column grid.
- Percent and elapsed time have a stable right-aligned numeric column with tabular digits.
- Long left-side status text ellipsizes instead of pushing the numeric column out of alignment.
- Embedded Mini3D gets slightly tighter metrics than standalone Mini3D.
- Existing progress states (waiting/queued/generating/loading/done/error) and timing logic are unchanged.

## Regression contracts
New `tools/test_r9_6e_mini3d_progress_panel_alignment.py` covers:
- symmetric margins and compact padding,
- shared two-column alignment,
- right-aligned numeric fields,
- ellipsis behavior for long labels,
- compact progress track,
- embedded-only tighter dimensions.

## Validation
- R9 block: **271 passed + 7 subtests passed**.
- R9.6A–R9.6E focused set: **30/30 passed**.
- Canonical collection: **592 tests**.
- Collection/environment: **8/8 passed**.
- R1 release gate: **PASS**.
- `py_compile`: **429/429 PASS**.
- JavaScript syntax: **13/13 PASS**.
- Geometry comparison vs R9.6D: **79 files, 0 mismatches, 0 extras** across `caselab_core`, `caselab_geometry`, and `reference_geometry`.

The long standalone `tools/release_smoke_test.py` was started twice in this environment but exceeded the execution timeout without reporting a product failure, so a full release-smoke PASS is not claimed for R9.6E. The shorter R1 release gate completed successfully.

## Manual acceptance target
During exact/OpenSCAD generation, the bottom Mini3D progress panel should have even horizontal margins, a compact height, aligned title/percent and stage/time columns, and no text should push the percent or elapsed-time fields out of place when the right Mini3D pane is resized.
