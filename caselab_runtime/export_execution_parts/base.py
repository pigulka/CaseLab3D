# -*- coding: utf-8 -*-
"""Wspólna baza modułowego kontrolera eksportu — R5.3."""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from datetime import datetime, timedelta

try:
    from PIL import Image, ImageTk
except Exception:
    Image = None
    ImageTk = None

from caselab_runtime.export_context import ExportExecutionContext, ExportRuntimeFacade
from caselab_core.export_port import ExportFileSystemPort


def export_fs(owner):
    fs = getattr(owner, "fs", None)
    return fs if fs is not None else ExportFileSystemPort()


def safe_filename(name):
    """Zwraca nazwę pliku bez znaków niedozwolonych w Windows.

    Runtime eksportu nie może importować ``caselab_app.foundation``
    (warstwa Runtime -> App jest zabroniona przez guardrail architektury),
    dlatego ma własny mały, czysty helper o tej samej semantyce.
    """
    name = str(name or "").strip() or "obudowa"
    for ch in '\\/:*?"<>|':
        name = name.replace(ch, "_")
    return name


class ExportExecutionBase(ExportRuntimeFacade):
    """Baza eksportu oparta wyłącznie o jawny ExportExecutionContext."""

    def __init__(self, context_or_host):
        super().__init__(context_or_host)
