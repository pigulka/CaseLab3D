"""Osłona transakcyjna tworzenia projektu przez Kreator 2.0."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from pathlib import Path


class WizardTransactionError(RuntimeError):
    """Brak gwarancji zachowania lub przywrócenia projektu."""


def begin_wizard_transaction(app, reason):
    """Wymagaj trwałej kopii i kompletnej migawki przed zmianą aplikacji."""
    backup = app.make_current_project_state_backup(reason=reason)
    if backup is None:
        raise WizardTransactionError(
            "Nie udało się wykonać kopii projektu. Kreator nie zmienił danych."
        )
    try:
        path = Path(backup)
        if not path.is_file() or path.stat().st_size == 0:
            raise OSError("pusty lub nieistniejący plik kopii")
    except (OSError, TypeError, ValueError) as exc:
        raise WizardTransactionError(
            "Nie można potwierdzić poprawności kopii projektu. Kreator nie zmienił danych."
        ) from exc

    guard = app._capture_project_load_guard_state()
    if not isinstance(guard, dict) or guard.get("snapshot") is None:
        raise WizardTransactionError(
            "Nie udało się przygotować migawki do wycofania. Kreator nie zmienił danych."
        )
    return guard


def rollback_wizard_transaction(app, guard):
    """Przywróć stan główny po błędzie generowania lub kontroli mostu."""
    if not app._restore_project_load_guard_state(guard):
        raise WizardTransactionError(
            "Automatyczne przywrócenie projektu nie powiodło się. "
            "Otwórz kopię projektu z folderu kopii zapasowych."
        )
    try:
        app._desktop_web_viewer_signature = None
        app.sync_desktop_web_viewer(force=True)
    except Exception as exc:
        try:
            app.log_exception("wizard2_transaction/mini3d_sync", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
