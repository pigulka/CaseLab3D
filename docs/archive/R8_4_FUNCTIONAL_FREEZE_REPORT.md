# R8.4 — Functional Freeze & Consolidation — FINAL PASS

## Decision

**PASS — Phase R8 Functional Development & UX is frozen.**

The original R8.4 audit was correctly placed on HOLD because R8.1 dimension validation introduced a measurable public-boundary performance regression. R8.4P1 removed that blocker without weakening validation or changing geometry output. This report supersedes the HOLD decision.

## Functional baseline

R8 introduced three user-facing blocks on top of the hardened R6 architecture:

1. **R8.1 — UI Refinement & Dimension Editing** — transactional numeric editing, keyboard UX, wall presets, backend-authoritative validation and Undo/Redo synchronization.
2. **R8.2 — Smart Placement & Snapping Engine** — Core-owned placement intents, snap proposals, collision/margin checks and transactional `placement.apply`.
3. **R8.3 — Fast Preset Management** — `PresetManager`, canonical/user presets, atomic `preset.fast_apply`, integration with PlacementEngine and authoritative Web UI catalog.
4. **R8.4P1** — allocation-light dimension validation fast path restoring R6-class command latency.

## Final acceptance matrix

- Pytest canonical collection: **321/321 GREEN**
- Internal functional subtests: **198/198 GREEN**
- Warnings policy in pytest: **0 warnings / 0 errors**
- Master Architecture Guardrail: **5/5 GREEN**
- Python compile: **356/356 OK**
- Frontend syntax: **node --check web/app.js PASS**
- Release smoke: **Z160 PASS (RC=0)**
- Static geometry and SCAD: **17/17 BIT-IDENTICAL**
- Canonical generated SCAD: **10/10 BIT-IDENTICAL**

The 321 tests were executed in deterministic clean-process partitions to avoid the known historical single-process lifecycle interference. Every partition returned RC=0.

## Performance freeze after R8.4P1

Representative same-environment A/B/C, 1000 `SharedCoreAPI.patch_params` operations:

- R6.4: **3.598 ms/op**
- R8.3 before fix: **4.440 ms/op**
- R8.4P1: **3.486 ms/op**

Independent freeze harness:

- SharedCoreAPI: **3.385 ms/op**
- dispatcher: **2.531 ms/op**
- public API overhead: **0.854 ms**
- speedup vs R6.1: **5.46×**
- reduction vs R6.1: **81.69%**

Memory remains stable:

- Python peak allocations: **2,778,405 bytes (~2.65 MiB)**
- RSS peak delta: **1,056,768 bytes (~1.01 MiB)**

Async export remains non-blocking:

- submit: **0.0324 ms**
- worker prepare: **24.36 ms**
- prepare executes off the caller thread: **YES**

## Geometry freeze

No geometry source was modified by R8.4P1. Static identity is **17/17** and dynamic canonical output is **10/10**. `TEST3_Z160` remains:

`83b94bb9eccae0ec5f0b62b7f40ac0398a6e228b1cbdfd5da6ead2e38642389b`

## R8.4P1 production delta

Relative to the accepted R8.3 baseline, exactly one production file changed:

- `caselab_core/project_controller.py`

No production files were added or removed.

## Final status

The R8 performance HOLD is cleared. Functional UX work R8.1–R8.3 is accepted together with the R8.4P1 validator optimization, and Phase R8 is ready to be frozen as the new project baseline.
