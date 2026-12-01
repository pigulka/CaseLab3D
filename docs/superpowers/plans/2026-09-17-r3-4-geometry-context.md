# R3.4 Geometry Context Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove legacy `configure_namespace()` and reverse imports from `caselab_geometry` to `caselab_app`, while preserving SCAD output and existing public foundation delegates.

**Architecture:** `caselab_geometry` owns pure geometry constants/helpers and a small `ScadGenerationContext` dataclass. `caselab_app.foundation` builds that context using app-specific resource/reference adapters and passes it explicitly to generator functions. `scad_generation.py` imports only stdlib/core/geometry modules and receives app-specific behavior exclusively through the context.

**Tech Stack:** Python 3, unittest, AST boundary tests.

**Spec:** User-approved R3.4 requirements in conversation.

## Global Constraints

- No behavioral change in generated SCAD.
- R3.1 SCAD contract must remain GREEN.
- R3.2 must be rewritten from legacy namespace contract to explicit context contract.
- R3.3 architecture boundary must become GREEN with zero violations.
- Existing R1 and R2 regressions must remain GREEN.

---

### Task 1: Pure geometry context and shared constants

**Files:**
- Create: `caselab_geometry/scad_context.py`
- Create: `caselab_geometry/hole_shapes.py`
- Modify: `caselab_app/foundation.py`

**Interfaces:**
- Produces: `ScadGenerationContext`, `default_scad_generation_context()`, `BASIC_HOLE_SHAPES`, `SPECIAL_HOLE_SHAPES`, `ALL_HOLE_SHAPES`, `round_post_circle_safe_diameter()`.

- [ ] Add immutable geometry hole-shape constants in `caselab_geometry/hole_shapes.py`.
- [ ] Add `ScadGenerationContext` dataclass with callbacks/data for resource/reference behavior.
- [ ] Move/copy pure round-post helper into geometry context module and make foundation re-export it for compatibility.
- [ ] Run focused import/compile checks.

### Task 2: Remove namespace mutation from scad_generation

**Files:**
- Modify: `caselab_geometry/scad_generation.py`

**Interfaces:**
- Consumes: `ScadGenerationContext`.
- Produces: generator functions accepting optional keyword-only `context` and no `configure_namespace` API.

- [ ] Import `json`, `math`, `textwrap` directly.
- [ ] Remove both `caselab_app` imports and `configure_namespace()`.
- [ ] Replace resource/reference globals with context fields/callbacks.
- [ ] Pass context through recursive/internal generation calls.
- [ ] Use geometry-owned `ALL_HOLE_SHAPES` and round helper.
- [ ] Run R3.1 against an explicit app-built context.

### Task 3: Foundation adapter and compatibility delegates

**Files:**
- Modify: `caselab_app/foundation.py`

**Interfaces:**
- Produces: `build_scad_generation_context()`.

- [ ] Import resource/reference functions/constants in `foundation.py`.
- [ ] Build a fresh explicit context without `globals()`.
- [ ] Update five SCAD delegates to pass `context=build_scad_generation_context()`.
- [ ] Keep existing external delegate signatures unchanged.

### Task 4: Rewrite R3.1/R3.2 and turn R3.3 GREEN

**Files:**
- Modify: `tools/test_r3_scad_generation_contract.py`
- Modify: `tools/test_r3_scad_generation_namespace_contract.py`
- Test: `tools/test_r3_architecture_boundary.py`

**Interfaces:**
- R3.2 becomes explicit context contract rather than legacy namespace mutation contract.

- [ ] Remove `configure_namespace()` setup from R3.1 and pass explicit context.
- [ ] Rewrite R3.2 to verify exact context fields/callbacks and missing-context reference fallback behavior.
- [ ] Run R3.1, R3.2, R3.3 and require GREEN.
- [ ] Run R1 + R2 regression and `py_compile`.
- [ ] Verify literal/AST zero hits for `configure_namespace` and `caselab_app` imports inside `caselab_geometry`.
