from __future__ import annotations

import argparse
import struct
from collections import Counter
from pathlib import Path

import numpy as np


def read_stl(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    if len(raw) >= 84:
        count = struct.unpack_from("<I", raw, 80)[0]
        if 84 + count * 50 == len(raw):
            dtype = np.dtype(
                [
                    ("normal", "<f4", (3,)),
                    ("vertices", "<f4", (3, 3)),
                    ("attribute", "<u2"),
                ]
            )
            return np.frombuffer(raw, dtype=dtype, offset=84, count=count)["vertices"].astype(float)

    vertices: list[list[float]] = []
    for line in raw.decode("ascii", errors="ignore").splitlines():
        words = line.strip().split()
        if len(words) == 4 and words[0].lower() == "vertex":
            vertices.append([float(words[1]), float(words[2]), float(words[3])])
    if not vertices or len(vertices) % 3:
        raise ValueError(f"Niepoprawny STL: {path}")
    return np.asarray(vertices, dtype=float).reshape((-1, 3, 3))


def mesh_stats(path: Path) -> dict[str, object]:
    triangles = read_stl(path)
    points = triangles.reshape((-1, 3))
    rounded = np.round(points, 5)
    unique, inverse = np.unique(rounded, axis=0, return_inverse=True)
    faces = inverse.reshape((-1, 3))

    edges: Counter[tuple[int, int]] = Counter()
    for a, b, c in faces:
        edges[tuple(sorted((int(a), int(b))))] += 1
        edges[tuple(sorted((int(b), int(c))))] += 1
        edges[tuple(sorted((int(c), int(a))))] += 1

    parent = list(range(len(unique)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a, b, c in faces:
        union(int(a), int(b))
        union(int(b), int(c))

    lo = points.min(axis=0)
    hi = points.max(axis=0)
    signed_volume = float(
        np.einsum(
            "ij,ij->i",
            triangles[:, 0],
            np.cross(triangles[:, 1], triangles[:, 2]),
        ).sum()
        / 6.0
    )
    edge_hist = Counter(edges.values())
    return {
        "path": str(path),
        "size": path.stat().st_size,
        "triangles": len(triangles),
        "vertices": len(unique),
        "components": len({find(i) for i in range(len(unique))}),
        "bbox_min": lo,
        "bbox_max": hi,
        "bbox_size": hi - lo,
        "bbox_center": (lo + hi) / 2.0,
        "signed_volume": signed_volume,
        "edge_hist": edge_hist,
        "boundary_edges": sum(v for k, v in edge_hist.items() if k == 1),
        "nonmanifold_edges": sum(v for k, v in edge_hist.items() if k > 2),
    }


def fmt_xyz(value: np.ndarray) -> str:
    return "[" + ", ".join(f"{x:.6f}" for x in value) + "]"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    for path in args.paths:
        stats = mesh_stats(path)
        print(f"=== {stats['path']}")
        print(f"bytes={stats['size']} triangles={stats['triangles']} unique_vertices={stats['vertices']}")
        print(f"bbox_min={fmt_xyz(stats['bbox_min'])}")
        print(f"bbox_max={fmt_xyz(stats['bbox_max'])}")
        print(f"bbox_size={fmt_xyz(stats['bbox_size'])}")
        print(f"bbox_center={fmt_xyz(stats['bbox_center'])}")
        print(
            f"components={stats['components']} signed_volume={stats['signed_volume']:.6f} "
            f"boundary_edges={stats['boundary_edges']} nonmanifold_edges={stats['nonmanifold_edges']} "
            f"edge_hist={dict(sorted(stats['edge_hist'].items()))}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
