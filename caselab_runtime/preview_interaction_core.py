# -*- coding: utf-8 -*-
"""FIX278W1670 — fasada modułowego rdzenia interakcji podglądu."""
from __future__ import annotations
import importlib

from caselab_runtime.preview_interaction_parts.navigation_fields import NavigationFieldsMixin
from caselab_runtime.preview_interaction_parts.drag_snap import DragSnapMixin
from caselab_runtime.preview_interaction_parts.hitbox_hover import HitboxHoverMixin
from caselab_runtime.preview_interaction_parts.multi_selection_commands import MultiSelectionCommandsMixin
from caselab_runtime.preview_interaction_parts.selection_model import SelectionModelMixin
from caselab_runtime.preview_interaction_parts.selection_actions import SelectionActionsMixin

_PART_MODULES = (
    "caselab_runtime.preview_interaction_parts.navigation_fields",
    "caselab_runtime.preview_interaction_parts.drag_snap",
    "caselab_runtime.preview_interaction_parts.hitbox_hover",
    "caselab_runtime.preview_interaction_parts.multi_selection_commands",
    "caselab_runtime.preview_interaction_parts.selection_model",
    "caselab_runtime.preview_interaction_parts.selection_actions",
)

class PreviewInteractionCoreController(
    NavigationFieldsMixin,
    DragSnapMixin,
    HitboxHoverMixin,
    MultiSelectionCommandsMixin,
    SelectionModelMixin,
    SelectionActionsMixin,
):
    """Fasada zachowująca kompletne publiczne API kontrolera W1470."""

    def __init__(self, app):
        self.app = app
        main_module = importlib.import_module(app.__class__.__module__)
        namespace = {
            name: value
            for name, value in vars(main_module).items()
            if not name.startswith("__")
        }
        for module_name in _PART_MODULES:
            module = importlib.import_module(module_name)
            for name, value in namespace.items():
                if name not in module.__dict__:
                    module.__dict__[name] = value
