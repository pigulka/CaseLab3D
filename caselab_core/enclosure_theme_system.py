"""A47 — uniwersalny system motywów całej obudowy CaseLab 3D.

Warstwa jest celowo niezależna od Tkintera i od generatora SCAD.  Definicja
motywu mówi *co* ma zostać zastosowane (structure/surface/front/display/
hardware/decoration), natomiast adapter UI wybiera istniejące, sprawdzone
mechanizmy CaseLab do wykonania tych warstw.

RIVETED CRATE pozostaje kompatybilnym backendem A44. WOOD HI-FI korzysta z
parametrycznych tekstur powierzchni. A48 rozszerza rejestr o LAB INSTRUMENT i
DESKTOP CONSOLE. A49 aktywował warstwę ruchomego ekranu, a A50 dodaje jej
osobne części do druku.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Mapping

THEME_LAYER_ORDER = (
    "structure",
    "surface",
    "front_layout",
    "display_assembly",
    "hardware",
    "decoration",
)

_DEFAULT_SURFACES = ("lid", "front", "back", "left", "right")

_THEMES = {
    "WOOD HI-FI / AUDIO TOWER": {
        "family": "WOOD / AUDIO",
        "title": "WOOD HI-FI / AUDIO TOWER",
        "description": (
            "Drewniane boki / pokrywa oraz techniczny front w stylu segmentu Hi-Fi. "
            "Front dostaje delikatne szczotkowanie i modułowe akcenty audio."
        ),
        "variants": {
            "OAK + BLACK FRONT": {
                "description": "Jasny dąb z czarnym, szczotkowanym frontem. Klasyczny wygląd wzmacniacza lub odtwarzacza Hi-Fi.",
                "structure": {"kind": "classic_box", "corner_style": "rounded"},
                "surface": {
                    "wood_pattern": "WOOD GRAIN — OAK",
                    "front_pattern": "BRUSHED PANEL — HORIZONTAL",
                    "wood_depth": 0.28,
                    "front_depth": 0.18,
                    "density": "Średnia",
                    "margin": 2.6,
                    "clearance": 1.5,
                    "wood_walls": ("lid", "left", "right"),
                    "front_walls": ("front", "back"),
                },
                "front_layout": {"style": "HIFI CLASSIC", "accent_depth": 0.40, "knob_height": 1.8},
                "display_assembly": {"kind": "existing_or_future", "position": "upper_center"},
                "hardware": {"feet": "optional", "fasteners": "hidden_preferred"},
                "decoration": {"label": "OAK / BLACK"},
            },
            "WALNUT + BLACK FRONT": {
                "description": "Ciepły orzech i czarny front. Najbardziej klasyczny wariant domowego sprzętu audio.",
                "structure": {"kind": "classic_box", "corner_style": "rounded"},
                "surface": {
                    "wood_pattern": "WOOD GRAIN — WALNUT",
                    "front_pattern": "BRUSHED PANEL — HORIZONTAL",
                    "wood_depth": 0.32,
                    "front_depth": 0.18,
                    "density": "Średnia",
                    "margin": 2.6,
                    "clearance": 1.5,
                    "wood_walls": ("lid", "left", "right"),
                    "front_walls": ("front", "back"),
                },
                "front_layout": {"style": "HIFI CLASSIC", "accent_depth": 0.42, "knob_height": 1.9},
                "display_assembly": {"kind": "existing_or_future", "position": "upper_center"},
                "hardware": {"feet": "optional", "fasteners": "hidden_preferred"},
                "decoration": {"label": "WALNUT / BLACK"},
            },
            "DARK WOOD + SILVER FRONT": {
                "description": "Ciemne drewno i srebrny, drobno szczotkowany front. Styl nowoczesnego segmentu premium.",
                "structure": {"kind": "classic_box", "corner_style": "rounded"},
                "surface": {
                    "wood_pattern": "WOOD GRAIN — DARK WOOD",
                    "front_pattern": "BRUSHED PANEL — FINE",
                    "wood_depth": 0.34,
                    "front_depth": 0.16,
                    "density": "Gęsta",
                    "margin": 2.4,
                    "clearance": 1.5,
                    "wood_walls": ("lid", "left", "right"),
                    "front_walls": ("front", "back"),
                },
                "front_layout": {"style": "HIFI SILVER", "accent_depth": 0.34, "knob_height": 1.6},
                "display_assembly": {"kind": "existing_or_future", "position": "upper_center"},
                "hardware": {"feet": "optional", "fasteners": "hidden_preferred"},
                "decoration": {"label": "DARK WOOD / SILVER"},
            },
        },
        "default_variant": "WALNUT + BLACK FRONT",
        "default_surfaces": _DEFAULT_SURFACES,
        "backend": "wood_hifi",
    },
    "LAB INSTRUMENT": {
        "family": "LAB / TEST EQUIPMENT",
        "title": "LAB INSTRUMENT",
        "description": (
            "Obudowa przyrządu pomiarowego z uporządkowanym panelem operatorskim: "
            "strefa ekranu, enkoder/pokrętła, przyciski oraz gniazda pomiarowe."
        ),
        "variants": {
            "MODERN DIGITAL": {
                "description": "Nowoczesny przyrząd cyfrowy: szeroki ekran, duży enkoder, rząd klawiszy i uporządkowane gniazda pomiarowe.",
                "structure": {"kind": "classic_box", "panel_style": "bench"},
                "surface": {
                    "panel_pattern": "BRUSHED PANEL — FINE", "panel_depth": 0.15,
                    "density": "Średnia", "margin": 2.4, "clearance": 1.5,
                    "panel_walls": ("lid", "front", "back", "left", "right"),
                },
                "front_layout": {
                    "style": "LAB MODERN", "accent_depth": 0.42,
                    "knob_height": 1.7, "port_depth": 0.55,
                },
                "display_assembly": {"kind": "reserved_tilting", "position": "upper_left", "tilt_ready": True, "print_parts": True, "schema": "A50"},
                "hardware": {"feet": "bench", "handle": "optional", "connectors": "measurement"},
                "decoration": {"label": "MODERN DIGITAL"},
            },
            "BENCH PRECISION": {
                "description": "Klasyczny przyrząd stołowy: centralny ekran, dwie sekcje sterowania i czytelna dolna strefa gniazd BNC/banana.",
                "structure": {"kind": "classic_box", "panel_style": "bench"},
                "surface": {
                    "panel_pattern": "BRUSHED PANEL — HORIZONTAL", "panel_depth": 0.17,
                    "density": "Średnia", "margin": 2.6, "clearance": 1.6,
                    "panel_walls": ("lid", "front", "back", "left", "right"),
                },
                "front_layout": {
                    "style": "LAB BENCH", "accent_depth": 0.45,
                    "knob_height": 1.9, "port_depth": 0.60,
                },
                "display_assembly": {"kind": "reserved_tilting", "position": "upper_center", "tilt_ready": True, "print_parts": True, "schema": "A50"},
                "hardware": {"feet": "bench", "handle": "optional", "connectors": "measurement"},
                "decoration": {"label": "BENCH PRECISION"},
            },
            "RETRO TEST": {
                "description": "Stylistyka aparatury z lat 70./80.: okno miernika/ekranu, dwa duże pokrętła i wyraźnie wydzielona strefa wejść.",
                "structure": {"kind": "classic_box", "panel_style": "retro_bench"},
                "surface": {
                    "panel_pattern": "BRUSHED PANEL — HORIZONTAL", "panel_depth": 0.20,
                    "density": "Rzadka", "margin": 2.8, "clearance": 1.6,
                    "panel_walls": ("lid", "front", "back", "left", "right"),
                },
                "front_layout": {
                    "style": "LAB RETRO", "accent_depth": 0.52,
                    "knob_height": 2.2, "port_depth": 0.62,
                },
                "display_assembly": {"kind": "reserved_tilting", "position": "upper_left", "tilt_ready": True, "print_parts": True, "schema": "A50"},
                "hardware": {"feet": "bench", "handle": "top_optional", "connectors": "measurement"},
                "decoration": {"label": "RETRO TEST"},
            },
        },
        "default_variant": "MODERN DIGITAL",
        "default_surfaces": _DEFAULT_SURFACES,
        "backend": "lab_console",
    },
    "DESKTOP CONSOLE": {
        "family": "LAB / CONTROL CONSOLE",
        "title": "DESKTOP CONSOLE",
        "description": (
            "Konsola operatorska do urządzeń sterujących i pomiarowych. Układ frontu jest "
            "szerszy i bardziej panelowy niż w klasycznym przyrządzie stołowym."
        ),
        "variants": {
            "MODERN CONTROL": {
                "description": "Nowoczesna konsola: szeroki ekran, jeden główny enkoder, klawisze funkcyjne i dolna strefa przyłączy.",
                "structure": {"kind": "classic_box", "panel_style": "console"},
                "surface": {
                    "panel_pattern": "BRUSHED PANEL — FINE", "panel_depth": 0.15,
                    "density": "Średnia", "margin": 2.4, "clearance": 1.5,
                    "panel_walls": ("lid", "front", "back", "left", "right"),
                },
                "front_layout": {
                    "style": "CONSOLE MODERN", "accent_depth": 0.40,
                    "knob_height": 1.7, "port_depth": 0.52,
                },
                "display_assembly": {"kind": "reserved_tilting", "position": "upper_center", "tilt_ready": True, "print_parts": True, "schema": "A50"},
                "hardware": {"feet": "desktop", "handle": "none", "connectors": "mixed"},
                "decoration": {"label": "MODERN CONTROL"},
            },
            "FIELD TERMINAL": {
                "description": "Terenowy terminal pomiarowy: ekran po lewej, duży enkoder po prawej, wyraźne klawisze i szybki dostęp do wejść.",
                "structure": {"kind": "classic_box", "panel_style": "field_console"},
                "surface": {
                    "panel_pattern": "BRUSHED PANEL — HORIZONTAL", "panel_depth": 0.18,
                    "density": "Średnia", "margin": 2.8, "clearance": 1.7,
                    "panel_walls": ("lid", "front", "back", "left", "right"),
                },
                "front_layout": {
                    "style": "CONSOLE FIELD", "accent_depth": 0.48,
                    "knob_height": 2.0, "port_depth": 0.62,
                },
                "display_assembly": {"kind": "reserved_tilting", "position": "upper_left", "tilt_ready": True, "print_parts": True, "schema": "A50"},
                "hardware": {"feet": "rugged", "handle": "optional", "connectors": "mixed"},
                "decoration": {"label": "FIELD TERMINAL"},
            },
            "RETRO CONSOLE": {
                "description": "Konsola retro: mniejsze okno wskaźnika, dwa duże pokrętła, rząd przełączników i mocno podzielony panel operatorski.",
                "structure": {"kind": "classic_box", "panel_style": "retro_console"},
                "surface": {
                    "panel_pattern": "BRUSHED PANEL — HORIZONTAL", "panel_depth": 0.20,
                    "density": "Rzadka", "margin": 3.0, "clearance": 1.7,
                    "panel_walls": ("lid", "front", "back", "left", "right"),
                },
                "front_layout": {
                    "style": "CONSOLE RETRO", "accent_depth": 0.52,
                    "knob_height": 2.25, "port_depth": 0.62,
                },
                "display_assembly": {"kind": "reserved_tilting", "position": "upper_left", "tilt_ready": True, "print_parts": True, "schema": "A50"},
                "hardware": {"feet": "desktop", "handle": "optional", "connectors": "mixed"},
                "decoration": {"label": "RETRO CONSOLE"},
            },
        },
        "default_variant": "MODERN CONTROL",
        "default_surfaces": _DEFAULT_SURFACES,
        "backend": "lab_console",
    },
    "RIVETED CRATE": {
        "family": "INDUSTRIAL / RIVETED",
        "title": "RIVETED CRATE",
        "description": "Dotychczasowy A44: skóra A41 + EDGE ARMOR A42 + ciągły SEAM A43.",
        "variants": {
            "LIGHT": {"profile": "LIGHT", "description": "Lekka odmiana przemysłowa: mniej okuć i nitów, spokojniejszy wygląd."},
            "STANDARD": {"profile": "STANDARD", "description": "Zbalansowany RIVETED: skóra, okucia i łączenia bez przesadnie ciężkiej geometrii."},
            "HEAVY": {"profile": "HEAVY", "description": "Najcięższy wygląd skrzyni technicznej: mocne okucia, gęstsze nity i wyraźne łączenia."},
        },
        "default_variant": "STANDARD",
        "default_surfaces": _DEFAULT_SURFACES,
        "backend": "riveted_a44",
    },
}



# A47A — prosty selektor użytkownika.  Celowo oddziela *rodzaj obudowy*
# (preset) od *charakteru powierzchni* (motyw) i od konkretnego wariantu
# wykonania (styl).  Backend A47 pozostaje bez zmian, więc starsze projekty
# nadal zapisują theme + variant i nie wymagają migracji geometrii.
_SIMPLE_SELECTOR = {
    "AUDIO TOWER / HI-FI": {
        "description": (
            "Segment sprzętu audio: szeroki front, centralna strefa ekranu, duża gałka "
            "i spokojny podział panelu. Dobry punkt startowy dla DAC-a, wzmacniacza lub odtwarzacza."
        ),
        "motifs": {
            "WOOD": {
                "description": "Drewno na bokach/pokrywie połączone z technicznym frontem audio.",
                "styles": {
                    "OAK + BLACK FRONT": ("WOOD HI-FI / AUDIO TOWER", "OAK + BLACK FRONT"),
                    "WALNUT + BLACK FRONT": ("WOOD HI-FI / AUDIO TOWER", "WALNUT + BLACK FRONT"),
                    "DARK WOOD + SILVER FRONT": ("WOOD HI-FI / AUDIO TOWER", "DARK WOOD + SILVER FRONT"),
                },
                "default_style": "WALNUT + BLACK FRONT",
            },
        },
        "default_motif": "WOOD",
    },
    "LAB INSTRUMENT": {
        "description": (
            "Przyrząd pomiarowy na stół warsztatowy: ekran, enkoder/pokrętła, klawisze "
            "oraz strefa gniazd BNC/banana. Przygotowany pod późniejszy ruchomy ekran."
        ),
        "motifs": {
            "MEASUREMENT LAB": {
                "description": "Techniczny panel pomiarowy z logicznym podziałem stref obsługi i przyłączy.",
                "styles": {
                    "MODERN DIGITAL": ("LAB INSTRUMENT", "MODERN DIGITAL"),
                    "BENCH PRECISION": ("LAB INSTRUMENT", "BENCH PRECISION"),
                    "RETRO TEST": ("LAB INSTRUMENT", "RETRO TEST"),
                },
                "default_style": "MODERN DIGITAL",
            },
        },
        "default_motif": "MEASUREMENT LAB",
    },
    "DESKTOP CONSOLE": {
        "description": (
            "Konsola operatorska do sterownika, analizatora lub urządzenia pomiarowego. "
            "Szeroki panel organizuje ekran, klawisze, enkodery i złącza w jedną całość."
        ),
        "motifs": {
            "CONTROL DESK": {
                "description": "Panel operatorski w stylu stanowiska kontrolnego; gotowy pod późniejszy panel pochylony/podnoszony.",
                "styles": {
                    "MODERN CONTROL": ("DESKTOP CONSOLE", "MODERN CONTROL"),
                    "FIELD TERMINAL": ("DESKTOP CONSOLE", "FIELD TERMINAL"),
                    "RETRO CONSOLE": ("DESKTOP CONSOLE", "RETRO CONSOLE"),
                },
                "default_style": "MODERN CONTROL",
            },
        },
        "default_motif": "CONTROL DESK",
    },
    "CLASSIC / INDUSTRIAL CRATE": {
        "description": (
            "Klasyczna prostokątna obudowa techniczna. Motyw może dodać blachę, nity, "
            "okucia krawędzi i linie łączeń bez zmiany podstawowej bryły projektu."
        ),
        "motifs": {
            "RIVETED METAL": {
                "description": "Przemysłowa skóra RIVETED z okuciami EDGE ARMOR i ciągłymi łączeniami paneli.",
                "styles": {
                    "LIGHT": ("RIVETED CRATE", "LIGHT"),
                    "STANDARD": ("RIVETED CRATE", "STANDARD"),
                    "HEAVY": ("RIVETED CRATE", "HEAVY"),
                },
                "default_style": "STANDARD",
            },
        },
        "default_motif": "RIVETED METAL",
    },
}


def selector_preset_names() -> tuple[str, ...]:
    return tuple(_SIMPLE_SELECTOR.keys())


def selector_preset_description(preset_name: str) -> str:
    data = _SIMPLE_SELECTOR.get(str(preset_name or ""), {})
    return str(data.get("description", ""))


def selector_motif_names(preset_name: str) -> tuple[str, ...]:
    data = _SIMPLE_SELECTOR.get(str(preset_name or ""), {})
    return tuple((data.get("motifs", {}) or {}).keys())


def selector_default_motif(preset_name: str) -> str:
    data = _SIMPLE_SELECTOR.get(str(preset_name or ""), {})
    names = selector_motif_names(preset_name)
    wanted = str(data.get("default_motif", "") or "")
    return wanted if wanted in names else (names[0] if names else "")


def selector_motif_description(preset_name: str, motif_name: str) -> str:
    data = _SIMPLE_SELECTOR.get(str(preset_name or ""), {})
    motif = (data.get("motifs", {}) or {}).get(str(motif_name or ""), {})
    return str(motif.get("description", ""))


def selector_style_names(preset_name: str, motif_name: str) -> tuple[str, ...]:
    data = _SIMPLE_SELECTOR.get(str(preset_name or ""), {})
    motif = (data.get("motifs", {}) or {}).get(str(motif_name or ""), {})
    return tuple((motif.get("styles", {}) or {}).keys())


def selector_default_style(preset_name: str, motif_name: str) -> str:
    data = _SIMPLE_SELECTOR.get(str(preset_name or ""), {})
    motif = (data.get("motifs", {}) or {}).get(str(motif_name or ""), {})
    names = selector_style_names(preset_name, motif_name)
    wanted = str(motif.get("default_style", "") or "")
    return wanted if wanted in names else (names[0] if names else "")


def selector_style_description(preset_name: str, motif_name: str, style_name: str) -> str:
    resolved = selector_resolve(preset_name, motif_name, style_name)
    if not resolved:
        return ""
    payload = theme_variant(resolved["theme"], resolved["variant"])
    return str(payload.get("description", ""))


def selector_resolve(preset_name: str, motif_name: str | None = None, style_name: str | None = None) -> dict:
    preset = str(preset_name or "")
    if preset not in _SIMPLE_SELECTOR:
        names = selector_preset_names()
        preset = names[0] if names else ""
    if not preset:
        return {}
    motif = str(motif_name or "")
    motifs = selector_motif_names(preset)
    if motif not in motifs:
        motif = selector_default_motif(preset)
    styles = selector_style_names(preset, motif)
    style = str(style_name or "")
    if style not in styles:
        style = selector_default_style(preset, motif)
    data = _SIMPLE_SELECTOR[preset]["motifs"][motif]
    theme, variant = data["styles"][style]
    definition = theme_definition(theme)
    return {
        "preset": preset,
        "motif": motif,
        "style": style,
        "theme": theme,
        "variant": variant,
        "surfaces": list(definition.get("default_surfaces", _DEFAULT_SURFACES)),
    }


def selector_from_theme(theme_name: str, variant_name: str | None = None) -> dict:
    wanted_theme = str(theme_name or "").upper()
    wanted_variant = str(variant_name or "").upper()
    for preset, pdata in _SIMPLE_SELECTOR.items():
        for motif, mdata in (pdata.get("motifs", {}) or {}).items():
            for style, pair in (mdata.get("styles", {}) or {}).items():
                theme, variant = pair
                if theme.upper() == wanted_theme and (not wanted_variant or variant.upper() == wanted_variant):
                    return {"preset": preset, "motif": motif, "style": style, "theme": theme, "variant": variant}
    return selector_resolve(selector_preset_names()[0] if selector_preset_names() else "")

def theme_names() -> tuple[str, ...]:
    """Stabilna kolejność gotowych motywów A47."""
    return tuple(_THEMES.keys())


def theme_definition(name: str) -> dict:
    key = str(name or "").strip().upper()
    for theme_name, definition in _THEMES.items():
        if theme_name.upper() == key:
            return deepcopy(definition)
    raise ValueError(f"Nieznany motyw obudowy: {name}")


def theme_variants(name: str) -> tuple[str, ...]:
    definition = theme_definition(name)
    return tuple(str(k) for k in definition.get("variants", {}).keys())


def default_variant(name: str) -> str:
    definition = theme_definition(name)
    wanted = str(definition.get("default_variant", "") or "")
    variants = theme_variants(name)
    return wanted if wanted in variants else (variants[0] if variants else "")


def theme_variant(name: str, variant: str | None = None) -> dict:
    definition = theme_definition(name)
    variants = definition.get("variants", {})
    wanted = str(variant or "").strip().upper()
    for variant_name, payload in variants.items():
        if str(variant_name).upper() == wanted:
            result = deepcopy(payload)
            result["variant"] = str(variant_name)
            return result
    fallback = default_variant(name)
    if not fallback:
        return {"variant": ""}
    result = deepcopy(variants[fallback])
    result["variant"] = fallback
    return result


def normalize_theme_selection(raw: Mapping | None) -> dict:
    """Normalizuj wybór z UI/Kreatora do jednego kontraktu A47."""
    raw = raw if isinstance(raw, Mapping) else {}
    requested = str(raw.get("theme", raw.get("name", "")) or "").strip()
    available = theme_names()
    name = next((n for n in available if n.upper() == requested.upper()), available[0])
    variant_payload = theme_variant(name, raw.get("variant"))
    definition = theme_definition(name)

    surfaces = []
    surface_keys = ("lid", "front", "back", "left", "right", "bottom")
    has_explicit_surface_flags = any(wall in raw for wall in surface_keys)
    for wall in surface_keys:
        explicit = raw.get(wall)
        if explicit is None:
            continue
        if bool(explicit):
            surfaces.append(wall)

    # Jawnie przekazane [] albo same flagi False oznaczają "brak wyboru".
    # Domyślne powierzchnie stosujemy wyłącznie wtedy, gdy caller w ogóle
    # nie podał informacji o powierzchniach (np. zwykłe theme_summary(name)).
    has_supplied_surface_list = "surfaces" in raw
    if not has_explicit_surface_flags and has_supplied_surface_list:
        supplied = raw.get("surfaces")
        if isinstance(supplied, (list, tuple, set)):
            surfaces = [
                str(w).strip().lower() for w in supplied
                if str(w).strip().lower() in set(surface_keys)
            ]
    if not has_explicit_surface_flags and not has_supplied_surface_list:
        surfaces = list(definition.get("default_surfaces", _DEFAULT_SURFACES))

    return {
        "enabled": bool(raw.get("enabled", True)),
        "theme": name,
        "variant": variant_payload.get("variant", default_variant(name)),
        "family": str(definition.get("family", "")),
        "backend": str(definition.get("backend", "")),
        "surfaces": list(dict.fromkeys(surfaces)),
        "layers": {layer: deepcopy(variant_payload.get(layer, {})) for layer in THEME_LAYER_ORDER},
        "profile": str(variant_payload.get("profile", "")),
    }


def theme_summary(raw: Mapping | None) -> str:
    selection = normalize_theme_selection(raw)
    walls = ", ".join(w.upper() for w in selection["surfaces"]) or "—"
    return f"{selection['theme']} • {selection['variant']} • {walls}"
