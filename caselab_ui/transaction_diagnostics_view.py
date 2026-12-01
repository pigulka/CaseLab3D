import json
import tkinter as tk
from tkinter import ttk


def show_transaction_diagnostics(app):
    manager = app.project_controller.transactions
    win = tk.Toplevel(app)
    win.title(f"Diagnostyka transakcji — W420 — {getattr(app, 'APP_VERSION_LABEL', '')}")
    win.geometry("1140x700"); win.minsize(860, 520); win.transient(app)
    stats_var=tk.StringVar()
    ttk.Label(win,textvariable=stats_var,anchor="w").pack(fill="x",padx=10,pady=(10,4))
    cols=("time","label","source","status","changed","undo","ms","error")
    tree=ttk.Treeview(win,columns=cols,show="headings",height=20)
    labels=("Czas UTC","Transakcja","Źródło","Stan","Zmiana","Undo","ms","Błąd")
    widths=(190,210,130,90,70,75,80,280)
    for c,l,w in zip(cols,labels,widths): tree.heading(c,text=l); tree.column(c,width=w,anchor="w")
    tree.pack(fill="both",expand=True,padx=10,pady=4)
    detail=tk.Text(win,height=8,wrap="word"); detail.pack(fill="x",padx=10,pady=4)
    def refresh():
        st=manager.stats(); stats_var.set(
            f"Rozpoczęte: {st['started']} | commit: {st['committed']} | rollback: {st['rolled_back']} | "
            f"ze zmianą: {st['changed']} | aktywna głębokość: {st['active_depth']} | "
            f"średnio: {st['average_duration_ms']} ms | max: {st['max_duration_ms']} ms")
        tree.delete(*tree.get_children()); rows=list(reversed(manager.history())); win._transaction_rows=rows
        for i,row in enumerate(rows):
            undo=f"{row.get('undo_before',0)}→{row.get('undo_after',0)}"
            tree.insert("","end",iid=str(i),values=(row.get("finished_utc",""),row.get("label",""),row.get("source",""),row.get("status",""),"TAK" if row.get("changed") else "NIE",undo,row.get("duration_ms",0),row.get("error","")),tags=("bad" if row.get("status")=="ROLLBACK" else "ok",))
    def selected(_e=None):
        sel=tree.selection()
        if not sel:return
        row=win._transaction_rows[int(sel[0])]
        detail.delete("1.0","end"); detail.insert("1.0",json.dumps(row,ensure_ascii=False,indent=2,default=str))
    tree.bind("<<TreeviewSelect>>",selected)
    buttons=ttk.Frame(win); buttons.pack(fill="x",padx=10,pady=(4,10))
    ttk.Button(buttons,text="Odśwież",command=refresh).pack(side="left")
    ttk.Button(buttons,text="Wyczyść historię",command=lambda:(manager.clear_history(),refresh())).pack(side="left",padx=6)
    ttk.Button(buttons,text="Zamknij",command=win.destroy).pack(side="right")
    refresh(); return win
