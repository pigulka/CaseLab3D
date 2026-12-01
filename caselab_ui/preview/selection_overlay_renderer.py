"""Subtelna warstwa wizualnego wyróżnienia zaznaczonych elementów."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from typing import Any, Iterable, Tuple
from caselab_ui.preview.selection_visuals import draw_label, selection_label
BBox = Tuple[float,float,float,float]

class SelectionOverlayRenderer:
    SELECTION_COLOR="#1677c8"
    GROUP_COLOR="#5b6ee1"
    def __init__(self, canvas:Any, app:Any=None)->None:
        self.canvas=canvas; self.app=app; self._selected_bboxes=[]; self._single_label_drawn=False
    @property
    def selected_bboxes(self): return tuple(self._selected_bboxes)
    def _flag(self,name,default=True):
        try: return bool(getattr(self.app,name).get())
        except Exception: return default
    def _draw_corner_ticks(self,x1,y1,x2,y2):
        if not self._flag("preview_selection_corners_enabled_var",True): return
        length=5.0; color=self.SELECTION_COLOR; thickness=1.2
        for ax,ay,sx,sy in ((x1,y1,1,1),(x2,y1,-1,1),(x1,y2,1,-1),(x2,y2,-1,-1)):
            hx2=ax+sx*length; vy2=ay+sy*length
            self.canvas.create_rectangle(min(ax,hx2),ay-thickness/2,max(ax,hx2),ay+thickness/2,outline="",fill=color,tags=("selection_overlay",))
            self.canvas.create_rectangle(ax-thickness/2,min(ay,vy2),ax+thickness/2,max(ay,vy2),outline="",fill=color,tags=("selection_overlay",))
    def _draw_single_label(self,x1,y1):
        if self._single_label_drawn or not self._flag("preview_selection_label_enabled_var",True): return
        try:
            selected=self.app.get_current_preview_selection() if self.app else None
            if selected:
                text=selection_label(selected.get("kind"),selected.get("data",{}),self.app)
                if text: draw_label(self.canvas,x1+2,y1-3,text,color=self.SELECTION_COLOR)
                self._single_label_drawn=True
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    def draw(self,bbox:Iterable[float])->None:
        try:
            x1,y1,x2,y2=(float(v) for v in bbox); x1,x2=sorted((x1,x2)); y1,y2=sorted((y1,y2))
            pad=3.0; ox1,oy1,ox2,oy2=x1-pad,y1-pad,x2+pad,y2+pad
            if self._flag("preview_selection_outline_enabled_var",True):
                self.canvas.create_rectangle(ox1,oy1,ox2,oy2,outline=self.SELECTION_COLOR,width=1,dash=(3,3),tags=("selection_overlay",))
            self._draw_corner_ticks(ox1,oy1,ox2,oy2)
            self._selected_bboxes.append((x1,y1,x2,y2))
            if len(self._selected_bboxes)==1: self._draw_single_label(ox1,oy1)
            self._draw_group_bounds_if_needed()
        except Exception: return
    def _draw_group_bounds_if_needed(self):
        if len(self._selected_bboxes)<2:return
        self.canvas.delete("multi_group_bounds")
        gx1=min(v[0] for v in self._selected_bboxes)-7; gy1=min(v[1] for v in self._selected_bboxes)-7
        gx2=max(v[2] for v in self._selected_bboxes)+7; gy2=max(v[3] for v in self._selected_bboxes)+7
        if self._flag("preview_selection_outline_enabled_var",True):
            self.canvas.create_rectangle(gx1,gy1,gx2,gy2,outline=self.GROUP_COLOR,width=1,dash=(5,4),tags=("multi_group_bounds",))
        if self._flag("preview_selection_label_enabled_var",True):
            draw_label(self.canvas,gx1+4,gy1-3,f"Grupa: {len(self._selected_bboxes)}",color=self.GROUP_COLOR,tag="multi_group_bounds")
