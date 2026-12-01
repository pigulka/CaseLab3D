"""Wspólne opcje filtrowania wymiarów podglądu CaseLab 3D."""

from __future__ import annotations

from typing import Iterable


def _var_bool(app, attr: str, default: bool = True) -> bool:
    try:
        var = getattr(app, attr, None)
        if var is None:
            return bool(default)
        return bool(var.get())
    except Exception:
        return bool(default)


def dimension_master_enabled(app) -> bool:
    return _var_bool(app, "preview_dimension_mode_enabled_var", True)


def dimension_layer_enabled(
    app,
    layer: str,
    *,
    relevant_kinds: Iterable[str] = (),
) -> bool:
    """Zwraca, czy dana warstwa wymiarowania powinna być widoczna.

    Warstwa uwzględnia przełącznik główny, własny przełącznik kategorii oraz
    opcjonalny tryb „tylko zaznaczony element”.
    """
    if not dimension_master_enabled(app):
        return False

    attr_map = {
        "body": "preview_dimension_body_enabled_var",
        "pcb": "preview_dimension_pcb_enabled_var",
        "lid": "preview_dimension_lid_enabled_var",
        "lid_inside": "preview_dimension_lid_inside_enabled_var",
        "panels": "preview_dimension_panels_enabled_var",
    }
    attr = attr_map.get(str(layer).strip().lower())
    if attr and not _var_bool(app, attr, True):
        return False

    if not _var_bool(app, "preview_dimension_selected_only_var", False):
        return True

    selected = getattr(app, "preview_selected_element", None)
    if not isinstance(selected, dict):
        return False
    selected_kind = str(selected.get("kind", "")).strip().lower()
    allowed = {str(kind).strip().lower() for kind in relevant_kinds if str(kind).strip()}
    return bool(selected_kind and selected_kind in allowed)
