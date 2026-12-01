"""R9.11C: jawny port symboli warstwy aplikacji dla modułów runtime.

Architektura (test R6) zabrania modułom ``caselab_runtime`` importowania
``caselab_app``. Dotąd moduły runtime kopiowały więc CAŁĄ przestrzeń nazw
``caselab_app.application`` do własnych ``globals()`` w chwili tworzenia
kontrolera. Skutki: brakująca nazwa ujawniała się dopiero jako ``NameError``
przy pierwszym użyciu (często połykany przez ``except Exception``), a
kolejność inicjalizacji decydowała o tym, czy funkcja działa.

Teraz każdy moduł DEKLARUJE, czego potrzebuje::

    declare_app_symbols(__name__, ("parse_float", "DEFAULT_OUTPUT_DIR"))

Aplikacja (composition root) rejestruje swoją przestrzeń nazw raz,
``register_app_namespace(globals())``. Port wiąże zadeklarowane nazwy
i NATYCHMIAST zgłasza brakujące (``AppPortError`` z listą modułów i nazw).
Test ``tools/test_r9_11c_app_port.py`` sprawdza statycznie, że każda wolna
nazwa modułu runtime jest zdefiniowana lokalnie albo zadeklarowana tutaj.
"""
from __future__ import annotations

import importlib
import sys
from threading import RLock
from typing import Any, Iterable, Mapping

APP_MODULE_NAME = "caselab_app.application"

_lock = RLock()
_declared: dict[str, tuple[str, ...]] = {}
_namespace: Mapping[str, Any] | None = None


class AppPortError(RuntimeError):
    """Zadeklarowany symbol nie istnieje w przestrzeni nazw aplikacji."""


def _missing_for(module_name: str, namespace: Mapping[str, Any]) -> list[str]:
    return [name for name in _declared.get(module_name, ()) if name not in namespace]


def _bind(module_name: str, namespace: Mapping[str, Any]) -> None:
    module = sys.modules.get(module_name)
    if module is None:
        return
    target = module.__dict__
    for name in _declared.get(module_name, ()):
        target[name] = namespace[name]


def declare_app_symbols(module_name: str, names: Iterable[str]) -> None:
    """Zadeklaruj symbole warstwy aplikacji używane przez moduł ``module_name``."""
    names = tuple(dict.fromkeys(str(name) for name in names))
    with _lock:
        _declared[module_name] = tuple(dict.fromkeys(_declared.get(module_name, ()) + names))
        namespace = _namespace
        if namespace is None:
            return
        missing = _missing_for(module_name, namespace)
        if missing:
            raise AppPortError(f"{module_name}: brak symboli aplikacji: {', '.join(missing)}")
        _bind(module_name, namespace)


def register_app_namespace(namespace: Mapping[str, Any]) -> None:
    """Zarejestruj przestrzeń nazw aplikacji i powiąż wszystkie deklaracje."""
    with _lock:
        problems = {}
        for module_name in _declared:
            missing = _missing_for(module_name, namespace)
            if missing:
                problems[module_name] = missing
        if problems:
            details = "; ".join(f"{mod}: {', '.join(names)}" for mod, names in sorted(problems.items()))
            raise AppPortError("Brak symboli aplikacji: " + details)
        global _namespace
        _namespace = namespace
        for module_name in _declared:
            _bind(module_name, namespace)


def ensure_app_symbols_bound(app: Any = None) -> None:
    """Zapewnij powiązanie deklaracji (np. gdy test tworzy kontroler bez startu GUI).

    Gdy aplikacja jeszcze się nie zarejestrowała, przestrzeń nazw pochodzi
    z modułu klasy ``app`` (jak dotychczasowe wstrzykiwanie), a w ostateczności
    z ``caselab_app.application``. Import jest dynamiczny, więc runtime nadal
    nie zależy statycznie od warstwy aplikacji.
    """
    with _lock:
        namespace = _namespace
    if namespace is not None:
        with _lock:
            for module_name in _declared:
                _bind(module_name, namespace)
        return
    module_name = getattr(type(app), "__module__", None) if app is not None else None
    if not module_name or module_name in {"builtins", "__main__"}:
        module_name = APP_MODULE_NAME
    module = sys.modules.get(module_name) or importlib.import_module(module_name)
    try:
        register_app_namespace(vars(module))
    except AppPortError:
        if module_name == APP_MODULE_NAME:
            raise
        # Klasa spoza modułu aplikacji (np. atrapa w teście): użyj aplikacji.
        app_module = sys.modules.get(APP_MODULE_NAME) or importlib.import_module(APP_MODULE_NAME)
        register_app_namespace(vars(app_module))


def declared_app_symbols() -> dict[str, tuple[str, ...]]:
    """Kopia deklaracji (diagnostyka i testy)."""
    with _lock:
        return dict(_declared)


def is_registered() -> bool:
    with _lock:
        return _namespace is not None


class _UnboundAppSymbol:
    """Miejsce na symbol przed rejestracją aplikacji; każde użycie to jasny błąd."""

    __slots__ = ("_module", "_name")

    def __init__(self, module: str, name: str) -> None:
        object.__setattr__(self, "_module", module)
        object.__setattr__(self, "_name", name)

    def _fail(self, *_args: Any, **_kwargs: Any):
        raise AppPortError(
            f"{self._module}: symbol aplikacji {self._name!r} użyty przed "
            "register_app_namespace() / ensure_app_symbols_bound()"
        )

    __call__ = _fail
    __getattr__ = _fail
    __iter__ = _fail
    __fspath__ = _fail
    __truediv__ = _fail
    __getitem__ = _fail
    __str__ = _fail
    __bool__ = _fail

    def __repr__(self) -> str:
        return f"<niepowiązany symbol aplikacji {self._module}.{self._name}>"


def app_symbols(module_name: str, *names: str) -> tuple[Any, ...]:
    """Zadeklaruj symbole i zwróć ich bieżące wartości (lub miejsca na nie).

    Użycie w module runtime::

        parse_float, PROJECTS_DIR = app_symbols(__name__, "parse_float", "PROJECTS_DIR")

    Przypisanie czyni nazwy widocznymi dla linterów; ``register_app_namespace``
    podmienia je w ``globals()`` modułu na prawdziwe obiekty aplikacji.
    """
    declare_app_symbols(module_name, names)
    with _lock:
        namespace = _namespace
    if namespace is not None:
        return tuple(namespace[name] for name in names)
    return tuple(_UnboundAppSymbol(module_name, name) for name in names)
