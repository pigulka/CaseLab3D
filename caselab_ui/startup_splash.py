"""Single startup splash for CaseLab 3D.

R9.1B11: keep the partially-built desktop hidden while the heavy Tk workspace
and embedded Mini3D host are initialized.  This module is intentionally UI-only
and has no project/model dependencies.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk


class StartupSplash:
    """One lightweight, borderless startup window.

    The main ``Tk`` window may stay withdrawn while this Toplevel is visible.
    No second splash/frame is created inside the application workspace.
    """

    def __init__(self, master: tk.Misc, *, title: str = "CaseLab 3D") -> None:
        self.master = master
        self.window = tk.Toplevel(master)
        self.window.withdraw()
        self.window.overrideredirect(True)
        try:
            self.window.attributes("-topmost", True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.window.configure(bg="#eaf2ff")

        outer = tk.Frame(self.window, bg="#eaf2ff")
        outer.pack(fill="both", expand=True)

        card = tk.Frame(
            outer,
            bg="#f8fbff",
            bd=1,
            relief="solid",
            highlightthickness=0,
        )
        card.place(relx=0.5, rely=0.5, anchor="center", width=540, height=250)

        tk.Label(
            card,
            text=title,
            font=("Segoe UI", 25, "bold"),
            bg="#f8fbff",
            fg="#13233a",
        ).pack(pady=(38, 7))
        tk.Label(
            card,
            text="Parametryczne projektowanie obudów 3D",
            font=("Segoe UI", 11),
            bg="#f8fbff",
            fg="#3d526d",
        ).pack()

        self.status_var = tk.StringVar(value="Uruchamianie CaseLab 3D…")
        tk.Label(
            card,
            textvariable=self.status_var,
            font=("Segoe UI", 10),
            bg="#f8fbff",
            fg="#263b57",
        ).pack(pady=(28, 8))

        self.progress_var = tk.DoubleVar(value=4.0)
        self.progress = ttk.Progressbar(
            card,
            orient="horizontal",
            mode="determinate",
            maximum=100.0,
            variable=self.progress_var,
            length=390,
        )
        self.progress.pack()

        tk.Label(
            card,
            text="Ładowanie interfejsu, podglądu i Mini3D…",
            font=("Segoe UI", 9),
            bg="#f8fbff",
            fg="#536a85",
        ).pack(pady=(10, 0))

        self._full_cover = False
        self._fit_to_screen()
        self.window.deiconify()
        self.window.lift()
        try:
            self.window.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _fit_to_screen(self) -> None:
        try:
            sw = max(900, int(self.window.winfo_screenwidth()))
            sh = max(650, int(self.window.winfo_screenheight()))
        except Exception:
            sw, sh = 1500, 900

        # R9.1B12: normalnie pokazujemy tylko kompaktowy splash. Główny root
        # jest zmapowany przezroczysty, więc nie potrzeba już ogromnego pustego
        # okna w kolorze tła. Pełne pokrycie pozostaje wyłącznie jako fallback
        # dla platform bez obsługi atrybutu alpha.
        if self._full_cover:
            width = max(900, sw)
            height = max(650, sh)
            x = 0
            y = 0
        else:
            width = min(570, max(540, sw - 40))
            height = min(280, max(250, sh - 80))
            x = max(0, (sw - width) // 2)
            y = max(0, (sh - height) // 2 - 10)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def set_full_cover(self, enabled: bool) -> None:
        """Przełącza awaryjne pełne pokrycie ekranu podczas startu."""
        self._full_cover = bool(enabled)
        self._fit_to_screen()
        try:
            self.window.lift()
            self.window.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def set_phase(self, text: str, progress: float) -> None:
        if not self.alive:
            return
        try:
            self.status_var.set(str(text))
            self.progress_var.set(max(0.0, min(100.0, float(progress))))
            self.window.lift()
            self.window.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    @property
    def alive(self) -> bool:
        try:
            return bool(self.window.winfo_exists())
        except Exception:
            return False

    def close(self) -> None:
        if not self.alive:
            return
        try:
            self.window.destroy()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
