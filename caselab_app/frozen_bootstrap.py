from __future__ import annotations

import os
import sys
from .resource_paths import app_data_root, bundle_root

def configure_frozen_runtime() -> None:
    if not getattr(sys, "frozen", False):
        return
    for base in (bundle_root(), app_data_root()):
        tkinter_lib = base / "_tkinter_lib"
        if tkinter_lib.exists() and str(tkinter_lib) not in sys.path:
            sys.path.insert(0, str(tkinter_lib))
        tcl = base / "_tcl_data"
        tk = base / "_tk_data"
        if (tcl / "init.tcl").exists() and (tk / "tk.tcl").exists():
            os.environ.setdefault("TCL_LIBRARY", str(tcl))
            os.environ.setdefault("TK_LIBRARY", str(tk))
            os.environ.setdefault("TCLLIBPATH", str(tcl.parent))
            break
