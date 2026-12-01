"""Minimalny port dostępu do legacy historii Undo/Redo.

Moduł izoluje wiedzę o konkretnym sposobie przechowywania historii Undo i
Redo w obiekcie aplikacji. Warstwa transakcji korzysta wyłącznie z operacji
portu i nie zna nazw atrybutów używanych przez legacy aplikację.

Brak atrybutów historii jest traktowany jako tryb headless. Odczyty zwracają
bezpieczne wartości domyślne, a przywracanie Redo nie propaguje błędów
związanych z brakiem możliwości ustawienia legacy historii. Wywołanie zapisu
snapshotu Undo celowo propaguje wyjątki do TransactionManagera.
"""

from __future__ import annotations

from typing import Any


_LEGACY_UNDO_ATTRIBUTE = "undo_stack"
_LEGACY_REDO_ATTRIBUTE = "redo_stack"
_LEGACY_PUSH_UNDO_METHOD = "push_undo_snapshot"


def get_undo_depth(app: Any) -> int:
    """Zwraca bieżącą głębokość legacy historii Undo.

    Zachowuje dotychczasową semantykę TransactionManager:
    brak historii lub wartość falsy oznacza głębokość 0.
    """
    history = getattr(app, _LEGACY_UNDO_ATTRIBUTE, [])
    return len(history or [])


def truncate_undo(app: Any, target_depth: int) -> None:
    """Usuwa wpisy historii Undo dodane po ``target_depth``.

    Normalizacja działa tylko dla listy, tak jak dotychczasowa implementacja
    w TransactionManager. Dla adaptera headless lub innego typu kontenera
    funkcja jest bezpiecznym no-op.
    """
    history = getattr(app, _LEGACY_UNDO_ATTRIBUTE, None)
    if isinstance(history, list):
        del history[int(target_depth):]


def capture_redo_snapshot(app: Any) -> list[Any]:
    """Kopiuje bieżącą gałąź legacy Redo.

    Jest to odpowiednik dotychczasowego ``list(... or [])`` wykonywanego
    bezpośrednio przez TransactionManager. Brak historii oznacza pustą listę.
    """
    history = getattr(app, _LEGACY_REDO_ATTRIBUTE, [])
    return list(history or [])


def restore_redo_snapshot(app: Any, saved_redo: list[Any]) -> bool:
    """Przywraca wcześniej przechwyconą gałąź legacy Redo.

    Zachowuje semantykę wcześniejszego przypisania całej listy do aplikacji.
    Zwraca ``True`` po udanym przypisaniu i ``False``, gdy adapter headless
    nie pozwala ustawić legacy atrybutu. Wynik pozwala TransactionManagerowi
    zachować dotychczasową kolejność powiadomień podczas rollbacku.
    """
    try:
        setattr(app, _LEGACY_REDO_ATTRIBUTE, saved_redo)
    except Exception:
        return False
    return True


def can_push_undo(app: Any) -> bool:
    """Zwraca True, gdy aplikacja udostępnia wywoływalny zapis snapshotu Undo."""
    return callable(getattr(app, _LEGACY_PUSH_UNDO_METHOD, None))


def push_undo(app: Any, snapshot: Any, label: str) -> None:
    """Przekazuje snapshot i etykietę do legacy adaptera Undo.

    Wyjątki nie są tłumione. TransactionManager musi zachować dotychczasową
    semantykę: błąd zapisu Undo uruchamia jego standardową ścieżkę rollbacku
    i propaguje pierwotny wyjątek.
    """
    push_method = getattr(app, _LEGACY_PUSH_UNDO_METHOD)
    push_method(snapshot, label)


# Aliasy kompatybilności pozostają wyłącznie w warstwie portu.
# TransactionManager korzysta z neutralnych nazw i nie zna legacy API.
can_push_undo_snapshot = can_push_undo
push_undo_snapshot = push_undo

