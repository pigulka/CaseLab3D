# -*- coding: utf-8 -*-
"""FIX278W1640 — fasada modułowego edytora elementów powierzchniowych."""
from __future__ import annotations

import importlib

from caselab_runtime.surface_elements.hole_presets import HolePresetOperationsMixin
from caselab_runtime.surface_elements.surface_context import SurfaceContextFiltersMixin
from caselab_runtime.surface_elements.text_editor import TextEditorMixin
from caselab_runtime.surface_elements.pcb_hole_tools import PcbHoleToolsMixin
from caselab_runtime.surface_elements.hole_editor import HoleEditorMixin


class SurfaceElementsEditorController(
    HolePresetOperationsMixin,
    SurfaceContextFiltersMixin,
    TextEditorMixin,
    PcbHoleToolsMixin,
    HoleEditorMixin,
):
    """Fasada zachowująca publiczne API edytora otworów i tekstów."""

    _MIXIN_MODULES = (
        "caselab_runtime.surface_elements.hole_presets",
        "caselab_runtime.surface_elements.surface_context",
        "caselab_runtime.surface_elements.text_editor",
        "caselab_runtime.surface_elements.pcb_hole_tools",
        "caselab_runtime.surface_elements.hole_editor",
    )

    def __init__(self, app):
        object.__setattr__(self, "app", app)
        self._bind_required_app_globals()

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _bind_required_app_globals(self):
        """Wiąże helpery aplikacji w modułach mixinów (R9.11C: przez app_port)."""
        from caselab_runtime.app_port import ensure_app_symbols_bound

        for module_name in self._MIXIN_MODULES:
            importlib.import_module(module_name)  # deklaracje app_symbols w nagłówkach
        ensure_app_symbols_bound(self.app)
