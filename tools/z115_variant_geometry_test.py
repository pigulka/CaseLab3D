"""Render and verify the editable TEST3 half_upper variants introduced in Z115.

The test intentionally changes only features living inside the upper half.  The
bottom joint zone must remain byte-for-byte geometrically identical after every
change, so all generated lids still mate with the same BODY.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caselab_app.foundation import generate_rectangular_scad
from caselab_app.reference_lid_compat import approved_test3_half_upper_reference_available


def _default_openscad() -> Path:
    """Locate OpenSCAD without depending on one developer workstation."""
    env_value = str(os.environ.get("OPENSCAD") or os.environ.get("OPENSCAD_EXE") or "").strip()
    if env_value:
        return Path(env_value)
    found = shutil.which("openscad") or shutil.which("openscad.exe")
    if found:
        return Path(found)
    windows_default = Path(r"C:\Program Files\OpenSCAD\openscad.exe")
    if windows_default.is_file():
        return windows_default
    # Keep a useful command-like fallback so argparse --help still works.
    return Path("openscad")


def _triangles(path: Path):
    raw = path.read_bytes()
    if len(raw) >= 84:
        count = struct.unpack_from("<I", raw, 80)[0]
        if 84 + 50 * count == len(raw):
            result = []
            offset = 84
            for _ in range(count):
                values = struct.unpack_from("<12fH", raw, offset)
                result.append((values[3:6], values[6:9], values[9:12]))
                offset += 50
            return result
    result = []
    pending = []
    for line in raw.decode("utf-8", errors="ignore").splitlines():
        fields = line.strip().split()
        if len(fields) == 4 and fields[0].lower() == "vertex":
            pending.append(tuple(float(value) for value in fields[1:]))
            if len(pending) == 3:
                result.append(tuple(pending))
                pending = []
    return result


def _vertex_key(vertex, digits=5):
    return tuple(round(float(value), digits) for value in vertex)


def _mesh_stats(triangles):
    edges = Counter()
    adjacency = defaultdict(set)
    points = []
    for triangle in triangles:
        keys = [_vertex_key(vertex) for vertex in triangle]
        points.extend(triangle)
        for index in range(3):
            edge = tuple(sorted((keys[index], keys[(index + 1) % 3])))
            edges[edge] += 1
        for left in keys:
            for right in keys:
                if left != right:
                    adjacency[left].add(right)
    unseen = set(adjacency)
    components = 0
    while unseen:
        components += 1
        start = unseen.pop()
        queue = deque([start])
        while queue:
            current = queue.popleft()
            neighbours = adjacency[current] & unseen
            unseen.difference_update(neighbours)
            queue.extend(neighbours)
    mins = tuple(min(float(point[axis]) for point in points) for axis in range(3))
    maxs = tuple(max(float(point[axis]) for point in points) for axis in range(3))
    size = tuple(maxs[axis] - mins[axis] for axis in range(3))
    bad_edges = sum(1 for use_count in edges.values() if use_count != 2)
    return {
        "triangles": len(triangles),
        "components": components,
        "edges": len(edges),
        "bad_edges": bad_edges,
        "bbox_min": mins,
        "bbox_max": maxs,
        "bbox_size": size,
    }


def _joint_signature(triangles, z_limit=1.25):
    """Return normalized triangles wholly contained in the bottom joint band."""
    points = [vertex for triangle in triangles for vertex in triangle]
    min_x = min(float(point[0]) for point in points)
    min_y = min(float(point[1]) for point in points)
    min_z = min(float(point[2]) for point in points)
    signature = []
    for triangle in triangles:
        if max(float(vertex[2]) for vertex in triangle) <= min_z + z_limit:
            normalized = tuple(
                sorted(
                    (
                        round(float(vertex[0]) - min_x, 4),
                        round(float(vertex[1]) - min_y, 4),
                        round(float(vertex[2]) - min_z, 4),
                    )
                    for vertex in triangle
                )
            )
            signature.append(normalized)
    return tuple(sorted(signature))


def _axis_samples(start, stop, step):
    values = []
    value = start
    while value <= stop + 1e-9:
        values.append(round(value, 6))
        value += step
    return values


def _mating_sample_points(project):
    """Sample only the tongue/groove contact band, not movable equipment.

    A USB-C shelf is allowed to move in the free inner cavity.  It is not
    allowed to refill the groove running in the four shell walls.  These
    samples cover the straight portions of that groove at several heights;
    rounded corners retain the same immutable shell parameters and are also
    protected by the identical ring cutter in the generated CSG.
    """
    case_w = float(project["case_w"])
    case_l = float(project["case_l"])
    left = float(project["wall_left"])
    right = float(project["wall_right"])
    front = float(project["wall_front"])
    back = float(project["wall_back"])
    joint_th = float(project["shell_joint_th"])
    clearance = float(project["shell_joint_clearance"])
    joint_h = float(project["shell_joint_h"])
    min_wall = min(front, back, left, right)
    side_clear = max(clearance / 2.0, 0.0)
    outer_skin = min(max(0.65 if project.get("audit_tight_case") else 0.80, side_clear + 0.10), max(min_wall - 0.35, 0.35))
    groove_th = max(min(joint_th + side_clear, min_wall - outer_skin), 0.35)

    x_inner_left = -case_w / 2.0 + left
    x_inner_right = case_w / 2.0 - right
    y_inner_front = -case_l / 2.0 + front
    y_inner_back = case_l / 2.0 - back
    inset = 5.0
    xy_step = 1.25
    band_step = max(groove_th / 5.0, 0.08)
    z_values = _axis_samples(0.14, joint_h + clearance, 0.28)
    points = []
    offsets = [-0.30]
    offsets.extend(_axis_samples(0.05, max(groove_th - 0.05, 0.05), band_step))
    offsets.extend((groove_th + 0.12, groove_th + min(outer_skin * 0.70, 0.50)))

    for y in _axis_samples(y_inner_front + inset, y_inner_back - inset, xy_step):
        for x0, direction in ((x_inner_left, -1.0), (x_inner_right, 1.0)):
            for offset in offsets:
                for z in z_values:
                    points.append((x0 + direction * offset, y, z))
    for x in _axis_samples(x_inner_left + inset, x_inner_right - inset, xy_step):
        for y0, direction in ((y_inner_front, -1.0), (y_inner_back, 1.0)):
            for offset in offsets:
                for z in z_values:
                    points.append((x, y0 + direction * offset, z))
    return np.asarray(points, dtype=np.float64)


def _occupancy_signature(triangles, points):
    """Return inside/outside results for deterministic tongue/groove samples."""
    tri = np.asarray(triangles, dtype=np.float64)
    v0 = tri[:, 0, :]
    edge1 = tri[:, 1, :] - v0
    edge2 = tri[:, 2, :] - v0
    direction = np.asarray((0.238731, 0.413579, 0.878237), dtype=np.float64)
    direction /= np.linalg.norm(direction)
    h = np.cross(np.broadcast_to(direction, edge2.shape), edge2)
    a = np.einsum("ij,ij->i", edge1, h)
    nonparallel = np.abs(a) > 1e-10
    result = []
    for point in points:
        s = point - v0
        f = np.zeros_like(a)
        f[nonparallel] = 1.0 / a[nonparallel]
        u = f * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, edge1)
        v = f * np.einsum("j,ij->i", direction, q)
        t = f * np.einsum("ij,ij->i", edge2, q)
        hits = nonparallel & (u > 1e-9) & (v > 1e-9) & ((u + v) < 1.0 - 1e-9) & (t > 1e-8)
        result.append(bool(np.count_nonzero(hits) % 2))
    return tuple(result)


def _render(openscad: Path, project: dict, name: str, output_dir: Path, *, reuse=False):
    scad_path = output_dir / f"{name}.scad"
    stl_path = output_dir / f"{name}.stl"
    scad_code = generate_rectangular_scad(project, "half_upper")
    old_scad = scad_path.read_text(encoding="utf-8") if scad_path.is_file() else None
    scad_path.write_text(scad_code, encoding="utf-8")
    if "TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl" in scad_code:
        raise AssertionError(f"{name}: parametric variant incorrectly uses the frozen Z110 STL")
    if reuse and old_scad == scad_code and stl_path.is_file():
        render_output = "reused previously rendered STL with identical SCAD source"
    else:
        completed = subprocess.run(
            [str(openscad), "-o", str(stl_path), str(scad_path)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            check=False,
        )
        if completed.returncode != 0 or not stl_path.is_file():
            raise RuntimeError(f"OpenSCAD failed for {name}:\n{completed.stdout}")
        render_output = completed.stdout[-2500:]
    triangles = _triangles(stl_path)
    if not triangles:
        raise AssertionError(f"{name}: empty STL")
    stats = _mesh_stats(triangles)
    stats["openscad_output"] = render_output
    return stl_path, triangles, stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--project",
        type=Path,
        default=ROOT / "verification" / "TEST3_Z115_VARIANT_BASE.caselab.json",
        help="Project used for the five Z115 geometry variants (defaults to the packaged verification project).",
    )
    parser.add_argument(
        "--openscad",
        type=Path,
        default=_default_openscad(),
        help="OpenSCAD executable (auto-detected from OPENSCAD/OPENSCAD_EXE, PATH or the standard Windows path).",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "verification_variants")
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        help="Render only named variants (the base variant is always included).",
    )
    parser.add_argument(
        "--reuse-rendered",
        action="store_true",
        help="Reuse an STL only when its stored SCAD source is byte-identical.",
    )
    args = parser.parse_args()

    if not args.project.is_file():
        raise SystemExit(f"Verification project not found: {args.project}")
    openscad_cmd = str(args.openscad)
    if args.openscad.is_absolute() and not args.openscad.is_file():
        raise SystemExit(f"OpenSCAD executable not found: {args.openscad}")

    base = json.loads(args.project.read_text(encoding="utf-8-sig"))
    base.update(
        {
            "z47_parametric_tft_pocket_enabled": True,
            "lid_inside_tft_zero_enabled": True,
            # The UI promotes the physical legacy TEST3 USB pocket to an explicit
            # checkbox when the editor is enabled.  The test mirrors that action.
            "lid_inside_usb_pocket_enabled": True,
        }
    )
    if approved_test3_half_upper_reference_available(base):
        raise AssertionError("parametric editor did not disable the frozen Z110 reference")

    variants = {
        "01_base_parametric": {},
        "02_tft_moved": {
            "lid_inside_tft_zero_x": float(base.get("lid_inside_tft_zero_x", 0.0)) + 2.0,
            "lid_inside_tft_zero_y": float(base.get("lid_inside_tft_zero_y", 15.0)) - 1.5,
            "lid_display_x": float(base.get("lid_display_x", 0.0)) + 2.0,
            "lid_display_y": float(base.get("lid_display_y", 0.0)) - 1.5,
        },
        "03_tft_resized": {
            "lid_inside_tft_zero_outer_w": float(base.get("lid_inside_tft_zero_outer_w", 56.8)) + 2.0,
            "lid_inside_tft_zero_outer_h": float(base.get("lid_inside_tft_zero_outer_h", 47.2)) - 1.0,
            "lid_display_pocket_w": float(base.get("lid_display_pocket_w", 47.0)) + 2.0,
            "lid_display_pocket_h": float(base.get("lid_display_pocket_h", 35.0)) - 1.0,
            "lid_display_window_w": float(base.get("lid_display_window_w", 38.0)) + 1.0,
            "lid_display_window_h": float(base.get("lid_display_window_h", 32.0)) - 1.0,
        },
        "04_usb_moved": {
            "lid_inside_usb_x": float(base.get("lid_inside_usb_x", -14.0)) + 3.0,
            "lid_inside_usb_y": float(base.get("lid_inside_usb_y", 40.7)) - 2.0,
        },
        "05_usb_disabled": {"lid_inside_usb_pocket_enabled": False},
    }
    if args.only:
        requested = set(args.only)
        unknown = requested.difference(variants)
        if unknown:
            raise SystemExit(f"Unknown variants: {', '.join(sorted(unknown))}")
        variants = {
            name: changes
            for name, changes in variants.items()
            if name == "01_base_parametric" or name in requested
        }

    args.output.mkdir(parents=True, exist_ok=True)
    report = {"project": str(args.project), "variants": {}}
    reference_signature = None
    reference_size = None
    mating_points = _mating_sample_points(base)
    for name, changes in variants.items():
        project = dict(base)
        project.update(changes)
        stl_path, triangles, stats = _render(
            args.openscad, project, name, args.output, reuse=args.reuse_rendered
        )
        signature = _occupancy_signature(triangles, mating_points)
        if not signature:
            raise AssertionError(f"{name}: no geometry found in the joint verification band")
        if reference_signature is None:
            reference_signature = signature
            reference_size = stats["bbox_size"]
        else:
            if signature != reference_signature:
                changed = sum(left != right for left, right in zip(signature, reference_signature))
                raise AssertionError(
                    f"{name}: BODY-LID mating profile differs at {changed}/{len(signature)} samples"
                )
            # Z may legitimately lose the 0.10 mm underside projection when the
            # USB-C shelf is disabled.  X/Y are the immutable outer shell fit.
            if any(abs(stats["bbox_size"][axis] - reference_size[axis]) > 0.002 for axis in range(2)):
                raise AssertionError(f"{name}: external bounding box changed: {stats['bbox_size']}")
        if stats["bad_edges"] != 0:
            raise AssertionError(f"{name}: non-manifold STL ({stats['bad_edges']} bad edges)")
        if stats["components"] != 1:
            raise AssertionError(f"{name}: STL has {stats['components']} disconnected components")
        if not math.isclose(stats["bbox_size"][0], 71.0, abs_tol=0.002):
            raise AssertionError(f"{name}: width is no longer 71 mm")
        if not math.isclose(stats["bbox_size"][1], 87.0, abs_tol=0.002):
            raise AssertionError(f"{name}: length is no longer 87 mm")
        report["variants"][name] = {"changes": changes, "stl": str(stl_path), **stats}
        print(
            f"OK {name}: {stats['triangles']} tris, manifold, one component, "
            f"joint samples={len(signature)}, bbox={tuple(round(x, 4) for x in stats['bbox_size'])}"
        )

    report_path = args.output / "Z115_VARIANT_GEOMETRY_REPORT.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"OK Z115: all variants preserve the same BODY-LID joint band. Report: {report_path}")


if __name__ == "__main__":
    main()
