"""A49–A50G — ruchomy / podnoszony zespół TFT zintegrowany z LID.

Moduł jest bez zależności od Tkintera i generatora SCAD. Daje jeden wspólny
kontrakt danych dla prostego UI i dla adaptera warstw A47/A48.

A49 tworzy warstwę ``display_assembly`` w projekcie, A50C integruje zawias z LID,
A50E rozdziela okno/kieszeń/kanał, A50F dodaje serwisowalny docisk, A50G
domyka montaż mechaniczny, A50H8 dodaje klapkę licowaną z LID, A50H9
zachowuje TRZY warianty konstrukcji, a A50H12 dodaje kontrolę druk/montaż, A50H13 naprawia montaż osi, a A50H14 przebudowuje klapkę po realnym teście FDM — cofnięta krawędź przy zawiasie, dwa wąskie ramiona i rzeczywista kieszeń ruchu; A50H15 gwarantuje czysty front klapki i ślepe mocowania tylko od tyłu, A50H15A naprawia pełny przelot osi przez uszy zawiasu po końcowym union(), A50H15B usuwa zbędne środkowe wgłębienie w LID, H15D łączy zawias, H15E dodaje kieszeń 0° i korektę stoperów, H15F-H15H rozwijają zatrzask i pełną kieszeń, H15I naprawia kolizję z rantem LID, A50H15K łączy kieszeń z LID, H15M scala barrel zawiasu, H15N testuje wielopozycyjne indeksowanie, a A50H15S po próbie FDM zostawia mocną blokadę 45° po obu stronach i powiększa oraz wzmacnia kieszeń TFT:
- SEPARATE_BASE / A50B — osobna przykręcana baza zawiasu jak na pierwotnym A50B,
- CLASSIC / NA POKRYWCE — geometria A50G–H7, zawias integralny z LID nad dachem,
- FLUSH / ZLICOWANY Z LID — geometria A50H8, klapka wchodzi w dach i licuje się.
- tryb WYŁĄCZONY / ZAMKNIĘTY / PODNIESIONY,
- kąt 0..120 stopni,
- pozycję modułu,
- rozmiar okna/panelu,
- grubość panelu i wsporników,
- wycięcie na aktywny ekran od przodu,
- kieszeń na cały moduł TFT od tyłu,
- kanał przewodu prowadzony do strefy zawiasu.
"""
from __future__ import annotations

import math
from copy import deepcopy
from typing import Any, Mapping

DEFAULT_TILTING_DISPLAY_SPEC = {
    "enabled": True,
    "auto_fit": True,          # A50A: automatycznie dopasuj panel do powierzchni FRONT
    "mode": "raised",          # off / closed / raised
    "angle_deg": 35.0,          # 0..120
    "position": "auto",        # auto / upper_left / upper_center
    "window_w": 38.0,
    "window_h": 18.0,
    "panel_margin": 6.0,
    "panel_thickness": 2.2,
    "support_width": 4.0,
    "cable_slot_w": 8.0,
    "cable_slot_h": 2.4,
    "lock_notch": True,
    "hinge_pin_d": 2.4,
    "hinge_clearance": 0.25,
    "mount_hole_d": 3.0,
    "mount_mode": "auto",          # auto / project_screws / retainer
    "retainer_thickness": 1.8,
    "retainer_screw_d": 2.0,
    "retainer_clearance": 0.30,
    "retainer_overlap": 1.6,
    # A50G — finalizacja mechaniczna montażu TFT.
    "pcb_clearance": 0.30,          # luz kieszeń↔PCB na stronę
    "locator_enabled": True,        # lokalne prowadniki centrujące PCB
    "locator_clearance": 0.18,      # finalny luz na prowadnikach
    "strain_relief_enabled": True,  # łagodny kanał S odciążający przewód
    "strain_relief_offset": 1.2,    # boczne odsunięcie kanału S [mm]
    "retainer_boss_height": 0.80,   # ślepe bossy ustalające ramkę dociskową
    # A50H9 — wybór konstrukcji klapki. Domyślnie zachowujemy nowy wariant H8.
    "lid_integration_mode": "flush", # separate_base / classic / flush
    "lid_flush_gap": 0.45,           # A50H14: bezpieczny start FDM po realnym wydruku H13
    "hinge_motion_clearance": 0.40, # lokalny luz pod trajektorię dwóch ramion zawiasu (tylko flush)
    # A50H13 — montaż osi po wydruku. W H8 pin wchodzi przez fizyczny otwór
    # serwisowy wykonany w lewej albo prawej ściance LID.
    "hinge_pin_entry_side": "right", # left / right
    "hinge_pin_access_extra": 0.20,  # dodatkowy luz kanału wejściowego względem otworu zawiasu
}

_POSITION_ALIASES = {
    "": "auto",
    "auto": "auto",
    "automatic": "auto",
    "upper_left": "upper_left",
    "left": "upper_left",
    "upper_center": "upper_center",
    "center": "upper_center",
    "centre": "upper_center",
}


_MOUNT_ALIASES = {
    "": "auto",
    "auto": "auto",
    "automatycznie": "auto",
    "project_screws": "project_screws",
    "śruby z projektu": "project_screws",
    "sruby z projektu": "project_screws",
    "screws": "project_screws",
    "retainer": "retainer",
    "ramka dociskowa": "retainer",
    "docisk": "retainer",
}


_LID_INTEGRATION_ALIASES = {
    "": "flush",
    "separate_base": "separate_base",
    "a50b": "separate_base",
    "a50b — osobna baza zawiasu": "separate_base",
    "a50b - osobna baza zawiasu": "separate_base",
    "a50b — osobna baza zawiasu": "separate_base",
    "osobna baza": "separate_base",
    "osobna baza zawiasu": "separate_base",
    "klasyczny a50b": "separate_base",
    "flush": "flush",
    "zlicowany": "flush",
    "zlicowany z lid": "flush",
    "zlicowany z lid — h8": "flush",
    "zlicowany z lid - h8": "flush",
    "zlicowany z pokrywką": "flush",
    "zlicowany z pokrywka": "flush",
    "integrated": "flush",
    "classic": "classic",
    "h7 — na pokrywce / zawias w lid": "classic",
    "h7 - na pokrywce / zawias w lid": "classic",
    "klasyczny": "classic",
    "na pokrywce": "classic",
    "klasyczny / na pokrywce": "classic",
    "raised_on_lid": "classic",
}


_PIN_ENTRY_SIDE_ALIASES = {
    "": "right",
    "right": "right",
    "prawa": "right",
    "prawo": "right",
    "z prawej": "right",
    "left": "left",
    "lewa": "left",
    "lewo": "left",
    "z lewej": "left",
}

_MODE_ALIASES = {
    "": "raised",
    "off": "off",
    "wyłączony": "off",
    "wylaczony": "off",
    "closed": "closed",
    "zamknięty": "closed",
    "zamkniety": "closed",
    "raised": "raised",
    "podniesiony": "raised",
}


def _f(value: Any, default: float) -> float:
    try:
        return float(value)
    except Exception:
        return float(default)


def _b(value: Any, default: bool) -> bool:
    if value is None:
        return bool(default)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"0", "false", "no", "off", "nie"}:
            return False
        if text in {"1", "true", "yes", "on", "tak"}:
            return True
    return bool(value)


def normalize_tilting_display_spec(
    raw: Mapping[str, Any] | None,
    *,
    fallback_position: str = "upper_center",
) -> dict[str, Any]:
    """Zwróć bezpieczny i kompletny kontrakt A49/A50.

    ``fallback_position`` pozwala rodzinie motywu zasugerować lewą lub centralną
    pozycję bez wymuszania jej w UI.
    """
    base = deepcopy(DEFAULT_TILTING_DISPLAY_SPEC)
    raw = raw if isinstance(raw, Mapping) else {}
    for key in list(base.keys()):
        if key in raw:
            base[key] = raw[key]

    mode = _MODE_ALIASES.get(str(base.get("mode", "raised") or "").strip().lower(), "raised")
    enabled = _b(base.get("enabled", True), True) and mode != "off"
    auto_fit = _b(base.get("auto_fit", True), True)
    angle = max(0.0, min(120.0, _f(base.get("angle_deg", 35.0), 35.0)))
    if mode == "closed":
        angle = 0.0
    position = _POSITION_ALIASES.get(str(base.get("position", "auto") or "").strip().lower(), "auto")
    if position == "auto":
        position = _POSITION_ALIASES.get(str(fallback_position or "upper_center").strip().lower(), "upper_center")

    window_w = max(12.0, min(90.0, _f(base.get("window_w", 38.0), 38.0)))
    window_h = max(8.0, min(60.0, _f(base.get("window_h", 18.0), 18.0)))
    panel_margin = max(2.0, min(16.0, _f(base.get("panel_margin", 6.0), 6.0)))
    panel_thickness = max(0.8, min(8.0, _f(base.get("panel_thickness", 2.2), 2.2)))
    support_width = max(1.5, min(12.0, _f(base.get("support_width", 4.0), 4.0)))
    cable_slot_w = max(2.0, min(18.0, _f(base.get("cable_slot_w", 8.0), 8.0)))
    cable_slot_h = max(0.8, min(6.0, _f(base.get("cable_slot_h", 2.4), 2.4)))
    lock_notch = _b(base.get("lock_notch", True), True)
    hinge_pin_d = max(1.0, min(6.0, _f(base.get("hinge_pin_d", 2.4), 2.4)))
    hinge_clearance = max(0.05, min(0.8, _f(base.get("hinge_clearance", 0.25), 0.25)))
    mount_hole_d = max(1.6, min(5.0, _f(base.get("mount_hole_d", 3.0), 3.0)))
    mount_mode = _MOUNT_ALIASES.get(str(base.get("mount_mode", "auto") or "").strip().lower(), "auto")
    retainer_thickness = max(1.0, min(4.0, _f(base.get("retainer_thickness", 1.8), 1.8)))
    retainer_screw_d = max(1.2, min(3.5, _f(base.get("retainer_screw_d", 2.0), 2.0)))
    retainer_clearance = max(0.10, min(0.80, _f(base.get("retainer_clearance", 0.30), 0.30)))
    retainer_overlap = max(0.8, min(4.0, _f(base.get("retainer_overlap", 1.6), 1.6)))
    pcb_clearance = max(0.10, min(0.80, _f(base.get("pcb_clearance", 0.30), 0.30)))
    locator_enabled = _b(base.get("locator_enabled", True), True)
    locator_clearance = max(0.05, min(pcb_clearance, _f(base.get("locator_clearance", 0.18), 0.18)))
    strain_relief_enabled = _b(base.get("strain_relief_enabled", True), True)
    strain_relief_offset = max(0.0, min(3.0, _f(base.get("strain_relief_offset", 1.2), 1.2)))
    retainer_boss_height = max(0.35, min(1.8, _f(base.get("retainer_boss_height", 0.80), 0.80)))
    lid_integration_mode = _LID_INTEGRATION_ALIASES.get(
        str(base.get("lid_integration_mode", "flush") or "").strip().lower(), "flush"
    )
    lid_flush_gap = max(0.15, min(0.80, _f(base.get("lid_flush_gap", 0.45), 0.45)))
    hinge_motion_clearance = max(0.15, min(0.90, _f(base.get("hinge_motion_clearance", 0.40), 0.40)))
    hinge_pin_entry_side = _PIN_ENTRY_SIDE_ALIASES.get(
        str(base.get("hinge_pin_entry_side", "right") or "").strip().lower(), "right"
    )
    hinge_pin_access_extra = max(0.05, min(0.60, _f(base.get("hinge_pin_access_extra", 0.20), 0.20)))

    panel_w = window_w + panel_margin * 2.0
    panel_h = window_h + panel_margin * 2.0
    lift = math.sin(math.radians(angle)) * panel_h * 0.45
    project_h = math.cos(math.radians(angle)) * panel_h

    return {
        "enabled": bool(enabled),
        "auto_fit": bool(auto_fit),
        "mode": ("off" if not enabled else mode),
        "angle_deg": angle,
        "position": position,
        "window_w": window_w,
        "window_h": window_h,
        "panel_margin": panel_margin,
        "panel_w": panel_w,
        "panel_h": panel_h,
        "panel_thickness": panel_thickness,
        "support_width": support_width,
        "cable_slot_w": cable_slot_w,
        "cable_slot_h": cable_slot_h,
        "lock_notch": bool(lock_notch),
        "hinge_pin_d": hinge_pin_d,
        "hinge_clearance": hinge_clearance,
        "mount_hole_d": mount_hole_d,
        "mount_mode": mount_mode,
        "retainer_thickness": retainer_thickness,
        "retainer_screw_d": retainer_screw_d,
        "retainer_clearance": retainer_clearance,
        "retainer_overlap": retainer_overlap,
        "pcb_clearance": pcb_clearance,
        "locator_enabled": bool(locator_enabled),
        "locator_clearance": locator_clearance,
        "strain_relief_enabled": bool(strain_relief_enabled),
        "strain_relief_offset": strain_relief_offset,
        "retainer_boss_height": retainer_boss_height,
        "lid_integration_mode": lid_integration_mode,
        "lid_flush_gap": lid_flush_gap,
        "hinge_motion_clearance": hinge_motion_clearance,
        "hinge_pin_entry_side": hinge_pin_entry_side,
        "hinge_pin_access_extra": hinge_pin_access_extra,
        "projected_panel_h": max(project_h, panel_h * 0.22),
        "lift_h": max(lift, 0.0),
    }



def fit_tilting_display_spec_to_surface(
    raw: Mapping[str, Any] | None,
    surface_w: float,
    surface_h: float,
    *,
    fallback_position: str = "upper_center",
    max_width_ratio: float = 0.78,
    max_height_ratio: float = 0.76,
) -> dict[str, Any]:
    """A50A: proporcjonalnie dopasuj cały moduł ekranu do powierzchni FRONT.

    W A50 podgląd lokalnie obcinał ``panel_w/panel_h``, przez co panel, okno i
    późniejszy STL mogły mieć różne proporcje. Tutaj skalowany jest *cały*
    zespół: okno + margines. Zachowujemy proporcje TFT i zwracamy metadane
    pozwalające UI pokazać użytkownikowi, co zostało zmienione.
    """
    spec = normalize_tilting_display_spec(raw, fallback_position=fallback_position)
    sw = max(_f(surface_w, 0.0), 0.0)
    sh = max(_f(surface_h, 0.0), 0.0)

    requested_window_w = float(spec["window_w"])
    requested_window_h = float(spec["window_h"])
    requested_margin = float(spec["panel_margin"])
    requested_panel_w = float(spec["panel_w"])
    requested_panel_h = float(spec["panel_h"])

    # Zostawiamy widoczny margines do krawędzi ściany. Limit procentowy jest
    # celowy: ekran nie powinien wizualnie zamieniać się w drugą pokrywę.
    max_panel_w = max(16.0, min(max(sw - 8.0, 0.0), sw * max_width_ratio)) if sw > 0 else requested_panel_w
    max_panel_h = max(12.0, min(max(sh - 6.0, 0.0), sh * max_height_ratio)) if sh > 0 else requested_panel_h

    scale = 1.0
    if spec.get("enabled") and spec.get("auto_fit", True) and sw > 0.0 and sh > 0.0:
        scale = min(
            1.0,
            max_panel_w / max(requested_panel_w, 0.001),
            max_panel_h / max(requested_panel_h, 0.001),
        )

    fitted = dict(spec)
    if scale < 0.9995:
        target_panel_w = requested_panel_w * scale
        target_panel_h = requested_panel_h * scale
        fitted_margin = max(2.0, requested_margin * scale)

        # Jeżeli minimalny 2 mm margines powodowałby przekroczenie obrysu,
        # zmniejszamy okno, ale nie deformujemy jego proporcji niezależnie W/H.
        max_window_w = max(target_panel_w - 2.0 * fitted_margin, 12.0)
        max_window_h = max(target_panel_h - 2.0 * fitted_margin, 8.0)
        window_scale = min(
            scale,
            max_window_w / max(requested_window_w, 0.001),
            max_window_h / max(requested_window_h, 0.001),
        )
        window_scale = max(window_scale, 0.01)
        fitted_window_w = max(12.0, requested_window_w * window_scale)
        fitted_window_h = max(8.0, requested_window_h * window_scale)

        # Ostateczna korekta marginesu tak, aby panel naprawdę zmieścił się
        # w limicie po zadziałaniu minimalnych wymiarów okna.
        fitted_margin = min(
            fitted_margin,
            max((max_panel_w - fitted_window_w) / 2.0, 2.0),
            max((max_panel_h - fitted_window_h) / 2.0, 2.0),
        )
        fitted_margin = max(fitted_margin, 2.0)
        fitted = normalize_tilting_display_spec({
            **spec,
            "window_w": fitted_window_w,
            "window_h": fitted_window_h,
            "panel_margin": fitted_margin,
        }, fallback_position=fallback_position)

    fitted_panel_w = float(fitted["panel_w"])
    fitted_panel_h = float(fitted["panel_h"])
    fits = (
        fitted_panel_w <= max_panel_w + 1e-6 and
        fitted_panel_h <= max_panel_h + 1e-6
    ) if sw > 0 and sh > 0 else True
    applied = scale < 0.9995
    fitted.update({
        "auto_fit_applied": bool(applied),
        "auto_fit_scale": float(scale),
        "auto_fit_valid": bool(fits),
        "fit_surface_w": float(sw),
        "fit_surface_h": float(sh),
        "fit_max_panel_w": float(max_panel_w),
        "fit_max_panel_h": float(max_panel_h),
        "requested_window_w": requested_window_w,
        "requested_window_h": requested_window_h,
        "requested_panel_w": requested_panel_w,
        "requested_panel_h": requested_panel_h,
    })
    return fitted

def tilting_display_envelope(spec: Mapping[str, Any] | None) -> tuple[float, float]:
    spec_n = normalize_tilting_display_spec(spec)
    width = float(spec_n["panel_w"]) + float(spec_n["support_width"]) * 2.0 + 4.0
    height = max(
        float(spec_n["projected_panel_h"]) + float(spec_n["lift_h"]) + 6.0,
        float(spec_n["panel_h"]) + 6.0,
    )
    return width, height


def tilting_display_summary(spec: Mapping[str, Any] | None) -> str:
    spec_n = normalize_tilting_display_spec(spec)
    if not spec_n["enabled"]:
        return "Ruchomy ekran: wyłączony"
    mode_label = "ZAMKNIĘTY" if spec_n["mode"] == "closed" else "PODNIESIONY"
    pos_label = "lewa" if spec_n["position"] == "upper_left" else "środek"
    return (
        f"Ruchomy ekran: {mode_label}, kąt {spec_n['angle_deg']:.0f}°, "
        f"pozycja {pos_label}, okno {spec_n['window_w']:.0f}×{spec_n['window_h']:.0f} mm"
    )


def make_tilting_display_print_scad(params: Mapping[str, Any] | None) -> str:
    """A50C: generuj kompletny LID z zawiasem + ruchomą klapkę TFT + pin.

    Zawias bazy jest częścią LID/half_upper. Osobną częścią do druku pozostaje
    klapka TFT oraz opcjonalna oś. Dla ``TFT Z PROJEKTU`` zachowujemy fizyczne
    wymiary okna i PCB/kieszeni — nie skalujemy rzeczywistego modułu.
    """
    params = params if isinstance(params, Mapping) else {}
    source_name = str(params.get("tilting_display_source", "TFT Z PROJEKTU") or "TFT Z PROJEKTU").strip().upper()
    project_source = source_name == "TFT Z PROJEKTU"

    spec = normalize_tilting_display_spec({
        "enabled": params.get("tilting_display_enabled", False),
        "auto_fit": params.get("tilting_display_auto_fit", True),
        "mode": params.get("tilting_display_mode", "raised"),
        "angle_deg": params.get("tilting_display_angle_deg", 35.0),
        "position": params.get("tilting_display_position", "upper_center"),
        "window_w": params.get("tilting_display_window_w", params.get("lid_display_window_w", 38.0)),
        "window_h": params.get("tilting_display_window_h", params.get("lid_display_window_h", 18.0)),
        "panel_margin": params.get("tilting_display_panel_margin", 6.0),
        "panel_thickness": params.get("tilting_display_panel_thickness", 2.2),
        "support_width": params.get("tilting_display_support_width", 4.0),
        "cable_slot_w": params.get("tilting_display_cable_slot_w", 8.0),
        "cable_slot_h": params.get("tilting_display_cable_slot_h", 2.4),
        "lock_notch": params.get("tilting_display_lock_notch", True),
        "hinge_pin_d": params.get("tilting_display_hinge_pin_d", 2.4),
        "hinge_clearance": params.get("tilting_display_hinge_clearance", 0.25),
        "mount_hole_d": params.get("tilting_display_mount_hole_d", 3.0),
        "mount_mode": params.get("tilting_display_mount_mode", "auto"),
        "retainer_thickness": params.get("tilting_display_retainer_thickness", 1.8),
        "retainer_screw_d": params.get("tilting_display_retainer_screw_d", 2.0),
        "retainer_clearance": params.get("tilting_display_retainer_clearance", 0.30),
        "retainer_overlap": params.get("tilting_display_retainer_overlap", 1.6),
        "pcb_clearance": params.get("tilting_display_pcb_clearance", 0.30),
        "locator_enabled": params.get("tilting_display_locator_enabled", True),
        "locator_clearance": params.get("tilting_display_locator_clearance", 0.18),
        "strain_relief_enabled": params.get("tilting_display_strain_relief_enabled", True),
        "strain_relief_offset": params.get("tilting_display_strain_relief_offset", 1.2),
        "retainer_boss_height": params.get("tilting_display_retainer_boss_height", 0.80),
        "lid_integration_mode": params.get("tilting_display_lid_integration_mode", "flush"),
        "lid_flush_gap": params.get("tilting_display_lid_flush_gap", 0.45),
        "hinge_motion_clearance": params.get("tilting_display_hinge_motion_clearance", 0.40),
        "hinge_pin_entry_side": params.get("tilting_display_hinge_pin_entry_side", "right"),
        "hinge_pin_access_extra": params.get("tilting_display_hinge_pin_access_extra", 0.20),
    })

    # A50C: panel żyje na powierzchni LID, więc dopasowanie dotyczy W×L pokrywy,
    # a nie W×H ściany FRONT. Rzeczywistego TFT z projektu nie wolno skalować.
    if spec.get("auto_fit", True) and not project_source:
        spec = fit_tilting_display_spec_to_surface(
            spec,
            params.get("case_w", 0.0),
            params.get("case_l", 0.0),
            fallback_position=str(spec.get("position", "upper_center")),
            max_width_ratio=0.86,
            max_height_ratio=0.78,
        )

    enabled = bool(spec["enabled"])
    enabled_scad = "true" if enabled else "false"
    lock_notch = "true" if spec["lock_notch"] else "false"
    requested_posts = bool(params.get("lid_display_posts_enabled", True))

    # Z69 — jeden wymiar klapki/ramki dla 2D i exact SCAD.
    # read_params() wylicza ``tilting_display_panel_w/h`` po uwzględnieniu
    # rzeczywistego modułu TFT i wybranego mocowania. Rzuty 2D korzystają właśnie
    # z tych wartości. Z68 exact SCAD ponownie liczył panel wyłącznie z
    # window + panel_margin, przez co po wygenerowaniu dokładnego podglądu
    # klapka/ramka mogła być mniejsza niż obrys widoczny na LID.
    resolved_panel_w = max(float(params.get("tilting_display_panel_w", 0.0) or 0.0), 0.0)
    resolved_panel_h = max(float(params.get("tilting_display_panel_h", 0.0) or 0.0), 0.0)
    panel_w = max(float(spec["panel_w"]), resolved_panel_w)
    panel_h = max(float(spec["panel_h"]), resolved_panel_h)
    window_w = float(spec["window_w"])
    window_h = float(spec["window_h"])
    panel_face_th = max(float(spec["panel_thickness"]), 0.8)
    support_w = float(spec["support_width"])
    pin_d = float(spec["hinge_pin_d"])
    mount_d = float(spec["mount_hole_d"])
    clearance = float(spec["hinge_clearance"])
    cable_w = float(spec["cable_slot_w"])
    cable_h = float(spec["cable_slot_h"])
    angle = float(spec["angle_deg"])

    module_w = max(float(params.get("tilting_display_source_module_w", 0.0) or 0.0), float(params.get("lid_display_pocket_w", window_w) or window_w), window_w)
    module_h = max(float(params.get("tilting_display_source_module_h", 0.0) or 0.0), float(params.get("lid_display_pocket_h", window_h) or window_h), window_h)
    module_depth = max(float(params.get("tilting_display_source_module_depth", 0.0) or 0.0), float(params.get("lid_display_pocket_depth", 0.0) or 0.0), 1.2)
    screw_spacing_x = max(float(params.get("lid_display_screw_spacing_x", max(module_w - 6.0, 10.0)) or 0.0), 0.0)
    screw_spacing_y = max(float(params.get("lid_display_screw_spacing_y", max(module_h - 6.0, 10.0)) or 0.0), 0.0)
    post_d = max(float(params.get("lid_display_post_d", 4.5) or 4.5), 2.4)
    screw_d = max(float(params.get("lid_display_screw_d", 2.2) or 2.2), 1.0)
    parametric_pocket = bool(params.get("z47_parametric_tft_pocket_enabled", False))
    # Z78: klapka TFT i kuweta pozycji 0° są dwiema różnymi geometriami.
    # Klapka zachowuje własne wymiary/położenie z mechaniki TFT (jak Z64),
    # a pola LID INSIDE sterują wyłącznie kuwetą odbiorczą w pokrywie.
    zero_pocket_enabled = bool(params.get("lid_inside_tft_zero_enabled", False)) and enabled
    lid_x = float(params.get(
        "lid_display_frame_x" if parametric_pocket else "lid_display_x", 0.0
    ) or 0.0)
    lid_y = float(params.get(
        "lid_display_frame_y" if parametric_pocket else "lid_display_y", 0.0
    ) or 0.0)
    case_w = max(float(params.get("case_w", panel_w + 10.0) or panel_w + 10.0), 1.0)
    case_l = max(float(params.get("case_l", panel_h + 10.0) or panel_h + 10.0), 1.0)

    # A50F: panel musi objąć całe PCB/kieszeń oraz wybrany system mocowania.
    edge_material = 1.6
    front_skin = max(1.2, min(panel_face_th, 2.0))
    pocket_clearance = float(spec.get("pcb_clearance", 0.30))
    locator_enabled = bool(spec.get("locator_enabled", True))
    locator_clearance = min(float(spec.get("locator_clearance", 0.18)), pocket_clearance)
    locator_inset = max(pocket_clearance - locator_clearance, 0.0)
    locator_height = min(max(module_depth * 0.42, 0.75), 1.6)
    locator_pad_len = min(max(module_h * 0.20, 3.0), 6.0)
    strain_relief_enabled = bool(spec.get("strain_relief_enabled", True))
    strain_relief_offset = min(float(spec.get("strain_relief_offset", 1.2)), max(cable_w * 0.28, 0.45))
    retainer_boss_height = float(spec.get("retainer_boss_height", 0.80))
    lid_integration_mode = str(spec.get("lid_integration_mode", "flush") or "flush")
    lid_flush_gap = float(spec.get("lid_flush_gap", 0.45))
    hinge_motion_clearance = float(spec.get("hinge_motion_clearance", 0.40))
    hinge_pin_entry_side = str(spec.get("hinge_pin_entry_side", "right") or "right")
    hinge_pin_access_extra = float(spec.get("hinge_pin_access_extra", 0.20))
    panel_w = max(panel_w, module_w + 2.0 * edge_material)
    panel_h = max(panel_h, module_h + 2.0 * edge_material)
    pocket_w = module_w + 2.0 * pocket_clearance
    pocket_h = module_h + 2.0 * pocket_clearance

    # Oceń, czy zapisane w projekcie słupki rzeczywiście mogą trzymać ten TFT.
    post_r = post_d / 2.0
    post_x = screw_spacing_x / 2.0
    post_y = screw_spacing_y / 2.0
    posts_positive = screw_spacing_x > post_d + 2.0 and screw_spacing_y > post_d + 2.0
    posts_inside_module = (post_x + post_r <= module_w / 2.0 + 3.0 and post_y + post_r <= module_h / 2.0 + 3.0)
    posts_clear_window = (post_x - post_r >= window_w / 2.0 + 0.35 or post_y - post_r >= window_h / 2.0 + 0.35)
    project_posts_valid = bool(requested_posts and posts_positive and posts_inside_module and posts_clear_window)

    requested_mount_mode = str(spec.get("mount_mode", "auto") or "auto")
    if requested_mount_mode == "project_screws" and project_posts_valid:
        actual_mount_mode = "project_screws"
    elif requested_mount_mode == "auto" and project_posts_valid:
        actual_mount_mode = "project_screws"
    else:
        actual_mount_mode = "retainer"
    posts_enabled = "true" if actual_mount_mode == "project_screws" else "false"
    retainer_enabled = actual_mount_mode == "retainer"

    # Uniwersalna ramka dociskowa A50F: TFT wkładany jest od tyłu w kieszeń,
    # a płaska ramka przykręcana czterema śrubami dociska wyłącznie krawędzie PCB.
    retainer_th = float(spec.get("retainer_thickness", 1.8))
    retainer_screw_d = float(spec.get("retainer_screw_d", 2.0))
    retainer_clearance = float(spec.get("retainer_clearance", 0.30))
    retainer_overlap = float(spec.get("retainer_overlap", 1.6))
    retainer_boss_d = max(retainer_screw_d + 3.2, 5.0)
    retainer_boss_x = pocket_w / 2.0 + 1.0 + retainer_boss_d / 2.0
    retainer_boss_y = pocket_h / 2.0 + 1.0 + retainer_boss_d / 2.0
    if retainer_enabled:
        panel_w = max(panel_w, 2.0 * (retainer_boss_x + retainer_boss_d / 2.0 + 0.8))
        panel_h = max(panel_h, 2.0 * (retainer_boss_y + retainer_boss_d / 2.0 + 0.8))

    # Zachowaj pozycję TFT z projektu, ale chroń cały mechanizm przed wyjazdem poza LID.
    safe_x = max(panel_w / 2.0 + 2.5, 3.0)
    safe_y = max(panel_h / 2.0 + 2.5, 3.0)
    center_x = min(max(lid_x, -case_w / 2.0 + safe_x), case_w / 2.0 - safe_x) if case_w >= 2.0 * safe_x else 0.0
    center_y = min(max(lid_y, -case_l / 2.0 + safe_y + 3.0), case_l / 2.0 - safe_y) if case_l >= 2.0 * safe_y + 3.0 else 0.0

    # A50H15S — po realnym wydruku H15N kieszeń była za mała wizualnie:
    # po podniesieniu TFT było widać elektronikę wnętrza obudowy. Powiększamy
    # zewnętrzny obrys kuwety prawie do obrysu klapki, ale twardo ograniczamy
    # go przed rantem LID. Dzięki temu dno zasłania wnętrze, a BODY nadal się domyka.
    lid_gap_value = max(float(params.get("lid_gap", 0.30) or 0.30), 0.0)
    lid_rim_wall_value = max(float(params.get("lid_rim_wall", 1.60) or 1.60), 0.40)
    case_wall_max = max(
        float(params.get("wall_front", 2.0) or 2.0),
        float(params.get("wall_back", 2.0) or 2.0),
        float(params.get("wall_left", 2.0) or 2.0),
        float(params.get("wall_right", 2.0) or 2.0),
        1.0,
    )
    # Z72 — PHYSICAL ZERO-POCKET HARD SYNC.
    # Z71 synchronizował klapkę z polami LID INSIDE, ale sama fizyczna kuweta
    # nadal używała receiver_auto_outer_* przy parametric_pocket == False.
    # To dawało duży panel 56.4 x 46.8 nad mniejszą wnęką AUTO.
    # Aktywna „KIESZEŃ POZYCJI 0° TFT” jest teraz źródłem prawdy również
    # dla GEOMETRII KUWETY: X/Y/W/H/wall, niezależnie od generatora Z47.
    explicit_zero_receiver = zero_pocket_enabled or parametric_pocket
    receiver_wall_source = (
        params.get("lid_inside_tft_zero_wall", params.get("lid_display_frame_wall", 1.60))
        if explicit_zero_receiver else params.get("lid_display_frame_wall", 1.60)
    )
    receiver_wall = max(float(receiver_wall_source or 1.60), 0.40)
    receiver_extra = 0.40
    receiver_min_outer_w = pocket_w + 2.0 * receiver_extra + 2.0 * receiver_wall
    receiver_min_outer_h = pocket_h + 2.0 * receiver_extra + 2.0 * receiver_wall
    receiver_safe_margin = case_wall_max + lid_gap_value + lid_rim_wall_value + 0.90
    receiver_center_x = (
        float(params.get("lid_inside_tft_zero_x", center_x) or 0.0)
        if explicit_zero_receiver else center_x
    )
    receiver_center_y = (
        float(params.get("lid_inside_tft_zero_y", center_y) or 0.0)
        if explicit_zero_receiver else center_y
    )
    receiver_max_outer_w = max(
        case_w - 2.0 * (receiver_safe_margin + abs(receiver_center_x)),
        receiver_min_outer_w,
    )
    receiver_max_outer_h = max(
        case_l - 2.0 * (receiver_safe_margin + abs(receiver_center_y)),
        receiver_min_outer_h,
    )
    receiver_auto_outer_w = min(max(receiver_min_outer_w, panel_w - 1.00), receiver_max_outer_w)
    receiver_auto_outer_h = min(max(receiver_min_outer_h, panel_h - 1.00), receiver_max_outer_h)
    if explicit_zero_receiver:
        # Jawne W/H opisują zewnętrzny obrys fizycznej kuwety w LID.
        # Nie odejmujemy tu luzu 0.20 mm — luz dotyczy wyłącznie klapki.
        receiver_target_outer_w = max(
            float(params.get("lid_inside_tft_zero_outer_w", receiver_auto_outer_w) or receiver_auto_outer_w),
            2.0 * receiver_wall + 1.0,
        )
        receiver_target_outer_h = max(
            float(params.get("lid_inside_tft_zero_outer_h", receiver_auto_outer_h) or receiver_auto_outer_h),
            2.0 * receiver_wall + 1.0,
        )
    else:
        receiver_target_outer_w = receiver_auto_outer_w
        receiver_target_outer_h = receiver_auto_outer_h

    # Z78: NIE zmieniamy panel_w/panel_h ani center_x/center_y od wymiaru
    # kuwety 0°. W sprawdzonej mechanice Z64 klapka jest większa od kuwety
    # i zachodzi na jej krawędzie; tylko odbiornik w LID korzysta z W/H/X/Y
    # sekcji LID INSIDE.

    receiver_enabled = bool(params.get("lid_inside_tft_zero_enabled", True))
    receiver_depth = max(float(params.get("lid_inside_tft_zero_depth", 8.40) or 8.40), 0.80)
    receiver_floor_th = max(float(params.get("lid_inside_tft_zero_floor_th", 1.50) or 1.50), 0.40)
    receiver_top_gap = max(float(params.get("lid_inside_tft_zero_top_gap", 0.90) or 0.90), 0.0)

    # A50H15Z49: osobna, parametryczna osłona płytki USB-C na wewnętrznej
    # stronie LID. Pozycja Y oznacza płaszczyznę wewnętrzną ściany BACK;
    # kieszeń biegnie od niej w stronę FRONT. Kanał przewodów przecina lewą
    # ściankę kieszeni, zgodnie ze sprawdzonym wydrukiem Z46.
    usb_inside_enabled = bool(params.get("lid_inside_usb_pocket_enabled", False))
    usb_inside_x = float(params.get("lid_inside_usb_x", -14.0) or 0.0)
    usb_inside_back_y = float(params.get("lid_inside_usb_y", 40.7) or 0.0)
    # Z65 AUDIT FIX: niezależny host USB-C w narożniku LID.
    usb_host_wall_back = max(float(params.get("wall_back", 2.0) or 2.0), 0.4)
    usb_host_wall_left = max(float(params.get("wall_left", 2.0) or 2.0), 0.4)
    usb_host_wall_right = max(float(params.get("wall_right", 2.0) or 2.0), 0.4)
    usb_host_back_inner_y = case_l / 2.0 - usb_host_wall_back
    usb_host_back_anchor_y = usb_host_back_inner_y + 0.45 * usb_host_wall_back
    usb_host_side_sign = -1.0 if usb_inside_x <= 0.0 else 1.0
    usb_host_side_inner_x = (-case_w / 2.0 + usb_host_wall_left if usb_host_side_sign < 0.0 else case_w / 2.0 - usb_host_wall_right)
    usb_inside_inner_w = max(float(params.get("lid_inside_usb_inner_w", 21.0) or 21.0), 2.0)
    usb_inside_inner_h = max(float(params.get("lid_inside_usb_inner_h", 8.0) or 8.0), 1.0)
    usb_inside_depth = max(float(params.get("lid_inside_usb_depth", 15.5) or 15.5), 2.0)
    usb_inside_z_from_roof = max(float(params.get("lid_inside_usb_z_from_roof", 8.4) or 8.4), 0.0)
    usb_inside_wall = max(float(params.get("lid_inside_usb_wall", 1.4) or 1.4), 0.40)
    usb_inside_floor_th = max(float(params.get("lid_inside_usb_floor_th", 1.4) or 1.4), 0.40)
    usb_inside_wire_w = max(float(params.get("lid_inside_usb_wire_w", 5.0) or 5.0), 0.8)
    usb_inside_wire_h = max(float(params.get("lid_inside_usb_wire_h", 3.0) or 3.0), 0.8)

    panel_total_th = max(panel_face_th, front_skin + module_depth + 0.8)
    pocket_z_top = max(panel_total_th - front_skin, 0.8)
    post_h = min(max(module_depth * 0.75, 1.2), max(pocket_z_top - 0.35, 1.2))

    # A50F: kanał przewodu jest serwisowym rowkiem od kieszeni do zawiasu.
    # Nie przebija frontu. Na LID otrzymuje odpowiadające okno poniżej osi pinu.
    cable_channel_depth = min(max(cable_h, 0.8), max(pocket_z_top - 0.25, 0.8))
    cable_channel_len = max((panel_h - pocket_h) / 2.0 + 2.0, 3.0)
    cable_hinge_gap = max(cable_w + 1.6, 6.0)

    ear_d = max(pin_d + 2.6, panel_face_th + 2.2, 5.2)
    ear_w = max(support_w, pin_d + 2.2, 4.2)
    pin_bore = pin_d + clearance * 2.0
    panel_ear_x = max(panel_w / 2.0 - ear_w * 0.82, ear_w)
    hinge_gap = max(2.0 * panel_ear_x - ear_w, ear_w * 2.0)
    axial_clearance = max(clearance, 0.15) + 0.20
    base_barrel_w = max(hinge_gap - 2.0 * axial_clearance, ear_w * 1.5)
    base_barrel_w = min(base_barrel_w, hinge_gap - 0.20)
    base_side_barrel_w = max((base_barrel_w - cable_hinge_gap) / 2.0, 2.2)
    cable_hinge_gap = max(base_barrel_w - 2.0 * base_side_barrel_w, 0.0)
    base_side_barrel_x = cable_hinge_gap / 2.0 + base_side_barrel_w / 2.0
    # A50H14 — referencyjny układ zawiasu: w H8 oś NIE leży już na samej
    # dolnej krawędzi prostokątnej ramki. Uszy są opuszczone pod ramę tak jak
    # w pokazanym przez użytkownika modelu. Dzięki temu pełny frontowy bezel
    # obraca się WOKÓŁ tulei, a nie przez jej objętość.
    hinge_axis_drop_y = (ear_d / 2.0 + hinge_motion_clearance) if lid_integration_mode == "flush" else 0.0
    panel_ear_y = -panel_h / 2.0 - hinge_axis_drop_y
    hinge_y = center_y + panel_ear_y
    pedestal_d = max(3.2, ear_d * 0.62)

    # A50H14 — kształt po realnym wydruku H13. Główna rama NIE dochodzi już
    # pełną krawędzią do osi. Jest cofnięta, a do zawiasu schodzą tylko dwa
    # wąskie ramiona zakończone uszami. Dzięki temu przy obrocie nie zamiatamy
    # szeroką dolną krawędzią po materiale LID. Recess nigdy nie wchodzi w kieszeń TFT.
    lower_material_margin = max((panel_h - pocket_h) / 2.0, 2.4)
    hinge_arm_recess = min(max(ear_d * 0.78, 3.6), max(lower_material_margin - 1.15, 2.4))
    hinge_arm_width = min(max(ear_w + 1.25, support_w + 1.0, 5.0), max(panel_w * 0.18, 5.0))
    hinge_arm_transition_r = min(max(hinge_arm_width * 0.32, 1.0), 2.2)
    # Długość dwóch wąskich ramion od osi ucha do początku grubego korpusu.
    hinge_arm_reach = hinge_axis_drop_y + hinge_arm_recess

    # A50H14 — oś ucha klapki jest niezależna od grubości przedniej ramki.
    # W H13 środek ucha był zawsze na ear_d/2, więc ukryta tuleja LID wchodziła
    # w pełną przednią skórkę klapki i wymuszała klinowanie. Dla FLUSH obniżamy
    # oś tak, aby górna krawędź cylindra została pod tylną stroną frontowej skórki
    # z jawnie zadanym luzem ruchowym. Front nadal licuje dokładnie z LID.
    if lid_integration_mode == "flush":
        # Z84: pełne ukrycie zawiasu H8. Z83 schował cylindry 0.05 mm pod
        # licem, ale przy otwartej klapce nadal było widać dwa boczne uszy
        # przez cylindryczne kieszenie wycięte aż do górnej powierzchni LID.
        # Oś opuszczamy głębiej: nad całym uchem zostaje 0.50 mm materiału.
        # Osobny cut niżej zostawia 0.30-mm ciągłą skórę LID oraz 0.20 mm
        # luzu FDM nad obracającym się uchem.
        hidden_hinge_top_clearance = 0.50
        hidden_hinge_cover_skin = 0.30
        panel_ear_axis_local_z = panel_total_th - ear_d / 2.0 - hidden_hinge_top_clearance
    else:
        panel_ear_axis_local_z = ear_d / 2.0
    panel_print_lift = max(
        retainer_boss_height if retainer_enabled else 0.0,
        max(ear_d / 2.0 - panel_ear_axis_local_z, 0.0),
    )

    # A50H13: mechanika zawiasu po realnym wydruku. Wszystkie człony korzystają
    # z jednej osi Y/Z, a uszy klapki dostają prawdziwe kieszenie w LID.
    hinge_radial_relief = max(clearance + 0.15, lid_flush_gap if lid_integration_mode == "flush" else clearance + 0.15)
    hinge_axial_relief = max(axial_clearance, 0.35)
    # A50H15S — wynik próby fizycznej H15N:
    # 15° jest zbędne, 40° działało, ale miało za duży luz i pozycja była niepewna.
    # Zostawiamy więc JEDNĄ pozycję roboczą 45° i dociskamy ją DWOMA symetrycznymi
    # wypustkami — po jednej na każdym uchu. W pozycji 45° oba ząbki jednocześnie
    # kasują luz osiowy i stabilizują ramkę TFT.
    detent_ball_r = min(max((ear_d - pin_bore) * 0.24, 0.50), 0.56)
    detent_orbit_r = max(ear_d / 2.0 - 0.20,
                         pin_bore / 2.0 + detent_ball_r + 0.12)
    detent_interference = 0.22
    detent_protrusion = hinge_axial_relief + detent_interference
    detent_pocket_depth = 0.38
    detent_pocket_d = 1.12
    detent_relief_d = 1.18
    pin_access_bore_d = pin_bore + hinge_pin_access_extra
    pin_head_d = pin_d + 2.2
    pin_head_h = max(1.0, pin_d * 0.45)
    pin_head_recess_d = pin_head_d + 0.45
    pin_head_recess_depth = max(pin_head_h + 0.35, 1.35)

    # Dla H8 pin wsuwamy od zewnętrznej ścianki LID aż do przeciwnego ucha.
    # Dla H7/A50B zachowujemy krótki pin zawiasu, bo oś leży nad dachem i jest dostępna.
    short_pin_len = max(2.0 * panel_ear_x + ear_w + 1.6, base_barrel_w + 2.0 * ear_w + 1.2)
    if lid_integration_mode == "flush":
        if hinge_pin_entry_side == "left":
            pin_entry_surface_x = -case_w / 2.0
            pin_far_x = center_x + panel_ear_x + ear_w / 2.0 - 0.15
            pin_len = max(pin_far_x - pin_entry_surface_x, short_pin_len)
            pin_access_near_x = center_x - panel_ear_x - ear_w / 2.0 + 0.8
        else:
            pin_entry_surface_x = case_w / 2.0
            pin_far_x = center_x - panel_ear_x - ear_w / 2.0 + 0.15
            pin_len = max(pin_entry_surface_x - pin_far_x, short_pin_len)
            pin_access_near_x = center_x + panel_ear_x + ear_w / 2.0 - 0.8
    else:
        pin_entry_surface_x = (case_w / 2.0 if hinge_pin_entry_side != "left" else -case_w / 2.0)
        pin_access_near_x = (center_x + panel_ear_x + ear_w / 2.0 if hinge_pin_entry_side != "left" else center_x - panel_ear_x - ear_w / 2.0)
        pin_far_x = 0.0
        pin_len = short_pin_len

    # A50H9 / A50B: osobna baza zawiasu montowana na dachu LID.
    # Zachowujemy nowoczesny, dzielony barrel z kanałem przewodu A50F/G,
    # ale zewnętrzna mechanika i dwa otwory montażowe odpowiadają idei A50B.
    separate_base_w = panel_w + max(8.0, support_w * 2.0)
    separate_base_d = max(8.0, ear_d + 2.5)
    separate_base_th = max(2.0, panel_face_th)
    separate_mount_spacing = max(separate_base_w - 12.0, 10.0)
    separate_axis_z = separate_base_th + ear_d / 2.0 - 0.20
    print_gap = 12.0

    # Z78: ramka dociskowa wraca do niezależnego obrysu mechanicznego Z64.
    # Nie jest wymuszona ani na wymiar klapki, ani na wymiar kuwety 0°.
    retainer_outer_w = max(pocket_w + 2.0 * (retainer_boss_d + 1.0), 2.0 * (retainer_boss_x + retainer_boss_d / 2.0))
    retainer_outer_h = max(pocket_h + 2.0 * (retainer_boss_d + 1.0), 2.0 * (retainer_boss_y + retainer_boss_d / 2.0))
    retainer_open_w = max(module_w - 2.0 * retainer_overlap, window_w + 1.0)
    retainer_open_h = max(module_h - 2.0 * retainer_overlap, window_h + 1.0)
    retainer_screw_hole_d = retainer_screw_d + retainer_clearance
    retainer_panel_pilot_d = max(retainer_screw_d - 0.35, 1.1)

    # A50H15 — CLEAN FLAP. Wszystkie otwory mocujące TFT są wykonywane WYŁĄCZNIE
    # od tylnej strony klapki i muszą pozostać ślepe. Na zewnętrznym froncie
    # jedynym otworem jest aktywne okno LCD. Zostawiamy jawny zapas pełnego
    # materiału pod powierzchnią frontową również przy nietypowo cienkim panelu.
    front_mount_safety_th = max(1.15, min(front_skin, 1.60))
    mount_blind_depth = min(max(pocket_z_top - 0.55, 1.35), max(panel_total_th - front_mount_safety_th, 0.80), 3.4)
    retainer_pilot_depth = min(max(pocket_z_top - 0.55, 1.35), max(panel_total_th - front_mount_safety_th, 0.80), 3.2)
    retainer_boss_socket_d = retainer_boss_d + max(retainer_clearance, 0.25) * 2.0
    return f"""// ============================================================================
// A50H9 - TFT LID MODE SELECTOR: A50B BASE / CLASSIC ON-LID / FLUSH
// SEPARATE_BASE: osobna przykręcana baza zawiasu jak A50B (z mechaniką TFT A50G).
// CLASSIC: zawias integralny z LID nad dachem jak A50G-H7.
// FLUSH: geometria A50H8, front klapki licuje się z zewnętrzną powierzchnią LID.
// ============================================================================
tilting_tft_lid_enabled = {enabled_scad};
tilting_display_angle = {angle:.5f};
tilting_panel_w = {panel_w:.5f};
tilting_panel_h = {panel_h:.5f};
// Z69: resolved_panel_w/h pochodzą z tego samego kontraktu, który rysuje 2D.
tilting_panel_resolved_source_w = {resolved_panel_w:.5f};
tilting_panel_resolved_source_h = {resolved_panel_h:.5f};
tilting_window_w = {window_w:.5f};
tilting_window_h = {window_h:.5f};
tilting_module_w = {module_w:.5f};
tilting_module_h = {module_h:.5f};
tilting_module_depth = {module_depth:.5f};
tilting_pocket_w = {pocket_w:.5f};
tilting_pocket_h = {pocket_h:.5f};
tilting_zero_pocket_outer_w_target = {receiver_target_outer_w:.5f};
tilting_zero_pocket_outer_h_target = {receiver_target_outer_h:.5f};
tilting_zero_pocket_wall = {receiver_wall:.5f};
tilting_zero_pocket_enabled = {str(receiver_enabled).lower()};
tilting_zero_pocket_center_x = {receiver_center_x:.5f};
tilting_zero_pocket_center_y = {receiver_center_y:.5f};
tilting_zero_pocket_depth = {receiver_depth:.5f};
tilting_zero_pocket_floor_th = {receiver_floor_th:.5f};
tilting_zero_pocket_top_gap = {receiver_top_gap:.5f};
lid_inside_usb_pocket_enabled = {str(usb_inside_enabled).lower()};
lid_inside_usb_x = {usb_inside_x:.5f};
lid_inside_usb_back_y = {usb_inside_back_y:.5f};
lid_inside_usb_host_back_y = {usb_host_back_inner_y:.5f};
lid_inside_usb_host_back_anchor_y = {usb_host_back_anchor_y:.5f};
lid_inside_usb_host_side_sign = {usb_host_side_sign:.1f};
lid_inside_usb_host_side_x = {usb_host_side_inner_x:.5f};
lid_inside_usb_inner_w = {usb_inside_inner_w:.5f};
lid_inside_usb_inner_h = {usb_inside_inner_h:.5f};
lid_inside_usb_depth = {usb_inside_depth:.5f};
lid_inside_usb_z_from_roof = {usb_inside_z_from_roof:.5f};
lid_inside_usb_wall = {usb_inside_wall:.5f};
lid_inside_usb_floor_th = {usb_inside_floor_th:.5f};
lid_inside_usb_wire_w = {usb_inside_wire_w:.5f};
lid_inside_usb_wire_h = {usb_inside_wire_h:.5f};
tilting_panel_face_th = {panel_face_th:.5f};
tilting_panel_total_th = {panel_total_th:.5f};
tilting_front_skin = {front_skin:.5f};
tilting_pocket_z_top = {pocket_z_top:.5f};
tilting_support_w = {support_w:.5f};
tilting_hinge_pin_d = {pin_d:.5f};
tilting_hinge_clearance = {clearance:.5f};
tilting_hinge_bore_d = {pin_bore:.5f};
tilting_ear_d = {ear_d:.5f};
tilting_ear_w = {ear_w:.5f};
tilting_panel_ear_x = {panel_ear_x:.5f};
tilting_hinge_axis_drop_y = {hinge_axis_drop_y:.5f};
tilting_panel_ear_y = {panel_ear_y:.5f};
tilting_panel_ear_axis_z = {panel_ear_axis_local_z:.5f};
tilting_hidden_hinge_cover_skin = {hidden_hinge_cover_skin if lid_integration_mode == "flush" else 0.0:.5f};
tilting_panel_print_lift = {panel_print_lift:.5f};
tilting_base_barrel_w = {base_barrel_w:.5f};
tilting_base_side_barrel_w = {base_side_barrel_w:.5f};
tilting_base_side_barrel_x = {base_side_barrel_x:.5f};
tilting_cable_hinge_gap = {cable_hinge_gap:.5f};
tilting_hinge_y = {hinge_y:.5f};
tilting_center_x = {center_x:.5f};
tilting_center_y = {center_y:.5f};
tilting_pedestal_d = {pedestal_d:.5f};
tilting_cable_slot_w = {cable_w:.5f};
tilting_cable_slot_h = {cable_h:.5f};
tilting_cable_channel_depth = {cable_channel_depth:.5f};
tilting_cable_channel_len = {cable_channel_len:.5f};
tilting_lock_notch = {lock_notch};
tilting_tft_posts_enabled = {posts_enabled};
tilting_tft_screw_spacing_x = {screw_spacing_x:.5f};
tilting_tft_screw_spacing_y = {screw_spacing_y:.5f};
tilting_tft_post_d = {post_d:.5f};
tilting_tft_screw_d = {screw_d:.5f};
tilting_tft_post_h = {post_h:.5f};
tilting_front_mount_safety_th = {front_mount_safety_th:.5f};
tilting_mount_blind_depth = {mount_blind_depth:.5f};
tilting_tft_retainer_enabled = {str(retainer_enabled).lower()};
tilting_tft_mount_mode = "{actual_mount_mode}";
tilting_retainer_th = {retainer_th:.5f};
tilting_retainer_screw_d = {retainer_screw_d:.5f};
tilting_retainer_screw_hole_d = {retainer_screw_hole_d:.5f};
tilting_retainer_panel_pilot_d = {retainer_panel_pilot_d:.5f};
tilting_retainer_pilot_depth = {retainer_pilot_depth:.5f};
tilting_retainer_overlap = {retainer_overlap:.5f};
tilting_retainer_boss_d = {retainer_boss_d:.5f};
tilting_retainer_boss_x = {retainer_boss_x:.5f};
tilting_retainer_boss_y = {retainer_boss_y:.5f};
tilting_retainer_outer_w = {retainer_outer_w:.5f};
tilting_retainer_outer_h = {retainer_outer_h:.5f};
tilting_retainer_open_w = {retainer_open_w:.5f};
tilting_retainer_open_h = {retainer_open_h:.5f};
tilting_pcb_clearance = {pocket_clearance:.5f};
tilting_locator_enabled = {str(locator_enabled).lower()};
tilting_locator_clearance = {locator_clearance:.5f};
tilting_locator_inset = {locator_inset:.5f};
tilting_locator_height = {locator_height:.5f};
tilting_locator_pad_len = {locator_pad_len:.5f};
tilting_strain_relief_enabled = {str(strain_relief_enabled).lower()};
tilting_strain_relief_offset = {strain_relief_offset:.5f};
tilting_retainer_boss_height = {retainer_boss_height:.5f};
tilting_retainer_boss_socket_d = {retainer_boss_socket_d:.5f};
tilting_lid_integration_mode = "{lid_integration_mode}";
tilting_lid_separate_base_mode = (tilting_lid_integration_mode == "separate_base");
tilting_lid_flush_mode = (tilting_lid_integration_mode == "flush");
tilting_lid_flush_gap = {lid_flush_gap:.5f};
tilting_hinge_motion_clearance = {hinge_motion_clearance:.5f};
tilting_hinge_arm_recess = {hinge_arm_recess:.5f};
tilting_hinge_arm_reach = {hinge_arm_reach:.5f};
tilting_hinge_arm_width = {hinge_arm_width:.5f};
tilting_hinge_arm_transition_r = {hinge_arm_transition_r:.5f};
tilting_hinge_pin_entry_side = "{hinge_pin_entry_side}";
tilting_hinge_pin_entry_left = (tilting_hinge_pin_entry_side == "left");
tilting_hinge_pin_access_extra = {hinge_pin_access_extra:.5f};
tilting_hinge_pin_access_bore_d = {pin_access_bore_d:.5f};
tilting_hinge_radial_relief = {hinge_radial_relief:.5f};
tilting_hinge_axial_relief = {hinge_axial_relief:.5f};
// A50H15S — dwustronna blokada robocza 45° po próbie FDM.
tilting_angle_detent_ball_r = {detent_ball_r:.5f};
tilting_angle_detent_orbit_r = {detent_orbit_r:.5f};
tilting_angle_detent_protrusion = {detent_protrusion:.5f};
tilting_angle_detent_pocket_depth = {detent_pocket_depth:.5f};
tilting_angle_detent_pocket_d = {detent_pocket_d:.5f};
tilting_angle_detent_relief_d = {detent_relief_d:.5f};
tilting_hinge_pin_head_d = {pin_head_d:.5f};
tilting_hinge_pin_head_h = {pin_head_h:.5f};
tilting_hinge_pin_head_recess_d = {pin_head_recess_d:.5f};
tilting_hinge_pin_head_recess_depth = {pin_head_recess_depth:.5f};
tilting_hinge_pin_entry_surface_x = {pin_entry_surface_x:.5f};
tilting_hinge_pin_access_near_x = {pin_access_near_x:.5f};
tilting_separate_base_w = {separate_base_w:.5f};
tilting_separate_base_d = {separate_base_d:.5f};
tilting_separate_base_th = {separate_base_th:.5f};
tilting_separate_mount_spacing = {separate_mount_spacing:.5f};
tilting_separate_axis_z = {separate_axis_z:.5f};
tilting_separate_mount_hole_d = {mount_d:.5f};
tilting_hinge_pin_len = {pin_len:.5f};

module a50c_round_rect_2d(w,h,r) {{
    rr = min(max(r,0.01), min(w,h)/2);
    hull() {{
        for (x=[-w/2+rr, w/2-rr])
            for (y=[-h/2+rr, h/2-rr])
                translate([x,y]) circle(r=rr,$fn=36);
    }}
}}

module a50c_hinge_ear(x_pos, y_pos, width, outside_d, bore_d) {{
    translate([x_pos,y_pos,tilting_panel_ear_axis_z])
        rotate([0,90,0])
            difference() {{
                cylinder(h=width,d=outside_d,center=true,$fn=48);
                cylinder(h=width+0.8,d=bore_d,center=true,$fn=40);
            }}
}}

function tilting_tft_closed_bottom_z(roof_th) = roof_th - tilting_panel_total_th;
function tilting_tft_hinge_axis_z(roof_th) = tilting_lid_flush_mode
    ? tilting_tft_closed_bottom_z(roof_th) + tilting_panel_ear_axis_z
    : (tilting_lid_separate_base_mode
        ? roof_th + tilting_separate_axis_z
        : roof_th + tilting_panel_ear_axis_z);

module a50h14_flap_outline_2d() {{
    // H14: klapka jak w referencji użytkownika — szeroka rama kończy się PRZED
    // osią, a dwa wąskie ramiona schodzą do lewego/prawego ucha.
    if (tilting_lid_flush_mode) {{
        body_h = tilting_panel_h - tilting_hinge_arm_recess;
        union() {{
            translate([0,tilting_hinge_arm_recess/2])
                a50c_round_rect_2d(tilting_panel_w,body_h,2.3);
            for (sx=[-1,1])
                hull() {{
                    translate([sx*tilting_panel_ear_x,-tilting_panel_h/2 + tilting_hinge_arm_recess - tilting_hinge_arm_transition_r])
                        circle(r=tilting_hinge_arm_width/2,$fn=32);
                    translate([sx*tilting_panel_ear_x,tilting_panel_ear_y + tilting_hinge_arm_width*0.18])
                        circle(r=tilting_hinge_arm_width/2,$fn=32);
                }}
        }}
    }} else
        a50c_round_rect_2d(tilting_panel_w,tilting_panel_h,2.3);
}}

module a50h14_hinge_arm_motion_relief_cut(roof_th=lid_th) {{
    // Rzeczywista obwiednia ruchu dwóch ramion 0..105°. Jest wycinana WYŁĄCZNIE
    // lokalnie przy zawiasie. Dzięki próbkowaniu kąta nie zakładamy, że klapka
    // porusza się tylko w pozycji zamkniętej.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        axis_z = tilting_tft_hinge_axis_z(roof_th);
        local_z = tilting_pocket_z_top/2 - tilting_panel_ear_axis_z;
        // A50H15Z23: gniazdo jest pojedynczym negatywem PRAWDZIWEGO profilu
        // ramienia w pozycji ZŁOŻONEJ 0°. Nie tworzymy obwiedni 0..45°:
        // rozszerzała ona gniazdo i dawała przekrój inny niż wypust.
        // Z85: samo gniazdo nie może już przebijać zewnętrznej skóry LID.
        // Zostawiamy ciągłą pokrywę o grubości tilting_hidden_hinge_cover_skin
        // i ograniczamy relief od góry lokalnym clip-boxem.
        arm_y_top = -tilting_panel_h/2
                    + tilting_hinge_arm_recess
                    - tilting_hinge_arm_transition_r
                    - tilting_panel_ear_y;
        arm_y_axis = tilting_hinge_arm_width*0.18;
        arm_relief_top = roof_th - tilting_hidden_hinge_cover_skin;
        arm_relief_bottom = axis_z - tilting_ear_d/2 - 0.25;
        arm_relief_h = max(arm_relief_top - arm_relief_bottom, 0.20);
        arm_relief_y_span = abs(arm_y_axis - arm_y_top) + tilting_hinge_arm_width + 2*tilting_hinge_motion_clearance + 0.80;
        arm_relief_y_center = (arm_y_axis + arm_y_top)/2;
        for (sx=[-1,1])
            intersection() {{
                translate([tilting_center_x,tilting_hinge_y,axis_z])
                    translate([0,0,local_z])
                        linear_extrude(
                            height=tilting_pocket_z_top
                                   + 2*tilting_hinge_motion_clearance,
                            center=true
                        )
                            offset(delta=tilting_hinge_motion_clearance)
                                hull() {{
                                    translate([sx*tilting_panel_ear_x,arm_y_top])
                                        circle(r=tilting_hinge_arm_width/2,$fn=32);
                                    translate([sx*tilting_panel_ear_x,arm_y_axis])
                                        circle(r=tilting_hinge_arm_width/2,$fn=32);
                                }}
                translate([tilting_center_x + sx*tilting_panel_ear_x,
                           tilting_hinge_y + arm_relief_y_center,
                           (arm_relief_bottom + arm_relief_top)/2])
                    cube([tilting_hinge_arm_width + 2*tilting_hinge_motion_clearance + 0.80,
                          arm_relief_y_span,
                          arm_relief_h], center=true);
            }}
    }}
}}

module a50h14_front_edge_motion_relief_cut(roof_th=lid_th) {{
    // Z88: uproszczona, wypukła obwiednia ruchu frontowej krawędzi.
    // H14/H15 używał 10 osobnych próbek 0..45°, a każda była intersection().
    // W złożonym LID OpenSCAD 2021.01 mnożył te gałęzie podczas CSG
    // normalization i przekraczał nawet 600000 elementów. Dwa skrajne
    // położenia połączone hull() obejmują cały wymagany tor ruchu,
    // a jeden clip-box zachowuje nieprzerwaną zewnętrzną skórę LID.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        axis_z = tilting_tft_hinge_axis_z(roof_th);
        edge_local_z = tilting_pocket_z_top + tilting_front_skin/2 - tilting_panel_ear_axis_z;
        edge_depth = max(tilting_hinge_arm_recess, roof_th + tilting_hinge_motion_clearance);
        edge_relief_top = roof_th - tilting_hidden_hinge_cover_skin;
        edge_relief_bottom = axis_z - tilting_ear_d/2 - 0.25;
        edge_relief_h = max(edge_relief_top - edge_relief_bottom, 0.20);
        intersection() {{
            hull() {{
                for (aa=[0,45])
                    translate([tilting_center_x,tilting_hinge_y,axis_z])
                        rotate([aa,0,0])
                            translate([0,tilting_hinge_axis_drop_y + edge_depth/2,edge_local_z])
                                cube([tilting_panel_w + 2*tilting_lid_flush_gap,
                                      edge_depth + 2*tilting_hinge_motion_clearance,
                                      tilting_front_skin + 2*tilting_hinge_motion_clearance],center=true);
            }}
            translate([tilting_center_x,
                       tilting_hinge_y + tilting_hinge_axis_drop_y + edge_depth/2,
                       (edge_relief_bottom + edge_relief_top)/2])
                cube([tilting_panel_w + 2*tilting_lid_flush_gap + 1.20,
                      edge_depth + 2*tilting_hinge_motion_clearance + 1.20,
                      edge_relief_h], center=true);
        }}
    }}
}}

// A50H15S: celowo NIE wycinamy już środkowego materiału między tulejami.
// Użytkownik chce ciągły zawias bez środkowej dziury, więc helper H15C został wyłączony.

module tilting_tft_panel_angle_detent_bump() {{
    // A50H15S — dwa symetryczne ząbki, po jednym na każdym uchu.
    // W 45° oba wchodzą jednocześnie w gniazda i kasują odczuwalny luz ramki.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode && tilting_lock_notch) {{
        for (sx=[-1,1]) {{
            // Wewnętrzna powierzchnia ucha: lewa patrzy w +X, prawa w -X.
            x_face = sx*(tilting_panel_ear_x - tilting_ear_w/2);
            inward = -sx;
            x_center = x_face + inward*(tilting_angle_detent_protrusion - tilting_angle_detent_ball_r);
            translate([x_center,
                       tilting_panel_ear_y,
                       tilting_panel_ear_axis_z + tilting_angle_detent_orbit_r])
                sphere(r=tilting_angle_detent_ball_r,$fn=36);
        }}
    }}
}}

module tilting_tft_lid_angle_detent_pocket_at(roof_th=lid_th, a=45, relief=false) {{
    // Małe osiowe gniazdo w obu końcach barrela. Otwór jest znacznie mniejszy
    // od dawnych sferycznych kieszeni, więc sąsiednie skoki nie łączą się w rowek.
    r = tilting_angle_detent_orbit_r;
    y_det = tilting_hinge_y - r*sin(a);
    z_det = tilting_tft_hinge_axis_z(roof_th) + r*cos(a);
    dimple_d = relief ? tilting_angle_detent_relief_d : tilting_angle_detent_pocket_d;
    dimple_depth = relief ? tilting_angle_detent_pocket_depth + 0.10 : tilting_angle_detent_pocket_depth;
    for (sx=[-1,1]) {{
        x_face = tilting_center_x + sx*tilting_base_barrel_w/2;
        inward = -sx;
        x_center = x_face + inward*dimple_depth/2;
        translate([x_center,y_det,z_det])
            rotate([0,90,0])
                cylinder(h=dimple_depth+0.12,d=dimple_d,center=true,$fn=30);
    }}
}}

module tilting_tft_lid_angle_detent_pocket_cut(roof_th=lid_th) {{
    // 0° ustalają stopery. Jedyna pozycja robocza po teście fizycznym: 45°.
    // Dwa gniazda (LEFT/RIGHT) działają równocześnie.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode && tilting_lock_notch) {{
        tilting_tft_lid_angle_detent_pocket_at(roof_th, 0, true);
        tilting_tft_lid_angle_detent_pocket_at(roof_th, 45, false);
    }}
}}

module tilting_tft_lid_lift_notch_cut(roof_th=lid_th) {{
    // A50H15S — chwyt palcem / paznokciem po stronie PRZECIWNEJ do zawiasu.
    // Wycięcie łączy się z otworem klapki i nie narusza stoperów ani kieszeni TFT.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        opening_h = tilting_panel_h + 2*tilting_lid_flush_gap;
        notch_w = min(max(tilting_panel_w*0.22,10.0),16.0);
        notch_d = 3.0;
        edge_y = tilting_center_y + opening_h/2;
        translate([tilting_center_x,edge_y + notch_d/2 - 0.55,-0.60])
            linear_extrude(height=roof_th+1.20)
                a50c_round_rect_2d(notch_w,notch_d+1.10,min(1.5,notch_d/2));
    }}
}}

module tilting_tft_lid_flap_opening_cut(roof_th=lid_th) {{
    // A50H13: wycięcie H8 obejmuje nie tylko prostokątną klapkę, ale także
    // FIZYCZNE KIESZENIE na oba cylindryczne uszy zawiasu klapki. W H12 uszy
    // opierały się o dach LID i nie mogły zejść na wspólną oś tulei.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        // Widoczny front H14 pozostaje pełną prostokątną ramką jak w referencji.
        // Cofnięcie dotyczy grubego korpusu OD TYŁU, nie zewnętrznej skórki.
        translate([tilting_center_x, tilting_center_y, (roof_th-tilting_panel_total_th)/2])
            linear_extrude(height=roof_th+tilting_panel_total_th+8.0, center=true)
                a50c_round_rect_2d(
                    tilting_panel_w + 2*tilting_lid_flush_gap,
                    tilting_panel_h + 2*tilting_lid_flush_gap,
                    2.3 + tilting_lid_flush_gap
                );

        // Z84: kieszenie uszu są całkowicie ukryte POD skórą LID.
        // Z83 odejmował pełny cylinder aż do góry i dwa boczne gniazda były
        // widoczne z zewnątrz przy otwartej klapce. Teraz cylindryczny cut
        // jest przycięty od góry; zostaje ciągła skóra o grubości
        // tilting_hidden_hinge_cover_skin. Wąskie ramiona klapki nadal mają
        // własne szczeliny ruchowe z a50h14_hinge_arm_motion_relief_cut().
        for (sx=[-1,1]) {{
            ear_cut_d = tilting_ear_d + 2*tilting_hinge_radial_relief;
            ear_cut_top = roof_th - tilting_hidden_hinge_cover_skin;
            ear_cut_bottom = tilting_tft_hinge_axis_z(roof_th) - ear_cut_d/2 - 0.25;
            ear_cut_h = max(ear_cut_top-ear_cut_bottom,0.20);
            intersection() {{
                translate([tilting_center_x + sx*tilting_panel_ear_x,
                           tilting_hinge_y,
                           tilting_tft_hinge_axis_z(roof_th)])
                    rotate([0,90,0])
                        cylinder(h=tilting_ear_w + 2*tilting_hinge_axial_relief,
                                 d=ear_cut_d,center=true,$fn=56);
                translate([tilting_center_x + sx*tilting_panel_ear_x,
                           tilting_hinge_y,
                           (ear_cut_bottom+ear_cut_top)/2])
                    cube([tilting_ear_w + 2*tilting_hinge_axial_relief + 0.4,
                          ear_cut_d + 0.4,
                          ear_cut_h],center=true);
            }}
        }}

        // H14: dodatkowe podcięcia biorą pod uwagę CAŁĄ trajektorię dwóch
        // ramion oraz cienkiej, pełnej krawędzi frontowej. Gruby tył jest cofnięty.
        a50h14_hinge_arm_motion_relief_cut(roof_th);
        a50h14_front_edge_motion_relief_cut(roof_th);
    }}
}}

module tilting_tft_lid_front_corner_guard_solid(roof_th=lid_th) {{
    // A50H15Z7: obwiednie ruchu H14 potrafiły wyjść poza prawidłowy obrys
    // okna przy dwóch narożach od strony OSI ZAWIASU (LEFT/RIGHT), tworząc
    // widoczne przebicia. Odbudowujemy tylko lokalny fragment dachu,
    // po czym ponownie odejmujemy nominalne, zaokrąglone okno klapki.
    // Nie zmieniamy światła klapki, chwytu ani strefy zawiasu.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        opening_w = tilting_panel_w + 2*tilting_lid_flush_gap;
        opening_h = tilting_panel_h + 2*tilting_lid_flush_gap;
        // Oś leży przy ujemnej krawędzi Y panelu (tilting_hinge_y=-12.8
        // w projekcie TEST3). Poprzednia próba używała przeciwległej krawędzi.
        edge_y = tilting_center_y - opening_h/2;
        // Z7 używał zbyt małych pól 3.2 x 4.2 mm: zamykał środek
        // przebicia, ale jego skrajne trójkątne fragmenty pozostawały widoczne.
        // Z8 odbudowuje pełną strefę narożnika. Nominalne okno jest odejmowane
        // poniżej, więc większy guard nie zmniejsza światła klapki.
        guard_w = 12.00;
        guard_d = 10.00;
        difference() {{
            intersection() {{
                // Z12: cztery narożniki, niezależnie od orientacji podglądu.
                union() {{
                    for (sx=[-1,1])
                        for (sy=[-1,1])
                            translate([
                                tilting_center_x + sx*(opening_w/2),
                                tilting_center_y + sy*(opening_h/2),
                                roof_th/2
                            ])
                                cube([guard_w,guard_d,roof_th],center=true);
                }}
                // Z13: pola naprawcze nie mogą wystawać poza obrys LID.
                case_box(case_w,case_l,roof_th,corner_r);
            }}

            translate([tilting_center_x,tilting_center_y,roof_th/2])
                linear_extrude(height=roof_th+0.40,center=true)
                    a50c_round_rect_2d(
                        opening_w,
                        opening_h,
                        2.3 + tilting_lid_flush_gap
                    );
        }}
    }}
}}

module tilting_tft_lid_zero_pocket_solid(roof_th=lid_th) {{
    // A50H15S — po teście fizycznym H15N kieszeń była za mała: po otwarciu
    // klapki było widać elektronikę wnętrza. Teraz kuweta ma większy obrys
    // OSŁONOWY, prawie do obrysu klapki, ale jest ograniczona przed rantem LID.
    // Dzięki temu zasłania wnętrze bez ponownego blokowania BODY.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode && tilting_zero_pocket_enabled) {{
        wall = tilting_zero_pocket_wall;
        floor_th = tilting_zero_pocket_floor_th;
        receiver_clearance = 0.40;
        receiver_vertical_gap = tilting_zero_pocket_top_gap;

        // Wymiar minimalny nadal wynika z realnego TFT, ale obrys zewnętrzny
        // rozszerzamy do wyliczonego wcześniej bezpiecznego targetu osłonowego.
        min_inner_w = tilting_pocket_w + 2*receiver_clearance;
        min_inner_h = tilting_pocket_h + 2*receiver_clearance;
        outer_w = max(tilting_zero_pocket_outer_w_target, 2*wall + 1.0);
        outer_h = max(tilting_zero_pocket_outer_h_target, 2*wall + 1.0);
        inner_w = outer_w - 2*wall;
        inner_h = outer_h - 2*wall;

        closed_bottom = tilting_tft_closed_bottom_z(roof_th);
        panel_drop = max(-closed_bottom,0);
        retainer_drop = tilting_tft_retainer_enabled
            ? (tilting_retainer_th + tilting_retainer_boss_height + 0.80)
            : 0.80;
        pocket_depth = tilting_zero_pocket_depth;
        pocket_bottom = -pocket_depth;
        // Górna krawędź kieszeni MUSI być pod zamkniętą klapką. H15I/H15H
        // prowadziły ściany aż pod dach, przez co w pozycji 0° wchodziły w ramkę.
        // Teraz cała kuweta zaczyna się poniżej spodu klapki z jawnym luzem FDM.
        pocket_top = closed_bottom - receiver_vertical_gap;
        pocket_hz = max(pocket_top-pocket_bottom,0.80);
        pocket_z = pocket_bottom + pocket_hz/2;

        // A50H15S — test fizyczny: kieszeń H15N odłączyła się od LID podczas
        // odklejania wydruku. Nie opieramy jej już na cienkich 0.9 mm mostkach.
        // Budujemy trzy MOCNE połączenia LEFT + RIGHT + FRONT:
        // 1) poziomy most 1.8 mm pod klapką,
        // 2) pionowa kotwa wchodząca w pełny dach LID tuż poza otworem klapki.
        // BACK pozostaje celowo nietknięty — zero pogrubienia od strony zawiasu.
        fusion_th = 1.80;
        fusion_top = pocket_top - 0.55;
        fusion_z = fusion_top - fusion_th/2;
        pocket_outer_x = outer_w/2;
        pocket_outer_y = outer_h/2;
        opening_x = tilting_panel_w/2 + tilting_lid_flush_gap;
        opening_front_y = tilting_center_y + tilting_panel_h/2 + tilting_lid_flush_gap;
        roof_anchor_top = min(max(roof_th*0.55,0.65),1.20);
        anchor_bottom = fusion_top - 0.20;
        anchor_h = max(roof_anchor_top-anchor_bottom,1.20);
        anchor_z = anchor_bottom + anchor_h/2;
        anchor_wall = 1.60;

        // LEFT / RIGHT — A50H15S: po teście fizycznym użytkownik chce PEŁNE
        // zespolenie kieszeni z LID po całej długości obu boków, a nie krótkie łapki.
        // Robimy więc ciągły poziomy most od ściany kieszeni do krawędzi otworu
        // oraz ciągłą pionową kotwę w dach LID na całej długości kieszeni.
        side_span = max(outer_h-0.40,8.0);
        side_y = tilting_zero_pocket_center_y;
        side_anchor_span = max(outer_h-0.80,8.0);
        side_anchor_bottom = pocket_top - 0.25;
        side_anchor_h = max(roof_anchor_top-side_anchor_bottom,1.20);
        side_anchor_z = side_anchor_bottom + side_anchor_h/2;
        for (sx=[-1,1]) {{
            pocket_edge_x = tilting_zero_pocket_center_x + sx*pocket_outer_x;
            opening_edge_x = tilting_center_x + sx*opening_x;
            side_bridge_len = max(abs(opening_edge_x-pocket_edge_x)+0.45,1.40);
            side_bridge_x = (opening_edge_x+pocket_edge_x)/2;
            translate([side_bridge_x,
                       side_y,
                       fusion_z])
                cube([side_bridge_len,side_span,fusion_th],center=true);
            // Kotwa leży tuż ZA krawędzią otworu klapki, po stronie pełnego dachu,
            // ale nie dochodzi do rantu LID i nie pogrubia strony BACK.
            translate([tilting_center_x + sx*(opening_x + anchor_wall/2 - 0.12),
                       side_y,
                       side_anchor_z])
                cube([anchor_wall,side_anchor_span,side_anchor_h],center=true);
        }}

        // FRONT — dwa mocne segmenty, środek wolny dla chwytu do podnoszenia.
        lift_gap = min(max(tilting_panel_w*0.22,10.0),16.0) + 2.4;
        front_seg_w = max((outer_w-lift_gap)/2,4.0);
        front_anchor_y = opening_front_y + 0.85;
        pocket_front_y = tilting_zero_pocket_center_y + pocket_outer_y;
        front_bridge_len = max(abs(front_anchor_y-pocket_front_y)+0.80,1.80);
        front_bridge_y = (front_anchor_y+pocket_front_y)/2;
        for (sx=[-1,1]) {{
            translate([tilting_zero_pocket_center_x + sx*(lift_gap/2 + front_seg_w/2),
                       front_bridge_y,
                       fusion_z])
                cube([front_seg_w,front_bridge_len,fusion_th],center=true);
            translate([tilting_center_x + sx*(lift_gap/2 + front_seg_w/2),
                       front_anchor_y,
                       anchor_z])
                cube([front_seg_w,anchor_wall,anchor_h],center=true);
        }}

        // BACK: bez mostu i bez pionowej kotwy. Nie zwiększamy grubości tylnej
        // części LID — dokładnie ten błąd wcześniej blokował domknięcie BODY/LID.

        // DNO — pełne pod całym modułem TFT. Tylko przy zawiasie jest przepust kabla.
        difference() {{
            translate([tilting_zero_pocket_center_x,tilting_zero_pocket_center_y,pocket_bottom-floor_th/2])
                cube([outer_w,outer_h,floor_th],center=true);
            cable_floor_len = max(wall*3.0, tilting_cable_slot_h + 3.0);
            translate([tilting_zero_pocket_center_x,
                       tilting_zero_pocket_center_y-inner_h/2 + cable_floor_len/2,
                       pocket_bottom-floor_th/2])
                cube([tilting_cable_slot_w+1.2,cable_floor_len+0.4,floor_th+0.6],center=true);
        }}

        // LEFT / RIGHT.
        for (sx=[-1,1])
            translate([tilting_zero_pocket_center_x + sx*(inner_w/2 + wall/2),
                       tilting_zero_pocket_center_y,
                       pocket_z])
                cube([wall,inner_h,pocket_hz],center=true);

        // FRONT — pełna ścianka. Wycięcie do podnoszenia klapki jest dalej,
        // przy obrysie samego panelu, więc nie trzeba już rozcinać kieszeni.
        translate([tilting_zero_pocket_center_x,
                   tilting_zero_pocket_center_y + inner_h/2 + wall/2,
                   pocket_z])
            cube([outer_w,wall,pocket_hz],center=true);

        // TYŁ / ZAWIAS — pełna ścianka z jednym przepustem kabla.
        // Ramiona zawiasu są poza rzeczywistym obrysem TFT, więc nie wymagają
        // dodatkowych dużych wycięć jak w H15H.
        cable_gap = max(tilting_cable_slot_w + 1.2, 5.0);
        rear_bottom = pocket_bottom;
        rear_top = min(pocket_top,
                       tilting_tft_hinge_axis_z(roof_th) - tilting_hinge_pin_access_bore_d/2 - 0.20);
        rear_h = max(rear_top-rear_bottom,0.80);
        rear_z = rear_bottom + rear_h/2;
        difference() {{
            translate([tilting_zero_pocket_center_x,
                       tilting_zero_pocket_center_y - inner_h/2 - wall/2,
                       rear_z])
                cube([outer_w,wall,rear_h],center=true);
            translate([tilting_zero_pocket_center_x,
                       tilting_zero_pocket_center_y - inner_h/2 - wall/2,
                       rear_z])
                cube([cable_gap,wall+0.8,rear_h+0.8],center=true);
        }}
    }}
}}

module lid_inside_usb_pocket_cut(roof_th=lid_th) {{
    // Z64: rzeczywista otwarta od góry wnęka USB-C, zgodna z zatwierdzonym Z46.
    // Parametry definiują światło wnęki: szerokość X, wysokość Z i głębokość Y.
    // Wycinamy WYŁĄCZNIE światło wnęki; dno oraz pełne ściany pozostają poza cutem.
    if (lid_inside_usb_pocket_enabled) {{
        inner_w = lid_inside_usb_inner_w;
        inner_h = lid_inside_usb_inner_h;
        depth = lid_inside_usb_depth;
        floor_th = lid_inside_usb_floor_th;
        cavity_z = -lid_inside_usb_z_from_roof;
        floor_top_z = cavity_z - inner_h/2;
        cavity_top_z = cavity_z + inner_h/2;

        front_inner_y = lid_inside_usb_back_y - depth;
        back_inner_y = lid_inside_usb_back_y;

        // Małe epsilony tylko do pewnego CSG. Nie podcinamy ściany czołowej ani dna.
        eps = 0.08;
        translate([
            lid_inside_usb_x,
            (front_inner_y + back_inner_y)/2,
            (floor_top_z + cavity_top_z)/2 + eps/2
        ]) cube([
            inner_w,
            max(back_inner_y-front_inner_y,0.20) + eps,
            inner_h + eps
        ], center=true);
    }}
}}

module lid_inside_usb_pocket_solid(roof_th=lid_th) {{
    // Z64: pełna kieszeń jak w Z46: dno + dwie pełne ściany boczne +
    // pełna ścianka czołowa. Otwarta jest od GÓRY, nie od FRONT.
    // BACK zapewnia istniejąca wewnętrzna ściana obudowy; elementy lekko w nią wchodzą,
    // żeby po unionie były jedną bryłą.
    if (lid_inside_usb_pocket_enabled) {{
        wall = lid_inside_usb_wall;
        floor_th = lid_inside_usb_floor_th;
        inner_w = lid_inside_usb_inner_w;
        inner_h = lid_inside_usb_inner_h;
        depth = lid_inside_usb_depth;
        outer_w = inner_w + 2*wall;

        cavity_z = -lid_inside_usb_z_from_roof;
        floor_top_z = cavity_z - inner_h/2;
        cavity_top_z = cavity_z + inner_h/2;
        fuse = 0.12;

        // Z46: światło zaczyna się depth przed płaszczyzną BACK.
        front_inner_y = lid_inside_usb_back_y - depth;
        front_outer_y = front_inner_y - wall;
        back_fuse_y = max(lid_inside_usb_back_y + fuse, lid_inside_usb_host_back_y + fuse);

        floor_bottom_z = floor_top_z - floor_th;
        // Z46: dno biegnie również POD ścianką czołową, aż do jej zewnętrznej krawędzi.
        floor_y = (front_outer_y + back_fuse_y)/2;
        floor_depth = back_fuse_y - front_outer_y;
        floor_z = (floor_bottom_z + floor_top_z)/2;

        side_y = (front_inner_y + back_fuse_y)/2;
        side_depth = back_fuse_y - front_inner_y;
        // Pełny profil U: zewnętrzne boki schodzą do spodu półki.
        side_bottom_z = floor_bottom_z;
        side_h = cavity_top_z - side_bottom_z;
        side_z = (side_bottom_z + cavity_top_z)/2;

        front_y = (front_outer_y + front_inner_y)/2;
        front_bottom_z = floor_bottom_z;
        front_h = cavity_top_z - front_bottom_z;
        front_z = (front_bottom_z + cavity_top_z)/2;

        difference() {{
            union() {{
                // Dno / półka kieszeni.
                translate([lid_inside_usb_x, floor_y, floor_z])
                    cube([outer_w, floor_depth, floor_th], center=true);

                // Pełne LEFT / RIGHT — dokładnie do górnej krawędzi wnęki.
                for (sx=[-1,1])
                    translate([
                        lid_inside_usb_x + sx*(inner_w/2 + wall/2),
                        side_y,
                        side_z
                    ]) cube([wall, side_depth, side_h], center=true);

                // Pełna ścianka czołowa od strony FRONT; wnęka jest otwarta od góry.
                translate([lid_inside_usb_x, front_y, front_z])
                    cube([outer_w, wall, front_h], center=true);

                // Z65: cienka kotwa dna do najbliższego narożnika LID.
                pocket_side_x = lid_inside_usb_x + lid_inside_usb_host_side_sign*(inner_w/2 + wall);
                host_side_fuse_x = lid_inside_usb_host_side_x + lid_inside_usb_host_side_sign*0.20;
                anchor_x0 = min(pocket_side_x, host_side_fuse_x);
                anchor_x1 = max(pocket_side_x, host_side_fuse_x);
                anchor_y0 = min(lid_inside_usb_back_y - max(wall,1.40), lid_inside_usb_host_back_anchor_y);
                anchor_y1 = max(lid_inside_usb_back_y + fuse, lid_inside_usb_host_back_anchor_y);
                translate([(anchor_x0+anchor_x1)/2,(anchor_y0+anchor_y1)/2,floor_z])
                    cube([max(anchor_x1-anchor_x0,0.40), max(anchor_y1-anchor_y0,0.80), floor_th], center=true);
            }}

            // Lewy kanał przewodów. Zaokrąglamy przekrój jak w Z46 zamiast
            // prostego prostokątnego podcięcia.
            wire_len = min(max(lid_inside_usb_wire_w, 1.0), max(depth-wall,1.0));
            wire_h = min(max(lid_inside_usb_wire_h, 0.8), inner_h-0.4);
            wire_r = min(wire_h/2, 1.5);
            wire_y0 = front_inner_y + wall;
            wire_y1 = min(wire_y0 + wire_len, lid_inside_usb_back_y - wall);
            wire_cy = (wire_y0 + wire_y1)/2;
            wire_l = max(wire_y1-wire_y0,0.8);
            wire_cz = floor_top_z + max(wire_h/2 + 0.25, 0.8);

            // Capsule w płaszczyźnie Y/Z, przecięta przez lewą ścianę X.
            // Dwie osie cylindrów biegną w X, a hull daje zaokrąglony kanał wzdłuż Y.
            hull() {{
                for (sy=[-1,1])
                    translate([
                        lid_inside_usb_x - inner_w/2 - wall/2,
                        wire_cy + sy*max(wire_l/2-wire_r,0),
                        wire_cz
                    ])
                        rotate([0,90,0])
                            cylinder(h=wall+0.80, r=wire_r, center=true, $fn=24);
            }}
        }}
    }}
}}

module tilting_tft_lid_closed_stops_solid(roof_th=lid_th) {{
    // A50H8: trzy ukryte opory ustalają zamkniętą klapkę dokładnie na poziomie LID.
    // Nie są elementem zawiasu i przejmują nacisk palca na ekran po zamknięciu.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        // A50H15S: test FDM wykazał, że klapka na 0° zatrzymuje się 0.20 mm za wysoko.
        // Obniżamy wyłącznie płaszczyznę wszystkich trzech stoperów o 0.20 mm.
        stop_top = tilting_tft_closed_bottom_z(roof_th) - 0.24;
        stop_h = 1.20;
        stop_in = 1.35;
        stop_span = min(max(tilting_panel_w*0.13,5.0),8.0);
        rib_w = 1.10;
        rib_bottom = stop_top-stop_h;
        rib_h = max(roof_th-rib_bottom,1.5);
        rib_z = rib_bottom + rib_h/2;
        // LEFT / RIGHT — języczek pod spodem panelu + pionowe żebro do dachu.
        for (sx=[-1,1]) {{
            edge_x = tilting_center_x + sx*(tilting_panel_w/2 + tilting_lid_flush_gap);
            translate([edge_x - sx*(stop_in/2-0.25), tilting_center_y, stop_top-stop_h/2])
                cube([stop_in+0.50, stop_span, stop_h],center=true);
            translate([edge_x + sx*rib_w/2, tilting_center_y, rib_z])
                cube([rib_w, stop_span, rib_h],center=true);
        }}
        // FRONT — H15F: centralny stoper kolidowałby z wycięciem palca.
        // Zamiast jednego na środku są dwa mniejsze, symetryczne stopery po bokach.
        edge_y = tilting_center_y + tilting_panel_h/2 + tilting_lid_flush_gap;
        lift_gap = min(max(tilting_panel_w*0.22,10.0),16.0) + 1.0;
        front_stop_span = max(stop_span*0.60,3.2);
        front_stop_x = lift_gap/2 + front_stop_span/2 + 0.8;
        for (sx=[-1,1]) {{
            translate([tilting_center_x + sx*front_stop_x, edge_y-(stop_in/2-0.25), stop_top-stop_h/2])
                cube([front_stop_span, stop_in+0.50, stop_h],center=true);
            translate([tilting_center_x + sx*front_stop_x, edge_y+rib_w/2, rib_z])
                cube([front_stop_span, rib_w, rib_h],center=true);
        }}
    }}
}}

module tilting_tft_lid_hinge_solid(roof_th=lid_th) {{
    if (tilting_tft_lid_enabled && !tilting_lid_separate_base_mode) {{
        if (tilting_lid_flush_mode) {{
            // A50H15S: użytkownik chce prosty, ciągły zawias bez środkowej dziury.
            // Stała część zawiasu ma być jedną ciągłą tuleją/barrelem.
            // Pod nią pozostaje wspólny mostek łączący zawias z LID.
            axis_z = tilting_tft_hinge_axis_z(roof_th);
            // Mostek ma wypełnić wizualną dziurę, ale NIE może wejść w światło osi pinu.
            bridge_bottom_z = axis_z - tilting_ear_d/2;
            bridge_top_z = axis_z - tilting_hinge_pin_access_bore_d/2 - 0.15;
            bridge_h = max(bridge_top_z - bridge_bottom_z, 0.80);
            bridge_z = bridge_bottom_z + bridge_h/2;
            translate([tilting_center_x, tilting_hinge_y - tilting_pedestal_d*0.72, bridge_z])
                cube([2*tilting_base_side_barrel_x + tilting_base_side_barrel_w,
                      tilting_pedestal_d*0.90,
                      bridge_h], center=true);

            // A50H15S: dokładnie według wskazania użytkownika — nie dokładamy
            // kolejnej półki ani pasa nad zawiasem. Wyciągamy ISTNIEJĄCĄ ściankę
            // zawiasu pionowo do góry aż do spodniej/górnej płaszczyzny LID.
            // Używamy tego samego obrysu Y co dotychczasowy mostek, więc nie
            // pogrubiamy części BACK. Kanał osi zostanie wycięty później przez
            // tilting_tft_lid_hinge_bore_cut(), dlatego przelot pręta pozostaje wolny.
            hinge_wall_bottom_z = bridge_bottom_z;
            hinge_wall_top_z = roof_th;
            hinge_wall_h = max(hinge_wall_top_z - hinge_wall_bottom_z, 0.80);
            hinge_wall_z = hinge_wall_bottom_z + hinge_wall_h/2;
            translate([tilting_center_x,
                       tilting_hinge_y - tilting_pedestal_d*0.72,
                       hinge_wall_z])
                cube([2*tilting_base_side_barrel_x + tilting_base_side_barrel_w,
                      tilting_pedestal_d*0.90,
                      hinge_wall_h], center=true);

            // A50H15S: zamykamy mały prostokątny otwór widoczny na środku
            // pomiędzy zawiasami. To NIE jest pogrubienie ściany BACK — jest to
            // lokalny fragment dachu LID przed osią zawiasu, dokładnie w miejscu
            // dawnego przepustu kabla. Kabel korzysta teraz z kieszeni TFT.
            opening_back_y = tilting_center_y - (tilting_panel_h + 2*tilting_lid_flush_gap)/2;
            center_fill_y0 = tilting_hinge_y + tilting_ear_d*0.18;
            center_fill_y1 = opening_back_y - 0.05;
            center_fill_d = max(center_fill_y1-center_fill_y0,0.80);
            center_fill_y = (center_fill_y0+center_fill_y1)/2;
            // Zamykamy tylko górną część dachu. Dolna granica wypełnienia jest
            // nad kanałem osi, dzięki czemu pręt nadal przechodzi przez cały zawias.
            center_fill_bottom_z = max(tilting_tft_hinge_axis_z(roof_th)
                                       + tilting_hinge_pin_access_bore_d/2 + 0.18,
                                       roof_th-1.10);
            center_fill_th = max(roof_th-center_fill_bottom_z,0.45);
            center_fill_z = roof_th-center_fill_th/2;
            translate([tilting_center_x,center_fill_y,center_fill_z])
                cube([max(tilting_cable_hinge_gap,tilting_cable_slot_w+1.0),
                      center_fill_d,
                      center_fill_th],center=true);

            // A50H15S: sam przekrój typu D nie wystarczał — z góry nadal było
            // widać "rynienkę" / cofnięty pas wokół zawiasu. Użytkownik chce, aby
            // cała strefa zawiasu była zlicowana z górą LID. Dlatego wypełniamy
            // pełny pas od tylnej krawędzi otworu klapki do tylnej części barrela,
            // ale wyłącznie wewnątrz dotychczasowego obrysu LID, bez pogrubiania BACK.
            translate([tilting_center_x, tilting_hinge_y, axis_z])
                rotate([0,90,0])
                    cylinder(h=tilting_base_barrel_w,d=tilting_ear_d,center=true,$fn=64);

            // Płaskie domknięcie górnej części samego barrela.
            flat_h = max(roof_th-axis_z,0.20);
            translate([tilting_center_x,
                       tilting_hinge_y,
                       axis_z + flat_h/2])
                cube([tilting_base_barrel_w,
                      tilting_ear_d,
                      flat_h],center=true);

            // Dodatkowy pas zlicowujący całą strefę zawiasu z górą LID.
            // FRONT granica = tylna krawędź otworu klapki; BACK granica = tył barrela.
            // Zostawiamy niewielki margines 0.05 mm, żeby nie naruszyć rantu LID.
            top_strip_y0 = opening_back_y + 0.05;
            top_strip_y1 = tilting_hinge_y + tilting_ear_d/2 - 0.05;
            top_strip_d = max(top_strip_y1 - top_strip_y0, 0.80);
            top_strip_y = (top_strip_y0 + top_strip_y1)/2;
            top_strip_bottom_z = max(tilting_tft_hinge_axis_z(roof_th)
                                     + tilting_hinge_pin_access_bore_d/2 + 0.18,
                                     roof_th - 1.35);
            top_strip_h = max(roof_th - top_strip_bottom_z, 0.50);
            top_strip_z = top_strip_bottom_z + top_strip_h/2;
            translate([tilting_center_x, top_strip_y, top_strip_z])
                cube([tilting_base_barrel_w,
                      top_strip_d,
                      top_strip_h], center=true);

            // A50H15Z16: górne lico środkowej belki kończy się dokładnie na
            // roof_th, czyli na zewnętrznym licu LID-u. Usunięto wcześniejszą
            // nadlewkę 0.50 mm wystającą ponad pokrywę. Właściwe podparcie
            // pozostaje pod licem: top_strip_z + top_strip_h/2 == roof_th.
        }} else {{
            // A50G-H7 CLASSIC: poprzedni zawias nad powierzchnią LID.
            for (sx=[-1,1]) {{
                bx = tilting_center_x + sx*tilting_base_side_barrel_x;
                translate([bx, tilting_hinge_y, roof_th + tilting_ear_d/4 - 0.20])
                    cube([tilting_base_side_barrel_w, tilting_pedestal_d, tilting_ear_d/2 + 0.40], center=true);
                translate([bx, tilting_hinge_y, roof_th + tilting_ear_d/2])
                    rotate([0,90,0]) cylinder(h=tilting_base_side_barrel_w,d=tilting_ear_d,center=true,$fn=56);
            }}
        }}
    }}
}}

module tilting_tft_lid_center_close_relief_cut(roof_th=lid_th) {{
    // A50H15Z1: DEPRECATED / celowo puste.
    // W H15S podcięcie 1.2 mm było wykonane w stałej części LID. Po doprecyzowaniu
    // przez użytkownika wiemy, że skuteczne ręczne podcięcie było wykonane w KLAPCE.
    // Nie osłabiamy więc już stałej części zawiasu LID.
}}

module tilting_tft_panel_center_close_relief_cut() {{
    // A50H15Z1: odwzorowanie rzeczywistej poprawki z wydruku.
    // Użytkownik ręcznie odciął ok. 1 mm środkowej krawędzi RUCHOMEJ klapki
    // pomiędzy uszami zawiasu i wtedy klapka zaczęła domykać się do 0°.
    // Robimy 1.20 mm kontrolowanego cofnięcia tej krawędzi, z małym zapasem FDM.
    // Wycięcie nie wchodzi w ramiona ani uszy zawiasu i nie narusza kanału osi.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        relief_depth = 1.20;
        arm_guard = 0.45;
        relief_w = max(2*(tilting_panel_ear_x - tilting_hinge_arm_width/2 - arm_guard), 4.0);
        relief_y = -tilting_panel_h/2 + relief_depth/2 - 0.05;
        relief_h = tilting_panel_total_th + 0.60;
        relief_z = tilting_panel_total_th/2;
        translate([0,relief_y,relief_z])
            cube([relief_w,relief_depth+0.20,relief_h],center=true);
    }}
}}

module tilting_tft_lid_hinge_bore_cut(roof_th=lid_th) {{
    // Jedna wspólna oś Y/Z dla obu tulei LID. Otwór właściwego zawiasu zachowuje
    // dokładny luz pin↔tuleja; kanał serwisowy ma osobny, nieco większy luz.
    if (tilting_tft_lid_enabled && !tilting_lid_separate_base_mode) {{
        if (tilting_lid_flush_mode)
            // A50H15S: jeden ciągły otwór przez cały barrel. Materiał na środku
            // zostaje jako pierścień zawiasu, a sam kanał pręta pozostaje drożny.
            translate([tilting_center_x, tilting_hinge_y, tilting_tft_hinge_axis_z(roof_th)])
                rotate([0,90,0])
                    cylinder(h=tilting_base_barrel_w+1.2,d=tilting_hinge_bore_d,center=true,$fn=48);
        else
            for (sx=[-1,1])
                translate([tilting_center_x + sx*tilting_base_side_barrel_x, tilting_hinge_y, tilting_tft_hinge_axis_z(roof_th)])
                    rotate([0,90,0]) cylinder(h=tilting_base_side_barrel_w+1.2,d=tilting_hinge_bore_d,center=true,$fn=40);
    }}
}}

module tilting_tft_lid_pin_access_cut(roof_th=lid_th) {{
    // Z86: JEDEN montażowy przelot bolca — od zewnętrznej ścianki obudowy,
    // przez ramkę LID i wszystkie stałe elementy zawiasu aż do przeciwnego ucha.
    // Ten sam moduł jest odejmowany także od brył dodawanych po bazowym difference(),
    // więc żadna kieszeń ani tuleja nie może później zasklepić osi.
    // A50H15S: pin ma mieć JEDEN ciągły kanał od zewnętrznej ścianki LID
    // aż do końca osi zawiasu. W H13 kanał serwisowy kończył się przy pierwszym
    // uchu i zakładał, że dalej nic nie wejdzie w światło osi. W praktyce fragment
    // dachu LID w centralnej szczelinie mógł nachodzić na przekrój pinu.
    // Dlatego kanał boczny jest teraz prowadzony przez CAŁĄ długość roboczą pinu.
    if (tilting_tft_lid_enabled && tilting_lid_flush_mode) {{
        pin_dir = tilting_hinge_pin_entry_left ? 1 : -1;
        access_x0 = tilting_hinge_pin_entry_surface_x;
        access_x1 = access_x0 + pin_dir*tilting_hinge_pin_len;
        access_len = abs(access_x0-access_x1) + 3.0;
        access_mid = (access_x0+access_x1)/2;
        translate([access_mid, tilting_hinge_y, tilting_tft_hinge_axis_z(roof_th)])
            rotate([0,90,0])
                cylinder(h=access_len,d=tilting_hinge_pin_access_bore_d,center=true,$fn=40);

        // Gniazdo pod łeb pinu od zewnętrznej strony. Łeb nie wystaje przypadkowo
        // i pozostaje dostępny do późniejszego demontażu TFT.
        head_dir = tilting_hinge_pin_entry_left ? 1 : -1;
        head_center_x = tilting_hinge_pin_entry_surface_x + head_dir*tilting_hinge_pin_head_recess_depth/2;
        translate([head_center_x, tilting_hinge_y, tilting_tft_hinge_axis_z(roof_th)])
            rotate([0,90,0])
                cylinder(h=tilting_hinge_pin_head_recess_depth+1.0,
                         d=tilting_hinge_pin_head_recess_d,center=true,$fn=48);
    }}
}}

module tilting_tft_separate_base_mount_cuts(roof_th=lid_th) {{
    // A50H9 / A50B: dwa otwory mocujące osobną bazę zawiasu do LID.
    if (tilting_tft_lid_enabled && tilting_lid_separate_base_mode)
        for (sx=[-1,1])
            translate([tilting_center_x + sx*tilting_separate_mount_spacing/2, tilting_hinge_y, -0.20])
                cylinder(h=roof_th+0.40,d=tilting_separate_mount_hole_d,$fn=36);
}}

module tilting_tft_lid_cable_cut(roof_th=lid_th) {{
    if (tilting_tft_lid_enabled) {{
        if (tilting_lid_separate_base_mode) {{
            // A50B: osobna baza nadal potrzebuje klasycznego przepustu przez dach.
            translate([tilting_center_x, tilting_hinge_y, roof_th/2])
                cube([tilting_cable_slot_w, max(tilting_cable_slot_h,3.0), roof_th+1.0], center=true);
        }} else if (!tilting_lid_flush_mode) {{
            // CLASSIC: zachowujemy dotychczasowy przepust i podcięcie serwisowe.
            translate([tilting_center_x, tilting_hinge_y + tilting_pedestal_d*0.60, roof_th/2])
                cube([tilting_cable_slot_w, max(tilting_cable_slot_h,3.0), roof_th+1.0], center=true);
            service_z = roof_th + max(tilting_ear_d*0.18,0.8);
            translate([tilting_center_x, tilting_hinge_y, service_z])
                cube([max(tilting_cable_slot_w,tilting_cable_hinge_gap-0.8), tilting_pedestal_d+0.8,
                      max(tilting_ear_d*0.34,1.4)], center=true);
        }}
        // A50H15S / FLUSH: NIE wycinamy nic przez dach pomiędzy zawiasami.
        // Przewód TFT ma wyjście przez przepust w tylnej ścianie kieszeni oraz
        // otwór w jej dnie, więc widoczny prostokątny otwór w LID był zbędny.
        // Dzięki temu pas pomiędzy zawiasami pozostaje pełny i ciągły.
    }}
}}

module tilting_tft_rear_pocket_cut() {{
    // A50E: kieszeń jest otwarta WYŁĄCZNIE od tylnej strony klapki.
    // Zatrzymuje się przed warstwą tilting_front_skin, więc cały TFT jest
    // schowany, a od frontu pozostaje pełny bezel z osobnym oknem ekranu.
    translate([0,0,-0.10])
        linear_extrude(height=tilting_pocket_z_top+0.20)
            difference() {{
                a50c_round_rect_2d(tilting_pocket_w, tilting_pocket_h, 1.5);
                if (tilting_tft_posts_enabled)
                    for (sx=[-1,1]) for (sy=[-1,1])
                        translate([sx*tilting_tft_screw_spacing_x/2, sy*tilting_tft_screw_spacing_y/2])
                            circle(d=tilting_tft_post_d,$fn=36);
            }}
}}

module tilting_tft_screen_window_cut() {{
    // A50E: obowiązkowe wycięcie tylko na aktywną część LCD.
    // To jest jedyny otwór przechodzący przez przednią skórę klapki.
    translate([0,0,-0.20])
        linear_extrude(height=tilting_panel_total_th+0.40)
            a50c_round_rect_2d(tilting_window_w, tilting_window_h, 1.2);
}}

module a50g_cable_segment_2d(x1,y1,x2,y2,w) {{
    hull() {{
        translate([x1,y1]) circle(d=w,$fn=28);
        translate([x2,y2]) circle(d=w,$fn=28);
    }}
}}

module a50g_cable_route_2d() {{
    y0 = -tilting_pocket_h/2 + 0.35;
    y3 = tilting_panel_ear_y - 0.20;
    y1 = y0 + (y3-y0)*0.34;
    y2 = y0 + (y3-y0)*0.68;
    if (tilting_strain_relief_enabled) {{
        // A50G: łagodny tor S odciąża złącze TFT od ruchu zawiasu.
        a50g_cable_segment_2d(0,y0, tilting_strain_relief_offset,y1, tilting_cable_slot_w);
        a50g_cable_segment_2d(tilting_strain_relief_offset,y1, -tilting_strain_relief_offset,y2, tilting_cable_slot_w);
        a50g_cable_segment_2d(-tilting_strain_relief_offset,y2, 0,y3, tilting_cable_slot_w);
    }} else
        a50g_cable_segment_2d(0,y0,0,y3,tilting_cable_slot_w);
}}

module tilting_tft_cable_route_cut() {{
    // A50G: kanał od kieszeni do zawiasu. Frezowany tylko od TYŁU; front pozostaje pełny.
    translate([0,0,-0.05])
        linear_extrude(height=tilting_cable_channel_depth+0.10)
            a50g_cable_route_2d();
}}

module tilting_tft_locator_pads() {{
    // A50G: lokalne prowadniki ograniczają rzeczywisty luz PCB do
    // tilting_locator_clearance, ale pozostawiają większy luz kieszeni przy wkładaniu.
    if (tilting_locator_enabled && tilting_locator_inset > 0.01) {{
        for (sx=[-1,1]) for (sy=[-1,1])
            translate([sx*(tilting_module_w/2 + tilting_locator_clearance + tilting_locator_inset/2),
                       sy*tilting_module_h*0.27, tilting_locator_height/2])
                cube([tilting_locator_inset+0.05, tilting_locator_pad_len, tilting_locator_height],center=true);
        // A50H15Z1: po teście wydruku wypustki od strony BACK nie są już potrzebne.
        // TFT stabilnie opiera się na bokach kieszeni, więc usuwamy górne stopery Y,
        // aby nie zostawiać zbędnych śladów i nie utrudniać wkładania modułu.
    }}
}}

module tilting_tft_retainer_blind_bosses() {{
    // A50G: bossy wystają od TYŁU i mają ślepy otwór pilotujący.
    // Żaden otwór nie przechodzi przez front klapki.
    if (tilting_tft_retainer_enabled)
        for (sx=[-1,1]) for (sy=[-1,1])
            translate([sx*tilting_retainer_boss_x, sy*tilting_retainer_boss_y, -tilting_retainer_boss_height])
                difference() {{
                    // +0.20 mm zapewnia rzeczywiste przenikanie z panelem, nie tylko stykanie powierzchnią.
                    cylinder(h=tilting_retainer_boss_height+0.20,d=tilting_retainer_boss_d,$fn=36);
                    // Z98: bossowy odcinek kanału jest o 0.01 mm szerszy niż
                    // kanał w panelu. Eliminuje to współpłaszczyznowe, nakładające
                    // się powierzchnie CSG bez praktycznej zmiany pasowania śruby.
                    translate([0,0,-0.05])
                        cylinder(h=tilting_retainer_boss_height+0.30,
                                 d=tilting_retainer_panel_pilot_d+0.01,$fn=30);
                }}
}}

module tilting_tft_mount_screw_cuts() {{
    // A50H15: śruby z projektu wchodzą wyłącznie OD TYŁU w ślepe otwory.
    // Nie wolno już ciąć aż do przedniej skórki klapki.
    if (tilting_tft_posts_enabled)
        for (sx=[-1,1]) for (sy=[-1,1])
            translate([sx*tilting_tft_screw_spacing_x/2, sy*tilting_tft_screw_spacing_y/2, -0.12])
                cylinder(h=tilting_mount_blind_depth+0.12,d=tilting_tft_screw_d,$fn=30);
}}

module tilting_tft_retainer_pilot_cuts() {{
    // A50H15: również otwory docisku są ślepe i wiercone modelowo tylko od tyłu.
    if (tilting_tft_retainer_enabled)
        for (sx=[-1,1]) for (sy=[-1,1])
            translate([sx*tilting_retainer_boss_x, sy*tilting_retainer_boss_y, -0.12])
                cylinder(h=tilting_retainer_pilot_depth+0.12,d=tilting_retainer_panel_pilot_d,$fn=30);
}}

module tilting_tft_retainer() {{
    // A50F: osobna, płaska ramka serwisowa. TFT wkłada się od tyłu w kieszeń,
    // następnie ramka dociska wyłącznie brzegi PCB. Centralny otwór pozostawia
    // dostęp do elektroniki, a dolne wycięcie nie blokuje taśmy/przewodów.
    if (tilting_tft_lid_enabled && tilting_tft_retainer_enabled)
        difference() {{
            linear_extrude(height=tilting_retainer_th)
                difference() {{
                    a50c_round_rect_2d(tilting_retainer_outer_w,tilting_retainer_outer_h,2.0);
                    a50c_round_rect_2d(tilting_retainer_open_w,tilting_retainer_open_h,1.2);
                    translate([0,-tilting_retainer_outer_h/2 + max((tilting_retainer_outer_h-tilting_retainer_open_h)/4,1.0)])
                        square([tilting_cable_slot_w+2.0,
                                max((tilting_retainer_outer_h-tilting_retainer_open_h)/2+1.0,2.5)],center=true);
                }}
            for (sx=[-1,1]) for (sy=[-1,1]) {{
                translate([sx*tilting_retainer_boss_x, sy*tilting_retainer_boss_y, -0.20])
                    cylinder(h=tilting_retainer_th+0.40,d=tilting_retainer_screw_hole_d,$fn=30);
                // Gniazdo ustalające dla ślepego bossa od strony panelu.
                translate([sx*tilting_retainer_boss_x, sy*tilting_retainer_boss_y,
                           tilting_retainer_th-tilting_retainer_boss_height-0.10])
                    cylinder(h=tilting_retainer_boss_height+0.20,d=tilting_retainer_boss_socket_d,$fn=36);
            }}
        }}
}}

module tilting_display_panel_shell() {{
    // A50H15 CLEAN FLAP: front = pełna powierzchnia poza aktywnym oknem LCD.
    // Otwory śrubowe/bossy są dostępne wyłącznie od tylnej strony.
    difference() {{
        // H14 po realnym wydruku: front pozostaje pełną, estetyczną ramką,
        // natomiast gruby korpus OD TYŁU jest cofnięty przy osi i schodzi do
        // zawiasu tylko dwoma wąskimi ramionami. To odpowiada referencji użytkownika
        // i usuwa zamiatanie grubą dolną krawędzią podczas obrotu.
        if (tilting_lid_flush_mode)
            union() {{
                linear_extrude(height=tilting_pocket_z_top)
                    a50h14_flap_outline_2d();
                translate([0,0,tilting_pocket_z_top])
                    linear_extrude(height=tilting_front_skin)
                        a50c_round_rect_2d(tilting_panel_w,tilting_panel_h,2.3);
            }}
        else
            linear_extrude(height=tilting_panel_total_th)
                a50c_round_rect_2d(tilting_panel_w,tilting_panel_h,2.3);
        tilting_tft_rear_pocket_cut();
        tilting_tft_screen_window_cut();
        tilting_tft_cable_route_cut();
        tilting_tft_mount_screw_cuts();
        tilting_tft_retainer_pilot_cuts();
        // A50H8: centralne tuleje LID wchodzą pomiędzy uszy klapki. Wybranie
        // usuwa kolizję korpusu panelu z ukrytym zawiasem podczas zamykania.
        if (tilting_lid_flush_mode)
            for (sx=[-1,1])
            translate([sx*tilting_base_side_barrel_x,tilting_panel_ear_y,tilting_panel_ear_axis_z])
                rotate([0,90,0])
                    cylinder(h=tilting_base_side_barrel_w+2*tilting_hinge_clearance+0.8,
                             d=tilting_ear_d+2*tilting_hinge_clearance+0.5,center=true,$fn=48);
    }}
}}

module tilting_tft_panel_hinge_bore_cut() {{
    // A50H15S HOTFIX: otwór osi musi być odejmowany PO złączeniu ucha z ramieniem
    // klapki. W H15 każde ucho miało własny otwór, ale późniejszy union() z ramieniem
    // ponownie wypełniał część kanału materiałem. Efekt w slicerze: półksiężyc / połowa
    // otworu zaślepiona i brak możliwości wsunięcia pręta od zewnątrz.
    //
    // Wycinamy więc jeszcze raz pełny, współosiowy kanał przez cały obszar ucha+ramienia.
    // Średnica pozostaje dokładnie taka jak projektowy otwór zawiasu (pin + 2*luz).
    if (tilting_tft_lid_enabled)
        for (sx=[-1,1])
            translate([sx*tilting_panel_ear_x,tilting_panel_ear_y,tilting_panel_ear_axis_z])
                rotate([0,90,0])
                    cylinder(h=max(tilting_ear_w,tilting_hinge_arm_width)+1.6,
                             d=tilting_hinge_bore_d,center=true,$fn=48);
}}

module tilting_display_panel() {{
    if (tilting_tft_lid_enabled)
    difference() {{
        union() {{
            tilting_display_panel_shell();
            tilting_tft_locator_pads();
            tilting_tft_retainer_blind_bosses();
            a50c_hinge_ear(-tilting_panel_ear_x,tilting_panel_ear_y,tilting_ear_w,tilting_ear_d,tilting_hinge_bore_d);
            a50c_hinge_ear( tilting_panel_ear_x,tilting_panel_ear_y,tilting_ear_w,tilting_ear_d,tilting_hinge_bore_d);
            // A50H15S: fizyczny zatrzask blokujący klapkę w aktualnym kącie.
            tilting_tft_panel_angle_detent_bump();
        }}
        // A50H15Z1: podcinamy 1.20 mm środkowej krawędzi RUCHOMEJ klapki,
        // dokładnie tam, gdzie ręczna poprawka na wydruku pozwoliła domknąć 0°.
        tilting_tft_panel_center_close_relief_cut();
        // Krytyczne: końcowe czyszczenie kanału osi po union() całej klapki.
        tilting_tft_panel_hinge_bore_cut();
    }}
}}

module tilting_display_panel_print() {{
    // A50G: bossy docisku wystają od tylnej strony (ujemne Z w złożeniu).
    // Do druku przesuwamy całą klapkę tak, aby najniższy punkt był dokładnie Z=0.
    translate([0,0,tilting_panel_print_lift])
        tilting_display_panel();
}}

module tilting_display_base() {{
    if (tilting_tft_lid_enabled) {{
        if (tilting_lid_separate_base_mode) {{
            // A50H9 / A50B: osobna przykręcana baza. Dwa dzielone barrele
            // zachowują centralny kanał na taśmę/przewód z A50F/G.
            difference() {{
                union() {{
                    linear_extrude(height=tilting_separate_base_th)
                        a50c_round_rect_2d(tilting_separate_base_w, tilting_separate_base_d, 1.5);
                    for (sx=[-1,1])
                        translate([sx*tilting_base_side_barrel_x,0,tilting_separate_axis_z])
                            rotate([0,90,0])
                                cylinder(h=tilting_base_side_barrel_w,d=tilting_ear_d,center=true,$fn=56);
                }}
                for (sx=[-1,1])
                    translate([sx*tilting_separate_mount_spacing/2,0,-0.20])
                        cylinder(h=tilting_separate_base_th+0.40,d=tilting_separate_mount_hole_d,$fn=36);
                translate([0,0,-0.20])
                    cube([tilting_cable_slot_w,max(tilting_cable_slot_h,3.0),tilting_separate_base_th+0.40],center=true);
                for (sx=[-1,1])
                    translate([sx*tilting_base_side_barrel_x,0,tilting_separate_axis_z])
                        rotate([0,90,0])
                            cylinder(h=tilting_base_side_barrel_w+1.2,d=tilting_hinge_bore_d,center=true,$fn=40);
            }}
        }} else {{
            // Legacy helper dla trybów z zawiasem integralnym z LID.
            difference() {{
                union() {{
                    for (sx=[-1,1]) {{
                        translate([sx*tilting_base_side_barrel_x,0,tilting_ear_d/4])
                            cube([tilting_base_side_barrel_w,tilting_pedestal_d,tilting_ear_d/2],center=true);
                        translate([sx*tilting_base_side_barrel_x,0,tilting_ear_d/2])
                            rotate([0,90,0]) cylinder(h=tilting_base_side_barrel_w,d=tilting_ear_d,center=true,$fn=56);
                    }}
                }}
                for (sx=[-1,1])
                    translate([sx*tilting_base_side_barrel_x,0,tilting_ear_d/2])
                        rotate([0,90,0]) cylinder(h=tilting_base_side_barrel_w+1,d=tilting_hinge_bore_d,center=true,$fn=40);
            }}
        }}
    }}
}}

module tilting_tft_base_preview_on_lid(roof_top_z=lid_th) {{
    if (tilting_tft_lid_enabled && tilting_lid_separate_base_mode)
        translate([tilting_center_x,tilting_hinge_y,roof_top_z])
            color([0.30,0.31,0.34,0.96]) tilting_display_base();
}}

module tilting_display_pin() {{
    if (tilting_tft_lid_enabled) {{
        // A50H13: dla H8 pin ma długość od bocznej ścianki LID do przeciwnego
        // ucha zawiasu. Stożkowa końcówka pomaga przejść przez kolejne tuleje.
        tip_h = min(max(tilting_hinge_pin_d*0.70,1.0),2.0);
        shaft_h = max(tilting_hinge_pin_len-tip_h,1.0);
        union() {{
            cylinder(h=shaft_h,d=tilting_hinge_pin_d,$fn=40);
            translate([0,0,shaft_h])
                cylinder(h=tip_h,d1=tilting_hinge_pin_d,d2=max(tilting_hinge_pin_d-0.8,0.8),$fn=40);
            cylinder(h=tilting_hinge_pin_head_h,d=tilting_hinge_pin_head_d,$fn=40);
        }}
    }}
}}

module tilting_tft_flap_in_lid_position(roof_top_z=lid_th, angle=tilting_display_angle) {{
    if (tilting_tft_lid_enabled)
        translate([tilting_center_x,tilting_hinge_y,tilting_tft_hinge_axis_z(roof_top_z)])
            rotate([angle,0,0])
                translate([0,-tilting_panel_ear_y,-tilting_panel_ear_axis_z])
                    tilting_display_panel();
}}

module tilting_tft_module_preview_local() {{
    if (tilting_tft_lid_enabled) {{
        // PCB pozostaje całkowicie w tylnej kieszeni.
        board_t = max(min(tilting_module_depth*0.35,1.8),1.0);
        translate([0,0,max(tilting_pocket_z_top-board_t-0.15,0.15)])
            color([0.05,0.34,0.22,0.88])
                linear_extrude(height=board_t)
                    a50c_round_rect_2d(tilting_module_w,tilting_module_h,1.0);
        // Powierzchnia LCD jest cofnięta pod zewnętrzny front klapki.
        // W Mini3D widać ją WYŁĄCZNIE przez tilting_tft_screen_window_cut().
        translate([0,0,max(tilting_pocket_z_top-0.03,0.08)])
            color([0.01,0.02,0.025,0.98])
                linear_extrude(height=0.22)
                    a50c_round_rect_2d(tilting_window_w,tilting_window_h,0.9);
    }}
}}

module tilting_tft_retainer_preview_local() {{
    if (tilting_tft_lid_enabled && tilting_tft_retainer_enabled)
        translate([0,0,-tilting_retainer_th-0.08])
            color([0.28,0.30,0.33,0.95]) tilting_tft_retainer();
}}

module tilting_tft_flap_preview_on_lid(roof_top_z=lid_th, angle=tilting_display_angle) {{
    if (tilting_tft_lid_enabled)
        translate([tilting_center_x,tilting_hinge_y,tilting_tft_hinge_axis_z(roof_top_z)])
            rotate([angle,0,0])
                translate([0,-tilting_panel_ear_y,-tilting_panel_ear_axis_z]) {{
                    if (tilting_lid_flush_mode)
                        tilting_display_panel();
                    else
                        color("steelblue") tilting_display_panel();
                    tilting_tft_module_preview_local();
                    tilting_tft_retainer_preview_local();
                }}
}}

module tilting_tft_cable_preview_local() {{
    if (tilting_tft_lid_enabled)
        translate([0,0,0.12])
            color([0.95,0.48,0.08,0.95])
                linear_extrude(height=0.45) a50g_cable_route_2d();
}}

module tilting_tft_section_view() {{
    // A50G: diagnostyczny półprzekrój montażowy. Panel jest przecięty w osi X,
    // natomiast TFT, ramka dociskowa i tor przewodu pozostają widoczne.
    if (tilting_tft_lid_enabled) {{
        color([0.25,0.52,0.78,0.92])
            intersection() {{
                tilting_display_panel();
                translate([-tilting_panel_w, -tilting_panel_h, -tilting_retainer_th-3])
                    cube([tilting_panel_w, tilting_panel_h*2,
                          tilting_panel_total_th+tilting_retainer_th+tilting_retainer_boss_height+6]);
            }}
        tilting_tft_module_preview_local();
        tilting_tft_retainer_preview_local();
        tilting_tft_cable_preview_local();
    }}
}}

module tilting_tft_exploded_view() {{
    // A50H12: diagnostyczny exploded view części ruchomego TFT. To NIE jest
    // układ do wspólnego druku — służy wyłącznie do kontroli kompletności/montażu.
    if (tilting_tft_lid_enabled) {{
        explode_gap = max(14.0, tilting_panel_h*0.22);
        color([0.25,0.52,0.78,0.95]) tilting_display_panel_print();

        // Fizyczny moduł TFT wyjęty z kieszeni.
        translate([0, tilting_panel_h + explode_gap, 0]) {{
            color([0.05,0.34,0.22,0.92])
                linear_extrude(height=max(min(tilting_module_depth*0.35,1.8),1.0))
                    a50c_round_rect_2d(tilting_module_w,tilting_module_h,1.0);
            translate([0,0,max(min(tilting_module_depth*0.35,1.8),1.0)+0.05])
                color([0.01,0.02,0.025,0.98])
                    linear_extrude(height=0.22)
                        a50c_round_rect_2d(tilting_window_w,tilting_window_h,0.9);
        }}

        if (tilting_tft_retainer_enabled)
            translate([0, -(tilting_panel_h + explode_gap), 0])
                color([0.34,0.35,0.38,0.96]) tilting_tft_retainer();

        if (tilting_lid_separate_base_mode)
            translate([tilting_panel_w/2 + tilting_separate_base_w/2 + explode_gap, 0, 0])
                color([0.30,0.31,0.34,0.96]) tilting_display_base();

        translate([-(tilting_panel_w/2 + tilting_hinge_pin_len/2 + explode_gap),0,tilting_hinge_pin_d/2])
            rotate([0,90,0]) color([0.82,0.68,0.25,0.98]) tilting_display_pin();
    }}
}}

module a50h12_u_gauge(slot_w, sample_depth=12.0) {{
    // Test krawędzi PCB: rzeczywistą płytkę wsuwamy od strony otwartej.
    wall = 2.0;
    base_h = 1.4;
    rail_h = 3.2;
    union() {{
        cube([slot_w + 2*wall, sample_depth, base_h], center=false);
        translate([0,0,base_h]) cube([wall,sample_depth,rail_h],center=false);
        translate([slot_w + wall,0,base_h]) cube([wall,sample_depth,rail_h],center=false);
    }}
}}

module a50h12_hinge_gauge() {{
    // Otwór poziomy, tak samo jak w rzeczywistym zawiasie — testuje realną jakość FDM.
    test_len = 12.0;
    outer_d = max(tilting_ear_d, tilting_hinge_bore_d + 2.6);
    difference() {{
        union() {{
            translate([0,0,outer_d/2]) rotate([0,90,0])
                cylinder(h=test_len,d=outer_d,center=true,$fn=40);
            translate([0,0,0.55]) cube([test_len,outer_d,1.1],center=true);
        }}
        translate([0,0,outer_d/2]) rotate([0,90,0])
            cylinder(h=test_len+1.0,d=tilting_hinge_bore_d,center=true,$fn=36);
    }}
}}

module a50h12_test_pin() {{
    // Krótki pin testowy; można zamiast niego użyć docelowego pręta/drutu.
    test_len = 14.0;
    translate([0,0,tilting_hinge_pin_d/2]) rotate([0,90,0])
        cylinder(h=test_len,d=tilting_hinge_pin_d,center=true,$fn=32);
}}

module a50h12_boss_gauge() {{
    // Próbka ślepego bossa z dokładnie takim samym otworem pilotującym jak klapka.
    h = max(5.0, tilting_retainer_boss_height + 3.8);
    difference() {{
        cylinder(h=h,d=tilting_retainer_boss_d,$fn=40);
        translate([0,0,1.0]) cylinder(h=h+0.2,d=tilting_retainer_panel_pilot_d,$fn=30);
    }}
}}

module a50h12_cable_gauge() {{
    // Płaska przymiarka rzeczywistej taśmy/przewodu do przekroju kanału.
    plate_w = tilting_cable_slot_w + 8.0;
    plate_h = max(tilting_cable_slot_h + 8.0, 12.0);
    difference() {{
        cube([plate_w,plate_h,1.6],center=true);
        translate([0,0,-0.2]) cube([tilting_cable_slot_w,tilting_cable_slot_h,2.0],center=true);
    }}
}}

module a50h12_flush_gap_gauge() {{
    // H8: print-in-place. Środkowy język powinien dać się uwolnić i przesunąć.
    // Jeśli się zespawał -> zwiększ szczelinę klapka↔LID.
    outer_w = 24.0;
    outer_h = 16.0;
    frame_w = 3.0;
    inner_w = outer_w - 2*frame_w;
    inner_h = outer_h - 2*frame_w;
    tongue_w = max(inner_w - 2*tilting_lid_flush_gap, 2.0);
    tongue_h = max(inner_h - 2*tilting_lid_flush_gap, 2.0);
    difference() {{
        cube([outer_w,outer_h,2.2],center=true);
        translate([0,0,-0.2]) cube([inner_w,inner_h,2.8],center=true);
    }}
    cube([tongue_w,tongue_h,2.2],center=true);
}}

module a50h14_motion_test_fixed() {{
    // TEST 6 H14: fragment LID + jedna tuleja. Geometria ma taki sam Z osi,
    // grubość dachu i lokalny luz ruchowy jak finalny H8.
    test_roof = lid_th;
    axis_z = tilting_tft_hinge_axis_z(test_roof);
    plate_w = tilting_hinge_arm_width + 10.0;
    plate_y0 = -5.0;
    plate_d = tilting_hinge_arm_reach + 12.0;
    difference() {{
        union() {{
            translate([0,plate_y0+plate_d/2,test_roof/2]) cube([plate_w,plate_d,test_roof],center=true);
            translate([0,0,axis_z]) rotate([0,90,0])
                cylinder(h=max(tilting_base_side_barrel_w,6.0),d=tilting_ear_d,center=true,$fn=48);
        }}
        // otwór osi
        translate([0,0,axis_z]) rotate([0,90,0])
            cylinder(h=plate_w+2,d=tilting_hinge_bore_d,center=true,$fn=36);
        // obwiednia ruchu w lokalnym układzie próbki
        local_z=tilting_pocket_z_top/2-tilting_panel_ear_axis_z;
        for (aa=[0:7.5:105])
            rotate([aa,0,0])
                translate([0,tilting_hinge_arm_reach/2,local_z+axis_z])
                    cube([tilting_hinge_arm_width+2*tilting_hinge_motion_clearance,
                          tilting_hinge_arm_reach+2*tilting_hinge_motion_clearance,
                          tilting_pocket_z_top+2*tilting_hinge_motion_clearance],center=true);
    }}
}}

module a50h14_motion_test_flap() {{
    // Rzeczywisty fragment jednego ramienia + ucho. Po wydruku składamy z próbką
    // stałą i krótkim pinem, a następnie obracamy 0→90→0.
    union() {{
        translate([0,tilting_hinge_arm_reach/2,tilting_pocket_z_top/2])
            cube([tilting_hinge_arm_width,tilting_hinge_arm_reach,tilting_pocket_z_top],center=true);
        // cienka skórka frontowa zaczyna się dopiero na wysokości dolnej krawędzi
        // właściwej ramki, czyli tilting_hinge_axis_drop_y nad osią.
        translate([0,tilting_hinge_axis_drop_y + tilting_hinge_arm_recess/2,tilting_pocket_z_top+tilting_front_skin/2])
            cube([tilting_hinge_arm_width+2.0,tilting_hinge_arm_recess,tilting_front_skin],center=true);
        translate([0,0,tilting_panel_ear_axis_z]) rotate([0,90,0])
            difference() {{
                cylinder(h=tilting_ear_w,d=tilting_ear_d,center=true,$fn=48);
                cylinder(h=tilting_ear_w+0.8,d=tilting_hinge_bore_d,center=true,$fn=36);
            }}
    }}
}}

module tilting_tft_calibration_test() {{
    // A50H14 — mały zestaw testowy przed wielogodzinnym wydrukiem LID.
    // Układ od lewej/góry opisuje README i dialog CaseLab.
    if (tilting_tft_lid_enabled) {{
        gap = 10.0;
        pcb_x_w = tilting_module_w + 2*tilting_pcb_clearance;
        pcb_y_w = tilting_module_h + 2*tilting_pcb_clearance;

        // TEST 1A — luz PCB w osi X.
        translate([0,0,0]) a50h12_u_gauge(pcb_x_w);
        // TEST 1B — luz PCB w osi Y.
        translate([pcb_x_w + 4.0 + gap,0,0]) a50h12_u_gauge(pcb_y_w);

        row2_y = 26.0;
        // TEST 2 — zawias + krótki pin.
        translate([8.0,row2_y,0]) a50h12_hinge_gauge();
        translate([28.0,row2_y,0]) a50h12_test_pin();
        // TEST 3 — boss śruby docisku.
        if (tilting_tft_retainer_enabled)
            translate([45.0,row2_y,0]) a50h12_boss_gauge();
        // TEST 4 — kanał przewodu.
        translate([62.0,row2_y,0.8]) a50h12_cable_gauge();
        // TEST 5 — tylko H8: rzeczywista szczelina print-in-place klapka↔LID.
        if (tilting_lid_flush_mode) {{
            translate([88.0,row2_y,1.1]) a50h12_flush_gap_gauge();
            // TEST 6 H14 — prawdziwy fragment zawiasu ruchowego. Trzy części są
            // rozłożone osobno i po wydruku składane krótkim pinem testowym.
            translate([122.0,row2_y,0]) a50h14_motion_test_fixed();
            translate([145.0,row2_y,0]) a50h14_motion_test_flap();
            translate([165.0,row2_y,0]) a50h12_test_pin();
        }}
    }}
}}

module tilting_display_print_set() {{
    tilting_display_panel_print();
    base_extra = tilting_lid_separate_base_mode ? (tilting_separate_base_w + %0.5f) : 0;
    if (tilting_lid_separate_base_mode)
        translate([tilting_panel_w/2 + tilting_separate_base_w/2 + %0.5f,0,0])
            tilting_display_base();
    if (tilting_tft_retainer_enabled)
        translate([tilting_panel_w/2 + base_extra + tilting_retainer_outer_w/2 + %0.5f,0,0])
            tilting_tft_retainer();
    translate([tilting_panel_w/2 + base_extra + tilting_retainer_outer_w + tilting_hinge_pin_d + %0.5f,0,0])
        rotate([0,90,0]) tilting_display_pin();
}}

module tilting_display_preview_assembly() {{
    tilting_display_base();
    pivot_z = tilting_lid_separate_base_mode ? tilting_separate_axis_z : tilting_panel_ear_axis_z;
    translate([0,0,pivot_z])
        rotate([tilting_display_angle,0,0])
            translate([0,-tilting_panel_ear_y,-tilting_panel_ear_axis_z])
                tilting_display_panel();
}}

module lid_preview_complete() {{
    lid();
    tilting_tft_base_preview_on_lid(lid_th);
    tilting_tft_flap_preview_on_lid(lid_th,tilting_display_angle);
}}

module half_upper_preview_complete() {{
    half_upper();
    tilting_tft_base_preview_on_lid(shell_upper_h);
    tilting_tft_flap_preview_on_lid(shell_upper_h,tilting_display_angle);
}}
""" % (print_gap, print_gap, print_gap, print_gap)
