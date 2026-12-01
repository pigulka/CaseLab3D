"""Parametryczne wypełnianie ścian powtarzalnym wzorem.

W1745O: logika geometrii jest niezależna od Tkintera. UI przekazuje rozmiar
powierzchni i istniejące przeszkody, a moduł zwraca bezpieczne elementy tapety.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable


@dataclass(frozen=True)
class WallpaperElement:
    """Jeden element wzoru w lokalnym układzie ściany A/B."""

    shape: str
    a: float
    b: float
    w: float
    h: float
    radius: float = 0.0
    rotate: float = 0.0
    role: str = "texture"
    feature_mode: str = ""
    depth: float = 0.0


@dataclass(frozen=True)
class SurfaceObstacle:
    """Przeszkoda na powierzchni ściany w lokalnym układzie A/B.

    ``shape="circle"`` jest używane m.in. dla słupków mocujących. Dzięki temu
    strefa ochronna pozostaje okrągła zamiast wycinać duży prostokątny obszar.
    """

    a: float
    b: float
    w: float
    h: float
    rotate: float = 0.0
    shape: str = "rect"
    kind: str = "hole"


_DENSITY = {
    "rzadka": 1.35,
    "srednia": 1.0,
    "średnia": 1.0,
    "gesta": 0.76,
    "gęsta": 0.76,
}


def normalize_density(value: str) -> float:
    key = str(value or "Średnia").strip().casefold()
    return float(_DENSITY.get(key, 1.0))


def rotated_aabb_size(w: float, h: float, angle_deg: float) -> tuple[float, float]:
    """Rozmiar osiowo wyrównanej koperty prostokąta po obrocie."""
    w = max(float(w), 0.0)
    h = max(float(h), 0.0)
    angle = math.radians(float(angle_deg or 0.0))
    c = abs(math.cos(angle))
    s = abs(math.sin(angle))
    return w * c + h * s, w * s + h * c


def element_aabb(element: WallpaperElement) -> tuple[float, float, float, float]:
    ew, eh = rotated_aabb_size(element.w, element.h, element.rotate)
    return (
        element.a - ew / 2.0,
        element.b - eh / 2.0,
        element.a + ew / 2.0,
        element.b + eh / 2.0,
    )


def obstacle_aabb(obstacle: SurfaceObstacle, clearance: float = 0.0) -> tuple[float, float, float, float]:
    if str(getattr(obstacle, "shape", "rect") or "rect").lower() == "circle":
        diameter = max(float(obstacle.w), float(obstacle.h), 0.0)
        ow = oh = diameter
    else:
        ow, oh = rotated_aabb_size(obstacle.w, obstacle.h, obstacle.rotate)
    c = max(float(clearance or 0.0), 0.0)
    return (
        obstacle.a - ow / 2.0 - c,
        obstacle.b - oh / 2.0 - c,
        obstacle.a + ow / 2.0 + c,
        obstacle.b + oh / 2.0 + c,
    )


def aabb_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])


def _circle_obstacle_overlap(element: WallpaperElement, obstacle: SurfaceObstacle, clearance: float) -> bool:
    """Konserwatywne, ale kształtowe sprawdzenie kolizji modułu z okrągłym słupkiem.

    Dla okrągłych modułów używamy dokładnej odległości środków. Dla pozostałych
    modułów sprawdzamy okrąg względem zorientowanego prostokąta elementu. To
    zachowuje okrągłą strefę ochronną wokół słupka i nie tworzy kwadratowej dziury.
    """
    radius = max(float(obstacle.w), float(obstacle.h), 0.0) / 2.0 + max(float(clearance or 0.0), 0.0)
    dx = float(obstacle.a) - float(element.a)
    dy = float(obstacle.b) - float(element.b)
    if str(element.shape or "").lower() == "circle":
        element_radius = max(float(element.w), float(element.h), 0.0) / 2.0
        return math.hypot(dx, dy) < radius + element_radius

    angle = math.radians(-float(element.rotate or 0.0))
    c = math.cos(angle)
    s = math.sin(angle)
    local_x = dx * c - dy * s
    local_y = dx * s + dy * c
    half_w = max(float(element.w), 0.0) / 2.0
    half_h = max(float(element.h), 0.0) / 2.0
    closest_x = min(max(local_x, -half_w), half_w)
    closest_y = min(max(local_y, -half_h), half_h)
    return math.hypot(local_x - closest_x, local_y - closest_y) < radius


def element_overlaps_obstacle(element: WallpaperElement, obstacle: SurfaceObstacle, clearance: float = 0.0) -> bool:
    """Sprawdź kolizję modułu tapety z przeszkodą, zachowując kształt słupków."""
    if str(getattr(obstacle, "shape", "rect") or "rect").lower() == "circle":
        return _circle_obstacle_overlap(element, obstacle, clearance)
    return aabb_overlap(element_aabb(element), obstacle_aabb(obstacle, clearance))


def _inside_surface(element: WallpaperElement, surface_w: float, surface_h: float, margin: float) -> bool:
    left, bottom, right, top = element_aabb(element)
    half_w = max(float(surface_w), 0.0) / 2.0 - max(float(margin), 0.0)
    half_h = max(float(surface_h), 0.0) / 2.0 - max(float(margin), 0.0)
    if half_w <= 0.0 or half_h <= 0.0:
        return False
    return left >= -half_w and right <= half_w and bottom >= -half_h and top <= half_h


def _grid_positions(span: float, pitch: float, margin: float) -> list[float]:
    usable = max(float(span) - 2.0 * max(float(margin), 0.0), 0.0)
    pitch = max(float(pitch), 0.5)
    if usable <= 0.0:
        return []
    count = max(1, int(math.floor(usable / pitch)) + 1)
    if count == 1:
        return [0.0]
    actual_pitch = usable / (count - 1)
    start = -usable / 2.0
    return [start + i * actual_pitch for i in range(count)]


def _even_positions(start: float, end: float, pitch: float) -> list[float]:
    """Równo rozłóż punkty na odcinku, zachowując oba końce."""
    start = float(start)
    end = float(end)
    if end < start:
        start, end = end, start
    span = end - start
    if span <= 1e-9:
        return [(start + end) / 2.0]
    pitch = max(float(pitch), 0.5)
    count = max(2, int(math.floor(span / pitch)) + 1)
    step = span / (count - 1)
    return [start + i * step for i in range(count)]

def smart_rivet_positions(
    start: float, end: float, target_pitch: float, *,
    anchor_ends: bool = True, end_guard: float = 0.0,
) -> list[float]:
    """A41F: estetyczny, równy rytm nitów na jednej krawędzi.

    ``target_pitch`` jest wartością docelową, a nie sztywną. Liczba przedziałów
    jest dobierana przez zaokrąglenie, dzięki czemu rzeczywisty skok jest
    możliwie bliski żądanemu. ``end_guard`` chroni duże nity narożne / blachy
    przed pierwszym zwykłym nitem.

    Gdy ``anchor_ends`` jest prawdą, pierwszy i ostatni punkt są kotwicami
    narożnymi. W przeciwnym razie punkty są centrowane w wolnym odcinku.
    """
    start = float(start)
    end = float(end)
    if end < start:
        start, end = end, start
    span = end - start
    target = max(float(target_pitch), 0.5)
    guard = max(float(end_guard or 0.0), 0.0)
    if span <= 1e-9:
        return [(start + end) / 2.0]

    if anchor_ends:
        if span <= guard * 2.0 + 0.2:
            return [start, end] if span > 0.2 else [(start + end) / 2.0]
        intervals = max(1, int(round(span / target)))
        # Pierwszy zwykły nit nie może wejść w strefę dużej główki narożnej.
        while intervals > 1 and span / intervals < guard:
            intervals -= 1
        step = span / intervals
        return [start + i * step for i in range(intervals + 1)]

    inner_start = start + guard
    inner_end = end - guard
    usable = inner_end - inner_start
    if usable <= 0.2:
        return []
    count = max(1, int(round(usable / target)))
    step = usable / count
    # Punkty leżą w środkach równych komórek. Dzięki temu na obu końcach
    # zostaje identyczny luz i nie powstaje przypadkowy "ostatni" nit.
    return [inner_start + (i + 0.5) * step for i in range(count)]


def _rivet_priority(role: str) -> int:
    """A41F: priorytet przy usuwaniu wizualnych zbitków nitów."""
    role = str(role or "").lower()
    if "corner_plate_rivet" in role:
        return 50
    if "corner_rivet" in role:
        return 40
    if "brace_rivet" in role:
        return 30
    if "armor_" in role or "joint" in role or "crate_" in role:
        return 20
    return 10


def _append_smart_rivet(
    items: list[WallpaperElement], registry: list[tuple[float, float, float, int, WallpaperElement]],
    *, a: float, b: float, diameter: float, height: float, role: str,
    min_spacing: float, corner_guard: float,
) -> bool:
    """A41F: dodaj nit bez dublowania / ścisku przy ważniejszych główkach.

    Jeśli nowy nit o wyższym priorytecie wpada w strefę zwykłego nitu, usuwa
    ten zwykły. W odwrotnej sytuacji nowy nit jest pomijany.
    """
    priority = _rivet_priority(role)
    d = max(float(diameter), 0.1)
    base_min = max(float(min_spacing), d * 1.55)
    conflicts = []
    for idx, (oa, ob, od, oprio, old) in enumerate(registry):
        required = base_min
        if priority >= 40 or oprio >= 40:
            required = max(required, float(corner_guard), (d + od) * 0.95)
        if math.hypot(float(a) - oa, float(b) - ob) < required - 1e-9:
            if priority <= oprio:
                return False
            conflicts.append((idx, old))
    for idx, old in reversed(conflicts):
        try:
            items.remove(old)
        except ValueError:
            pass
        registry.pop(idx)
    element = WallpaperElement(
        "circle", float(a), float(b), d, d, d / 2.0, 0.0,
        str(role), "raised", float(height),
    )
    items.append(element)
    registry.append((float(a), float(b), d, priority, element))
    return True


def _segmented_line_elements(
    *, axis: str, fixed: float, start: float, end: float, width: float,
    pitch: float, role: str, depth: float,
) -> list[WallpaperElement]:
    """Zbuduj linię technologiczną z krótkich segmentów.

    Segmentacja jest celowa: filtr keep-out może usunąć wyłącznie fragment przy
    otworze, zamiast kasować jedną długą linię na całej ścianie.
    """
    if end < start:
        start, end = end, start
    span = max(end - start, 0.0)
    if span <= 0.2:
        return []
    width = max(float(width), 0.35)
    target = min(max(float(pitch) * 0.72, 4.0), 10.0)
    gap = max(0.55, min(width * 0.85, 1.2))
    count = max(1, int(math.ceil((span + gap) / (target + gap))))
    seg_len = max((span - gap * (count - 1)) / count, 0.4)
    out: list[WallpaperElement] = []
    pos = start + seg_len / 2.0
    for _ in range(count):
        if axis == "h":
            out.append(WallpaperElement("rounded", pos, fixed, seg_len, width, width / 2.0, 0.0, role, "recess", depth))
        else:
            out.append(WallpaperElement("rounded", fixed, pos, width, seg_len, width / 2.0, 0.0, role, "recess", depth))
        pos += seg_len + gap
    return out


def _continuous_segmented_line_elements(
    *, axis: str, fixed: float, start: float, end: float, width: float,
    pitch: float, role: str, depth: float,
) -> list[WallpaperElement]:
    """A41B: linia z zachodzących na siebie segmentów.

    Segmenty nadal mogą być lokalnie usuwane przez keep-out, ale w normalnym
    podglądzie/SCAD łączą się optycznie w jedną ciągłą linię.
    """
    if end < start:
        start, end = end, start
    span = max(float(end) - float(start), 0.0)
    if span <= 0.2:
        return []
    width = max(float(width), 0.35)
    target = min(max(float(pitch) * 0.95, 7.0), 14.0)
    overlap = max(width * 0.65, 0.35)
    if span <= target:
        count = 1
    else:
        count = max(2, int(math.ceil((span - overlap) / max(target - overlap, 0.5))))
    seg_len = (span + overlap * (count - 1)) / count
    step = max(seg_len - overlap, 0.25)
    out: list[WallpaperElement] = []
    pos = float(start) + seg_len / 2.0
    for _ in range(count):
        if axis == "h":
            out.append(WallpaperElement("rounded", pos, fixed, seg_len, width, width / 2.0, 0.0, role, "recess", depth))
        else:
            out.append(WallpaperElement("rounded", fixed, pos, width, seg_len, width / 2.0, 0.0, role, "recess", depth))
        pos += step
    return out


def _riveted_metal_heavy_elements(
    key: str, sw: float, sh: float, *, margin: float, density: str,
    rivet_diameter: float, rivet_pitch: float, rivet_height: float,
    seam_width: float, seam_depth: float, smart_spacing: bool = False,
    corner_guard: float = 6.5,
) -> list[WallpaperElement]:
    """A41B: mocniejsza stylistyka skrzynki metalowej.

    HEAVY ma większe nity narożne i ciągłe linie arkusza. CRATE dodaje
    środkowy podział oraz krótkie narożne wzmocnienia.
    """
    dia = min(max(float(rivet_diameter), 1.4), 8.0)
    factor = normalize_density(density)
    pitch = max(float(rivet_pitch) * factor, dia * 2.5, 4.0)
    rivet_h = min(max(float(rivet_height), 0.15), 3.0)
    line_w = min(max(float(seam_width), 0.45), 4.0)
    line_d = min(max(float(seam_depth), 0.12), 3.0)

    left = -sw / 2.0 + margin
    right = sw / 2.0 - margin
    bottom = -sh / 2.0 + margin
    top = sh / 2.0 - margin
    if right - left <= dia + 1.0 or top - bottom <= dia + 1.0:
        return []

    rivet_inset = max(dia / 2.0 + 0.8, 2.0)
    line_inset = max(line_w / 2.0 + 0.45, 0.9)
    rx0, rx1 = left + rivet_inset, right - rivet_inset
    ry0, ry1 = bottom + rivet_inset, top - rivet_inset
    lx0, lx1 = left + line_inset, right - line_inset
    ly0, ly1 = bottom + line_inset, top - line_inset

    items: list[WallpaperElement] = []
    rivet_registry: list[tuple[float, float, float, int, WallpaperElement]] = []
    smart_min = max(dia * 1.70, 4.5)
    smart_corner = max(float(corner_guard), dia * 2.15)

    def rivet(a: float, b: float, role: str = "rivet", scale: float = 1.0) -> None:
        d = min(dia * scale, 8.0)
        if smart_spacing:
            _append_smart_rivet(
                items, rivet_registry, a=a, b=b, diameter=d, height=rivet_h, role=role,
                min_spacing=smart_min, corner_guard=smart_corner,
            )
        else:
            items.append(WallpaperElement("circle", a, b, d, d, d / 2.0, 0.0, role, "raised", rivet_h))

    def hline(y: float, role: str, x0: float = lx0, x1: float = lx1) -> None:
        items.extend(_continuous_segmented_line_elements(axis="h", fixed=y, start=x0, end=x1, width=line_w, pitch=pitch, role=role, depth=line_d))

    def vline(x: float, role: str, y0: float = ly0, y1: float = ly1) -> None:
        items.extend(_continuous_segmented_line_elements(axis="v", fixed=x, start=y0, end=y1, width=line_w, pitch=pitch, role=role, depth=line_d))

    # Główna obwiednia blachy.
    hline(ly0, "heavy_frame_seam")
    hline(ly1, "heavy_frame_seam")
    vline(lx0, "heavy_frame_seam")
    vline(lx1, "heavy_frame_seam")

    xs = smart_rivet_positions(rx0, rx1, pitch, anchor_ends=True, end_guard=smart_corner) if smart_spacing else _even_positions(rx0, rx1, pitch)
    ys = smart_rivet_positions(ry0, ry1, pitch, anchor_ends=True, end_guard=smart_corner) if smart_spacing else _even_positions(ry0, ry1, pitch)
    for i, x in enumerate(xs):
        scale = 1.28 if i in {0, len(xs) - 1} else 1.0
        rivet(x, ry0, "corner_rivet" if scale > 1 else "edge_rivet", scale)
        rivet(x, ry1, "corner_rivet" if scale > 1 else "edge_rivet", scale)
    for y in ys[1:-1]:
        rivet(rx0, y, "edge_rivet")
        rivet(rx1, y, "edge_rivet")

    # Drugi, wewnętrzny obrys daje efekt nałożonego arkusza, ale nadal jako rowek.
    inner = max(dia + 2.4, 4.6)
    if (lx1 - lx0) > 2 * inner + 8 and (ly1 - ly0) > 2 * inner + 8:
        il, ir = lx0 + inner, lx1 - inner
        ib, it = ly0 + inner, ly1 - inner
        hline(ib, "inner_frame_seam", il, ir)
        hline(it, "inner_frame_seam", il, ir)
        vline(il, "inner_frame_seam", ib, it)
        vline(ir, "inner_frame_seam", ib, it)

    def vertical_joint(x: float, prefix: str) -> None:
        vline(x, f"{prefix}_seam")
        positions = smart_rivet_positions(ry0, ry1, pitch * 1.05, anchor_ends=False, end_guard=smart_corner * 0.55) if smart_spacing else _even_positions(ry0, ry1, pitch * 1.05)
        for y in positions:
            rivet(x, y, f"{prefix}_rivet")

    def horizontal_joint(y: float, prefix: str) -> None:
        hline(y, f"{prefix}_seam")
        positions = smart_rivet_positions(rx0, rx1, pitch * 1.05, anchor_ends=False, end_guard=smart_corner * 0.55) if smart_spacing else _even_positions(rx0, rx1, pitch * 1.05)
        for x in positions:
            rivet(x, y, f"{prefix}_rivet")

    if key == "RIVETED METAL — PANEL HEAVY":
        if sw >= sh:
            vertical_joint(0.0, "panel_joint")
        else:
            horizontal_joint(0.0, "panel_joint")

    elif key == "RIVETED METAL — CRATE":
        # Skrzynia: krzyżowy podział arkuszy + cztery krótkie wzmocnienia narożne.
        vertical_joint(0.0, "crate_v")
        horizontal_joint(0.0, "crate_h")
        brace_len = max(7.0, min(14.0, min(sw, sh) * 0.20))
        brace_w = max(line_w * 1.20, 1.0)
        off = max(inner * 0.72, 4.0)
        for sx, sy, angle in [(-1, -1, 45.0), (1, -1, -45.0), (-1, 1, -45.0), (1, 1, 45.0)]:
            bx = (lx0 + off) if sx < 0 else (lx1 - off)
            by = (ly0 + off) if sy < 0 else (ly1 - off)
            items.append(WallpaperElement("rounded", bx, by, brace_len, brace_w, brace_w / 2.0, angle, "corner_brace", "recess", line_d))
            rivet(bx, by, "brace_rivet", 1.18)

    return items


def _riveted_metal_elements(
    key: str, sw: float, sh: float, *, margin: float, density: str,
    rivet_diameter: float, rivet_pitch: float, rivet_height: float,
    seam_width: float, seam_depth: float, smart_spacing: bool = False,
    corner_guard: float = 6.5,
) -> list[WallpaperElement]:
    """A41A: pełnościenna blacha nitowana — FRAME / PANEL / DUAL PANEL."""
    dia = min(max(float(rivet_diameter), 1.0), 8.0)
    factor = normalize_density(density)
    pitch = max(float(rivet_pitch) * factor, dia * 2.2, 3.0)
    rivet_h = min(max(float(rivet_height), 0.1), 3.0)
    line_w = min(max(float(seam_width), 0.35), 4.0)
    line_d = min(max(float(seam_depth), 0.1), 3.0)

    left = -sw / 2.0 + margin
    right = sw / 2.0 - margin
    bottom = -sh / 2.0 + margin
    top = sh / 2.0 - margin
    if right - left <= dia + 1.0 or top - bottom <= dia + 1.0:
        return []

    rivet_inset = max(dia / 2.0 + 0.55, 1.6)
    line_inset = max(line_w / 2.0 + 0.30, 0.7)
    rx0, rx1 = left + rivet_inset, right - rivet_inset
    ry0, ry1 = bottom + rivet_inset, top - rivet_inset
    lx0, lx1 = left + line_inset, right - line_inset
    ly0, ly1 = bottom + line_inset, top - line_inset

    items: list[WallpaperElement] = []
    rivet_registry: list[tuple[float, float, float, int, WallpaperElement]] = []
    smart_min = max(dia * 1.70, 4.5)
    smart_corner = max(float(corner_guard), dia * 2.15)
    def rivet(a: float, b: float, role: str = "rivet") -> None:
        if smart_spacing:
            _append_smart_rivet(
                items, rivet_registry, a=a, b=b, diameter=dia, height=rivet_h, role=role,
                min_spacing=smart_min, corner_guard=smart_corner,
            )
        else:
            items.append(WallpaperElement("circle", a, b, dia, dia, dia / 2.0, 0.0, role, "raised", rivet_h))

    # Obwodowa linia podziału blachy — segmentowana dla keep-out.
    items.extend(_segmented_line_elements(axis="h", fixed=ly0, start=lx0, end=lx1, width=line_w, pitch=pitch, role="frame_seam", depth=line_d))
    items.extend(_segmented_line_elements(axis="h", fixed=ly1, start=lx0, end=lx1, width=line_w, pitch=pitch, role="frame_seam", depth=line_d))
    items.extend(_segmented_line_elements(axis="v", fixed=lx0, start=ly0, end=ly1, width=line_w, pitch=pitch, role="frame_seam", depth=line_d))
    items.extend(_segmented_line_elements(axis="v", fixed=lx1, start=ly0, end=ly1, width=line_w, pitch=pitch, role="frame_seam", depth=line_d))

    # Nity obwodowe. Narożniki pojawiają się tylko w wierszu góra/dół; boki
    # pomijają skrajne punkty, aby nie dublować kół.
    xs = smart_rivet_positions(rx0, rx1, pitch, anchor_ends=True, end_guard=smart_corner) if smart_spacing else _even_positions(rx0, rx1, pitch)
    ys = smart_rivet_positions(ry0, ry1, pitch, anchor_ends=True, end_guard=smart_corner) if smart_spacing else _even_positions(ry0, ry1, pitch)
    for x in xs:
        rivet(x, ry0, "edge_rivet")
        rivet(x, ry1, "edge_rivet")
    for y in ys[1:-1]:
        rivet(rx0, y, "edge_rivet")
        rivet(rx1, y, "edge_rivet")

    def vertical_joint(x: float, role_prefix: str) -> None:
        items.extend(_segmented_line_elements(axis="v", fixed=x, start=ly0, end=ly1, width=line_w, pitch=pitch, role=f"{role_prefix}_seam", depth=line_d))
        positions = smart_rivet_positions(ry0, ry1, pitch, anchor_ends=False, end_guard=smart_corner * 0.55) if smart_spacing else _even_positions(ry0, ry1, pitch)
        for y in positions:
            rivet(x, y, f"{role_prefix}_rivet")

    def horizontal_joint(y: float, role_prefix: str) -> None:
        items.extend(_segmented_line_elements(axis="h", fixed=y, start=lx0, end=lx1, width=line_w, pitch=pitch, role=f"{role_prefix}_seam", depth=line_d))
        positions = smart_rivet_positions(rx0, rx1, pitch, anchor_ends=False, end_guard=smart_corner * 0.55) if smart_spacing else _even_positions(rx0, rx1, pitch)
        for x in positions:
            rivet(x, y, f"{role_prefix}_rivet")

    if key == "RIVETED METAL — PANEL":
        if sw >= sh:
            vertical_joint(0.0, "panel_joint")
        else:
            horizontal_joint(0.0, "panel_joint")
    elif key == "RIVETED METAL — DUAL PANEL":
        # Podwójne łączenie: dwie równoległe linie z dwoma rzędami nitów.
        separation = max(dia + 2.0, min(pitch * 0.48, 7.0))
        if sw >= sh:
            vertical_joint(-separation / 2.0, "dual_joint_a")
            vertical_joint(+separation / 2.0, "dual_joint_b")
        else:
            horizontal_joint(-separation / 2.0, "dual_joint_a")
            horizontal_joint(+separation / 2.0, "dual_joint_b")

    return items



def _riveted_metal_advanced_elements(
    key: str, sw: float, sh: float, *, margin: float, density: str,
    rivet_diameter: float, rivet_pitch: float, rivet_height: float,
    seam_width: float, seam_depth: float, rivet_rows: int = 2,
    corner_plate_size: float = 11.0, smart_spacing: bool = False,
    corner_guard: float = 6.5,
) -> list[WallpaperElement]:
    """A41C: bardziej przestrzenna stylistyka skrzyni nitowanej.

    DOUBLE FRAME dodaje drugi obrys i opcjonalny drugi rząd nitów.
    CORNER PLATES dodaje cztery wypukłe blachy narożne.
    CRATE ARMOR łączy oba rozwiązania z krzyżowym podziałem i ukośnymi
    wzmocnieniami. Wszystkie składniki nadal są pojedynczymi modułami, więc
    istniejący filtr keep-out może usuwać tylko lokalne fragmenty.
    """
    dia = min(max(float(rivet_diameter), 1.4), 8.0)
    factor = normalize_density(density)
    pitch = max(float(rivet_pitch) * factor, dia * 2.5, 4.0)
    rivet_h = min(max(float(rivet_height), 0.15), 3.0)
    line_w = min(max(float(seam_width), 0.45), 4.0)
    line_d = min(max(float(seam_depth), 0.12), 3.0)
    rows = 2 if int(rivet_rows or 1) >= 2 else 1

    left = -sw / 2.0 + margin
    right = sw / 2.0 - margin
    bottom = -sh / 2.0 + margin
    top = sh / 2.0 - margin
    if right - left <= dia + 1.0 or top - bottom <= dia + 1.0:
        return []

    line_inset = max(line_w / 2.0 + 0.5, 1.0)
    rivet_inset = max(dia / 2.0 + 0.9, 2.2)
    lx0, lx1 = left + line_inset, right - line_inset
    ly0, ly1 = bottom + line_inset, top - line_inset
    wants_plates = key in {
        "RIVETED METAL — CORNER PLATES",
        "RIVETED METAL — CRATE ARMOR",
    }
    usable_w = max(right - left, 0.0)
    usable_h = max(top - bottom, 0.0)
    plate_size = min(max(float(corner_plate_size), 7.0), usable_w * 0.30, usable_h * 0.30, 24.0) if wants_plates else 0.0

    items: list[WallpaperElement] = []
    rivet_registry: list[tuple[float, float, float, int, WallpaperElement]] = []
    smart_min = max(dia * 1.70, 4.5)
    smart_corner = max(float(corner_guard), dia * 2.15)

    def rivet(a: float, b: float, role: str = "edge_rivet", scale: float = 1.0) -> None:
        d = min(dia * float(scale), 8.0)
        if smart_spacing:
            _append_smart_rivet(
                items, rivet_registry, a=a, b=b, diameter=d, height=rivet_h, role=role,
                min_spacing=smart_min, corner_guard=smart_corner,
            )
        else:
            items.append(WallpaperElement("circle", a, b, d, d, d / 2.0, 0.0, role, "raised", rivet_h))

    def hline(y: float, role: str, x0: float, x1: float) -> None:
        items.extend(_continuous_segmented_line_elements(
            axis="h", fixed=y, start=x0, end=x1, width=line_w,
            pitch=pitch, role=role, depth=line_d,
        ))

    def vline(x: float, role: str, y0: float, y1: float) -> None:
        items.extend(_continuous_segmented_line_elements(
            axis="v", fixed=x, start=y0, end=y1, width=line_w,
            pitch=pitch, role=role, depth=line_d,
        ))

    def seam_frame(inset: float, role: str) -> tuple[float, float, float, float] | None:
        x0, x1 = lx0 + inset, lx1 - inset
        y0, y1 = ly0 + inset, ly1 - inset
        if x1 - x0 < 6.0 or y1 - y0 < 6.0:
            return None
        hline(y0, role, x0, x1)
        hline(y1, role, x0, x1)
        vline(x0, role, y0, y1)
        vline(x1, role, y0, y1)
        return x0, x1, y0, y1

    # Zewnętrzny obrys jest wspólny dla wszystkich wariantów A41C.
    seam_frame(0.0, "armor_outer_seam")

    # Jeden lub dwa rzędy nitów. Drugi rząd jest odsunięty do środka i nie
    # powstaje, jeśli ściana jest zbyt mała.
    row_gap = max(dia + 2.4, 5.0)
    for row in range(rows):
        inset = rivet_inset + row * row_gap
        rx0, rx1 = left + inset, right - inset
        ry0, ry1 = bottom + inset, top - inset
        if rx1 - rx0 < dia * 2.5 or ry1 - ry0 < dia * 2.5:
            continue
        role = "edge_rivet" if row == 0 else "edge_rivet_row2"
        if smart_spacing and wants_plates and plate_size >= 6.0:
            # Narożna blacha ma własny duży nit. Zwykłe nity krawędziowe
            # zaczynają się dopiero poza jej obrysem, więc nie powstaje "grono".
            reserve = max(plate_size - inset + dia * 0.85, smart_corner * 0.55, 0.0)
            xs = smart_rivet_positions(rx0, rx1, pitch, anchor_ends=False, end_guard=reserve)
            ys = smart_rivet_positions(ry0, ry1, pitch, anchor_ends=False, end_guard=reserve)
            for x in xs:
                rivet(x, ry0, role)
                rivet(x, ry1, role)
            for y in ys:
                rivet(rx0, y, role)
                rivet(rx1, y, role)
        else:
            xs = smart_rivet_positions(rx0, rx1, pitch, anchor_ends=True, end_guard=smart_corner) if smart_spacing else _even_positions(rx0, rx1, pitch)
            ys = smart_rivet_positions(ry0, ry1, pitch, anchor_ends=True, end_guard=smart_corner) if smart_spacing else _even_positions(ry0, ry1, pitch)
            for i, x in enumerate(xs):
                corner = i in {0, len(xs) - 1} and row == 0
                rivet(x, ry0, "corner_rivet" if corner else role, 1.28 if corner else 1.0)
                rivet(x, ry1, "corner_rivet" if corner else role, 1.28 if corner else 1.0)
            for y in ys[1:-1]:
                rivet(rx0, y, role)
                rivet(rx1, y, role)

    inner_gap = max(row_gap * (1.25 if rows == 2 else 1.0), dia + 3.0)
    wants_double_frame = key in {
        "RIVETED METAL — DOUBLE FRAME",
        "RIVETED METAL — CRATE ARMOR",
    }
    if wants_double_frame:
        seam_frame(inner_gap, "armor_inner_seam")

    # Wypukłe narożne blachy: niska płyta + centralny nit. Wysokość płyty jest
    # mniejsza od nitu, więc w STL nit nadal wystaje ponad wzmocnienie.
    if wants_plates:
        plate = plate_size
        plate_h = min(max(rivet_h * 0.52, 0.28), 0.60)
        if plate >= 6.0:
            radius = min(max(plate * 0.14, 1.0), 2.6)
            centers = [
                (left + plate / 2.0, bottom + plate / 2.0, -1, -1),
                (right - plate / 2.0, bottom + plate / 2.0, 1, -1),
                (left + plate / 2.0, top - plate / 2.0, -1, 1),
                (right - plate / 2.0, top - plate / 2.0, 1, 1),
            ]
            for cx, cy, sx, sy in centers:
                items.append(WallpaperElement(
                    "rounded", cx, cy, plate, plate, radius, 0.0,
                    "corner_plate", "raised", plate_h,
                ))
                rivet(cx, cy, "corner_plate_rivet", 1.38)
                # Krótki rowek na płycie wzmacniającej daje efekt tłoczonej blachy.
                groove_len = max(plate * 0.58, 4.0)
                groove_w = max(line_w * 0.85, 0.7)
                items.append(WallpaperElement(
                    "rounded", cx, cy + sy * plate * 0.22, groove_len, groove_w,
                    groove_w / 2.0, 0.0, "corner_plate_groove", "recess", line_d,
                ))

    if key == "RIVETED METAL — CRATE ARMOR":
        # Krzyżowe łączenia arkuszy z osobnym rytmem nitów.
        vline(0.0, "armor_v_seam", ly0, ly1)
        hline(0.0, "armor_h_seam", lx0, lx1)
        v_start, v_end = bottom + rivet_inset, top - rivet_inset
        h_start, h_end = left + rivet_inset, right - rivet_inset
        v_positions = smart_rivet_positions(v_start, v_end, pitch * 1.08, anchor_ends=False, end_guard=smart_corner * 0.65) if smart_spacing else _even_positions(v_start, v_end, pitch * 1.08)
        h_positions = smart_rivet_positions(h_start, h_end, pitch * 1.08, anchor_ends=False, end_guard=smart_corner * 0.65) if smart_spacing else _even_positions(h_start, h_end, pitch * 1.08)
        for y in v_positions:
            rivet(0.0, y, "armor_v_rivet")
        for x in h_positions:
            rivet(x, 0.0, "armor_h_rivet")

        # Cztery ukośne wzmocnienia są wgłębionym przetłoczeniem, więc nie
        # tworzą grubej bryły i nadal dobrze wyglądają w FDM.
        plate = min(max(float(corner_plate_size), 7.0), min(sw, sh) * 0.25, 18.0)
        brace_len = max(plate * 0.95, 7.0)
        brace_w = max(line_w * 1.25, 1.0)
        bx = max(abs(lx0) - plate * 0.72, plate * 0.75)
        by = max(abs(ly0) - plate * 0.72, plate * 0.75)
        for sx, sy, angle in [(-1, -1, 45.0), (1, -1, -45.0), (-1, 1, -45.0), (1, 1, 45.0)]:
            items.append(WallpaperElement(
                "rounded", sx * bx, sy * by, brace_len, brace_w, brace_w / 2.0,
                angle, "armor_corner_brace", "recess", line_d,
            ))

    return items

def generate_wallpaper_elements(
    pattern: str,
    surface_w: float,
    surface_h: float,
    *,
    margin: float = 3.0,
    density: str = "Średnia",
    angle: float = 35.0,
    rivet_diameter: float = 2.2,
    rivet_pitch: float = 10.0,
    rivet_height: float = 0.7,
    seam_width: float = 0.9,
    seam_depth: float = 0.5,
    rivet_rows: int = 1,
    corner_plate_size: float = 11.0,
    smart_rivet_spacing: bool = False,
    rivet_corner_guard: float = 6.5,
    max_elements: int = 1200,
) -> list[WallpaperElement]:
    """Wygeneruj wzór dopasowany do realnego rozmiaru ściany.

    Wynik jest przycinany do wewnętrznej koperty ``margin`` i nie zawiera
    elementów wychodzących poza powierzchnię nawet po obrocie.
    """
    sw = max(float(surface_w), 0.0)
    sh = max(float(surface_h), 0.0)
    margin = max(float(margin), 0.0)
    if sw <= 0.0 or sh <= 0.0 or sw <= 2 * margin or sh <= 2 * margin:
        return []

    factor = normalize_density(density)
    key = str(pattern or "HEX MESH").strip().upper()
    items: list[WallpaperElement] = []

    def append(element: WallpaperElement) -> None:
        if len(items) >= max_elements:
            return
        if _inside_surface(element, sw, sh, margin):
            items.append(element)

    if key == "HEX MESH":
        size = 5.0 * factor
        pitch_x = 6.6 * factor
        pitch_y = 5.7 * factor
        ys = _grid_positions(sh, pitch_y, margin + size / 2.0)
        xs = _grid_positions(sw, pitch_x, margin + size / 2.0)
        for row, b in enumerate(ys):
            offset = pitch_x / 2.0 if row % 2 else 0.0
            for a0 in xs:
                append(WallpaperElement("hexagon", a0 + offset, b, size, size, 0.0, 0.0, "hex"))

    elif key == "DOT MATRIX":
        dia = 2.4 * max(0.82, factor)
        pitch = 5.7 * factor
        for b in _grid_positions(sh, pitch, margin + dia / 2.0):
            for a in _grid_positions(sw, pitch, margin + dia / 2.0):
                append(WallpaperElement("circle", a, b, dia, dia, dia / 2.0, 0.0, "dot"))

    elif key == "CARBON GRID":
        w = 4.4 * factor
        h = 2.7 * factor
        pitch_x = 6.3 * factor
        pitch_y = 4.8 * factor
        ys = _grid_positions(sh, pitch_y, margin + h)
        xs = _grid_positions(sw, pitch_x, margin + w)
        for row, b in enumerate(ys):
            offset = pitch_x / 2.0 if row % 2 else 0.0
            for a0 in xs:
                append(WallpaperElement("diamond", a0 + offset, b, w, h, 0.0, 0.0, "diamond"))

    elif key == "DIAGONAL SLATS":
        w = 11.0 * factor
        h = 2.2 * max(0.85, factor)
        pitch_x = 13.0 * factor
        pitch_y = 8.8 * factor
        ys = _grid_positions(sh, pitch_y, margin + 4.0)
        xs = _grid_positions(sw, pitch_x, margin + 5.0)
        for row, b in enumerate(ys):
            offset = pitch_x / 2.0 if row % 2 else 0.0
            for a0 in xs:
                append(WallpaperElement("rounded", a0 + offset, b, w, h, h / 2.0, float(angle), "slat"))

    elif key == "WAVE PANEL":
        w = 13.0 * factor
        h = 1.8 * max(0.85, factor)
        pitch_x = 14.0 * factor
        pitch_y = 6.6 * factor
        ys = _grid_positions(sh, pitch_y, margin + 3.0)
        xs = _grid_positions(sw, pitch_x, margin + 5.0)
        for row, b in enumerate(ys):
            row_angle = 10.0 if row % 2 == 0 else -10.0
            offset = pitch_x / 2.0 if row % 2 else 0.0
            for a0 in xs:
                append(WallpaperElement("rounded", a0 + offset, b, w, h, h / 2.0, row_angle, "wave"))

    elif key == "CIRCUIT FIELD":
        track_w = 10.5 * factor
        track_h = 1.3 * max(0.85, factor)
        node_d = 2.4 * max(0.85, factor)
        pitch_x = 14.0 * factor
        pitch_y = 8.0 * factor
        ys = _grid_positions(sh, pitch_y, margin + 3.0)
        xs = _grid_positions(sw, pitch_x, margin + 5.0)
        for row, b in enumerate(ys):
            offset = pitch_x / 2.0 if row % 2 else 0.0
            for col, a0 in enumerate(xs):
                a = a0 + offset
                append(WallpaperElement("rounded", a, b, track_w, track_h, track_h / 2.0, 0.0, "track"))
                # Naprzemienny węzeł daje wzór PCB, ale ogranicza liczbę elementów.
                if (row + col) % 2 == 0:
                    append(WallpaperElement("circle", a + track_w / 2.0, b, node_d, node_d, node_d / 2.0, 0.0, "node"))

    elif key in {"WOOD GRAIN — OAK", "WOOD GRAIN — WALNUT", "WOOD GRAIN — DARK WOOD"}:
        # A47: deterministyczny relief słojów. Nie używamy losowości, aby ten
        # sam projekt po ponownym otwarciu generował identyczną geometrię/STL.
        if key.endswith("OAK"):
            pitch = 6.8 * factor
            line_h = 0.75
            knot_every = 5
        elif key.endswith("WALNUT"):
            pitch = 5.8 * factor
            line_h = 0.82
            knot_every = 4
        else:
            pitch = 4.9 * factor
            line_h = 0.90
            knot_every = 3
        usable_w = max(sw - 2.0 * margin, 0.0)
        line_w = max(usable_w * 0.86, min(usable_w, 8.0))
        ys = _grid_positions(sh, pitch, margin + 1.0)
        for row, b in enumerate(ys):
            # Krótkie przesunięcia i niewielki kąt tworzą naturalniejszy rytm,
            # ale nadal pozostają całkowicie przewidywalne.
            phase = ((row % 5) - 2) * 0.035 * usable_w
            ang = (-1.6, -0.7, 0.0, 0.8, 1.4)[row % 5]
            append(WallpaperElement(
                "rounded", phase, b, line_w, line_h, line_h / 2.0, ang,
                "wood_grain", "recess", 0.0,
            ))
            # Co kilka pasów dodajemy "sęk" z dwóch eliptycznych rowków.
            if row % knot_every == knot_every // 2 and usable_w > 26.0:
                side = -1.0 if (row // knot_every) % 2 else 1.0
                ka = side * min(usable_w * 0.22, 18.0)
                kw = 7.2 if key.endswith("OAK") else 8.4
                kh = 2.4 if key.endswith("OAK") else 2.8
                append(WallpaperElement("oval", ka, b + pitch * 0.22, kw, kh, 0.0, 0.0, "wood_knot", "recess", 0.0))
                append(WallpaperElement("oval", ka, b + pitch * 0.22, kw * 0.55, kh * 0.52, 0.0, 0.0, "wood_knot_inner", "recess", 0.0))

    elif key in {"BRUSHED PANEL — HORIZONTAL", "BRUSHED PANEL — FINE"}:
        # A47: subtelne szczotkowanie panelu audio. Linie są płytkie i rzadkie,
        # więc nie tworzą ciężkiej siatki booleanów w dokładnym renderze.
        fine = key.endswith("FINE")
        pitch = (2.6 if fine else 3.8) * max(0.82, factor)
        line_h = 0.38 if fine else 0.48
        usable_w = max(sw - 2.0 * margin, 0.0)
        line_w = max(usable_w * 0.92, min(usable_w, 8.0))
        for row, b in enumerate(_grid_positions(sh, pitch, margin + 0.8)):
            shift = ((row % 3) - 1) * min(usable_w * 0.02, 1.2)
            append(WallpaperElement("rounded", shift, b, line_w, line_h, line_h / 2.0, 0.0, "brushed_line", "recess", 0.0))

    elif key in {"RIVETED METAL — FRAME", "RIVETED METAL — PANEL", "RIVETED METAL — DUAL PANEL"}:
        for element in _riveted_metal_elements(
            key, sw, sh, margin=margin, density=density,
            rivet_diameter=rivet_diameter, rivet_pitch=rivet_pitch,
            rivet_height=rivet_height, seam_width=seam_width, seam_depth=seam_depth,
            smart_spacing=smart_rivet_spacing, corner_guard=rivet_corner_guard,
        ):
            append(element)

    elif key in {"RIVETED METAL — FRAME HEAVY", "RIVETED METAL — PANEL HEAVY", "RIVETED METAL — CRATE"}:
        for element in _riveted_metal_heavy_elements(
            key, sw, sh, margin=margin, density=density,
            rivet_diameter=rivet_diameter, rivet_pitch=rivet_pitch,
            rivet_height=rivet_height, seam_width=seam_width, seam_depth=seam_depth,
            smart_spacing=smart_rivet_spacing, corner_guard=rivet_corner_guard,
        ):
            append(element)

    elif key in {"RIVETED METAL — DOUBLE FRAME", "RIVETED METAL — CORNER PLATES", "RIVETED METAL — CRATE ARMOR"}:
        for element in _riveted_metal_advanced_elements(
            key, sw, sh, margin=margin, density=density,
            rivet_diameter=rivet_diameter, rivet_pitch=rivet_pitch,
            rivet_height=rivet_height, seam_width=seam_width, seam_depth=seam_depth,
            rivet_rows=rivet_rows, corner_plate_size=corner_plate_size,
            smart_spacing=smart_rivet_spacing, corner_guard=rivet_corner_guard,
        ):
            append(element)

    else:
        raise ValueError(f"Nieznany wzór tapety: {pattern}")

    return items[:max_elements]


def filter_elements_against_obstacles(
    elements: Iterable[WallpaperElement],
    obstacles: Iterable[SurfaceObstacle],
    *,
    clearance: float = 1.5,
) -> tuple[list[WallpaperElement], int]:
    """Usuń moduły nachodzące na otwory i strefy mocowań.

    Okrągłe słupki są sprawdzane jako okręgi, nie jako prostokątne AABB.
    """
    obstacles = list(obstacles)
    accepted: list[WallpaperElement] = []
    skipped = 0
    for element in elements:
        if any(element_overlaps_obstacle(element, obstacle, clearance) for obstacle in obstacles):
            skipped += 1
            continue
        accepted.append(element)
    return accepted, skipped
