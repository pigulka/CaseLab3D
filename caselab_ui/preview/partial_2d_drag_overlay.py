"""Lekki lokalny overlay 2D podczas przeciągania — FIX278W1744B.

W1744A wprowadził lokalny ``LIVE 2D`` zamiast pełnego ``draw_preview()``
podczas geometrycznego B1-Motion. W1744B domyka ten mechanizm: dodaje
precyzyjną diagnostykę czasu klatek, licznik zablokowanych prób pełnego redraw,
liczbę końcowych renderów/hitboxów oraz twardy kontrakt „0 pełnych renderów
wykonanych podczas geometrycznego drag”.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from dataclasses import asdict, dataclass, field
import time
from typing import Any, Iterable


_OVERLAY_TAG = "partial_2d_drag_overlay"
_SUPPORTED_KINDS = {
    "hole", "panel", "text", "post", "display", "pcb_board", "pcb_clip",
    "multi_selection",
}


@dataclass
class Partial2DDiagnostics:
    sessions: int = 0
    frames: int = 0
    overlay_creates: int = 0
    clears: int = 0
    suppressed_requests: int = 0
    hard_guard_blocks: int = 0
    full_redraws: int = 0
    full_redraws_during_drag: int = 0
    create_errors: int = 0
    update_errors: int = 0
    last_update_ms: float = 0.0
    max_update_ms: float = 0.0
    total_update_ms: float = 0.0
    last_kind: str = ""
    last_reason: str = ""
    last_boxes: int = 0
    last_session_frames: int = 0
    last_hitbox_count: int = 0
    last_full_redraw_reason: str = ""


def _diagnostics(app: Any) -> Partial2DDiagnostics:
    stats = getattr(app, "_partial_2d_diagnostics", None)
    if not isinstance(stats, Partial2DDiagnostics):
        stats = Partial2DDiagnostics()
        app._partial_2d_diagnostics = stats
    return stats


def get_partial_2d_diagnostics(app: Any) -> dict[str, Any]:
    """Zwróć snapshot statystyk W1744B do okna diagnostycznego."""
    stats = asdict(_diagnostics(app))
    frames = int(stats.get("frames", 0) or 0)
    stats["average_update_ms"] = (
        float(stats.get("total_update_ms", 0.0) or 0.0) / frames if frames else 0.0
    )
    state = getattr(app, "_partial_2d_drag_overlay_state", None)
    stats["active"] = isinstance(state, Partial2DDragOverlayState)
    stats["active_frames"] = int(getattr(state, "frames", 0) or 0) if stats["active"] else 0
    stats["in_geometry_drag"] = bool(getattr(app, "_preview_geometry_drag_in_progress", False))
    # Twardy kontrakt W1744B: ta wartość ma pozostać 0. Każda próba wejścia
    # w pełny renderer podczas drag jest przechwytywana wcześniej.
    stats["zero_full_redraw_during_drag"] = int(stats.get("full_redraws_during_drag", 0) or 0) == 0
    return stats


def reset_partial_2d_diagnostics(app: Any) -> None:
    app._partial_2d_diagnostics = Partial2DDiagnostics()
    app._partial_2d_suppressed_full_redraws = 0


def record_suppressed_full_redraw(app: Any, reason: str, *, hard_guard: bool = False) -> None:
    """Zapisz próbę ciężkiego redraw przechwyconą podczas B1-Motion."""
    stats = _diagnostics(app)
    stats.suppressed_requests += 1
    if hard_guard:
        stats.hard_guard_blocks += 1
    stats.last_reason = str(reason or "drag_guard")
    app._partial_2d_suppressed_full_redraws = int(
        getattr(app, "_partial_2d_suppressed_full_redraws", 0) or 0
    ) + 1


def record_full_redraw_completed(app: Any, reason: str = "render") -> None:
    """Zapisz ukończony pełny render i stan hitboxów po renderze."""
    stats = _diagnostics(app)
    stats.full_redraws += 1
    if bool(getattr(app, "_preview_geometry_drag_in_progress", False)):
        # Ta gałąź nie powinna być osiągalna po twardym guardzie W1744B.
        stats.full_redraws_during_drag += 1
    stats.last_full_redraw_reason = str(reason or "render")
    try:
        stats.last_hitbox_count = len(list(getattr(app, "preview_hitboxes", []) or []))
    except Exception:
        stats.last_hitbox_count = 0


@dataclass
class Partial2DDragOverlayState:
    identity: tuple[Any, ...]
    boxes: tuple[tuple[float, float, float, float], ...]
    rect_ids: list[int] = field(default_factory=list)
    label_id: int | None = None
    allow_x: bool = True
    allow_y: bool = True
    frames: int = 0


def _identity(kind: str, data: Any) -> tuple[Any, ...]:
    kind = str(kind or "").strip().lower()
    data = data if isinstance(data, dict) else {}
    if kind in {"hole", "text"}:
        return kind, "index", int(data.get("index", -1) or -1)
    if kind == "panel":
        return kind, "side", str(data.get("side", "front")).strip().lower()
    if kind == "post":
        return kind, "post_id", str(data.get("post_id", "")).strip().lower()
    if kind == "display":
        return kind, "target", str(data.get("target", "lid_display_window")).strip().lower()
    if kind == "pcb_clip":
        return kind, "clip_id", int(data.get("clip_id", 1) or 1)
    if kind == "pcb_board":
        return kind, "target", str(data.get("target", "pcb_board")).strip().lower()
    if kind == "multi_selection":
        return kind, "group"
    return kind,


def _same_hitbox(kind: str, data: Any, hitbox: Any) -> bool:
    try:
        return _identity(kind, data) == _identity(hitbox.get("kind"), hitbox.get("data", {}))
    except Exception:
        return False


def _axis_mask(data: Any) -> tuple[bool, bool]:
    data = data if isinstance(data, dict) else {}
    axes = list(data.get("drag_axes", []) or [])
    if not axes:
        return True, True
    allow_x = False
    allow_y = False
    for axis in axes:
        try:
            allow_x = allow_x or abs(float(axis.get("dx", 0.0) or 0.0)) > 1e-12
            allow_y = allow_y or abs(float(axis.get("dy", 0.0) or 0.0)) > 1e-12
        except Exception:
            continue
    return allow_x, allow_y


def _collect_boxes(app: Any, kind: str, data: Any) -> tuple[tuple[float, float, float, float], ...]:
    hitboxes = list(getattr(app, "preview_hitboxes", []) or [])
    boxes: list[tuple[float, float, float, float]] = []

    if str(kind or "").strip().lower() == "multi_selection":
        try:
            selected: Iterable[Any] = app.get_preview_multi_selection()
        except Exception:
            selected = list(getattr(app, "preview_multi_selection", []) or [])
        for element in selected:
            if not isinstance(element, dict):
                continue
            e_kind = str(element.get("kind", ""))
            e_data = element.get("data", {})
            for hb in hitboxes:
                if _same_hitbox(e_kind, e_data, hb):
                    try:
                        boxes.append(tuple(map(float, hb.get("bbox", ())))[:4])
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    else:
        for hb in hitboxes:
            if _same_hitbox(kind, data, hb):
                try:
                    boxes.append(tuple(map(float, hb.get("bbox", ())))[:4])
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if not boxes:
        hb = getattr(app, "preview_press_hitbox", None)
        try:
            box = tuple(map(float, hb.get("bbox", ())))[:4]
            if len(box) == 4:
                boxes.append(box)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Te same słupki LCD mogą mieć kilka nakładających się hitboxów. Zachowaj
    # unikalne prostokąty, żeby lokalny overlay pozostał lekki.
    unique: list[tuple[float, float, float, float]] = []
    seen: set[tuple[float, float, float, float]] = set()
    for box in boxes[:64]:
        if len(box) != 4:
            continue
        rounded = tuple(round(float(v), 3) for v in box)
        if rounded in seen:
            continue
        seen.add(rounded)
        unique.append(tuple(float(v) for v in box))
    return tuple(unique)


def clear_partial_2d_drag_overlay(app: Any, *, reason: str = "clear") -> bool:
    """Usuń lokalny overlay i przywróć zwykłe nakładki zaznaczenia."""
    state = getattr(app, "_partial_2d_drag_overlay_state", None)
    stats = _diagnostics(app)
    canvas = getattr(app, "preview_canvas", None)
    changed = state is not None
    if isinstance(state, Partial2DDragOverlayState):
        stats.last_session_frames = int(state.frames or 0)
    if canvas is not None:
        try:
            canvas.delete(_OVERLAY_TAG)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        for tag in ("selection_overlay", "preview_element_hover", "multi_group_bounds"):
            try:
                canvas.itemconfigure(tag, state="normal")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if changed:
        stats.clears += 1
    stats.last_reason = str(reason or "clear")
    app._partial_2d_drag_overlay_state = None
    app._partial_2d_drag_overlay_last_reason = str(reason or "clear")
    return changed


def update_partial_2d_drag_overlay(app: Any, kind: str, data: Any, dx_px: float, dy_px: float) -> bool:
    """Przesuń tylko roboczy obrys aktywnego elementu na Canvas.

    Funkcja nie odczytuje parametrów projektu i nie wywołuje rendererów 2D.
    Koszt pojedynczej klatki to wyłącznie kilka ``canvas.coords``. W1744B
    mierzy czas dokładnie tej lekkiej części, bez pełnego renderera.
    """
    started = time.perf_counter()
    kind = str(kind or "").strip().lower()
    if kind not in _SUPPORTED_KINDS:
        return False
    canvas = getattr(app, "preview_canvas", None)
    if canvas is None:
        return False

    stats = _diagnostics(app)
    identity = _identity(kind, data)
    state = getattr(app, "_partial_2d_drag_overlay_state", None)
    if not isinstance(state, Partial2DDragOverlayState) or state.identity != identity:
        clear_partial_2d_drag_overlay(app, reason="new_drag")
        boxes = _collect_boxes(app, kind, data)
        if not boxes:
            return False
        allow_x, allow_y = (True, True) if kind == "multi_selection" else _axis_mask(data)
        state = Partial2DDragOverlayState(
            identity=identity,
            boxes=boxes,
            allow_x=allow_x,
            allow_y=allow_y,
        )
        try:
            for box in boxes:
                rect_id = canvas.create_rectangle(
                    *box,
                    outline="#f59e0b",
                    width=3,
                    dash=(5, 3),
                    fill="",
                    tags=(_OVERLAY_TAG,),
                )
                state.rect_ids.append(rect_id)
            x1, y1, _x2, _y2 = boxes[0]
            state.label_id = canvas.create_text(
                x1 + 3,
                y1 - 4,
                text="LIVE 2D",
                anchor="sw",
                font=("Segoe UI", 7, "bold"),
                fill="#b45309",
                tags=(_OVERLAY_TAG,),
            )
            for tag in ("selection_overlay", "preview_element_hover", "multi_group_bounds"):
                try:
                    canvas.itemconfigure(tag, state="hidden")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            canvas.tag_raise(_OVERLAY_TAG)
        except Exception:
            stats.create_errors += 1
            clear_partial_2d_drag_overlay(app, reason="create_error")
            return False
        app._partial_2d_drag_overlay_state = state
        stats.sessions += 1
        stats.overlay_creates += 1
        stats.last_boxes = len(boxes)

    move_x = float(dx_px) if state.allow_x else 0.0
    move_y = float(dy_px) if state.allow_y else 0.0
    try:
        for rect_id, box in zip(state.rect_ids, state.boxes):
            x1, y1, x2, y2 = box
            canvas.coords(rect_id, x1 + move_x, y1 + move_y, x2 + move_x, y2 + move_y)
        if state.label_id is not None and state.boxes:
            x1, y1, _x2, _y2 = state.boxes[0]
            canvas.coords(state.label_id, x1 + move_x + 3, y1 + move_y - 4)
        canvas.tag_raise(_OVERLAY_TAG)
    except Exception:
        stats.update_errors += 1
        clear_partial_2d_drag_overlay(app, reason="update_error")
        return False

    state.frames += 1
    app._partial_2d_drag_overlay_frames = int(getattr(app, "_partial_2d_drag_overlay_frames", 0) or 0) + 1
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    stats.frames += 1
    stats.last_update_ms = elapsed_ms
    stats.max_update_ms = max(stats.max_update_ms, elapsed_ms)
    stats.total_update_ms += elapsed_ms
    stats.last_kind = kind
    stats.last_reason = "live_update"
    stats.last_boxes = len(state.boxes)
    return True
