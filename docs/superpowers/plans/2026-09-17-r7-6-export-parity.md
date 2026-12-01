# R7.6 Export Parity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Udostępnić Webowi te same produkcyjne zestawy STL/PNG/Print Package co Desktop przy wspólnym headless pipeline i cache po project fingerprint.

**Architecture:** `ExportArtifactPipeline` w `caselab_core` buduje artefakty przez port procesu i `ExportFileSystemPort`. `caselab_web_server.py` jest cienkim adapterem HTTP, a `web/app.js` tylko zleca operacje i prezentuje URL-e wynikowe.

**Tech Stack:** Python 3, OpenSCAD CLI, HTTP server stdlib, JavaScript, SSE/REST, unittest.

**Spec:** `docs/R7_6_EXPORT_PARITY.md`

## Global Constraints

- Brak zależności Tkinter/caselab_ui w `caselab_core` i headless serwerze.
- Mutujące I/O przez `ExportFileSystemPort` / adaptery R6.
- Cache renderów wyłącznie po kanonicznym `project_fingerprint()`.
- Brak logiki tworzenia artefaktów w JavaScript.

---

### Task 1: Safety-Net i headless artifact pipeline

**Files:**
- Create: `caselab_core/artifact_pipeline.py`
- Modify: `caselab_core/export_port.py`
- Test: `tools/test_r7_6_export_parity.py`

- [x] Napisać RED test dla Complete STL, PNG, profiles i cache.
- [x] Zaimplementować minimalny pipeline.
- [x] Dodać ZIP do jawnego filesystem portu.
- [x] Potwierdzić GREEN.

### Task 2: REST export adapter

**Files:**
- Modify: `caselab_web_server.py`
- Test: `tools/test_r7_6_export_parity.py`

- [x] Dodać profiles/complete-stl/png-viewset/package.
- [x] Mapować wyniki wyłącznie na `/downloads/...`.
- [x] Testować pobieralne ZIP-y przez rzeczywisty klient HTTP.

### Task 3: Web export workspace

**Files:**
- Modify: `web/index.html`
- Modify: `web/app.js`
- Modify: `web/style.css`

- [x] Dodać profil, trzy akcje i PNG gallery.
- [x] Zachować frontend jako cienkiego klienta API.
- [x] `node --check web/app.js`.

### Task 4: Weryfikacja wydaniowa

- [x] R1–R7.6 full regression.
- [x] R6 master guardrail.
- [x] `py_compile`.
- [x] Real OpenSCAD STL + PNG smoke.
- [x] Release smoke Z160.
- [ ] Finalny ZIP i ponowna walidacja z rozpakowanego artefaktu.
