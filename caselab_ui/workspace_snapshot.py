"""Walidacja prywatnego profilu układu okna CaseLab 3D (FIX278W570)."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

_GEOMETRY_RE = re.compile(r"^\d+x\d+(?:[+-]\d+){0,2}$")

def normalize_workspace_snapshot(value: Any) -> Optional[Dict[str, Any]]:
    """Zwraca bezpieczną kopię profilu albo ``None`` dla błędnych danych."""
    if not isinstance(value, dict):
        return None
    geometry = str(value.get("geometry", "")).strip()
    if not _GEOMETRY_RE.fullmatch(geometry):
        return None
    try:
        ratio = float(value.get("main_sash_ratio", 0.27))
    except (TypeError, ValueError):
        return None
    ratio = max(0.12, min(0.46, ratio))
    tab = str(value.get("selected_tab", "")).strip()[:120]
    return {
        "version": 1,
        "geometry": geometry,
        "maximized": bool(value.get("maximized", False)),
        "main_sash_ratio": round(ratio, 6),
        "selected_tab": tab,
    }
