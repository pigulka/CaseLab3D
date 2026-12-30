"""R3.3 — jawny kontrakt parametrów wejściowych domeny geometrii.

Moduł nie zawiera logiki kształtu. Jego jedyną odpowiedzialnością jest:
- wykonanie głębokiej, prywatnej migawki danych wejściowych,
- nałożenie małego zestawu stabilnych defaultów granicznych,
- odrzucenie oczywiście niespójnych wymiarów zanim trafią do generatora SCAD.

Wartości już obecne w poprawnym projekcie nie są normalizowane ani konwertowane,
dzięki czemu tekst wygenerowanego SCAD pozostaje bitowo identyczny.
"""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import logging
import math
import re
from typing import Any, Mapping

_SWALLOWED = logging.getLogger("caselab.swallowed." + __name__)


MIN_WALL_THICKNESS_MM = 0.8


_RECTANGULAR_DEFAULTS = {
    "case_w": 80.0,
    "case_l": 120.0,
    "case_h": 35.0,
    "wall_front": 2.4,
    "wall_back": 2.4,
    "wall_left": 2.4,
    "wall_right": 2.4,
    "bottom": 2.4,
    "lid_th": 2.4,
    "corner_r": 5.0,
    "pcb_board_w": 50.0,
    "pcb_board_l": 80.0,
    "fn": 64,
}

_ROUND_DEFAULTS = {
    "case_w": 80.0,
    "case_l": 80.0,
    "case_h": 35.0,
    "bottom": 2.4,
    "lid_th": 2.4,
    "wall_front": 2.4,
}


# R9.14: parametry liczbowe trafiają do SCAD dosłownie. Wartość tekstowa, która
# nie jest liczbą (np. "12 /* ... */" z obcego pliku projektu albo literówka
# "12,5"), wstrzykiwała kod OpenSCAD lub dawała niezrozumiały błąd renderu.
_STRICT_NUMBER_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


@lru_cache(maxsize=1)
def numeric_parameter_keys() -> frozenset[str]:
    """Klucze, których domyślna wartość (desktop lub WWW) jest liczbą."""
    keys = set(_RECTANGULAR_DEFAULTS) | set(_ROUND_DEFAULTS) | {"round_d", "round_wall"}
    keys |= {"pcb_x", "pcb_y", "pcb_z", "pcb_th"}
    try:
        from caselab_core.web_form_defaults import desktop_construction_defaults, web_form_defaults
    except Exception:  # pragma: no cover - zależność opcjonalna w okrojonym środowisku
        _SWALLOWED.debug("brak caselab_core.web_form_defaults", exc_info=True)
        return frozenset(keys)
    for loader in (desktop_construction_defaults, web_form_defaults):
        try:
            source = loader()
        except Exception:
            _SWALLOWED.debug("nie wczytano domyślnych %s", loader.__name__, exc_info=True)
            continue
        keys.update(
            key for key, value in source.items()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        )
    return frozenset(keys)


def _plain_number(text: str) -> int | float:
    number = float(text)
    return int(number) if number.is_integer() and "." not in text and "e" not in text.lower() else number


def _sanitize_numeric_parameters(snapshot: dict[str, Any]) -> None:
    """Odrzuca nieliczbowe wartości pól liczbowych; poprawne wartości zostawia bez zmian."""
    for key in sorted(numeric_parameter_keys() & snapshot.keys()):
        value = snapshot[key]
        if value is None or isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            if not math.isfinite(value):
                raise ValueError(f"Parametr {key!r} musi być liczbą skończoną.")
            continue
        if isinstance(value, str):
            text = value.strip()
            if _STRICT_NUMBER_RE.match(text):
                if not math.isfinite(float(text)):
                    raise ValueError(f"Parametr {key!r} musi być liczbą skończoną.")
                if text != value:
                    snapshot[key] = text
                continue
            alt = text.replace(",", ".")
            if text.count(",") == 1 and "." not in text and _STRICT_NUMBER_RE.match(alt):
                snapshot[key] = _plain_number(alt)
                continue
        raise ValueError(f"Parametr {key!r} musi być liczbą, otrzymano {value!r}.")


def _finite_number(params: Mapping[str, Any], key: str) -> float:
    value = params[key]
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Parametr geometrii {key!r} musi być liczbą, otrzymano {value!r}.") from exc
    if not math.isfinite(number):
        raise ValueError(f"Parametr geometrii {key!r} musi być liczbą skończoną.")
    return number


def _require_positive(params: Mapping[str, Any], key: str) -> float:
    number = _finite_number(params, key)
    if number <= 0.0:
        raise ValueError(f"Parametr geometrii {key!r} musi być większy od zera.")
    return number


def _require_minimum(params: Mapping[str, Any], key: str, minimum: float) -> float:
    number = _require_positive(params, key)
    if number < minimum:
        raise ValueError(
            f"Parametr geometrii {key!r} musi mieć co najmniej {minimum:.1f} mm."
        )
    return number


def _validate_rectangular(params: Mapping[str, Any]) -> None:
    case_w = _require_positive(params, "case_w")
    case_l = _require_positive(params, "case_l")
    case_h = _require_positive(params, "case_h")
    if "wall" in params:
        _require_minimum(params, "wall", MIN_WALL_THICKNESS_MM)
    wall_front = _require_minimum(params, "wall_front", MIN_WALL_THICKNESS_MM)
    wall_back = _require_minimum(params, "wall_back", MIN_WALL_THICKNESS_MM)
    wall_left = _require_minimum(params, "wall_left", MIN_WALL_THICKNESS_MM)
    wall_right = _require_minimum(params, "wall_right", MIN_WALL_THICKNESS_MM)
    bottom = _require_minimum(params, "bottom", MIN_WALL_THICKNESS_MM)
    _require_minimum(params, "lid_th", MIN_WALL_THICKNESS_MM)

    if wall_left + wall_right >= case_w:
        raise ValueError("Suma grubości ścian LEFT+RIGHT musi być mniejsza od szerokości obudowy.")
    if wall_front + wall_back >= case_l:
        raise ValueError("Suma grubości ścian FRONT+BACK musi być mniejsza od długości obudowy.")
    if bottom >= case_h:
        raise ValueError("Grubość dna musi być mniejsza od wysokości obudowy.")

    corner_r = _finite_number(params, "corner_r")
    if corner_r < 0.0:
        raise ValueError("Promień narożnika nie może być ujemny.")
    if corner_r > min(case_w, case_l) / 2.0:
        raise ValueError("Promień narożnika nie może przekraczać połowy krótszego wymiaru obudowy.")

    # Wymiary PCB są częścią publicznego kontraktu nawet przy wyłączonym
    # podglądzie PCB: inne elementy (uchwyty, keep-outy) mogą ich użyć później.
    _require_positive(params, "pcb_board_w")
    _require_positive(params, "pcb_board_l")


def _validate_round(params: Mapping[str, Any]) -> None:
    case_h = _require_positive(params, "case_h")
    bottom = _require_minimum(params, "bottom", MIN_WALL_THICKNESS_MM)
    _require_minimum(params, "lid_th", MIN_WALL_THICKNESS_MM)

    round_d = _require_positive(params, "round_d")
    round_wall = _require_minimum(params, "round_wall", MIN_WALL_THICKNESS_MM)
    if 2.0 * round_wall >= round_d:
        raise ValueError("Podwójna grubość ściany obudowy okrągłej musi być mniejsza od jej średnicy.")
    if bottom >= case_h:
        raise ValueError("Grubość dna musi być mniejsza od wysokości obudowy.")


def prepare_geometry_params(
    params: Mapping[str, Any] | None,
    *,
    shape: str = "rectangular",
) -> dict[str, Any]:
    """Zwraca prywatną, zwalidowaną migawkę parametrów geometrii.

    Funkcja nigdy nie zwraca referencji do zagnieżdżonych list/słowników
    należących do wywołującego. Nie konwertuje istniejących poprawnych wartości,
    aby nie zmieniać reprezentacji tekstowej generowanego SCAD.
    """
    if params is None:
        source: Mapping[str, Any] = {}
    elif isinstance(params, Mapping):
        source = params
    else:
        raise TypeError("Parametry geometrii muszą być Mapping albo None.")

    try:
        snapshot = deepcopy(dict(source))
    except Exception as exc:
        raise TypeError("Nie udało się wykonać izolowanej migawki parametrów geometrii.") from exc

    shape_key = str(shape or "rectangular").strip().lower()
    if shape_key in {"rect", "rectangle", "rectangular", "prostokatna", "prostokątna"}:
        for key, value in _RECTANGULAR_DEFAULTS.items():
            snapshot.setdefault(key, value)
        _sanitize_numeric_parameters(snapshot)
        _validate_rectangular(snapshot)
        return snapshot

    if shape_key in {"round", "circle", "circular", "okragla", "okrągła"}:
        for key, value in _ROUND_DEFAULTS.items():
            snapshot.setdefault(key, value)
        # Zachowujemy historyczną semantykę round_d <- case_w oraz
        # round_wall <- wall_front, zamiast wprowadzać nowe stałe.
        snapshot.setdefault("round_d", snapshot.get("case_w", 80.0))
        snapshot.setdefault("round_wall", snapshot.get("wall_front", 2.4))
        _sanitize_numeric_parameters(snapshot)
        _validate_round(snapshot)
        return snapshot

    raise ValueError(f"Nieobsługiwany typ geometrii: {shape!r}.")


__all__ = ["MIN_WALL_THICKNESS_MM", "numeric_parameter_keys", "prepare_geometry_params"]
