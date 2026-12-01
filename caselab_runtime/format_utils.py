"""Czyste helpery formatowania współdzielone przez warstwę runtime."""

from __future__ import annotations


def format_number_compact(value: object) -> str:
    """Formatuje liczbę do dwóch miejsc i usuwa zbędne zera końcowe.

    Zachowuje dotychczasowy kontrakt audytów: wartości nienumeryczne są
    zwracane jako tekst zamiast powodować przerwanie raportu.
    """
    try:
        return f"{float(value):.2f}".rstrip("0").rstrip(".")
    except Exception:
        return str(value)
