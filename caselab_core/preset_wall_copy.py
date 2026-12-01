from __future__ import annotations

"""W1745D — bezpieczne kopiowanie presetów pomiędzy ścianami.

Moduł operuje na lokalnym układzie A/B powierzchni:
- FRONT/BACK: A=X, B=Z względem środka wysokości BODY,
- LEFT/RIGHT: A=Y, B=Z względem środka wysokości BODY,
- LID/BOTTOM: A=X, B=Y.

Dzięki temu kopia zachowuje wzajemny układ i położenie względem środka
powierzchni, zamiast przenosić surowe X/Y/Z pomiędzy różnymi rzutami.
"""

from copy import deepcopy
from math import cos, radians, sin
from typing import Any, Iterable, Mapping


COPY_WALLS = ("front", "back", "left", "right", "lid", "bottom")
COPY_WALL_LABELS = {
    "front": "FRONT",
    "back": "BACK",
    "left": "LEFT",
    "right": "RIGHT",
    "lid": "LID",
    "bottom": "BOTTOM",
}


def normalize_copy_wall(wall: Any) -> str:
    value = str(wall or "").strip().lower()
    return value if value in COPY_WALLS else ""


def wall_plane_fields(wall: str) -> tuple[str, str]:
    wall = normalize_copy_wall(wall)
    if wall in {"front", "back"}:
        return ("x", "z")
    if wall in {"left", "right"}:
        return ("y", "z")
    if wall in {"lid", "bottom"}:
        return ("x", "y")
    raise ValueError(f"Nieobsługiwana ściana: {wall!r}")


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _vertical_b_offset(wall: str, case_h: float) -> float:
    return max(_f(case_h), 0.0) / 2.0 if normalize_copy_wall(wall) in {"front", "back", "left", "right"} else 0.0


def restore_full_single_wall_geometry(item: Mapping[str, Any]) -> dict[str, Any]:
    """Usuń deformacje zależne od starej ściany przed utworzeniem kopii.

    Corner-wrap i shape-fit są transformacjami konkretnej powierzchni. Kopia
    na nowej ścianie zaczyna od pełnego, logicznego kształtu. Zachowujemy
    natomiast zwykłe modyfikacje W/H/R wykonane przez użytkownika.
    """
    out = deepcopy(dict(item or {}))

    # Aktywny wrap przechowuje logiczny środek oraz pełną szerokość sprzed
    # rozłożenia na source + arc + target. To jest właściwa geometria kopii.
    if bool(out.get("corner_wrap_active", False)):
        axis = str(out.get("corner_wrap_source_axis", "") or "").strip().lower()
        if axis in {"x", "y"}:
            out[axis] = _f(out.get("corner_wrap_logical_center", out.get(axis, 0.0)))
        if "corner_wrap_original_w" in out:
            out["w"] = max(_f(out.get("corner_wrap_original_w")), 0.0)
        if "corner_wrap_original_radius" in out:
            out["radius"] = max(_f(out.get("corner_wrap_original_radius")), 0.0)

    # Shape-fit skraca jedną stronę i przesuwa widoczny środek. Odtwarzamy
    # pełny kształt i środek bazowy, ale pozostawiamy ręczne parametry niezależne.
    if bool(out.get("shape_fit_active", False)):
        axis = str(out.get("shape_fit_axis", "") or "").strip().lower()
        if axis in {"x", "y"}:
            out[axis] = _f(out.get(axis, 0.0)) - _f(out.get("shape_fit_center_shift", 0.0))
        if "shape_fit_original_w" in out:
            out["w"] = max(_f(out.get("shape_fit_original_w")), 0.0)
        if "shape_fit_original_radius" in out:
            out["radius"] = max(_f(out.get("shape_fit_original_radius")), 0.0)

    for key in list(out):
        if str(key).startswith("corner_wrap_") or str(key).startswith("shape_fit_"):
            out.pop(key, None)
    return out


def item_to_local_ab(item: Mapping[str, Any], wall: str, *, case_h: float) -> tuple[float, float]:
    a_field, b_field = wall_plane_fields(wall)
    a = _f(item.get(a_field, 0.0))
    b = _f(item.get(b_field, 0.0)) - (_vertical_b_offset(wall, case_h) if b_field == "z" else 0.0)
    return a, b


def apply_local_ab(item: Mapping[str, Any], target_wall: str, a: float, b: float, *, case_h: float) -> dict[str, Any]:
    target = normalize_copy_wall(target_wall)
    if not target:
        raise ValueError(f"Nieobsługiwana ściana docelowa: {target_wall!r}")
    out = deepcopy(dict(item or {}))
    out["wall"] = target

    # Współrzędna normalna do powierzchni nie jest pozycją 2D otworu. Zerujemy
    # ją, aby nie przenosić przypadkowej wartości ze starej płaszczyzny.
    out["x"] = 0.0
    out["y"] = 0.0
    out["z"] = 0.0
    a_field, b_field = wall_plane_fields(target)
    out[a_field] = float(a)
    out[b_field] = float(b) + (_vertical_b_offset(target, case_h) if b_field == "z" else 0.0)
    return out


def _rotated_half_extents(item: Mapping[str, Any]) -> tuple[float, float]:
    w = max(_f(item.get("w", 0.0)), 0.0)
    h = max(_f(item.get("h", w)), 0.0)
    if str(item.get("type", "") or "").strip().lower() == "circle":
        d = max(w, h)
        return d / 2.0, d / 2.0
    angle = radians(_f(item.get("rotate", item.get("rotation", 0.0)), 0.0))
    ca, sa = abs(cos(angle)), abs(sin(angle))
    return (ca * w + sa * h) / 2.0, (sa * w + ca * h) / 2.0


def wall_half_extents(target_wall: str, *, case_w: float, case_l: float, case_h: float) -> tuple[float, float]:
    target = normalize_copy_wall(target_wall)
    if target in {"front", "back"}:
        return max(_f(case_w), 0.0) / 2.0, max(_f(case_h), 0.0) / 2.0
    if target in {"left", "right"}:
        return max(_f(case_l), 0.0) / 2.0, max(_f(case_h), 0.0) / 2.0
    if target in {"lid", "bottom"}:
        return max(_f(case_w), 0.0) / 2.0, max(_f(case_l), 0.0) / 2.0
    raise ValueError(f"Nieobsługiwana ściana: {target_wall!r}")


def _axis_shift_to_fit(vmin: float, vmax: float, lo: float, hi: float) -> tuple[bool, float]:
    if vmax - vmin > hi - lo + 1e-9:
        return False, 0.0
    shift = 0.0
    if vmin < lo:
        shift += lo - vmin
        vmax += lo - vmin
        vmin = lo
    if vmax > hi:
        shift += hi - vmax
    return True, shift


def fit_local_group_to_wall(
    local_items: Iterable[tuple[Mapping[str, Any], float, float]],
    target_wall: str,
    *,
    case_w: float,
    case_l: float,
    case_h: float,
    edge_margin: float = 0.0,
) -> dict[str, Any]:
    """Dopasuj całą grupę jedną deltą, bez zmiany offsetów jej członów."""
    records = [(dict(item), float(a), float(b)) for item, a, b in local_items]
    if not records:
        return {"ok": False, "reason": "empty", "items": []}
    half_a, half_b = wall_half_extents(target_wall, case_w=case_w, case_l=case_l, case_h=case_h)
    margin = max(_f(edge_margin), 0.0)
    lo_a, hi_a = -half_a + margin, half_a - margin
    lo_b, hi_b = -half_b + margin, half_b - margin
    if lo_a > hi_a or lo_b > hi_b:
        return {"ok": False, "reason": "margin_too_large", "items": []}

    amin = min(a - _rotated_half_extents(item)[0] for item, a, _b in records)
    amax = max(a + _rotated_half_extents(item)[0] for item, a, _b in records)
    bmin = min(b - _rotated_half_extents(item)[1] for item, _a, b in records)
    bmax = max(b + _rotated_half_extents(item)[1] for item, _a, b in records)
    ok_a, da = _axis_shift_to_fit(amin, amax, lo_a, hi_a)
    ok_b, db = _axis_shift_to_fit(bmin, bmax, lo_b, hi_b)
    if not (ok_a and ok_b):
        return {
            "ok": False,
            "reason": "group_too_large",
            "items": [],
            "bbox": (amin, bmin, amax, bmax),
            "limits": (lo_a, lo_b, hi_a, hi_b),
        }
    return {
        "ok": True,
        "reason": "ok",
        "delta_a": da,
        "delta_b": db,
        "items": [(item, a + da, b + db) for item, a, b in records],
        "bbox": (amin + da, bmin + db, amax + da, bmax + db),
        "limits": (lo_a, lo_b, hi_a, hi_b),
    }


def _local_rect(item: Mapping[str, Any], wall: str, *, case_h: float, margin: float = 0.0) -> tuple[float, float, float, float]:
    a, b = item_to_local_ab(item, wall, case_h=case_h)
    ha, hb = _rotated_half_extents(item)
    m = max(_f(margin), 0.0)
    return (a - ha - m, b - hb - m, a + ha + m, b + hb + m)


def _rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] <= b[0] + 1e-9 or b[2] <= a[0] + 1e-9 or a[3] <= b[1] + 1e-9 or b[3] <= a[1] + 1e-9)


def wall_copy_collision_report(
    candidates: Iterable[Mapping[str, Any]],
    existing: Iterable[Mapping[str, Any]],
    target_wall: str,
    *,
    case_h: float,
    margin: float = 0.0,
) -> dict[str, Any]:
    """Konserwatywna kolizja 2D kopii z istniejącymi otworami na target wall."""
    target = normalize_copy_wall(target_wall)
    cand = [dict(x) for x in candidates if bool(dict(x).get("enabled", True))]
    ext = [
        dict(x) for x in existing
        if bool(dict(x).get("enabled", True)) and normalize_copy_wall(dict(x).get("wall", "")) == target
    ]
    conflicts: list[dict[str, Any]] = []
    for c in cand:
        c_rect = _local_rect(c, target, case_h=case_h, margin=margin)
        for e in ext:
            e_rect = _local_rect(e, target, case_h=case_h, margin=0.0)
            if _rects_overlap(c_rect, e_rect):
                conflicts.append({
                    "candidate": str(c.get("name", "otwór") or "otwór"),
                    "existing": str(e.get("name", "otwór") or "otwór"),
                })
    return {"ok": not conflicts, "conflicts": conflicts, "count": len(conflicts)}
