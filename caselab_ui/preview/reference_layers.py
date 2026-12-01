"""Stan referencyjnych warstw podglądu 2D/3D.

Te helpery celowo NIE zmieniają flag produkcyjnych projektu.  Pozwalają jedynie
pokazać w podglądzie skonfigurowany PCB/LiPo/klapkę nawet wtedy, gdy element jest
wyłączony dla geometrii/eksportu.  Dzięki temu stary projekt nie "gubi" wymiarów
wyposażenia tylko dlatego, że jego master switch ma wartość OFF.
"""

from __future__ import annotations

from typing import Any, Mapping


def bool_value(value: Any, default: bool = False) -> bool:
    """Czytaj bool także z historycznych zapisów 0/1 i napisów ON/OFF."""
    if value is None or value == "":
        return default
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"0", "false", "off", "no", "nie"}:
            return False
        if text in {"1", "true", "on", "yes", "tak"}:
            return True
    return bool(value)


def _positive(params: Mapping[str, Any], *keys: str) -> bool:
    for key in keys:
        if key not in params:
            continue
        try:
            if float(params.get(key, 0) or 0) > 0:
                return True
        except (TypeError, ValueError):
            continue
    return False


def pcb_reference_state(params: Mapping[str, Any]) -> tuple[bool, bool]:
    """Zwróć ``(configured, enabled)`` dla płytki PCB.

    R9.1C1: jeżeli projekt niesie jawny znacznik konfiguracji referencji, ma on
    pierwszeństwo przed historycznym wnioskowaniem z dodatnich wymiarów. Brak
    znacznika zachowuje dokładnie dotychczasowe zachowanie starszych projektów.
    """
    enabled = bool_value(params.get("pcb_board_enabled", params.get("pcb_enabled", False)))
    if "pcb_reference_configured" in params:
        configured = bool_value(params.get("pcb_reference_configured", False)) or enabled
    else:
        configured = (
            ("pcb_board_w" in params or "pcb_w" in params)
            and ("pcb_board_l" in params or "pcb_board_h" in params or "pcb_l" in params)
            and _positive(params, "pcb_board_w", "pcb_w")
            and _positive(params, "pcb_board_l", "pcb_board_h", "pcb_l")
        )
    return configured, enabled


def lipo_reference_state(params: Mapping[str, Any]) -> tuple[bool, bool]:
    """Zwróć ``(configured, enabled)`` dla akumulatora LiPo."""
    enabled = bool_value(params.get("battery_lipo_enabled", params.get("lipo_enabled", False)))
    if "battery_lipo_reference_configured" in params:
        configured = bool_value(params.get("battery_lipo_reference_configured", False)) or enabled
    else:
        configured = (
            "battery_lipo_w" in params
            and "battery_lipo_l" in params
            and _positive(params, "battery_lipo_w")
            and _positive(params, "battery_lipo_l")
        )
    return configured, enabled


def lipo_hatch_reference_state(params: Mapping[str, Any]) -> tuple[bool, bool]:
    """Zwróć ``(configured, enabled)`` dla dolnej klapki LiPo.

    Sam brak klucza ``battery_lipo_hatch_enabled`` oznacza, że stary projekt nie
    definiował jeszcze tej funkcji — nie tworzymy wtedy sztucznej klapki z
    wartości domyślnych.
    """
    lipo_configured, lipo_enabled = lipo_reference_state(params)
    enabled = lipo_enabled and bool_value(
        params.get("battery_lipo_hatch_enabled", params.get("lipo_bottom_cover_enabled", False))
    )
    configured = lipo_configured and (
        "battery_lipo_hatch_enabled" in params
        or "battery_lipo_hatch_cover_th" in params
        or "lipo_bottom_cover_enabled" in params
    )
    return configured, enabled
