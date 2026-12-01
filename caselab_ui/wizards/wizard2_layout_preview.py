"""Kreator 2.0 — model graficznego podglądu planu rozmieszczenia.

W1746B3Z1A23 oddziela projekcję planera od Tkintera. Ten moduł nie rysuje
widgetów; zamienia ``plan_layout()`` na prostą scenę w pikselach. Dzięki temu
GUI i testy korzystają dokładnie z tych samych danych, bez ponownego liczenia
geometrii elementów.

W1746B3Z1A24 dodaje odwrotną projekcję Canvas -> lokalne U/V. Interaktywny
podgląd może więc zmieniać wyłącznie intencję użytkownika (preferred U/V), a
planer A22 nadal pozostaje jedynym źródłem pozycji końcowych i kolizji.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from .wizard2_layout import normalize_surface


SURFACE_ORDER = (
    "front", "back", "left", "right", "lid", "bottom",
    "panel_front", "panel_back",
    "front_inside", "back_inside", "left_inside", "right_inside",
    "lid_inside", "bottom_inside",
)


@dataclass(frozen=True)
class PreviewRect:
    key: str
    index: int
    label: str
    surface: str
    x0: float
    y0: float
    x1: float
    y1: float
    center_x: float
    center_y: float
    u: float
    v: float
    width: float
    height: float
    preferred_x0: float | None
    preferred_y0: float | None
    preferred_x1: float | None
    preferred_y1: float | None
    preferred_center_x: float | None
    preferred_center_y: float | None
    preferred_u: float
    preferred_v: float
    moved: bool
    valid: bool
    issue_kinds: tuple[str, ...]


@dataclass(frozen=True)
class PreviewScene:
    surface: str
    width_px: int
    height_px: int
    scale: float
    surface_box: tuple[float, float, float, float]
    safe_box: tuple[float, float, float, float]
    u_min: float
    u_max: float
    v_min: float
    v_max: float
    edge_margin: float
    collision_margin: float
    axis_u: str
    axis_v: str
    rects: tuple[PreviewRect, ...]
    issue_messages: tuple[str, ...]


def _axis_names(surface: str) -> tuple[str, str]:
    wall = normalize_surface(surface)
    axis_u = "Y" if wall in {"left", "right", "left_inside", "right_inside"} else "X"
    axis_v = "Y" if wall in {"lid", "bottom", "lid_inside", "bottom_inside"} else "Z"
    return axis_u, axis_v


def surface_choices(plan: Mapping[str, Any]) -> list[str]:
    """Zwraca powierzchnie istotne dla bieżącego planu w stabilnej kolejności."""
    seen: set[str] = set()
    active: list[str] = []
    for p in plan.get("placements", ()):
        surface = normalize_surface(getattr(p, "surface", ""))
        if surface and surface not in seen:
            seen.add(surface)
            active.append(surface)
    for issue in plan.get("issues", ()):
        surface = normalize_surface(getattr(issue, "surface", ""))
        if surface and surface not in seen:
            seen.add(surface)
            active.append(surface)

    ordered = [surface for surface in SURFACE_ORDER if surface in seen]
    ordered.extend(sorted(surface for surface in active if surface not in SURFACE_ORDER))
    return ordered


def _issue_map(plan: Mapping[str, Any], surface: str) -> tuple[dict[tuple[str, int], set[str]], tuple[str, ...]]:
    by_item: dict[tuple[str, int], set[str]] = {}
    messages: list[str] = []
    placements = [p for p in plan.get("placements", ()) if normalize_surface(getattr(p, "surface", "")) == surface]
    label_ids: dict[str, list[tuple[str, int]]] = {}
    for p in placements:
        label_ids.setdefault(str(getattr(p, "label", "")), []).append((str(getattr(p, "key", "")), int(getattr(p, "index", 0))))

    for issue in plan.get("issues", ()):
        if normalize_surface(getattr(issue, "surface", "")) != surface:
            continue
        key = str(getattr(issue, "key", ""))
        index = int(getattr(issue, "index", 0))
        kind = str(getattr(issue, "kind", "issue"))
        by_item.setdefault((key, index), set()).add(kind)
        other_label = str(getattr(issue, "other_label", "") or "")
        for other_id in label_ids.get(other_label, ()):  # druga strona kolizji
            by_item.setdefault(other_id, set()).add(kind)
        msg = str(getattr(issue, "message", "") or "")
        if msg and msg not in messages:
            messages.append(msg)
    return by_item, tuple(messages)



def local_to_canvas(scene: PreviewScene, u: float, v: float) -> tuple[float, float]:
    """Przelicza lokalne U/V powierzchni na współrzędne Canvas."""
    left, _top, _right, bottom = scene.surface_box
    scale = max(float(scene.scale), 1e-12)
    x = left + (float(u) - float(scene.u_min)) * scale
    y = bottom - (float(v) - float(scene.v_min)) * scale
    return x, y


def canvas_to_local(scene: PreviewScene, x: float, y: float, *, clamp: bool = False) -> tuple[float, float]:
    """Przelicza punkt Canvas na lokalne współrzędne powierzchni U/V.

    To dokładna funkcja odwrotna do projekcji użytej przez
    :func:`build_preview_scene`. Opcjonalne ``clamp`` ogranicza środek kursora
    do surowego obrysu powierzchni; margines krawędzi i rozmiar elementu nadal
    ocenia planer, więc pozycja przy samej krawędzi może prawidłowo stać się
    czerwona w trybie ręcznym.
    """
    left, _top, _right, bottom = scene.surface_box
    scale = max(float(scene.scale), 1e-12)
    u = float(scene.u_min) + (float(x) - left) / scale
    v = float(scene.v_min) + (bottom - float(y)) / scale
    if clamp:
        u = min(max(u, float(scene.u_min)), float(scene.u_max))
        v = min(max(v, float(scene.v_min)), float(scene.v_max))
    return u, v

def build_preview_scene(
    plan: Mapping[str, Any],
    surface: str,
    *,
    canvas_width: int = 640,
    canvas_height: int = 300,
    padding: int = 28,
) -> PreviewScene | None:
    """Projektuje jedną powierzchnię planu na układ współrzędnych Canvas.

    Pozycja ``preferred`` jest zwracana tylko dla elementów przesuniętych przez
    AUTO. Prostokąt bieżący zawsze odpowiada dokładnie ``Placement.u/v`` z
    zamrożonego planu używanego później do tworzenia projektu.
    """
    wall = normalize_surface(surface)
    bounds_map = plan.get("bounds", {}) or {}
    bounds = bounds_map.get(wall)
    if bounds is None:
        return None

    cw = max(int(canvas_width), 120)
    ch = max(int(canvas_height), 120)
    pad = max(int(padding), 8)
    bw = max(float(getattr(bounds, "width", 0.0)), 1e-9)
    bh = max(float(getattr(bounds, "height", 0.0)), 1e-9)
    draw_w = max(cw - 2 * pad, 1)
    draw_h = max(ch - 2 * pad, 1)
    scale = max(min(draw_w / bw, draw_h / bh), 1e-9)
    used_w = bw * scale
    used_h = bh * scale
    left = (cw - used_w) / 2.0
    top = (ch - used_h) / 2.0
    right = left + used_w
    bottom = top + used_h

    u_min = float(getattr(bounds, "u_min"))
    u_max = float(getattr(bounds, "u_max"))
    v_min = float(getattr(bounds, "v_min"))
    v_max = float(getattr(bounds, "v_max"))

    def point(u: float, v: float) -> tuple[float, float]:
        x = left + (float(u) - u_min) * scale
        # Canvas ma Y rosnące w dół; lokalne V planera rośnie do góry.
        y = bottom - (float(v) - v_min) * scale
        return x, y

    edge = max(float(plan.get("edge_margin", 0.0) or 0.0), 0.0)
    safe_u0 = min(max(u_min + edge, u_min), u_max)
    safe_u1 = max(min(u_max - edge, u_max), u_min)
    safe_v0 = min(max(v_min + edge, v_min), v_max)
    safe_v1 = max(min(v_max - edge, v_max), v_min)
    # Gdy margines jest większy niż połowa małej powierzchni, obszar bezpieczny
    # matematycznie znika. W podglądzie pokazujemy wtedy linię w środku zamiast
    # odwróconego prostokąta; sam planer nadal zgłasza brak miejsca.
    if safe_u0 > safe_u1:
        safe_u0 = safe_u1 = (u_min + u_max) / 2.0
    if safe_v0 > safe_v1:
        safe_v0 = safe_v1 = (v_min + v_max) / 2.0
    sx0, sy1 = point(safe_u0, safe_v0)
    sx1, sy0 = point(safe_u1, safe_v1)

    issue_by_item, issue_messages = _issue_map(plan, wall)
    rects: list[PreviewRect] = []
    for p in plan.get("placements", ()):
        if normalize_surface(getattr(p, "surface", "")) != wall:
            continue
        pu = float(getattr(p, "u"))
        pv = float(getattr(p, "v"))
        pw = max(float(getattr(p, "width")), 0.1)
        ph = max(float(getattr(p, "height")), 0.1)
        x0, y1 = point(pu - pw / 2.0, pv - ph / 2.0)
        x1, y0 = point(pu + pw / 2.0, pv + ph / 2.0)
        cx, cy = point(pu, pv)

        moved = bool(getattr(p, "moved", False))
        pref_u = float(getattr(p, "preferred_u", pu))
        pref_v = float(getattr(p, "preferred_v", pv))
        if moved:
            px0, py1 = point(pref_u - pw / 2.0, pref_v - ph / 2.0)
            px1, py0 = point(pref_u + pw / 2.0, pref_v + ph / 2.0)
            pcx, pcy = point(pref_u, pref_v)
        else:
            px0 = py0 = px1 = py1 = pcx = pcy = None

        key = str(getattr(p, "key", ""))
        index = int(getattr(p, "index", 0))
        rects.append(PreviewRect(
            key=key,
            index=index,
            label=str(getattr(p, "label", key)),
            surface=wall,
            x0=x0, y0=y0, x1=x1, y1=y1,
            center_x=cx, center_y=cy,
            u=pu, v=pv, width=pw, height=ph,
            preferred_x0=px0, preferred_y0=py0,
            preferred_x1=px1, preferred_y1=py1,
            preferred_center_x=pcx, preferred_center_y=pcy,
            preferred_u=pref_u, preferred_v=pref_v,
            moved=moved,
            valid=bool(getattr(p, "valid", False)),
            issue_kinds=tuple(sorted(issue_by_item.get((key, index), set()))),
        ))

    axis_u, axis_v = _axis_names(wall)
    return PreviewScene(
        surface=wall,
        width_px=cw,
        height_px=ch,
        scale=scale,
        surface_box=(left, top, right, bottom),
        safe_box=(sx0, sy0, sx1, sy1),
        u_min=u_min, u_max=u_max, v_min=v_min, v_max=v_max,
        edge_margin=edge,
        collision_margin=max(float(plan.get("collision_margin", 0.0) or 0.0), 0.0),
        axis_u=axis_u,
        axis_v=axis_v,
        rects=tuple(rects),
        issue_messages=issue_messages,
    )
