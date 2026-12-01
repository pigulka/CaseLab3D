"""Responsywny układ głównego okna CaseLab 3D (W540).

Moduł pilnuje minimalnej szerokości edytora i podglądu, zachowuje proporcję
separatora po zmianie rozmiaru okna oraz ogranicza liczbę operacji layoutu.
Nie zawiera logiki projektu ani geometrii.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from dataclasses import dataclass
from typing import Any, Optional

from caselab_ui.responsive_sidebar import (
    SIDEBAR_MIN_WIDTH,
    clamp_sidebar_ratio,
)


@dataclass(slots=True)
class ResponsiveLayoutStats:
    configure_events: int = 0
    applied_updates: int = 0
    coalesced_events: int = 0
    clamped_left: int = 0
    clamped_right: int = 0
    last_width: int = 0
    last_height: int = 0
    last_sash: int = 0
    preferred_ratio: float = 0.27
    mode: str = "normal"


class ResponsiveLayoutManager:
    """Zarządza proporcjami głównego PanedWindow bez drgań separatora."""

    def __init__(
        self,
        root: Any,
        paned: Any,
        *,
        left_panel: Any | None = None,
        right_panel: Any | None = None,
        outer_frame: Any | None = None,
        min_left: int = SIDEBAR_MIN_WIDTH,
        max_left: int = 520,
        min_preview: int = 560,
        default_ratio: float = 0.27,
        debounce_ms: int = 70,
    ) -> None:
        self.root = root
        self.paned = paned
        self.left_panel = left_panel
        self.right_panel = right_panel
        self.outer_frame = outer_frame
        self.min_left = max(SIDEBAR_MIN_WIDTH, int(min_left))
        self.max_left = max(self.min_left, int(max_left))
        self.min_preview = max(360, int(min_preview))
        self.default_ratio = self._clamp_ratio(default_ratio)
        self.debounce_ms = max(20, int(debounce_ms))
        self.stats = ResponsiveLayoutStats(preferred_ratio=self.default_ratio)
        self._after_id: Optional[str] = None
        self._active = False
        self._internal_change = False
        self._last_root_size = (0, 0)
        self._last_applied_sash = 0

    @staticmethod
    def _clamp_ratio(value: float) -> float:
        try:
            return clamp_sidebar_ratio(float(value))
        except Exception:
            return 0.27

    def start(self, *, initial_sash: int | None = None) -> None:
        if self._active:
            return
        self._active = True
        if isinstance(initial_sash, int) and initial_sash > 0:
            try:
                width = max(1, int(self.paned.winfo_width()))
                if width > 100:
                    self.stats.preferred_ratio = self._clamp_ratio(initial_sash / width)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.root.bind("<Configure>", self._on_root_configure, add="+")
        self.paned.bind("<ButtonRelease-1>", self._on_sash_release, add="+")
        self.root.after_idle(lambda: self.request_update(reason="startup", immediate=True))

    def stop(self) -> None:
        self._active = False
        if self._after_id:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._after_id = None

    def set_preferred_ratio(self, ratio: float) -> None:
        """Ustawia zapamiętaną proporcję po odczycie profilu lub ręcznej zmianie."""
        self.stats.preferred_ratio = self._clamp_ratio(ratio)

    def set_preferred_sash(self, sash: int, total_width: int | None = None) -> None:
        try:
            width = int(total_width if total_width is not None else self.paned.winfo_width())
            if width > 100 and int(sash) > 0:
                self.set_preferred_ratio(int(sash) / width)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _on_root_configure(self, event: Any = None) -> None:
        if not self._active or self._internal_change:
            return
        try:
            if event is not None and getattr(event, "widget", None) is not self.root:
                return
        except Exception:
            return
        self.stats.configure_events += 1
        self.request_update(reason="configure")

    def _on_sash_release(self, _event: Any = None) -> None:
        if self._internal_change:
            return
        try:
            width = int(self.paned.winfo_width())
            sash = int(self.paned.sashpos(0))
            if width > 100 and sash > 90:
                self.stats.preferred_ratio = self._clamp_ratio(sash / width)
                self.stats.last_sash = sash
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.request_update(reason="sash-release")

    def request_update(self, *, reason: str = "layout", immediate: bool = False) -> None:
        if not self._active:
            return
        if self._after_id:
            try:
                self.root.after_cancel(self._after_id)
                self.stats.coalesced_events += 1
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._after_id = None
        if immediate:
            self.apply(reason=reason)
        else:
            self._after_id = self.root.after(
                self.debounce_ms,
                lambda r=reason: self.apply(reason=r),
            )

    def _bounds(self, width: int) -> tuple[int, int]:
        # Prawy podgląd ma zawsze pierwszeństwo przed nadmiernym rozszerzeniem edytora.
        max_from_preview = max(self.min_left, width - self.min_preview)
        max_left = min(self.max_left, max_from_preview)
        if max_left < self.min_left:
            # R9.9: sidebar ma własny reflow + scroll, więc może zejść do 250 px.
            min_left = max(SIDEBAR_MIN_WIDTH, min(self.min_left, int(width * 0.40)))
            max_left = max(min_left, width - 360)
            return min_left, max_left
        return self.min_left, max_left

    def _responsive_padding(self, width: int) -> int:
        if width < 1120:
            return 3
        if width < 1380:
            return 5
        return 8

    def apply(self, *, reason: str = "layout") -> None:
        self._after_id = None
        if not self._active:
            return
        try:
            self.root.update_idletasks()
            width = int(self.paned.winfo_width())
            height = int(self.paned.winfo_height())
            if width < 500 or height < 250:
                self.request_update(reason="await-size")
                return

            self.stats.last_width = width
            self.stats.last_height = height
            min_left, max_left = self._bounds(width)
            requested = int(round(width * self.stats.preferred_ratio))
            target = requested
            if target < min_left:
                target = min_left
                self.stats.clamped_left += 1
            if target > max_left:
                target = max_left
                self.stats.clamped_right += 1

            current = int(self.paned.sashpos(0))
            # Tryb Max podgląd oraz ręcznie zwinięty panel używają pozycji ~36–42 px.
            # Responsywny manager nie może walczyć z tym świadomym stanem UI.
            if current <= 90 and reason not in {"startup", "reset", "workspace-profile"}:
                self.stats.mode = "collapsed"
                self.stats.last_sash = current
                return
            if abs(current - target) >= 2:
                self._internal_change = True
                try:
                    self.paned.sashpos(0, target)
                finally:
                    self._internal_change = False
            self._last_applied_sash = target
            self.stats.last_sash = target
            self.stats.applied_updates += 1

            if width < 1080:
                self.stats.mode = "compact"
            elif width < 1360:
                self.stats.mode = "medium"
            else:
                self.stats.mode = "wide"

            if self.outer_frame is not None:
                try:
                    self.outer_frame.configure(padding=self._responsive_padding(width))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if self.left_panel is not None:
                try:
                    self.left_panel.configure(width=target)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if self.right_panel is not None:
                try:
                    self.right_panel.configure(width=max(360, width - target))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            # Layout nie może przerwać pracy programu.
            return

    def reset(self, ratio: float | None = None) -> None:
        self.stats.preferred_ratio = self._clamp_ratio(
            self.default_ratio if ratio is None else ratio
        )
        self.request_update(reason="reset", immediate=True)

    def snapshot(self) -> dict[str, Any]:
        return {
            "configure_events": self.stats.configure_events,
            "applied_updates": self.stats.applied_updates,
            "coalesced_events": self.stats.coalesced_events,
            "clamped_left": self.stats.clamped_left,
            "clamped_right": self.stats.clamped_right,
            "last_width": self.stats.last_width,
            "last_height": self.stats.last_height,
            "last_sash": self.stats.last_sash,
            "preferred_ratio": round(self.stats.preferred_ratio, 4),
            "mode": self.stats.mode,
        }
