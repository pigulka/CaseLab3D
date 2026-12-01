from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math
import re
import struct
from pathlib import Path
from typing import Any, Iterable

Point3 = tuple[float, float, float]
Bounds6 = tuple[float, float, float, float, float, float]


def problem_region(point: Iterable[float], bounds: Iterable[float], mode: str = "") -> str:
    """Zwraca czytelną nazwę obszaru części dla punktu STL."""
    try:
        x, y, z = [float(v) for v in point]
        xmin, xmax, ymin, ymax, zmin, zmax = [float(v) for v in bounds]
        dx = max(xmax - xmin, 1e-9)
        dy = max(ymax - ymin, 1e-9)
        dz = max(zmax - zmin, 1e-9)
        nx, ny, nz = (x - xmin) / dx, (y - ymin) / dy, (z - zmin) / dz
        sides: list[str] = []
        if nx < 0.14:
            sides.append("LEFT")
        elif nx > 0.86:
            sides.append("RIGHT")
        if ny < 0.14:
            sides.append("FRONT")
        elif ny > 0.86:
            sides.append("BACK")
        if nz < 0.12:
            sides.append("spód")
        elif nz > 0.88:
            sides.append("linia podziału / góra" if str(mode).startswith("half_") else "góra")
        if not sides:
            sides.append("środek części" if 0.35 <= nx <= 0.65 and 0.35 <= ny <= 0.65 else "obszar wewnętrzny")
        return " + ".join(sides)
    except Exception:
        return "nieokreślony obszar"


def cluster_problem_points(entries: Iterable[Any], bounds: Bounds6, mode: str, kind: str, severity: str, *, limit: int = 20) -> tuple[list[dict], int]:
    """Grupuje punkty problemów w klastry i zwraca (widoczne, wszystkie)."""
    entries = list(entries or [])
    if not entries:
        return [], 0
    xmin, xmax, ymin, ymax, zmin, zmax = bounds
    diag = math.sqrt((xmax-xmin)**2 + (ymax-ymin)**2 + (zmax-zmin)**2)
    radius = max(0.8, min(4.0, diag * 0.018))
    pts: list[tuple[float, float, float, Any]] = []
    for entry in entries:
        center = entry.get("center") or entry.get("point") if isinstance(entry, dict) else entry
        if center and len(center) >= 3:
            pts.append((float(center[0]), float(center[1]), float(center[2]), entry))
    remaining = set(range(len(pts)))
    clusters: list[dict] = []
    while remaining:
        seed = remaining.pop()
        group = {seed}
        queue = [seed]
        while queue:
            idx = queue.pop()
            xi, yi, zi, _ = pts[idx]
            nearby = [j for j in remaining if (xi-pts[j][0])**2 + (yi-pts[j][1])**2 + (zi-pts[j][2])**2 <= radius**2]
            for j in nearby:
                remaining.remove(j)
                group.add(j)
                queue.append(j)
        coords = [pts[i][:3] for i in group]
        cx = sum(v[0] for v in coords) / len(coords)
        cy = sum(v[1] for v in coords) / len(coords)
        cz = sum(v[2] for v in coords) / len(coords)
        bbox = (min(v[0] for v in coords), max(v[0] for v in coords), min(v[1] for v in coords), max(v[1] for v in coords), min(v[2] for v in coords), max(v[2] for v in coords))
        group_entries = [pts[i][3] for i in group]
        overlap_areas = [float(e.get("overlap_area_mm2", 0.0) or 0.0) for e in group_entries if isinstance(e, dict)]
        triangle_ids = set()
        shell_pairs = set()
        shell_pair_counts: dict[tuple[int, int], int] = {}
        same_shell_pairs = 0
        cross_shell_pairs = 0
        for e in group_entries:
            if isinstance(e, dict):
                pair = e.get("triangles")
                if pair and len(pair) == 2:
                    triangle_ids.update((int(pair[0]), int(pair[1])))
                shells = e.get("shells")
                if shells and len(shells) == 2:
                    shell_pair = tuple(sorted((int(shells[0]), int(shells[1]))))
                    shell_pairs.add(shell_pair)
                    shell_pair_counts[shell_pair] = shell_pair_counts.get(shell_pair, 0) + 1
                if e.get("same_shell") is True:
                    same_shell_pairs += 1
                elif e.get("same_shell") is False:
                    cross_shell_pairs += 1
        cluster = {
            "type": kind,
            "severity": severity,
            "count": len(group),
            "center": (cx, cy, cz),
            "bbox": bbox,
            "region": problem_region((cx, cy, cz), bounds, mode),
            "cluster_radius": radius,
        }
        if overlap_areas:
            cluster.update({
                "overlap_pair_area_sum_mm2": sum(overlap_areas),
                "overlap_pair_area_max_mm2": max(overlap_areas),
                "overlap_unique_triangles": len(triangle_ids),
                "overlap_same_shell_pairs": same_shell_pairs,
                "overlap_cross_shell_pairs": cross_shell_pairs,
                "overlap_shell_pair_count": len(shell_pairs),
                "overlap_shell_pairs": [
                    {"shell_a": pair[0], "shell_b": pair[1], "pair_count": shell_pair_counts.get(pair, 0)}
                    for pair in sorted(shell_pairs, key=lambda pair: shell_pair_counts.get(pair, 0), reverse=True)
                ],
                "overlap_dominant_shell_pair": (
                    max(shell_pair_counts, key=shell_pair_counts.get) if shell_pair_counts else None
                ),
                "overlap_plane_z_mm": cz if (zmax-zmin) > 0 else None,
            })
        clusters.append(cluster)
    clusters.sort(key=lambda c: c.get("count", 0), reverse=True)
    return clusters[:max(0, int(limit))], len(clusters)


def _vsub(a: Point3, b: Point3) -> Point3:
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])

def _vadd(a: Point3, b: Point3) -> Point3:
    return (a[0]+b[0], a[1]+b[1], a[2]+b[2])

def _vscale(a: Point3, k: float) -> Point3:
    return (a[0]*k, a[1]*k, a[2]*k)

def _vcross(a: Point3, b: Point3) -> Point3:
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

def _vdot(a: Point3, b: Point3) -> float:
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]

def _vlen2(a: Point3) -> float:
    return _vdot(a, a)

def _triangle_bbox(face: tuple[Point3, Point3, Point3]) -> Bounds6:
    xs=[v[0] for v in face]; ys=[v[1] for v in face]; zs=[v[2] for v in face]
    return (min(xs),max(xs),min(ys),max(ys),min(zs),max(zs))

def _bbox_overlap(a: Bounds6, b: Bounds6, eps: float) -> bool:
    return not (a[1] < b[0]-eps or b[1] < a[0]-eps or a[3] < b[2]-eps or b[3] < a[2]-eps or a[5] < b[4]-eps or b[5] < a[4]-eps)

def _same_point(a: Point3, b: Point3, eps: float) -> bool:
    return _vlen2(_vsub(a,b)) <= eps*eps

def _shared_vertex_count(a: tuple[Point3,Point3,Point3], b: tuple[Point3,Point3,Point3], eps: float) -> int:
    return sum(1 for va in a if any(_same_point(va,vb,eps) for vb in b))

def _segment_triangle_intersection(p0: Point3, p1: Point3, tri: tuple[Point3,Point3,Point3], eps: float) -> Point3 | None:
    """Zwraca wyłącznie właściwe przejście odcinka przez wnętrze trójkąta.

    W625: punkt leżący na końcu odcinka, stykanie się z płaszczyzną albo
    trafienie wyłącznie w krawędź/wierzchołek nie jest samoprzecięciem 3D.
    Odcinek musi mieć końce po przeciwnych stronach płaszczyzny trójkąta.
    """
    a, b, c = tri
    e1 = _vsub(b, a)
    e2 = _vsub(c, a)
    normal = _vcross(e1, e2)
    normal_len = math.sqrt(max(_vlen2(normal), 0.0))
    if normal_len <= eps:
        return None

    # Odległości ze znakiem w milimetrach. Wymagamy ścisłego przejścia
    # przez płaszczyznę, a nie jedynie dotknięcia jej końcem odcinka.
    d0 = _vdot(normal, _vsub(p0, a)) / normal_len
    d1 = _vdot(normal, _vsub(p1, a)) / normal_len
    plane_tol = max(eps * 20.0, 1e-8)
    if not ((d0 > plane_tol and d1 < -plane_tol) or (d0 < -plane_tol and d1 > plane_tol)):
        return None

    t = d0 / (d0 - d1)
    endpoint_tol = max(eps * 50.0, 1e-8)
    if t <= endpoint_tol or t >= 1.0 - endpoint_tol:
        return None
    point = _vadd(p0, _vscale(_vsub(p1, p0), t))

    # Współrzędne barycentryczne. Dla przecięcia przestrzennego punkt musi
    # znajdować się we wnętrzu trójkąta; sama granica jest legalnym stykiem.
    v0 = e1
    v1 = e2
    v2 = _vsub(point, a)
    dot00 = _vdot(v0, v0)
    dot01 = _vdot(v0, v1)
    dot11 = _vdot(v1, v1)
    dot20 = _vdot(v2, v0)
    dot21 = _vdot(v2, v1)
    denom = dot00 * dot11 - dot01 * dot01
    if abs(denom) <= eps * eps:
        return None
    u = (dot11 * dot20 - dot01 * dot21) / denom
    v = (dot00 * dot21 - dot01 * dot20) / denom
    bary_tol = max(eps * 50.0, 1e-8)
    if u <= bary_tol or v <= bary_tol or u + v >= 1.0 - bary_tol:
        return None
    return point

def _orient2(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def _segments_intersect_2d(a,b,c,d,eps):
    o1,o2,o3,o4=_orient2(a,b,c),_orient2(a,b,d),_orient2(c,d,a),_orient2(c,d,b)
    return ((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps)) and ((o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps))

def _point_in_tri_2d(p,a,b,c,eps, *, strict: bool = False):
    o1,o2,o3=_orient2(a,b,p),_orient2(b,c,p),_orient2(c,a,p)
    if strict:
        return (o1 > eps and o2 > eps and o3 > eps) or (o1 < -eps and o2 < -eps and o3 < -eps)
    return (o1 >= -eps and o2 >= -eps and o3 >= -eps) or (o1 <= eps and o2 <= eps and o3 <= eps)

def _polygon_area_2d(poly):
    if len(poly) < 3:
        return 0.0
    return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) * 0.5)


def _line_intersection_2d(p1, p2, a, b, eps):
    rx, ry = p2[0] - p1[0], p2[1] - p1[1]
    sx, sy = b[0] - a[0], b[1] - a[1]
    den = rx * sy - ry * sx
    if abs(den) <= eps:
        return p2
    t = ((a[0] - p1[0]) * sy - (a[1] - p1[1]) * sx) / den
    return (p1[0] + t * rx, p1[1] + t * ry)


def _clip_convex_polygon(subject, clip, eps):
    """Sutherland-Hodgman dla dwóch wypukłych wielokątów 2D."""
    output = list(subject)
    clip_sign = 1.0 if _orient2(clip[0], clip[1], clip[2]) >= 0 else -1.0
    for i in range(len(clip)):
        a, b = clip[i], clip[(i + 1) % len(clip)]
        input_poly, output = output, []
        if not input_poly:
            break
        def inside(p):
            return clip_sign * _orient2(a, b, p) >= -eps
        prev = input_poly[-1]
        prev_in = inside(prev)
        for cur in input_poly:
            cur_in = inside(cur)
            if cur_in:
                if not prev_in:
                    output.append(_line_intersection_2d(prev, cur, a, b, eps))
                output.append(cur)
            elif prev_in:
                output.append(_line_intersection_2d(prev, cur, a, b, eps))
            prev, prev_in = cur, cur_in
    return output


def _coplanar_overlap(a, b, normal: Point3, eps: float) -> dict | None:
    """Zwraca punkt i rzeczywiste pole wspólne trójkątów.

    Styk w punkcie, wzdłuż krawędzi oraz mikroskopijne paski numeryczne
    mają pole zerowe albo pomijalne i nie są traktowane jako nakładanie.
    """
    axis = max(range(3), key=lambda i: abs(normal[i]))
    keep = [i for i in range(3) if i != axis]
    pa = [(v[keep[0]], v[keep[1]]) for v in a]
    pb = [(v[keep[0]], v[keep[1]]) for v in b]
    overlap = _clip_convex_polygon(pa, pb, max(eps, 1e-10))
    projected_area = _polygon_area_2d(overlap)
    area_a_projected = _polygon_area_2d(pa)
    area_b_projected = _polygon_area_2d(pb)
    if len(overlap) < 3:
        return None

    normal_length = math.sqrt(max(_vlen2(normal), 0.0))
    axis_component = abs(normal[axis])
    projection_scale = normal_length / max(axis_component, 1e-20)
    area = projected_area * projection_scale
    area_a = area_a_projected * projection_scale
    area_b = area_b_projected * projection_scale
    smaller = max(min(area_a, area_b), 1e-20)
    ratio = area / smaller

    # W626: odrzucamy pola mniejsze niż 0,0001 mm² oraz poniżej 0,01%
    # mniejszego trójkąta. To usuwa szum zmiennoprzecinkowy bez ukrywania
    # rzeczywistych, oddzielnych powierzchni nakładających się na siebie.
    area_tol = max(1e-4, smaller * 1e-4)
    if area <= area_tol:
        return None

    cx = sum(point[0] for point in overlap) / len(overlap)
    cy = sum(point[1] for point in overlap) / len(overlap)
    point = [0.0, 0.0, 0.0]
    point[keep[0]], point[keep[1]] = cx, cy
    d = _vdot(normal, a[0])
    if abs(normal[axis]) > eps:
        point[axis] = (d - normal[keep[0]] * cx - normal[keep[1]] * cy) / normal[axis]
    else:
        point[axis] = a[0][axis]
    return {"point": tuple(point), "area_mm2": area, "smaller_triangle_ratio": ratio}

def _triangle_intersection(a: tuple[Point3,Point3,Point3], b: tuple[Point3,Point3,Point3], eps: float) -> dict | None:
    """Zwraca punkt i klasę przecięcia albo None dla samego dotknięcia."""
    if not _bbox_overlap(_triangle_bbox(a),_triangle_bbox(b),eps): return None
    na=_vcross(_vsub(a[1],a[0]),_vsub(a[2],a[0])); nb=_vcross(_vsub(b[1],b[0]),_vsub(b[2],b[0]))
    if _vlen2(na)<=eps*eps or _vlen2(nb)<=eps*eps: return None
    parallel=_vlen2(_vcross(na,nb)) <= eps*eps*_vlen2(na)*_vlen2(nb)
    coplanar=parallel and abs(_vdot(na,_vsub(b[0],a[0]))) <= eps*max(1.0,math.sqrt(_vlen2(na)))
    if coplanar:
        overlap = _coplanar_overlap(a, b, na, eps)
        if overlap is None:
            return None
        return {
            "point": overlap["point"],
            "kind": "coplanar_overlap",
            "overlap_area_mm2": overlap["area_mm2"],
            "overlap_ratio": overlap["smaller_triangle_ratio"],
        }
    hits=[]
    for tri1,tri2 in ((a,b),(b,a)):
        for i in range(3):
            hit=_segment_triangle_intersection(tri1[i],tri1[(i+1)%3],tri2,eps)
            if hit is not None: hits.append(hit)
    if not hits: return None
    point=tuple(sum(p[i] for p in hits)/len(hits) for i in range(3))
    return {"point": point, "kind": "spatial_crossing"}


def _quantized_vertex(point: Point3, eps: float) -> tuple[int, int, int]:
    scale = 1.0 / max(eps, 1e-12)
    return (round(point[0] * scale), round(point[1] * scale), round(point[2] * scale))

def _coplanar_patch_ids(faces: list[tuple[Point3, Point3, Point3]], eps: float) -> list[int]:
    """
    Łączy trójkąty w ciągłe łaty płaskiej powierzchni.

    Dwa trójkąty należą do tej samej łaty tylko wtedy, gdy współdzielą pełną
    krawędź oraz mają zgodną płaszczyznę. Dzięki temu triangulacja jednego
    dachu/ścianki nie jest traktowana jako samoprzecięcie, ale oddzielne,
    nakładające się skorupy nadal pozostają wykrywalne.
    """
    count = len(faces)
    parent = list(range(count))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    normals: list[Point3] = []
    normal_lengths: list[float] = []
    plane_values: list[float] = []
    for face in faces:
        normal = _vcross(_vsub(face[1], face[0]), _vsub(face[2], face[0]))
        length = math.sqrt(max(_vlen2(normal), 0.0))
        normals.append(normal)
        normal_lengths.append(length)
        plane_values.append(_vdot(normal, face[0]))

    edge_faces: dict[tuple[tuple[int, int, int], tuple[int, int, int]], list[int]] = {}
    vertex_eps = max(eps * 20.0, 1e-7)
    for index, face in enumerate(faces):
        keys = [_quantized_vertex(vertex, vertex_eps) for vertex in face]
        for edge_index in range(3):
            a, b = keys[edge_index], keys[(edge_index + 1) % 3]
            edge = (a, b) if a <= b else (b, a)
            edge_faces.setdefault(edge, []).append(index)

    for indices in edge_faces.values():
        if len(indices) < 2:
            continue
        for pos, left in enumerate(indices):
            for right in indices[pos + 1:]:
                la, lb = normal_lengths[left], normal_lengths[right]
                if la <= eps or lb <= eps:
                    continue
                cross_len2 = _vlen2(_vcross(normals[left], normals[right]))
                if cross_len2 > (eps * 50.0) ** 2 * la * la * lb * lb:
                    continue
                # Płaszczyzna musi być ta sama niezależnie od zwrotu normalnej.
                distance = abs(_vdot(normals[left], _vsub(faces[right][0], faces[left][0]))) / la
                if distance <= max(eps * 50.0, 1e-6):
                    union(left, right)

    return [find(i) for i in range(count)]


def _mesh_shell_ids(faces: list[tuple[Point3, Point3, Point3]], eps: float) -> list[int]:
    """Zwraca identyfikator spójnej skorupy dla każdego trójkąta.

    Trójkąty należą do tej samej skorupy, gdy są połączone pełnymi krawędziami.
    Dzięki temu nakładanie dwóch niezależnych skorup można odróżnić od kontaktów
    wewnątrz jednej, topologicznie spójnej bryły.
    """
    count = len(faces)
    parent = list(range(count))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    edge_faces: dict[tuple[tuple[int, int, int], tuple[int, int, int]], list[int]] = {}
    vertex_eps = max(eps * 20.0, 1e-7)
    for index, face in enumerate(faces):
        keys = [_quantized_vertex(vertex, vertex_eps) for vertex in face]
        for edge_index in range(3):
            a, b = keys[edge_index], keys[(edge_index + 1) % 3]
            edge = (a, b) if a <= b else (b, a)
            edge_faces.setdefault(edge, []).append(index)
    for indices in edge_faces.values():
        if len(indices) >= 2:
            first = indices[0]
            for other in indices[1:]:
                union(first, other)
    roots = [find(i) for i in range(count)]
    remap: dict[int, int] = {}
    result: list[int] = []
    for root_id in roots:
        if root_id not in remap:
            remap[root_id] = len(remap)
        result.append(remap[root_id])
    return result

def find_self_intersections(faces: list[tuple[Point3,Point3,Point3]], bounds: Bounds6, *, pair_limit: int | None = None, hit_limit: int = 5000) -> dict:
    """Wydajne wykrywanie samoprzecięć: broad phase grid + dokładny test trójkątów."""
    if len(faces)<2: return {"entries":[],"pairs_tested":0,"candidate_pairs":0,"truncated":False}
    diag=math.sqrt((bounds[1]-bounds[0])**2+(bounds[3]-bounds[2])**2+(bounds[5]-bounds[4])**2)
    eps=max(1e-7,diag*1e-9)
    # W621: mniejsze komórki ograniczają lawinę kandydatów na cienkich ścianach.
    target=max(0.5, min(2.0, diag/max(16.0, 2.0*len(faces)**(1/3))))
    # Limit skaluje się z wielkością STL; wcześniejsze stałe 250k było osiągane
    # nawet przez zwykłe panele i dawało mylące ostrzeżenie o niepełnym skanie.
    if pair_limit is None:
        pair_limit=max(500000, min(3000000, len(faces)*180))
    patch_ids = _coplanar_patch_ids(faces, eps)
    shell_ids = _mesh_shell_ids(faces, eps)

    # W629: metadane każdej skorupy pozwalają wskazać, które dwie bryły
    # nakładają się na siebie. Sam numer skorupy nie wystarcza do diagnozy.
    shell_meta: dict[int, dict] = {}
    for face_index, face in enumerate(faces):
        shell_id = int(shell_ids[face_index])
        box = _triangle_bbox(face)
        meta = shell_meta.setdefault(shell_id, {
            "shell_id": shell_id,
            "triangle_count": 0,
            "bounds": [box[0], box[1], box[2], box[3], box[4], box[5]],
        })
        meta["triangle_count"] += 1
        b = meta["bounds"]
        b[0] = min(b[0], box[0]); b[1] = max(b[1], box[1])
        b[2] = min(b[2], box[2]); b[3] = max(b[3], box[3])
        b[4] = min(b[4], box[4]); b[5] = max(b[5], box[5])
    for meta in shell_meta.values():
        b = meta["bounds"]
        meta["dimensions"] = (b[1]-b[0], b[3]-b[2], b[5]-b[4])
        meta["center"] = ((b[0]+b[1])/2, (b[2]+b[3])/2, (b[4]+b[5])/2)

    origin=(bounds[0],bounds[2],bounds[4]); cells: dict[tuple[int,int,int],list[int]]={}; boxes=[]
    for idx,face in enumerate(faces):
        box=_triangle_bbox(face); boxes.append(box)
        lo=[math.floor((box[i*2]-origin[i])/target) for i in range(3)]; hi=[math.floor((box[i*2+1]-origin[i])/target) for i in range(3)]
        for ix in range(lo[0],hi[0]+1):
            for iy in range(lo[1],hi[1]+1):
                for iz in range(lo[2],hi[2]+1): cells.setdefault((ix,iy,iz),[]).append(idx)
    candidates=set()
    for ids in cells.values():
        ids=sorted(set(ids))
        for pos,i in enumerate(ids):
            for j in ids[pos+1:]: candidates.add((i,j))
            if len(candidates)>pair_limit: break
        if len(candidates)>pair_limit: break
    truncated=len(candidates)>pair_limit; pairs=sorted(candidates)[:pair_limit]; entries=[]; tested=0
    same_patch_pairs_skipped = 0
    for i,j in pairs:
        if not _bbox_overlap(boxes[i],boxes[j],eps): continue
        shared=_shared_vertex_count(faces[i],faces[j],eps)
        if shared>=2: continue  # legalne sąsiedztwo po wspólnej krawędzi
        # W622: trójkąty tej samej ciągłej łaty płaskiej są elementami jednej
        # triangulowanej powierzchni, a nie dwiema niezależnymi skorupami.
        if patch_ids[i] == patch_ids[j]:
            same_patch_pairs_skipped += 1
            continue
        hit_info=_triangle_intersection(faces[i],faces[j],eps); tested+=1
        if hit_info is None: continue
        hit=hit_info["point"]
        # Pojedynczy wspólny wierzchołek bez innego przecięcia jest legalny.
        if shared==1 and any(_same_point(hit,v,eps*10) for v in faces[i] if any(_same_point(v,w,eps) for w in faces[j])): continue
        shell_pair = tuple(sorted((int(shell_ids[i]), int(shell_ids[j]))))
        entry = {"center": hit, "triangles": (i, j), "intersection_kind": hit_info["kind"],
                 "same_shell": shell_ids[i] == shell_ids[j], "shells": shell_pair,
                 "shell_pair_key": f"{shell_pair[0]}-{shell_pair[1]}"}
        if hit_info.get("kind") == "coplanar_overlap":
            entry["overlap_area_mm2"] = float(hit_info.get("overlap_area_mm2", 0.0) or 0.0)
            entry["overlap_ratio"] = float(hit_info.get("overlap_ratio", 0.0) or 0.0)
        entries.append(entry)
        if len(entries)>=hit_limit: truncated=True; break
    
    spatial=sum(1 for e in entries if e.get("intersection_kind")=="spatial_crossing")
    coplanar=sum(1 for e in entries if e.get("intersection_kind")=="coplanar_overlap")
    coverage=(tested/max(1,len(pairs)))*100.0
    overlap_entries = [e for e in entries if e.get("intersection_kind") == "coplanar_overlap"]
    overlap_areas = [float(e.get("overlap_area_mm2", 0.0) or 0.0) for e in overlap_entries]
    overlap_ratios = [float(e.get("overlap_ratio", 0.0) or 0.0) for e in overlap_entries]
    same_shell_overlaps = [e for e in overlap_entries if e.get("same_shell")]
    cross_shell_overlaps = [e for e in overlap_entries if not e.get("same_shell")]
    return {"entries":entries,"pairs_tested":tested,"candidate_pairs":len(candidates),"truncated":truncated,"cell_size":target,
            "pair_limit":pair_limit, "spatial_crossings":spatial,"coplanar_overlaps":coplanar,"scan_coverage_pct":coverage,
            "same_surface_pairs_skipped": same_patch_pairs_skipped,
            "mesh_shell_count": len(set(shell_ids)),
            "coplanar_same_shell_overlaps": len(same_shell_overlaps),
            "coplanar_cross_shell_overlaps": len(cross_shell_overlaps),
            "coplanar_same_shell_area_sum_mm2": sum(float(e.get("overlap_area_mm2", 0.0) or 0.0) for e in same_shell_overlaps),
            "coplanar_cross_shell_area_sum_mm2": sum(float(e.get("overlap_area_mm2", 0.0) or 0.0) for e in cross_shell_overlaps),
            "coplanar_overlap_area_sum_mm2": sum(overlap_areas),
            "coplanar_overlap_area_max_mm2": max(overlap_areas, default=0.0),
            "coplanar_overlap_ratio_max": max(overlap_ratios, default=0.0),
            "shell_summaries": [shell_meta[key] for key in sorted(shell_meta)]}



class MeshDiagnosticsAnalyzer:
    """Czysty analizator STL niezależny od GUI CaseLab 3D."""

    def analyze(self, stl_path: str | Path, *, mode: str = "") -> dict:
        path = Path(stl_path)
        result: dict[str, Any] = {"ok": False, "path": str(path), "error": "", "triangles": 0, "problems": []}
        try:
            raw = path.read_bytes()
            faces: list[tuple[Point3, Point3, Point3]] = []
            fmt = "ascii"
            if len(raw) >= 84:
                count = struct.unpack("<I", raw[80:84])[0]
                if count > 0 and 84 + count * 50 == len(raw):
                    fmt = "binary"
                    offset = 84
                    for _ in range(count):
                        values = struct.unpack("<12fH", raw[offset:offset+50])
                        faces.append(((values[3], values[4], values[5]), (values[6], values[7], values[8]), (values[9], values[10], values[11])))
                        offset += 50
            if not faces:
                text = raw.decode("utf-8", errors="ignore")
                verts = [tuple(float(m.group(i)) for i in (1, 2, 3)) for m in re.finditer(r"\bvertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", text, re.I)]
                faces = [tuple(verts[i:i+3]) for i in range(0, len(verts)-2, 3)]  # type: ignore[list-item]
            if not faces:
                result["error"] = "STL nie zawiera trójkątów"
                return result

            def sub(a: Point3, b: Point3) -> Point3: return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
            def cross(a: Point3, b: Point3) -> Point3: return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
            def dot(a: Point3, b: Point3) -> float: return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
            def center(face: tuple[Point3, Point3, Point3]) -> Point3:
                a,b,c=face; return ((a[0]+b[0]+c[0])/3, (a[1]+b[1]+c[1])/3, (a[2]+b[2]+c[2])/3)

            area = 0.0
            signed_volume = 0.0
            vertices: list[Point3] = []
            deg_entries: list[dict] = []
            duplicate_groups: dict[tuple, list[Point3]] = {}
            for face in faces:
                a, b, c = face
                vertices.extend(face)
                cr = cross(sub(b, a), sub(c, a))
                triangle_area = 0.5 * math.sqrt(max(0.0, dot(cr, cr)))
                area += triangle_area
                if triangle_area <= 1e-10:
                    deg_entries.append({"center": center(face)})
                signed_volume += dot(a, cross(b, c)) / 6.0
                qa, qb, qc = (tuple(round(float(x), 6) for x in v) for v in face)
                duplicate_groups.setdefault(tuple(sorted((qa, qb, qc))), []).append(center(face))

            xs, ys, zs = [v[0] for v in vertices], [v[1] for v in vertices], [v[2] for v in vertices]
            bounds: Bounds6 = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
            dims = (bounds[1]-bounds[0], bounds[3]-bounds[2], bounds[5]-bounds[4])
            self_intersections = find_self_intersections(faces, bounds)

            def topology_for_digits(digits: int, collect: bool = False) -> dict:
                edge_uses: dict[tuple, list[tuple[tuple, tuple]]] = {}
                for a, b, c in faces:
                    qa, qb, qc = (tuple(round(float(x), digits) for x in v) for v in (a, b, c))
                    for u, v in ((qa, qb), (qb, qc), (qc, qa)):
                        key = tuple(sorted((u, v)))
                        edge_uses.setdefault(key, []).append((u, v))
                counts = {k: len(v) for k, v in edge_uses.items()}
                inconsistent = []
                for edge, oriented in edge_uses.items():
                    if len(oriented) == 2 and oriented[0] == oriented[1]:
                        u, v = edge
                        inconsistent.append({"center": tuple((u[i]+v[i])/2 for i in range(3)), "edge": edge, "uses": 2})
                data = {
                    "digits": digits,
                    "unique_edges": len(counts),
                    "boundary_edges": sum(1 for n in counts.values() if n == 1),
                    "nonmanifold_edges": sum(1 for n in counts.values() if n > 2),
                    "inconsistent_orientation_edges": len(inconsistent),
                    "max_edge_use": max(counts.values()) if counts else 0,
                }
                if collect:
                    data["boundary_entries"] = [{"center": tuple((u[i]+v[i])/2 for i in range(3)), "edge": (u,v), "uses": n} for (u,v),n in counts.items() if n == 1]
                    data["nonmanifold_entries"] = [{"center": tuple((u[i]+v[i])/2 for i in range(3)), "edge": (u,v), "uses": n} for (u,v),n in counts.items() if n > 2]
                    data["orientation_entries"] = inconsistent
                return data

            levels = [topology_for_digits(6), topology_for_digits(5, True), topology_for_digits(4)]
            topo = levels[1]
            nm_values = [x["nonmanifold_edges"] for x in levels]
            bd_values = [x["boundary_edges"] for x in levels]
            stable = max(nm_values)-min(nm_values) <= max(2, int(max(nm_values or [0])*0.10)) and max(bd_values)-min(bd_values) <= max(2, int(max(bd_values or [0])*0.10))

            duplicate_entries = [{"center": points[0]} for points in duplicate_groups.values() if len(points) > 1 for _ in range(len(points)-1)]
            duplicate_count = len(duplicate_entries)

            # FIX278W632: pojedynczy trójkąt zeropolowy wygenerowany przez CGAL
            # nie musi oznaczać uszkodzonej bryły. Jeżeli siatka jest zamknięta,
            # manifold, ma spójną orientację i stabilną topologię, a udział takich
            # trójkątów nie przekracza 0,01%, traktujemy je jako artefakt techniczny.
            degenerate_ratio_pct = len(deg_entries) / max(1, len(faces)) * 100.0
            negligible_degenerate_artifact = bool(
                len(deg_entries) <= 1
                and degenerate_ratio_pct <= 0.01
                and topo["boundary_edges"] == 0
                and topo["nonmanifold_edges"] == 0
                and topo["inconsistent_orientation_edges"] == 0
                and stable
            )
            deg_entries_for_problems = [] if negligible_degenerate_artifact else deg_entries
            volume = abs(signed_volume)
            unique = max(1, topo["unique_edges"])
            problems: list[dict] = []
            total_clusters = 0
            intersection_entries = self_intersections.get("entries", []) or []
            spatial_entries = [entry for entry in intersection_entries if entry.get("intersection_kind") == "spatial_crossing"]
            coplanar_entries_all = [entry for entry in intersection_entries if entry.get("intersection_kind") == "coplanar_overlap"]
            coplanar_entries = [entry for entry in coplanar_entries_all if not entry.get("same_shell")]
            unknown_intersection_entries = [entry for entry in intersection_entries if entry.get("intersection_kind") not in {"spatial_crossing", "coplanar_overlap"}]

            for entries, kind, severity in (
                (topo.get("boundary_entries", []), "otwarta krawędź", "BŁĄD"),
                (topo.get("nonmanifold_entries", []), "krawędź wielokrotna", "BŁĄD"),
                (topo.get("orientation_entries", []), "niespójna orientacja", "BŁĄD"),
                (deg_entries_for_problems, "trójkąt zdegenerowany", "UWAGA"),
                (duplicate_entries, "powielony trójkąt", "UWAGA"),
                (spatial_entries, "przecięcie przestrzenne siatki", "BŁĄD"),
                (coplanar_entries, "nakładanie współpłaszczyznowe", "UWAGA"),
                (unknown_intersection_entries, "samoprzecięcie siatki", "BŁĄD"),
            ):
                visible, count = cluster_problem_points(entries, bounds, mode, kind, severity)
                problems.extend(visible)
                total_clusters += count

            result.update({
                "ok": True,
                "format": fmt,
                "size": len(raw),
                "triangles": len(faces),
                "bounds": bounds,
                "dimensions": dims,
                "area_mm2": area,
                "signed_volume_mm3": signed_volume,
                "orientation": "odwrócona" if signed_volume < -0.01 else "dodatnia",
                "volume_mm3": volume,
                "boundary_edges": topo["boundary_edges"],
                "nonmanifold_edges": topo["nonmanifold_edges"],
                "inconsistent_orientation_edges": topo["inconsistent_orientation_edges"],
                "unique_edges": topo["unique_edges"],
                "boundary_ratio_pct": topo["boundary_edges"] / unique * 100.0,
                "nonmanifold_ratio_pct": topo["nonmanifold_edges"] / unique * 100.0,
                "max_edge_use": topo["max_edge_use"],
                "topology_levels": levels,
                "topology_stable": stable,
                "degenerate_triangles": len(deg_entries),
                "degenerate_ratio_pct": degenerate_ratio_pct,
                "negligible_degenerate_artifact": negligible_degenerate_artifact,
                "duplicate_triangles": duplicate_count,
                "self_intersections": len(self_intersections.get("entries", [])),
                "self_intersection_pairs_tested": self_intersections.get("pairs_tested", 0),
                "self_intersection_candidate_pairs": self_intersections.get("candidate_pairs", 0),
                "self_intersection_scan_truncated": bool(self_intersections.get("truncated")),
                "self_intersection_grid_cell_mm": self_intersections.get("cell_size", 0.0),
                "self_intersection_pair_limit": self_intersections.get("pair_limit", 0),
                "self_intersection_spatial_crossings": self_intersections.get("spatial_crossings", 0),
                "self_intersection_coplanar_overlaps": self_intersections.get("coplanar_overlaps", 0),
                "self_intersection_mesh_shell_count": self_intersections.get("mesh_shell_count", 0),
                "self_intersection_coplanar_same_shell_overlaps": self_intersections.get("coplanar_same_shell_overlaps", 0),
                "self_intersection_coplanar_cross_shell_overlaps": self_intersections.get("coplanar_cross_shell_overlaps", 0),
                "self_intersection_coplanar_same_shell_area_sum_mm2": self_intersections.get("coplanar_same_shell_area_sum_mm2", 0.0),
                "self_intersection_coplanar_cross_shell_area_sum_mm2": self_intersections.get("coplanar_cross_shell_area_sum_mm2", 0.0),
                "self_intersection_scan_coverage_pct": self_intersections.get("scan_coverage_pct", 100.0),
                "self_intersection_same_surface_pairs_skipped": self_intersections.get("same_surface_pairs_skipped", 0),
                "self_intersection_coplanar_area_sum_mm2": self_intersections.get("coplanar_overlap_area_sum_mm2", 0.0),
                "self_intersection_coplanar_area_max_mm2": self_intersections.get("coplanar_overlap_area_max_mm2", 0.0),
                "self_intersection_coplanar_ratio_max": self_intersections.get("coplanar_overlap_ratio_max", 0.0),
                "self_intersection_shell_summaries": self_intersections.get("shell_summaries", []),
                "watertight": topo["boundary_edges"] == 0,
                "strict_manifold": topo["boundary_edges"] == 0 and topo["nonmanifold_edges"] == 0 and topo["inconsistent_orientation_edges"] == 0,
                "mass_pla_g": volume / 1000 * 1.24,
                "mass_petg_g": volume / 1000 * 1.27,
                "mass_abs_g": volume / 1000 * 1.04,
                "problems": problems,
                "problem_clusters_total": total_clusters,
                "problem_clusters_shown": len(problems),
                "problem_clusters_truncated": total_clusters > len(problems),
            })
            return result
        except Exception as exc:
            result["error"] = str(exc)
            return result


def assess_mesh(mode: str, label: str, metrics: dict, params: dict) -> tuple[str, list[str]]:
    """Konserwatywna klasyfikacja siatki do druku."""
    hard_errors: list[str] = []
    warnings: list[str] = []
    for problem in metrics.get("problems", []) or []:
        problem["region"] = problem_region(problem.get("center", (0,0,0)), metrics.get("bounds", (0,1,0,1,0,1)), mode)
        problem["mode"] = mode
        problem["part_label"] = label
    if not metrics.get("ok"):
        return "BŁĄD", [metrics.get("error", "Nieprawidłowy STL")]
    dx, dy, dz = metrics.get("dimensions", (0,0,0))
    if min(dx,dy,dz) <= 0.05:
        hard_errors.append("co najmniej jeden wymiar części jest praktycznie zerowy")
    if metrics.get("triangles", 0) < 12:
        warnings.append("podejrzanie mała liczba trójkątów")
    boundary = int(metrics.get("boundary_edges", 0) or 0)
    nonmanifold = int(metrics.get("nonmanifold_edges", 0) or 0)
    nm_ratio = float(metrics.get("nonmanifold_ratio_pct", 0.0) or 0.0)
    orientation_edges = int(metrics.get("inconsistent_orientation_edges", 0) or 0)
    if boundary:
        hard_errors.append(f"siatka otwarta: {boundary} krawędzi brzegowych")
    if nonmanifold:
        if nonmanifold <= 20 and nm_ratio <= 0.10:
            warnings.append(f"lokalna topologia non-manifold: {nonmanifold} krawędzi ({nm_ratio:.3f}%); sprawdź podgląd warstw")
        else:
            hard_errors.append(f"topologia non-manifold: {nonmanifold} krawędzi ({nm_ratio:.3f}% wszystkich krawędzi)")
    if orientation_edges:
        hard_errors.append(f"niespójna orientacja trójkątów przy {orientation_edges} krawędziach")
    if float(metrics.get("signed_volume_mm3", 0.0) or 0.0) < -0.01:
        warnings.append("cała siatka ma odwróconą orientację normalnych")
    if not metrics.get("topology_stable", True):
        warnings.append("wynik topologii zależy od tolerancji łączenia wierzchołków; możliwe mikroszczeliny numeryczne")
    deg = int(metrics.get("degenerate_triangles", 0) or 0)
    if deg and not metrics.get("negligible_degenerate_artifact", False):
        ratio = deg / max(1, int(metrics.get("triangles", 1))) * 100.0
        (hard_errors if ratio > 0.10 else warnings).append(f"trójkąty zdegenerowane: {deg} ({ratio:.3f}%)")
    duplicate = int(metrics.get("duplicate_triangles", 0) or 0)
    if duplicate:
        warnings.append(f"powielone trójkąty: {duplicate} — lokalizacje są dostępne na liście problemów")
    intersections = int(metrics.get("self_intersections", 0) or 0)
    spatial = int(metrics.get("self_intersection_spatial_crossings", 0) or 0)
    coplanar = int(metrics.get("self_intersection_coplanar_overlaps", 0) or 0)
    coplanar_same_shell = int(metrics.get("self_intersection_coplanar_same_shell_overlaps", 0) or 0)
    coplanar_cross_shell = int(metrics.get("self_intersection_coplanar_cross_shell_overlaps", coplanar) or 0)
    if spatial:
        hard_errors.append(f"przecięcia przestrzenne siatki: {spatial} wykrytych par trójkątów")
    if coplanar_cross_shell:
        area_sum = float(metrics.get("self_intersection_coplanar_cross_shell_area_sum_mm2", 0.0) or 0.0)
        area_max = float(metrics.get("self_intersection_coplanar_area_max_mm2", 0.0) or 0.0)
        surface_area = max(float(metrics.get("area_mm2", 0.0) or 0.0), 1e-20)
        area_pct = area_sum / surface_area * 100.0
        warnings.append(
            f"nakładanie oddzielnych skorup: {coplanar_cross_shell} par; suma pól par {area_sum:.3f} mm² "
            f"({area_pct:.4f}% powierzchni części), największe {area_max:.3f} mm² — sprawdź klastry poniżej"
        )
    if intersections and not (spatial or coplanar):
        hard_errors.append(f"samoprzecięcia siatki: {intersections} wykrytych par trójkątów")
    if metrics.get("self_intersection_scan_truncated"):
        # Sam limit jest informacją techniczną. Obniżamy ocenę tylko wtedy,
        # gdy skan znalazł już podejrzane pary albo wynik topologii nie jest czysty.
        # Dzięki temu poprawna zamknięta siatka bez trafień nie otrzymuje statusu
        # UWAGA wyłącznie z powodu ochronnego limitu czasu/pamięci.
        if spatial or coplanar_cross_shell or boundary or nonmanifold or orientation_edges:
            warnings.append("skan samoprzecięć osiągnął limit bezpieczeństwa; wynik może być niepełny")
    if metrics.get("volume_mm3", 0) <= 0.01:
        hard_errors.append("zerowa lub niewiarygodnie mała objętość")
    try:
        outer = max(float(params.get("case_width", params.get("case_w", 0)) or 0), float(params.get("case_length", params.get("case_l", 0)) or 0), float(params.get("case_height", params.get("case_h", 0)) or 0), 1.0)
        if max(dx,dy,dz) > outer * 2.5:
            warnings.append("wymiary STL są nieproporcjonalnie większe od obudowy")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if metrics.get("problem_clusters_truncated"):
        warnings.append(f"pokazano {metrics.get('problem_clusters_shown', 0)} z {metrics.get('problem_clusters_total', 0)} klastrów diagnostycznych")
    issues = hard_errors + warnings
    return ("BŁĄD", issues) if hard_errors else (("UWAGA", issues) if warnings else ("OK", issues))
