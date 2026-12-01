"""A44 — gotowe zestawy RIVETED CRATE złożone z A41+A42+A43.

Moduł jest czysty (bez Tkintera). Nie generuje nowej geometrii — przechowuje
wyłącznie spójne profile ustawień dla istniejących: wallpaper, EDGE ARMOR
i CONTINUOUS PANEL SEAMS.
"""
from __future__ import annotations
from copy import deepcopy

RIVETED_THEME_PROFILES = {
    "LIGHT": {
        "wallpaper": {
            "pattern": "RIVETED METAL — FRAME HEAVY", "mode": "mixed",
            "margin": 4.0, "clearance": 1.5, "rivet_diameter": 2.4,
            "rivet_pitch": 16.0, "rivet_height": 0.70, "rivet_head_height": 0.55,
            "rivet_profile": "DOME", "seam_width": 0.80, "seam_depth": 0.45,
            "rivet_rows": 1, "corner_plate_size": 10.0, "rivet_corner_guard": 7.0,
        },
        "edge": {"style": "CLEAN", "clearance": 1.5},
        "seam": {"style": "SINGLE SEAM", "center_ratio": 0.50, "clearance": 1.5},
    },
    "STANDARD": {
        "wallpaper": {
            "pattern": "RIVETED METAL — CRATE ARMOR", "mode": "mixed",
            "margin": 3.5, "clearance": 1.5, "rivet_diameter": 2.6,
            "rivet_pitch": 14.0, "rivet_height": 0.80, "rivet_head_height": 0.62,
            "rivet_profile": "DOME", "seam_width": 1.00, "seam_depth": 0.55,
            "rivet_rows": 1, "corner_plate_size": 10.0, "rivet_corner_guard": 7.0,
        },
        "edge": {"style": "INDUSTRIAL", "clearance": 1.5},
        "seam": {"style": "DOUBLE SEAM", "center_ratio": 0.50, "clearance": 1.5},
    },
    "HEAVY": {
        "wallpaper": {
            "pattern": "RIVETED METAL — CRATE ARMOR", "mode": "mixed",
            "margin": 3.0, "clearance": 1.5, "rivet_diameter": 2.8,
            "rivet_pitch": 13.0, "rivet_height": 0.85, "rivet_head_height": 0.70,
            "rivet_profile": "DOME", "seam_width": 1.10, "seam_depth": 0.60,
            "rivet_rows": 2, "corner_plate_size": 11.0, "rivet_corner_guard": 6.5,
        },
        "edge": {"style": "CRATE HEAVY", "clearance": 1.5},
        "seam": {"style": "CRATE BELT", "center_ratio": 0.52, "clearance": 1.5},
    },
}

def theme_profile(name: str) -> dict:
    key = str(name or "STANDARD").strip().upper()
    return deepcopy(RIVETED_THEME_PROFILES.get(key, RIVETED_THEME_PROFILES["STANDARD"]))

def profile_names():
    return tuple(RIVETED_THEME_PROFILES.keys())
