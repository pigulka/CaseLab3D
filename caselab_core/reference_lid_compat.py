from __future__ import annotations

from caselab_core.io_port import application_io as io_fs
import hashlib
import math
import struct
import tempfile
from pathlib import Path


Z46_REFERENCE_SIGNATURE = {
    "case_w": 71.0,
    "case_l": 86.2,
    "case_h": 30.5,
    "shell_split_z": 18.3,
    "wall_front": 2.4,
    "wall_back": 2.4,
    "wall_left": 2.0,
    "wall_right": 2.0,
    "corner_r": 5.0,
    "lid_th": 2.2,
}

# Referencyjny STL Z46 jest nierozciągalny w swojej podstawowej postaci.
# Tolerancja ma wyłącznie pochłaniać różnice zapisu float.
Z46_REFERENCE_TOLERANCE_MM = 0.06

# Z76 — kalibrowany rdzeń mechaniki TFT zapisany w SAFE Z46.
# Wariant adaptowany NIE skaluje tego obszaru. Rozsuwane są wyłącznie
# zewnętrzne pasy pokrywy, tak aby LID dostał aktualne case_w/case_l,
# a wnęka 0°, zawias, kanał osi i USB-C zachowały wymiar 1:1.
Z46_CORE_SIGNATURE = {
    "lid_inside_tft_zero_outer_w": 56.8,
    "lid_inside_tft_zero_outer_h": 47.2,
    "lid_inside_tft_zero_wall": 1.6,
    "lid_inside_tft_zero_depth": 8.4,
    "lid_inside_tft_zero_floor_th": 1.5,
    "lid_inside_tft_zero_top_gap": 0.9,
}
Z46_CORE_TOLERANCE_MM = 0.08

# Z79R1 — sam wymiar kuwety 0° nie wystarcza do uznania innego projektu
# za zgodny z mechanicznym rdzeniem Z46. Referencja powstała dla TFT
# 47 x 35 mm z oknem 38 x 32 mm i mechaniką H8/flush.
# Inny moduł/okno musi przejść przez generator parametryczny, bo inaczej
# mieszamy zawias i kieszeń jednego TFT z klapką drugiego.
Z46_TFT_MECHANICAL_SIGNATURE = {
    "lid_display_window_w": 38.0,
    "lid_display_window_h": 32.0,
    "lid_display_pocket_w": 47.0,
    "lid_display_pocket_h": 35.0,
}
Z46_TFT_MECHANICAL_TOLERANCE_MM = 0.15
Z46_REFERENCE_FEATURE_X = 0.0
Z46_REFERENCE_FEATURE_Y = 15.0

# Bbox oryginalnego STL jest centrowany wokół tych współrzędnych.
# Te wartości są też używane od Z56 przez bezbooleanowy merge Mini3D.
Z46_REFERENCE_CENTER_X = 193.04853057861328
Z46_REFERENCE_CENTER_Y = 129.08528900146484


# Z110 — zatwierdzona przez użytkownika geometria produkcyjnego half_upper dla
# bieżącego TEST3. Pełny historyczny podpis pozostaje tu jako dokumentacja
# wymiarowa. Z114 rozpoznaje zablokowany wariant po niezmiennym rdzeniu obudowy
# i widocznym module TFT; edytowalne pola wnęki 0°/USB-C nie odrzucają wzorca.
TEST3_APPROVED_REFERENCE_SIGNATURE = {
    "case_w": 71.0,
    "case_l": 87.0,
    "case_h": 31.7,
    "shell_split_z": 15.6,
    "shell_upper_h": 16.1,
    "shell_upper_top_th": 2.4,
    "wall_front": 2.8,
    "wall_back": 2.8,
    "wall_left": 2.2,
    "wall_right": 2.2,
    "corner_r": 5.0,
    "lid_th": 2.2,
    "lid_display_window_w": 38.0,
    "lid_display_window_h": 32.0,
    "lid_display_pocket_w": 47.0,
    "lid_display_pocket_h": 35.0,
    "lid_inside_tft_zero_x": 0.0,
    "lid_inside_tft_zero_y": 15.0,
    "lid_inside_tft_zero_outer_w": 56.8,
    "lid_inside_tft_zero_outer_h": 47.2,
    "lid_inside_tft_zero_wall": 1.6,
    "lid_inside_tft_zero_depth": 8.4,
    "lid_inside_tft_zero_floor_th": 1.5,
    "lid_inside_tft_zero_top_gap": 0.9,
    "lid_inside_usb_x": -14.0,
    "lid_inside_usb_y": 40.7,
    "lid_inside_usb_inner_w": 21.0,
    "lid_inside_usb_inner_h": 8.0,
    "lid_inside_usb_depth": 15.5,
    "lid_inside_usb_z_from_roof": 8.4,
    "lid_inside_usb_wall": 1.4,
    "lid_inside_usb_floor_th": 1.4,
    "lid_inside_usb_wire_w": 5.0,
    "lid_inside_usb_wire_h": 3.0,
}
TEST3_APPROVED_REFERENCE_TOLERANCE_MM = 0.035
TEST3_APPROVED_REFERENCE_CENTER_X = (157.549 + 228.549) / 2.0
TEST3_APPROVED_REFERENCE_CENTER_Y = (85.5853 + 172.585) / 2.0


def approved_test3_half_upper_reference_available(params) -> bool:
    """Rozpoznaje rodzinę TEST3, dla której można użyć wzorca Z110 1:1.

    Z110-Z112 miały guard zbyt restrykcyjny: do decyzji o użyciu zatwierdzonego
    BACK-FLUSH LID-a wciągnięto poboczne flagi pseudo-panelu BACK, jointu oraz
    pełny zestaw parametrów USB-C. W realnej sesji użytkownika drobna różnica
    któregoś z tych pól powodowała powrót do starego generatora proceduralnego,
    mimo że fizyczny korpus 71x87 i mechanika TFT pozostawały dokładnie TEST3.

    Z113 nadal błędnie traktował edytowalne wymiary wnęki 0° jako część
    podpisu referencji. Aktualny TEST3 ma w sesji wartości 59.96 x 45.96 mm,
    więc program odrzucał zatwierdzony STL i wracał do wadliwej geometrii
    proceduralnej, mimo że obudowa i moduł TFT nie uległy zmianie.

    Od Z114 źródłem prawdy dla zablokowanego wariantu są wymiary obudowy,
    podział, ścianki oraz widoczny moduł/otwór TFT. Parametry wewnętrznej wnęki
    0° i USB-C nie mogą wyłączyć wzorca zatwierdzonego fizycznym wydrukiem.
    Świadoma zmiana obudowy albo wymiarów modułu/okna TFT nadal przełącza na
    generator parametryczny.

    Z115 rozdziela te dwa tryby jednoznacznie. Wyłączony edytor parametryczny
    zachowuje zatwierdzony wydruk Z110 mimo historycznych wartości zapisanych
    w nieaktywnych polach. Włączony edytor oznacza natomiast świadomą zmianę
    wnętrza LID-a (TFT 0° i/lub USB-C), więc wzorzec zostaje wyłączony, a STL
    powstaje z bieżących parametrów. Dzięki temu zmiana położenia lub wymiaru
    nie jest pozorną edycją przykrytą importem starej bryły.
    """
    p = _as_dict(params)

    # Wystarczy jeden z dwóch jednoznacznych sygnałów ruchomego TFT. W części
    # starszych projektów/ścieżek read_params pole lid_mode może być puste,
    # dlatego nie wolno uzależniać poprawnego LID-a wyłącznie od niego.
    lid_mode = str(p.get("lid_mode", "") or "").strip().lower()
    tilting_on = _bool(p.get("tilting_display_enabled", False), False)
    if lid_mode != "tilting_tft" and not tilting_on:
        return False

    # To jest przełącznik źródła geometrii, nie tylko element interfejsu.
    # W trybie edycji dokładna, ale stała referencja Z110 nie może przesłonić
    # nowych wymiarów/położeń kieszeni TFT oraz USB-C.
    if _bool(p.get("z47_parametric_tft_pocket_enabled", False), False):
        return False

    tol = 0.08
    locked_shell_signature = {
        "case_w": 71.0,
        "case_l": 87.0,
        "case_h": 31.7,
        "shell_split_z": 15.6,
        "shell_upper_h": 16.1,
        "shell_upper_top_th": 2.4,
        "wall_front": 2.8,
        "wall_back": 2.8,
        "wall_left": 2.2,
        "wall_right": 2.2,
        "corner_r": 5.0,
        "lid_th": 2.2,
        "lid_display_window_w": 38.0,
        "lid_display_window_h": 32.0,
        "lid_display_pocket_w": 47.0,
        "lid_display_pocket_h": 35.0,
    }
    for key, expected in locked_shell_signature.items():
        actual = _float(p, key, None)
        if actual is None or abs(actual - expected) > tol:
            return False
    return True

# Chroniony obszar funkcjonalny. Wszystkie wierzchołki wewnątrz niego
# przesuwają się wyłącznie translacją X/Y, nigdy skalowaniem.
# Obejmuje pełną kuwetę 56.8 x 47.2, zawias H15S i strefę USB-C.
Z46_PROTECT_X_MIN = -31.0
Z46_PROTECT_X_MAX = 31.0
Z46_PROTECT_Y_MIN = -18.0
Z46_PROTECT_Y_MAX = 40.0

# Adaptujemy tylko większe obudowy i tylko w rozsądnym zakresie. Zmniejszanie
# mogłoby ścisnąć pas pomiędzy mechaniką TFT a zewnętrzną ścianą.
Z46_ADAPT_MAX_W = 91.0
Z46_ADAPT_MAX_L = 106.0


def _as_dict(params):
    if isinstance(params, dict):
        return params
    try:
        return dict(params or {})
    except Exception:
        return {}


def _float(params, key, default=None):
    try:
        if key not in params:
            return default
        return float(params.get(key))
    except (TypeError, ValueError):
        return default


def _bool(value, default=False):
    if value is None:
        return bool(default)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"0", "false", "off", "no", "nie"}:
            return False
        if text in {"1", "true", "on", "yes", "tak"}:
            return True
    return bool(value)


def safe_z46_reference_compatible(params) -> bool:
    """True tylko dla projektu zgodnego wymiarowo z kalibrowanym LID Z46."""
    params = _as_dict(params)
    tol = Z46_REFERENCE_TOLERANCE_MM
    for key, expected in Z46_REFERENCE_SIGNATURE.items():
        actual = _float(params, key, None)
        if actual is None or abs(actual - expected) > tol:
            return False
    return True


def safe_z46_reference_mismatch(params) -> dict[str, tuple[float | None, float]]:
    """Zwraca różniące się pola; pomocne w logu/diagnostyce."""
    params = _as_dict(params)
    out = {}
    tol = Z46_REFERENCE_TOLERANCE_MM
    for key, expected in Z46_REFERENCE_SIGNATURE.items():
        actual = _float(params, key, None)
        if actual is None or abs(actual - expected) > tol:
            out[key] = (actual, expected)
    return out


def safe_z46_tft_mechanics_compatible(params) -> bool:
    """Czy bieżący ruchomy TFT jest tym samym rdzeniem mechanicznym co Z46."""
    params = _as_dict(params)
    if not _bool(params.get("tilting_display_enabled", False), False):
        return False

    tol = Z46_TFT_MECHANICAL_TOLERANCE_MM
    for key, expected in Z46_TFT_MECHANICAL_SIGNATURE.items():
        actual = _float(params, key, None)
        if actual is None or abs(actual - expected) > tol:
            return False

    raw_mode = str(params.get("tilting_display_lid_integration_mode", "flush") or "flush").strip().lower()
    flush_aliases = {
        "flush", "zlicowany", "zlicowany z lid", "zlicowany z lid — h8",
        "zlicowany z lid - h8", "zlicowany z pokrywką", "zlicowany z pokrywka",
        "integrated",
    }
    return raw_mode in flush_aliases


def repair_legacy_tft_project_params(params):
    """Z80: niedestrukcyjna migracja mechaniki ruchomego TFT.

    Z79R1 usuwał zapisane W/H klapki i zbyt szeroko ingerował w projekt.
    Z80 zachowuje *wszystkie* dane wybranego TFT (preset, okno, moduł,
    kieszeń, śruby, panel W/H, pozycję) i migruje wyłącznie historyczny
    tryb integracji zawiasu H7 -> H8/flush, gdy zapis jednoznacznie pochodzi
    z linii, w której parametr flush_gap już istniał.

    Funkcja zwraca kopię słownika i listę wykonanych zmian. Nigdy nie zmienia
    tft_model_preset ani wymiarów TFT.
    """
    out = dict(params) if isinstance(params, dict) else {}
    changes = []
    if not _bool(out.get("tilting_display_enabled", False), False):
        return out, changes

    version = str(out.get("_app_version", "") or "").strip().upper()
    # Linie po H8, które mogły zachować historyczne "classic" podczas
    # kolejnych napraw Z71..Z79R1. Starszych, świadomie klasycznych projektów
    # nie dotykamy.
    affected = {"Z71", "Z72", "Z73", "Z74", "Z75", "Z76", "Z77", "Z78", "Z79", "Z79R1", "Z80", "Z80R1", "Z81"}
    raw_mode = str(out.get("tilting_display_lid_integration_mode", "") or "").strip().lower()
    has_h8_fields = "tilting_display_lid_flush_gap" in out and "tilting_display_hinge_motion_clearance" in out
    if version in affected and raw_mode == "classic" and has_h8_fields:
        out["tilting_display_lid_integration_mode"] = "flush"
        changes.append("legacy_h7_to_h8")

    # Tylko diagnostyczny marker; żadnych pól geometrii TFT nie usuwamy.
    if changes:
        out["_z80_non_destructive_tft_migration"] = True
    return out, changes


def restore_z91_legacy_tft_wall_holes(params):
    """Z92: cofnij wyłącznie automatyczne wyłączenie otworu wykonane przez Z91.

    Z91 błędnie uznał samodzielny ``Okno OLED/TFT`` na ścianie za geometrię,
    którą trzeba wyłączyć po dodaniu ruchomego TFT w LID. Użytkownik potwierdził,
    że ten otwór ma pozostać. Przy otwarciu projektu zapisanego przez Z91
    przywracamy tylko elementy oznaczone markerem ``_z91_legacy_tft_disabled``.
    """
    import copy
    data = copy.deepcopy(_as_dict(params))
    changes = []
    holes = data.get("holes", []) or []
    for index, item in enumerate(holes):
        if not isinstance(item, dict) or not bool(item.get("_z91_legacy_tft_disabled", False)):
            continue
        item["enabled"] = True
        item.pop("_z91_legacy_tft_disabled", None)
        item.pop("_z91_legacy_tft_source_wall", None)
        changes.append({
            "index": index,
            "name": str(item.get("name", "Okno OLED/TFT")),
            "wall": str(item.get("wall", "")),
        })
    return data, changes


def legacy_tft_zero_receiver_seed(params):
    """Z92: startowe X/Y/W/H kieszeni 0° przy konwersji starego TFT na ruchomy.

    Stare projekty posiadały pola ``lid_display_*``, ale nie znały
    ``lid_inside_tft_zero_*``. Pozostawienie nowych kontrolek z globalnymi
    domyślnymi Z46 (Y=15, 56.8x47.2) przesuwało kieszeń odbiorczą względem
    klapki. Seed korzysta z rzeczywistych wymiarów starego TFT i naśladuje
    AUTO receiver z generatora 3D.
    """
    data = _as_dict(params)

    # Z93 — STALE Z46 DEFAULT DETECTOR.
    # Część starych projektów była otwierana/zapisywana przez wersje Z90-Z92
    # zanim migracja kieszeni 0° została dopracowana. Wtedy brakujące pola
    # lid_inside_tft_zero_* mogły zostać utrwalone jako GLOBALNE domyślne Z46:
    # X=0, Y=15, W=56.8, H=47.2. Dla innego TFT (np. 28x14 / 36x24)
    # nie jest to świadoma geometria użytkownika, tylko odziedziczony default.
    zero_keys = (
        "lid_inside_tft_zero_x", "lid_inside_tft_zero_y",
        "lid_inside_tft_zero_outer_w", "lid_inside_tft_zero_outer_h",
    )
    has_zero_fields = any(k in data for k in zero_keys)
    stale_z46_defaults = False
    if has_zero_fields:
        try:
            zx = float(data.get("lid_inside_tft_zero_x", 0.0) or 0.0)
            zy = float(data.get("lid_inside_tft_zero_y", 15.0) or 15.0)
            zw = float(data.get("lid_inside_tft_zero_outer_w", 56.8) or 56.8)
            zh = float(data.get("lid_inside_tft_zero_outer_h", 47.2) or 47.2)
            ww0 = float(data.get("lid_display_window_w", 0.0) or 0.0)
            wh0 = float(data.get("lid_display_window_h", 0.0) or 0.0)
            mw0 = float(data.get("lid_display_pocket_w", 0.0) or 0.0)
            mh0 = float(data.get("lid_display_pocket_h", 0.0) or 0.0)
            is_exact_z46_default = (
                abs(zx - 0.0) <= 1e-6 and abs(zy - 15.0) <= 1e-6
                and abs(zw - 56.8) <= 1e-6 and abs(zh - 47.2) <= 1e-6
            )
            # Referencyjny Z46 używa innej, większej mechaniki. Jeżeli zapisane
            # parametry starego TFT wyraźnie od niej odbiegają, te cztery wartości
            # traktujemy jako skażony default, nie jako świadomy wybór.
            source_is_not_z46 = (
                ww0 > 0 and wh0 > 0 and
                (abs(ww0 - 36.0) > 0.25 or abs(wh0 - 29.0) > 0.25
                 or abs(mw0 - 47.0) > 0.25 or abs(mh0 - 35.0) > 0.25)
            )
            stale_z46_defaults = bool(is_exact_z46_default and source_is_not_z46)
        except Exception:
            stale_z46_defaults = False

    if has_zero_fields and not stale_z46_defaults:
        return None
    try:
        x = _float(data, "lid_display_x", 0.0) or 0.0
        y = _float(data, "lid_display_y", 0.0) or 0.0
        ww = max(_float(data, "lid_display_window_w", 0.0) or 0.0, 0.1)
        wh = max(_float(data, "lid_display_window_h", 0.0) or 0.0, 0.1)
        mw = max(_float(data, "lid_display_pocket_w", ww) or ww, ww)
        mh = max(_float(data, "lid_display_pocket_h", wh) or wh, wh)
        wall = 1.60
        margin = max((mw-ww)/2.0 + 1.5, (mh-wh)/2.0 + 1.5, 2.0)
        panel_w = max(ww + 2.0*margin, mw + 3.2)
        panel_h = max(wh + 2.0*margin, mh + 3.2)

        # AUTO dla starych projektów zazwyczaj wybiera ramkę dociskową.
        # Sprawdzamy jednak istniejący rozstaw słupków tak samo jak runtime.
        spx = max(_float(data, "lid_display_screw_spacing_x", 0.0) or 0.0, 0.0)
        spy = max(_float(data, "lid_display_screw_spacing_y", 0.0) or 0.0, 0.0)
        post_d = max(_float(data, "lid_display_post_d", 4.5) or 4.5, 2.4)
        pr = post_d/2.0; px = spx/2.0; py = spy/2.0
        posts_enabled = bool(data.get("lid_display_posts_enabled", True))
        valid_posts = posts_enabled and spx > post_d+2.0 and spy > post_d+2.0
        valid_posts = valid_posts and (px+pr <= mw/2.0+3.0 and py+pr <= mh/2.0+3.0)
        valid_posts = valid_posts and (px-pr >= ww/2.0+0.35 or py-pr >= wh/2.0+0.35)
        if not valid_posts:
            boss_d = 5.2  # retainer screw 2.0 + 3.2
            rp_w = mw + 0.70; rp_h = mh + 0.70
            boss_x = rp_w/2.0 + 1.0 + boss_d/2.0
            boss_y = rp_h/2.0 + 1.0 + boss_d/2.0
            panel_w = max(panel_w, 2.0*(boss_x + boss_d/2.0 + 0.8))
            panel_h = max(panel_h, 2.0*(boss_y + boss_d/2.0 + 0.8))

        receiver_min_w = mw + 2.0*0.40 + 2.0*wall
        receiver_min_h = mh + 2.0*0.40 + 2.0*wall
        outer_w = max(receiver_min_w, panel_w - 1.0)
        outer_h = max(receiver_min_h, panel_h - 1.0)

        case_w = max(_float(data, "case_w", outer_w+10.0) or outer_w+10.0, 1.0)
        case_l = max(_float(data, "case_l", outer_h+10.0) or outer_h+10.0, 1.0)
        lid_gap = max(_float(data, "lid_gap", 0.30) or 0.30, 0.0)
        rim_wall = max(_float(data, "lid_rim_wall", 1.60) or 1.60, 0.40)
        case_wall = max(*[max(_float(data, k, 2.0) or 2.0, 1.0) for k in ("wall_front","wall_back","wall_left","wall_right")])
        safe_margin = case_wall + lid_gap + rim_wall + 0.90
        max_w = max(case_w - 2.0*(safe_margin + abs(x)), receiver_min_w)
        max_h = max(case_l - 2.0*(safe_margin + abs(y)), receiver_min_h)
        outer_w = min(outer_w, max_w)
        outer_h = min(outer_h, max_h)
        return {
            "lid_inside_tft_zero_enabled": True,
            "lid_inside_tft_zero_x": round(x, 3),
            "lid_inside_tft_zero_y": round(y, 3),
            "lid_inside_tft_zero_outer_w": round(outer_w, 3),
            "lid_inside_tft_zero_outer_h": round(outer_h, 3),
        }
    except Exception:
        return None


def canonicalize_legacy_tft_zero_receiver_params(params):
    """Z95: jedno źródło prawdy dla fizycznej kieszeni TFT w pozycji 0°.

    Korekta jest wykonywana tylko dla aktywnego ruchomego TFT na LID i tylko
    wtedy, gdy pola kieszeni 0° są brakujące albo nadal zawierają dokładny,
    globalny default Z46 (0 / 15 / 56.8 / 47.2) dla INNEGO TFT.

    Świadomie zmienione X/Y/W/H pozostają nietknięte. Zwracamy kopię danych
    i listę napraw, aby ten sam wynik mógł być używany przez GUI, 2D, Mini3D,
    generator SCAD oraz zapis projektu.
    """
    data = _as_dict(params)

    try:
        present = _bool(data.get("tft_system_enabled", data.get("tilting_display_enabled", False)), False)
        location = str(data.get("tft_mount_location", "POKRYWKA / LID") or "POKRYWKA / LID").strip().upper()
        lid_type = str(data.get("tft_lid_type", "RUCHOMY / UCHYLNY TFT") or "").strip().upper()
        moving = _bool(data.get("tilting_display_enabled", False), False) or lid_type.startswith("RUCHOMY")
        on_lid = location.startswith("POKRYWKA") or location.startswith("LID")
    except Exception:
        return data, []

    if not (present and on_lid and moving):
        return data, []

    seed = legacy_tft_zero_receiver_seed(data)
    if not seed:
        return data, []

    normalized = dict(data)
    normalized.update(seed)
    return normalized, ["legacy_tft_zero_receiver_canonicalized"]


def safe_z46_reference_adaptable(params) -> bool:
    """Czy można bezpiecznie rozsunąć tylko zewnętrzne pasy SAFE Z46.

    Z89: transformacja SAFE jest WYŁĄCZNIE adaptacją XY. Dlatego wszystkie
    parametry, które zmieniają przekrój Z, wysokość połówki albo grubości ścian,
    muszą pozostać identyczne z referencją Z46. Wcześniej Z76 pozwalał na zmianę
    case_h/shell_split_z/wall_*, co dawało LID z innego modelu na poprawnym BODY.
    Rdzeń TFT nadal nie jest skalowany.
    """
    params = _as_dict(params)
    # Z108: SAFE Z46 zawiera fizyczną mechanikę ruchomego TFT oraz wnękę USB-C.
    # Nie jest neutralną pokrywą, więc nawet zgodny wymiarowo korpus bez ruchomego
    # TFT nie może dostać tej referencji. Wcześniej exact LID mógł w takim
    # projekcie "przemycić" cały zestaw Z46 tylko dlatego, że W/L/H pasowały.
    if safe_z46_reference_compatible(params):
        return safe_z46_tft_mechanics_compatible(params)
    if _bool(params.get("z47_parametric_tft_pocket_enabled", False), False):
        return False
    if not _bool(params.get("tilting_display_enabled", False), False):
        return False
    if not _bool(params.get("lid_inside_tft_zero_enabled", False), False):
        return False

    # Z89 — twarda zgodność przekroju/ścian. Piecewise warp zmienia tylko X/Y,
    # więc nie wolno używać SAFE, jeśli projekt ma inną wysokość podziału,
    # grubości ścian, narożnik lub grubość LID.
    fixed_keys = (
        "case_h", "shell_split_z",
        "wall_front", "wall_back", "wall_left", "wall_right",
        "corner_r", "lid_th",
    )
    fixed_tol = Z46_REFERENCE_TOLERANCE_MM
    for key in fixed_keys:
        expected = Z46_REFERENCE_SIGNATURE[key]
        actual = _float(params, key, None)
        if actual is None or abs(actual - expected) > fixed_tol:
            return False

    case_w = _float(params, "case_w", None)
    case_l = _float(params, "case_l", None)
    if case_w is None or case_l is None:
        return False
    if case_w < Z46_REFERENCE_SIGNATURE["case_w"] - Z46_REFERENCE_TOLERANCE_MM:
        return False
    if case_l < Z46_REFERENCE_SIGNATURE["case_l"] - Z46_REFERENCE_TOLERANCE_MM:
        return False
    if case_w > Z46_ADAPT_MAX_W or case_l > Z46_ADAPT_MAX_L:
        return False

    for key, expected in Z46_CORE_SIGNATURE.items():
        actual = _float(params, key, expected)
        if actual is None or abs(actual - expected) > Z46_CORE_TOLERANCE_MM:
            return False

    # Z79R1: nie adaptuj mechaniki Z46 do innego TFT.
    if not safe_z46_tft_mechanics_compatible(params):
        return False

    target_x = _float(params, "lid_inside_tft_zero_x", Z46_REFERENCE_FEATURE_X)
    target_y = _float(params, "lid_inside_tft_zero_y", Z46_REFERENCE_FEATURE_Y)
    if target_x is None or target_y is None:
        return False

    # Po przesunięciu rdzeń nadal musi zostawić zewnętrzny pas materiału.
    if -case_w / 2.0 + 1.2 >= Z46_PROTECT_X_MIN + (target_x - Z46_REFERENCE_FEATURE_X):
        return False
    if case_w / 2.0 - 1.2 <= Z46_PROTECT_X_MAX + (target_x - Z46_REFERENCE_FEATURE_X):
        return False
    if -case_l / 2.0 + 1.2 >= Z46_PROTECT_Y_MIN + (target_y - Z46_REFERENCE_FEATURE_Y):
        return False
    if case_l / 2.0 - 1.2 <= Z46_PROTECT_Y_MAX + (target_y - Z46_REFERENCE_FEATURE_Y):
        return False
    return True


def safe_z46_reference_available(params) -> bool:
    """True, gdy bieżący tryb może faktycznie użyć SAFE Z46.

    Z108 ograniczył referencję do zgodnej mechaniki ruchomego TFT.
    Z109 doprecyzowuje semantykę: po włączeniu parametrycznego edytora LID
    ``z47_parametric_tft_pocket_enabled`` generator świadomie omija referencyjny
    STL, więc helper także musi zwrócić False. Dzięki temu 2D/Mini3D i exact
    nie mogą jednocześnie deklarować dwóch różnych źródeł geometrii.
    """
    params = _as_dict(params)
    if _bool(params.get("z47_parametric_tft_pocket_enabled", False), False):
        return False
    if not safe_z46_tft_mechanics_compatible(params):
        return False
    if safe_z46_reference_compatible(params):
        return True
    return safe_z46_reference_adaptable(params)




def procedural_usb_pocket_fallback_required(params) -> bool:
    """True, gdy SAFE Z46 nie może być użyty, ale projekt niesie pełną konfigurację wnęki USB-C.

    W starszej linii SAFE pole ``lid_inside_usb_pocket_enabled`` było celowo gaszone,
    ponieważ fizyczna wnęka znajdowała się już w referencyjnym STL Z46. Po zmianie
    wymiarów obudowy referencja może stać się niezgodna i generator przechodzi wtedy
    na tor proceduralny. W takim przypadku wyłączenie flagi usuwałoby fizyczną wnękę,
    mimo że 2D nadal pokazuje jej sprawdzone wymiary. Ten helper rozpoznaje właśnie
    taki fallback i pozwala zachować wnękę proceduralnie.
    """
    p = _as_dict(params)
    if _bool(p.get("z47_parametric_tft_pocket_enabled", False), False):
        return False
    if safe_z46_reference_available(p):
        return False
    if not _bool(p.get("tilting_display_enabled", False), False):
        return False
    if str(p.get("lid_mode", "") or "").strip().lower() != "tilting_tft":
        return False
    required = (
        "lid_inside_usb_x", "lid_inside_usb_y",
        "lid_inside_usb_inner_w", "lid_inside_usb_inner_h",
        "lid_inside_usb_depth", "lid_inside_usb_z_from_roof",
        "lid_inside_usb_wall", "lid_inside_usb_floor_th",
    )
    if not all(key in p for key in required):
        return False
    try:
        return (
            float(p["lid_inside_usb_inner_w"]) > 0.2
            and float(p["lid_inside_usb_inner_h"]) > 0.2
            and float(p["lid_inside_usb_depth"]) > 0.2
            and float(p["lid_inside_usb_wall"]) > 0.2
            and float(p["lid_inside_usb_floor_th"]) > 0.2
        )
    except (TypeError, ValueError):
        return False


def effective_lid_inside_usb_pocket_present(params) -> bool:
    """Czy fizyczna wnęka USB-C powinna być widoczna w modelu/podglądzie."""
    p = _as_dict(params)
    if safe_z46_reference_available(p):
        return True
    if _bool(p.get("lid_inside_usb_pocket_enabled", False), False):
        return True
    return procedural_usb_pocket_fallback_required(p)

def _axis_map(v, old_min, old_max, new_min, new_max, keep_min, keep_max, shift):
    """Ciągłe piecewise-affine mapowanie: rdzeń tylko przesuwamy."""
    kept_min = keep_min + shift
    kept_max = keep_max + shift
    if v <= keep_min:
        den = keep_min - old_min
        if den <= 1e-9:
            return kept_min
        t = (v - old_min) / den
        return new_min + t * (kept_min - new_min)
    if v >= keep_max:
        den = old_max - keep_max
        if den <= 1e-9:
            return kept_max
        t = (v - keep_max) / den
        return kept_max + t * (new_max - kept_max)
    return v + shift


def _normal(v0, v1, v2):
    ax, ay, az = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
    bx, by, bz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
    nx = ay * bz - az * by
    ny = az * bx - ax * bz
    nz = ax * by - ay * bx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length <= 1e-20:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)


def _read_binary_stl(path: Path):
    raw = Path(path).read_bytes()
    if len(raw) < 84:
        raise ValueError(f"STL za krótki: {path}")
    count = struct.unpack_from("<I", raw, 80)[0]
    expected = 84 + count * 50
    if len(raw) < expected:
        raise ValueError(f"Niepełny binarny STL: {path}")
    triangles = []
    off = 84
    for _ in range(count):
        vals = struct.unpack_from("<12fH", raw, off)
        triangles.append((
            (vals[3], vals[4], vals[5]),
            (vals[6], vals[7], vals[8]),
            (vals[9], vals[10], vals[11]),
            vals[12],
        ))
        off += 50
    return triangles


def _bbox(triangles):
    xs, ys = [], []
    for tri in triangles:
        for v in tri[:3]:
            xs.append(v[0] - Z46_REFERENCE_CENTER_X)
            ys.append(v[1] - Z46_REFERENCE_CENTER_Y)
    return min(xs), max(xs), min(ys), max(ys)


def prepare_z46_reference_for_params(params, reference_path) -> Path | None:
    """Zwróć właściwy STL SAFE Z46 dla aktualnego projektu.

    - zgodny projekt: oryginalny plik 1:1;
    - większy projekt z tym samym rdzeniem TFT: kopia z rozciągniętymi WYŁĄCZNIE
      zewnętrznymi pasami X/Y;
    - pozostałe przypadki: None, wtedy generator idzie torem parametrycznym.
    """
    params = _as_dict(params)
    reference_path = Path(reference_path)
    if not reference_path.is_file():
        return None
    # Z108: nigdy nie zwracaj mechanicznego STL Z46 dla zwykłej pokrywy.
    if not safe_z46_reference_available(params):
        return None
    if safe_z46_reference_compatible(params):
        return reference_path
    if not safe_z46_reference_adaptable(params):
        return None

    case_w = float(params["case_w"])
    case_l = float(params["case_l"])
    target_x = _float(params, "lid_inside_tft_zero_x", Z46_REFERENCE_FEATURE_X) or 0.0
    target_y = _float(params, "lid_inside_tft_zero_y", Z46_REFERENCE_FEATURE_Y) or 0.0
    dx = target_x - Z46_REFERENCE_FEATURE_X
    dy = target_y - Z46_REFERENCE_FEATURE_Y

    key_payload = (
        f"Z76|{reference_path.stat().st_size}|{case_w:.5f}|{case_l:.5f}|"
        f"{target_x:.5f}|{target_y:.5f}|{Z46_PROTECT_X_MIN:.3f}|{Z46_PROTECT_X_MAX:.3f}|"
        f"{Z46_PROTECT_Y_MIN:.3f}|{Z46_PROTECT_Y_MAX:.3f}"
    ).encode("ascii")
    digest = hashlib.sha256(key_payload).hexdigest()[:20]
    cache_dir = Path(tempfile.gettempdir()) / "caselab3d_z46_adapted"
    io_fs.ensure_directory(cache_dir, parents=True, exist_ok=True)
    out = cache_dir / f"z46_adapt_{digest}.stl"
    if out.is_file() and out.stat().st_size > 84:
        return out

    triangles = _read_binary_stl(reference_path)
    old_x0, old_x1, old_y0, old_y1 = _bbox(triangles)
    new_x0, new_x1 = -case_w / 2.0, case_w / 2.0
    new_y0, new_y1 = -case_l / 2.0, case_l / 2.0

    # Dodatkowy twardy guard na wypadek nietypowego/starego STL.
    if not (old_x0 < Z46_PROTECT_X_MIN < Z46_PROTECT_X_MAX < old_x1):
        return None
    if not (old_y0 < Z46_PROTECT_Y_MIN < Z46_PROTECT_Y_MAX < old_y1):
        return None
    if not (new_x0 < Z46_PROTECT_X_MIN + dx < Z46_PROTECT_X_MAX + dx < new_x1):
        return None
    if not (new_y0 < Z46_PROTECT_Y_MIN + dy < Z46_PROTECT_Y_MAX + dy < new_y1):
        return None

    records = bytearray()
    for v0, v1, v2, attr in triangles:
        verts = []
        for v in (v0, v1, v2):
            lx = v[0] - Z46_REFERENCE_CENTER_X
            ly = v[1] - Z46_REFERENCE_CENTER_Y
            nx = _axis_map(lx, old_x0, old_x1, new_x0, new_x1,
                           Z46_PROTECT_X_MIN, Z46_PROTECT_X_MAX, dx)
            ny = _axis_map(ly, old_y0, old_y1, new_y0, new_y1,
                           Z46_PROTECT_Y_MIN, Z46_PROTECT_Y_MAX, dy)
            verts.append((nx + Z46_REFERENCE_CENTER_X,
                          ny + Z46_REFERENCE_CENTER_Y,
                          v[2]))
        n = _normal(verts[0], verts[1], verts[2])
        records.extend(struct.pack(
            "<12fH",
            n[0], n[1], n[2],
            verts[0][0], verts[0][1], verts[0][2],
            verts[1][0], verts[1][1], verts[1][2],
            verts[2][0], verts[2][1], verts[2][2],
            int(attr),
        ))

    header = b"CaseLab3D Z76 SAFE Z46 adaptive outer bands; TFT core 1:1"[:80].ljust(80, b" ")
    payload = header + struct.pack("<I", len(triangles)) + bytes(records)
    tmp = out.with_suffix(".tmp")
    io_fs.save_bytes(tmp, payload)
    tmp.replace(out)
    return out
