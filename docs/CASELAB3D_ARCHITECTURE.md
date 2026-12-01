# CaseLab3D — Architecture Baseline after R7

## 1. Layer model

```text
Desktop UI (Tkinter)                    Web UI (HTML/JS)
        |                                      |
UIEventDispatcher / UIStateManager      REST /api/command + SSE /api/events
        |                                      |
        +----------- SharedCoreAPI ------------+
                        |
              ProjectCommandDispatcher
                        |
      ProjectCommandService / PresetService
      Advanced Geometry / Validation / Repair
                        |
                Canonical Project Model
                        |
         GeometryContext / SCAD generation
                        |
        ExportArtifactPipeline / AsyncExporter
                        |
 ScadEngineProcessRunner + FileSystem Ports
                        |
                    OpenSCAD CLI
```

## 2. Source-of-truth rules

1. **Project mutation:** 30 commands in `caselab_core/command_manifest.py`.
2. **Execution:** `ProjectCommandDispatcher` in `caselab_core/command_dispatcher.py`.
3. **Canonical state:** `canonical_project_snapshot()` + `project_fingerprint()`.
4. **Desktop integration:** in-process core/API; UI owns presentation only.
5. **Web integration:** `/api/command` and `/api/events`; `web/app.js` does not own mutation rules.
6. **Geometry:** `caselab_geometry` + explicit contexts; no Tk/UI dependency.
7. **Export:** shared `ExportArtifactPipeline`, `AsyncExporter`, process port and filesystem ports.
8. **I/O:** physical mutation is confined to designated adapters/repositories.

## 3. Boundary invariants

- `caselab_core` must not import Tkinter, `caselab_ui`, `caselab_app` or `caselab_runtime` upward.
- `caselab_runtime` remains headless and depends on explicit ports/contexts.
- `caselab_ui` reaches domain/runtime through EventBus/UIStateManager/UIEventDispatcher gateways.
- Web backend imports must not load Tkinter or `caselab_ui`.
- Web JavaScript sends commands and replaces local state with backend canonical snapshots.
- Direct disk mutations outside designated I/O adapters are forbidden by master guardrail.

## 4. R1–R7 architecture history

- **R1:** safety-net and transaction/preview boundaries.
- **R2:** OpenSCAD process isolation and `ExportFileSystemPort`.
- **R3:** `GeometryContext`, SCAD module decomposition, no App→Geometry back-coupling.
- **R4:** `UIEventDispatcher`, `UIStateManager`, 2D/WebGL event pipeline.
- **R5:** `ExportExecutionContext`, async cancellation/concurrency and export isolation.
- **R6:** full-system guardrail, headless runtime, `ApplicationFileSystemPort`, GUI bridges.
- **R7:** shared command contract/API, REST/SSE, Web decoupling, advanced geometry parity, export parity, final bit-parity verification.

## 5. Equality contract Desktop ↔ Web

For the same starting canonical project and the same ordered command sequence:

```text
canonical_project_snapshot(Desktop) == canonical_project_snapshot(Web)
project_fingerprint(Desktop)        == project_fingerprint(Web)
SCAD_SHA256(Desktop)                == SCAD_SHA256(Web)
```

R7.7 permanently enforces this contract using a compound scenario containing dimensions/panels, holes, mirror operations, texts, compound FAN 40, Wallpaper, A42 and A43.

## 6. Release guardrails

- `tools/test_r6_full_system_architecture_guardrail.py`
- `tools/test_r7_shared_command_contract.py`
- `tools/test_r7_2_headless_command_api.py`
- `tools/test_r7_3_event_gateway.py`
- `tools/test_r7_4_js_decoupling.py`
- `tools/test_r7_5_advanced_geometry_ui.py`
- `tools/test_r7_6_export_parity.py`
- `tools/test_r7_7_parity_verification.py`

A release is eligible for freeze only when these guardrails and the historical R1–R6 suite are GREEN and release smoke passes from the packaged artifact.


## 7. R7 release-freeze baseline

R7.7 is the authoritative parity freeze. The frozen cross-platform scenario has final fingerprint:

`8a50afb8871492673a2b2a864ad1741a795170a4bb5977b675d8e1dc974b7b02`

and identical Desktop/Web assembly SCAD SHA256:

`458967b61a2b3bbb51e0976073109a085e34a5e9f4225ebdb1291e5b92ca5016`

Any later change that alters only one transport path, reintroduces mutation rules into Web JavaScript, bypasses the I/O ports, or causes these paths to diverge must be treated as an architecture regression and requires an explicit new contract/version.
