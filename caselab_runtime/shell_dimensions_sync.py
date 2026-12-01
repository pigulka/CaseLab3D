# -*- coding: utf-8 -*-
"""FIX278W1540 MEGA — synchronizacja wymiarów i trybów obudowy.

Implementacje wykonują się na instancji CaseLabApp, zachowując pełną
zgodność widżetów Tkinter, stanu aplikacji i dotychczasowych callbacków.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import simpledialog as simpledialog

def _sync_main_globals(app):
    """R9.12: wiąże wyłącznie symbole zadeklarowane przez app_symbols.

    Wcześniej kopiowano CAŁĄ przestrzeń nazw aplikacji do globals() modułu.
    """
    from caselab_runtime.app_port import ensure_app_symbols_bound

    ensure_app_symbols_bound(app)

def _impl__schedule_total_case_height_5050(self, event=None):
    """FIX266G: przelicza 50/50 podczas wpisywania, ale dopiero gdy liczba jest kompletna."""
    try:
        pending = getattr(self, "_halves_total_height_after_id", None)
        if pending:
            self.after_cancel(pending)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self._halves_total_height_after_id = self.after(180, self._on_total_case_height_changed)
    except Exception:
        self._on_total_case_height_changed()

def _impl__schedule_lower_half_height_sync(self, event=None):
    """FIX270ZE: opóźnia synchronizację dolnej połówki do zakończenia wpisywania liczby."""
    try:
        pending = getattr(self, "_halves_lower_after_id", None)
        if pending:
            self.after_cancel(pending)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self._halves_lower_after_id = self.after(180, self._on_lower_half_height_changed)
    except Exception:
        self._on_lower_half_height_changed()

def _impl__schedule_upper_half_height_sync(self, event=None):
    """FIX270ZE: opóźnia synchronizację górnej połówki do zakończenia wpisywania liczby."""
    try:
        pending = getattr(self, "_halves_upper_after_id", None)
        if pending:
            self.after_cancel(pending)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self._halves_upper_after_id = self.after(180, self._on_upper_half_height_changed)
    except Exception:
        self._on_upper_half_height_changed()

def _impl__read_complete_half_height(self, key):
    """Zwraca kompletną dodatnią liczbę z pola albo None dla wartości wpisywanej częściowo."""
    try:
        raw = str(self.entries.get(key).get()).strip().replace(",", ".")
        if raw in ["", "+", "-", ".", "+.", "-."] or raw.endswith("."):
            return None
        value = float(raw)
        return value if value > 0 else None
    except Exception:
        return None

def _impl__update_halves_sum_status(self, total, lower, upper):
    """Pokazuje użytkownikowi jawne równanie wysokości obu połówek."""
    try:
        if hasattr(self, "project_status_var"):
            self.project_status_var.set(
                f"Wysokości połówek: BODY {lower:g} mm + LID {upper:g} mm = {total:g} mm"
            )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl__on_total_case_height_changed(self, event=None):
    """Zmiana wysokości całej obudowy natychmiast przywraca podział 50/50."""
    self._halves_total_height_after_id = None
    if getattr(self, "_halves_height_sync_guard", False):
        return
    if not self.is_two_halves_mode():
        return
    try:
        raw_total = str(self.entries.get("case_h").get()).strip().replace(",", ".")
        if raw_total in ["", "+", "-", ".", "+.", "-."] or raw_total.endswith("."):
            return
        total = float(raw_total)
        if total <= 0:
            return
        self._halves_height_sync_guard = True
        half = total / 2.0
        self._set_half_height_value("shell_split_z", half)
        self._set_half_height_value("shell_upper_h", total - half)
    except (ValueError, TypeError, AttributeError):
        return
    finally:
        self._halves_height_sync_guard = False
    self._update_halves_sum_status(total, half, total - half)
    self.schedule_preview_update(delay=20, live=False)

def _impl__on_lower_half_height_changed(self, event=None):
    """Zmiana BODY zachowuje wysokość całkowitą i natychmiast wylicza LID."""
    self._halves_lower_after_id = None
    if getattr(self, "_halves_height_sync_guard", False) or not self.is_two_halves_mode():
        return
    total = self._read_complete_half_height("case_h")
    lower = self._read_complete_half_height("shell_split_z")
    if total is None or lower is None:
        return
    lower = min(max(lower, 0.01), max(total - 0.01, 0.01))
    upper = max(total - lower, 0.01)
    try:
        self._halves_height_sync_guard = True
        self._set_half_height_value("shell_split_z", lower)
        self._set_half_height_value("shell_upper_h", upper)
    finally:
        self._halves_height_sync_guard = False
    self._update_halves_sum_status(total, lower, upper)
    self.schedule_preview_update(delay=20, live=False)

def _impl__on_upper_half_height_changed(self, event=None):
    """Zmiana LID zachowuje wysokość całkowitą i natychmiast wylicza BODY."""
    self._halves_upper_after_id = None
    if getattr(self, "_halves_height_sync_guard", False) or not self.is_two_halves_mode():
        return
    total = self._read_complete_half_height("case_h")
    upper = self._read_complete_half_height("shell_upper_h")
    if total is None or upper is None:
        return
    upper = min(max(upper, 0.01), max(total - 0.01, 0.01))
    lower = max(total - upper, 0.01)
    try:
        self._halves_height_sync_guard = True
        self._set_half_height_value("shell_upper_h", upper)
        self._set_half_height_value("shell_split_z", lower)
    finally:
        self._halves_height_sync_guard = False
    self._update_halves_sum_status(total, lower, upper)
    self.schedule_preview_update(delay=20, live=False)

def _impl_on_shell_construction_mode_changed(self, event=None):
    """Natychmiast pokazuje, który system konstrukcji jest aktywny."""
    mode = self.shell_construction_mode.get() if hasattr(self, "shell_construction_mode") else "klasyczna BODY + LID"
    halves = self.is_two_halves_mode(mode)
    if halves:
        try:
            total = self.get_entry_float("case_h", 0.0)
            lower = self.get_entry_float("shell_split_z", total / 2.0)
            if total > 0:
                lower = min(max(lower, 0.01), total - 0.01)
                self._halves_height_sync_guard = True
                self._set_half_height_value("shell_split_z", lower)
                self._set_half_height_value("shell_upper_h", total - lower)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        finally:
            self._halves_height_sync_guard = False
    try:
        if hasattr(self, "halves_frame"):
            self.halves_frame.configure(
                text=("Połączenie dwóch poziomych połówek — AKTYWNE" if halves
                      else "Połączenie dwóch poziomych połówek — NIEAKTYWNE")
            )
        if hasattr(self, "shell_construction_status_var"):
            self.shell_construction_status_var.set(
                "AKTYWNY TRYB: dwie poziome połówki. BODY oznacza dolną połówkę, a LID górną połówkę. Dostępne są też aliasy half_lower i half_upper."
                if halves else
                "Tryb klasyczny BODY + LID jest aktywny. Parametry podziału połówek nie wpływają na model."
            )
        if hasattr(self, "shell_construction_status_label"):
            self.shell_construction_status_label.configure(foreground=("#0b6b2b" if halves else "#8a5a00"))
        if halves and hasattr(self, "export_mode"):
            self.export_mode.set("assembly")
        if hasattr(self, "project_status_var"):
            self.project_status_var.set("Konstrukcja: 2 połówki poziome" if halves else "Konstrukcja: BODY + LID")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.schedule_preview_update(event=event, delay=30, live=False)

def _impl_set_lid_thickness_quick(self, value):
    """Szybko ustawia grubość pokrywy z sekcji LCD."""
    try:
        self.set_entry_value("lid_th", value)
        self.schedule_preview_update()
        self.write_log(f"LCD: ustawiono grubość pokrywy na {value} mm.")
    except Exception as e:
        messagebox.showerror("Błąd grubości pokrywy", str(e))

class ShellDimensionsSyncController:
    """Deleguje operacje do implementacji wykonywanych na CaseLabApp."""

    def __init__(self, app):
        self.app = app

    def _schedule_total_case_height_5050(self, event=None):
        _sync_main_globals(self.app)
        return _impl__schedule_total_case_height_5050(self.app, event)

    def _schedule_lower_half_height_sync(self, event=None):
        _sync_main_globals(self.app)
        return _impl__schedule_lower_half_height_sync(self.app, event)

    def _schedule_upper_half_height_sync(self, event=None):
        _sync_main_globals(self.app)
        return _impl__schedule_upper_half_height_sync(self.app, event)

    def _read_complete_half_height(self, key):
        _sync_main_globals(self.app)
        return _impl__read_complete_half_height(self.app, key)

    def _update_halves_sum_status(self, total, lower, upper):
        _sync_main_globals(self.app)
        return _impl__update_halves_sum_status(self.app, total, lower, upper)

    def _on_total_case_height_changed(self, event=None):
        _sync_main_globals(self.app)
        return _impl__on_total_case_height_changed(self.app, event)

    def _on_lower_half_height_changed(self, event=None):
        _sync_main_globals(self.app)
        return _impl__on_lower_half_height_changed(self.app, event)

    def _on_upper_half_height_changed(self, event=None):
        _sync_main_globals(self.app)
        return _impl__on_upper_half_height_changed(self.app, event)

    def on_shell_construction_mode_changed(self, event=None):
        _sync_main_globals(self.app)
        return _impl_on_shell_construction_mode_changed(self.app, event)

    def set_lid_thickness_quick(self, value):
        _sync_main_globals(self.app)
        return _impl_set_lid_thickness_quick(self.app, value)

    def is_two_halves_mode(self, value=None):
        """Rozpoznaje tryb dwóch połówek niezależnie od spacji, wielkości liter i sposobu ustawienia pola."""
        if value is None:
            # R9.12: zmienna trybu należy do aplikacji, nie do kontrolera.
            mode_var = getattr(self.app, "shell_construction_mode", None)
            value = mode_var.get() if mode_var is not None else ""
        normalized = " ".join(str(value).strip().lower().split())
        return normalized.startswith("2 ") and "połówki" in normalized and "poziome" in normalized

    def _set_half_height_value(self, key, value):
        """FIX266E: wpisuje wysokość połówki bez tworzenia pętli zdarzeń."""
        value = max(0.01, float(value))
        # R9.12: set_entry_value jest metodą aplikacji (log Windows: AttributeError).
        self.app.set_entry_value(key, round(value, 3))

