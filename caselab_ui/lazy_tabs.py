"""W430: kontrolowane opóźnione budowanie cięższych zakładek Tkinter."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import time
from dataclasses import dataclass
from typing import Callable, Dict, Optional


@dataclass
class LazyTabState:
    page: object
    title: str
    builder: Callable[[], None]
    built: bool = False
    building: bool = False
    build_ms: float = 0.0
    error: str = ""


class LazyTabRegistry:
    """Rejestr stron, których zawartość powstaje przy pierwszym wyborze.

    Zewnętrzne strony Notebook istnieją od startu. Dzięki temu nazwy zakładek,
    przyciski nawigacji i zapis układu nie zależą od momentu budowy zawartości.
    """

    def __init__(self, app, notebook):
        self.app = app
        self.notebook = notebook
        self._states: Dict[str, LazyTabState] = {}

    def register(self, page, title: str, builder: Callable[[], None]) -> LazyTabState:
        outer = getattr(page, "_notebook_page", page)
        state = LazyTabState(page=outer, title=str(title), builder=builder)
        self._states[str(outer)] = state
        try:
            setattr(outer, "_caselab_lazy_tab", True)
            setattr(outer, "_caselab_lazy_title", str(title))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return state

    def state_for_page(self, page) -> Optional[LazyTabState]:
        if page is None:
            return None
        outer = getattr(page, "_notebook_page", page)
        return self._states.get(str(outer))

    def ensure_selected(self) -> bool:
        try:
            selected = self.notebook.select()
        except Exception:
            return False
        return self.ensure_page(selected)

    def ensure_page(self, page) -> bool:
        state = self.state_for_page(page)
        if state is None or state.built:
            return False
        if state.building:
            return False
        state.building = True
        started = time.perf_counter()
        try:
            state.builder()
            state.built = True
            state.error = ""
            self._run_post_build_hooks()
            return True
        except Exception as exc:
            state.error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            state.build_ms = (time.perf_counter() - started) * 1000.0
            state.building = False

    def _run_post_build_hooks(self) -> None:
        # Nowo utworzone widgety dostają te same podpięcia co elementy startowe.
        for method_name in (
            "attach_manual_field_tooltips",
            "attach_global_desktop_help",
            "bind_object_editor_undo_controls",
            "bind_parameter_undo_controls",
        ):
            method = getattr(self.app, method_name, None)
            if callable(method):
                try:
                    method()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def build_all(self) -> None:
        for state in list(self._states.values()):
            self.ensure_page(state.page)

    def stats(self):
        return {
            state.title: {
                "built": state.built,
                "building": state.building,
                "build_ms": round(state.build_ms, 3),
                "error": state.error,
            }
            for state in self._states.values()
        }
