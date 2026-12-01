"""Kontroler planowania druku, farmy drukarek i historii zleceń.

FIX278W1350: wydziela plan materiałowy, rozmieszczanie części na stołach,
harmonogram farmy oraz historię zleceń bez zmiany publicznego API aplikacji.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import copy
import csv
import hashlib
import json
import os
import re
from datetime import datetime, timedelta

from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import ttk as ttk


class PrintPlanningController:
    """Obsługuje planowanie druku i farmę drukarek."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_constant(self, name, default=None):
        module = __import__(self.app.__class__.__module__, fromlist=[name])
        return getattr(module, name, default)

    @property
    def APP_VERSION(self):
        return self._app_constant("APP_VERSION", "FIX278W1350")

    @property
    def APP_VERSION_LABEL(self):
        return self._app_constant(
            "APP_VERSION_LABEL",
            "FIX278W1350 — KONTROLER PLANOWANIA DRUKU I FARMY",
        )

    def _print_planner_profiles(self):
        """Domyślne profile materiałów do planowania kosztu i czasu.

        Przepływ [g/h] jest wartością efektywną dla typowej dyszy 0.4 mm i
        uwzględnia przejazdy oraz spowolnienia. Użytkownik może go zmienić.
        """
        return {
            "PLA":  {"density": 1.24, "price": 75.0,  "flow": 13.0, "waste": 5.0},
            "PETG": {"density": 1.27, "price": 85.0,  "flow": 10.5, "waste": 7.0},
            "ABS":  {"density": 1.04, "price": 90.0,  "flow": 11.0, "waste": 9.0},
            "ASA":  {"density": 1.07, "price": 105.0, "flow": 10.5, "waste": 9.0},
            "Inny": {"density": 1.20, "price": 80.0,  "flow": 11.0, "waste": 7.0},
        }

    def _print_planner_current_fingerprint(self):
        try:
            return self._export_project_fingerprint()
        except Exception:
            try:
                payload=self.read_params()
                raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":"),default=str).encode("utf-8")
                return hashlib.sha256(raw).hexdigest()
            except Exception:
                return ""

    def _print_planner_cached_results(self):
        cache=getattr(self,"_last_geometry_validation_cache",None)
        if not isinstance(cache,dict): return None
        if cache.get("fingerprint") != self._print_planner_current_fingerprint(): return None
        results=cache.get("results")
        if not isinstance(results,list) or not results: return None
        return copy.deepcopy(results)

    def _print_planner_pack_plates(self, parts, bed_w, bed_d, spacing=6.0):
        """Prosty deterministyczny układ prostokątów na kolejnych płytach.

        To plan orientacyjny, nie zastępuje auto-arrange slicera. Każda część
        może zostać obrócona o 90° w osi stołu, jeżeli daje lepsze dopasowanie.
        """
        bed_w=max(20.0,float(bed_w)); bed_d=max(20.0,float(bed_d)); spacing=max(0.0,float(spacing))
        plates=[]
        ordered=sorted(parts,key=lambda p:max(p["footprint"])*min(p["footprint"]),reverse=True)
        for part in ordered:
            w,d=part["footprint"]
            options=[(w,d)] if abs(w-d)<1e-9 else [(w,d),(d,w)]
            placed=False
            for plate_idx,plate in enumerate(plates):
                for ow,od in options:
                    x=plate["x"]; y=plate["y"]; row_h=plate["row_h"]
                    if x+ow<=bed_w and y+od<=bed_d:
                        plate["items"].append(part["key"]); plate["x"]=x+ow+spacing; plate["row_h"]=max(row_h,od); part["plate"]=plate_idx+1; placed=True; break
                    ny=y+row_h+spacing
                    if ow<=bed_w and ny+od<=bed_d:
                        plate["items"].append(part["key"]); plate["x"]=ow+spacing; plate["y"]=ny; plate["row_h"]=od; part["plate"]=plate_idx+1; placed=True; break
                if placed: break
            if not placed:
                fits=[o for o in options if o[0]<=bed_w and o[1]<=bed_d]
                if fits:
                    ow,od=min(fits,key=lambda o:o[0]*o[1])
                    plates.append({"items":[part["key"]],"x":ow+spacing,"y":0.0,"row_h":od})
                    part["plate"]=len(plates)
                else:
                    plates.append({"items":[part["key"]],"x":0.0,"y":0.0,"row_h":0.0,"oversize":True})
                    part["plate"]=len(plates); part["oversize"]=True
        return plates

    def _build_print_plan(self, results, material, density, price_kg, flow_g_h, waste_pct,
                          copies, setup_min, bed_w, bed_d, spacing, printer_hour_cost):
        copies=max(1,int(copies)); density=max(0.01,float(density)); price_kg=max(0.0,float(price_kg))
        flow_g_h=max(0.1,float(flow_g_h)); waste=max(0.0,float(waste_pct))/100.0
        setup_h=max(0.0,float(setup_min))/60.0; printer_hour_cost=max(0.0,float(printer_hour_cost))
        parts=[]
        # Małe elementy najpierw są praktycznym testem profilu; połówki drukujemy na końcu.
        priority={"battery_cover":10,"display_bezel":20,"panel_front":30,"panel_back":31,
                  "half_lower":80,"half_upper":81,"body":80,"lid":81}
        for idx,item in enumerate(results):
            m=item.get("metrics") or {}
            if not m.get("ok") or float(m.get("volume_mm3",0) or 0)<=0: continue
            dims=tuple(float(x) for x in (m.get("dimensions") or (0,0,0)))
            vol_cm3=float(m.get("volume_mm3",0))/1000.0
            base_mass=vol_cm3*density
            mass_one=base_mass*(1.0+waste)
            material_cost_one=mass_one/1000.0*price_kg
            print_h_one=mass_one/flow_g_h + setup_h
            total_mass=mass_one*copies; total_h=print_h_one*copies
            part={"key":f"{idx}_{item.get('mode','part')}","mode":item.get("mode","part"),"label":item.get("label",item.get("mode","część")),
                  "dims":dims,"footprint":(max(dims[0],1.0),max(dims[1],1.0)),"volume_cm3":vol_cm3,
                  "mass_one":mass_one,"mass_total":total_mass,"material_cost":material_cost_one*copies,
                  "print_h_one":print_h_one,"print_h_total":total_h,"copies":copies,"plate":0,"oversize":False,
                  "priority":priority.get(item.get("mode"),50)}
            part["printer_cost"]=total_h*printer_hour_cost
            part["total_cost"]=part["material_cost"]+part["printer_cost"]
            parts.append(part)
        plates=self._print_planner_pack_plates(parts,bed_w,bed_d,spacing)
        order=sorted(parts,key=lambda p:(p["priority"],p["print_h_one"]))
        totals={"mass":sum(p["mass_total"] for p in parts),"hours":sum(p["print_h_total"] for p in parts),
                "material_cost":sum(p["material_cost"] for p in parts),"printer_cost":sum(p["printer_cost"] for p in parts),
                "total_cost":sum(p["total_cost"] for p in parts),"plates":len(plates),"parts":len(parts)*copies}
        return {"material":material,"parts":parts,"plates":plates,"order":order,"totals":totals,
                "settings":{"density":density,"price_kg":price_kg,"flow_g_h":flow_g_h,"waste_pct":waste_pct,
                            "copies":copies,"setup_min":setup_min,"bed_w":bed_w,"bed_d":bed_d,"spacing":spacing,
                            "printer_hour_cost":printer_hour_cost}}

    def _format_print_plan_report(self, plan):
        now=datetime.now(); s=plan["settings"]; t=plan["totals"]
        lines=[f"CASELAB 3D {self.APP_VERSION_LABEL}","MEGA — PLAN DRUKU I MATERIAŁÓW","="*78,
               f"Data: {now.strftime('%Y-%m-%d %H:%M:%S')}",f"Projekt: {self.get_base_filename() or 'projekt'}",
               f"Materiał: {plan['material']} | gęstość {s['density']:.3f} g/cm³ | cena {s['price_kg']:.2f} zł/kg",
               f"Efektywny przepływ: {s['flow_g_h']:.2f} g/h | zapas materiału: {s['waste_pct']:.1f}% | kopie: {s['copies']}",
               f"Stół: {s['bed_w']:.0f} × {s['bed_d']:.0f} mm | odstęp: {s['spacing']:.1f} mm","", "CZĘŚCI:"]
        for p in sorted(plan["parts"],key=lambda x:(x["plate"],x["label"])):
            d=p["dims"]
            lines.append(f"- {p['label']} ({p['mode']}) | płyta {p['plate']} | {d[0]:.1f}×{d[1]:.1f}×{d[2]:.1f} mm")
            lines.append(f"  1 szt.: {p['mass_one']:.1f} g, {p['print_h_one']:.2f} h | razem: {p['mass_total']:.1f} g, {p['print_h_total']:.2f} h, {p['total_cost']:.2f} zł")
            if p.get("oversize"): lines.append("  UWAGA: część nie mieści się na zadanym stole w prostej orientacji XY.")
        lines.extend(["","ZALECANA KOLEJNOŚĆ DRUKU:"])
        for i,p in enumerate(plan["order"],1): lines.append(f"{i}. {p['label']} — najpierw kontrola dopasowania, potem kolejne elementy")
        lines.extend(["","PODSUMOWANIE:",f"Części do wydrukowania: {t['parts']}",f"Orientacyjna liczba płyt: {t['plates']}",
                      f"Filament z zapasem: {t['mass']:.1f} g",f"Szacowany czas drukarki: {t['hours']:.2f} h",
                      f"Koszt materiału: {t['material_cost']:.2f} zł",f"Koszt pracy drukarki: {t['printer_cost']:.2f} zł",
                      f"Łączny koszt orientacyjny: {t['total_cost']:.2f} zł","",
                      "UWAGA: czas i liczba płyt są szacunkowe. Ostateczny czas, podpory, brim i rozmieszczenie należy sprawdzić w slicerze."])
        return "\n".join(lines)+"\n"

    def _print_farm_default_printers(self):
        return [
            {"name": "Drukarka 1", "enabled": True, "speed_pct": 100.0, "bed_w": 220.0, "bed_d": 220.0, "start_delay_h": 0.0},
            {"name": "Drukarka 2", "enabled": False, "speed_pct": 100.0, "bed_w": 220.0, "bed_d": 220.0, "start_delay_h": 0.0},
        ]

    def _build_print_farm_schedule(self, plan, printers, start_dt):
        """Przydziela pojedyncze sztuki części do wielu drukarek.

        Algorytm jest deterministyczny: zadania są sortowane według praktycznej
        kolejności druku, a następnie trafiają na kompatybilną drukarkę, która
        zakończy je najwcześniej. Nie zastępuje slicera ani systemu MES.
        """
        active=[]
        for idx,raw in enumerate(printers or []):
            if not raw.get("enabled",True):
                continue
            try:
                speed=max(10.0,float(raw.get("speed_pct",100.0)))
                bw=max(20.0,float(raw.get("bed_w",220.0)))
                bd=max(20.0,float(raw.get("bed_d",220.0)))
                delay=max(0.0,float(raw.get("start_delay_h",0.0)))
            except Exception:
                continue
            active.append({
                "id":idx,
                "name":str(raw.get("name") or f"Drukarka {idx+1}"),
                "speed_pct":speed,
                "bed_w":bw,
                "bed_d":bd,
                "available":start_dt+timedelta(hours=delay),
                "initial_available":start_dt+timedelta(hours=delay),
                "jobs":[],
            })
        if not active:
            raise ValueError("Włącz co najmniej jedną drukarkę.")
        jobs=[]
        for part in plan.get("parts",[]):
            copies=max(1,int(part.get("copies",1)))
            for copy_no in range(1,copies+1):
                jobs.append({
                    "key":f"{part.get('key')}_{copy_no}",
                    "mode":part.get("mode","part"),
                    "label":part.get("label","Część"),
                    "copy_no":copy_no,
                    "copies":copies,
                    "base_hours":max(0.01,float(part.get("print_h_one",0.01))),
                    "footprint":tuple(part.get("footprint") or (1.0,1.0)),
                    "mass_g":float(part.get("mass_one",0.0)),
                    "priority":int(part.get("priority",50)),
                })
        jobs.sort(key=lambda j:(j["priority"],-j["base_hours"],j["label"],j["copy_no"]))
        assigned=[]; unassigned=[]
        for job in jobs:
            w,d=job["footprint"]
            compatible=[]
            for pr in active:
                fits=(w<=pr["bed_w"] and d<=pr["bed_d"]) or (d<=pr["bed_w"] and w<=pr["bed_d"])
                if not fits:
                    continue
                duration=job["base_hours"]*100.0/pr["speed_pct"]
                end=pr["available"]+timedelta(hours=duration)
                compatible.append((end,pr["available"],pr,duration))
            if not compatible:
                unassigned.append(job)
                continue
            end,start,pr,duration=min(compatible,key=lambda x:(x[0],x[1],x[2]["name"]))
            row=dict(job)
            row.update({"printer":pr["name"],"printer_id":pr["id"],"start":start,"end":end,"duration_h":duration})
            pr["jobs"].append(row); pr["available"]=end; assigned.append(row)
        finish=max((p["available"] for p in active),default=start_dt)
        makespan=max(0.0,(finish-start_dt).total_seconds()/3600.0)
        for pr in active:
            busy=sum(j["duration_h"] for j in pr["jobs"])
            window=max(0.001,(finish-pr["initial_available"]).total_seconds()/3600.0)
            pr["busy_h"]=busy
            pr["utilization_pct"]=min(100.0,100.0*busy/window) if pr["jobs"] else 0.0
        return {"start":start_dt,"finish":finish,"makespan_h":makespan,"printers":active,"jobs":assigned,"unassigned":unassigned,"plan":plan}

    def _format_print_farm_report(self, schedule, deadline=None):
        lines=[f"CASELAB 3D {self.APP_VERSION_LABEL}","MEGA — HARMONOGRAM PRODUKCJI DLA WIELU DRUKAREK","="*78,
               f"Data raportu: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
               f"Projekt: {self.get_base_filename() or 'projekt'}",
               f"Start produkcji: {schedule['start'].strftime('%Y-%m-%d %H:%M')}",
               f"Planowane zakończenie: {schedule['finish'].strftime('%Y-%m-%d %H:%M')}",
               f"Łączny czas kalendarzowy: {schedule['makespan_h']:.2f} h",""]
        if deadline:
            delta=(deadline-schedule['finish']).total_seconds()/3600.0
            if delta>=0:
                lines.append(f"Termin: {deadline.strftime('%Y-%m-%d %H:%M')} — zapas {delta:.2f} h")
            else:
                lines.append(f"Termin: {deadline.strftime('%Y-%m-%d %H:%M')} — OPÓŹNIENIE {-delta:.2f} h")
            lines.append("")
        lines.append("DRUKARKI:")
        for pr in schedule["printers"]:
            lines.append(f"- {pr['name']}: stół {pr['bed_w']:.0f}×{pr['bed_d']:.0f} mm, prędkość {pr['speed_pct']:.0f}%, zadania {len(pr['jobs'])}, zajętość {pr['utilization_pct']:.1f}%")
        lines.extend(["","KOLEJKA ZADAŃ:"])
        for i,j in enumerate(sorted(schedule["jobs"],key=lambda x:(x["start"],x["printer"],x["label"])),1):
            copy=f" {j['copy_no']}/{j['copies']}" if j['copies']>1 else ""
            lines.append(f"{i}. {j['printer']} | {j['start'].strftime('%m-%d %H:%M')} → {j['end'].strftime('%m-%d %H:%M')} | {j['duration_h']:.2f} h | {j['label']}{copy} | {j['mass_g']:.1f} g")
        if schedule["unassigned"]:
            lines.extend(["","NIEPRZYDZIELONE CZĘŚCI:"])
            for j in schedule["unassigned"]:
                w,d=j["footprint"]
                lines.append(f"- {j['label']} {j['copy_no']}/{j['copies']}: wymagany obrys {w:.1f}×{d:.1f} mm — brak pasującej drukarki")
        lines.extend(["","UWAGA: harmonogram używa szacunków czasu z Planera druku. Ostateczne czasy należy potwierdzić w slicerze."])
        return "\n".join(lines)+"\n"

    def show_print_farm_scheduler(self, plan=None, parent=None):
        """MEGA: harmonogram produkcji dla wielu drukarek 3D."""
        parent=parent or self
        if not plan:
            results=self._print_planner_cached_results()
            if not results:
                messagebox.showwarning("Harmonogram produkcji","Najpierw uruchom Model 3D i Plan druku.",parent=parent)
                return
            saved_plan=dict((self.app_config or {}).get("print_planner",{}) or {})
            profiles=self._print_planner_profiles(); mat=str(saved_plan.get("material","PETG")); prof=profiles.get(mat,profiles["PETG"])
            plan=self._build_print_plan(results,mat,saved_plan.get("density",prof["density"]),saved_plan.get("price_kg",prof["price"]),saved_plan.get("flow_g_h",prof["flow"]),saved_plan.get("waste_pct",prof["waste"]),saved_plan.get("copies",1),saved_plan.get("setup_min",8),saved_plan.get("bed_w",220),saved_plan.get("bed_d",220),saved_plan.get("spacing",6),saved_plan.get("printer_hour_cost",1.5))
        saved=dict((self.app_config or {}).get("print_farm",{}) or {})
        printers=copy.deepcopy(saved.get("printers") or self._print_farm_default_printers())
        win=tk.Toplevel(parent); win.title(f"Harmonogram produkcji 3D — {self.APP_VERSION_LABEL}"); win.geometry("1420x860"); win.transient(parent)
        top=ttk.Frame(win,padding=10); top.pack(fill="x")
        start_var=tk.StringVar(value=saved.get("start",datetime.now().strftime("%Y-%m-%d %H:%M")))
        deadline_var=tk.StringVar(value=saved.get("deadline",""))
        ttk.Label(top,text="Start [RRRR-MM-DD GG:MM]").pack(side="left"); ttk.Entry(top,textvariable=start_var,width=18).pack(side="left",padx=(5,15))
        ttk.Label(top,text="Termin opcjonalny").pack(side="left"); ttk.Entry(top,textvariable=deadline_var,width=18).pack(side="left",padx=5)
        body=ttk.Panedwindow(win,orient="horizontal"); body.pack(fill="both",expand=True,padx=10,pady=(0,6))
        left=ttk.LabelFrame(body,text="Drukarki",padding=8); right=ttk.LabelFrame(body,text="Harmonogram",padding=8); body.add(left,weight=1); body.add(right,weight=3)
        pcols=("on","name","speed","bed","delay")
        ptree=ttk.Treeview(left,columns=pcols,show="headings",height=12,selectmode="browse")
        for c,t,w in (("on","Wł.",45),("name","Nazwa",150),("speed","Prędkość",75),("bed","Stół [mm]",105),("delay","Start +h",70)):
            ptree.heading(c,text=t); ptree.column(c,width=w,anchor="w")
        ptree.pack(fill="both",expand=True)
        edit=ttk.Frame(left); edit.pack(fill="x",pady=8)
        ev={"enabled":tk.BooleanVar(value=True),"name":tk.StringVar(value="Drukarka"),"speed":tk.StringVar(value="100"),"bed_w":tk.StringVar(value="220"),"bed_d":tk.StringVar(value="220"),"delay":tk.StringVar(value="0")}
        ttk.Checkbutton(edit,text="Włączona",variable=ev["enabled"]).grid(row=0,column=0,columnspan=2,sticky="w")
        labels=[("Nazwa","name"),("Prędkość %","speed"),("Stół X","bed_w"),("Stół Y","bed_d"),("Opóźnienie h","delay")]
        for r,(lab,key) in enumerate(labels,1):
            ttk.Label(edit,text=lab).grid(row=r,column=0,sticky="w",pady=2); ttk.Entry(edit,textvariable=ev[key],width=16).grid(row=r,column=1,sticky="ew",pady=2)
        edit.columnconfigure(1,weight=1)
        def refresh_printers(select=None):
            ptree.delete(*ptree.get_children())
            for i,p in enumerate(printers):
                iid=str(i); ptree.insert("","end",iid=iid,values=("TAK" if p.get("enabled",True) else "NIE",p.get("name",f"Drukarka {i+1}"),f"{float(p.get('speed_pct',100)):.0f}%",f"{float(p.get('bed_w',220)):.0f}×{float(p.get('bed_d',220)):.0f}",f"{float(p.get('start_delay_h',0)):.1f}"))
            if select is not None and str(select) in ptree.get_children(): ptree.selection_set(str(select)); ptree.focus(str(select))
        def load_selected(*_):
            sel=ptree.selection()
            if not sel:return
            p=printers[int(sel[0])]; ev["enabled"].set(bool(p.get("enabled",True))); ev["name"].set(p.get("name","Drukarka")); ev["speed"].set(str(p.get("speed_pct",100))); ev["bed_w"].set(str(p.get("bed_w",220))); ev["bed_d"].set(str(p.get("bed_d",220))); ev["delay"].set(str(p.get("start_delay_h",0)))
        ptree.bind("<<TreeviewSelect>>",load_selected)
        def read_editor():
            return {"enabled":bool(ev["enabled"].get()),"name":ev["name"].get().strip() or "Drukarka","speed_pct":float(ev["speed"].get().replace(",",".")),"bed_w":float(ev["bed_w"].get().replace(",",".")),"bed_d":float(ev["bed_d"].get().replace(",",".")),"start_delay_h":float(ev["delay"].get().replace(",","."))}
        def add_printer():
            try: printers.append(read_editor()); refresh_printers(len(printers)-1)
            except Exception as e: messagebox.showerror("Drukarki",str(e),parent=win)
        def update_printer():
            sel=ptree.selection()
            if not sel:return
            try: i=int(sel[0]); printers[i]=read_editor(); refresh_printers(i)
            except Exception as e: messagebox.showerror("Drukarki",str(e),parent=win)
        def remove_printer():
            sel=ptree.selection()
            if not sel:return
            printers.pop(int(sel[0])); refresh_printers()
        pbar=ttk.Frame(left); pbar.pack(fill="x")
        ttk.Button(pbar,text="Dodaj",command=add_printer).pack(side="left"); ttk.Button(pbar,text="Aktualizuj",command=update_printer).pack(side="left",padx=4); ttk.Button(pbar,text="Usuń",command=remove_printer).pack(side="left")
        cols=("printer","start","end","hours","part","copy","mass")
        tree=ttk.Treeview(right,columns=cols,show="headings",height=18)
        for c,t,w in (("printer","Drukarka",150),("start","Start",125),("end","Koniec",125),("hours","Czas [h]",75),("part","Część",260),("copy","Sztuka",60),("mass","Filament [g]",90)):
            tree.heading(c,text=t); tree.column(c,width=w,anchor="w")
        tree.pack(fill="both",expand=True)
        summary=tk.StringVar(value=""); ttk.Label(right,textvariable=summary,font=("Segoe UI",11,"bold")).pack(fill="x",pady=5)
        report_box=tk.Text(right,height=11,wrap="word"); report_box.pack(fill="x")
        state={"schedule":None,"report":"","deadline":None}
        def parse_dt(text,optional=False):
            text=text.strip()
            if optional and not text:return None
            return datetime.strptime(text,"%Y-%m-%d %H:%M")
        def calculate():
            try:
                start=parse_dt(start_var.get()); deadline=parse_dt(deadline_var.get(),True)
                schedule=self._build_print_farm_schedule(plan,printers,start)
                report=self._format_print_farm_report(schedule,deadline)
                tree.delete(*tree.get_children())
                for j in sorted(schedule["jobs"],key=lambda x:(x["start"],x["printer"],x["label"])):
                    tree.insert("","end",values=(j["printer"],j["start"].strftime("%Y-%m-%d %H:%M"),j["end"].strftime("%Y-%m-%d %H:%M"),f"{j['duration_h']:.2f}",j["label"],f"{j['copy_no']}/{j['copies']}",f"{j['mass_g']:.1f}"))
                late=""
                if deadline:
                    dh=(schedule["finish"]-deadline).total_seconds()/3600.0
                    late=f" | {'Opóźnienie' if dh>0 else 'Zapas'}: {abs(dh):.2f} h"
                summary.set(f"Zakończenie: {schedule['finish'].strftime('%Y-%m-%d %H:%M')} | Czas kalendarzowy: {schedule['makespan_h']:.2f} h | Nieprzydzielone: {len(schedule['unassigned'])}{late}")
                report_box.delete("1.0","end"); report_box.insert("1.0",report)
                state.update(schedule=schedule,report=report,deadline=deadline)
                self.app_config["print_farm"]={"printers":copy.deepcopy(printers),"start":start_var.get(),"deadline":deadline_var.get()}; self.save_app_config()
            except Exception as e:
                self.log_exception("print_farm_scheduler",e); messagebox.showerror("Harmonogram produkcji",str(e),parent=win)
        def save_report():
            if not state["report"]:calculate()
            if not state["report"]:return
            reports=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(reports, parents=True, exist_ok=True)
            base=self.get_base_filename() or "projekt"; path=reports/f"{base}_PRINT_FARM_SCHEDULE_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            self._atomic_write_text_file(path,state["report"]); messagebox.showinfo("Harmonogram produkcji",f"Zapisano raport:\n{path}",parent=win)
        refresh_printers(0); load_selected()
        bar=ttk.Frame(win,padding=(10,0,10,10)); bar.pack(fill="x")
        ttk.Button(bar,text="Przelicz harmonogram",command=calculate).pack(side="left")
        ttk.Button(bar,text="Zapisz raport TXT",command=save_report).pack(side="left",padx=6)
        ttk.Button(bar,text="Kopiuj raport",command=lambda:(self.clipboard_clear(),self.clipboard_append(state["report"]))).pack(side="left")
        ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")
        calculate()

    def show_print_material_planner(self):
        """MEGA: plan materiału, czasu, kosztu i kolejności druku."""
        results=self._print_planner_cached_results()
        if not results:
            answer=messagebox.askyesno("Plan druku","Brak aktualnych wyników Model 3D dla bieżącego stanu projektu.\n\nUruchomić teraz walidację Model 3D?\nPo zakończeniu ponownie wybierz Plan druku.",parent=self)
            if answer: self.after(50,self.run_geometry_print_validation)
            return
        profiles=self._print_planner_profiles(); saved=dict((self.app_config or {}).get("print_planner",{}) or {})
        material_default=str(saved.get("material",self.material_var.get() if hasattr(self,"material_var") else "PETG"))
        if material_default not in profiles: material_default="PETG"
        win=tk.Toplevel(self); win.title(f"Plan druku i materiałów — {self.APP_VERSION_LABEL}"); win.geometry("1320x820"); win.transient(self)
        controls=ttk.LabelFrame(win,text="Parametry szacowania",padding=8); controls.pack(fill="x",padx=10,pady=(10,6))
        vars_={
            "material":tk.StringVar(value=material_default),"density":tk.StringVar(),"price":tk.StringVar(),"flow":tk.StringVar(),"waste":tk.StringVar(),
            "copies":tk.StringVar(value=str(saved.get("copies",1))),"setup":tk.StringVar(value=str(saved.get("setup_min",8))),
            "bed_w":tk.StringVar(value=str(saved.get("bed_w",220))),"bed_d":tk.StringVar(value=str(saved.get("bed_d",220))),
            "spacing":tk.StringVar(value=str(saved.get("spacing",6))),"hour_cost":tk.StringVar(value=str(saved.get("printer_hour_cost",1.5))) }
        def load_profile(*_):
            p=profiles[vars_["material"].get()]
            vars_["density"].set(str(saved.get("density",p["density"])))
            vars_["price"].set(str(saved.get("price_kg",p["price"])))
            vars_["flow"].set(str(saved.get("flow_g_h",p["flow"])))
            vars_["waste"].set(str(saved.get("waste_pct",p["waste"])))
        fields=[("Materiał","material",12),("Gęstość g/cm³","density",9),("Cena zł/kg","price",9),("Przepływ g/h","flow",9),("Zapas %","waste",8),
                ("Kopie","copies",7),("Start/część min","setup",10),("Stół X mm","bed_w",9),("Stół Y mm","bed_d",9),("Odstęp mm","spacing",8),("Drukarka zł/h","hour_cost",9)]
        for col,(lab,key,w) in enumerate(fields):
            ttk.Label(controls,text=lab).grid(row=0,column=col,sticky="w",padx=3)
            if key=="material":
                cb=ttk.Combobox(controls,textvariable=vars_[key],values=list(profiles),state="readonly",width=w); cb.grid(row=1,column=col,padx=3); cb.bind("<<ComboboxSelected>>",load_profile)
            else: ttk.Entry(controls,textvariable=vars_[key],width=w).grid(row=1,column=col,padx=3)
        load_profile()
        summary_var=tk.StringVar(value="")
        ttk.Label(win,textvariable=summary_var,font=("Segoe UI",12,"bold"),padding=(10,4)).pack(fill="x")
        cols=("plate","part","copies","dims","mass","time","matcost","printercost","total")
        tree=ttk.Treeview(win,columns=cols,show="headings",height=17)
        for c,t,w in (("plate","Płyta",60),("part","Część",250),("copies","Szt.",55),("dims","Wymiary [mm]",170),("mass","Filament [g]",100),("time","Czas [h]",85),("matcost","Materiał [zł]",95),("printercost","Drukarka [zł]",100),("total","Razem [zł]",90)):
            tree.heading(c,text=t); tree.column(c,width=w,anchor="w")
        tree.pack(fill="both",expand=True,padx=10,pady=4)
        report_box=tk.Text(win,height=8,wrap="word"); report_box.pack(fill="x",padx=10,pady=(2,6))
        state={"plan":None,"report":"","path":None}
        def number(key,default):
            try: return float(str(vars_[key].get()).replace(",","."))
            except Exception: return default
        def calculate():
            try:
                mat=vars_["material"].get(); plan=self._build_print_plan(results,mat,number("density",1.27),number("price",85),number("flow",10.5),number("waste",7),int(number("copies",1)),number("setup",8),number("bed_w",220),number("bed_d",220),number("spacing",6),number("hour_cost",1.5))
                tree.delete(*tree.get_children())
                for p in sorted(plan["parts"],key=lambda x:(x["plate"],x["label"])):
                    d=p["dims"]; tree.insert("","end",values=(p["plate"],p["label"],p["copies"],f"{d[0]:.1f} × {d[1]:.1f} × {d[2]:.1f}",f"{p['mass_total']:.1f}",f"{p['print_h_total']:.2f}",f"{p['material_cost']:.2f}",f"{p['printer_cost']:.2f}",f"{p['total_cost']:.2f}"))
                t=plan["totals"]; summary_var.set(f"Filament: {t['mass']:.1f} g   |   Czas: {t['hours']:.2f} h   |   Płyty: {t['plates']}   |   Koszt: {t['total_cost']:.2f} zł")
                report=self._format_print_plan_report(plan); report_box.delete("1.0","end"); report_box.insert("1.0",report)
                state.update(plan=plan,report=report)
                cfg={"material":mat,"density":number("density",1.27),"price_kg":number("price",85),"flow_g_h":number("flow",10.5),"waste_pct":number("waste",7),"copies":int(number("copies",1)),"setup_min":number("setup",8),"bed_w":number("bed_w",220),"bed_d":number("bed_d",220),"spacing":number("spacing",6),"printer_hour_cost":number("hour_cost",1.5)}
                self.app_config["print_planner"]=cfg; self.save_app_config()
            except Exception as e:
                self.log_exception("print_planner",e); messagebox.showerror("Plan druku",str(e),parent=win)
        def save_report():
            if not state["report"]: calculate()
            reports=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(reports, parents=True, exist_ok=True)
            base=self.get_base_filename() or "projekt"; path=reports/f"{base}_PRINT_PLAN_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            self._atomic_write_text_file(path,state["report"]); state["path"]=path; messagebox.showinfo("Plan druku",f"Zapisano raport:\n{path}",parent=win)
        bar=ttk.Frame(win,padding=(10,0,10,10)); bar.pack(fill="x")
        ttk.Button(bar,text="Przelicz",command=calculate).pack(side="left")
        ttk.Button(bar,text="Zapisz raport TXT",command=save_report).pack(side="left",padx=6)
        ttk.Button(bar,text="Kopiuj raport",command=lambda:(self.clipboard_clear(),self.clipboard_append(state["report"]))).pack(side="left")
        ttk.Button(bar,text="Harmonogram drukarek",command=lambda:self.show_print_farm_scheduler(state.get("plan"),win)).pack(side="left",padx=6)
        ttk.Button(bar,text="Uruchom ponownie Model 3D",command=lambda:(win.destroy(),self.after(50,self.run_geometry_print_validation))).pack(side="left",padx=6)
        ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")
        calculate()

    def _print_job_history_project_fingerprint(self):
        """Odcisk konstrukcji niezależny od samej historii wydruków."""
        try:
            params = self.get_clean_project_params()
            for key in ("_print_job_history", "_preview_last_view", "_preview_project_camera_bookmarks"):
                params.pop(key, None)
            return self._project_release_fingerprint(params)
        except Exception:
            try:
                return self._print_planner_current_fingerprint()
            except Exception:
                return ""

    def _print_job_history_current_plan(self):
        """Buduje bieżący plan z ostatniej aktualnej walidacji Model 3D."""
        results = self._print_planner_cached_results()
        if not results:
            return None
        saved = dict((self.app_config or {}).get("print_planner", {}) or {})
        profiles = self._print_planner_profiles()
        material = str(saved.get("material", self.material_var.get() if hasattr(self, "material_var") else "PETG"))
        if material not in profiles:
            material = "PETG"
        profile = profiles[material]
        return self._build_print_plan(
            results,
            material,
            saved.get("density", profile["density"]),
            saved.get("price_kg", profile["price"]),
            saved.get("flow_g_h", profile["flow"]),
            saved.get("waste_pct", profile["waste"]),
            saved.get("copies", 1),
            saved.get("setup_min", 8),
            saved.get("bed_w", 220),
            saved.get("bed_d", 220),
            saved.get("spacing", 6),
            saved.get("printer_hour_cost", 1.5),
        )

    def _print_job_history_next_id(self):
        used = set()
        for item in getattr(self, "project_print_job_history", []) or []:
            raw = str(item.get("id", ""))
            m = re.fullmatch(r"J(\d+)", raw)
            if m:
                used.add(int(m.group(1)))
        idx = 1
        while idx in used:
            idx += 1
        return f"J{idx:03d}"

    def _print_job_history_status(self, item, current_fp=None):
        current_fp = current_fp if current_fp is not None else self._print_job_history_project_fingerprint()
        source_fp = str(item.get("project_fingerprint", "") or "")
        if source_fp and current_fp and source_fp != current_fp:
            return "STARSZA GEOMETRIA"
        quality = str(item.get("quality", "") or "").upper()
        fit = str(item.get("fit", "") or "").upper()
        if quality in ("NIEUDANY", "ODRZUT") or fit in ("NIE PASUJE", "KOLIZJA"):
            return "PROBLEM"
        if quality in ("DOBRY", "BARDZO DOBRY") and fit in ("PASUJE", "POTWIERDZONE"):
            return "POTWIERDZONY"
        return "ZAPISANY"

    def _format_print_job_history_report(self, items=None):
        items = list(items if items is not None else (getattr(self, "project_print_job_history", []) or []))
        current_fp = self._print_job_history_project_fingerprint()
        lines = [
            f"CASELAB 3D {self.APP_VERSION_LABEL}",
            "MEGA — REJESTR WYDRUKÓW I KONTROLI JAKOŚCI",
            "=" * 72,
            f"Data raportu: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Projekt: {self.get_project_title() if hasattr(self, 'get_project_title') else 'Nowy'}",
            f"Aktualny odcisk projektu: {current_fp}",
            "",
        ]
        if not items:
            lines.append("Brak zarejestrowanych wydruków.")
            return "\n".join(lines) + "\n"
        totals = {"planned_mass": 0.0, "actual_mass": 0.0, "planned_h": 0.0, "actual_h": 0.0}
        for item in items:
            status = self._print_job_history_status(item, current_fp)
            pm = float(item.get("planned_mass_g", 0) or 0); am = float(item.get("actual_mass_g", 0) or 0)
            ph = float(item.get("planned_hours", 0) or 0); ah = float(item.get("actual_hours", 0) or 0)
            totals["planned_mass"] += pm; totals["actual_mass"] += am
            totals["planned_h"] += ph; totals["actual_h"] += ah
            lines.extend([
                f"[{status}] {item.get('id', '')} — {item.get('name', 'Wydruk')}",
                f"  Data: {item.get('printed_at', item.get('created_at', ''))}",
                f"  Zakres: {item.get('scope', 'Komplet')} | Materiał: {item.get('material', '')} | Drukarka: {item.get('printer', '')}",
                f"  Masa: plan {pm:.1f} g | wykonanie {am:.1f} g | różnica {am-pm:+.1f} g",
                f"  Czas: plan {ph:.2f} h | wykonanie {ah:.2f} h | różnica {ah-ph:+.2f} h",
                f"  Jakość: {item.get('quality', '')} | Dopasowanie: {item.get('fit', '')}",
                f"  Odcisk źródłowy: {item.get('project_fingerprint', '')}",
            ])
            notes = str(item.get("notes", "") or "").strip()
            if notes:
                lines.append(f"  Notatki: {notes}")
            lines.append("")
        lines.extend([
            "=" * 72,
            "PODSUMOWANIE",
            f"Wpisy: {len(items)}",
            f"Masa łącznie: plan {totals['planned_mass']:.1f} g | wykonanie {totals['actual_mass']:.1f} g | różnica {totals['actual_mass']-totals['planned_mass']:+.1f} g",
            f"Czas łącznie: plan {totals['planned_h']:.2f} h | wykonanie {totals['actual_h']:.2f} h | różnica {totals['actual_h']-totals['planned_h']:+.2f} h",
        ])
        return "\n".join(lines) + "\n"

    def _show_print_job_editor(self, parent, item=None):
        item = copy.deepcopy(item or {})
        plan = self._print_job_history_current_plan()
        totals = (plan or {}).get("totals", {})
        default_material = (plan or {}).get("material", "PETG")
        default_printer = ""
        try:
            printers = ((self.app_config or {}).get("print_farm", {}) or {}).get("printers", [])
            enabled = [p for p in printers if p.get("enabled", True)]
            if enabled:
                default_printer = str(enabled[0].get("name", ""))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        win = tk.Toplevel(parent); win.title("Wpis rejestru wydruku"); win.geometry("720x650"); win.transient(parent); win.grab_set()
        body = ttk.Frame(win, padding=12); body.pack(fill="both", expand=True)
        vars_ = {
            "name": tk.StringVar(value=str(item.get("name", "Wydruk kompletu"))),
            "printed_at": tk.StringVar(value=str(item.get("printed_at", datetime.now().strftime("%Y-%m-%d %H:%M")))),
            "scope": tk.StringVar(value=str(item.get("scope", "Komplet"))),
            "material": tk.StringVar(value=str(item.get("material", default_material))),
            "printer": tk.StringVar(value=str(item.get("printer", default_printer))),
            "planned_mass_g": tk.StringVar(value=str(item.get("planned_mass_g", round(float(totals.get("mass", 0) or 0), 1)))),
            "actual_mass_g": tk.StringVar(value=str(item.get("actual_mass_g", round(float(totals.get("mass", 0) or 0), 1)))),
            "planned_hours": tk.StringVar(value=str(item.get("planned_hours", round(float(totals.get("hours", 0) or 0), 2)))),
            "actual_hours": tk.StringVar(value=str(item.get("actual_hours", round(float(totals.get("hours", 0) or 0), 2)))),
            "quality": tk.StringVar(value=str(item.get("quality", "DOBRY"))),
            "fit": tk.StringVar(value=str(item.get("fit", "PASUJE"))),
        }
        rows = [
            ("Nazwa wpisu", "name", "entry"), ("Data wydruku", "printed_at", "entry"),
            ("Zakres", "scope", "combo"), ("Materiał", "material", "combo"),
            ("Drukarka", "printer", "entry"), ("Masa planowana [g]", "planned_mass_g", "entry"),
            ("Masa rzeczywista [g]", "actual_mass_g", "entry"), ("Czas planowany [h]", "planned_hours", "entry"),
            ("Czas rzeczywisty [h]", "actual_hours", "entry"), ("Jakość", "quality", "combo"),
            ("Dopasowanie", "fit", "combo"),
        ]
        for r, (label, key, kind) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=r, column=0, sticky="w", pady=4)
            if kind == "combo":
                values = {
                    "scope": ["Komplet", "Połówki", "Panele", "Klapka LiPo", "Ramka wyświetlacza", "Część własna"],
                    "material": ["PLA", "PETG", "ABS", "ASA", "Inny"],
                    "quality": ["BARDZO DOBRY", "DOBRY", "AKCEPTOWALNY", "NIEUDANY", "ODRZUT"],
                    "fit": ["POTWIERDZONE", "PASUJE", "WYMAGA KOREKTY", "NIE PASUJE", "KOLIZJA"],
                }[key]
                w = ttk.Combobox(body, textvariable=vars_[key], values=values, state="readonly", width=35)
            else:
                w = ttk.Entry(body, textvariable=vars_[key], width=38)
            w.grid(row=r, column=1, sticky="ew", pady=4, padx=(8, 0))
        body.columnconfigure(1, weight=1)
        ttk.Label(body, text="Notatki montażowe / problemy / korekty").grid(row=len(rows), column=0, columnspan=2, sticky="w", pady=(10, 4))
        notes = tk.Text(body, height=8, wrap="word"); notes.grid(row=len(rows)+1, column=0, columnspan=2, sticky="nsew")
        notes.insert("1.0", str(item.get("notes", "") or "")); body.rowconfigure(len(rows)+1, weight=1)
        result = {"value": None}
        def fnum(key):
            raw = str(vars_[key].get()).strip().replace(",", ".")
            val = float(raw or 0)
            if val < 0: raise ValueError(f"Pole nie może być ujemne: {key}")
            return val
        def accept():
            try:
                data = copy.deepcopy(item)
                data.update({
                    "id": str(item.get("id") or self._print_job_history_next_id()),
                    "name": vars_["name"].get().strip() or "Wydruk",
                    "printed_at": vars_["printed_at"].get().strip(),
                    "scope": vars_["scope"].get(), "material": vars_["material"].get(),
                    "printer": vars_["printer"].get().strip(),
                    "planned_mass_g": fnum("planned_mass_g"), "actual_mass_g": fnum("actual_mass_g"),
                    "planned_hours": fnum("planned_hours"), "actual_hours": fnum("actual_hours"),
                    "quality": vars_["quality"].get(), "fit": vars_["fit"].get(),
                    "notes": notes.get("1.0", "end").strip(),
                    "project_fingerprint": str(item.get("project_fingerprint") or self._print_job_history_project_fingerprint()),
                    "project_title": self.get_project_title() if hasattr(self, "get_project_title") else "Nowy",
                    "created_at": str(item.get("created_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                    "modified_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "app_version": self.APP_VERSION,
                })
                result["value"] = data; win.destroy()
            except Exception as exc:
                messagebox.showerror("Rejestr wydruków", str(exc), parent=win)
        bar = ttk.Frame(win, padding=(12, 0, 12, 12)); bar.pack(fill="x")
        ttk.Button(bar, text="Zapisz wpis", command=accept).pack(side="left")
        ttk.Button(bar, text="Anuluj", command=win.destroy).pack(side="right")
        parent.wait_window(win)
        return result["value"]

    def show_print_job_history(self):
        """FIX278W230 MEGA: projektowy rejestr fizycznych wydruków."""
        try:
            win = tk.Toplevel(self); win.title(f"Rejestr wydruków i jakości — {self.APP_VERSION_LABEL}"); win.geometry("1280x760"); win.transient(self)
            head = ttk.Frame(win, padding=10); head.pack(fill="x")
            status_var = tk.StringVar(value="")
            ttk.Label(head, text="Historia fizycznych wydruków", font=("Segoe UI", 13, "bold")).pack(side="left")
            ttk.Label(head, textvariable=status_var).pack(side="right")
            filters = ttk.Frame(win, padding=(10, 0, 10, 6)); filters.pack(fill="x")
            search_var = tk.StringVar(); filter_var = tk.StringVar(value="Wszystkie")
            ttk.Label(filters, text="Szukaj").pack(side="left"); ttk.Entry(filters, textvariable=search_var, width=32).pack(side="left", padx=(5, 12))
            ttk.Label(filters, text="Status").pack(side="left"); ttk.Combobox(filters, textvariable=filter_var, values=["Wszystkie", "POTWIERDZONY", "ZAPISANY", "PROBLEM", "STARSZA GEOMETRIA"], state="readonly", width=18).pack(side="left", padx=5)
            cols = ("status", "id", "date", "name", "scope", "material", "printer", "mass", "time", "quality", "fit")
            tree = ttk.Treeview(win, columns=cols, show="headings", selectmode="extended")
            widths = {"status":130,"id":60,"date":125,"name":180,"scope":100,"material":75,"printer":130,"mass":135,"time":125,"quality":110,"fit":120}
            labels = {"status":"Status","id":"ID","date":"Data","name":"Nazwa","scope":"Zakres","material":"Materiał","printer":"Drukarka","mass":"Masa plan/real [g]","time":"Czas plan/real [h]","quality":"Jakość","fit":"Dopasowanie"}
            for c in cols: tree.heading(c, text=labels[c]); tree.column(c, width=widths[c], anchor="w")
            tree.pack(fill="both", expand=True, padx=10, pady=4)
            detail = tk.Text(win, height=8, wrap="word"); detail.pack(fill="x", padx=10, pady=(2, 6))
            def selected_indices():
                out=[]
                for iid in tree.selection():
                    try: out.append(int(iid))
                    except Exception:  # noqa: E722
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return out
            def refresh(select_id=None):
                tree.delete(*tree.get_children()); current_fp=self._print_job_history_project_fingerprint(); q=search_var.get().strip().lower(); wanted=filter_var.get()
                visible=0
                for idx,item in enumerate(getattr(self,"project_print_job_history",[]) or []):
                    status=self._print_job_history_status(item,current_fp)
                    hay=" ".join(str(item.get(k,"")) for k in ("id","name","scope","material","printer","quality","fit","notes")).lower()
                    if q and q not in hay: continue
                    if wanted!="Wszystkie" and status!=wanted: continue
                    pm=float(item.get("planned_mass_g",0) or 0); am=float(item.get("actual_mass_g",0) or 0); ph=float(item.get("planned_hours",0) or 0); ah=float(item.get("actual_hours",0) or 0)
                    tree.insert("","end",iid=str(idx),values=(status,item.get("id",""),item.get("printed_at",""),item.get("name",""),item.get("scope",""),item.get("material",""),item.get("printer",""),f"{pm:.1f} / {am:.1f}",f"{ph:.2f} / {ah:.2f}",item.get("quality",""),item.get("fit","")))
                    visible+=1
                    if select_id and item.get("id")==select_id: tree.selection_set(str(idx)); tree.see(str(idx))
                total=len(getattr(self,"project_print_job_history",[]) or []); stale=sum(1 for x in self.project_print_job_history if self._print_job_history_status(x,current_fp)=="STARSZA GEOMETRIA")
                status_var.set(f"Widoczne: {visible}/{total} | Starsza geometria: {stale}")
                show_detail()
            def show_detail(*_):
                detail.delete("1.0","end"); ids=selected_indices()
                if len(ids)==1 and 0<=ids[0]<len(self.project_print_job_history):
                    detail.insert("1.0",self._format_print_job_history_report([self.project_print_job_history[ids[0]]]))
            def add_item():
                data=self._show_print_job_editor(win)
                if not data:return
                self.push_undo_state("dodanie wpisu rejestru wydruku"); self.project_print_job_history.append(data); self.schedule_autosave(); refresh(data.get("id"))
            def edit_item():
                ids=selected_indices()
                if len(ids)!=1: messagebox.showinfo("Rejestr wydruków","Wybierz jeden wpis.",parent=win); return
                idx=ids[0]; data=self._show_print_job_editor(win,self.project_print_job_history[idx])
                if not data:return
                self.push_undo_state("edycja wpisu rejestru wydruku"); self.project_print_job_history[idx]=data; self.schedule_autosave(); refresh(data.get("id"))
            def delete_items():
                ids=sorted(selected_indices(),reverse=True)
                if not ids:return
                if not messagebox.askyesno("Rejestr wydruków",f"Usunąć zaznaczone wpisy: {len(ids)}?",parent=win):return
                self.push_undo_state("usunięcie wpisów rejestru wydruku")
                for idx in ids:
                    if 0<=idx<len(self.project_print_job_history): self.project_print_job_history.pop(idx)
                self.schedule_autosave(); refresh()
            def save_txt():
                reports=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(reports, parents=True, exist_ok=True); base=self.get_base_filename() or "projekt"
                path=reports/f"{base}_PRINT_JOB_HISTORY_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"; self._atomic_write_text_file(path,self._format_print_job_history_report()); messagebox.showinfo("Rejestr wydruków",f"Zapisano raport:\n{path}",parent=win)
            def save_csv():
                reports=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(reports, parents=True, exist_ok=True); base=self.get_base_filename() or "projekt"
                path=reports/f"{base}_PRINT_JOB_HISTORY_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                tmp=path.with_name(path.name+".tmp")
                fields=["status","id","printed_at","name","scope","material","printer","planned_mass_g","actual_mass_g","planned_hours","actual_hours","quality","fit","notes","project_fingerprint"]
                current_fp=self._print_job_history_project_fingerprint()
                with io_fs.open_file(tmp, 'w', newline='', encoding='utf-8-sig') as fh:
                    w=csv.DictWriter(fh,fieldnames=fields,delimiter=";"); w.writeheader()
                    for item in self.project_print_job_history:
                        row={k:item.get(k,"") for k in fields}; row["status"]=self._print_job_history_status(item,current_fp); w.writerow(row)
                    fh.flush(); os.fsync(fh.fileno())
                io_fs.atomic_replace(tmp, path); messagebox.showinfo("Rejestr wydruków",f"Zapisano CSV:\n{path}",parent=win)
            bar=ttk.Frame(win,padding=(10,0,10,10)); bar.pack(fill="x")
            for label,cmd in (("Nowy wpis",add_item),("Edytuj",edit_item),("Usuń",delete_items),("Raport TXT",save_txt),("Eksport CSV",save_csv),("Odśwież",refresh)):
                ttk.Button(bar,text=label,command=cmd).pack(side="left",padx=(0,5))
            ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")
            tree.bind("<<TreeviewSelect>>",show_detail); tree.bind("<Double-Button-1>",lambda e:edit_item()); search_var.trace_add("write",lambda *_:refresh()); filter_var.trace_add("write",lambda *_:refresh())
            refresh()
        except Exception as exc:
            self.log_exception("show_print_job_history",exc); messagebox.showerror("Rejestr wydruków",str(exc),parent=self)
