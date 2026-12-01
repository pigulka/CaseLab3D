"""A43 — ciągłe łączenia blach wokół BODY.

Moduł bez Tkintera. Przechowuje jedną konfigurację meta i przygotowuje
keep-outy dla otworów/paneli przecinających poziomy seam.
"""
from __future__ import annotations

import math
from copy import deepcopy

PANEL_SEAM_STYLES = {
    "SINGLE SEAM": {
        "mode": "recess", "height": 0.9, "depth": 0.45,
        "count": 1, "gap": 0.0, "rivets": False,
        "rivet_d": 2.4, "rivet_pitch": 18.0, "rivet_profile": "DOME",
        "rivet_height": 0.75, "rivet_head_height": 0.58,
    },
    "DOUBLE SEAM": {
        "mode": "recess", "height": 0.8, "depth": 0.45,
        "count": 2, "gap": 6.0, "rivets": False,
        "rivet_d": 2.4, "rivet_pitch": 18.0, "rivet_profile": "DOME",
        "rivet_height": 0.75, "rivet_head_height": 0.58,
    },
    "CRATE BELT": {
        "mode": "raised", "height": 3.0, "depth": 0.65,
        "count": 1, "gap": 0.0, "rivets": True,
        "rivet_d": 2.6, "rivet_pitch": 17.0, "rivet_profile": "DOME",
        "rivet_height": 0.82, "rivet_head_height": 0.64,
    },
}


def style_defaults(style: str) -> dict:
    key = str(style or "SINGLE SEAM").strip().upper()
    return deepcopy(PANEL_SEAM_STYLES.get(key, PANEL_SEAM_STYLES["SINGLE SEAM"]))


def _num(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return float(default)


def _enabled(row):
    v = row.get("enabled", True)
    if isinstance(v, str):
        return v.strip().lower() not in {"", "0", "false", "off", "nie", "no"}
    return bool(v)


def _rotated_half_extent(w, h, angle_deg):
    a = math.radians(_num(angle_deg, 0.0))
    ca, sa = abs(math.cos(a)), abs(math.sin(a))
    return (ca * w + sa * h) * 0.5, (sa * w + ca * h) * 0.5


def seam_levels(center_z, count=1, gap=0.0):
    center_z = float(center_z)
    count = max(1, min(int(count), 3))
    gap = max(float(gap), 0.0)
    if count == 1:
        return [center_z]
    if count == 2:
        return [center_z - gap / 2.0, center_z + gap / 2.0]
    return [center_z - gap, center_z, center_z + gap]


def body_keepouts(holes, params, *, clearance=1.5):
    """Zwróć lokalne keep-outy na FRONT/BACK/LEFT/RIGHT.

    Rekord przechowuje oś poziomą ściany oraz zakres Z. SCAD/FAST viewer
    może dzięki temu przerwać seam tylko lokalnie.
    """
    gap = max(_num(clearance, 1.5), 0.0)
    out = []
    for row in holes or []:
        if not isinstance(row, dict) or not _enabled(row):
            continue
        if row.get("panel_seam_config") or row.get("edge_armor_config") or row.get("wallpaper_riveted_metal"):
            continue
        wall = str(row.get("wall", "")).strip().lower().replace("-", "_")
        if wall.startswith("panel_"):
            wall = wall[6:]
        if wall not in {"front", "back", "left", "right"}:
            continue
        w = max(_num(row.get("w", row.get("d", 0.0))), 0.0)
        h = max(_num(row.get("h", w)), 0.0)
        hx, hz = _rotated_half_extent(w, h, row.get("rotate", row.get("rotation", 0.0)))
        axis = _num(row.get("x", 0.0)) if wall in {"front", "back"} else _num(row.get("y", 0.0))
        z = _num(row.get("z", 0.0))
        out.append({
            "wall": wall,
            "a": axis,
            "w": 2.0 * hx + 2.0 * gap,
            "z0": z - hz - gap,
            "z1": z + hz + gap,
        })

    # Osobne panele FRONT/BACK nie zawsze mają rekord hole.
    for side in ("front", "back"):
        if not bool(params.get(f"{side}_panel_enabled", False)):
            continue
        x = _num(params.get(f"{side}_panel_x", 0.0))
        z = _num(params.get(f"{side}_panel_z", 0.0))
        w = max(_num(params.get(f"{side}_panel_w", 0.0)), 0.0)
        h = max(_num(params.get(f"{side}_panel_h", 0.0)), 0.0)
        if w > 0 and h > 0:
            out.append({"wall": side, "a": x, "w": w + 2*gap, "z0": z-h/2-gap, "z1": z+h/2+gap})
    return out


def make_config(style, *, center_z, seam_height, depth, mode="recess", count=1,
                gap=0.0, rivets=False, rivet_d=2.4, rivet_pitch=18.0,
                rivet_profile="DOME", rivet_height=0.75, rivet_head_height=0.58,
                clearance=1.5, keepouts=None):
    levels = seam_levels(center_z, count, gap)
    return {
        "name": "RIVETED CONTINUOUS PANEL SEAMS — BODY",
        "wall": "front",
        "type": "rect",
        "feature_mode": "meta",
        "x": 0.0, "y": 0.0, "z": float(center_z), "w": 1.0, "h": 1.0, "radius": 0.0,
        "enabled": True,
        "panel_seam_config": True,
        "panel_seam_style": str(style or "SINGLE SEAM").strip().upper(),
        "panel_seam_mode": str(mode or "recess").strip().lower(),
        "panel_seam_center_z": float(center_z),
        "panel_seam_levels": [float(z) for z in levels],
        "panel_seam_height": float(seam_height),
        "panel_seam_depth": float(depth),
        "panel_seam_count": int(max(1, min(int(count), 3))),
        "panel_seam_gap": float(gap),
        "panel_seam_rivets": bool(rivets),
        "panel_seam_rivet_d": float(rivet_d),
        "panel_seam_rivet_pitch": float(rivet_pitch),
        "panel_seam_rivet_profile": str(rivet_profile or "DOME").strip().upper(),
        "panel_seam_rivet_height": float(rivet_height),
        "panel_seam_rivet_head_height": float(rivet_head_height),
        "panel_seam_clearance": float(clearance),
        "panel_seam_keepouts": deepcopy(keepouts or []),
        "_panel_seam_meta": True,
        "_ui_hidden": True,
    }
