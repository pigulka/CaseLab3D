"""A32 — ponowne otwieranie istniejącego projektu w Kreatorze 2.0."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from copy import deepcopy
from tkinter import messagebox

from .wizard2_bridge_drift import collect_bridge_drift
from .wizard2_bridge_manifest import display_param_keys
from .wizard2_edit_state import (
    legacy_state_from_project,
    normalize_wizard2_edit_state,
    sync_state_from_manifest,
)


def _display_state(app, manifest):
    params = {}
    for key in display_param_keys(manifest):
        try:
            params[key] = app.entries[key].get()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        enabled = bool(app.lid_display_enabled_var.get())
    except Exception:
        enabled = False
    return params, enabled


def prepare_wizard2_reopen_state(app):
    """Zwraca (state, legacy_mode, drift_count) lub (None, False, 0)."""
    manifest = getattr(app, "_wizard2_bridge_manifest", None)
    if not isinstance(manifest, dict):
        return None, False, 0

    display_params, display_enabled = _display_state(app, manifest)
    drift = collect_bridge_drift(
        manifest, getattr(app, "holes", []),
        display_actual_params=display_params,
        display_enabled=display_enabled,
    )

    saved = normalize_wizard2_edit_state(getattr(app, "_wizard2_edit_state", None))
    if saved is not None:
        # Normalne AUTO rozmieszczenie może mieć finalną pozycję inną niż
        # preferred U/V zapisane w formularzu — wtedy NIE wolno go zamrażać.
        # Synchronizujemy z manifestem dopiero, gdy manager „Zaakceptuj obecny
        # stan” przebudował baseline i jego SHA różni się od SHA formularza.
        saved_sha = str(saved.get("bridge_baseline_sha256", "") or "")
        manifest_sha = str(manifest.get("baseline_sha256", "") or "")
        if saved_sha and saved_sha == manifest_sha:
            return saved, False, len(drift)
        synced = sync_state_from_manifest(saved, manifest)
        synced["bridge_baseline_sha256"] = manifest_sha
        return synced, False, len(drift)

    # Migracja A30/A31: nie było jeszcze pełnego stanu formularza. Bierzemy
    # jednoznaczne parametry z aktualnego modelu i tracked presety z manifestu.
    try:
        params = app.get_clean_project_params()
    except Exception:
        params = {"project_title": getattr(app, "get_project_title", lambda: "Nowa obudowa")()}
    state = legacy_state_from_project(params, manifest)
    return state, True, len(drift)


def open_existing_project_in_wizard_v2(app):
    """Otwiera bieżący projekt w Kreatorze 2.0 w trybie aktualizacji."""
    try:
        if app._project_edit_is_locked():
            messagebox.showwarning(
                "Kreator 2.0 — projekt zablokowany",
                "Najpierw odblokuj projekt, aby edytować go w Kreatorze 2.0.",
                parent=app,
            )
            return None
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    state, legacy_mode, drift_count = prepare_wizard2_reopen_state(app)
    if state is None:
        messagebox.showinfo(
            "Kreator 2.0 — edycja projektu",
            "Ten projekt nie ma trwałego stanu Kreatora 2.0.\n\n"
            "Ponowna edycja jest dostępna dla projektów utworzonych przez linię A30+; "
            "pełne odtworzenie formularza jest zapisywane od A32.",
            parent=app,
        )
        return None

    if drift_count:
        if not messagebox.askyesno(
            "Kreator 2.0 — wykryto zmiany",
            f"Most 2.0 wykrywa {drift_count} niezaakceptowanych zmian względem bazy Kreatora.\n\n"
            "Ponowne zastosowanie Kreatora może zastąpić te zmiany. Najbezpieczniej najpierw "
            "użyć Most 2.0 → Zaakceptuj obecny stan albo Przywróć.\n\n"
            "Otworzyć Kreator mimo to?",
            parent=app,
        ):
            return None

    if legacy_mode:
        if not messagebox.askyesno(
            "Kreator 2.0 — migracja projektu A30/A31",
            "Projekt ma manifest mostu, ale został utworzony przed A32 i nie zawiera pełnego "
            "zapisu formularza Kreatora.\n\n"
            "A32 odtworzy możliwe ustawienia z bieżącego projektu i manifestu. Przy pierwszym "
            "Zastosuj zmiany projekt zostanie zregenerowany i otrzyma pełny stan A32. "
            "Przed zmianą CaseLab wykona kopię zapasową.\n\nKontynuować migrację?",
            parent=app,
        ):
            return None

    from .new_case_wizard_v2 import open_new_case_wizard_v2
    return open_new_case_wizard_v2(app, edit_mode=True, initial_state=deepcopy(state))
