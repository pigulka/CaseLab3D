"""Jawny bridge pomiędzy headless runtime a warstwą UI.

Historyczny runtime używał bezpośrednich importów Tkintera i ``caselab_ui``.
R6.2 skupia te zależności w jednym adapterze. Resolver może zostać
zarejestrowany przez composition root, a fallback zachowuje kompatybilność
starszych uruchomień. Import samego runtime pozostaje headless, ponieważ
Tkinter/UI są rozwiązywane dopiero przy faktycznym użyciu symbolu.
"""
from __future__ import annotations

from importlib import import_module
from threading import RLock
from typing import Any, Callable

Resolver = Callable[[str, str | None], Any]
_lock = RLock()
_resolver: Resolver | None = None


def register_runtime_ui_resolver(resolver: Resolver | None) -> None:
    global _resolver
    with _lock:
        _resolver = resolver


def _resolve(module_name: str, symbol: str | None = None) -> Any:
    with _lock:
        resolver = _resolver
    if resolver is not None:
        return resolver(module_name, symbol)
    module = import_module(module_name)
    return module if symbol is None else getattr(module, symbol)


class _LazyModule:
    __slots__ = ("_module_name",)

    def __init__(self, module_name: str) -> None:
        self._module_name = module_name

    def _target(self) -> Any:
        return _resolve(self._module_name)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._target(), name)

    def __repr__(self) -> str:
        return f"<RuntimeUIBridge module {self._module_name!r}>"


class _LazySymbol:
    __slots__ = ("_module_name", "_symbol")

    def __init__(self, module_name: str, symbol: str) -> None:
        self._module_name = module_name
        self._symbol = symbol

    def _target(self) -> Any:
        return _resolve(self._module_name, self._symbol)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self._target()(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._target(), name)

    def __getitem__(self, key: Any) -> Any:
        return self._target()[key]

    def __iter__(self):
        return iter(self._target())

    def __len__(self) -> int:
        return len(self._target())

    def __contains__(self, item: Any) -> bool:
        return item in self._target()

    def __bool__(self) -> bool:
        return bool(self._target())

    def __repr__(self) -> str:
        return repr(self._target())


def ui_module(module_name: str) -> Any:
    return _LazyModule(module_name)


def ui_symbol(module_name: str, symbol: str) -> Any:
    return _LazySymbol(module_name, symbol)


tk = _LazyModule("tkinter")
ttk = _LazyModule("tkinter.ttk")
filedialog = _LazyModule("tkinter.filedialog")
messagebox = _LazyModule("tkinter.messagebox")
simpledialog = _LazyModule("tkinter.simpledialog")
