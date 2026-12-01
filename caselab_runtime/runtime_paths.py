# -*- coding: utf-8 -*-
"""Pure runtime path helpers shared by headless/runtime composition.

R9.7A keeps path calculation independent of Tkinter and ``caselab_ui``.
The helpers do not create directories or mutate the filesystem.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def application_root() -> Path:
    """Return the application data root for source and frozen builds."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


RUNTIME_DIR_ENV = "CASELAB_WEB_RUNTIME_DIR"


def web_runtime_dir() -> Path:
    """Return ``web/runtime`` without creating it.

    R9.11B: ``CASELAB_WEB_RUNTIME_DIR`` overrides the location, exactly like
    in ``caselab_web_server``; desktop, bridge and server then share one
    directory (tests use it to keep the shipped ``web/runtime`` untouched).
    """
    override = os.environ.get(RUNTIME_DIR_ENV, "").strip()
    if override:
        return Path(override).resolve()
    return application_root() / "web" / "runtime"
