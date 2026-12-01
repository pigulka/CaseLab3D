# -*- coding: utf-8 -*-
"""FIX278W1680 — moduł walidacji projektu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import copy
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import traceback
import webbrowser
import zlib
from datetime import datetime
from pathlib import Path

from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

from caselab_core.mesh_diagnostics import (
    MeshDiagnosticsAnalyzer, assess_mesh, cluster_problem_points, problem_region,
)
from caselab_core.project_feature_locator import annotate_problems
from caselab_core.print_validation_certificate import build_validation_certificate
from caselab_core.stl_provenance import sha256_file, geometry_sha256, compare_package_stls

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.ui_bridge import ui_symbol as _r911_ui_symbol
show_validation_services_center = _r911_ui_symbol("caselab_ui.validation_center_view", "show_validation_services_center")

class AssemblyValidationMixin:
    def _assembly_validation_add(self, rows, status, area, title, detail, value="", action=None, fix=None, marker=None, suggestion=""):
            rows.append({
                "status": status, "area": area, "title": title, "detail": detail, "value": value,
                "action": action, "fix": fix, "marker": marker, "suggestion": suggestion,
            })

    def _assembly_validation_cantilever_rows(self, rows, params, joint_on, wall_left, wall_right):
            """R9.11D: kontrola zatrzasków wspornikowych tymi samymi wzorami co generator."""
            from caselab_geometry import cantilever_snap_planner as planner

            if not joint_on:
                self._assembly_validation_add(
                    rows, "UWAGA", "Zatrzaski wspornikowe", "Zatrzaski nie zostaną wygenerowane",
                    "Zatrzaski wspornikowe wymagają włączonego pióra/rowka połówek (shell_joint_enabled).")
                return
            outward = planner.is_outward(params)
            mode = "B3 — języczek LID na zewnątrz" if outward else "B2 — języczek BODY do wnętrza"
            try:
                clr = float(params.get("shell_cantilever_clearance", 0.25) or 0.25)
            except Exception:
                clr = 0.25
            if clr < 0:
                st = "BŁĄD"
            elif clr < 0.15 or clr > 0.40:
                st = "UWAGA"
            else:
                st = "OK"
            self._assembly_validation_add(
                rows, st, "Zatrzaski wspornikowe", "Luz kieszeni haka",
                f"Luz {clr:.2f} mm (tryb {mode}); dla typowego FDM zacznij od 0,20–0,30 mm.", f"{clr:.2f} mm")

            holes = [dict(item) for item in (params.get("holes") or [])
                     if isinstance(item, dict) and item.get("enabled", True) is not False]
            geometry = planner.snap_geometry(params)
            active = 0
            for side, wall in (("left", wall_left), ("right", wall_right)):
                side_positions = []
                for idx in (1, 2):
                    if not bool(params.get(f"shell_cantilever_{side}_{idx}_enabled", True)):
                        continue
                    try:
                        y_pos = float(params.get(f"shell_cantilever_{side}_y{idx}", -20.0 if idx == 1 else 20.0) or 0.0)
                    except Exception:
                        y_pos = 0.0
                    reasons = planner.block_reasons(params, holes, side, y_pos)
                    if reasons:
                        self._assembly_validation_add(
                            rows, "UWAGA", "Zatrzaski wspornikowe",
                            f"Zatrzask {side.upper()} {idx} zostanie pominięty",
                            f"Y={y_pos:.1f} mm koliduje z: {', '.join(reasons)}. Przesuń zatrzask albo element.")
                    else:
                        side_positions.append(idx)
                if not side_positions:
                    continue
                active += len(side_positions)
                if outward:
                    cs = planner.outward_cross_section(params, wall)
                    hook, cap, requested, tongue = cs["hook_projection"], cs["hook_cap"], cs["requested_hook"], cs["tongue_depth"]
                else:
                    try:
                        requested = max(float(params.get("shell_cantilever_hook", 0.8) or 0.8), 0.10)
                    except Exception:
                        requested = 0.8
                    skin = min(max(0.65, clr + 0.35), max(wall - 0.35, 0.35))
                    cap = max(wall - skin - 0.10, 0.10)
                    hook = min(requested, cap)
                    tongue = max(geometry["thick"], 0.55)
                label = side.upper()
                if requested > cap + 0.005:
                    self._assembly_validation_add(
                        rows, "UWAGA", "Zatrzaski wspornikowe", f"Hak {label} przycięty przez ścianę",
                        f"Zadane zaczepienie {requested:.2f} mm, ściana {wall:.2f} mm pozwala na {cap:.2f} mm. "
                        "Pogrubij ścianę albo zmniejsz hak.", f"{hook:.2f} mm")
                # Szacunek odkształcenia belki wspornikowej: eps = 1.5 * t * y / L^2.
                flex = geometry["z_material1"] - (geometry["split"] if outward else geometry["z_material0"])
                strain = 1.5 * tongue * hook / (flex * flex) if flex > 0 else float("inf")
                st = "UWAGA" if strain > 0.03 else "OK"
                self._assembly_validation_add(
                    rows, st, "Zatrzaski wspornikowe", f"Ugięcie zatrzasku {label}",
                    f"Hak {hook:.2f} mm, grubość języczka {tongue:.2f} mm, długość pracująca {flex:.1f} mm; "
                    f"szacowane odkształcenie {strain * 100:.1f} % "
                    + ("(powyżej ~3 % PLA może pękać przy montażu — wydłuż języczek albo zmniejsz hak)." if st == "UWAGA"
                       else "(w typowym zakresie dla PLA/PETG)."),
                    f"{strain * 100:.1f} %")
            if active == 0:
                self._assembly_validation_add(
                    rows, "UWAGA", "Zatrzaski wspornikowe", "Brak aktywnych zatrzasków",
                    "Wszystkie pozycje LEFT/RIGHT są wyłączone albo kolidują; połówki trzyma tylko pióro/rowek.")

    def _assembly_validation_rows(self, params):
            """Analityczna kontrola funkcjonalnego złożenia bez modyfikacji projektu."""
            rows=[]
            def f(key, default=0.0):
                try: return float(params.get(key, default) or default)
                except Exception: return float(default)
            def b(key, default=False): return bool(params.get(key, default))
            case_w, case_l, case_h = f("case_w", 80), f("case_l", 100), f("case_h", 30)
            wf, wb, wl, wr = f("wall_front", f("wall",2)), f("wall_back", f("wall",2)), f("wall_left", f("wall",2)), f("wall_right", f("wall",2))
            bottom, lid_th = f("bottom",2), f("lid_th",2)
            inner_w=max(case_w-wl-wr,0); inner_l=max(case_l-wf-wb,0); inner_h=max(case_h-bottom-lid_th,0)
            two=b("shell_two_halves",False)
            split=f("shell_split_z",case_h*0.6)
            # Obudowa i podział
            if min(case_w,case_l,case_h,inner_w,inner_l,inner_h)<=0:
                self._assembly_validation_add(rows,"BŁĄD","Obudowa","Nieprawidłowa przestrzeń obudowy",f"Wnętrze {inner_w:.2f} × {inner_l:.2f} × {inner_h:.2f} mm.")
            else:
                self._assembly_validation_add(rows,"OK","Obudowa","Przestrzeń wewnętrzna",f"Dostępne wnętrze: {inner_w:.2f} × {inner_l:.2f} × {inner_h:.2f} mm.")
            if two:
                lower_inside=split-bottom
                upper_inside=case_h-split-lid_th
                if lower_inside<=0 or upper_inside<=0:
                    self._assembly_validation_add(rows,"BŁĄD","BODY/LID","Linia podziału poza bezpiecznym zakresem",f"Dolna przestrzeń {lower_inside:.2f} mm, górna {upper_inside:.2f} mm.")
                else:
                    self._assembly_validation_add(rows,"OK","BODY/LID","Podział dwóch połówek",f"Dolna przestrzeń {lower_inside:.2f} mm, górna {upper_inside:.2f} mm.")
                if b("shell_joint_enabled",True):
                    clr=f("shell_joint_clearance",.30); th=f("shell_joint_th",1.2); h=f("shell_joint_h",2.0)
                    if clr<0.12: st="BŁĄD"
                    elif clr<0.20 or clr>0.55: st="UWAGA"
                    else: st="OK"
                    self._assembly_validation_add(rows,st,"Pióro/rowek","Luz połączenia połówek",f"Łączny luz {clr:.2f} mm ({clr/2:.2f} mm/stronę); pióro {th:.2f} × {h:.2f} mm.",f"{clr:.2f} mm")
                    minwall=min(wf,wb,wl,wr)
                    if th>=minwall-0.25:
                        self._assembly_validation_add(rows,"UWAGA","Pióro/rowek","Mały zapas ściany przy rowku",f"Najcieńsza ściana {minwall:.2f} mm, pióro {th:.2f} mm.")
                cant_on=b("shell_cantilever_enabled",False)
                # R9.11D (L1): zatrzaski wspornikowe ZASTĘPUJĄ kulkowe/RIDGE
                # (generator: shell_snap_enabled && !shell_cantilever_enabled),
                # więc przy włączonym wsporniku kontrolujemy wspornik.
                if cant_on:
                    self._assembly_validation_cantilever_rows(rows, params, b("shell_joint_enabled",True), wl, wr)
                elif b("shell_snap_enabled",True):
                    d=f("shell_snap_d",1.6); proj=f("shell_snap_projection",.45); clr=f("shell_snap_clearance",.20)
                    ridge_on=b("shell_snap_ridge_enabled",False)
                    # W1746B3Y1: stary walidator punktowych kulek traktował luz <0.08 mm
                    # jako błąd i <0.15 mm jako ostrzeżenie. Dla szerokiego progu RIDGE
                    # jest to niewłaściwe: 0.05–0.10 mm jest celowym zakresem strojenia
                    # zatrzasku FDM. Nie wymuszamy więc sztucznego minimum 0.10 mm.
                    if ridge_on:
                        if clr < 0.0: st="BŁĄD"
                        elif clr < 0.03 or clr > 0.30: st="UWAGA"
                        else: st="OK"
                        self._assembly_validation_add(rows,st,"Zatrzaski RIDGE","Pasowanie progu RIDGE",f"Próg {d:.2f} mm, wysunięcie {proj:.2f} mm, luz X/Y gniazda {clr:.2f} mm.")
                    else:
                        if clr<0.08 or proj>=d*0.55: st="BŁĄD"
                        elif clr<0.15 or clr>0.45 or proj>d*0.40: st="UWAGA"
                        else: st="OK"
                        self._assembly_validation_add(rows,st,"Zatrzaski","Pasowanie zatrzasków",f"Ø {d:.2f} mm, wysunięcie {proj:.2f} mm, luz kieszeni {clr:.2f} mm.")
            else:
                gap=f("lid_gap",.3); snapclr=f("body_snap_clearance",.25)
                self._assembly_validation_add(rows,"OK" if .18<=gap<=.55 else "UWAGA","BODY/LID","Luz klasycznej pokrywki",f"Luz obwodowy {gap:.2f} mm.")
                if b("lid_snap_enabled",False):
                    self._assembly_validation_add(rows,"OK" if .12<=snapclr<=.45 else "UWAGA","Zatrzaski","Luz zatrzasków klasycznej pokrywki",f"Luz {snapclr:.2f} mm.")
            # Panele — X/Z są współrzędnymi środka panelu, tak samo jak w OpenSCAD.
            pclr=f("panel_clearance",.25); ppclr=f("panel_pocket_clearance",.25)
            inner_x1=-case_w/2.0+wl; inner_x2=case_w/2.0-wr
            for side,label,wallw in (("front","FRONT",wf),("back","BACK",wb)):
                if not b(f"{side}_panel_enabled",False):
                    continue
                pw=f(f"{side}_panel_w",0); ph=f(f"{side}_panel_h",0)
                px=f(f"{side}_panel_x",0); pz=f(f"{side}_panel_z",0)
                panel_x1=px-pw/2.0; panel_x2=px+pw/2.0
                panel_z1=pz-ph/2.0; panel_z2=pz+ph/2.0
                clear_l=panel_x1-inner_x1; clear_r=inner_x2-panel_x2
                clear_b=panel_z1; clear_t=case_h-panel_z2
                if min(clear_l,clear_r,clear_b,clear_t) < -0.01:
                    self._assembly_validation_add(
                        rows,"BŁĄD",f"Panel {label}","Panel wychodzi poza obudowę",
                        f"Zakres X={panel_x1:.2f}…{panel_x2:.2f} mm, Z={panel_z1:.2f}…{panel_z2:.2f} mm; "
                        f"luzy L={clear_l:.2f}, R={clear_r:.2f}, dół={clear_b:.2f}, góra={clear_t:.2f} mm."
                    )
                else:
                    st="OK" if min(clear_l,clear_r,clear_b,clear_t)>=0.5 else "UWAGA"
                    self._assembly_validation_add(
                        rows,st,f"Panel {label}","Panel mieści się w obudowie",
                        f"Zakres X={panel_x1:.2f}…{panel_x2:.2f} mm, Z={panel_z1:.2f}…{panel_z2:.2f} mm; "
                        f"minimalny zapas {min(clear_l,clear_r,clear_b,clear_t):.2f} mm."
                    )
                if pclr<.12 or ppclr<.10: st="BŁĄD"
                elif pclr<.20 or pclr>.55 or ppclr>.60: st="UWAGA"
                else: st="OK"
                self._assembly_validation_add(rows,st,f"Panel {label}","Luzy montażowe panelu",f"Luz panelu {pclr:.2f} mm; luz kieszeni {ppclr:.2f} mm.")
            # PCB i elektronika — kontrola asymetrycznych ścian oraz stref wolnego środka paneli.
            if b("pcb_board_enabled",False):
                x,y,w,l,z,th=f("pcb_board_x"),f("pcb_board_y"),f("pcb_board_w",50),f("pcb_board_l",80),f("pcb_board_z",10),f("pcb_board_th",1.6)
                pcb_x1=x-w/2.0; pcb_x2=x+w/2.0; pcb_y1=y-l/2.0; pcb_y2=y+l/2.0
                inner_y1=-case_l/2.0+wf; inner_y2=case_l/2.0-wb
                clear_left=pcb_x1-inner_x1; clear_right=inner_x2-pcb_x2
                clear_front=pcb_y1-inner_y1; clear_back=inner_y2-pcb_y2

                front_relief=(b("front_panel_enabled",False) and b("front_panel_near_pcb",False)
                              and f("front_panel_center_relief_w",0)>=w-0.25)
                back_relief=(b("back_panel_enabled",False) and b("back_panel_near_pcb",False)
                             and f("back_panel_center_relief_w",0)>=w-0.25)
                front_intrusion=max(0.0,-clear_front); back_intrusion=max(0.0,-clear_back)
                front_allowed=front_relief and front_intrusion<=wf+0.01
                back_allowed=back_relief and back_intrusion<=wb+0.01

                hard_collision=(clear_left < -0.01 or clear_right < -0.01
                                or (clear_front < -0.01 and not front_allowed)
                                or (clear_back < -0.01 and not back_allowed))
                if hard_collision:
                    self._assembly_validation_add(
                        rows,"BŁĄD","PCB","PCB koliduje ze ścianą",
                        f"Luzy: LEFT={clear_left:.2f}, RIGHT={clear_right:.2f}, FRONT={clear_front:.2f}, BACK={clear_back:.2f} mm."
                    )
                else:
                    notes=[]
                    if front_allowed:
                        notes.append(f"FRONT: celowe wejście {front_intrusion:.2f} mm w wolny środek panelu")
                    if back_allowed:
                        notes.append(f"BACK: celowe wejście {back_intrusion:.2f} mm w wolny środek panelu")
                    positive=[clear_left,clear_right]
                    if not front_allowed: positive.append(clear_front)
                    if not back_allowed: positive.append(clear_back)
                    min_clear=min(positive) if positive else 0.0
                    st="OK" if min_clear>=0.25 else "UWAGA"
                    detail=(f"Luzy: LEFT={clear_left:.2f}, RIGHT={clear_right:.2f}, FRONT={clear_front:.2f}, BACK={clear_back:.2f} mm.")
                    if notes: detail += " " + "; ".join(notes) + "."
                    self._assembly_validation_add(rows,st,"PCB","PCB mieści się w przewidzianej strefie montażowej",detail)
                top_h=f("pcb_components_top_h",0); bottom_h=f("pcb_components_bottom_h",0)
                pcb_bottom=z-bottom_h; pcb_top=z+th+top_h
                available_top=(split if two else case_h-lid_th)
                if pcb_bottom<0 or pcb_top>available_top:
                    self._assembly_validation_add(rows,"BŁĄD","PCB","Kolizja pionowa stosu PCB",f"Zakres PCB/elementów {pcb_bottom:.2f}…{pcb_top:.2f} mm; dostępne 0…{available_top:.2f} mm.")
                else:
                    clearance_top=available_top-pcb_top
                    st="OK" if clearance_top>=1.0 else "UWAGA"
                    self._assembly_validation_add(rows,st,"PCB","Luz nad elektroniką",f"Do górnej części pozostaje {clearance_top:.2f} mm.")
                if b("battery_lipo_enabled",False):
                    bx,by,bw,bl,bh=f("battery_lipo_x"),f("battery_lipo_y"),f("battery_lipo_w",35),f("battery_lipo_l",50),f("battery_lipo_h",6)
                    bside_x=(inner_w-bw)/2-abs(bx); bside_y=(inner_l-bl)/2-abs(by)
                    if bside_x<0 or bside_y<0:
                        self._assembly_validation_add(rows,"BŁĄD","LiPo","LiPo wychodzi poza wnętrze",f"Luz X={bside_x:.2f}, Y={bside_y:.2f} mm.")
                    else:
                        self._assembly_validation_add(rows,"OK" if min(bside_x,bside_y)>=1 else "UWAGA","LiPo","Luz LiPo do ścian",f"Luz X={bside_x:.2f}, Y={bside_y:.2f} mm.")
                    required=bh+f("battery_lipo_clearance",.8)
                    actual=z-bottom_h
                    reserve=actual-required
                    st="BŁĄD" if reserve < -0.01 else ("UWAGA" if reserve < .25 else "OK")
                    self._assembly_validation_add(
                        rows,st,"LiPo/PCB","Luz pionowy LiPo pod PCB",
                        f"Dostępne {actual:.2f} mm, wymagane {required:.2f} mm; rezerwa {reserve:.2f} mm."
                    )
                    # rzut XY PCB/LiPo
                    overlap_x=max(0,min(x+w/2,bx+bw/2)-max(x-w/2,bx-bw/2)); overlap_y=max(0,min(y+l/2,by+bl/2)-max(y-l/2,by-bl/2))
                    if overlap_x>0 and overlap_y>0:
                        self._assembly_validation_add(rows,"OK" if actual>=required else "BŁĄD","LiPo/PCB","Nakładanie rzutu LiPo i PCB",f"Wspólny rzut {overlap_x:.2f} × {overlap_y:.2f} mm; rozdzielenie pionowe oceniono powyżej.")
            # Wyświetlacz LID
            if b("lid_display_enabled",False):
                ww,wh=f("lid_display_window_w",0),f("lid_display_window_h",0)
                if ww>inner_w or wh>inner_l:
                    self._assembly_validation_add(rows,"BŁĄD","Wyświetlacz","Okno wyświetlacza przekracza wnętrze LID",f"Okno {ww:.2f} × {wh:.2f} mm; wnętrze {inner_w:.2f} × {inner_l:.2f} mm.")
                else:
                    self._assembly_validation_add(rows,"OK","Wyświetlacz","Okno wyświetlacza mieści się w LID",f"Okno {ww:.2f} × {wh:.2f} mm.")
            rows = self._enrich_assembly_validation_rows(rows, params)
            return self._apply_assembly_warning_acceptances(rows)

    def _enrich_assembly_validation_rows(self, rows, params):
            """FIX278W140: przypisuje wynikom działania, znaczniki i bezpieczne poprawki."""
            def f(key, default=0.0):
                try: return float(params.get(key, default) or default)
                except Exception: return float(default)
            case_w, case_l, case_h = f("case_w",80), f("case_l",100), f("case_h",30)
            split=f("shell_split_z",case_h*0.6)
            pcb=(f("pcb_board_x"),f("pcb_board_y"),f("pcb_board_z"))
            lipo=(f("battery_lipo_x"),f("battery_lipo_y"),max(0.0,f("battery_lipo_h",6)/2.0))
            display=(f("lid_display_window_x"),f("lid_display_window_y"),case_h)
            for row in rows:
                area=str(row.get("area", "")); title=str(row.get("title", "")); status=row.get("status")
                key=f"{area} {title}".lower()
                if "pióro/rowek" in key:
                    row["action"]={"tab":"tab_case","field":"shell_joint_clearance"}
                    row["marker"]=(0.0,0.0,split)
                    if "luz" in key and status != "OK":
                        row["fix"]={"shell_joint_clearance":0.30}
                        row["suggestion"]="Ustaw typowy łączny luz pióro–rowek 0,30 mm (0,15 mm/stronę)."
                    elif "zapas ściany" in key:
                        row["suggestion"]="Zmniejsz grubość pióra albo zwiększ grubość najcieńszej ściany."
                elif "zatrzask" in key:
                    row["action"]={"tab":"tab_case","field":"shell_snap_clearance"}
                    row["marker"]=(case_w/2.0,0.0,split)
                    if status != "OK":
                        row["fix"]={"shell_snap_clearance":0.20}
                        row["suggestion"]="Przywróć bezpieczny luz kieszeni zatrzasku 0,20 mm."
                elif "panel front" in key:
                    field="panel_clearance" if "luz" in key else "front_panel_w"
                    row["action"]={"tab":"tab_panels","field":field}
                    row["marker"]=(f("front_panel_x"),-case_l/2.0,f("front_panel_z"))
                    if "luz" in key and status != "OK":
                        row["fix"]={"panel_clearance":0.25,"panel_pocket_clearance":0.25}
                        row["suggestion"]="Ustaw luz panelu i kieszeni po 0,25 mm."
                elif "panel back" in key:
                    field="panel_clearance" if "luz" in key else "back_panel_w"
                    row["action"]={"tab":"tab_panels","field":field}
                    row["marker"]=(f("back_panel_x"),case_l/2.0,f("back_panel_z"))
                    if "luz" in key and status != "OK":
                        row["fix"]={"panel_clearance":0.25,"panel_pocket_clearance":0.25}
                        row["suggestion"]="Ustaw luz panelu i kieszeni po 0,25 mm."
                elif area == "PCB" or key.startswith("pcb "):
                    field="pcb_board_z" if "pion" in key or "nad elektronik" in key else "pcb_board_x"
                    row["action"]={"tab":"tab_pcb","field":field}
                    row["marker"]=pcb
                    if "koliduje ze ścianą" in key:
                        row["fix"]={"pcb_board_x":0.0,"pcb_board_y":0.0}
                        row["suggestion"]="Wycentruj PCB w osi X/Y; potem dopasuj ręcznie złącza do paneli."
                    elif "luz nad elektroniką" in key and status != "OK":
                        row["suggestion"]="Obniż PCB, zmniejsz wysokość komponentów albo zwiększ wysokość obudowy."
                elif "lipo/pcb" in key:
                    row["action"]={"tab":"tab_lipo","field":"battery_lipo_clearance"}
                    row["marker"]=((pcb[0]+lipo[0])/2.0,(pcb[1]+lipo[1])/2.0,lipo[2])
                    if status != "OK":
                        row["suggestion"]="Zwiększ wysokość słupków PCB albo zmniejsz wysokość/clearance LiPo."
                elif area == "LiPo" or key.startswith("lipo "):
                    row["action"]={"tab":"tab_lipo","field":"battery_lipo_x"}
                    row["marker"]=lipo
                    if "wychodzi poza" in key:
                        row["fix"]={"battery_lipo_x":0.0,"battery_lipo_y":0.0}
                        row["suggestion"]="Wycentruj LiPo w obudowie; potem sprawdź kolizję z PCB."
                elif "wyświetlacz" in key:
                    row["action"]={"tab":"tab_tft","field":"lid_display_window_w"}
                    row["marker"]=display
                    if status != "OK":
                        row["suggestion"]="Zmniejsz okno albo zwiększ wymiary obudowy/LID."
                elif "linia podziału" in key or "podział dwóch połówek" in key:
                    row["action"]={"tab":"tab_case","field":"shell_split_z"}
                    row["marker"]=(0.0,0.0,split)
                    if status == "BŁĄD":
                        bottom=f("bottom",2); roof=f("shell_upper_top_th",f("lid_th",2.4))
                        lo=bottom+1.0; hi=case_h-roof-1.0
                        if hi>lo: row["fix"]={"shell_split_z":round((lo+hi)/2.0,3)}
                        row["suggestion"]="Przenieś linię podziału pomiędzy dno i dach z co najmniej 1 mm zapasu."
                elif "obudowa" in key or "przestrzeń wewnętrzna" in key:
                    row["action"]={"tab":"tab_case","field":"case_w"}
                    row["marker"]=(0.0,0.0,case_h/2.0)
            return rows

    def _assembly_show_row_on_preview(self, row):
            marker=(row or {}).get("marker")
            if not marker:
                messagebox.showinfo("Walidacja złożenia","Ta kontrola nie ma jednoznacznego punktu do pokazania.",parent=self)
                return False
            try:
                p={"center":marker,"type":row.get("title","kontrola złożenia"),"region":row.get("area",""),"count":1}
                params=self.read_params(); cw=float(params.get("case_w",80) or 80); cl=float(params.get("case_l",100) or 100); ch=float(params.get("case_h",30) or 30)
                item={"metrics":{"bounds":(-cw/2,cw/2,-cl/2,cl/2,0,ch)}}
                self._show_geometry_problem_on_preview(p,item)
                return True
            except Exception as e:
                self.log_exception("assembly_show_row_on_preview",e); return False

    def _assembly_go_to_row(self, row):
            action=(row or {}).get("action") or {}
            if not action:
                messagebox.showinfo("Walidacja złożenia","Ta kontrola nie ma przypisanego pola ustawień.",parent=self)
                return False
            return self._jump_to_preflight_widget(action.get("tab"),action.get("field"),action.get("attr"))

    def _assembly_apply_safe_fixes(self, rows, parent=None):
            if self._project_edit_is_locked():
                messagebox.showwarning("Walidacja złożenia","Projekt jest zablokowany. Odblokuj edycję przed poprawkami.",parent=parent or self); return False
            fixes={}
            for row in rows or []:
                if row.get("status") == "OK": continue
                for key,val in ((row.get("fix") or {}).items()): fixes[key]=val
            if not fixes:
                messagebox.showinfo("Walidacja złożenia","Brak jednoznacznych, bezpiecznych poprawek dla aktualnych wyników.",parent=parent or self); return False
            preview="\n".join(f"• {k} → {v:g} mm" if isinstance(v,(int,float)) else f"• {k} → {v}" for k,v in fixes.items())
            if not messagebox.askyesno("Bezpieczne poprawki złożenia",f"Program zastosuje {len(fixes)} poprawek jako jeden krok Cofnij:\n\n{preview}\n\nKontynuować?",parent=parent or self): return False
            before=self.make_project_snapshot()
            for key,val in fixes.items(): self.set_entry_value(key,val)
            self.push_undo_snapshot(before,"bezpieczne poprawki walidacji złożenia")
            try: self.draw_preview(); self.schedule_preview_update()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.write_log(f"Walidacja złożenia: zastosowano {len(fixes)} bezpiecznych poprawek")
            return True

    def _assembly_warning_key(self, row):
            """Stały identyfikator rodzaju kontroli, niezależny od wartości liczbowych."""
            raw = f"{(row or {}).get('area','')}|{(row or {}).get('title','')}"
            return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()[:20]

    def _assembly_warning_fingerprint(self, row):
            """Odcisk konkretnego wyniku. Zmiana wartości w detail automatycznie unieważnia akceptację."""
            raw = "|".join([
                str((row or {}).get("area", "")),
                str((row or {}).get("title", "")),
                str((row or {}).get("detail", "")),
                str((row or {}).get("value", "")),
            ])
            return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()

    def _apply_assembly_warning_acceptances(self, rows):
            accepted = dict(getattr(self, "project_assembly_warning_acceptances", {}) or {})
            valid_keys = set()
            for row in rows or []:
                if row.get("status") != "UWAGA":
                    continue
                key = self._assembly_warning_key(row)
                fp = self._assembly_warning_fingerprint(row)
                valid_keys.add(key)
                item = accepted.get(key)
                stored_fp = item.get("fingerprint") if isinstance(item, dict) else item
                if stored_fp == fp:
                    row["original_status"] = "UWAGA"
                    row["status"] = "AKCEPTOWANO"
                    row["accepted_warning"] = True
                    note = item.get("note", "Potwierdzone fizycznym wydrukiem") if isinstance(item, dict) else "Potwierdzone fizycznym wydrukiem"
                    row["acceptance_note"] = note
            # Nie kasujemy automatycznie starych wpisów: mogą znów pasować po cofnięciu parametrów.
            return rows

    def _accept_assembly_warning(self, row, parent=None):
            if not row or row.get("status") not in ("UWAGA", "AKCEPTOWANO"):
                messagebox.showinfo("Walidacja złożenia", "Wybierz ostrzeżenie, które zostało potwierdzone fizycznym wydrukiem.", parent=parent or self)
                return False
            if self._project_edit_is_locked():
                messagebox.showwarning("Walidacja złożenia", "Projekt jest zablokowany. Odblokuj go, aby zapisać akceptację.", parent=parent or self)
                return False
            if row.get("status") == "AKCEPTOWANO":
                return True
            if not messagebox.askyesno(
                "Akceptacja ostrzeżenia",
                f"Czy to ostrzeżenie zostało sprawdzone na fizycznym wydruku?\n\n{row.get('area')} — {row.get('title')}\n{row.get('detail')}\n\n"
                "Akceptacja będzie ważna tylko dla dokładnie tego wyniku. Zmiana parametrów automatycznie ją unieważni.",
                parent=parent or self,
            ):
                return False
            before = self.make_project_snapshot()
            key = self._assembly_warning_key(row)
            self.project_assembly_warning_acceptances[key] = {
                "fingerprint": self._assembly_warning_fingerprint(row),
                "note": "Potwierdzone fizycznym wydrukiem",
                "accepted_at": datetime.now().isoformat(timespec="seconds"),
            }
            self.push_undo_snapshot(before, "akceptacja ostrzeżenia złożenia")
            self.write_log(f"Walidacja złożenia: zaakceptowano ostrzeżenie {row.get('area')} — {row.get('title')}")
            return True

    def _revoke_assembly_warning_acceptance(self, row, parent=None):
            if not row:
                return False
            key = self._assembly_warning_key(row)
            if key not in getattr(self, "project_assembly_warning_acceptances", {}):
                messagebox.showinfo("Walidacja złożenia", "Wybrana kontrola nie ma zapisanej akceptacji.", parent=parent or self)
                return False
            if self._project_edit_is_locked():
                messagebox.showwarning("Walidacja złożenia", "Projekt jest zablokowany.", parent=parent or self)
                return False
            before = self.make_project_snapshot()
            self.project_assembly_warning_acceptances.pop(key, None)
            self.push_undo_snapshot(before, "cofnięcie akceptacji ostrzeżenia złożenia")
            self.write_log(f"Walidacja złożenia: cofnięto akceptację {row.get('area')} — {row.get('title')}")
            return True

    def _format_assembly_validation_report(self, rows):
            counts={"OK":0,"UWAGA":0,"AKCEPTOWANO":0,"BŁĄD":0}
            for r in rows: counts[r["status"]]=counts.get(r["status"],0)+1
            final="ZŁOŻENIE GOTOWE" if counts["BŁĄD"]==0 and counts["UWAGA"]==0 else ("ZŁOŻENIE WYMAGA KONTROLI" if counts["BŁĄD"]==0 else "ZŁOŻENIE NIEGOTOWE")
            lines=[f"CASELAB 3D {self.APP_VERSION_LABEL}","MEGA — WALIDACJA FUNKCJONALNEGO ZŁOŻENIA","="*72,f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",""]
            for r in rows:
                lines.append(f"[{r['status']}] {r['area']} — {r['title']}")
                lines.append(f"  {r['detail']}")
                if r.get("accepted_warning"):
                    lines.append(f"  Akceptacja projektowa: {r.get('acceptance_note', 'potwierdzone wydrukiem')}.")
                elif r.get("suggestion"):
                    lines.append(f"  Sugerowana korekta: {r['suggestion']}")
                lines.append("")
            lines += ["="*72,"PODSUMOWANIE",f"OK: {counts['OK']} | Akceptowane: {counts['AKCEPTOWANO']} | Ostrzeżenia: {counts['UWAGA']} | Błędy: {counts['BŁĄD']}",f"STATUS: {final}"]
            return "\n".join(lines), final, counts

    def _show_assembly_validation_results(self, rows, report, final_status, report_path):
            win=tk.Toplevel(self); win.title(f"Aktywna walidacja złożenia — {self.APP_VERSION_LABEL}"); win.geometry("1240x780"); win.transient(self)
            head=ttk.Frame(win,padding=10); head.pack(fill="x")
            ttk.Label(head,text=final_status,font=("Segoe UI",14,"bold")).pack(side="left")
            bad=sum(1 for r in rows if r.get("status") in ("UWAGA","BŁĄD")); accepted=sum(1 for r in rows if r.get("status")=="AKCEPTOWANO"); fixable=sum(1 for r in rows if r.get("status") in ("UWAGA","BŁĄD") and r.get("fix"))
            ttk.Label(head,text=f"  Problemy: {bad} | zaakceptowane: {accepted} | bezpieczne poprawki: {fixable}").pack(side="left")
            cols=("status","area","title","detail","action")
            tree=ttk.Treeview(win,columns=cols,show="headings",height=18)
            for c,t,w in (("status","Status",80),("area","Obszar",130),("title","Kontrola",230),("detail","Wynik",555),("action","Działanie",170)):
                tree.heading(c,text=t); tree.column(c,width=w,anchor="w")
            tree.pack(fill="both",expand=True,padx=10,pady=(0,8))
            row_map={}
            for i,r in enumerate(rows):
                iid=str(i); row_map[iid]=r
                action=[]
                if r.get("action"): action.append("przejdź")
                if r.get("marker"): action.append("pokaż")
                if r.get("fix") and r.get("status") in ("UWAGA","BŁĄD"): action.append("auto-fix")
                if r.get("status")=="UWAGA": action.append("zaakceptuj wydruk")
                if r.get("status")=="AKCEPTOWANO": action.append("cofnij akceptację")
                tree.insert("","end",iid=iid,values=(r["status"],r["area"],r["title"],r["detail"]," / ".join(action) or "informacja"))
            detail_var=tk.StringVar(value="Wybierz wynik, aby zobaczyć zalecenie.")
            detail=ttk.Label(win,textvariable=detail_var,wraplength=1180,justify="left",padding=(10,4)); detail.pack(fill="x")
            def selected_row():
                sel=tree.selection(); return row_map.get(sel[0]) if sel else None
            def update_detail(event=None):
                r=selected_row()
                if not r: return
                if r.get("accepted_warning"):
                    detail_var.set(f"{r.get('area')} — {r.get('title')}: {r.get('detail')}\nAKCEPTOWANO: {r.get('acceptance_note', 'potwierdzone fizycznym wydrukiem')}")
                else:
                    extra=r.get("suggestion") or "Brak dodatkowej sugestii."
                    detail_var.set(f"{r.get('area')} — {r.get('title')}: {r.get('detail')}\nSugerowana korekta: {extra}")
            def go_to():
                r=selected_row()
                if r: self._assembly_go_to_row(r)
            def show_on_preview():
                r=selected_row()
                if r: self._assembly_show_row_on_preview(r)
            def apply_fixes():
                if self._assembly_apply_safe_fixes(rows,parent=win):
                    win.destroy(); self.after(120,self.run_assembly_validation)
            def accept_warning():
                r=selected_row()
                if r and self._accept_assembly_warning(r,parent=win):
                    win.destroy(); self.after(120,self.run_assembly_validation)
            def revoke_warning():
                r=selected_row()
                if r and self._revoke_assembly_warning_acceptance(r,parent=win):
                    win.destroy(); self.after(120,self.run_assembly_validation)
            tree.bind("<<TreeviewSelect>>",update_detail)
            tree.bind("<Double-1>",lambda e:go_to())
            if tree.get_children(): tree.selection_set(tree.get_children()[0]); update_detail()
            txt=tk.Text(win,height=8,wrap="word"); txt.pack(fill="x",padx=10,pady=(4,8)); txt.insert("1.0",report); txt.configure(state="disabled")
            bar=ttk.Frame(win,padding=(10,0,10,10)); bar.pack(fill="x")
            ttk.Button(bar,text="Pokaż obszar",command=show_on_preview).pack(side="left")
            ttk.Button(bar,text="Przejdź do parametru",command=go_to).pack(side="left",padx=6)
            ttk.Button(bar,text="Napraw bezpieczne",command=apply_fixes).pack(side="left",padx=6)
            ttk.Button(bar,text="Akceptuj po wydruku",command=accept_warning).pack(side="left",padx=6)
            ttk.Button(bar,text="Cofnij akceptację",command=revoke_warning).pack(side="left",padx=6)
            ttk.Button(bar,text="Kopiuj raport",command=lambda:(self.clipboard_clear(),self.clipboard_append(report))).pack(side="left",padx=6)
            ttk.Button(bar,text="Otwórz raport",command=lambda:self.open_path_default(report_path)).pack(side="left")
            ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")

    def _build_w360_project_validation_report(self):
            params = self.read_params()
            constraints = self.validate_project_constraints(params)
            report = self.project_controller.validate_project(
                params=params,
                holes=getattr(self, "holes", []),
                texts=getattr(self, "texts", []),
                constraints=getattr(self, "project_constraints", []),
                external_constraint_issues=constraints,
            )
            self.last_validation_reports["project"] = report
            return report

    def show_validation_services_center(self):
            """W370: Centrum walidacji dostarczane przez niezależny moduł UI."""
            return show_validation_services_center(self)

    def run_assembly_validation(self):
            """FIX278W360: walidacja złożenia przez niezależny AssemblyValidationService."""
            if not self.commit_pending_element_editors("Walidacja złożenia", parent=self, interactive=True):
                return False
            try:
                params = self.read_params()
                validation = self.project_controller.validate_assembly(params)
                self.last_validation_reports["assembly"] = validation
                rows = validation.to_legacy_rows()
                report = validation.to_text(
                    title=f"CASELAB 3D {self.APP_VERSION_LABEL}\nMEGA — WALIDACJA FUNKCJONALNEGO ZŁOŻENIA"
                )
                final_status = validation.display_status
                counts = validation.legacy_counts()
                out_dir = self.get_output_dir_safe(); io_fs.ensure_directory(out_dir / 'REPORTS', parents=True, exist_ok=True)
                base = self.get_base_filename() or "projekt"
                report_path = out_dir / "REPORTS" / f"{base}_ASSEMBLY_VALIDATION_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                try:
                    self._atomic_write_text_file(report_path, report)
                except Exception:
                    io_fs.save_text(report_path, report, encoding='utf-8')
                self._show_assembly_validation_results(rows, report, final_status, report_path)
                self.write_log(f"Walidacja złożenia W360: {final_status}; raport: {report_path}")
                return not validation.has_errors
            except Exception as e:
                self.log_exception("run_assembly_validation", e)
                messagebox.showerror("Walidacja złożenia", str(e))
                return False
