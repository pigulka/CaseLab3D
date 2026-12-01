"""Most desktop -> lokalny viewer WebGL CaseLab 3D (FIX278W1718).

Viewer działa w lekkim oknie aplikacyjnym Edge/Chrome. Projekt jest przekazywany
przez atomowo zapisywany JSON, a strona odświeża geometrię tylko po zmianie
numeru rewizji. Nie wymaga internetu.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_app.ui_state_manager import io_adapter as _ui_io_adapter
io_fs = _ui_io_adapter()
import copy
import hashlib
import json
import os
import socket
import struct
import subprocess
import threading
import sys
import time
import urllib.request
import uuid
import webbrowser
from pathlib import Path

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
expand_corner_wrap_preview_holes = _domain_symbol("caselab_core.compound_preset_tools", "expand_corner_wrap_preview_holes")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
merge_text_aliases = _domain_symbol("caselab_core.text_aliases", "merge_text_aliases")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
bundled_resource_path = _domain_symbol("caselab_app.resource_paths", "bundled_resource_path")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
prepare_z46_reference_for_params = _domain_symbol("caselab_app.reference_lid_compat", "prepare_z46_reference_for_params")
safe_z46_reference_available = _domain_symbol("caselab_app.reference_lid_compat", "safe_z46_reference_available")
effective_lid_inside_usb_pocket_present = _domain_symbol("caselab_app.reference_lid_compat", "effective_lid_inside_usb_pocket_present")
approved_test3_half_upper_reference_available = _domain_symbol("caselab_app.reference_lid_compat", "approved_test3_half_upper_reference_available")
TEST3_APPROVED_REFERENCE_CENTER_X = _domain_symbol("caselab_app.reference_lid_compat", "TEST3_APPROVED_REFERENCE_CENTER_X")
TEST3_APPROVED_REFERENCE_CENTER_Y = _domain_symbol("caselab_app.reference_lid_compat", "TEST3_APPROVED_REFERENCE_CENTER_Y")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
ScadEngineProcessRunner = _domain_symbol("caselab_core.scad_engine_port", "ScadEngineProcessRunner")
ProcessCancelledError = _domain_symbol("caselab_core.scad_engine_port", "ProcessCancelledError")


EXACT_PART_ORDER = (
    "body", "lid", "feature_body", "feature_lid",
    "panel_front", "panel_back", "display_clamp", "battery_cover",
)
PART_LABELS = {
    "body": "BODY",
    "lid": "LID",
    "feature_body": "NAPIS BODY",
    "feature_lid": "NAPIS LID",
    "panel_front": "PANEL FRONT",
    "panel_back": "PANEL BACK",
    "display_clamp": "DOCISK TFT",
    "battery_cover": "KLAPKA LiPo",
}
STATE_LABELS = {"render": "render", "cache": "cache"}


def _ordered_modes(modes) -> list[str]:
    """Zwróć unikalne tryby w stabilnej kolejności diagnostycznej."""
    unique = {str(mode) for mode in (modes or []) if str(mode)}
    return [mode for mode in EXACT_PART_ORDER if mode in unique] + sorted(unique.difference(EXACT_PART_ORDER))


def _part_diagnostics(all_modes, changed_modes) -> dict[str, str]:
    """Stan per część używany przez manifest i pasek statusu Mini 3D."""
    changed = set(changed_modes or [])
    return {mode: ("render" if mode in changed else "cache") for mode in _ordered_modes(all_modes)}


def _format_part_diagnostics(states: dict[str, str]) -> str:
    return " | ".join(f"{PART_LABELS.get(mode, mode.upper())}: {STATE_LABELS.get(state, state)}" for mode, state in states.items())


def _root(app) -> Path:
    """Katalog danych roboczych wspólny dla GUI i procesu serwera.

    W PyInstaller --onefile każdy proces ma osobny katalog _MEIPASS, dlatego
    runtime nie może być zapisywany obok __file__. Używamy katalogu EXE.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def _runtime_dir(app) -> Path:
    # R9.11B: ta sama zmienna środowiskowa co serwer WWW i runtime_paths.
    override = os.environ.get("CASELAB_WEB_RUNTIME_DIR", "").strip()
    path = Path(override).resolve() if override else _root(app) / "web" / "runtime"
    io_fs.ensure_directory(path, parents=True, exist_ok=True)
    return path


def _normalize_openscad_candidate(app, value) -> str | None:
    """A50H4: zamień dowolne źródło ścieżki OpenSCAD na istniejący plik CLI.

    Mini3D nie może zależeć od tego, czy zakładka Eksport została już zbudowana.
    Akceptujemy więc zarówno openscad.exe/com, jak i katalog instalacji.
    """
    raw = str(value or "").strip().strip('"')
    if not raw:
        return None
    try:
        candidate = Path(raw).expanduser()
        if candidate.is_dir():
            for name in ("openscad.com", "openscad.exe", "OpenSCAD.exe"):
                found = candidate / name
                if found.is_file():
                    candidate = found
                    break
            else:
                return None
        if not candidate.is_file():
            return None
        try:
            prefer_cli = getattr(app, "prefer_openscad_cli_path", None)
            if callable(prefer_cli):
                preferred = Path(str(prefer_cli(candidate)))
                if preferred.is_file():
                    candidate = preferred
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return str(candidate.resolve())
    except Exception:
        return None


def _resolve_mini3d_openscad(app) -> str:
    """A50H7: lekki resolver ścieżki OpenSCAD bez uruchamiania procesu.

    Ta funkcja jest używana także przez częstą synchronizację lekkiego Mini3D,
    dlatego NIE wolno tu wykonywać ``openscad --version``, testu Manifold ani
    automatycznej detekcji skanującej instalację. W normalnej pracy odczytujemy
    wyłącznie już znane źródła i kończymy natychmiast po pierwszym poprawnym.

    Cięższe API runtime pozostaje dostępne dla jawnych operacji eksportu,
    przycisku Status/Test i dokładnego renderu na żądanie.
    """
    # 1. Bieżące pole GUI — najważniejsze źródło po ręcznym wskazaniu EXE.
    var = getattr(app, "openscad_path_var", None)
    if var is not None:
        try:
            resolved = _normalize_openscad_candidate(app, var.get())
            if resolved:
                app._mini3d_resolved_openscad = resolved
                return resolved
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # 2. Konfiguracja już wczytana do pamięci. Zero I/O i zero subprocess.
    cfg = getattr(app, "app_config", None)
    if isinstance(cfg, dict):
        for key in ("openscad_path", "openscad_exe"):
            resolved = _normalize_openscad_candidate(app, cfg.get(key))
            if resolved:
                app._mini3d_resolved_openscad = resolved
                return resolved

    # 3. Ostatnio rozwiązaną poprawną ścieżkę trzymamy w pamięci.
    cached = getattr(app, "_mini3d_resolved_openscad", None)
    resolved = _normalize_openscad_candidate(app, cached)
    if resolved:
        return resolved

    # 4. Dopiero gdy nie ma żadnego znanego źródła, można odczytać zapisany
    # plik konfiguracyjny. Loader może wykonać I/O, ale nie jest używany w
    # zwykłej ścieżce po poprawnym starcie programu.
    loader = getattr(app, "load_openscad_exe_path", None)
    if callable(loader):
        try:
            resolved = _normalize_openscad_candidate(app, loader())
            if resolved:
                app._mini3d_resolved_openscad = resolved
                return resolved
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    raise FileNotFoundError(
        "Nie znaleziono OpenSCAD dla dokładnego Mini3D. "
        "Wskaż openscad.exe w Eksport i ponów Odśwież 3D."
    )


def _sync_mini3d_openscad_to_web(app, openscad: str | None = None) -> str | None:
    """A50H7: synchronizuj ścieżkę tylko wtedy, gdy naprawdę się zmieniła.

    Zwykłe odświeżanie Mini3D może występować setki razy podczas edycji. Nie
    wolno wtedy uruchamiać OpenSCAD ani przepisywać caselab_web_config.json.
    """
    try:
        resolved = openscad or _resolve_mini3d_openscad(app)
    except Exception:
        return None

    normalized_key = str(resolved).strip().lower()
    if normalized_key and normalized_key == str(getattr(app, "_mini3d_web_openscad_synced", "")).strip().lower():
        return resolved

    try:
        target = _root(app) / "caselab_web_config.json"
        payload = {}
        if target.is_file():
            try:
                current = json.loads(target.read_text(encoding="utf-8"))
                if isinstance(current, dict):
                    payload.update(current)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        current_path = str(payload.get("openscad_path") or "").strip()
        if current_path != resolved:
            payload["openscad_path"] = resolved
            _atomic_write_runtime_text(target, json.dumps(payload, ensure_ascii=False, indent=2))
        app._mini3d_web_openscad_synced = resolved
    except Exception:
        # Nie blokujemy szybkiego viewer-a przez błąd pomocniczego pliku WEB.
        pass
    return resolved

def _project_payload(app) -> dict:
    started = time.perf_counter()
    if hasattr(app, "get_clean_project_params"):
        data = app.get_clean_project_params()
    elif hasattr(app, "get_project_params_snapshot"):
        data = app.get_project_params_snapshot()
    else:
        data = {}
    if not isinstance(data, dict):
        data = {}
    data = dict(data)

    # W1745C: szybki Mini3D dostaje dodatkowy, wirtualny płaski fragment
    # owiniętej szczeliny na sąsiedniej ścianie. Oryginalny element nadal
    # niesie metadane łuku, więc viewer może wyciąć także narożnik.
    try:
        if isinstance(data.get("holes"), list):
            data["holes"] = expand_corner_wrap_preview_holes(data.get("holes", []))
        if isinstance(data.get("hole_items"), list):
            data["hole_items"] = expand_corner_wrap_preview_holes(data.get("hole_items", []))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX278W1738: zakres Mini3D jest sterowany aktualną projekcją 2D.
    # Pole techniczne nie zmienia geometrii projektu, ale wymusza synchronizację
    # po przełączeniu AUTO/LID/BOTTOM/ściany.
    try:
        if hasattr(app, "_preview_projection_value"):
            data["_mini3d_projection"] = str(app._preview_projection_value() or "auto").strip().lower()
        else:
            var = getattr(app, "main_preview_projection", None)
            data["_mini3d_projection"] = str(var.get() if var is not None else "auto").strip().lower()
    except Exception:
        data["_mini3d_projection"] = "auto"

    # FIX278W1740Q: napisy w Mini3D muszą podążać za widocznością kafli
    # widoku AUTO. To są wyłącznie dane interfejsu — nie zmieniają geometrii
    # SCAD/STL i są pomijane przez snapshot dokładnego renderu.
    def _auto_part_visible(var_name: str, default: bool = True) -> bool:
        try:
            var = getattr(app, var_name, None)
            if var is None:
                return bool(default)
            value = var.get() if hasattr(var, "get") else var
            return bool(value)
        except Exception:
            return bool(default)

    data["_preview_auto_part_visibility"] = {
        "body": _auto_part_visible("preview_visible_body_var"),
        "left": _auto_part_visible("preview_visible_left_var"),
        "right": _auto_part_visible("preview_visible_right_var"),
        "front": _auto_part_visible("preview_visible_front_var"),
        "back": _auto_part_visible("preview_visible_back_var"),
        "lid": _auto_part_visible("preview_visible_lid_var"),
    }

    # FIX278W1713H: Mini 3D ma widzieć również aktualnie edytowany formularz
    # napisu, gdy użytkownik zmienił pola, ale jeszcze nie kliknął przycisku
    # „Aktualizuj”. Bez tego szybki rzut 2D i formularz mogły pokazywać nowe
    # wartości, a dokładny STL pozostawał przy poprzednim stanie modelu.
    try:
        if hasattr(app, "read_text_fields") and hasattr(app, "editing_text_index"):
            live_index = getattr(app, "editing_text_index", None)
            if live_index is not None:
                live_item = app.read_text_fields()
                if isinstance(live_item, dict):
                    texts = [dict(item) for item in merge_text_aliases(data)]
                    if 0 <= int(live_index) < len(texts):
                        texts[int(live_index)] = dict(live_item)
                        data["texts"] = [dict(item) for item in texts]
                        data["text_items"] = [dict(item) for item in texts]
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
        record_duration = _domain_symbol("caselab_core.performance_profiler", "record_duration")
        record_duration(app, "Mini 3D — snapshot projektu", started, threshold_ms=45.0)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        from caselab_app.ui_state_manager import ui_state_manager
        ui_state_manager.capture_webgl_payload(app, data)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return data


def _enabled_texts(data: dict) -> list[dict]:
    result = []
    for item in merge_text_aliases(data):
        if not isinstance(item, dict):
            continue
        enabled = item.get("enabled", True)
        if enabled is False or enabled == 0 or str(enabled).strip().lower() == "false":
            continue
        if str(item.get("text") or item.get("label") or "").strip():
            result.append(item)
    return result


def _focused_texts(app, data: dict) -> list[dict]:
    """Zwróć napisy istotne dla Mini 3D.

    Jeśli użytkownik edytuje konkretny napis, Mini 3D powinno skupić się właśnie
    na nim. To stabilizuje FAST SCAD i nie wymusza trybu assembly tylko dlatego,
    że w projekcie istnieją jeszcze inne napisy na różnych ściankach.
    Gdy brak aktywnej edycji, używamy wszystkich włączonych napisów.
    """
    texts = _enabled_texts(data)
    try:
        idx = getattr(app, "editing_text_index", None)
        if idx is not None:
            idx = int(idx)
            src = merge_text_aliases(data)
            if 0 <= idx < len(src):
                item = src[idx]
                enabled = item.get("enabled", True) if isinstance(item, dict) else False
                if isinstance(item, dict) and not (enabled is False or enabled == 0 or str(enabled).strip().lower() == "false"):
                    txt = str(item.get("text") or item.get("label") or "").strip()
                    if txt:
                        return [item]
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return texts


def _is_two_halves_mode(data: dict) -> bool:
    """Czy projekt pracuje w trybie 2 poziomych połówek."""
    try:
        if bool(data.get("shell_two_halves", False)):
            return True
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    mode = str(data.get("shell_construction_mode", "") or "").strip().lower()
    return "2 połówki" in mode or "2 polowki" in mode


def _float_or(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)



def _integrated_panel_side(data: dict, side: str) -> bool:
    return str(data.get(f"{side}_panel_mount", "") or "").strip().lower() == "scalony — udawany panel w ścianie"

def _text_exact_part(data: dict, item: dict) -> str:
    """Zwróć najmniejszą część FAST SCAD, do której należy napis.

    W trybie 2 połówek pionowe ściany (FRONT/BACK/LEFT/RIGHT) mogą należeć
    albo do BODY, albo do LID – zależnie od położenia Z napisu względem linii
    podziału. Bez tego napisy LEFT/RIGHT trafiały zawsze do BODY, więc przy
    większym Z były obcinane albo znikały, a FAST SCAD liczył cięższy model
    niż było to potrzebne.
    """
    wall = _normal_wall(item.get("wall") or item.get("side") or item.get("target"))
    if wall == "lid":
        return "lid"
    if wall == "panel_front":
        if _integrated_panel_side(data, "front"):
            return "body"  # W1746A1: cały panel należy do dolnego BODY
        return "panel_front"
    if wall == "panel_back":
        if _integrated_panel_side(data, "back"):
            return "body"  # W1746A1: cały panel należy do dolnego BODY
        return "panel_back"
    if wall == "bottom":
        return "body"

    if wall in {"front", "back", "left", "right"} and _is_two_halves_mode(data):
        split_z = _float_or(data.get("shell_split_z", data.get("split_z", 0.0)), 0.0)
        text_z = _float_or(item.get("z", 0.0), 0.0)
        # Używamy środka napisu. To bezpieczna i mało inwazyjna reguła:
        # napisy umieszczone ponad linią podziału trafiają do LID,
        # a poniżej pozostają w BODY.
        if text_z >= split_z:
            return "lid"
    return "body"


def _is_fast_raised_feature(item: dict) -> bool:
    """Czy napis można wyrenderować jako mały, zewnętrzny overlay STL.

    Overlay FAST ma transformacje wyłącznie dla prostych zewnętrznych powierzchni BODY.
    Zewnętrzny LID również pozostaje w pełnej części, ponieważ osobny
    ``feature_lid`` potrafił odsunąć się od pokrywki przy trybie dwóch połówek
    i widoku rozstrzelonym. Pełna część gwarantuje wspólny układ współrzędnych.
    Nie wolno normalizować ``lid_inside`` do ``lid`` przed tą decyzją, bo
    napis wewnętrzny zostałby wygenerowany na zewnętrznym dachu pokrywki.
    Elementy ``*_inside`` muszą pozostać w pełnej części BODY/LID, gdzie
    właściwy generator OpenSCAD stosuje ich rzeczywistą orientację i Z.
    """
    mode = str(item.get("mode", "raised") or "raised").strip().lower()
    raw_wall = str(item.get("wall") or item.get("side") or item.get("target") or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {"top": "lid", "cover": "lid", "pokrywka": "lid", "spod": "bottom"}
    wall = aliases.get(raw_wall, raw_wall)
    return mode == "raised" and wall in {"front", "back", "left", "right", "bottom"}


def _panel_requires_exact_preview(data: dict, side: str, texts: list[dict]) -> bool:
    """Czy panel musi być pokazany jako dokładny STL zamiast prostego WebGL.

    Panel jest "pusty" tylko wtedy, gdy nie ma żadnego własnego elementu oraz
    nie kopiuje otworów z odpowiadającej mu ściany FRONT/BACK. Presety złożone,
    wgłębienia, kieszenie i elementy wypukłe są zapisane w tej samej liście
    ``holes``, więc wystarczy poprawnie uwzględnić ich docelową powierzchnię.
    """
    side = str(side or "").strip().lower()
    if side not in {"front", "back"}:
        return False
    panel_wall = f"panel_{side}"
    plain_wall = side

    # Własny napis panelu zawsze wymaga dokładnej części.
    for item in texts or []:
        if not isinstance(item, dict):
            continue
        if _normal_wall(item.get("wall") or item.get("side") or item.get("target")) == panel_wall:
            return True

    copy_key = f"{side}_panel_copy_holes"
    copy_plain_wall = bool(data.get(copy_key, False))
    for hole in _enabled_holes(data):
        wall = _normal_wall(hole.get("wall") or hole.get("side") or hole.get("target"))
        if wall == panel_wall:
            return True
        if copy_plain_wall and wall == plain_wall:
            return True
    return False


def _mini3d_projection_scope(data: dict) -> str:
    """Zwróć dokładny zakres Mini3D, zachowując stronę inside/outside.

    FIX278W1738C: wcześniejsze mapowanie scalało ``lid_inside`` z ``lid``
    oraz ``bottom_inside`` z ``bottom``. Zakres części pozostaje wspólny, ale
    viewer musi znać stronę powierzchni, aby ustawić kamerę od wnętrza.
    """
    value = str(data.get("_mini3d_projection", "auto") or "auto").strip().lower()
    value = value.replace("-", " ").replace("_", " ")
    aliases = {
        "spód": "bottom", "spod": "bottom", "dno": "bottom",
        "case bottom": "bottom", "body bottom": "bottom",
        "bottom inside": "bottom_inside", "inside bottom": "bottom_inside",
        "dno od środka": "bottom_inside", "dno od srodka": "bottom_inside",
        "pokrywka": "lid", "top": "lid", "cover": "lid",
        "lid inside": "lid_inside", "inside lid": "lid_inside",
        "lid od środka": "lid_inside", "lid od srodka": "lid_inside",
        "pokrywka od środka": "lid_inside", "pokrywka od srodka": "lid_inside",
        "front inside": "front_inside", "inside front": "front_inside",
        "back inside": "back_inside", "inside back": "back_inside",
        "left inside": "left_inside", "inside left": "left_inside",
        "right inside": "right_inside", "inside right": "right_inside",
        "panel front": "panel_front", "front panel": "panel_front",
        "panel front inside": "panel_front_inside", "front panel inside": "panel_front_inside",
        "panel back": "panel_back", "back panel": "panel_back",
        "panel back inside": "panel_back_inside", "back panel inside": "panel_back_inside",
    }
    value = aliases.get(value, value.replace(" ", "_"))
    allowed = {
        "auto", "body", "bottom", "bottom_inside", "lid", "lid_inside",
        "front", "front_inside", "back", "back_inside",
        "left", "left_inside", "right", "right_inside",
        "panel_front", "panel_front_inside", "panel_back", "panel_back_inside",
    }
    return value if value in allowed else "auto"


def _filter_groups_for_projection(data: dict, groups: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """Ogranicz dokładny render do części odpowiadającej aktywnemu rzutowi 2D."""
    scope = _mini3d_projection_scope(data)
    if scope == "auto":
        return groups
    base_scope = scope[:-7] if scope.endswith("_inside") else scope
    if base_scope == "lid":
        wanted = {"lid", "feature_lid", "display_clamp"}
    elif base_scope == "bottom":
        wanted = {"body", "feature_body", "battery_cover"}
    elif base_scope in {"body", "left", "right"}:
        wanted = {"body", "feature_body"}
    elif base_scope == "front":
        # FIX278W1740C: FRONT to ściana BODY, bez osobnego panel_front.
        wanted = {"body", "feature_body"}
    elif base_scope == "back":
        # FIX278W1740C: BACK to ściana BODY, bez osobnego panel_back.
        wanted = {"body", "feature_body"}
    elif base_scope == "panel_front":
        # W1746A5: panel scalony jest fragmentem BODY, więc dedykowany widok
        # panelu ma pokazać dokładne BODY zamiast nieistniejącej osobnej płytki.
        wanted = {"body", "feature_body"} if _integrated_panel_side(data, "front") else {"panel_front"}
    elif base_scope == "panel_back":
        wanted = {"body", "feature_body"} if _integrated_panel_side(data, "back") else {"panel_back"}
    else:
        wanted = set(groups)
    return {mode: items for mode, items in groups.items() if mode in wanted}


def _group_texts_by_exact_part(data: dict, texts: list[dict]) -> dict[str, list[dict]]:
    """Pogrupuj napisy na pełne części i szybkie cechy powierzchniowe.

    W1717: wypukłe napisy zewnętrzne nie wymuszają już renderowania całego
    BODY/LID. Powstaje mały overlay ``feature_body`` lub ``feature_lid``.
    Teksty wklęsłe/przelotowe nadal trafiają do pełnej części, ponieważ
    wymagają operacji odejmowania od bryły.
    """
    groups: dict[str, list[dict]] = {}
    for item in texts:
        if not isinstance(item, dict):
            continue
        part = _text_exact_part(data, item)
        if _is_fast_raised_feature(item) and part in {"body", "lid"}:
            part = f"feature_{part}"
        groups.setdefault(part, []).append(dict(item))

    # FIX278W1733C: lekki renderer WebGL nie wykonuje rzeczywistego wycięcia
    # w poziomym dnie BODY. Otwór BOTTOM był poprawnie zapisany i widoczny
    # w 2D, ale Mini3D pozostawało przy konstrukcyjnym modelu bez wycięcia.
    # Pusta grupa BODY wymusza wygenerowanie dokładnej części FAST SCAD;
    # _prepare_fast_scad_params() dołącza do niej aktywne otwory bottom.
    for hole in _enabled_holes(data):
        raw_wall = str(hole.get("wall") or hole.get("side") or hole.get("target") or "").strip().lower().replace("-", "_").replace(" ", "_")
        if raw_wall in {"bottom", "bottom_inside", "spod", "spód"}:
            groups.setdefault("body", [])
            break

    # FIX278W1737A: pełne detale BODY/LID pozostają aktywne, ale osobne
    # panele nie są już bezwarunkowo przepuszczane przez OpenSCAD przy każdej
    # rewizji. Panel dokładny powstaje tylko wtedy, gdy ma własny napis albo
    # otwór/preset. W pozostałych przypadkach wystarcza lekki panel WebGL.
    groups.setdefault("body", [])
    groups.setdefault("lid", [])
    # FIX278W1737B: dokładny panel jest wymagany także wtedy, gdy otwory
    # FRONT/BACK są kopiowane do panelu przez opcję *_panel_copy_holes.
    # Poprzednia wersja sprawdzała wyłącznie bezpośrednią nazwę ściany
    # panel_front/panel_back, przez co panel mógł zostać zastąpiony pełnym
    # prostokątem WebGL mimo aktywnych wycięć.
    if bool(data.get("front_panel_enabled", True)) and not _integrated_panel_side(data, "front") and _panel_requires_exact_preview(data, "front", texts):
        groups.setdefault("panel_front", [])
    if bool(data.get("back_panel_enabled", True)) and not _integrated_panel_side(data, "back") and _panel_requires_exact_preview(data, "back", texts):
        groups.setdefault("panel_back", [])

    # Z103: osobne części drukowane też należą do dokładnego Mini3D.
    # Dotychczas backend potrafił je wygenerować, ale manifest exact nigdy
    # o nie nie prosił, więc po przełączeniu „Model do druku” znikały.
    lipo_enabled = bool(data.get("battery_lipo_enabled", data.get("lipo_enabled", False)))
    hatch_enabled = bool(data.get("battery_lipo_hatch_enabled", data.get("lipo_bottom_cover_enabled", False)))
    if lipo_enabled and hatch_enabled:
        groups.setdefault("battery_cover", [])

    lid_mode = str(data.get("lid_mode", "classic") or "classic").strip().lower()
    display_enabled = bool(data.get("lid_display_enabled", False))
    clamp_enabled = bool(data.get("lid_display_clamp_enabled", False))
    if display_enabled and clamp_enabled and lid_mode != "tilting_tft":
        groups.setdefault("display_clamp", [])

    return _filter_groups_for_projection(data, groups)



def _exact_export_mode(texts: list[dict]) -> str:
    """Dobierz najmniejszą część zawierającą wszystkie aktywne napisy."""
    walls = {str(item.get("wall", "lid")).strip().lower() for item in texts if isinstance(item, dict)}
    lid_walls = {"lid", "lid_inside", "top", "top_inside"}
    body_walls = {
        "front", "back", "left", "right", "bottom",
        "front_inside", "back_inside", "left_inside", "right_inside", "bottom_inside",
    }
    if walls and walls <= lid_walls:
        return "lid"
    if walls == {"panel_front"}:
        return "panel_front"
    if walls == {"panel_back"}:
        return "panel_back"
    if walls and walls <= body_walls:
        return "body"
    return "assembly"


def _enabled_holes(data: dict) -> list[dict]:
    src = data.get("holes") if isinstance(data.get("holes"), list) else data.get("hole_items", [])
    if not isinstance(src, list):
        return []
    result = []
    for item in src:
        if not isinstance(item, dict):
            continue
        enabled = item.get("enabled", True)
        if enabled is False or enabled == 0 or str(enabled).strip().lower() == "false":
            continue
        result.append(item)
    return result


def _normal_wall(value) -> str:
    wall = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "top": "lid", "cover": "lid", "pokrywka": "lid", "lid_inside": "lid",
        "bottom_inside": "bottom", "spod": "bottom",
        "front_inside": "front", "back_inside": "back",
        "left_inside": "left", "right_inside": "right",
        "front_panel": "panel_front", "panel_front_inside": "panel_front",
        "back_panel": "panel_back", "panel_back_inside": "panel_back",
    }
    return aliases.get(wall, wall)


def _exact_part_has_holes(data: dict, exact_mode: str) -> bool:
    """FAST SCAD nie blokuje już napisów z powodu otworów.

    W1714Q/R potrafiły wrócić do modelu konstrukcyjnego, gdy część zawierała
    otwory albo gdy kilka napisów wymuszało tryb assembly. Użytkownik wtedy
    widział otwory, ale nie widział żadnych napisów. Od W1714S priorytetem jest
    pokazanie prawdziwych napisów OpenSCAD, więc otwory nie blokują renderu.
    """
    return False




def _filter_fast_scad_holes(data: dict, exact_mode: str) -> list[dict]:
    """Zwróć tylko te otwory/presety, które należą do kontrolowanej części."""
    walls_by_mode = {
        "lid": {"lid"},
        "body": {"front", "back", "left", "right", "bottom"},
        "panel_front": {"panel_front"},
        "panel_back": {"panel_back"},
    }
    if exact_mode == "assembly":
        return [dict(item) for item in _enabled_holes(data)]
    wanted = walls_by_mode.get(exact_mode, set())
    if not wanted:
        return []
    result = []
    for item in _enabled_holes(data):
        wall = _normal_wall(item.get("wall") or item.get("side") or item.get("target"))
        if wall == "panel_front" and _integrated_panel_side(data, "front"):
            if exact_mode == "body":
                result.append(dict(item))
            continue
        if wall == "panel_back" and _integrated_panel_side(data, "back"):
            if exact_mode == "body":
                result.append(dict(item))
            continue
        if wall in wanted:
            result.append(dict(item))
    return result


def _prepare_exact_scad_params(data: dict, texts: list[dict]) -> dict:
    """Odtwórz fragmenty SCAD napisów usuwane z czystego snapshotu projektu."""
    prepared = dict(data)
    prepared["texts"] = [dict(item) for item in texts]
    prepared["text_items"] = [dict(item) for item in texts]
    from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
    texts_to_scad = _domain_symbol("caselab_geometry", "texts_to_scad")
    prepared.update(texts_to_scad(texts, prepared))
    return prepared


def _scad_quote(value) -> str:
    text = str(value or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{text}"'


def _feature_text_scad(data: dict, texts: list[dict], feature_mode: str) -> str:
    """Wygeneruj mały STL zawierający wyłącznie wypukłe napisy zewnętrzne."""
    W = _float_or(data.get("case_w", 60), 60)
    L = _float_or(data.get("case_l", 80), 80)
    H = _float_or(data.get("case_h", 30), 30)
    bottom = max(0.1, _float_or(data.get("bottom", 2), 2))
    lines = [
        "$fn=12;",
        "module text2d(t,s,f,a){ boost=min(max(s*0.035,0.12),0.22); offset(delta=boost) text(t,size=s,font=f,halign=a,valign=\"center\"); }",
    ]
    for item in texts:
        if not _is_fast_raised_feature(item):
            continue
        wall = _normal_wall(item.get("wall"))
        txt = _scad_quote(item.get("text") or item.get("label") or "TEXT")
        font = _scad_quote(item.get("font") or "Liberation Sans")
        align = str(item.get("align", "center") or "center").strip().lower()
        if align not in {"left", "center", "right"}:
            align = "center"
        align_q = _scad_quote(align)
        x = _float_or(item.get("x", 0), 0)
        y = _float_or(item.get("y", 0), 0)
        z = _float_or(item.get("z", 10), 10)
        size = max(0.1, _float_or(item.get("size", 6), 6))
        depth = max(0.45, _float_or(item.get("depth", 1), 1))
        rot = _float_or(item.get("rotate", 0), 0)
        shape = f"rotate([0,0,{rot}]) text2d({txt},{size},{font},{align_q});"
        if wall == "lid" and feature_mode == "feature_lid":
            overlap = min(0.20, max(0.05, _float_or(data.get("lid_th", 2), 2) / 4))
            lines.append(f"translate([{x},{y},{H-overlap}]) linear_extrude(height={depth+overlap}) {shape}")
        elif wall == "bottom" and feature_mode == "feature_body":
            overlap = min(0.10, bottom / 3)
            lines.append(f"translate([{x},{y},{-depth}]) linear_extrude(height={depth+overlap}) mirror([1,0,0]) {shape}")
        elif wall in {"front", "back"}:
            target = _text_exact_part(data, item)
            if feature_mode != f"feature_{target}":
                continue
            is_back = wall == "back"
            yc = L/2 + depth/2 if is_back else -L/2 - depth/2
            inner = f"mirror([1,0,0]) {shape}" if is_back else shape
            lines.append(f"translate([{x},{yc},{z}]) rotate([90,0,0]) linear_extrude(height={depth},center=true) {inner}")
        elif wall in {"left", "right"}:
            target = _text_exact_part(data, item)
            if feature_mode != f"feature_{target}":
                continue
            is_right = wall == "right"
            xc = W/2 + depth/2 if is_right else -W/2 - depth/2
            inner = shape if is_right else f"mirror([1,0,0]) {shape}"
            lines.append(f"translate([{xc},{y},{z}]) rotate([90,0,90]) linear_extrude(height={depth},center=true) {inner}")
    return "\n".join(lines) + "\n"


def _geometry_only_snapshot(data: dict) -> dict:
    """Usuń ustawienia interfejsu, które nie zmieniają geometrii STL.

    Dzięki temu obrót kamery, wybór zakładki, stan podglądu, bookmarki i inne
    metadane nie unieważniają kosztownego cache BODY/LID.
    """
    result = {}
    ignored_prefixes = (
        "_preview_", "scad_preview_", "mini3d_", "web_view_",
        "ui_", "window_", "camera_",
    )
    ignored_keys = {
        "project_title", "_app_version", "_app_version_label",
        "_repository_saved_utc", "_repository_format_version",
        "_project_edit_locked", "_preview_last_view",
        "_preview_project_camera_bookmarks", "_assembly_warning_acceptances",
        "_release_branch_origin", "_design_variants", "_active_design_variant_id",
        "_print_job_history", "_assembly_instruction_progress",
        "_mini3d_projection",
    }
    for key, value in data.items():
        name = str(key)
        if name in ignored_keys or any(name.startswith(prefix) for prefix in ignored_prefixes):
            continue
        result[key] = copy.deepcopy(value)
    return result


def _prepare_fast_scad_params(data: dict, texts: list[dict], exact_mode: str) -> dict:
    """Buduje dokładny model części dla pełnego podglądu Mini 3D.

    W1737 nie usuwa już elementów montażowych i ozdobnych. Podgląd korzysta
    z właściwego generatora CaseLab i zachowuje wszystkie aktywne elementy
    projektu: otwory, wgłębienia, ramki, słupki, dystanse, ranty, gwinty,
    kieszenie, zatrzaski oraz detale paneli. Uproszczenie ``fn=16`` dotyczy
    wyłącznie technicznego podglądu i nie wpływa na eksport projektu.
    """
    # Cache zależy wyłącznie od danych geometrycznych, nie od stanu UI.
    prepared = _prepare_exact_scad_params(_geometry_only_snapshot(data), texts)

    construction_mode = str(prepared.get("shell_construction_mode", "") or "").strip().lower()
    if "2 połówki" in construction_mode or "2 polowki" in construction_mode:
        try:
            roof_th = float(prepared.get("shell_upper_top_th", prepared.get("lid_th", 2.0)) or 2.0)
            if roof_th > 0:
                prepared["lid_th"] = roof_th
        except (TypeError, ValueError):
            pass

    prepared["fn"] = 12

    # Każda część otrzymuje pełne dane projektu. Generator export_mode sam
    # wybiera geometrię BODY/LID/panelu, dlatego nie filtrujemy otworów ani
    # nie wyłączamy elementów konstrukcyjnych.
    prepared["front_panel_enabled"] = bool(data.get("front_panel_enabled", True))
    prepared["back_panel_enabled"] = bool(data.get("back_panel_enabled", True))
    active_holes = [dict(item) for item in _enabled_holes(data)]
    prepared["holes"] = active_holes
    prepared["hole_items"] = [dict(item) for item in active_holes]

    # FIX278W1738G: generator prostokątny korzysta z gotowych fragmentów
    # *_holes_scad. Sama podmiana listy ``holes`` nie wystarczała, więc po
    # zakończeniu dokładnego renderu LID mógł zastąpić poprawny lekki model
    # bryłą bez wycięć. Odtwarzamy fragmenty SCAD z aktualnej listy otworów
    # dla każdego renderu FAST SCAD. Dzięki temu LID/LID inside/AUTO mają
    # identyczny zestaw otworów także po podmianie na dokładny STL.
    from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
    holes_to_scad = _domain_symbol("caselab_app.foundation", "holes_to_scad")
    prepared.update(holes_to_scad(active_holes, prepared))
    return prepared

def _hybrid_overlay_transform(data: dict, exact_mode: str) -> dict:
    """Przesunięcie lokalnego eksportu FAST SCAD do układu złożenia Mini 3D.

    FIX278W1715B:
    - half_upper() w trybie dwóch połówek jest już eksportowany w globalnym Z,
      dlatego nie wolno dodawać ponownie shell_split_z;
    - osobne panele są eksportowane lokalnie wokół (0, 0, 0), więc muszą dostać
      rzeczywiste X/Y/Z montażowe używane w assembly.
    """
    transform = {"x": 0.0, "y": 0.0, "z": 0.0}
    try:
        mode = str(exact_mode or "").strip().lower()
        if mode == "lid":
            # Z54: half_upper() / half_upper_preview_complete() są eksportowane
            # LOKALNIE: generator odejmuje shell_split_z, aby część była gotowa
            # do druku od Z=0. Mini3D składa BODY + LID w globalnym układzie,
            # więc dokładny LID trzeba przesunąć z powrotem na linię podziału.
            # Z52 błędnie zakładał, że half_upper() jest już globalny, przez co
            # po włączeniu edycji LID wchodził w BODY.
            if _is_two_halves_mode(data):
                case_h = float(data.get("case_h", 30) or 30)
                bottom = float(data.get("bottom", 2) or 2)
                roof_th = float(data.get("shell_upper_top_th", data.get("lid_th", 2)) or 2)
                split = float(data.get("shell_split_z", case_h * 0.6) or (case_h * 0.6))
                split_safe = min(max(split, bottom + 0.4), case_h - roof_th - 0.4)
                transform["z"] = split_safe
            else:
                case_h = float(data.get("case_h", 30) or 30)
                lid_th = float(data.get("lid_th", 2) or 2)
                transform["z"] = case_h - lid_th

        elif mode == "panel_front":
            case_l = float(data.get("case_l", 60) or 60)
            panel_th = float(data.get("panel_th", data.get("front_panel_th", 1.2)) or 1.2)
            transform["x"] = float(data.get("front_panel_x", 0) or 0)
            transform["y"] = -case_l / 2 + panel_th / 2
            transform["z"] = float(data.get("front_panel_z", 0) or 0)

        elif mode == "panel_back":
            case_l = float(data.get("case_l", 60) or 60)
            panel_th = float(data.get("panel_th", data.get("back_panel_th", 1.2)) or 1.2)
            transform["x"] = float(data.get("back_panel_x", 0) or 0)
            transform["y"] = case_l / 2 - panel_th / 2
            transform["z"] = float(data.get("back_panel_z", 0) or 0)

        elif mode == "battery_cover":
            # battery_bottom_cover() jest eksportowana lokalnie od Z=0.
            # W złożeniu osadzamy ją dokładnie w płytkim gnieździe BOTTOM.
            transform["x"] = float(data.get("battery_lipo_x", data.get("lipo_x", 0)) or 0)
            transform["y"] = float(data.get("battery_lipo_y", data.get("lipo_y", 0)) or 0)
            transform["z"] = 0.0

        elif mode == "display_clamp":
            # Osobny docisk jest eksportowany od Z=0. W złożeniu znajduje się
            # pod LID, na końcu słupków wyświetlacza.
            case_h = float(data.get("case_h", 30) or 30)
            roof_th = float(data.get("shell_upper_top_th", data.get("lid_th", 2)) or 2)
            post_h = float(data.get("lid_display_post_h", 5) or 5)
            clamp_th = float(data.get("lid_display_clamp_th", 1.6) or 1.6)
            clamp_off = float(data.get("lid_display_clamp_offset_z", 0) or 0)
            transform["x"] = float(data.get("lid_display_frame_x", data.get("lid_display_x", 0)) or 0)
            transform["y"] = float(data.get("lid_display_frame_y", data.get("lid_display_y", 0)) or 0)
            transform["z"] = case_h - roof_th - post_h - clamp_off - clamp_th
    except (TypeError, ValueError):
        pass
    return transform


def _write_exact_manifest(app, payload: dict) -> None:
    # FIX278W1740Q: wszystkie stany zadania (waiting / queued / generating /
    # ready / error) muszą mieć świeży znacznik updated_at. Viewer odrzuca
    # manifest starszy od desktop_project.json. W W1740J stany robocze nie
    # miały updated_at, dlatego pasek postępu nie pojawiał się, mimo że
    # OpenSCAD faktycznie pracował.
    payload = dict(payload or {})
    # Z67: manifest należy wyłącznie do bieżącej sesji i snapshotu projektu.
    payload.setdefault("session_id", str(getattr(app, "_mini3d_session_id", "") or ""))
    payload.setdefault("project_key", str(getattr(app, "_mini3d_project_key", "") or ""))
    payload.setdefault("updated_at", time.time())
    target = _runtime_dir(app) / "mini3d_exact.json"
    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # FIX278W1740Z: WebView2 i lokalny serwer mogą przez kilka milisekund
    # trzymać otwarty poprzedni manifest. Na Windows samo os.replace() kończyło
    # wtedy callback Tkintera błędem WinError 5. Wspólny zapis runtime ponawia
    # podmianę i ma bezpieczny fallback bezpośredniego zapisu.
    _atomic_write_runtime_text(target, content)


def _exact_cache_path(app) -> Path:
    return _runtime_dir(app) / "mini3d_exact_cache.json"


def _openscad_cache_fingerprint(app) -> dict:
    """Z105: lekki fingerprint toolchainu exact bez uruchamiania OpenSCAD.

    Cache STL nie może przeżyć podmiany openscad.exe pod tą samą lub inną
    ścieżką. Używamy wyłącznie path + size + mtime_ns, więc częsty test cache
    nie uruchamia subprocessu ani ``openscad --version``.
    """
    try:
        resolved = _resolve_mini3d_openscad(app)
        path = Path(resolved).resolve()
        stat = path.stat()
        return {
            "path": os.path.normcase(str(path)),
            "size": int(stat.st_size),
            "mtime_ns": int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1_000_000_000))),
        }
    except Exception:
        return {}


def _cache_entry_matches_stl(entry: dict, final_stl: Path, *, expected_hash: str | None = None) -> bool:
    """Z105: cache hit wymaga zgodnego hasha i rozmiaru rzeczywistego STL."""
    try:
        if not isinstance(entry, dict) or not final_stl.is_file():
            return False
        actual_size = int(final_stl.stat().st_size)
        if actual_size <= 84:
            return False
        if expected_hash is not None and entry.get("hash") != expected_hash:
            return False
        stored_size = int(entry.get("size", 0) or 0)
        return stored_size == actual_size
    except Exception:
        return False


def _load_exact_cache(app) -> dict:
    try:
        payload = json.loads(_exact_cache_path(app).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            return {}
        current_toolchain = _openscad_cache_fingerprint(app)
        if current_toolchain:
            stored_toolchain = payload.get("_toolchain")
            # Stary cache bez fingerprintu albo cache z innego openscad.exe
            # jest traktowany jako MISS. STL zostaje na dysku do atomowego
            # zastąpienia, ale nigdy nie zostanie pokazany jako świeży cache.
            if not isinstance(stored_toolchain, dict) or stored_toolchain != current_toolchain:
                return {}
        return payload
    except Exception:
        return {}


def _write_exact_cache(app, payload: dict) -> None:
    target = _exact_cache_path(app)
    clean = dict(payload or {})
    toolchain = _openscad_cache_fingerprint(app)
    if toolchain:
        clean["_toolchain"] = toolchain
    else:
        clean.pop("_toolchain", None)
    content = json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
    _atomic_write_runtime_text(target, content)



def _safe_z46_tft_preview_merge_needed(data: dict, exact_mode: str) -> bool:
    """Z110: referencyjny LID + ruchoma klapka są scalane bez booleanów.

    Nazwa helpera zostaje dla kompatybilności historycznych testów, ale od Z110
    obejmuje zarówno SAFE Z46, jak i zatwierdzony half_upper bieżącego TEST3.
    """
    return (
        str(exact_mode or "").strip().lower() == "lid"
        and _tilting_tft_mini3d_enabled(data)
        and not bool(data.get("z47_parametric_tft_pocket_enabled", False))
        and (safe_z46_reference_available(data) or approved_test3_half_upper_reference_available(data))
    )


def _binary_stl_payload(path: Path) -> tuple[bytes, int, bytes]:
    """Wczytaj binarny STL i zwróć (header, triangle_count, records)."""
    raw = Path(path).read_bytes()
    if len(raw) < 84:
        raise ValueError(f"STL za krótki: {path}")
    count = struct.unpack_from("<I", raw, 80)[0]
    expected = 84 + count * 50
    if len(raw) < expected:
        raise ValueError(f"Niepełny binarny STL: {path}")
    return raw[:80], count, raw[84:expected]


def _translated_binary_stl_records(path: Path, dx: float, dy: float, dz: float) -> tuple[int, bytes]:
    """Przesuń wierzchołki binarnego STL bez dotykania normalnych i topologii."""
    _header, count, records = _binary_stl_payload(path)
    out = bytearray(len(records))
    for i in range(count):
        off = i * 50
        vals = list(struct.unpack_from("<12fH", records, off))
        # normal = 0..2; trzy wierzchołki = 3..11; atrybut = 12
        for base in (3, 6, 9):
            vals[base] += dx
            vals[base + 1] += dy
            vals[base + 2] += dz
        struct.pack_into("<12fH", out, off, *vals)
    return count, bytes(out)


def _merge_safe_z46_with_tft_flap(app, data: dict, flap_stl: Path, output_stl: Path) -> None:
    """Z56: połącz wzorcowy Z46 i klapkę przez konkatenację trójkątów STL.

    Bez union/difference: zachowujemy dokładnie siatkę Z46, także jeśli nie jest
    zamknięta dla CGAL. Wynik jest wielobryłowym STL, co Mini3D obsługuje natywnie.
    """
    if approved_test3_half_upper_reference_available(data):
        reference = bundled_resource_path("reference_geometry", "TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl")
        ref_cx = TEST3_APPROVED_REFERENCE_CENTER_X
        ref_cy = TEST3_APPROVED_REFERENCE_CENTER_Y
        ref_label = "Z115 TEST3 EXACT Z110"
    else:
        reference_source = bundled_resource_path("reference_geometry", "OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl")
        reference = prepare_z46_reference_for_params(data, reference_source)
        ref_cx = 193.04853057861328
        ref_cy = 129.08528900146484
        ref_label = "Z76 SAFE/adaptive Z46"
    if reference is None or not Path(reference).is_file():
        raise FileNotFoundError(f"Brak zgodnego referencyjnego LID: {reference}")

    ref_count, ref_records = _translated_binary_stl_records(Path(reference), -ref_cx, -ref_cy, 0.0)
    _flap_header, flap_count, flap_records = _binary_stl_payload(flap_stl)

    header = f"CaseLab3D {ref_label} + moving TFT; no CGAL".encode("ascii", errors="replace")[:80].ljust(80, b" ")
    merged = header + struct.pack("<I", ref_count + flap_count) + ref_records + flap_records
    io_fs.save_bytes(Path(output_stl), merged)


def _scad_cache_hash(scad_code: str, exact_mode: str) -> str:
    digest = hashlib.sha256()
    digest.update(str(exact_mode).encode("utf-8", errors="replace"))
    digest.update(b"\0")
    digest.update(scad_code.encode("utf-8", errors="replace"))
    return digest.hexdigest()


def _tilting_tft_mini3d_enabled(data: dict) -> bool:
    """A50E: czy dokładny LID ma być pokazany jako złożenie z ruchomą klapką TFT."""
    try:
        # A50E dotyczy wyłącznie nowego typu pokrywy A50C. Starszy projekt A49/A50
        # z samą flagą tilting_display_enabled nie może dostać przypadkiem klapki
        # bez zintegrowanego zawiasu LID.
        lid_mode = str(data.get("lid_mode", "") or "").strip().lower()
        if lid_mode != "tilting_tft":
            return False
        enabled = data.get("tilting_display_enabled", False)
        if enabled is False or enabled == 0 or str(enabled).strip().lower() in {"false", "0", "off", "nie"}:
            return False
        mode = str(data.get("tilting_display_mode", "raised") or "raised").strip().lower()
        return mode not in {"off", "wyłączony", "wylaczony"}
    except Exception:
        return False


def _exact_mode_scad(app, data: dict, mode_texts: list[dict], exact_mode: str) -> str:
    if exact_mode in {"feature_body", "feature_lid"}:
        return _feature_text_scad(data, mode_texts, exact_mode)
    exact_params = _prepare_fast_scad_params(data, mode_texts, exact_mode)
    # A50E: w Mini3D część LID jest specjalnym podglądem montażowym.
    # Produkcyjny eksport LID/half_upper NIE korzysta z tego trybu.
    if exact_mode == "lid" and _tilting_tft_mini3d_enabled(data):
        return app.project_controller.generate_scad(exact_params, "lid_tilting_preview")
    return app.project_controller.generate_scad(exact_params, exact_mode)


def _changed_exact_modes(app, data: dict, texts: list[dict]) -> list[str]:
    """Zwróć tylko części, których dokładny SCAD rzeczywiście się zmienił.

    W1715R przekazywał do pending_modes wszystkie grupy napisów. Dodanie jednego
    otworu LEFT/RIGHT zdejmowało więc chwilowo zarówno BODY, jak i LID, mimo że
    hash jednej z części pozostawał bez zmian. Tutaj porównujemy kod SCAD z
    cache per część i usuwamy z viewer-a wyłącznie nieaktualny overlay.
    """
    groups = _group_texts_by_exact_part(data, texts)
    cache = _load_exact_cache(app)
    runtime = _runtime_dir(app)
    changed: list[str] = []
    for exact_mode, mode_texts in groups.items():
        try:
            scad_code = _exact_mode_scad(app, data, mode_texts, exact_mode)
            cache_hash = _scad_cache_hash(scad_code, exact_mode)
            entry = cache.get(exact_mode) if isinstance(cache.get(exact_mode), dict) else {}
            final_stl = runtime / f"mini3d_exact_{exact_mode}.stl"
            if not _cache_entry_matches_stl(entry, final_stl, expected_hash=cache_hash):
                changed.append(exact_mode)
        except Exception:
            # W razie niepewności bezpieczniej odświeżyć tylko tę część.
            changed.append(exact_mode)
    return changed


def _cached_exact_overlays(app, data: dict, modes) -> list[dict]:
    """Zbuduj manifest istniejących, poprawnych overlayów bez uruchamiania OpenSCAD."""
    runtime = _runtime_dir(app)
    cache = _load_exact_cache(app)
    overlays: list[dict] = []
    for mode in _ordered_modes(modes):
        entry = cache.get(mode) if isinstance(cache.get(mode), dict) else {}
        final_stl = runtime / f"mini3d_exact_{mode}.stl"
        if _cache_entry_matches_stl(entry, final_stl):
            overlays.append({
                "mode": mode,
                "url": f"runtime/{final_stl.name}",
                "size": final_stl.stat().st_size,
                "transform": _hybrid_overlay_transform(data, mode),
                "cache": True,
            })
    return overlays


def _write_ready_manifest(app, data: dict, revision: int, overlays: list[dict], *, cache_hits=None, rendered_modes=None, errors=None, timings=None) -> None:
    """Jedno miejsce finalizacji manifestu; zawsze kończy stan postępu.

    FIX278W1743A: stan dokładnego Mini3D jest uznawany za aktualny dopiero
    po poprawnym zakończeniu wszystkich wymaganych części. Częściowy wynik
    lub błąd pozostawia znacznik ``dirty``, więc interfejs nadal proponuje
    ręczne „Odśwież 3D”.
    """
    cache_hits = _ordered_modes(cache_hits or [])
    rendered_modes = _ordered_modes(rendered_modes or [])
    errors = list(errors or [])
    modes = _ordered_modes(item.get("mode") for item in overlays)
    states = {mode: ("render" if mode in rendered_modes else "cache") for mode in modes}
    payload = {
        "revision": revision,
        "available": bool(overlays),
        "state": "ready" if overlays else "error",
        "updated_at": time.time(),
        "finished_at": time.time(),
        "job_revision": revision,
        "message": (f"Tekst gotowy · r{revision}" if not errors else f"Tekst gotowy częściowo · r{revision}"),
        "overlays": overlays,
        "cache_hits": cache_hits,
        "rendered_modes": rendered_modes,
        "part_states": states,
        "errors": errors,
        "timings": timings or {},
    }
    if overlays:
        payload["mode"] = overlays[0]["mode"]
        payload["url"] = overlays[0]["url"]
        payload["transform"] = overlays[0]["transform"]
    else:
        payload["error"] = " | ".join(errors) if errors else "Brak poprawnego dokładnego STL"
    _write_exact_manifest(app, payload)
    app._mini3d_exact_dirty = not (bool(overlays) and not errors)
    header_status = getattr(app, "mini_3d_status_var", None)
    if not app._mini3d_exact_dirty:
        app._mini3d_exact_dirty_reason = ""
        app._mini3d_exact_dirty_at = 0.0
        if header_status is not None:
            try:
                header_status.set("3D aktualne")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    elif header_status is not None:
        try:
            header_status.set("3D niepełne")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _notify_embedded_exact_finished(app) -> None:
    """A41F2: łagodnie wznowić watchdog WebGL po renderze dokładnym.

    Nie importujemy ``embedded_webview2`` tutaj (moduły zależą od siebie).
    Korzystamy wyłącznie z już istniejącej instancji zapisanej w aplikacji.
    """
    viewer = getattr(app, "embedded_mini_3d_viewer", None)
    callback = getattr(viewer, "on_exact_render_finished", None) if viewer is not None else None
    if not callable(callback):
        return
    try:
        app.after(120, callback)
    except Exception:
        try:
            callback()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _run_exact_openscad_command(
    app,
    command: list[str],
    runtime: Path,
    revision: int,
    *,
    timeout: float = 600.0,
    poll_interval: float = 0.08,
):
    """Bezpieczny kontrakt procesu dla Mini3D EXACT.

    R2.2: OpenSCAD nie zapisuje już do PIPE czekających na ``communicate()``.
    Wspólny ``ScadEngineProcessRunner`` kieruje stdout/stderr do plików
    tymczasowych, obsługuje timeout i kończy całe drzewo procesu.
    """
    runner = ScadEngineProcessRunner()

    def cancelled() -> bool:
        return revision != getattr(app, "_mini3d_exact_requested_revision", -1)

    def on_start(process) -> None:
        app._mini3d_exact_process = process

    def on_finish() -> None:
        app._mini3d_exact_process = None

    return runner.run_polled_capture(
        command,
        cwd=str(runtime),
        timeout=timeout,
        cancel_requested=cancelled,
        poll_interval=poll_interval,
        on_start=on_start,
        on_finish=on_finish,
    )


def _start_exact_mini3d_job(app, data: dict, revision: int) -> None:
    """Uruchamia pojedynczy render dokładnych części STL.

    Od W1715M Mini 3D może równolegle pokazać kilka niezależnych części
    FAST SCAD (np. LID + BODY + panel), więc napisy z różnych ścian nie
    znikają po dodaniu kolejnego napisu na innej części.
    """
    status = getattr(app, "mini_3d_web_status_var", None)
    app._mini3d_exact_job_running = True
    try:
        all_texts = _enabled_texts(data)
        text_groups = _group_texts_by_exact_part(data, all_texts)
        changed_modes = _ordered_modes(_changed_exact_modes(app, data, all_texts))
        part_states = _part_diagnostics(text_groups.keys(), changed_modes)
        _write_exact_manifest(app, {
            "revision": revision,
            "available": False,
            "state": "generating",
            "message": f"Renderowanie dokładnego tekstu · r{revision}",
            "job_revision": revision,
            "started_at": time.time(),
            "pending_modes": changed_modes,
            "part_states": part_states,
        })
        if status is not None:
            detail = _format_part_diagnostics(part_states)
            status.set(f"Mini 3D: FAST SCAD · r{revision}" + (f" · {detail}" if detail else ""))

        if not text_groups:
            _write_exact_manifest(app, {"revision": revision, "available": False, "reason": "no_texts"})
            app._mini3d_exact_job_running = False
            _notify_embedded_exact_finished(app)
            return

        if not changed_modes:
            overlays = _cached_exact_overlays(app, data, text_groups.keys())
            _write_ready_manifest(app, data, revision, overlays, cache_hits=text_groups.keys())
            app._mini3d_exact_job_running = False
            _notify_embedded_exact_finished(app)
            if status is not None:
                detail = _format_part_diagnostics(_part_diagnostics(text_groups.keys(), []))
                status.set(f"Mini 3D: cache gotowy · r{revision}" + (f" · {detail}" if detail else ""))
            return

        openscad = _resolve_mini3d_openscad(app)
        _sync_mini3d_openscad_to_web(app, openscad)
    except Exception as exc:
        app._mini3d_exact_job_running = False
        _notify_embedded_exact_finished(app)
        try:
            _write_exact_manifest(app, {
                "revision": revision, "available": False, "state": "error",
                "error": str(exc), "message": f"Nie można rozpocząć generowania: {exc}",
            })
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if status is not None:
            status.set(f"Mini 3D STL: {exc}")
        return

    runtime = _runtime_dir(app)
    exact_cache = _load_exact_cache(app)

    def worker():
        overlays: list[dict] = []
        cache_hits: list[str] = []
        rendered_modes: list[str] = []
        errors: list[str] = []
        cancelled_as_stale = False
        timing_by_mode: dict[str, dict] = {}
        job_started = time.perf_counter()
        scad_paths: list[Path] = []
        temp_stls: list[Path] = []
        try:
            for exact_mode, mode_texts in text_groups.items():
                # FIX278W1735H: po nadejściu nowszej rewizji nie zaczynaj
                # kolejnej ciężkiej części starego renderu. Poprzedni worker
                # może dokończyć bieżący proces OpenSCAD, ale nie wolno mu
                # nadpisać wspólnego STL ani cache wynikiem starego projektu.
                if revision != getattr(app, "_mini3d_exact_requested_revision", -1):
                    cancelled_as_stale = True
                    break
                mode_started = time.perf_counter()
                scad_started = time.perf_counter()
                scad_code = _exact_mode_scad(app, data, mode_texts, exact_mode)
                scad_build_s = time.perf_counter() - scad_started
                scad_path = runtime / f"mini3d_exact_{exact_mode}_r{revision}.scad"
                temp_stl = runtime / f"mini3d_exact_{exact_mode}_r{revision}.tmp.stl"
                final_stl = runtime / f"mini3d_exact_{exact_mode}.stl"
                cache_hash = _scad_cache_hash(scad_code, exact_mode)
                cache_entry = exact_cache.get(exact_mode) if isinstance(exact_cache.get(exact_mode), dict) else {}
                if _cache_entry_matches_stl(cache_entry, final_stl, expected_hash=cache_hash):
                    overlays.append({
                        "mode": exact_mode,
                        "url": f"runtime/{final_stl.name}",
                        "size": final_stl.stat().st_size,
                        "transform": _hybrid_overlay_transform(data, exact_mode),
                        "cache": True,
                    })
                    cache_hits.append(exact_mode)
                    continue

                io_fs.save_text(scad_path, scad_code, encoding='utf-8', newline='\n')
                scad_paths.append(scad_path)
                temp_stls.append(temp_stl)

                commands = []
                try:
                    if hasattr(app, "openscad_supports_manifold_backend") and app.openscad_supports_manifold_backend(openscad):
                        commands.append([openscad, "--backend=Manifold", "--export-format", "binstl", "-o", str(temp_stl), str(scad_path)])
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                commands.append([openscad, "--export-format", "binstl", "-o", str(temp_stl), str(scad_path)])

                success = False
                error = "OpenSCAD nie utworzył pliku STL"
                for command in commands:
                    if revision != getattr(app, "_mini3d_exact_requested_revision", -1):
                        cancelled_as_stale = True
                        break
                    try:
                        io_fs.remove_path(temp_stl, missing_ok=True)
                        openscad_started = time.perf_counter()
                        completed = _run_exact_openscad_command(
                            app, command, runtime, revision, timeout=600.0, poll_interval=0.08
                        )
                        openscad_s = time.perf_counter() - openscad_started
                        if completed.returncode == 0 and temp_stl.is_file() and temp_stl.stat().st_size > 84:
                            success = True
                            break
                        error = (completed.stderr or completed.stdout or "")[-900:] or f"kod {completed.returncode}"
                    except ProcessCancelledError:
                        cancelled_as_stale = True
                        error = "render anulowany — nowsza rewizja"
                        break
                    except Exception as exc:
                        error = str(exc)

                if cancelled_as_stale or revision != getattr(app, "_mini3d_exact_requested_revision", -1):
                    cancelled_as_stale = True
                    try:
                        io_fs.remove_path(temp_stl, missing_ok=True)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    break

                if success:
                    # Z56: SAFE Z46 nie może być booleanowany razem z klapką w OpenSCAD.
                    # OpenSCAD renderuje tylko ruchomą klapkę, a tutaj dokładamy do STL
                    # niezmienione trójkąty wzorcowego LID Z46, wyłącznie centrując X/Y.
                    if _safe_z46_tft_preview_merge_needed(data, exact_mode):
                        merged_stl = runtime / f"mini3d_exact_{exact_mode}_r{revision}.merged.stl"
                        _merge_safe_z46_with_tft_flap(app, data, temp_stl, merged_stl)
                        temp_stls.append(merged_stl)
                        io_fs.remove_path(temp_stl, missing_ok=True)
                        temp_stl = merged_stl
                    io_fs.atomic_replace(temp_stl, final_stl)
                    exact_cache[exact_mode] = {
                        "hash": cache_hash,
                        "size": final_stl.stat().st_size,
                        "updated_at": time.time(),
                    }
                    rendered_modes.append(exact_mode)
                    # A45: diagnostyka dokładnego renderu bez dodatkowego renderowania.
                    # Pozwala porównać rozmiar SCAD i stopień proceduralnego grupowania
                    # bez dokładania kolejnych ciężkich przebiegów OpenSCAD.
                    a45_stats = {
                        "scad_chars": len(scad_code),
                        "procedural_profile_groups": scad_code.count("// A45: profil proceduralny"),
                        "procedural_rivet_groups": scad_code.count("// A45: proceduralne nity 3D"),
                        "procedural_for_loops": scad_code.count("for (p =") + scad_code.count("for (zz ="),
                    }
                    timing_by_mode[exact_mode] = {
                        "scad_build_s": round(scad_build_s, 3),
                        "openscad_s": round(locals().get("openscad_s", 0.0), 3),
                        "total_s": round(time.perf_counter() - mode_started, 3),
                        "a45": a45_stats,
                    }
                    overlays.append({
                        "mode": exact_mode,
                        "url": f"runtime/{final_stl.name}",
                        "size": final_stl.stat().st_size,
                        "transform": _hybrid_overlay_transform(data, exact_mode),
                        "cache": False,
                    })
                else:
                    errors.append(f"{exact_mode}: {error}")
        finally:
            for path in scad_paths:
                try:
                    io_fs.remove_path(path, missing_ok=True)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            for path in temp_stls:
                try:
                    io_fs.remove_path(path, missing_ok=True)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if not cancelled_as_stale and revision == getattr(app, "_mini3d_exact_requested_revision", -1):
            try:
                _write_exact_cache(app, exact_cache)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def finish():
            app._mini3d_exact_job_running = False
            pending = getattr(app, "_mini3d_exact_pending_request", None)
            app._mini3d_exact_pending_request = None
            try:
                if cancelled_as_stale or revision != getattr(app, "_mini3d_exact_requested_revision", -1):
                    # Wynik starej rewizji jest świadomie pomijany. Stary,
                    # poprawny overlay pozostaje widoczny do czasu gotowości
                    # najnowszego żądania z kolejki.
                    pass
                else:
                    _write_ready_manifest(
                        app, data, revision, overlays,
                        cache_hits=cache_hits, rendered_modes=rendered_modes, errors=errors,
                        timings={"parts": timing_by_mode, "job_total_s": round(time.perf_counter() - job_started, 3)},
                    )
                    if status is not None:
                        states = {mode: ("render" if mode in rendered_modes else "cache") for mode in _ordered_modes(o.get("mode") for o in overlays)}
                        detail = _format_part_diagnostics(states)
                        prefix = "Mini 3D: FAST SCAD gotowy" if overlays else "Mini 3D: błąd FAST SCAD"
                        status.set(f"{prefix} · r{revision}" + (f" · {detail}" if detail else ""))
            finally:
                pass

            if not isinstance(pending, dict):
                _notify_embedded_exact_finished(app)

            if isinstance(pending, dict):
                pending_revision = int(pending.get("revision", -1) or -1)
                pending_data = pending.get("data")
                if pending_revision >= 0 and isinstance(pending_data, dict):
                    try:
                        app.after(40, lambda: _start_exact_mini3d_job(app, pending_data, pending_revision))
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            app.after(0, finish)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    threading.Thread(target=worker, name=f"Mini3DExact-r{revision}", daemon=True).start()



def _schedule_exact_mini3d(app, data: dict, revision: int, *, manual: bool = False) -> None:
    """Generuje prawdziwy STL wyłącznie po jawnym żądaniu użytkownika.

    FIX278W1740B: zwykła edycja i przeciąganie korzystają z lekkiego WebGL.
    OpenSCAD nie jest częścią pętli odświeżania. ``manual=True`` jest ustawiane
    tylko przez przycisk „Odśwież 3D”; wtedy pełna geometria powstaje w wątku
    roboczym i po zakończeniu atomowo zastępuje dotychczasowy overlay.
    """
    try:
        old = getattr(app, "_mini3d_exact_after_id", None)
        if old is not None:
            app.after_cancel(old)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Z105: ręczne „Odśwież 3D” oznacza pełne złożenie exact, niezależne
    # od aktualnego rzutu 2D. Projekcja nadal steruje kamerą/FAST, ale nie
    # może ograniczać listy części modelu do druku. Automatyczne lekkie
    # odświeżenia zachowują dotychczasowe filtrowanie projekcją.
    exact_data = copy.deepcopy(data) if manual else data
    if manual:
        exact_data["_mini3d_projection"] = "auto"

    active_texts = _enabled_texts(exact_data)
    has_bottom_holes = any(
        str(item.get("wall") or item.get("side") or item.get("target") or "")
        .strip().lower().replace("-", "_").replace(" ", "_")
        in {"bottom", "bottom_inside", "spod", "spód"}
        for item in _enabled_holes(exact_data)
    )
    # FIX278W1733C: dokładny BODY jest potrzebny również dla samych otworów
    # BOTTOM/BOTTOM_INSIDE. Poprzedni warunek kończył harmonogram przed
    # _group_texts_by_exact_part(), jeśli projekt nie miał żadnych napisów,
    # dlatego otwór był widoczny w 2D, lecz Mini3D pozostawało przy lekkim BODY.
    if not manual and not active_texts and not has_bottom_holes:
        app._mini3d_exact_requested_revision = revision
        try:
            _write_exact_manifest(app, {"revision": revision, "available": False, "reason": "no_exact_features"})
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return

    app._mini3d_exact_requested_revision = revision
    app._mini3d_exact_requested_at = time.time()
    changed_modes = _ordered_modes(_changed_exact_modes(app, exact_data, active_texts))
    text_groups = _group_texts_by_exact_part(exact_data, active_texts)
    part_states = _part_diagnostics(text_groups.keys(), changed_modes)
    if not changed_modes:
        try:
            overlays = _cached_exact_overlays(app, exact_data, text_groups.keys())
            _write_ready_manifest(app, exact_data, revision, overlays, cache_hits=text_groups.keys())
            status = getattr(app, "mini_3d_web_status_var", None)
            if status is not None:
                detail = _format_part_diagnostics(part_states)
                status.set(f"Mini 3D: cache gotowy · r{revision}" + (f" · {detail}" if detail else ""))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        _notify_embedded_exact_finished(app)
        return
    try:
        _write_exact_manifest(app, {
            "revision": revision,
            "available": False,
            "state": "waiting",
            "message": f"Oczekiwanie na dokładny model · r{revision}",
            "job_revision": revision,
            "queued_at": time.time(),
            "requested_at": time.time(),
            "pending_modes": changed_modes,
            "part_states": part_states,
        })
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def begin():
        if revision != getattr(app, "_mini3d_exact_requested_revision", -1):
            return
        status = getattr(app, "mini_3d_web_status_var", None)
        request = {"revision": revision, "data": copy.deepcopy(exact_data)}
        if bool(getattr(app, "_mini3d_exact_job_running", False)):
            app._mini3d_exact_pending_request = request
            try:
                _write_exact_manifest(app, {
                    "revision": revision,
                    "available": False,
                    "state": "queued",
                    "message": f"Dokładny model w kolejce · r{revision}",
                    "job_revision": revision,
                    "queued_at": time.time(),
                    "requested_at": time.time(),
                    "pending_modes": changed_modes,
                    "part_states": part_states,
                })
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if status is not None:
                status.set(f"Mini 3D: dokładny model w kolejce · r{revision}")
            return
        _start_exact_mini3d_job(app, request["data"], revision)

    try:
        app._mini3d_exact_after_id = app.after(180, begin)
    except Exception:
        begin()


def _cancel_exact_mini3d_for_revision(app, revision: int) -> None:
    """Unieważnij dokładny render starszej rewizji bez blokowania Tkintera."""
    app._mini3d_exact_requested_revision = int(revision)
    app._mini3d_exact_pending_request = None
    try:
        pending = getattr(app, "_mini3d_exact_after_id", None)
        if pending is not None:
            app.after_cancel(pending)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    app._mini3d_exact_after_id = None
    # Działający worker sprawdza requested_revision co około 80 ms i sam
    # kończy proces OpenSCAD. Nie wykonujemy process.wait() w wątku GUI.


def mark_exact_mini3d_stale(app, reason: str = "geometry_changed") -> bool:
    """Natychmiast unieważnij dokładny model bez uruchamiania OpenSCAD.

    Funkcja jest lekka i może zostać wywołana przy pierwszym ruchu myszy.
    Nie zapisuje projektu ani manifestu na dysk; jedynie zatrzymuje oczekujące
    żądanie, unieważnia wynik działającego workera i aktualizuje status UI.
    Lekki JSON/WebGL zostanie zapisany dopiero po zakończeniu interakcji.
    """
    reason = str(reason or "geometry_changed").strip() or "geometry_changed"
    app._mini3d_exact_dirty = True
    app._mini3d_exact_dirty_reason = reason
    app._mini3d_exact_dirty_at = time.time()
    app._mini3d_exact_pending_request = None

    try:
        pending = getattr(app, "_mini3d_exact_after_id", None)
        if pending is not None:
            app.after_cancel(pending)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    app._mini3d_exact_after_id = None

    # Token następnej rewizji natychmiast unieważnia worker starego projektu.
    try:
        requested = int(getattr(app, "_mini3d_exact_requested_revision", -1) or -1)
    except Exception:
        requested = -1
    try:
        viewer_revision = int(getattr(app, "_desktop_web_viewer_revision", 0) or 0)
    except Exception:
        viewer_revision = 0
    app._mini3d_exact_requested_revision = max(requested, viewer_revision) + 1

    status = getattr(app, "mini_3d_web_status_var", None)
    if status is not None:
        try:
            status.set("Mini 3D: model zmieniony · szybki podgląd po zakończeniu ruchu · dokładny: Odśwież 3D")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    header_status = getattr(app, "mini_3d_status_var", None)
    if header_status is not None:
        try:
            header_status.set("3D nieaktualne")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def _atomic_write_runtime_text(target: Path, content: str, *, attempts: int = 8) -> None:
    """Zapis pliku runtime odporny na krótką blokadę Windows/WebView2.

    Najpierw używa atomowej podmiany przez unikalny plik tymczasowy. Jeżeli
    Windows chwilowo blokuje usunięcie/podmianę czytanego pliku (WinError 5 lub
    32), wykonuje kilka krótkich prób z narastającym opóźnieniem. Ostatnią
    deską ratunku jest bezpośredni zapis stałej ścieżki. Ten fallback może być
    potrzebny, gdy czytnik pozwala na zapis pliku, ale nie udostępnia prawa
    DELETE wymaganego przez os.replace().
    """
    target = Path(target)
    io_fs.ensure_directory(target.parent, parents=True, exist_ok=True)
    attempts = max(1, int(attempts))
    last_error: OSError | None = None

    for attempt in range(attempts):
        temp = target.with_name(
            f".{target.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}.tmp"
        )
        try:
            with temp.open("w", encoding="utf-8", newline="") as stream:
                stream.write(content)
                stream.flush()
            io_fs.atomic_replace(temp, target)
            return
        except OSError as exc:
            last_error = exc
            try:
                io_fs.remove_path(temp, missing_ok=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if attempt + 1 < attempts:
                delay = min(0.25, 0.01 * (2 ** attempt))
                time.sleep(delay)

    # Na Windows otwarty do odczytu plik może blokować rename/delete, ale
    # jednocześnie pozwalać na zwykły zapis. Viewer toleruje pojedynczy cykl
    # odczytu w trakcie zapisu i ponawia polling, dlatego ten fallback jest
    # bezpieczniejszy niż przerwanie callbacku i pozostawienie stanu generating.
    for attempt in range(3):
        try:
            with target.open("w", encoding="utf-8", newline="") as stream:
                stream.write(content)
                stream.flush()
            return
        except OSError as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(0.04 * (attempt + 1))

    if last_error is not None:
        raise last_error
    raise OSError(f"Nie udało się zapisać {target}")


def _atomic_write_project_json(target: Path, content: str, *, attempts: int = 8) -> None:
    """Zachowana nazwa API zapisu projektu Mini3D."""
    _atomic_write_runtime_text(target, content, attempts=attempts)


def sync_desktop_web_viewer(app, *, force: bool = False, request_exact: bool = False) -> bool:
    """Zapisz projekt dla lekkiego WebGL; OpenSCAD tylko na jawne żądanie.

    ``request_exact`` jest ustawiane wyłącznie przez przycisk „Odśwież 3D”.
    Zwykłe odświeżenia, autosave, zmiana rzutu i przeciąganie otworu nigdy nie
    uruchamiają procesu OpenSCAD.
    """
    started = time.perf_counter()
    try:
        # A50H4: ścieżka OpenSCAD jest synchronizowana niezależnie od zmian
        # geometrii. Dzięki temu nawet projekt bez zmian naprawia worker/serwer
        # po wskazaniu OpenSCAD w głównym GUI.
        _sync_mini3d_openscad_to_web(app)
        data = _project_payload(app)
        # Z106: Mini3D musi znać fizyczny stan wnęki USB-C. W trybie SAFE Z46
        # checkbox proceduralny jest celowo OFF, bo wnęka znajduje się już w STL.
        # Po utracie zgodności Z46 loader włącza proceduralny fallback.
        data["_mini3d_safe_z46_reference_available"] = bool(safe_z46_reference_available(data))
        data["_mini3d_usb_pocket_present"] = bool(effective_lid_inside_usb_pocket_present(data))
        # FIX278W1740R: projekt Mini3D jest kodowany do JSON tylko raz.
        # Ten sam zwarty tekst służy jako bezpieczny podpis zmian i jest
        # bezpośrednio osadzany w desktop_project.json. Wcześniej pełny słownik
        # był przechodzony dwukrotnie przez json.dumps() przy każdym syncu.
        project_json = json.dumps(
            data,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        signature = project_json

        # Z67: twarda tożsamość sesji i projektu dla dokładnych overlayów.
        session_id = str(getattr(app, "_mini3d_session_id", "") or "")
        if not session_id:
            session_id = uuid.uuid4().hex
            app._mini3d_session_id = session_id
        project_key = hashlib.sha256(project_json.encode("utf-8", errors="replace")).hexdigest()
        app._mini3d_project_key = project_key

        previous_signature = getattr(app, "_desktop_web_viewer_signature", None)
        if not force and signature == previous_signature:
            try:
                from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
                increment = _domain_symbol("caselab_core.performance_profiler", "increment")
                record_duration = _domain_symbol("caselab_core.performance_profiler", "record_duration")
                increment(app, "Mini 3D — synchronizacje pominięte")
                record_duration(app, "Mini 3D — synchronizacja", started, detail="bez zmian", threshold_ms=80.0)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False

        revision = int(getattr(app, "_desktop_web_viewer_revision", 0)) + 1
        updated_at = time.time()
        target = _runtime_dir(app) / "desktop_project.json"
        # ``updated_at`` pochodzi z time.time(), więc jego reprezentacja jest
        # prawidłową liczbą JSON. Nie kodujemy ponownie całego ``data``.
        content = (
            '{"revision":' + str(revision)
            + ',"updated_at":' + repr(updated_at)
            + ',"session_id":' + json.dumps(session_id)
            + ',"project_key":' + json.dumps(project_key)
            + ',"project":' + project_json
            + '}'
        )
        _atomic_write_project_json(target, content)

        # Stan synchronizacji zatwierdzamy dopiero po udanym os.replace().
        # Jeżeli Windows chwilowo blokuje plik, następna próba nie zostanie
        # błędnie pominięta jako „bez zmian”.
        app._desktop_web_viewer_signature = signature
        app._desktop_web_viewer_revision = revision
        _cancel_exact_mini3d_for_revision(app, revision)

        # Każda zwykła zmiana projektu natychmiast przełącza viewer na aktualny
        # model roboczy WebGL. Stary dokładny STL nie może pozostać nałożony na
        # nowe współrzędne otworów/napisów. Pliki STL i cache zostają na dysku,
        # ale manifest wyłącza je do następnego ręcznego „Odśwież 3D”.
        if not request_exact:
            app._mini3d_exact_dirty = True
            app._mini3d_exact_dirty_reason = "project_revision_changed"
            app._mini3d_exact_dirty_at = time.time()
            try:
                _write_exact_manifest(app, {
                    "revision": revision,
                    "available": False,
                    "state": "fast_only",
                    "message": f"Szybki model WebGL · r{revision}",
                    "job_revision": revision,
                    "updated_at": time.time(),
                    "reason": "exact_on_demand",
                })
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        status = getattr(app, "mini_3d_web_status_var", None)
        header_status = getattr(app, "mini_3d_status_var", None)
        if request_exact:
            app._mini3d_exact_dirty = True
            app._mini3d_exact_dirty_reason = "exact_render_requested"
            app._mini3d_exact_dirty_at = time.time()
            if header_status is not None:
                try:
                    header_status.set("render dokładny…")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if status is not None:
                status.set(f"Mini 3D: dokładny model na żądanie · r{revision}")
            _schedule_exact_mini3d(app, data, revision, manual=True)
        else:
            if header_status is not None:
                try:
                    header_status.set("szybki · 3D nieaktualne")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if status is not None:
                status.set(f"Mini 3D: szybki WebGL · r{revision} · dokładny model: Odśwież 3D")

        try:
            from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
            increment = _domain_symbol("caselab_core.performance_profiler", "increment")
            record_duration = _domain_symbol("caselab_core.performance_profiler", "record_duration")
            increment(app, "Mini 3D — synchronizacje zapisane")
            record_duration(
                app,
                "Mini 3D — synchronizacja",
                started,
                detail=f"r{revision}" + (" exact" if request_exact else " fast"),
                threshold_ms=80.0,
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True
    except Exception as exc:
        status = getattr(app, "mini_3d_web_status_var", None)
        if status is not None:
            status.set(f"WEB: błąd synchronizacji: {exc}")
        try:
            from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
            increment = _domain_symbol("caselab_core.performance_profiler", "increment")
            record_duration = _domain_symbol("caselab_core.performance_profiler", "record_duration")
            increment(app, "Mini 3D — błędy synchronizacji")
            record_duration(app, "Mini 3D — synchronizacja", started, detail=f"błąd: {exc}", threshold_ms=0.0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False


def request_exact_mini3d_refresh(app) -> bool:
    """Ręczny, produkcyjnie dokładny podgląd OpenSCAD w tle."""
    return app.sync_desktop_web_viewer(force=True, request_exact=True)

def _port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.18):
            return True
    except OSError:
        return False


def _server_identity(app) -> str:
    """Zwróć identyfikator serwera należącego do tej kopii programu."""
    token = str(getattr(app, "_desktop_web_viewer_server_identity", "") or "").strip()
    if not token:
        token = uuid.uuid4().hex
        app._desktop_web_viewer_server_identity = token
    marker = _runtime_dir(app) / "server_identity.txt"
    io_fs.save_text(marker, token, encoding='utf-8')
    return token


def _viewer_responds(port: int, identity: str | None = None) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/desktop_viewer.html", timeout=0.35) as response:
            if response.status != 200:
                return False
        if identity is not None:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/runtime/server_identity.txt?t={time.time_ns()}",
                timeout=0.35,
            ) as response:
                served_identity = response.read().decode("utf-8", errors="replace").strip()
            return served_identity == identity
        return True
    except Exception:
        return False


def _first_free_port(start: int = 8820, stop: int = 8899) -> int:
    """Znajdź port wolny dla tej instancji; nie przejmuj obcego serwera CaseLab."""
    for port in range(start, stop + 1):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind(("127.0.0.1", port))
            return port
        except OSError:
            continue
    raise RuntimeError(f"Brak wolnego portu lokalnego w zakresie {start}-{stop}")


def begin_web_server_start(app) -> dict:
    """A50H5: rozpocznij serwer Mini3D bez blokowania pętli Tkintera.

    Zwracany słownik jest lekkim stanem startowym. Caller może odpytywać
    ``poll_web_server_start()`` przez ``after()``, więc oczekiwanie na proces
    serwera nie zamraża głównego okna CaseLab.
    """
    identity = _server_identity(app)
    existing = int(getattr(app, "_desktop_web_viewer_port", 0) or 0)
    if existing and _viewer_responds(existing, identity):
        return {
            "identity": identity,
            "ready_port": existing,
            "started_at": time.perf_counter(),
            "spawned_at": time.perf_counter(),
            "deadline": time.monotonic(),
            "process": getattr(app, "_desktop_web_viewer_server_process", None),
            "requested_port": existing,
        }

    requested_port = _first_free_port()
    root = _root(app)
    server_script = root / "caselab_web_server.py"
    env = os.environ.copy()
    env["CASELAB_WEB_NO_BROWSER"] = "1"
    env["CASELAB_WEB_PORT"] = str(requested_port)
    env["CASELAB_WEB_RUNTIME_DIR"] = str(_runtime_dir(app))
    env["CASELAB_APP_DATA_DIR"] = str(root)
    try:
        # sync_desktop_web_viewer() wykonał już synchronizację ścieżki przed
        # startem embedded viewera. Nie zapisujemy drugi raz tego samego JSON-a.
        resolved_openscad = str(getattr(app, "_mini3d_resolved_openscad", "") or "")
        if not resolved_openscad:
            resolved_openscad = _sync_mini3d_openscad_to_web(app) or ""
        if resolved_openscad:
            env["OPENSCAD_EXE"] = resolved_openscad
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    creationflags = 0
    startupinfo = None
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    if getattr(sys, "frozen", False):
        server_command = [sys.executable, "--caselab-web-server"]
    else:
        server_command = [sys.executable, str(server_script)]

    started_at = time.perf_counter()
    proc = subprocess.Popen(
        server_command,
        cwd=str(root),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
        startupinfo=startupinfo,
    )
    app._desktop_web_viewer_server_process = proc
    return {
        "identity": identity,
        "ready_port": 0,
        "requested_port": requested_port,
        "process": proc,
        "started_at": started_at,
        "spawned_at": time.perf_counter(),
        "deadline": time.monotonic() + 6.0,
        "fallback_checked_at": 0.0,
    }


def poll_web_server_start(app, state: dict) -> int | None:
    """A50H5: pojedyncza, krótka kontrola startującego serwera.

    ``None`` oznacza: serwer jeszcze startuje. Nie ma tu ``sleep()`` ani pętli,
    dzięki czemu metoda jest bezpieczna do cyklicznego wywołania przez Tk ``after``.
    """
    if not isinstance(state, dict):
        raise RuntimeError("Brak stanu startowego serwera Mini3D")
    ready = int(state.get("ready_port", 0) or 0)
    if ready:
        app._desktop_web_viewer_port = ready
        return ready

    identity = str(state.get("identity", "") or "")
    requested = int(state.get("requested_port", 0) or 0)
    proc = state.get("process")

    # Prawie zawsze serwer dostaje dokładnie requested_port. Sprawdzamy go jako
    # pierwszy i nie skanujemy dziesięciu URL-i podczas każdej klatki Tk.
    if requested and _port_open(requested) and _viewer_responds(requested, identity):
        state["ready_port"] = requested
        app._desktop_web_viewer_port = requested
        return requested

    # Mały zakres awaryjny jest potrzebny tylko przy bardzo rzadkim wyścigu o
    # port. Odkładamy go do czasu, aż proces dostał realną szansę wystartować.
    now_mono = time.monotonic()
    started_perf = float(state.get("spawned_at", state.get("started_at", 0.0)) or 0.0)
    elapsed = max(0.0, time.perf_counter() - started_perf) if started_perf else 0.0
    last_fallback = float(state.get("fallback_checked_at", 0.0) or 0.0)
    if elapsed >= 0.45 and now_mono - last_fallback >= 0.35:
        state["fallback_checked_at"] = now_mono
        for port in range(requested + 1, requested + 10):
            if _port_open(port) and _viewer_responds(port, identity):
                state["ready_port"] = port
                app._desktop_web_viewer_port = port
                return port

    if proc is not None:
        try:
            if proc.poll() is not None:
                raise RuntimeError("Proces lokalnego serwera Mini3D zakończył się podczas startu")
        except AttributeError:
            pass
    if time.monotonic() >= float(state.get("deadline", 0.0) or 0.0):
        raise RuntimeError("Nie udało się uruchomić właściwego lokalnego serwera viewer WebGL")
    return None


def ensure_web_server(app) -> int:
    """Zgodnościowy, blokujący wrapper używany m.in. przez „Osobne okno”."""
    state = begin_web_server_start(app)
    while True:
        port = poll_web_server_start(app, state)
        if port:
            return port
        time.sleep(0.06)


def _browser_candidates() -> list[str]:
    if os.name != "nt":
        return []
    env = os.environ
    candidates = [
        Path(env.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(env.get("PROGRAMFILES", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(env.get("LOCALAPPDATA", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(env.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
        Path(env.get("PROGRAMFILES(X86)", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    return [str(path) for path in candidates if str(path) and path.is_file()]


def open_desktop_web_viewer(app) -> str:
    app.sync_desktop_web_viewer(force=True)
    port = ensure_web_server(app)
    url = f"http://127.0.0.1:{port}/desktop_viewer.html?desktop=1"
    status = getattr(app, "mini_3d_web_status_var", None)
    try:
        browsers = _browser_candidates()
        if browsers:
            subprocess.Popen(
                [browsers[0], f"--app={url}", "--window-size=980,720", "--disable-features=Translate"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            webbrowser.open(url, new=1)
        if status is not None:
            # Z68: „Osobne okno” jest tylko drugim klientem tego samego
            # lokalnego modelu. Nie wolno nim maskować stanu osadzonego panelu
            # komunikatem „Viewer WEB otwarty”, bo dokładnie tak wyglądała
            # awaria: panel był biały, a osobne okno działało poprawnie.
            embedded = getattr(app, "embedded_mini_3d_viewer", None)
            try:
                embedded_ok = bool(embedded is not None and embedded.session_healthy())
            except Exception:
                embedded_ok = False
            if embedded_ok:
                status.set("Osobne Mini3D otwarte · panel osadzony nadal monitorowany")
            else:
                status.set("Osobne Mini3D otwarte · panel osadzony: odzyskiwanie")
                try:
                    if embedded is not None:
                        embedded.ensure_healthy(manual=False)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return url
    except Exception as exc:
        if status is not None:
            status.set(f"WEB: błąd otwarcia: {exc}")
        raise
