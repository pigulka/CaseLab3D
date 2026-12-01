"""Lekki kanał interakcji pomiędzy Canvas 2D i Mini3D.

FIX278W1743C: kanał roboczy ma kontrolę epoki, centralne czyszczenie,
diagnostykę opóźnień oraz obsługę indywidualnych słupków i otworów LID.
Stary callback nie może ponownie pokazać obrysu po Esc, zmianie widoku,
zaznaczenia ani rozpoczęciu następnego przeciągania.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_app.ui_state_manager import io_adapter as _ui_io_adapter
io_fs = _ui_io_adapter()
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable


_INTERACTION_FILENAME = "desktop_interaction.json"
_DEFAULT_INTERVAL_MS = 40
_DEFAULT_TTL_SECONDS = 1.4


@dataclass(slots=True)
class LiveInteractionDiagnostics:
    """Liczniki lekkiego kanału Mini3D bez wpływu na zapis projektu."""

    scheduled: int = 0
    writes: int = 0
    active_writes: int = 0
    clear_writes: int = 0
    coalesced: int = 0
    stale_callbacks: int = 0
    errors: int = 0
    clears: int = 0
    last_sequence: int = 0
    last_kind: str = ""
    last_reason: str = ""
    last_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    last_write_wall_time: float = 0.0


def _diagnostics(app: Any) -> LiveInteractionDiagnostics:
    stats = getattr(app, "_mini3d_live_interaction_diagnostics", None)
    if not isinstance(stats, LiveInteractionDiagnostics):
        stats = LiveInteractionDiagnostics()
        app._mini3d_live_interaction_diagnostics = stats
    return stats


def get_live_mini3d_diagnostics(app: Any) -> dict[str, Any]:
    """Zwróć bezpieczny snapshot do okna Diagnostyka podglądu."""
    stats = asdict(_diagnostics(app))
    target = _runtime_target(app)
    stats.update({
        "active": bool(getattr(app, "_mini3d_live_interaction_active", False)),
        "pending": bool(getattr(app, "_mini3d_live_interaction_pending", None)),
        "epoch": int(getattr(app, "_mini3d_live_interaction_epoch", 0) or 0),
        "runtime_exists": target.exists(),
        "runtime_bytes": target.stat().st_size if target.exists() else 0,
    })
    return stats


def reset_live_mini3d_diagnostics(app: Any) -> None:
    app._mini3d_live_interaction_diagnostics = LiveInteractionDiagnostics()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return float(default)
    if result != result or result in (float("inf"), float("-inf")):
        return float(default)
    return result


def _entry(app: Any, name: str, default: float = 0.0) -> float:
    getter = getattr(app, "get_entry_float", None)
    if callable(getter):
        try:
            return _safe_float(getter(name, default), default)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    entries = getattr(app, "entries", None)
    if isinstance(entries, dict):
        widget = entries.get(name)
        if widget is not None:
            try:
                return _safe_float(widget.get(), default)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return _safe_float(getattr(app, name, default), default)


def _var_value(app: Any, name: str, default: Any = None) -> Any:
    value = getattr(app, name, default)
    if hasattr(value, "get"):
        try:
            return value.get()
        except Exception:
            return default
    return value


def _runtime_target(app: Any) -> Path:
    override = getattr(app, "_mini3d_runtime_dir_override", None)
    if override:
        runtime = Path(override)
    else:
        from caselab_ui.desktop_web_viewer import _runtime_dir

        runtime = Path(_runtime_dir(app))
    io_fs.ensure_directory(runtime, parents=True, exist_ok=True)
    return runtime / _INTERACTION_FILENAME


def _atomic_write(target: Path, content: str) -> None:
    try:
        from caselab_ui.desktop_web_viewer import _atomic_write_runtime_text

        _atomic_write_runtime_text(target, content, attempts=4)
        return
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    io_fs.ensure_directory(target.parent, parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    io_fs.save_text(temp, content, encoding='utf-8', newline='')
    temp.replace(target)


def _case_context(app: Any) -> dict[str, Any]:
    case_w = _entry(app, "case_w", 70.0)
    case_l = _entry(app, "case_l", 90.0)
    case_h = _entry(app, "case_h", 30.0)
    return {
        "case_w": case_w,
        "case_l": case_l,
        "case_h": case_h,
        "bottom": _entry(app, "bottom", 2.0),
        "roof": _entry(app, "shell_upper_top_th", _entry(app, "lid_th", 2.0)),
        "wall_front": _entry(app, "wall_front", 2.0),
        "wall_back": _entry(app, "wall_back", 2.0),
        "wall_left": _entry(app, "wall_left", 2.0),
        "wall_right": _entry(app, "wall_right", 2.0),
        "case_shape": str(_var_value(app, "case_shape", "") or ""),
    }


def _selected_data(app: Any, kind: str) -> dict[str, Any]:
    selected = getattr(app, "preview_selected_element", None)
    if isinstance(selected, dict) and str(selected.get("kind", "")).strip().lower() == kind:
        data = selected.get("data", {})
        if isinstance(data, dict):
            return dict(data)
    hitbox = getattr(app, "preview_press_hitbox", None)
    if isinstance(hitbox, dict) and str(hitbox.get("kind", "")).strip().lower() == kind:
        data = hitbox.get("data", {})
        if isinstance(data, dict):
            return dict(data)
    return {}


def _hole_item(app: Any, data: dict[str, Any]) -> dict[str, Any] | None:
    try:
        index = int(data.get("index", getattr(app, "editing_hole_index", -1)))
    except (TypeError, ValueError):
        return None
    holes = getattr(app, "holes", None)
    if not isinstance(holes, list) or not (0 <= index < len(holes)):
        return None
    hole = dict(holes[index] or {})
    hole.update({"kind": "hole", "index": index})
    return hole


def _text_item(app: Any, data: dict[str, Any]) -> dict[str, Any] | None:
    try:
        index = int(data.get("index", getattr(app, "editing_text_index", -1)))
    except (TypeError, ValueError):
        return None
    items = getattr(app, "text_items", None)
    if not isinstance(items, list) or not (0 <= index < len(items)):
        return None
    item = dict(items[index] or {})
    item.update({"kind": "text", "index": index})
    return item


def _panel_item(app: Any, data: dict[str, Any]) -> dict[str, Any] | None:
    side = str(data.get("side", "front") or "front").strip().lower()
    if side not in {"front", "back"}:
        return None
    return {
        "kind": "panel",
        "side": side,
        "x": _entry(app, f"{side}_panel_x", 0.0),
        "z": _entry(app, f"{side}_panel_z", 0.0),
        "w": max(0.2, _entry(app, f"{side}_panel_w", 20.0)),
        "h": max(0.2, _entry(app, f"{side}_panel_h", 15.0)),
        "th": max(0.2, _entry(app, f"{side}_panel_th", _entry(app, "panel_th", 1.5))),
        "corner_r": max(0.0, _entry(app, f"{side}_panel_r", _entry(app, "panel_corner_r", 2.0))),
    }


def _post_item(app: Any, data: dict[str, Any]) -> dict[str, Any] | None:
    post_id = str(data.get("post_id", "") or "").strip().lower()
    if post_id not in {"fl", "fr", "bl", "br"}:
        return None
    return {
        "kind": "post",
        "post_id": post_id,
        "x": _entry(app, f"post_{post_id}_x", 0.0),
        "y": _entry(app, f"post_{post_id}_y", 0.0),
        "z": _entry(app, "bottom", 2.0),
        "d": max(0.5, _entry(app, "body_post_d", _entry(app, "post_d", 5.0))),
        "h": max(0.2, _entry(app, "body_post_h", _entry(app, "post_h", 8.0))),
    }


def _display_item(app: Any, data: dict[str, Any]) -> dict[str, Any] | None:
    target = str(data.get("target", "lid_display_window") or "lid_display_window").strip().lower()
    if target == "lid_display":
        target = "lid_display_window"
    if target == "lid_display_window":
        x_name, y_name = "lid_display_x", "lid_display_y"
        w = _entry(app, "lid_display_window_w", 38.0)
        h = _entry(app, "lid_display_window_h", 50.0)
    elif target == "lid_display_frame":
        x_name, y_name = "lid_display_frame_x", "lid_display_frame_y"
        w = _entry(app, "lid_display_pocket_w", 45.0)
        h = _entry(app, "lid_display_pocket_h", 60.0)
    elif target == "lid_display_bezel":
        x_name, y_name = "lid_display_bezel_x", "lid_display_bezel_y"
        w = _entry(app, "lid_display_bezel_outer_w", _entry(app, "lid_display_window_w", 38.0) + 8.0)
        h = _entry(app, "lid_display_bezel_outer_h", _entry(app, "lid_display_window_h", 50.0) + 8.0)
    elif target == "lid_display_posts":
        x_name, y_name = "lid_display_posts_x", "lid_display_posts_y"
        w = _entry(app, "lid_display_screw_spacing_x", 40.0) + _entry(app, "lid_display_post_d", 4.5)
        h = _entry(app, "lid_display_screw_spacing_y", 55.0) + _entry(app, "lid_display_post_d", 4.5)
    elif target.startswith("lid_post_") and target[-2:] in {"fl", "fr", "bl", "br"}:
        corner = target[-2:]
        return {
            "kind": "display", "target": target, "subtype": "lid_post",
            "x": _entry(app, f"lid_post_{corner}_x", 0.0),
            "y": _entry(app, f"lid_post_{corner}_y", 0.0),
            "d": max(0.5, _entry(app, "lid_post_d", 5.0)),
            "post_h": max(0.2, _entry(app, "lid_post_h", 5.0)),
        }
    elif target.startswith("lid_hole_") and target[-2:] in {"fl", "fr", "bl", "br"}:
        corner = target[-2:]
        return {
            "kind": "display", "target": target, "subtype": "lid_hole",
            "x": _entry(app, f"lid_hole_{corner}_x", 0.0),
            "y": _entry(app, f"lid_hole_{corner}_y", 0.0),
            "d": max(0.5, _entry(app, "lid_post_hole_d", 3.2)),
        }
    else:
        return None
    fallback_x = _entry(app, "lid_display_x", 0.0)
    fallback_y = _entry(app, "lid_display_y", 0.0)
    return {
        "kind": "display",
        "target": target,
        "x": _entry(app, x_name, fallback_x),
        "y": _entry(app, y_name, fallback_y),
        "w": max(0.2, w),
        "h": max(0.2, h),
        "spacing_x": max(0.0, _entry(app, "lid_display_screw_spacing_x", 40.0)),
        "spacing_y": max(0.0, _entry(app, "lid_display_screw_spacing_y", 55.0)),
        "post_d": max(0.5, _entry(app, "lid_display_post_d", 4.5)),
        "post_h": max(0.2, _entry(app, "lid_display_post_h", 5.0)),
    }


def _pcb_board_item(app: Any) -> dict[str, Any]:
    return {
        "kind": "pcb_board",
        "x": _entry(app, "pcb_board_x", _entry(app, "pcb_x", 0.0)),
        "y": _entry(app, "pcb_board_y", _entry(app, "pcb_y", 0.0)),
        "z": _entry(app, "pcb_board_z", _entry(app, "pcb_z", 8.0)),
        "w": max(0.5, _entry(app, "pcb_board_w", _entry(app, "pcb_w", 65.0))),
        "l": max(0.5, _entry(app, "pcb_board_l", _entry(app, "pcb_l", 80.0))),
        "th": max(0.2, _entry(app, "pcb_board_th", _entry(app, "pcb_th", 1.6))),
    }


def _pcb_clip_item(app: Any, data: dict[str, Any]) -> dict[str, Any] | None:
    try:
        clip_id = int(data.get("clip_id", 1))
    except (TypeError, ValueError):
        return None
    if clip_id not in {1, 2}:
        return None
    return {
        "kind": "pcb_clip",
        "clip_id": clip_id,
        "x": _entry(app, f"pcb_edge_holder_{clip_id}_x", 0.0),
        "y": _entry(app, f"pcb_edge_holder_{clip_id}_y", 0.0),
        "z": _entry(app, f"pcb_edge_holder_{clip_id}_z", _entry(app, "bottom", 2.0)),
        "length": max(0.5, _entry(app, "pcb_edge_holder_len", 20.0)),
        "depth": max(0.5, _entry(app, "pcb_edge_holder_depth", 5.0)),
        "slot_h": max(0.2, _entry(app, "pcb_edge_holder_slot_h", 2.0)),
        "wall": max(0.2, _entry(app, "pcb_edge_holder_wall", 1.4)),
        "side": str(_var_value(app, "pcb_edge_holder_side", "front") or "front"),
    }


def _item_for(app: Any, kind: str, data: dict[str, Any] | None = None) -> dict[str, Any] | None:
    kind = str(kind or "").strip().lower()
    data = dict(data or _selected_data(app, kind))
    if kind == "hole":
        return _hole_item(app, data)
    if kind == "text":
        return _text_item(app, data)
    if kind == "panel":
        return _panel_item(app, data)
    if kind == "post":
        return _post_item(app, data)
    if kind == "display":
        return _display_item(app, data)
    if kind == "pcb_board":
        return _pcb_board_item(app)
    if kind == "pcb_clip":
        return _pcb_clip_item(app, data)
    return None


def _multi_items(app: Any) -> list[dict[str, Any]]:
    getter = getattr(app, "get_preview_multi_selection", None)
    try:
        selected: Iterable[Any] = getter() if callable(getter) else getattr(app, "preview_multi_selection", [])
    except Exception:
        selected = []
    result: list[dict[str, Any]] = []
    for element in selected or []:
        if not isinstance(element, dict):
            continue
        kind = str(element.get("kind", "")).strip().lower()
        data = element.get("data", {})
        if kind == "multi_selection":
            continue
        item = _item_for(app, kind, data if isinstance(data, dict) else {})
        if item is not None:
            result.append(item)
    return result[:32]


def build_live_interaction_payload(app: Any, kind: str) -> dict[str, Any] | None:
    """Zbuduj mały snapshot tylko aktywnego elementu lub grupy."""
    kind = str(kind or "").strip().lower()
    if kind == "multi_selection":
        items = _multi_items(app)
    else:
        item = _item_for(app, kind)
        items = [item] if item is not None else []
    if not items:
        return None
    now = time.time()
    return {
        "active": True,
        "kind": kind,
        "base_revision": int(getattr(app, "_desktop_web_viewer_revision", 0) or 0),
        "updated_at": now,
        "expires_at": now + _DEFAULT_TTL_SECONDS,
        "case": _case_context(app),
        "items": items,
    }


def _write_pending(app: Any, *, expected_epoch: int | None = None) -> bool:
    """Zapisz najnowszy pakiet, odrzucając callback starej interakcji."""
    stats = _diagnostics(app)
    current_epoch = int(getattr(app, "_mini3d_live_interaction_epoch", 0) or 0)
    if expected_epoch is not None and int(expected_epoch) != current_epoch:
        stats.stale_callbacks += 1
        return False

    app._mini3d_live_interaction_after_id = None
    payload = getattr(app, "_mini3d_live_interaction_pending", None)
    app._mini3d_live_interaction_pending = None
    if not isinstance(payload, dict):
        return False

    queued_at = _safe_float(payload.pop("_queued_monotonic", time.monotonic()), time.monotonic())
    latency_ms = max(0.0, (time.monotonic() - queued_at) * 1000.0)
    sequence = int(getattr(app, "_mini3d_live_interaction_sequence", 0) or 0) + 1
    app._mini3d_live_interaction_sequence = sequence
    payload = dict(payload)
    payload["sequence"] = sequence
    now = time.time()
    payload["updated_at"] = now
    if payload.get("active"):
        payload["expires_at"] = now + _DEFAULT_TTL_SECONDS
    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
    try:
        _atomic_write(_runtime_target(app), content)
    except Exception:
        stats.errors += 1
        return False

    app._mini3d_live_interaction_last_write = time.monotonic()
    app._mini3d_live_interaction_active = bool(payload.get("active"))
    stats.writes += 1
    stats.active_writes += int(bool(payload.get("active")))
    stats.clear_writes += int(not bool(payload.get("active")))
    stats.last_sequence = sequence
    stats.last_kind = str(payload.get("kind", "") or "")
    stats.last_reason = str(payload.get("reason", "") or "")
    stats.last_latency_ms = latency_ms
    stats.max_latency_ms = max(stats.max_latency_ms, latency_ms)
    stats.last_write_wall_time = now
    return True


def schedule_live_mini3d_interaction(app: Any, kind: str, *, interval_ms: int = _DEFAULT_INTERVAL_MS) -> bool:
    """Scal szybkie zdarzenia ruchu do maksymalnie jednej paczki na 40 ms."""
    payload = build_live_interaction_payload(app, kind)
    if payload is None:
        return False
    stats = _diagnostics(app)
    stats.scheduled += 1
    payload["reason"] = "drag"
    payload["_queued_monotonic"] = time.monotonic()
    had_pending = (
        getattr(app, "_mini3d_live_interaction_pending", None) is not None
        or getattr(app, "_mini3d_live_interaction_after_id", None) is not None
    )
    if had_pending:
        stats.coalesced += 1
    app._mini3d_live_interaction_pending = payload
    interval_ms = max(24, min(120, int(interval_ms)))
    last = _safe_float(getattr(app, "_mini3d_live_interaction_last_write", 0.0), 0.0)
    elapsed_ms = max(0.0, (time.monotonic() - last) * 1000.0)
    pending_id = getattr(app, "_mini3d_live_interaction_after_id", None)
    epoch = int(getattr(app, "_mini3d_live_interaction_epoch", 0) or 0)
    if pending_id is not None:
        return True
    if elapsed_ms >= interval_ms:
        return _write_pending(app, expected_epoch=epoch)
    delay = max(1, int(interval_ms - elapsed_ms))
    try:
        app._mini3d_live_interaction_after_id = app.after(
            delay, lambda expected=epoch: _write_pending(app, expected_epoch=expected)
        )
        return True
    except Exception:
        return _write_pending(app, expected_epoch=epoch)


def clear_live_mini3d_interaction(app: Any, *, reason: str = "clear", force: bool = False) -> bool:
    """Centralnie zakończ interakcję i unieważnij wszystkie stare callbacki."""
    stats = _diagnostics(app)
    stats.clears += 1
    app._mini3d_live_interaction_epoch = int(getattr(app, "_mini3d_live_interaction_epoch", 0) or 0) + 1
    pending_id = getattr(app, "_mini3d_live_interaction_after_id", None)
    had_pending = pending_id is not None or isinstance(getattr(app, "_mini3d_live_interaction_pending", None), dict)
    was_active = bool(getattr(app, "_mini3d_live_interaction_active", False))
    if pending_id is not None:
        try:
            app.after_cancel(pending_id)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    app._mini3d_live_interaction_after_id = None
    app._mini3d_live_interaction_pending = None
    if not (force or had_pending or was_active):
        stats.last_reason = str(reason or "clear")
        return False

    app._mini3d_live_interaction_pending = {
        "active": False,
        "kind": "",
        "reason": str(reason or "clear"),
        "base_revision": int(getattr(app, "_desktop_web_viewer_revision", 0) or 0),
        "updated_at": time.time(),
        "expires_at": 0,
        "case": {},
        "items": [],
        "_queued_monotonic": time.monotonic(),
    }
    return _write_pending(
        app, expected_epoch=int(getattr(app, "_mini3d_live_interaction_epoch", 0) or 0)
    )


def finish_live_mini3d_interaction(app: Any) -> bool:
    """Usuń roboczy obrys natychmiast po zakończeniu przeciągania."""
    return clear_live_mini3d_interaction(app, reason="release", force=True)


def shutdown_live_mini3d_interaction(app: Any) -> bool:
    """Awaryjnie wyczyść kanał przed zamknięciem głównego okna/WebView2."""
    return clear_live_mini3d_interaction(app, reason="shutdown", force=True)

