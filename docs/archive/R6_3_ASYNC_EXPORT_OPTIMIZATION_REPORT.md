# CaseLab3D R6.3 — Async Export & Worker Optimization Report

## Decision

**PASS** — R6.3 moves expensive SCAD preparation for normal desktop STL/PNG export behind the `AsyncExporter` worker boundary, removes redundant artifact-pipeline project canonicalization, and preserves all geometry/export contracts.

Input baseline: `CaseLab3D_Z160_R6_2_SNAPSHOT_OPTIMIZATION.zip`

Baseline SHA256: `a265afaf27e3565354da91a52b0a58b1497bc8a8a970f9438992bfcd7ed5c60e`

## RED -> GREEN contract

New contract: `tools/test_r6_3_async_export_worker_optimization.py`

Initial state on R6.2: **1/5 GREEN, 4/5 RED**.

The RED failures confirmed:

1. `AsyncExportJob` had no worker-side preparation stage.
2. Artifact export canonicalized the same project twice before computing its fingerprint.
3. Desktop STL generation produced SCAD synchronously before `AsyncExporter.submit()`.
4. Desktop single-PNG generation produced SCAD synchronously before `AsyncExporter.submit()`.

Final state: **5/5 GREEN, RC=0**.

## Production changes

Exactly 6 production source files changed, with 0 added and 0 removed:

- `caselab_core/async_exporter.py`
- `caselab_core/artifact_pipeline.py`
- `caselab_core/project_controller.py`
- `caselab_runtime/export_execution_parts/scad_openscad.py`
- `caselab_runtime/export_execution_parts/export_presets.py`
- `caselab_runtime/export_execution_parts/png_generation.py`

### 1. Worker-side preparation

`AsyncExportJob` gained one backwards-compatible optional final field: `prepare`.

Existing positional construction remains unchanged. When `prepare` is supplied, `AsyncExporter` executes it in the controlled export worker before OpenSCAD commands are run. A preparation exception is converted to an ordinary failed `AsyncExportResult`; it is not thrown into the UI thread.

`elapsed_s` includes worker-side preparation time, so export telemetry continues to describe the complete export operation.

### 2. Desktop STL / PNG main-thread offload

`ScadOpenScadMixin.capture_async_scad_generation()` captures the current UI/project state in the caller thread and returns an isolated preparation closure. Heavy geometry -> SCAD string generation and atomic SCAD file writing occur later in the export worker.

The public read-only controller boundary `ProjectController.generate_scad_for_worker()` is used so the worker does not publish UI-facing `CommandDispatcher` / EventBus events from the background thread.

The exact-reference path for `lid` / `half_upper` is deliberately left unchanged. That path must inspect/generate the exact LID reference before deciding whether a pre-approved STL can be copied, so R6.3 does not risk changing the established Z112 exact-LID behavior.

### 3. Artifact-pipeline snapshot reduction

R6.2 behavior:

- canonical snapshot: 1
- public `project_fingerprint(snapshot)`: canonicalized the snapshot again
- total canonicalizations: **2/export**

R6.3 behavior:

- one owned canonical snapshot
- `fingerprint_canonical_project_snapshot(snapshot)` on the owned snapshot
- total canonicalizations: **1/export**

The public fingerprint value remains identical.

## Performance measurements

Measured in the same container used for acceptance. Values are diagnostic baseline metrics, not machine-independent hard limits.

### Artifact snapshot + fingerprint pair

| Metric | R6.2-style path | R6.3 path | Change |
|---|---:|---:|---:|
| Canonicalizations/export | 2 | **1** | **-50% calls** |
| Mean, 100 iterations | 3.071 ms | **2.145 ms** | **-30.1%** |
| Speedup | 1.00x | **1.43x** | |

### Worker handoff with real TEST3 SCAD generation

A real complex SCAD generation was placed in `AsyncExportJob.prepare`.

- `submit()` caller time: **0.0265 ms**
- real SCAD preparation executed in worker: **25.737 ms**
- worker thread different from caller thread: **YES**

Interpretation: the ~25 ms geometry/SCAD generation stage no longer executes inside the submit/caller path. The UI still performs lightweight state capture/isolation before submission; the figure above is specifically the queue handoff cost, not the entire button-handler cost.

For context, the R6.1 warm SCAD generation baseline was **25.987 ms** for the same class of complex geometry, confirming that the work moved is the expected expensive stage rather than a synthetic no-op.

## 3MF scope

The frozen R6.2 baseline contains no production 3MF exporter path. R6.3 therefore makes **no speculative 3MF implementation or behavior change**. The worker/preparation boundary is generic and can be reused by a future 3MF exporter without changing its current API.

## Safety net

Collection after R6.3: **306 tests**.

Deterministic coverage with real `RC=0`:

- R1-R4: **157/157 GREEN + 33 subtests**
- R5 + existing R6/R7.2-R7.7: **80/80 GREEN + 127 subtests**
- Post-R7.7 / Z: **54/54 GREEN + 26 subtests**
- R6.1 performance benchmarks: **5/5 GREEN**, each in a fresh process
- R6.2 snapshot contracts: **5/5 GREEN**
- R6.3 async-worker contracts: **5/5 GREEN**

Total: **306/306 GREEN + 186/186 subtests**.

Pytest is executed with `filterwarnings=error`; canonical pytest segments completed with zero accepted warnings.

Additional gates:

- Master Architecture Guardrail: **5/5 GREEN, RC=0**
- `py_compile`: **350/350 OK**
- `node --check web/app.js`: **PASS**
- `python tools/release_smoke_test.py`: **Z160 PASS, RC=0**

The release-smoke helper still prints the pre-existing Python `ast.Num` deprecation warning in its legacy internal unittest path; it is unchanged from the input baseline and is outside the strict pytest suite.

## Geometry / SCAD invariance

- Core geometry + static `.scad`: **17/17 BIT-IDENTICAL** vs R6.2
- Canonical dynamic SCAD profiles: **10/10 BIT-IDENTICAL**
- `TEST3_Z160` canonical SHA256 remains `83b94bb9eccae0ec5f0b62b7f40ac0398a6e228b1cbdfd5da6ead2e38642389b`

Two runtime JSON files modified by test execution (`web/runtime/desktop_project.json`, `web/runtime/mini3d_exact.json`) were restored byte-for-byte from the R6.2 baseline before packaging.

## Acceptance conclusion

R6.3 removes the remaining obvious main-thread SCAD-generation work from normal desktop asynchronous STL/PNG export and halves artifact-pipeline canonicalization. It does so without altering the export product, exact LID reference handling, worker cancellation/staging semantics, frontend contract, or geometry.

**R6.3: PASS.**
