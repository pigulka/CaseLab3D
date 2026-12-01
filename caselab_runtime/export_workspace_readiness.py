# -*- coding: utf-8 -*-
"""FIX278W1480 — obszar roboczy eksportu i kontrola gotowości plików."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import importlib
from caselab_core.io_port import application_io as io_fs
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox

APP_ROOT = Path.cwd()
DEFAULT_OUTPUT_DIR = APP_ROOT / "output"

def _impl_get_output_dir(self):
    """Zwraca aktualny katalog wyjściowy i tworzy go, jeśli potrzeba."""
    try:
        raw = self.output_dir_var.get().strip() if hasattr(self, "output_dir_var") else str(self.output_dir)
        path = Path(raw) if raw else DEFAULT_OUTPUT_DIR
        io_fs.ensure_directory(path, parents=True, exist_ok=True)
        self.output_dir = path
        return path
    except Exception:
        io_fs.ensure_directory(DEFAULT_OUTPUT_DIR, parents=True, exist_ok=True)
        self.output_dir = DEFAULT_OUTPUT_DIR
        if hasattr(self, "output_dir_var"):
            self.output_dir_var.set(str(DEFAULT_OUTPUT_DIR))
        return DEFAULT_OUTPUT_DIR

def _impl_browse_output_dir(self):
    """Wybiera katalog wynikowy eksportu."""
    initial = str(self.get_output_dir())
    path = filedialog.askdirectory(title="Wybierz katalog wyjściowy", initialdir=initial)
    if not path:
        return
    self.output_dir_var.set(path)
    self.output_dir = Path(path)
    io_fs.ensure_directory(self.output_dir, parents=True, exist_ok=True)
    self.save_app_config()
    self.write_log(f"OK: ustawiono katalog wyjściowy: {self.output_dir.resolve()}")

def _impl_open_output_dir(self):
    """Otwiera katalog wynikowy w systemowym eksploratorze."""
    path = self.get_output_dir()
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        self.write_log(f"OK: otwarto katalog wyjściowy: {path.resolve()}")
    except Exception as e:
        messagebox.showerror("Nie udało się otworzyć katalogu", str(e))
        self.write_log(f"BŁĄD otwierania katalogu wyjściowego: {e}")

def _impl_get_output_dir_safe(self):
    """FIX250R: zwraca ten sam katalog output, którego używa eksport SCAD/STL."""
    try:
        return self.get_output_dir()
    except Exception:
        out = APP_ROOT / "output"
        try:
            io_fs.ensure_directory(out, parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.output_dir = out
            if hasattr(self, "output_dir_var"):
                self.output_dir_var.set(str(out))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return out

def _impl_get_active_scad_stem_for_outputs(self):
    """FIX231: aktywny rdzeń nazwy SCAD używany do parowania PNG/STL."""
    try:
        scad_path = self.get_latest_scad_file_for_png_bat()
        if scad_path is not None:
            return scad_path.stem
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        return self.get_base_filename()
    except Exception:
        return "obudowa_v02"

def _impl_get_openscad_viewset_png_paths(self, scad_path=None):
    """FIX231: oczekiwane pliki 6 widoków PNG dla aktualnego SCAD."""
    try:
        out_dir = self.get_output_dir_safe()
    except Exception:
        out_dir = APP_ROOT / "output"
    try:
        stem = Path(scad_path).stem if scad_path is not None else self.get_active_scad_stem_for_outputs()
    except Exception:
        stem = "obudowa_v02"
    suffixes = ["iso", "front", "back", "top", "right", "left"]
    return [out_dir / f"{stem}_{suffix}.png" for suffix in suffixes]

def _impl_get_openscad_preview_png_paths(self, scad_path=None):
    """FIX236C: oczekiwane pliki pojedynczego podglądu PNG dla aktualnego SCAD.

    Te pliki NIE są liczone jako galeria 6 widoków.
    """
    try:
        out_dir = self.get_output_dir_safe()
    except Exception:
        out_dir = APP_ROOT / "output"
    try:
        stem = Path(scad_path).stem if scad_path is not None else self.get_active_scad_stem_for_outputs()
    except Exception:
        stem = "obudowa_v02"
    return [out_dir / f"{stem}_openscad_preview.png", out_dir / f"{stem}_preview.png"]

def _impl_get_png_output_category_status(self, scad_path=None):
    """FIX236C: rozdziela PNG podglądu od kompletu galerii OpenSCAD.

    Zwraca słownik z plikami: viewset_expected, viewset_existing, preview_existing, other_png.
    Dzięki temu diagnostyka nie myli pojedynczego preview z galerią 6 widoków.
    """
    try:
        out_dir = self.get_output_dir_safe()
    except Exception:
        out_dir = APP_ROOT / "output"
    try:
        if scad_path is None:
            scad_path = self.get_latest_scad_file_for_png_bat()
    except Exception:
        scad_path = None

    expected = []
    preview_expected = []
    try:
        expected = self.get_openscad_viewset_png_paths(scad_path) if scad_path is not None else self.get_openscad_viewset_png_paths()
    except Exception:
        expected = []
    try:
        preview_expected = self.get_openscad_preview_png_paths(scad_path)
    except Exception:
        preview_expected = []

    expected_names = {p.name for p in expected}
    preview_names = {p.name for p in preview_expected}
    viewset_existing = []
    preview_existing = []
    other_png = []

    for p in expected:
        try:
            if p.exists() and p.stat().st_size > 0:
                viewset_existing.append(p)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    for p in preview_expected:
        try:
            if p.exists() and p.stat().st_size > 0:
                preview_existing.append(p)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        for p in sorted(out_dir.glob("*.png"), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.name not in expected_names and p.name not in preview_names:
                other_png.append(p)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return {
        "scad_path": scad_path,
        "viewset_expected": expected,
        "viewset_existing": viewset_existing,
        "preview_expected": preview_expected,
        "preview_existing": preview_existing,
        "other_png": other_png,
    }

def _impl_cleanup_openscad_viewset_png_outputs(self, reason=""):
    """FIX231: usuwa stare widoki PNG i HTML, żeby nie mieszały się z nowym STL/SCAD.

    Nie usuwa SCAD, STL ani plików projektu JSON. Czyści tylko pliki podglądu
    związane z aktualnym zestawem OpenSCAD viewset.
    """
    removed = []
    try:
        out_dir = self.get_output_dir_safe()
        targets = []
        targets.extend(self.get_openscad_viewset_png_paths())
        try:
            stem = self.get_active_scad_stem_for_outputs()
            targets.append(out_dir / f"{stem}_openscad_preview.png")
            targets.append(out_dir / f"{stem}_preview.png")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        targets.append(out_dir / "openscad_viewset_gallery.html")
        for path in targets:
            try:
                p = Path(path)
                if p.exists() and p.is_file():
                    io_fs.remove_path(p)
                    removed.append(p.name)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if removed:
            msg = "FIX238F: wyczyszczono nieaktualne PNG/HTML podglądu"
            if reason:
                msg += f" ({reason})"
            msg += ": " + ", ".join(removed[:12])
            try:
                self.write_log(msg)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self, "refresh_export_png_list"):
                self.refresh_export_png_list()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return removed

def _impl_get_openscad_viewset_freshness_text(self):
    """FIX231: opisuje, czy PNG są aktualne względem STL/SCAD/logu STL."""
    try:
        out_dir = self.get_output_dir_safe()
        scad_path = self.get_latest_scad_file_for_png_bat()
        if scad_path is None:
            return "PNG/STL: brak aktywnego SCAD"
        png_paths = self.get_openscad_viewset_png_paths(scad_path)
        existing = [p for p in png_paths if p.exists() and p.stat().st_size > 0]
        if not existing:
            return "PNG/STL: brak aktualnych widoków PNG galerii"
        newest_png = max(p.stat().st_mtime for p in existing)
        compare = [scad_path]
        stl_path = out_dir / f"{scad_path.stem}.stl"
        if stl_path.exists():
            compare.append(stl_path)
        stl_log = self.get_openscad_stl_render_log_path()
        if stl_log.exists():
            compare.append(stl_log)
        newest_model = max((p.stat().st_mtime for p in compare if p.exists()), default=0)
        if newest_model > newest_png + 1:
            return "PNG/STL: PNG galerii mogą być starsze od SCAD/STL — wygeneruj ponownie Start BAT widoki"
        return "PNG/STL: PNG galerii zgodne czasowo z aktualnym SCAD/STL"
    except Exception as e:
        return f"PNG/STL: nie sprawdzono aktualności ({e})"

def _impl_export_dir_write_status(self, directory):
    """FIX231: prosty test zapisu w katalogu eksportu bez zostawiania plików śmieciowych."""
    try:
        p = Path(directory)
        io_fs.ensure_directory(p, parents=True, exist_ok=True)
        test_file = p / "__caselab_write_test.tmp"
        io_fs.save_text(test_file, 'CaseLab 3D write test\n', encoding='utf-8')
        io_fs.remove_path(test_file, missing_ok=True)
        return "OK - zapis możliwy"
    except Exception as e:
        return f"BŁĄD - brak zapisu: {e}"

def _impl_ensure_export_work_dirs(self):
    """FIX231: tworzy bezpieczne katalogi pomocnicze eksportu.

    Program nadal zapisuje główne pliki w katalogu output, żeby nie zmieniać
    stabilnego działania FIX226F/FIX231. Podkatalogi są przygotowane
    rezerwowo dla kolejnych etapów porządkowania eksportu.
    """
    out_dir = self.get_output_dir_safe()
    created = []
    for name in ("scad", "png", "stl", "logs"):
        try:
            p = out_dir / name
            if not p.exists():
                io_fs.ensure_directory(p, parents=True, exist_ok=True)
                created.append(name)
            else:
                io_fs.ensure_directory(p, parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return created

def _impl_ensure_openscad_helper_files_silent(self):
    """FIX231: automatycznie tworzy brakujące pliki pomocnicze eksportu.

    Bez okienek messagebox, żeby samo odświeżenie diagnostyki nie przeszkadzało
    w pracy. Nie uruchamia OpenSCAD i nie zmienia geometrii modelu.
    """
    made = []
    try:
        out_dir = self.get_output_dir_safe()
        scad_path = self.get_latest_scad_file_for_png_bat()
        if scad_path is None:
            return made

        settings = self.get_openscad_render_settings()
        exe_path = self.load_openscad_exe_path() or Path(r"C:\Program Files\OpenSCAD\openscad.exe")
        exe_path = self.prefer_openscad_cli_path(exe_path)

        # 1) BAT pojedynczego PNG — wersja bez bloków IF (...), odporna na Program Files (x86).
        single_bat = out_dir / "render_latest_scad_to_png.bat"
        if not single_bat.exists():
            png_name = f"{scad_path.stem}_openscad_preview.png"
            lines = [
                "@echo off",
                "setlocal EnableExtensions",
                "chcp 65001 >nul",
                "cd /d %~dp0",
                "set LOG_FILE=openscad_png_single_render_log.txt",
                f"set \"OPENSCAD_EXE={exe_path}\"",
                f"set \"SCAD_FILE={scad_path.name}\"",
                f"set \"PNG_FILE={png_name}\"",
                "echo CWD=%CD% > %LOG_FILE%",
                "echo CaseLab 3D FIX238 - pojedynczy PNG OpenSCAD >> %LOG_FILE%",
                "echo SCAD=%SCAD_FILE% >> %LOG_FILE%",
                "echo PNG=%PNG_FILE% >> %LOG_FILE%",
                "echo OPENSCAD=%OPENSCAD_EXE% >> %LOG_FILE%",
                "echo Start: %DATE% %TIME% >> %LOG_FILE%",
                "echo. >> %LOG_FILE%",
                "echo CaseLab 3D - render pojedynczego PNG",
                "echo Katalog: %CD%",
                "echo SCAD: %SCAD_FILE%",
                "echo PNG : %PNG_FILE%",
                "echo LOG : %LOG_FILE%",
                "",
                "if not exist \"%OPENSCAD_EXE%\" goto NO_OPENSCAD",
                "if not exist \"%SCAD_FILE%\" goto NO_SCAD",
                "",
                "echo OpenSCAD OK: %OPENSCAD_EXE%",
                "echo SCAD OK: %SCAD_FILE%",
                f"\"%OPENSCAD_EXE%\" --imgsize={settings['img_w']},{settings['img_h']} --projection=ortho --viewall --autocenter -o \"%PNG_FILE%\" \"%SCAD_FILE%\" >> %LOG_FILE% 2>>&1",
                "if errorlevel 1 echo BLAD renderowania PNG >> %LOG_FILE%",
                "if exist \"%PNG_FILE%\" echo OK: %PNG_FILE% >> %LOG_FILE%",
                "if not exist \"%PNG_FILE%\" echo BRAK PNG: %PNG_FILE% >> %LOG_FILE%",
                "echo Koniec: %DATE% %TIME% >> %LOG_FILE%",
                "echo Gotowe. Sprawdz PNG i log:",
                "echo %LOG_FILE%",
                "pause",
                "exit /b 0",
                "",
                ":NO_OPENSCAD",
                "echo.",
                "echo BLAD: nie znaleziono openscad.exe:",
                "echo %OPENSCAD_EXE%",
                "echo BLAD: nie znaleziono openscad.exe: %OPENSCAD_EXE% >> %LOG_FILE%",
                "pause",
                "exit /b 1",
                "",
                ":NO_SCAD",
                "echo.",
                "echo BLAD: nie znaleziono pliku SCAD:",
                "echo %SCAD_FILE%",
                "echo BLAD: nie znaleziono pliku SCAD: %SCAD_FILE% >> %LOG_FILE%",
                "pause",
                "exit /b 2",
            ]
            io_fs.save_text(single_bat, '\r\n'.join(lines) + '\r\n', encoding='utf-8')
            made.append(single_bat.name)

        # 2) BAT kompletu widoków PNG — FIX231: autoutworzenie brakującego pliku.
        viewset_bat = out_dir / "render_latest_scad_png_viewset.bat"
        if not viewset_bat.exists():
            cam_dist = settings["camera_distance"]
            views = [
                ("iso",   f"0,0,0,60,0,35,{cam_dist}"),
                ("front", f"0,0,0,90,0,0,{cam_dist}"),
                ("back",  f"0,0,0,90,0,180,{cam_dist}"),
                ("top",   f"0,0,0,0,0,0,{cam_dist}"),
                ("right", f"0,0,0,90,0,90,{cam_dist}"),
                ("left",  f"0,0,0,90,0,-90,{cam_dist}"),
            ]
            bat_lines = [
                "@echo off",
                "setlocal EnableExtensions",
                "chcp 65001 >nul",
                "cd /d %~dp0",
                "set LOG_FILE=openscad_png_viewset_render_log.txt",
                f"set \"OPENSCAD_EXE={exe_path}\"",
                f"set \"SCAD_FILE={scad_path.name}\"",
                "echo CWD=%CD% > %LOG_FILE%",
                "echo CaseLab 3D FIX238 - zestaw widokow PNG >> %LOG_FILE%",
                "echo SCAD=%SCAD_FILE% >> %LOG_FILE%",
                "echo OPENSCAD=%OPENSCAD_EXE% >> %LOG_FILE%",
                "echo Start: %DATE% %TIME% >> %LOG_FILE%",
                "echo. >> %LOG_FILE%",
                "echo CaseLab 3D - render widokow PNG",
                "echo Katalog: %CD%",
                "echo SCAD: %SCAD_FILE%",
                "echo LOG : %LOG_FILE%",
                "",
                "if not exist \"%OPENSCAD_EXE%\" goto NO_OPENSCAD",
                "if not exist \"%SCAD_FILE%\" goto NO_SCAD",
                "",
                "echo OpenSCAD OK: %OPENSCAD_EXE%",
                "echo SCAD OK: %SCAD_FILE%",
                "echo Czyszczenie starych PNG/HTML viewset...",
                "del /q \"openscad_viewset_gallery.html\" 2>nul",
                "set \"SCAD_STEM=%SCAD_FILE:~0,-5%\"",
                "for %%V in (iso front back top right left) do del /q \"%SCAD_STEM%_%%V.png\" 2>nul",
                "",
            ]
            for suffix, camera in views:
                png_name = f"{scad_path.stem}_{suffix}.png"
                bat_lines.extend([
                    f"echo Render: {suffix}",
                    f"echo ===== Render: {suffix} ===== >> %LOG_FILE%",
                    f"\"%OPENSCAD_EXE%\" --imgsize={settings['img_w']},{settings['img_h']} --projection=ortho --viewall --autocenter --camera={camera} -o \"{png_name}\" \"%SCAD_FILE%\" >> %LOG_FILE% 2>>&1",
                    f"if errorlevel 1 echo BLAD renderowania: {suffix}",
                    f"if errorlevel 1 echo BLAD renderowania: {suffix} >> %LOG_FILE%",
                    f"if exist \"{png_name}\" echo OK: {png_name} >> %LOG_FILE%",
                    f"if not exist \"{png_name}\" echo BRAK PNG: {png_name} >> %LOG_FILE%",
                    "",
                ])
            bat_lines.extend([
                "echo.",
                "echo Koniec: %DATE% %TIME% >> %LOG_FILE%",
                "echo Gotowe. Sprawdz PNG i log:",
                "echo %LOG_FILE%",
                "pause",
                "exit /b 0",
                "",
                ":NO_OPENSCAD",
                "echo.",
                "echo BLAD: nie znaleziono openscad.exe:",
                "echo %OPENSCAD_EXE%",
                "echo BLAD: nie znaleziono openscad.exe: %OPENSCAD_EXE% >> %LOG_FILE%",
                "pause",
                "exit /b 1",
                "",
                ":NO_SCAD",
                "echo.",
                "echo BLAD: nie znaleziono pliku SCAD:",
                "echo %SCAD_FILE%",
                "echo BLAD: nie znaleziono pliku SCAD: %SCAD_FILE% >> %LOG_FILE%",
                "pause",
                "exit /b 2",
            ])
            io_fs.save_text(viewset_bat, '\r\n'.join(bat_lines) + '\r\n', encoding='utf-8')
            made.append(viewset_bat.name)

        # 3) BAT eksportu STL — FIX231: osobny eksport STL z najnowszego SCAD, bez mieszania z PNG.
        stl_bat = out_dir / "render_latest_scad_to_stl.bat"
        if not stl_bat.exists():
            try:
                created_stl_bat = self.create_openscad_stl_bat(show_messages=False)
                if created_stl_bat:
                    made.append(stl_bat.name)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # 4) Galeria HTML widoków — tylko jeśli są już PNG, żeby nie tworzyć pustej strony.
        html_path = out_dir / "openscad_viewset_gallery.html"
        if not html_path.exists():
            png_files = list(out_dir.glob("*.png"))
            if png_files:
                try:
                    old_info = getattr(self, "export_png_info_var", None)
                    self.create_openscad_viewset_html(show_messages=False)
                    if html_path.exists():
                        made.append(html_path.name)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if made and hasattr(self, "write_log"):
            self.write_log("FIX238F: automatycznie utworzono pliki pomocnicze: " + ", ".join(made))
    except Exception as e:
        try:
            self.log_exception("ensure_openscad_helper_files_silent", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return made

def _impl_get_export_ready_modes(self):
    """FIX251C: lista elementow pokazywanych w tabeli gotowosci eksportu."""
    return [
        ("assembly", "Calosc", ""),
        ("body", "Body", "_body"),
        ("lid", "Lid", "_lid"),
        ("panel_front", "Front panel", "_panel_front"),
        ("panel_back", "Back panel", "_panel_back"),
        ("display_clamp", "Display clamp", "_display_clamp"),
        ("battery_cover", "Battery cover", "_battery_cover"),
    ]

def _impl_format_export_ready_time(self, path):
    try:
        if not path or not Path(path).exists():
            return "-"
        return datetime.fromtimestamp(Path(path).stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return "-"

def _impl_format_export_ready_size(self, path):
    try:
        if not path or not Path(path).exists():
            return "-"
        size = Path(path).stat().st_size
        if size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"
        return f"{size / 1024:.1f} kB"
    except Exception:
        return "-"

def _impl_get_export_ready_file_status(self, path, scad_path=None):
    try:
        if not path or not Path(path).exists() or Path(path).stat().st_size <= 0:
            return "BRAK"
        if scad_path and Path(scad_path).exists():
            if Path(path).stat().st_mtime + 1 < Path(scad_path).stat().st_mtime:
                return "STARE"
        return "OK"
    except Exception:
        return "?"

def _impl_get_export_ready_png_status(self, out_dir, stem, scad_path=None):
    try:
        candidates = [p for p in out_dir.glob(f"{stem}*.png") if p.is_file()]
        if not candidates:
            return ("BRAK", None, 0)
        newest = sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)[0]
        status = self.get_export_ready_file_status(newest, scad_path)
        return (status, newest, len(candidates))
    except Exception:
        return ("?", None, 0)

def _impl_get_export_ready_rows(self):
    """FIX251C: buduje wiersze tabeli SCAD/STL/PNG dla aktualnej nazwy eksportu."""
    rows = []
    try:
        out_dir = self.get_output_dir()
    except Exception:
        out_dir = self.output_dir if hasattr(self, "output_dir") else DEFAULT_OUTPUT_DIR
    try:
        base = self.get_base_filename() or "obudowa_v02"
    except Exception:
        base = "obudowa_v02"

    for mode, label, suffix in self.get_export_ready_modes():
        stem = f"{base}{suffix}"
        scad_path = out_dir / f"{stem}.scad"
        stl_path = out_dir / f"{stem}.stl"
        scad_status = self.get_export_ready_file_status(scad_path)
        stl_status = self.get_export_ready_file_status(stl_path, scad_path)
        png_status, png_path, png_count = self.get_export_ready_png_status(out_dir, stem, scad_path)
        newest = None
        for candidate in [scad_path, stl_path, png_path]:
            try:
                if candidate and Path(candidate).exists():
                    if newest is None or Path(candidate).stat().st_mtime > Path(newest).stat().st_mtime:
                        newest = Path(candidate)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        size_source = stl_path if stl_path.exists() else (scad_path if scad_path.exists() else png_path)
        rows.append({
            "mode": mode,
            "label": label,
            "stem": stem,
            "scad": scad_status,
            "stl": stl_status,
            "png": f"{png_status}" + (f" ({png_count})" if png_count else ""),
            "time": self.format_export_ready_time(newest),
            "size": self.format_export_ready_size(size_source),
            "scad_path": scad_path,
            "stl_path": stl_path,
            "png_path": png_path,
        })
    return rows

def _impl_refresh_export_ready_table(self):
    """FIX251C: odswieza tabele gotowosci plikow eksportu."""
    tree = getattr(self, "export_ready_tree", None)
    if tree is None:
        return
    try:
        for item in tree.get_children():
            tree.delete(item)
        for row in self.get_export_ready_rows():
            statuses = " ".join([row["scad"], row["stl"], row["png"]])
            tag = "ready_ok"
            if "STARE" in statuses:
                tag = "ready_old"
            if "BRAK" in statuses:
                tag = "ready_missing"
            tree.insert(
                "",
                "end",
                iid=row["mode"],
                values=(row["label"], row["scad"], row["stl"], row["png"], row["time"], row["size"]),
                tags=(tag,),
            )
        try:
            self.export_ready_status_var.set(f"Output: {self.get_output_dir()}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        try:
            self.log_exception("refresh_export_ready_table", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _impl_open_selected_export_ready_file(self):
    """FIX251C: otwiera najlepszy istniejacy plik z wybranego wiersza tabeli."""
    tree = getattr(self, "export_ready_tree", None)
    if tree is None:
        return
    try:
        selected = tree.selection()
        if not selected:
            return
        mode = selected[0]
        row = next((r for r in self.get_export_ready_rows() if r["mode"] == mode), None)
        if not row:
            return
        for key in ["stl_path", "scad_path", "png_path"]:
            path = row.get(key)
            if path and Path(path).exists():
                if sys.platform.startswith("win"):
                    os.startfile(str(path))
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(path)])
                else:
                    subprocess.Popen(["xdg-open", str(path)])
                return
        messagebox.showinfo("Gotowosc eksportu", "Brak pliku do otwarcia dla zaznaczonego elementu.")
    except Exception as e:
        messagebox.showerror("Gotowosc eksportu", str(e))


class ExportWorkspaceReadinessController:
    """Zarządza katalogiem eksportu, helperami OpenSCAD i statusem wyników."""
    def __init__(self, app):
        self.app = app
        # R9.10B: import_module zwraca caselab_app.application, a nie pakiet
        # caselab_app; APP_ROOT bierzemy z aplikacji, nie z położenia modułu.
        module = importlib.import_module(app.__class__.__module__)
        globals()["APP_ROOT"] = Path(getattr(module, "APP_ROOT", None) or Path.cwd()).resolve()
        globals()["DEFAULT_OUTPUT_DIR"] = Path(
            getattr(module, "DEFAULT_OUTPUT_DIR", APP_ROOT / "output")
        )

    def get_output_dir(self):
        return _impl_get_output_dir(self.app)

    def browse_output_dir(self):
        return _impl_browse_output_dir(self.app)

    def open_output_dir(self):
        return _impl_open_output_dir(self.app)

    def get_output_dir_safe(self):
        return _impl_get_output_dir_safe(self.app)

    def get_active_scad_stem_for_outputs(self):
        return _impl_get_active_scad_stem_for_outputs(self.app)

    def get_openscad_viewset_png_paths(self, scad_path=None):
        return _impl_get_openscad_viewset_png_paths(self.app, scad_path)

    def get_openscad_preview_png_paths(self, scad_path=None):
        return _impl_get_openscad_preview_png_paths(self.app, scad_path)

    def get_png_output_category_status(self, scad_path=None):
        return _impl_get_png_output_category_status(self.app, scad_path)

    def cleanup_openscad_viewset_png_outputs(self, reason=''):
        return _impl_cleanup_openscad_viewset_png_outputs(self.app, reason)

    def get_openscad_viewset_freshness_text(self):
        return _impl_get_openscad_viewset_freshness_text(self.app)

    def export_dir_write_status(self, directory):
        return _impl_export_dir_write_status(self.app, directory)

    def ensure_export_work_dirs(self):
        return _impl_ensure_export_work_dirs(self.app)

    def ensure_openscad_helper_files_silent(self):
        return _impl_ensure_openscad_helper_files_silent(self.app)

    def get_export_ready_modes(self):
        return _impl_get_export_ready_modes(self.app)

    def format_export_ready_time(self, path):
        return _impl_format_export_ready_time(self.app, path)

    def format_export_ready_size(self, path):
        return _impl_format_export_ready_size(self.app, path)

    def get_export_ready_file_status(self, path, scad_path=None):
        return _impl_get_export_ready_file_status(self.app, path, scad_path)

    def get_export_ready_png_status(self, out_dir, stem, scad_path=None):
        return _impl_get_export_ready_png_status(self.app, out_dir, stem, scad_path)

    def get_export_ready_rows(self):
        return _impl_get_export_ready_rows(self.app)

    def refresh_export_ready_table(self):
        return _impl_refresh_export_ready_table(self.app)

    def open_selected_export_ready_file(self):
        return _impl_open_selected_export_ready_file(self.app)
