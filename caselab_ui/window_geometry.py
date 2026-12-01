"""Bezpieczne odtwarzanie geometrii głównego okna CaseLab 3D (W550)."""
from __future__ import annotations

import re
from dataclasses import dataclass

_GEOMETRY_RE = re.compile(r"^(\d+)x(\d+)([+-]\d+)?([+-]\d+)?$")

@dataclass(frozen=True, slots=True)
class WindowBounds:
    x: int
    y: int
    width: int
    height: int

def parse_geometry(value: str) -> WindowBounds | None:
    match = _GEOMETRY_RE.match(str(value or "").strip())
    if not match:
        return None
    width, height = int(match.group(1)), int(match.group(2))
    x = int(match.group(3) or 0)
    y = int(match.group(4) or 0)
    return WindowBounds(x=x, y=y, width=width, height=height)

def normalize_geometry(value: str, *, screen_x: int, screen_y: int, screen_width: int, screen_height: int, min_width: int = 1024, min_height: int = 680, margin: int = 24) -> str:
    """Ogranicza rozmiar i pozycję tak, aby pasek tytułu pozostał na ekranie."""
    bounds = parse_geometry(value) or WindowBounds(screen_x + margin, screen_y + margin, 1500, 900)
    usable_w = max(640, int(screen_width) - 2 * margin)
    usable_h = max(480, int(screen_height) - 2 * margin)
    width = min(max(min_width, bounds.width), usable_w)
    height = min(max(min_height, bounds.height), usable_h)
    min_x = int(screen_x) + margin - width + 180
    max_x = int(screen_x) + int(screen_width) - margin - 180
    min_y = int(screen_y) + margin
    max_y = int(screen_y) + int(screen_height) - margin - 60
    x = min(max(bounds.x, min_x), max_x)
    y = min(max(bounds.y, min_y), max_y)
    return f"{width}x{height}{x:+d}{y:+d}"


# R9.12G: obszar roboczy Windows (ekran bez paska zadań) dla okien pomocniczych.
def windows_work_area() -> WindowBounds | None:
    """Zwraca obszar roboczy głównego monitora albo None poza Windows.

    SystemParametersInfoW(SPI_GETWORKAREA) dotyczy własnego procesu i nie
    wysyła komunikatów do innych okien, więc jest bezpieczne z wątku Tk.
    Współrzędne są w tej samej skali DPI co Tk tego procesu.
    """
    import os
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        rect = wintypes.RECT()
        SPI_GETWORKAREA = 0x0030
        if not ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
            return None
        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        if width <= 0 or height <= 0:
            return None
        return WindowBounds(x=int(rect.left), y=int(rect.top), width=width, height=height)
    except Exception:
        return None


def window_overflows_work_area(*, root_x: int, root_y: int, width: int, height: int, work: WindowBounds, tolerance: int = 2) -> bool:
    """Czy obszar klienta okna wychodzi poza obszar roboczy (np. pod pasek zadań)."""
    return (
        root_y + height > work.y + work.height + tolerance
        or root_x + width > work.x + work.width + tolerance
        or root_y < work.y - tolerance
    )


def fit_geometry_to_work_area(work: WindowBounds, *, border: int, title: int) -> str:
    """Geometria Tk (obszar klienta) wypełniająca obszar roboczy razem z ramką okna."""
    border = max(0, int(border))
    title = max(0, int(title))
    width = max(320, work.width - 2 * border)
    height = max(240, work.height - title - border)
    return f"{width}x{height}{work.x:+d}{work.y:+d}"
