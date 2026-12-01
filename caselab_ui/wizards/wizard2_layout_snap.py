"""Kreator 2.0 — inteligentne przyciąganie ręcznego rozmieszczenia.

W1746B3Z1A26 dodaje SNAP bez zmiany logiki planera A22. Moduł pracuje na
prostokątach ``PreviewRect`` i wylicza wyłącznie korektę sztywnego wektora
grupy podczas przeciągania. Nie zapisuje override'ów i nie rozstrzyga kolizji.

Przyciąganie obejmuje:
- krawędzie i środek bezpiecznego obszaru powierzchni,
- zgodne krawędzie/środki innych elementów,
- sąsiedztwo z odstępem równym ``collision_margin`` planera.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class SnapGuide:
    axis: str          # "u" albo "v"
    value: float       # lokalna współrzędna prowadnicy
    kind: str          # safe / align / gap
    label: str = ""


@dataclass(frozen=True)
class SnapResult:
    du: float
    dv: float
    snapped_u: bool
    snapped_v: bool
    guides: tuple[SnapGuide, ...]


def _box(item: Any, du: float = 0.0, dv: float = 0.0) -> tuple[float, float, float, float]:
    u = float(getattr(item, "u")) + float(du)
    v = float(getattr(item, "v")) + float(dv)
    w = max(float(getattr(item, "width")), 0.0)
    h = max(float(getattr(item, "height")), 0.0)
    return u - w / 2.0, v - h / 2.0, u + w / 2.0, v + h / 2.0


def _group_box(items: Iterable[Any], du: float, dv: float) -> tuple[float, float, float, float]:
    boxes = [_box(item, du, dv) for item in items]
    if not boxes:
        raise ValueError("Brak elementów do przyciągnięcia.")
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _safe_limits(scene: Any, axis: str) -> tuple[float, float]:
    edge = max(float(getattr(scene, "edge_margin", 0.0)), 0.0)
    if axis == "u":
        lo = float(getattr(scene, "u_min")) + edge
        hi = float(getattr(scene, "u_max")) - edge
    elif axis == "v":
        lo = float(getattr(scene, "v_min")) + edge
        hi = float(getattr(scene, "v_max")) - edge
    else:
        raise ValueError(f"Nieznana oś SNAP: {axis}")
    if lo > hi:
        mid = (lo + hi) / 2.0
        return mid, mid
    return lo, hi


def _axis_anchors(box: tuple[float, float, float, float], axis: str) -> dict[str, float]:
    if axis == "u":
        lo, hi = box[0], box[2]
    else:
        lo, hi = box[1], box[3]
    return {"min": lo, "center": (lo + hi) / 2.0, "max": hi}


def _axis_candidates(
    axis: str,
    group_box: tuple[float, float, float, float],
    scene: Any,
    other_items: Iterable[Any],
    gap: float,
) -> list[tuple[float, int, SnapGuide]]:
    """Zwraca kandydatów jako ``(delta, priority, guide)``.

    Mniejszy ``priority`` wygrywa przy identycznej odległości. Priorytet:
    środek bezpiecznego obszaru, zgodne osie elementów, krawędzie bezpieczne,
    a następnie sąsiedztwo z wymaganym odstępem.
    """
    ga = _axis_anchors(group_box, axis)
    safe_lo, safe_hi = _safe_limits(scene, axis)
    safe_center = (safe_lo + safe_hi) / 2.0
    out: list[tuple[float, int, SnapGuide]] = [
        (safe_center - ga["center"], 0, SnapGuide(axis, safe_center, "safe", "środek")),
        (safe_lo - ga["min"], 2, SnapGuide(axis, safe_lo, "safe", "krawędź")),
        (safe_hi - ga["max"], 2, SnapGuide(axis, safe_hi, "safe", "krawędź")),
    ]

    for other in other_items:
        ob = _box(other)
        oa = _axis_anchors(ob, axis)
        label = str(getattr(other, "label", "element"))
        # Wyrównanie homologicznych krawędzi i środków.
        out.extend([
            (oa["min"] - ga["min"], 1, SnapGuide(axis, oa["min"], "align", label)),
            (oa["center"] - ga["center"], 1, SnapGuide(axis, oa["center"], "align", label)),
            (oa["max"] - ga["max"], 1, SnapGuide(axis, oa["max"], "align", label)),
        ])
        # Sąsiedztwo z dokładnie takim samym minimalnym odstępem jak planer.
        g = max(float(gap), 0.0)
        out.extend([
            ((oa["min"] - g) - ga["max"], 3, SnapGuide(axis, oa["min"], "gap", label)),
            ((oa["max"] + g) - ga["min"], 3, SnapGuide(axis, oa["max"], "gap", label)),
        ])
    return out


def _best_axis_snap(
    axis: str,
    group_box: tuple[float, float, float, float],
    scene: Any,
    other_items: Iterable[Any],
    gap: float,
    tolerance: float,
) -> tuple[float, SnapGuide | None]:
    tol = max(float(tolerance), 0.0)
    candidates = _axis_candidates(axis, group_box, scene, other_items, gap)
    eligible = [c for c in candidates if abs(c[0]) <= tol + 1e-12]
    if not eligible:
        return 0.0, None
    delta, _priority, guide = min(eligible, key=lambda c: (abs(c[0]), c[1], c[2].value))
    return float(delta), guide


def snap_translation(
    selected_items: Iterable[Any],
    other_items: Iterable[Any],
    scene: Any,
    du: float,
    dv: float,
    *,
    tolerance: float = 1.0,
    gap: float = 0.0,
) -> SnapResult:
    """Koryguje sztywny wektor przeciągania o najbliższe cele SNAP.

    U i V są oceniane niezależnie. Najpierw analizowana jest grupa już
    przesunięta o surowy ``du/dv``; wynik nigdy nie deformuje wzajemnego układu
    zaznaczonych elementów.
    """
    selected = list(selected_items)
    others = list(other_items)
    if not selected:
        return SnapResult(float(du), float(dv), False, False, ())

    moved_box = _group_box(selected, float(du), float(dv))
    corr_u, guide_u = _best_axis_snap("u", moved_box, scene, others, gap, tolerance)
    corr_v, guide_v = _best_axis_snap("v", moved_box, scene, others, gap, tolerance)

    guides = tuple(g for g in (guide_u, guide_v) if g is not None)
    return SnapResult(
        du=round(float(du) + corr_u, 6),
        dv=round(float(dv) + corr_v, 6),
        snapped_u=guide_u is not None,
        snapped_v=guide_v is not None,
        guides=guides,
    )
