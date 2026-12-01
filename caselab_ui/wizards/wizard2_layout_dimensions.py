"""Kreator 2.0 — dynamiczne wymiary podglądu rozmieszczenia.

A33 utrzymuje obliczenia wymiarów poza Tkinterem. Moduł pracuje na scenie
``PreviewScene`` z A23/A24 i nie zmienia żadnej pozycji. Zwraca jedynie
odległości do bezpiecznych krawędzi, najbliższe odstępy element-element oraz
clearance zgodny z prostokątną metryką planera A22.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Any


@dataclass(frozen=True)
class DimensionMark:
    kind: str                 # edge / peer
    axis: str                 # u / v
    value: float
    u0: float
    v0: float
    u1: float
    v1: float
    label: str
    peer_key: str = ""
    peer_index: int = -1


@dataclass(frozen=True)
class ClearanceInfo:
    value: float
    required: float
    ok: bool
    selected_key: str
    selected_index: int
    selected_label: str
    peer_key: str
    peer_index: int
    peer_label: str


@dataclass(frozen=True)
class DynamicDimensions:
    selected_count: int
    group_u0: float
    group_v0: float
    group_u1: float
    group_v1: float
    edge_left: float
    edge_right: float
    edge_bottom: float
    edge_top: float
    marks: tuple[DimensionMark, ...]
    clearance: ClearanceInfo | None


def _rect_box(rect: Any) -> tuple[float, float, float, float]:
    u = float(getattr(rect, "u"))
    v = float(getattr(rect, "v"))
    w = max(float(getattr(rect, "width")), 0.0)
    h = max(float(getattr(rect, "height")), 0.0)
    return u - w / 2.0, v - h / 2.0, u + w / 2.0, v + h / 2.0


def _group_box(rects: Iterable[Any]) -> tuple[float, float, float, float]:
    boxes = [_rect_box(r) for r in rects]
    return (
        min(b[0] for b in boxes), min(b[1] for b in boxes),
        max(b[2] for b in boxes), max(b[3] for b in boxes),
    )


def _safe_local_box(scene: Any) -> tuple[float, float, float, float]:
    edge = max(float(getattr(scene, "edge_margin", 0.0)), 0.0)
    u0 = float(getattr(scene, "u_min")) + edge
    u1 = float(getattr(scene, "u_max")) - edge
    v0 = float(getattr(scene, "v_min")) + edge
    v1 = float(getattr(scene, "v_max")) - edge
    if u0 > u1:
        u0 = u1 = (float(getattr(scene, "u_min")) + float(getattr(scene, "u_max"))) / 2.0
    if v0 > v1:
        v0 = v1 = (float(getattr(scene, "v_min")) + float(getattr(scene, "v_max"))) / 2.0
    return u0, v0, u1, v1


def _planner_clearance(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    """Zwraca clearance zgodny z regułą kolizji A22.

    Planer powiększa oba prostokąty o połowę wymaganego odstępu na każdej osi,
    dlatego dla rozłącznych prostokątów istotne jest ``max(sep_u, sep_v)``.
    Gdy obrysy już się nakładają, wartość jest ujemna i oznacza minimalną
    penetrację potrzebną do rozdzielenia ich na jednej osi.
    """
    sep_u = max(b[0] - a[2], a[0] - b[2], 0.0)
    sep_v = max(b[1] - a[3], a[1] - b[3], 0.0)
    if sep_u > 0.0 or sep_v > 0.0:
        return max(sep_u, sep_v)
    overlap_u = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    overlap_v = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return -min(overlap_u, overlap_v)


def build_dynamic_dimensions(scene: Any, selected_ids: Iterable[tuple[str, int]]) -> DynamicDimensions | None:
    """Buduje dynamiczne wymiary dla zaznaczenia bieżącej powierzchni.

    Dla grupy odległości do krawędzi liczone są od wspólnej obwiedni. Odstępy
    do sąsiadów i clearance liczone są parami rzeczywistych elementów, dzięki
    czemu pusta przestrzeń wewnątrz multiselectu nie fałszuje wyniku.
    """
    selected_set = {(str(k), int(i)) for k, i in selected_ids}
    if not selected_set:
        return None
    all_rects = list(getattr(scene, "rects", ()) or ())
    selected = [r for r in all_rects if (str(getattr(r, "key", "")), int(getattr(r, "index", 0))) in selected_set]
    if not selected:
        return None
    others = [r for r in all_rects if (str(getattr(r, "key", "")), int(getattr(r, "index", 0))) not in selected_set]

    gu0, gv0, gu1, gv1 = _group_box(selected)
    su0, sv0, su1, sv1 = _safe_local_box(scene)
    edge_left = gu0 - su0
    edge_right = su1 - gu1
    edge_bottom = gv0 - sv0
    edge_top = sv1 - gv1
    mid_u = (gu0 + gu1) / 2.0
    mid_v = (gv0 + gv1) / 2.0

    marks: list[DimensionMark] = [
        DimensionMark("edge", "u", edge_left, su0, mid_v, gu0, mid_v, f"{edge_left:.1f} mm"),
        DimensionMark("edge", "u", edge_right, gu1, mid_v, su1, mid_v, f"{edge_right:.1f} mm"),
        DimensionMark("edge", "v", edge_bottom, mid_u, sv0, mid_u, gv0, f"{edge_bottom:.1f} mm"),
        DimensionMark("edge", "v", edge_top, mid_u, gv1, mid_u, sv1, f"{edge_top:.1f} mm"),
    ]

    horizontal: list[tuple[float, DimensionMark]] = []
    vertical: list[tuple[float, DimensionMark]] = []
    clearance_candidates: list[tuple[float, Any, Any]] = []

    for sr in selected:
        sb = _rect_box(sr)
        for other in others:
            ob = _rect_box(other)
            clearance_candidates.append((_planner_clearance(sb, ob), sr, other))

            overlap_v0 = max(sb[1], ob[1])
            overlap_v1 = min(sb[3], ob[3])
            if overlap_v1 >= overlap_v0 - 1e-9:
                line_v = (overlap_v0 + overlap_v1) / 2.0
                if ob[2] <= sb[0] + 1e-9:
                    gap = sb[0] - ob[2]
                    horizontal.append((gap, DimensionMark(
                        "peer", "u", gap, ob[2], line_v, sb[0], line_v,
                        f"{getattr(sr, 'label', '')} ↔ {getattr(other, 'label', '')}  {gap:.1f} mm",
                        str(getattr(other, "key", "")), int(getattr(other, "index", 0)),
                    )))
                elif sb[2] <= ob[0] + 1e-9:
                    gap = ob[0] - sb[2]
                    horizontal.append((gap, DimensionMark(
                        "peer", "u", gap, sb[2], line_v, ob[0], line_v,
                        f"{getattr(sr, 'label', '')} ↔ {getattr(other, 'label', '')}  {gap:.1f} mm",
                        str(getattr(other, "key", "")), int(getattr(other, "index", 0)),
                    )))

            overlap_u0 = max(sb[0], ob[0])
            overlap_u1 = min(sb[2], ob[2])
            if overlap_u1 >= overlap_u0 - 1e-9:
                line_u = (overlap_u0 + overlap_u1) / 2.0
                if ob[3] <= sb[1] + 1e-9:
                    gap = sb[1] - ob[3]
                    vertical.append((gap, DimensionMark(
                        "peer", "v", gap, line_u, ob[3], line_u, sb[1],
                        f"{getattr(sr, 'label', '')} ↔ {getattr(other, 'label', '')}  {gap:.1f} mm",
                        str(getattr(other, "key", "")), int(getattr(other, "index", 0)),
                    )))
                elif sb[3] <= ob[1] + 1e-9:
                    gap = ob[1] - sb[3]
                    vertical.append((gap, DimensionMark(
                        "peer", "v", gap, line_u, sb[3], line_u, ob[1],
                        f"{getattr(sr, 'label', '')} ↔ {getattr(other, 'label', '')}  {gap:.1f} mm",
                        str(getattr(other, "key", "")), int(getattr(other, "index", 0)),
                    )))

    # Żeby Canvas był czytelny, pokazujemy tylko najbliższego sąsiada na każdej osi.
    if horizontal:
        marks.append(min(horizontal, key=lambda item: item[0])[1])
    if vertical:
        marks.append(min(vertical, key=lambda item: item[0])[1])

    clearance = None
    if clearance_candidates:
        value, sr, other = min(clearance_candidates, key=lambda item: item[0])
        required = max(float(getattr(scene, "collision_margin", 0.0)), 0.0)
        clearance = ClearanceInfo(
            value=float(value), required=required, ok=float(value) >= required - 1e-9,
            selected_key=str(getattr(sr, "key", "")), selected_index=int(getattr(sr, "index", 0)),
            selected_label=str(getattr(sr, "label", "")),
            peer_key=str(getattr(other, "key", "")), peer_index=int(getattr(other, "index", 0)),
            peer_label=str(getattr(other, "label", "")),
        )

    return DynamicDimensions(
        selected_count=len(selected),
        group_u0=gu0, group_v0=gv0, group_u1=gu1, group_v1=gv1,
        edge_left=edge_left, edge_right=edge_right,
        edge_bottom=edge_bottom, edge_top=edge_top,
        marks=tuple(marks), clearance=clearance,
    )


def dimension_summary(dimensions: DynamicDimensions | None, axis_u: str = "U", axis_v: str = "V") -> str:
    if dimensions is None:
        return ""
    d = dimensions
    parts = [
        f"Krawędzie {axis_u}: L {d.edge_left:.1f} / P {d.edge_right:.1f} mm",
        f"{axis_v}: D {d.edge_bottom:.1f} / G {d.edge_top:.1f} mm",
    ]
    if d.clearance is not None:
        c = d.clearance
        state = "OK" if c.ok else "< MIN"
        parts.append(
            f"Clearance {c.selected_label} ↔ {c.peer_label}: {c.value:.1f} mm "
            f"(min {c.required:.1f}) {state}"
        )
    return "  •  ".join(parts)
