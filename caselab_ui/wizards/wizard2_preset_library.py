"""Kreator 2.0 — most do wspólnej biblioteki presetów CaseLab.

W1746B3Z1A22 usuwa z Kreatora 2.0 duplikaty geometrii USB-C, Micro USB,
DB9, OLED/TFT i light-pipe. A36 rozszerza ten sam most o kompatybilne presety
kategorii Wentylacja, A37 o biblioteczne ozdobniki LID/ścian, a A38 wykorzystuje je także w kompletnych zestawach motywu. Typy używają
dokładnych obwiedni motywów obróconych. Definicje są instancjonowane do zwykłych
rekordów ``holes`` używanych przez projekt.

Moduł nie importuje Tkintera i może być testowany niezależnie od GUI.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from copy import deepcopy
from functools import lru_cache
import json
import math
from pathlib import Path
from typing import Any, Mapping

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
PresetService = _domain_symbol("caselab_core.preset_service", "PresetService")


USB_C_PRESET = "USB-C"
MICRO_USB_PRESET = "Micro USB"
DB9_PRESET = "DB9 PCB 17.8x9.2 / śruby 25"
LIGHTPIPE_PRESET = "Kontrolka light-pipe — rounded rect 8×3"
DEFAULT_DISPLAY_PRESET = "OLED 1.3 — okno 29×15"
# A36: dwa domyślne wzory zachowują prostą, czytelną wentylację, ale sama
# geometria pochodzi już ze wspólnej biblioteki CaseLab.
DEFAULT_VENT_LID_PRESET = "CLEAN AIR — 5 szczelin 40×18"
DEFAULT_VENT_SIDE_PRESET = "Szczeliny wentylacyjne 6× — 24×14"
# A37: domyślne ozdobniki są małe i neutralne, aby pasowały do typowej obudowy.
DEFAULT_DECOR_LID_PRESET = "CLEAN — trzy linie akcentowe 40×12"
DEFAULT_DECOR_SIDE_PRESET = "Paski boczne TECH 2×3 — wypukłe"

# Typy, które zwykły model `holes` potrafi przenieść 1:1 bez dodatkowych
# parametrów specjalistycznego systemu FAN. Presety zawierające `fan_*` są
# celowo pomijane w A36 — dostaną osobny most w dalszym etapie.
_WIZARD2_GENERIC_VENT_TYPES = {
    "rect", "rounded", "circle", "ellipse", "oval", "diamond", "hexagon"
}
# Ozdobniki biblioteczne korzystają dodatkowo z kształtu `cross`, który jest
# natywnie obsługiwany przez główny renderer/SCAD CaseLaba.
_WIZARD2_GENERIC_DECOR_TYPES = _WIZARD2_GENERIC_VENT_TYPES | {"cross"}


def _project_root() -> Path:
    # .../caselab_ui/wizards/wizard2_preset_library.py -> root projektu
    return Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def builtin_preset_catalog() -> dict[str, dict[str, Any]]:
    """Zwraca wspólny katalog wbudowanych presetów jako ``nazwa -> definicja``."""
    root = _project_root() / "presets" / "builtin"
    catalog: dict[str, dict[str, Any]] = {}
    for path in sorted(root.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        raw = data.get("presets", {}) if isinstance(data, dict) else {}
        if not isinstance(raw, dict):
            continue
        for key, value in raw.items():
            if not isinstance(value, dict):
                continue
            item = deepcopy(value)
            # Klucz katalogu jest nazwą używaną przez UI. Pole name bywa krótsze
            # (np. "DB9 PCB"), więc zachowujemy oba bez nadpisywania definicji.
            item.setdefault("catalog_name", str(key))
            catalog[str(key)] = item
    return catalog


def preset_definition(
    name: str,
    *,
    catalog: Mapping[str, Mapping[str, Any]] | None = None,
    service: PresetService | None = None,
) -> dict[str, Any]:
    """Zwraca *efektywną* definicję presetu używaną przez główny CaseLab.

    A28: gdy Kreator 2.0 działa wewnątrz aplikacji, najpierw korzystamy z
    ``ProjectCore.presets`` / aktywnego katalogu. Dzięki temu nadpisanie presetu
    w Edytorze biblioteki nie rozjeżdża już Kreatora 2.0 z głównym CaseLabem.
    Dopiero poza aplikacją (np. testy czystego silnika) wracamy do fabrycznej
    biblioteki ``presets/builtin``.
    """
    key = str(name)
    preset: Mapping[str, Any] | None = None
    if catalog is not None:
        try:
            preset = catalog.get(key)
        except Exception:
            preset = None
    if not preset and service is not None:
        try:
            preset = service.get(key)
        except Exception:
            preset = None
    if not preset:
        preset = builtin_preset_catalog().get(key, {})
    if not preset:
        raise KeyError(f"Nie znaleziono presetu w bibliotece CaseLab: {name}")
    return deepcopy(dict(preset))


def display_preset_names() -> tuple[str, ...]:
    """Lista prostych presetów OLED/TFT odpowiednich dla Kreatora 2.0."""
    result: list[str] = []
    for name, preset in builtin_preset_catalog().items():
        category = str(preset.get("category", ""))
        subcategory = str(preset.get("subcategory", ""))
        if category != "Wyświetlacze i okna" or subcategory not in {"OLED", "TFT"}:
            continue
        if str(preset.get("type", "")) == "compound":
            continue
        result.append(name)
    # OLED-y przed TFT, potem wymiarowo/nazwowo stabilnie.
    result.sort(key=lambda n: (0 if "OLED" in n.upper() else 1, n.casefold()))
    return tuple(result)



def _catalog_items(*, catalog=None, service: PresetService | None = None):
    if catalog is not None:
        try:
            return list(catalog.items())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if service is not None:
        try:
            return [(name, service.get(name)) for name in service.names()]
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return list(builtin_preset_catalog().items())


def _ventilation_definition_supported(preset: Mapping[str, Any] | None) -> bool:
    """Czy definicję wentylacji można bezstratnie zapisać jako zwykłe `holes`."""
    if not isinstance(preset, Mapping) or str(preset.get("category", "")) != "Wentylacja":
        return False
    children = preset.get("children") if isinstance(preset.get("children"), list) else None
    if children is not None:
        if not children:
            return False
        return all(
            isinstance(child, Mapping)
            and str(child.get("type", "")) in _WIZARD2_GENERIC_VENT_TYPES
            for child in children
        )
    return str(preset.get("type", "")) in _WIZARD2_GENERIC_VENT_TYPES



def _decorative_definition_supported(preset: Mapping[str, Any] | None) -> bool:
    """Czy ozdobnik można bezstratnie przenieść przez zwykłe rekordy `holes`."""
    if not isinstance(preset, Mapping) or str(preset.get("category", "")) != "Ozdobniki":
        return False
    children = preset.get("children") if isinstance(preset.get("children"), list) else None
    if children is not None:
        if not children:
            return False
        return all(
            isinstance(child, Mapping)
            and str(child.get("type", "")) in _WIZARD2_GENERIC_DECOR_TYPES
            for child in children
        )
    return str(preset.get("type", "")) in _WIZARD2_GENERIC_DECOR_TYPES


def decorative_preset_names(*, catalog=None, service: PresetService | None = None) -> tuple[str, ...]:
    """Kompatybilne presety kategorii Ozdobniki z aktywnej biblioteki."""
    rows: list[tuple[str, str]] = []
    for name, raw in _catalog_items(catalog=catalog, service=service):
        if not _decorative_definition_supported(raw):
            continue
        rows.append((str(raw.get("subcategory", "") or ""), str(name)))
    rows.sort(key=lambda row: (row[0].casefold(), row[1].casefold()))
    return tuple(name for _subcategory, name in rows)


def _rotated_children_envelope(preset: Mapping[str, Any]) -> tuple[float, float]:
    """AABB całego presetu z uwzględnieniem obrotu dzieci i deklarowanego W/H."""
    declared_w = float(preset.get("w", 0.0) or 0.0)
    declared_h = float(preset.get("h", preset.get("w", 0.0)) or 0.0)
    children = preset.get("children") if isinstance(preset.get("children"), list) else None
    if not children:
        return declared_w, declared_h
    boxes: list[tuple[float, float, float, float]] = []
    for child in children:
        if not isinstance(child, Mapping):
            continue
        cx = float(child.get("x", 0.0) or 0.0)
        cy = float(child.get("y", 0.0) or 0.0)
        cw = float(child.get("w", 0.0) or 0.0)
        ch = float(child.get("h", child.get("w", 0.0)) or 0.0)
        angle = math.radians(float(child.get("rotate", child.get("rotation", 0.0)) or 0.0))
        bw = abs(math.cos(angle)) * cw + abs(math.sin(angle)) * ch
        bh = abs(math.sin(angle)) * cw + abs(math.cos(angle)) * ch
        boxes.append((cx - bw / 2.0, cy - bh / 2.0, cx + bw / 2.0, cy + bh / 2.0))
    if not boxes:
        return declared_w, declared_h
    actual_w = max(b[2] for b in boxes) - min(b[0] for b in boxes)
    actual_h = max(b[3] for b in boxes) - min(b[1] for b in boxes)
    return max(declared_w, actual_w), max(declared_h, actual_h)


def decorative_preset_envelope(
    name: str, *, catalog=None, service: PresetService | None = None
) -> tuple[float, float]:
    """Rzeczywista obwiednia planera dla bibliotecznego ozdobnika."""
    preset = preset_definition(name, catalog=catalog, service=service)
    if not _decorative_definition_supported(preset):
        raise ValueError(f"Preset nie jest kompatybilnym ozdobnikiem Kreatora 2.0: {name}")
    return _rotated_children_envelope(preset)

def ventilation_preset_names(*, catalog=None, service: PresetService | None = None) -> tuple[str, ...]:
    """Kompatybilne presety kategorii Wentylacja z *aktywnego* katalogu.

    A36 nie ogranicza listy do `presets/builtin`: nadpisanie lub własny preset
    użytkownika widoczny w głównym Edytorze biblioteki jest widoczny również
    tutaj, jeżeli jego geometria używa typów obsługiwanych przez zwykłe holes.
    """
    rows: list[tuple[str, str]] = []
    for name, raw in _catalog_items(catalog=catalog, service=service):
        if not _ventilation_definition_supported(raw):
            continue
        rows.append((str(raw.get("subcategory", "") or ""), str(name)))
    rows.sort(key=lambda row: (row[0].casefold(), row[1].casefold()))
    return tuple(name for _subcategory, name in rows)


def ventilation_preset_envelope(
    name: str, *, catalog=None, service: PresetService | None = None
) -> tuple[float, float]:
    """Rzeczywista obwiednia planera dla bibliotecznej wentylacji.

    Zwykły `preset_envelope()` historycznie wystarczał dla USB/DB9, ale nie
    uwzględniał obrotu dzieci. Motywy typu INDUSTRIAL X mają ukośne szczeliny,
    dlatego A36 liczy AABB po obrocie i jednocześnie respektuje deklarowane W/H
    całego presetu (biblioteka może celowo zostawić obszar technologiczny).
    """
    preset = preset_definition(name, catalog=catalog, service=service)
    if not _ventilation_definition_supported(preset):
        raise ValueError(f"Preset nie jest kompatybilną wentylacją Kreatora 2.0: {name}")
    return _rotated_children_envelope(preset)

def preset_size(name: str, *, catalog=None, service: PresetService | None = None) -> tuple[float, float]:
    p = preset_definition(name, catalog=catalog, service=service)
    return float(p.get("w", 0.0) or 0.0), float(p.get("h", 0.0) or 0.0)


def display_geometry(name: str, *, catalog=None, service: PresetService | None = None) -> dict[str, float | str]:
    """Wymiary okna i roboczej strefy modułu dla wybranego presetu.

    Biblioteka definiuje aktywne okno. Kreator rezerwuje wokół niego po 4 mm
    w X oraz po 4.5 mm w Y na PCB/ramkę modułu; jest to reguła montażowa 2.0,
    a nie druga kopia kształtu okna.
    """
    w, h = preset_size(name, catalog=catalog, service=service)
    return {
        "name": str(name),
        "window_w": w,
        "window_h": h,
        "module_w": w + 8.0,
        "module_h": h + 9.0,
    }


def preset_envelope(name: str, *, lightpipe_clearance_side: float | None = None, catalog=None, service: PresetService | None = None) -> tuple[float, float]:
    """Zwraca lokalną obwiednię 2D całego presetu.

    Dla presetu złożonego obejmuje wszystkie dzieci razem z ich przesunięciami.
    To pozwala planerowi Kreatora 2.0 traktować np. DB9 + dwa otwory śrub jako
    jeden nierozrywalny element i nie dublować wymiarów w GUI.
    """
    preset = preset_definition(name, catalog=catalog, service=service)
    children = preset.get("children") if isinstance(preset.get("children"), list) else None
    if not children:
        return preset_size(name, catalog=catalog, service=service)

    lightpipe_params = deepcopy(preset.get("lightpipe_params", {})) if str(preset.get("module_kind", "")) == "rounded_rect_lightpipe" else {}
    clearance = None if lightpipe_clearance_side is None else max(float(lightpipe_clearance_side), 0.0)
    boxes: list[tuple[float, float, float, float]] = []
    for child in children:
        if not isinstance(child, Mapping):
            continue
        cx = float(child.get("x", 0.0) or 0.0)
        cy = float(child.get("y", 0.0) or 0.0)
        cw = float(child.get("w", 0.0) or 0.0)
        ch = float(child.get("h", child.get("w", 0.0)) or 0.0)
        if lightpipe_params and str(child.get("role", "")) == "lightpipe_opening":
            insert_w = float(lightpipe_params.get("insert_w", cw or 8.0) or 8.0)
            insert_h = float(lightpipe_params.get("insert_h", ch or 3.0) or 3.0)
            lp_clearance = float(lightpipe_params.get("clearance", 0.15) or 0.0) if clearance is None else clearance
            cw = insert_w + 2.0 * lp_clearance
            ch = insert_h + 2.0 * lp_clearance
        if cw <= 0 or ch <= 0:
            continue
        boxes.append((cx - cw / 2.0, cy - ch / 2.0, cx + cw / 2.0, cy + ch / 2.0))
    if not boxes:
        return preset_size(name, catalog=catalog, service=service)
    lo_x = min(b[0] for b in boxes); lo_y = min(b[1] for b in boxes)
    hi_x = max(b[2] for b in boxes); hi_y = max(b[3] for b in boxes)
    return hi_x - lo_x, hi_y - lo_y


def _local_to_project(wall: str, base_x: float, base_y: float, base_z: float, local_x: float, local_y: float) -> tuple[float, float, float]:
    wall = str(wall or "front").lower()
    if wall in {"left", "right", "left_inside", "right_inside"}:
        return base_x, base_y + local_x, base_z + local_y
    if wall in {"lid", "lid_inside", "bottom", "bottom_inside"}:
        return base_x + local_x, base_y + local_y, base_z
    # FRONT/BACK oraz panel_front/panel_back: lokalne X/Z.
    return base_x + local_x, base_y, base_z + local_y


def _base_hole_from_definition(defn: Mapping[str, Any], *, name: str, wall: str, x: float, y: float, z: float) -> dict[str, Any]:
    depth = float(defn.get("depth", defn.get("feature_depth", 1.0)) or 1.0)
    return {
        "name": str(name),
        "wall": str(wall),
        "type": str(defn.get("type", "rect")),
        "feature_mode": str(defn.get("feature_mode", "cut") or "cut"),
        "depth": depth,
        "feature_depth": depth,
        "panel_feature_side": str(defn.get("panel_feature_side", "outside") or "outside"),
        "radius": float(defn.get("radius", 0.0) or 0.0),
        "rotate": float(defn.get("rotate", defn.get("rotation", 0.0)) or 0.0),
        "x": float(x),
        "y": float(y),
        "z": float(z),
        "w": float(defn.get("w", 10.0) or 10.0),
        "h": float(defn.get("h", defn.get("w", 10.0)) or 10.0),
        "enabled": bool(defn.get("enabled", True)),
        "locked": False,
    }


def instantiate_library_preset(
    preset_name: str,
    *,
    wall: str,
    x: float,
    y: float,
    z: float,
    instance_suffix: str = "",
    lightpipe_clearance_side: float | None = None,
    service: PresetService | None = None,
    catalog=None,
) -> list[dict[str, Any]]:
    """Tworzy zwykłe rekordy projektu z definicji wspólnej biblioteki.

    ``instance_suffix`` zmienia tylko wyświetlaną nazwę egzemplarza, nie nazwę
    źródłowego presetu. Dzięki temu provenance nadal wskazuje jedną definicję.
    """
    preset = preset_definition(preset_name, catalog=catalog, service=service)
    local_service = service or PresetService(catalog or builtin_preset_catalog())
    is_compound = str(preset.get("type", "")) == "compound" or isinstance(preset.get("children"), list)
    suffix = str(instance_suffix or "")

    if not is_compound:
        label = str(preset.get("name", preset_name)) + suffix
        hole = _base_hole_from_definition(preset, name=label, wall=wall, x=x, y=y, z=z)
        local_service.stamp_instance(preset_name, [hole], preset=preset)
        hole.setdefault("_core_id", local_service.new_core_hole_id())
        return [hole]

    children = preset.get("children") if isinstance(preset.get("children"), list) else []
    group_id = PresetService.new_group_id("grp_wiz2") if bool(preset.get("grouped", True)) else ""
    group_name = str(preset.get("name", preset_name)) + suffix
    lightpipe_params = deepcopy(preset.get("lightpipe_params", {})) if str(preset.get("module_kind", "")) == "rounded_rect_lightpipe" else {}
    if lightpipe_params and lightpipe_clearance_side is not None:
        lightpipe_params["clearance"] = max(float(lightpipe_clearance_side), 0.0)

    holes: list[dict[str, Any]] = []
    for child in children:
        if not isinstance(child, Mapping):
            continue
        child_def = deepcopy(dict(child))
        lx = float(child_def.get("x", 0.0) or 0.0)
        ly = float(child_def.get("y", 0.0) or 0.0)
        px, py, pz = _local_to_project(wall, float(x), float(y), float(z), lx, ly)

        # Parametryczny light-pipe: otwór zawsze odpowiada aktualnemu insert + 2*luz.
        if lightpipe_params and str(child_def.get("role", "")) == "lightpipe_opening":
            insert_w = float(lightpipe_params.get("insert_w", child_def.get("w", 8.0)) or 8.0)
            insert_h = float(lightpipe_params.get("insert_h", child_def.get("h", 3.0)) or 3.0)
            clearance = float(lightpipe_params.get("clearance", 0.15) or 0.0)
            corner_r = float(lightpipe_params.get("corner_r", 1.0) or 0.0)
            child_def["w"] = insert_w + 2.0 * clearance
            child_def["h"] = insert_h + 2.0 * clearance
            child_def["radius"] = min(corner_r + clearance, child_def["w"] / 2.0, child_def["h"] / 2.0)

        label = str(child_def.get("name", preset.get("name", preset_name))) + suffix
        hole = _base_hole_from_definition(child_def, name=label, wall=wall, x=px, y=py, z=pz)
        role = str(child_def.get("role", "") or "part")
        if group_id:
            hole["group_id"] = group_id
            hole["group_name"] = group_name
            hole["group_role"] = role
        if lightpipe_params:
            hole["lightpipe_params"] = deepcopy(lightpipe_params)
        holes.append(hole)

    local_service.stamp_instance(preset_name, holes, preset=preset)
    for hole in holes:
        hole.setdefault("_core_id", local_service.new_core_hole_id())
    return holes
