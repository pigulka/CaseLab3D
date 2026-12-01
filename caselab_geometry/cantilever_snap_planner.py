"""Planowanie bezkolizyjnego rozmieszczenia zatrzasków BODY/LID.

W1746B3 dodaje domyślny tryb ``outward LID``: elastyczny języczek jest
wycięty w zewnętrznej skórze ściany LID i ugina się na zewnątrz. Odcinek
zaczepowy zachodzi w płytką kieszeń BODY od strony zewnętrznej, dlatego
zatrzask nie zabiera przestrzeni PCB przy LEFT/RIGHT. Tryb B2 (języczek BODY
uginany do wnętrza) pozostaje jako zgodność wsteczna po ustawieniu
``shell_cantilever_outward = 0``.
"""

from __future__ import annotations

import math


def _f(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return float(default)


def _b(value, default=False):
    if isinstance(value, str):
        s = value.strip().lower()
        if s in {"0", "false", "nie", "no", "off", ""}:
            return False
        if s in {"1", "true", "tak", "yes", "on"}:
            return True
    if value is None:
        return bool(default)
    return bool(value)


def is_outward(params):
    """B3: nowy tryb jest domyślny; 0 zachowuje geometrię B2."""
    return _b((params or {}).get("shell_cantilever_outward", True), True)


def _wall_name(item):
    if not isinstance(item, dict):
        return ""
    return str(item.get("wall") or item.get("side") or item.get("target") or "").strip().lower().replace("-", "_").replace(" ", "_")


def _item_yz_extent(item):
    """Konserwatywny obrys elementu na rozwiniętej ścianie LEFT/RIGHT (Y/Z)."""
    y = _f(item.get("y", 0.0), 0.0)
    z = _f(item.get("z", 0.0), 0.0)
    w = max(abs(_f(item.get("w", 1.0), 1.0)), 0.05)
    h = max(abs(_f(item.get("h", w), w)), 0.05)
    d = max(abs(_f(item.get("d", 0.0), 0.0)), 0.0)
    shape = str(item.get("shape", item.get("type", "")) or "").lower()
    if shape in {"circle", "round", "hole", "cylinder"} and d > 0:
        w = h = d
    rot = math.radians(_f(item.get("rotate", item.get("rotation", 0.0)), 0.0))
    if abs(rot) > 1e-9:
        c, s = abs(math.cos(rot)), abs(math.sin(rot))
        w, h = w * c + h * s, w * s + h * c
    return y, z, w, h




def outward_cross_section(params, wall_th):
    """B3G: efektywny przekrój zatrzasku dla podanej grubości ściany.

    Funkcja jest liczbowym odpowiednikiem ograniczeń użytych w SCAD/Mini3D.
    Ułatwia testy i pokazuje, czy zadane wysunięcie haka zostanie faktycznie
    zachowane w materiale.
    """
    p = params or {}
    wall = max(_f(wall_th, 0.0), 0.01)
    clr = max(_f(p.get("shell_cantilever_clearance"), 0.25), 0.0)
    requested_t = max(_f(p.get("shell_cantilever_t"), 1.2), 0.65)
    requested_hook = max(_f(p.get("shell_cantilever_hook"), 0.8), 0.12)
    receiver_skin = min(max(0.35, wall * 0.15), max(wall - 0.70, 0.30))
    depth_clear = min(max(clr * 0.25, 0.04), 0.08)
    tongue = max(0.50, min(requested_t, max(wall * 0.40, 0.70), max(wall - receiver_skin - depth_clear - 0.14, 0.50)))
    hook_cap = max(wall - tongue - receiver_skin - depth_clear - 0.02, 0.10)
    hook = min(requested_hook, hook_cap)
    return {
        "wall": wall, "tongue_depth": tongue, "receiver_skin": receiver_skin,
        "depth_clearance": depth_clear, "requested_hook": requested_hook,
        "hook_projection": hook, "hook_cap": hook_cap,
    }

def snap_geometry(params):
    p = params or {}
    split = _f(p.get("shell_split_z"), _f(p.get("case_h"), 35.0) / 2.0)
    bottom = _f(p.get("bottom"), 2.4)
    width = max(_f(p.get("shell_cantilever_w"), 6.0), 2.0)
    thick = max(_f(p.get("shell_cantilever_t"), 1.2), 0.5)
    length = max(_f(p.get("shell_cantilever_len"), 12.0), 3.0)
    anchor = max(_f(p.get("shell_cantilever_anchor"), 2.0), 0.5)
    keep = max(_f(p.get("shell_cantilever_keepout"), 1.0), 0.0)
    hook_clearance = max(_f(p.get("shell_cantilever_clearance"), 0.25), 0.0)
    pcb_clearance = max(_f(p.get("shell_cantilever_pcb_clearance"), 0.30), 0.0)
    case_h = max(_f(p.get("case_h"), 35.0), bottom + 1.0)
    roof = max(_f(p.get("shell_upper_top_th"), _f(p.get("lid_th"), 2.4)), 0.8)

    if is_outward(p):
        # Języczek jest częścią LID: pracuje od linii podziału do góry, a jego
        # krótki koniec zachodzi na BODY po stronie zewnętrznej.
        overlap = max(anchor, max(_f(p.get("shell_cantilever_hook_h"), 1.2), 0.45) + 0.70)
        flex_top = min(split + length, case_h - roof - 0.55)
        if flex_top < split + 2.0:
            flex_top = min(case_h - roof - 0.25, split + 2.0)
        return {
            "mode": "outward_lid", "split": split, "bottom": bottom,
            "width": width, "thick": thick, "length": length,
            "anchor": anchor, "overlap": overlap, "keep": keep,
            "beam_gap": 0.0, "pcb_clearance": pcb_clearance,
            "z0": split - overlap - keep,
            "z1": flex_top + keep,
            "z_material0": split - overlap,
            "z_material1": flex_top,
        }

    # B2 compatibility: języczek BODY wystający do wnętrza.
    beam_gap = min(max(hook_clearance * 0.35, 0.04), 0.14)
    z_base = max(split - anchor, bottom + 0.15)
    z_top = min(z_base + max(length, anchor + 2.0), case_h - roof - 0.65)
    return {
        "mode": "inward_body", "split": split, "bottom": bottom,
        "width": width, "thick": thick, "length": length,
        "anchor": anchor, "overlap": anchor, "keep": keep,
        "beam_gap": beam_gap, "pcb_clearance": pcb_clearance,
        "z0": z_base - keep, "z1": max(z_top, z_base + 1.2) + keep,
        "z_material0": z_base, "z_material1": max(z_top, z_base + 1.2),
    }


def y_limits(params):
    p = params or {}
    case_l = max(_f(p.get("case_l"), 120.0), 20.0)
    wf = max(_f(p.get("wall_front"), 2.4), 0.2)
    wb = max(_f(p.get("wall_back"), 2.4), 0.2)
    corner_r = max(_f(p.get("corner_r"), 0.0), 0.0)
    corner_style = str(p.get("corner_style", "") or "").lower()
    g = snap_geometry(p)
    corner_guard = max(2.5, (corner_r + 0.8) if "round" in corner_style or corner_r > 0.01 else 2.5)
    half_w = g["width"] / 2.0 + g["keep"]
    lo = -case_l / 2.0 + wf + corner_guard + half_w
    hi = case_l / 2.0 - wb - corner_guard - half_w
    if hi < lo:
        mid = (hi + lo) / 2.0
        return mid, mid
    return lo, hi


def _intervals_overlap(a0, a1, b0, b1, clearance=0.0):
    c = max(_f(clearance, 0.0), 0.0)
    return (a1 + c) >= b0 and (b1 + c) >= a0


def _aabb_overlap(a, b, clearance=0.0):
    return (
        _intervals_overlap(a[0], a[1], b[0], b[1], clearance)
        and _intervals_overlap(a[2], a[3], b[2], b[3], clearance)
        and _intervals_overlap(a[4], a[5], b[4], b[5], clearance)
    )


def _snap_material_aabb(params, side, y_pos):
    """Rzeczywista objętość trybu B2, wystająca do wnętrza."""
    p = params or {}
    side = str(side).lower()
    g = snap_geometry(p)
    case_w = max(_f(p.get("case_w"), 80.0), 10.0)
    wl = max(_f(p.get("wall_left"), 2.4), 0.2)
    wr = max(_f(p.get("wall_right"), 2.4), 0.2)
    inner_face = -case_w / 2.0 + wl if side == "left" else case_w / 2.0 - wr
    inward_depth = g.get("beam_gap", 0.0) + g["thick"]
    if side == "left":
        x0, x1 = inner_face, inner_face + inward_depth
    else:
        x0, x1 = inner_face - inward_depth, inner_face
    y0, y1 = y_pos - g["width"] / 2.0, y_pos + g["width"] / 2.0
    return (x0, x1, y0, y1, g["z_material0"], g["z_material1"])


def _pcb_boxes(params):
    p = params or {}
    if not _b(p.get("pcb_board_enabled", False), False):
        return []
    x = _f(p.get("pcb_board_x"), 0.0); y = _f(p.get("pcb_board_y"), 0.0); z = _f(p.get("pcb_board_z"), 0.0)
    w = max(_f(p.get("pcb_board_w"), 0.0), 0.0); l = max(_f(p.get("pcb_board_l"), 0.0), 0.0)
    th = max(_f(p.get("pcb_board_th"), 1.6), 0.0)
    bot = max(_f(p.get("pcb_components_bottom_h"), 0.0), 0.0); top = max(_f(p.get("pcb_components_top_h"), 0.0), 0.0)
    if w <= 0 or l <= 0:
        return []
    x0, x1 = x - w / 2.0, x + w / 2.0; y0, y1 = y - l / 2.0, y + l / 2.0
    boxes = []
    if bot > 0: boxes.append(("PCB elementy dolne", (x0, x1, y0, y1, z - bot, z)))
    if th > 0: boxes.append(("PCB laminat", (x0, x1, y0, y1, z, z + th)))
    if top > 0: boxes.append(("PCB elementy górne", (x0, x1, y0, y1, z + th, z + th + top)))
    return boxes


def pcb_block_reasons(params, side, y_pos):
    """Test PCB dotyczy wyłącznie zgodnościowego trybu B2."""
    p = params or {}
    if is_outward(p):
        return []
    snap_box = _snap_material_aabb(p, side, _f(y_pos))
    clearance = snap_geometry(p)["pcb_clearance"]
    reasons = []
    for label, box in _pcb_boxes(p):
        if _aabb_overlap(snap_box, box, clearance=clearance):
            reasons.append(f"{label} (3D, luz {clearance:g} mm)")
    return reasons


def block_reasons(params, holes, side, y_pos):
    """Zwraca powody kolizji zatrzasku w danym Y."""
    p = params or {}
    side = str(side).lower(); y_pos = _f(y_pos)
    g = snap_geometry(p)
    width, thick, keep, z0, z1 = g["width"], g["thick"], g["keep"], g["z0"], g["z1"]
    reasons = []

    # W obu trybach rzeczywiste otwory / wypukłości LEFT/RIGHT mogą przeciąć
    # szczeliny języczka lub kieszeń zaczepu.
    for item in list(holes or []):
        if not isinstance(item, dict) or item.get("enabled", True) is False:
            continue
        wall = _wall_name(item)
        if wall not in {side, f"{side}_inside"}:
            continue
        hy, hz, hw, hh = _item_yz_extent(item)
        if abs(hy - y_pos) <= (width + hw) / 2.0 + keep and hz + hh / 2.0 + keep >= z0 and hz - hh / 2.0 - keep <= z1:
            name = str(item.get("name", "bez nazwy") or "bez nazwy")
            reasons.append(f"otwór/element „{name}”")

    if is_outward(p):
        # B3: języczek porusza się na zewnątrz, a odbiornik jest płytkim
        # wybraniem od zewnętrznej strony BODY. PCB i wewnętrzne słupki nie
        # zajmują tej przestrzeni i nie mogą blokować SMART auto.
        return reasons

    # B2 compatibility: wewnętrzny języczek wymaga kontroli słupków i PCB.
    case_w = max(_f(p.get("case_w"), 80.0), 10.0)
    wl = max(_f(p.get("wall_left"), 2.4), 0.2); wr = max(_f(p.get("wall_right"), 2.4), 0.2)
    inner_face = -case_w / 2.0 + wl if side == "left" else case_w / 2.0 - wr
    pd = max(_f(p.get("body_post_d", p.get("post_d", 7.0)), 7.0), 0.1)
    ph = max(_f(p.get("body_post_h", p.get("post_h", 10.0)), 10.0), 0.1)
    bottom = _f(p.get("bottom"), 2.4)
    for post in ("fl", "fr", "bl", "br"):
        if not _b(p.get(f"post_enabled_{post}", True), True):
            continue
        px = _f(p.get(f"post_{post}_x"), 0.0); py = _f(p.get(f"post_{post}_y"), 0.0)
        near = (px - inner_face) if side == "left" else (inner_face - px)
        if -keep <= near <= thick + pd / 2.0 + keep and abs(py - y_pos) <= (width + pd) / 2.0 + keep:
            if bottom + ph + keep >= z0 and bottom - keep <= z1:
                reasons.append(f"słupek BODY {post.upper()}")
    reasons.extend(pcb_block_reasons(p, side, y_pos))
    return reasons


def _sample_axis(lo, hi, step):
    if hi < lo:
        return []
    step = max(float(step), 0.1)
    count = int(math.floor((hi - lo) / step))
    vals = [lo + i * step for i in range(count + 1)]
    if not vals or hi - vals[-1] > step * 0.25:
        vals.append(hi)
    return vals


def safe_runs(params, holes, side, step=0.5):
    """Zwraca przedziały Y, w których środek zatrzasku może się znaleźć bez kolizji."""
    lo, hi = y_limits(params)
    vals = _sample_axis(lo, hi, step)
    good = [not block_reasons(params, holes, side, y) for y in vals]
    runs = []
    start = None
    last = None
    for y, ok in zip(vals, good):
        if ok and start is None:
            start = y
        if ok:
            last = y
        elif start is not None:
            runs.append((start, last))
            start = last = None
    if start is not None:
        runs.append((start, last))
    return runs


def _run_candidate(run, target):
    a, b = run
    return min(max(target, a), b)


def choose_positions(params, holes, side, count=2, step=0.5):
    """Wybiera do dwóch bezkolizyjnych pozycji, preferując dwie strony środka i duży rozstaw."""
    runs = safe_runs(params, holes, side, step=step)
    if not runs or count <= 0:
        return [], runs
    lo, hi = y_limits(params)
    span = max(hi - lo, 1.0)
    target_left = lo + span * 0.28
    target_right = hi - span * 0.28
    min_sep = snap_geometry(params)["width"] + 2.0 * snap_geometry(params)["keep"] + 1.5

    candidates = []
    for run in runs:
        length = run[1] - run[0]
        for target in (target_left, target_right, 0.0, (run[0] + run[1]) / 2.0):
            y = _run_candidate(run, target)
            edge_room = min(y - run[0], run[1] - y)
            candidates.append((round(y, 3), length, edge_room))
    uniq = {}
    for y, length, room in candidates:
        prev = uniq.get(y)
        score = length + room
        if prev is None or score > prev[0]:
            uniq[y] = (score, length, room)
    ys = sorted(uniq)
    if count == 1:
        y = min(ys, key=lambda v: abs(v))
        return [y], runs

    best = None
    for i, a in enumerate(ys):
        for b in ys[i + 1:]:
            sep = b - a
            if sep + 1e-6 < min_sep:
                continue
            sa = uniq[a]; sb = uniq[b]
            symmetry = abs(a + b)
            target_cost = abs(a - target_left) + abs(b - target_right)
            same_half_penalty = 35.0 if a * b > 0 else 0.0
            score = same_half_penalty + symmetry * 1.7 + target_cost * 0.6 - (sa[2] + sb[2]) * 0.4 - sep * 0.08
            if best is None or score < best[0]:
                best = (score, a, b)
    if best is not None:
        return [best[1], best[2]], runs

    widest = max(runs, key=lambda r: (r[1] - r[0], -abs((r[0] + r[1]) / 2.0)))
    return [round((widest[0] + widest[1]) / 2.0, 3)], runs


def plan(params, holes, count_per_side=2, step=0.5):
    out = {}
    for side in ("left", "right"):
        positions, runs = choose_positions(params, holes, side, count=count_per_side, step=step)
        out[side] = {"positions": positions, "safe_runs": runs, "limits": y_limits(params)}
    return out
