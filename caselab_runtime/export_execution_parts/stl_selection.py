# -*- coding: utf-8 -*-
"""W1660 — wydzielona część kontrolera eksportu."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from .base import (
    copy, csv, hashlib, json, math, os, Path, re, shutil, subprocess, sys, threading,
    time, traceback, webbrowser, datetime, timedelta, Image, ImageTk, export_fs, safe_filename,
)
from caselab_core.reference_lid_compat import (
    approved_test3_half_upper_reference_available,
    TEST3_APPROVED_REFERENCE_CENTER_X,
    TEST3_APPROVED_REFERENCE_CENTER_Y,
)
from caselab_core.resource_paths import bundled_resource_path

def plan_tilting_display_print_package(params, *, two_halves=False):
    """A50H10: zaplanuj pełną paczkę osobnych części TFT do druku.

    Zwraca listę słowników w kolejności montażowej.  Paczka zawsze zawiera
    nowy LID/half_upper, bo każdy wariant ruchomego TFT modyfikuje pokrywkę
    (otwory A50B albo integralny zawias/gniazdo H7/H8).
    """
    if not bool((params or {}).get("tilting_display_enabled", False)):
        return []

    raw_mode = str((params or {}).get("tilting_display_lid_integration_mode", "flush") or "flush").strip().lower()
    if raw_mode in {"separate_base", "a50b"} or "osobna baza" in raw_mode:
        integration = "separate_base"
        variant_label = "A50B — OSOBNA BAZA ZAWIASU"
    elif raw_mode in {"classic", "h7"} or "h7" in raw_mode or "na pokrywce" in raw_mode:
        integration = "classic"
        variant_label = "H7 — NA POKRYWCE / ZAWIAS W LID"
    else:
        integration = "flush"
        variant_label = "H8 — ZLICOWANY Z LID"

    lid_mode = "half_upper" if two_halves else "lid"
    lid_name = "POLOWKA_GORNA" if two_halves else "LID"
    raw_parts = [
        (lid_mode, lid_name, "Pokrywka / górna część obudowy przygotowana pod ruchomy TFT"),
        ("tilting_display_panel", "KLAPKA_TFT", "Ruchoma klapka TFT"),
    ]
    if integration == "separate_base":
        raw_parts.append(("tilting_display_base", "BAZA_ZAWIASU_A50B", "Osobna przykręcana baza zawiasu A50B"))

    mount_actual = str((params or {}).get("tilting_display_mount_actual", "retainer") or "retainer").strip().lower()
    if mount_actual == "retainer":
        raw_parts.append(("tilting_display_retainer", "DOCISK_TFT", "Ramka / docisk tylnego modułu TFT"))

    raw_parts.append(("tilting_display_pin", "PIN_ZAWIASU", "Oś / pin zawiasu"))

    print_hints = {
        "lid": ("Orientacja jak zwykły LID CaseLab; sprawdź zwis zawiasu w slicerze.", "Podpory tylko lokalnie pod zawiasem, jeśli slicer ich wymaga."),
        "half_upper": ("Orientacja jak górna połówka CaseLab.", "Podpory tylko lokalnie pod zawiasem, jeśli slicer ich wymaga."),
        "tilting_display_panel": ("Użyj orientacji zapisanej przez CaseLab; przed drukiem sprawdź bossy i uszy zawiasu.", "Nie wypełniaj kieszeni TFT podporami, jeśli nie są konieczne."),
        "tilting_display_base": ("Płaska podstawa A50B na stole.", "Zwykle bez podpór; sprawdź tuleje osi."),
        "tilting_display_retainer": ("Ramka/docisk płasko na stole.", "Bez podpór."),
        "tilting_display_pin": ("Pin najlepiej drukować poziomo lub zastąpić stalowym prętem.", "Dla drukowanego pinu ustaw orientację zgodnie z możliwościami drukarki."),
    }
    if integration == "flush":
        print_hints["tilting_display_pin"] = (
            "H8/H13 używa długiego pinu wsuwanego od boku LID — ZALECANY stalowy pręt/drut o średnicy ustawionej w projekcie.",
            "Drukowany długi pin jest tylko opcją/prototypem; metalowy pręt będzie prostszy, sztywniejszy i trwalszy.",
        )
    planned = []
    for index, (mode, stem, label) in enumerate(raw_parts, start=1):
        print_hint, support_hint = print_hints.get(mode, ("Sprawdź orientację w slicerze.", "Podpory wg podglądu slicera."))
        planned.append({
            "index": index,
            "mode": mode,
            "stem": f"{index:02d}_{stem}",
            "label": label,
            "integration": integration,
            "variant_label": variant_label,
            "print_hint": print_hint,
            "support_hint": support_hint,
        })
    return planned


def _h11_float(params, key, default):
    try:
        return float((params or {}).get(key, default) or default)
    except Exception:
        return float(default)


def analyze_tilting_display_print_readiness(params, *, two_halves=False):
    """A50H14: lekka, bezprocesowa kontrola mechaniki TFT przed drukiem.

    Funkcja celowo NIE uruchamia OpenSCAD i nie dotyka Tkintera. Dzięki temu
    można ją wywołać na żądanie bez powrotu do okresowego obciążania runtime.
    """
    params = params or {}
    parts = []
    checks = []

    def add(key, label, status, detail):
        checks.append({"key": key, "label": label, "status": status, "detail": detail})

    if not bool(params.get("tilting_display_enabled", False)):
        add("geometry", "Geometria", "BŁĄD", "Ruchomy TFT jest wyłączony.")
        return {
            "overall": "BŁĄD", "can_export": False, "checks": checks,
            "parts": [], "part_count": 0, "variant_label": "—", "mount_actual": "—",
        }

    raw_mode = str(params.get("tilting_display_lid_integration_mode", "flush") or "flush").strip().lower()
    if raw_mode in {"separate_base", "a50b"} or "osobna baza" in raw_mode:
        integration = "separate_base"
        variant_label = "A50B — OSOBNA BAZA ZAWIASU"
    elif raw_mode in {"classic", "h7"} or "h7" in raw_mode or "na pokrywce" in raw_mode:
        integration = "classic"
        variant_label = "H7 — NA POKRYWCE / ZAWIAS W LID"
    else:
        integration = "flush"
        variant_label = "H8 — ZLICOWANY Z LID"

    case_w = max(_h11_float(params, "case_w", 0.0), 0.0)
    case_l = max(_h11_float(params, "case_l", 0.0), 0.0)
    window_w = max(_h11_float(params, "tilting_display_window_w", _h11_float(params, "lid_display_window_w", 38.0)), 0.0)
    window_h = max(_h11_float(params, "tilting_display_window_h", _h11_float(params, "lid_display_window_h", 18.0)), 0.0)
    module_w = max(
        _h11_float(params, "tilting_display_source_module_w", 0.0),
        _h11_float(params, "lid_display_pocket_w", window_w), window_w,
    )
    module_h = max(
        _h11_float(params, "tilting_display_source_module_h", 0.0),
        _h11_float(params, "lid_display_pocket_h", window_h), window_h,
    )
    module_depth = max(
        _h11_float(params, "tilting_display_source_module_depth", 0.0),
        _h11_float(params, "lid_display_pocket_depth", 0.0), 1.2,
    )
    panel_margin = max(_h11_float(params, "tilting_display_panel_margin", 6.0), 0.0)
    panel_face_th = max(_h11_float(params, "tilting_display_panel_thickness", 2.2), 0.8)
    support_w = max(_h11_float(params, "tilting_display_support_width", 4.0), 1.5)
    pin_d = max(_h11_float(params, "tilting_display_hinge_pin_d", 2.4), 0.1)
    hinge_clearance = max(_h11_float(params, "tilting_display_hinge_clearance", 0.25), 0.0)
    cable_w = max(_h11_float(params, "tilting_display_cable_slot_w", 8.0), 0.0)
    cable_h = max(_h11_float(params, "tilting_display_cable_slot_h", 2.4), 0.0)
    pcb_clearance = max(_h11_float(params, "tilting_display_pcb_clearance", 0.30), 0.0)
    flush_gap = max(_h11_float(params, "tilting_display_lid_flush_gap", 0.45), 0.0)
    pin_entry_raw = str(params.get("tilting_display_hinge_pin_entry_side", "right") or "right").strip().lower()
    pin_entry_side = "LEWA" if pin_entry_raw in {"left", "lewa", "lewo", "z lewej"} else "PRAWA"
    pin_access_extra = max(_h11_float(params, "tilting_display_hinge_pin_access_extra", 0.20), 0.05)

    # Taki sam minimalny obrys klapki jak w generatorze A50F/G/H.
    edge_material = 1.6
    panel_w = max(window_w + 2.0 * panel_margin, module_w + 2.0 * edge_material)
    panel_h = max(window_h + 2.0 * panel_margin, module_h + 2.0 * edge_material)

    post_d = max(_h11_float(params, "lid_display_post_d", 4.5), 2.4)
    screw_spacing_x = max(_h11_float(params, "lid_display_screw_spacing_x", max(module_w - 6.0, 10.0)), 0.0)
    screw_spacing_y = max(_h11_float(params, "lid_display_screw_spacing_y", max(module_h - 6.0, 10.0)), 0.0)
    post_r = post_d / 2.0
    post_x, post_y = screw_spacing_x / 2.0, screw_spacing_y / 2.0
    posts_positive = screw_spacing_x > post_d + 2.0 and screw_spacing_y > post_d + 2.0
    posts_inside = post_x + post_r <= module_w / 2.0 + 3.0 and post_y + post_r <= module_h / 2.0 + 3.0
    posts_clear_window = post_x - post_r >= window_w / 2.0 + 0.35 or post_y - post_r >= window_h / 2.0 + 0.35
    project_posts_valid = bool(params.get("lid_display_posts_enabled", True) and posts_positive and posts_inside and posts_clear_window)

    requested_mount = str(params.get("tilting_display_mount_mode", "auto") or "auto").strip().lower()
    saved_actual = str(params.get("tilting_display_mount_actual", "") or "").strip().lower()
    if saved_actual in {"retainer", "project_screws"}:
        mount_actual = saved_actual
    elif requested_mount in {"project_screws", "śruby z projektu", "sruby z projektu", "screws"} and project_posts_valid:
        mount_actual = "project_screws"
    elif requested_mount in {"auto", "automatycznie", ""} and project_posts_valid:
        mount_actual = "project_screws"
    else:
        mount_actual = "retainer"

    plan_params = dict(params)
    plan_params["tilting_display_mount_actual"] = mount_actual
    parts = plan_tilting_display_print_package(plan_params, two_halves=two_halves)

    if mount_actual == "retainer":
        retainer_screw_d = max(_h11_float(params, "tilting_display_retainer_screw_d", 2.0), 1.2)
        retainer_boss_d = max(retainer_screw_d + 3.2, 5.0)
        pocket_w = module_w + 2.0 * pcb_clearance
        pocket_h = module_h + 2.0 * pcb_clearance
        boss_x = pocket_w / 2.0 + 1.0 + retainer_boss_d / 2.0
        boss_y = pocket_h / 2.0 + 1.0 + retainer_boss_d / 2.0
        panel_w = max(panel_w, 2.0 * (boss_x + retainer_boss_d / 2.0 + 0.8))
        panel_h = max(panel_h, 2.0 * (boss_y + retainer_boss_d / 2.0 + 0.8))

    # GEOMETRIA / obrys na LID.
    if case_w <= 0.0 or case_l <= 0.0:
        add("geometry", "Geometria", "BŁĄD", "Brak prawidłowych wymiarów LID.")
    elif panel_w > case_w - 2.0 or panel_h > case_l - 4.0:
        add("geometry", "Geometria", "BŁĄD", f"Klapka ok. {panel_w:.1f}×{panel_h:.1f} mm nie mieści się bezpiecznie na LID {case_w:.1f}×{case_l:.1f} mm.")
    else:
        margin_x = (case_w - panel_w) / 2.0
        margin_y = (case_l - panel_h) / 2.0
        status = "UWAGA" if margin_x < 3.0 or margin_y < 4.0 else "OK"
        add("geometry", "Geometria", status, f"Klapka {panel_w:.1f}×{panel_h:.1f} mm; zapas LID ok. {margin_x:.1f}/{margin_y:.1f} mm na stronę.")

    # TFT / kieszeń.
    if window_w <= 0 or window_h <= 0 or module_w <= 0 or module_h <= 0:
        add("tft", "TFT", "BŁĄD", "Nieprawidłowe wymiary okna lub modułu TFT.")
    elif window_w > module_w + 1e-6 or window_h > module_h + 1e-6:
        add("tft", "TFT", "BŁĄD", f"Okno {window_w:.1f}×{window_h:.1f} mm jest większe od modułu {module_w:.1f}×{module_h:.1f} mm.")
    else:
        add("tft", "TFT", "OK", f"Okno {window_w:.1f}×{window_h:.1f}; moduł/kieszeń {module_w:.1f}×{module_h:.1f}×{module_depth:.1f} mm; luz {pcb_clearance:.2f} mm.")

    # ZAWIAS.
    ear_d = max(pin_d + 2.6, panel_face_th + 2.2, 5.2)
    bore_d = pin_d + 2.0 * hinge_clearance
    radial_wall = (ear_d - bore_d) / 2.0
    if radial_wall < 0.70:
        add("hinge", "Zawias", "BŁĄD", f"Za mało materiału wokół osi: ok. {radial_wall:.2f} mm.")
    elif radial_wall < 0.90 or hinge_clearance > 0.50:
        add("hinge", "Zawias", "UWAGA", f"Ścianka tulei ok. {radial_wall:.2f} mm; luz osi {hinge_clearance:.2f} mm.")
    else:
        add("hinge", "Zawias", "OK", f"Pin Ø{pin_d:.2f} mm; otwór Ø{bore_d:.2f} mm; ścianka tulei ok. {radial_wall:.2f} mm.")

    if integration == "flush":
        access_d = bore_d + pin_access_extra
        ear_relief = max(hinge_clearance + 0.15, flush_gap)
        if access_d <= pin_d + 0.05:
            add("hinge_access", "Montaż osi H14", "BŁĄD", "Kanał wejściowy pinu nie ma bezpiecznego luzu.")
        else:
            add(
                "hinge_access", "Montaż osi H14", "OK",
                f"Pełne gniazda uszu + wspólna oś; pin wsuwany od strony {pin_entry_side}. "
                f"Otwór boczny Ø{access_d:.2f} mm, luz gniazd uszu ok. {ear_relief:.2f} mm."
            )

    # PRZEWÓD.
    if cable_w < 3.0 or cable_h < 0.8:
        add("cable", "Przewód", "BŁĄD", f"Kanał {cable_w:.1f}×{cable_h:.1f} mm jest zbyt mały dla bezpiecznego prowadzenia przewodu.")
    elif cable_w < 5.0 or cable_h < 1.2:
        add("cable", "Przewód", "UWAGA", f"Kanał {cable_w:.1f}×{cable_h:.1f} mm jest mały — sprawdź rzeczywistą taśmę/przewód.")
    else:
        strain = "S / odciążenie ON" if bool(params.get("tilting_display_strain_relief_enabled", True)) else "prosty / odciążenie OFF"
        add("cable", "Przewód", "OK", f"Kanał {cable_w:.1f}×{cable_h:.1f} mm, tor {strain}.")

    # MOCOWANIE TFT.
    if mount_actual == "project_screws":
        if project_posts_valid:
            add("mount", "Mocowanie", "OK", f"Śruby z projektu; rozstaw {screw_spacing_x:.1f}×{screw_spacing_y:.1f} mm.")
        else:
            add("mount", "Mocowanie", "BŁĄD", "Wybrano śruby z projektu, ale zapisany rozstaw/słupki kolidują z TFT lub oknem.")
    else:
        ret_th = _h11_float(params, "tilting_display_retainer_thickness", 1.8)
        ret_screw = _h11_float(params, "tilting_display_retainer_screw_d", 2.0)
        status = "UWAGA" if ret_th < 1.4 else "OK"
        add("mount", "Mocowanie", status, f"Ramka dociskowa {ret_th:.2f} mm; śruby Ø{ret_screw:.2f} mm; ślepe bossy — front nieprzebity.")

    if integration == "flush":
        if flush_gap < 0.40:
            checks.append({"key": "flush_gap", "label": "Szczelina H8", "status": "UWAGA", "detail": f"{flush_gap:.2f} mm: po realnym teście H13 zalecamy ≥0,40 mm; start H14 = 0,45 mm."})
        elif flush_gap > 0.65:
            checks.append({"key": "flush_gap", "label": "Szczelina H8", "status": "UWAGA", "detail": f"{flush_gap:.2f} mm będzie wyraźnie widoczne po zamknięciu."})
        else:
            checks.append({"key": "flush_gap", "label": "Szczelina H8", "status": "OK", "detail": f"{flush_gap:.2f} mm."})
        motion_clear = max(_h11_float(params, "tilting_display_hinge_motion_clearance", 0.40), 0.0)
        if motion_clear < 0.30:
            checks.append({"key": "hinge_motion", "label": "Luz ruchu H14", "status": "UWAGA", "detail": f"{motion_clear:.2f} mm może nadal klinować ramię na wydruku FDM."})
        elif motion_clear > 0.75:
            checks.append({"key": "hinge_motion", "label": "Luz ruchu H14", "status": "UWAGA", "detail": f"{motion_clear:.2f} mm usuwa dużo materiału wokół zawiasu."})
        else:
            checks.append({"key": "hinge_motion", "label": "Luz ruchu H14", "status": "OK", "detail": f"{motion_clear:.2f} mm; sprawdź TEST 6 ruchu zawiasu."})

    if integration == "separate_base":
        base_w = panel_w + max(8.0, support_w * 2.0)
        if case_w > 0 and base_w > case_w - 1.0:
            checks.append({"key": "a50b_base", "label": "Baza A50B", "status": "BŁĄD", "detail": f"Baza ma ok. {base_w:.1f} mm szerokości i wychodzi poza LID {case_w:.1f} mm."})
        else:
            checks.append({"key": "a50b_base", "label": "Baza A50B", "status": "OK", "detail": f"Osobna baza ok. {base_w:.1f} mm szerokości + 2 otwory montażowe."})

    add("parts", "Elementy", "OK", f"Do wydruku: {len(parts)} części — " + ", ".join(p["stem"].split("_", 1)[1] for p in parts) + ".")

    statuses = [c["status"] for c in checks]
    overall = "BŁĄD" if "BŁĄD" in statuses else ("UWAGA" if "UWAGA" in statuses else "OK")
    return {
        "overall": overall,
        "can_export": overall != "BŁĄD",
        "checks": checks,
        "parts": parts,
        "part_count": len(parts),
        "variant": integration,
        "variant_label": variant_label,
        "mount_actual": mount_actual,
        "panel_w": panel_w,
        "panel_h": panel_h,
    }


def format_tilting_display_calibration_instructions(params):
    """A50H14: jasna instrukcja testu i poprawnego montażu osi po wydruku."""
    params = params or {}
    pcb = max(_h11_float(params, "tilting_display_pcb_clearance", 0.30), 0.0)
    pin_d = max(_h11_float(params, "tilting_display_hinge_pin_d", 2.4), 0.1)
    hinge = max(_h11_float(params, "tilting_display_hinge_clearance", 0.25), 0.0)
    cable_w = max(_h11_float(params, "tilting_display_cable_slot_w", 8.0), 0.0)
    cable_h = max(_h11_float(params, "tilting_display_cable_slot_h", 2.4), 0.0)
    screw_d = max(_h11_float(params, "tilting_display_retainer_screw_d", 2.0), 0.1)
    flush = max(_h11_float(params, "tilting_display_lid_flush_gap", 0.45), 0.0)
    motion = max(_h11_float(params, "tilting_display_hinge_motion_clearance", 0.40), 0.0)
    pin_entry_raw = str(params.get("tilting_display_hinge_pin_entry_side", "right") or "right").strip().lower()
    pin_entry_side = "LEWEJ" if pin_entry_raw in {"left", "lewa", "lewo", "z lewej"} else "PRAWEJ"
    mount = str(params.get("tilting_display_mount_actual", "retainer") or "retainer").strip().lower()
    raw_mode = str(params.get("tilting_display_lid_integration_mode", "flush") or "flush").strip().lower()
    is_flush = not (raw_mode in {"separate_base", "a50b", "classic", "h7"} or "osobna baza" in raw_mode or "na pokrywce" in raw_mode)

    lines = [
        "TEST WYDRUKU TFT — CO ROBISZ I CO SPRAWDZASZ",
        "",
        "CEL: nie drukuj jeszcze całego LID. Najpierw wydrukuj małą próbkę, która sprawdza pasowanie Twojej drukarki i materiału.",
        "",
        "JAK DRUKOWAĆ:",
        "• skala 100% — NIE skaluj modelu w slicerze,",
        "• użyj TEGO SAMEGO materiału, dyszy, warstwy i kompensacji XY, których użyjesz dla finalnego LID/klapki,",
        "• zalecana warstwa 0,20 mm i 3 obrysy; wypełnienie 15–25%,",
        "• bez podpór — ten test ma pokazać rzeczywistą jakość Twojego FDM,",
        "• po wydruku usuń tylko brim/raft i luźne nitki; NIE rozwiercaj elementów przed oceną.",
        "",
        f"TEST 1 — PCB / KIESZEŃ  (aktualny luz: {pcb:.2f} mm na stronę)",
        "Na pierwszym rzędzie są dwa prowadniki U: jeden sprawdza szerokość PCB, drugi wysokość PCB.",
        "Wsuń krawędź prawdziwego modułu TFT w oba prowadniki.",
        "DOBRZE: PCB wchodzi ręką, bez wciskania, ale nie lata wyraźnie na boki.",
        "ZA CIASNO: zwiększ 'Luz kieszeni' o 0,05–0,10 mm i wydrukuj test ponownie.",
        "ZA LUŹNO: zmniejsz 'Luz kieszeni' o 0,05 mm.",
        "",
        f"TEST 2 — ZAWIAS / PIN  (pin Ø{pin_d:.2f} mm, luz {hinge:.2f} mm)",
        "W drugim rzędzie jest krótka tuleja zawiasu i osobny krótki pin. Wsuń pin do tulei i obróć go palcami.",
        "DOBRZE: pin wchodzi bez młotka i obraca się bez zacinania, z małym wyczuwalnym luzem.",
        "ZA CIASNO: zwiększ 'Oś zawiasu Ø / luz' — wartość LUZU o 0,05 mm.",
        "ZA LUŹNO: zmniejsz luz zawiasu o 0,05 mm.",
        "",
        "WAŻNE — TEST 2 sprawdza tylko PASOWANIE średnic. W finalnym H8 nie wciskasz pinu od góry.",
        f"Po wydruku włóż klapkę w jej dwa gniazda, zgraj wszystkie otwory i wsuń długi pin przez fizyczny otwór po {pin_entry_side} stronie LID.",
        "Łeb pinu powinien wejść w boczne gniazdo serwisowe. Pin ma przejść kolejno przez: ściankę LID → ucho klapki → tuleje LID → drugie ucho klapki.",
    ]
    if mount == "retainer":
        lines += [
            "",
            f"TEST 3 — ŚRUBA / ŚLEPY BOSS  (śruba nominalna Ø{screw_d:.2f} mm)",
            "Okrągły słupek ma ten sam otwór pilotujący co boss docisku w klapce.",
            "Wkręć DOCZELOWĄ śrubę ręcznie. Nie używaj wkrętarki na dużym momencie.",
            "DOBRZE: śruba tworzy gwint/łapie pewnie, boss nie pęka i śruba nie obraca się luźno.",
            "Jeżeli śruba nie pasuje mimo poprawnie wpisanej średnicy — NIE drukuj jeszcze pełnej klapki; najpierw skoryguj średnicę/typ śruby albo obróbkę otworu.",
        ]
    else:
        lines += ["", "TEST 3 — pominięty: wybrano mocowanie TFT śrubami z projektu, bez osobnej ramki dociskowej."]
    lines += [
        "",
        f"TEST 4 — PRZEWÓD  (kanał {cable_w:.1f} × {cable_h:.1f} mm)",
        "Prostokątna płytka ma otwór o przekroju kanału przewodu. Przełóż przez niego prawdziwą taśmę/przewód TFT.",
        "DOBRZE: przewód przechodzi swobodnie i nie jest zgniatany na krawędziach.",
        "ZA CIASNO: zwiększ 'Kanał przewodu W / gł.' odpowiednio do rzeczywistej taśmy/przewodu.",
    ]
    if is_flush:
        lines += [
            "",
            f"TEST 5 — H8: SZCZELINA KLAPKA ↔ LID  (aktualnie {flush:.2f} mm)",
            "Na końcu jest ramka z luźnym językiem drukowanym print-in-place. Po ostygnięciu spróbuj poruszyć środkowym językiem.",
            "DOBRZE: język daje się uwolnić palcem i porusza się bez szlifowania.",
            "ZESPAWANY / ZA CIASNO: zwiększ 'Szczelina klapka ↔ LID' o 0,05–0,10 mm.",
            "BARDZO LUŹNY: zmniejsz szczelinę o 0,05 mm.",
            "",
            f"TEST 6 — H14: RZECZYWISTY RUCH ZAWIASU  (lokalny luz ruchu {motion:.2f} mm)",
            "Na końcu testu są trzy osobne części: fragment LID z tuleją, fragment jednego ramienia klapki z uchem oraz krótki pin.",
            "Złóż je pinem i wykonaj kilka pełnych cykli: 0° → 10° → 35° → 90° → 0°.",
            "DOBRZE: ramię nie trze o LID, nie sprężynuje i po powrocie do 0° dochodzi swobodnie do pozycji zamkniętej.",
            "ZA CIASNO / HACZY: zwiększ 'Luz ruchu zawiasu' o 0,05–0,10 mm. Nie szlifuj próbki przed oceną.",
            "WAŻNE: TEST 6 sprawdza dokładnie problem znaleziony na fizycznym wydruku H13 — deformację dolnej krawędzi od strony zawiasu.",
        ]
    else:
        lines += ["", "TEST 5 — nie dotyczy: test szczeliny klapka↔LID jest potrzebny tylko dla wariantu H8 ZLICOWANY Z LID."]
    lines += [
        "",
        "KIEDY DRUKOWAĆ PEŁNY ZESTAW:",
        "Dopiero gdy TEST 1 i TEST 2 są OK, TEST 4 pasuje do prawdziwego przewodu, a przy docisku/H8 także odpowiednio TEST 3, TEST 5 i TEST 6 są OK.",
        "Wtedy wróć do 'SPRAWDŹ GOTOWOŚĆ' i dopiero użyj 'PACZKA DO DRUKU TFT'.",
    ]
    return "\n".join(lines)


class StlSelectionMixin:

        def get_base_filename(self):
            """Zwraca bezpieczną nazwę bazową i naprawia przypadkowe podwojenie całej nazwy."""
            name = safe_filename(self.file_name_entry.get())
            # FIX269L: przy niektórych ścieżkach Nowy/wczytanie nazwa mogła zostać
            # dopisana drugi raz, np. obudowa_v02obudowa_v02. Jeżeli obie połowy
            # są identyczne, zachowujemy tylko jedną.
            if name and len(name) % 2 == 0:
                half = len(name) // 2
                if name[:half] == name[half:]:
                    name = name[:half]
                    try:
                        self.file_name_entry.delete(0, "end")
                        self.file_name_entry.insert(0, name)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return name or "obudowa"

        def _display_bezel_export_ready(self):
            """FIX278O: sprawdza, czy osobna ramka LID może zostać pokazana/wyeksportowana."""
            try:
                display_enabled = bool(self.lid_display_enabled_var.get()) if hasattr(self, "lid_display_enabled_var") else True
                bezel_enabled = bool(self.lid_display_bezel_enabled_var.get()) if hasattr(self, "lid_display_bezel_enabled_var") else False
            except Exception:
                display_enabled, bezel_enabled = True, False
            if not display_enabled:
                self.ui.messagebox.showwarning(
                    "Wyświetlacz LID jest wyłączony",
                    "Najpierw włącz wyświetlacz w ustawieniach LID.",
                    parent=self,
                )
                return False
            if not bezel_enabled:
                self.ui.messagebox.showwarning(
                    "Ramka wciskana jest wyłączona",
                    "Najpierw zaznacz opcję włączenia ramki wyświetlacza wciskanej w otwór.",
                    parent=self,
                )
                return False
            return True

        def _tilting_display_export_ready(self):
            """A50: ruchomy ekran musi być aktywny i mieć obudowę prostokątną."""
            try:
                params = self.read_params()
            except Exception as exc:
                self.ui.messagebox.showerror("Ruchomy ekran A50", str(exc), parent=self)
                return False
            if not bool(params.get("tilting_display_enabled", False)):
                self.ui.messagebox.showwarning(
                    "Ruchomy ekran A50 jest wyłączony",
                    "Włącz 'Ruchomy ekran' w sekcji PRESET / MOTYW / STYL i zastosuj motyw LAB/CONSOLE.",
                    parent=self,
                )
                return False
            if str(params.get("case_shape", "prostokątna") or "prostokątna").strip().lower().startswith("okr"):
                self.ui.messagebox.showwarning("LID z ruchomym TFT", "Ruchomy TFT jest obecnie przeznaczony dla obudowy prostokątnej.", parent=self)
                return False
            if str(params.get("tilting_display_source", "TFT Z PROJEKTU") or "TFT Z PROJEKTU").strip().upper() == "TFT Z PROJEKTU":
                if not bool(params.get("lid_display_enabled", False)):
                    self.ui.messagebox.showwarning(
                        "Brak aktywnego TFT w projekcie",
                        "Źródłem ruchomego TFT jest 'TFT Z PROJEKTU', ale zespół TFT LID jest wyłączony.",
                        parent=self,
                    )
                    return False
                panel_w = max(float(params.get("tilting_display_panel_w", 0.0) or 0.0), float(params.get("tilting_display_source_module_w", 0.0) or 0.0) + 3.2)
                panel_h = max(float(params.get("tilting_display_panel_h", 0.0) or 0.0), float(params.get("tilting_display_source_module_h", 0.0) or 0.0) + 3.2)
                case_w = float(params.get("case_w", 0.0) or 0.0)
                case_l = float(params.get("case_l", 0.0) or 0.0)
                if panel_w > max(case_w - 5.0, case_w * 0.92) + 1e-6 or panel_h > max(case_l - 7.0, case_l * 0.90) + 1e-6:
                    self.ui.messagebox.showerror(
                        "TFT nie mieści się na LID",
                        f"Fizyczny panel ruchomego TFT ma około {panel_w:.1f}×{panel_h:.1f} mm, "
                        f"a LID {case_w:.1f}×{case_l:.1f} mm. CaseLab nie skaluje rzeczywistego TFT.",
                        parent=self,
                    )
                    return False
            return True

        def _export_tilting_display_mode(self, mode, label):
            if not self._tilting_display_export_ready():
                return False
            previous = str(self.export_mode.get() or "assembly")
            try:
                self.export_mode.set(str(mode))
                self.refresh_stl_export_mode_indicator()
                self.set_status_message(f"Eksport STL A50G: {label}")
                self.generate_stl_file()
                return True
            finally:
                try:
                    self.export_mode.set(previous)
                    self.refresh_stl_export_mode_indicator()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def export_tilting_display_panel_stl(self):
            return self._export_tilting_display_mode("tilting_display_panel", "ruchoma klapka TFT")

        def export_tilting_display_retainer_stl(self):
            try:
                params = self.read_params()
                if str(params.get("tilting_display_mount_actual", "retainer")) != "retainer":
                    self.ui.messagebox.showinfo(
                        "Ramka dociskowa nie jest potrzebna",
                        "Wybrany wariant używa mocowania TFT przez ŚRUBY Z PROJEKTU. Osobna ramka dociskowa nie jest generowana.",
                        parent=self,
                    )
                    return False
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return self._export_tilting_display_mode("tilting_display_retainer", "ramka dociskowa TFT")

        def export_tilting_display_base_stl(self):
            """A50H10: eksportuj część wskazaną przez dynamiczny przycisk BAZA/LID.

            A50B ma prawdziwą osobną bazę zawiasu. H7/H8 nadal mają zawias
            integralny z LID i dlatego ten sam przycisk eksportuje nowy LID.
            """
            try:
                params = self.read_params()
                integration = str(params.get("tilting_display_lid_integration_mode", "flush") or "flush").strip().lower()
                separate = integration in {"separate_base", "a50b"} or "osobna baza" in integration
                if separate:
                    return self._export_tilting_display_mode("tilting_display_base", "osobna baza zawiasu A50B")
                mode = "half_upper" if self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID")) else "lid"
            except Exception:
                mode = "lid"
            return self._export_tilting_display_mode(mode, "nowy LID z zawiasem")

        def export_tilting_display_lid_stl(self):
            """A50H10: zawsze eksportuj LID/half_upper przygotowany pod wybrany TFT."""
            try:
                params = self.read_params()
                mode = "half_upper" if self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID")) else "lid"
            except Exception:
                mode = "lid"
            return self._export_tilting_display_mode(mode, "LID / górna część obudowy pod ruchomy TFT")

        def export_tilting_display_pin_stl(self):
            return self._export_tilting_display_mode("tilting_display_pin", "oś / pin zawiasu")

        def export_tilting_display_set_stl(self):
            # To jest jeden STL z małymi częściami rozłożonymi na stole. Nie
            # nazywamy go już pełnym kompletem, bo nie zawiera całego LID.
            return self._export_tilting_display_mode("tilting_display_set", "zestaw na stole: klapka + baza/docisk + pin")

        def _format_tilting_display_readiness(self, report, *, include_parts=True):
            lines = [
                f"Wariant: {report.get('variant_label', '—')}",
                f"Gotowość: {report.get('overall', '—')}",
                "",
            ]
            symbols = {"OK": "OK", "UWAGA": "!", "BŁĄD": "X"}
            for check in report.get("checks", []):
                status = check.get("status", "")
                lines.append(f"[{symbols.get(status, status)}] {check.get('label', '')}: {check.get('detail', '')}")
            if include_parts and report.get("parts"):
                lines += ["", f"CZĘŚCI DO WYDRUKU ({len(report['parts'])}):"]
                for part in report["parts"]:
                    lines.append(f"  • {part['stem']}.stl — {part['label']}")
            return "\n".join(lines)

        def _update_tft_print_readiness_widget(self, report):
            try:
                widget = getattr(self, "tft_print_readiness_status_label", None)
                if widget is None:
                    return
                overall = str(report.get("overall", "—"))
                fg = "#146C2E" if overall == "OK" else ("#8A4B08" if overall == "UWAGA" else "#B00020")
                widget.configure(
                    text=f"{overall} · {report.get('part_count', 0)} części · {report.get('variant_label', '—')}",
                    foreground=fg,
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def check_tilting_display_print_readiness(self, show_dialog=True):
            """A50H14: pokaż lekką kontrolę gotowości bez uruchamiania OpenSCAD."""
            try:
                params = self.read_params()
            except Exception as exc:
                if show_dialog:
                    self.ui.messagebox.showerror("TFT — gotowość do druku", str(exc), parent=self)
                return None
            two_halves = self.is_two_halves_mode(
                params.get("shell_construction_mode", "klasyczna BODY + LID")
            )
            report = analyze_tilting_display_print_readiness(params, two_halves=two_halves)
            self._update_tft_print_readiness_widget(report)
            if show_dialog:
                text = self._format_tilting_display_readiness(report, include_parts=True)
                if report.get("overall") == "BŁĄD":
                    self.ui.messagebox.showerror("TFT — NIEGOTOWE DO DRUKU", text, parent=self)
                elif report.get("overall") == "UWAGA":
                    self.ui.messagebox.showwarning("TFT — GOTOWOŚĆ Z UWAGAMI", text, parent=self)
                else:
                    self.ui.messagebox.showinfo("TFT — GOTOWE DO DRUKU", text, parent=self)
            return report

        def open_tilting_display_assembly_preview(self):
            """A50H14: rozstrzelony podgląd części TFT bez generowania STL."""
            if not self._tilting_display_export_ready():
                return False
            report = self.check_tilting_display_print_readiness(show_dialog=False)
            if not report or not report.get("can_export", False):
                if report:
                    self.ui.messagebox.showerror(
                        "Podgląd montażu TFT",
                        self._format_tilting_display_readiness(report, include_parts=False),
                        parent=self,
                    )
                return False
            try:
                self.set_status_message("A50H14: podgląd montażu / exploded view TFT w OpenSCAD")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.open_scad_in_openscad(mode_override="tilting_display_exploded")
            return True

        def export_tilting_display_print_package(self):
            """A50H10: utwórz kompletną paczkę OSOBNYCH STL do montażu ruchomego TFT."""
            if not self._tilting_display_export_ready():
                return False
            if not self.ensure_export_preflight("Paczka do druku TFT"):
                return False

            try:
                params = self.read_params()
            except Exception as exc:
                self.ui.messagebox.showerror("Paczka do druku TFT", str(exc), parent=self)
                return False

            if not self.ensure_export_state_unchanged("Paczka do druku TFT"):
                return False

            two_halves = self.is_two_halves_mode(
                params.get("shell_construction_mode", "klasyczna BODY + LID")
            )
            report = analyze_tilting_display_print_readiness(params, two_halves=two_halves)
            self._update_tft_print_readiness_widget(report)
            if not report.get("can_export", False):
                self.ui.messagebox.showerror(
                    "Paczka TFT — kontrola niezaliczona",
                    self._format_tilting_display_readiness(report, include_parts=True),
                    parent=self,
                )
                return False
            confirm_text = self._format_tilting_display_readiness(report, include_parts=True)
            confirm_text += "\n\nGenerować tę paczkę STL?"
            if report.get("overall") == "UWAGA":
                confirm_text += "\n\nSą uwagi — możesz kontynuować, jeśli zostały świadomie zaakceptowane."
            if not self.ui.messagebox.askokcancel("A50H14 — PACZKA TFT: KONTROLA", confirm_text, parent=self):
                return False

            parts = report["parts"]
            if not parts:
                self.ui.messagebox.showwarning(
                    "Paczka do druku TFT",
                    "Ruchomy TFT jest wyłączony.",
                    parent=self,
                )
                return False

            base = self.get_base_filename()
            out_dir = self.get_output_dir() / f"{base}_TFT_DO_DRUKU"
            try:
                if out_dir.exists():
                    shutil.rmtree(out_dir)
                export_fs(self).ensure_dir(out_dir, parents=True, exist_ok=True)
            except Exception as exc:
                self.ui.messagebox.showerror(
                    "Paczka do druku TFT",
                    f"Nie można przygotować folderu:\n{out_dir}\n\n{exc}",
                    parent=self,
                )
                return False

            try:
                openscad = self.get_openscad_executable()
            except Exception as exc:
                openscad = None
                self.write_log(f"UWAGA A50H14 TFT package: {exc}")

            ok = []
            failed = []
            scad_only = []
            cancelled = False
            self._open_print_package_progress()
            try:
                total = len(parts)
                for idx, part in enumerate(parts, start=1):
                    mode = part["mode"]
                    stem = part["stem"]
                    scad_path = out_dir / f"{stem}.scad"
                    stl_path = out_dir / f"{stem}.stl"
                    self._set_print_progress(
                        title="A50H14 — PACZKA DO DRUKU TFT",
                        detail=f"{idx}/{total}: {part['label']}",
                        current=idx,
                        total=total,
                    )
                    try:
                        scad_code = self.project_controller.generate_scad(params, mode)
                        export_fs(self).store_text(scad_path, scad_code, encoding="utf-8")
                        self.write_log(f"A50H14 TFT SCAD: {scad_path.name}")
                        if not openscad:
                            scad_only.append(scad_path)
                            continue

                        result = self.run_openscad_stl_export(
                            openscad,
                            scad_path,
                            stl_path,
                            timeout=1800,
                            stage_text=f"OpenSCAD renderuje TFT: {part['label']}",
                        )
                        if result.returncode != 0:
                            failed.append(
                                (part, result.stderr or result.stdout or "OpenSCAD zwrócił błąd")
                            )
                            continue
                        valid, validation_error = self._validate_stl_file(stl_path)
                        if not valid:
                            failed.append((part, validation_error))
                            continue
                        ok.append((part, stl_path))
                        self.write_log(f"OK A50H14 TFT STL: {stl_path}")
                    except Exception as exc:
                        if exc.__class__.__name__ == "PrintExportCancelled":
                            cancelled = True
                            self.write_log(
                                "INFO A50H14: paczka TFT anulowana przez użytkownika"
                            )
                            break
                        failed.append((part, str(exc)))
                        self.write_log(f"BŁĄD A50H14 {part['label']}: {exc}")
            finally:
                self._close_print_package_progress()

            integration = parts[0]["integration"]
            variant_label = parts[0]["variant_label"]
            mount_actual = str(report.get("mount_actual", "retainer") or "retainer")
            pin_d = float(params.get("tilting_display_hinge_pin_d", 2.4) or 2.4)
            flush_gap = float(params.get("tilting_display_lid_flush_gap", 0.35) or 0.35)

            readme_lines = [
                "CASELAB 3D — PACZKA DO DRUKU RUCHOMEGO TFT",
                "=" * 62,
                f"Wariant: {variant_label}",
                f"Projekt: {base}",
                f"Mocowanie TFT: {mount_actual}",
                "",
                "CZĘŚCI:",
            ]
            ok_modes = {p[0]["mode"] for p in ok}
            scad_stems = {x.stem for x in scad_only}
            for part in parts:
                status = (
                    "STL OK"
                    if part["mode"] in ok_modes
                    else ("SCAD" if part["stem"] in scad_stems else "BŁĄD")
                )
                readme_lines.append(
                    f"  {part['stem']}.stl — {part['label']} [{status}]"
                )
                readme_lines.append(f"      DRUK: {part.get('print_hint', '')}")
                readme_lines.append(f"      PODPORY: {part.get('support_hint', '')}")
            readme_lines += [
                "",
                "KONTROLA A50H14:",
            ]
            for check in report.get("checks", []):
                readme_lines.append(f"  [{check['status']}] {check['label']}: {check['detail']}")
            readme_lines += [
                "",
                "MONTAŻ:",
                "  1. Wydrukuj LID / górną część oraz klapkę jako osobne elementy.",
            ]
            if integration == "separate_base":
                readme_lines.append(
                    "  2. Przykręć osobną bazę zawiasu A50B do przygotowanych otworów LID."
                )
                step = 3
            else:
                readme_lines.append(
                    "  2. Zawias jest integralną częścią LID — osobnej bazy nie drukujesz."
                )
                step = 3
            if integration == "flush":
                _pin_side_raw = str(params.get("tilting_display_hinge_pin_entry_side", "right") or "right").strip().lower()
                _pin_side = "LEWEJ" if _pin_side_raw in {"left", "lewa", "lewo", "z lewej"} else "PRAWEJ"
                readme_lines.append(
                    f"  {step}. Włóż klapkę w dwa gniazda uszu H13, zgraj otwory i wsuń pin Ø około {pin_d:.2f} mm przez boczny otwór po {_pin_side} stronie LID."
                )
                readme_lines.append(
                    "      Pin przechodzi: ścianka LID → ucho klapki → tuleje LID → drugie ucho. Łeb siada w bocznym gnieździe serwisowym."
                )
            else:
                readme_lines.append(
                    f"  {step}. Połącz klapkę z zawiasem pinem Ø około {pin_d:.2f} mm."
                )
            step += 1
            if mount_actual.lower() == "retainer":
                readme_lines.append(
                    f"  {step}. Włóż TFT od tyłu klapki i zamontuj ramkę/docisk TFT."
                )
                step += 1
            else:
                readme_lines.append(
                    f"  {step}. Zamocuj TFT śrubami z projektu — osobny docisk nie jest potrzebny."
                )
                step += 1
            readme_lines.append(
                f"  {step}. Ułóż przewód w kanale i sprawdź pełny ruch klapki przed montażem elektroniki."
            )
            if integration == "flush":
                readme_lines += [
                    "",
                    f"H8/H13 FLUSH: szczelina klapka ↔ LID = {flush_gap:.2f} mm; gniazda uszu zawiasu są wycinane automatycznie.",
                ]
            readme_lines += [
                "",
                f"PIN: wydrukowany pin można zastąpić stalowym prętem/drutem Ø około {pin_d:.2f} mm.",
                "SCAD-y są dołączone obok STL jako źródła kontrolne.",
            ]
            readme_path = out_dir / "README_TFT_DO_DRUKU.txt"
            export_fs(self).store_text(readme_path, "\n".join(readme_lines) + "\n", encoding="utf-8")

            manifest = {
                "schema_version": 1,
                "app_version": getattr(self, "APP_VERSION", ""),
                "project": base,
                "variant": integration,
                "variant_label": variant_label,
                "mount_actual": mount_actual,
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "readiness": {
                    "overall": report.get("overall"),
                    "checks": report.get("checks", []),
                    "part_count": report.get("part_count", len(parts)),
                },
                "parts": [
                    {
                        **part,
                        "scad": f"{part['stem']}.scad",
                        "stl": f"{part['stem']}.stl",
                        "stl_ok": part["mode"] in ok_modes,
                    }
                    for part in parts
                ],
            }
            export_fs(self).store_text(out_dir / "manifest_tft_print.json", json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

            zip_path = None
            try:
                zip_path = Path(
                    shutil.make_archive(str(out_dir), "zip", root_dir=out_dir)
                )
            except Exception as exc:
                self.write_log(f"UWAGA A50H14 ZIP TFT: {exc}")

            try:
                self.refresh_export_after_preset()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if cancelled:
                self.ui.messagebox.showinfo(
                    "Paczka TFT anulowana",
                    f"Operacja została anulowana. Gotowe STL: {len(ok)}/{len(parts)}\n\n"
                    f"Folder:\n{out_dir.resolve()}",
                    parent=self,
                )
                return False
            if openscad and failed:
                details = "\n".join(
                    f"• {part['stem']}: {err}" for part, err in failed[:4]
                )
                self.ui.messagebox.showwarning(
                    "Paczka TFT niepełna",
                    f"Wygenerowano STL: {len(ok)}/{len(parts)}.\n\n{details}\n\n"
                    f"Folder:\n{out_dir.resolve()}",
                    parent=self,
                )
                return False
            if not openscad:
                self.ui.messagebox.showwarning(
                    "Paczka TFT — tylko SCAD",
                    f"Nie znaleziono OpenSCAD. Wygenerowano {len(scad_only)} osobnych plików SCAD.\n\n"
                    f"Folder:\n{out_dir.resolve()}",
                    parent=self,
                )
                return False

            filenames = "\n".join(f"• {path.name}" for _, path in ok)
            zip_line = f"\n\nZIP:\n{zip_path.resolve()}" if zip_path else ""
            self.ui.messagebox.showinfo(
                "PACZKA DO DRUKU TFT — GOTOWA",
                f"Wariant: {variant_label}\n\n"
                f"Wygenerowano {len(ok)}/{len(parts)} osobnych STL:\n{filenames}\n\n"
                f"Folder:\n{out_dir.resolve()}{zip_line}",
                parent=self,
            )
            return True

        def show_tilting_display_calibration_instructions(self):
            """A50H14: pokaż dokładną instrukcję testu wydruku z bieżącymi luzami."""
            try:
                params = self.read_params()
                text = format_tilting_display_calibration_instructions(params)
            except Exception as exc:
                self.ui.messagebox.showerror("Test wydruku TFT", str(exc), parent=self)
                return False
            self.ui.messagebox.showinfo("A50H14 — JAK WYKONAĆ TEST WYDRUKU TFT", text, parent=self)
            return True

        def open_tilting_display_calibration_test_in_openscad(self):
            """A50H14: podgląd małej płytki/próbek kalibracyjnych przed drukiem."""
            if not self._tilting_display_export_ready():
                return False
            try:
                self.set_status_message("A50H14: podgląd TESTU WYDRUKU TFT w OpenSCAD")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.open_scad_in_openscad(mode_override="tilting_display_calibration_test")
            return True

        def export_tilting_display_calibration_test(self):
            """A50H14: wygeneruj mały STL + SCAD + jasne README testu pasowania."""
            if not self._tilting_display_export_ready():
                return False
            try:
                params = self.read_params()
            except Exception as exc:
                self.ui.messagebox.showerror("Test wydruku TFT", str(exc), parent=self)
                return False

            two_halves = self.is_two_halves_mode(
                params.get("shell_construction_mode", "klasyczna BODY + LID")
            )
            report = analyze_tilting_display_print_readiness(params, two_halves=two_halves)
            self._update_tft_print_readiness_widget(report)
            if not report.get("can_export", False):
                self.ui.messagebox.showerror(
                    "Test wydruku TFT — geometria niegotowa",
                    self._format_tilting_display_readiness(report, include_parts=False),
                    parent=self,
                )
                return False

            instructions = format_tilting_display_calibration_instructions(params)
            short = (
                "CaseLab wygeneruje MAŁY test zamiast całego LID.\n\n"
                "Wydrukuj go w SKALI 100% i DOKŁADNIE tym samym materiałem/ustawieniami, "
                "których użyjesz dla finalnej klapki.\n\n"
                "Po wydruku sprawdź kolejno: PCB → zawias/pin → śrubę docisku → przewód → "
                "szczelinę H8 (jeśli H8).\n\n"
                "Pełna instrukcja zostanie zapisana obok STL. Generować test?"
            )
            if not self.ui.messagebox.askokcancel("A50H14 — TEST WYDRUKU TFT", short, parent=self):
                return False

            base = self.get_base_filename()
            out_dir = self.get_output_dir() / f"{base}_TFT_TEST_KALIBRACJI"
            try:
                if out_dir.exists():
                    shutil.rmtree(out_dir)
                export_fs(self).ensure_dir(out_dir, parents=True, exist_ok=True)
            except Exception as exc:
                self.ui.messagebox.showerror(
                    "Test wydruku TFT",
                    f"Nie można przygotować folderu:\n{out_dir}\n\n{exc}",
                    parent=self,
                )
                return False

            scad_path = out_dir / "TFT_TEST_KALIBRACJI.scad"
            stl_path = out_dir / "TFT_TEST_KALIBRACJI.stl"
            readme_path = out_dir / "README_JAK_WYKONAC_TEST_TFT.txt"
            export_fs(self).store_text(readme_path, instructions + "\n", encoding="utf-8")

            try:
                scad_code = self.project_controller.generate_scad(params, "tilting_display_calibration_test")
                export_fs(self).store_text(scad_path, scad_code, encoding="utf-8")
            except Exception as exc:
                self.ui.messagebox.showerror("Test wydruku TFT — SCAD", str(exc), parent=self)
                return False

            try:
                openscad = self.get_openscad_executable()
            except Exception:
                openscad = None

            if not openscad:
                self.ui.messagebox.showwarning(
                    "Test wydruku TFT — tylko SCAD",
                    "Nie znaleziono OpenSCAD. Zapisano plik SCAD i pełną instrukcję testu.\n\n"
                    f"Folder:\n{out_dir.resolve()}",
                    parent=self,
                )
                return False

            self._open_print_package_progress()
            try:
                self._set_print_progress(
                    title="A50H14 — TEST WYDRUKU TFT",
                    detail="OpenSCAD renderuje małą próbkę kalibracyjną…",
                    current=1,
                    total=1,
                )
                result = self.run_openscad_stl_export(
                    openscad, scad_path, stl_path,
                    timeout=600,
                    stage_text="OpenSCAD renderuje TEST WYDRUKU TFT",
                )
            except Exception as exc:
                self.ui.messagebox.showerror("Test wydruku TFT — OpenSCAD", str(exc), parent=self)
                return False
            finally:
                self._close_print_package_progress()

            if result.returncode != 0:
                self.ui.messagebox.showerror(
                    "Test wydruku TFT — błąd OpenSCAD",
                    result.stderr or result.stdout or "OpenSCAD zwrócił błąd.",
                    parent=self,
                )
                return False
            valid, validation_error = self._validate_stl_file(stl_path)
            if not valid:
                self.ui.messagebox.showerror("Test wydruku TFT — STL", validation_error, parent=self)
                return False

            try:
                zip_path = Path(shutil.make_archive(str(out_dir), "zip", root_dir=out_dir))
            except Exception:
                zip_path = None

            try:
                self.set_status_message("A50H14: TEST WYDRUKU TFT gotowy — wydrukuj przed pełnym LID")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            msg = (
                "TEST WYDRUKU TFT jest gotowy.\n\n"
                "1. Wydrukuj TFT_TEST_KALIBRACJI.stl w skali 100%.\n"
                "2. Użyj tych samych ustawień drukarki co dla finalnego LID.\n"
                "3. NIE rozwiercaj próbek przed oceną.\n"
                "4. Sprawdź PCB, zawias/pin, śrubę, przewód i — dla H8 — szczelinę.\n"
                "5. Dokładne kryteria OK / ZA CIASNO / ZA LUŹNO są w README.\n\n"
                f"Folder:\n{out_dir.resolve()}"
            )
            if zip_path:
                msg += f"\n\nZIP:\n{zip_path.resolve()}"
            self.ui.messagebox.showinfo("A50H14 — TEST WYDRUKU GOTOWY", msg, parent=self)
            return True

        def open_tilting_display_section_in_openscad(self):
            """A50H10: otwórz diagnostyczny półprzekrój klapki z TFT i dociskiem."""
            if not self._tilting_display_export_ready():
                return False
            try:
                self.set_status_message("A50H14: przekrój montażowy TFT w OpenSCAD")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.open_scad_in_openscad(mode_override="tilting_display_section")
            return True

        def open_display_bezel_in_openscad(self):
            """FIX278O: otwiera wyłącznie wciskaną ramkę jako osobny model SCAD."""
            if not self._display_bezel_export_ready():
                return
            try:
                self.set_status_message("OpenSCAD: tylko ramka wciskana wyświetlacza LID")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.open_scad_in_openscad(mode_override="display_bezel")

        def export_display_bezel_stl(self):
            """FIX278O: eksportuje wyłącznie wciskaną ramkę do osobnego pliku STL."""
            if not self._display_bezel_export_ready():
                return
            try:
                self.export_mode.set("display_bezel")
                self.refresh_stl_export_mode_indicator()
                self.set_status_message("Eksport STL: tylko ramka wciskana wyświetlacza LID")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.generate_stl_file()

        def open_display_bezel_fit_test_in_openscad(self):
            """FIX278T: otwiera mały narożnik ramki do próbnego wydruku pasowania."""
            if not self._display_bezel_export_ready():
                return
            try:
                self.set_status_message("OpenSCAD: testowy narożnik pasowania ramki LID")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.open_scad_in_openscad(mode_override="display_bezel_fit_test")

        def export_display_bezel_fit_test_stl(self):
            """FIX278T: eksportuje mały narożnik ramki jako osobny próbny STL."""
            if not self._display_bezel_export_ready():
                return
            try:
                previous = self.export_mode.get()
                self.export_mode.set("display_bezel_fit_test")
                self.refresh_stl_export_mode_indicator()
                self.set_status_message("Eksport STL: testowy narożnik pasowania ramki LID")
                self.generate_stl_file()
                self.export_mode.set(previous)
                self.refresh_stl_export_mode_indicator()
            except Exception as e:
                self.ui.messagebox.showerror("Błąd eksportu testu ramki", str(e), parent=self)

        def open_display_bezel_fit_segment_in_openscad(self):
            """FIX278U: otwiera regulowany prosty odcinek ramki do próbnego wydruku profilu."""
            if not self._display_bezel_export_ready():
                return
            try:
                self.set_status_message("OpenSCAD: prosty odcinek testowy ramki LID")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.open_scad_in_openscad(mode_override="display_bezel_fit_segment")

        def export_display_bezel_fit_segment_stl(self):
            """FIX278U: eksportuje regulowany prosty odcinek ramki jako osobny STL."""
            if not self._display_bezel_export_ready():
                return
            try:
                previous = self.export_mode.get()
                self.export_mode.set("display_bezel_fit_segment")
                self.refresh_stl_export_mode_indicator()
                self.set_status_message("Eksport STL: prosty odcinek testowy ramki LID")
                self.generate_stl_file()
                self.export_mode.set(previous)
                self.refresh_stl_export_mode_indicator()
            except Exception as e:
                self.ui.messagebox.showerror("Błąd eksportu odcinka testowego ramki", str(e), parent=self)

        def select_display_bezel_in_stl_selector(self):
            """FIX278O: ustawia ramkę jako bieżący wybór i otwiera selektor części STL."""
            if not self._display_bezel_export_ready():
                return
            self._stl_selected_parts = ["display_bezel"]
            self.refresh_stl_export_mode_indicator()
            self.open_stl_parts_selector()

        def _get_stl_selection_catalog(self):
            # FIX277M: części możliwe do pokazania i eksportu jako osobne bryły.
            return [
                ("wall_front", "Ściana FRONT"),
                ("wall_back", "Ściana BACK"),
                ("wall_left", "Ściana LEFT"),
                ("wall_right", "Ściana RIGHT"),
                ("bottom", "Dno BODY"),
                ("lid", "Pokrywka / górna połówka"),
                ("panel_front", "Panel 1 — FRONT"),
                ("panel_back", "Panel 2 — BACK"),
                ("display_clamp", "Ramka dociskowa wyświetlacza"),
                ("display_bezel", "Ozdobna ramka wyświetlacza LID"),
                ("tilting_display_panel", "Ruchoma klapka TFT A50G"),
                ("tilting_display_retainer", "Ramka dociskowa TFT A50G"),
                ("tilting_display_base", "Baza / zawias ruchomego ekranu (legacy)"),
                ("tilting_display_set", "Ruchomy ekran A50 — panel + baza"),
                ("battery_cover", "Klapka LiPo"),
                ("lightpipe", "Light-pipe CLEAR (transparentny)"),
                ("lightpipe_holder", "LED holder BLACK / ekran"),
                ("lightpipe_pair", "Light-pipe CLEAR + BLACK — obok siebie"),
            ]

        def _get_selected_stl_parts(self):
            catalog = dict(self._get_stl_selection_catalog())
            selected = getattr(self, "_stl_selected_parts", None)
            if not selected:
                selected = ["panel_front", "panel_back"]
            return [key for key in selected if key in catalog]

        def refresh_stl_export_mode_indicator(self, event=None):
            """FIX277R: pokazuje w Podglądzie rzeczywisty tryb używany przez eksport STL."""
            try:
                mode = str(self.export_mode.get() or "assembly") if hasattr(self, "export_mode") else "assembly"
            except Exception:
                mode = "assembly"
            labels = {
                "assembly": "Tryb eksportu: Assembly",
                "selection": "Tryb eksportu: Wybrane części",
                "body": "BODY",
                "lid": "LID",
                "half_lower": "Dolna połówka",
                "half_upper": "Górna połówka",
                "panel_front": "Panel 1 — FRONT",
                "panel_back": "Panel 2 — BACK",
                "display_clamp": "Ramka dociskowa wyświetlacza",
                "display_bezel": "Ozdobna ramka wyświetlacza LID",
                "tilting_display_panel": "Ruchoma klapka TFT A50G",
                "tilting_display_retainer": "Ramka dociskowa TFT A50G",
                "tilting_display_base": "Baza / zawias ruchomego ekranu (legacy)",
                "tilting_display_set": "Ruchomy ekran A50 — panel + baza",
                "battery_cover": "Klapka LiPo",
                "lightpipe": "Light-pipe CLEAR (transparentny)",
                "lightpipe_clear": "Light-pipe CLEAR (transparentny)",
                "lightpipe_holder": "LED holder BLACK / ekran",
                "lightpipe_pair": "Light-pipe CLEAR + BLACK",
            }
            try:
                label = labels.get(mode, f"Tryb eksportu: {mode}")
                if not str(label).startswith("Tryb eksportu:"):
                    label = "Tryb eksportu: " + str(label)
                self.stl_export_mode_status_var.set(label)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                count = len(self._get_selected_stl_parts())
                self.stl_selected_parts_summary_var.set(f"Wybrano: {count} element{'y' if count != 1 else ''}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def set_preview_stl_export_mode(self, mode):
            """FIX277R: szybki wybór Assembly / Wybrane części bez zmiany widoczności podglądu."""
            if mode not in ("assembly", "selection"):
                return
            if mode == "selection" and not self._get_selected_stl_parts():
                self.ui.messagebox.showwarning("Brak części", "Najpierw wybierz co najmniej jedną część STL.", parent=self)
                return
            try:
                self.export_mode.set(mode)
            except Exception:
                return
            self.refresh_stl_export_mode_indicator()
            try:
                self.schedule_autosave()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                if mode == "assembly":
                    self.set_status_message("Eksport STL: całe złożenie Assembly")
                else:
                    self.set_status_message(f"Eksport STL: {len(self._get_selected_stl_parts())} wybranych części jako osobne bryły")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def open_stl_parts_selector(self):
            # FIX277M: wybór jednej, dwóch lub wielu części do podglądu i jednego STL.
            win = self.ui.tk.Toplevel(self)
            win.title("Wybór części OpenSCAD / STL")
            win.transient(self)
            win.resizable(False, False)
            try:
                win.grab_set()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            outer = self.ui.ttk.Frame(win, padding=12)
            outer.pack(fill="both", expand=True)
            self.ui.tk.Label(
                outer,
                text=(
                    "Zaznacz jedną, dwie lub wiele części. W trybie razem zostaną zapisane "
                    "w jednym STL jako osobne, niepołączone bryły. W slicerze użyj funkcji "
                    "Rozdziel na obiekty / Split to objects."
                ),
                wraplength=560,
                justify="left",
            ).pack(anchor="w", fill="x", pady=(0, 10))

            current = set(self._get_selected_stl_parts())
            vars_map = {}
            grid = self.ui.tk.Frame(outer)
            grid.pack(fill="x")
            for idx, (key, label) in enumerate(self._get_stl_selection_catalog()):
                var = self.ui.tk.BooleanVar(value=key in current)
                vars_map[key] = var
                self.ui.tk.Checkbutton(grid, text=label, variable=var).grid(
                    row=idx // 2, column=idx % 2, sticky="w", padx=(0, 22), pady=3
                )

            options = self.ui.ttk.LabelFrame(outer, text="Rozmieszczenie w jednym STL", padding=8)
            options.pack(fill="x", pady=(12, 8))
            gap_var = self.ui.tk.StringVar(value=str(getattr(self, "_stl_selection_gap", 12.0)))
            self.ui.tk.Label(options, text="Odstęp między bryłami [mm]:").pack(side="left")
            self.ui.tk.Entry(options, textvariable=gap_var, width=8).pack(side="left", padx=(6, 12))
            self.ui.tk.Label(options, text="Każda część pozostaje niezależną powłoką.", foreground="#555555").pack(side="left")

            def collect(show_error=True):
                chosen = [key for key, var in vars_map.items() if bool(var.get())]
                if not chosen:
                    if show_error:
                        self.ui.messagebox.showwarning("Brak wyboru", "Zaznacz co najmniej jedną część.", parent=win)
                    return None
                try:
                    gap = max(2.0, float(str(gap_var.get()).replace(",", ".")))
                except Exception:
                    if show_error:
                        self.ui.messagebox.showwarning("Nieprawidłowy odstęp", "Wpisz poprawną wartość odstępu w milimetrach.", parent=win)
                    return None
                self._stl_selected_parts = chosen
                self._stl_selection_gap = gap
                self.refresh_stl_export_mode_indicator()
                return chosen

            def apply_preview():
                chosen = collect()
                if not chosen:
                    return
                try:
                    self.schedule_autosave()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.set_status_message(
                        f"Podgląd wybranych części: {len(chosen)} osobnych brył; tryb assembly bez zmian"
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                win.destroy()
                self.open_scad_in_openscad(mode_override="selection")

            def apply_only():
                chosen = collect()
                if not chosen:
                    return
                try:
                    self.schedule_autosave()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.set_status_message(
                        f"Zapamiętano {len(chosen)} części STL; widoczność assembly i tryb eksportu bez zmian"
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                win.destroy()

            def apply_for_stl_export():
                chosen = collect()
                if not chosen:
                    return
                self.export_mode.set("selection")
                self.refresh_stl_export_mode_indicator()
                try:
                    self.schedule_autosave()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.set_status_message(
                        f"Eksport STL ustawiony na {len(chosen)} wybranych części jako osobne bryły"
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                win.destroy()

            def set_exact(keys):
                keys = set(keys)
                for key, var in vars_map.items():
                    var.set(key in keys)

            quick = self.ui.tk.Frame(outer)
            quick.pack(fill="x", pady=(4, 8))
            self.ui.tk.Button(quick, text="Tylko panel 1", command=lambda: set_exact(["panel_front"])).pack(side="left", padx=(0, 5))
            self.ui.tk.Button(quick, text="Tylko panel 2", command=lambda: set_exact(["panel_back"])).pack(side="left", padx=5)
            self.ui.tk.Button(quick, text="Panele 1 + 2", command=lambda: set_exact(["panel_front", "panel_back"])).pack(side="left", padx=5)
            self.ui.tk.Button(quick, text="Tylko ramka LID", command=lambda: set_exact(["display_bezel"])).pack(side="left", padx=5)
            self.ui.tk.Button(quick, text="LP CLEAR", command=lambda: set_exact(["lightpipe"])).pack(side="left", padx=5)
            self.ui.tk.Button(quick, text="LP BLACK", command=lambda: set_exact(["lightpipe_holder"])).pack(side="left", padx=5)
            self.ui.tk.Button(quick, text="LP CLEAR+BLACK", command=lambda: set_exact(["lightpipe_pair"])).pack(side="left", padx=5)
            self.ui.tk.Button(quick, text="Wszystkie", command=lambda: set_exact(vars_map.keys())).pack(side="left", padx=5)
            self.ui.tk.Button(quick, text="Wyczyść", command=lambda: set_exact([])).pack(side="left", padx=5)

            buttons = self.ui.tk.Frame(outer)
            buttons.pack(fill="x", pady=(6, 0))
            self.ui.tk.Button(buttons, text="Zapamiętaj wybór", command=apply_only).pack(side="right", padx=(6, 0))
            self.ui.tk.Button(buttons, text="Ustaw do eksportu STL", command=apply_for_stl_export).pack(side="right", padx=6)
            self.ui.tk.Button(buttons, text="Pokaż wybrane w OpenSCAD", command=apply_preview).pack(side="right", padx=6)
            self.ui.tk.Button(buttons, text="Anuluj", command=win.destroy).pack(side="right", padx=6)

            win.update_idletasks()
            try:
                x = self.winfo_rootx() + max(20, (self.winfo_width() - win.winfo_width()) // 2)
                y = self.winfo_rooty() + max(20, (self.winfo_height() - win.winfo_height()) // 2)
                win.geometry(f"+{x}+{y}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def _append_stl_selection_scad(self, scad_code, selected_parts, gap):
            # FIX277M: układ niezależnych brył w jednym pliku SCAD/STL.
            selected_parts = list(selected_parts or [])
            if not selected_parts:
                selected_parts = ["panel_front", "panel_back"]
            gap = max(2.0, float(gap or 12.0))
            selected_lid_body = "if (shell_two_halves) half_upper(); else lid();"
            try:
                params_now = self.read_params()
                if approved_test3_half_upper_reference_available(params_now):
                    ref = bundled_resource_path("reference_geometry", "TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl")
                    if Path(ref).is_file():
                        ref_scad = str(ref).replace("\\", "/").replace(chr(34), '\\"')
                        selected_lid_body = (
                            f'translate([{-TEST3_APPROVED_REFERENCE_CENTER_X:.9f}, '
                            f'{-TEST3_APPROVED_REFERENCE_CENTER_Y:.9f}, 0]) '
                            f'import("{ref_scad}", convexity=20);'
                        )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            calls = []
            for idx, key in enumerate(selected_parts):
                col = idx % 3
                row = idx // 3
                module = {
                    "wall_front": "selected_wall_front",
                    "wall_back": "selected_wall_back",
                    "wall_left": "selected_wall_left",
                    "wall_right": "selected_wall_right",
                    "bottom": "selected_bottom",
                    "lid": "selected_lid",
                    "panel_front": "panel_front",
                    "panel_back": "panel_back",
                    "display_clamp": "lid_display_clamp",
                    "display_bezel": "lid_display_bezel",
                    "battery_cover": "battery_bottom_cover",
                    "lightpipe": "lightpipe_clear_print_set",
                    "lightpipe_clear": "lightpipe_clear_print_set",
                    "lightpipe_holder": "lightpipe_holder_print_set",
                    "lightpipe_pair": "lightpipe_pair_print_set",
                }.get(key)
                if module:
                    calls.append(f"translate([{col} * selection_pitch, -{row} * selection_pitch, 0]) {module}();")

            addon = '''

    // ============================================================================
    // FIX277M — WYBRANE CZĘŚCI JAKO OSOBNE BRYŁY W JEDNYM STL
    // Po imporcie do slicera użyj: Rozdziel na obiekty / Split to objects.
    // ============================================================================
    selection_gap = {gap:.4f};
    selection_pitch = max(case_w, case_l) + selection_gap + 20;
    module selected_body_source() {
        if (shell_two_halves) half_lower();
        else body();
    }
    module selected_wall_front() {
        intersection() {
            selected_body_source();
            translate([0, -case_l/2 + wall_front/2, case_h/2])
                cube([case_w + 4, wall_front + 0.8, case_h + 4], center=true);
        }
    }
    module selected_wall_back() {
        intersection() {
            selected_body_source();
            translate([0, case_l/2 - wall_back/2, case_h/2])
                cube([case_w + 4, wall_back + 0.8, case_h + 4], center=true);
        }
    }
    module selected_wall_left() {
        intersection() {
            selected_body_source();
            translate([-case_w/2 + wall_left/2, 0, case_h/2])
                cube([wall_left + 0.8, case_l + 4, case_h + 4], center=true);
        }
    }
    module selected_wall_right() {
        intersection() {
            selected_body_source();
            translate([case_w/2 - wall_right/2, 0, case_h/2])
                cube([wall_right + 0.8, case_l + 4, case_h + 4], center=true);
        }
    }
    module selected_bottom() {
        intersection() {
            selected_body_source();
            translate([0, 0, bottom/2])
                cube([case_w + 4, case_l + 4, bottom + 0.8], center=true);
        }
    }
    module selected_lid() {
        __Z111_SELECTED_LID_BODY__
    }

    ''' + "\n".join(calls) + "\n"
            addon = addon.replace("{gap:.4f}", f"{gap:.4f}")
            addon = addon.replace("__Z111_SELECTED_LID_BODY__", selected_lid_body)
            return scad_code + addon
