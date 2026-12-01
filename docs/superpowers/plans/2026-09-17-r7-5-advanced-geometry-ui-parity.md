# R7.5 Advanced Geometry UI Parity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Expose Desktop-only advanced geometry controls in Web while keeping all geometry mutations in headless core and reusing the R7 command gateway.

**Architecture:** Reuse the frozen 30-command contract. Real library FAN presets use `preset.instantiate`; advanced system features are represented as reserved system presets handled headlessly by a new core service. Parametric snap/panel/bezel settings use `project.patch_params`. Web only collects intent, sends commands, and applies returned snapshots.

**Tech Stack:** Python 3, unittest, CaseLab headless core, HTTP command gateway, vanilla JS/HTML, OpenSCAD generator.

**Spec:** User-approved R7.5 request in conversation.

## Global Constraints
- No Tkinter/caselab_ui imports in new core code.
- No local project collection mutation in Web.
- Preserve R7.1 command manifest names.
- Full R1–R7 regression and R6 master guardrail must remain GREEN.

### Task 1: Safety-Net
- Create `tools/test_r7_5_advanced_geometry_ui.py` covering FAN catalog/instantiate, wallpaper, riveted theme/edge/seam, B3 cantilever, panel controls, TFT bezel, Web UI wiring, and SCAD markers.
- Verify RED before production changes.

### Task 2: Headless advanced geometry presets
- Create `caselab_core/advanced_geometry_presets.py`.
- Handle `@advanced:wallpaper`, `@advanced:edge_armor`, `@advanced:panel_seam`, `@advanced:riveted_crate`, `@advanced:cantilever_b3`.
- Reuse `wallpaper_fill`, `edge_armor`, `panel_seams`, and `riveted_theme_kit`.

### Task 3: Catalog / dispatcher integration
- Extend `ProjectCommandDispatcher._preset_instantiate()` to delegate reserved system presets.
- Load real `presets/index.json` into Web `SharedCoreAPI`.
- Enrich preset catalog with metadata for Web browsing.

### Task 4: Web controls
- Add Advanced workspace and sections for preset catalog/FAN, wallpaper/themes, cantilever/panels, TFT bezel/readiness.
- Add JS handlers using only `sendProjectCommand()` and `/api/core` catalog reads.

### Task 5: Verification
- Run R7.5 tests, node syntax check, full `test_r*.py`, R4/R5/R6 guardrails, py_compile, release smoke.
- Build sanitized ZIP and verify again from fresh extraction.
