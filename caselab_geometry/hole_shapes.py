"""Czyste kontrakty kształtów otworów używane przez geometrię i UI.

Moduł nie zależy od Tkintera ani warstwy aplikacyjnej. Foundation importuje
te same obiekty i re-eksportuje je dla zachowania istniejącego API.
"""

BASIC_HOLE_SHAPES = [
    "rect",
    "rounded",
    "circle",
    "oval",
    "slot",
    "hexagon",
    "diamond",
    "cross",
    "keyhole",
    "fan_grill_cross",
    "fan_grill_rings",
    "fan_grill_honeycomb",
    "fan_grill_slats",
    "fan_post_ring",
    "fan_support_ring",
    "fan_air_duct",
    "fan_filter_frame",
    "fan_filter_seat",
]

SPECIAL_HOLE_SHAPES = [
    "usb_b",
    "mini_usb",
    "micro_usb",
    "hdmi",
    "mini_hdmi",
    "micro_hdmi",
    "db9",
    "db9_module",
    "rj45",
]

ALL_HOLE_SHAPES = BASIC_HOLE_SHAPES + SPECIAL_HOLE_SHAPES

__all__ = [
    "BASIC_HOLE_SHAPES",
    "SPECIAL_HOLE_SHAPES",
    "ALL_HOLE_SHAPES",
]
