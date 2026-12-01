"""Pure helpers for compound-preset grouping and outline fitting.

FIX278W1745B1 keeps the geometry math out of Tk callbacks.  The helpers here
operate only on JSON-safe hole dictionaries, which makes the behaviour easy to
test and safe to reuse later by import/export or the web editor.
"""

from __future__ import annotations

from math import pi, sqrt
from typing import Any, Mapping


VERTICAL_FRONT_BACK = {
    "front", "front_inside", "back", "back_inside", "panel_front", "panel_back"
}
VERTICAL_LEFT_RIGHT = {"left", "left_inside", "right", "right_inside"}
HORIZONTAL_SURFACES = {"lid", "lid_inside", "bottom", "bottom_inside"}
FITTABLE_SHAPES = {"rect", "rounded", "slot", "oval"}


def _float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return float(default)


def rounded_rect_half_width_at_y(
    y: float,
    *,
    width: float,
    length: float,
    radius: float,
    margin: float = 0.0,
) -> float:
    """Half-width available inside an inset rounded rectangle at coordinate Y.

    ``margin`` is an inward safety clearance.  The returned value is measured
    from X=0 to the rounded outline.  It is suitable for clipping horizontal
    slots on LID/BOTTOM while preserving the real corner arc.
    """
    half_w = max(_float(width) / 2.0 - max(_float(margin), 0.0), 0.0)
    half_l = max(_float(length) / 2.0 - max(_float(margin), 0.0), 0.0)
    if half_w <= 0.0 or half_l <= 0.0:
        return 0.0

    r = max(min(_float(radius) - max(_float(margin), 0.0), half_w, half_l), 0.0)
    ay = abs(_float(y))
    if ay > half_l + 1e-9:
        return 0.0
    if r <= 1e-9 or ay <= half_l - r:
        return half_w

    dy = min(max(ay - (half_l - r), 0.0), r)
    return max(half_w - r + sqrt(max(r * r - dy * dy, 0.0)), 0.0)


def _clip_centered_interval(center: float, size: float, lo: float, hi: float, min_size: float) -> tuple[float, float] | None:
    """Clip a centered segment to [lo, hi], preserving only the offending end.

    If clipping would make a capsule narrower than its height, the minimum
    length is kept and the segment is anchored against the limiting edge.
    """
    center = _float(center)
    size = max(_float(size), 0.0)
    lo = _float(lo)
    hi = _float(hi)
    min_size = max(_float(min_size), 0.01)
    if hi <= lo or size <= 0.0 or hi - lo < min_size - 1e-9:
        return None

    start = center - size / 2.0
    end = center + size / 2.0
    clipped_start = max(start, lo)
    clipped_end = min(end, hi)
    if clipped_end <= clipped_start:
        return None

    clipped_size = clipped_end - clipped_start
    if clipped_size < min_size:
        if start < lo and end <= hi:
            clipped_start = lo
            clipped_end = lo + min_size
        elif end > hi and start >= lo:
            clipped_end = hi
            clipped_start = hi - min_size
        else:
            new_center = min(max(center, lo + min_size / 2.0), hi - min_size / 2.0)
            clipped_start = new_center - min_size / 2.0
            clipped_end = new_center + min_size / 2.0
        clipped_size = clipped_end - clipped_start

    return (clipped_start + clipped_end) / 2.0, clipped_size


def fit_hole_to_case_outline(
    hole: Mapping[str, Any],
    *,
    case_w: float,
    case_l: float,
    case_h: float = 0.0,
    corner_r: float,
    corner_style: str = "round",
    margin: float = 0.8,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return one hole fitted to the usable case outline.

    Behaviour by surface:
    * FRONT/BACK: width follows the actual rounded X/Z wall outline.
    * LEFT/RIGHT: width follows the actual rounded Y/Z wall outline.
    * LID/BOTTOM: width follows the actual rounded X/Y lid/bottom outline.

    W1745B1: pionowe ściany używają teraz prawdziwego łuku również względem Z.
    Dzięki temu rząd szczelin przesuwany do dolnego/górnego narożnika może mieć
    różne długości zgodne z krzywizną, zamiast jednego stałego limitu tangent.

    Funkcja celowo modyfikuje tylko poziomy wymiar W i jego poziomy środek.
    Rozstaw pionowy presetu złożonego pozostaje bez zmian.
    """
    item = dict(hole or {})
    wall = str(item.get("wall", "front") or "front").strip().lower()
    shape = str(item.get("type", "rect") or "rect").strip().lower()
    style = str(corner_style or "round").strip().lower()
    result = {
        "changed": False,
        "supported": False,
        "reason": "",
        "axis": "",
        "old_center": 0.0,
        "new_center": 0.0,
        "old_w": _float(item.get("w", 0.0)),
        "new_w": _float(item.get("w", 0.0)),
    }

    if style != "round":
        result["reason"] = "corner_style"
        return item, result
    if shape not in FITTABLE_SHAPES:
        result["reason"] = "shape"
        return item, result

    w = max(_float(item.get("w", 0.0)), 0.0)
    h = max(_float(item.get("h", 0.0)), 0.0)
    if w <= 0.0 or h <= 0.0:
        result["reason"] = "size"
        return item, result

    margin = max(_float(margin), 0.0)
    radius = max(_float(corner_r), 0.0)
    axis = ""
    center = 0.0
    lo = 0.0
    hi = 0.0

    if wall in VERTICAL_FRONT_BACK:
        axis = "x"
        center = _float(item.get(axis, 0.0))
        wall_h = max(_float(case_h), 0.0)
        if wall_h > 1e-9:
            # Z w modelu pionowych ścian jest liczone od dna (0..H), a helper
            # rounded_rect_* oczekuje osi symetrycznej względem środka.
            z_centered = _float(item.get("z", 0.0)) - wall_h / 2.0
            z_worst = max(abs(z_centered - h / 2.0), abs(z_centered + h / 2.0))
            half = rounded_rect_half_width_at_y(
                z_worst, width=case_w, length=wall_h, radius=radius, margin=margin
            )
        else:
            # Kompatybilność dla starszych wywołań/testów bez case_h.
            half = max(_float(case_w) / 2.0 - radius - margin, 0.0)
        lo, hi = -half, half
    elif wall in VERTICAL_LEFT_RIGHT:
        axis = "y"
        center = _float(item.get(axis, 0.0))
        wall_h = max(_float(case_h), 0.0)
        if wall_h > 1e-9:
            z_centered = _float(item.get("z", 0.0)) - wall_h / 2.0
            z_worst = max(abs(z_centered - h / 2.0), abs(z_centered + h / 2.0))
            half = rounded_rect_half_width_at_y(
                z_worst, width=case_l, length=wall_h, radius=radius, margin=margin
            )
        else:
            half = max(_float(case_l) / 2.0 - radius - margin, 0.0)
        lo, hi = -half, half
    elif wall in HORIZONTAL_SURFACES:
        axis = "x"
        center = _float(item.get(axis, 0.0))
        y = _float(item.get("y", 0.0))
        # The complete slot height must fit.  The point with greatest |Y| is
        # closest to the corner and therefore has the smallest X allowance.
        y_worst = max(abs(y - h / 2.0), abs(y + h / 2.0))
        half = rounded_rect_half_width_at_y(
            y_worst,
            width=case_w,
            length=case_l,
            radius=radius,
            margin=margin,
        )
        lo, hi = -half, half
    else:
        result["reason"] = "wall"
        return item, result

    result["supported"] = True
    result["axis"] = axis
    result["old_center"] = center

    # A rounded/slot/oval hole must remain at least as long as its narrow
    # dimension.  A rectangle may become shorter, but not degenerate.
    min_size = min(w, h) if shape in {"rounded", "slot", "oval"} else min(w, max(0.4, min(h, w)))
    clipped = _clip_centered_interval(center, w, lo, hi, min_size)
    if clipped is None:
        result["reason"] = "no_room"
        return item, result

    new_center, new_w = clipped
    item[axis] = new_center
    item["w"] = new_w
    if shape == "rounded":
        item["radius"] = min(max(_float(item.get("radius", 0.0)), 0.0), new_w / 2.0, h / 2.0)

    result["new_center"] = new_center
    result["new_w"] = new_w
    result["changed"] = abs(new_center - center) > 1e-9 or abs(new_w - w) > 1e-9
    result["reason"] = "changed" if result["changed"] else "inside"
    return item, result


# FIX278W1745C: ciągła geometria pionowego narożnika BODY.
_VERTICAL_WALLS = {"front", "back", "left", "right"}
_CORNER_PAIRS = {
    ("left", "front"): ("front_left", 180.0, +1.0),
    ("front", "left"): ("front_left", 270.0, -1.0),
    ("front", "right"): ("front_right", 270.0, +1.0),
    ("right", "front"): ("front_right", 360.0, -1.0),
    ("right", "back"): ("back_right", 0.0, +1.0),
    ("back", "right"): ("back_right", 90.0, -1.0),
    ("back", "left"): ("back_left", 90.0, +1.0),
    ("left", "back"): ("back_left", 180.0, -1.0),
}


def _wall_axis(wall: str) -> str:
    return "y" if wall in {"left", "right"} else "x"


def _wall_tangent_and_inward_sign(wall: str, target: str, *, case_w: float, case_l: float, radius: float):
    """Pozycja styku z łukiem i znak kierunku OD narożnika po danej ścianie."""
    hw = max(_float(case_w), 0.0) / 2.0
    hl = max(_float(case_l), 0.0) / 2.0
    r = max(_float(radius), 0.0)
    if wall in {"left", "right"}:
        if target == "front":
            return -hl + r, +1.0
        if target == "back":
            return +hl - r, -1.0
    if wall in {"front", "back"}:
        if target == "left":
            return -hw + r, +1.0
        if target == "right":
            return +hw - r, -1.0
    raise ValueError(f"Nieprawidłowa para ścian: {wall}->{target}")


def nearest_vertical_corner_target(wall: str, coordinate: float) -> str | None:
    """Zwróć sąsiednią ścianę najbliższą bieżącej pozycji elementu."""
    wall = str(wall or "").strip().lower()
    q = _float(coordinate)
    if wall in {"left", "right"}:
        return "front" if q <= 0.0 else "back"
    if wall in {"front", "back"}:
        return "left" if q <= 0.0 else "right"
    return None



def vertical_corner_wrap_group_bridge_report(holes, *, bridge_margin: float = 0.0) -> dict[str, Any]:
    """Sprawdź minimalny mostek materiału pomiędzy członami grupy w osi Z.

    Dla dwóch otworów o środkach ``z1 < z2`` rzeczywisty mostek materiału to
    ``(z2-h2/2) - (z1+h1/2)``.  W1745C3 traktuje ``bridge_margin`` jako
    minimalną szerokość tworzywa, która MUSI pozostać pomiędzy sąsiednimi
    wycięciami.  Funkcja niczego nie przesuwa ani nie ściska — jedynie pilnuje
    niezmiennika grupy.
    """
    items = [dict(h or {}) for h in list(holes or []) if isinstance(h, Mapping)]
    margin = max(_float(bridge_margin), 0.0)
    out: dict[str, Any] = {
        "supported": True, "reason": "ok", "bridge_margin": margin,
        "minimum_bridge": 1e12, "pair": None,
    }
    if len(items) < 2:
        out["minimum_bridge"] = 1e12
        return out
    rows = []
    for pos, item in enumerate(items):
        z = _float(item.get("z", 0.0))
        h = max(_float(item.get("h", 0.0)), 0.0)
        rows.append((z, h, pos, str(item.get("name", f"#{pos+1}") or f"#{pos+1}")))
    rows.sort(key=lambda row: row[0])
    min_bridge = 1e12
    worst = None
    for left, right in zip(rows, rows[1:]):
        bridge = (right[0] - right[1] / 2.0) - (left[0] + left[1] / 2.0)
        if bridge < min_bridge:
            min_bridge = bridge
            worst = (left, right)
    out["minimum_bridge"] = float(min_bridge)
    if worst is not None:
        out["pair"] = (worst[0][3], worst[1][3])
    if min_bridge < margin - 1e-9:
        out["supported"] = False
        out["reason"] = "member_bridge"
        out["required_bridge"] = margin
    return out


def _nearest_allowed_delta(lo: float, hi: float, forbidden) -> float | None:
    """Najbliższa zeru wartość z [lo,hi] po odjęciu otwartych stref zakazanych."""
    lo = _float(lo); hi = _float(hi)
    if lo > hi + 1e-12:
        return None
    intervals = [(lo, hi)]
    for f_lo, f_hi in sorted(((_float(a), _float(b)) for a, b in (forbidden or [])), key=lambda x: x[0]):
        if f_hi <= f_lo + 1e-12:
            continue
        new_intervals = []
        for a, b in intervals:
            if f_hi <= a + 1e-12 or f_lo >= b - 1e-12:
                new_intervals.append((a, b))
                continue
            # Granice strefy zakazanej są dozwolone: dokładnie na nich zostaje
            # wymagany mostek materiału.
            if a <= f_lo:
                new_intervals.append((a, min(b, f_lo)))
            if f_hi <= b:
                new_intervals.append((max(a, f_hi), b))
        intervals = [(a, b) for a, b in new_intervals if a <= b + 1e-12]
        if not intervals:
            return None
    candidates = []
    for a, b in intervals:
        candidates.append(min(max(0.0, a), b))
    if not candidates:
        return None
    return min(candidates, key=lambda value: (abs(value), value))


def vertical_corner_wrap_safety_envelope(
    hole: Mapping[str, Any],
    *,
    target_wall: str,
    case_w: float,
    case_l: float,
    case_h: float = 0.0,
    corner_r: float,
    margin: float = 0.0,
) -> dict[str, Any]:
    """Zwróć bezpieczny zakres środka szczeliny dla owijania przez narożnik.

    Margines NIE tworzy szczeliny pomiędzy ścianą źródłową, łukiem i ścianą
    docelową. Te trzy fragmenty są jedną ciągłą powierzchnią. Zapas jest
    odejmowany wyłącznie od zewnętrznych końców tej dwusciennej powierzchni
    oraz od dołu/góry BODY. Dzięki temu cały preset można przesuwać jako
    sztywną grupę bez ściskania poszczególnych członów.
    """
    item = dict(hole or {})
    source = str(item.get("corner_wrap_source_wall", item.get("wall", "")) or "").strip().lower()
    target = str(target_wall or item.get("corner_wrap_target_wall", "") or "").strip().lower()
    out: dict[str, Any] = {
        "supported": False, "reason": "", "source_wall": source, "target_wall": target,
        "margin": max(_float(margin), 0.0),
    }
    if source not in _VERTICAL_WALLS or target not in _VERTICAL_WALLS or (source, target) not in _CORNER_PAIRS:
        out["reason"] = "walls"
        return out

    r = max(_float(corner_r), 0.0)
    w = max(_float(item.get("corner_wrap_original_w", item.get("shape_fit_original_w", item.get("w", 0.0)))), 0.0)
    h = max(_float(item.get("h", 0.0)), 0.0)
    cw = max(_float(case_w), 0.0)
    cl = max(_float(case_l), 0.0)
    ch = max(_float(case_h), 0.0)
    m = max(_float(margin), 0.0)
    if r <= 1e-9 or w <= 1e-9 or h <= 1e-9:
        out["reason"] = "geometry"
        return out

    # Długości prostych odcinków pomiędzy stycznymi dwóch zaokrąglonych rogów.
    source_flat = (cl - 2.0 * r) if source in {"left", "right"} else (cw - 2.0 * r)
    target_flat = (cl - 2.0 * r) if target in {"left", "right"} else (cw - 2.0 * r)
    source_flat = max(source_flat, 0.0)
    target_flat = max(target_flat, 0.0)
    arc_len = pi * r / 2.0

    # Współrzędna powierzchniowa p: 0 = styk źródło/łuk, + = źródło,
    # - = łuk i ściana docelowa. Margines dotyczy tylko dwóch ZEWNĘTRZNYCH
    # końców; na przejściach źródło↔łuk↔cel nie ma żadnej przerwy.
    path_lo = -arc_len - target_flat + m
    path_hi = source_flat - m
    if path_hi - path_lo < w - 1e-9:
        out.update({
            "reason": "no_room_surface", "path_lo": path_lo, "path_hi": path_hi,
            "source_flat": source_flat, "target_flat": target_flat, "arc_total_length": arc_len,
        })
        return out

    source_axis = _wall_axis(source)
    source_tangent, source_sign = _wall_tangent_and_inward_sign(
        source, target, case_w=cw, case_l=cl, radius=r
    )
    logical_center = _float(item.get("corner_wrap_logical_center", item.get(source_axis, 0.0)))
    p_center = source_sign * (logical_center - source_tangent)
    p_min = path_lo + w / 2.0
    p_max = path_hi - w / 2.0

    z = _float(item.get("z", 0.0))
    if ch > 1e-9:
        z_min = m + h / 2.0
        z_max = ch - m - h / 2.0
        if z_max < z_min - 1e-9:
            out.update({"reason": "no_room_z", "z_min": z_min, "z_max": z_max})
            return out
    else:
        # Kompatybilność dla starszych testów/wywołań bez case_h.
        z_min, z_max = -1e12, 1e12

    out.update({
        "supported": True, "reason": "ok",
        "source_axis": source_axis, "source_sign": source_sign,
        "source_tangent": source_tangent, "logical_center": logical_center,
        "surface_center": p_center, "surface_center_min": p_min, "surface_center_max": p_max,
        "z": z, "z_min": z_min, "z_max": z_max,
        "path_lo": path_lo, "path_hi": path_hi,
        "source_flat": source_flat, "target_flat": target_flat, "arc_total_length": arc_len,
    })
    return out


def vertical_corner_wrap_group_safety_shift(
    holes,
    *,
    target_wall: str,
    case_w: float,
    case_l: float,
    case_h: float,
    corner_r: float,
    margin: float,
    split_z: float | None = None,
    protect_split: bool = False,
    bridge_margin: float | None = None,
) -> dict[str, Any]:
    """Najmniejsza wspólna korekta, która mieści CAŁĄ grupę w obwiedni.

    W1745C3A chroni dodatkowo linię podziału dwóch połówek BODY. Minimalny
    mostek materiału pomiędzy sąsiednimi wycięciami jest przekazywany osobno
    przez ``bridge_margin`` i nie jest utożsamiany z marginesem krawędzi.
    Żaden z warunków nie przesuwa członów osobno — wynik nadal jest jedną
    wspólną deltą.
    """
    items = [dict(h or {}) for h in list(holes or []) if isinstance(h, Mapping)]
    out: dict[str, Any] = {"supported": False, "reason": "empty", "axis_delta": 0.0, "z_delta": 0.0}
    if not items:
        return out

    # W1745C3A: margines krawędzi (``margin``) i mostek pomiędzy członami
    # są dwoma różnymi ograniczeniami mechanicznymi. ``None`` nie oznacza już
    # automatycznie użycia marginesu krawędzi jako mostka wewnętrznego.
    # Wywołujący może podać jawny minimalny mostek instancji/presetu.
    bridge = vertical_corner_wrap_group_bridge_report(
        items, bridge_margin=(0.0 if bridge_margin is None else bridge_margin)
    )
    if not bridge.get("supported"):
        out.update({"reason": "member_bridge", "detail": bridge, "bridge": bridge})
        return out

    envs = [
        vertical_corner_wrap_safety_envelope(
            h, target_wall=target_wall, case_w=case_w, case_l=case_l, case_h=case_h,
            corner_r=corner_r, margin=margin,
        )
        for h in items
    ]
    if any(not e.get("supported") for e in envs):
        bad = next(e for e in envs if not e.get("supported"))
        out.update({"reason": str(bad.get("reason", "unsupported")), "detail": bad})
        return out
    axes = {str(e.get("source_axis", "")) for e in envs}
    signs = {float(e.get("source_sign", 1.0)) for e in envs}
    if len(axes) != 1 or len(signs) != 1:
        out["reason"] = "mixed_surface"
        return out

    # Wspólna korekta w osi powierzchniowej p.
    dp_lo = max(float(e["surface_center_min"]) - float(e["surface_center"]) for e in envs)
    dp_hi = min(float(e["surface_center_max"]) - float(e["surface_center"]) for e in envs)
    dz_lo = max(float(e["z_min"]) - float(e["z"]) for e in envs)
    dz_hi = min(float(e["z_max"]) - float(e["z"]) for e in envs)
    if dp_lo > dp_hi + 1e-9:
        out.update({"reason": "group_no_room_surface", "dp_lo": dp_lo, "dp_hi": dp_hi})
        return out
    if dz_lo > dz_hi + 1e-9:
        out.update({"reason": "group_no_room_z", "dz_lo": dz_lo, "dz_hi": dz_hi})
        return out

    def nearest_zero(lo: float, hi: float) -> float:
        return min(max(0.0, lo), hi)

    dp = nearest_zero(dp_lo, dp_hi)

    # W1745C3: w trybie dwóch poziomych połówek linia shell_split_z jest
    # rzeczywistą krawędzią obu wydruków. Otwór nie może jej przecinać ani
    # dotykać bliżej niż margin. Dla całej grupy tworzymy więc zbiór zakazanych
    # wartości wspólnej delty Z i wybieramy najbliższą bezpieczną deltę.
    forbidden_dz = []
    split_value = _float(split_z) if split_z is not None else None
    if bool(protect_split) and split_value is not None and split_value > 0.0:
        m_split = max(_float(margin), 0.0)
        for item in items:
            z = _float(item.get("z", 0.0))
            h = max(_float(item.get("h", 0.0)), 0.0)
            lower_limit = split_value - m_split - h / 2.0 - z
            upper_limit = split_value + m_split + h / 2.0 - z
            forbidden_dz.append((lower_limit, upper_limit))
        dz = _nearest_allowed_delta(dz_lo, dz_hi, forbidden_dz)
        if dz is None:
            out.update({
                "reason": "group_no_room_split", "split_z": split_value,
                "forbidden_z_deltas": forbidden_dz, "bridge": bridge,
            })
            return out
    else:
        dz = nearest_zero(dz_lo, dz_hi)

    sign = next(iter(signs))
    axis = next(iter(axes))
    out.update({
        "supported": True, "reason": "ok", "source_axis": axis,
        "axis_delta": sign * dp, "surface_delta": dp, "z_delta": float(dz),
        "surface_delta_min": dp_lo, "surface_delta_max": dp_hi,
        "z_delta_min": dz_lo, "z_delta_max": dz_hi,
        "margin": max(_float(margin), 0.0),
        "bridge": bridge,
        "protect_split": bool(protect_split),
        "split_z": split_value,
        "forbidden_z_deltas": forbidden_dz,
    })
    return out


def vertical_corner_wrap_plan(
    hole: Mapping[str, Any],
    *,
    target_wall: str,
    case_w: float,
    case_l: float,
    case_h: float = 0.0,
    corner_r: float,
    margin: float = 0.0,
) -> dict[str, Any]:
    """Rozłóż poziomy otwór na: źródłową prostą, łuk i drugą ścianę.

    Oś ``W`` otworu jest traktowana jako długość po powierzchni obudowy.
    ``t=0`` leży na styku ściany źródłowej z łukiem, ``t>0`` biegnie po
    ścianie źródłowej, a ``t<0`` przez łuk i dalej po ścianie docelowej.

    Funkcja jest czysta: nie zmienia słownika wejściowego i zwraca komplet
    współrzędnych potrzebnych 2D, Mini3D i OpenSCAD.
    """
    item = dict(hole or {})
    source = str(item.get("corner_wrap_source_wall", item.get("wall", "")) or "").strip().lower()
    target = str(target_wall or item.get("corner_wrap_target_wall", "") or "").strip().lower()
    result: dict[str, Any] = {
        "supported": False,
        "reason": "",
        "source_wall": source,
        "target_wall": target,
        "corner": "",
        "source_w": 0.0,
        "target_w": 0.0,
        "arc_length": 0.0,
        "arc_a0_deg": 0.0,
        "arc_a1_deg": 0.0,
        "arc_present": False,
        "target_present": False,
    }
    if source not in _VERTICAL_WALLS or target not in _VERTICAL_WALLS or (source, target) not in _CORNER_PAIRS:
        result["reason"] = "walls"
        return result
    if str(item.get("type", "rect") or "rect").strip().lower() not in FITTABLE_SHAPES:
        result["reason"] = "shape"
        return result
    feature_mode = str(item.get("feature_mode", item.get("mode", "cut")) or "cut").strip().lower()
    if feature_mode not in {"cut", "otwór na wylot", "otwor na wylot", "hole"}:
        result["reason"] = "feature_mode"
        return result

    r = max(_float(corner_r), 0.0)
    w = max(_float(item.get("corner_wrap_original_w", item.get("shape_fit_original_w", item.get("w", 0.0)))), 0.0)
    h = max(_float(item.get("h", 0.0)), 0.0)
    if r <= 1e-9 or w <= 1e-9 or h <= 1e-9:
        result["reason"] = "geometry"
        return result

    source_axis = _wall_axis(source)
    target_axis = _wall_axis(target)
    source_tangent, source_sign = _wall_tangent_and_inward_sign(
        source, target, case_w=case_w, case_l=case_l, radius=r
    )
    target_tangent, target_sign = _wall_tangent_and_inward_sign(
        target, source, case_w=case_w, case_l=case_l, radius=r
    )

    safety = vertical_corner_wrap_safety_envelope(
        item, target_wall=target, case_w=case_w, case_l=case_l, case_h=case_h,
        corner_r=r, margin=margin,
    )
    if not safety.get("supported"):
        result["reason"] = str(safety.get("reason", "safety"))
        result["safety"] = safety
        return result
    raw_logical_center = _float(item.get("corner_wrap_logical_center", item.get(source_axis, 0.0)))
    raw_p_center = source_sign * (raw_logical_center - source_tangent)
    p_center = min(max(raw_p_center, float(safety.get("surface_center_min", raw_p_center))), float(safety.get("surface_center_max", raw_p_center)))
    logical_center = source_tangent + source_sign * p_center
    raw_z = _float(item.get("z", 0.0))
    safe_z = min(max(raw_z, float(safety.get("z_min", raw_z))), float(safety.get("z_max", raw_z)))
    p_lo = p_center - w / 2.0
    p_hi = p_center + w / 2.0
    arc_len = pi * r / 2.0

    # Część prosta po ścianie źródłowej: t in [0, +inf).
    s0 = max(p_lo, 0.0)
    s1 = max(min(p_hi, 1e12), 0.0)
    source_w = max(s1 - s0, 0.0)
    source_p = (s0 + s1) / 2.0 if source_w > 1e-9 else 0.0
    source_center = source_tangent + source_sign * source_p

    # Łuk: t in [-arc_len, 0].
    a_t0 = max(p_lo, -arc_len)
    a_t1 = min(p_hi, 0.0)
    arc_part = max(a_t1 - a_t0, 0.0)
    corner, theta_source_deg, theta_dir = _CORNER_PAIRS[(source, target)]
    if arc_part > 1e-9:
        th0 = theta_source_deg + theta_dir * (-a_t0 / r) * 180.0 / pi
        th1 = theta_source_deg + theta_dir * (-a_t1 / r) * 180.0 / pi
        arc_a0, arc_a1 = sorted((th0, th1))
    else:
        arc_a0 = arc_a1 = theta_source_deg

    # Druga ściana: t <= -arc_len. Odległość od jej styku z łukiem rośnie
    # w kierunku wnętrza tej ściany.
    t0 = p_lo
    t1 = min(p_hi, -arc_len)
    target_w = max(t1 - t0, 0.0) if t0 < -arc_len else 0.0
    if target_w > 1e-9:
        target_p = (t0 + t1) / 2.0
        target_distance = -(target_p + arc_len)
        target_center = target_tangent + target_sign * target_distance
    else:
        target_center = target_tangent

    centers = {
        "front_left": (-_float(case_w) / 2.0 + r, -_float(case_l) / 2.0 + r),
        "front_right": (+_float(case_w) / 2.0 - r, -_float(case_l) / 2.0 + r),
        "back_left": (-_float(case_w) / 2.0 + r, +_float(case_l) / 2.0 - r),
        "back_right": (+_float(case_w) / 2.0 - r, +_float(case_l) / 2.0 - r),
    }
    cx, cy = centers[corner]
    result.update({
        "supported": True,
        "reason": "ok",
        "corner": corner,
        "source_axis": source_axis,
        "target_axis": target_axis,
        "source_tangent": source_tangent,
        "source_sign": source_sign,
        "target_tangent": target_tangent,
        "target_sign": target_sign,
        "logical_center": logical_center,
        "surface_center": p_center,
        "raw_logical_center": raw_logical_center,
        "safe_z": safe_z,
        "raw_z": raw_z,
        "safety_margin": max(_float(margin), 0.0),
        "safety_surface_min": float(safety.get("surface_center_min", p_center)),
        "safety_surface_max": float(safety.get("surface_center_max", p_center)),
        "safety_z_min": float(safety.get("z_min", safe_z)),
        "safety_z_max": float(safety.get("z_max", safe_z)),
        "safety_axis_shift": logical_center - raw_logical_center,
        "safety_z_shift": safe_z - raw_z,
        "total_w": w,
        "source_center": source_center,
        "source_w": source_w,
        "target_center": target_center,
        "target_w": target_w,
        "target_present": target_w > 1e-6,
        "arc_length": arc_part,
        "arc_present": arc_part > 1e-6,
        "arc_a0_deg": arc_a0,
        "arc_a1_deg": arc_a1,
        "corner_cx": cx,
        "corner_cy": cy,
        "radius": r,
    })
    return result



def _normalize_vertical_body_wall(value: Any) -> str:
    wall = str(value or "").strip().lower()
    if wall.endswith("_inside"):
        wall = wall[:-7]
    return wall if wall in _VERTICAL_WALLS else ""


def _interval_gap(a0: float, a1: float, b0: float, b1: float) -> float:
    """Odległość dwóch domkniętych przedziałów; 0 oznacza styk/nakładanie."""
    a0, a1 = sorted((_float(a0), _float(a1)))
    b0, b1 = sorted((_float(b0), _float(b1)))
    if a1 < b0:
        return b0 - a1
    if b1 < a0:
        return a0 - b1
    return 0.0


def _wrap_surface_interval_for_regular_hole(
    hole: Mapping[str, Any],
    *,
    source_wall: str,
    target_wall: str,
    case_w: float,
    case_l: float,
    corner_r: float,
) -> tuple[float, float] | None:
    """Rzut zwykłego otworu na wspólną oś powierzchniową wrap.

    p=0 to styk SOURCE→ŁUK, p<0 biegnie przez łuk i dalej po TARGET.
    Dzięki temu kolizję można policzyć identycznie po obu ścianach bez
    sztucznego rozcinania na dwa niezależne układy współrzędnych.
    """
    wall = _normalize_vertical_body_wall(hole.get("wall", ""))
    if wall not in {source_wall, target_wall}:
        return None
    width = max(_float(hole.get("corner_wrap_original_w", hole.get("w", 0.0))), 0.0)
    if width <= 1e-9:
        return None
    r = max(_float(corner_r), 0.0)
    arc_len = pi * r / 2.0
    if wall == source_wall:
        axis = _wall_axis(source_wall)
        tangent, sign = _wall_tangent_and_inward_sign(
            source_wall, target_wall, case_w=case_w, case_l=case_l, radius=r
        )
        center = _float(hole.get(axis, 0.0))
        p_center = sign * (center - tangent)
    else:
        axis = _wall_axis(target_wall)
        tangent, sign = _wall_tangent_and_inward_sign(
            target_wall, source_wall, case_w=case_w, case_l=case_l, radius=r
        )
        center = _float(hole.get(axis, 0.0))
        distance = sign * (center - tangent)
        p_center = -arc_len - distance
    return p_center - width / 2.0, p_center + width / 2.0


def _wrap_surface_interval_for_wrapped_hole(
    hole: Mapping[str, Any],
    *,
    source_wall: str,
    target_wall: str,
    case_w: float,
    case_l: float,
    corner_r: float,
) -> tuple[float, float] | None:
    """Pełny przedział istniejącego corner-wrap w osi kandydata.

    Działa także dla wrap wykonanego w przeciwną stronę TARGET→SOURCE.
    Inne narożniki są traktowane przez ich płaskie fragmenty w funkcji
    regularnej, ponieważ ich łuk nie jest wspólny z badanym narożnikiem.
    """
    if not bool(hole.get("corner_wrap_active", False)):
        return None
    hs = _normalize_vertical_body_wall(hole.get("corner_wrap_source_wall", hole.get("wall", "")))
    ht = _normalize_vertical_body_wall(hole.get("corner_wrap_target_wall", ""))
    if {hs, ht} != {source_wall, target_wall}:
        return None
    r = max(_float(corner_r), 0.0)
    arc_len = pi * r / 2.0
    width = max(_float(hole.get("corner_wrap_original_w", hole.get("w", 0.0))), 0.0)
    if width <= 1e-9:
        return None
    axis = _wall_axis(hs)
    tangent, sign = _wall_tangent_and_inward_sign(
        hs, ht, case_w=case_w, case_l=case_l, radius=r
    )
    logical = _float(hole.get("corner_wrap_logical_center", hole.get(axis, 0.0)))
    q_center = sign * (logical - tangent)
    if hs == source_wall and ht == target_wall:
        p_center = q_center
    else:
        # q=0 jest stykiem TARGET→łuk, czyli p=-arc_len; q=-arc_len daje p=0.
        p_center = -arc_len - q_center
    return p_center - width / 2.0, p_center + width / 2.0


def vertical_corner_wrap_conflict_report(
    wrapped_holes,
    all_holes,
    *,
    case_w: float,
    case_l: float,
    corner_r: float,
    clearance: float = 0.0,
    exclude_indices=None,
) -> dict[str, Any]:
    """Wykryj konflikt wrap z istniejącymi otworami/wycięciami BODY.

    Kontrola działa w jednej osi powierzchniowej SOURCE→ŁUK→TARGET oraz w Z.
    Obejmuje zwykłe CUT/RECESS na obu sąsiednich ścianach i inne wrap na tym
    samym narożniku. Człony badanej grupy są pomijane przez ``exclude_indices``
    oraz przez wspólne ``preset_instance_id`` / ``group_id``.

    ``clearance`` to wymagany mostek materiału do *obcych* wycięć. Nie jest
    wstawiany jako przerwa na szwie ściana↔łuk↔ściana.
    """
    candidates = [dict(h or {}) for h in list(wrapped_holes or []) if isinstance(h, Mapping)]
    out: dict[str, Any] = {
        "supported": True,
        "reason": "ok",
        "clearance": max(_float(clearance), 0.0),
        "conflicts": [],
        "minimum_surface_gap": 1e12,
        "minimum_z_gap": 1e12,
    }
    if not candidates:
        return out
    first = candidates[0]
    source = _normalize_vertical_body_wall(first.get("corner_wrap_source_wall", first.get("wall", "")))
    target = _normalize_vertical_body_wall(first.get("corner_wrap_target_wall", ""))
    if (source, target) not in _CORNER_PAIRS:
        out.update({"supported": False, "reason": "walls"})
        return out

    r = max(_float(corner_r), 0.0)
    source_axis = _wall_axis(source)
    source_tangent, source_sign = _wall_tangent_and_inward_sign(
        source, target, case_w=case_w, case_l=case_l, radius=r
    )
    excluded = {int(i) for i in (exclude_indices or []) if isinstance(i, int) or str(i).isdigit()}
    candidate_instances = {str(h.get("preset_instance_id", "") or "") for h in candidates} - {""}
    candidate_groups = {str(h.get("group_id", "") or "") for h in candidates} - {""}
    required = max(_float(clearance), 0.0)

    candidate_rows = []
    for pos, hole in enumerate(candidates):
        width = max(_float(hole.get("corner_wrap_original_w", hole.get("w", 0.0))), 0.0)
        height = max(_float(hole.get("h", 0.0)), 0.0)
        if width <= 1e-9 or height <= 1e-9:
            continue
        logical = _float(hole.get("corner_wrap_logical_center", hole.get(source_axis, 0.0)))
        p_center = source_sign * (logical - source_tangent)
        z = _float(hole.get("z", 0.0))
        candidate_rows.append({
            "index": pos,
            "name": str(hole.get("name", f"#{pos+1}") or f"#{pos+1}"),
            "p0": p_center - width / 2.0,
            "p1": p_center + width / 2.0,
            "z0": z - height / 2.0,
            "z1": z + height / 2.0,
        })

    seen_external = set()
    for ext_idx, raw in enumerate(list(all_holes or [])):
        if not isinstance(raw, Mapping) or ext_idx in excluded:
            continue
        ext = dict(raw)
        if not bool(ext.get("enabled", True)):
            continue
        mode = str(ext.get("feature_mode", ext.get("mode", "cut")) or "cut").strip().lower()
        if mode in {"raised", "wypukłe", "wypukle", "add"}:
            continue
        ext_inst = str(ext.get("preset_instance_id", "") or "")
        ext_group = str(ext.get("group_id", "") or "")
        if (ext_inst and ext_inst in candidate_instances) or (ext_group and ext_group in candidate_groups):
            continue

        intervals = []
        full_wrap = _wrap_surface_interval_for_wrapped_hole(
            ext, source_wall=source, target_wall=target,
            case_w=case_w, case_l=case_l, corner_r=r,
        )
        if full_wrap is not None:
            intervals.append(full_wrap)
        else:
            flat = _wrap_surface_interval_for_regular_hole(
                ext, source_wall=source, target_wall=target,
                case_w=case_w, case_l=case_l, corner_r=r,
            )
            if flat is not None:
                intervals.append(flat)
            # Inny wrap może mieć wirtualny fragment na jednej z badanych ścian.
            if bool(ext.get("corner_wrap_active", False)):
                target_w = max(_float(ext.get("corner_wrap_target_w", 0.0)), 0.0)
                target_wall_ext = _normalize_vertical_body_wall(ext.get("corner_wrap_target_wall", ""))
                target_axis_ext = str(ext.get("corner_wrap_target_axis", "") or "")
                if target_w > 1e-9 and target_wall_ext in {source, target} and target_axis_ext in {"x", "y"}:
                    virtual = dict(ext)
                    virtual["wall"] = target_wall_ext
                    virtual[target_axis_ext] = _float(ext.get("corner_wrap_target_center", 0.0))
                    virtual["w"] = target_w
                    v_int = _wrap_surface_interval_for_regular_hole(
                        virtual, source_wall=source, target_wall=target,
                        case_w=case_w, case_l=case_l, corner_r=r,
                    )
                    if v_int is not None:
                        intervals.append(v_int)
        if not intervals:
            continue

        height = max(_float(ext.get("h", 0.0)), 0.0)
        if height <= 1e-9:
            continue
        z = _float(ext.get("z", 0.0))
        ez0, ez1 = z - height / 2.0, z + height / 2.0
        ext_name = str(ext.get("name", f"otwór #{ext_idx+1}") or f"otwór #{ext_idx+1}")
        ext_wall = _normalize_vertical_body_wall(ext.get("wall", "")) or str(ext.get("wall", "") or "")

        for crow in candidate_rows:
            for ep0, ep1 in intervals:
                gap_s = _interval_gap(crow["p0"], crow["p1"], ep0, ep1)
                gap_z = _interval_gap(crow["z0"], crow["z1"], ez0, ez1)
                # Tolerancja 0.001 mm odpowiada rozdzielczości zapisu pozycji
                # CaseLab (3 miejsca po przecinku). Bez niej bezpieczne 0.800 mm
                # po round-trip mogło wrócić jako 0.79998 i fałszywie zgłosić konflikt.
                numeric_tol = 1e-3
                overlap = gap_s <= 1e-9 and gap_z <= 1e-9
                too_close = overlap or (
                    required > numeric_tol
                    and gap_s < required - numeric_tol
                    and gap_z < required - numeric_tol
                )
                out["minimum_surface_gap"] = min(float(out["minimum_surface_gap"]), gap_s)
                out["minimum_z_gap"] = min(float(out["minimum_z_gap"]), gap_z)
                if not too_close:
                    continue
                key = (ext_idx, crow["index"])
                if key in seen_external:
                    continue
                seen_external.add(key)
                out["conflicts"].append({
                    "candidate_index": int(crow["index"]),
                    "candidate_name": crow["name"],
                    "other_index": ext_idx,
                    "other_name": ext_name,
                    "other_wall": ext_wall,
                    "surface_gap": gap_s,
                    "z_gap": gap_z,
                    "overlap": overlap,
                    "required_clearance": required,
                })
                break

    if out["conflicts"]:
        out["supported"] = False
        out["reason"] = "external_hole_conflict"
        out["first"] = dict(out["conflicts"][0])
    return out

def corner_wrap_preview_companion(hole: Mapping[str, Any]) -> dict[str, Any] | None:
    """Wirtualny płaski fragment otworu na drugiej ścianie do podglądu 2D/3D."""
    item = dict(hole or {})
    if not bool(item.get("corner_wrap_active", False)):
        return None
    target_w = max(_float(item.get("corner_wrap_target_w", 0.0)), 0.0)
    target_wall = str(item.get("corner_wrap_target_wall", "") or "").strip().lower()
    axis = str(item.get("corner_wrap_target_axis", "") or "").strip().lower()
    if target_w <= 1e-6 or target_wall not in _VERTICAL_WALLS or axis not in {"x", "y"}:
        return None
    copy = dict(item)
    copy["wall"] = target_wall
    copy[axis] = _float(item.get("corner_wrap_target_center", 0.0))
    copy["w"] = target_w
    copy["radius"] = min(max(_float(copy.get("radius", 0.0)), 0.0), target_w / 2.0, max(_float(copy.get("h", 0.0)), 0.0) / 2.0)
    copy["corner_wrap_virtual"] = True
    copy["name"] = str(copy.get("name", "")) + " · narożnik"
    return copy


def expand_corner_wrap_preview_holes(holes):
    """Dodaj tylko wirtualne fragmenty drugiej ściany; oryginały pozostają bez zmian."""
    out = []
    for item in list(holes or []):
        if not isinstance(item, Mapping):
            continue
        out.append(dict(item))
        companion = corner_wrap_preview_companion(item)
        if companion is not None:
            out.append(companion)
    return out
