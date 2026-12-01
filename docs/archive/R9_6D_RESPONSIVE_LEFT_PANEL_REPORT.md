# CaseLab 3D — R9.6D Responsive Left Panel

## Scope
UI-only refinement based on R9.6C after manual Windows feedback: when the left editor panel was narrowed, long TFT actions and engineering/status text became truncated. No geometry, OpenSCAD, export semantics, interaction routing, or Mini3D lifecycle logic was changed.

## Changes
- Added deterministic responsive TFT layout metrics with a compact threshold at 460 px.
- The movable-TFT STL action block reflows from four narrow columns to two readable columns in compact mode; the long section-preview action spans the full row.
- Print-readiness actions (`SPRAWDŹ GOTOWOŚĆ`, `PODGLĄD MONTAŻU`, `PACZKA DO DRUKU TFT`) stack to full-width rows in compact mode.
- Calibration actions (`JAK WYKONAĆ TEST?`, `PODGLĄD TESTU`, `STL TESTU TFT`) stack to full-width rows in compact mode.
- Long movable-TFT help, sync, readiness, calibration and engineering text wraps to the actual panel width.
- The two PRO checkboxes stack vertically in compact mode instead of clipping each other.
- A50B base-export visibility remains controlled by the existing H7/H8/A50B workflow even when the responsive grid changes.
- Wide-panel layout remains the R9.6C arrangement.

## Regression contracts
New `tools/test_r9_6d_responsive_left_panel.py` covers:
- compact/wide threshold and wrap metrics,
- actual `<Configure>` responsive binding,
- dynamic wrap targets,
- compact STL export reflow,
- readiness/calibration full-width reflow,
- PRO checkbox stacking and A50B visibility preservation.

## Validation
- R9 block: **265 passed + 7 subtests passed**.
- R9.6B/R9.6C/R9.6D + display-workflow targeted set: **23/23 passed**.
- R9.6D contract: **6/6 passed**.
- Canonical collection: **586 tests**.
- Collection/environment: **8/8 passed**.
- Release smoke: **PASS**.
- `py_compile`: **429/429 PASS**.
- JavaScript syntax: **12/12 PASS**.
- `caselab_core`: bit-identical to R9.6C.
- `caselab_geometry`: bit-identical to R9.6C.
- `reference_geometry`: bit-identical to R9.6C.

The complete 586-test suite was not claimed as a full PASS in this step; the R9 product block, release gate, collection/environment boundary and focused R9.6 regressions were run explicitly.

## Manual acceptance target
On Windows, narrow the left panel to roughly the width shown in the R9.6C feedback screenshot. Long TFT action labels should remain fully readable by reflowing vertically/two-column, while the center Sketch area gains width. Widening the panel again should restore the denser layout automatically.
