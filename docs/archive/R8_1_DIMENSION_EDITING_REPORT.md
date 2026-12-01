# CaseLab3D R8.1 — UI Refinement & Dimension Editing

## Decision

**PASS** — R8.1 introduces transactional dimension editing and web-UI ergonomics on top of the frozen R6.4 baseline without geometry/SCAD drift.

## Baseline

- Input archive: `CaseLab3D_Z160_R6_4_PERFORMANCE_BLOCK_FREEZE.zip`
- Verified input SHA256: `b74e0b986f54a34e6dfd3c5e06159a1fd38bd631c1619635ba42ccea6f2897e4`
- Note: `c792bcc8...be6c2` is the accepted R6.3 checksum, not R6.4. R8.1 was built from the actual frozen R6.4 artifact above.

## TDD cycle

The guiding contract was created before production changes:

- `tools/test_r8_1_dimension_editing_contract.py`
- `tools/test_r8_1_dimension_editing_contract.js`

Initial state: **0/5 GREEN, 5/5 RED**.
Final state: **5/5 GREEN, RC=0**.

The contract verifies:

1. dimension edits are emitted only as `project.patch_params`,
2. wall-thickness presets are one atomic command,
3. invalid geometry is rejected before session mutation,
4. failed validation restores the authoritative backend snapshot,
5. Undo/Redo immediately repopulates the dimension inputs from the returned snapshot.

## UI/UX changes

### Dimension keyboard editing

The following fields use the dedicated dimension-edit contract:

`case_w`, `case_l`, `case_h`, `wall`, `wall_front`, `wall_back`, `wall_left`, `wall_right`, `bottom`, `lid_th`, `corner_r`.

Controls:

- **Enter** — commit through `project.patch_params`.
- **Esc** — discard the local draft and restore the last authoritative backend value without creating a command.
- **Arrow Up / Arrow Down** — increment/decrement and commit through the command layer.
- **Shift + Arrow** — 5× normal step.
- **Alt + Arrow** — 0.1× normal step.
- W/L/H base step: **1.0 mm**.
- thickness/corner base step: **0.1 mm**.

The DOM can hold a temporary typing draft for responsive preview, but it never becomes canonical project state until the backend accepts the command and returns a snapshot.

### Fast wall presets

Added atomic wall presets intended for common 0.4 mm nozzle line counts:

- 1.2 mm — 3 lines,
- 1.6 mm — 4 lines,
- 2.0 mm — 5 lines,
- 2.4 mm — 6 lines.

A preset updates `wall` and all four side wall fields in one `project.patch_params` operation, so Undo/Redo treats it as one transaction.

No artificial PEI-specific project parameter was introduced because the current canonical model has no dedicated PEI compensation field; existing print-clearance/fit parameters remain untouched rather than creating a second source of truth.

## Validation boundary

Added `ProjectController.validate_dimension_patch()` and `DimensionValidationError`.

For a dimension-changing `project.patch_params`, `SharedCoreAPI` validates the candidate through the existing `caselab_geometry.parameter_contract.prepare_geometry_params()` **before dispatcher mutation**. Invalid enclosure dimensions therefore cannot enter session history/state.

The web server maps this error to the established HTTP error envelope:

- HTTP **400**,
- `error_type = "validation_error"`,
- `details = "parameter_contract"`.

The integration contract verifies that an invalid `case_w` request returns 400 and leaves the project fingerprint unchanged.

## Authoritative state and Undo/Redo

R8.1 preserves the R5.3 rule that backend snapshots are authoritative. Dimension helpers never directly assign canonical project data. `Undo` and `Redo` continue through the command API; their returned snapshots are passed through the existing `apply(...)` path, repopulating dimension fields immediately.

## Production scope

Exactly **6 production files changed, 0 added, 0 removed**:

1. `web/app.js`
2. `web/index.html`
3. `web/style.css`
4. `caselab_core/project_controller.py`
5. `caselab_core/shared_api.py`
6. `caselab_web_server.py`

Test/infrastructure changes are limited to the R8.1 contract, collection-count metadata, the R5.3 characterization update, and a Z137 DOM mock update for `querySelectorAll()`.

## Acceptance matrix

- Pytest collection: **311 tests**.
- Deterministic partition coverage: **311/311 GREEN**.
- Internal subtests: **186/186 GREEN**.
- Every partition: **RC=0**.
- Warnings: **0** under `filterwarnings=error`.
- R8.1 contract: **5/5 GREEN**.
- Master Architecture Guardrail: **5/5 GREEN, RC=0**.
- `py_compile`: **352/352 OK**.
- `node --check web/app.js`: **PASS**.
- Node R8.1 interaction contract: **PASS**.
- Z137 web contract after DOM-mock compatibility update: **PASS**.
- `python tools/release_smoke_test.py`: **Z160 PASS, RC=0**.
- Static geometry / SCAD reference set: **17/17 BIT-IDENTICAL**.
- Canonical dynamically generated SCAD profiles: **10/10 BIT-IDENTICAL**.

The known historical single-process lifecycle issue is avoided using exact collected node IDs in isolated clean pytest processes. This is the same deterministic acceptance strategy used by the frozen R5/R6 baselines; no test node is omitted.

## Geometry invariance

R8.1 does not modify `caselab_geometry/*` or the frozen SCAD reference files. Explicit SHA verification reports:

- `R8_1_STATIC_GEOMETRY_SCAD_IDENTITY.json` — **17/17 BIT-IDENTICAL**,
- `R8_1_DYNAMIC_SCAD_IDENTITY.json` — **10/10 BIT-IDENTICAL**.

Canonical `TEST3_Z160` remains:

`83b94bb9eccae0ec5f0b62b7f40ac0398a6e228b1cbdfd5da6ead2e38642389b`

## Result

R8.1 establishes the first post-freeze functional UX feature while preserving the architectural constraints created in R4–R6: UI state remains non-authoritative, project mutation goes through `ProjectController`/command APIs, validation occurs at the Core boundary, and geometry output is unchanged.
