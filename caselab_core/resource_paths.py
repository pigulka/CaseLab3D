from __future__ import annotations

import sys
from pathlib import Path

def source_root() -> Path:
    return Path(__file__).resolve().parents[1]

def app_data_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return source_root()

def bundle_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", source_root())).resolve()

def bundled_resource_path(*parts: str) -> Path:
    bundled = bundle_root().joinpath(*parts)
    return bundled if bundled.exists() else app_data_root().joinpath(*parts)

def bundled_resource_dir(name: str) -> Path:
    return bundled_resource_path(name)
