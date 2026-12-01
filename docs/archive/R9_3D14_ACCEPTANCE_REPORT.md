# R9.3D14 — TFT DISPLAY DELEGATE FIX

## Root cause confirmed from Windows trace

The R9.3D13 trace reached `DISPLAY_BRANCH target=tilting_display_flap` but never reached `DISPLAY_BEFORE`.
`PreviewInteractionController` called `self.get_preview_display_position_fields(target)`. Its `__getattr__` delegates missing attributes to the main `CaseLabApp`, but `ApplicationControllerDelegatesMixin` did not expose the DISPLAY position helper methods. The resulting `AttributeError` was intentionally swallowed by the arrow handler and converted to `fields=None`, followed by `return "break"`.

## Fix

Added production delegates in `caselab_app/controller_delegates.py`:

- `normalize_preview_display_target()`
- `get_preview_display_position_fields()`
- `get_preview_display_target_label()`

No geometry/OpenSCAD changes.

## Regression coverage

`tools/test_r9_3d14_display_delegate_boundary.py` verifies the actual controller boundary: `PreviewInteractionController -> CaseLabApp delegate -> PreviewSelectionEditController` and confirms `Right` moves `lid_display_x` by +1 mm.

Validation:

- R9 suite: 221 passed + 7 subtests passed
- R1 collection/environment boundary: 8 passed
- Collection size: 542 tests
- `py_compile`: PASS

The diagnostic trace remains enabled as `R9_3D14_TFT_ARROW_TRACE.txt` for one real Windows confirmation run.
