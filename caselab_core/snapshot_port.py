"""Minimalny port dostępu do legacy snapshotu projektu.

Moduł izoluje wiedzę o konkretnej nazwie metody używanej przez legacy
aplikację do tworzenia snapshotu projektu. Warstwa transakcji korzysta
wyłącznie z funkcji portu i nie zna nazwy tej metody.

Brak metody snapshotu jest obsługiwany przez ``can_take_project_snapshot()``
i pozwala TransactionManagerowi zachować dotychczasowy tryb headless.
"""

from __future__ import annotations

from typing import Any


_LEGACY_PROJECT_SNAPSHOT_METHOD = "make_project_snapshot"
_LEGACY_PROJECT_RESTORE_METHOD = "restore_project_snapshot"


def can_take_project_snapshot(app: Any) -> bool:
    """Zwraca True, gdy aplikacja udostępnia wywoływalny snapshot projektu."""
    return callable(getattr(app, _LEGACY_PROJECT_SNAPSHOT_METHOD, None))


def take_project_snapshot(app: Any) -> Any:
    """Wykonuje snapshot projektu przez legacy adapter aplikacji.

    Funkcja celowo nie tłumi wyjątków. Zachowuje dotychczasową semantykę
    bezpośredniego wywołania metody przez TransactionManager: wyjątek metody
    snapshotu ma być propagowany do istniejącej logiki transakcji.
    """
    snapshot_method = getattr(app, _LEGACY_PROJECT_SNAPSHOT_METHOD)
    return snapshot_method()

def can_restore_snapshot(app: Any) -> bool:
    """Zwraca True, gdy aplikacja udostępnia wywoływalne przywracanie snapshotu."""
    return callable(getattr(app, _LEGACY_PROJECT_RESTORE_METHOD, None))


def restore_snapshot(app: Any, snapshot: Any) -> None:
    """Przywraca snapshot przez legacy adapter aplikacji.

    Wyjątki nie są tłumione. TransactionManager zachowuje odpowiedzialność za
    zapisanie błędu rollbacku w rekordzie i ponowne zgłoszenie pierwotnego
    wyjątku operacji.
    """
    restore_method = getattr(app, _LEGACY_PROJECT_RESTORE_METHOD)
    restore_method(snapshot)

