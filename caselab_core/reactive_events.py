from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ReactiveUiStats:
    preview_requests: int = 0
    preview_immediate: int = 0
    param_changes: int = 0
    holes_changes: int = 0
    selection_changes: int = 0
