"""Wspólne etykiety i subtelne warstwy zaznaczenia/hover."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D


def selection_label(kind, data, app=None):
    kind = str(kind or "").strip().lower()
    data = data or {}
    if kind == "hole":
        idx = data.get("index")
        item = None
        try:
            if app is not None and idx is not None:
                item = app.holes[int(idx)]
        except Exception:
            item = None
        item = item or data
        name = str(item.get("name") or item.get("preset_name") or item.get("shape") or "Otwór").strip()
        wall = str(item.get("wall", "")).replace("_", " ").upper()
        return f"{name} {wall}".strip()
    if kind == "text":
        idx = data.get("index")
        try:
            item = app.text_items[int(idx)] if app is not None and idx is not None else data
        except Exception:
            item = data
        text = str(item.get("text", "Tekst")).strip()
        wall = str(item.get("wall", "")).replace("_", " ").upper()
        return f"Tekst: {text[:24]} {wall}".strip()
    if kind == "pcb_board": return "PCB"
    if kind == "pcb_clip": return f"PCB clip {data.get('clip_id', '')}".strip()
    if kind == "panel": return f"Panel {str(data.get('side','')).upper()}".strip()
    if kind == "post": return f"Słupek {str(data.get('post_id', data.get('corner',''))).upper()}".strip()
    if kind == "display":
        target = str(data.get("target", "display")).lower()
        return {"window":"Okno wyświetlacza", "bezel":"Ramka wyświetlacza", "posts":"Słupki wyświetlacza"}.get(target, "Wyświetlacz LID")
    if kind == "lid_area": return "LID"
    if kind == "body_area": return "BODY"
    labels={"preview_view":"Widok", "wall":"Ściana"}
    return labels.get(kind, kind.replace("_", " ").title() or "Element")


def draw_label(canvas, x, y, text, *, color="#1677c8", tag="selection_overlay"):
    tid=canvas.create_text(x, y, text=text, anchor="sw", font=("Segoe UI",7), fill=color, tags=(tag,))
    try:
        bb=canvas.bbox(tid)
        if bb:
            bg=canvas.create_rectangle(bb[0]-3,bb[1]-1,bb[2]+3,bb[3]+1, outline="#dbeafe", fill="#ffffff", tags=(tag,))
            canvas.tag_lower(bg,tid)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return tid
