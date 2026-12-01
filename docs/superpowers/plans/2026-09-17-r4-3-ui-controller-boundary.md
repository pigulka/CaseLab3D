# R4.3 UI Controller Boundary Implementation Plan

**Goal:** Remove controller-delegate infrastructure leaks while preserving all R4.1 public behavior.

**Architecture:** Protected dimension/preview/export entry points route through a stateless UIEventDispatcher. UI runtime object state is held by UIStateManager. Concrete caselab_ui builders/wizards are isolated behind UIComponentFactory. Public method signatures remain unchanged.

**Constraints:** R4.2 must become 0 violations; R1/R2/R3/R4.1 remain green; no direct caselab_ui import in controller_delegates.py; no foundation import-star in controller layer.

- [ ] Add RED contracts for dispatcher/state manager.
- [ ] Add UIEventDispatcher and UIStateManager.
- [ ] Add UIComponentFactory for concrete view construction.
- [ ] Remove wildcard imports and route 15 protected events through dispatcher.
- [ ] Move PreviewOrchestrator cache out of controller_delegates.
- [ ] Run R4.2 and fix all remaining violations.
- [ ] Run full R1-R4 regression and package clean ZIP.
