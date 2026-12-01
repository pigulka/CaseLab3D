"""Przechwytywanie wyjątków asynchronicznych podglądu — FIX278W1120."""
from __future__ import annotations

import sys
import threading
import traceback
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CallbackFailureCollector:
    """Zbiera tracebacki Tkinter, wątku i głównego interpretera podczas smoke-testu."""

    failures: list[str] = field(default_factory=list)
    _old_sys_hook: Any = field(default=None, init=False, repr=False)
    _old_thread_hook: Any = field(default=None, init=False, repr=False)
    _old_tk_hook: Any = field(default=None, init=False, repr=False)
    _root: Any = field(default=None, init=False, repr=False)

    def _record(self, exc_type, exc_value, exc_tb) -> None:
        self.failures.append("".join(traceback.format_exception(exc_type, exc_value, exc_tb)))

    def install(self, root) -> "CallbackFailureCollector":
        self._root = root
        self._old_sys_hook = sys.excepthook
        self._old_thread_hook = threading.excepthook
        self._old_tk_hook = getattr(root, "report_callback_exception", None)
        sys.excepthook = self._record

        def thread_hook(args):
            self._record(args.exc_type, args.exc_value, args.exc_traceback)

        threading.excepthook = thread_hook
        root.report_callback_exception = self._record
        return self

    def restore(self) -> None:
        if self._old_sys_hook is not None:
            sys.excepthook = self._old_sys_hook
        if self._old_thread_hook is not None:
            threading.excepthook = self._old_thread_hook
        if self._root is not None and self._old_tk_hook is not None:
            self._root.report_callback_exception = self._old_tk_hook

    def assert_clean(self) -> None:
        if self.failures:
            raise AssertionError("Wykryto wyjątki callbacków:\n\n" + "\n\n".join(self.failures))
