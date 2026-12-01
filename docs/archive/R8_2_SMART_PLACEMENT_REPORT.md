# CaseLab3D R8.2 — Smart Placement & Snapping Engine

## Decision

**PASS**

R8.2 introduces a unified placement engine in Core while preserving the architectural boundary established by R4/R5: the Web UI sends a placement **intent**, while Core resolves coordinates, validates margins/collisions and performs the state mutation through the canonical command layer.

Baseline: `CaseLab3D_Z160_R8_1_DIMENSION_EDITING.zip`  
Baseline SHA256: `018d4f2e2c46cf0430b8eb9b99e1bd20540cf3154f36a5e337432337649ab647`

## TDD cycle

The new contract `tools/test_r8_2_smart_placement_contract.py` was executed against the untouched R8.1 tree first.

- RED: **0/5 GREEN, 5/5 RED**
- GREEN after implementation: **5/5 GREEN, RC=0**

The initial failures corresponded exactly to the missing R8.2 capabilities: placement engine, read-only suggestions, canonical apply command, Core-side collision validation and Web snap controls/guides.

## Core placement engine

New module: `caselab_core/placement_engine.py`.

The engine is UI-independent. It maps enclosure surfaces into two-dimensional editing frames:

- FRONT / BACK: X/Z
- LEFT / RIGHT: Y/Z
- LID / BOTTOM: X/Y

Supported placement intents include:

- `center`
- `edge_left`, `edge_right`, `edge_top`, `edge_bottom`
- `corner_top_left`, `corner_top_right`, `corner_bottom_left`, `corner_bottom_right`
- symmetric grid generation

Safe coordinates account for the selected object's dimensions, requested margin and enclosure corner radius. Corner anchors therefore cannot silently place the object inside a rounded-corner exclusion region.

## Collision model

R8.2 validates two collision classes before the mutation is accepted:

1. wall/edge safety margins;
2. PCB mounting standoffs using the canonical `post_fl/fr/bl/br_*`, `body_post_d` / `post_d` and `body_post_h` / `post_h` parameters.

Standoff geometry is projected into the relevant surface rather than being tested only on BOTTOM:

- BOTTOM uses the X/Y footprint;
- FRONT/BACK use X/Z when the post reaches the corresponding wall region;
- LEFT/RIGHT use Y/Z when applicable;
- LID is checked only when the post actually reaches the lid zone.

This prevents both missed physical conflicts and false warnings on unrelated surfaces.

## Transaction and API boundary

Two public Core paths were added:

- `placement_suggest` — read-only calculation of the proposed position and collision information;
- `placement.apply` — canonical mutating command.

For `placement.apply`, coordinates supplied by an external caller are not trusted as authoritative placement results. `ProjectController` resolves the requested intent again and supplies the final changes to the dispatcher. The dispatcher then applies the position as one transaction, therefore one placement action equals one Undo step.

A placement rejected due to collision does not mutate the session. The Web boundary maps the collision to HTTP 409 with `error_type = placement_collision`.

## Web UX

The hole editor now exposes Smart Placement controls for center, four edges and four corners. The UI renders dashed snap guides and displays the placement/collision status.

For an existing object the UI sends only the placement intent through `placement.apply`. For a new unsaved hole it calls read-only `placement_suggest`, fills the draft coordinates and still creates the object through the normal canonical `hole.add` command.

The Web code does not directly mutate `loadedProject` while applying a placement intent.

The Core command contract is generic for `holes`, `texts` and `displays`; R8.2 wires the first visible toolbar to the hole editor. Ports, buttons and connector presets represented by hole objects therefore use the same engine immediately, while later UX steps can expose the same Core engine in the text/display editors without duplicating geometry logic.

## Final safety-net

- pytest collection: **316 tests**
- pytest result: **316/316 GREEN**
- internal subtests: **190/190 GREEN**
- warnings/errors under strict warnings policy: **0/0**
- R8.2 contract: **5/5 GREEN**
- Master Architecture Guardrail: **5/5 GREEN**
- `py_compile`: **354/354 OK**
- `node --check web/app.js`: **PASS**
- `release_smoke_test.py`: **Z160 PASS, RC=0**
- static Core geometry / SCAD: **17/17 BIT-IDENTICAL**
- canonical dynamic SCAD profiles: **10/10 BIT-IDENTICAL**

The final test coverage was executed in deterministic clean-process partitions. Every partition returned real `RC=0`; no test node was omitted.

## Production differential

Relative to R8.1:

- changed production files: **8**
- added production files: **1**
- removed production files: **0**

Changed:

- `caselab_core/command_dispatcher.py`
- `caselab_core/command_manifest.py`
- `caselab_core/project_controller.py`
- `caselab_core/shared_api.py`
- `caselab_web_server.py`
- `web/app.js`
- `web/index.html`
- `web/style.css`

Added:

- `caselab_core/placement_engine.py`

No Core geometry generator or canonical SCAD source was modified.

## Geometry invariance

Static geometry / SCAD: **17/17 bit-identical**.  
Generated canonical SCAD: **10/10 bit-identical**.

Canonical `TEST3_Z160` remains:

`83b94bb9eccae0ec5f0b62b7f40ac0398a6e228b1cbdfd5da6ead2e38642389b`

## Conclusion

R8.2 establishes one authoritative placement calculation path for future CAD ergonomics. Placement mathematics and collision policy now live in Core; UI code only requests an intent and visualizes the Core result. The architecture is ready for subsequent UX expansion without reintroducing direct state mutations or duplicated placement logic.
