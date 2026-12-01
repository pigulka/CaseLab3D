"""Centrum walidacji W360 wydzielone z głównej klasy aplikacji."""
from caselab_app.ui_state_manager import io_adapter as _ui_io_adapter
io_fs = _ui_io_adapter()
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

def show_validation_services_center(app):
    try:
        project_report=app._build_w360_project_validation_report()
        params=app.read_params(); assembly_report=app.assembly_validation_service.validate(params)
        app.last_validation_reports["assembly"]=assembly_report
    except Exception as exc:
        app.log_exception("show_validation_services_center",exc)
        messagebox.showerror("Centrum walidacji W360",str(exc),parent=app); return None
    win=tk.Toplevel(app); win.title("Centrum walidacji — W370 UI Modules"); win.geometry("1180x760"); win.transient(app)
    outer=ttk.Frame(win,padding=10); outer.pack(fill="both",expand=True)
    head=ttk.Frame(outer); head.pack(fill="x",pady=(0,8))
    ttk.Label(head,text="Centrum walidacji W360",font=("Segoe UI",15,"bold")).pack(side="left")
    summary_var=tk.StringVar(); ttk.Label(head,textvariable=summary_var).pack(side="left",padx=14)
    cols=("scope","severity","code","component","message"); tree=ttk.Treeview(outer,columns=cols,show="headings",height=24)
    for col,title,width in (("scope","Zakres",105),("severity","Poziom",90),("code","Kod",210),("component","Element",150),("message","Opis",560)):
        tree.heading(col,text=title); tree.column(col,width=width,anchor="w")
    for tag,color in (("error","#f8d7da"),("warning","#fff3cd"),("accepted","#dbeafe"),("info","#e9ecef"),("ok","#d1e7dd")): tree.tag_configure(tag,background=color)
    tree.pack(fill="both",expand=True)
    detail_var=tk.StringVar(value="Wybierz pozycję, aby zobaczyć szczegóły.")
    ttk.Label(outer,textvariable=detail_var,wraplength=1140,justify="left",padding=(2,8)).pack(fill="x")
    issue_map={}
    def fill():
        tree.delete(*tree.get_children()); issue_map.clear(); idx=0
        for scope,rep in (("Projekt",project_report),("Złożenie",assembly_report)):
            for issue in rep.issues:
                iid=str(idx); idx+=1; issue_map[iid]=issue
                tree.insert("","end",iid=iid,values=(scope,issue.severity_label,issue.code,issue.component or "—",issue.message),tags=(issue.severity,))
        pc,ac=project_report.counts,assembly_report.counts
        summary_var.set(f"Projekt: {project_report.display_status} | Złożenie: {assembly_report.display_status} | Błędy {pc.get('error',0)+ac.get('error',0)} | Ostrzeżenia {pc.get('warning',0)+ac.get('warning',0)}")
    def selected(event=None):
        sel=tree.selection(); issue=issue_map.get(sel[0]) if sel else None
        if issue: detail_var.set(issue.detail or issue.message)
    def export_txt():
        out=app.get_output_dir_safe()/"REPORTS"; io_fs.ensure_directory(out, parents=True, exist_ok=True)
        base=app.get_base_filename() or "projekt"; path=out/f"{base}_VALIDATION_W360_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        body=project_report.to_text("CASELAB 3D — WALIDACJA STRUKTURY PROJEKTU")+"\n\n"+assembly_report.to_text("CASELAB 3D — WALIDACJA ZŁOŻENIA")
        app._atomic_write_text_file(path,body); messagebox.showinfo("Centrum walidacji W360",f"Zapisano raport:\n{path}",parent=win)
    bar=ttk.Frame(outer); bar.pack(fill="x",pady=(6,0))
    ttk.Button(bar,text="Pełna walidacja Model 3D",command=lambda:(win.destroy(),app.after(100,app.run_geometry_print_validation))).pack(side="left")
    ttk.Button(bar,text="Eksport raportu TXT",command=export_txt).pack(side="left",padx=6)
    ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")
    tree.bind("<<TreeviewSelect>>",selected); fill(); return win
