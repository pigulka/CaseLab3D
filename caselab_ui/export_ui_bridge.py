from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk


class TkExportUIBridge:
    """Jedyny adapter Tk używany przez runtime eksportu."""
    tk = tk
    ttk = ttk
    messagebox = messagebox
    filedialog = filedialog

    def askopenfilename(self, *args, **kwargs):
        return filedialog.askopenfilename(*args, **kwargs)

    def showinfo(self, *args, **kwargs):
        return messagebox.showinfo(*args, **kwargs)

    def showwarning(self, *args, **kwargs):
        return messagebox.showwarning(*args, **kwargs)

    def showerror(self, *args, **kwargs):
        return messagebox.showerror(*args, **kwargs)

    def askyesno(self, *args, **kwargs):
        return messagebox.askyesno(*args, **kwargs)

    def askokcancel(self, *args, **kwargs):
        return messagebox.askokcancel(*args, **kwargs)
