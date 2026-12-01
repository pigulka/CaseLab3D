"""Pomocnicze kontrakty interakcji podglądu CaseLab 3D."""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any, Mapping, Optional


def add_preview_hitbox(app: Any, kind: str, data: Optional[Mapping[str, Any]], bbox, *, label: str = "", pad: float = 4, scale: float = 1.0) -> None:
    """Rejestruje prostokątny obszar klikalny w pikselach."""
    try:
        x1, y1, x2, y2 = bbox
        x1, x2 = sorted((float(x1), float(x2)))
        y1, y2 = sorted((float(y1), float(y2)))
        hit_data = dict(data or {})
        hit_data["_scale"] = float(scale)
        app.preview_hitboxes.append({
            "kind": kind,
            "data": hit_data,
            "bbox": (x1 - pad, y1 - pad, x2 + pad, y2 + pad),
            "label": label,
        })
    except Exception:
        return


def is_preview_selected(app: Any, kind: str, **data: Any) -> bool:
    """Sprawdza zaznaczenie pojedyncze i wielokrotne elementu podglądu."""
    try:
        if app.is_preview_element_in_multi_selection(kind, **data):
            return True
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    selected = getattr(app, "preview_selected_element", None)
    if not selected or selected.get("kind") != kind:
        return False
    selected_data = selected.get("data", {})
    return all(selected_data.get(key) == value for key, value in data.items())


def resolve_selected_text_index(app: Any) -> Optional[int]:
    """Zwraca indeks napisu aktywnego w edytorze, drzewie lub podglądzie."""
    selected_text_index = None
    try:
        if getattr(app, "editing_text_index", None) is not None:
            index = int(app.editing_text_index)
            if 0 <= index < len(getattr(app, "text_items", [])):
                selected_text_index = index
        if hasattr(app, "texts_tree"):
            selected = app.texts_tree.selection()
            if selected:
                index = int(selected[0])
                if 0 <= index < len(getattr(app, "text_items", [])):
                    selected_text_index = index
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        selected = getattr(app, "preview_selected_element", None)
        if selected and selected.get("kind") == "text":
            index = int(selected.get("data", {}).get("index"))
            if 0 <= index < len(getattr(app, "text_items", [])):
                selected_text_index = index
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return selected_text_index
