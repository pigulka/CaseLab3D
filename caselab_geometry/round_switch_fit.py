"""Geometria stopniowanego gniazda okrągłego mikroswitcha.

W1746B3D: parametr ``actuator_length`` oznacza rzeczywistą grubość
mniejszego kołnierza z centralnym otworem części wciskanej, mierzoną od
zewnętrznego lica obudowy do początku większej kieszeni korpusu od inside.

To rozwiązuje wcześniejszy problem, gdzie wartość była zapisywana w projekcie,
ale nie wpływała na model 3D.
"""

from __future__ import annotations

from typing import Mapping, Any, Iterable

INTEGRATED_PANEL_MODE = "scalony — udawany panel w ścianie"


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)



def resolve_round_switch_params(members: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Zwróć kanoniczne parametry okrągłego mikroswitcha dla całej grupy.

    W1746B3E: długość części wciskanej ma jedno źródło prawdy. Jeżeli człon
    ``round_switch_actuator_hole`` posiada dodatnie
    ``round_switch_actuator_length``, ta wartość ma pierwszeństwo przed starymi
    kopiami ``switch_params["actuator_length"]`` zapisanymi na innych członach.
    Dla projektów sprzed B3D, gdzie pole pomocnicze nie istnieje albo wynosi 0,
    zachowujemy kompatybilny fallback do ``switch_params``.
    """
    items = [m for m in members if isinstance(m, Mapping)]
    params: dict[str, Any] = {}

    # Najpierw szukamy pełnych parametrów na semantycznie najważniejszych
    # członach, a dopiero potem na dowolnym elemencie starszej grupy.
    for preferred_role in ("round_switch_actuator_hole", "round_switch_socket_ring", "round_switch_body_recess"):
        for item in items:
            if str(item.get("group_role") or "") != preferred_role:
                continue
            candidate = item.get("switch_params")
            if isinstance(candidate, Mapping) and candidate:
                params = dict(candidate)
                break
        if params:
            break
    if not params:
        for item in items:
            candidate = item.get("switch_params")
            if isinstance(candidate, Mapping) and candidate:
                params = dict(candidate)
                break

    actuator = next((item for item in items if str(item.get("group_role") or "") == "round_switch_actuator_hole"), None)
    if actuator is not None:
        explicit = _f(actuator.get("round_switch_actuator_length"), 0.0)
        if explicit > 1e-9:
            params["actuator_length"] = explicit

    if params:
        params["kind"] = "round_switch"
    return params

def support_thickness_for_wall(params: Mapping[str, Any], wall: str) -> float:
    """Zwróć grubość materiału, przez który przechodzi mały otwór switcha.

    Dla ``panel_front``/``panel_back`` w trybie scalonym używana jest prawdziwa
    grubość ściany BODY. Dla klasycznego osobnego panelu używana jest ``panel_th``.
    """
    wall = str(wall or "front").strip().lower()

    if wall in {"panel_front"}:
        mode = str(params.get("front_panel_mount", "") or "").strip().lower()
        return max(0.0, _f(params.get("wall_front" if mode == INTEGRATED_PANEL_MODE else "panel_th"), 0.0))
    if wall in {"panel_back"}:
        mode = str(params.get("back_panel_mount", "") or "").strip().lower()
        return max(0.0, _f(params.get("wall_back" if mode == INTEGRATED_PANEL_MODE else "panel_th"), 0.0))

    if wall in {"front", "front_inside"}:
        return max(0.0, _f(params.get("wall_front"), 0.0))
    if wall in {"back", "back_inside"}:
        return max(0.0, _f(params.get("wall_back"), 0.0))
    if wall in {"left", "left_inside"}:
        return max(0.0, _f(params.get("wall_left"), 0.0))
    if wall in {"right", "right_inside"}:
        return max(0.0, _f(params.get("wall_right"), 0.0))
    if wall in {"lid", "lid_inside"}:
        return max(0.0, _f(params.get("lid_th"), _f(params.get("shell_upper_top_th"), 0.0)))
    if wall in {"bottom", "bottom_inside"}:
        return max(0.0, _f(params.get("bottom"), 0.0))

    # Bezpieczny fallback dla niestandardowych powierzchni panelowych.
    return max(0.0, _f(params.get("panel_th"), 0.0))


def recess_depth_for_collar(params: Mapping[str, Any], wall: str, collar_length: float) -> tuple[float, float]:
    """Oblicz wybranie od inside potrzebne do uzyskania zadanego kołnierza.

    Zwraca ``(recess_depth, effective_collar_length)``.

    ``collar_length`` to grubość małego kołnierza od OUTSIDE do początku
    większej kieszeni korpusu. Jeśli wartość jest większa od grubości materiału,
    nie da się jej fizycznie uzyskać przez wybranie od inside: wybranie wynosi 0,
    a efektywny kołnierz ma grubość całej ściany/panelu.
    """
    thickness = support_thickness_for_wall(params, wall)
    desired = max(0.0, _f(collar_length, 0.0))
    if thickness <= 1e-9:
        return 0.0, desired
    effective = min(desired, thickness)
    recess = max(0.0, thickness - effective)
    return recess, effective
