"""Kreator 2.0 — silnik konstrukcji i analizy przestrzennej.

W1746B3Z1A22 zachowuje silnik przestrzenny A20 i pobiera wymiary OLED/TFT z biblioteki presetów. Warstwy silnika:
- profil technologiczny FDM (materiał + dokładność drukarki),
- analizę obwiedni PCB/LiPo/TFT w X/Y/Z,
- inteligentny podział omijający wiele chronionych stref, nie tylko PCB.

Moduł pozostaje czysty: nie importuje Tkintera i nie modyfikuje formularza.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping, Any, Iterable

from .wizard2_preset_library import DEFAULT_DISPLAY_PRESET, display_geometry


RIDGE_CLOSURE_NAME = "RIDGE — sztywny próg"

TECH_PROFILE_STANDARD = "Standard FDM"
TECH_PROFILE_PRECISE = "Dokładny FDM"
TECH_PROFILE_LOOSE = "Luźny montaż FDM"
TECH_PROFILE_NAMES = (TECH_PROFILE_STANDARD, TECH_PROFILE_PRECISE, TECH_PROFILE_LOOSE)

# Bazowe luzy materiałowe. Parametry wyspecjalizowane są celowo rozdzielone:
# jedno globalne "clearance" nie nadaje się jednocześnie do panelu, light-pipe
# i wciskanej ramki TFT.
MATERIAL_PROFILES = {
    "PLA": {
        "general_clearance": 0.22,
        "panel_clearance": 0.35,
        "lightpipe_clearance_side": 0.20,
        "bezel_fit_clearance_side": 0.20,
        "press_fit_clearance_side": 0.12,
        "joint_clearance_total": 0.18,
    },
    "PETG": {
        "general_clearance": 0.30,
        "panel_clearance": 0.40,
        "lightpipe_clearance_side": 0.25,
        "bezel_fit_clearance_side": 0.25,
        "press_fit_clearance_side": 0.16,
        "joint_clearance_total": 0.18,
    },
    "ABS/ASA": {
        "general_clearance": 0.38,
        "panel_clearance": 0.50,
        "lightpipe_clearance_side": 0.25,
        "bezel_fit_clearance_side": 0.25,
        "press_fit_clearance_side": 0.16,
        "joint_clearance_total": 0.18,
    },
}

TECH_PROFILE_FACTORS = {
    TECH_PROFILE_STANDARD: 1.00,
    TECH_PROFILE_PRECISE: 0.85,
    TECH_PROFILE_LOOSE: 1.20,
}

# Profil zamknięcia odpowiada aktualnej linii RIDGE. Nie skaluje się go profilem
# drukarki: to osobny, fizycznie strojon y system BODY/LID.
RIDGE_CLOSURE_PROFILE = {
    "shell_joint_enabled": 1,
    "shell_joint_h": 2.0,
    "shell_joint_th": 1.0,
    "shell_joint_clearance": 0.18,
    "shell_snap_enabled": 1,
    "shell_snap_ridge_enabled": 1,
    "shell_snap_d": 8.0,
    "shell_snap_projection": 0.50,
    "shell_snap_clearance": 0.08,
    "shell_snap_socket_depth": 0.65,
    "shell_snap_socket_inset": 0.10,
    "shell_snap_lr": 1,
    "shell_snap_fb": 0,
    "shell_cantilever_enabled": 0,
    "shell_cantilever_outward": 0,
    "shell_cantilever_old_body_compat": 0,
}


def _f(data: Mapping[str, Any], key: str, default: float = 0.0) -> float:
    try:
        value = float(data.get(key, default))
    except (TypeError, ValueError):
        return float(default)
    if not math.isfinite(value):
        raise ValueError(f"{key}: wartość musi być skończoną liczbą")
    return value


def _b(data: Mapping[str, Any], key: str, default: bool = False) -> bool:
    value = data.get(key, default)
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "no", "off", "nie"}
    return bool(value)


def material_profile(material: str) -> dict[str, float]:
    """Zwraca niezależną kopię bazowego profilu materiałowego."""
    return dict(MATERIAL_PROFILES.get(str(material), MATERIAL_PROFILES["PETG"]))


def technology_fit_profile(material: str, tech_profile: str = TECH_PROFILE_STANDARD) -> dict[str, float | str]:
    """Łączy materiał z klasą dokładności drukarki.

    RIDGE/joint pozostają niezależne. Skaluje się tylko typowe luzy montażowe,
    z dolnymi granicami chroniącymi przed przypadkowym pasowaniem zerowym.
    """
    base = material_profile(material)
    name = str(tech_profile) if str(tech_profile) in TECH_PROFILE_FACTORS else TECH_PROFILE_STANDARD
    factor = TECH_PROFILE_FACTORS[name]
    mins = {
        "general_clearance": 0.15,
        "panel_clearance": 0.25,
        "lightpipe_clearance_side": 0.15,
        "bezel_fit_clearance_side": 0.15,
        "press_fit_clearance_side": 0.08,
    }
    result: dict[str, float | str] = {"name": name, "factor": factor}
    for key, value in base.items():
        if key == "joint_clearance_total":
            result[key] = value
        else:
            result[key] = max(mins.get(key, 0.0), round(value * factor, 3))
    return result


def ridge_closure_profile() -> dict[str, float | int]:
    """Zwraca parametry aktualnego zamknięcia RIDGE dla Kreatora 2.0."""
    return dict(RIDGE_CLOSURE_PROFILE)


@dataclass(frozen=True)
class ProtectedZone:
    low: float
    high: float
    label: str


@dataclass(frozen=True)
class SplitDecision:
    z: float
    upper_h: float
    mode: str
    reason: str
    protected_low: float
    protected_high: float
    zones: tuple[ProtectedZone, ...] = ()


def _merge_zones(zones: Iterable[ProtectedZone], case_h: float, minimum_half_h: float) -> list[ProtectedZone]:
    h = max(float(case_h), 0.01)
    min_h = max(float(minimum_half_h), 1.0)
    normalized = []
    for zone in zones:
        # Nie przycinamy stref do minimalnej wysokości połówki. Krawędź strefy
        # znajdująca się np. 1 mm od dna NIE jest bezpiecznym kandydatem na szew
        # 3 mm. Kandydaci są filtrowani dopiero w choose_horizontal_split_zones.
        lo = min(max(float(zone.low), 0.0), h)
        hi = min(max(float(zone.high), 0.0), h)
        if hi <= lo:
            continue
        normalized.append(ProtectedZone(lo, hi, str(zone.label)))
    normalized.sort(key=lambda z: (z.low, z.high))
    merged: list[ProtectedZone] = []
    for z in normalized:
        if not merged or z.low > merged[-1].high + 1e-9:
            merged.append(z)
        else:
            prev = merged[-1]
            merged[-1] = ProtectedZone(prev.low, max(prev.high, z.high), prev.label + "+" + z.label)
    return merged


def choose_horizontal_split_zones(
    *,
    case_h: float,
    zones: Iterable[ProtectedZone],
    minimum_half_h: float = 3.0,
) -> SplitDecision:
    """Wybiera szew możliwie blisko 50/50, ale poza chronionymi strefami."""
    h = max(float(case_h), 0.01)
    min_h = max(float(minimum_half_h), 1.0)
    target = min(max(h / 2.0, min_h), h - min_h)
    merged = _merge_zones(zones, h, min_h)

    blocking = next((z for z in merged if z.low < target < z.high), None)
    if blocking is None:
        low = min((z.low for z in merged), default=target)
        high = max((z.high for z in merged), default=target)
        return SplitDecision(target, h - target, "50/50", "środek nie przecina chronionych stref", low, high, tuple(merged))

    candidates: list[tuple[float, float, str]] = []
    for value, label in ((blocking.low, f"poniżej {blocking.label}"), (blocking.high, f"powyżej {blocking.label}")):
        if not (min_h <= value <= h - min_h):
            continue
        if any(z.low < value < z.high for z in merged):
            continue
        candidates.append((abs(value - target), value, label))

    if not candidates:
        # Szukamy wszystkich krawędzi stref, bo strefy mogą się na siebie nakładać.
        for zone in merged:
            for value, side in ((zone.low, "poniżej"), (zone.high, "powyżej")):
                if min_h <= value <= h - min_h and not any(z.low < value < z.high for z in merged):
                    candidates.append((abs(value - target), value, f"{side} {zone.label}"))

    if not candidates:
        return SplitDecision(
            target, h - target, "fallback 50/50",
            f"brak bezpiecznego szwu — 50/50 przecina {blocking.label}",
            blocking.low, blocking.high, tuple(merged)
        )

    _, z, reason = min(candidates, key=lambda item: item[0])
    return SplitDecision(z, h - z, "smart", reason, blocking.low, blocking.high, tuple(merged))


def choose_horizontal_split(
    *,
    case_h: float,
    bottom: float,
    pcb_under_h: float,
    pcb_th: float,
    component_top_h: float,
    minimum_half_h: float = 3.0,
    safety: float = 0.8,
) -> SplitDecision:
    """Kompatybilny wrapper A19: decyzja tylko dla strefy PCB."""
    pcb_low = max(float(bottom), 0.0) + max(float(pcb_under_h), 0.0)
    pcb_high = pcb_low + max(float(pcb_th), 0.0) + max(float(component_top_h), 0.0)
    return choose_horizontal_split_zones(
        case_h=case_h,
        minimum_half_h=minimum_half_h,
        zones=[ProtectedZone(pcb_low - safety, pcb_high + safety, "PCB")],
    )


def _position_value(data: Mapping[str, Any], key: str, default: float = 0.0) -> float:
    value = data.get(key, default)
    if isinstance(value, str) and value.strip().lower() in {"środek", "srodek", "center", "auto", ""}:
        return float(default)
    try:
        return float(value)
    except Exception:
        return float(default)


def compute_core_geometry(data: Mapping[str, Any]) -> dict[str, Any]:
    """Liczy wymiary i obwiednie Kreatora 2.0 bez efektów ubocznych."""
    board_w = _f(data, "board_w", 66.0)
    board_l = _f(data, "board_l", 80.0)
    board_th = _f(data, "board_th", 2.0)
    board_h = _f(data, "board_h", 14.0)
    side = _f(data, "side_margin", 2.0)
    top_requested = _f(data, "top_margin", 10.0)
    bottom = _f(data, "bottom_margin", 2.0)
    under_h = _f(data, "pcb_under_h", 4.0)

    material = str(data.get("material", "PETG"))
    tech_name = str(data.get("technology_profile_wizard", TECH_PROFILE_STANDARD))
    fit = technology_fit_profile(material, tech_name)

    battery_enabled = _b(data, "battery_lipo_enabled_wizard")
    battery_w = _f(data, "battery_lipo_w_wizard", 35.0) if battery_enabled else 0.0
    battery_l = _f(data, "battery_lipo_l_wizard", 50.0) if battery_enabled else 0.0
    battery_h = _f(data, "battery_lipo_h_wizard", 6.0) if battery_enabled else 0.0
    battery_clearance = _f(data, "battery_lipo_clearance_wizard", 0.8) if battery_enabled else 0.0
    battery_x = _position_value(data, "battery_lipo_x_wizard", 0.0) if battery_enabled else 0.0
    battery_y = _position_value(data, "battery_lipo_y_wizard", 0.0) if battery_enabled else 0.0
    pocket_enabled = battery_enabled and _b(data, "battery_lipo_pocket_enabled_wizard")
    pocket_wall = _f(data, "battery_lipo_pocket_wall_wizard", 3.0)
    pocket_h = _f(data, "battery_lipo_pocket_h_wizard", 8.0) if pocket_enabled else 0.0
    pocket_gap = _f(data, "battery_lipo_pocket_gap_wizard", 0.6) if pocket_enabled else 0.0
    pocket_total_h = 0.0

    if battery_enabled and _b(data, "battery_lipo_auto_raise_pcb_wizard", True):
        required_under = battery_h + battery_clearance
        if pocket_enabled:
            pocket_roof_th = min(max(0.8, pocket_wall * 0.65), 1.4)
            battery_space_h = max(battery_h + pocket_gap, 1.0)
            pocket_total_h = max(
                min(max(pocket_h, 1.0), battery_space_h + pocket_roof_th + 0.6),
                battery_space_h + pocket_roof_th,
            )
            required_under = max(required_under, max(pocket_total_h - bottom, 0.0) + battery_clearance)
        under_h = max(under_h, required_under)

    connector_auto = _b(data, "connector_offset_auto")
    front_overhang = _f(data, "front_connector_overhang", 0.0) if connector_auto else 0.0
    back_overhang = _f(data, "back_connector_overhang", 0.0) if connector_auto else 0.0
    front_target_gap = max(_f(data, "front_connector_target_gap", 1.2) if connector_auto else side, 0.2)
    back_target_gap = max(_f(data, "back_connector_target_gap", 1.2) if connector_auto else side, 0.2)
    pcb_y_offset = _f(data, "pcb_y_offset", 0.0)
    if connector_auto:
        pcb_y_offset = (front_overhang - back_overhang + front_target_gap - back_target_gap) / 2.0

    wall_common = _f(data, "wall", 2.0)
    if _b(data, "wall_individual"):
        wall_front = _f(data, "wall_front_wizard", wall_common)
        wall_back = _f(data, "wall_back_wizard", wall_common)
        wall_left = _f(data, "wall_left_wizard", wall_common)
        wall_right = _f(data, "wall_right_wizard", wall_common)
    else:
        wall_front = wall_back = wall_left = wall_right = wall_common

    panel_keep_wall = max(_f(data, "panel_recess_safe_wall", 1.2), 0.1)
    panel_th = max(_f(data, "wizard_panel_th", 1.2), 0.6)
    panel_recess_min_wall = min(3.4, panel_th) + panel_keep_wall
    if _b(data, "front_recessed_panel"):
        wall_front = max(wall_front, panel_recess_min_wall)
    if _b(data, "back_recessed_panel"):
        wall_back = max(wall_back, panel_recess_min_wall)

    # TFT/OLED: A21 bierze okno z tej samej biblioteki presetów co główny
    # CaseLab. Silnik rezerwuje strefę modułu wokół aktywnego okna, zamiast
    # trzymać zaszyte 28x15 / 36x24.
    oled_on_lid = _b(data, "oled") and str(data.get("oled_wall", "lid")) == "lid" and int(max(_f(data, "oled_count", 1), 1)) == 1
    display_depth = _f(data, "display_module_depth_wizard", 5.0) if oled_on_lid else 0.0
    display_clearance = _f(data, "display_inside_clearance_wizard", 1.0) if oled_on_lid else 0.0
    display_auto = oled_on_lid and _b(data, "display_auto_space_wizard", True)
    display_preset_name = str(data.get("display_preset_wizard", DEFAULT_DISPLAY_PRESET) or DEFAULT_DISPLAY_PRESET)
    try:
        display_spec = display_geometry(display_preset_name)
    except Exception:
        display_preset_name = DEFAULT_DISPLAY_PRESET
        display_spec = display_geometry(display_preset_name)
    display_w = float(display_spec["module_w"]) if oled_on_lid else 0.0
    display_l = float(display_spec["module_h"]) if oled_on_lid else 0.0
    display_x = _position_value(data, "oled_x", 0.0) if oled_on_lid else 0.0
    display_y = _position_value(data, "oled_y", 0.0) if oled_on_lid else 0.0
    display_required_top = display_depth + display_clearance if display_auto else 0.0
    top = max(top_requested, display_required_top)

    # Podstawowy obrys PCB + złącza.
    case_w = board_w + 2.0 * side + wall_left + wall_right
    if connector_auto:
        case_l = board_l + front_overhang + back_overhang + front_target_gap + back_target_gap + wall_front + wall_back
    else:
        case_l = board_l + 2.0 * side + wall_front + wall_back

    footprint_sources = ["PCB"]
    # LiPo może być większe albo przesunięte względem PCB. Nie wolno wtedy
    # pozostawić obudowy liczonej wyłącznie z płytki.
    if battery_enabled:
        battery_req_w = 2.0 * (abs(battery_x) + battery_w / 2.0 + battery_clearance) + wall_left + wall_right
        battery_req_l = 2.0 * (abs(battery_y) + battery_l / 2.0 + battery_clearance) + wall_front + wall_back
        if battery_req_w > case_w + 1e-9:
            case_w = battery_req_w
            footprint_sources.append("LiPo-X")
        if battery_req_l > case_l + 1e-9:
            case_l = battery_req_l
            footprint_sources.append("LiPo-Y")

    if oled_on_lid:
        display_edge_margin = max(side, 2.0)
        display_req_w = 2.0 * (abs(display_x) + display_w / 2.0 + display_edge_margin) + wall_left + wall_right
        display_req_l = 2.0 * (abs(display_y) + display_l / 2.0 + display_edge_margin) + wall_front + wall_back
        if display_req_w > case_w + 1e-9:
            case_w = display_req_w
            footprint_sources.append("TFT-X")
        if display_req_l > case_l + 1e-9:
            case_l = display_req_l
            footprint_sources.append("TFT-Y")

    case_h = board_h + board_th + under_h + bottom + top

    zones: list[ProtectedZone] = []
    pcb_low = bottom + under_h
    pcb_high = pcb_low + board_th + board_h
    zones.append(ProtectedZone(pcb_low - 0.8, pcb_high + 0.8, "PCB"))

    if battery_enabled:
        battery_zone_high = bottom + max(battery_h + battery_clearance, pocket_total_h)
        zones.append(ProtectedZone(bottom - 0.2, battery_zone_high + 0.5, "LiPo"))

    if oled_on_lid and display_depth > 0:
        lid_top_th = 2.4 if material != "PLA" else 2.2
        display_low = case_h - lid_top_th - display_depth - display_clearance
        zones.append(ProtectedZone(display_low - 0.5, case_h - 0.1, "TFT"))

    split = choose_horizontal_split_zones(case_h=case_h, zones=zones)

    notes = []
    if top > top_requested + 1e-9:
        notes.append(f"zapas nad PCB zwiększony {top_requested:.1f}→{top:.1f} mm przez TFT/OLED")
    if any(x.startswith("LiPo") for x in footprint_sources):
        notes.append("obrys X/Y powiększony przez LiPo")
    if any(x.startswith("TFT") for x in footprint_sources):
        notes.append("obrys X/Y powiększony przez TFT/OLED")
    if split.mode.startswith("fallback"):
        notes.append("brak bezkolizyjnej linii podziału — wymagany ręczny przegląd stref Z")

    return {
        "board_w": board_w,
        "board_l": board_l,
        "board_th": board_th,
        "board_h": board_h,
        "side": side,
        "top": top,
        "top_requested": top_requested,
        "bottom": bottom,
        "under_h": under_h,
        "battery_lipo_enabled": battery_enabled,
        "battery_lipo_w": battery_w,
        "battery_lipo_l": battery_l,
        "battery_lipo_h": battery_h,
        "battery_lipo_clearance": battery_clearance,
        "battery_lipo_pocket_enabled": pocket_enabled,
        "battery_lipo_pocket_wall": pocket_wall,
        "battery_lipo_pocket_h": pocket_h,
        "battery_lipo_pocket_gap": pocket_gap,
        "front_overhang": front_overhang,
        "back_overhang": back_overhang,
        "front_target_gap": front_target_gap,
        "back_target_gap": back_target_gap,
        "pcb_y_offset": pcb_y_offset,
        "wall": max(wall_front, wall_back, wall_left, wall_right),
        "wall_common": wall_common,
        "wall_front": wall_front,
        "wall_back": wall_back,
        "wall_left": wall_left,
        "wall_right": wall_right,
        "panel_recess_safe_wall": panel_keep_wall,
        "panel_recess_min_wall": panel_recess_min_wall,
        "clearance": fit["general_clearance"],
        "panel_clearance_default": fit["panel_clearance"],
        "lightpipe_clearance_side": fit["lightpipe_clearance_side"],
        "bezel_fit_clearance_side": fit["bezel_fit_clearance_side"],
        "press_fit_clearance_side": fit["press_fit_clearance_side"],
        "technology_profile": fit["name"],
        "technology_factor": fit["factor"],
        "display_on_lid": oled_on_lid,
        "display_depth": display_depth,
        "display_inside_clearance": display_clearance,
        "display_required_top": display_required_top,
        "display_preset_name": display_preset_name,
        "display_window_w": float(display_spec["window_w"]) if oled_on_lid else 0.0,
        "display_window_h": float(display_spec["window_h"]) if oled_on_lid else 0.0,
        "display_module_w": display_w,
        "display_module_h": display_l,
        "case_w": case_w,
        "case_l": case_l,
        "case_h": case_h,
        "footprint_sources": tuple(footprint_sources),
        "design_notes": tuple(notes),
        "split_z": split.z,
        "split_upper_h": split.upper_h,
        "split_mode": split.mode,
        "split_reason": split.reason,
        "split_protected_low": split.protected_low,
        "split_protected_high": split.protected_high,
        "split_zones": tuple((z.label, z.low, z.high) for z in split.zones),
    }
