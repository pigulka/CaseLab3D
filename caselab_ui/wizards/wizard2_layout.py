"""Kreator 2.0 — automatyczne rozmieszczanie i kontrola kolizji.

W1746B3Z1A22 wprowadza czysty (bez Tkintera) planer 2D dla powierzchni
FRONT/BACK/LEFT/RIGHT/LID/BOTTOM oraz panel_front/panel_back.

Planer pracuje w lokalnym układzie powierzchni ``u/v``:
- FRONT/BACK/panele: u=X, v=Z,
- LEFT/RIGHT:        u=Y, v=Z,
- LID/BOTTOM:        u=X, v=Y.

Dzięki temu ta sama logika może być użyta w podsumowaniu Kreatora 2.0 i przy
faktycznym tworzeniu projektu. Nie modyfikuje definicji presetów ani geometrii
OpenSCAD.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from math import hypot
from typing import Iterable, Mapping, Any


VERTICAL_XZ = {"front", "back", "front_inside", "back_inside", "panel_front", "panel_back"}
VERTICAL_YZ = {"left", "right", "left_inside", "right_inside"}
HORIZONTAL_XY = {"lid", "bottom", "lid_inside", "bottom_inside"}


@dataclass(frozen=True)
class SurfaceBounds:
    surface: str
    u_min: float
    u_max: float
    v_min: float
    v_max: float

    @property
    def width(self) -> float:
        return max(0.0, self.u_max - self.u_min)

    @property
    def height(self) -> float:
        return max(0.0, self.v_max - self.v_min)


@dataclass(frozen=True)
class LayoutItem:
    key: str
    index: int
    label: str
    surface: str
    preferred_u: float
    preferred_v: float
    width: float
    height: float
    movable: bool = True


@dataclass(frozen=True)
class Placement:
    key: str
    index: int
    label: str
    surface: str
    u: float
    v: float
    width: float
    height: float
    preferred_u: float
    preferred_v: float
    moved: bool
    valid: bool
    reason: str = ""


@dataclass(frozen=True)
class LayoutIssue:
    kind: str
    key: str
    index: int
    label: str
    surface: str
    message: str
    other_label: str = ""


def normalize_surface(surface: str) -> str:
    value = str(surface or "front").strip().lower().replace(" ", "_")
    aliases = {
        "front_panel": "panel_front",
        "back_panel": "panel_back",
        "panel_przód": "panel_front",
        "panel_przod": "panel_front",
        "panel_tył": "panel_back",
        "panel_tyl": "panel_back",
    }
    return aliases.get(value, value)


def local_to_project(surface: str, u: float, v: float) -> tuple[float, float, float]:
    """Konwersja pozycji lokalnej powierzchni na pola x/y/z rekordu CaseLab."""
    wall = normalize_surface(surface)
    if wall in VERTICAL_YZ:
        return 0.0, float(u), float(v)
    if wall in HORIZONTAL_XY:
        return float(u), float(v), 0.0
    return float(u), 0.0, float(v)


def project_to_local(surface: str, x: float, y: float, z: float) -> tuple[float, float]:
    wall = normalize_surface(surface)
    if wall in VERTICAL_YZ:
        return float(y), float(z)
    if wall in HORIZONTAL_XY:
        return float(x), float(y)
    return float(x), float(z)


def _box(u: float, v: float, w: float, h: float, inflate: float = 0.0) -> tuple[float, float, float, float]:
    half_w = max(float(w), 0.0) / 2.0 + max(float(inflate), 0.0)
    half_h = max(float(h), 0.0) / 2.0 + max(float(inflate), 0.0)
    return (float(u) - half_w, float(v) - half_h, float(u) + half_w, float(v) + half_h)


def _overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    # Dotknięcie krawędzi jest dozwolone; dodatni obszar wspólny = kolizja.
    return a[0] < b[2] - 1e-9 and a[2] > b[0] + 1e-9 and a[1] < b[3] - 1e-9 and a[3] > b[1] + 1e-9


def _inside(bounds: SurfaceBounds, u: float, v: float, w: float, h: float, edge_margin: float) -> bool:
    b = _box(u, v, w, h)
    m = max(float(edge_margin), 0.0)
    return (
        b[0] >= bounds.u_min + m - 1e-9
        and b[2] <= bounds.u_max - m + 1e-9
        and b[1] >= bounds.v_min + m - 1e-9
        and b[3] <= bounds.v_max - m + 1e-9
    )


def _clamp_preferred(bounds: SurfaceBounds, item: LayoutItem, edge_margin: float) -> tuple[float, float]:
    m = max(float(edge_margin), 0.0)
    half_w = max(item.width, 0.0) / 2.0
    half_h = max(item.height, 0.0) / 2.0
    lo_u, hi_u = bounds.u_min + m + half_w, bounds.u_max - m - half_w
    lo_v, hi_v = bounds.v_min + m + half_h, bounds.v_max - m - half_h
    if lo_u > hi_u or lo_v > hi_v:
        return item.preferred_u, item.preferred_v
    return min(max(item.preferred_u, lo_u), hi_u), min(max(item.preferred_v, lo_v), hi_v)


def _axis_values(center: float, low: float, high: float, step: float) -> list[float]:
    """Kandydaci od środka na zewnątrz; zawsze zawierają granice i center."""
    if low > high:
        return []
    s = max(float(step), 0.5)
    c = min(max(float(center), low), high)
    result = [c]
    k = 1
    while True:
        left = c - k * s
        right = c + k * s
        added = False
        if left >= low - 1e-9:
            result.append(max(left, low))
            added = True
        if right <= high + 1e-9:
            result.append(min(right, high))
            added = True
        if not added:
            break
        k += 1
        if k > 2000:
            break
    for edge in (low, high):
        if not any(abs(x - edge) < 1e-9 for x in result):
            result.append(edge)
    # Stabilne usunięcie duplikatów po kwantyzacji float.
    seen = set()
    unique = []
    for x in result:
        token = round(x, 6)
        if token not in seen:
            seen.add(token)
            unique.append(float(x))
    return unique


def _candidate_positions(bounds: SurfaceBounds, item: LayoutItem, edge_margin: float, step: float) -> list[tuple[float, float]]:
    m = max(float(edge_margin), 0.0)
    half_w = max(item.width, 0.0) / 2.0
    half_h = max(item.height, 0.0) / 2.0
    low_u, high_u = bounds.u_min + m + half_w, bounds.u_max - m - half_w
    low_v, high_v = bounds.v_min + m + half_h, bounds.v_max - m - half_h
    if low_u > high_u or low_v > high_v:
        return []
    pref_u, pref_v = _clamp_preferred(bounds, item, edge_margin)
    us = _axis_values(pref_u, low_u, high_u, step)
    vs = _axis_values(pref_v, low_v, high_v, step)
    candidates = [(u, v) for u in us for v in vs]
    # Najpierw pozycje najbliższe intencji użytkownika. Delikatnie preferujemy
    # zachowanie V (wysokości/rzędu), więc poziome rozsunięcie ma mniejszy koszt.
    candidates.sort(key=lambda p: (hypot((p[0] - item.preferred_u) * 0.85, p[1] - item.preferred_v), abs(p[1] - item.preferred_v), abs(p[0] - item.preferred_u)))
    return candidates


def _pack_surface(
    bounds: SurfaceBounds,
    items: list[LayoutItem],
    *,
    collision_margin: float,
    edge_margin: float,
) -> list[Placement] | None:
    """Fallback pakujący cały zestaw powierzchni, gdy zachłanny plan utknął.

    Najpierw próbuje jeden rząd, potem jedną kolumnę, a na końcu klasyczne
    półki (shelf packing). To rozwiązuje sytuację, w której duży element
    pozostawiony idealnie na środku blokował dwa mniejsze, mimo że wszystkie
    razem fizycznie mieściły się na ścianie.
    """
    if not items or any(not i.movable for i in items):
        return None
    gap = max(float(collision_margin), 0.0)
    edge = max(float(edge_margin), 0.0)
    u0, u1 = bounds.u_min + edge, bounds.u_max - edge
    v0, v1 = bounds.v_min + edge, bounds.v_max - edge
    avail_w, avail_h = u1 - u0, v1 - v0
    if avail_w <= 0 or avail_h <= 0:
        return None
    if any(i.width > avail_w + 1e-9 or i.height > avail_h + 1e-9 for i in items):
        return None

    pref_u = sum(i.preferred_u for i in items) / len(items)
    pref_v = sum(i.preferred_v for i in items) / len(items)

    def make_row(row_items: list[LayoutItem], center_v: float, center_u: float | None = None) -> list[Placement]:
        total_w = sum(i.width for i in row_items) + gap * max(0, len(row_items) - 1)
        row_h = max(i.height for i in row_items)
        cu = pref_u if center_u is None else center_u
        cu = min(max(cu, u0 + total_w / 2.0), u1 - total_w / 2.0)
        cv = min(max(center_v, v0 + row_h / 2.0), v1 - row_h / 2.0)
        cursor = cu - total_w / 2.0
        out = []
        for item in row_items:
            pos_u = cursor + item.width / 2.0
            cursor += item.width + gap
            moved = abs(pos_u - item.preferred_u) > 1e-6 or abs(cv - item.preferred_v) > 1e-6
            out.append(Placement(
                item.key, item.index, item.label, item.surface,
                pos_u, cv, item.width, item.height,
                item.preferred_u, item.preferred_v, moved, True, "pack-row",
            ))
        return out

    # 1) Jeden rząd — zwykle najlepszy dla złączy FRONT/BACK.
    one_row = sorted(items, key=lambda i: (i.preferred_u, -i.width, i.key, i.index))
    total_w = sum(i.width for i in one_row) + gap * max(0, len(one_row) - 1)
    max_h = max(i.height for i in one_row)
    if total_w <= avail_w + 1e-9 and max_h <= avail_h + 1e-9:
        return make_row(one_row, pref_v)

    # 2) Jedna kolumna — przydatna dla wąskich ścian lub wysokich paneli.
    one_col = sorted(items, key=lambda i: (i.preferred_v, -i.height, i.key, i.index))
    total_h = sum(i.height for i in one_col) + gap * max(0, len(one_col) - 1)
    max_w = max(i.width for i in one_col)
    if total_h <= avail_h + 1e-9 and max_w <= avail_w + 1e-9:
        cv = min(max(pref_v, v0 + total_h / 2.0), v1 - total_h / 2.0)
        cu = min(max(pref_u, u0 + max_w / 2.0), u1 - max_w / 2.0)
        cursor = cv - total_h / 2.0
        out = []
        for item in one_col:
            pos_v = cursor + item.height / 2.0
            cursor += item.height + gap
            moved = abs(cu - item.preferred_u) > 1e-6 or abs(pos_v - item.preferred_v) > 1e-6
            out.append(Placement(
                item.key, item.index, item.label, item.surface,
                cu, pos_v, item.width, item.height,
                item.preferred_u, item.preferred_v, moved, True, "pack-column",
            ))
        return out

    # 3) Shelf packing: największe/wysokie najpierw, kolejne półki po V.
    ordered = sorted(items, key=lambda i: (-i.height, -i.width, i.key, i.index))
    rows: list[list[LayoutItem]] = []
    row_widths: list[float] = []
    row_heights: list[float] = []
    for item in ordered:
        placed = False
        for ridx, row in enumerate(rows):
            extra = (gap if row else 0.0) + item.width
            if row_widths[ridx] + extra <= avail_w + 1e-9:
                row.append(item)
                row_widths[ridx] += extra
                row_heights[ridx] = max(row_heights[ridx], item.height)
                placed = True
                break
        if not placed:
            rows.append([item])
            row_widths.append(item.width)
            row_heights.append(item.height)
    total_rows_h = sum(row_heights) + gap * max(0, len(rows) - 1)
    if total_rows_h > avail_h + 1e-9:
        return None
    center_v = min(max(pref_v, v0 + total_rows_h / 2.0), v1 - total_rows_h / 2.0)
    cursor_v = center_v - total_rows_h / 2.0
    packed: list[Placement] = []
    for row, row_h in zip(rows, row_heights):
        rv = cursor_v + row_h / 2.0
        cursor_v += row_h + gap
        # W półce sortujemy znów po preferowanym U, żeby zachować intuicyjny układ.
        row_sorted = sorted(row, key=lambda i: (i.preferred_u, -i.width, i.key, i.index))
        packed.extend(make_row(row_sorted, rv))
    return packed


def _collides(u: float, v: float, item: LayoutItem, placed: Iterable[Placement], collision_margin: float) -> Placement | None:
    box = _box(u, v, item.width, item.height, max(float(collision_margin), 0.0) / 2.0)
    for other in placed:
        if other.surface != item.surface or not other.valid:
            continue
        other_box = _box(other.u, other.v, other.width, other.height, max(float(collision_margin), 0.0) / 2.0)
        if _overlap(box, other_box):
            return other
    return None


def analyse_placements(
    bounds_by_surface: Mapping[str, SurfaceBounds],
    placements: Iterable[Placement],
    *,
    collision_margin: float = 2.0,
    edge_margin: float = 3.0,
) -> list[LayoutIssue]:
    """Niezależna kontrola gotowego planu: granice + kolizje parami."""
    items = list(placements)
    issues: list[LayoutIssue] = []
    for item in items:
        bounds = bounds_by_surface.get(item.surface)
        if bounds is None:
            issues.append(LayoutIssue("surface", item.key, item.index, item.label, item.surface, f"Brak geometrii powierzchni {item.surface.upper()}."))
            continue
        if not _inside(bounds, item.u, item.v, item.width, item.height, edge_margin):
            issues.append(LayoutIssue("edge", item.key, item.index, item.label, item.surface, f"{item.label}: poza bezpiecznym obszarem {item.surface.upper()}."))
    for i, item in enumerate(items):
        if item.surface not in bounds_by_surface:
            continue
        a = _box(item.u, item.v, item.width, item.height, max(float(collision_margin), 0.0) / 2.0)
        for other in items[i + 1:]:
            if other.surface != item.surface:
                continue
            b = _box(other.u, other.v, other.width, other.height, max(float(collision_margin), 0.0) / 2.0)
            if _overlap(a, b):
                issues.append(LayoutIssue(
                    "collision", item.key, item.index, item.label, item.surface,
                    f"Kolizja na {item.surface.upper()}: {item.label} ↔ {other.label}.",
                    other_label=other.label,
                ))
    return issues


def plan_layout(
    bounds_by_surface: Mapping[str, SurfaceBounds],
    items: Iterable[LayoutItem],
    *,
    auto_place: bool = True,
    collision_margin: float = 2.0,
    edge_margin: float = 3.0,
    grid_step: float = 1.0,
) -> dict[str, Any]:
    """Rozmieszcza elementy na wskazanych powierzchniach i raportuje kolizje.

    Planer nigdy nie zmienia wybranej ściany/panelu. Przy ``auto_place=False``
    zachowuje pozycje wejściowe 1:1 i wyłącznie wykonuje kontrolę.
    """
    normalized_bounds = {normalize_surface(k): v for k, v in bounds_by_surface.items()}
    normalized_items = [
        LayoutItem(
            key=i.key,
            index=int(i.index),
            label=str(i.label),
            surface=normalize_surface(i.surface),
            preferred_u=float(i.preferred_u),
            preferred_v=float(i.preferred_v),
            width=max(float(i.width), 0.1),
            height=max(float(i.height), 0.1),
            movable=bool(i.movable),
        )
        for i in items
    ]

    # Większe elementy dostają pierwszeństwo na danej powierzchni; zachowujemy
    # jednak kolejność powierzchni i stabilny key/index, żeby plan nie "skakał".
    indexed = list(enumerate(normalized_items))
    indexed.sort(key=lambda pair: (pair[1].surface, -(pair[1].width * pair[1].height), pair[0]))

    placed_work: list[Placement] = []
    pre_issues: list[LayoutIssue] = []
    failed_surfaces: set[str] = set()
    for _original_index, item in indexed:
        bounds = normalized_bounds.get(item.surface)
        if bounds is None:
            placed_work.append(Placement(
                item.key, item.index, item.label, item.surface,
                item.preferred_u, item.preferred_v, item.width, item.height,
                item.preferred_u, item.preferred_v, False, False,
                "brak powierzchni",
            ))
            pre_issues.append(LayoutIssue("surface", item.key, item.index, item.label, item.surface, f"Brak geometrii powierzchni {item.surface.upper()}."))
            continue

        if not auto_place or not item.movable:
            valid = _inside(bounds, item.preferred_u, item.preferred_v, item.width, item.height, edge_margin)
            placed_work.append(Placement(
                item.key, item.index, item.label, item.surface,
                item.preferred_u, item.preferred_v, item.width, item.height,
                item.preferred_u, item.preferred_v, False, valid,
                "" if valid else "poza bezpiecznym obszarem",
            ))
            if not valid:
                pre_issues.append(LayoutIssue(
                    "edge", item.key, item.index, item.label, item.surface,
                    f"{item.label}: poza bezpiecznym obszarem {item.surface.upper()}.",
                ))
            continue

        chosen: tuple[float, float] | None = None
        for u, v in _candidate_positions(bounds, item, edge_margin, grid_step):
            if _collides(u, v, item, placed_work, collision_margin) is None:
                chosen = (u, v)
                break
        if chosen is None:
            # Zachowujemy intencję użytkownika w wyniku, ale oznaczamy rekord jako
            # nieważny. Kreator może wtedy zablokować utworzenie projektu.
            placed_work.append(Placement(
                item.key, item.index, item.label, item.surface,
                item.preferred_u, item.preferred_v, item.width, item.height,
                item.preferred_u, item.preferred_v, False, False,
                "brak wolnego miejsca",
            ))
            pre_issues.append(LayoutIssue(
                "no_space", item.key, item.index, item.label, item.surface,
                f"Brak miejsca na {item.label} na {item.surface.upper()} przy zadanych marginesach.",
            ))
            failed_surfaces.add(item.surface)
        else:
            u, v = chosen
            moved = abs(u - item.preferred_u) > 1e-6 or abs(v - item.preferred_v) > 1e-6
            placed_work.append(Placement(
                item.key, item.index, item.label, item.surface,
                u, v, item.width, item.height,
                item.preferred_u, item.preferred_v, moved, True,
                "auto" if moved else "preferred",
            ))

    # Jeżeli zachłanny wariant z zachowaniem pozycji preferowanych nie znalazł
    # miejsca, próbujemy przepakować CAŁĄ daną powierzchnię. To nadal nie zmienia
    # ściany/panelu; zmienia jedynie U/V w obrębie tej samej powierzchni.
    if auto_place and failed_surfaces:
        for surface in sorted(failed_surfaces):
            bounds = normalized_bounds.get(surface)
            surface_items = [i for i in normalized_items if i.surface == surface]
            if bounds is None:
                continue
            packed = _pack_surface(
                bounds, surface_items,
                collision_margin=collision_margin,
                edge_margin=edge_margin,
            )
            if packed is None:
                continue
            placed_work = [p for p in placed_work if p.surface != surface] + packed
            pre_issues = [i for i in pre_issues if not (i.surface == surface and i.kind == "no_space")]

    # Przy auto layout analiza obejmuje tylko ważne pozycje + no_space/surface.
    # Przy trybie ręcznym obejmuje pełny plan, więc wykrywa kolizje 1:1.
    valid_for_analysis = [p for p in placed_work if p.valid]
    issues = pre_issues + analyse_placements(
        normalized_bounds, valid_for_analysis,
        collision_margin=collision_margin, edge_margin=edge_margin,
    )

    # Odtwarzamy stabilny porządek wejściowy po key/index. Klient GUI używa
    # mapy (key,index), więc nie musi znać kolejności optymalizatora.
    by_id = {(p.key, p.index): p for p in placed_work}
    ordered = [by_id[(i.key, i.index)] for i in normalized_items if (i.key, i.index) in by_id]
    moved_count = sum(1 for p in ordered if p.moved and p.valid)
    invalid_count = sum(1 for p in ordered if not p.valid)
    hard_issues = [i for i in issues if i.kind in {"surface", "edge", "collision", "no_space"}]

    return {
        "placements": ordered,
        "placement_map": {(p.key, p.index): p for p in ordered},
        "issues": issues,
        "hard_issues": hard_issues,
        "moved_count": moved_count,
        "invalid_count": invalid_count,
        "auto_place": bool(auto_place),
        "collision_margin": float(collision_margin),
        "edge_margin": float(edge_margin),
        "ok": not hard_issues,
    }


def plan_as_dict(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Pomocnicza serializacja do testów/diagnostyki bez obiektów dataclass."""
    return {
        "placements": [asdict(p) for p in plan.get("placements", ())],
        "issues": [asdict(i) for i in plan.get("issues", ())],
        "moved_count": int(plan.get("moved_count", 0)),
        "invalid_count": int(plan.get("invalid_count", 0)),
        "auto_place": bool(plan.get("auto_place", False)),
        "ok": bool(plan.get("ok", False)),
    }
