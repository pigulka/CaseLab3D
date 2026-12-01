"""Adapter pętli Tkintera dla caselab_core.preview_scheduler — R1.3."""
from __future__ import annotations

from typing import Any, Callable


class TkPreviewEventLoopAdapter:
    """Tłumaczy neutralny kontrakt schedulera na API widżetu Tkintera."""

    def __init__(self, widget: Any):
        self.widget = widget

    def call_later(self, delay_ms: int, callback: Callable[[], Any]) -> Any:
        return self.widget.after(int(delay_ms), callback)

    def cancel_call(self, handle: Any) -> None:
        self.widget.after_cancel(handle)

    def is_alive(self) -> bool:
        return bool(self.widget.winfo_exists())
