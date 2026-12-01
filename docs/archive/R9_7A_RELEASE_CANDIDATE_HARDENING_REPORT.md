# CaseLab 3D — R9.7A Release Candidate Hardening

## Decision

R9.7A starts release-candidate hardening from the manually accepted R9.6N UI baseline.
The accepted Mini3D appearance is frozen; no geometry, SCAD/STL/export semantics, TFT interaction, startup behavior, or accepted progress-card placement is intentionally changed.

## Accepted UI freeze

`verification/R9_7A_UI_FREEZE_MANIFEST.json` freezes the R9.6N production UI files responsible for:
- the Mini3D exact-render progress card (`left/right = 7 px`, `bottom = 24 px`),
- balanced Mini3D width,
- compact toolbar/status proportions,
- responsive TFT left panel,
- top status/navigation appearance.

`tools/test_r9_7a_release_candidate_ui_freeze.py` verifies the manifest and guards against reintroducing the rejected R9.6L whole-app `transform/zoom` scaling experiment.

## Architecture hardening

The full-system R6 guardrail was run against R9.6N before changing production code. It exposed seven architecture violations that did not change the accepted visual result but blocked a clean RC gate:

1. two direct GUI -> `caselab_core.pcb_clearance` imports,
2. two raw mutating filesystem calls in `embedded_webview2.py`,
3. one runtime -> `caselab_ui.desktop_web_viewer` import,
4. two direct `tkinter` imports in runtime parameter history.

R9.7A closes all seven with narrow boundary changes:
- PCB clearance helpers are resolved through the existing `ui_state_manager.domain_symbol` boundary;
- Mini3D runtime-scale JSON writes use the existing UI I/O adapter;
- new pure `caselab_runtime/runtime_paths.py` computes `web/runtime` without importing UI and without mutating the filesystem;
- `app_bootstrap_workspace.py` uses that neutral runtime-path helper;
- `parameter_edit_history.py` uses the existing lazy `caselab_runtime.ui_bridge` for `tk`, `ttk`, and `messagebox`.

## Production delta vs R9.6N

Changed production files:
- `caselab_ui/preview/body_top_view_renderer.py`
- `caselab_ui/preview/selected_dimension_overlay.py`
- `caselab_ui/embedded_webview2.py`
- `caselab_runtime/app_bootstrap_workspace.py`
- `caselab_runtime/parameter_edit_history.py`

Added production file:
- `caselab_runtime/runtime_paths.py`

No production file was removed.

`caselab_core`, `caselab_geometry`, and `reference_geometry` are bit-identical to R9.6N.

## Validation

- R9 block: **281/281 PASS + 7 subtests PASS**.
- R1-R5 segmented canonical block: **187/187 PASS + 33 subtests PASS**.
- R6-R8 segmented canonical block: **107/107 PASS + 154 subtests PASS**.
- Z block: **27/27 PASS + 11 subtests PASS**.
- Total collected canonical tests: **602**.
- Therefore all **602/602 collected tests PASS** across deterministic segmented runs.
- Full-system architecture guardrail: **5/5 PASS, 0 violations**.
- R1 collection/release/environment + guardrail focused gate: **14/14 PASS**.
- Affected-path regression set: **44/44 PASS + 15 subtests PASS**.
- R9.4C/R9.5/R9.6/R9.7A focused set: **60/60 PASS**.
- Python syntax compile: **433/433 PASS**.
- JavaScript `node --check`: **12/12 PASS**.
- `tools/release_smoke_test.py`: **PASS**.

The one-process monolithic pytest run was not used as the authoritative result because it exceeded the execution window; the complete canonical collection was instead executed in deterministic R1-R5, R6-R8, R9, and Z segments whose test counts sum exactly to 602.

## Release-candidate status

R9.7A is suitable as the first RC-hardening baseline after R9.6N manual UI acceptance.
