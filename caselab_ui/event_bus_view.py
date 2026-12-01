"""Diagnostyka magistrali zdarzeń W390."""
import json
import tkinter as tk
from tkinter import ttk

def show_event_bus_diagnostics(app):
    bus = getattr(app, "event_bus", None)
    if bus is None:
        raise RuntimeError("Brak EventBus w aplikacji")
    win=tk.Toplevel(app); win.title("Diagnostyka zdarzeń — W390"); win.geometry("980x620"); win.transient(app)
    top=ttk.Frame(win,padding=10); top.pack(fill="x")
    summary=tk.StringVar(); ttk.Label(top,textvariable=summary,font=("TkDefaultFont",10,"bold")).pack(side="left")
    columns=("seq","czas","temat","źródło","dane")
    tree=ttk.Treeview(win,columns=columns,show="headings")
    widths=(65,180,230,150,320)
    for c,w in zip(columns,widths): tree.heading(c,text=c.upper()); tree.column(c,width=w,anchor="w")
    tree.pack(fill="both",expand=True,padx=10,pady=(0,8))
    def refresh():
        tree.delete(*tree.get_children())
        events=bus.history(300)
        for e in reversed(events):
            payload=json.dumps(e.payload,ensure_ascii=False,default=str)
            tree.insert("", "end", values=(e.sequence,e.created_utc,e.topic,e.source,payload))
        st=bus.stats(); subs=sum(st["subscriptions"].values())
        summary.set(f'Publikacje: {st["published"]}   Dostarczenia: {st["delivered"]}   Subskrypcje: {subs}   Błędy: {st["error_count"]}')
    bar=ttk.Frame(win,padding=(10,0,10,10)); bar.pack(fill="x")
    ttk.Button(bar,text="Odśwież",command=refresh).pack(side="left")
    ttk.Button(bar,text="Zdarzenie testowe",command=lambda:(bus.publish("diagnostics.test",{"message":"Test W390"},source="EventBusView"),refresh())).pack(side="left",padx=6)
    ttk.Button(bar,text="Wyczyść historię",command=lambda:(bus.clear_history(),refresh())).pack(side="left")
    ttk.Button(bar,text="Zamknij",command=win.destroy).pack(side="right")
    refresh(); return win
