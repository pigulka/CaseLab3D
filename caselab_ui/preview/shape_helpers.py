"""Czyste prymitywy geometryczne używane przez podgląd 2D CaseLab 3D."""
from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from typing import TypeAlias

Transform: TypeAlias = Callable[[float], float]
Point: TypeAlias = tuple[float, float]

def rounded_rect_points(x: float, y: float, w: float, h: float, r: float, *, sx: Transform, sy: Transform, steps: int = 6) -> list[float]:
    """Zwraca punkty Canvas zaokrąglonego prostokąta wyśrodkowanego w ``x, y``."""
    steps = max(1, int(steps))
    r = max(0.0, min(float(r), min(float(w), float(h)) / 2.0 - 0.01))
    if r <= 0:
        return [sx(x-w/2), sy(y-h/2), sx(x+w/2), sy(y-h/2), sx(x+w/2), sy(y+h/2), sx(x-w/2), sy(y+h/2)]
    centers = [(x+w/2-r,y-h/2+r,-90,0),(x+w/2-r,y+h/2-r,0,90),(x-w/2+r,y+h/2-r,90,180),(x-w/2+r,y-h/2+r,180,270)]
    pts: list[float] = []
    for cx, cy, a0, a1 in centers:
        for i in range(steps+1):
            a=math.radians(a0+(a1-a0)*i/steps)
            pts.extend([sx(cx+r*math.cos(a)), sy(cy+r*math.sin(a))])
    return pts

def chamfer_rect_points(x: float, y: float, w: float, h: float, r: float, *, sx: Transform, sy: Transform) -> list[float]:
    """Zwraca punkty Canvas prostokąta z fazowanymi narożnikami."""
    r=max(0.0,min(float(r),min(float(w),float(h))/2.0-0.01))
    return [sx(x-w/2+r),sy(y-h/2),sx(x+w/2-r),sy(y-h/2),sx(x+w/2),sy(y-h/2+r),sx(x+w/2),sy(y+h/2-r),sx(x+w/2-r),sy(y+h/2),sx(x-w/2+r),sy(y+h/2),sx(x-w/2),sy(y+h/2-r),sx(x-w/2),sy(y-h/2+r)]

def poly_points_from_mm(points: Iterable[Point], *, sx: Transform, sy: Transform) -> list[float]:
    out: list[float] = []
    for px, py in points: out.extend([sx(px), sy(py)])
    return out

def rect_poly_points(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)]

def trapezoid_points(x: float, y: float, top_w: float, bottom_w: float, h: float) -> list[Point]:
    return [(x-bottom_w/2,y-h/2),(x+bottom_w/2,y-h/2),(x+top_w/2,y+h/2),(x-top_w/2,y+h/2)]

def usb_b_points(x: float, y: float, w: float, h: float) -> list[Point]:
    cut=min(w,h)*0.22
    return [(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2-cut),(x+w/2-cut,y+h/2),(x-w/2+cut,y+h/2),(x-w/2,y+h/2-cut)]
