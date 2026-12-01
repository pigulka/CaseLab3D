"""Pomocniczy układ etykiet wymiarowych bez nachodzenia na model i inne opisy."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


BBox = tuple[float, float, float, float]


def _norm(box: BBox) -> BBox:
    x1, y1, x2, y2 = box
    return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)


def boxes_intersect(a: BBox, b: BBox, gap: float = 0.0) -> bool:
    ax1, ay1, ax2, ay2 = _norm(a)
    bx1, by1, bx2, by2 = _norm(b)
    return not (ax2 + gap <= bx1 or bx2 + gap <= ax1 or ay2 + gap <= by1 or by2 + gap <= ay1)


@dataclass
class DimensionLayout:
    canvas_w: float
    canvas_h: float
    margin: float = 8.0
    gap: float = 6.0
    occupied: list[BBox] = field(default_factory=list)

    def reserve(self, box: BBox, padding: float = 0.0) -> BBox:
        x1, y1, x2, y2 = _norm(box)
        stored = (x1 - padding, y1 - padding, x2 + padding, y2 + padding)
        self.occupied.append(stored)
        return stored

    def clamp(self, box: BBox) -> BBox:
        x1, y1, x2, y2 = _norm(box)
        w, h = x2 - x1, y2 - y1
        x1 = max(self.margin, min(x1, self.canvas_w - self.margin - w))
        y1 = max(self.margin, min(y1, self.canvas_h - self.margin - h))
        return (x1, y1, x1 + w, y1 + h)

    def is_free(self, box: BBox, *, ignore: Iterable[BBox] = ()) -> bool:
        candidate = self.clamp(box)
        ignored = list(ignore)
        for occupied in self.occupied:
            if occupied in ignored:
                continue
            if boxes_intersect(candidate, occupied, self.gap):
                return False
        return True

    def place_near(
        self,
        model_box: BBox,
        size: tuple[float, float],
        *,
        preferred: tuple[str, ...] = ("right", "bottom", "left", "top"),
        offset: float = 16.0,
        along: float = 0.5,
    ) -> BBox:
        mx1, my1, mx2, my2 = _norm(model_box)
        w, h = size
        along = max(0.0, min(1.0, float(along)))
        candidates: list[BBox] = []
        for side in preferred:
            if side == "right":
                y = my1 + (my2 - my1 - h) * along
                candidates.append((mx2 + offset, y, mx2 + offset + w, y + h))
            elif side == "left":
                y = my1 + (my2 - my1 - h) * along
                candidates.append((mx1 - offset - w, y, mx1 - offset, y + h))
            elif side == "bottom":
                x = mx1 + (mx2 - mx1 - w) * along
                candidates.append((x, my2 + offset, x + w, my2 + offset + h))
            elif side == "top":
                x = mx1 + (mx2 - mx1 - w) * along
                candidates.append((x, my1 - offset - h, x + w, my1 - offset))

        for candidate in candidates:
            candidate = self.clamp(candidate)
            if self.is_free(candidate) and not boxes_intersect(candidate, model_box, self.gap):
                self.reserve(candidate)
                return candidate

        # Awaryjnie przeszukaj krawędzie Canvasu pasami, zamiast kłaść opis na modelu.
        scan_step = max(10.0, min(w, h) / 3.0)
        for y in [self.margin + i * scan_step for i in range(max(1, int((self.canvas_h - h) / scan_step) + 1))]:
            for x in (self.margin, self.canvas_w - self.margin - w):
                candidate = self.clamp((x, y, x + w, y + h))
                if self.is_free(candidate) and not boxes_intersect(candidate, model_box, self.gap):
                    self.reserve(candidate)
                    return candidate

        fallback = self.clamp(candidates[0] if candidates else (self.margin, self.margin, self.margin + w, self.margin + h))
        self.reserve(fallback)
        return fallback


def create_text_box(canvas, x: float, y: float, text: str, *, anchor: str = "center", font=("Segoe UI", 8, "bold"), fill="#0f172a", bg="#ffffff", outline="#bfdbfe", padding=3, tags=()):
    """Rysuje tekst z tłem; zwraca (text_id, bg_id, bbox)."""
    text_id = canvas.create_text(x, y, text=text, anchor=anchor, font=font, fill=fill, tags=tags)
    bbox = canvas.bbox(text_id)
    if not bbox:
        return text_id, None, (x, y, x, y)
    box = (bbox[0] - padding, bbox[1] - padding, bbox[2] + padding, bbox[3] + padding)
    bg_id = canvas.create_rectangle(*box, fill=bg, outline=outline, width=1, tags=tags)
    canvas.tag_lower(bg_id, text_id)
    return text_id, bg_id, box


def create_dimension_line_with_gap(canvas, x1: float, y1: float, x2: float, y2: float, label_box: BBox, *, fill="#1d4ed8", width=1, arrow="both", tags=()):
    """Rysuje linię wymiarową przerwaną pod etykietą, aby tekst nie był przecinany."""
    bx1, by1, bx2, by2 = _norm(label_box)
    if abs(y2 - y1) <= abs(x2 - x1):
        y = (y1 + y2) / 2.0
        left_end = max(min(x1, x2), bx1 - 3)
        right_start = min(max(x1, x2), bx2 + 3)
        if left_end > min(x1, x2):
            canvas.create_line(min(x1, x2), y, left_end, y, fill=fill, width=width, arrow="first" if arrow == "both" else arrow, tags=tags)
        if right_start < max(x1, x2):
            canvas.create_line(right_start, y, max(x1, x2), y, fill=fill, width=width, arrow="last" if arrow == "both" else arrow, tags=tags)
    else:
        x = (x1 + x2) / 2.0
        top_end = max(min(y1, y2), by1 - 3)
        bottom_start = min(max(y1, y2), by2 + 3)
        if top_end > min(y1, y2):
            canvas.create_line(x, min(y1, y2), x, top_end, fill=fill, width=width, arrow="first" if arrow == "both" else arrow, tags=tags)
        if bottom_start < max(y1, y2):
            canvas.create_line(x, bottom_start, x, max(y1, y2), fill=fill, width=width, arrow="last" if arrow == "both" else arrow, tags=tags)
