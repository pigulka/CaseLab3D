# -*- coding: utf-8 -*-
"""FIX278W1680 — moduł walidacji projektu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
from caselab_core.display_mode_contract import (
    fixed_display_bezel_active, fixed_display_clamp_active,
)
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

class AssemblyGuideMixin:
    def _assembly_guide_fingerprint(self, params=None):
            """Odcisk stanu wpływającego na kolejność i treść montażu."""
            if params is None:
                params = self.read_params()
            payload = dict(params or {})
            for key in ("_assembly_instruction_progress", "_print_job_history", "_preview_last_view",
                        "_preview_project_camera_bookmarks", "_app_version", "_app_version_label"):
                payload.pop(key, None)
            raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
            return hashlib.sha256(raw).hexdigest()

    def _build_assembly_guide_steps(self, params=None):
            """Buduje instrukcję montażu zależną od aktywnych modułów projektu."""
            if params is None:
                params = self.read_params()
            def b(key, default=False): return bool(params.get(key, default))
            def f(key, default=0.0):
                try: return float(params.get(key, default) or default)
                except Exception: return float(default)
            steps=[]
            def add(step_id, phase, title, detail, check=""):
                steps.append({"id":step_id,"phase":phase,"title":title,"detail":detail,"check":check})
            parts = self.get_complete_stl_export_modes(params)
            labels = [label for _,label in parts]
            add("prepare_parts","1. Przygotowanie","Przygotuj wszystkie wydrukowane części",
                "Sprawdź komplet: " + (", ".join(labels) if labels else "BODY i LID") + ". Usuń podpory, nitki i resztki brim.",
                "Wszystkie części są obecne, czyste i bez pęknięć.")
            add("inspect_surfaces","1. Przygotowanie","Kontrola powierzchni współpracujących",
                "Przymierz na sucho pióro/rowek, zatrzaski, prowadnice paneli oraz klapkę. Usuń wyłącznie lokalne zadziory — nie szlifuj całych powierzchni bez potrzeby.",
                "Elementy przesuwają się i zatrzaskują bez nadmiernej siły.")
            if b("front_panel_enabled") or b("back_panel_enabled"):
                enabled=[]
                if b("front_panel_enabled"): enabled.append("FRONT")
                if b("back_panel_enabled"): enabled.append("BACK")
                add("prepare_panels","2. Panele","Przygotuj panele " + "/".join(enabled),
                    "Zamontuj w panelach gniazda, złącza, przyciski lub przepusty przed wsunięciem panelu do obudowy. Sprawdź kierunek góra/dół i stronę zewnętrzną.",
                    "Osprzęt paneli jest dokręcony i nie koliduje z prowadnicami.")
            if b("lid_display_enabled"):
                display_bits=[]
                if fixed_display_bezel_active(params): display_bits.append("ozdobną ramkę")
                if fixed_display_clamp_active(params): display_bits.append("docisk")
                if b("lid_display_posts_enabled", True): display_bits.append("mocowanie na słupkach")
                add("install_display","3. LID","Zamontuj wyświetlacz w LID",
                    "Ustaw ekran względem okna, zamontuj " + (", ".join(display_bits) if display_bits else "wyświetlacz") + ". Nie dociskaj szkła bezpośrednio śrubą.",
                    "Obraz jest wycentrowany, a taśma/przewody nie są zagięte.")
            if b("battery_lipo_enabled"):
                add("install_lipo","4. Elektronika","Umieść LiPo w przewidzianej strefie",
                    f"Ogniwo nominalne: {f('battery_lipo_w',35):.1f} × {f('battery_lipo_l',45):.1f} × {f('battery_lipo_h',5):.1f} mm. Zabezpiecz je miękką taśmą lub uchwytem, bez punktowego nacisku.",
                    "Ogniwo nie porusza się, przewody nie są ściśnięte i nie przechodzą przez zatrzaski.")
            if b("pcb_board_enabled"):
                add("install_pcb","4. Elektronika","Zamontuj PCB na słupkach",
                    f"Ustaw PCB na wysokości Z={f('pcb_board_z',0):.2f} mm. Najpierw złap wszystkie śruby luźno, następnie dokręcaj naprzemiennie.",
                    "PCB leży płasko, nie jest wygięte i zachowuje luz do ścian/paneli.")
                add("connect_wiring","4. Elektronika","Podłącz przewody i złącza",
                    "Podłącz wyświetlacz, zasilanie, USB, DB9 i pozostałe moduły. Zostaw niewielką pętlę serwisową, ale nie prowadź przewodów przez linię podziału.",
                    "Każde złącze jest w pełni wsunięte, a przewody mają bezpieczną trasę.")
            if b("front_panel_enabled"):
                add("insert_front_panel","5. Zamknięcie","Wsuń panel FRONT",
                    "Wprowadź panel równolegle w obie prowadnice. Nie wciskaj narożnika jednostronnie. Sprawdź, czy złącza trafiają w przygotowaną strefę PCB.",
                    "Panel siedzi równo, nie wygina się i nie wypycha PCB.")
            if b("back_panel_enabled"):
                add("insert_back_panel","5. Zamknięcie","Wsuń panel BACK",
                    "Wprowadź panel równolegle w prowadnice i sprawdź dostęp do USB/złączy przed zamknięciem obudowy.",
                    "Panel siedzi równo i wszystkie złącza są dostępne.")
            add("open_test","6. Test","Wykonaj test przed zamknięciem",
                "Podłącz zasilanie przy otwartej obudowie. Sprawdź uruchomienie, ekran, komunikację, przyciski i wszystkie złącza. Przerwij natychmiast przy grzaniu, zapachu lub nadmiernym poborze prądu.",
                "Urządzenie działa poprawnie przez test próbny.")
            if self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID")):
                joint = "pióro i rowek" if b("shell_joint_enabled", True) else "krawędzie połówek"
                snap = " Zatrzaski dociskaj parami po lewej i prawej stronie." if b("shell_snap_enabled", True) else ""
                add("close_case","7. Zamknięcie","Połącz połówkę dolną i górną",
                    f"Najpierw wyrównaj {joint}, upewnij się, że żaden przewód nie leży na linii podziału.{snap}",
                    "Szczelina jest równa na całym obwodzie, a wszystkie zatrzaski weszły prawidłowo.")
            else:
                add("close_case","7. Zamknięcie","Załóż LID na BODY",
                    "Wyrównaj pokrywkę bez przekoszenia. Jeżeli są śruby, dokręcaj je krzyżowo i tylko do lekkiego oporu tworzywa.",
                    "Pokrywka leży równo, nie kołysze się i nie ściska przewodów.")
            if b("battery_lipo_enabled") and b("battery_lipo_hatch_enabled"):
                add("close_battery_hatch","7. Zamknięcie","Załóż klapkę LiPo",
                    "Ułóż przewody wewnątrz wnęki i zamknij klapkę bez nacisku na ogniwo. Dokręć śruby równomiernie.",
                    "Klapka przylega, a ogniwo nie jest ściśnięte.")
            add("final_test","8. Odbiór","Końcowa kontrola funkcjonalna",
                "Powtórz pełny test po zamknięciu. Sprawdź dostęp do złączy, działanie przycisków, stabilność wyświetlacza i brak odgłosów luźnych części.",
                "Urządzenie działa po zamknięciu i jest gotowe do użytkowania.")
            rows=self._assembly_validation_rows(params)
            issues=[r for r in rows if r.get("status") in ("BŁĄD","UWAGA")]
            if issues:
                detail="\n".join(f"- [{r.get('status')}] {r.get('area')} — {r.get('title')}: {r.get('detail')}" for r in issues)
                steps.insert(0,{"id":"validation_issues","phase":"0. Przed montażem","title":"Sprawdź wyniki walidacji złożenia","detail":detail,"check":"Wszystkie błędy usunięto, a ostrzeżenia świadomie zaakceptowano."})
            return steps

    def _format_assembly_guide_report(self, steps, completed=None):
            completed=set(completed or [])
            lines=[f"CASELAB 3D {self.APP_VERSION_LABEL}","MEGA — INTERAKTYWNA INSTRUKCJA MONTAŻU","="*72,
                   f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",f"Projekt: {self.get_base_filename() or self.safe_project_file_stem() or 'projekt'}",""]
            for idx,step in enumerate(steps,1):
                done="X" if step.get("id") in completed else " "
                lines += [f"[{done}] KROK {idx}: {step.get('title')}",f"Etap: {step.get('phase')}",step.get('detail','')]
                if step.get('check'): lines.append("Kontrola: "+step['check'])
                lines.append("")
            lines += ["="*72,f"Postęp: {len(completed & {x.get('id') for x in steps})}/{len(steps)} kroków."]
            return "\n".join(lines)+"\n"

    def show_assembly_guide(self):
            """FIX278W241: interaktywna, projektowa instrukcja montażu."""
            try:
                if not self.commit_pending_editors_before_operation("otwarciem instrukcji montażu", ask=True):
                    return
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            params=self.read_params(); steps=self._build_assembly_guide_steps(params); fp=self._assembly_guide_fingerprint(params)
            progress=dict(getattr(self,"project_assembly_instruction_progress",{}) or {})
            stale=progress.get("fingerprint") != fp
            completed=set(progress.get("completed",[]) if not stale else [])
            win=tk.Toplevel(self); win.title(f"Instrukcja montażu — {self.APP_VERSION_LABEL}"); win.geometry("1100x720"); win.transient(self)
            header=ttk.Frame(win,padding=8); header.pack(fill="x")
            ttk.Label(header,text="Interaktywna instrukcja montażu",font=("Segoe UI",14,"bold")).pack(side="left")
            progress_var=tk.StringVar(); ttk.Label(header,textvariable=progress_var).pack(side="right")
            if stale and progress:
                ttk.Label(win,text="Projekt zmienił się od ostatniego montażu — wcześniejsze odznaczenia nie zostały zastosowane.",foreground="#9a5b00").pack(fill="x",padx=10)
            pan=ttk.Panedwindow(win,orient="horizontal"); pan.pack(fill="both",expand=True,padx=8,pady=(4,8))
            left=ttk.Frame(pan); right=ttk.Frame(pan); pan.add(left,weight=3); pan.add(right,weight=4)
            tree=ttk.Treeview(left,columns=("done","phase","title"),show="headings",selectmode="browse")
            tree.heading("done",text="✓"); tree.heading("phase",text="Etap"); tree.heading("title",text="Krok")
            tree.column("done",width=42,anchor="center",stretch=False); tree.column("phase",width=125,stretch=False); tree.column("title",width=350)
            y=ttk.Scrollbar(left,orient="vertical",command=tree.yview); tree.configure(yscrollcommand=y.set); tree.pack(side="left",fill="both",expand=True); y.pack(side="right",fill="y")
            detail=tk.Text(right,wrap="word",font=("Segoe UI",10),padx=10,pady=10); detail.pack(fill="both",expand=True)
            current_map={}
            def save_progress():
                self.project_assembly_instruction_progress={"fingerprint":fp,"completed":sorted(completed),"updated_at":datetime.now().isoformat(timespec="seconds")}
                self.schedule_autosave()
            def refresh(select_id=None):
                tree.delete(*tree.get_children()); current_map.clear()
                for idx,step in enumerate(steps,1):
                    iid=str(idx-1); current_map[iid]=step
                    tree.insert("", "end", iid=iid, values=("TAK" if step['id'] in completed else "",step['phase'],step['title']))
                progress_var.set(f"Postęp: {len(completed)}/{len(steps)} ({(100*len(completed)/len(steps) if steps else 0):.0f}%)")
                if select_id is not None and str(select_id) in current_map:
                    tree.selection_set(str(select_id)); tree.see(str(select_id)); show_detail()
            def show_detail(event=None):
                sel=tree.selection(); detail.configure(state="normal"); detail.delete("1.0","end")
                if not sel: detail.insert("1.0","Wybierz krok z listy.")
                else:
                    st=current_map.get(sel[0],{}); idx=int(sel[0])+1
                    state="WYKONANO" if st.get('id') in completed else "DO WYKONANIA"
                    detail.insert("end",f"KROK {idx}: {st.get('title')}\n",("h",)); detail.insert("end",f"Etap: {st.get('phase')}\nStatus: {state}\n\n")
                    detail.insert("end",st.get('detail','')+"\n\n")
                    if st.get('check'): detail.insert("end","KONTROLA ODBIORCZA:\n"+st['check']+"\n")
                    detail.tag_configure("h",font=("Segoe UI",13,"bold"))
                detail.configure(state="disabled")
            def toggle(event=None):
                sel=tree.selection()
                if not sel:return
                st=current_map.get(sel[0]); sid=st.get('id')
                self.push_undo_state("zmiana postępu instrukcji montażu")
                if sid in completed: completed.remove(sid)
                else: completed.add(sid)
                save_progress(); refresh(sel[0])
            def reset_progress():
                if completed and not messagebox.askyesno("Instrukcja montażu","Wyzerować cały postęp montażu?",parent=win): return
                self.push_undo_state("wyzerowanie instrukcji montażu"); completed.clear(); save_progress(); refresh("0")
            def copy_report():
                text=self._format_assembly_guide_report(steps,completed); self.clipboard_clear(); self.clipboard_append(text); self.set_status("Skopiowano instrukcję montażu")
            def save_txt():
                out=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(out, parents=True, exist_ok=True); stem=self.safe_project_file_stem() or "projekt"
                path=out/f"{stem}_INSTRUKCJA_MONTAZU_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"; self._atomic_write_text_file(path,self._format_assembly_guide_report(steps,completed)); messagebox.showinfo("Instrukcja montażu",f"Zapisano:\n{path}",parent=win)
            def save_html():
                out=self.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(out, parents=True, exist_ok=True); stem=self.safe_project_file_stem() or "projekt"
                path=out/f"{stem}_INSTRUKCJA_MONTAZU_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
                cards=[]
                for i,st in enumerate(steps,1):
                    done=st['id'] in completed; cls="done" if done else "todo"
                    cards.append(f"<section class='{cls}'><h2>{'✓' if done else '□'} Krok {i}: {html_escape(st['title'])}</h2><p><b>{html_escape(st['phase'])}</b></p><p>{html_escape(st['detail']).replace(chr(10),'<br>')}</p><p><b>Kontrola:</b> {html_escape(st.get('check',''))}</p></section>")
                html="""<!doctype html><html lang='pl'><meta charset='utf-8'><title>Instrukcja montażu</title><style>body{font-family:Segoe UI,Arial;max-width:900px;margin:auto;padding:24px;background:#f4f6f8}section{background:white;border-left:6px solid #888;padding:14px 18px;margin:12px 0;box-shadow:0 1px 4px #bbb}.done{border-color:#1c8c4a}.todo{border-color:#cc8a00}h1{margin-bottom:4px}h2{font-size:18px}</style><body>"""+f"<h1>CaseLab 3D — instrukcja montażu</h1><p>{html_escape(self.APP_VERSION_LABEL)}<br>Projekt: {html_escape(self.get_base_filename() or 'projekt')}</p>"+"".join(cards)+"</body></html>"
                self._atomic_write_text_file(path,html); messagebox.showinfo("Instrukcja montażu",f"Zapisano HTML:\n{path}",parent=win)
            tree.bind("<<TreeviewSelect>>",show_detail); tree.bind("<Double-1>",toggle)
            btn=ttk.Frame(win,padding=(8,0,8,8)); btn.pack(fill="x")
            ttk.Button(btn,text="Zmień status",command=toggle).pack(side="left",padx=(0,5)); ttk.Button(btn,text="Wyzeruj postęp",command=reset_progress).pack(side="left",padx=(0,5))
            ttk.Button(btn,text="Kopiuj",command=copy_report).pack(side="right",padx=(5,0)); ttk.Button(btn,text="Zapisz TXT",command=save_txt).pack(side="right",padx=(5,0)); ttk.Button(btn,text="Zapisz HTML",command=save_html).pack(side="right",padx=(5,0)); ttk.Button(btn,text="Zamknij",command=win.destroy).pack(side="right",padx=(5,0))
            refresh("0")
