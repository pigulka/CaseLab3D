"""R6.2 — ogólny adapter mutującego I/O CaseLab3D.

Rozszerza port eksportowy o kompatybilne semantycznie operacje potrzebne przez
historyczne moduły runtime/UI. Warstwy wyższe nie dotykają pathlib/os/shutil/
tempfile bezpośrednio; fizyczne I/O jest skupione w tym adapterze.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
import builtins
import os
import shutil
import tempfile

from .export_port import ExportFileSystemPort


class ApplicationFileSystemPort(ExportFileSystemPort):
    def ensure_directory(self, path: Any, *args: Any, **kwargs: Any) -> None:
        return Path(path).mkdir(*args, **kwargs)

    def save_text(self, path: Any, *args: Any, **kwargs: Any) -> int:
        return Path(path).write_text(*args, **kwargs)

    def save_bytes(self, path: Any, *args: Any, **kwargs: Any) -> int:
        return Path(path).write_bytes(*args, **kwargs)

    def remove_path(self, path: Any, *args: Any, **kwargs: Any) -> None:
        return Path(path).unlink(*args, **kwargs)

    def remove_empty_directory(self, path: Any) -> None:
        return Path(path).rmdir()

    def move_path(self, path: Any, target: Any) -> Path:
        return Path(path).rename(target)

    def touch_path(self, path: Any, *args: Any, **kwargs: Any) -> None:
        return Path(path).touch(*args, **kwargs)

    def set_mode(self, path: Any, *args: Any, **kwargs: Any) -> None:
        return Path(path).chmod(*args, **kwargs)

    def create_symlink(self, path: Any, *args: Any, **kwargs: Any) -> None:
        return Path(path).symlink_to(*args, **kwargs)

    def create_hardlink(self, path: Any, *args: Any, **kwargs: Any) -> None:
        return Path(path).hardlink_to(*args, **kwargs)

    def os_remove(self, *args: Any, **kwargs: Any) -> None:
        return os.remove(*args, **kwargs)

    def os_unlink(self, *args: Any, **kwargs: Any) -> None:
        return os.unlink(*args, **kwargs)

    def os_rename(self, *args: Any, **kwargs: Any) -> None:
        return os.rename(*args, **kwargs)

    def atomic_replace(self, *args: Any, **kwargs: Any) -> None:
        return os.replace(*args, **kwargs)

    def os_mkdir(self, *args: Any, **kwargs: Any) -> None:
        return os.mkdir(*args, **kwargs)

    def os_makedirs(self, *args: Any, **kwargs: Any) -> None:
        return os.makedirs(*args, **kwargs)

    def os_rmdir(self, *args: Any, **kwargs: Any) -> None:
        return os.rmdir(*args, **kwargs)

    def os_removedirs(self, *args: Any, **kwargs: Any) -> None:
        return os.removedirs(*args, **kwargs)

    def copy_file(self, *args: Any, **kwargs: Any):
        return shutil.copy(*args, **kwargs)

    def copy_metadata(self, *args: Any, **kwargs: Any):
        return shutil.copy2(*args, **kwargs)

    def copy_file_contents(self, *args: Any, **kwargs: Any):
        return shutil.copyfile(*args, **kwargs)

    def copy_tree(self, *args: Any, **kwargs: Any):
        return shutil.copytree(*args, **kwargs)

    def move_tree(self, *args: Any, **kwargs: Any):
        return shutil.move(*args, **kwargs)

    def remove_tree(self, *args: Any, **kwargs: Any) -> None:
        return shutil.rmtree(*args, **kwargs)

    def make_temp_file(self, *args: Any, **kwargs: Any):
        return tempfile.mkstemp(*args, **kwargs)

    def make_temp_directory(self, *args: Any, **kwargs: Any):
        return tempfile.mkdtemp(*args, **kwargs)

    def named_temp_file(self, *args: Any, **kwargs: Any):
        return tempfile.NamedTemporaryFile(*args, **kwargs)

    def temp_directory_handle(self, *args: Any, **kwargs: Any):
        return tempfile.TemporaryDirectory(*args, **kwargs)

    def open_file(self, *args: Any, **kwargs: Any):
        return builtins.open(*args, **kwargs)


application_io = ApplicationFileSystemPort()
