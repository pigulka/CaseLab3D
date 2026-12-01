"""Bezpieczne granice gniazda sztywnego progu BODY/LID.

W1746B3X rozdziela luz X/Y gniazda od jego głębokości. Ten moduł trzyma
obliczenia walidacyjne po stronie Pythona; generator SCAD ma dodatkowy,
niezależny bezpiecznik przeciwko przebiciu zewnętrznej ścianki.
"""

from __future__ import annotations

RIDGE_SOCKET_BOTTOM_MARGIN = 0.05
RIDGE_SOCKET_SKIN_MARGIN = 0.50


def effective_joint_tongue_th(params: dict) -> float:
    """Odtwarza efektywną grubość pióra z generatora SCAD."""
    side_clearance = max(float(params.get("shell_joint_clearance", 0.30)) / 2.0, 0.0)
    walls = [
        float(params.get("wall_front", 2.4)),
        float(params.get("wall_back", 2.4)),
        float(params.get("wall_left", 2.4)),
        float(params.get("wall_right", 2.4)),
    ]
    min_wall = min(walls)
    outer_skin = min(
        max(0.65 if bool(params.get("audit_tight_case", True)) else 0.80, side_clearance + 0.10),
        max(min_wall - 0.35, 0.35),
    )
    joint_th = float(params.get("shell_joint_th", 1.2))
    groove_th = max(min(joint_th + side_clearance, min_wall - outer_skin), 0.35)
    return max(min(joint_th, groove_th - side_clearance), 0.30)


def ridge_socket_depth_limits(params: dict) -> tuple[float, float, float]:
    """Zwraca ``(minimum, maksimum, efektywna_grubość_pióra)`` w mm.

    Minimum zostawia niewielki zapas za wypustką, aby dno gniazda nie było
    mechanicznym ogranicznikiem domknięcia. Maksimum gwarantuje pełną skórę
    o grubości RIDGE_SOCKET_SKIN_MARGIN od strony zewnętrznej LEFT/RIGHT.
    """
    tongue_th = effective_joint_tongue_th(params)
    projection = max(float(params.get("shell_snap_projection", 0.45)), 0.0)
    min_depth = projection + RIDGE_SOCKET_BOTTOM_MARGIN
    side_wall = min(float(params.get("wall_left", 2.4)), float(params.get("wall_right", 2.4)))
    max_depth = side_wall - tongue_th - RIDGE_SOCKET_SKIN_MARGIN
    return min_depth, max_depth, tongue_th
