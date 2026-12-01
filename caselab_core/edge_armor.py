"""A42 — parametryczne okucia krawędzi RIVETED EDGE ARMOR.

Moduł jest czysty (bez Tkintera). Przechowuje konfigurację jako jeden rekord
meta na BODY i/lub LID oraz wylicza strefy keep-out dla pionowych narożników.
"""
from __future__ import annotations

import math
from copy import deepcopy

EDGE_ARMOR_STYLES = {
    "CLEAN": {
        "width": 3.5, "depth": 0.45, "rivets": False,
        "rivet_d": 2.2, "rivet_pitch": 18.0, "rivet_profile": "DOME",
        "rivet_height": 0.65, "rivet_head_height": 0.50,
    },
    "INDUSTRIAL": {
        "width": 5.0, "depth": 0.70, "rivets": True,
        "rivet_d": 2.6, "rivet_pitch": 16.0, "rivet_profile": "DOME",
        "rivet_height": 0.80, "rivet_head_height": 0.62,
    },
    "CRATE HEAVY": {
        "width": 6.5, "depth": 0.90, "rivets": True,
        "rivet_d": 2.8, "rivet_pitch": 14.0, "rivet_profile": "DOME",
        "rivet_height": 0.90, "rivet_head_height": 0.70,
    },
}

CORNERS = ("front_left", "front_right", "back_left", "back_right")


def style_defaults(style: str) -> dict:
    key = str(style or "INDUSTRIAL").strip().upper()
    return deepcopy(EDGE_ARMOR_STYLES.get(key, EDGE_ARMOR_STYLES["INDUSTRIAL"]))


def _num(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return float(default)


def _enabled(row):
    value = row.get("enabled", True)
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "nie", "no", "off"}
    return bool(value)


def _rotated_half_extent(w, h, angle_deg):
    a = math.radians(_num(angle_deg, 0.0))
    ca, sa = abs(math.cos(a)), abs(math.sin(a))
    return (ca * w + sa * h) * 0.5, (sa * w + ca * h) * 0.5


def _merge_intervals(items, z0, z1):
    clipped = []
    for a, b in items:
        a, b = max(z0, min(a, b)), min(z1, max(a, b))
        if b - a > 1e-6:
            clipped.append((a, b))
    clipped.sort()
    merged = []
    for a, b in clipped:
        if merged and a <= merged[-1][1] + 1e-6:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def _subtract_intervals(z0, z1, blocked, min_len=0.6):
    out = []
    cursor = z0
    for a, b in _merge_intervals(blocked, z0, z1):
        if a - cursor >= min_len:
            out.append((cursor, a))
        cursor = max(cursor, b)
    if z1 - cursor >= min_len:
        out.append((cursor, z1))
    return out


def _wall_axis_interval(row, wall):
    w = max(_num(row.get("w", row.get("d", 0.0)), 0.0), 0.0)
    h = max(_num(row.get("h", w), w), 0.0)
    hx, hz = _rotated_half_extent(w, h, row.get("rotate", row.get("rotation", 0.0)))
    if wall in {"front", "back"}:
        center = _num(row.get("x", 0.0))
        return center - hx, center + hx, _num(row.get("z", 0.0)) - hz, _num(row.get("z", 0.0)) + hz
    center = _num(row.get("y", 0.0))
    return center - hx, center + hx, _num(row.get("z", 0.0)) - hz, _num(row.get("z", 0.0)) + hz


def body_corner_segments(holes, params, armor_width=5.0, clearance=1.5):
    """Zwróć dozwolone zakresy Z dla każdego narożnika BODY.

    Otwór na jednej z dwóch ścian narożnika blokuje tylko lokalny zakres Z,
    jeśli jego rzut poziomy przecina płaskie skrzydło okucia.
    """
    W = max(_num(params.get("case_w", 70.0)), 1.0)
    L = max(_num(params.get("case_l", 90.0)), 1.0)
    H = max(_num(params.get("case_h", 30.0)), 1.0)
    R = max(0.0, min(_num(params.get("corner_r", 0.0)), W / 2.0, L / 2.0))
    aw = max(_num(armor_width, 5.0), 0.2)
    gap = max(_num(clearance, 1.5), 0.0)
    z0, z1 = 0.0, H

    tangent = {
        "front_left": {"front": (-W / 2 + R, -W / 2 + R + aw), "left": (-L / 2 + R, -L / 2 + R + aw)},
        "front_right": {"front": (W / 2 - R - aw, W / 2 - R), "right": (-L / 2 + R, -L / 2 + R + aw)},
        "back_left": {"back": (-W / 2 + R, -W / 2 + R + aw), "left": (L / 2 - R - aw, L / 2 - R)},
        "back_right": {"back": (W / 2 - R - aw, W / 2 - R), "right": (L / 2 - R - aw, L / 2 - R)},
    }
    blocked = {corner: [] for corner in CORNERS}

    for row in holes or []:
        if not isinstance(row, dict) or not _enabled(row):
            continue
        if row.get("edge_armor_config") or row.get("panel_seam_config") or row.get("wallpaper_riveted_metal"):
            continue
        wall = str(row.get("wall", "")).strip().lower().replace("-", "_")
        if wall.startswith("panel_"):
            wall = wall[6:]
        if wall not in {"front", "back", "left", "right"}:
            continue
        amin, amax, rz0, rz1 = _wall_axis_interval(row, wall)
        amin -= gap; amax += gap; rz0 -= gap; rz1 += gap
        for corner, by_wall in tangent.items():
            if wall not in by_wall:
                continue
            cmin, cmax = by_wall[wall]
            if amax >= cmin - gap and amin <= cmax + gap:
                blocked[corner].append((rz0, rz1))

    # Osobny panel FRONT/BACK może wejść w skrzydło okucia mimo braku rekordu hole.
    for side in ("front", "back"):
        if not bool(params.get(f"{side}_panel_enabled", False)):
            continue
        cx = _num(params.get(f"{side}_panel_x", 0.0))
        cz = _num(params.get(f"{side}_panel_z", H / 2.0))
        pw = max(_num(params.get(f"{side}_panel_w", 0.0)), 0.0)
        ph = max(_num(params.get(f"{side}_panel_h", 0.0)), 0.0)
        amin, amax = cx - pw / 2 - gap, cx + pw / 2 + gap
        rz0, rz1 = cz - ph / 2 - gap, cz + ph / 2 + gap
        for corner, by_wall in tangent.items():
            if side in by_wall:
                cmin, cmax = by_wall[side]
                if amax >= cmin - gap and amin <= cmax + gap:
                    blocked[corner].append((rz0, rz1))

    return {corner: [[round(a, 5), round(b, 5)] for a, b in _subtract_intervals(z0, z1, blocked[corner])] for corner in CORNERS}


def lid_keepouts(holes, params, clearance=1.5):
    """Proste obwiednie keep-out dla ramy LID (używane przez SCAD)."""
    gap = max(_num(clearance, 1.5), 0.0)
    out = []
    for row in holes or []:
        if not isinstance(row, dict) or not _enabled(row) or row.get("edge_armor_config") or row.get("panel_seam_config") or row.get("wallpaper_riveted_metal"):
            continue
        wall = str(row.get("wall", "")).strip().lower()
        if wall not in {"lid", "lid_inside"}:
            continue
        w = max(_num(row.get("w", row.get("d", 0.0))), 0.0)
        h = max(_num(row.get("h", w)), 0.0)
        hx, hy = _rotated_half_extent(w, h, row.get("rotate", row.get("rotation", 0.0)))
        out.append({"x": _num(row.get("x", 0.0)), "y": _num(row.get("y", 0.0)), "w": 2 * hx + 2 * gap, "h": 2 * hy + 2 * gap})
    if bool(params.get("lid_display_enabled", False)):
        x = _num(params.get("lid_display_x", 0.0)); y = _num(params.get("lid_display_y", 0.0))
        w = max(_num(params.get("lid_display_window_w", 0.0)), _num(params.get("lid_display_frame_w", 0.0))) + 2 * gap
        h = max(_num(params.get("lid_display_window_h", 0.0)), _num(params.get("lid_display_frame_h", 0.0))) + 2 * gap
        if w > 0 and h > 0:
            out.append({"x": x, "y": y, "w": w, "h": h})
    return out


def make_config(scope, style, *, width, depth, rivets, rivet_d, rivet_pitch,
                rivet_profile="DOME", rivet_height=0.8, rivet_head_height=0.62,
                clearance=1.5, segments=None, keepouts=None):
    scope = str(scope or "body").strip().lower()
    return {
        "name": f"RIVETED EDGE ARMOR — {scope.upper()}",
        "wall": "lid" if scope == "lid" else "front",
        "type": "rect",
        "feature_mode": "meta",
        "x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0, "h": 1.0, "radius": 0.0,
        "enabled": True,
        "edge_armor_config": True,
        "edge_armor_scope": scope,
        "edge_armor_style": str(style or "INDUSTRIAL").strip().upper(),
        "edge_armor_width": float(width),
        "edge_armor_depth": float(depth),
        "edge_armor_rivets": bool(rivets),
        "edge_armor_rivet_d": float(rivet_d),
        "edge_armor_rivet_pitch": float(rivet_pitch),
        "edge_armor_rivet_profile": str(rivet_profile or "DOME").strip().upper(),
        "edge_armor_rivet_height": float(rivet_height),
        "edge_armor_rivet_head_height": float(rivet_head_height),
        "edge_armor_clearance": float(clearance),
        "edge_armor_segments": deepcopy(segments or {}),
        "edge_armor_keepouts": deepcopy(keepouts or []),
        "_edge_armor_meta": True,
        "_ui_hidden": True,
    }
