"""R9.9.1 — regresja: responsywny sidebar nie może blokować kontrolek.

Plik jest uruchamiany jawnie, aby nie zmieniać historycznej kolekcji test_*.py.
"""
from __future__ import annotations

from types import MethodType
import time
import tkinter as tk
from tkinter import ttk

from caselab_ui.responsive_sidebar import install_responsive_section
from caselab_runtime.workspace_lifecycle_shortcuts import (
    _impl__iter_all_widgets,
    _impl_apply_project_edit_lock,
    _impl_refresh_project_edit_lock_state,
)


def _pump(root: tk.Misc, rounds: int = 6) -> None:
    for _ in range(rounds):
        root.update_idletasks()
        root.update()
        time.sleep(0.003)


def _state_signature(widget):
    option = None
    bitmap = None
    try:
        option = str(widget.cget("state"))
    except Exception:
        pass
    try:
        bitmap = tuple(str(x) for x in widget.state())
    except Exception:
        pass
    return option, bitmap


def test_responsive_section_never_changes_interactive_state() -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        root.geometry("270x280")
        section = ttk.LabelFrame(root, text="Parametry")
        section.pack(fill="x")
        section.columnconfigure(0, weight=1, minsize=345)

        normal_entry = ttk.Entry(section, width=30)
        normal_entry.grid(row=0, column=0, sticky="ew")

        readonly_combo = ttk.Combobox(
            section, values=("A", "B"), state="readonly", width=30
        )
        readonly_combo.grid(row=1, column=0, sticky="ew")

        disabled_entry = ttk.Entry(section, width=30, state="disabled")
        disabled_entry.grid(row=2, column=0, sticky="ew")

        disabled_button = ttk.Button(section, text="Celowo zablokowany", state="disabled")
        disabled_button.grid(row=3, column=0, sticky="ew")

        before = {
            widget: _state_signature(widget)
            for widget in (normal_entry, readonly_combo, disabled_entry, disabled_button)
        }

        install_responsive_section(section)
        root.deiconify()
        _pump(root, 10)

        # Wąski panel zmienia geometrię/szerokości, nigdy semantykę state.
        for widget, state in before.items():
            assert _state_signature(widget) == state

        root.geometry("560x280")
        _pump(root, 10)
        for widget, state in before.items():
            assert _state_signature(widget) == state
    finally:
        root.destroy()


def test_project_lock_transition_restores_inputs_before_applying_loaded_flag() -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        root.project_edit_locked_var = tk.IntVar(root, value=0)
        root.project_edit_lock_label_var = tk.StringVar(root, value="Zablokuj")
        root._project_lock_widget_states = {}
        root.project_lock_button = None
        root.help_button = None
        root.write_log = lambda *_args, **_kwargs: None
        root.update_top_status_bar = lambda: None
        root._iter_all_widgets = MethodType(
            lambda self, subtree=None: _impl__iter_all_widgets(self, subtree), root
        )

        host = ttk.Frame(root)
        host.pack(fill="both", expand=True)
        entry = ttk.Entry(host)
        entry.pack()
        combo = ttk.Combobox(host, values=("A", "B"), state="readonly")
        combo.pack()
        button = ttk.Button(host, text="Edytuj")
        button.pack()

        original = {
            entry: _state_signature(entry),
            combo: _state_signature(combo),
            button: _state_signature(button),
        }

        # Stary projekt zostaje zablokowany: kontrolki są fizycznie disabled,
        # a ich stany bazowe lądują w _project_lock_widget_states.
        root.project_edit_locked_var.set(1)
        _impl_apply_project_edit_lock(root)
        assert str(entry.cget("state")) == "disabled"
        assert str(combo.cget("state")) == "disabled"
        assert root._project_lock_widget_states

        # R9.9.1: wczytanie projektu z lock=False najpierw przywraca zapisane
        # stany, a dopiero potem czyści mapę. Entry/Button wracają do normal,
        # Combobox dokładnie do readonly.
        _impl_refresh_project_edit_lock_state(root, False)

        assert root.project_edit_locked_var.get() == 0
        assert root._project_lock_widget_states == {}
        for widget, state in original.items():
            assert _state_signature(widget) == state
    finally:
        root.destroy()


def test_project_lock_transition_relocks_cleanly_for_loaded_locked_project() -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        root.project_edit_locked_var = tk.IntVar(root, value=0)
        root.project_edit_lock_label_var = tk.StringVar(root, value="Zablokuj")
        root._project_lock_widget_states = {}
        root.project_lock_button = None
        root.help_button = None
        root.write_log = lambda *_args, **_kwargs: None
        root.update_top_status_bar = lambda: None
        root._iter_all_widgets = MethodType(
            lambda self, subtree=None: _impl__iter_all_widgets(self, subtree), root
        )

        entry = ttk.Entry(root)
        entry.pack()
        combo = ttk.Combobox(root, values=("A", "B"), state="readonly")
        combo.pack()

        _impl_refresh_project_edit_lock_state(root, True)
        assert root.project_edit_locked_var.get() == 1
        assert str(entry.cget("state")) == "disabled"
        assert str(combo.cget("state")) == "disabled"
        assert root._project_lock_widget_states

        # Kolejne przejście do unlocked odtwarza Entry=normal i Combo=readonly.
        _impl_refresh_project_edit_lock_state(root, False)
        assert str(entry.cget("state")) == "normal"
        assert str(combo.cget("state")) == "readonly"
    finally:
        root.destroy()
