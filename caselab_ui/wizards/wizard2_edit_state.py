"""Kreator 2.0 — trwały stan ponownej edycji projektu.

A32 zapisuje pełny stan formularza Kreatora 2.0 oraz ręczne korekty U/V
z podglądu rozmieszczenia. Dzięki temu projekt można ponownie otworzyć w
Kreatorze bez zgadywania parametrów. Moduł jest wolny od Tkintera.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from copy import deepcopy
from typing import Any, Mapping, Iterable

from .wizard2_layout import project_to_local

EDIT_STATE_SCHEMA = 1
WIZARD2_OWNED_FIELD = "_wizard2_owned"

_FEATURE_COORD_KEYS = {
    "usb_c": ("usb_c_wall", "usb_c_x", "usb_c_z"),
    "micro_usb": ("micro_usb_wall", "micro_usb_x", "micro_usb_z"),
    "db9": ("db9_wall", "db9_x", "db9_z"),
    "lightpipe": ("lightpipe_wall", "lightpipe_x", "lightpipe_y"),
    "oled": ("oled_wall", "oled_x", "oled_y"),
    "vent_lid": ("vent_lid_wall", "vent_lid_x", "vent_lid_y"),
    "vent_side": ("vent_side_wall", "vent_side_x", "vent_side_z"),
    "decor_lid": ("decor_lid_wall", "decor_lid_x", "decor_lid_y"),
    "decor_side": ("decor_side_wall", "decor_side_x", "decor_side_z"),
    # A38: komplet motywu ma osobną instancję/kotwicę na każdej powierzchni.
    "theme_lid": ("theme_lid_wall", "theme_lid_x", "theme_lid_y"),
    "theme_front": ("theme_front_wall", "theme_front_x", "theme_front_z"),
    "theme_back": ("theme_back_wall", "theme_back_x", "theme_back_z"),
    "theme_left": ("theme_left_wall", "theme_left_x", "theme_left_z"),
    "theme_right": ("theme_right_wall", "theme_right_x", "theme_right_z"),
}


def _safe(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Mapping):
        return {str(k): _safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v) for v in value]
    return str(value)


def _feature_surface(feature_key: str, vars_values: Mapping[str, Any] | None = None) -> str:
    keys = _FEATURE_COORD_KEYS.get(str(feature_key))
    if not keys or not isinstance(vars_values, Mapping):
        return ""
    return str(vars_values.get(keys[0], "") or "")


def _override_rows(
    overrides: Mapping[tuple[str, int], tuple[Any, ...]] | None,
    vars_values: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Serializuje ręczne override'y A24/A32.

    A24 w runtime używa wartości ``(surface, u, v)``. Pierwsza wersja A32
    omyłkowo oczekiwała tylko ``(u, v)``, więc realne korekty z Canvas były
    pomijane przy zapisie stanu. A34 obsługuje oba formaty: nowe projekty
    zapisują także ``surface``, a stare schema-1 bez tego pola są migrowane
    przez wspólne pole ściany danego typu.
    """
    rows: list[dict[str, Any]] = []
    for key, value in (overrides or {}).items():
        try:
            feature_key, index = key
            values = tuple(value)
            if len(values) >= 3:
                surface, u, v = values[0], values[1], values[2]
            elif len(values) == 2:
                u, v = values
                surface = _feature_surface(str(feature_key), vars_values)
            else:
                continue
            rows.append({
                "feature_key": str(feature_key),
                "index": int(index),
                "surface": str(surface or _feature_surface(str(feature_key), vars_values)),
                "u": float(u),
                "v": float(v),
            })
        except Exception:
            continue
    rows.sort(key=lambda row: (row["feature_key"], row["index"]))
    return rows


def capture_wizard2_edit_state(
    vars_values: Mapping[str, Any],
    *,
    manual_overrides: Mapping[tuple[str, int], tuple[Any, ...]] | None = None,
    preview_surface: str = "front",
    migrated_from_legacy: bool = False,
) -> dict[str, Any]:
    """Buduje JSON-bezpieczny stan potrzebny do ponownego otwarcia Kreatora."""
    return {
        "schema": EDIT_STATE_SCHEMA,
        "origin": "Kreator 2.0",
        "vars": {str(k): _safe(v) for k, v in vars_values.items()},
        "manual_overrides": _override_rows(manual_overrides, vars_values),
        "preview_surface": str(preview_surface or "front"),
        "migrated_from_legacy": bool(migrated_from_legacy),
        # Uzupełniane po udanym self-checku. Pozwala rozpoznać późniejsze
        # „Zaakceptuj obecny stan” bez zamrażania zwykłego AUTO layoutu.
        "bridge_baseline_sha256": "",
    }


def normalize_wizard2_edit_state(state: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(state, Mapping):
        return None
    try:
        schema = int(state.get("schema", 0))
    except Exception:
        schema = 0
    if schema != EDIT_STATE_SCHEMA:
        return None
    vars_values = state.get("vars") if isinstance(state.get("vars"), Mapping) else {}
    clean_vars = {str(k): _safe(v) for k, v in vars_values.items()}
    rows = state.get("manual_overrides") if isinstance(state.get("manual_overrides"), list) else []
    clean_rows: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        try:
            feature_key = str(row.get("feature_key", ""))
            clean_rows.append({
                "feature_key": feature_key,
                "index": int(row.get("index", 0)),
                "surface": str(row.get("surface", "") or _feature_surface(feature_key, clean_vars)),
                "u": float(row.get("u", 0.0)),
                "v": float(row.get("v", 0.0)),
            })
        except Exception:
            continue
    return {
        "schema": EDIT_STATE_SCHEMA,
        "origin": str(state.get("origin", "Kreator 2.0")),
        "vars": clean_vars,
        "manual_overrides": clean_rows,
        "preview_surface": str(state.get("preview_surface", "front") or "front"),
        "migrated_from_legacy": bool(state.get("migrated_from_legacy", False)),
        "bridge_baseline_sha256": str(state.get("bridge_baseline_sha256", "") or ""),
    }


def manual_overrides_from_state(
    state: Mapping[str, Any] | None, *, include_surface: bool = False,
) -> dict[tuple[str, int], tuple[Any, ...]]:
    normalized = normalize_wizard2_edit_state(state)
    if normalized is None:
        return {}
    out: dict[tuple[str, int], tuple[Any, ...]] = {}
    for row in normalized["manual_overrides"]:
        key = (row["feature_key"], row["index"])
        if include_surface:
            out[key] = (str(row.get("surface", "")), row["u"], row["v"])
        else:
            # Domyślny format 2-elementowy pozostaje dla zgodności czystych
            # helperów/testów A32; runtime Kreatora prosi jawnie o surface.
            out[key] = (row["u"], row["v"])
    return out


def _first_member(instance: Mapping[str, Any]) -> Mapping[str, Any] | None:
    restore = instance.get("restore_rows") if isinstance(instance.get("restore_rows"), list) else []
    members = restore or (instance.get("members") if isinstance(instance.get("members"), list) else [])
    rows = [row for row in members if isinstance(row, Mapping)]
    if not rows:
        return None
    rows.sort(key=lambda row: int(row.get("preset_member_index", 0) or 0))
    return rows[0]


def sync_state_from_manifest(state: Mapping[str, Any], manifest: Mapping[str, Any] | None) -> dict[str, Any]:
    """Nakłada na zapisany formularz aktualną bazę manifestu A30/A31.

    Jest to ważne po `Zaakceptuj obecny stan`: ponowne wejście do Kreatora ma
    pokazać zaakceptowane pozycje presetów, a nie wcześniejsze współrzędne.
    """
    normalized = normalize_wizard2_edit_state(state)
    if normalized is None or not isinstance(manifest, Mapping):
        return deepcopy(normalized or dict(state))
    result = deepcopy(normalized)
    vars_values = result["vars"]
    overrides = manual_overrides_from_state(result)
    grouped: dict[str, list[tuple[int, str, float, float, str]]] = {}
    instances = manifest.get("instances") if isinstance(manifest.get("instances"), list) else []

    # A34/RC: gdy baseline został przebudowany przez „Zaakceptuj obecny stan”,
    # stary formularz A32 nie może zachować elementu, którego w nowym baseline
    # już nie ma. Dotyczy to zwłaszcza projektów A31, w których można było
    # zaakceptować usunięcie całej prostej instancji. Najpierw zerujemy stan
    # wszystkich typów śledzonych przez manifest i ich stare override'y, a
    # następnie poniżej odtwarzamy wyłącznie te instancje, które naprawdę mają
    # człony w aktualnej bazie.
    tracked_features = {
        str(inst.get("feature_key", "") or "")
        for inst in instances if isinstance(inst, Mapping)
        and str(inst.get("feature_key", "") or "") in _FEATURE_COORD_KEYS
    }
    if isinstance(manifest.get("display"), Mapping):
        tracked_features.add("oled")
    for feature in tracked_features:
        vars_values[feature] = False
        vars_values[f"{feature}_count"] = "0"
        for ident in [key for key in overrides if key[0] == feature]:
            overrides.pop(ident, None)
    for inst in instances:
        if not isinstance(inst, Mapping):
            continue
        feature = str(inst.get("feature_key", "") or "")
        if feature not in _FEATURE_COORD_KEYS:
            continue
        row = _first_member(inst)
        if row is None:
            continue
        # A36: nowe manifesty przechowują dokładną kotwicę planera. Fallback
        # do pierwszego członu pozostaje tylko dla projektów A30-A35.
        wall = str(inst.get("surface", "") or row.get("wall", "") or "")
        if "u" in inst and "v" in inst:
            try:
                u, v = float(inst.get("u", 0.0)), float(inst.get("v", 0.0))
            except Exception:
                continue
        else:
            try:
                u, v = project_to_local(wall, float(row.get("x", 0.0)), float(row.get("y", 0.0)), float(row.get("z", 0.0)))
            except Exception:
                continue
        try:
            idx = int(inst.get("index", 0))
        except Exception:
            idx = 0
        grouped.setdefault(feature, []).append((idx, wall, u, v, str(inst.get("preset_name", "") or "")))

    for feature, rows in grouped.items():
        rows.sort(key=lambda item: item[0])
        wall_key, u_key, v_key = _FEATURE_COORD_KEYS[feature]
        vars_values[feature] = True
        vars_values[f"{feature}_count"] = str(len(rows))
        first = rows[0]
        vars_values[wall_key] = first[1]
        vars_values[u_key] = f"{first[2]:g}"
        vars_values[v_key] = f"{first[3]:g}"
        if feature == "oled" and first[4]:
            vars_values["display_preset_wizard"] = first[4]
        elif feature == "vent_lid" and first[4]:
            vars_values["vent_lid_preset_wizard"] = first[4]
        elif feature == "vent_side" and first[4]:
            vars_values["vent_side_preset_wizard"] = first[4]
        elif feature == "decor_lid" and first[4]:
            vars_values["decor_lid_preset_wizard"] = first[4]
        elif feature == "decor_side" and first[4]:
            vars_values["decor_side_preset_wizard"] = first[4]
        for idx, wall, u, v, _preset in rows:
            # Jeżeli instancje mają różne powierzchnie, formularz nie potrafi
            # reprezentować tego jednym polem wall. Zachowujemy pierwszy wall,
            # a override U/V dla każdej sztuki. Normalny przypadek Kreatora
            # korzysta z jednej powierzchni dla całego typu.
            overrides[(feature, idx)] = (u, v)

    display = manifest.get("display")
    if isinstance(display, Mapping) and bool(display.get("enabled", False)):
        vars_values["oled"] = True
        vars_values["oled_count"] = "1"
        vars_values["oled_wall"] = "lid"
        preset_name = str(display.get("preset_name", "") or "")
        if preset_name:
            vars_values["display_preset_wizard"] = preset_name
        params = display.get("params") if isinstance(display.get("params"), Mapping) else {}
        try:
            x = float(params.get("lid_display_x", 0.0))
            y = float(params.get("lid_display_y", 0.0))
            vars_values["oled_x"] = f"{x:g}"
            vars_values["oled_y"] = f"{y:g}"
            overrides[("oled", 0)] = (x, y)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    result["manual_overrides"] = _override_rows(overrides, vars_values)
    return result


def legacy_state_from_project(project_params: Mapping[str, Any], manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Best-effort migracja projektu A30/A31 do stanu A32.

    Starsze projekty nie zapisywały pełnego formularza Kreatora. Odtwarzamy
    parametry, które mają jednoznaczny odpowiednik w głównym modelu, a presety
    i ich pozycje bierzemy z manifestu.
    """
    p = project_params if isinstance(project_params, Mapping) else {}
    vars_values: dict[str, Any] = {
        "title": str(p.get("project_title", "Nowa obudowa") or "Nowa obudowa"),
        "project_type": "Elektronika / płytka PCB",
        "construction_mode_wizard": str(p.get("shell_construction_mode", "klasyczna BODY + LID")),
        "material": str(p.get("material", "PETG")),
        "board_w": str(p.get("pcb_board_w", 66)),
        "board_l": str(p.get("pcb_board_l", 80)),
        "board_th": str(p.get("pcb_board_th", 2)),
        "board_h": str(p.get("pcb_components_top_h", 14)),
        "wall": str(p.get("round_wall", p.get("wall_front", 2))),
        "wall_front_wizard": str(p.get("wall_front", 2)),
        "wall_back_wizard": str(p.get("wall_back", 2)),
        "wall_left_wizard": str(p.get("wall_left", 2)),
        "wall_right_wizard": str(p.get("wall_right", 2)),
        "wall_individual": len({str(p.get(k, 2)) for k in ("wall_front", "wall_back", "wall_left", "wall_right")}) > 1,
        "corner_r": str(p.get("corner_r", 5)),
        "panel_clearance_wizard": str(p.get("panel_clearance", 0.35)),
        "front_panel": bool(p.get("front_panel_enabled", False)),
        "back_panel": bool(p.get("back_panel_enabled", False)),
        "front_panel_mount": str(p.get("front_panel_mount", "wpuszczany od przodu")),
        "back_panel_mount": str(p.get("back_panel_mount", "wpuszczany od przodu")),
        "front_panel_x_wizard": str(p.get("front_panel_x", 0)),
        "front_panel_z_wizard": str(p.get("front_panel_z", "środek")),
        "front_panel_w_wizard": str(p.get("front_panel_w", "auto")),
        "front_panel_h_wizard": str(p.get("front_panel_h", "auto")),
        "back_panel_x_wizard": str(p.get("back_panel_x", 0)),
        "back_panel_z_wizard": str(p.get("back_panel_z", "środek")),
        "back_panel_w_wizard": str(p.get("back_panel_w", "auto")),
        "back_panel_h_wizard": str(p.get("back_panel_h", "auto")),
        "panel_press_tab_count_wizard": str(p.get("panel_press_tab_count", 4 if p.get("panel_press_tabs_enabled", True) else 0)),
        "panel_press_tab_w_wizard": str(p.get("panel_press_tab_w", 2.4)),
        "panel_press_tab_h_wizard": str(p.get("panel_press_tab_h", 2.4)),
        "panel_press_tab_depth_wizard": str(p.get("panel_press_tab_depth", 1.2)),
        "panel_press_tab_clearance_wizard": str(p.get("panel_press_tab_clearance", 0.25)),
        "wizard2_auto_layout": False,
        "wizard2_collision_margin": "2.0",
        "wizard2_edge_margin": "3.0",
        "wizard2_snap_enabled": True,
        "wizard2_snap_tolerance": "1.0",
        "wizard2_snap_guides": True,
        "wizard2_dynamic_dimensions": True,
    }
    state = capture_wizard2_edit_state(vars_values, migrated_from_legacy=True)
    state = sync_state_from_manifest(state, manifest)
    state["bridge_baseline_sha256"] = str(manifest.get("baseline_sha256", "") or "")
    return state


def split_owned_rows(rows: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Zwraca (wizard_owned, manual)."""
    owned: list[dict[str, Any]] = []
    manual: list[dict[str, Any]] = []
    for row in rows:
        target = owned if bool(row.get(WIZARD2_OWNED_FIELD, False)) else manual
        target.append(deepcopy(dict(row)))
    return owned, manual
