"""Fasada kontrolera zaznaczenia i edycji elementów głównego podglądu.

FIX278W1650: implementacja została podzielona na pięć modułów tematycznych
bez zmiany publicznego API aplikacji.
"""
from __future__ import annotations

from caselab_runtime.preview_selection import (
    PreviewMultiSelectionMixin,
    PreviewClipboardToolbarMixin,
    PreviewVisibilityContextMixin,
    PreviewElementInfoMixin,
    PreviewAlignmentToolsMixin,
)


class PreviewSelectionEditController(
    PreviewMultiSelectionMixin,
    PreviewClipboardToolbarMixin,
    PreviewVisibilityContextMixin,
    PreviewElementInfoMixin,
    PreviewAlignmentToolsMixin,
):
    """Fasada pełnego API zaznaczenia i edycji elementów podglądu."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)
