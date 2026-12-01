"""FIX278W640: certyfikat aktualnej walidacji geometrii dla paczki do druku."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any, Dict


def build_validation_certificate(cache: Any, current_fingerprint: str, *, app_version: str, project_name: str) -> Dict[str, Any]:
    counts = {"OK": 0, "UWAGA": 0, "BŁĄD": 0}
    results = []
    fingerprint = ""
    created_at = ""
    if isinstance(cache, dict):
        fingerprint = str(cache.get("fingerprint") or "")
        created_at = str(cache.get("created_at") or "")
        raw_results = cache.get("results")
        if isinstance(raw_results, list):
            results = deepcopy(raw_results)
    for item in results:
        status = str((item or {}).get("status") or "")
        if status in counts:
            counts[status] += 1
    current = bool(results and fingerprint and current_fingerprint and fingerprint == str(current_fingerprint))
    if not results:
        status = "BRAK WALIDACJI"
    elif not current:
        status = "WALIDACJA NIEAKTUALNA"
    elif counts["BŁĄD"]:
        status = "WYKRYTO BŁĘDY"
    elif counts["UWAGA"]:
        status = "WYMAGA KONTROLI"
    else:
        status = "MODEL GOTOWY DO DRUKU"
    package_ready = status == "MODEL GOTOWY DO DRUKU"
    parts = []
    for item in results:
        metrics = (item or {}).get("metrics") or {}
        parts.append({
            "mode": str((item or {}).get("mode") or ""),
            "label": str((item or {}).get("label") or ""),
            "status": str((item or {}).get("status") or ""),
            "triangles": int(metrics.get("triangles", 0) or 0),
            "watertight": bool(metrics.get("watertight", False)),
            "boundary_edges": int(metrics.get("boundary_edges", 0) or 0),
            "nonmanifold_edges": int(metrics.get("nonmanifold_edges", 0) or 0),
            "degenerate_triangles": int(metrics.get("degenerate_triangles", 0) or 0),
            "duplicate_triangles": int(metrics.get("duplicate_triangles", 0) or 0),
        })
    data = {
        "schema": "caselab.geometry_validation_certificate.v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "app_version": app_version,
        "project_name": project_name,
        "status": status,
        "package_ready": package_ready,
        "current": current,
        "validation_created_at": created_at,
        "validation_fingerprint": fingerprint,
        "package_project_fingerprint": str(current_fingerprint or ""),
        "counts": counts,
        "parts": parts,
    }
    lines = [
        "CASELAB 3D — CERTYFIKAT WALIDACJI GEOMETRII",
        "=" * 58,
        f"Projekt: {project_name}",
        f"Wersja programu: {app_version}",
        f"Status: {status}",
        f"Walidacja aktualna dla projektu: {'TAK' if current else 'NIE'}",
        f"Wykonano walidację: {created_at or 'brak'}",
        f"Wyniki: OK={counts['OK']} | UWAGA={counts['UWAGA']} | BŁĄD={counts['BŁĄD']}",
        "",
    ]
    for part in parts:
        lines.append(
            f"[{part['status']}] {part['label']} ({part['mode']}) — "
            f"trójkąty={part['triangles']}, "
            f"zamknięta={'TAK' if part['watertight'] else 'NIE'}, "
            f"brzegowe={part['boundary_edges']}, wielokrotne={part['nonmanifold_edges']}, "
            f"zdegenerowane={part['degenerate_triangles']}, duplikaty={part['duplicate_triangles']}"
        )
    lines += [
        "",
        "Decyzja paczki:",
        "GOTOWA" if package_ready else "NIEZWERYFIKOWANA / NIEPEŁNA — uruchom aktualną walidację geometrii przed drukiem.",
    ]
    return {"status": status, "package_ready": package_ready, "current": current, "created_at": created_at, "counts": counts, "data": data, "text": "\n".join(lines) + "\n"}
