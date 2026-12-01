from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from typing import Any, Mapping

from .edge_armor import body_corner_segments, lid_keepouts, make_config as make_edge_armor_config, style_defaults as edge_defaults
from .panel_seams import body_keepouts, make_config as make_panel_seam_config, style_defaults as seam_defaults
from .riveted_theme_kit import theme_profile
from .wallpaper_fill import SurfaceObstacle, filter_elements_against_obstacles, generate_wallpaper_elements

SYSTEM_PRESET_PREFIX = "@advanced:"
SYSTEM_PRESETS = {
    "@advanced:wallpaper": "Parametric wall wallpaper / texture",
    "@advanced:edge_armor": "A42 RIVETED EDGE ARMOR",
    "@advanced:panel_seam": "A43 CONTINUOUS PANEL SEAMS",
    "@advanced:riveted_crate": "A41/A42/A43/A46 RIVETED CRATE theme",
    "@advanced:cantilever_b3": "SMART cantilever B3 profile",
}


def is_system_preset(name: str) -> bool:
    return str(name or "").strip().lower() in SYSTEM_PRESETS


def system_preset_catalog() -> list[dict[str, Any]]:
    return [
        {"name": name, "compound": True, "category": "Advanced Geometry", "description": description, "system": True}
        for name, description in SYSTEM_PRESETS.items()
    ]


def _num(value: Any, default: float = 0.0, minimum: float | None = None) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        result = float(default)
    return max(result, minimum) if minimum is not None else result


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return bool(default)
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "off", "no", "nie"}
    return bool(value)


def _stable_id(prefix: str, project: Mapping[str, Any], payload: Mapping[str, Any], index: int = 0) -> str:
    raw = json.dumps({"project": project.get("name", ""), "payload": payload, "index": index}, sort_keys=True, ensure_ascii=False, default=str)
    return f"{prefix}_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def _surface_size(project: Mapping[str, Any], wall: str) -> tuple[float, float]:
    w = _num(project.get("case_w"), 70.0, 0.0)
    l = _num(project.get("case_l"), 90.0, 0.0)
    h = _num(project.get("case_h"), 30.0, 0.0)
    wall = str(wall or "lid").lower()
    if wall in {"lid", "bottom"}: return w, l
    if wall in {"front", "back"}: return w, h
    if wall in {"left", "right"}: return l, h
    raise ValueError(f"Nieobsługiwana ściana tapety: {wall}")


def _wall_aliases(wall: str) -> set[str]:
    wall = str(wall or "").lower()
    return {
        "front": {"front", "front_inside", "panel_front"},
        "back": {"back", "back_inside", "panel_back"},
        "left": {"left", "left_inside"},
        "right": {"right", "right_inside"},
        "lid": {"lid", "lid_inside"},
        "bottom": {"bottom", "bottom_inside"},
    }.get(wall, {wall})


def _wallpaper_obstacles(project: Mapping[str, Any], wall: str) -> list[SurfaceObstacle]:
    aliases = _wall_aliases(wall)
    case_h = _num(project.get("case_h"), 30.0)
    out: list[SurfaceObstacle] = []
    for row in project.get("holes") or []:
        if not isinstance(row, Mapping) or not _bool(row.get("enabled"), True): continue
        if str(row.get("wall", "")).lower() not in aliases: continue
        if row.get("wallpaper_generated") or row.get("edge_armor_config") or row.get("panel_seam_config"): continue
        if wall in {"front", "back"}:
            a = _num(row.get("x")); b = _num(row.get("z")) - case_h / 2.0
        elif wall in {"left", "right"}:
            a = _num(row.get("y")); b = _num(row.get("z")) - case_h / 2.0
        else:
            a = _num(row.get("x")); b = _num(row.get("y"))
        rw = max(_num(row.get("w", row.get("diameter", 1.0)), 1.0), 0.1)
        rh = max(_num(row.get("h", row.get("diameter", rw)), rw), 0.1)
        shape = "circle" if str(row.get("type", "")).lower() in {"circle", "round"} else "rect"
        out.append(SurfaceObstacle(a=a, b=b, w=rw, h=rh, rotate=_num(row.get("rotate", row.get("rotation", 0.0))), shape=shape, kind="hole"))
    return out


def _element_to_hole(project: Mapping[str, Any], element, *, wall: str, mode: str, depth: float, pattern: str, instance_id: str, index: int, rivet_profile: str, rivet_head_height: float) -> dict[str, Any]:
    case_h = _num(project.get("case_h"), 30.0)
    x = y = z = 0.0
    if wall in {"front", "back"}: x, z = element.a, case_h / 2.0 + element.b
    elif wall in {"left", "right"}: y, z = element.a, case_h / 2.0 + element.b
    else: x, y = element.a, element.b
    effective_mode = str(mode or "recess").lower()
    if effective_mode == "mixed": effective_mode = str(getattr(element, "feature_mode", "") or "recess").lower()
    if effective_mode not in {"cut", "recess", "raised"}: effective_mode = "recess"
    effective_depth = _num(getattr(element, "depth", 0.0), 0.0)
    if effective_depth <= 0: effective_depth = float(depth)
    is_riveted = str(pattern).upper().startswith("RIVETED METAL")
    role = str(getattr(element, "role", "texture") or "texture")
    is_rivet = is_riveted and effective_mode == "raised" and str(element.shape).lower() == "circle" and "rivet" in role.lower()
    row = {
        "name": f"Tapeta {pattern} #{index}", "wall": wall, "type": str(element.shape),
        "feature_mode": effective_mode, "depth": effective_depth, "feature_depth": effective_depth,
        "radius": float(element.radius), "rotate": float(element.rotate),
        "x": round(float(x), 6), "y": round(float(y), 6), "z": round(float(z), 6),
        "w": round(float(element.w), 6), "h": round(float(element.h), 6), "enabled": True,
        "group_id": instance_id, "group_name": f"Tapeta {pattern}", "group_role": role,
        "wallpaper_generated": True, "wallpaper_pattern": str(pattern), "wallpaper_instance_id": instance_id,
        "wallpaper_member_index": int(index), "wallpaper_compact_preview": True,
        "wallpaper_riveted_metal": is_riveted,
    }
    if is_rivet:
        profile = str(rivet_profile or "DOME").upper()
        if profile not in {"DOME", "FLAT", "COUNTERSUNK"}: profile = "DOME"
        row.update({"wallpaper_rivet_head": True, "rivet_profile": profile, "rivet_head_height": round(min(max(rivet_head_height, 0.0), effective_depth), 6)})
    return row


def _apply_wallpaper(project: dict[str, Any], options: Mapping[str, Any]) -> None:
    wall = str(options.get("wall") or "lid").lower()
    pattern = str(options.get("pattern") or "HEX MESH")
    mode = str(options.get("mode") or ("mixed" if pattern.upper().startswith("RIVETED METAL") else "recess")).lower()
    depth = _num(options.get("depth"), 0.45, 0.05)
    margin = _num(options.get("margin"), 3.0, 0.0)
    clearance = _num(options.get("clearance"), 1.5, 0.0)
    sw, sh = _surface_size(project, wall)
    elements = generate_wallpaper_elements(
        pattern, sw, sh, margin=margin, density=str(options.get("density") or "Średnia"),
        angle=_num(options.get("angle"), 35.0), rivet_diameter=_num(options.get("rivet_diameter"), 2.6, 0.5),
        rivet_pitch=_num(options.get("rivet_pitch"), 14.0, 3.0), rivet_height=_num(options.get("rivet_height"), 0.8, 0.1),
        seam_width=_num(options.get("seam_width"), 1.0, 0.2), seam_depth=_num(options.get("seam_depth"), 0.55, 0.05),
        rivet_rows=int(_num(options.get("rivet_rows"), 1, 1)), corner_plate_size=_num(options.get("corner_plate_size"), 10.0, 5.0),
        smart_rivet_spacing=_bool(options.get("smart_rivet_spacing"), True), rivet_corner_guard=_num(options.get("rivet_corner_guard"), 7.0, 0.0),
    )
    elements, _ = filter_elements_against_obstacles(elements, _wallpaper_obstacles(project, wall), clearance=clearance)
    holes = [deepcopy(h) for h in (project.get("holes") or []) if not (isinstance(h, Mapping) and h.get("wallpaper_generated") and str(h.get("wall", "")).lower() == wall)]
    instance = _stable_id("wp", project, dict(options), len(holes))
    profile = str(options.get("rivet_profile") or "DOME")
    head = _num(options.get("rivet_head_height"), 0.62, 0.0)
    holes.extend(_element_to_hole(project, e, wall=wall, mode=mode, depth=depth, pattern=pattern, instance_id=instance, index=i, rivet_profile=profile, rivet_head_height=head) for i,e in enumerate(elements))
    project["holes"] = holes


def _apply_edge_armor(project: dict[str, Any], options: Mapping[str, Any]) -> None:
    style = str(options.get("style") or "INDUSTRIAL").upper(); defaults = edge_defaults(style)
    scopes = options.get("scopes") or ["body", "lid"]
    if isinstance(scopes, str): scopes = [scopes]
    scopes = {str(x).lower() for x in scopes}
    holes = [deepcopy(h) for h in (project.get("holes") or []) if not (isinstance(h, Mapping) and h.get("edge_armor_config") and str(h.get("edge_armor_scope", "")).lower() in scopes)]
    width = _num(options.get("width"), defaults["width"], 0.8); depth = _num(options.get("depth"), defaults["depth"], 0.1)
    clearance = _num(options.get("clearance"), 1.5, 0.0)
    common = dict(width=width, depth=depth, rivets=_bool(options.get("rivets"), defaults["rivets"]), rivet_d=_num(options.get("rivet_d"), defaults["rivet_d"], 0.5), rivet_pitch=_num(options.get("rivet_pitch"), defaults["rivet_pitch"], 3.0), rivet_profile=str(options.get("rivet_profile") or defaults["rivet_profile"]), rivet_height=_num(options.get("rivet_height"), defaults["rivet_height"], 0.1), rivet_head_height=_num(options.get("rivet_head_height"), defaults["rivet_head_height"], 0.0), clearance=clearance)
    if "body" in scopes:
        holes.append(make_edge_armor_config("body", style, **common, segments=body_corner_segments(holes, project, width, clearance)))
    if "lid" in scopes:
        holes.append(make_edge_armor_config("lid", style, **common, keepouts=lid_keepouts(holes, project, clearance)))
    project["holes"] = holes


def _apply_panel_seam(project: dict[str, Any], options: Mapping[str, Any]) -> None:
    style = str(options.get("style") or "SINGLE SEAM").upper(); defaults = seam_defaults(style)
    holes = [deepcopy(h) for h in (project.get("holes") or []) if not (isinstance(h, Mapping) and h.get("panel_seam_config"))]
    clearance = _num(options.get("clearance"), 1.5, 0.0)
    center = _num(options.get("center_z"), _num(project.get("case_h"),30.0)*0.5)
    holes.append(make_panel_seam_config(style, center_z=center, seam_height=_num(options.get("height"),defaults["height"],0.2), depth=_num(options.get("depth"),defaults["depth"],0.05), mode=str(options.get("mode") or defaults["mode"]), count=int(_num(options.get("count"),defaults["count"],1)), gap=_num(options.get("gap"),defaults["gap"],0.0), rivets=_bool(options.get("rivets"),defaults["rivets"]), rivet_d=_num(options.get("rivet_d"),defaults["rivet_d"],0.5), rivet_pitch=_num(options.get("rivet_pitch"),defaults["rivet_pitch"],3.0), rivet_profile=str(options.get("rivet_profile") or defaults["rivet_profile"]), rivet_height=_num(options.get("rivet_height"),defaults["rivet_height"],0.1), rivet_head_height=_num(options.get("rivet_head_height"),defaults["rivet_head_height"],0.0), clearance=clearance, keepouts=body_keepouts(holes, project, clearance=clearance)))
    project["holes"] = holes


def _apply_riveted_crate(project: dict[str, Any], options: Mapping[str, Any]) -> None:
    profile_name = str(options.get("profile") or "STANDARD").upper(); profile = theme_profile(profile_name)
    walls = options.get("walls") or ["lid", "front", "back", "left", "right", "bottom"]
    if isinstance(walls, str): walls = [walls]
    components = {str(x).lower() for x in (options.get("components") or ["skin", "edge", "seam"])}
    if "skin" in components:
        base = deepcopy(profile["wallpaper"]); base.update(dict(options.get("wallpaper") or {}))
        for wall in walls: _apply_wallpaper(project, {**base, "wall": str(wall).lower()})
    if "edge" in components:
        edge = deepcopy(profile["edge"]); edge.update(dict(options.get("edge") or {})); _apply_edge_armor(project, edge)
    if "seam" in components:
        seam = deepcopy(profile["seam"]); seam.update(dict(options.get("seam") or {})); seam["center_z"] = _num(project.get("case_h"),30.0) * _num(seam.pop("center_ratio",0.5),0.5); _apply_panel_seam(project, seam)
    project["riveted_crate_profile"] = profile_name


def _apply_cantilever_b3(project: dict[str, Any], options: Mapping[str, Any]) -> None:
    half = max(_num(project.get("case_l"), 90.0) * 0.22, 10.0)
    defaults = {
        "shell_cantilever_enabled": True, "shell_cantilever_outward": True, "shell_cantilever_old_body_compat": False,
        "shell_cantilever_w": 6.5, "shell_cantilever_t": 1.2, "shell_cantilever_len": 13.0,
        "shell_cantilever_hook": 0.8, "shell_cantilever_hook_h": 1.25, "shell_cantilever_clearance": 0.18,
        "shell_cantilever_anchor": 2.1, "shell_cantilever_keepout": 1.0, "shell_cantilever_pcb_clearance": 0.30,
        "shell_cantilever_left_1_enabled": True, "shell_cantilever_left_2_enabled": True,
        "shell_cantilever_right_1_enabled": True, "shell_cantilever_right_2_enabled": True,
        "shell_cantilever_left_y1": -half, "shell_cantilever_left_y2": half,
        "shell_cantilever_right_y1": -half, "shell_cantilever_right_y2": half,
    }
    defaults.update(dict(options or {})); project.update(defaults)


def apply_system_preset(project: dict[str, Any], name: str, overrides: Mapping[str, Any] | None = None) -> None:
    key = str(name or "").strip().lower(); options = deepcopy(dict(overrides or {}))
    if key == "@advanced:wallpaper": return _apply_wallpaper(project, options)
    if key == "@advanced:edge_armor": return _apply_edge_armor(project, options)
    if key == "@advanced:panel_seam": return _apply_panel_seam(project, options)
    if key == "@advanced:riveted_crate": return _apply_riveted_crate(project, options)
    if key == "@advanced:cantilever_b3": return _apply_cantilever_b3(project, options)
    raise KeyError(f"Nieznany systemowy preset geometrii: {name}")

def bezel_fit_status(project: Mapping[str, Any]) -> dict[str, Any]:
    enabled = _bool(project.get("lid_display_bezel_enabled"), False)
    if not enabled:
        return {"enabled": False, "ok": False, "status": "disabled", "message": "Ramka TFT jest wyłączona."}
    hole_w = max(_num(project.get("lid_display_window_w"), 1.0), 0.1)
    hole_h = max(_num(project.get("lid_display_window_h"), 1.0), 0.1)
    clearance = max(_num(project.get("lid_display_bezel_fit_clearance"), 0.2), 0.0)
    wall = max(_num(project.get("lid_display_bezel_insert_wall"), 0.8), 0.0)
    depth = max(_num(project.get("lid_display_bezel_insert_depth"), 2.4), 0.0)
    lock_shift = max(_num(project.get("lid_display_bezel_lock_inside_shift"), 0.0), 0.0)
    lock_h = max(_num(project.get("lid_display_bezel_lock_h"), 0.6), 0.0)
    lid_th = max(_num(project.get("lid_th"), 2.0), 0.0)
    outer_w = hole_w - 2.0 * clearance
    outer_h = hole_h - 2.0 * clearance
    inner_w = outer_w - 2.0 * wall
    inner_h = outer_h - 2.0 * wall
    problems: list[str] = []
    warnings: list[str] = []
    if outer_w <= 0.4 or outer_h <= 0.4: problems.append("tuleja ma nieprawidłowy wymiar zewnętrzny")
    if inner_w <= 0.2 or inner_h <= 0.2: problems.append("ścianki tulei zamykają światło ramki")
    if clearance < 0.10: warnings.append("bardzo ciasne pasowanie")
    elif clearance > 0.50: warnings.append("duży luz montażowy")
    if wall < 0.60: warnings.append("cienka ścianka tulei")
    if depth < lid_th * 0.5: warnings.append("krótkie prowadzenie w otworze")
    if depth > lid_th + 5.0: warnings.append("tuleja mocno wystaje pod LID")
    max_lock_shift = max(depth - 1.5 * min(lock_h, depth), 0.0)
    effective_shift = min(lock_shift, max_lock_shift)
    if lock_shift > max_lock_shift + 1e-6: warnings.append(f"przesunięcie wypustek ograniczy się do {max_lock_shift:.2f} mm")
    status = "error" if problems else ("warning" if warnings else "ok")
    prefix = "BŁĄD" if problems else ("UWAGA" if warnings else "OK")
    details = problems or warnings or ["pasowanie prawidłowe"]
    return {
        "enabled": True, "ok": not problems, "status": status,
        "message": f"{prefix}: {'; '.join(details)}. Tuleja {outer_w:.2f}×{outer_h:.2f} mm; światło {inner_w:.2f}×{inner_h:.2f} mm; luz {clearance:.2f} mm/stronę; głębokość {depth:.2f} mm.",
        "outer_w": outer_w, "outer_h": outer_h, "inner_w": inner_w, "inner_h": inner_h,
        "clearance_per_side": clearance, "insert_depth": depth, "effective_lock_shift": effective_shift,
        "problems": problems, "warnings": warnings,
    }


def cantilever_collision_status(project: Mapping[str, Any]) -> dict[str, Any]:
    from caselab_geometry.cantilever_snap_planner import block_reasons
    holes = list(project.get("holes") or [])
    rows = []
    for side in ("left", "right"):
        for idx in (1, 2):
            enabled = _bool(project.get(f"shell_cantilever_{side}_{idx}_enabled"), True)
            y = _num(project.get(f"shell_cantilever_{side}_y{idx}"), -20.0 if idx == 1 else 20.0)
            reasons = block_reasons(project, holes, side, y) if enabled else ["wyłączony"]
            rows.append({"side": side, "index": idx, "enabled": enabled, "y": y, "active": enabled and not reasons, "reasons": reasons})
    return {"ok": all((not r["enabled"]) or r["active"] for r in rows), "snaps": rows}


def advanced_geometry_status(project: Mapping[str, Any]) -> dict[str, Any]:
    return {"bezel_fit": bezel_fit_status(project), "cantilever": cantilever_collision_status(project)}
