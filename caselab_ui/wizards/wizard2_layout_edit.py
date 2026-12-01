"""Kreator 2.0 — czyste operacje edycji grupy w podglądzie rozmieszczenia.

W1746B3Z1A25 dodaje wielokrotny wybór oraz operacje wyrównania/rozkładu bez
Tkintera. Funkcje tego modułu pracują na gotowych prostokątach/Placementach
(mających pola ``key/index/u/v/width/height``) i zwracają wyłącznie nowe
lokalne pozycje U/V. Nie wykonują planowania kolizji — po zastosowaniu wyniku
jedynym źródłem prawdy nadal pozostaje ``wizard2_layout.plan_layout()``.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping


ItemId = tuple[str, int]
PositionMap = dict[ItemId, tuple[float, float]]


def item_id(item: Any) -> ItemId:
    return str(getattr(item, "key")), int(getattr(item, "index"))


def _items(items: Iterable[Any]) -> list[Any]:
    return list(items)


def _box(item: Any) -> tuple[float, float, float, float]:
    u = float(getattr(item, "u"))
    v = float(getattr(item, "v"))
    w = max(float(getattr(item, "width")), 0.0)
    h = max(float(getattr(item, "height")), 0.0)
    return (u - w / 2.0, v - h / 2.0, u + w / 2.0, v + h / 2.0)


def translate_positions(items: Iterable[Any], du: float, dv: float) -> PositionMap:
    """Przesuwa całą zaznaczoną grupę o identyczny wektor U/V."""
    return {
        item_id(item): (
            round(float(getattr(item, "u")) + float(du), 6),
            round(float(getattr(item, "v")) + float(dv), 6),
        )
        for item in _items(items)
    }


def align_positions(items: Iterable[Any], mode: str) -> PositionMap:
    """Wyrównuje elementy do obwiedni aktualnego zaznaczenia.

    Obsługiwane tryby:
    ``u_min``, ``u_center``, ``u_max``, ``v_min``, ``v_center``, ``v_max``.
    Położenie grupy jako całości nie jest niepotrzebnie przenoszone — punktem
    odniesienia jest jej aktualna skrajna krawędź lub środek obwiedni.
    """
    seq = _items(items)
    if len(seq) < 2:
        raise ValueError("Wybierz co najmniej 2 elementy.")

    boxes = [_box(item) for item in seq]
    u_min = min(b[0] for b in boxes)
    v_min = min(b[1] for b in boxes)
    u_max = max(b[2] for b in boxes)
    v_max = max(b[3] for b in boxes)
    u_center = (u_min + u_max) / 2.0
    v_center = (v_min + v_max) / 2.0

    result: PositionMap = {}
    for item in seq:
        u = float(getattr(item, "u"))
        v = float(getattr(item, "v"))
        w = max(float(getattr(item, "width")), 0.0)
        h = max(float(getattr(item, "height")), 0.0)
        if mode == "u_min":
            u = u_min + w / 2.0
        elif mode == "u_center":
            u = u_center
        elif mode == "u_max":
            u = u_max - w / 2.0
        elif mode == "v_min":
            v = v_min + h / 2.0
        elif mode == "v_center":
            v = v_center
        elif mode == "v_max":
            v = v_max - h / 2.0
        else:
            raise ValueError(f"Nieznany tryb wyrównania: {mode}")
        result[item_id(item)] = (round(u, 6), round(v, 6))
    return result


def _safe_axis_limits(scene: Any, axis: str) -> tuple[float, float]:
    """Zwraca granice środka grupy wynikające z bezpiecznego obszaru sceny."""
    edge = max(float(getattr(scene, "edge_margin", 0.0)), 0.0)
    if axis == "u":
        return float(getattr(scene, "u_min")) + edge, float(getattr(scene, "u_max")) - edge
    if axis == "v":
        return float(getattr(scene, "v_min")) + edge, float(getattr(scene, "v_max")) - edge
    raise ValueError(f"Nieznana oś: {axis}")


def distribute_positions(
    items: Iterable[Any],
    axis: str,
    *,
    scene: Any | None = None,
    min_gap: float = 0.0,
) -> PositionMap:
    """Rozkłada min. 3 elementy równomiernie z równymi *przerwami krawędziowymi*.

    Funkcja zachowuje środek aktualnej grupy. Jeżeli do dotrzymania wymaganego
    ``min_gap`` trzeba ją rozszerzyć, robi to symetrycznie. Gdy przekazano scenę,
    rozszerzenie jest przesuwane tak, aby zmieścić się w bezpiecznym obszarze.
    Jeśli nawet cały bezpieczny wymiar jest za mały, zgłaszany jest czytelny
    błąd zamiast tworzenia niewykonalnej pozycji.
    """
    seq = _items(items)
    if len(seq) < 3:
        raise ValueError("Do równomiernego rozłożenia wybierz co najmniej 3 elementy.")
    if axis not in {"u", "v"}:
        raise ValueError(f"Nieznana oś rozkładu: {axis}")

    size_attr = "width" if axis == "u" else "height"
    pos_attr = "u" if axis == "u" else "v"
    other_attr = "v" if axis == "u" else "u"

    ordered = sorted(seq, key=lambda item: (float(getattr(item, pos_attr)), item_id(item)))
    extents = []
    for item in ordered:
        pos = float(getattr(item, pos_attr))
        size = max(float(getattr(item, size_attr)), 0.0)
        extents.append((pos - size / 2.0, pos + size / 2.0))

    current_lo = min(lo for lo, _hi in extents)
    current_hi = max(hi for _lo, hi in extents)
    current_center = (current_lo + current_hi) / 2.0
    total_size = sum(max(float(getattr(item, size_attr)), 0.0) for item in ordered)
    required_gap = max(float(min_gap), 0.0)
    required_span = total_size + required_gap * (len(ordered) - 1)
    target_span = max(current_hi - current_lo, required_span)

    if scene is not None:
        safe_lo, safe_hi = _safe_axis_limits(scene, axis)
        safe_span = safe_hi - safe_lo
        if target_span > safe_span + 1e-9:
            # Spróbuj minimalnego wykonalnego rozkładu. Jeśli nawet on się nie
            # mieści, nie maskujemy problemu planera sztucznym ściskiem.
            target_span = required_span
            if target_span > safe_span + 1e-9:
                axis_name = getattr(scene, "axis_u" if axis == "u" else "axis_v", axis.upper())
                raise ValueError(
                    f"Za mało miejsca na równy rozkład osi {axis_name}: "
                    f"potrzeba {target_span:.1f} mm, dostępne {safe_span:.1f} mm."
                )
        half = target_span / 2.0
        center = min(max(current_center, safe_lo + half), safe_hi - half)
        target_lo = center - half
    else:
        target_lo = current_center - target_span / 2.0

    gap = (target_span - total_size) / (len(ordered) - 1)
    cursor = target_lo
    result: PositionMap = {}
    for item in ordered:
        size = max(float(getattr(item, size_attr)), 0.0)
        pos = cursor + size / 2.0
        cursor += size + gap
        if axis == "u":
            u, v = pos, float(getattr(item, other_attr))
        else:
            u, v = float(getattr(item, other_attr)), pos
        result[item_id(item)] = (round(u, 6), round(v, 6))
    return result


def merge_surface_positions(
    positions: Mapping[ItemId, tuple[float, float]],
    items_by_id: Mapping[ItemId, Any],
) -> dict[ItemId, tuple[str, float, float]]:
    """Dołącza powierzchnię do pozycji — format gotowy do override'ów GUI."""
    out: dict[ItemId, tuple[str, float, float]] = {}
    for ident, (u, v) in positions.items():
        item = items_by_id.get(ident)
        if item is None:
            continue
        out[ident] = (str(getattr(item, "surface")), float(u), float(v))
    return out
