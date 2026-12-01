"""Adapter pętli Tkintera dla caselab_core.async_exporter — R1.4."""
from __future__ import annotations

from typing import Any, Callable


class TkAsyncExportEventLoopAdapter:
    """Tłumaczy neutralny kontrakt eksportera na widget.after()."""

    def __init__(self, widget: Any):
        self.widget = widget

    def call_later(self, delay_ms: int, callback: Callable[[], None]) -> Any:
        return self.widget.after(int(delay_ms), callback)
