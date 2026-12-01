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
from html import escape as html_escape

class DigitalTwinMixin:
    def _digital_twin_components(self, params=None):
            """Buduje uproszczony model 2.5D z aktywnych elementów projektu."""
            if params is None:
                params = self.read_params()
            def b(key, default=False): return bool(params.get(key, default))
            def f(key, default=0.0):
                try: return float(params.get(key, default) or default)
                except Exception: return float(default)
            cw, cl = f("case_w", 80), f("case_l", 100)
            comps=[]
            def add(cid,label,kind,x,y,w,h,order,color,detail=""):
                comps.append({"id":cid,"label":label,"kind":kind,"x":x,"y":y,"w":max(.1,w),"h":max(.1,h),"order":order,"color":color,"detail":detail})
            add("body","BODY / dolna połówka","shell",0,0,cw,cl,1,"#4f81bd",f"Obrys {cw:.1f} × {cl:.1f} mm")
            if self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID")):
                add("lid","Górna połówka","lid",0,0,cw,cl,8,"#7f9fd4","Górna połówka obudowy")
            else:
                add("lid","LID","lid",0,0,cw,cl,8,"#7f9fd4","Pokrywka obudowy")
            if b("battery_lipo_enabled"):
                add("lipo","LiPo","electronics",f("battery_lipo_x",0),f("battery_lipo_y",0),f("battery_lipo_w",35),f("battery_lipo_l",45),3,"#f2c14e",f"LiPo {f('battery_lipo_w',35):.1f} × {f('battery_lipo_l',45):.1f} mm")
            if b("pcb_board_enabled"):
                add("pcb","PCB","electronics",f("pcb_board_x",0),f("pcb_board_y",0),f("pcb_board_w",60),f("pcb_board_l",80),4,"#4caf6a",f"PCB {f('pcb_board_w',60):.1f} × {f('pcb_board_l',80):.1f} mm; Z={f('pcb_board_z',0):.2f}")
            if b("front_panel_enabled"):
                add("panel_front","Panel FRONT","panel",f("front_panel_x",0),-cl/2,f("front_panel_w",cw-8),3,6,"#df7f44",f"Panel {f('front_panel_w',cw-8):.1f} × {f('front_panel_h',20):.1f} mm")
            if b("back_panel_enabled"):
                add("panel_back","Panel BACK","panel",f("back_panel_x",0),cl/2,f("back_panel_w",cw-8),3,6,"#c96a38",f"Panel {f('back_panel_w',cw-8):.1f} × {f('back_panel_h',20):.1f} mm")
            if b("lid_display_enabled"):
                add("display","Wyświetlacz LID","display",f("lid_display_x",0),f("lid_display_y",0),f("lid_display_window_w",38),f("lid_display_window_h",32),7,"#8c64c7",f"Okno {f('lid_display_window_w',38):.1f} × {f('lid_display_window_h',32):.1f} mm")
            if b("battery_lipo_enabled") and b("battery_lipo_hatch_enabled"):
                add("battery_cover","Klapka LiPo","cover",f("battery_lipo_x",0),f("battery_lipo_y",0),f("battery_lipo_w",35)+9,f("battery_lipo_l",45)+12,9,"#9b9b9b","Klapka serwisowa baterii")
            return comps

    def _digital_twin_svg(self, comps, current_order, explode, width=1000, height=700):
            """Tworzy przenośny SVG aktualnego widoku prototypu."""
            esc=html_escape
            maxw=max([c['w'] for c in comps]+[80]); maxh=max([c['h'] for c in comps]+[100])
            scale=min((width-120)/maxw,(height-120)/maxh)
            cx,cy=width/2,height/2
            vectors={"lid":(0,-1.1),"panel_front":(0,-1.5),"panel_back":(0,1.5),"pcb":(1.2,-.4),"lipo":(-1.2,.3),"display":(1.25,-1.0),"battery_cover":(-1.1,1.0)}
            lines=[f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' viewBox='0 0 {width} {height}'>", "<rect width='100%' height='100%' fill='#f3f5f7'/>"]
            for c in sorted(comps,key=lambda q:q['order']):
                vx,vy=vectors.get(c['id'],(0,0)); fac=explode/100.0
                ox=vx*fac*120; oy=vy*fac*90
                x=cx+c['x']*scale-c['w']*scale/2+ox; y=cy+c['y']*scale-c['h']*scale/2+oy
                opacity=1.0 if c['order']<=current_order else .18
                lines.append(f"<rect x='{x:.2f}' y='{y:.2f}' width='{c['w']*scale:.2f}' height='{c['h']*scale:.2f}' rx='5' fill='{c['color']}' fill-opacity='{opacity}' stroke='#263238' stroke-width='2'/>")
                lines.append(f"<text x='{x+c['w']*scale/2:.2f}' y='{y+c['h']*scale/2:.2f}' text-anchor='middle' dominant-baseline='middle' font-family='Segoe UI,Arial' font-size='14' fill='#111'>{esc(c['label'])}</text>")
            lines.append("</svg>")
            return "\n".join(lines)

    def show_digital_assembly_twin(self):
            """FIX278W261: zachowany cyfrowy prototyp montażowy 2.5D z krokami i widokiem eksplodowanym."""
            try:
                params=self.read_params()
                steps=self._build_assembly_guide_steps(params)
                comps=self._digital_twin_components(params)
                rows=self._assembly_validation_rows(params)
            except Exception as exc:
                self.log_exception("show_digital_assembly_twin.prepare",exc)
                messagebox.showerror("Cyfrowy prototyp",f"Nie udało się przygotować prototypu:\n{exc}",parent=self)
                return
            win=tk.Toplevel(self); win.title(f"Cyfrowy prototyp montażowy — {self.APP_VERSION_LABEL}"); win.geometry("1320x800"); win.minsize(1080,680); win.transient(self)
            main=ttk.Panedwindow(win,orient="horizontal"); main.pack(fill="both",expand=True,padx=8,pady=8)
            left=ttk.Frame(main,width=285); center=ttk.Frame(main); right=ttk.Frame(main,width=310)
            main.add(left,weight=0); main.add(center,weight=1); main.add(right,weight=0)
            ttk.Label(left,text="ETAPY MONTAŻU",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(2,6))
            step_tree=ttk.Treeview(left,columns=("n","title"),show="headings",height=23,selectmode="browse")
            step_tree.heading("n",text="#"); step_tree.heading("title",text="Krok"); step_tree.column("n",width=35,anchor="center",stretch=False); step_tree.column("title",width=220)
            sy=ttk.Scrollbar(left,orient="vertical",command=step_tree.yview); step_tree.configure(yscrollcommand=sy.set); step_tree.pack(side="left",fill="both",expand=True); sy.pack(side="right",fill="y")
            for i,st in enumerate(steps,1): step_tree.insert("","end",iid=str(i-1),values=(i,st['title']))
            ttk.Label(center,text="CYFROWY PROTOTYP 2.5D",font=("Segoe UI",12,"bold")).pack(anchor="w")
            canvas=tk.Canvas(center,bg="#eef1f4",highlightthickness=1,highlightbackground="#9ba5ad"); canvas.pack(fill="both",expand=True,pady=(5,6))
            ctrl=ttk.Frame(center); ctrl.pack(fill="x")
            current=tk.IntVar(value=0); explosion=tk.DoubleVar(value=62); playing={"on":False,"job":None}; selected={"id":None}
            ttk.Button(ctrl,text="◀ Poprzedni",command=lambda:change_step(-1)).pack(side="left")
            ttk.Button(ctrl,text="Następny ▶",command=lambda:change_step(1)).pack(side="left",padx=4)
            play_btn=ttk.Button(ctrl,text="▶ Odtwórz",command=lambda:toggle_play()); play_btn.pack(side="left",padx=(4,14))
            ttk.Label(ctrl,text="Rozstrzelenie:").pack(side="left"); scale=ttk.Scale(ctrl,from_=0,to=100,variable=explosion,command=lambda e:redraw()); scale.pack(side="left",fill="x",expand=True,padx=6)
            ttk.Button(ctrl,text="Złożony",command=lambda:(explosion.set(0),redraw())).pack(side="left")
            ttk.Button(ctrl,text="Rozstrzelony",command=lambda:(explosion.set(100),redraw())).pack(side="left",padx=4)
            status_var=tk.StringVar(); step_var=tk.StringVar(); detail_var=tk.StringVar()
            ttk.Label(right,text="AKTUALNY ETAP",font=("Segoe UI",11,"bold")).pack(anchor="w")
            ttk.Label(right,textvariable=step_var,wraplength=290,justify="left").pack(anchor="w",pady=(4,10))
            ttk.Separator(right).pack(fill="x",pady=4)
            ttk.Label(right,text="WYBRANY ELEMENT",font=("Segoe UI",11,"bold")).pack(anchor="w")
            ttk.Label(right,textvariable=detail_var,wraplength=290,justify="left").pack(anchor="w",pady=(4,10))
            ttk.Separator(right).pack(fill="x",pady=4)
            ttk.Label(right,text="KONTROLA ZŁOŻENIA",font=("Segoe UI",11,"bold")).pack(anchor="w")
            ttk.Label(right,textvariable=status_var,wraplength=290,justify="left").pack(anchor="w",pady=(4,8))
            issues=tk.Text(right,height=15,wrap="word",font=("Segoe UI",9)); issues.pack(fill="both",expand=True); issues.configure(state="disabled")
            bottom=ttk.Frame(win,padding=(8,0,8,8)); bottom.pack(fill="x")
            ttk.Button(bottom,text="Instrukcja montażu",command=self.show_assembly_guide).pack(side="left")
            ttk.Button(bottom,text="Walidacja złożenia",command=self.run_assembly_validation).pack(side="left",padx=5)
            ttk.Button(bottom,text="Zapisz SVG",command=lambda:save_svg()).pack(side="left",padx=5)
            ttk.Button(bottom,text="Zapisz raport",command=lambda:save_report()).pack(side="left",padx=5)
            ttk.Button(bottom,text="Zamknij",command=win.destroy).pack(side="right")
            hit=[]
            vectors={"lid":(0,-1.1),"panel_front":(0,-1.5),"panel_back":(0,1.5),"pcb":(1.2,-.4),"lipo":(-1.2,.3),"display":(1.25,-1.0),"battery_cover":(-1.1,1.0)}
            def order_for_step(idx):
                # etap 0 pokazuje BODY; kolejne stopniowo składają elementy
                if not steps:return 99
                frac=(idx+1)/max(1,len(steps)); return max(1,min(9,int(round(frac*9))))
            def redraw(event=None):
                canvas.delete("all"); hit.clear(); w=max(canvas.winfo_width(),500); h=max(canvas.winfo_height(),420)
                maxw=max([c['w'] for c in comps]+[80]); maxh=max([c['h'] for c in comps]+[100]); sc=min((w-100)/maxw,(h-100)/maxh); cx,cy=w/2,h/2
                order=order_for_step(current.get()); fac=explosion.get()/100.0
                canvas.create_text(14,14,anchor="nw",text=f"Krok {current.get()+1}/{max(1,len(steps))}  •  rozstrzelenie {explosion.get():.0f}%",font=("Segoe UI",10,"bold"),fill="#334")
                for c in sorted(comps,key=lambda q:q['order']):
                    vx,vy=vectors.get(c['id'],(0,0)); ox=vx*fac*120; oy=vy*fac*90
                    x1=cx+c['x']*sc-c['w']*sc/2+ox; y1=cy+c['y']*sc-c['h']*sc/2+oy; x2=x1+c['w']*sc; y2=y1+c['h']*sc
                    active=c['order']<=order; stip="" if active else "gray50"; width_line=4 if selected['id']==c['id'] else 2
                    canvas.create_rectangle(x1+7,y1+7,x2+7,y2+7,fill="#c6ccd1",outline="",stipple="gray50")
                    rid=canvas.create_rectangle(x1,y1,x2,y2,fill=c['color'],outline="#1e2b34",width=width_line,stipple=stip,tags=("component",c['id']))
                    canvas.create_text((x1+x2)/2,(y1+y2)/2,text=c['label'],width=max(70,x2-x1-8),font=("Segoe UI",9,"bold"),fill="#111",tags=("component",c['id']))
                    if not active: canvas.create_text(x2-5,y1+5,anchor="ne",text="PÓŹNIEJ",font=("Segoe UI",8),fill="#666")
                    hit.append((x1,y1,x2,y2,c))
                if not comps: canvas.create_text(w/2,h/2,text="Brak aktywnych elementów",font=("Segoe UI",16))
            def update_info():
                idx=current.get(); st=steps[idx] if steps else {"title":"Brak kroków","phase":"","detail":""}
                step_var.set(f"{st.get('phase','')}\n{st.get('title','')}\n\n{st.get('detail','')}")
                err=sum(1 for r in rows if r.get('status')=='BŁĄD'); warn=sum(1 for r in rows if r.get('status')=='UWAGA')
                status_var.set(("NIEGOTOWE" if err else "WYMAGA KONTROLI" if warn else "GOTOWE")+f"\nBłędy: {err} | Ostrzeżenia: {warn}")
                issues.configure(state="normal"); issues.delete("1.0","end")
                relevant=[r for r in rows if r.get('status') in ('BŁĄD','UWAGA')]
                if not relevant: issues.insert("end","Brak aktywnych problemów złożenia.\n")
                else:
                    for r in relevant: issues.insert("end",f"[{r.get('status')}] {r.get('area')} — {r.get('title')}\n{r.get('detail')}\n\n")
                issues.configure(state="disabled")
            def select_step(event=None):
                sel=step_tree.selection()
                if sel: current.set(int(sel[0])); update_info(); redraw()
            def change_step(delta):
                if not steps:return
                current.set(max(0,min(len(steps)-1,current.get()+delta))); step_tree.selection_set(str(current.get())); step_tree.see(str(current.get())); update_info(); redraw()
            def play_tick():
                if not playing['on']:return
                if current.get()>=len(steps)-1: playing['on']=False; play_btn.configure(text="▶ Odtwórz"); return
                change_step(1); playing['job']=win.after(1200,play_tick)
            def toggle_play():
                playing['on']=not playing['on']; play_btn.configure(text="⏸ Pauza" if playing['on'] else "▶ Odtwórz")
                if playing['on']: play_tick()
                elif playing.get('job'): win.after_cancel(playing['job']); playing['job']=None
            def canvas_click(event):
                for x1,y1,x2,y2,c in reversed(hit):
                    if x1<=event.x<=x2 and y1<=event.y<=y2:
                        selected['id']=c['id']; detail_var.set(f"{c['label']}\nTyp: {c['kind']}\nKolejność: {c['order']}\n{c['detail']}"); redraw(); return
            def save_svg():
                out=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(out, parents=True, exist_ok=True); stem=self.safe_project_file_stem() or "projekt"
                path=out/f"{stem}_CYFROWY_PROTOTYP_{datetime.now().strftime('%Y%m%d_%H%M%S')}.svg"
                self._atomic_write_text_file(path,self._digital_twin_svg(comps,order_for_step(current.get()),explosion.get()))
                messagebox.showinfo("Cyfrowy prototyp",f"Zapisano SVG:\n{path}",parent=win)
            def save_report():
                out=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(out, parents=True, exist_ok=True); stem=self.safe_project_file_stem() or "projekt"
                path=out/f"{stem}_CYFROWY_PROTOTYP_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                lines=[f"CASELAB 3D — CYFROWY PROTOTYP MONTAŻOWY",self.APP_VERSION_LABEL,"="*72,f"Projekt: {self.get_base_filename() or 'projekt'}",f"Elementy: {len(comps)} | Kroki: {len(steps)}",""]
                lines += [f"{i}. {s['phase']} — {s['title']}\n   {s['detail']}" for i,s in enumerate(steps,1)]
                lines += ["","KONTROLA ZŁOŻENIA:"]+[f"[{r.get('status')}] {r.get('area')} — {r.get('title')}: {r.get('detail')}" for r in rows]
                self._atomic_write_text_file(path,"\n".join(lines)); messagebox.showinfo("Cyfrowy prototyp",f"Zapisano raport:\n{path}",parent=win)
            step_tree.bind("<<TreeviewSelect>>",select_step); canvas.bind("<Button-1>",canvas_click); canvas.bind("<Configure>",redraw)
            if steps: step_tree.selection_set("0")
            update_info(); redraw()
            try: win.grab_set(); win.focus_force()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
