"""
CaseLab 3D v0.2 FIX277S SHIFT+TAB START FIX - generator obudów do druku 3D
Autor: ChatGPT dla Piotra

NOWOŚCI v0.2:
- polskie komentarze w generowanym pliku OpenSCAD,
- plik PARAMETRY_PL.md z opisem co zmienia każdy parametr,
- zakładka "Otwory" z możliwością dodania prostych otworów prostokątnych:
  przód / tył / lewa / prawa / pokrywa,
- zapis i odczyt otworów w projekcie JSON,
- osobny eksport: całość, tylko obudowa, tylko pokrywa,
- bardziej uporządkowany kod generatora.

Wymagania:
- Python 3.x
- Tkinter
- Opcjonalnie OpenSCAD dla automatycznego eksportu STL oraz PNG preview

Uruchomienie:
    python main.py
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import json
import hashlib
import copy
import math
import os
import re
import sys
from html import escape as html_escape
from datetime import datetime, timedelta
import subprocess
import shutil
import struct
import textwrap
import webbrowser
import traceback
import time
import tempfile
import signal
import zlib
import zipfile
import csv
import uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog, filedialog

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    Image = None
    ImageTk = None
    PIL_AVAILABLE = False


from caselab_runtime.print_package import PrintExportCancelled



# FIX278W1600 MEGA: finalna powłoka oparta na rejestrze i jednym mixinie API.
# Import gwiazdkowy jest celowy: zachowuje publiczny namespace historycznego
# modułu application.py dla kontrolerów i starszych projektów/testów.
from caselab_app.foundation import *

from caselab_app.controller_delegates import ApplicationControllerDelegatesMixin
from caselab_app.runtime_controller_registry import RuntimeControllerRegistryMixin

class CaseLabApp(
    RuntimeControllerRegistryMixin,
    ApplicationControllerDelegatesMixin,
    tk.Tk,
):
    def __init__(self):
        self.APP_VERSION_LABEL = APP_VERSION_LABEL
        super().__init__()
        # R9.1B11: nie pokazuj użytkownikowi częściowo zbudowanego workspace.
        # Jeden splash pozostaje widoczny podczas synchronicznego bootstrapu,
        # a główne okno pojawia się dopiero po stabilizacji layoutu/Mini3D.
        try:
            self.withdraw()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        from caselab_ui.startup_splash import StartupSplash
        self._startup_splash = StartupSplash(self, title="CaseLab 3D")
        self._startup_mini3d_ready = False
        self._startup_mini3d_failed = False
        self._startup_reveal_started_at = time.perf_counter()
        try:
            self._startup_splash.set_phase("Budowanie interfejsu…", 18)
            self._get_app_bootstrap_workspace_controller().initialize_application()
            self._startup_splash.set_phase("Uruchamianie podglądu 3D…", 88)
        except Exception:
            try:
                self._startup_splash.close()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.deiconify()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            raise

        # R9.1B12: WebView2 nadal potrzebuje zmapowanego głównego HWND, ale
        # użytkownik nie powinien widzieć składanego interfejsu. Dlatego root
        # jest mapowany już w stanie zmaksymalizowanym, lecz pozostaje całkowicie
        # przezroczysty do chwili zakończenia startu. Splash jest osobnym
        # Toplevel-em i pozostaje widoczny nad ukrytym root-em.
        self._startup_root_alpha_hidden = False
        try:
            self.attributes("-alpha", 0.0)
            self._startup_root_alpha_hidden = True
        except Exception:
            self._startup_root_alpha_hidden = False
        try:
            self.deiconify()
            try:
                self.state("zoomed")
            except Exception:
                try:
                    self.attributes("-zoomed", True)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.update_idletasks()
            if getattr(self, "_startup_splash", None) is not None:
                # Jeżeli platforma nie obsługuje alpha, splash przechodzi w
                # tryb pełnego pokrycia i nadal zasłania stan pośredni.
                if not self._startup_root_alpha_hidden:
                    self._startup_splash.set_full_cover(True)
                self._startup_splash.window.lift()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.after(90, self._poll_startup_reveal)

    def _startup_set_phase(self, text, progress):
        splash = getattr(self, "_startup_splash", None)
        if splash is not None:
            splash.set_phase(text, progress)

    def _poll_startup_reveal(self):
        splash = getattr(self, "_startup_splash", None)
        if splash is None or not splash.alive:
            return
        elapsed = max(0.0, time.perf_counter() - float(getattr(self, "_startup_reveal_started_at", 0.0) or 0.0))
        mini_ready = bool(getattr(self, "_startup_mini3d_ready", False))
        mini_failed = bool(getattr(self, "_startup_mini3d_failed", False))
        # R9.5B: reveal ma być barierą także dla zimnego startu. Viewer ma
        # własny deadline na handshake + ponowienia SetParent; root nie może
        # zostać pokazany wcześniej i odsłonić stanu „odzyskiwanie WebGL”.
        # Jawny sukces/błąd nadal kończy splash natychmiast.
        viewer = getattr(self, "embedded_mini_3d_viewer", None)
        viewer_timeout = float(getattr(viewer, "START_TIMEOUT_S", 10.0) or 10.0)
        reveal_timeout = max(7.0, viewer_timeout + 0.75)
        if mini_ready or mini_failed or elapsed >= reveal_timeout:
            splash.set_phase("Gotowe", 100)
            self.after(120, self._finish_startup_reveal)
            return
        if elapsed >= 1.0:
            splash.set_phase("Uruchamianie Mini3D…", min(97, 90 + elapsed))
        self.after(90, self._poll_startup_reveal)

    def _finish_startup_reveal(self):
        splash = getattr(self, "_startup_splash", None)

        # R9.1B12: root jest już zmapowany i ma poprawny rozmiar dla WebView2.
        # Ujawniamy go atomowo dopiero po zakończeniu splash-a. Wymuszamy
        # maksymalizację jeszcze raz, aby nie mignęło okno w geometrii normalnej.
        try:
            try:
                self.state("zoomed")
            except Exception:
                try:
                    self.attributes("-zoomed", True)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            if bool(getattr(self, "_startup_root_alpha_hidden", False)):
                self.attributes("-alpha", 1.0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._startup_root_alpha_hidden = False

        try:
            if splash is not None:
                splash.close()
        finally:
            self._startup_splash = None

        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # R9.1C2: podczas startu R9.1B12 główny HWND jest zmapowany z alpha=0,
        # aby użytkownik widział wyłącznie splash. Chromium/WebGL potrafi wtedy
        # zachować ostatnią skomponowaną klatkę, ale pierwszy pełny rebuild po
        # zmianie trybu (np. Złożenie -> Rozstrzelony) trafia w moment wybudzania
        # powierzchni DWM i daje pustą klatkę aż do następnej zmiany. Po ujawnieniu
        # root-a wykonujemy dwa lekkie pulsy hosta: resize/repaint + FIT. Nie
        # przebudowuje to geometrii ani projektu; jedynie stabilizuje powierzchnię
        # osadzonego WebGL przed pierwszą interakcją użytkownika.
        def _settle_startup_mini3d():
            viewer = getattr(self, "embedded_mini_3d_viewer", None)
            if viewer is None or not bool(getattr(viewer, "ready", False)):
                return
            try:
                viewer.refresh_after_parent_reveal()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            self.after(70, _settle_startup_mini3d)
            self.after(260, _settle_startup_mini3d)
        except Exception:
            _settle_startup_mini3d()














def positive_number(text, name):
    value = parse_float(text, name)
    if value <= 0:
        raise ValueError(f"Pole '{name}' musi być większe od zera.")
    return value

def run_application():
    """Uruchamia główne okno CaseLab 3D z obsługą błędu startowego."""
    try:
        app = CaseLabApp()
        app.mainloop()
        return app
    except Exception as exc:
        error_text = traceback.format_exc()

        try:
            io_fs.save_text(APP_ROOT / 'CaseLab3D_BLAD_STARTU.txt', error_text, encoding='utf-8')
            technical_log(error_text, context="błąd startu")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            import tkinter.messagebox as mb
            mb.showerror(
                "CaseLab 3D - błąd startu",
                "Program napotkał błąd podczas startu.\n\n"
                "Szczegóły zapisano w pliku:\n"
                "CaseLab3D_BLAD_STARTU.txt\n\n"
                f"{exc}",
            )
        except Exception:
            print(error_text)

        raise



# R9.11C: composition root rejestruje swoją przestrzeń nazw w jawnym porcie
# runtime. Moduły caselab_runtime deklarują potrzebne symbole przez
# app_symbols(); brakująca nazwa zatrzymuje start z czytelnym komunikatem
# zamiast ujawniać się później jako NameError połknięty przez except.
from caselab_runtime.app_port import register_app_namespace as _register_app_namespace  # noqa: E402

_register_app_namespace(globals())
