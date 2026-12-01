"""Dialog raportu wydajności CaseLab 3D — warstwa Tkinter/UI."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
reset = _domain_symbol("caselab_core.performance_profiler", "reset")
save_report = _domain_symbol("caselab_core.performance_profiler", "save_report")
snapshot = _domain_symbol("caselab_core.performance_profiler", "snapshot")


def show_performance_report(app) -> None:
    data = snapshot(app)
    win = tk.Toplevel(app)
    win.title("Profil wydajności — FIX278W1732")
    win.geometry("820x620")
    win.minsize(700, 480)
    win.transient(app)

    header = ttk.Frame(win, padding=10)
    header.pack(fill="x")
    ttk.Label(header, text="Profil wydajności", font=("Segoe UI", 13, "bold")).pack(side="left")
    ttk.Label(header, text=f"  pomiar: {data['uptime_s']} s", foreground="#666").pack(side="left")

    cols = ("name", "count", "last", "avg", "max")
    tree = ttk.Treeview(win, columns=cols, show="headings", height=12)
    for key, title, width in (("name","Operacja",300),("count","Liczba",70),("last","Ostatnio [ms]",105),("avg","Średnio [ms]",105),("max","Maks. [ms]",105)):
        tree.heading(key, text=title)
        tree.column(key, width=width, anchor="w" if key == "name" else "e")
    for row in data["operations"]:
        tree.insert("", "end", values=(row["name"], row["count"], row["last_ms"], row["avg_ms"], row["max_ms"]))
    tree.pack(fill="both", expand=True, padx=10)

    counters = "  |  ".join(f"{k}: {v}" for k, v in data["counters"].items()) or "Brak liczników"
    ttk.Label(win, text=counters, wraplength=780, foreground="#334155").pack(fill="x", padx=10, pady=(8,4))

    slow = tk.Text(win, height=8, wrap="word")
    slow.pack(fill="both", expand=False, padx=10, pady=(0,8))
    slow.insert("end", "Najwolniejsze ostatnie operacje:\n")
    for item in data["slow_events"][:12]:
        suffix = f" — {item['detail']}" if item.get("detail") else ""
        slow.insert("end", f"{item['at']}  {item['name']}: {item['ms']} ms{suffix}\n")
    slow.configure(state="disabled")

    buttons = ttk.Frame(win, padding=(10,0,10,10))
    buttons.pack(fill="x")
    ttk.Button(buttons, text="Wyzeruj pomiary", command=lambda: (reset(app), win.destroy(), show_performance_report(app))).pack(side="left")
    def save_now():
        path = save_report(app)
        try:
            if hasattr(app, "top_status_hint_var"):
                app.top_status_hint_var.set(f"Zapisano profil: {path.name}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    ttk.Button(buttons, text="Zapisz raport JSON", command=save_now).pack(side="left", padx=6)
    ttk.Button(buttons, text="Zamknij", command=win.destroy).pack(side="right")
