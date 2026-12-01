from __future__ import annotations

"""R9.1B — read-only project bounds audit and deterministic repair planning.

The module is UI-free.  It works on detached project snapshots and never mutates
its input.  Desktop/Web adapters may present the returned issues and, only after
an explicit user choice, apply the repaired snapshot as one transaction.
"""

import copy
from math import isfinite
from typing import Any, Mapping

from .placement_engine import PlacementEngine


class ProjectBoundsAuditor:
    """Detect elements left outside the enclosure after W/L/H changes."""

    def __init__(self, placement: PlacementEngine | None = None) -> None:
        self.placement = placement or PlacementEngine()

    @staticmethod
    def _num(data: Mapping[str, Any], key: str, default: float = 0.0) -> float:
        try:
            value = float(data.get(key, default))
        except (TypeError, ValueError):
            return float(default)
        return value if isfinite(value) else float(default)

    @staticmethod
    def _enabled(item: Mapping[str, Any]) -> bool:
        return item.get("enabled", True) is not False

    @staticmethod
    def _half_sizes(item: Mapping[str, Any], collection: str) -> tuple[float, float]:
        def n(key: str, default: float) -> float:
            try:
                value = abs(float(item.get(key, default)))
            except (TypeError, ValueError):
                value = abs(float(default))
            return value if isfinite(value) else abs(float(default))

        radius = n("radius", 0.0)
        if collection == "texts":
            # Text geometry has font-dependent width.  For bounds safety use a
            # conservative deterministic estimate while keeping anchor semantics.
            size = max(n("size", 1.0), 0.1)
            text = str(item.get("text") or item.get("content") or "")
            width = max(size, size * max(len(text), 1) * 0.55)
            height = size
            return width / 2.0, height / 2.0
        width = n("w", radius * 2.0 if radius else 1.0)
        height = n("h", width)
        if str(item.get("type") or "").lower() in {"circle", "round"}:
            height = width
        return width / 2.0, height / 2.0

    @staticmethod
    def _coord(item: Mapping[str, Any], axis: str, default: float) -> float:
        try:
            value = float(item.get(axis, default))
        except (TypeError, ValueError):
            return float(default)
        return value if isfinite(value) else float(default)

    @staticmethod
    def _clamp(value: float, lo: float, hi: float) -> float:
        if lo > hi:
            return (lo + hi) / 2.0
        return min(max(float(value), lo), hi)

    def _surface_issue(self, project: Mapping[str, Any], collection: str, index: int, item: Mapping[str, Any]):
        wall = str(item.get("wall") or "front")
        try:
            frame = self.placement.surface_frame(project, wall)
        except Exception:
            return None
        half_u, half_v = self._half_sizes(item, collection)
        u = self._coord(item, frame.axis_u, frame.center_u)
        v = self._coord(item, frame.axis_v, frame.center_v)
        min_u, max_u = frame.min_u + half_u, frame.max_u - half_u
        min_v, max_v = frame.min_v + half_v, frame.max_v - half_v
        outside = u < min_u or u > max_u or v < min_v or v > max_v
        if not outside:
            return None
        element_id = str(item.get("_core_id") or item.get("id") or f"{collection}:{index}")
        label = str(item.get("name") or item.get("text") or item.get("label") or element_id)
        return {
            "code": "ELEMENT_OUT_OF_BOUNDS",
            "kind": "surface_element",
            "collection": collection,
            "index": index,
            "element_id": element_id,
            "label": label,
            "wall": wall,
            "message": f"{label} wychodzi poza obrys powierzchni {wall.upper()}.",
            "axes": [frame.axis_u, frame.axis_v],
            "current": {frame.axis_u: u, frame.axis_v: v},
            "limits": {
                frame.axis_u: [min_u, max_u],
                frame.axis_v: [min_v, max_v],
            },
            "actions": ["center", "clamp", "delete"],
        }

    def _post_limits(self, project: Mapping[str, Any], *, lid: bool = False):
        case_w = self._num(project, "case_w", 0.0)
        case_l = self._num(project, "case_l", 0.0)
        diameter = self._num(project, "lid_post_d" if lid else "body_post_d", self._num(project, "post_d", 7.0))
        radius = max(0.0, diameter / 2.0)
        if lid:
            # LID posts live inside the cover footprint.  Do not over-constrain
            # them by BODY wall thickness; keep the full cylinder inside outline.
            return (-case_w / 2.0 + radius, case_w / 2.0 - radius,
                    -case_l / 2.0 + radius, case_l / 2.0 - radius)
        wl = max(0.0, self._num(project, "wall_left", self._num(project, "wall", 2.4)))
        wr = max(0.0, self._num(project, "wall_right", self._num(project, "wall", 2.4)))
        wf = max(0.0, self._num(project, "wall_front", self._num(project, "wall", 2.4)))
        wb = max(0.0, self._num(project, "wall_back", self._num(project, "wall", 2.4)))
        return (-case_w / 2.0 + wl + radius, case_w / 2.0 - wr - radius,
                -case_l / 2.0 + wf + radius, case_l / 2.0 - wb - radius)

    def _post_issues(self, project: Mapping[str, Any], *, lid: bool = False) -> list[dict[str, Any]]:
        enabled_group = bool(project.get("lid_posts" if lid else "body_posts", False))
        if not enabled_group:
            return []
        prefix = "lid_post" if lid else "post"
        x0, x1, y0, y1 = self._post_limits(project, lid=lid)
        issues: list[dict[str, Any]] = []
        for suffix, label in (("fl", "FL"), ("fr", "FR"), ("bl", "BL"), ("br", "BR")):
            enabled_key = f"post_enabled_{suffix}"
            if not lid and project.get(enabled_key, True) is False:
                continue
            x_key, y_key = f"{prefix}_{suffix}_x", f"{prefix}_{suffix}_y"
            if x_key not in project or y_key not in project:
                continue
            x, y = self._num(project, x_key, 0.0), self._num(project, y_key, 0.0)
            if x0 <= x <= x1 and y0 <= y <= y1:
                continue
            kind = "lid_post" if lid else "body_post"
            name = f"{'LID' if lid else 'BODY'} {label}"
            issues.append({
                "code": "POST_OUT_OF_BOUNDS",
                "kind": kind,
                "collection": "",
                "index": -1,
                "element_id": f"{prefix}_{suffix}",
                "label": name,
                "wall": "lid" if lid else "bottom",
                "message": f"Słupek {name} wychodzi poza bezpieczny obrys obudowy.",
                "suffix": suffix,
                "keys": [x_key, y_key],
                "current": {"x": x, "y": y},
                "limits": {"x": [x0, x1], "y": [y0, y1]},
                "actions": ["center", "clamp", "delete"],
            })
        return issues

    def _lid_mount_hole_issues(self, project: Mapping[str, Any]) -> list[dict[str, Any]]:
        if not bool(project.get("lid_mount_holes", False)):
            return []
        # LID mounting holes must follow the same safe centre envelope as the
        # BODY posts they screw into.  Using only hole radius lets the hole
        # drift too close to the outer edge after a case resize and breaks
        # coaxiality with the repaired BODY post.  BODY post limits already
        # include per-side wall thickness plus post radius.
        x0, x1, y0, y1 = self._post_limits(project, lid=False)
        issues: list[dict[str, Any]] = []
        for suffix, label in (("fl", "FL"), ("fr", "FR"), ("bl", "BL"), ("br", "BR")):
            if project.get(f"post_enabled_{suffix}", True) is False:
                continue
            x_key, y_key = f"lid_hole_{suffix}_x", f"lid_hole_{suffix}_y"
            if x_key not in project or y_key not in project:
                continue
            x, y = self._num(project, x_key, 0.0), self._num(project, y_key, 0.0)
            if x0 <= x <= x1 and y0 <= y <= y1:
                continue
            issues.append({
                "code": "LID_MOUNT_HOLE_OUT_OF_BOUNDS",
                "kind": "lid_mount_hole",
                "collection": "",
                "index": -1,
                "element_id": f"lid_hole_{suffix}",
                "label": f"LID HOLE {label}",
                "wall": "lid",
                "message": f"Otwór montażowy LID {label} wychodzi poza obrys pokrywy.",
                "suffix": suffix,
                "keys": [x_key, y_key],
                "current": {"x": x, "y": y},
                "limits": {"x": [x0, x1], "y": [y0, y1]},
                "actions": ["center", "clamp", "delete"],
            })
        return issues

    def _pcb_issue(self, project: Mapping[str, Any]):
        if not bool(project.get("pcb_board_enabled", False)):
            return None
        w = max(0.0, self._num(project, "pcb_board_w", 0.0))
        l = max(0.0, self._num(project, "pcb_board_l", 0.0))
        if w <= 0.0 or l <= 0.0:
            return None
        case_w = self._num(project, "case_w", 0.0)
        case_l = self._num(project, "case_l", 0.0)
        wl = max(0.0, self._num(project, "wall_left", 0.0))
        wr = max(0.0, self._num(project, "wall_right", 0.0))
        wf = max(0.0, self._num(project, "wall_front", 0.0))
        wb = max(0.0, self._num(project, "wall_back", 0.0))
        x0, x1 = -case_w/2 + wl + w/2, case_w/2 - wr - w/2
        y0, y1 = -case_l/2 + wf + l/2, case_l/2 - wb - l/2
        x, y = self._num(project, "pcb_board_x", 0.0), self._num(project, "pcb_board_y", 0.0)
        if x0 <= x <= x1 and y0 <= y <= y1:
            return None
        return {
            "code": "PCB_OUT_OF_BOUNDS",
            "kind": "pcb",
            "collection": "",
            "index": -1,
            "element_id": "pcb_board",
            "label": "PCB",
            "wall": "bottom",
            "message": "PCB wychodzi poza wewnętrzny obrys BODY po zmianie gabarytów.",
            "current": {"x": x, "y": y},
            "limits": {"x": [x0, x1], "y": [y0, y1]},
            "actions": ["center", "clamp", "delete"],
        }

    def audit(self, project: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(project, Mapping):
            raise TypeError("Projekt audytu obrysu musi być mapowaniem.")
        issues: list[dict[str, Any]] = []
        for collection in ("holes", "texts", "displays"):
            items = project.get(collection, [])
            if not isinstance(items, list):
                continue
            for index, item in enumerate(items):
                if not isinstance(item, Mapping) or not self._enabled(item):
                    continue
                issue = self._surface_issue(project, collection, index, item)
                if issue:
                    issues.append(issue)
        issues.extend(self._post_issues(project, lid=False))
        issues.extend(self._post_issues(project, lid=True))
        issues.extend(self._lid_mount_hole_issues(project))
        pcb = self._pcb_issue(project)
        if pcb:
            issues.append(pcb)
        return {
            "ok": not issues,
            "issue_count": len(issues),
            "issues": issues,
            "dimensions": {
                "case_w": self._num(project, "case_w", 0.0),
                "case_l": self._num(project, "case_l", 0.0),
                "case_h": self._num(project, "case_h", 0.0),
            },
        }

    def _repair_surface_item(self, project: dict[str, Any], issue: Mapping[str, Any], action: str) -> None:
        collection = str(issue["collection"])
        index = int(issue["index"])
        items = project.get(collection, [])
        if not isinstance(items, list) or not 0 <= index < len(items):
            return
        item = items[index]
        if not isinstance(item, dict):
            return
        frame = self.placement.surface_frame(project, str(item.get("wall") or issue.get("wall") or "front"))
        half_u, half_v = self._half_sizes(item, collection)
        min_u, max_u = frame.min_u + half_u, frame.max_u - half_u
        min_v, max_v = frame.min_v + half_v, frame.max_v - half_v
        if action == "center":
            item[frame.axis_u] = float(frame.center_u)
            item[frame.axis_v] = float(frame.center_v)
        elif action == "clamp":
            item[frame.axis_u] = float(self._clamp(self._coord(item, frame.axis_u, frame.center_u), min_u, max_u))
            item[frame.axis_v] = float(self._clamp(self._coord(item, frame.axis_v, frame.center_v), min_v, max_v))

    def _auto_post_xy(self, project: Mapping[str, Any], suffix: str, *, lid: bool) -> tuple[float, float]:
        x0, x1, y0, y1 = self._post_limits(project, lid=lid)
        offset = max(0.0, self._num(project, "post_offset", 9.0))
        # Preserve familiar symmetric corner layout while respecting the newly
        # reduced enclosure.  Offset is measured from the outer footprint.
        case_w = self._num(project, "case_w", 0.0)
        case_l = self._num(project, "case_l", 0.0)
        sx = -1.0 if suffix in {"fl", "bl"} else 1.0
        sy = -1.0 if suffix in {"fl", "fr"} else 1.0
        target_x = sx * max(0.0, case_w / 2.0 - offset)
        target_y = sy * max(0.0, case_l / 2.0 - offset)
        return self._clamp(target_x, x0, x1), self._clamp(target_y, y0, y1)

    def repair(self, project: Mapping[str, Any], action: str) -> dict[str, Any]:
        action = str(action or "").strip().lower()
        if action not in {"center", "clamp", "delete"}:
            raise ValueError("Naprawa obrysu wymaga akcji: center, clamp albo delete.")
        candidate = copy.deepcopy(dict(project))
        before = self.audit(project)
        issues = list(before["issues"])
        delete_indices: dict[str, set[int]] = {"holes": set(), "texts": set(), "displays": set()}

        for issue in issues:
            kind = str(issue.get("kind") or "")
            if kind == "surface_element":
                collection = str(issue.get("collection") or "")
                index = int(issue.get("index", -1))
                if action == "delete":
                    if collection in delete_indices and index >= 0:
                        delete_indices[collection].add(index)
                else:
                    self._repair_surface_item(candidate, issue, action)
            elif kind in {"body_post", "lid_post"}:
                suffix = str(issue.get("suffix") or "")
                lid = kind == "lid_post"
                prefix = "lid_post" if lid else "post"
                if action == "delete":
                    if lid:
                        # LID posts have no per-corner enable flags in legacy
                        # projects; disable the group only if any are invalid.
                        candidate["lid_posts"] = False
                    else:
                        candidate[f"post_enabled_{suffix}"] = False
                else:
                    if action == "center":
                        x, y = self._auto_post_xy(candidate, suffix, lid=lid)
                    else:
                        x0, x1, y0, y1 = self._post_limits(candidate, lid=lid)
                        x = self._clamp(self._num(candidate, f"{prefix}_{suffix}_x", 0.0), x0, x1)
                        y = self._clamp(self._num(candidate, f"{prefix}_{suffix}_y", 0.0), y0, y1)
                    candidate[f"{prefix}_{suffix}_x"] = float(x)
                    candidate[f"{prefix}_{suffix}_y"] = float(y)
            elif kind == "lid_mount_hole":
                suffix = str(issue.get("suffix") or "")
                if action == "delete":
                    candidate["lid_mount_holes"] = False
                else:
                    x0, x1 = (issue.get("limits") or {}).get("x", [0.0, 0.0])
                    y0, y1 = (issue.get("limits") or {}).get("y", [0.0, 0.0])

                    # If the matching BODY post exists, the mounting hole must
                    # stay coaxial with it.  BODY post issues are repaired earlier
                    # in this loop, so these coordinates already contain the safe
                    # wall-aware position for the resized enclosure.
                    post_x_key = f"post_{suffix}_x"
                    post_y_key = f"post_{suffix}_y"
                    if bool(candidate.get("body_posts", False)) and post_x_key in candidate and post_y_key in candidate:
                        x = self._clamp(self._num(candidate, post_x_key, 0.0), x0, x1)
                        y = self._clamp(self._num(candidate, post_y_key, 0.0), y0, y1)
                    elif action == "center":
                        # Fallback for legacy projects without BODY posts.
                        offset = max(0.0, self._num(candidate, "post_offset", 9.0))
                        sx = -1.0 if suffix in {"fl", "bl"} else 1.0
                        sy = -1.0 if suffix in {"fl", "fr"} else 1.0
                        tx = sx * max(0.0, self._num(candidate, "case_w", 0.0)/2.0 - offset)
                        ty = sy * max(0.0, self._num(candidate, "case_l", 0.0)/2.0 - offset)
                        x = self._clamp(tx, x0, x1)
                        y = self._clamp(ty, y0, y1)
                    else:
                        x = self._clamp(self._num(candidate, f"lid_hole_{suffix}_x", 0.0), x0, x1)
                        y = self._clamp(self._num(candidate, f"lid_hole_{suffix}_y", 0.0), y0, y1)
                    candidate[f"lid_hole_{suffix}_x"] = float(x)
                    candidate[f"lid_hole_{suffix}_y"] = float(y)
            elif kind == "pcb":
                if action == "delete":
                    candidate["pcb_board_enabled"] = False
                elif action == "center":
                    candidate["pcb_board_x"] = 0.0
                    candidate["pcb_board_y"] = 0.0
                else:
                    limits = issue.get("limits") or {}
                    candidate["pcb_board_x"] = float(self._clamp(
                        self._num(candidate, "pcb_board_x", 0.0), *limits.get("x", [0.0, 0.0])
                    ))
                    candidate["pcb_board_y"] = float(self._clamp(
                        self._num(candidate, "pcb_board_y", 0.0), *limits.get("y", [0.0, 0.0])
                    ))

        for collection, indices in delete_indices.items():
            if not indices:
                continue
            items = candidate.get(collection, [])
            if isinstance(items, list):
                candidate[collection] = [row for idx, row in enumerate(items) if idx not in indices]
        if "texts" in candidate:
            candidate["text_items"] = copy.deepcopy(candidate.get("texts") or [])

        after = self.audit(candidate)
        return {
            "action": action,
            "changed": candidate != dict(project),
            "fixed_count": max(0, before["issue_count"] - after["issue_count"]),
            "before": before,
            "after": after,
            "project": candidate,
        }
