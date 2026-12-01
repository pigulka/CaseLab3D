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
from caselab_runtime.print_package import PrintExportCancelled

class GeometryDiagnosticsMixin:
    def _geometry_problem_region(self, point, bounds, mode=""):
            """W580: delegat do niezależnego analizatora siatki."""
            return problem_region(point, bounds, mode)

    def _cluster_geometry_problem_points(self, entries, bounds, mode, kind, severity):
            """W580: delegat zachowujący wcześniejszy format listy klastrów."""
            clusters, _total = cluster_problem_points(entries, bounds, mode, kind, severity)
            return clusters

    def _write_diagnostic_marker_stl(self, path, problems):
            """Tworzy lekki STL ze znacznikami-ośmiościanami w miejscach problemów."""
            path=Path(path); io_fs.ensure_directory(path.parent, parents=True, exist_ok=True)
            triangles=[]
            for idx,p in enumerate(problems or []):
                x,y,z=[float(v) for v in p.get("center",(0,0,0))]
                r=max(0.45,min(1.5,0.55+0.06*math.sqrt(max(1,int(p.get("count",1))))))
                v=[(x+r,y,z),(x-r,y,z),(x,y+r,z),(x,y-r,z),(x,y,z+r),(x,y,z-r)]
                faces=[(0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)]
                for a,b,c in faces: triangles.append((v[a],v[b],v[c]))
            lines=["solid caselab_diagnostic_markers"]
            for a,b,c in triangles:
                lines.extend(["  facet normal 0 0 0","    outer loop",f"      vertex {a[0]:.6f} {a[1]:.6f} {a[2]:.6f}",f"      vertex {b[0]:.6f} {b[1]:.6f} {b[2]:.6f}",f"      vertex {c[0]:.6f} {c[1]:.6f} {c[2]:.6f}","    endloop","  endfacet"])
            lines.append("endsolid caselab_diagnostic_markers")
            self._atomic_write_text_file(path,"\n".join(lines)+"\n")
            return path

    def _geometry_problem_projection(self, problem):
            """W590: dobiera rzut podglądu do fizycznego obszaru problemu."""
            region = str((problem or {}).get("region", "") or "").upper()
            if "FRONT" in region: return "front", "xz"
            if "BACK" in region: return "back", "xz"
            if "LEFT" in region: return "left", "yz"
            if "RIGHT" in region: return "right", "yz"
            if "SPÓD" in region or "SPOD" in region or "BOTTOM" in region: return "spód", "xy"
            return "top", "xy"

    def _show_geometry_problem_on_preview(self, problem, part_item=None):
            """W590: dobiera rzut, centruje obszar i nakłada znacznik diagnostyczny."""
            try:
                if not problem: return
                self.push_main_preview_view_history()
                projection, plane = self._geometry_problem_projection(problem)
                if hasattr(self,"main_preview_projection"):
                    self.main_preview_projection.set(projection)
                self.main_preview_zoom_factor=max(1.5,min(4.0,float(getattr(self,"main_preview_zoom_factor",1.0))*1.5))
                self.update_main_preview_zoom_label()
                self.draw_preview()
                bounds=(part_item or {}).get("metrics",{}).get("bounds") or (0,1,0,1,0,1)
                cx,cy,cz=[float(v) for v in problem.get("center",(0,0,0))]
                mx=(bounds[0]+bounds[1])/2.0; my=(bounds[2]+bounds[3])/2.0; mz=(bounds[4]+bounds[5])/2.0
                if plane == "xz":
                    u_mm, v_mm = cx-mx, cz-mz
                elif plane == "yz":
                    u_mm, v_mm = cy-my, cz-mz
                else:
                    u_mm, v_mm = cx-mx, cy-my
                try:
                    px0,py0=self.preview_ruler_model_to_canvas((u_mm,v_mm))
                    cw=max(float(self.preview_canvas.winfo_width()),1.0); ch=max(float(self.preview_canvas.winfo_height()),1.0)
                    pan_x,pan_y=self.get_main_preview_pan()
                    self.main_preview_pan_x=float(pan_x)+(cw/2.0-float(px0))
                    self.main_preview_pan_y=float(pan_y)+(ch/2.0-float(py0))
                    self.draw_preview()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                def draw_marker():
                    try:
                        c=self.preview_canvas
                        px,py=self.preview_ruler_model_to_canvas((u_mm,v_mm))
                        c.delete("geometry_diagnostic_marker")
                        r=12
                        c.create_oval(px-r,py-r,px+r,py+r,outline="#e11d48",width=4,tags="geometry_diagnostic_marker")
                        c.create_line(px-r-7,py,px+r+7,py,fill="#e11d48",width=2,tags="geometry_diagnostic_marker")
                        c.create_line(px,py-r-7,px,py+r+7,fill="#e11d48",width=2,tags="geometry_diagnostic_marker")
                        text=(f"{problem.get('type','problem')} — {problem.get('region','')}\n"
                              f"X={cx:.2f}  Y={cy:.2f}  Z={cz:.2f} mm | elementów: {problem.get('count',1)}\nNajbliżej: {problem.get('feature_label','nieokreślony element')} ({problem.get('confidence','niska')})")
                        c.create_text(px+18,py-18,text=text,anchor="sw",fill="#9f1239",font=("Segoe UI",9,"bold"),tags="geometry_diagnostic_marker")
                        c.tag_raise("geometry_diagnostic_marker")
                    except Exception as e:
                        self.log_exception("geometry_diagnostic_marker",e)
                self.after(100,draw_marker)
                self.write_log(f"Diagnostyka geometrii W590: rzut={projection}; pokazano {problem.get('type')} w {problem.get('region')} @ {problem.get('center')}")
            except Exception as e:
                self.log_exception("show_geometry_problem_on_preview",e)

    def _geometry_mesh_metrics(self, stl_path):
            """W580: analiza STL wykonywana przez czysty moduł caselab_core."""
            return MeshDiagnosticsAnalyzer().analyze(stl_path)

    def _geometry_part_assessment(self, mode, label, metrics, params):
            """W580: konserwatywna klasyfikacja siatki z kontrolą orientacji."""
            return assess_mesh(mode, label, metrics, params)

    def _format_geometry_validation_report(self, results, started, temp_cleaned=True):
            lines=[f"CASELAB 3D {self.APP_VERSION_LABEL}","MEGA — WALIDACJA GEOMETRII I DRUKU","="*72,
                   f"Data: {started.strftime('%Y-%m-%d %H:%M:%S')}",""]
            totals={"OK":0,"UWAGA":0,"BŁĄD":0}
            total_volume=0.0; total_pla=0.0; total_petg=0.0; total_abs=0.0
            for item in results:
                totals[item['status']]=totals.get(item['status'],0)+1
                m=item.get('metrics',{})
                lines.append(f"[{item['status']}] {item['label']} ({item['mode']})")
                if m.get('ok'):
                    d=m.get('dimensions',(0,0,0))
                    lines.append(f"  Wymiary: {d[0]:.2f} × {d[1]:.2f} × {d[2]:.2f} mm")
                    lines.append(f"  Trójkąty: {m.get('triangles',0)} | plik: {m.get('size',0)/1024:.1f} kB")
                    lines.append(f"  Pole: {m.get('area_mm2',0):.1f} mm² | objętość: {m.get('volume_mm3',0)/1000:.2f} cm³")
                    lines.append(f"  Siatka: brzegowe={m.get('boundary_edges',0)}, wielokrotne={m.get('nonmanifold_edges',0)} ({m.get('nonmanifold_ratio_pct',0):.3f}%), zdegenerowane={m.get('degenerate_triangles',0)}, duplikaty={m.get('duplicate_triangles',0)}")
                    lines.append(f"  Topologia: {'zamknięta' if m.get('watertight') else 'otwarta'} | krawędzie={m.get('unique_edges',0)} | max użycie krawędzi={m.get('max_edge_use',0)} | tolerancja={'stabilna' if m.get('topology_stable',True) else 'wrażliwa'}")
                    lines.append(f"  Masa: PLA {m.get('mass_pla_g',0):.1f} g | PETG {m.get('mass_petg_g',0):.1f} g | ABS {m.get('mass_abs_g',0):.1f} g")
                    deg_count = int(m.get('degenerate_triangles', 0) or 0)
                    if m.get('negligible_degenerate_artifact') and deg_count > 0:
                        noun = 'trójkąt zeropolowy' if deg_count == 1 else 'trójkąty zeropolowe'
                        verb = 'pominięto'
                        lines.append(
                            f"  Informacja techniczna: {deg_count} {noun} "
                            f"({float(m.get('degenerate_ratio_pct',0.0)):.3f}%) {verb} w ocenie — siatka jest zamknięta, manifold i stabilna"
                        )
                    same_shell=int(m.get('self_intersection_coplanar_same_shell_overlaps',0) or 0)
                    cross_shell=int(m.get('self_intersection_coplanar_cross_shell_overlaps',0) or 0)
                    if same_shell:
                        lines.append(f"  Informacja: {same_shell} współpłaszczyznowych par wewnątrz tej samej spójnej skorupy pominięto w ocenie; oddzielne skorupy={cross_shell}")
                    shell_summaries = m.get('self_intersection_shell_summaries', []) or []
                    if len(shell_summaries) > 1 and cross_shell:
                        lines.append(f"  Skorupy STL: {len(shell_summaries)} oddzielnych składników")
                        for shell in shell_summaries[:12]:
                            b=shell.get('bounds',(0,0,0,0,0,0)); d=shell.get('dimensions',(0,0,0)); c=shell.get('center',(0,0,0))
                            lines.append(
                                f"    S{int(shell.get('shell_id',0))+1}: trójkąty={int(shell.get('triangle_count',0))}, "
                                f"wymiary={d[0]:.2f}×{d[1]:.2f}×{d[2]:.2f} mm, "
                                f"środek X={c[0]:.2f}, Y={c[1]:.2f}, Z={c[2]:.2f} mm"
                            )
                        if len(shell_summaries) > 12:
                            lines.append(f"    ... pominięto {len(shell_summaries)-12} mniejszych skorup")
                    total_volume += m.get('volume_mm3',0); total_pla += m.get('mass_pla_g',0); total_petg += m.get('mass_petg_g',0); total_abs += m.get('mass_abs_g',0)
                for issue in item.get('issues',[]): lines.append(f"  - {issue}")
                problems=(m.get("problems",[]) or [])
                if problems:
                    lines.append(f"  Zlokalizowane obszary diagnostyczne: {len(problems)}")
                    for n,p in enumerate(problems,1):
                        x,y,z=p.get("center",(0,0,0))
                        feature=p.get("feature_label","nieokreślony element")
                        distance=p.get("distance_mm")
                        dist_text="—" if distance is None else f"{float(distance):.2f} mm"
                        lines.append(f"    {n}. [{p.get('severity','')}] {p.get('type','problem')} — {p.get('region','')} — element: {feature} — odległość: {dist_text} — X={x:.2f}, Y={y:.2f}, Z={z:.2f} mm")
                        if p.get("type") == "nakładanie współpłaszczyznowe":
                            lines.append(
                                f"       Klaster: par={p.get('count',0)}, unikalnych trójkątów={p.get('overlap_unique_triangles',0)}, "
                                f"suma pól par={p.get('overlap_pair_area_sum_mm2',0.0):.3f} mm², "
                                f"największa para={p.get('overlap_pair_area_max_mm2',0.0):.3f} mm², "
                                f"pary między skorupami={p.get('overlap_cross_shell_pairs',0)}"
                            )
                            shell_pairs = p.get('overlap_shell_pairs', []) or []
                            if shell_pairs:
                                pair_text = ", ".join(
                                    f"S{int(sp.get('shell_a',0))+1}↔S{int(sp.get('shell_b',0))+1}: {int(sp.get('pair_count',0))} par"
                                    for sp in shell_pairs[:4]
                                )
                                if len(shell_pairs) > 4:
                                    pair_text += f", +{len(shell_pairs)-4} dalszych"
                                lines.append(f"       Skorupy: {pair_text}")
                        if p.get("cause_hint"): lines.append(f"       Podpowiedź: {p.get('cause_hint')}")
                lines.append("")
            lines.extend(["="*72,"PODSUMOWANIE",
                          f"OK: {totals.get('OK',0)} | Ostrzeżenia: {totals.get('UWAGA',0)} | Błędy: {totals.get('BŁĄD',0)}",
                          f"Łączna objętość: {total_volume/1000:.2f} cm³",
                          f"Szacowana masa kompletu: PLA {total_pla:.1f} g | PETG {total_petg:.1f} g | ABS {total_abs:.1f} g",
                          "Pliki kontrolne STL zostały usunięte." if temp_cleaned else "UWAGA: nie udało się całkowicie usunąć plików tymczasowych."])
            final="MODEL GOTOWY DO DRUKU" if totals.get('BŁĄD',0)==0 and totals.get('UWAGA',0)==0 else ("MODEL WYMAGA KONTROLI" if totals.get('BŁĄD',0)==0 else "MODEL NIEGOTOWY — WYKRYTO BŁĘDY")
            lines.extend([f"STATUS: {final}",""])
            return "\n".join(lines), final, totals

    def _show_geometry_validation_results(self, report, final_status, results, report_path):
            """W590: wyniki z nawigacją, kontrolą aktualności i pakietem kontrolnym."""
            win=tk.Toplevel(self); win.title(f"Diagnostyka geometrii na modelu — {self.APP_VERSION_LABEL}"); win.geometry("1300x850"); win.transient(self)
            top=ttk.Frame(win,padding=10); top.pack(fill="x")
            ttk.Label(top,text=final_status,font=("Segoe UI",14,"bold")).pack(side="left")
            total_problems=sum(len((i.get("metrics") or {}).get("problems",[]) or []) for i in results)
            ttk.Label(top,text=f"  Części: {len(results)} | obszary diagnostyczne: {total_problems}").pack(side="left")
            freshness_var=tk.StringVar(value="Wynik aktualny")
            freshness_label=ttk.Label(top,textvariable=freshness_var,font=("Segoe UI",10,"bold")); freshness_label.pack(side="right")
            expected_fp=(getattr(self,"_last_geometry_validation_cache",{}) or {}).get("fingerprint")
            stale_state={"value":False}
            def refresh_freshness():
                try:
                    stale=bool(expected_fp and expected_fp != self._print_planner_current_fingerprint())
                    stale_state["value"]=stale
                    freshness_var.set("UWAGA: projekt zmieniono po walidacji" if stale else "Wynik aktualny")
                    freshness_label.configure(foreground="#b45309" if stale else "#15803d")
                    if win.winfo_exists(): win.after(900,refresh_freshness)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            refresh_freshness()
            pan=ttk.Panedwindow(win,orient="vertical"); pan.pack(fill="both",expand=True,padx=10)
            upper=ttk.Frame(pan); lower=ttk.Frame(pan); pan.add(upper,weight=2); pan.add(lower,weight=2)
            cols=("status","part","dims","tri","mesh","volume","mass")
            tree=ttk.Treeview(upper,columns=cols,show="headings",height=10)
            specs=(("status","Status",85),("part","Część",220),("dims","Wymiary [mm]",180),("tri","Trójkąty",85),("mesh","Siatka",230),("volume","Objętość",100),("mass","PLA/PETG",110))
            for c,t,w in specs: tree.heading(c,text=t); tree.column(c,width=w,anchor="w")
            part_map={}
            for n,item in enumerate(results):
                m=item.get("metrics",{}); d=m.get("dimensions",(0,0,0)); iid=f"part_{n}"; part_map[iid]=item
                tree.insert("","end",iid=iid,values=(item["status"],item["label"],f"{d[0]:.2f} × {d[1]:.2f} × {d[2]:.2f}" if m.get("ok") else "—",m.get("triangles",0),f"brzeg {m.get('boundary_edges',0)} / wiel. {m.get('nonmanifold_edges',0)} / przecięcia {m.get('self_intersections',0)} (3D {m.get('self_intersection_spatial_crossings',0)} / współpł. {m.get('self_intersection_coplanar_overlaps',0)}, {m.get('self_intersection_coplanar_area_sum_mm2',0):.2f} mm²) / klastry {m.get('problem_clusters_total',len(m.get('problems',[]) or []))}",f"{m.get('volume_mm3',0)/1000:.2f} cm³",f"{m.get('mass_pla_g',0):.1f}/{m.get('mass_petg_g',0):.1f} g"))
            tree.pack(fill="both",expand=True)
            pcols=("sev","type","region","feature","confidence","count","xyz")
            problems=ttk.Treeview(lower,columns=pcols,show="headings",height=10)
            for c,t,w in (("sev","Poziom",75),("type","Typ",165),("region","Obszar modelu",210),("feature","Najbliższy element",250),("confidence","Pewność",75),("count","Elementy",70),("xyz","Środek X/Y/Z [mm]",210)):
                problems.heading(c,text=t); problems.column(c,width=w,anchor="w")
            problems.pack(fill="both",expand=True)
            problem_map={}
            def fill_problems(event=None):
                problems.delete(*problems.get_children()); problem_map.clear()
                sel=tree.selection(); item=part_map.get(sel[0]) if sel else None
                if not item: return
                for k,p in enumerate((item.get("metrics") or {}).get("problems",[]) or []):
                    iid=f"prob_{k}"; problem_map[iid]=(p,item); x,y,z=p.get("center",(0,0,0))
                    problems.insert("","end",iid=iid,values=(p.get("severity",""),p.get("type",""),p.get("region",""),p.get("feature_label","nieokreślony"),p.get("confidence","niska"),p.get("count",1),f"{x:.2f} / {y:.2f} / {z:.2f}"))
                children=problems.get_children()
                if children: problems.selection_set(children[0]); problems.focus(children[0])
            tree.bind("<<TreeviewSelect>>",fill_problems)
            if tree.get_children(): tree.selection_set(tree.get_children()[0]); fill_problems()
            def current_problem():
                sel=problems.selection(); return problem_map.get(sel[0]) if sel else None
            def select_relative(delta):
                children=list(problems.get_children())
                if not children: return
                sel=problems.selection(); idx=children.index(sel[0]) if sel and sel[0] in children else 0
                target=children[(idx+delta)%len(children)]
                problems.selection_set(target); problems.focus(target); problems.see(target)
                show_problem()
            def show_problem():
                cur=current_problem()
                if not cur: messagebox.showinfo("Diagnostyka","Wybierz obszar problemu.",parent=win); return
                if stale_state["value"]:
                    ok=messagebox.askyesno("Nieaktualny wynik","Projekt został zmieniony po wykonaniu walidacji.\n\nWspółrzędne mogą już nie odpowiadać modelowi. Pokazać mimo to?",parent=win)
                    if not ok: return
                self._show_geometry_problem_on_preview(cur[0],cur[1])
            def save_bundle():
                sel=tree.selection(); item=part_map.get(sel[0]) if sel else None
                if not item: return
                source=Path(str(item.get("control_stl") or ""))
                if not source.exists():
                    messagebox.showwarning("Pakiet kontrolny","Plik kontrolny STL nie jest już dostępny. Uruchom walidację ponownie.",parent=win); return
                folder=filedialog.askdirectory(parent=win,title="Wybierz katalog dla pakietu diagnostycznego")
                if not folder: return
                target_dir=Path(folder)/f"{item.get('mode','part')}_DIAGNOSTIC"
                io_fs.ensure_directory(target_dir, parents=True, exist_ok=True)
                model_target=target_dir/f"{item.get('mode','part')}.stl"; io_fs.copy_metadata(source, model_target)
                plist=(item.get("metrics") or {}).get("problems",[]) or []
                marker_target=target_dir/f"{item.get('mode','part')}_MARKERS.stl"
                self._write_diagnostic_marker_stl(marker_target,plist)
                scad_target=target_dir/f"{item.get('mode','part')}_DIAGNOSTIC.scad"
                scad_text=(f'color([0.75,0.75,0.78,0.35]) import("{model_target.name}");\n'
                           f'color([1.0,0.05,0.15,1.0]) import("{marker_target.name}");\n')
                self._atomic_write_text_file(scad_target,scad_text)
                detail_target=target_dir/f"{item.get('mode','part')}_DIAGNOSTIC.txt"
                lines=[f"CaseLab 3D {self.APP_VERSION_LABEL}",f"Część: {item.get('label')} ({item.get('mode')})",f"Status: {item.get('status')}",""]
                for n,p in enumerate(plist,1):
                    x,y,z=p.get("center",(0,0,0)); lines.append(f"{n}. [{p.get('severity','')}] {p.get('type','')} | {p.get('region','')} | element={p.get('feature_label','nieokreślony')} | pewność={p.get('confidence','niska')} | odległość={p.get('distance_mm','—')} mm | elementów={p.get('count',1)} | X={x:.3f}, Y={y:.3f}, Z={z:.3f} mm")
                    if p.get("type") == "nakładanie współpłaszczyznowe":
                        lines.append(f"   Klaster: par={p.get('count',0)} | unikalnych trójkątów={p.get('overlap_unique_triangles',0)} | suma pól par={p.get('overlap_pair_area_sum_mm2',0.0):.6f} mm² | największa para={p.get('overlap_pair_area_max_mm2',0.0):.6f} mm² | pary między skorupami={p.get('overlap_cross_shell_pairs',0)}")
                        shell_pairs=p.get('overlap_shell_pairs',[]) or []
                        if shell_pairs:
                            lines.append("   Pary skorup: "+", ".join(f"S{int(sp.get('shell_a',0))+1}<->S{int(sp.get('shell_b',0))+1}={int(sp.get('pair_count',0))}" for sp in shell_pairs))
                    if p.get("cause_hint"): lines.append(f"   Podpowiedź: {p.get('cause_hint')}")
                self._atomic_write_text_file(detail_target,"\n".join(lines)+"\n")
                messagebox.showinfo("Pakiet kontrolny",f"Zapisano pakiet:\n{target_dir}\n\nModel, znaczniki, plik SCAD i opis problemów.",parent=win)
            problems.bind("<Double-1>",lambda e:show_problem())
            txt=tk.Text(win,height=8,wrap="word"); txt.pack(fill="both",expand=False,padx=10,pady=(8,6)); txt.insert("1.0",report); txt.configure(state="disabled")
            bar=ttk.Frame(win,padding=(10,0,10,10)); bar.pack(fill="x")
            ttk.Button(bar,text="◀ Poprzedni",command=lambda:select_relative(-1)).pack(side="left")
            ttk.Button(bar,text="Pokaż problem",command=show_problem).pack(side="left",padx=6)
            ttk.Button(bar,text="Następny ▶",command=lambda:select_relative(1)).pack(side="left")
            ttk.Button(bar,text="Zapisz pakiet kontrolny",command=save_bundle).pack(side="left",padx=12)
            ttk.Button(bar,text="Przywróć widok",command=self.restore_previous_preview_view).pack(side="left")
            ttk.Button(bar,text="Kopiuj raport",command=lambda:(self.clipboard_clear(),self.clipboard_append(report))).pack(side="left",padx=6)
            ttk.Button(bar,text="Otwórz raport",command=lambda:self.open_path_default(report_path)).pack(side="left")
            ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")

    def _open_geometry_validation_progress(self, total_parts):
            """Modalne okno postępu walidacji Model 3D.

            Korzysta ze wspólnego, sprawdzonego mechanizmu procesu OpenSCAD,
            dzięki czemu okno blokuje edycję programu i umożliwia bezpieczne
            anulowanie bieżącego renderu wraz z procesami potomnymi.
            """
            if getattr(self, "_print_progress_state", None):
                return None
            win = tk.Toplevel(self)
            win.title("CaseLab 3D — sprawdzanie modelu 3D")
            win.geometry("680x285")
            win.resizable(False, False)
            win.transient(self)
            win.protocol("WM_DELETE_WINDOW", self._request_print_export_cancel)

            title_var = tk.StringVar(value="Sprawdzanie geometrii i gotowości do druku")
            detail_var = tk.StringVar(value="Przygotowywanie listy aktywnych części...")
            count_var = tk.StringVar(value=f"0/{max(1, int(total_parts))}")
            elapsed_var = tk.StringVar(value="Całość: 00:00 | Etap: 00:00")
            activity_var = tk.StringVar(value="OpenSCAD zostanie uruchomiony za chwilę...")

            frame = ttk.Frame(win, padding=18)
            frame.pack(fill="both", expand=True)
            ttk.Label(frame, textvariable=title_var, font=("Segoe UI", 13, "bold")).pack(anchor="w")
            ttk.Label(frame, textvariable=detail_var, wraplength=640, justify="left").pack(anchor="w", pady=(10, 8))
            bar = ttk.Progressbar(frame, mode="determinate", maximum=max(1, int(total_parts)), value=0, length=630)
            bar.pack(fill="x", pady=(2, 8))
            line = ttk.Frame(frame)
            line.pack(fill="x")
            ttk.Label(line, textvariable=count_var, font=("Segoe UI", 10, "bold")).pack(side="left")
            ttk.Label(line, textvariable=elapsed_var).pack(side="right")
            ttk.Label(frame, textvariable=activity_var, foreground="#b56a00", wraplength=640).pack(anchor="w", pady=(12, 2))
            ttk.Label(
                frame,
                text=("Program jest zablokowany na czas generowania i analizy STL. "
                      "Nie zmieniaj plików projektu. Operację można bezpiecznie anulować."),
                wraplength=640,
                justify="left",
            ).pack(anchor="w", pady=(4, 8))
            cancel_button = ttk.Button(frame, text="Anuluj sprawdzanie", command=self._request_print_export_cancel)
            cancel_button.pack(anchor="e")

            win.update_idletasks()
            try:
                x = self.winfo_rootx() + max(0, (self.winfo_width() - win.winfo_width()) // 2)
                y = self.winfo_rooty() + max(0, (self.winfo_height() - win.winfo_height()) // 2)
                win.geometry(f"+{x}+{y}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.configure(cursor="wait")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            win.grab_set()
            try:
                win.focus_force()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._print_progress_state = {
                "window": win,
                "title_var": title_var,
                "detail_var": detail_var,
                "count_var": count_var,
                "elapsed_var": elapsed_var,
                "activity_var": activity_var,
                "bar": bar,
                "cancel_button": cancel_button,
                "cancel_requested": False,
                "current_process": None,
                "started": time.monotonic(),
                "operation": "geometry_validation",
            }
            return win

    def run_geometry_print_validation(self):
            """FIX278W121 MEGA: modalna walidacja wszystkich aktywnych części.

            Generuje i analizuje STL w katalogu tymczasowym, blokuje główne okno
            przez grab_set oraz pozwala bezpiecznie anulować aktualny OpenSCAD.
            """
            if getattr(self, "_print_progress_state", None):
                messagebox.showinfo("Walidacja geometrii", "Inna operacja OpenSCAD jest już uruchomiona.")
                return False
            if not self.commit_pending_element_editors("Walidacja geometrii", parent=self, interactive=True):
                return False
            started = datetime.now()
            results = []
            temp_cleaned = True
            cancelled = False
            try:
                params = self.read_params()
                modes = self.get_complete_stl_export_modes(params)
                openscad = self.get_openscad_executable()
            except Exception as e:
                messagebox.showerror("Walidacja geometrii", f"Nie można rozpocząć testu:\n{e}")
                return False
            if not modes:
                messagebox.showwarning("Walidacja geometrii", "Projekt nie zawiera aktywnych części do sprawdzenia.")
                return False

            try:
                out_dir = self.get_output_dir_safe()
                io_fs.ensure_directory(out_dir / 'REPORTS', parents=True, exist_ok=True)
            except Exception:
                out_dir = self.get_output_dir()
                io_fs.ensure_directory(out_dir / 'REPORTS', parents=True, exist_ok=True)

            control_cache = out_dir / "REPORTS" / "_LAST_GEOMETRY_CONTROL"
            try:
                if control_cache.exists(): io_fs.remove_tree(control_cache, ignore_errors=True)
                io_fs.ensure_directory(control_cache, parents=True, exist_ok=True)
            except Exception:
                control_cache = None
            tmp_obj = io_fs.temp_directory_handle(prefix='caselab_geometry_')
            tmp = Path(tmp_obj.name)
            self._open_geometry_validation_progress(len(modes))
            try:
                for idx, (mode, label) in enumerate(modes, 1):
                    state = getattr(self, "_print_progress_state", None)
                    if state and state.get("cancel_requested"):
                        raise PrintExportCancelled("Sprawdzanie modelu anulowane przez użytkownika")
                    self._set_print_progress(
                        title="Sprawdzanie geometrii i gotowości do druku",
                        detail=f"Część {idx} z {len(modes)}: {label} ({mode})",
                        current=idx - 1,
                        total=len(modes),
                    )
                    try:
                        if state:
                            state["activity_var"].set(f"Generowanie kodu SCAD dla: {label}")
                            state["window"].update_idletasks()
                        self.write_log(f"Walidacja 3D {idx}/{len(modes)}: {label}")
                        scad = tmp / f"{idx:02d}_{mode}.scad"
                        stl = tmp / f"{idx:02d}_{mode}.stl"
                        io_fs.save_text(scad, self.project_controller.generate_scad(params, mode), encoding='utf-8', newline='\n')

                        completed = self._run_process_with_print_progress(
                            [openscad, "-o", str(stl), str(scad)],
                            timeout=1800,
                            stage_text=f"OpenSCAD renderuje: {label}",
                        )
                        if completed.returncode != 0:
                            err = (completed.stderr or completed.stdout or "OpenSCAD zwrócił błąd").strip()[:800]
                            results.append({"mode": mode, "label": label, "status": "BŁĄD", "issues": [err], "metrics": {"ok": False, "error": err}})
                        else:
                            state = getattr(self, "_print_progress_state", None)
                            if state:
                                state["detail_var"].set(f"Analiza siatki STL: {label}")
                                state["activity_var"].set("Liczenie trójkątów, krawędzi, objętości i wymiarów...")
                                state["window"].update_idletasks()
                            metrics = self._geometry_mesh_metrics(stl)
                            # W600: przypisz każdy klaster do najbliższego elementu projektu.
                            metrics["problems"] = annotate_problems(metrics.get("problems", []) or [], params, mode)
                            status, issues = self._geometry_part_assessment(mode, label, metrics, params)
                            control_stl = ""
                            if control_cache is not None:
                                try:
                                    cached = control_cache / f"{idx:02d}_{mode}.stl"
                                    io_fs.copy_metadata(stl, cached); control_stl = str(cached)
                                except Exception as copy_error:
                                    self.write_log(f"UWAGA W590: nie zapisano kontrolnego STL {label}: {copy_error}")
                            stl_sha256 = ""
                            stl_geometry_sha256 = ""
                            try:
                                stl_sha256 = sha256_file(stl)
                                stl_geometry_sha256 = geometry_sha256(stl)
                            except Exception as hash_error:
                                self.write_log(f"UWAGA W650: nie obliczono SHA-256 STL {label}: {hash_error}")
                            results.append({"mode": mode, "label": label, "status": status, "issues": issues, "metrics": metrics, "control_stl": control_stl, "stl_sha256": stl_sha256, "stl_geometry_sha256": stl_geometry_sha256})
                        self._set_print_progress(current=idx, total=len(modes))
                        state = getattr(self, "_print_progress_state", None)
                        if state:
                            state["activity_var"].set(f"Zakończono analizę: {label}")
                            state["window"].update()
                    except subprocess.TimeoutExpired:
                        results.append({"mode": mode, "label": label, "status": "BŁĄD", "issues": ["przekroczono 30 minut renderowania"], "metrics": {"ok": False}})
                    except PrintExportCancelled:
                        raise
                    except Exception as e:
                        results.append({"mode": mode, "label": label, "status": "BŁĄD", "issues": [str(e)], "metrics": {"ok": False, "error": str(e)}})
            except PrintExportCancelled:
                cancelled = True
                self.write_log("Walidacja geometrii została anulowana przez użytkownika.")
            finally:
                try:
                    tmp_obj.cleanup()
                except Exception:
                    temp_cleaned = False
                self._close_print_package_progress()

            if cancelled:
                messagebox.showinfo(
                    "Walidacja geometrii",
                    "Sprawdzanie modelu 3D zostało anulowane.\n\n"
                    "Tymczasowe pliki kontrolne zostały usunięte, a projekt nie został zmieniony.",
                )
                return False

            self._last_geometry_validation_cache = {
                "fingerprint": self._print_planner_current_fingerprint(),
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "results": copy.deepcopy(results),
            }
            report, final_status, totals = self._format_geometry_validation_report(results, started, temp_cleaned)
            base = self.get_base_filename() or "projekt"
            report_path = out_dir / "REPORTS" / f"{base}_GEOMETRY_PRINT_VALIDATION_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            try:
                self._atomic_write_text_file(report_path, report)
            except Exception:
                io_fs.save_text(report_path, report, encoding='utf-8')
            self._show_geometry_validation_results(report, final_status, results, report_path)
            self.write_log(f"Walidacja geometrii zakończona: {final_status}; raport: {report_path}")
            return totals.get("BŁĄD", 0) == 0
