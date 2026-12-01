# CaseLab3D R8.3 — Fast Preset Management Report

## Decision

**PASS** — R8.3 introduces a Core-owned Fast Preset orchestration layer while preserving the existing `PresetService` as the canonical preset library/instance service. No parallel preset library was created.

Baseline: `CaseLab3D_Z160_R8_2_SMART_PLACEMENT.zip`  
Baseline SHA256: `350de4c2353ba311aaabd86963ef605585ddb463419b203eb87ea21d2fa0e9a7`

## TDD

The initial guiding contract was **0/5 GREEN, 5/5 RED**. The five failures represented the missing R8.3 capabilities: Core catalog, project-local user preset save, atomic fast apply, PlacementEngine integration, and Web Fast Preset UI.

Final R8.3 contract: **5/5 GREEN (RC=0)**.

## Core architecture

New module: `caselab_core/preset_manager.py`.

`PresetManager` is a UI-free facade over the existing `PresetService` plus `PlacementEngine`. It adds only the R8.3 concerns:

- stable fast aliases for common components,
- project-local USER preset validation and cataloging,
- default snap / recommended wall metadata,
- preparation of atomic preset application through PlacementEngine,
- compound preset translation around the resolved Core anchor.

Built-in fast aliases:

- `usb_c` → USB-C,
- `rj45` → RJ45,
- `dc_jack` → DC Jack 5.5,
- `oled_096` → OLED 0.96 window,
- `lcd_1602` → LCD 1602 window,
- `fan_20`, `fan_30`, `fan_40` → compound fan + mounting-post kits.

Project-local USER definitions are stored in the project snapshot under `user_presets`; they are not kept in an independent UI cache. Validation covers key syntax, positive dimensions, compound children, recommended walls and supported default snapping intents.

## Transaction boundary

Two canonical commands were added:

- `preset.user_save` — stores one validated USER definition in one project transaction,
- `preset.fast_apply` — resolves the chosen preset through PresetManager + PlacementEngine and adds all resulting items atomically.

The Web client sends only intent (`key`, `wall`, `placement_intent`, optional margin). Resolved geometry is computed by Core. The UI never pushes holes directly into the project.

Fast apply creates one history transaction even for compound presets. Undo removes the whole application; Redo restores it as the same logical operation.

## Fingerprint / history correction discovered by R8.3

The new Undo/Redo contract exposed an initialization mismatch: the dispatcher could receive a fingerprint calculated before the default `displays=[]` collection had been materialized. The dispatcher now recomputes the initial fingerprint when it had to add that default collection. This prevents a valid post-Undo session from being treated as foreign before Redo.

The correction is covered by R8.3 tests and historical command-manifest tests.

## Web UI

The hole editor now contains a Fast Preset panel that:

- loads the canonical catalog from Core,
- previews dimensions, category, recommended walls and default snapping,
- lets the user choose the snap intent,
- applies the preset through `preset.fast_apply` only,
- refreshes from the authoritative backend snapshot after the command.

The pre-existing legacy preset UI remains available for backwards compatibility.

## Regression and architecture verification

- deterministic pytest coverage: **321/321 GREEN**,
- internal functional scenarios: **198/198 GREEN**,
- strict pytest warnings policy: **0 warnings / 0 errors**,
- Master Architecture Guardrail: **5/5 GREEN**,
- `py_compile`: **356/356 OK**,
- `node --check web/app.js`: **PASS**,
- release smoke: **Z160 PASS (RC=0)**.

The full suite was executed as deterministic clean-process partitions, consistent with the established CaseLab lifecycle strategy. Every partition completed with its own RC=0.

## Geometry invariance

- static geometry and SCAD sources/artifacts: **17/17 BIT-IDENTICAL**,
- dynamic canonical SCAD profiles: **10/10 BIT-IDENTICAL**.

Canonical `TEST3_Z160` remains:

`83b94bb9eccae0ec5f0b62b7f40ac0398a6e228b1cbdfd5da6ead2e38642389b`

## Production differential vs R8.2

Changed production files (7):

- `caselab_core/command_dispatcher.py`
- `caselab_core/command_manifest.py`
- `caselab_core/project_controller.py`
- `caselab_core/shared_api.py`
- `web/app.js`
- `web/index.html`
- `web/style.css`

Added production file (1):

- `caselab_core/preset_manager.py`

Removed production files: **0**.

Runtime artifacts touched by tests were restored byte-for-byte from R8.2 before packaging.
