"""Generatory geometrii OpenSCAD CaseLab 3D."""

from .hole_shapes import BASIC_HOLE_SHAPES, SPECIAL_HOLE_SHAPES, ALL_HOLE_SHAPES
from .scad_context import GeometryContext, round_post_circle_safe_diameter
from .parameter_contract import prepare_geometry_params
from .scad_generation import (
    generate_round_scad,
    generate_rectangular_scad,
    scad_escape_text,
    texts_to_scad,
    holes_to_scad,
)

__all__ = [
    "GeometryContext",
    "BASIC_HOLE_SHAPES",
    "SPECIAL_HOLE_SHAPES",
    "ALL_HOLE_SHAPES",
    "round_post_circle_safe_diameter",
    "prepare_geometry_params",
    "generate_round_scad",
    "generate_rectangular_scad",
    "scad_escape_text",
    "texts_to_scad",
    "holes_to_scad",
]
