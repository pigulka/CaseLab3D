import json
import tkinter as tk
from tkinter import ttk


def show_command_diagnostics(app):
    dispatcher = app.project_controller.commands
    win = tk.Toplevel(app)
    win.title(f"Diagnostyka komend — W410 — {getattr(app, 'APP_VERSION_LABEL', '')}")
    win.geometry("1120x700")
    win.minsize(850, 520)
    win.transient(app)

    stats_var = tk.StringVar()
    ttk.Label(win, textvariable=stats_var, anchor="w").pack(fill="x", padx=10, pady=(10, 4))
    cols=("time","command","source","status","ms","error")
    tree=ttk.Treeview(win, columns=cols, show="headings", height=20)
    widths=(190,190,120,80,90,360)
    labels=("Czas UTC","Komenda","Źródło","Stan","ms","Błąd / wynik")
    for c,w,l in zip(cols,widths,labels):
        tree.heading(c,text=l); tree.column(c,width=w,anchor="w")
    tree.pack(fill="both",expand=True,padx=10,pady=4)
    detail=tk.Text(win,height=8,wrap="word")
    detail.pack(fill="x",padx=10,pady=4)

    def refresh():
        stats=dispatcher.stats()
        stats_var.set(f"Zarejestrowane: {stats['registered']} | żądania: {stats['requested']} | OK: {stats['completed']} | błędy: {stats['failed']} | średnio: {stats['average_duration_ms']} ms | max: {stats['max_duration_ms']} ms")
        tree.delete(*tree.get_children())
        rows=dispatcher.history()
        for i,row in enumerate(reversed(rows)):
            status="OK" if row.get("ok") else "BŁĄD"
            info=row.get("error") or json.dumps(row.get("value"),ensure_ascii=False)[:350]
            tree.insert("", "end", iid=str(i), values=(row.get("finished_utc",""),row.get("name",""),row.get("source",""),status,row.get("duration_ms",0),info), tags=("ok" if row.get("ok") else "bad",))
        win._command_rows=list(reversed(rows))
    def selected(_event=None):
        sel=tree.selection()
        if not sel:return
        row=win._command_rows[int(sel[0])]
        detail.delete("1.0","end"); detail.insert("1.0",json.dumps(row,ensure_ascii=False,indent=2,default=str))
    tree.bind("<<TreeviewSelect>>",selected)
    buttons=ttk.Frame(win); buttons.pack(fill="x",padx=10,pady=(4,10))
    ttk.Button(buttons,text="Odśwież",command=refresh).pack(side="left")
    ttk.Button(buttons,text="Test: walidacja pustego projektu",command=lambda: (app.project_controller.validate_project(params={},holes=[],texts=[],constraints=[]),refresh())).pack(side="left",padx=6)
    ttk.Button(buttons,text="Wyczyść historię",command=lambda:(dispatcher.clear_history(),refresh())).pack(side="left")
    ttk.Button(buttons,text="Zamknij",command=win.destroy).pack(side="right")
    refresh()
    return win
