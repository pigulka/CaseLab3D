# -*- coding: utf-8 -*-
"""FIX278W1430 — edycja parametrów i historia zmian pól.

Implementacje otrzymują bezpośrednio instancję CaseLabApp, dzięki czemu
zachowują istniejące widżety, zmienne Tkinter i kolejność aktualizacji UI.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import json
import math
from caselab_geometry.parameter_contract import MIN_WALL_THICKNESS_MM
from caselab_runtime.ui_bridge import tk, ttk, messagebox

WALL_THICKNESS_PARAM_KEYS = frozenset({
    "wall", "wall_front", "wall_back", "wall_left", "wall_right", "round_wall",
    "bottom", "bottom_th", "lid_th",
})

CASE_DIMENSION_BOUNDS_KEYS = frozenset({"case_w", "case_l", "case_h"})

THICKNESS_PARAM_LABELS = {
    "wall": "Grubość ściany",
    "wall_front": "Ściana przednia (FRONT)",
    "wall_back": "Ściana tylna (BACK)",
    "wall_left": "Ściana lewa (LEFT)",
    "wall_right": "Ściana prawa (RIGHT)",
    "round_wall": "Ściana obudowy okrągłej",
    "bottom": "Grubość dna BODY",
    "bottom_th": "Grubość dna BODY",
    "lid_th": "Pokrywa / dach górnej części",
}


def _normalize_wall_thickness_draft(param_key, value):
    """R9.1A3: desktop UX clamps structural thickness drafts to Core minimum.

    The hard safety rule remains in ProjectController/ParameterContract. This
    helper normalizes side walls, bottom and lid before confirmation so the
    Tkinter path cannot leave an unprintable sub-minimum shell thickness.
    """
    key = str(param_key or "").strip().lower()
    if key not in WALL_THICKNESS_PARAM_KEYS:
        return value, False
    try:
        number = float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return value, False
    if not math.isfinite(number) or number >= MIN_WALL_THICKNESS_MM:
        return value, False
    return f"{MIN_WALL_THICKNESS_MM:g}", True




def _choose_bounds_repair_action(self, report):
    """R9.1B: explicit Desktop choice after a case-size change leaves items outside."""
    issues = list((report or {}).get("issues") or [])
    if not issues:
        return "keep"
    result = {"action": "keep"}
    try:
        win = tk.Toplevel(self)
        win.title("Elementy poza obrysem po zmianie wymiarów")
        win.transient(self)
        win.grab_set()
        win.resizable(True, True)
        win.geometry("720x480")

        ttk.Label(
            win,
            text=(
                f"Po zmianie gabarytów wykryto {len(issues)} element(ów) poza obrysem.\n"
                "Wybierz sposób postępowania. Zmiana naprawcza będzie jednym krokiem Cofnij."
            ),
            justify="left",
        ).pack(fill="x", padx=14, pady=(14, 8))

        frame = ttk.Frame(win)
        frame.pack(fill="both", expand=True, padx=14, pady=6)
        text = tk.Text(frame, height=15, wrap="word")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        for idx, issue in enumerate(issues, start=1):
            text.insert("end", f"{idx}. {issue.get('message', issue.get('label', 'Element'))}\n")
        text.configure(state="disabled")

        ttk.Label(
            win,
            text=(
                "Auto-centruj — elementy powierzchni trafiają na środek; słupki wracają do symetrycznych pozycji.\n"
                "Przesuń do krawędzi — zachowuje położenie tak blisko jak to możliwe i ogranicza je do legalnego obrysu."
            ),
            justify="left",
        ).pack(fill="x", padx=14, pady=(4, 8))

        buttons = ttk.Frame(win)
        buttons.pack(fill="x", padx=14, pady=(0, 14))

        def choose(action):
            result["action"] = action
            try:
                win.destroy()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        ttk.Button(buttons, text="Auto-centruj", command=lambda: choose("center")).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Przesuń do krawędzi", command=lambda: choose("clamp")).pack(side="left", padx=6)
        ttk.Button(buttons, text="Usuń poza obrysem", command=lambda: choose("delete")).pack(side="left", padx=6)
        ttk.Button(buttons, text="Zostaw bez zmian", command=lambda: choose("keep")).pack(side="right")
        win.protocol("WM_DELETE_WINDOW", lambda: choose("keep"))
        self.wait_window(win)
        return result["action"]
    except Exception:
        try:
            messagebox.showwarning(
                "Elementy poza obrysem",
                f"Po zmianie gabarytów wykryto {len(issues)} element(ów) poza obrysem.\n\n"
                "Uruchom Audyt projektu, aby zobaczyć szczegóły.",
                parent=self,
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "keep"


def _synchronize_bounds_repair_renderers(self, repaired_snapshot):
    """R9.2B: publish one repaired post-resize snapshot to 2D and fast Mini3D.

    The bounds repair is already an explicit user decision.  Once accepted,
    every interactive renderer must consume the same repaired coordinates.
    We invalidate the 2D cache before restoring the snapshot and force a fast
    WebGL state publication afterwards.  ``force=True`` here only bypasses the
    Mini3D JSON signature cache; it does *not* request the exact renderer.
    """
    if not isinstance(repaired_snapshot, dict):
        return False

    try:
        if hasattr(self, "invalidate_preview_cache"):
            self.invalidate_preview_cache("r9.2b.bounds_repair")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    try:
        restored = self.restore_project_snapshot(repaired_snapshot)
    except Exception:
        return False
    if restored is False:
        return False

    # ``restore_project_snapshot`` rebuilds the authoritative Tk/project state
    # and immediately redraws 2D.  The scheduled pass coalesces any remaining
    # UI traces, while the forced fast WebGL publication prevents a pending
    # pre-repair sync from winning the debounce race.
    try:
        self.schedule_preview_update(delay=20, live=False)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.schedule_floating_preview_object_info_update()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if hasattr(self, "schedule_desktop_web_sync"):
            self.schedule_desktop_web_sync(30, force=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def _run_post_dimension_bounds_audit(self, param_key):
    """R9.1B: audit the authoritative Desktop snapshot after W/L/H commit."""
    if str(param_key or "") not in CASE_DIMENSION_BOUNDS_KEYS:
        return None
    if getattr(self, "_applying_undo_redo", False):
        return None
    controller = getattr(self, "project_controller", None)
    if controller is None:
        return None
    try:
        snapshot = self.make_project_snapshot()
        if not isinstance(snapshot, dict):
            return None
        report = controller.audit_project_bounds(snapshot)
    except Exception as exc:
        try:
            self.log_exception("R9.1B bounds audit", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None
    issues = list((report or {}).get("issues") or [])
    if not issues:
        return report

    try:
        self.write_log(
            f"R9.1B: po zmianie {param_key} wykryto {len(issues)} element(ów) poza obrysem."
        )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    action = _choose_bounds_repair_action(self, report)
    if action == "keep":
        return report
    if action == "delete":
        try:
            if not messagebox.askyesno(
                "Usuń elementy poza obrysem",
                f"Usunąć/wyłączyć {len(issues)} element(ów) wykrytych poza obrysem?\n\n"
                "Operację będzie można cofnąć.",
                parent=self,
            ):
                return report
        except Exception:
            return report

    try:
        repair = controller.repair_project_bounds(snapshot, action)
        repaired_snapshot = repair.get("project") if isinstance(repair, dict) else None
        if not isinstance(repaired_snapshot, dict) or not repair.get("changed"):
            return report
        # One dedicated undo step for the repair.  The dimension change itself
        # remains a separate previous parameter-history step.
        self.push_undo_snapshot(snapshot, f"R9.1B naprawa obrysu: {action}")
        if not _synchronize_bounds_repair_renderers(self, repaired_snapshot):
            return report
        remaining = int((repair.get("after") or {}).get("issue_count", 0))
        fixed = int(repair.get("fixed_count", 0))
        try:
            self.write_log(
                f"R9.1B: zastosowano {action}; naprawiono {fixed}, pozostało {remaining}."
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if remaining:
            try:
                messagebox.showwarning(
                    "Pozostały elementy poza obrysem",
                    f"Naprawiono {fixed} element(ów), ale {remaining} nadal nie mieści się w obudowie.\n"
                    "Element może być fizycznie większy od dostępnej powierzchni.",
                    parent=self,
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return repair.get("after")
    except Exception as exc:
        try:
            self.log_exception("R9.1B bounds repair", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return report

def _impl_is_sensitive_project_parameter(self, key):
    """Rozpoznaje parametry, których zmiana może istotnie przebudować model."""
    key = str(key or "").strip().lower()
    if not key:
        return False
    sensitive_prefixes = (
        "front_panel", "back_panel", "panel_", "front_slide_", "back_slide_",
        "display_", "lid_display", "screen_", "lcd_",
        "case_w", "case_l", "case_h", "wall", "bottom_th", "lid_th", "top_th",
        "construction_mode", "shell_", "battery_lipo_pocket", "battery_lipo_hatch",
        "pcb_w", "pcb_l", "board_w", "board_l", "board_th", "pcb_mount",
    )
    if not key.startswith(sensitive_prefixes):
        return False
    # Drobne korekty położenia pozostają szybkie; potwierdzamy tryby, wymiary i włączanie elementów.
    position_suffixes = ("_x", "_y", "_z", "_offset", "_offset_x", "_offset_y", "_offset_z")
    if key.endswith(position_suffixes):
        return False
    return True

def _impl_confirm_sensitive_parameter_change(self, key, old_value, new_value):
    """Pyta o potwierdzenie ważnej zmiany panelu, wyświetlacza lub konstrukcji."""
    if getattr(self, "_sensitive_change_confirmation_active", False):
        return True
    if not self.is_sensitive_project_parameter(key):
        return True
    self._sensitive_change_confirmation_active = True
    try:
        return messagebox.askyesno(
            "Potwierdzenie ważnej zmiany",
            f"Zmiana parametru może znacząco przebudować projekt.\n\n"
            f"Parametr: {key}\n"
            f"Było: {old_value}\n"
            f"Będzie: {new_value}\n\n"
            "Zastosować tę zmianę?",
            parent=self,
        )
    finally:
        self._sensitive_change_confirmation_active = False

def _impl_is_parameter_undo_widget(self, widget):
    """FIX238T: czy widget jest polem parametru objętym globalnym Cofnij/Ponów."""
    try:
        cls = str(widget.winfo_class())
    except Exception:
        return False
    return cls in ["Entry", "TEntry", "Spinbox", "TSpinbox", "Combobox", "TCombobox"]

def _impl_mark_parameter_widget_user_edit(self, event=None):
    """FIX272I: oznacza świadomą edycję pola wykonaną kliknięciem lub klawiaturą."""
    widget = getattr(event, "widget", None) if event is not None else None
    if widget is not None:
        try:
            setattr(widget, "_caselab_user_edited", True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_block_parameter_mousewheel_change(self, event=None):
    """FIX272I: rolka przewija interfejs, ale nie zmienia wartości Spinbox/Combobox."""
    return "break"

def _impl_on_parameter_edit_commit_explicit(self, event=None):
    """FIX272I: zatwierdzenie Enterem lub wyborem z listy może pokazać potwierdzenie ważnej zmiany."""
    widget = getattr(event, "widget", None) if event is not None else None
    if self.is_panel_mount_widget(widget):
        return "break" if event is not None and str(getattr(event, "keysym", "")) == "Return" else None
    if widget is not None:
        try:
            setattr(widget, "_caselab_user_edited", True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.commit_parameter_edit_for_widget(widget, require_sensitive_confirmation=True)
    return "break" if event is not None and str(getattr(event, "keysym", "")) == "Return" else None

def _impl_ensure_parameter_undo_widget_bound(self, widget, key=None):
    """FIX238T: podpina Cofnij/Ponów bezpośrednio do konkretnego pola parametru.

    To zabezpiecza pola z zagnieżdżonych sekcji, np. `Z kieszeni`,
    które wcześniej nie zawsze trafiały do globalnego skanowania UI.
    """
    try:
        if widget is None or not self.is_parameter_undo_widget(widget):
            return
        if key is not None:
            try:
                key_txt = str(key)
                setattr(widget, "_caselab_param_key", key_txt)
                reg = getattr(self, "param_widget_registry", {})
                reg[key_txt] = widget
                self.param_widget_registry = reg
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        bound = getattr(self, "_param_undo_bound_widgets", set())
        wkey = str(widget)
        if wkey in bound:
            return
        bound.add(wkey)
        self._param_undo_bound_widgets = bound

        is_mount_combo = str(getattr(widget, "_caselab_param_key", "")) in ("front_panel_mount", "back_panel_mount")
        if not is_mount_combo:
            widget.bind("<FocusIn>", self.on_parameter_edit_begin, add="+")
            widget.bind("<Button-1>", self.on_parameter_edit_begin, add="+")
            widget.bind("<Button-1>", self.mark_parameter_widget_user_edit, add="+")
            widget.bind("<KeyPress>", self.on_parameter_edit_begin, add="+")
            widget.bind("<KeyPress>", self.mark_parameter_widget_user_edit, add="+")
            widget.bind("<FocusOut>", self.on_parameter_edit_commit, add="+")
            widget.bind("<Return>", self.on_parameter_edit_commit_explicit, add="+")
            widget.bind("<<ComboboxSelected>>", self.on_parameter_edit_commit_explicit, add="+")
        else:
            # FIX272Q: żadnego FocusOut/Enter/ogólnego potwierdzenia dla montażu.
            # Jedynym źródłem zmiany jest on_panel_mount_selected_confirmed().
            try:
                snaps = getattr(self, "_param_undo_snapshots", {})
                snaps.pop(str(widget), None)
                self._param_undo_snapshots = snaps
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # Rolka nie może przypadkowo zmieniać wartości pól podczas przewijania zakładki.
        widget.bind("<MouseWheel>", self.block_parameter_mousewheel_change, add="+")
        widget.bind("<Button-4>", self.block_parameter_mousewheel_change, add="+")
        widget.bind("<Button-5>", self.block_parameter_mousewheel_change, add="+")

        widget.bind("<Control-z>", self.undo_project_change, add="+")
        widget.bind("<Control-Z>", self.undo_project_change, add="+")
        widget.bind("<Control-y>", self.redo_project_change, add="+")
        widget.bind("<Control-Y>", self.redo_project_change, add="+")
    except Exception as e:
        try:
            self.log_exception("ensure_parameter_undo_widget_bound", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_get_parameter_widget_value(self, widget):
    """FIX238T: stabilny odczyt wartości pola do wykrywania realnej zmiany."""
    try:
        return str(widget.get())
    except Exception:
        return ""

def _impl_register_parameter_widget_key(self, widget, key):
    """FIX238V: jawnie rejestruje pola formularzy obiektów do Cofnij/Ponów.

    Dotyczy pól, które nie są normalnymi parametrami w self.entries, np.
    edytory zakładek Otwory/Napisy oraz część pól słupków/śrub.
    """
    try:
        if widget is None or not key:
            return
        self.ensure_parameter_undo_widget_bound(widget, str(key))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_bind_object_editor_undo_controls(self):
    """FIX238V: Cofnij/Ponów dla specjalnych formularzy: Śruby, Otwory, Napisy.

    Te pola nie zawsze zapisują od razu projekt, więc historia musi zapamiętywać
    samą wartość pola, a nie tylko snapshot modelu.
    """
    mapping = {
        # Otwory
        "hole_name": "hole_name",
        "hole_wall": "hole_wall",
        "hole_type": "hole_type",
        "hole_feature_mode": "hole_feature_mode",
        "hole_feature_depth": "hole_feature_depth",
        "hole_x": "hole_x",
        "hole_y": "hole_y",
        "hole_z": "hole_z",
        "hole_w": "hole_w",
        "hole_h": "hole_h",
        "hole_radius": "hole_radius",
        "circle_mode": "circle_mode",
        "circle_value": "circle_value",
        "compound_screw_spacing": "compound_screw_spacing",
        "compound_screw_d": "compound_screw_d",
        # Napisy
        "text_content": "text_content",
        "text_wall": "text_wall",
        "text_mode": "text_mode",
        "text_x": "text_x",
        "text_y": "text_y",
        "text_z": "text_z",
        "text_size": "text_size",
        "text_depth": "text_depth",
        "text_rotate": "text_rotate",
        "text_font": "text_font",
        "text_align": "text_align",
        "text_preset_combo": "text_preset",
        # Śruby / słupki i PCB
        "post_position_mode_combo": "post_position_mode",
        "screw_type": "screw_type",
        "body_post_mode": "body_post_mode",
        "pcb_edge_holder_side": "pcb_edge_holder_side",
        # FIX272K: dodatkowa rejestracja awaryjna dla obu list montażu paneli.
        "front_panel_mount_combo": "front_panel_mount",
        "back_panel_mount_combo": "back_panel_mount",
    }
    try:
        for attr, key in mapping.items():
            widget = getattr(self, attr, None)
            if widget is not None:
                self.register_parameter_widget_key(widget, key)

        # Ręczne pozycje słupków są w self.entries, ale ich tryby są comboboxami
        # z StringVar; rejestrujemy widżety widoczne w drzewie bezpiecznym skanem.
        for widget in self.iter_parameter_widgets(self):
            try:
                if self.is_parameter_undo_widget(widget):
                    self.ensure_parameter_undo_widget_bound(widget)
                elif self.is_parameter_option_undo_widget(widget):
                    self.ensure_parameter_option_undo_widget_bound(widget)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        try:
            self.log_exception("bind_object_editor_undo_controls", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_is_parameter_option_undo_widget(self, widget):
    """FIX238V: przełączniki/opcje również dostają Cofnij/Ponów przez snapshot projektu."""
    try:
        cls = str(widget.winfo_class())
    except Exception:
        return False
    return cls in ["Checkbutton", "TCheckbutton", "Radiobutton", "TRadiobutton"]

def _impl_ensure_parameter_option_undo_widget_bound(self, widget):
    """FIX238V: zapisuje stan przed kliknięciem checkboxa/radiobuttona w dowolnej zakładce."""
    try:
        if widget is None or not self.is_parameter_option_undo_widget(widget):
            return
        bound = getattr(self, "_param_option_undo_bound_widgets", set())
        wkey = str(widget)
        if wkey in bound:
            return
        bound.add(wkey)
        self._param_option_undo_bound_widgets = bound

        def _before_option_change(event=None):
            try:
                if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
                    return "break"
                if not getattr(self, "_applying_undo_redo", False):
                    param_key = self.get_parameter_key_for_widget(widget)
                    if param_key and self.is_sensitive_project_parameter(param_key):
                        old_value = self.get_parameter_widget_value(widget)
                        new_value = "przełączona opcja"
                        if not self.confirm_sensitive_parameter_change(param_key, old_value, new_value):
                            return "break"
                    self.push_undo_state("zmiana opcji parametru")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

        widget.bind("<ButtonPress-1>", _before_option_change, add="+")
        widget.bind("<space>", _before_option_change, add="+")
    except Exception as e:
        try:
            self.log_exception("ensure_parameter_option_undo_widget_bound", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_iter_parameter_widgets(self, root=None):
    """FIX238V: przechodzi po całym drzewie UI i zwraca pola oraz opcje parametrów."""
    if root is None:
        root = self
    try:
        children = list(root.winfo_children())
    except Exception:
        children = []
    for child in children:
        if self.is_parameter_undo_widget(child) or self.is_parameter_option_undo_widget(child):
            yield child
        yield from self.iter_parameter_widgets(child)

def _impl_bind_parameter_undo_controls(self):
    """FIX238V: podpina Cofnij/Ponów do pól i przełączników parametrów we wszystkich zakładkach.

    Zasada działania:
    - Entry/Spinbox/Combobox zapisują starą i nową wartość parametru,
    - Checkbutton/Radiobutton zapisują snapshot projektu przed kliknięciem,
    - Ctrl+Z/Cofnij najpierw domyka aktywną edycję pola, potem cofa ostatnią zmianę.
    """
    try:
        for widget in self.iter_parameter_widgets(self):
            if self.is_parameter_undo_widget(widget):
                self.ensure_parameter_undo_widget_bound(widget)
            elif self.is_parameter_option_undo_widget(widget):
                self.ensure_parameter_option_undo_widget_bound(widget)
    except Exception as e:
        try:
            self.log_exception("bind_parameter_undo_controls", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_on_parameter_edit_begin(self, event=None):
    """FIX238T: zapamiętuje stan sprzed edycji pola."""
    if getattr(self, "_applying_undo_redo", False):
        return None
    widget = getattr(event, "widget", None) if event is not None else None
    if widget is None or not self.is_parameter_undo_widget(widget):
        return None
    try:
        key = str(widget)
        snaps = getattr(self, "_param_undo_snapshots", {})
        if key not in snaps:
            snaps[key] = {
                "snapshot": self.make_project_snapshot(),
                "value": self.get_parameter_widget_value(widget),
            }
            self._param_undo_snapshots = snaps
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _impl_on_parameter_edit_commit(self, event=None):
    """FIX272J: kliknięcie poza edytowanym polem zatwierdza zmianę i pyta o ważne parametry.

    Rolka nie zmienia już wartości Spinbox/Combobox, dlatego zwykłe przewijanie nie
    generuje zmiany ani pytania. Potwierdzenie pojawia się dopiero, gdy użytkownik
    faktycznie zmienił wartość i zakończył edycję kliknięciem w inne miejsce.
    """
    widget = getattr(event, "widget", None) if event is not None else None
    if self.is_panel_mount_widget(widget):
        try:
            snaps = getattr(self, "_param_undo_snapshots", {})
            snaps.pop(str(widget), None)
            self._param_undo_snapshots = snaps
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None
    self.commit_parameter_edit_for_widget(widget, require_sensitive_confirmation=True)
    return None

def _impl_get_parameter_key_for_widget(self, widget):
    """FIX238T: zwraca klucz parametru przypisany do pola Entry/Combobox."""
    try:
        key = getattr(widget, "_caselab_param_key", "")
        if key:
            return str(key)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        for k, w in self.entries.items():
            if w is widget:
                return str(k)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return ""

def _impl_push_parameter_value_undo(self, param_key, old_value, new_value, label="edycja parametru"):
    """FIX238T: dopisuje cofanie konkretnej wartości pola parametru.

    Cel: pola paneli/kieszeni, np. front_slide_pocket_z i back_slide_pocket_z,
    mają się cofać nawet wtedy, gdy globalny snapshot projektu nie zostanie dopisany.
    """
    try:
        if getattr(self, "_applying_undo_redo", False):
            return False
        param_key = str(param_key or "")
        if not param_key or str(old_value) == str(new_value):
            return False
        stack = getattr(self, "param_value_undo_stack", [])
        stack.append({
            "key": param_key,
            "old": str(old_value),
            "new": str(new_value),
            "label": label or f"edycja parametru: {param_key}",
        })
        limit = int(getattr(self, "param_value_undo_limit", 120) or 120)
        if len(stack) > limit:
            stack = stack[-limit:]
        self.param_value_undo_stack = stack
        self.param_value_redo_stack = []
        self.update_undo_status_bar()
        return True
    except Exception:
        return False

def _impl_restore_parameter_value_change(self, item, use_old=True):
    """FIX238T: przywraca pojedynczą wartość pola z historii wartości."""
    try:
        key = str(item.get("key", ""))
        if not key:
            return False
        value = item.get("old" if use_old else "new", "")
        widget = None
        if key in self.entries:
            widget = self.entries.get(key)
        else:
            widget = getattr(self, "param_widget_registry", {}).get(key)
        if widget is None:
            return False
        self._applying_undo_redo = True
        try:
            if key in self.entries:
                self.set_entry_value(key, value)
            else:
                try:
                    if hasattr(widget, "set"):
                        widget.set(str(value))
                    else:
                        widget.delete(0, "end")
                        widget.insert(0, str(value))
                except Exception:
                    try:
                        widget.delete(0, "end")
                        widget.insert(0, str(value))
                    except Exception:
                        return False
        finally:
            self._applying_undo_redo = False
        try:
            self.schedule_preview_update()
            self.schedule_floating_preview_object_info_update()
        except Exception:
            try:
                self.draw_preview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True
    except Exception:
        return False

def _impl_undo_parameter_value_change(self):
    """FIX238T/FIX278W47: cofa parametr, ale nigdy podczas globalnej blokady projektu."""
    try:
        if bool(getattr(self, "project_edit_locked_var", None) and self.project_edit_locked_var.get()):
            return False
        stack = getattr(self, "param_value_undo_stack", [])
        if not stack:
            return False
        item = stack.pop()
        self.param_value_undo_stack = stack
        if self.restore_parameter_value_change(item, use_old=True):
            redo = getattr(self, "param_value_redo_stack", [])
            redo.append(item)
            self.param_value_redo_stack = redo[-int(getattr(self, "param_value_undo_limit", 120) or 120):]
            self.update_undo_status_bar()
            try:
                self.write_log(f"Cofnięto parametr: {item.get('label', item.get('key', 'zmiana'))}.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True
        return False
    except Exception:
        return False

def _impl_redo_parameter_value_change(self):
    """FIX238T/FIX278W47: ponawia parametr, ale nigdy podczas globalnej blokady projektu."""
    try:
        if bool(getattr(self, "project_edit_locked_var", None) and self.project_edit_locked_var.get()):
            return False
        stack = getattr(self, "param_value_redo_stack", [])
        if not stack:
            return False
        item = stack.pop()
        self.param_value_redo_stack = stack
        if self.restore_parameter_value_change(item, use_old=False):
            undo = getattr(self, "param_value_undo_stack", [])
            undo.append(item)
            self.param_value_undo_stack = undo[-int(getattr(self, "param_value_undo_limit", 120) or 120):]
            self.update_undo_status_bar()
            try:
                self.write_log(f"Ponowiono parametr: {item.get('label', item.get('key', 'zmiana'))}.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True
        return False
    except Exception:
        return False

def _impl_commit_parameter_edit_for_widget(self, widget, label="edycja parametru", require_sensitive_confirmation=False):
    """FIX272J: zapisuje edycję; ważne parametry pyta po Enterze, wyborze lub kliknięciu poza polem."""
    if getattr(self, "_applying_undo_redo", False) or widget is None:
        return False
    if self.is_panel_mount_widget(widget):
        try:
            snaps = getattr(self, "_param_undo_snapshots", {})
            snaps.pop(str(widget), None)
            self._param_undo_snapshots = snaps
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False
    try:
        key = str(widget)
        snaps = getattr(self, "_param_undo_snapshots", {})
        item = snaps.pop(key, None)
        self._param_undo_snapshots = snaps
        if not item:
            return False
        before = item.get("snapshot")
        old_value = item.get("value")
        new_value = self.get_parameter_widget_value(widget)
        if old_value == new_value:
            return False
        param_key = ""
        try:
            param_key = self.get_parameter_key_for_widget(widget)
            if param_key:
                label = f"edycja parametru: {param_key}"
        except Exception:
            param_key = ""

        # FIX272J: zapamiętujemy, czy to świadoma edycja użytkownika.
        user_edited = bool(getattr(widget, "_caselab_user_edited", False))

        # R9.1A3: Tkinter ma starszą ścieżkę edycji niż Web/SharedCoreAPI.
        # Normalizujemy wszystkie podstawowe grubości konstrukcyjne do wspólnego
        # minimum z kontraktu geometrii. Core nadal twardo odrzuca < 0.8 mm.
        try:
            original_draft_value = new_value
            normalized_value, was_clamped = _normalize_wall_thickness_draft(param_key, new_value)
            if was_clamped:
                try:
                    if hasattr(widget, "set"):
                        widget.set(str(normalized_value))
                    else:
                        widget.delete(0, "end")
                        widget.insert(0, str(normalized_value))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                new_value = normalized_value
                try:
                    self.write_log(
                        f"R9.1A3: {param_key}: wpisano {original_draft_value}; "
                        f"ustawiono minimum {MIN_WALL_THICKNESS_MM:g} mm."
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if user_edited:
                    try:
                        param_label = THICKNESS_PARAM_LABELS.get(param_key, param_key)
                        messagebox.showinfo(
                            "Automatyczna korekta grubości",
                            f"{param_label}\n\n"
                            f"Wpisano: {original_draft_value} mm\n"
                            f"Minimalna dozwolona grubość: {MIN_WALL_THICKNESS_MM:g} mm\n\n"
                            f"Wartość została automatycznie ustawiona na "
                            f"{MIN_WALL_THICKNESS_MM:g} mm.",
                            parent=self,
                        )
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX272J: pytamy po świadomym zakończeniu edycji: Enter, wybór z listy
        # albo kliknięcie poza polem. Samo przewijanie nie zmienia wartości pola.
        if require_sensitive_confirmation and user_edited and param_key and not self.confirm_sensitive_parameter_change(param_key, old_value, new_value):
            try:
                self._applying_undo_redo = True
                try:
                    if hasattr(widget, "set"):
                        widget.set(str(old_value))
                    else:
                        widget.delete(0, "end")
                        widget.insert(0, str(old_value))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if before is not None:
                    self.restore_project_snapshot(before)
            finally:
                self._applying_undo_redo = False
            try:
                self.write_log(f"Anulowano ważną zmianę parametru: {param_key}.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False

        try:
            setattr(widget, "_caselab_user_edited", False)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX238V: jeżeli pole ma klucz, zapisujemy zmianę wartości bezpośrednio.
        # To obejmuje formularze Otwory/Napisy/Śruby, które nie zawsze zmieniają
        # snapshot projektu przed kliknięciem Aktualizuj/Dodaj.
        if param_key:
            self.push_parameter_value_undo(param_key, old_value, new_value, label)
            if user_edited and param_key in CASE_DIMENSION_BOUNDS_KEYS:
                _run_post_dimension_bounds_audit(self, param_key)

            # R9.8C: dopiero zatwierdzona wartość parametru może zmieniać model.
            # Nie robimy tego na KeyRelease ani w draw_preview(), więc chwilowo
            # puste/niepoprawne pola podczas pisania pozostają bez skutków ubocznych.
            try:
                is_project_parameter = param_key in getattr(self, "entries", {})
            except Exception:
                is_project_parameter = False
            if is_project_parameter:
                try:
                    self.project_controller.normalize_after_geometry_mutation(
                        self,
                        params=self.read_params(),
                        repair_holes=(param_key in CASE_DIMENSION_BOUNDS_KEYS),
                        source=f"parameter_commit:{param_key}",
                    )
                except Exception as exc:
                    try:
                        self.log_exception(f"R9.8C parameter normalization: {param_key}", exc)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return True

        try:
            after = self.make_project_snapshot()
            if json.dumps(before, sort_keys=True, ensure_ascii=False) == json.dumps(after, sort_keys=True, ensure_ascii=False):
                return False
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.push_undo_snapshot(before, label)
        return True
    except Exception:
        return False

def _impl_commit_active_parameter_edit_for_undo(self):
    """FIX238T: przed Ctrl+Z/Cofnij kończy wszystkie rozpoczęte edycje pól."""
    try:
        focus = self.focus_get()
        if focus is not None:
            self.commit_parameter_edit_for_widget(focus, "edycja parametru")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # Jeśli FocusOut nie zdążył się wykonać dla innego pola, domykamy resztę ostrożnie.
    try:
        snaps = list(getattr(self, "_param_undo_snapshots", {}).keys())
        for key in snaps:
            widget = None
            try:
                widget = self.nametowidget(key)
            except Exception:
                widget = None
            if widget is not None:
                self.commit_parameter_edit_for_widget(widget, "edycja parametru")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_commit_active_hole_editor_before_save(self):
    """FIX270T: zapisuje bieżące pola zaznaczonego otworu przed zapisem JSON.

    Jest to druga warstwa ochrony: nawet gdy użytkownik zmieni inne pole i
    od razu wybierze Zapisz, wartości formularza nie pozostaną wyłącznie w UI.
    """
    # Z124: formularz zapisujemy do tego samego otworu, który faktycznie
    # reprezentuje edytor. Przy Ctrl/Shift selection()[0] może być starszym
    # wierszem, mimo że focus/editing wskazuje bieżący element.
    try:
        index = self._get_active_hole_editor_index()
    except Exception:
        index = None
    if index is None or not (0 <= index < len(self.holes)):
        return False

    if self._project_edit_is_locked():
        return False
    from caselab_core.element_edit import merge_element_fields
    old_hole = dict(self.holes[index])
    hole = merge_element_fields(old_hole, self.read_hole_fields(), "hole")
    if hole == old_hole:
        return False
    self.holes[index] = hole
    self.update_group_after_hole_field_edit(index, old_hole, hole)
    self.editing_hole_index = index
    self._remember_active_hole_identity(index)
    self.refresh_holes_tree()
    self.select_hole_index(index)
    return True

def _impl__get_active_hole_editor_index(self):
    """Zwraca indeks otworu faktycznie reprezentowanego przez formularz.

    FIX278W90: ``editing_hole_index`` ma pierwszeństwo przed aktualnym
    zaznaczeniem Treeview. Zdarzenie ``<<TreeviewSelect>>`` pojawia się już po
    zmianie zaznaczenia, gdy formularz nadal zawiera wartości poprzedniego
    otworu. Odczyt z Treeview powodowałby przypisanie tych wartości do nowego
    elementu albo ich cichą utratę.
    """
    try:
        if self.editing_hole_index is not None:
            idx = int(self.editing_hole_index)
        else:
            selected = self.holes_tree.selection() if hasattr(self, "holes_tree") else ()
            if not selected:
                return None
            idx = int(selected[0])
        return idx if 0 <= idx < len(self.holes) else None
    except Exception:
        return None

def _impl__get_active_text_editor_index(self):
    """Zwraca indeks napisu faktycznie reprezentowanego przez formularz.

    FIX278W90: indeks edytowany ma pierwszeństwo przed nowym zaznaczeniem
    Treeview z tego samego powodu co dla otworów.
    """
    try:
        if self.editing_text_index is not None:
            idx = int(self.editing_text_index)
            identity = getattr(self, "_text_editor_identity", None)
            if identity and identity.get("index") == idx:
                core_id = identity.get("core_id")
                matches = [i for i, item in enumerate(self.text_items)
                           if item is identity.get("ref") or
                           (core_id and item.get("_core_id") == core_id)]
                if len(matches) != 1:
                    return None
                idx = matches[0]

        else:
            selected = self.texts_tree.selection() if hasattr(self, "texts_tree") else ()
            if not selected:
                return None
            idx = int(selected[0])
        return idx if 0 <= idx < len(self.text_items) else None
    except Exception:
        return None

def _impl_collect_pending_element_editor_changes(self):
    """FIX278W90: wykrywa zmiany pozostawione tylko w formularzach Otwory/Napisy.

    Formularze są osobną warstwą UI. Użytkownik może wpisać wartość i od razu
    uruchomić Zapisz/SCAD/Eksport bez kliknięcia „Aktualizuj”. Ta metoda
    porównuje formularze z rzeczywistym modelem i nie modyfikuje projektu.
    """
    pending = []
    errors = []

    hole_index = self._get_active_hole_editor_index()
    if hole_index is not None:
        try:
            old_hole = dict(self.holes[hole_index])
            form_hole = self.read_hole_fields()
            # Formularz nie zawiera metadanych grupy, blokady ani stanu widoczności.
            from caselab_core.element_edit import merge_element_fields
            merged_hole = merge_element_fields(old_hole, form_hole, "hole")
            if merged_hole != old_hole:
                pending.append({
                    "kind": "hole", "index": hole_index,
                    "old": old_hole, "new": merged_hole,
                    "label": old_hole.get("name") or f"Otwór {hole_index + 1}",
                })
        except Exception as exc:
            errors.append(("Otwór", str(exc), "holes"))

    text_index = self._get_active_text_editor_index()
    if text_index is not None:
        try:
            old_text = dict(self.text_items[text_index])
            form_text = self.read_text_fields()
            # Zachowujemy dane niewystępujące w formularzu, zwłaszcza enabled.
            from caselab_core.element_edit import merge_element_fields
            merged_text = merge_element_fields(old_text, form_text, "text")
            if merged_text != old_text:
                pending.append({
                    "kind": "text", "index": text_index,
                    "old": old_text, "new": merged_text,
                    "label": old_text.get("text") or f"Napis {text_index + 1}",
                })
        except Exception as exc:
            errors.append(("Napis", str(exc), "texts"))

    return pending, errors

def _impl_guard_pending_editors_before_selection_change(self, target_kind=None, target_index=None, parent=None):
    """Chroni formularze przed cichą utratą przy zmianie zaznaczenia.

    Działa dla list otworów/napisów oraz kliknięć na podglądzie. Użytkownik
    może zastosować, odrzucić albo anulować zmianę zaznaczenia. Przy anulowaniu
    odtwarzane jest poprzednie zaznaczenie i formularz pozostaje bez zmian.
    """
    try:
        target_kind = str(target_kind or "").strip().lower()
        target_index = int(target_index) if target_index is not None else None
    except Exception:
        target_index = None

    old_hole = self._get_active_hole_editor_index()
    old_text = self._get_active_text_editor_index()
    # Kliknięcie dokładnie tego samego aktywnego elementu nie jest zmianą
    # zaznaczenia i nie powinno wyświetlać pytania.
    if target_kind == "hole" and old_hole == target_index:
        return True
    if target_kind == "text" and old_text == target_index:
        return True

    pending, errors = self.collect_pending_element_editor_changes()
    if not pending and not errors:
        return True

    ok = self.commit_pending_element_editors(
        "zmianą zaznaczenia elementu", parent=parent or self, interactive=True
    )
    if ok:
        return True

    # Anulowanie lub błąd: przywracamy poprzednie zaznaczenie bez wywołania
    # kolejnych zdarzeń TreeviewSelect.
    try:
        if old_hole is not None:
            self.select_hole_index(old_hole)
            self.preview_selected_element = {"kind": "hole", "data": {"index": old_hole}}
        elif hasattr(self, "holes_tree"):
            self._suppress_hole_select = True
            self.holes_tree.selection_remove(self.holes_tree.selection())
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    finally:
        self._suppress_hole_select = False
    try:
        if old_text is not None:
            self._suppress_text_select = True
            self.select_text_index(old_text)
            self.preview_selected_element = {"kind": "text", "data": {"index": old_text}}
        elif hasattr(self, "texts_tree"):
            self._suppress_text_select = True
            self.texts_tree.selection_remove(self.texts_tree.selection())
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    finally:
        self._suppress_text_select = False
    try:
        self.draw_preview()
        self.update_context_highlight()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return False

def _impl_commit_pending_element_editors(self, context="operacja", parent=None, interactive=False, merge_with_next_undo=False):
    """FIX278W90: atomowo przenosi niezastosowane pola formularzy do modelu.

    Zwraca True, gdy operacja może być kontynuowana. Błąd walidacji lub
    anulowanie przez użytkownika zwraca False. Otwór i napis są zapisywane
    jako jeden krok Cofnij, dzięki czemu nie powstaje częściowo zmieniony stan.
    """
    parent = parent or self
    pending, errors = self.collect_pending_element_editor_changes()

    if errors:
        details = "\n".join(f"• {kind}: {message}" for kind, message, _tab in errors)
        self.write_log(f"BLOKADA {context}: błędne niezastosowane pola edycji: {details}")
        try:
            messagebox.showerror(
                "Nieprawidłowe pola edycji",
                f"Nie można kontynuować operacji: {context}.\n\n"
                "W formularzu zaznaczonego elementu znajdują się nieprawidłowe dane:\n\n"
                f"{details}\n\nPopraw pola albo ponownie wybierz element z listy.",
                parent=parent,
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    if not pending:
        return True

    if self._project_edit_is_locked():
        try:
            messagebox.showwarning(
                "Projekt jest zablokowany",
                f"Nie można zastosować zmian z formularza przed operacją: {context}.\n\n"
                "Odblokuj projekt albo przywróć pola, ponownie wybierając element z listy.",
                parent=parent,
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.write_log(f"BLOKADA {context}: formularz zawiera zmiany, ale projekt jest zablokowany")
        return False

    if interactive:
        labels = []
        for item in pending:
            title = "otwór" if item["kind"] == "hole" else "napis"
            labels.append(f"• {title}: {item['label']}")
        answer = messagebox.askyesnocancel(
            "Niezastosowane zmiany elementów",
            f"Przed operacją „{context}” wykryto zmiany wpisane w formularzu, "
            "których nie zatwierdzono przyciskiem Aktualizuj:\n\n"
            + "\n".join(labels)
            + "\n\nTak — zastosuj zmiany i kontynuuj\n"
              "Nie — odrzuć zmiany z formularza i kontynuuj\n"
              "Anuluj — wróć do edycji",
            parent=parent,
        )
        if answer is None:
            self.write_log(f"ANULOWANO {context}: niezastosowane zmiany formularza")
            return False
        if answer is False:
            # Odtwarzamy formularze z modelu, aby odrzucone wartości nie wróciły
            # przy kolejnym zapisie lub eksporcie.
            for item in pending:
                try:
                    if item["kind"] == "hole":
                        self.set_hole_fields(item["old"])
                    else:
                        self.set_text_fields(item["old"])
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.write_log(f"INFO: odrzucono niezastosowane zmiany formularza przed: {context}")
            return True

    before = self.make_project_snapshot()
    changed_holes = []
    changed_texts = []
    for item in pending:
        if item["kind"] == "hole":
            idx = item["index"]
            old_hole = dict(self.holes[idx])
            self.holes[idx] = dict(item["new"])
            self.update_group_after_hole_field_edit(idx, old_hole, self.holes[idx])
            changed_holes.append(idx)
        else:
            idx = item["index"]
            self.text_items[idx] = dict(item["new"])
            changed_texts.append(idx)

    if merge_with_next_undo:
        # FIX278W90: następna operacja mutująca przejmie snapshot sprzed
        # zastosowania formularza. Dzięki temu Ctrl+Z cofa formularz i
        # operację (np. duplikowanie/przesunięcie) jako jeden krok.
        self._pending_editor_merge_snapshot = before
        self._pending_editor_merge_context = str(context)
    else:
        self.push_undo_snapshot(before, f"zastosowanie pól edycji przed: {context}")
    try:
        if changed_holes:
            idx = changed_holes[0]
            self.editing_hole_index = idx
            self._remember_active_hole_identity(idx)
            self.preview_selected_element = {"kind": "hole", "data": {"index": idx}}
            self.refresh_holes_tree()
            if self.select_hole_index(idx) and getattr(self, "editing_hole_index", None) is not None:
                self.set_hole_fields(self.holes[int(self.editing_hole_index)])
        if changed_texts:
            self.refresh_texts_tree()
            idx = changed_texts[0]
            self.editing_text_index = idx
            if hasattr(self, "texts_tree") and self.texts_tree.exists(str(idx)):
                self.texts_tree.selection_set(str(idx))
                self.texts_tree.focus(str(idx))
            self.set_text_fields(self.text_items[idx])
        self.draw_preview()
        self.schedule_preview_update()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log(
        f"OK: zastosowano niezapisane pola edycji przed „{context}”: "
        f"otwory={len(changed_holes)}, napisy={len(changed_texts)}"
    )
    return True

def _impl_prepare_pending_editors_for_mutation(self, context="operacja", parent=None):
    """FIX278W90: synchronizuje aktywne formularze przed zmianą modelu.

    Używane przez duplikowanie, przesuwanie, odbicie, wyrównanie i usuwanie.
    Zastosowanie formularza zostaje połączone z następną operacją w jeden
    wpis historii Cofnij. Odrzucenie odtwarza pola z modelu, a Anuluj
    zatrzymuje operację bez zmiany projektu.
    """
    # Czyścimy ewentualny niezużyty snapshot po przerwanej wcześniejszej
    # operacji. Normalnie snapshot jest konsumowany natychmiast przez
    # push_undo_state().
    self._pending_editor_merge_snapshot = None
    self._pending_editor_merge_context = ""
    return self.commit_pending_element_editors(
        context, parent=parent or self, interactive=True, merge_with_next_undo=True
    )


class ParameterEditHistoryController:
    """Koordynuje edycję pól, lokalne Cofnij/Ponów i zatwierdzanie edytorów."""

    def __init__(self, app):
        self.app = app

    def is_sensitive_project_parameter(self, key):
        return _impl_is_sensitive_project_parameter(self.app, key)

    def confirm_sensitive_parameter_change(self, key, old_value, new_value):
        return _impl_confirm_sensitive_parameter_change(self.app, key, old_value, new_value)

    def is_parameter_undo_widget(self, widget):
        return _impl_is_parameter_undo_widget(self.app, widget)

    def mark_parameter_widget_user_edit(self, event=None):
        return _impl_mark_parameter_widget_user_edit(self.app, event)

    def block_parameter_mousewheel_change(self, event=None):
        return _impl_block_parameter_mousewheel_change(self.app, event)

    def on_parameter_edit_commit_explicit(self, event=None):
        return _impl_on_parameter_edit_commit_explicit(self.app, event)

    def ensure_parameter_undo_widget_bound(self, widget, key=None):
        return _impl_ensure_parameter_undo_widget_bound(self.app, widget, key)

    def get_parameter_widget_value(self, widget):
        return _impl_get_parameter_widget_value(self.app, widget)

    def register_parameter_widget_key(self, widget, key):
        return _impl_register_parameter_widget_key(self.app, widget, key)

    def bind_object_editor_undo_controls(self):
        return _impl_bind_object_editor_undo_controls(self.app)

    def is_parameter_option_undo_widget(self, widget):
        return _impl_is_parameter_option_undo_widget(self.app, widget)

    def ensure_parameter_option_undo_widget_bound(self, widget):
        return _impl_ensure_parameter_option_undo_widget_bound(self.app, widget)

    def iter_parameter_widgets(self, root=None):
        return _impl_iter_parameter_widgets(self.app, root)

    def bind_parameter_undo_controls(self):
        return _impl_bind_parameter_undo_controls(self.app)

    def on_parameter_edit_begin(self, event=None):
        return _impl_on_parameter_edit_begin(self.app, event)

    def on_parameter_edit_commit(self, event=None):
        return _impl_on_parameter_edit_commit(self.app, event)

    def get_parameter_key_for_widget(self, widget):
        return _impl_get_parameter_key_for_widget(self.app, widget)

    def push_parameter_value_undo(self, param_key, old_value, new_value, label='edycja parametru'):
        return _impl_push_parameter_value_undo(self.app, param_key, old_value, new_value, label)

    def restore_parameter_value_change(self, item, use_old=True):
        return _impl_restore_parameter_value_change(self.app, item, use_old)

    def undo_parameter_value_change(self):
        return _impl_undo_parameter_value_change(self.app)

    def redo_parameter_value_change(self):
        return _impl_redo_parameter_value_change(self.app)

    def commit_parameter_edit_for_widget(self, widget, label='edycja parametru', require_sensitive_confirmation=False):
        return _impl_commit_parameter_edit_for_widget(self.app, widget, label, require_sensitive_confirmation)

    def commit_active_parameter_edit_for_undo(self):
        return _impl_commit_active_parameter_edit_for_undo(self.app)

    def commit_active_hole_editor_before_save(self):
        return _impl_commit_active_hole_editor_before_save(self.app)

    def _get_active_hole_editor_index(self):
        return _impl__get_active_hole_editor_index(self.app)

    def _get_active_text_editor_index(self):
        return _impl__get_active_text_editor_index(self.app)

    def collect_pending_element_editor_changes(self):
        return _impl_collect_pending_element_editor_changes(self.app)

    def guard_pending_editors_before_selection_change(self, target_kind=None, target_index=None, parent=None):
        return _impl_guard_pending_editors_before_selection_change(self.app, target_kind, target_index, parent)

    def commit_pending_element_editors(self, context='operacja', parent=None, interactive=False, merge_with_next_undo=False):
        return _impl_commit_pending_element_editors(self.app, context, parent, interactive, merge_with_next_undo)

    def prepare_pending_editors_for_mutation(self, context='operacja', parent=None):
        return _impl_prepare_pending_editors_for_mutation(self.app, context, parent)

