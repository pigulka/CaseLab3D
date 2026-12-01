# -*- coding: utf-8 -*-
"""FIX278W1680 — moduł walidacji projektu."""
from __future__ import annotations
import importlib

import copy
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import traceback
import webbrowser
import zlib
from datetime import datetime
from pathlib import Path

from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

from caselab_core.mesh_diagnostics import (
    MeshDiagnosticsAnalyzer, assess_mesh, cluster_problem_points, problem_region,
)
from caselab_core.project_feature_locator import annotate_problems
from caselab_core.print_validation_certificate import build_validation_certificate
from caselab_core.stl_provenance import sha256_file, geometry_sha256, compare_package_stls

class ValidationBaseMixin:
    def __init__(self, app):
            object.__setattr__(self, "app", app)

    def __getattr__(self, name):
            return getattr(self.app, name)

    def __setattr__(self, name, value):
            if name == "app":
                object.__setattr__(self, name, value)
            else:
                setattr(self.app, name, value)

    def _app_constant(self, name, default=None):
            module = importlib.import_module(self.app.__class__.__module__)
            return getattr(module, name, default)

    def APP_VERSION_LABEL(self):
            return self._app_constant("APP_VERSION_LABEL", "FIX278W1350")
