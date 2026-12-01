from __future__ import annotations

"""R8.2 — headless smart placement and snapping primitives.

The engine is deliberately UI-free.  It knows only project mappings and surface
items.  It can therefore serve Web, Desktop and future preset tools without
replicating coordinate math in presentation code.
"""

from dataclasses import dataclass
from math import hypot
from typing import Any, Iterable, Mapping


_WALL_ALIASES = {
    "panel_front": "front", "front_inside": "front",
    "panel_back": "back", "back_inside": "back",
    "left_inside": "left", "right_inside": "right",
    "lid_inside": "lid", "top": "lid", "cover": "lid",
    "bottom_inside": "bottom", "floor": "bottom",
}

_INTENTS = {
    "center",
    "edge_left", "edge_right", "edge_top", "edge_bottom",
    "corner_top_left", "corner_top_right",
    "corner_bottom_left", "corner_bottom_right",
}


@dataclass(frozen=True, slots=True)
class SurfaceFrame:
    wall: str
    axis_u: str
    axis_v: str
    min_u: float
    max_u: float
    min_v: float
    max_v: float
    corner_radius: float = 0.0

    @property
    def center_u(self) -> float:
        return (self.min_u + self.max_u) / 2.0

    @property
    def center_v(self) -> float:
        return (self.min_v + self.max_v) / 2.0


@dataclass(frozen=True, slots=True)
class PlacementCollision:
    kind: str
    message: str
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "message": self.message, "source": self.source}


@dataclass(frozen=True, slots=True)
class PlacementAnalysis:
    wall: str
    collisions: tuple[PlacementCollision, ...]

    @property
    def valid(self) -> bool:
        return not self.collisions

    def to_dict(self) -> dict[str, Any]:
        return {
            "wall": self.wall,
            "valid": self.valid,
            "collisions": [row.to_dict() for row in self.collisions],
        }


@dataclass(frozen=True, slots=True)
class PlacementResult:
    intent: str
    wall: str
    changes: dict[str, float]
    guides: tuple[dict[str, Any], ...]
    collisions: tuple[PlacementCollision, ...] = ()

    @property
    def valid(self) -> bool:
        return not self.collisions

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "wall": self.wall,
            "changes": dict(self.changes),
            "guides": [dict(row) for row in self.guides],
            "valid": self.valid,
            "collisions": [row.to_dict() for row in self.collisions],
        }


class PlacementEngine:
    """Deterministic placement calculator for CaseLab surface elements."""

    DEFAULT_MARGIN = 1.2

    @staticmethod
    def normalize_wall(value: Any) -> str:
        wall = str(value or "front").strip().lower()
        return _WALL_ALIASES.get(wall, wall)

    @staticmethod
    def _number(project: Mapping[str, Any], key: str, default: float) -> float:
        try:
            return float(project.get(key, default))
        except (TypeError, ValueError):
            return float(default)

    def surface_frame(self, project: Mapping[str, Any], wall: str) -> SurfaceFrame:
        wall_raw = str(wall or "front").strip().lower()
        normalized = self.normalize_wall(wall_raw)
        case_w = max(0.0, self._number(project, "case_w", 0.0))
        case_l = max(0.0, self._number(project, "case_l", 0.0))
        case_h = max(0.0, self._number(project, "case_h", 0.0))
        corner = max(0.0, self._number(project, "corner_r", 0.0))

        # Panel coordinates have their own usable rectangle when enabled.  This
        # preserves current Web/Desktop semantics for panel_front/back holes.
        if wall_raw in {"panel_front", "panel_back"}:
            prefix = "front" if wall_raw == "panel_front" else "back"
            width = max(0.0, self._number(project, f"{prefix}_panel_w", case_w))
            height = max(0.0, self._number(project, f"{prefix}_panel_h", case_h))
            cx = self._number(project, f"{prefix}_panel_x", 0.0)
            cz = self._number(project, f"{prefix}_panel_z", case_h / 2.0)
            return SurfaceFrame(wall_raw, "x", "z", cx-width/2, cx+width/2, cz-height/2, cz+height/2,
                                max(0.0, self._number(project, "panel_corner_r", corner)))
        if normalized in {"front", "back"}:
            return SurfaceFrame(normalized, "x", "z", -case_w/2, case_w/2, 0.0, case_h, corner)
        if normalized in {"left", "right"}:
            return SurfaceFrame(normalized, "y", "z", -case_l/2, case_l/2, 0.0, case_h, corner)
        if normalized in {"lid", "bottom"}:
            return SurfaceFrame(normalized, "x", "y", -case_w/2, case_w/2, -case_l/2, case_l/2, corner)
        raise ValueError(f"Nieobsługiwana ściana pozycjonowania: {wall}")

    @staticmethod
    def _item_half_sizes(item: Mapping[str, Any]) -> tuple[float, float]:
        def n(key: str, default: float) -> float:
            try:
                return abs(float(item.get(key, default)))
            except (TypeError, ValueError):
                return abs(float(default))
        radius = n("radius", 0.0)
        width = n("w", radius * 2.0 if radius else 1.0)
        height = n("h", width)
        if str(item.get("type") or "").lower() in {"circle", "round"}:
            height = width
        return width / 2.0, height / 2.0

    @staticmethod
    def _coord(item: Mapping[str, Any], axis: str, default: float = 0.0) -> float:
        try:
            return float(item.get(axis, default))
        except (TypeError, ValueError):
            return float(default)

    @staticmethod
    def _clamp(value: float, lo: float, hi: float) -> float:
        if lo > hi:
            return (lo + hi) / 2.0
        return min(max(float(value), lo), hi)

    def resolve(
        self,
        project: Mapping[str, Any],
        item: Mapping[str, Any],
        intent: str,
        *,
        margin: float | None = None,
    ) -> PlacementResult:
        intent = str(intent or "center").strip().lower()
        if intent not in _INTENTS:
            raise ValueError(f"Nieznana intencja snapowania: {intent}")
        margin = max(0.0, float(self.DEFAULT_MARGIN if margin is None else margin))
        frame = self.surface_frame(project, str(item.get("wall") or "front"))
        half_u, half_v = self._item_half_sizes(item)
        safe_min_u = frame.min_u + half_u + margin
        safe_max_u = frame.max_u - half_u - margin
        safe_min_v = frame.min_v + half_v + margin
        safe_max_v = frame.max_v - half_v - margin
        if safe_min_u > safe_max_u or safe_min_v > safe_max_v:
            raise ValueError("Element jest zbyt duży dla wybranej powierzchni i marginesu.")

        u = self._clamp(self._coord(item, frame.axis_u, frame.center_u), safe_min_u, safe_max_u)
        v = self._clamp(self._coord(item, frame.axis_v, frame.center_v), safe_min_v, safe_max_v)
        guides: list[dict[str, Any]] = []

        if intent == "center":
            u, v = frame.center_u, frame.center_v
            guides.extend((
                {"axis": frame.axis_u, "value": u, "kind": "center"},
                {"axis": frame.axis_v, "value": v, "kind": "center"},
            ))
        elif intent == "edge_left":
            u = safe_min_u; guides.append({"axis": frame.axis_u, "value": u, "kind": "edge"})
        elif intent == "edge_right":
            u = safe_max_u; guides.append({"axis": frame.axis_u, "value": u, "kind": "edge"})
        elif intent == "edge_bottom":
            v = safe_min_v; guides.append({"axis": frame.axis_v, "value": v, "kind": "edge"})
        elif intent == "edge_top":
            v = safe_max_v; guides.append({"axis": frame.axis_v, "value": v, "kind": "edge"})
        else:
            # Rounded corners need a stronger inset than a straight edge.  This
            # conservative rule keeps the entire item away from the curved zone.
            corner_margin = max(margin, frame.corner_radius)
            left = frame.min_u + half_u + corner_margin
            right = frame.max_u - half_u - corner_margin
            bottom = frame.min_v + half_v + corner_margin
            top = frame.max_v - half_v - corner_margin
            u = left if "left" in intent else right
            v = bottom if "bottom" in intent else top
            guides.extend((
                {"axis": frame.axis_u, "value": u, "kind": "corner"},
                {"axis": frame.axis_v, "value": v, "kind": "corner"},
            ))

        candidate = dict(item)
        candidate[frame.axis_u] = float(u)
        candidate[frame.axis_v] = float(v)
        analysis = self.analyze(project, candidate, margin=margin)
        return PlacementResult(
            intent=intent,
            wall=str(item.get("wall") or frame.wall),
            changes={frame.axis_u: float(u), frame.axis_v: float(v)},
            guides=tuple(guides),
            collisions=analysis.collisions,
        )

    def symmetric_grid(
        self,
        project: Mapping[str, Any],
        wall: str,
        *,
        rows: int,
        columns: int,
        margin: float = 0.0,
    ) -> list[dict[str, float]]:
        rows, columns = int(rows), int(columns)
        if rows < 1 or columns < 1:
            raise ValueError("Siatka wymaga co najmniej 1 wiersza i 1 kolumny.")
        frame = self.surface_frame(project, wall)
        m = max(0.0, float(margin))
        min_u, max_u = frame.min_u + m, frame.max_u - m
        min_v, max_v = frame.min_v + m, frame.max_v - m
        if min_u > max_u or min_v > max_v:
            raise ValueError("Margines siatki przekracza rozmiar powierzchni.")

        def positions(lo: float, hi: float, count: int) -> list[float]:
            if count == 1:
                return [(lo + hi) / 2.0]
            step = (hi - lo) / float(count - 1)
            return [lo + step * idx for idx in range(count)]

        us, vs = positions(min_u, max_u, columns), positions(min_v, max_v, rows)
        return [{frame.axis_u: float(u), frame.axis_v: float(v)} for v in vs for u in us]

    def analyze(
        self,
        project: Mapping[str, Any],
        item: Mapping[str, Any],
        *,
        margin: float | None = None,
    ) -> PlacementAnalysis:
        margin = max(0.0, float(self.DEFAULT_MARGIN if margin is None else margin))
        frame = self.surface_frame(project, str(item.get("wall") or "front"))
        half_u, half_v = self._item_half_sizes(item)
        u = self._coord(item, frame.axis_u, frame.center_u)
        v = self._coord(item, frame.axis_v, frame.center_v)
        collisions: list[PlacementCollision] = []

        if (
            u - half_u < frame.min_u + margin or u + half_u > frame.max_u - margin or
            v - half_v < frame.min_v + margin or v + half_v > frame.max_v - margin
        ):
            collisions.append(PlacementCollision(
                "edge", "Element narusza bezpieczny margines powierzchni.", frame.wall
            ))

        # PCB posts are vertical cylinders.  Project them onto the edited wall
        # only when their real 3D envelope reaches that wall.  This avoids both
        # missed FRONT/SIDE collisions and false LID warnings for short posts.
        normalized_wall = self.normalize_wall(frame.wall)
        post_r = max(0.0, self._number(project, "body_post_d", self._number(project, "post_d", 7.0))) / 2.0
        post_h = max(0.0, self._number(project, "body_post_h", self._number(project, "post_h", 10.0)))
        clearance = max(0.4, margin)
        case_w = max(0.0, self._number(project, "case_w", 0.0))
        case_l = max(0.0, self._number(project, "case_l", 0.0))
        case_h = max(0.0, self._number(project, "case_h", 0.0))
        wall_front = max(0.0, self._number(project, "wall_front", self._number(project, "wall", 2.0)))
        wall_back = max(0.0, self._number(project, "wall_back", self._number(project, "wall", 2.0)))
        wall_left = max(0.0, self._number(project, "wall_left", self._number(project, "wall", 2.0)))
        wall_right = max(0.0, self._number(project, "wall_right", self._number(project, "wall", 2.0)))
        lid_th = max(0.0, self._number(project, "lid_th", self._number(project, "wall", 2.0)))

        def overlap(a0: float, a1: float, b0: float, b1: float) -> bool:
            return a0 < b1 and b0 < a1

        for suffix in ("fl", "fr", "bl", "br"):
            kx, ky = f"post_{suffix}_x", f"post_{suffix}_y"
            if kx not in project or ky not in project:
                continue
            enabled_key = f"post_enabled_{suffix}"
            if enabled_key in project and not bool(project.get(enabled_key)):
                continue
            px, py = self._number(project, kx, 0.0), self._number(project, ky, 0.0)
            hit = False
            if normalized_wall == "bottom":
                nearest_x = self._clamp(px, u-half_u, u+half_u)
                nearest_y = self._clamp(py, v-half_v, v+half_v)
                hit = hypot(px-nearest_x, py-nearest_y) < post_r + clearance
            elif normalized_wall == "lid":
                reaches_lid = post_h + clearance >= max(0.0, case_h - lid_th)
                if reaches_lid:
                    nearest_x = self._clamp(px, u-half_u, u+half_u)
                    nearest_y = self._clamp(py, v-half_v, v+half_v)
                    hit = hypot(px-nearest_x, py-nearest_y) < post_r + clearance
            elif normalized_wall in {"front", "back"}:
                plane_y = (-case_l/2.0 + wall_front) if normalized_wall == "front" else (case_l/2.0 - wall_back)
                reaches_wall = abs(py - plane_y) <= post_r + clearance
                hit = reaches_wall and overlap(u-half_u, u+half_u, px-post_r-clearance, px+post_r+clearance) and overlap(v-half_v, v+half_v, -clearance, post_h+clearance)
            elif normalized_wall in {"left", "right"}:
                plane_x = (-case_w/2.0 + wall_left) if normalized_wall == "left" else (case_w/2.0 - wall_right)
                reaches_wall = abs(px - plane_x) <= post_r + clearance
                hit = reaches_wall and overlap(u-half_u, u+half_u, py-post_r-clearance, py+post_r+clearance) and overlap(v-half_v, v+half_v, -clearance, post_h+clearance)
            if hit:
                collisions.append(PlacementCollision(
                    "pcb_standoff",
                    f"Kolizja ze słupkiem PCB {suffix.upper()}.",
                    f"post_{suffix}",
                ))

        return PlacementAnalysis(wall=str(item.get("wall") or frame.wall), collisions=tuple(collisions))

    def suggest(
        self,
        project: Mapping[str, Any],
        item: Mapping[str, Any],
        intents: Iterable[str] | None = None,
        *,
        margin: float | None = None,
    ) -> list[PlacementResult]:
        wanted = list(intents or ("center", "edge_left", "edge_right", "edge_top", "edge_bottom"))
        return [self.resolve(project, item, intent, margin=margin) for intent in wanted]
