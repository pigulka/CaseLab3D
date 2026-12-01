"""Inteligentna karta wymiarowa aktualnie zaznaczonego elementu."""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any
from copy import deepcopy

import tkinter as tk
from tkinter import ttk

from .dimension_layout import DimensionLayout, create_text_box
from .dimension_options import dimension_master_enabled, dimension_layer_enabled
from .transform_projection_helpers import normalize_single_projection_mode
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
recess_depth_for_collar = _domain_symbol("caselab_geometry.round_switch_fit", "recess_depth_for_collar")
support_thickness_for_wall = _domain_symbol("caselab_geometry.round_switch_fit", "support_thickness_for_wall")
resolve_round_switch_params = _domain_symbol("caselab_geometry.round_switch_fit", "resolve_round_switch_params")


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _entry(app: Any, key: str, default: float = 0.0) -> float:
    try:
        return float(app.get_entry_float(key, default))
    except Exception:
        try:
            widget = getattr(app, "entries", {}).get(key)
            return float(widget.get()) if widget is not None else float(default)
        except Exception:
            return float(default)


def _fmt(value: float) -> str:
    text = f"{float(value):.2f}".rstrip("0").rstrip(".")
    return f"{text} mm"


def _edge_clearances(cx: float, cy: float, w: float, h: float, box_w: float, box_h: float) -> tuple[float, float, float, float]:
    left = box_w / 2.0 + cx - w / 2.0
    right = box_w / 2.0 - cx - w / 2.0
    bottom = box_h / 2.0 + cy - h / 2.0
    top = box_h / 2.0 - cy - h / 2.0
    return left, right, bottom, top


def _matching_hitbox(app: Any, selected: dict[str, Any]):
    kind = str(selected.get("kind", ""))
    data = selected.get("data", {}) or {}
    best = None
    for hb in list(getattr(app, "preview_hitboxes", []) or []):
        if str(hb.get("kind", "")) != kind:
            continue
        hb_data = hb.get("data", {}) or {}
        keys = {
            "hole": ("index",),
            "text": ("index",),
            "panel": ("side",),
            "post": ("post_id", "corner"),
            "pcb_clip": ("clip_id",),
            "pcb_board": ("target",),
        }.get(kind, tuple(data.keys()))
        matched = True
        compared = False
        for key in keys:
            if key in data:
                compared = True
                if str(hb_data.get(key, "")).lower() != str(data.get(key, "")).lower():
                    matched = False
                    break
        if matched and (compared or best is None):
            best = hb
            if compared:
                break
    return best


def _describe(app: Any, selected: dict[str, Any]) -> tuple[str, list[str], str] | None:
    kind = str(selected.get("kind", "")).lower()
    data = selected.get("data", {}) or {}
    cw = _entry(app, "case_w", 80.0)
    cl = _entry(app, "case_l", 100.0)
    ch = _entry(app, "case_h", 35.0)

    if kind == "pcb_board":
        x = _entry(app, "pcb_board_x")
        y = _entry(app, "pcb_board_y")
        z = _entry(app, "pcb_board_z")
        w = _entry(app, "pcb_board_w")
        h = _entry(app, "pcb_board_l")
        from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
        pcb_wall_clearances = _domain_symbol("caselab_core.pcb_clearance", "pcb_wall_clearances")
        left, right, front, back = pcb_wall_clearances(
            cw, cl, w, h, x, y,
            wall_left=_entry(app, "wall_left"),
            wall_right=_entry(app, "wall_right"),
            wall_front=_entry(app, "wall_front"),
            wall_back=_entry(app, "wall_back"),
        )
        return "PCB", [
            f"W × L: {_fmt(w)} × {_fmt(h)}",
            f"Środek: X={_fmt(x)}  Y={_fmt(y)}  Z={_fmt(z)}",
            f"Luzy L/P: {_fmt(left)} / {_fmt(right)}",
            f"Luzy FRONT/BACK: {_fmt(front)} / {_fmt(back)}",
        ], "pcb"

    if kind == "panel":
        side = str(data.get("side", "front")).lower()
        x = _entry(app, f"{side}_panel_x")
        z = _entry(app, f"{side}_panel_z")
        w = _entry(app, f"{side}_panel_w")
        h = _entry(app, f"{side}_panel_h")
        left, right, bottom, top = _edge_clearances(x, z, w, h, cw, ch)
        return f"PANEL {side.upper()}", [
            f"W × H: {_fmt(w)} × {_fmt(h)}",
            f"Środek: X={_fmt(x)}  Z={_fmt(z)}",
            f"Krawędzie L/P: {_fmt(left)} / {_fmt(right)}",
            f"Krawędzie dół/góra: {_fmt(bottom)} / {_fmt(top)}",
        ], "panels"

    if kind == "hole":
        idx = int(data.get("index", -1))
        holes = list(getattr(app, "holes", []) or [])
        if not 0 <= idx < len(holes):
            return None
        item = holes[idx]
        wall = str(item.get("wall", "front")).lower()
        x, y, z = _f(item.get("x")), _f(item.get("y")), _f(item.get("z"))
        w, h = abs(_f(item.get("w"))), abs(_f(item.get("h")))
        typ = str(item.get("type", item.get("shape", "otwór"))).upper()
        if wall in ("panel_front", "panel_back"):
            side = wall.split("_", 1)[1]
            box_w = _entry(app, f"{side}_panel_w", cw)
            box_h = _entry(app, f"{side}_panel_h", ch)
            panel_x = _entry(app, f"{side}_panel_x")
            panel_z = _entry(app, f"{side}_panel_z")
            left, right, bottom, top = _edge_clearances(x - panel_x, z - panel_z, w, h, box_w, box_h)
            edge_label = "panelu"
        elif wall in ("front", "front_inside", "back", "back_inside"):
            left, right, bottom, top = _edge_clearances(x, z, w, h, cw, ch)
            edge_label = "ściany"
        elif wall in ("left", "left_inside", "right", "right_inside"):
            left, right, bottom, top = _edge_clearances(y, z, w, h, cl, ch)
            edge_label = "ściany"
        else:
            left, right, bottom, top = _edge_clearances(x, y, w, h, cw, cl)
            edge_label = "powierzchni"
        return f"OTWÓR {idx + 1} · {typ}", [
            f"Ściana: {wall}",
            f"W × H: {_fmt(w)} × {_fmt(h)}",
            f"Środek: X={_fmt(x)}  Y={_fmt(y)}  Z={_fmt(z)}",
            f"Do krawędzi {edge_label} L/P: {_fmt(left)} / {_fmt(right)}",
            f"Dół/góra: {_fmt(bottom)} / {_fmt(top)}",
        ], "panels" if wall.startswith("panel_") else ("lid_inside" if wall == "lid_inside" else "body")

    if kind == "text":
        idx = int(data.get("index", -1))
        items = list(getattr(app, "text_items", []) or [])
        if not 0 <= idx < len(items):
            return None
        item = items[idx]
        content = str(item.get("text", ""))
        wall = str(item.get("wall", "lid")).lower()
        x, y, z = _f(item.get("x")), _f(item.get("y")), _f(item.get("z"))
        size = abs(_f(item.get("size"), 4.0))
        approx_w = size * 0.62 * max(1, len(content))
        approx_h = size * 1.1
        return f"TEKST {idx + 1}", [
            f"„{content[:32]}{'…' if len(content) > 32 else ''}”",
            f"Ściana: {wall}",
            f"Pozycja: X={_fmt(x)}  Y={_fmt(y)}  Z={_fmt(z)}",
            f"Font: {_fmt(size)}  obrys ≈ {_fmt(approx_w)} × {_fmt(approx_h)}",
        ], "panels" if wall.startswith("panel_") else ("lid_inside" if wall == "lid_inside" else "body")

    if kind == "post":
        post_id = str(data.get("post_id", data.get("corner", ""))).lower()
        x = _entry(app, f"post_{post_id}_x")
        y = _entry(app, f"post_{post_id}_y")
        d = _entry(app, "body_post_d")
        h = _entry(app, "body_post_h")
        left, right, front, back = _edge_clearances(x, y, d, d, cw, cl)
        return f"SŁUPEK {post_id.upper()}", [
            f"Ø × H: {_fmt(d)} × {_fmt(h)}",
            f"Środek: X={_fmt(x)}  Y={_fmt(y)}",
            f"Do krawędzi L/P: {_fmt(left)} / {_fmt(right)}",
            f"FRONT/BACK: {_fmt(front)} / {_fmt(back)}",
        ], "body"

    return None



def prepare_single_projection_dimension_overlay(app: Any, canvas_w: int, canvas_h: int, projection: Any) -> None:
    """Przygotowuje obszar karty dla pełnego pojedynczego rzutu.

    W AUTO położenie karty nadal wyznacza renderer prowadnic. W pojedynczym
    rzucie karta ma być układana względem całego rysunku, a nie tylko małego
    bboxu zaznaczonego obiektu.
    """
    app.preview_selected_dimension_slot = None
    app.preview_selected_dimension_model_bbox = None
    mode = normalize_single_projection_mode(projection)
    if mode == "auto":
        return

    boxes: list[tuple[float, float, float, float]] = []
    view_boxes: list[tuple[float, float, float, float]] = []
    ignored_kinds = {
        "dimension_overlay", "ruler_label", "position_hud", "edge_label",
        "selection_info", "selected_dimension_overlay",
    }
    for hb in list(getattr(app, "preview_hitboxes", []) or []):
        try:
            kind = str(hb.get("kind", "")).strip().lower()
            bbox = hb.get("bbox")
            if kind in ignored_kinds or not bbox or len(bbox) != 4:
                continue
            x1, y1, x2, y2 = [float(v) for v in bbox]
            box = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
            if box[2] - box[0] < 2 or box[3] - box[1] < 2:
                continue
            if kind == "preview_view":
                view_boxes.append(box)
            else:
                boxes.append(box)
        except Exception:
            continue

    source = view_boxes or boxes
    if not source:
        # Nawet pusty/wyłączony pojedynczy rzut zachowuje kartę edycji.
        # Używamy technicznego obszaru rysunku jako bezpiecznego odniesienia.
        app.preview_selected_dimension_model_bbox = (
            max(220.0, float(canvas_w) * 0.32),
            54.0,
            max(240.0, float(canvas_w) - 18.0),
            max(90.0, float(canvas_h) - 58.0),
        )
        return
    x1 = max(0.0, min(box[0] for box in source))
    y1 = max(48.0, min(box[1] for box in source))
    x2 = min(float(canvas_w), max(box[2] for box in source))
    y2 = min(float(canvas_h) - 52.0, max(box[3] for box in source))
    if x2 <= x1 or y2 <= y1:
        return
    app.preview_selected_dimension_model_bbox = (x1, y1, x2, y2)


def _parse_editor_number(raw: Any, label: str, *, positive: bool = True) -> float:
    text = str(raw).strip().replace(",", ".")
    if not text:
        raise ValueError(f"Pole „{label}” jest puste.")
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(f"Pole „{label}” musi zawierać liczbę.") from exc
    if positive and value <= 0:
        raise ValueError(f"Pole „{label}” musi być większe od zera.")
    return value


def _round_switch_group_context(
    app: Any, hole_index: int, holes_override: list[dict[str, Any]] | None = None
) -> dict[str, Any] | None:
    """Zwraca kontekst grupy okrągłego mikroswitcha dla karty zaznaczenia.

    Parametr zagłębienia jest właściwością całego modułu, nie pojedynczego
    członu. Dzięki temu można kliknąć pierścień, otwór trzpienia albo samo
    zagłębienie i zawsze edytować tę samą wartość.
    """
    holes = list(getattr(app, "holes", []) or [])
    if not 0 <= hole_index < len(holes):
        return None
    selected_item = holes[hole_index]
    gid = str(selected_item.get("group_id") or "")
    if not gid:
        return None
    members = [i for i, item in enumerate(holes) if str(item.get("group_id") or "") == gid]
    if not members:
        return None
    roles = [str(holes[i].get("group_role") or "") for i in members]
    if not any(role.startswith("round_switch_") for role in roles):
        return None

    # W1746B3E: wspólny resolver dla karty zaznaczenia i edytora Switch.
    # Dzięki temu żaden z formularzy nie ma ukrytego priorytetu.
    params = resolve_round_switch_params(holes[i] for i in members)

    recess_index = next(
        (i for i in members if str(holes[i].get("group_role") or "") == "round_switch_body_recess"),
        None,
    )
    if recess_index is not None:
        recess_item = holes[recess_index]
        depth = max(0.0, _f(recess_item.get("feature_depth", recess_item.get("depth", 0.0)), 0.0))
    else:
        depth = max(0.0, _f(params.get("wall_recess_depth", 0.0), 0.0))

    actuator_index = next(
        (i for i in members if str(holes[i].get("group_role") or "") == "round_switch_actuator_hole"),
        None,
    )
    if actuator_index is not None:
        actuator_item = holes[actuator_index]
        actuator_length = max(0.0, _f(
            params.get("actuator_length", actuator_item.get("round_switch_actuator_length", 0.0)),
            0.0,
        ))
    else:
        actuator_length = max(0.0, _f(params.get("actuator_length", 0.0), 0.0))

    return {
        "group_id": gid,
        "members": members,
        "params": params,
        "recess_index": recess_index,
        "actuator_index": actuator_index,
        "wall_recess_depth": depth,
        "actuator_length": actuator_length,
    }


def _project_params_for_switch_fit(app: Any) -> dict[str, Any]:
    """Pobierz bieżące grubości ścian/paneli bez uzależniania karty od UI."""
    try:
        params = app.get_project_params_snapshot()
        if isinstance(params, dict) and params:
            return dict(params)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    params: dict[str, Any] = {}
    for key in ("wall_front", "wall_back", "wall_left", "wall_right", "panel_th", "lid_th", "bottom", "shell_upper_top_th"):
        params[key] = _entry(app, key, 0.0)
    try:
        params["front_panel_mount"] = str(app.front_panel_mount_mode.get())
    except Exception:
        params["front_panel_mount"] = ""
    try:
        params["back_panel_mount"] = str(app.back_panel_mount_mode.get())
    except Exception:
        params["back_panel_mount"] = ""
    return params


def _apply_round_switch_wall_recess(
    app: Any, hole_index: int, depth: float, *, holes: list[dict[str, Any]] | None = None
) -> None:
    """Aktualizuje/zakłada lokalne wybranie korpusu od strony inside.

    Obsługuje także starsze projekty B3A i wcześniejsze, w których grupa
    okrągłego mikroswitcha składała się tylko z pierścienia oraz otworu
    trzpienia.
    """
    depth = float(depth)
    if depth < 0.0:
        raise ValueError("Zagłębienie korpusu nie może być ujemne.")

    owns_draft = holes is None
    if holes is None:
        active_draft = getattr(app, "_r4_hardware_holes_draft", None)
        if active_draft is not None:
            holes = active_draft
            owns_draft = False
        else:
            holes = deepcopy(list(getattr(app, "holes", []) or []))
    context = _round_switch_group_context(app, hole_index, holes)
    if context is None:
        return

    members = list(context["members"])
    params = dict(context.get("params") or {})
    params["kind"] = "round_switch"
    params["wall_recess_depth"] = depth

    # Parametry podstawowe zwykle są zapisane na pierścieniu. Jeżeli trafimy
    # na bardzo stary projekt, odtwarzamy bezpieczne wartości z geometrii.
    socket_index = next(
        (i for i in members if str(holes[i].get("group_role") or "") == "round_switch_socket_ring"),
        None,
    )
    actuator_index = next(
        (i for i in members if str(holes[i].get("group_role") or "") == "round_switch_actuator_hole"),
        None,
    )
    selected_item = holes[hole_index]
    socket_item = holes[socket_index] if socket_index is not None else selected_item
    actuator_item = holes[actuator_index] if actuator_index is not None else selected_item

    body_d = max(0.01, _f(params.get("body_d"), 0.0) + _f(params.get("clearance"), 0.0))
    if body_d <= 0.011:
        # Dla pierścienia radius oznacza promień wewnętrzny kieszeni korpusu.
        body_d = max(0.01, 2.0 * abs(_f(socket_item.get("radius"), 0.0)))
    if body_d <= 0.011:
        body_d = max(0.01, abs(_f(actuator_item.get("w"), 3.35)))

    wall = str(actuator_item.get("wall", socket_item.get("wall", "front"))).strip().lower()
    if wall in {"front", "back", "front_inside", "back_inside", "panel_front", "panel_back"}:
        akey, bkey = "x", "z"
    elif wall in {"left", "right", "left_inside", "right_inside"}:
        akey, bkey = "y", "z"
    else:
        akey, bkey = "x", "y"
    ca = _f(actuator_item.get(akey), _f(socket_item.get(akey), 0.0))
    cb = _f(actuator_item.get(bkey), _f(socket_item.get(bkey), 0.0))

    for i in members:
        item = dict(holes[i])
        item["switch_params"] = dict(params)
        if str(item.get("group_role") or "") == "round_switch_body_recess":
            item.update({
                "type": "circle",
                "feature_mode": "recess",
                "panel_feature_side": "inside",
                "radius": 0.0,
                "w": body_d,
                "h": body_d,
                "depth": depth,
                "feature_depth": depth,
                "enabled": bool(depth > 1e-6),
                "round_switch_fixed_geometry": True,
                "round_switch_actuator_length": 0.0,
            })
            item[akey] = ca
            item[bkey] = cb
        try:
            item = app.clamp_hole_position(item)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        holes[i] = item

    if context.get("recess_index") is None:
        template = dict(socket_item)
        group_name = str(template.get("group_name") or selected_item.get("group_name") or "Mikroswitch okrągły")
        recess = dict(template)
        recess.update({
            "name": f"{group_name} — zagłębienie korpusu w ściance",
            "type": "circle",
            "feature_mode": "recess",
            "depth": depth,
            "feature_depth": depth,
            "panel_feature_side": "inside",
            "radius": 0.0,
            "w": body_d,
            "h": body_d,
            "enabled": bool(depth > 1e-6),
            "group_role": "round_switch_body_recess",
            "switch_params": dict(params),
            "round_switch_fixed_geometry": True,
            "round_switch_actuator_length": 0.0,
        })
        recess[akey] = ca
        recess[bkey] = cb
        try:
            recess = app.clamp_hole_position(recess)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        holes.append(recess)

    if owns_draft:
        app.project_controller.replace_model_collection(
            "holes", holes, app=app, source="preview:selected_dimension:round_switch_recess"
        )


def _apply_round_switch_actuator_length(app: Any, hole_index: int, length: float) -> None:
    """W1746B3D: ustaw rzeczywistą długość małego kołnierza z otworem.

    ``length`` jest mierzona od zewnętrznego lica do początku większej kieszeni
    korpusu od inside. Wybranie korpusu jest obliczane automatycznie jako:

        grubość ściany/panelu - długość małego kołnierza

    Dzięki temu zmiana wartości rzeczywiście zmienia model 3D.
    """
    length = float(length)
    if length <= 0.0:
        raise ValueError("Długość części wciskanej / małego kołnierza musi być większa od 0.")

    active_draft = getattr(app, "_r4_hardware_holes_draft", None)
    owns_draft = active_draft is None
    holes = active_draft if active_draft is not None else deepcopy(list(getattr(app, "holes", []) or []))
    context = _round_switch_group_context(app, hole_index, holes)
    if context is None:
        return

    members = list(context["members"])
    params = dict(context.get("params") or {})
    params["kind"] = "round_switch"
    params["actuator_length"] = length

    actuator_index = context.get("actuator_index")
    reference_index = actuator_index if actuator_index is not None else hole_index
    reference_item = holes[reference_index]
    wall = str(reference_item.get("wall", "front") or "front").strip().lower()
    project_params = _project_params_for_switch_fit(app)
    recess_depth, effective_length = recess_depth_for_collar(project_params, wall, length)
    params["wall_recess_depth"] = recess_depth

    # Synchronizuj parametr na całej sztywnej grupie.
    for i in members:
        item = dict(holes[i])
        item["switch_params"] = dict(params)
        if str(item.get("group_role") or "") == "round_switch_actuator_hole":
            item["round_switch_actuator_length"] = length
            actuator_d = max(0.01, _f(params.get("actuator_d", item.get("w", 3.35)), 3.35))
            item["w"] = actuator_d
            item["h"] = actuator_d
            item["radius"] = actuator_d / 2.0
        holes[i] = item

    # Starsza funkcja odpowiada za aktualizację lub utworzenie członu wybrania.
    _apply_round_switch_wall_recess(app, hole_index, recess_depth, holes=holes)

    # Zapisz również wartość efektywną pomocniczo do diagnostyki projektu.
    context2 = _round_switch_group_context(app, hole_index, holes)
    if context2 is not None:
        for i in context2["members"]:
            item = dict(holes[i])
            item["round_switch_collar_effective_length"] = effective_length
            holes[i] = item

    if owns_draft:
        app.project_controller.replace_model_collection(
            "holes", holes, app=app, source="preview:selected_dimension:round_switch_actuator"
        )


def _editor_specs(app: Any, selected: dict[str, Any]) -> list[dict[str, Any]]:
    """Zwraca edytowalne położenie i wymiary zaznaczonego elementu."""
    kind = str(selected.get("kind", "")).lower()
    data = selected.get("data", {}) or {}

    if kind == "hole":
        idx = int(data.get("index", -1))
        holes = list(getattr(app, "holes", []) or [])
        if not 0 <= idx < len(holes):
            return []
        item = holes[idx]
        wall = str(item.get("wall", "front")).strip().lower()
        hole_type = str(item.get("type", item.get("shape", "rect"))).lower()
        specs: list[dict[str, Any]] = []

        # Położenie zależne od płaszczyzny ściany. Pokazujemy tylko dwie osie,
        # które użytkownik faktycznie widzi i przesuwa w danym rzucie.
        if wall in {"front", "front_inside", "back", "back_inside", "panel_front", "panel_back"}:
            specs.extend([
                {"id": "x", "label": "Pozycja X", "value": _f(item.get("x")), "positive": False},
                {"id": "z", "label": "Pozycja Z", "value": _f(item.get("z")), "positive": False},
            ])
        elif wall in {"left", "left_inside", "right", "right_inside"}:
            specs.extend([
                {"id": "y", "label": "Pozycja Y", "value": _f(item.get("y")), "positive": False},
                {"id": "z", "label": "Pozycja Z", "value": _f(item.get("z")), "positive": False},
            ])
        else:
            specs.extend([
                {"id": "x", "label": "Pozycja X", "value": _f(item.get("x")), "positive": False},
                {"id": "y", "label": "Pozycja Y", "value": _f(item.get("y")), "positive": False},
            ])

        if hole_type in {"circle", "round", "okrąg", "okrag"}:
            specs.append({"id": "diameter", "label": "Średnica", "value": abs(_f(item.get("w"))), "positive": True})
        else:
            specs.extend([
                {"id": "w", "label": "Szerokość", "value": abs(_f(item.get("w"))), "positive": True},
                {"id": "h", "label": "Wysokość", "value": abs(_f(item.get("h"))), "positive": True},
            ])
        specs.append({
            "id": "feature_depth",
            "label": "Głębokość",
            "value": abs(_f(item.get("feature_depth", item.get("depth", 1.0)), 1.0)),
            "positive": True,
        })
        # W1746B3D: użytkownik reguluje bezpośrednio długość/grubość
        # mniejszego kołnierza z otworem części wciskanej. Głębokość większej
        # kieszeni od inside jest wyliczana automatycznie z grubości ściany.
        switch_context = _round_switch_group_context(app, idx)
        if switch_context is not None:
            params = dict(switch_context.get("params") or {})
            actuator_d = max(0.0, _f(params.get("actuator_d", item.get("w", 0.0)), 0.0))
            d_txt = f"{actuator_d:.2f}".rstrip("0").rstrip(".").replace(".", ",")
            specs.append({
                "id": "round_switch_actuator_length",
                "label": f"Długość części wciskanej / kołnierza Ø{d_txt} [outside→inside]",
                "value": float(switch_context.get("actuator_length", 0.0)),
                "positive": True,
            })
        specs.append({"id": "rotate", "label": "Obrót [°]", "value": _f(item.get("rotate", 0.0)), "positive": False})
        return specs

    if kind == "panel":
        side = str(data.get("side", "front")).lower()
        return [
            {"id": f"{side}_panel_w", "label": "Szerokość", "value": _entry(app, f"{side}_panel_w"), "positive": True},
            {"id": f"{side}_panel_h", "label": "Wysokość", "value": _entry(app, f"{side}_panel_h"), "positive": True},
            {"id": "panel_th", "label": "Grubość", "value": _entry(app, "panel_th", 1.2), "positive": True},
        ]

    if kind == "pcb_board":
        return [
            {"id": "pcb_board_w", "label": "Szerokość", "value": _entry(app, "pcb_board_w"), "positive": True},
            {"id": "pcb_board_l", "label": "Długość", "value": _entry(app, "pcb_board_l"), "positive": True},
            {"id": "pcb_board_th", "label": "Grubość", "value": _entry(app, "pcb_board_th", 1.6), "positive": True},
        ]

    if kind == "text":
        idx = int(data.get("index", -1))
        items = list(getattr(app, "text_items", []) or [])
        if not 0 <= idx < len(items):
            return []
        item = items[idx]
        return [
            {"id": "size", "label": "Wysokość", "value": abs(_f(item.get("size"), 4.0)), "positive": True},
            {"id": "depth", "label": "Głębokość", "value": abs(_f(item.get("depth"), 0.6)), "positive": True},
            {"id": "rotate", "label": "Obrót [°]", "value": _f(item.get("rotate", 0.0)), "positive": False},
        ]

    if kind == "post":
        return [
            {"id": "body_post_d", "label": "Średnica", "value": _entry(app, "body_post_d", 7.0), "positive": True},
            {"id": "body_post_h", "label": "Wysokość", "value": _entry(app, "body_post_h", 10.0), "positive": True},
            {"id": "body_post_hole_d", "label": "Otwór", "value": _entry(app, "body_post_hole_d", 2.8), "positive": True},
        ]

    return []


def _display_lines(lines: list[str]) -> list[str]:
    """Usuwa z opisu wartości, które są już widoczne w polach edycji."""
    prefixes = ("W ×", "Ø ×", "Font:")
    return [line for line in lines if not line.startswith(prefixes)]


def _apply_editor_values(app: Any, selected: dict[str, Any], specs: list[dict[str, Any]], variables: dict[str, tk.StringVar], status_var: tk.StringVar) -> None:
    try:
        if hasattr(app, "_project_edit_is_locked") and app._project_edit_is_locked():
            raise ValueError("Projekt jest zablokowany przed edycją.")

        parsed: dict[str, float] = {}
        for spec in specs:
            value = _parse_editor_number(
                variables[spec["id"]].get(),
                spec["label"],
                positive=bool(spec.get("positive", True)),
            )
            if spec.get("minimum") is not None and value < float(spec["minimum"]):
                raise ValueError(f"Pole „{spec['label']}” nie może być mniejsze niż {spec['minimum']}.")
            parsed[spec["id"]] = value

        snapshot = app.make_project_snapshot() if hasattr(app, "make_project_snapshot") else None
        kind = str(selected.get("kind", "")).lower()
        data = selected.get("data", {}) or {}

        if kind == "hole":
            idx = int(data.get("index", -1))
            if not 0 <= idx < len(app.holes):
                raise ValueError("Nie można odnaleźć zaznaczonego otworu.")
            old_item = dict(app.holes[idx])
            item = dict(old_item)
            for axis in ("x", "y", "z"):
                if axis in parsed:
                    item[axis] = parsed[axis]
            if "diameter" in parsed:
                item["w"] = parsed["diameter"]
                item["h"] = parsed["diameter"]
            if "w" in parsed:
                item["w"] = parsed["w"]
            if "h" in parsed:
                item["h"] = parsed["h"]
            item["feature_depth"] = parsed.get("feature_depth", item.get("feature_depth", 1.0))
            item["depth"] = item["feature_depth"]
            item["rotate"] = parsed.get("rotate", item.get("rotate", 0.0))
            if hasattr(app, "clamp_hole_position"):
                item = app.clamp_hole_position(item)
            try:
                if old_item.get("group_id") and hasattr(app, "update_group_after_hole_field_edit"):
                    # R4.3 helper publikuje całą zmianę grupy przez ProjectController raz.
                    app.update_group_after_hole_field_edit(idx, old_item, item)
                else:
                    app.project_controller.update_model_item(
                        "holes", idx, item, source="preview:selected_dimension:hole"
                    )
            except Exception:
                # Zachowaj historyczną semantykę: awaria synchronizacji grupy nie
                # może zgubić samej edycji aktywnego otworu.
                app.project_controller.update_model_item(
                    "holes", idx, item, source="preview:selected_dimension:hole:fallback"
                )
            if "round_switch_actuator_length" in parsed:
                _apply_round_switch_actuator_length(app, idx, parsed["round_switch_actuator_length"])
            try:
                app.refresh_holes_tree()
                app.select_hole_index(idx)
                app.set_hole_fields(item)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            label = "wymiary otworu"

        elif kind == "text":
            idx = int(data.get("index", -1))
            if not 0 <= idx < len(app.text_items):
                raise ValueError("Nie można odnaleźć zaznaczonego tekstu.")
            item = dict(app.text_items[idx])
            item["size"] = parsed["size"]
            item["depth"] = parsed["depth"]
            item["rotate"] = parsed["rotate"]
            app.project_controller.update_model_item(
                "texts", idx, item, source="preview:selected_dimension:text"
            )
            try:
                app.refresh_texts_tree()
                app.select_text_index(idx)
                app.set_text_fields(item)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            label = "wymiary tekstu"

        else:
            for key, value in parsed.items():
                app.set_entry_value(key, value)
            label = {
                "panel": "wymiary panelu",
                "pcb_board": "wymiary PCB",
                "post": "wymiary słupka",
            }.get(kind, "wymiary elementu")

        if snapshot is not None and hasattr(app, "push_undo_snapshot"):
            app.push_undo_snapshot(snapshot, label)
        try:
            app.invalidate_preview_cache()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            app.request_preview_refresh(reason="selected_dimension_editor", immediate=True)
        except Exception:
            app.draw_preview()
        status_var.set("Zastosowano zmiany.")
    except Exception as exc:
        status_var.set(str(exc))


def _destroy_existing_editor(app: Any) -> None:
    frame = getattr(app, "preview_selected_dimension_editor_frame", None)
    if frame is not None:
        try:
            frame.destroy()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    app.preview_selected_dimension_editor_frame = None


def selected_dimension_editor_visible(app: Any) -> bool:
    """Zwraca stan opcjonalnej karty parametrów zaznaczonego elementu."""
    variable = getattr(app, "preview_selected_dimension_editor_visible_var", None)
    try:
        return bool(variable.get()) if variable is not None else False
    except Exception:
        return False


def draw_selected_dimension_overlay(app: Any, params: dict[str, Any], canvas_w: int, canvas_h: int) -> None:
    """Rysuje opcjonalną, edytowalną kartę parametrów zaznaczonego elementu."""
    _destroy_existing_editor(app)
    canvas = getattr(app, "preview_canvas", None)

    # FIX278W1742E: przy wyłączonej karcie nie wymagaj jeszcze gotowego Canvasu.
    # Pozwala to bezpiecznie uruchamiać koordynator nakładek podczas bootstrapu
    # oraz w izolowanych testach. Istniejącą warstwę czyścimy, gdy Canvas jest dostępny.
    if not selected_dimension_editor_visible(app):
        if canvas is not None:
            canvas.delete("selected_dimension_overlay")
        return
    if canvas is None:
        return
    canvas.delete("selected_dimension_overlay")
    if not dimension_master_enabled(app):
        return
    selected = getattr(app, "preview_selected_element", None)
    if not isinstance(selected, dict):
        return
    described = _describe(app, selected)
    if not described:
        return
    title, lines, layer = described
    kind = str(selected.get("kind", ""))
    if not dimension_layer_enabled(app, layer, relevant_kinds=(kind,)):
        return

    projection = normalize_single_projection_mode(
        getattr(getattr(app, "main_preview_projection", None), "get", lambda: "auto")()
    )
    whole_view_box = getattr(app, "preview_selected_dimension_model_bbox", None)
    hb = _matching_hitbox(app, selected)
    if hb and hb.get("bbox"):
        x1, y1, x2, y2 = [float(v) for v in hb["bbox"]]
        selected_box = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    elif projection != "auto" and whole_view_box:
        # W pełnym rzucie karta jest również panelem edycyjnym. Może pozostać
        # dostępna, gdy zaznaczony element nie ma hitboxu w danym przekroju.
        selected_box = tuple(float(v) for v in whole_view_box)
    else:
        return
    model_box = selected_box
    anchor_box = selected_box
    if projection != "auto" and whole_view_box:
        try:
            model_box = tuple(float(v) for v in whole_view_box)
        except Exception:
            model_box = selected_box
        anchor_box = selected_box

    specs = _editor_specs(app, selected)

    # FIX278W1713O: karta TEKST jest domyślnie zwinięta. Pełny formularz
    # pozostaje dostępny po kliknięciu przycisku +, ale nie zasłania już
    # środkowego rzutu ani elementów projektu. Stan jest wspólny dla kolejnych
    # zaznaczeń tekstu w bieżącej sesji.
    text_overlay_collapsible = kind == "text"
    if not hasattr(app, "preview_text_overlay_expanded"):
        app.preview_text_overlay_expanded = False
    text_overlay_expanded = bool(getattr(app, "preview_text_overlay_expanded", False))

    compact_single_projection = projection != "auto" and kind == "text"
    info_lines = _display_lines(lines)
    if compact_single_projection and len(info_lines) > 2:
        # FIX278W1713H: karta tekstu w pełnym rzucie ma być mniejsza i nie może
        # zasłaniać połowy edytowanego widoku. Zostawiamy tylko najważniejsze
        # informacje, a reszta pozostaje w zakładce Napisy.
        info_lines = info_lines[:2]
    width = max(220.0 if compact_single_projection else 250.0, min(310.0 if compact_single_projection else 330.0, 72.0 + max([len(title)] + [len(line) for line in info_lines]) * 5.4))
    height = 35.0 + len(info_lines) * 16.0 + len(specs) * 27.0 + (38.0 if specs else 6.0)
    if text_overlay_collapsible and not text_overlay_expanded:
        width = 126.0
        height = 28.0

    manual_pos = getattr(app, "preview_selected_dimension_manual_pos", None)
    slot = getattr(app, "preview_selected_dimension_slot", None)
    if isinstance(manual_pos, (tuple, list)) and len(manual_pos) == 2:
        cx1 = max(6.0, min(float(canvas_w) - width - 6.0, _f(manual_pos[0], 8.0)))
        cy1 = max(6.0, min(float(canvas_h) - height - 6.0, _f(manual_pos[1], 8.0)))
    elif isinstance(slot, dict) and slot.get("x") is not None and slot.get("y") is not None:
        max_width = max(220.0, _f(slot.get("max_width"), width))
        width = min(width, max_width)
        cx1 = max(6.0, _f(slot.get("x"), 8.0))
        cy1 = max(6.0, _f(slot.get("y"), 8.0))
        if cx1 + width > float(canvas_w) - 6.0:
            cx1 = max(6.0, float(canvas_w) - width - 6.0)
        if cy1 + height > float(canvas_h) - 6.0:
            cy1 = max(6.0, float(canvas_h) - height - 6.0)
    else:
        layout = DimensionLayout(float(canvas_w), float(canvas_h), margin=10.0, gap=6.0)
        layout.reserve(model_box, padding=5.0)
        if projection != "auto":
            # Stałe pasy tytułu i legendy pełnego rzutu pozostają wolne.
            layout.reserve((0.0, 0.0, float(canvas_w), 48.0), padding=0.0)
            layout.reserve((0.0, max(0.0, float(canvas_h) - 52.0), float(canvas_w), float(canvas_h)), padding=0.0)
            width = min(width, 280.0)
        legend_bbox = getattr(app, "preview_floating_legend_bbox", None)
        if legend_bbox:
            layout.reserve(tuple(float(v) for v in legend_bbox), padding=4.0)
        for fixed_bbox in (getattr(app, "preview_fixed_dimension_panel_bboxes", {}) or {}).values():
            if fixed_bbox:
                layout.reserve(tuple(float(v) for v in fixed_bbox), padding=4.0)
        cx1, cy1, _, _ = layout.place_near(anchor_box, (width, height), preferred=("right", "left", "bottom", "top"), offset=14.0)

    if text_overlay_collapsible:
        # Stałe, przewidywalne miejsce poza główną geometrią. Zwinięty nagłówek
        # zajmuje minimalną powierzchnię; rozwinięty panel także pozostaje przy
        # lewej krawędzi zamiast podążać za napisem po środku rzutu.
        cx1 = 10.0
        cy1 = 54.0
        if cy1 + height > float(canvas_h) - 8.0:
            cy1 = max(8.0, float(canvas_h) - height - 8.0)

    frame = tk.Frame(canvas, bg="#f8fbff", bd=1, relief="solid", highlightthickness=0)
    app.preview_selected_dimension_editor_frame = frame
    window_id = canvas.create_window(
        cx1, cy1, anchor="nw", window=frame, width=width, height=height,
        tags=("selected_dimension_overlay",),
    )
    app.preview_selected_dimension_window_id = window_id

    header = tk.Frame(frame, bg="#dbeafe", height=26)
    header.pack(fill="x")
    header.pack_propagate(False)
    title_label = tk.Label(
        header, text=title, anchor="w", bg="#dbeafe", fg="#1e3a8a",
        font=("Segoe UI", 8, "bold"), padx=7, cursor="fleur",
    )
    title_label.pack(side="left", fill="both", expand=True)
    header.configure(cursor="fleur")

    drag_state: dict[str, float] = {}

    def _drag_start(event):
        try:
            x, y = canvas.coords(window_id)[:2]
        except Exception:
            x, y = cx1, cy1
        drag_state["mouse_x"] = float(event.x_root)
        drag_state["mouse_y"] = float(event.y_root)
        drag_state["start_x"] = float(x)
        drag_state["start_y"] = float(y)
        return "break"

    def _drag_motion(event):
        if "mouse_x" not in drag_state:
            return "break"
        nx = drag_state["start_x"] + float(event.x_root) - drag_state["mouse_x"]
        ny = drag_state["start_y"] + float(event.y_root) - drag_state["mouse_y"]
        nx = max(6.0, min(float(canvas_w) - width - 6.0, nx))
        ny = max(6.0, min(float(canvas_h) - height - 6.0, ny))
        canvas.coords(window_id, nx, ny)
        app.preview_selected_dimension_manual_pos = (nx, ny)
        return "break"

    def _drag_end(event):
        drag_state.clear()
        return "break"

    for widget in (header, title_label):
        widget.bind("<ButtonPress-1>", _drag_start, add="+")
        widget.bind("<B1-Motion>", _drag_motion, add="+")
        widget.bind("<ButtonRelease-1>", _drag_end, add="+")

    if text_overlay_collapsible:
        def _toggle_text_overlay():
            app.preview_text_overlay_expanded = not bool(getattr(app, "preview_text_overlay_expanded", False))
            try:
                app.draw_preview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        tk.Button(
            header, text="−" if text_overlay_expanded else "+", command=_toggle_text_overlay,
            width=2, bd=0, relief="flat", bg="#dbeafe", activebackground="#bfdbfe",
            fg="#1e3a8a", font=("Segoe UI", 9, "bold"), padx=0, pady=0,
        ).pack(side="right", padx=(0, 2), pady=2)

    if text_overlay_collapsible and not text_overlay_expanded:
        canvas.tag_raise("selected_dimension_overlay")
        return

    if info_lines:
        info = tk.Label(frame, text="\n".join(info_lines), anchor="nw", justify="left", bg="#f8fbff", fg="#374151", font=("Segoe UI", 7), padx=7, pady=4)
        info.pack(fill="x")

    variables: dict[str, tk.StringVar] = {}
    fields = tk.Frame(frame, bg="#f8fbff")
    fields.pack(fill="x", padx=7, pady=(1, 2))
    for row, spec in enumerate(specs):
        tk.Label(fields, text=f"{spec['label']}:", anchor="w", bg="#f8fbff", fg="#1f2937", font=("Segoe UI", 7)).grid(row=row, column=0, sticky="w", padx=(0, 6), pady=2)
        value = f"{float(spec['value']):.3f}".rstrip("0").rstrip(".")
        var = tk.StringVar(value=value)
        variables[spec["id"]] = var
        entry = ttk.Entry(fields, textvariable=var, width=10, justify="right")
        entry.grid(row=row, column=1, sticky="ew", pady=2)
        tk.Label(fields, text="mm" if "Obrót" not in spec["label"] else "", bg="#f8fbff", fg="#6b7280", font=("Segoe UI", 7)).grid(row=row, column=2, sticky="w", padx=(4, 0))
    fields.grid_columnconfigure(1, weight=1)

    if specs:
        status_var = tk.StringVar(value="")
        buttons = tk.Frame(frame, bg="#f8fbff")
        buttons.pack(fill="x", padx=7, pady=(2, 2))
        apply_cmd = lambda: _apply_editor_values(app, selected, specs, variables, status_var)
        ttk.Button(buttons, text="Zastosuj", command=apply_cmd).pack(side="left")
        ttk.Button(
            buttons, text="Ustawienia",
            command=lambda: app.jump_to_selected_element_settings(
                str(selected.get("kind", "")), selected.get("data", {}) or {}
            ),
        ).pack(side="left", padx=(5, 0))
        tk.Label(frame, textvariable=status_var, anchor="w", bg="#f8fbff", fg="#b91c1c", font=("Segoe UI", 7), padx=7).pack(fill="x")
        for child in fields.winfo_children():
            if isinstance(child, ttk.Entry):
                child.bind("<Return>", lambda event, cmd=apply_cmd: (cmd(), "break")[1])

    canvas.tag_raise("selected_dimension_overlay")
