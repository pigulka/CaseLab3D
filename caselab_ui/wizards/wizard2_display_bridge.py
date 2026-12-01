"""Kreator 2.0 — spójny most zespołu wyświetlacza LID do głównego CaseLab.

A27 usuwa rozjazd, w którym planer przesuwał okno OLED/TFT, ale po utworzeniu
projektu kieszeń/ramka, słupki i opcjonalna ramka wciskana pozostawały w (0, 0).
Moduł jest bez Tkintera: jedna funkcja wyznacza komplet parametrów projektu,
a druga rzeczywistą obwiednię zespołu używaną przez planer.
"""

from __future__ import annotations

from typing import Mapping, Any


DEFAULT_SCREW_SPACING_X = 30.0
DEFAULT_SCREW_SPACING_Y = 18.0
DEFAULT_POST_D = 4.5
DEFAULT_BEZEL_FACE_WIDTH = 8.0


def lid_display_assembly_envelope(
    display_spec: Mapping[str, Any],
    *,
    screw_spacing_x: float = DEFAULT_SCREW_SPACING_X,
    screw_spacing_y: float = DEFAULT_SCREW_SPACING_Y,
    post_d: float = DEFAULT_POST_D,
) -> tuple[float, float]:
    """Zwraca obwiednię całego aktywnego zespołu LCD na LID.

    Kieszeń/moduł oraz cztery słupki są częścią finalnej geometrii głównego
    CaseLab. Planer 2.0 musi więc rezerwować większy z tych obrysów, a nie samo
    aktywne okno.
    """
    window_w = max(float(display_spec.get("window_w", 0.0) or 0.0), 0.1)
    window_h = max(float(display_spec.get("window_h", 0.0) or 0.0), 0.1)
    pocket_w = max(float(display_spec.get("module_w", window_w) or window_w), window_w)
    pocket_h = max(float(display_spec.get("module_h", window_h) or window_h), window_h)
    posts_w = max(float(screw_spacing_x), 0.0) + max(float(post_d), 0.0)
    posts_h = max(float(screw_spacing_y), 0.0) + max(float(post_d), 0.0)
    return max(pocket_w, posts_w), max(pocket_h, posts_h)


def lid_display_project_params(
    display_spec: Mapping[str, Any],
    *,
    x: float,
    y: float,
    bezel_fit_clearance: float = 0.25,
    bezel_face_width: float = DEFAULT_BEZEL_FACE_WIDTH,
) -> dict[str, float]:
    """Komplet pól projektu dla pojedynczego OLED/TFT na LID.

    Wszystkie części zespołu dostają ten sam środek. Dzięki temu finalny projekt
    odpowiada pozycji zaakceptowanej w planerze Kreatora 2.0.
    """
    window_w = max(float(display_spec.get("window_w", 0.0) or 0.0), 0.1)
    window_h = max(float(display_spec.get("window_h", 0.0) or 0.0), 0.1)
    pocket_w = max(float(display_spec.get("module_w", window_w) or window_w), window_w)
    pocket_h = max(float(display_spec.get("module_h", window_h) or window_h), window_h)
    cx = float(x)
    cy = float(y)
    face = max(float(bezel_face_width), 0.0)

    return {
        "lid_display_window_w": window_w,
        "lid_display_window_h": window_h,
        "lid_display_pocket_w": pocket_w,
        "lid_display_pocket_h": pocket_h,
        "lid_display_x": cx,
        "lid_display_y": cy,
        # Kieszeń/ramka montażowa musi iść razem z oknem.
        "lid_display_frame_x": cx,
        "lid_display_frame_y": cy,
        # Cztery słupki są osobną grupą w głównym edytorze, ale startują
        # dokładnie w tym samym środku co wyświetlacz z Kreatora 2.0.
        "lid_display_posts_x": cx,
        "lid_display_posts_y": cy,
        # Ramka wciskana jest domyślnie wyłączona, jednak po jej późniejszym
        # włączeniu ma pojawić się nad tym samym oknem, a nie wrócić do (0,0).
        "lid_display_bezel_x": cx,
        "lid_display_bezel_y": cy,
        "lid_display_bezel_window_w": window_w,
        "lid_display_bezel_window_h": window_h,
        "lid_display_bezel_outer_w": window_w + face,
        "lid_display_bezel_outer_h": window_h + face,
        "lid_display_bezel_fit_clearance": max(float(bezel_fit_clearance), 0.0),
    }
