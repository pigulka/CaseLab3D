"""A46 — profil RIVETED CRATE dostępny bezpośrednio w Kreatorze 2.0.

Moduł jest czysty (bez Tkintera). Normalizuje wybór formularza do tych samych
profili A44, których używa główna zakładka Otwory. Dzięki temu Kreator 2.0 nie
posiada drugiej, rozjeżdżającej się definicji stylu metalowej skrzynki.
"""
from __future__ import annotations

from typing import Any, Mapping

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
profile_names = _domain_symbol("caselab_core.riveted_theme_kit", "profile_names")

WIZARD2_RIVETED_WALL_KEYS = (
    ("lid", "riveted_crate_lid_wizard"),
    ("front", "riveted_crate_front_wizard"),
    ("back", "riveted_crate_back_wizard"),
    ("left", "riveted_crate_left_wizard"),
    ("right", "riveted_crate_right_wizard"),
    ("bottom", "riveted_crate_bottom_wizard"),
)


def normalize_riveted_crate_selection(values: Mapping[str, Any] | None) -> dict[str, Any]:
    values = values or {}
    names = tuple(profile_names())
    requested = str(values.get("riveted_crate_profile_wizard", "STANDARD") or "STANDARD").strip().upper()
    profile = requested if requested in names else "STANDARD"
    walls = [wall for wall, key in WIZARD2_RIVETED_WALL_KEYS if bool(values.get(key, False))]
    components = {
        "skin": bool(values.get("riveted_crate_skin_wizard", True)),
        "edge": bool(values.get("riveted_crate_edge_wizard", True)),
        "seam": bool(values.get("riveted_crate_seam_wizard", True)),
    }
    return {
        "enabled": bool(values.get("riveted_crate_enabled_wizard", False)),
        "profile": profile,
        "walls": walls,
        "components": components,
        "target_body": any(wall in {"front", "back", "left", "right"} for wall in walls),
        "target_lid": "lid" in walls,
    }


def riveted_crate_summary(values: Mapping[str, Any] | None) -> str:
    selection = normalize_riveted_crate_selection(values)
    if not selection["enabled"]:
        return "RIVETED CRATE: OFF"
    components = "+".join(name.upper() for name, enabled in selection["components"].items() if enabled) or "BRAK"
    walls = "/".join(w.upper() for w in selection["walls"]) or "BRAK ŚCIAN"
    return f"RIVETED CRATE {selection['profile']}: {components}; {walls}"
