# R8.4P1 — Dimension Validation Fast Path

## Decision

**PASS** — performance blocker from the first R8.4 freeze audit has been removed.

Baseline: `CaseLab3D_Z160_R8_3_FAST_PRESET_MANAGEMENT.zip`  
SHA256: `5a0f7c4013e660512c0876c10d0dc2cd7b721160b3ac16fe493113b483d5927a`

## Root cause

R8.1 added correct pre-mutation dimension validation at the SharedCoreAPI boundary. The implementation called `prepare_geometry_params()` for every dimension-related `project.patch_params`. That function intentionally performs a full deep copy of the project snapshot before validating it, so a simple width edit paid the cost of cloning nested holes/texts/presets.

The R8.4 HOLD audit measured this as a real public-boundary regression while the underlying `ProjectCommandDispatcher` remained fast.

## Implementation

`ProjectController.validate_dimension_patch()` now uses an allocation-light incremental validator. It reads only scalar enclosure contract fields and mirrors the existing `parameter_contract.py` invariants:

- positive case dimensions and wall/bottom/lid thicknesses,
- `LEFT + RIGHT < case_w`,
- `FRONT + BACK < case_l`,
- `bottom < case_h`,
- finite/non-negative `corner_r` and maximum half-shorter-side radius,
- positive PCB public dimensions,
- round-case diameter/wall/bottom/height rules,
- the same defaults and `round_d` / `round_wall` inheritance semantics.

The geometry module itself is unchanged. Full `prepare_geometry_params()` remains authoritative at geometry/SCAD generation boundaries.

## Validation parity

A dedicated read-only checker compared the new fast path with the previous `prepare_geometry_params()` decision for **45 curated rectangular/round cases**, including invalid numbers, missing/defaulted fields, cross-field constraints, PCB dimensions and shape switching.

Result: **45/45 parity**.

Validation microbenchmark (5000 iterations):

- previous full validation: **0.8489 ms/op**
- R8.4P1 fast path: **0.00554 ms/op**
- speedup: **153.3×**

## Same-environment A/B/C benchmark — 1000 patch_params

| Build | SharedCoreAPI | Dispatcher | API overhead |
|---|---:|---:|---:|
| R6.4 | 3.598 ms/op | 2.561 ms/op | 1.037 ms |
| R8.3 | 4.440 ms/op | 2.628 ms/op | 1.812 ms |
| R8.4P1 | **3.486 ms/op** | 2.679 ms/op | **0.806 ms** |

R8.4P1 vs R8.3: **21.5% faster**.  
R8.4P1 vs R6.4: **3.1% faster** in the representative same-environment run.  
Public API overhead reduction vs R8.3: **55.5%**.

Independent freeze harness after the patch measured:

- SharedCoreAPI: **3.385 ms/op**
- dispatcher: **2.531 ms/op**
- API overhead: **0.854 ms**
- R6.1 → current speedup: **5.46× / −81.69%**

All performance harness checks passed.

## Safety and invariants

- invalid dimensions still return the existing validation failure before command mutation,
- R8.1 HTTP contract confirms failed validation leaves the session fingerprint unchanged,
- full pytest coverage: **321/321 GREEN**, **198/198 subtests**,
- Master Architecture Guardrail: **5/5 GREEN**,
- `py_compile`: **356/356 OK**,
- `node --check web/app.js`: **PASS**,
- release smoke: **Z160 PASS**,
- static geometry/SCAD: **17/17 BIT-IDENTICAL**,
- canonical dynamic SCAD: **10/10 BIT-IDENTICAL**.

## Production scope

Exactly one production file changed relative to R8.3:

- `caselab_core/project_controller.py`

The historical R8.1 contract test was updated to require the fast validator rather than the removed direct import of `prepare_geometry_params()`.
