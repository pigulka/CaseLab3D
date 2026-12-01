"""Główna aplikacja CaseLab 3D.

R6.2: pakiet nie importuje już całego composition root przy samym imporcie
``caselab_app.ui_state_manager``/``ui_event_dispatcher``. Publiczne symbole
``CaseLabApp`` i ``run_application`` pozostają dostępne przez lazy export.
"""
from __future__ import annotations

from typing import Any

__all__ = ["CaseLabApp", "run_application"]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from .application import CaseLabApp, run_application
        return {"CaseLabApp": CaseLabApp, "run_application": run_application}[name]
    raise AttributeError(name)
