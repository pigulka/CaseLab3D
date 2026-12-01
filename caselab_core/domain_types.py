"""Typed domain vocabulary for CaseLab 3D.

This module deliberately has no Tkinter dependency.  It centralises values that
were historically repeated as string literals across the desktop and web code.
The enums inherit from ``str`` so they remain JSON-compatible and compare equal
to legacy strings.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping, TypedDict


class StringEnum(str, Enum):
    def __str__(self) -> str:
        return self.value


class Wall(StringEnum):
    FRONT = "front"
    BACK = "back"
    LEFT = "left"
    RIGHT = "right"
    LID = "lid"
    BOTTOM = "bottom"
    FRONT_INSIDE = "front_inside"
    BACK_INSIDE = "back_inside"
    LEFT_INSIDE = "left_inside"
    RIGHT_INSIDE = "right_inside"
    LID_INSIDE = "lid_inside"
    BOTTOM_INSIDE = "bottom_inside"
    PANEL_FRONT = "panel_front"
    PANEL_BACK = "panel_back"


class FeatureMode(StringEnum):
    CUT = "cut"
    RECESS = "recess"
    RAISED = "raised"
    THROUGH = "through"


class HoleType(StringEnum):
    RECT = "rect"
    ROUNDED = "rounded"
    CIRCLE = "circle"
    OVAL = "oval"
    SLOT = "slot"
    POLYGON = "polygon"
    CUSTOM = "custom"


class ExportMode(StringEnum):
    BODY = "body"
    LID = "lid"
    ASSEMBLY = "assembly"
    PANEL_FRONT = "panel_front"
    PANEL_BACK = "panel_back"


VALID_WALL_VALUES: frozenset[str] = frozenset(item.value for item in Wall)
VALID_HOLE_TYPE_VALUES: frozenset[str] = frozenset(item.value for item in HoleType)
VALID_FEATURE_MODE_VALUES: frozenset[str] = frozenset(item.value for item in FeatureMode)


class HoleDict(TypedDict, total=False):
    name: str
    wall: str
    type: str
    x: float
    y: float
    z: float
    w: float
    h: float
    radius: float
    diameter: float
    feature_mode: str
    feature_depth: float
    enabled: bool
    locked: bool
    group_id: str
    group_name: str
    group_role: str
    _core_id: str


@dataclass(slots=True)
class HoleRecord:
    """Small typed value object used at service boundaries.

    Legacy project files still store dictionaries.  ``HoleRecord`` therefore
    converts both ways and does not force a project-format migration.
    """

    name: str
    wall: str
    type: str = HoleType.RECT.value
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    w: float = 1.0
    h: float = 1.0
    radius: float = 0.0
    feature_mode: str = FeatureMode.CUT.value
    feature_depth: float = 0.0
    enabled: bool = True
    locked: bool = False
    core_id: str = ""

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "HoleRecord":
        return cls(
            name=str(data.get("name", "")),
            wall=str(data.get("wall", "")),
            type=str(data.get("type", HoleType.RECT.value)),
            x=float(data.get("x", 0.0) or 0.0),
            y=float(data.get("y", 0.0) or 0.0),
            z=float(data.get("z", 0.0) or 0.0),
            w=float(data.get("w", 1.0) or 0.0),
            h=float(data.get("h", 1.0) or 0.0),
            radius=float(data.get("radius", 0.0) or 0.0),
            feature_mode=str(data.get("feature_mode", FeatureMode.CUT.value)),
            feature_depth=float(data.get("feature_depth", 0.0) or 0.0),
            enabled=bool(data.get("enabled", True)),
            locked=bool(data.get("locked", False)),
            core_id=str(data.get("_core_id", "")),
        )

    def to_dict(self) -> HoleDict:
        result: HoleDict = {
            "name": self.name,
            "wall": self.wall,
            "type": self.type,
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "w": self.w,
            "h": self.h,
            "radius": self.radius,
            "feature_mode": self.feature_mode,
            "feature_depth": self.feature_depth,
            "enabled": self.enabled,
            "locked": self.locked,
        }
        if self.core_id:
            result["_core_id"] = self.core_id
        return result
