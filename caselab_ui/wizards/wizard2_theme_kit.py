"""Kreator 2.0 — biblioteczne zestawy motywu całej obudowy.

A38 korzysta bezpośrednio z metadanych ``design_theme`` + ``case_kit_role``
obecnych w tej samej bibliotece presetów co główny CaseLab. Nie tworzy kopii
geometrii ani własnej listy komponentów.

Moduł jest wolny od Tkintera i służy zarówno GUI, planerowi, jak i testom.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any, Mapping

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
PresetService = _domain_symbol("caselab_core.preset_service", "PresetService")

from .wizard2_preset_library import (
    builtin_preset_catalog,
    decorative_preset_envelope,
    decorative_preset_names,
    preset_definition,
    ventilation_preset_envelope,
    ventilation_preset_names,
)

DEFAULT_CASE_THEME_KIT = "CLEAN FLOW"
CASE_THEME_ROLES = ("lid", "front", "back", "side")
PREFERRED_CASE_THEMES = (
    "CLEAN FLOW", "CLEAN EDGE",
    "INDUSTRIAL X", "INDUSTRIAL RIVET",
    "CYBER HEX", "CYBER CIRCUIT",
    "RETRO RADIO", "RETRO METER",
)


def _catalog_items(*, catalog=None, service: PresetService | None = None):
    if catalog is not None:
        try:
            return list(catalog.items())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if service is not None:
        try:
            return [(name, service.get(name)) for name in service.names()]
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return list(builtin_preset_catalog().items())


def _supported_names(*, catalog=None, service: PresetService | None = None) -> set[str]:
    return set(decorative_preset_names(catalog=catalog, service=service)) | set(
        ventilation_preset_names(catalog=catalog, service=service)
    )


def case_theme_kit_components(
    theme: str, *, catalog=None, service: PresetService | None = None
) -> dict[str, str]:
    """Zwraca ``role -> nazwa presetu`` dla kompletnego motywu.

    Wybór jest deterministyczny. Jeżeli aktywna biblioteka zawiera nadpisanie
    fabrycznej definicji o tej samej nazwie, komponent nadal wskazuje tę samą
    nazwę, a późniejsza instancjacja pobierze efektywną definicję z service.
    """
    wanted = str(theme or "").strip().upper()
    if not wanted:
        return {}
    supported = _supported_names(catalog=catalog, service=service)
    result: dict[str, str] = {}
    for name, raw in sorted(_catalog_items(catalog=catalog, service=service), key=lambda p: str(p[0]).casefold()):
        if str(name) not in supported or not isinstance(raw, Mapping):
            continue
        if str(raw.get("design_theme", "") or "").strip().upper() != wanted:
            continue
        role = str(raw.get("case_kit_role", "") or "").strip().lower()
        if role in CASE_THEME_ROLES:
            result.setdefault(role, str(name))
    return result


def case_theme_kit_names(*, catalog=None, service: PresetService | None = None) -> tuple[str, ...]:
    """Zwraca kompletne motywy mające LID/FRONT/BACK/SIDE.

    Dzięki filtrowi kompatybilności Kreator pokazuje tylko zestawy, których
    wszystkie części można bezstratnie przenieść zwykłymi rekordami ``holes``.
    """
    themes: set[str] = set()
    for _name, raw in _catalog_items(catalog=catalog, service=service):
        if not isinstance(raw, Mapping):
            continue
        theme = str(raw.get("design_theme", "") or "").strip().upper()
        if theme:
            themes.add(theme)
    complete = [
        theme for theme in themes
        if set(case_theme_kit_components(theme, catalog=catalog, service=service)) >= set(CASE_THEME_ROLES)
    ]
    preferred = [theme for theme in PREFERRED_CASE_THEMES if theme in complete]
    preferred.extend(sorted(set(complete) - set(preferred), key=str.casefold))
    return tuple(preferred)


def case_theme_component_envelope(
    preset_name: str, *, catalog=None, service: PresetService | None = None
) -> tuple[float, float]:
    """Rzeczywista obwiednia komponentu zestawu, z uwzględnieniem rotate."""
    definition = preset_definition(preset_name, catalog=catalog, service=service)
    category = str(definition.get("category", "") or "")
    if category == "Ozdobniki":
        return decorative_preset_envelope(preset_name, catalog=catalog, service=service)
    if category == "Wentylacja":
        return ventilation_preset_envelope(preset_name, catalog=catalog, service=service)
    raise ValueError(f"Nieobsługiwana kategoria komponentu zestawu: {category or preset_name}")


def case_theme_kit_summary(
    theme: str, *, catalog=None, service: PresetService | None = None
) -> str:
    parts = case_theme_kit_components(theme, catalog=catalog, service=service)
    if not parts:
        return str(theme or "")
    return " • ".join(f"{role.upper()}: {parts.get(role, '—')}" for role in CASE_THEME_ROLES)
