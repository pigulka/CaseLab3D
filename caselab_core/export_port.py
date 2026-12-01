"""Jawny port operacji plikowych pipeline'u eksportu."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import os
import shutil
import tempfile
import zipfile


class ExportFileSystemPort:
    def create_staging_path(self, target: Path) -> Path:
        target = Path(target)
        fd, name = tempfile.mkstemp(
            prefix=f".{target.stem}.", suffix=target.suffix, dir=str(target.parent)
        )
        os.close(fd)
        return Path(name)

    def publish(self, stage: Path, target: Path) -> None:
        os.replace(Path(stage), Path(target))

    def replace(self, source: Path, target: Path) -> None:
        os.replace(Path(source), Path(target))

    def cleanup(self, path: Path) -> None:
        Path(path).unlink(missing_ok=True)

    def remove_if_exists(self, path: Path) -> None:
        Path(path).unlink(missing_ok=True)

    def delete_path(self, path: Path, *, missing_ok: bool = False) -> None:
        Path(path).unlink(missing_ok=missing_ok)

    def rename(self, source: Path, target: Path) -> Path:
        return Path(source).rename(Path(target))

    def ensure_dir(self, path: Path, *, parents: bool = True, exist_ok: bool = True) -> Path:
        path = Path(path)
        path.mkdir(parents=parents, exist_ok=exist_ok)
        return path

    def store_text(self, path: Path, text: str, *, encoding: str = "utf-8", newline=None) -> Path:
        path = Path(path)
        self.ensure_dir(path.parent)
        with path.open("w", encoding=encoding, newline=newline) as fh:
            fh.write(str(text))
        return path

    def store_bytes(self, path: Path, data: bytes) -> Path:
        path = Path(path)
        self.ensure_dir(path.parent)
        with path.open("wb") as fh:
            fh.write(data)
        return path

    def atomic_write_text(self, path: Path, text: str, *, encoding: str = "utf-8", fsync: bool = True) -> Path:
        target = Path(path)
        self.ensure_dir(target.parent)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding=encoding, newline="\n") as fh:
                fh.write(str(text))
                fh.flush()
                if fsync:
                    os.fsync(fh.fileno())
            os.replace(tmp, target)
            return target
        except Exception:
            tmp.unlink(missing_ok=True)
            raise

    def copy2(self, source: Path, target: Path) -> Path:
        target = Path(target)
        self.ensure_dir(target.parent)
        shutil.copy2(source, target)
        return target

    def create_zip(self, target: Path, entries, *, compression=None) -> Path:
        target = Path(target)
        self.ensure_dir(target.parent)
        stage = self.create_staging_path(target)
        try:
            method = zipfile.ZIP_DEFLATED if compression is None else compression
            with zipfile.ZipFile(stage, "w", compression=method) as archive:
                for source, arcname in entries:
                    archive.write(Path(source), str(arcname))
            self.publish(stage, target)
            return target
        finally:
            self.cleanup(stage)

    def create_empty(self, path: Path, *, exist_ok: bool = True) -> Path:
        path = Path(path)
        self.ensure_dir(path.parent)
        path.touch(exist_ok=exist_ok)
        return path

    def remove_dir(self, path: Path) -> None:
        Path(path).rmdir()

    def create_temporary_binary_file(self, *, mode: str = "w+b"):
        return tempfile.TemporaryFile(mode=mode)

    @contextmanager
    def temporary_binary_file(self):
        with self.create_temporary_binary_file(mode="w+b") as fh:
            yield fh

    @contextmanager
    def process_output_files(self):
        with self.temporary_binary_file() as stdout_file, self.temporary_binary_file() as stderr_file:
            yield stdout_file, stderr_file

    @contextmanager
    def temporary_directory(self, *, prefix: str = "caselab_"):
        with tempfile.TemporaryDirectory(prefix=prefix) as name:
            yield Path(name)

    @contextmanager
    def temporary_directory_name(self, *, prefix: str = "caselab_"):
        with tempfile.TemporaryDirectory(prefix=prefix) as name:
            yield name
