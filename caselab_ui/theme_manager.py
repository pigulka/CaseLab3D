from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict


@dataclass(frozen=True)
class ThemeDefinition:
    key: str
    label: str
    colors: Dict[str, str]


THEMES: Dict[str, ThemeDefinition] = {
    "light": ThemeDefinition("light", "Jasny", {
        "bg": "#edf0f4", "panel": "#f7f8fa", "section": "#ffffff",
        "section_header": "#ffffff", "fg": "#263445", "heading_fg": "#172b43",
        "border": "#d5dce5", "accent": "#2463a6", "accent_hover": "#194c83",
        "entry_bg": "#ffffff", "entry_fg": "#202020", "select_bg": "#e5edf7",
        "canvas_bg": "#ffffff", "status_bg": "#edf0f4", "disabled_fg": "#6b7280",
        "warning": "#ffd966", "error": "#fecaca", "success": "#bbf7d0",
    }),
    "dark": ThemeDefinition("dark", "Ciemny", {
        "bg": "#111827", "panel": "#172033", "section": "#1f2a44",
        "section_header": "#263653", "fg": "#e5e7eb", "heading_fg": "#dbeafe",
        "border": "#3b82f6", "accent": "#3b82f6", "accent_hover": "#60a5fa",
        "entry_bg": "#0f172a", "entry_fg": "#f3f4f6", "select_bg": "#334155",
        "canvas_bg": "#0b1220", "status_bg": "#1f2937", "disabled_fg": "#94a3b8",
        "warning": "#92400e", "error": "#7f1d1d", "success": "#14532d",
    }),
}


class ThemeManager:
    """Centralne style ttk i bezpieczne kolorowanie istniejących widgetów tk."""

    def __init__(self, root: tk.Misc, initial: str = "light") -> None:
        self.root = root
        self.current_key = initial if initial in THEMES else "light"

    @property
    def theme(self) -> ThemeDefinition:
        return THEMES[self.current_key]

    def color(self, key: str, default: str | None = None) -> str:
        return self.theme.colors.get(key, default or "")

    def apply(self, key: str | None = None) -> ThemeDefinition:
        if key in THEMES:
            self.current_key = str(key)
        t = self.theme
        c = t.colors
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        style.configure(".", background=c["panel"], foreground=c["fg"], fieldbackground=c["entry_bg"], font=("Segoe UI", 9))
        style.configure("TFrame", background=c["panel"])
        style.configure("BlueTab.TFrame", background=c["panel"])
        style.configure("TLabel", background=c["panel"], foreground=c["fg"])
        style.configure("TLabelframe", background=c["section"], bordercolor=c["border"], lightcolor=c["border"], darkcolor=c["border"], padding=8)
        style.configure("TLabelframe.Label", background=c["section_header"], foreground=c["heading_fg"], font=("Segoe UI", 9, "bold"))
        style.configure("TButton", background=c["section_header"], foreground=c["fg"], padding=(7, 4), borderwidth=1, relief="flat", bordercolor=c["border"], lightcolor=c["section_header"], darkcolor=c["section_header"])
        style.map("TButton", background=[("pressed", c["accent"]), ("active", c["select_bg"])], foreground=[("disabled", c["disabled_fg"]), ("pressed", "#ffffff")])
        style.configure("TMenubutton", background=c["section_header"], foreground=c["fg"],
                        padding=(7, 4), borderwidth=1, relief="flat", bordercolor=c["border"],
                        arrowcolor=c["fg"])
        style.map("TMenubutton", background=[("active", c["select_bg"])])
        style.configure("Studio.Title.TLabel", font=("Segoe UI Semibold", 14), foreground=c["heading_fg"])
        style.configure("Studio.Caption.TLabel", font=("Segoe UI", 9), foreground=c["disabled_fg"])
        style.configure("Studio.Primary.TButton", background=c["accent"], foreground="#ffffff")
        style.map("Studio.Primary.TButton", background=[("active", c["accent_hover"])],
                  foreground=[("disabled", c["disabled_fg"]), ("!disabled", "#ffffff")])
        style.configure("TCheckbutton", background=c["panel"], foreground=c["fg"], padding=(1, 1))
        style.map("TCheckbutton", background=[("active", c["panel"])], foreground=[("disabled", c["disabled_fg"])])
        style.configure("TRadiobutton", background=c["panel"], foreground=c["fg"], padding=(1, 1))
        style.configure("TEntry", fieldbackground=c["entry_bg"], foreground=c["entry_fg"], insertcolor=c["entry_fg"], padding=(5, 3))
        style.configure("TCombobox", fieldbackground=c["entry_bg"], foreground=c["entry_fg"], arrowcolor=c["fg"], padding=(4, 2))
        style.map("TCombobox", fieldbackground=[("readonly", c["entry_bg"])], foreground=[("readonly", c["entry_fg"])])
        style.configure("Treeview", background=c["entry_bg"], fieldbackground=c["entry_bg"], foreground=c["entry_fg"], rowheight=22)
        style.configure("Treeview.Heading", background=c["section_header"], foreground=c["heading_fg"])
        style.map("Treeview", background=[("selected", c["accent"])], foreground=[("selected", "#ffffff")])
        style.configure("TNotebook", background=c["bg"], borderwidth=0)
        style.configure("Tabless.TNotebook", background=c["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", background=c["section_header"], foreground=c["fg"], padding=(9, 4))
        style.map("TNotebook.Tab", background=[("selected", c["accent"]), ("active", c["select_bg"])], foreground=[("selected", "#ffffff")])
        style.configure("Mini3D.Tool.TButton", background=c["section_header"], foreground=c["fg"], padding=(5, 3), font=("Segoe UI", 8), borderwidth=1, relief="flat", bordercolor=c["border"])
        style.map("Mini3D.Tool.TButton", background=[("pressed", c["accent"]), ("active", c["select_bg"])], foreground=[("disabled", c["disabled_fg"]), ("pressed", "#ffffff")])
        style.configure("Mini3D.Tool.TMenubutton", background=c["section_header"], foreground=c["fg"], padding=(5, 3), font=("Segoe UI", 8), borderwidth=1, relief="flat", bordercolor=c["border"], arrowcolor=c["fg"])
        style.map("Mini3D.Tool.TMenubutton", background=[("active", c["select_bg"])])
        style.configure("RulerActive.TButton", background=c["warning"], foreground=c["fg"])
        try:
            self.root.configure(bg=c["bg"])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._recolor_tree(self.root)
        return t

    def _recolor_tree(self, widget: Any) -> None:
        c = self.theme.colors
        try:
            cls = widget.winfo_class()
        except Exception:
            return
        opts: Dict[str, str] = {}
        if cls in {"Frame", "Toplevel"}:
            opts["background"] = c["panel"]
        elif cls == "Labelframe":
            opts.update(background=c["section"], foreground=c["heading_fg"], highlightbackground=c["border"], highlightcolor=c["border"], borderwidth=0, highlightthickness=1, relief="flat")
        elif cls in {"Label", "Message"}:
            opts.update(background=c["panel"], foreground=c["fg"])
        elif cls in {"Entry", "Spinbox"}:
            opts.update(background=c["entry_bg"], foreground=c["entry_fg"], insertbackground=c["entry_fg"], selectbackground=c["accent"], selectforeground="#ffffff")
        elif cls in {"Text", "Listbox"}:
            opts.update(background=c["entry_bg"], foreground=c["entry_fg"], insertbackground=c["entry_fg"], selectbackground=c["accent"], selectforeground="#ffffff")
        elif cls == "Canvas":
            opts["background"] = c["canvas_bg"]
        elif cls in {"Button", "Checkbutton", "Radiobutton", "Menubutton"}:
            opts.update(background=c["section_header"], foreground=c["fg"], activebackground=c["select_bg"], activeforeground=c["fg"], relief="flat", borderwidth=0, highlightthickness=1, highlightbackground=c["border"], highlightcolor=c["accent"])
        elif cls == "Menu":
            opts.update(background=c["entry_bg"], foreground=c["entry_fg"], activebackground=c["accent"], activeforeground="#ffffff")
        for k,v in opts.items():
            try: widget.configure(**{k:v})
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            for child in widget.winfo_children():
                self._recolor_tree(child)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
