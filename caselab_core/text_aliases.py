from __future__ import annotations

import copy
import json
from typing import Any, Mapping


def _semantic_key(item: Mapping[str, Any]) -> str:
    """Stable-ish key for legacy text entries that have no explicit id."""
    explicit = str(item.get("id") or item.get("_core_id") or "").strip()
    if explicit:
        return "id:" + explicit
    payload = {
        "text": item.get("text", item.get("label", item.get("value", ""))),
        "name": item.get("name", ""),
        "wall": item.get("wall", item.get("side", item.get("target", item.get("surface", "")))),
        "mode": item.get("mode", item.get("text_mode", item.get("type", ""))),
        "x": item.get("x", item.get("pos_x", 0)),
        "y": item.get("y", item.get("pos_y", 0)),
        "z": item.get("z", item.get("pos_z", 0)),
        "size": item.get("size", item.get("font_size", item.get("height", 0))),
        "depth": item.get("depth", 0),
        "rotate": item.get("rotate", item.get("rotation", item.get("angle", 0))),
        "font": item.get("font", ""),
        "align": item.get("align", ""),
    }
    return "legacy:" + json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def merge_text_aliases(source: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """Merge `texts` + `text_items` without losing either alias.

    `text_items` is processed second, because it is the long-standing desktop
    representation. If the same stable id occurs in both aliases, fields from
    `text_items` win while unknown fields from `texts` are preserved.
    """
    if not isinstance(source, Mapping):
        return []
    result: list[dict[str, Any]] = []
    positions: dict[str, int] = {}
    for name in ("texts", "text_items"):
        items = source.get(name)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, Mapping):
                continue
            current = copy.deepcopy(dict(item))
            key = _semantic_key(current)
            if key in positions:
                idx = positions[key]
                merged = dict(result[idx])
                merged.update(current)
                result[idx] = merged
            else:
                positions[key] = len(result)
                result.append(current)
    return result


def sync_text_aliases(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Synchronize both project aliases in-place and return the merged list."""
    merged = merge_text_aliases(data)
    data["texts"] = copy.deepcopy(merged)
    data["text_items"] = copy.deepcopy(merged)
    return merged
