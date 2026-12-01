from __future__ import annotations

"""R9.3C — canonical effective display-mode helpers.

The project intentionally preserves fixed-TFT options when switching to a moving TFT,
so returning to fixed mode restores the user's choices.  Exporters and documentation
must therefore use *effective* state rather than raw checkbox flags.
"""

from typing import Any, Mapping


def _looks_like_lid_location(value: Any) -> bool:
    text = str(value or "").strip().upper()
    return text in {"POKRYWKA / LID", "LID", "POKRYWKA"} or "LID" in text or "POKRYW" in text


def _looks_like_moving_lid_type(value: Any) -> bool:
    text = str(value or "").strip().upper()
    return text.startswith("RUCHOMY") or text.startswith("UCHYLNY") or "TILTING" in text


def tilting_display_active(project: Mapping[str, Any]) -> bool:
    """Return the effective moving/tilting TFT state.

    ``tilting_display_enabled`` is the current project key and is authoritative
    even when False.  The older ``tilting_tft_lid_enabled`` key remains accepted.
    Very old/UI-only files that have neither geometry key may still describe the
    mode through the master TFT workflow fields; those are used only as a final
    fallback so a saved moving TFT cannot reopen as a fixed one.
    """
    if "tilting_display_enabled" in project:
        return bool(project.get("tilting_display_enabled"))
    if "tilting_tft_lid_enabled" in project:
        return bool(project.get("tilting_tft_lid_enabled"))
    return (
        bool(project.get("tft_system_enabled", False))
        and _looks_like_lid_location(project.get("tft_mount_location", "POKRYWKA / LID"))
        and _looks_like_moving_lid_type(project.get("tft_lid_type", ""))
    )


def normalize_display_project_state(project: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy with coherent TFT master fields and geometry flags.

    R9.3D closes a round-trip hole between the master TFT workflow fields and
    the geometry flags.  The geometry mode is authoritative when its current
    key exists; legacy/UI-only projects are inferred deterministically.

    Fixed-only preferences (clamp/bezel) are intentionally preserved so a user
    can switch back from a moving TFT and recover the previous fixed setup.
    """
    p = dict(project or {})

    moving = tilting_display_active(p)
    system_saved = bool(p.get("tft_system_enabled", False))
    location_saved = str(p.get("tft_mount_location", "POKRYWKA / LID") or "POKRYWKA / LID")
    lid_location_saved = _looks_like_lid_location(location_saved)

    if "lid_display_enabled" in p:
        lid_display = bool(p.get("lid_display_enabled")) or moving
    else:
        # Old UI-only files may have only the master workflow state.
        lid_display = moving or (system_saved and lid_location_saved)

    # Canonical current key is always materialized.  This makes the next save
    # independent of legacy aliases and prevents exporters from seeing a
    # different mode than the GUI after reopen.
    p["tilting_display_enabled"] = bool(moving)
    p["lid_display_enabled"] = bool(lid_display)

    if moving or lid_display:
        p["tft_system_enabled"] = True
        p["tft_mount_location"] = "POKRYWKA / LID"
        p["tft_lid_type"] = "RUCHOMY / UCHYLNY TFT" if moving else "STAŁY TFT W LID"
    else:
        p["tft_system_enabled"] = system_saved
        p["tft_mount_location"] = location_saved
        if system_saved and lid_location_saved:
            # A current explicit moving=False wins over a stale UI label.
            p["tft_lid_type"] = "STAŁY TFT W LID"
        else:
            p["tft_lid_type"] = str(p.get("tft_lid_type", "STAŁY TFT W LID") or "STAŁY TFT W LID")

    return p


def fixed_display_clamp_active(project: Mapping[str, Any]) -> bool:
    return (
        bool(project.get("lid_display_enabled", False))
        and not tilting_display_active(project)
        and bool(project.get("lid_display_clamp_enabled", False))
    )


def fixed_display_bezel_active(project: Mapping[str, Any]) -> bool:
    return (
        bool(project.get("lid_display_enabled", False))
        and not tilting_display_active(project)
        and bool(project.get("lid_display_bezel_enabled", False))
    )
