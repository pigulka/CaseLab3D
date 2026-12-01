# -*- coding: utf-8 -*-
"""FIX278W1360 — kalibracja tolerancji i centrum napraw projektu.

Moduł wydziela kupony testowe, profile kalibracji, raporty tolerancji oraz
centrum bezpiecznych poprawek bez zmiany publicznego API CaseLabApp.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import copy
import csv
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import subprocess
import tempfile
import threading
import time
import traceback
import webbrowser
from datetime import datetime, timedelta
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from html import escape as html_escape
from caselab_runtime.app_port import app_symbols
(
    APP_VERSION_LABEL,
) = app_symbols(
    __name__,
    "APP_VERSION_LABEL",
)


class CalibrationControlCenterController:
    """Obsługuje kalibrację wydruku i centrum bezpiecznych poprawek."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)
        self._bind_required_app_globals()

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _bind_required_app_globals(self):
        """Wiąże helpery i stałe aplikacji (R9.11C: jawne app_symbols)."""
        from caselab_runtime.app_port import ensure_app_symbols_bound

        ensure_app_symbols_bound(self.app)

    def _coupon_selected_holes(self):
        """Zwraca zaznaczony otwór albo całą jego grupę do testu otworów."""
        indices = self.get_selected_hole_indices()
        if not indices:
            return []
        first = self.holes[indices[0]]
        group_id = str(first.get("group_id", "") or "").strip()
        if group_id:
            return [dict(h) for h in self.holes if str(h.get("group_id", "") or "").strip() == group_id and h.get("enabled", True) is not False]
        return [dict(self.holes[i]) for i in indices if 0 <= i < len(self.holes) and self.holes[i].get("enabled", True) is not False]

    def _coupon_item_xy(self, item):
        wall = str(item.get("wall", "front") or "front").strip().lower()
        x = float(item.get("x", 0) or 0)
        y = float(item.get("y", 0) or 0)
        z = float(item.get("z", 0) or 0)
        if wall in ("front", "front_inside", "back", "back_inside", "panel_front", "panel_back"):
            return x, z
        if wall in ("left", "left_inside", "right", "right_inside"):
            return y, z
        return x, y

    def _coupon_shape_scad(self, shape_type, w, h, radius):
        st = str(shape_type or "rect").strip().lower()
        w = max(float(w), 0.1); h = max(float(h), 0.1); radius = max(float(radius), 0.0)
        if st == "circle":
            return f"circle(d={max(w, h):.5f}, $fn=64);"
        if st == "ellipse":
            return f"scale([{w/2:.5f},{h/2:.5f}]) circle(r=1, $fn=64);"
        if st == "hexagon":
            return f"circle(d={max(w,h):.5f}, $fn=6);"
        if st in ("rounded", "rounded rect", "rounded_rect", "slot"):
            rr = min(max(radius, 0.01), w/2, h/2)
            return f"offset(r={rr:.5f}) square([{max(w-2*rr,0.01):.5f},{max(h-2*rr,0.01):.5f}], center=true);"
        if st == "cross":
            arm = max(min(w, h) * 0.34, 0.5)
            return f"union(){{square([{w:.5f},{arm:.5f}],center=true); square([{arm:.5f},{h:.5f}],center=true);}}"
        return f"square([{w:.5f},{h:.5f}], center=true);"

    def build_selected_feature_coupon_scad(self, items, plate_th=3.0, margin=6.0, variants=3, clearance_step=0.15, spacing=8.0, test_mode="otwory", pin_h=5.0, center_offset=0.0):
        """Buduje test otworów, trzpieni albo par otwór–trzpień dla zaznaczonego elementu/grupy."""
        if not items:
            raise ValueError("Brak elementów do testu otworów.")
        mode = str(test_mode or "otwory").strip().lower()
        if mode not in ("otwory", "trzpienie", "pasowanie"):
            mode = "otwory"
        pin_h = max(float(pin_h), 0.4)
        coords=[]
        for it in items:
            px, py = self._coupon_item_xy(it)
            w=max(float(it.get("w",5) or 5),0.1); h=max(float(it.get("h",w) or w),0.1)
            coords.append((px,py,w,h))
        minx=min(x-w/2 for x,y,w,h in coords); maxx=max(x+w/2 for x,y,w,h in coords)
        miny=min(y-h/2 for x,y,w,h in coords); maxy=max(y+h/2 for x,y,w,h in coords)
        cx=(minx+maxx)/2; cy=(miny+maxy)/2
        feature_w=maxx-minx; feature_h=maxy-miny
        sub_w=max(feature_w+2*margin,18.0); label_band=6.0; cell_h=max(feature_h+2*margin,18.0)+label_band
        pair_gap=max(spacing/2.0,4.0)
        cell_w=(2*sub_w+pair_gap) if mode=="pasowanie" else sub_w
        variants=max(1,min(int(variants),7))
        total_w=variants*cell_w+(variants-1)*spacing
        title={"otwory":"test otworów", "trzpienie":"test trzpieni", "pasowanie":"test pasowania otwór–trzpień"}[mode]
        lines=[f"// CaseLab 3D FIX276F — {title}", "$fn=64;", ""]
        mid=(variants-1)/2

        def append_plate_with_cuts(center_x, delta):
            lines.append("difference(){")
            lines.append(f"  translate([{center_x:.5f},0,{plate_th/2:.5f}]) cube([{sub_w:.5f},{cell_h:.5f},{plate_th:.5f}],center=true);")
            for it in items:
                item_mode=str(it.get("feature_mode",it.get("mode","cut")) or "cut").strip().lower()
                if item_mode not in ("cut","recess"):
                    continue
                px,py=self._coupon_item_xy(it); px-=cx; py-=cy
                w=max(float(it.get("w",5) or 5)+delta,0.2)
                h=max(float(it.get("h",it.get("w",5)) or 5)+delta,0.2)
                r=max(float(it.get("radius",0) or 0)+delta/2,0.0)
                depth=max(float(it.get("depth",it.get("feature_depth",1.0)) or 1.0),0.1)
                shape=self._coupon_shape_scad(it.get("type","rect"),w,h,r)
                if item_mode=="recess":
                    cut_h=min(depth,plate_th)+0.04; z0=plate_th-cut_h+0.02
                else:
                    cut_h=plate_th+0.4; z0=-0.2
                lines.append(f"  translate([{center_x+px:.5f},{py:.5f},{z0:.5f}]) linear_extrude(height={cut_h:.5f}) {shape}")
            lines.append("}")
            # Zachowaj dodatnie części grupy, np. podpory/ramki.
            for it in items:
                item_mode=str(it.get("feature_mode",it.get("mode","cut")) or "cut").strip().lower()
                if item_mode not in ("raised","add","boss"):
                    continue
                px,py=self._coupon_item_xy(it); px-=cx; py-=cy
                w=max(float(it.get("w",5) or 5),0.2); h=max(float(it.get("h",w) or w),0.2)
                r=max(float(it.get("radius",0) or 0),0.0); depth=max(float(it.get("depth",1.0) or 1.0),0.1)
                shape=self._coupon_shape_scad(it.get("type","rect"),w,h,r)
                lines.append(f"translate([{center_x+px:.5f},{py:.5f},{plate_th:.5f}]) linear_extrude(height={depth:.5f}) {shape}")

        def append_plate_with_pins(center_x, delta):
            lines.append(f"translate([{center_x:.5f},0,{plate_th/2:.5f}]) cube([{sub_w:.5f},{cell_h:.5f},{plate_th:.5f}],center=true);")
            # Otwory i wgłębienia zamieniamy na dodatnie trzpienie o tych samych kształtach.
            for it in items:
                item_mode=str(it.get("feature_mode",it.get("mode","cut")) or "cut").strip().lower()
                if item_mode not in ("cut","recess","raised","add","boss"):
                    continue
                px,py=self._coupon_item_xy(it); px-=cx; py-=cy
                base_w=max(float(it.get("w",5) or 5),0.2)
                base_h=max(float(it.get("h",base_w) or base_w),0.2)
                w=max(base_w+delta,0.2); h=max(base_h+delta,0.2)
                r=max(float(it.get("radius",0) or 0)+delta/2,0.0)
                height=pin_h if item_mode in ("cut","recess") else max(float(it.get("depth",pin_h) or pin_h),0.1)
                shape=self._coupon_shape_scad(it.get("type","rect"),w,h,r)
                lines.append(f"translate([{center_x+px:.5f},{py:.5f},{plate_th:.5f}]) linear_extrude(height={height:.5f}) {shape}")

        for vi in range(variants):
            delta=float(center_offset)+(vi-mid)*float(clearance_step)
            ox=-total_w/2+cell_w/2+vi*(cell_w+spacing)
            lines.append(f"// wariant {vi+1}: korekta/luz {delta:+.3f} mm")
            if mode=="otwory":
                append_plate_with_cuts(ox, delta)
            elif mode=="trzpienie":
                append_plate_with_pins(ox, delta)
            else:
                hole_x=ox-(sub_w+pair_gap)/2
                pin_x=ox+(sub_w+pair_gap)/2
                # W trybie pasowania trzpień pozostaje nominalny, zmienia się otwór.
                append_plate_with_cuts(hole_x, delta)
                append_plate_with_pins(pin_x, 0.0)
                lines.append(f"translate([{hole_x:.5f},{-cell_h/2+2.0:.5f},{plate_th:.5f}]) linear_extrude(height=0.35) text(\"OTWÓR\",size=2.0,halign=\"center\",valign=\"center\");")
                lines.append(f"translate([{pin_x:.5f},{-cell_h/2+2.0:.5f},{plate_th:.5f}]) linear_extrude(height=0.35) text(\"TRZPIEŃ\",size=2.0,halign=\"center\",valign=\"center\");")
            label=f"{delta:+.2f}"
            # FIX276F: w trybie pasowania zmieniany jest wyłącznie otwór,
            # dlatego wartość korekty umieszczamy na płytce OTWÓR, a nie
            # pośrodku całej pary (co wizualnie wypychało napis w prawo).
            label_x = hole_x if mode == "pasowanie" else ox
            lines.append(f"translate([{label_x:.5f},{cell_h/2-label_band/2:.5f},{plate_th:.5f}]) linear_extrude(height=0.35) text(\"{label}\",size=2.2,halign=\"center\",valign=\"center\");")
            lines.append("")
        return "\n".join(lines)

    def build_screw_thread_test_scad(self, plate_th=6.0, variants=3, step=0.15, spacing=7.0, center_offset=0.0):
        """Buduje uniwersalną płytkę próbną M2/M2.5/M3/M4.

        Dla każdego rozmiaru powstają warianty otworu pod wkręt w plastik,
        otwór przelotowy oraz pogłębienie walcowe pod łeb. Wartości są
        punktami startowymi do testu FDM, nie normą wykonawczą.
        """
        plate_th=max(float(plate_th),2.0)
        variants=max(1,min(int(variants),7))
        step=max(float(step),0.0)
        spacing=max(float(spacing),2.0)
        specs=[
            ("M2",1.60,2.20,4.00),
            ("M2.5",2.00,2.70,4.80),
            ("M3",2.50,3.20,5.80),
            ("M4",3.30,4.30,7.50),
        ]
        cell_w=18.0
        row_h=24.0
        side_margin=8.0
        total_w=side_margin*2 + variants*cell_w + (variants-1)*spacing
        total_h=side_margin*2 + len(specs)*row_h
        mid=(variants-1)/2
        lines=["// CaseLab 3D FIX276D — test wkrętów i otworów pod gwint", "$fn=64;", ""]
        lines.append("difference(){")
        lines.append(f"  translate([0,0,{plate_th/2:.4f}]) cube([{total_w:.4f},{total_h:.4f},{plate_th:.4f}],center=true);")
        for ri,(name,pilot,through,head) in enumerate(specs):
            y=total_h/2-side_margin-row_h/2-ri*row_h
            for vi in range(variants):
                delta=float(center_offset)+(vi-mid)*step
                x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
                pd=max(pilot+delta,0.5)
                # Otwór pilotujący pod wkręt w plastik.
                lines.append(f"  translate([{x-4.8:.4f},{y:.4f},-0.2]) cylinder(d={pd:.4f},h={plate_th+0.4:.4f});")
                # Otwór przelotowy.
                lines.append(f"  translate([{x:.4f},{y:.4f},-0.2]) cylinder(d={through:.4f},h={plate_th+0.4:.4f});")
                # Otwór z pogłębieniem walcowym od góry.
                lines.append(f"  translate([{x+4.8:.4f},{y:.4f},-0.2]) cylinder(d={through:.4f},h={plate_th+0.4:.4f});")
                cb_depth=min(max(2.0,plate_th*0.38),plate_th-0.5)
                lines.append(f"  translate([{x+4.8:.4f},{y:.4f},{plate_th-cb_depth:.4f}]) cylinder(d={head:.4f},h={cb_depth+0.3:.4f});")
        lines.append("}")
        # Etykiety wypukłe.
        for ri,(name,pilot,through,head) in enumerate(specs):
            y=total_h/2-side_margin-row_h/2-ri*row_h
            lines.append(f'translate([{-total_w/2+3.0:.4f},{y:.4f},{plate_th:.4f}]) linear_extrude(height=0.4) text("{name}",size=2.4,halign="center",valign="center");')
            for vi in range(variants):
                delta=float(center_offset)+(vi-mid)*step
                x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
                lines.append(f'translate([{x:.4f},{y+8.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.35) text("{delta:+.2f}",size=1.8,halign="center",valign="center");')
        lines.append(f'translate([0,{-total_h/2+3.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.4) text("PILOT  PRZELOT  ŁEB",size=2.2,halign="center",valign="center");')
        return "\n".join(lines)


    def build_snap_fit_test_scad(self, variants=5, clearance_step=0.15, plate_th=3.0, spacing=8.0, tongue_th=1.8, tongue_len=18.0, hook_h=1.2, center_offset=0.0):
        """Buduje osobny zestaw testowy zatrzasków wspornikowych.

        Każdy wariant zawiera język sprężysty z hakiem oraz osobne gniazdo
        o zmiennym luzie. Model służy wyłącznie do doboru tolerancji FDM.
        """
        variants=max(1,min(int(variants),7))
        clearance_step=max(float(clearance_step),0.0)
        plate_th=max(float(plate_th),1.2)
        spacing=max(float(spacing),3.0)
        tongue_th=max(float(tongue_th),0.8)
        tongue_len=max(float(tongue_len),8.0)
        hook_h=max(float(hook_h),0.5)
        tongue_w=8.0
        base_len=10.0
        receiver_len=12.0
        cell_w=tongue_len+base_len+receiver_len+12.0
        cell_h=24.0
        total_w=variants*cell_w+(variants-1)*spacing
        mid=(variants-1)/2
        lines=["// CaseLab 3D FIX276L — test tolerancji zatrzasków", "$fn=48;", ""]
        for i in range(variants):
            clr=(i-mid)*clearance_step
            ox=-total_w/2+cell_w/2+i*(cell_w+spacing)
            # Podstawa języka.
            lines.append(f"translate([{ox-cell_w/2+base_len/2+2:.4f},0,{plate_th/2:.4f}]) cube([{base_len:.4f},{cell_h:.4f},{plate_th:.4f}],center=true);")
            # Język wspornikowy.
            tongue_x=ox-cell_w/2+base_len+2+tongue_len/2
            lines.append(f"translate([{tongue_x:.4f},0,{plate_th+tongue_th/2:.4f}]) cube([{tongue_len:.4f},{tongue_w:.4f},{tongue_th:.4f}],center=true);")
            # Hak na końcu języka.
            hook_x=ox-cell_w/2+base_len+2+tongue_len-1.5
            lines.append(f"translate([{hook_x:.4f},0,{plate_th+tongue_th+hook_h/2:.4f}]) cube([3.0,{tongue_w:.4f},{hook_h:.4f}],center=true);")
            # Gniazdo odbiorcze z luzem zmiennym.
            recv_x=ox+cell_w/2-receiver_len/2-2
            slot_w=tongue_w+2*max(clr,0.0)+0.2
            slot_h=tongue_th+hook_h+max(clr,0.0)+0.4
            lines.append("difference(){")
            lines.append(f"  translate([{recv_x:.4f},0,{(plate_th+slot_h)/2:.4f}]) cube([{receiver_len:.4f},{slot_w+4.0:.4f},{plate_th+slot_h:.4f}],center=true);")
            lines.append(f"  translate([{recv_x:.4f},0,{plate_th+slot_h/2:.4f}]) cube([{receiver_len+0.4:.4f},{slot_w:.4f},{slot_h+0.3:.4f}],center=true);")
            lines.append("}")
            label=f"{clr:+.2f}"
            # FIX276L: podpis wariantu musi leżeć na rzeczywistej podstawie,
            # a nie w pustej przestrzeni pomiędzy językiem i gniazdem.
            label_x=ox-cell_w/2+base_len/2+2
            label_y=cell_h/2-3.2
            lines.append(f"translate([{label_x:.4f},{label_y:.4f},{plate_th:.4f}]) linear_extrude(height=0.35) text(\"{label}\",size=1.65,halign=\"center\",valign=\"center\");")
            lines.append("")
        return "\n".join(lines)


    def build_heat_set_insert_test_scad(self, plate_th=8.0, variants=5, step=0.15, spacing=8.0, center_offset=0.0):
        """Buduje płytkę testową pod wkładki gwintowane na gorąco M2–M4.

        Dla każdego rozmiaru generuje kilka wariantów średnicy otworu.
        Głębokość otworu jest dopasowana do typowej długości wkładki, ale
        pozostaje punktem startowym do testu z konkretnym modelem wkładki.
        """
        plate_th=max(float(plate_th),4.0)
        variants=max(1,min(int(variants),7))
        step=max(float(step),0.0)
        spacing=max(float(spacing),2.0)
        specs=[
            ("M2",3.20,4.0),
            ("M2.5",3.80,4.5),
            ("M3",4.60,5.0),
            ("M4",5.60,6.0),
        ]
        cell_w=18.0
        row_h=22.0
        side_margin=9.0
        total_w=side_margin*2 + variants*cell_w + (variants-1)*spacing
        total_h=side_margin*2 + len(specs)*row_h
        mid=(variants-1)/2
        lines=["// CaseLab 3D FIX276H — test wkładek gwintowanych na gorąco", "$fn=64;", ""]
        lines.append("difference(){")
        lines.append(f"  translate([0,0,{plate_th/2:.4f}]) cube([{total_w:.4f},{total_h:.4f},{plate_th:.4f}],center=true);")
        for ri,(name,nominal_d,insert_len) in enumerate(specs):
            y=total_h/2-side_margin-row_h/2-ri*row_h
            depth=min(max(insert_len+0.4,2.0),plate_th-0.5)
            for vi in range(variants):
                delta=float(center_offset)+(vi-mid)*step
                x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
                d=max(nominal_d+delta,0.6)
                # Otwór ślepy od góry z lekkim stożkowym wejściem.
                lines.append(f"  translate([{x:.4f},{y:.4f},{plate_th-depth:.4f}]) cylinder(d={d:.4f},h={depth+0.25:.4f});")
                lines.append(f"  translate([{x:.4f},{y:.4f},{plate_th-0.8:.4f}]) cylinder(d1={d+0.5:.4f},d2={d:.4f},h=0.9);")
        lines.append("}")
        for ri,(name,nominal_d,insert_len) in enumerate(specs):
            y=total_h/2-side_margin-row_h/2-ri*row_h
            lines.append(f'translate([{-total_w/2+3.5:.4f},{y:.4f},{plate_th:.4f}]) linear_extrude(height=0.4) text("{name}",size=2.4,halign="center",valign="center");')
            for vi in range(variants):
                delta=float(center_offset)+(vi-mid)*step
                x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
                actual=nominal_d+delta
                lines.append(f'translate([{x:.4f},{y+7.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.35) text("{actual:.2f}",size=1.8,halign="center",valign="center");')
        lines.append(f'translate([0,{-total_h/2+3.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.4) text("WKŁADKI HEAT-SET — ŚREDNICA OTWORU [mm]",size=2.0,halign="center",valign="center");')
        return "\n".join(lines)

    def build_hex_nut_pocket_test_scad(self, plate_th=6.0, variants=5, step=0.15, spacing=8.0, center_offset=0.0):
        """Buduje płytkę testową gniazd pod nakrętki sześciokątne M2–M4.

        Dla każdego rozmiaru generuje kilka wariantów luzu względem nominalnego
        wymiaru nakrętki między płaskimi ściankami. Każde gniazdo ma centralny
        otwór przelotowy pod śrubę i ślepą kieszeń sześciokątną od góry.
        """
        plate_th=max(float(plate_th),4.0)
        variants=max(1,min(int(variants),7))
        step=max(float(step),0.0)
        spacing=max(float(spacing),2.0)
        specs=[
            ("M2",4.00,2.0,2.2),
            ("M2.5",5.00,2.2,2.7),
            ("M3",5.50,2.5,3.2),
            ("M4",7.00,3.2,4.3),
        ]
        cell_w=18.0
        row_h=24.0
        side_margin=10.0
        total_w=side_margin*2 + variants*cell_w + (variants-1)*spacing
        total_h=side_margin*2 + len(specs)*row_h
        mid=(variants-1)/2
        lines=["// CaseLab 3D FIX276K — test kieszeni pod nakrętki sześciokątne", "$fn=64;", ""]
        lines.append("module hex_prism(af,h){ cylinder(d=af/cos(30),h=h,$fn=6); }")
        lines.append("difference(){")
        lines.append(f"  translate([0,0,{plate_th/2:.4f}]) cube([{total_w:.4f},{total_h:.4f},{plate_th:.4f}],center=true);")
        for ri,(name,af_nom,depth,hole_d) in enumerate(specs):
            y=total_h/2-side_margin-row_h/2-ri*row_h
            pocket_depth=min(max(depth+0.35,1.5),plate_th-0.5)
            for vi in range(variants):
                delta=float(center_offset)+(vi-mid)*step
                x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
                af=max(af_nom+delta,1.0)
                lines.append(f"  translate([{x:.4f},{y:.4f},{plate_th-pocket_depth:.4f}]) hex_prism({af:.4f},{pocket_depth+0.25:.4f});")
                lines.append(f"  translate([{x:.4f},{y:.4f},-0.1]) cylinder(d={hole_d:.4f},h={plate_th+0.2:.4f});")
                # Delikatna faza wejściowa kieszeni.
                lines.append(f"  translate([{x:.4f},{y:.4f},{plate_th-0.55:.4f}]) cylinder(d1={(af/math.cos(math.radians(30)))+0.45:.4f},d2={(af/math.cos(math.radians(30))):.4f},h=0.6,$fn=6);")
        lines.append("}")
        for ri,(name,af_nom,depth,hole_d) in enumerate(specs):
            y=total_h/2-side_margin-row_h/2-ri*row_h
            lines.append(f'translate([{-total_w/2+4.0:.4f},{y:.4f},{plate_th:.4f}]) linear_extrude(height=0.4) text("{name}",size=2.4,halign="center",valign="center");')
            for vi in range(variants):
                delta=float(center_offset)+(vi-mid)*step
                x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
                actual=af_nom+delta
                lines.append(f'translate([{x:.4f},{y+8.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.35) text("{actual:.2f}",size=1.8,halign="center",valign="center");')
        lines.append(f'translate([0,{-total_h/2+3.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.4) text("NAKRĘTKI HEX — WYMIAR MIĘDZY PŁASKIMI [mm]",size=1.9,halign="center",valign="center");')
        return "\n".join(lines)


    def build_press_fit_pin_test_scad(self, plate_th=4.0, variants=5, step=0.15, spacing=8.0, center_offset=0.0):
        """Buduje test wciskanych kołków i gniazd rozporowych.

        Każdy wariant zawiera parę: otwór w płytce oraz osobny kołek z lekkim
        nacięciem sprężystym. Zmienia się średnica kołka względem nominalnego
        otworu, dzięki czemu można dobrać rzeczywisty wcisk dla materiału FDM.
        """
        plate_th=max(float(plate_th),3.0)
        variants=max(1,min(int(variants),7))
        step=max(float(step),0.0)
        spacing=max(float(spacing),2.0)
        hole_d=4.0
        pin_h=8.0
        pin_base_d=7.0
        cell_w=26.0
        side_margin=8.0
        total_w=side_margin*2 + variants*cell_w + (variants-1)*spacing
        total_h=34.0
        mid=(variants-1)/2
        lines=["// CaseLab 3D FIX276K — test kołków wciskanych", "$fn=64;", ""]
        lines.append("module split_pin(d=4,h=8){")
        lines.append("  difference(){")
        lines.append("    union(){ cylinder(d=d,h=h); cylinder(d1=d+0.7,d2=d,h=1.2); }")
        lines.append("    translate([-0.45,-d,2.0]) cube([0.9,2*d,h+1]);")
        lines.append("  }")
        lines.append("}")
        lines.append("difference(){")
        lines.append(f"  translate([0,0,{plate_th/2:.4f}]) cube([{total_w:.4f},{total_h:.4f},{plate_th:.4f}],center=true);")
        for vi in range(variants):
            x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
            lines.append(f"  translate([{x-5.5:.4f},0,-0.1]) cylinder(d={hole_d:.4f},h={plate_th+0.2:.4f});")
            lines.append(f"  translate([{x-5.5:.4f},0,{plate_th-0.7:.4f}]) cylinder(d1={hole_d+0.7:.4f},d2={hole_d:.4f},h=0.8);")
        lines.append("}")
        for vi in range(variants):
            delta=float(center_offset)+(vi-mid)*step
            x=-total_w/2+side_margin+cell_w/2+vi*(cell_w+spacing)
            pin_d=max(hole_d+delta,1.0)
            lines.append(f"translate([{x+5.5:.4f},0,{plate_th:.4f}]) cylinder(d={pin_base_d:.4f},h=1.4);")
            lines.append(f"translate([{x+5.5:.4f},0,{plate_th+1.4:.4f}]) split_pin({pin_d:.4f},{pin_h:.4f});")
            lines.append(f'translate([{x:.4f},{total_h/2-3.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.35) text("{delta:+.2f}",size=1.8,halign="center",valign="center");')
        lines.append(f'translate([0,{-total_h/2+3.0:.4f},{plate_th:.4f}]) linear_extrude(height=0.4) text("KOŁKI WCISKANE — OTWÓR 4.00 mm",size=2.0,halign="center",valign="center");')
        return "\n".join(lines)

    def get_calibration_profiles(self):
        """Zwraca wbudowane i zapisane profile kalibracji."""
        builtins = {
            "Dokładny / PLA": {"step": 0.10, "hole": 0.00, "fit": 0.00, "snap": 0.00, "insert": 0.00, "nut": 0.00, "pin": 0.00},
            "Uniwersalny / PETG": {"step": 0.15, "hole": 0.00, "fit": 0.00, "snap": 0.00, "insert": 0.00, "nut": 0.00, "pin": 0.00},
            "Luźny / ABS-ASA": {"step": 0.20, "hole": 0.00, "fit": 0.00, "snap": 0.00, "insert": 0.00, "nut": 0.00, "pin": 0.00},
        }
        custom = {}
        try:
            raw = (self.app_config or {}).get("calibration_profiles", {})
            if isinstance(raw, dict):
                for name, data in raw.items():
                    if isinstance(data, dict) and str(name).strip():
                        custom[str(name)] = {
                            key: float(data.get(key, builtins["Uniwersalny / PETG"].get(key, 0.0)))
                            for key in ("step", "hole", "fit", "snap", "insert", "nut", "pin")
                        }
        except Exception:
            custom = {}
        result = dict(builtins)
        result.update(custom)
        return result

    def calibration_offset_key_for_mode(self, mode_label):
        label = str(mode_label or "").lower()
        if "zatrzask" in label: return "snap"
        if "wkład" in label or "wklad" in label: return "insert"
        if "nakr" in label: return "nut"
        if "koł" in label or "kol" in label or "trzpie" in label: return "pin"
        if "pasowanie" in label: return "fit"
        return "hole"

    def open_calibration_profile_manager(self, parent=None, on_saved=None):
        """Edytor profili korekt dla drukarki, dyszy i materiału."""
        profiles = self.get_calibration_profiles()
        builtin_names = {"Dokładny / PLA", "Uniwersalny / PETG", "Luźny / ABS-ASA"}
        win = tk.Toplevel(parent or self)
        win.title("Profile kalibracji drukarki i materiału")
        win.transient(parent or self)
        win.grab_set()
        body = ttk.Frame(win, padding=12); body.pack(fill="both", expand=True)
        name_var = tk.StringVar(value="Mój profil PETG")
        vars = {k: tk.StringVar(value="0.00") for k in ("hole","fit","snap","insert","nut","pin")}
        vars["step"] = tk.StringVar(value="0.15")
        ttk.Label(body, text="Profil").grid(row=0,column=0,sticky="w",padx=(0,8),pady=3)
        combo = ttk.Combobox(body, textvariable=name_var, values=tuple(profiles.keys()), width=30)
        combo.grid(row=0,column=1,columnspan=2,sticky="ew",pady=3)
        labels = [
            ("Krok wariantów [mm]", "step"),
            ("Korekta otworów [mm]", "hole"),
            ("Korekta pasowania [mm]", "fit"),
            ("Korekta zatrzasków [mm]", "snap"),
            ("Korekta wkładek [mm]", "insert"),
            ("Korekta nakrętek [mm]", "nut"),
            ("Korekta kołków/trzpieni [mm]", "pin"),
        ]
        for r,(lab,key) in enumerate(labels,start=1):
            ttk.Label(body,text=lab).grid(row=r,column=0,sticky="w",padx=(0,8),pady=3)
            ttk.Entry(body,textvariable=vars[key],width=12).grid(row=r,column=1,sticky="w",pady=3)
        ttk.Label(body,text="Dodatnia korekta powiększa testowany wymiar; ujemna go zmniejsza.",foreground="#555555").grid(row=8,column=0,columnspan=3,sticky="w",pady=(8,6))
        def load_profile(event=None):
            data = self.get_calibration_profiles().get(name_var.get(), {})
            if data:
                for key,var in vars.items(): var.set(f"{float(data.get(key,0.0)):.2f}")
        combo.bind("<<ComboboxSelected>>", load_profile)
        def save_profile():
            name=name_var.get().strip()
            if not name:
                messagebox.showwarning("Profil kalibracji","Wpisz nazwę profilu.",parent=win); return
            try:
                data={k:float(v.get().replace(",",".")) for k,v in vars.items()}
            except Exception:
                messagebox.showerror("Profil kalibracji","Wartości muszą być liczbami.",parent=win); return
            if not isinstance(getattr(self,"app_config",None),dict): self.app_config={}
            custom=self.app_config.get("calibration_profiles",{})
            if not isinstance(custom,dict): custom={}
            custom[name]=data
            self.app_config["calibration_profiles"]=custom
            self.app_config["last_calibration_profile"]=name
            self.save_app_config()
            if callable(on_saved): on_saved(name)
            messagebox.showinfo("Profil kalibracji",f"Zapisano profil: {name}",parent=win)
            win.destroy()
        def delete_profile():
            name=name_var.get().strip()
            if name in builtin_names:
                messagebox.showwarning("Profil kalibracji","Nie można usunąć profilu wbudowanego.",parent=win); return
            custom=(self.app_config or {}).get("calibration_profiles",{})
            if isinstance(custom,dict) and name in custom:
                del custom[name]
                self.app_config["calibration_profiles"]=custom
                self.save_app_config()
                if callable(on_saved): on_saved("Uniwersalny / PETG")
                win.destroy()
        btns=ttk.Frame(body); btns.grid(row=9,column=0,columnspan=3,sticky="e",pady=(6,0))
        ttk.Button(btns,text="Usuń",command=delete_profile).pack(side="left")
        ttk.Button(btns,text="Anuluj",command=win.destroy).pack(side="right",padx=(6,0))
        ttk.Button(btns,text="Zapisz profil",command=save_profile).pack(side="right")
        load_profile()

    def build_calibration_suite_html(self, generated, profile_name, variants, step, plate_th):
        """Buduje indeks HTML dla pełnego pakietu kalibracyjnego."""
        rows=[]
        for title, scad_path, stl_path, status in generated:
            scad_name=Path(scad_path).name
            stl_name=Path(stl_path).name if stl_path else "—"
            rows.append(
                f"<tr><td>{html_escape(title)}</td><td>{html_escape(scad_name)}</td>"
                f"<td>{html_escape(stl_name)}</td><td>{html_escape(status)}</td></tr>"
            )
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return (
            '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
            '<title>CaseLab 3D — Pakiet kalibracyjny</title>'
            '<style>body{font-family:Segoe UI,Arial,sans-serif;margin:28px;color:#202020}'
            'h1{font-size:24px}table{border-collapse:collapse;width:100%;margin-top:18px}'
            'th,td{border:1px solid #bbb;padding:8px;text-align:left}th{background:#eaf2ff}'
            '.meta{background:#f6f6f6;padding:12px;border-radius:8px}</style></head><body>'
            '<h1>CaseLab 3D — pakiet kalibracyjny</h1>'
            f'<div class="meta"><b>Profil:</b> {html_escape(profile_name)}<br>'
            f'<b>Liczba wariantów:</b> {variants}<br><b>Krok:</b> {step:.3f} mm<br>'
            f'<b>Grubość bazowa:</b> {plate_th:.2f} mm<br><b>Wygenerowano:</b> {generated_at}</div>'
            '<table><thead><tr><th>Test</th><th>SCAD</th><th>STL</th><th>Status</th></tr></thead><tbody>'
            + ''.join(rows) +
            '</tbody></table><p>Każdy model jest niezależny. Wydrukuj tylko te testy, które są potrzebne '
            'dla aktualnej drukarki, dyszy i materiału.</p></body></html>'
        )

    def generate_full_calibration_suite(self, output_root, items, profile_name, profile_data, plate_th, margin, variants, step, spacing, pin_h, make_stl=True):
        """Generuje kompletny zestaw testów z korektami aktywnego profilu."""
        stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        suite_dir=Path(output_root)/f"PAKIET_KALIBRACYJNY_{stamp}"
        io_fs.ensure_directory(suite_dir, parents=True, exist_ok=True)
        p=profile_data or {}
        tests=[
            ("Wkręty M2–M4", "WKRETY_M2_M4", self.build_screw_thread_test_scad(max(plate_th,4.0),variants,step,spacing,float(p.get("hole",0.0)))),
            ("Zatrzaski", "ZATRZASKI", self.build_snap_fit_test_scad(variants,step,max(plate_th,2.0),spacing,center_offset=float(p.get("snap",0.0)))),
            ("Wkładki gwintowane M2–M4", "WKLADKI_GWINTOWANE", self.build_heat_set_insert_test_scad(max(plate_th,6.0),variants,step,spacing,float(p.get("insert",0.0)))),
            ("Nakrętki sześciokątne M2–M4", "NAKRETKI_HEX", self.build_hex_nut_pocket_test_scad(max(plate_th,5.0),variants,step,spacing,float(p.get("nut",0.0)))),
            ("Kołki wciskane / rozporowe", "KOLKI_WCISKANE", self.build_press_fit_pin_test_scad(max(plate_th,4.0),variants,step,spacing,float(p.get("pin",0.0)))),
        ]
        if items:
            tests.insert(0,("Zaznaczony element — otwory", "ELEMENT_OTWORY", self.build_selected_feature_coupon_scad(items,plate_th,margin,variants,step,spacing,"otwory",pin_h,float(p.get("hole",0.0)))))
            tests.insert(1,("Zaznaczony element — pasowanie", "ELEMENT_PASOWANIE", self.build_selected_feature_coupon_scad(items,plate_th,margin,variants,step,spacing,"pasowanie",pin_h,float(p.get("fit",0.0)))))
        generated=[]
        openscad=self.get_openscad_executable() if make_stl else None
        for title,suffix,scad in tests:
            scad_path=suite_dir/f"TEST_{suffix}.scad"; stl_path=scad_path.with_suffix(".stl")
            io_fs.save_text(scad_path, scad, encoding='utf-8')
            status="SCAD zapisany"; final_stl=None
            if make_stl:
                try:
                    result=self.run_openscad_stl_export(openscad,scad_path,stl_path,timeout=600,stage_text=f"Pakiet kalibracyjny: {title}")
                    if result.returncode==0 and stl_path.exists() and stl_path.stat().st_size>0:
                        status="SCAD + STL"; final_stl=stl_path
                    else: status="Błąd STL"
                except Exception: status="Błąd STL"
            generated.append((title,scad_path,final_stl,status))
        html_path=suite_dir/"PAKIET_KALIBRACYJNY.html"
        io_fs.save_text(html_path, self.build_calibration_suite_html(generated, profile_name, variants, step, plate_th), encoding='utf-8')
        return suite_dir,html_path,generated

    def classify_hole_for_calibration(self, item):
        """Klasyfikuje element projektu do jednej korekty profilu kalibracji."""
        if not isinstance(item, dict):
            return "hole"
        text = " ".join(str(item.get(k, "") or "").lower() for k in (
            "name", "group_name", "group_role", "role", "preset_name", "type"
        ))
        if any(token in text for token in ("wkład", "wklad", "insert", "heat set", "heat-set")):
            return "insert"
        if any(token in text for token in ("nakr", "nut", "hex pocket", "kieszeń hex", "kieszen hex")):
            return "nut"
        if any(token in text for token in ("zatrz", "snap", "clip hook", "sprężysty zaczep", "sprezysty zaczep")):
            return "snap"
        if any(token in text for token in ("kołek", "kolek", "trzpień", "trzpien", "press fit", "pin_", "pin ")):
            return "pin"
        if any(token in text for token in (
            "tact", "switch", "usb", "perp_pcb", "prowadnica pcb", "gniazdo", "socket", "pasowanie"
        )):
            return "fit"
        return "hole"

    def _calibration_items_for_scope(self, scope="all"):
        holes = [h for h in (getattr(self, "holes", []) or []) if isinstance(h, dict)]
        if scope != "selected":
            return holes
        selected = []
        try:
            indices = self.get_selected_hole_indices()
        except Exception:
            indices = []
        for idx in indices or []:
            if 0 <= int(idx) < len(holes):
                selected.append(holes[int(idx)])
        if not selected:
            try:
                one = self.get_selected_hole()
                if isinstance(one, dict):
                    selected = [one]
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        group_ids = {str(h.get("group_id")) for h in selected if h.get("group_id")}
        if group_ids:
            selected = [h for h in holes if str(h.get("group_id")) in group_ids]
        return selected

    def preview_calibration_profile_application(self, profile_name, profile_data, scope="all", enabled_keys=None):
        """Zwraca listę zmian wymiarów bez modyfikowania projektu."""
        enabled_keys = set(enabled_keys or ("hole", "fit", "snap", "insert", "nut", "pin"))
        changes = []
        for item in self._calibration_items_for_scope(scope):
            key = self.classify_hole_for_calibration(item)
            if key not in enabled_keys:
                continue
            correction = float((profile_data or {}).get(key, 0.0) or 0.0)
            if abs(correction) < 1e-9:
                continue
            mode = str(item.get("feature_mode", item.get("mode", "cut")) or "cut").lower()
            # Zwykłe korekty dotyczą otworów i kieszeni. Dla kołków/zatrzasków
            # dopuszczamy również dodatnią geometrię, bo to test pasowania elementu.
            if mode not in ("cut", "recess") and key not in ("pin", "snap"):
                continue
            try:
                base_w = float(item.get("calibration_base_w", item.get("w", 0.0)) or 0.0)
                base_h = float(item.get("calibration_base_h", item.get("h", base_w)) or base_w)
            except Exception:
                continue
            if base_w <= 0 or base_h <= 0:
                continue
            new_w = max(0.10, base_w + correction)
            new_h = max(0.10, base_h + correction)
            changes.append({
                "item": item, "key": key, "correction": correction,
                "old_w": float(item.get("w", base_w) or base_w),
                "old_h": float(item.get("h", base_h) or base_h),
                "base_w": base_w, "base_h": base_h,
                "new_w": new_w, "new_h": new_h,
                "name": str(item.get("name", item.get("group_name", "element")) or "element"),
                "wall": str(item.get("wall", "?") or "?"),
            })
        return changes

    def apply_calibration_profile_to_project(self, profile_name, profile_data, scope="all", enabled_keys=None, parent=None):
        """Stosuje korekty profilu do istniejących elementów z pełnym Undo."""
        changes = self.preview_calibration_profile_application(profile_name, profile_data, scope, enabled_keys)
        if not changes:
            messagebox.showinfo("Kalibracja projektu", "Brak elementów wymagających zmiany dla wybranych korekt.", parent=parent or self)
            return False
        before = self.make_project_snapshot()
        for change in changes:
            item = change["item"]
            item.setdefault("calibration_base_w", change["base_w"])
            item.setdefault("calibration_base_h", change["base_h"])
            item["w"] = round(change["new_w"], 4)
            item["h"] = round(change["new_h"], 4)
            item["calibration_profile"] = str(profile_name)
            item["calibration_category"] = change["key"]
            item["calibration_correction"] = round(change["correction"], 4)
        self.push_undo_snapshot(before, f"profil kalibracji: {profile_name}")
        try:
            self.refresh_holes_tree()
            self.draw_preview()
            self.schedule_preview_update()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.write_log(f"OK: zastosowano profil kalibracji '{profile_name}' do {len(changes)} elementów")
        messagebox.showinfo("Kalibracja projektu", f"Zmieniono {len(changes)} elementów.\nOperację można cofnąć przez Cofnij.", parent=parent or self)
        return True

    def open_apply_calibration_profile_dialog(self, parent=None, initial_profile=None):
        """Podgląd i bezpieczne zastosowanie profilu do bieżącego projektu."""
        profiles = self.get_calibration_profiles()
        if not profiles:
            return
        win = tk.Toplevel(parent or self)
        win.title("Zastosuj profil kalibracji do projektu")
        win.transient(parent or self)
        win.grab_set()
        win.geometry("760x610")
        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        profile_var = tk.StringVar(value=initial_profile if initial_profile in profiles else next(iter(profiles)))
        scope_var = tk.StringVar(value="Cały projekt")
        ttk.Label(body, text="Profil").grid(row=0, column=0, sticky="w", pady=3)
        profile_combo = ttk.Combobox(body, textvariable=profile_var, values=tuple(profiles.keys()), state="readonly", width=34)
        profile_combo.grid(row=0, column=1, sticky="w", pady=3)
        ttk.Label(body, text="Zakres").grid(row=1, column=0, sticky="w", pady=3)
        scope_combo = ttk.Combobox(body, textvariable=scope_var, values=("Cały projekt", "Zaznaczony element / grupa"), state="readonly", width=34)
        scope_combo.grid(row=1, column=1, sticky="w", pady=3)
        checks = {
            "hole": tk.IntVar(value=1), "fit": tk.IntVar(value=1), "snap": tk.IntVar(value=1),
            "insert": tk.IntVar(value=1), "nut": tk.IntVar(value=1), "pin": tk.IntVar(value=1),
        }
        labels = {
            "hole":"Otwory", "fit":"Pasowania / gniazda", "snap":"Zatrzaski",
            "insert":"Wkładki gwintowane", "nut":"Kieszenie nakrętek", "pin":"Kołki / trzpienie",
        }
        categories = ttk.LabelFrame(body, text="Stosowane korekty", padding=8)
        categories.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8,8))
        for i, key in enumerate(("hole","fit","snap","insert","nut","pin")):
            ttk.Checkbutton(categories, text=labels[key], variable=checks[key]).grid(row=i//2, column=i%2, sticky="w", padx=(0,18), pady=2)
        summary_var = tk.StringVar(value="")
        ttk.Label(body, textvariable=summary_var, foreground="#333333").grid(row=3, column=0, columnspan=2, sticky="w", pady=(2,6))
        text = tk.Text(body, height=22, width=92, wrap="none")
        text.grid(row=4, column=0, columnspan=2, sticky="nsew")
        yscroll = ttk.Scrollbar(body, orient="vertical", command=text.yview)
        yscroll.grid(row=4, column=2, sticky="ns")
        text.configure(yscrollcommand=yscroll.set)
        body.rowconfigure(4, weight=1)
        body.columnconfigure(1, weight=1)
        cached = {"changes": []}
        def refresh_preview(event=None):
            data = profiles.get(profile_var.get(), {})
            enabled = {k for k,v in checks.items() if v.get()}
            scope = "selected" if scope_var.get().startswith("Zaznaczony") else "all"
            changes = self.preview_calibration_profile_application(profile_var.get(), data, scope, enabled)
            cached["changes"] = changes
            counts = {k:0 for k in labels}
            for ch in changes: counts[ch["key"]] += 1
            summary_var.set("Do zmiany: " + str(len(changes)) + " elementów   |   " + "   ".join(f"{labels[k]}: {counts[k]}" for k in labels if counts[k]))
            text.configure(state="normal"); text.delete("1.0","end")
            if not changes:
                text.insert("end", "Brak zmian. Profil ma korekty 0,00 mm albo zakres nie zawiera pasujących elementów.\n")
            else:
                text.insert("end", "ELEMENT | ŚCIANA | KATEGORIA | STARY WYMIAR → NOWY WYMIAR\n")
                text.insert("end", "-"*90 + "\n")
                for ch in changes[:500]:
                    text.insert("end", f"{ch['name'][:34]:34} | {ch['wall'][:14]:14} | {labels[ch['key']][:18]:18} | "
                                      f"{ch['old_w']:.2f}×{ch['old_h']:.2f} → {ch['new_w']:.2f}×{ch['new_h']:.2f} mm\n")
                if len(changes) > 500:
                    text.insert("end", f"\n... oraz {len(changes)-500} kolejnych elementów.\n")
            text.configure(state="disabled")
        profile_combo.bind("<<ComboboxSelected>>", refresh_preview)
        scope_combo.bind("<<ComboboxSelected>>", refresh_preview)
        for var in checks.values(): var.trace_add("write", lambda *_: refresh_preview())
        ttk.Label(body, text="Korekty są zawsze liczone od zapamiętanego wymiaru nominalnego, więc ponowne zastosowanie profilu nie kumuluje zmian.", foreground="#555555").grid(row=5,column=0,columnspan=2,sticky="w",pady=(8,4))
        btns = ttk.Frame(body); btns.grid(row=6,column=0,columnspan=2,sticky="e",pady=(8,0))
        ttk.Button(btns, text="Anuluj", command=win.destroy).pack(side="right", padx=(6,0))
        def do_apply():
            data = profiles.get(profile_var.get(), {})
            enabled = {k for k,v in checks.items() if v.get()}
            scope = "selected" if scope_var.get().startswith("Zaznaczony") else "all"
            if self.apply_calibration_profile_to_project(profile_var.get(), data, scope, enabled, win):
                win.destroy()
        ttk.Button(btns, text="Zastosuj do projektu", command=do_apply).pack(side="right")
        refresh_preview()

    def get_applied_calibration_items(self):
        """Zwraca elementy projektu z aktywną korektą kalibracyjną."""
        result = []
        for idx, item in enumerate(getattr(self, "holes", []) or []):
            if not isinstance(item, dict):
                continue
            if "calibration_base_w" not in item and "calibration_base_h" not in item:
                continue
            try:
                base_w = float(item.get("calibration_base_w", item.get("w", 0.0)) or 0.0)
                base_h = float(item.get("calibration_base_h", item.get("h", base_w)) or base_w)
                cur_w = float(item.get("w", base_w) or base_w)
                cur_h = float(item.get("h", base_h) or base_h)
                correction = float(item.get("calibration_correction", cur_w - base_w) or 0.0)
            except Exception:
                continue
            result.append({
                "index": idx, "item": item,
                "name": str(item.get("name", item.get("group_name", "element")) or "element"),
                "wall": str(item.get("wall", "?") or "?"),
                "category": str(item.get("calibration_category", self.classify_hole_for_calibration(item)) or "hole"),
                "profile": str(item.get("calibration_profile", "-") or "-"),
                "correction": correction,
                "base_w": base_w, "base_h": base_h,
                "cur_w": cur_w, "cur_h": cur_h,
            })
        return result

    def restore_calibration_items_to_nominal(self, indices, parent=None):
        """Przywraca wskazane elementy do wymiaru nominalnego z obsługą Undo."""
        holes = getattr(self, "holes", []) or []
        valid = sorted({int(i) for i in (indices or []) if 0 <= int(i) < len(holes)})
        if not valid:
            messagebox.showinfo("Korekty kalibracyjne", "Nie wybrano elementów do przywrócenia.", parent=parent or self)
            return False
        before = self.make_project_snapshot()
        changed = 0
        for idx in valid:
            item = holes[idx]
            if not isinstance(item, dict):
                continue
            if "calibration_base_w" not in item and "calibration_base_h" not in item:
                continue
            try:
                base_w = float(item.get("calibration_base_w", item.get("w", 0.0)) or 0.0)
                base_h = float(item.get("calibration_base_h", item.get("h", base_w)) or base_w)
            except Exception:
                continue
            item["w"] = round(base_w, 4)
            item["h"] = round(base_h, 4)
            for key in ("calibration_profile", "calibration_category", "calibration_correction", "calibration_base_w", "calibration_base_h"):
                item.pop(key, None)
            changed += 1
        if not changed:
            messagebox.showinfo("Korekty kalibracyjne", "Wybrane elementy nie miały aktywnych korekt.", parent=parent or self)
            return False
        self.push_undo_snapshot(before, "przywrócenie wymiarów nominalnych")
        try:
            self.refresh_holes_tree(); self.draw_preview(); self.schedule_preview_update()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.write_log(f"OK: przywrócono nominalne wymiary {changed} elementów")
        return True

    def export_calibration_adjustments_report(self, rows, parent=None):
        """Eksportuje raport HTML aktywnych korekt kalibracyjnych."""
        if not rows:
            messagebox.showinfo("Raport kalibracji", "Brak aktywnych korekt do zapisania.", parent=parent or self)
            return None
        try:
            out = Path(getattr(self, "output_dir", Path.cwd() / "output"))
            io_fs.ensure_directory(out, parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = out / f"RAPORT_KOREKT_KALIBRACYJNYCH_{stamp}.html"
            esc = html.escape
            category_labels = {"hole":"Otwory", "fit":"Pasowania / gniazda", "snap":"Zatrzaski", "insert":"Wkładki", "nut":"Nakrętki", "pin":"Kołki / trzpienie"}
            trs = []
            for row in rows:
                trs.append("<tr>"
                    + f"<td>{esc(row['name'])}</td><td>{esc(row['wall'])}</td>"
                    + f"<td>{esc(category_labels.get(row['category'], row['category']))}</td>"
                    + f"<td>{esc(row['profile'])}</td><td>{row['correction']:+.2f} mm</td>"
                    + f"<td>{row['base_w']:.2f} × {row['base_h']:.2f}</td>"
                    + f"<td>{row['cur_w']:.2f} × {row['cur_h']:.2f}</td></tr>")
            doc = "".join([
                '<!doctype html><html lang="pl"><head><meta charset="utf-8"><title>Raport korekt kalibracyjnych</title>',
                '<style>body{font-family:Segoe UI,Arial,sans-serif;margin:28px;color:#202020}h1{font-size:24px}table{border-collapse:collapse;width:100%}th,td{border:1px solid #bbb;padding:7px 9px;text-align:left}th{background:#eef4fb}tr:nth-child(even){background:#fafafa}.meta{color:#555;margin-bottom:18px}</style></head><body>',
                f'<h1>Raport korekt kalibracyjnych</h1><div class="meta">Wersja: {esc(APP_VERSION_LABEL)}<br>Data: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}<br>Liczba elementów: {len(rows)}</div>',
                '<table><thead><tr><th>Element</th><th>Powierzchnia</th><th>Kategoria</th><th>Profil</th><th>Korekta</th><th>Nominalnie [mm]</th><th>Aktualnie [mm]</th></tr></thead><tbody>',
                ''.join(trs), '</tbody></table></body></html>'
            ])
            io_fs.save_text(path, doc, encoding='utf-8')
            try:
                webbrowser.open(path.resolve().as_uri())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.write_log(f"OK: zapisano raport korekt: {path.name}")
            return path
        except Exception as e:
            self.log_exception("export_calibration_adjustments_report", e)
            messagebox.showerror("Raport kalibracji", f"Nie udało się zapisać raportu:\n{e}", parent=parent or self)
            return None

    def open_calibration_adjustments_manager(self, parent=None):
        """Lista, filtrowanie, raport i przywracanie korekt kalibracyjnych."""
        win = tk.Toplevel(parent or self)
        win.title("Menedżer korekt kalibracyjnych")
        win.transient(parent or self); win.grab_set(); win.geometry("1040x640")
        body = ttk.Frame(win, padding=12); body.pack(fill="both", expand=True)
        filters = ttk.Frame(body); filters.pack(fill="x", pady=(0,8))
        category_var = tk.StringVar(value="Wszystkie")
        wall_var = tk.StringVar(value="Wszystkie")
        profile_var = tk.StringVar(value="Wszystkie")
        ttk.Label(filters, text="Kategoria").pack(side="left")
        category_combo = ttk.Combobox(filters, textvariable=category_var, state="readonly", width=22); category_combo.pack(side="left", padx=(5,14))
        ttk.Label(filters, text="Powierzchnia").pack(side="left")
        wall_combo = ttk.Combobox(filters, textvariable=wall_var, state="readonly", width=20); wall_combo.pack(side="left", padx=(5,14))
        ttk.Label(filters, text="Profil").pack(side="left")
        profile_combo = ttk.Combobox(filters, textvariable=profile_var, state="readonly", width=26); profile_combo.pack(side="left", padx=(5,14))
        summary_var = tk.StringVar(value="")
        ttk.Label(body, textvariable=summary_var, foreground="#333333").pack(anchor="w", pady=(0,6))
        table_frame = ttk.Frame(body); table_frame.pack(fill="both", expand=True)
        cols = ("name","wall","category","profile","correction","nominal","current")
        tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="extended")
        headings = {"name":"Element", "wall":"Powierzchnia", "category":"Kategoria", "profile":"Profil", "correction":"Korekta", "nominal":"Nominalnie [mm]", "current":"Aktualnie [mm]"}
        widths = {"name":260,"wall":120,"category":145,"profile":180,"correction":85,"nominal":115,"current":115}
        for c in cols:
            tree.heading(c, text=headings[c]); tree.column(c, width=widths[c], anchor="w")
        tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview); scroll.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scroll.set)
        category_labels = {"hole":"Otwory", "fit":"Pasowania / gniazda", "snap":"Zatrzaski", "insert":"Wkładki gwintowane", "nut":"Kieszenie nakrętek", "pin":"Kołki / trzpienie"}
        state = {"rows": [], "visible": {}}
        def rebuild_filters(rows):
            categories = ["Wszystkie"] + sorted({category_labels.get(r["category"], r["category"]) for r in rows})
            walls = ["Wszystkie"] + sorted({r["wall"] for r in rows})
            profiles = ["Wszystkie"] + sorted({r["profile"] for r in rows})
            category_combo.configure(values=categories); wall_combo.configure(values=walls); profile_combo.configure(values=profiles)
            if category_var.get() not in categories: category_var.set("Wszystkie")
            if wall_var.get() not in walls: wall_var.set("Wszystkie")
            if profile_var.get() not in profiles: profile_var.set("Wszystkie")
        def refresh(event=None):
            rows = self.get_applied_calibration_items(); state["rows"] = rows; rebuild_filters(rows)
            tree.delete(*tree.get_children()); state["visible"] = {}
            for row in rows:
                cat_label = category_labels.get(row["category"], row["category"])
                if category_var.get() != "Wszystkie" and cat_label != category_var.get(): continue
                if wall_var.get() != "Wszystkie" and row["wall"] != wall_var.get(): continue
                if profile_var.get() != "Wszystkie" and row["profile"] != profile_var.get(): continue
                iid = tree.insert("", "end", values=(row["name"], row["wall"], cat_label, row["profile"], f"{row['correction']:+.2f}", f"{row['base_w']:.2f}×{row['base_h']:.2f}", f"{row['cur_w']:.2f}×{row['cur_h']:.2f}"))
                state["visible"][iid] = row
            summary_var.set(f"Aktywne korekty: {len(rows)}   |   Widoczne po filtrze: {len(state['visible'])}")
        for combo in (category_combo, wall_combo, profile_combo): combo.bind("<<ComboboxSelected>>", refresh)
        buttons = ttk.Frame(win, padding=(12,0,12,12)); buttons.pack(fill="x")
        ttk.Button(buttons, text="Odśwież", command=refresh).pack(side="left")
        def restore_selected():
            rows = [state["visible"].get(iid) for iid in tree.selection()]
            if self.restore_calibration_items_to_nominal([r["index"] for r in rows if r], win): refresh()
        ttk.Button(buttons, text="Przywróć zaznaczone", command=restore_selected).pack(side="left", padx=(6,0))
        def restore_all_visible():
            rows = list(state["visible"].values())
            if not rows: return
            if not messagebox.askyesno("Przywróć nominalne", f"Przywrócić nominalne wymiary dla {len(rows)} widocznych elementów?", parent=win): return
            if self.restore_calibration_items_to_nominal([r["index"] for r in rows], win): refresh()
        ttk.Button(buttons, text="Przywróć wszystkie widoczne", command=restore_all_visible).pack(side="left", padx=(6,0))
        ttk.Button(buttons, text="Eksport raportu HTML", command=lambda:self.export_calibration_adjustments_report(list(state["visible"].values()), win)).pack(side="left", padx=(6,0))
        ttk.Button(buttons, text="Zamknij", command=win.destroy).pack(side="right")
        refresh()


    def collect_calibration_tolerance_audit(self):
        """FIX276P: audyt korekt, minimalnych ścianek i wyjścia elementów poza powierzchnię."""
        rows = []
        holes = [h for h in (getattr(self, "holes", []) or []) if isinstance(h, dict) and h.get("enabled", True) is not False]
        def add(level, kind, item, message):
            rows.append({
                "level": level,
                "kind": kind,
                "name": str((item or {}).get("name", "element")),
                "wall": str((item or {}).get("wall", "?")),
                "group": str((item or {}).get("group_name", (item or {}).get("group_id", "")) or ""),
                "message": message,
            })
        try:
            case_w = self.get_entry_float("case_w", 0)
            case_l = self.get_entry_float("case_l", 0)
            case_h = self.get_entry_float("case_h", 0)
            lid_th = self.get_entry_float("lid_th", 0)
            bottom_th = self.get_entry_float("bottom", 0)
            wall_th = {
                "front": self.get_entry_float("wall_front", 0),
                "front_inside": self.get_entry_float("wall_front", 0),
                "back": self.get_entry_float("wall_back", 0),
                "back_inside": self.get_entry_float("wall_back", 0),
                "left": self.get_entry_float("wall_left", 0),
                "left_inside": self.get_entry_float("wall_left", 0),
                "right": self.get_entry_float("wall_right", 0),
                "right_inside": self.get_entry_float("wall_right", 0),
                "bottom": bottom_th, "bottom_inside": bottom_th,
                "lid": lid_th, "lid_inside": lid_th,
            }
            for side in ("front", "back"):
                try:
                    wall_th[f"panel_{side}"] = self.get_entry_float(f"{side}_panel_th", self.get_entry_float("panel_th", 1.2))
                except Exception:
                    wall_th[f"panel_{side}"] = 1.2
        except Exception:
            case_w = case_l = case_h = 0
            wall_th = {}

        # 1. Elementy pasowania bez przypisanego profilu.
        for item in holes:
            category = self.classify_hole_for_calibration(item)
            mode = str(item.get("feature_mode", item.get("mode", "cut")) or "cut").lower()
            relevant = category in ("fit", "snap", "insert", "nut", "pin") or any(
                token in str(item.get("group_name", item.get("name", ""))).lower()
                for token in ("switch", "usb", "wkład", "wklad", "nakr", "zatrz", "kołek", "kolek", "trzpień", "trzpien")
            )
            if relevant and mode in ("cut", "recess", "raised") and not item.get("calibration_profile"):
                add("INFO", "Brak profilu", item, "Element pasowania nie ma zapisanej korekty kalibracyjnej.")

        # 2. Niespójne korekty w tej samej grupie.
        groups = {}
        for item in holes:
            gid = item.get("group_id")
            if gid:
                groups.setdefault(str(gid), []).append(item)
        for members in groups.values():
            applied = [m for m in members if m.get("calibration_profile")]
            if len(applied) < 2:
                continue
            signatures = {(str(m.get("calibration_profile")), round(float(m.get("calibration_correction", 0) or 0), 4)) for m in applied}
            if len(signatures) > 1:
                add("OSTRZEŻENIE", "Niespójna grupa", applied[0], "Części tej samej grupy mają różne profile lub wartości korekty.")

        # 3. Za głębokie wgłębienia pozostawiające zbyt cienką ściankę.
        min_skin = 0.6
        for item in holes:
            mode = str(item.get("feature_mode", item.get("mode", "cut")) or "cut").lower()
            if mode != "recess":
                continue
            wall = str(item.get("wall", ""))
            thickness = float(wall_th.get(wall, 0) or 0)
            try:
                depth = float(item.get("feature_depth", item.get("depth", 0)) or 0)
            except Exception:
                depth = 0
            if thickness > 0 and depth > 0:
                skin = thickness - depth
                if skin < min_skin:
                    add("BŁĄD" if skin <= 0 else "OSTRZEŻENIE", "Cienka ścianka", item,
                        f"Po wgłębieniu zostaje około {skin:.2f} mm materiału (zalecane co najmniej {min_skin:.2f} mm).")

        # 4. Wyjście po korekcie poza obrys ściany/panelu.
        for item in holes:
            wall = str(item.get("wall", ""))
            try:
                x=float(item.get("x",0) or 0); y=float(item.get("y",0) or 0); z=float(item.get("z",0) or 0)
                w=abs(float(item.get("w",0) or 0)); h=abs(float(item.get("h",w) or w))
            except Exception:
                continue
            limit_a = limit_b = None
            coord_a = coord_b = 0
            label_a = label_b = ""
            if wall in ("front","front_inside","back","back_inside"):
                limit_a, limit_b = case_w/2, case_h
                coord_a, coord_b = x, z
                label_a, label_b = "X", "Z"
            elif wall in ("left","left_inside","right","right_inside"):
                limit_a, limit_b = case_l/2, case_h
                coord_a, coord_b = y, z
                label_a, label_b = "Y", "Z"
            elif wall in ("lid","lid_inside","bottom","bottom_inside"):
                limit_a, limit_b = case_w/2, case_l/2
                coord_a, coord_b = x, y
                label_a, label_b = "X", "Y"
            elif wall in ("panel_front","panel_back"):
                side = "front" if wall.endswith("front") else "back"
                try:
                    pw=self.get_entry_float(f"{side}_panel_w", case_w)
                    ph=self.get_entry_float(f"{side}_panel_h", case_h)
                    px=self.get_entry_float(f"{side}_panel_x", 0)
                    pz=self.get_entry_float(f"{side}_panel_z", 0)
                except Exception:
                    pw,ph,px,pz=case_w,case_h,0,0
                limit_a, limit_b = pw/2, ph/2
                coord_a, coord_b = x-px, z-pz
                label_a, label_b = "X panelu", "Z panelu"
            if limit_a and abs(coord_a)+w/2 > limit_a+1e-6:
                add("BŁĄD", "Poza obrysem", item, f"Element wychodzi poza zakres {label_a} powierzchni.")
            if limit_b:
                if wall in ("front","front_inside","back","back_inside","left","left_inside","right","right_inside"):
                    outside = coord_b-h/2 < 0 or coord_b+h/2 > limit_b
                else:
                    outside = abs(coord_b)+h/2 > limit_b+1e-6
                if outside:
                    add("BŁĄD", "Poza obrysem", item, f"Element wychodzi poza zakres {label_b} powierzchni.")
        return rows

    def export_calibration_tolerance_audit_html(self, rows, parent=None):
        try:
            from html import escape
            out = Path(self.get_output_dir()); io_fs.ensure_directory(out, parents=True, exist_ok=True)
            path = out / f"AUDYT_TOLERANCJI_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            body = [
                '<!doctype html><html lang="pl"><head><meta charset="utf-8"><title>Audyt tolerancji</title>',
                '<style>body{font-family:Segoe UI,Arial;margin:28px;color:#222}table{border-collapse:collapse;width:100%}th,td{border:1px solid #bbb;padding:7px;text-align:left}th{background:#eaf2ff}.BŁĄD{background:#ffd9d9}.OSTRZEŻENIE{background:#fff0c7}.INFO{background:#eef5ff}</style></head><body>',
                f'<h1>CaseLab 3D — audyt tolerancji</h1><p>Wersja: {escape(APP_VERSION_LABEL)}<br>Data: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}<br>Pozycji: {len(rows)}</p>',
                '<table><tr><th>Poziom</th><th>Rodzaj</th><th>Element</th><th>Powierzchnia</th><th>Grupa</th><th>Opis</th></tr>'
            ]
            for r in rows:
                body.append(f'<tr class="{escape(r["level"])}"><td>{escape(r["level"])}</td><td>{escape(r["kind"])}</td><td>{escape(r["name"])}</td><td>{escape(r["wall"])}</td><td>{escape(r["group"])}</td><td>{escape(r["message"])}</td></tr>')
            body.append('</table></body></html>')
            io_fs.save_text(path, ''.join(body), encoding='utf-8')
            webbrowser.open(path.as_uri())
            return path
        except Exception as e:
            messagebox.showerror("Audyt tolerancji", f"Nie udało się zapisać raportu:\n{e}", parent=parent or self)
            return None

    def open_calibration_tolerance_audit(self, parent=None):
        rows = self.collect_calibration_tolerance_audit()
        win = tk.Toplevel(parent or self); win.title("Audyt tolerancji projektu")
        win.transient(parent or self); win.grab_set(); win.geometry("1120x650")
        body=ttk.Frame(win,padding=12); body.pack(fill="both",expand=True)
        counts={k:sum(1 for r in rows if r["level"]==k) for k in ("BŁĄD","OSTRZEŻENIE","INFO")}
        ttk.Label(body,text=f"Błędy: {counts['BŁĄD']}   Ostrzeżenia: {counts['OSTRZEŻENIE']}   Informacje: {counts['INFO']}").pack(anchor="w",pady=(0,8))
        cols=("level","kind","name","wall","group","message")
        tree=ttk.Treeview(body,columns=cols,show="headings")
        heads={"level":"Poziom","kind":"Rodzaj","name":"Element","wall":"Powierzchnia","group":"Grupa","message":"Opis"}
        widths={"level":90,"kind":145,"name":210,"wall":120,"group":170,"message":390}
        for c in cols: tree.heading(c,text=heads[c]); tree.column(c,width=widths[c],anchor="w")
        tree.pack(side="left",fill="both",expand=True)
        sb=ttk.Scrollbar(body,orient="vertical",command=tree.yview); sb.pack(side="right",fill="y"); tree.configure(yscrollcommand=sb.set)
        tree.tag_configure("BŁĄD",background="#ffd9d9"); tree.tag_configure("OSTRZEŻENIE",background="#fff0c7"); tree.tag_configure("INFO",background="#eef5ff")
        for r in rows: tree.insert("","end",values=tuple(r[c] for c in cols),tags=(r["level"],))
        buttons=ttk.Frame(win,padding=(12,0,12,12)); buttons.pack(fill="x")
        ttk.Button(buttons,text="Eksport raportu HTML",command=lambda:self.export_calibration_tolerance_audit_html(rows,win)).pack(side="left")
        ttk.Button(buttons,text="Odśwież",command=lambda:(win.destroy(),self.open_calibration_tolerance_audit(parent))).pack(side="left",padx=(6,0))
        ttk.Button(buttons,text="Zamknij",command=win.destroy).pack(side="right")


    def find_hole_index_for_control_center_row(self, row):
        """FIX276Q: znajduje element projektu odpowiadający pozycji centrum kontroli."""
        holes = getattr(self, "holes", []) or []
        target_name = str((row or {}).get("name", ""))
        target_wall = str((row or {}).get("wall", ""))
        target_group = str((row or {}).get("group", ""))
        # Najpierw dokładne dopasowanie grupy, nazwy i powierzchni.
        for idx, item in enumerate(holes):
            if not isinstance(item, dict):
                continue
            item_group = str(item.get("group_name", item.get("group_id", "")) or "")
            if (str(item.get("name", "")) == target_name and
                    str(item.get("wall", "")) == target_wall and
                    item_group == target_group):
                return idx
        # Potem nazwa + powierzchnia.
        for idx, item in enumerate(holes):
            if isinstance(item, dict) and str(item.get("name", "")) == target_name and str(item.get("wall", "")) == target_wall:
                return idx
        # Na końcu grupa + powierzchnia.
        if target_group:
            for idx, item in enumerate(holes):
                if not isinstance(item, dict):
                    continue
                item_group = str(item.get("group_name", item.get("group_id", "")) or "")
                if item_group == target_group and str(item.get("wall", "")) == target_wall:
                    return idx
        return None

    def focus_control_center_item(self, row, parent=None):
        """Przechodzi z centrum kontroli bezpośrednio do problematycznego otworu."""
        idx = self.find_hole_index_for_control_center_row(row)
        if idx is None:
            messagebox.showinfo("Centrum kontroli", "Nie udało się jednoznacznie odnaleźć tego elementu w aktualnym projekcie.", parent=parent or self)
            return False
        try:
            if parent is not None:
                parent.withdraw()
            self.select_app_tab("tab_holes")
            if hasattr(self, "holes_surface_filter_var"):
                self.holes_surface_filter_var.set("all")
            self.refresh_holes_tree()
            self.select_hole_index(idx)
            try:
                self.holes_tree.event_generate("<<TreeviewSelect>>")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview()
            self.schedule_preview_update()
            if parent is not None:
                parent.deiconify(); parent.lift()
            return True
        except Exception as e:
            if parent is not None:
                try: parent.deiconify()
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.log_exception("focus_control_center_item", e)
            return False


    def _control_center_surface_limits(self, item):
        """FIX276R: zwraca ograniczenia i osie dla bezpiecznego dosunięcia elementu do powierzchni."""
        wall = str((item or {}).get("wall", ""))
        case_w = self.get_entry_float("case_w", 0)
        case_l = self.get_entry_float("case_l", 0)
        case_h = self.get_entry_float("case_h", 0)
        if wall in ("front","front_inside","back","back_inside"):
            return (("x", -case_w/2, case_w/2), ("z", 0.0, case_h))
        if wall in ("left","left_inside","right","right_inside"):
            return (("y", -case_l/2, case_l/2), ("z", 0.0, case_h))
        if wall in ("lid","lid_inside","bottom","bottom_inside"):
            return (("x", -case_w/2, case_w/2), ("y", -case_l/2, case_l/2))
        if wall in ("panel_front","panel_back"):
            side = "front" if wall.endswith("front") else "back"
            pw = self.get_entry_float(f"{side}_panel_w", case_w)
            ph = self.get_entry_float(f"{side}_panel_h", case_h)
            px = self.get_entry_float(f"{side}_panel_x", 0)
            pz = self.get_entry_float(f"{side}_panel_z", 0)
            return (("x", px-pw/2, px+pw/2), ("z", pz-ph/2, pz+ph/2))
        return None

    def _control_center_wall_thickness(self, item):
        wall = str((item or {}).get("wall", ""))
        mapping = {
            "front":"wall_front", "front_inside":"wall_front",
            "back":"wall_back", "back_inside":"wall_back",
            "left":"wall_left", "left_inside":"wall_left",
            "right":"wall_right", "right_inside":"wall_right",
            "lid":"lid_th", "lid_inside":"lid_th",
            "bottom":"bottom", "bottom_inside":"bottom",
        }
        if wall in mapping:
            return self.get_entry_float(mapping[wall], 0)
        if wall in ("panel_front","panel_back"):
            side = "front" if wall.endswith("front") else "back"
            return self.get_entry_float(f"{side}_panel_th", self.get_entry_float("panel_th", 1.2))
        return 0.0

    def preview_control_center_auto_fix(self, row):
        """Zwraca opis bezpiecznej naprawy bez zmiany projektu."""
        idx = self.find_hole_index_for_control_center_row(row)
        if idx is None:
            return None
        item = (getattr(self, "holes", []) or [])[idx]
        kind = str((row or {}).get("kind", ""))
        if kind == "Poza obrysem":
            limits = self._control_center_surface_limits(item)
            if not limits:
                return None
            w = abs(float(item.get("w", 0) or 0)); h = abs(float(item.get("h", w) or w))
            sizes = (w, h)
            changes=[]
            for (axis, lo, hi), size in zip(limits, sizes):
                old=float(item.get(axis,0) or 0)
                half=size/2
                if hi-lo < size:
                    new=(lo+hi)/2
                else:
                    new=min(max(old, lo+half), hi-half)
                if abs(new-old)>1e-9:
                    changes.append((axis,old,new))
            if not changes:
                return None
            return {"kind":kind,"index":idx,"item":item,"changes":changes,
                    "description":"Dosunięcie środka elementu do najbliższego prawidłowego położenia wewnątrz powierzchni."}
        if kind == "Cienka ścianka":
            thickness=self._control_center_wall_thickness(item)
            old=float(item.get("feature_depth", item.get("depth",0)) or 0)
            new=max(0.1, thickness-0.6)
            if thickness<=0 or old<=new+1e-9:
                return None
            return {"kind":kind,"index":idx,"item":item,"old":old,"new":new,
                    "description":f"Zmniejszenie głębokości z {old:.2f} do {new:.2f} mm, aby pozostawić 0,60 mm materiału."}
        if kind == "Brak profilu":
            profiles=self.get_calibration_profiles()
            name=str((self.app_config or {}).get("last_calibration_profile","Uniwersalny / PETG"))
            if name not in profiles:
                name="Uniwersalny / PETG" if "Uniwersalny / PETG" in profiles else next(iter(profiles),"")
            if not name:
                return None
            category=self.classify_hole_for_calibration(item)
            correction=float(profiles[name].get(category,0.0) or 0.0)
            gid=item.get("group_id")
            indices=[idx]
            if gid:
                indices=[i for i,h in enumerate(getattr(self,"holes",[]) or []) if isinstance(h,dict) and h.get("group_id")==gid]
            return {"kind":kind,"index":idx,"indices":indices,"profile":name,"category":category,
                    "correction":correction,"description":f"Przypisanie profilu „{name}” do elementu/grupy; korekta kategorii {category}: {correction:+.2f} mm."}
        if kind == "Niespójna grupa":
            gid=item.get("group_id")
            if not gid:
                return None
            members=[(i,h) for i,h in enumerate(getattr(self,"holes",[]) or []) if isinstance(h,dict) and h.get("group_id")==gid]
            applied=[h for _,h in members if h.get("calibration_profile")]
            if not applied:
                return None
            from collections import Counter
            winner=Counter(str(h.get("calibration_profile")) for h in applied).most_common(1)[0][0]
            return {"kind":kind,"index":idx,"members":members,"profile":winner,
                    "description":f"Ujednolicenie całej grupy do profilu „{winner}”, z korektą właściwą dla kategorii każdej części."}
        return None

    def apply_control_center_auto_fix(self, row, parent=None, ask=True):
        """FIX276R: stosuje jedną bezpieczną naprawę z pełnym Undo."""
        plan=self.preview_control_center_auto_fix(row)
        if not plan:
            messagebox.showinfo("Automatyczna naprawa","Dla tej pozycji nie ma bezpiecznej automatycznej naprawy.",parent=parent or self)
            return False
        if ask and not messagebox.askyesno("Automatyczna naprawa", plan["description"]+"\n\nZastosować zmianę?", parent=parent or self):
            return False
        before=self.make_project_snapshot()
        item=plan.get("item")
        kind=plan["kind"]
        if kind=="Poza obrysem":
            for axis,old,new in plan["changes"]:
                item[axis]=round(new,4)
        elif kind=="Cienka ścianka":
            item["depth"]=round(plan["new"],4)
            item["feature_depth"]=round(plan["new"],4)
        elif kind=="Brak profilu":
            profiles=self.get_calibration_profiles(); data=profiles.get(plan["profile"],{})
            holes=getattr(self,"holes",[]) or []
            for i in plan["indices"]:
                h=holes[i]; category=self.classify_hole_for_calibration(h)
                corr=float(data.get(category,0.0) or 0.0)
                bw=float(h.get("calibration_base_w",h.get("w",0)) or 0)
                bh=float(h.get("calibration_base_h",h.get("h",bw)) or bw)
                h.setdefault("calibration_base_w",bw); h.setdefault("calibration_base_h",bh)
                mode=str(h.get("feature_mode",h.get("mode","cut")) or "cut").lower()
                if mode in ("cut","recess") or category in ("pin","snap"):
                    h["w"]=round(max(0.1,bw+corr),4); h["h"]=round(max(0.1,bh+corr),4)
                h["calibration_profile"]=plan["profile"]
                h["calibration_category"]=category
                h["calibration_correction"]=round(corr,4)
        elif kind=="Niespójna grupa":
            data=self.get_calibration_profiles().get(plan["profile"],{})
            for i,h in plan["members"]:
                category=self.classify_hole_for_calibration(h); corr=float(data.get(category,0.0) or 0.0)
                bw=float(h.get("calibration_base_w",h.get("w",0)) or 0)
                bh=float(h.get("calibration_base_h",h.get("h",bw)) or bw)
                h.setdefault("calibration_base_w",bw); h.setdefault("calibration_base_h",bh)
                mode=str(h.get("feature_mode",h.get("mode","cut")) or "cut").lower()
                if mode in ("cut","recess") or category in ("pin","snap"):
                    h["w"]=round(max(0.1,bw+corr),4); h["h"]=round(max(0.1,bh+corr),4)
                h["calibration_profile"]=plan["profile"]
                h["calibration_category"]=category
                h["calibration_correction"]=round(corr,4)
        self.push_undo_snapshot(before, f"automatyczna naprawa: {kind}")
        try:
            self.refresh_holes_tree(); self.draw_preview(); self.schedule_preview_update()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.write_log(f"OK: automatyczna naprawa — {kind}")
        return True

    def apply_all_safe_control_center_fixes(self, rows, parent=None):
        """Stosuje wszystkie jednoznaczne naprawy, bez wielokrotnego poprawiania tej samej pozycji."""
        plans=[]; seen=set()
        for row in rows or []:
            plan=self.preview_control_center_auto_fix(row)
            if not plan: continue
            key=(plan.get("kind"),plan.get("index"),tuple(plan.get("indices",[])),str(plan.get("profile","")))
            if key in seen: continue
            seen.add(key); plans.append((row,plan))
        if not plans:
            messagebox.showinfo("Automatyczne naprawy","Brak bezpiecznych napraw dla aktualnej listy.",parent=parent or self)
            return False
        summary="\n".join(f"• {p['kind']}: {p['description']}" for _,p in plans[:12])
        if len(plans)>12: summary+=f"\n• ... oraz {len(plans)-12} kolejnych"
        if not messagebox.askyesno("Automatyczne naprawy",f"Zostanie wykonanych {len(plans)} napraw:\n\n{summary}\n\nWszystkie zmiany będzie można cofnąć.",parent=parent or self):
            return False
        before=self.make_project_snapshot()
        # Każdy plan stosujemy bez osobnego Undo; na końcu zapisujemy jeden snapshot.
        for row,plan in plans:
            kind=plan["kind"]; item=plan.get("item")
            if kind=="Poza obrysem":
                for axis,old,new in plan["changes"]: item[axis]=round(new,4)
            elif kind=="Cienka ścianka":
                item["depth"]=round(plan["new"],4); item["feature_depth"]=round(plan["new"],4)
            elif kind in ("Brak profilu","Niespójna grupa"):
                profile=plan["profile"]; data=self.get_calibration_profiles().get(profile,{})
                targets=[]
                if kind=="Brak profilu":
                    targets=[(i,(getattr(self,"holes",[]) or [])[i]) for i in plan["indices"]]
                else: targets=plan["members"]
                for i,h in targets:
                    category=self.classify_hole_for_calibration(h); corr=float(data.get(category,0.0) or 0.0)
                    bw=float(h.get("calibration_base_w",h.get("w",0)) or 0); bh=float(h.get("calibration_base_h",h.get("h",bw)) or bw)
                    h.setdefault("calibration_base_w",bw); h.setdefault("calibration_base_h",bh)
                    mode=str(h.get("feature_mode",h.get("mode","cut")) or "cut").lower()
                    if mode in ("cut","recess") or category in ("pin","snap"):
                        h["w"]=round(max(0.1,bw+corr),4); h["h"]=round(max(0.1,bh+corr),4)
                    h["calibration_profile"]=profile; h["calibration_category"]=category; h["calibration_correction"]=round(corr,4)
        self.push_undo_snapshot(before,"automatyczne naprawy Centrum kontroli")
        try:
            self.refresh_holes_tree(); self.draw_preview(); self.schedule_preview_update()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.write_log(f"OK: wykonano {len(plans)} automatycznych napraw")
        messagebox.showinfo("Automatyczne naprawy",f"Wykonano {len(plans)} napraw. Operację można cofnąć.",parent=parent or self)
        return True

    def open_project_control_center(self, parent=None):
        """FIX276Q: wspólny pulpit audytu, korekt i szybkiego przejścia do elementu."""
        win = tk.Toplevel(parent or self)
        win.title("Centrum kontroli projektu")
        win.transient(parent or self); win.grab_set(); win.geometry("1220x720")
        body = ttk.Frame(win, padding=12); body.pack(fill="both", expand=True)

        top = ttk.Frame(body); top.pack(fill="x", pady=(0,10))
        cards = {}
        for title in ("Błędy", "Ostrzeżenia", "Informacje", "Aktywne korekty", "Bez profilu"):
            frame = ttk.LabelFrame(top, text=title, padding=(12,8))
            frame.pack(side="left", fill="x", expand=True, padx=(0,8))
            var = tk.StringVar(value="0")
            ttk.Label(frame, textvariable=var, font=("Segoe UI", 18, "bold")).pack()
            cards[title] = var

        filters = ttk.Frame(body); filters.pack(fill="x", pady=(0,8))
        level_var = tk.StringVar(value="Wszystkie")
        wall_var = tk.StringVar(value="Wszystkie")
        search_var = tk.StringVar(value="")
        ttk.Label(filters, text="Poziom").pack(side="left")
        level_combo = ttk.Combobox(filters, textvariable=level_var, values=("Wszystkie","BŁĄD","OSTRZEŻENIE","INFO"), state="readonly", width=16)
        level_combo.pack(side="left", padx=(5,14))
        ttk.Label(filters, text="Powierzchnia").pack(side="left")
        wall_combo = ttk.Combobox(filters, textvariable=wall_var, state="readonly", width=20)
        wall_combo.pack(side="left", padx=(5,14))
        ttk.Label(filters, text="Szukaj").pack(side="left")
        search_entry = ttk.Entry(filters, textvariable=search_var, width=34)
        search_entry.pack(side="left", padx=(5,14))

        cols=("level","kind","name","wall","group","message")
        tree_frame=ttk.Frame(body); tree_frame.pack(fill="both", expand=True)
        tree=ttk.Treeview(tree_frame,columns=cols,show="headings",selectmode="browse")
        heads={"level":"Poziom","kind":"Rodzaj","name":"Element","wall":"Powierzchnia","group":"Grupa","message":"Opis"}
        widths={"level":90,"kind":155,"name":230,"wall":120,"group":180,"message":410}
        for c in cols:
            tree.heading(c,text=heads[c]); tree.column(c,width=widths[c],anchor="w")
        tree.pack(side="left",fill="both",expand=True)
        sb=ttk.Scrollbar(tree_frame,orient="vertical",command=tree.yview); sb.pack(side="right",fill="y"); tree.configure(yscrollcommand=sb.set)
        tree.tag_configure("BŁĄD",background="#ffd9d9")
        tree.tag_configure("OSTRZEŻENIE",background="#fff0c7")
        tree.tag_configure("INFO",background="#eef5ff")
        state={"rows":[],"visible":{}}

        def refresh(event=None):
            rows=self.collect_calibration_tolerance_audit()
            applied=self.get_applied_calibration_items()
            state["rows"]=rows
            counts={k:sum(1 for r in rows if r["level"]==k) for k in ("BŁĄD","OSTRZEŻENIE","INFO")}
            cards["Błędy"].set(str(counts["BŁĄD"]))
            cards["Ostrzeżenia"].set(str(counts["OSTRZEŻENIE"]))
            cards["Informacje"].set(str(counts["INFO"]))
            cards["Aktywne korekty"].set(str(len(applied)))
            cards["Bez profilu"].set(str(sum(1 for r in rows if r["kind"]=="Brak profilu")))
            walls=["Wszystkie"]+sorted({r["wall"] for r in rows})
            wall_combo.configure(values=walls)
            if wall_var.get() not in walls: wall_var.set("Wszystkie")
            query=search_var.get().strip().lower()
            tree.delete(*tree.get_children()); state["visible"]={}
            for row in rows:
                if level_var.get()!="Wszystkie" and row["level"]!=level_var.get(): continue
                if wall_var.get()!="Wszystkie" and row["wall"]!=wall_var.get(): continue
                hay=" ".join(str(row.get(k,"")) for k in ("kind","name","wall","group","message")).lower()
                if query and query not in hay: continue
                iid=tree.insert("","end",values=tuple(row[c] for c in cols),tags=(row["level"],))
                state["visible"][iid]=row

        def selected_row():
            sel=tree.selection()
            return state["visible"].get(sel[0]) if sel else None

        def goto_selected(event=None):
            row=selected_row()
            if row: self.focus_control_center_item(row, win)

        level_combo.bind("<<ComboboxSelected>>",refresh)
        wall_combo.bind("<<ComboboxSelected>>",refresh)
        search_entry.bind("<KeyRelease>",refresh)
        tree.bind("<Double-1>",goto_selected)

        buttons=ttk.Frame(win,padding=(12,0,12,12)); buttons.pack(fill="x")
        ttk.Button(buttons,text="Przejdź do elementu",command=goto_selected).pack(side="left")
        def fix_selected():
            row=selected_row()
            if row and self.apply_control_center_auto_fix(row,win,True): refresh()
        ttk.Button(buttons,text="Napraw zaznaczony…",command=fix_selected).pack(side="left",padx=(6,0))
        def fix_visible():
            if self.apply_all_safe_control_center_fixes(list(state["visible"].values()),win): refresh()
        ttk.Button(buttons,text="Napraw bezpieczne widoczne…",command=fix_visible).pack(side="left",padx=(6,0))
        ttk.Button(buttons,text="Aktywne korekty…",command=lambda:self.open_calibration_adjustments_manager(win)).pack(side="left",padx=(6,0))
        ttk.Button(buttons,text="Eksport audytu HTML",command=lambda:self.export_calibration_tolerance_audit_html(state["rows"],win)).pack(side="left",padx=(6,0))
        ttk.Button(buttons,text="Odśwież",command=refresh).pack(side="left",padx=(6,0))
        ttk.Button(buttons,text="Zamknij",command=win.destroy).pack(side="right")
        refresh()

    def open_selected_feature_coupon_dialog(self):
        """Testy i kalibracja z zapisywanymi profilami drukarki/materiału."""
        items=self._coupon_selected_holes()
        win=tk.Toplevel(self); win.title("Testy / kalibracja"); win.transient(self); win.grab_set(); win.resizable(True,False)
        body=ttk.Frame(win,padding=12); body.pack(fill="both",expand=True)
        profiles=self.get_calibration_profiles()
        last_profile=str((self.app_config or {}).get("last_calibration_profile","Uniwersalny / PETG"))
        if last_profile not in profiles: last_profile="Uniwersalny / PETG"
        vars={
            "mode":tk.StringVar(value="Otwory"), "profile":tk.StringVar(value=last_profile),
            "plate":tk.StringVar(value="3.0"), "margin":tk.StringVar(value="6.0"),
            "variants":tk.StringVar(value="3"), "step":tk.StringVar(value="0.15"),
            "offset":tk.StringVar(value="0.00"), "spacing":tk.StringVar(value="8.0"),
            "pin_h":tk.StringVar(value="5.0"), "stl":tk.IntVar(value=1),
        }
        modes=("Otwory","Trzpienie","Pasowanie otwór–trzpień","Wkręty M2–M4","Zatrzaski","Wkładki gwintowane M2–M4","Nakrętki sześciokątne M2–M4","Kołki wciskane / rozporowe","Pełny pakiet kalibracyjny")
        ttk.Label(body,text="Tryb testu").grid(row=0,column=0,sticky="w",padx=(0,10),pady=3)
        mode_combo=ttk.Combobox(body,textvariable=vars["mode"],values=modes,state="readonly",width=30); mode_combo.grid(row=0,column=1,columnspan=2,sticky="w",pady=3)
        ttk.Label(body,text="Profil drukarki / materiału").grid(row=1,column=0,sticky="w",padx=(0,10),pady=3)
        profile_combo=ttk.Combobox(body,textvariable=vars["profile"],values=tuple(profiles.keys()),state="readonly",width=30); profile_combo.grid(row=1,column=1,sticky="w",pady=3)
        def refresh_profiles(select_name=None):
            nonlocal profiles
            profiles=self.get_calibration_profiles(); profile_combo.configure(values=tuple(profiles.keys()))
            if select_name in profiles: vars["profile"].set(select_name)
            apply_profile()
        ttk.Button(body,text="Profile…",command=lambda:self.open_calibration_profile_manager(win,refresh_profiles)).grid(row=1,column=2,sticky="w",padx=(6,0))
        ttk.Button(body,text="Zastosuj do projektu…",command=lambda:self.open_apply_calibration_profile_dialog(win,vars["profile"].get())).grid(row=1,column=3,sticky="w",padx=(6,0))
        ttk.Button(body,text="Aktywne korekty…",command=lambda:self.open_calibration_adjustments_manager(win)).grid(row=1,column=4,sticky="w",padx=(6,0))
        ttk.Button(body,text="Audyt tolerancji…",command=lambda:self.open_calibration_tolerance_audit(win)).grid(row=1,column=5,sticky="w",padx=(6,0))
        ttk.Button(body,text="Centrum kontroli…",command=lambda:self.open_project_control_center(win)).grid(row=1,column=6,sticky="w",padx=(6,0))
        def apply_profile(event=None):
            data=profiles.get(vars["profile"].get(),profiles.get("Uniwersalny / PETG",{}))
            vars["step"].set(f"{float(data.get('step',0.15)):.2f}")
            key=self.calibration_offset_key_for_mode(vars["mode"].get())
            vars["offset"].set(f"{float(data.get(key,0.0)):.2f}")
            if not isinstance(getattr(self,"app_config",None),dict): self.app_config={}
            self.app_config["last_calibration_profile"]=vars["profile"].get(); self.save_app_config()
        profile_combo.bind("<<ComboboxSelected>>",apply_profile)
        mode_combo.bind("<<ComboboxSelected>>",apply_profile)
        fields=[("Grubość płytki [mm]","plate"),("Margines [mm]","margin"),("Liczba wariantów","variants"),("Krok wariantów [mm]","step"),("Korekta środka [mm]","offset"),("Odstęp wariantów [mm]","spacing"),("Wysokość trzpienia [mm]","pin_h")]
        for r,(lab,key) in enumerate(fields,start=2):
            ttk.Label(body,text=lab).grid(row=r,column=0,sticky="w",padx=(0,10),pady=3)
            ttk.Entry(body,textvariable=vars[key],width=12).grid(row=r,column=1,sticky="w",pady=3)
        last=len(fields)+2
        ttk.Checkbutton(body,text="Od razu generuj STL przez OpenSCAD",variable=vars["stl"]).grid(row=last,column=0,columnspan=3,sticky="w",pady=(8,4))
        group_name=str(items[0].get("group_name",items[0].get("name","element"))) if items else "zestaw_M2_M4"
        source_text=(f"Elementów w teście: {len(items)}\nŹródło: {group_name}" if items else "Brak zaznaczenia — dostępne są testy systemowe i pełny pakiet")
        ttk.Label(body,text=source_text,foreground="#555555").grid(row=last+1,column=0,columnspan=3,sticky="w",pady=(4,4))
        ttk.Label(body,text="Korekta środka przesuwa cały zestaw wariantów względem wartości nominalnej.",foreground="#555555").grid(row=last+2,column=0,columnspan=3,sticky="w",pady=(0,8))
        def generate():
            try:
                plate=max(float(vars["plate"].get().replace(",",".")),0.8); margin=max(float(vars["margin"].get().replace(",",".")),1.0)
                variants=max(1,min(int(float(vars["variants"].get().replace(",","."))),7)); step=max(float(vars["step"].get().replace(",",".")),0.0)
                offset=float(vars["offset"].get().replace(",",".")); spacing=max(float(vars["spacing"].get().replace(",",".")),1.0); pin_h=max(float(vars["pin_h"].get().replace(",",".")),0.4)
                mode_label=vars["mode"].get(); mode={"Otwory":"otwory","Trzpienie":"trzpienie","Pasowanie otwór–trzpień":"pasowanie","Wkręty M2–M4":"wkrety","Zatrzaski":"zatrzaski","Wkładki gwintowane M2–M4":"wkladki","Nakrętki sześciokątne M2–M4":"nakretki","Kołki wciskane / rozporowe":"kolki","Pełny pakiet kalibracyjny":"pakiet"}.get(mode_label,"otwory")
                if mode not in ("wkrety","zatrzaski","wkladki","nakretki","kolki","pakiet") and not items: raise ValueError("Najpierw zaznacz otwór albo część grupy.")
                profile_data=dict(profiles.get(vars["profile"].get(),{}))
                key=self.calibration_offset_key_for_mode(mode_label); profile_data[key]=offset; profile_data["step"]=step
                if mode=="pakiet":
                    out=self.get_output_dir_safe(); io_fs.ensure_directory(out, parents=True, exist_ok=True)
                    suite_dir,html_path,generated=self.generate_full_calibration_suite(out,items,vars["profile"].get(),profile_data,plate,margin,variants,step,spacing,pin_h,bool(vars["stl"].get()))
                    self.write_log(f"OK: wygenerowano pełny pakiet kalibracyjny: {suite_dir}"); win.destroy()
                    messagebox.showinfo("Pakiet kalibracyjny",f"Zapisano pakiet:\n{suite_dir}\n\nIndeks:\n{html_path}")
                    try:
                        if sys.platform.startswith("win"): os.startfile(str(html_path))
                    except Exception:  # noqa: E722
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    return
                if mode=="wkrety": scad=self.build_screw_thread_test_scad(max(plate,4.0),variants,step,spacing,offset)
                elif mode=="zatrzaski": scad=self.build_snap_fit_test_scad(variants,step,max(plate,2.0),spacing,center_offset=offset)
                elif mode=="wkladki": scad=self.build_heat_set_insert_test_scad(max(plate,6.0),variants,step,spacing,offset)
                elif mode=="nakretki": scad=self.build_hex_nut_pocket_test_scad(max(plate,5.0),variants,step,spacing,offset)
                elif mode=="kolki": scad=self.build_press_fit_pin_test_scad(max(plate,4.0),variants,step,spacing,offset)
                else: scad=self.build_selected_feature_coupon_scad(items,plate,margin,variants,step,spacing,mode,pin_h,offset)
                out=self.get_output_dir_safe(); io_fs.ensure_directory(out, parents=True, exist_ok=True); safe=re.sub(r"[^A-Za-z0-9_-]+","_",group_name).strip("_") or "element"; stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
                suffix={"otwory":"OTWORY","trzpienie":"TRZPIENIE","pasowanie":"PASOWANIE","wkrety":"WKRETY_M2_M4","zatrzaski":"ZATRZASKI","wkladki":"WKLADKI_GWINTOWANE","nakretki":"NAKRETKI_HEX","kolki":"KOLKI_WCISKANE"}[mode]
                scad_path=out/f"TEST_{suffix}_{safe}_{stamp}.scad"; stl_path=scad_path.with_suffix(".stl"); io_fs.save_text(scad_path, scad, encoding='utf-8')
                made_stl=False; err=""
                if vars["stl"].get():
                    try:
                        result=self.run_openscad_stl_export(self.get_openscad_executable(),scad_path,stl_path,timeout=600,stage_text="Generowanie testu STL")
                        made_stl=result.returncode==0 and stl_path.exists() and stl_path.stat().st_size>0
                        if not made_stl: err=(result.stderr or result.stdout or "Nieznany błąd OpenSCAD")[:1000]
                    except Exception as e: err=str(e)
                win.destroy(); msg=f"Zapisano test:\n{scad_path}"
                if made_stl: msg+=f"\n\nSTL:\n{stl_path}"
                elif vars["stl"].get(): msg+=f"\n\nSTL nie powstał:\n{err}"
                messagebox.showinfo("Testy / kalibracja",msg)
                try:
                    if sys.platform.startswith("win"): os.startfile(str(out))
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception as e: messagebox.showerror("Błąd testu",str(e))
        btns=ttk.Frame(body); btns.grid(row=last+3,column=0,columnspan=3,sticky="e",pady=(6,0))
        ttk.Button(btns,text="Anuluj",command=win.destroy).pack(side="right",padx=(6,0)); ttk.Button(btns,text="Generuj",command=generate).pack(side="right")
        apply_profile(); win.bind("<Escape>",lambda e: win.destroy())
