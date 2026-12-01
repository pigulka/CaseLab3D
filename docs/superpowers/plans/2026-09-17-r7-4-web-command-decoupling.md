# R7.4 Web Command Decoupling Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove project mutation business rules from `web/app.js` and route Web edits through the R7.3 REST/SSE gateway.

**Architecture:** `web/app.js` remains presentation-only for hole/text forms, repair actions and history controls. Mutations are sent as R7.1 commands to `/api/command`; returned canonical snapshots replace browser project state. Domain normalization and safe repair-all behavior live in the headless `ProjectCommandDispatcher`. SSE `/api/events` drives preview/UI refresh using the server fingerprint.

**Tech Stack:** Python 3, unittest, vanilla JavaScript, HTTP REST, Server-Sent Events.

**Spec:** User-approved R7.4 request in the current project workflow.

## Global Constraints
- Preserve all R1-R7.3 architecture guardrails.
- No Tkinter/caselab_ui dependency in headless server/core.
- Do not duplicate mutation rules in JavaScript.
- Keep R7.1 command names and result contract version 1.0 unchanged.

---

### Task 1: R7.4 Safety-Net
- [ ] Add `tools/test_r7_4_js_decoupling.py`.
- [ ] Verify RED on the R7.3 baseline.

### Task 2: Core normalization and repair semantics
- [ ] Move hole/text normalization needed by Web into `ProjectCommandDispatcher`.
- [ ] Add safe `repair.apply` aggregate behavior without changing the manifest.
- [ ] Run R7.2/R7.4 tests.

### Task 3: Web command client
- [ ] Add `sendProjectCommand()` and canonical snapshot application.
- [ ] Replace hole/text CRUD, duplicate/mirror/series, repair and undo/redo local mutations with commands.
- [ ] Subscribe to `/api/events` and refresh UI/WebGL on `project.model.changed` fingerprint changes.
- [ ] Run JS syntax check and R7.4 tests.

### Task 4: Full verification
- [ ] Run all `tools/test_r*.py` tests.
- [ ] Run master guardrail and release smoke.
- [ ] Run `py_compile` and JS syntax check.
- [ ] Sanitize and verify the final ZIP from a fresh extraction.
