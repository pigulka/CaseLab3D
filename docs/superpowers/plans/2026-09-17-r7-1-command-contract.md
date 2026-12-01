# R7.1 Shared Command Contract Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Establish a canonical Desktop/Web mutation command manifest, payload schemas, canonical snapshot and fingerprint contract without implementing the R7.2 command executor.

**Architecture:** `caselab_core.command_manifest` is transport- and UI-independent. It defines command metadata, validates JSON-compatible payloads, canonicalizes project snapshots, and builds deterministic command results. R7.2 will bind these names to headless handlers.

**Tech Stack:** Python 3, dataclasses, stdlib JSON/SHA-256, unittest.

**Spec:** `docs/R7_1_COMMAND_CONTRACT.md`

## Global Constraints

- Keep `caselab_core` free of Tkinter/UI/runtime dependencies.
- Do not move Web or Desktop mutator implementations in R7.1.
- Same project snapshot must produce same SHA-256 fingerprint across transports.
- Preserve R1-R6 architecture guardrails and release smoke.

---

### Task 1: Contract Safety-Net

**Files:**
- Create: `tools/test_r7_shared_command_contract.py`

**Interfaces:**
- Consumes: future `caselab_core.command_manifest` API.
- Produces: exact command set, payload examples, deterministic snapshot/fingerprint expectations.

- [x] Write failing contract test.
- [x] Verify RED because `caselab_core.command_manifest` does not exist.

### Task 2: Canonical Manifest

**Files:**
- Create: `caselab_core/command_manifest.py`

**Interfaces:**
- Produces: `COMMAND_MANIFEST`, `CommandSpec`, `CommandEnvelope`, `validate_command_payload`, `canonical_project_snapshot`, `project_fingerprint`, `build_command_result`, `manifest_as_json`.

- [x] Define 30 canonical v1 mutating commands.
- [x] Add dependency-free JSON Schema subset validation.
- [x] Add canonical alias normalization and SHA-256 fingerprinting.
- [x] Run R7.1 tests GREEN.

### Task 3: Protocol Documentation

**Files:**
- Create: `docs/R7_1_COMMAND_CONTRACT.md`

**Interfaces:**
- Produces: transport-neutral command/output specification for R7.2/R7.4.

- [x] Document envelope, selector, standard result, command list and migration mapping.
- [x] Ensure every manifest command is mentioned by documentation test.

### Task 4: Final Regression

- [x] Run R1-R7 tests.
- [x] Run R6 master architecture guardrail.
- [x] Run release smoke.
- [x] Run full `py_compile` and remove bytecode/cache artifacts.
