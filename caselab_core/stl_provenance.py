"""FIX278W652: deterministyczne powiązanie geometrii STL z walidacją."""
from __future__ import annotations

import hashlib
import re
import struct
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

Point3 = Tuple[float, float, float]
Face = Tuple[Point3, Point3, Point3]


def sha256_file(path: Any, chunk_size: int = 1024 * 1024) -> str:
    """Surowy SHA-256 pliku — zachowany do audytu, ale nie do decyzji geometrycznej."""
    p = Path(path)
    digest = hashlib.sha256()
    with p.open("rb") as handle:
        while True:
            block = handle.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _read_stl_faces(path: Any) -> List[Face]:
    raw = Path(path).read_bytes()
    faces: List[Face] = []
    if len(raw) >= 84:
        count = struct.unpack("<I", raw[80:84])[0]
        if count > 0 and 84 + count * 50 == len(raw):
            offset = 84
            for _ in range(count):
                values = struct.unpack("<12fH", raw[offset:offset + 50])
                faces.append(((values[3], values[4], values[5]),
                              (values[6], values[7], values[8]),
                              (values[9], values[10], values[11])))
                offset += 50
            return faces
    text = raw.decode("utf-8", errors="ignore")
    verts = [tuple(float(m.group(i)) for i in (1, 2, 3))
             for m in re.finditer(r"\bvertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", text, re.I)]
    for i in range(0, len(verts) - 2, 3):
        faces.append((verts[i], verts[i + 1], verts[i + 2]))
    if not faces:
        raise ValueError("STL nie zawiera trójkątów")
    return faces


def geometry_sha256(path: Any, digits: int = 6) -> str:
    """Kanoniczny hash geometrii STL niezależny od kolejności i formatu pliku.

    Normalizuje kolejność wierzchołków w trójkącie, kolejność trójkątów oraz
    drobne różnice zapisu liczb. Nie ukrywa przesunięcia ani zmiany geometrii.
    """
    faces = _read_stl_faces(path)
    canonical = []
    for face in faces:
        vertices = tuple(sorted(tuple(round(float(c), digits) for c in vertex) for vertex in face))
        canonical.append(vertices)
    canonical.sort()
    digest = hashlib.sha256()
    digest.update(f"CASELAB_STL_GEOMETRY_V1;digits={digits};triangles={len(canonical)}\n".encode("ascii"))
    for face in canonical:
        digest.update((";".join(",".join(f"{value:.{digits}f}" for value in vertex) for vertex in face) + "\n").encode("ascii"))
    return digest.hexdigest()


def validation_hashes(cache: Any) -> Dict[str, Dict[str, str]]:
    result: Dict[str, Dict[str, str]] = {}
    if not isinstance(cache, dict):
        return result
    for item in cache.get("results") or []:
        if not isinstance(item, dict):
            continue
        mode = str(item.get("mode") or "")
        geometry = str(item.get("stl_geometry_sha256") or "").lower()
        raw = str(item.get("stl_sha256") or "").lower()
        if mode:
            result[mode] = {
                "geometry": geometry if len(geometry) == 64 else "",
                "raw": raw if len(raw) == 64 else "",
            }
    return result


def compare_package_stls(cache: Any, generated: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    expected = validation_hashes(cache)
    rows = []
    missing_hashes = []
    mismatches = []
    missing_files = []
    for item in generated:
        mode = str(item.get("mode") or "")
        path = Path(item.get("path") or "")
        exp_info = expected.get(mode, {})
        exp_geometry = exp_info.get("geometry", "")
        exp_raw = exp_info.get("raw", "")
        actual_geometry = ""
        actual_raw = ""
        error = ""
        if not path.is_file():
            error = "brak pliku STL"
            missing_files.append(mode)
        else:
            try:
                actual_raw = sha256_file(path)
                actual_geometry = geometry_sha256(path)
            except Exception as exc:
                error = str(exc)
                missing_files.append(mode)
        if not exp_geometry:
            missing_hashes.append(mode)
            state = "BRAK HASH GEOMETRII WALIDACJI"
        elif actual_geometry and actual_geometry == exp_geometry:
            state = "ZGODNY"
        elif actual_geometry:
            mismatches.append(mode)
            state = "NIEZGODNY"
        else:
            state = "BRAK PLIKU"
        rows.append({
            "mode": mode,
            "label": str(item.get("label") or mode),
            "path": str(path),
            "expected_sha256": exp_geometry,
            "actual_sha256": actual_geometry,
            "expected_geometry_sha256": exp_geometry,
            "actual_geometry_sha256": actual_geometry,
            "expected_raw_sha256": exp_raw,
            "actual_raw_sha256": actual_raw,
            "raw_bytes_match": bool(exp_raw and actual_raw and exp_raw == actual_raw),
            "hash_algorithm": "CASELAB_STL_GEOMETRY_V1",
            "status": state,
            "error": error,
        })
    ready = bool(rows) and not missing_hashes and not mismatches and not missing_files and all(r["status"] == "ZGODNY" for r in rows)
    if ready:
        status = "GEOMETRIA STL ZGODNA Z WALIDACJĄ"
    elif mismatches:
        status = "GEOMETRIA STL NIEZGODNA Z WALIDACJĄ"
    elif missing_hashes:
        status = "WALIDACJA BEZ HASHY GEOMETRII — URUCHOM WALIDACJĘ PONOWNIE"
    else:
        status = "NIEPEŁNA WERYFIKACJA STL"
    return {
        "status": status,
        "ready": ready,
        "parts": rows,
        "missing_validation_hashes": missing_hashes,
        "mismatches": mismatches,
        "missing_files": missing_files,
        "algorithm": "CASELAB_STL_GEOMETRY_V1",
    }
