"""FIX278W1150: centralny runtime OpenSCAD i generator plików BAT.

Moduł zachowuje publiczne API CaseLabApp przez delegaty w głównej klasie.
Nie zawiera geometrii SCAD — odpowiada wyłącznie za wykrywanie runtime,
konfigurację, budowanie/uruchamianie BAT oraz obsługę wyników i logów.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import json
import os
import shutil
import subprocess
import sys
import webbrowser
from datetime import datetime
from html import escape as html_escape
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
OPENSCAD_DIR = BASE_DIR / "OpenSCAD"
TEMPLATES_DIR = BASE_DIR / "templates"
OPENSCAD_DOWNLOAD_URL = "https://openscad.org/downloads.html"
from caselab_core.version_info import APP_VERSION, APP_VERSION_LABEL
from caselab_runtime.export_context import ExportRuntimeFacade


class OpenScadRuntimeController(ExportRuntimeFacade):
    """Kontroler runtime OpenSCAD pracujący na stanie właściciela CaseLabApp."""

    def __init__(self, context_or_host):
        super().__init__(context_or_host)

    def browse_openscad_path(self):
        """Pozwala wskazać openscad.exe ręcznie, gdy nie ma go w PATH."""
        path = self.ui.filedialog.askopenfilename(
            title="Wskaż openscad.exe",
            filetypes=[
                ("OpenSCAD", "openscad.exe"),
                ("Program EXE", "*.exe"),
                ("Wszystkie pliki", "*.*"),
            ]
        )
        if not path:
            return

        self.apply_detected_openscad_path(path, save=True, source="manual_browse")
        try:
            self.write_log(f"OK: zapisano ścieżkę OpenSCAD: {path}")
        except Exception as e:
            self.write_log(f"UWAGA: nie udało się zapisać konfiguracji: {e}")

    def get_portable_openscad_candidates(self):
        """Zwraca typowe lokalne/portable lokalizacje OpenSCAD obok programu."""
        base = BASE_DIR
        return [
            base / "OpenSCAD" / "openscad.exe",
            base / "OpenSCAD" / "openscad.com",
            base / "OpenSCAD" / "OpenSCAD.exe",
            base / "openscad" / "openscad.exe",
            base / "openscad" / "openscad.com",
            base / "openscad_portable" / "openscad.exe",
            base / "openscad_portable" / "openscad.com",
            base / "tools" / "OpenSCAD" / "openscad.exe",
            base / "tools" / "OpenSCAD" / "openscad.com",
        ]

    def detect_portable_openscad(self, save=True, silent=False):
        """Wykrywa OpenSCAD portable w katalogu programu."""
        for candidate in self.get_portable_openscad_candidates():
            if candidate.exists() and candidate.is_file():
                self.apply_detected_openscad_path(candidate, save=save, source="portable")
                if not silent:
                    self.ui.messagebox.showinfo("OpenSCAD portable", f"Wykryto OpenSCAD:\n{candidate}")
                    self.write_log(f"OK: wykryto OpenSCAD portable: {candidate}")
                return str(candidate)

        if not silent:
            self.ui.messagebox.showwarning(
                "Nie znaleziono OpenSCAD portable",
                "Nie znaleziono OpenSCAD w katalogu programu.\n\n"
                "Obsługiwane lokalizacje przykładowe:\n"
                "- CaseLab3D/OpenSCAD/openscad.exe\n"
                "- CaseLab3D/openscad_portable/openscad.exe\n"
                "- CaseLab3D/tools/OpenSCAD/openscad.exe\n\n"
                "Pobierz ZIP ze strony OpenSCAD i rozpakuj go obok CaseLab 3D."
            )
            self.write_log("Nie znaleziono OpenSCAD portable obok programu.")
        return None

    def open_openscad_download_page(self):
        """Otwiera oficjalną stronę pobierania OpenSCAD."""
        try:
            webbrowser.open(OPENSCAD_DOWNLOAD_URL)
            self.write_log(f"Otwieram stronę pobierania OpenSCAD: {OPENSCAD_DOWNLOAD_URL}")
        except Exception as e:
            self.ui.messagebox.showerror("Błąd", f"Nie udało się otworzyć strony:\n{e}")

    def show_openscad_help(self):
        """Pokazuje krótką instrukcję instalacji/portable OpenSCAD."""
        msg = (
            "OpenSCAD jest potrzebny tylko do automatycznego eksportu STL.\n"
            "Sam plik SCAD możesz generować bez OpenSCAD.\n\n"
            "Opcja 1 — instalacja normalna:\n"
            "1. Kliknij „Pobierz OpenSCAD”.\n"
            "2. Pobierz wersję Windows installer.\n"
            "3. Zainstaluj OpenSCAD.\n"
            "4. W CaseLab kliknij „Wskaż OpenSCAD” i wybierz openscad.exe.\n\n"
            "Opcja 2 — portable bez instalacji:\n"
            "1. Pobierz paczkę ZIP z oficjalnej strony OpenSCAD.\n"
            "2. Rozpakuj ją do katalogu programu jako folder OpenSCAD.\n"
            "3. Oczekiwana ścieżka:\n"
            "   CaseLab3D/OpenSCAD/openscad.exe\n"
            "4. Kliknij „Wykryj portable”.\n\n"
            "Oficjalna strona pobierania:\n"
            f"{OPENSCAD_DOWNLOAD_URL}"
        )
        self.ui.messagebox.showinfo("OpenSCAD — instalacja / portable", msg)

    def get_openscad_executable(self):
        """FIX253X: zwraca ścieżkę do OpenSCAD z głównego pola, portable, typowej instalacji lub PATH."""
        found = self.ensure_openscad_path_var(silent=True, save=True)
        if found:
            return str(self.prefer_openscad_cli_path(found))

        raise FileNotFoundError(
            "Nie znaleziono OpenSCAD.\n\n"
            "Możliwości:\n"
            "1. W zakładce Eksport kliknij: Auto.\n"
            "2. Kliknij '...' albo 'Exe' i wskaż openscad.exe.\n"
            "3. Rozpakuj wersję portable do folderu OpenSCAD obok programu.\n"
            "4. Zainstaluj OpenSCAD w Program Files albo dodaj do PATH.\n\n"
            "Przykład portable:\n"
            "CaseLab3D\\OpenSCAD\\openscad.exe"
        )

    def prefer_openscad_cli_path(self, openscad_path):
        """Do eksportu preferuje openscad.com, bo nie uruchamia problematycznego GUI."""
        try:
            p = Path(str(openscad_path))
            if p.name.lower() == "openscad.exe":
                cli = p.with_name("openscad.com")
                if cli.exists() and cli.is_file():
                    return cli
            return p
        except Exception:
            return openscad_path

    def prefer_openscad_gui_path(self, openscad_path):
        """Do recznego otwierania SCAD preferuje graficzne openscad.exe."""
        try:
            p = Path(str(openscad_path))
            if p.name.lower() == "openscad.com":
                gui = p.with_name("openscad.exe")
                if gui.exists() and gui.is_file():
                    return gui
            return p
        except Exception:
            return openscad_path

    def get_openscad_gui_executable(self):
        """Zwraca sciezke do GUI OpenSCAD tylko do przycisku SCAD >."""
        found = self.ensure_openscad_path_var(silent=True, save=True)
        if found:
            return str(self.prefer_openscad_gui_path(found))
        return self.get_openscad_executable()

    def get_openscad_runtime_info(self):
        """Zwraca czytelny status: sciezka, typ instalacji, wersja i backend."""
        info = {
            "ok": False,
            "path": "",
            "kind": "brak",
            "version": "?",
            "backend": "klasyczny",
            "message": "OpenSCAD: brak",
        }
        try:
            found = self.ensure_openscad_path_var(silent=True, save=True)
            if not found:
                return info

            p = Path(found)
            cli_path = Path(str(self.prefer_openscad_cli_path(p)))
            gui_path = Path(str(self.prefer_openscad_gui_path(p)))
            base = BASE_DIR
            kind = "portable" if str(p).lower().startswith(str(base / "openscad").lower()) else "systemowy/PATH"
            version = "?"
            try:
                result = self.scad_process_runner.run(
                    [str(cli_path), "--version"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                version_text = (result.stdout or result.stderr or "").strip()
                if version_text:
                    version = version_text.splitlines()[0].strip()
            except Exception as e:
                version = f"wersja ?: {e}"

            backend = "Manifold" if self.openscad_supports_manifold_backend(str(cli_path)) else "klasyczny"
            info.update({
                "ok": True,
                "path": str(p),
                "cli_path": str(cli_path),
                "gui_path": str(gui_path),
                "kind": kind,
                "version": version,
                "backend": backend,
                "message": f"OpenSCAD: OK ({kind}, {version}, eksport: {cli_path.name}, STL: {backend})",
            })
        except Exception as e:
            info["message"] = f"OpenSCAD: blad statusu - {e}"
        return info

    def refresh_openscad_runtime_status(self, show_popup=False):
        """Odswieza krotki status OpenSCAD w zakladce Eksport."""
        info = self.get_openscad_runtime_info()
        try:
            if hasattr(self, "openscad_runtime_status_var"):
                self.openscad_runtime_status_var.set(info.get("message", "OpenSCAD: ?"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self, "write_log"):
                self.write_log(info.get("message", "OpenSCAD: ?"))
                if info.get("path"):
                    self.write_log(f"OpenSCAD path: {info.get('path')}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if show_popup:
            text = info.get("message", "OpenSCAD: ?")
            if info.get("path"):
                text += "\n\nZapisana sciezka:\n" + info.get("path", "")
            if info.get("cli_path"):
                text += "\n\nEksport CLI:\n" + info.get("cli_path", "")
            if info.get("gui_path"):
                text += "\n\nOtwieranie GUI:\n" + info.get("gui_path", "")
            text += (
                "\n\nJesli okno OpenSCAD pokazuje blad efektow/renderera, "
                "to zwykle problem GUI/OpenGL. Eksport STL w CaseLab uzywa trybu CLI."
            )
            self.ui.messagebox.showinfo("Status OpenSCAD", text)
        return info

    def reset_export_openscad_safe_defaults(self):
        """Ustawia lekkie, stabilne opcje eksportu bez zmiany geometrii projektu."""
        try:
            self.png_preview_mode_var.set("jak tryb eksportu")
            self.png_preview_quality_var.set("szybka 800x600")
            if hasattr(self, "openscad_assembly_f6_quality_var"):
                self.openscad_assembly_f6_quality_var.set("AUTO — tapeta 48")
            self.png_preview_open_var.set(False)
            self.png_preview_viewall_var.set(True)
            self.png_html_auto_var.set(False)
            if hasattr(self, "openscad_img_w_var"):
                self.openscad_img_w_var.set("800")
            if hasattr(self, "openscad_img_h_var"):
                self.openscad_img_h_var.set("600")
            if hasattr(self, "openscad_camera_distance_var"):
                self.openscad_camera_distance_var.set("260")
            try:
                self.ensure_openscad_path_var(silent=True, save=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.save_app_config()
            self.refresh_openscad_runtime_status(show_popup=False)
            self.refresh_export_diagnostics()
            self.write_log("OK: zresetowano lekkie ustawienia eksportu/OpenSCAD.")
            self.ui.messagebox.showinfo(
                "Reset eksportu",
                "Ustawiono lekkie i stabilne opcje:\n"
                "- PNG szybka 800x600\n"
                "- bez automatycznego otwierania PNG\n"
                "- dopasuj caly model\n"
                "- zachowana aktualna sciezka OpenSCAD"
            )
        except Exception as e:
            try:
                self.log_exception("reset_export_openscad_safe_defaults", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.ui.messagebox.showerror("Reset eksportu", str(e))

    def get_openscad_config_path(self):
        """FIX278W78: konfiguracja OpenSCAD w osobnym katalogu OpenSCAD."""
        try:
            self.fs.ensure_dir(OPENSCAD_DIR, parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return OPENSCAD_DIR / "openscad_config.json"

    def get_openscad_config_backup_path(self):
        """Kopia ostatniej poprawnej konfiguracji OpenSCAD."""
        return OPENSCAD_DIR / "openscad_config.backup.json"

    def _preserve_broken_openscad_config(self, path, role="main"):
        """Zachowuje uszkodzony plik konfiguracji do diagnostyki."""
        try:
            path = Path(path)
            if not path.exists():
                return None
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            target = path.with_name(f"openscad_config.uszkodzony_{role}_{stamp}.json")
            self.fs.replace(str(path), str(target))
            return target
        except Exception:
            return None

    def _read_valid_openscad_config(self, path):
        """Wczytuje wyłącznie poprawny słownik JSON konfiguracji OpenSCAD."""
        path = Path(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Konfiguracja OpenSCAD nie jest obiektem JSON.")
        return data

    def load_openscad_config_data(self):
        """Wczytuje konfigurację OpenSCAD z automatycznym odzyskaniem backupu."""
        cfg = self.get_openscad_config_path()
        backup = self.get_openscad_config_backup_path()

        if cfg.exists():
            try:
                return self._read_valid_openscad_config(cfg)
            except Exception as exc:
                self._preserve_broken_openscad_config(cfg, "main")
                try:
                    data = self._read_valid_openscad_config(backup)
                    self._atomic_write_text_file(cfg, json.dumps(data, ensure_ascii=False, indent=2))
                    if hasattr(self, "write_log"):
                        self.write_log(f"Odzyskano konfigurację OpenSCAD z backupu po błędzie: {exc}")
                    return data
                except Exception:
                    if backup.exists():
                        self._preserve_broken_openscad_config(backup, "backup")
                    return {}

        if backup.exists():
            try:
                data = self._read_valid_openscad_config(backup)
                self._atomic_write_text_file(cfg, json.dumps(data, ensure_ascii=False, indent=2))
                if hasattr(self, "write_log"):
                    self.write_log("Odtworzono brakującą konfigurację OpenSCAD z backupu.")
                return data
            except Exception:
                self._preserve_broken_openscad_config(backup, "backup")
        return {}

    def get_default_openscad_candidates(self):
        """FIX253X: typowe lokalizacje OpenSCAD w Windows + portable + PATH.

        Zwraca listę kandydatów bez sprawdzania istnienia. Dzięki temu ta sama
        logika działa w audycie, przycisku Auto/Szukaj i przy eksporcie STL/PNG.
        """
        base = BASE_DIR
        home = Path.home()
        env_dirs = []
        for env_key in ["ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA", "ChocolateyInstall", "SCOOP"]:
            val = os.environ.get(env_key, "")
            if val:
                env_dirs.append(Path(val))

        candidates = [
            # portable obok programu
            base / "OpenSCAD" / "openscad.exe",
            base / "OpenSCAD" / "openscad.com",
            base / "openscad" / "openscad.exe",
            base / "openscad_portable" / "openscad.exe",
            base / "tools" / "OpenSCAD" / "openscad.exe",

            # typowa instalacja Windows
            Path(r"C:\Program Files\OpenSCAD\openscad.exe"),
            Path(r"C:\Program Files\OpenSCAD\openscad.com"),
            Path(r"C:\Program Files (x86)\OpenSCAD\openscad.exe"),
            Path(r"C:\Program Files (x86)\OpenSCAD\openscad.com"),
            home / r"AppData\Local\Programs\OpenSCAD\openscad.exe",
            home / r"AppData\Local\Microsoft\WinGet\Packages\OpenSCAD.OpenSCAD_Microsoft.Winget.Source_8wekyb3d8bbwe\openscad.exe",
            home / r"scoop\apps\openscad\current\openscad.exe",
            Path(r"C:\ProgramData\chocolatey\bin\openscad.exe"),
        ]

        # Lokalizacje z env. Wiele instalatorów trzyma OpenSCAD bezpośrednio
        # w Program Files/OpenSCAD, ale winget/scoop/choco potrafią użyć innych baz.
        for d in env_dirs:
            candidates.extend([
                d / "OpenSCAD" / "openscad.exe",
                d / "OpenSCAD" / "openscad.com",
                d / "Programs" / "OpenSCAD" / "openscad.exe",
                d / "apps" / "openscad" / "current" / "openscad.exe",
                d / "bin" / "openscad.exe",
            ])

        # PATH — shutil.which zwraca konkretną ścieżkę, jeżeli openscad jest w PATH.
        for name in ["openscad", "openscad.exe", "openscad.com"]:
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))

        # Usunięcie duplikatów przy zachowaniu kolejności.
        result = []
        seen = set()
        for c in candidates:
            try:
                key = str(c).lower()
                if key not in seen:
                    seen.add(key)
                    result.append(c)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return result

    def _resolve_openscad_candidate(self, value):
        """FIX253X: akceptuje plik exe/com albo katalog instalacji OpenSCAD."""
        try:
            raw = str(value or "").strip().strip('"')
            if not raw:
                return None
            p = Path(raw)
            if p.exists() and p.is_dir():
                for name in ["openscad.exe", "OpenSCAD.exe", "openscad.com"]:
                    candidate = p / name
                    if candidate.exists() and candidate.is_file():
                        return candidate
                return None
            if p.exists() and p.is_file():
                if p.name.lower() in ["openscad.exe", "openscad.com"] or "openscad" in p.name.lower():
                    return p
        except Exception:
            return None
        return None

    def apply_detected_openscad_path(self, exe_path, save=True, source="auto"):
        """FIX253X: zapisuje wykryty OpenSCAD w obu używanych konfiguracjach."""
        p = self._resolve_openscad_candidate(exe_path)
        if not p:
            return None
        try:
            self.openscad_path_var.set(str(p))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.save_openscad_exe_path(p)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if save:
            try:
                self.save_app_config()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            # R9.12: metoda nazywa się update_top_status_bar (log z Windows).
            self.update_top_status_bar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return str(p)

    def ensure_openscad_path_var(self, silent=True, save=True):
        """FIX253X: jeżeli pole OpenSCAD jest puste/stare, spróbuj znaleźć poprawną ścieżkę.

        To usuwa sytuację, w której OpenSCAD był zapisany w OpenSCAD/openscad_config.json
        albo dostępny w PATH, ale audyt nadal widział puste pole openscad_path_var.
        """
        try:
            current = self.openscad_path_var.get().strip() if hasattr(self, "openscad_path_var") else ""
            resolved = self._resolve_openscad_candidate(current)
            if resolved:
                return self.apply_detected_openscad_path(resolved, save=save, source="current")

            # Stara osobna konfiguracja z wcześniejszych FIX22x.
            try:
                data = self.load_openscad_config_data()
                if data:
                    resolved = self._resolve_openscad_candidate(data.get("openscad_exe", ""))
                    if resolved:
                        found = self.apply_detected_openscad_path(resolved, save=save, source="legacy_config")
                        if found and not silent and hasattr(self, "write_log"):
                            self.write_log(f"OK: użyto zapisanej ścieżki OpenSCAD: {found}")
                        return found
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            for candidate in self.get_default_openscad_candidates():
                resolved = self._resolve_openscad_candidate(candidate)
                if resolved:
                    found = self.apply_detected_openscad_path(resolved, save=save, source="auto")
                    if found and not silent and hasattr(self, "write_log"):
                        self.write_log(f"OK: automatycznie wykryto OpenSCAD: {found}")
                    return found
        except Exception as e:
            try:
                self.log_exception("ensure_openscad_path_var", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def load_openscad_exe_path(self):
        """FIX221: wczytuje zapisaną ścieżkę OpenSCAD albo wykrywa typową."""
        try:
            data = self.load_openscad_config_data()
            if data:
                exe = Path(str(data.get("openscad_exe", "")).strip())
                if exe.exists():
                    return exe
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        detected = self.detect_openscad_exe_path(silent=True)
        return detected

    def save_openscad_exe_path(self, exe_path):
        """FIX221: zapisuje ścieżkę openscad.exe do konfiguracji."""
        try:
            cfg = self.get_openscad_config_path()
            payload = {
                "openscad_exe": str(exe_path),
                "_app_version": APP_VERSION,
                "_app_version_label": APP_VERSION_LABEL,
            }
            backup = self.get_openscad_config_backup_path()
            if cfg.exists():
                try:
                    previous = self._read_valid_openscad_config(cfg)
                    self._atomic_write_text_file(
                        backup,
                        json.dumps(previous, ensure_ascii=False, indent=2),
                    )
                except Exception:
                    # Uszkodzony plik główny nie może zastąpić poprawnego backupu.
                    pass
            self._atomic_write_text_file(
                cfg,
                json.dumps(payload, ensure_ascii=False, indent=2),
            )
            return True
        except Exception as e:
            try:
                self.log_exception("save_openscad_exe_path", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False

    def detect_openscad_exe_path(self, silent=False):
        """FIX253X: wykrywa OpenSCAD i zapisuje do głównej konfiguracji programu."""
        try:
            found = self.ensure_openscad_path_var(silent=True, save=True)
            if found:
                if not silent:
                    try:
                        self.ui.messagebox.showinfo("OpenSCAD wykryty", f"Znaleziono OpenSCAD:\n{found}")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    if hasattr(self, "write_log"):
                        self.write_log(f"OK: wykryto OpenSCAD: {found}")
                    try:
                        self.refresh_export_diagnostics()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return Path(found)

            if not silent:
                try:
                    self.ui.messagebox.showwarning(
                        "Nie znaleziono OpenSCAD",
                        "Nie znaleziono openscad.exe w typowych lokalizacjach, portable ani w PATH.\n\n"
                        "Możesz:\n"
                        "- kliknąć '...' albo 'Exe' i wskazać openscad.exe,\n"
                        "- rozpakować OpenSCAD ZIP do folderu OpenSCAD obok programu,\n"
                        "- zainstalować OpenSCAD normalnie w Program Files."
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if hasattr(self, "write_log"):
                    self.write_log("Nie wykryto OpenSCAD w typowych lokalizacjach, portable ani w PATH.")
                try:
                    self.refresh_export_diagnostics()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None
        except Exception as e:
            try:
                self.log_exception("detect_openscad_exe_path", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    def get_latest_scad_file_for_png_bat(self):
        """FIX226B: wybiera właściwy SCAD do renderu PNG.

        Priorytet:
        1. główny obudowa_v02.scad,
        2. najnowszy SCAD niebędący przykładem / testem,
        3. dowolny najnowszy SCAD.
        """
        try:
            out_dir = self.get_output_dir_safe()
        except Exception:
            try:
                out_dir = self.get_output_dir()
            except Exception:
                out_dir = BASE_DIR / "output"

        try:
            self.fs.ensure_dir(out_dir, parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        preferred = out_dir / "obudowa_v02.scad"
        if preferred.exists():
            return preferred

        try:
            scads = sorted(out_dir.glob("*.scad"), key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            scads = []

        if not scads:
            return None

        skip_tokens = [
            "_przyklad",
            "przyklad",
            "example",
            "test_",
            "display_clamp",
            "_FIX",
        ]

        for p in scads:
            name = p.name.lower()
            if not any(token.lower() in name for token in skip_tokens):
                return p

        return scads[0]

    def create_openscad_png_bat(self):
        """FIX231: tworzy BAT pojedynczego PNG odporny na nawiasy w ścieżkach Windows."""
        try:
            self.fs.ensure_dir(self.get_output_dir_safe(), parents=True, exist_ok=True)
            scad_path = self.get_latest_scad_file_for_png_bat()
            if scad_path is None:
                try:
                    self.ui.messagebox.showwarning(
                        "Brak pliku SCAD",
                        "Nie znaleziono pliku .scad w katalogu output. Najpierw wygeneruj projekt/SCAD."
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if hasattr(self, "write_log"):
                    self.write_log("FIX236C: nie utworzono BAT PNG — brak pliku SCAD.")
                return None

            out_dir = self.get_output_dir_safe()
            png_name = scad_path.stem + "_openscad_preview.png"
            bat_path = out_dir / "render_latest_scad_to_png.bat"
            settings = self.get_openscad_render_settings()
            exe_path = self.load_openscad_exe_path() or Path(r"C:\Program Files\OpenSCAD\openscad.exe")
            exe_path = self.prefer_openscad_cli_path(exe_path)

            bat_lines = [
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
            self.fs.store_text(bat_path, "\r\n".join(bat_lines) + "\r\n", encoding="utf-8")

            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: utworzono BAT PNG odporny na Program Files (x86): {bat_path}")

            try:
                self.ui.messagebox.showinfo(
                    "Utworzono BAT",
                    f"Utworzono plik:\n{bat_path}\n\nUruchom go ręcznie, żeby wyrenderować PNG z OpenSCAD."
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            return bat_path
        except Exception as e:
            try:
                self.log_exception("create_openscad_png_bat", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd BAT OpenSCAD", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    def create_openscad_png_viewset_bat(self):
        """FIX231: BAT odporny na nawiasy w ścieżce Program Files (x86)."""
        try:
            scad_path = self.get_latest_scad_file_for_png_bat()
            if scad_path is None:
                try:
                    self.ui.messagebox.showwarning("Brak SCAD", "Nie znaleziono pliku SCAD w katalogu output.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return

            out_dir = self.get_output_dir_safe()
            bat_path = out_dir / "render_latest_scad_png_viewset.bat"
            settings = self.get_openscad_render_settings()
            cam_dist = settings["camera_distance"]

            exe_path = self.load_openscad_exe_path() or Path(r"C:\Program Files\OpenSCAD\openscad.exe")
            exe_path = self.prefer_openscad_cli_path(exe_path)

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

            self.fs.store_text(bat_path, "\r\n".join(bat_lines) + "\r\n", encoding="utf-8")

            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: utworzono BAT widoków PNG odporny na Program Files (x86): {bat_path}")

            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                self.ui.messagebox.showinfo("BAT widoków PNG", f"Utworzono plik:\n{bat_path}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        except Exception as e:
            try:
                self.log_exception("create_openscad_png_viewset_bat", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd BAT widoków PNG", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def create_openscad_stl_bat(self, show_messages=True):
        """FIX231: tworzy osobny BAT eksportu STL z najnowszego SCAD.

        Nie zmienia geometrii. BAT uruchamia OpenSCAD przez zmienne w cudzysłowach,
        więc działa także przy ścieżkach typu Program Files (x86).
        """
        try:
            self.fs.ensure_dir(self.get_output_dir_safe(), parents=True, exist_ok=True)
            scad_path = self.get_latest_scad_file_for_png_bat()
            if scad_path is None:
                # FIX250R: Start BAT STL ma być odporny na pusty output.
                # Jeśli nie ma SCAD, generujemy aktualny SCAD automatycznie.
                try:
                    scad_path = self.generate_scad_file()
                except Exception:
                    scad_path = None

            if scad_path is None:
                if show_messages:
                    try:
                        self.ui.messagebox.showwarning("Brak SCAD", "Nie udało się znaleźć ani wygenerować pliku SCAD w katalogu output.")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if hasattr(self, "write_log"):
                    self.write_log("FIX250R: nie utworzono BAT STL — brak pliku SCAD.")
                return None

            out_dir = self.get_output_dir_safe()
            bat_path = out_dir / "render_latest_scad_to_stl.bat"
            stl_name = scad_path.stem + ".stl"
            exe_path = self.load_openscad_exe_path() or Path(r"C:\Program Files\OpenSCAD\openscad.exe")
            exe_path = self.prefer_openscad_cli_path(exe_path)

            bat_lines = [
                "@echo off",
                "setlocal EnableExtensions",
                "chcp 65001 >nul",
                "cd /d %~dp0",
                "set LOG_FILE=openscad_stl_render_log.txt",
                f"set \"OPENSCAD_EXE={exe_path}\"",
                f"set \"SCAD_FILE={scad_path.name}\"",
                f"set \"STL_FILE={stl_name}\"",
                "echo CWD=%CD% > %LOG_FILE%",
                "echo CaseLab 3D FIX238 - eksport STL OpenSCAD >> %LOG_FILE%",
                "echo SCAD=%SCAD_FILE% >> %LOG_FILE%",
                "echo STL=%STL_FILE% >> %LOG_FILE%",
                "echo OPENSCAD=%OPENSCAD_EXE% >> %LOG_FILE%",
                "echo Start: %DATE% %TIME% >> %LOG_FILE%",
                "echo. >> %LOG_FILE%",
                "echo CaseLab 3D - eksport STL",
                "echo Katalog: %CD%",
                "echo SCAD: %SCAD_FILE%",
                "echo STL : %STL_FILE%",
                "echo LOG : %LOG_FILE%",
                "",
                "if not exist \"%OPENSCAD_EXE%\" goto NO_OPENSCAD",
                "if not exist \"%SCAD_FILE%\" goto NO_SCAD",
                "",
                "echo OpenSCAD OK: %OPENSCAD_EXE%",
                "echo SCAD OK: %SCAD_FILE%",
                "echo Czyszczenie nieaktualnych PNG/HTML viewset przed STL...",
                "set \"SCAD_STEM=%SCAD_FILE:~0,-5%\"",
                "del /q \"openscad_viewset_gallery.html\" 2>nul",
                "for %%V in (iso front back top right left) do del /q \"%SCAD_STEM%_%%V.png\" 2>nul",
                "echo STATUS: PNG_VIEWSET_INVALIDATED_BEFORE_STL >> %LOG_FILE%",
                "echo STATUS: START_OPENSCAD_STL >> %LOG_FILE%",
                "echo Render STL moze trwac dluzej niz PNG. Czekaj na linie OK albo BLAD w tym oknie.",
                "echo OpenSCAD STL startuje...",
                "\"%OPENSCAD_EXE%\" -o \"%STL_FILE%\" \"%SCAD_FILE%\" >> %LOG_FILE% 2>>&1",
                "set \"OPENSCAD_EXIT=%ERRORLEVEL%\"",
                "echo STATUS: OPENSCAD_EXIT=%OPENSCAD_EXIT% >> %LOG_FILE%",
                "echo.",
                "echo OpenSCAD zakonczyl prace. Kod wyjscia: %OPENSCAD_EXIT%",
                "if not \"%OPENSCAD_EXIT%\"==\"0\" echo BLAD: OpenSCAD zwrocil kod %OPENSCAD_EXIT%",
                "if not \"%OPENSCAD_EXIT%\"==\"0\" echo BLAD eksportu STL - kod %OPENSCAD_EXIT% >> %LOG_FILE%",
                "if exist \"%STL_FILE%\" echo OK: %STL_FILE%",
                "if exist \"%STL_FILE%\" echo OK: %STL_FILE% >> %LOG_FILE%",
                "if not exist \"%STL_FILE%\" echo BLAD: nie powstal plik STL: %STL_FILE%",
                "if not exist \"%STL_FILE%\" echo BRAK STL: %STL_FILE% >> %LOG_FILE%",
                "for %%A in (\"%STL_FILE%\") do if exist \"%STL_FILE%\" echo Rozmiar STL: %%~zA bajtow",
                "for %%A in (\"%STL_FILE%\") do if exist \"%STL_FILE%\" echo Rozmiar STL: %%~zA bajtow >> %LOG_FILE%",
                "echo STATUS: KONIEC_STL >> %LOG_FILE%",
                "echo Koniec: %DATE% %TIME% >> %LOG_FILE%",
                "echo.",
                "echo Wynik zapisany w logu:",
                "echo %LOG_FILE%",
                "pause",
                "if exist \"%STL_FILE%\" exit /b 0",
                "exit /b 3",                "",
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
            self.fs.store_text(bat_path, "\r\n".join(bat_lines) + "\r\n", encoding="utf-8")

            if hasattr(self, "write_log"):
                self.write_log(f"FIX238F: utworzono BAT STL odporny na Program Files (x86): {bat_path}")

            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if show_messages:
                try:
                    self.ui.messagebox.showinfo("BAT STL", f"Utworzono plik:\n{bat_path}\n\nUruchom Start BAT STL, żeby wygenerować STL z najnowszego SCAD.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return bat_path
        except Exception as e:
            try:
                self.log_exception("create_openscad_stl_bat", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if show_messages:
                try:
                    self.ui.messagebox.showerror("Błąd BAT STL", str(e))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    def get_openscad_stl_render_log_path(self):
        """FIX231: ścieżka logu eksportu STL przez BAT."""
        try:
            out_dir = self.get_output_dir_safe()
        except Exception:
            out_dir = BASE_DIR / "output"
        return out_dir / "openscad_stl_render_log.txt"

    def get_openscad_stl_render_log_tail(self, max_lines=20):
        """FIX231: ostatnie linie logu STL."""
        try:
            p = self.get_openscad_stl_render_log_path()
            if not p.exists():
                return "brak logu STL"
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join(lines[-max_lines:])
        except Exception as e:
            return f"Błąd odczytu logu STL: {e}"

    def get_stl_export_check_text(self):
        """FIX231: zwraca tekst kontroli eksportu STL."""
        try:
            out_dir = self.get_output_dir_safe()
            scad_path = self.get_latest_scad_file_for_png_bat()
            stl_files = sorted(out_dir.glob("*.stl"), key=lambda p: p.stat().st_mtime, reverse=True)
            stl_bat = out_dir / "render_latest_scad_to_stl.bat"
            stl_log = self.get_openscad_stl_render_log_path()
            lines = []
            lines.append("Kontrola eksportu STL OpenSCAD")
            lines.append("--------------------------------")
            if scad_path is None:
                lines.append("Brak pliku SCAD w katalogu output.")
                lines.append("Najpierw wygeneruj SCAD, potem użyj Start BAT STL.")
                return "\n".join(lines)

            expected_stl = out_dir / f"{scad_path.stem}.stl"
            lines.append(f"SCAD: {scad_path.name}")
            lines.append(f"Oczekiwany STL: {expected_stl.name}")
            lines.append(f"BAT STL: {'jest' if stl_bat.exists() else 'brak'} — {stl_bat.name}")
            lines.append(f"Log STL: {'jest' if stl_log.exists() else 'brak'} — {stl_log.name}")

            stl_log_text = ""
            if stl_log.exists():
                try:
                    stl_log_text = stl_log.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    stl_log_text = ""

            if stl_log_text:
                stl_done = ("STATUS: KONIEC_STL" in stl_log_text or "OK:" in stl_log_text or "BRAK STL:" in stl_log_text or "BLAD eksportu STL" in stl_log_text)
                stl_started = ("STATUS: START_OPENSCAD_STL" in stl_log_text or "Start:" in stl_log_text)
                if stl_done:
                    lines.append("Status procesu STL: zakończony — sprawdź wynik poniżej.")
                elif stl_started:
                    lines.append("Status procesu STL: prawdopodobnie trwa albo okno BAT zostało przerwane przed końcem.")
                    lines.append("Uwaga: STL może liczyć się znacznie dłużej niż PNG. Poczekaj na linie OK / BRAK STL / BLAD w oknie BAT.")

            if expected_stl.exists():
                try:
                    size_kb = expected_stl.stat().st_size / 1024
                except Exception:
                    size_kb = 0
                if size_kb > 0:
                    lines.append(f"Wynik STL: OK — {expected_stl.name} ({size_kb:.1f} kB)")
                else:
                    lines.append(f"Wynik STL: PUSTY — {expected_stl.name}")
            else:
                lines.append("Wynik STL: brak oczekiwanego pliku STL")
                if stl_log_text and ("STATUS: START_OPENSCAD_STL" in stl_log_text or "Start:" in stl_log_text) and not ("STATUS: KONIEC_STL" in stl_log_text or "OK:" in stl_log_text or "BRAK STL:" in stl_log_text or "BLAD eksportu STL" in stl_log_text):
                    lines.append("Co dalej: jeśli okno BAT nadal pracuje — poczekaj. Jeśli okno stoi długo bez nowych linii, wklej cały log STL.")
                elif stl_bat.exists():
                    lines.append("Co dalej: użyj przycisku Start BAT STL, aby wygenerować STL.")
                else:
                    lines.append("Co dalej: odśwież diagnostykę — program powinien odtworzyć BAT STL automatycznie.")

            if stl_files:
                lines.append("Najnowsze pliki STL:")
                for p in stl_files[:5]:
                    try:
                        lines.append(f"  - {p.name} ({p.stat().st_size / 1024:.1f} kB)")
                    except Exception:
                        lines.append(f"  - {p.name}")
            else:
                lines.append("STL w output: 0 plików")
            return "\n".join(lines)
        except Exception as e:
            return f"Błąd kontroli STL: {e}"

    def create_openscad_viewset_html(self, show_messages=True):
        """FIX231: tworzy prostą galerię HTML dla widoków PNG z OpenSCAD."""
        try:
            self.fs.ensure_dir(self.get_output_dir_safe(), parents=True, exist_ok=True)

            scad_path = self.get_latest_scad_file_for_png_bat()
            preferred = []
            if scad_path is not None:
                for suffix in ["iso", "front", "back", "top", "right", "left"]:
                    p = self.get_output_dir_safe() / f"{scad_path.stem}_{suffix}.png"
                    if p.exists():
                        preferred.append((suffix, p))

            # FIX231: nie używamy fallbacku „wszystkie PNG z output”, bo mieszał stare
            # obrazki z kolejnego generowania STL/SCAD. Galeria OpenSCAD viewset ma
            # pokazywać wyłącznie 6 widoków dla aktywnego SCAD.
            if not preferred:
                if show_messages:
                    try:
                        self.ui.messagebox.showwarning(
                            "Brak PNG",
                            "Nie znaleziono plików PNG w katalogu output. Najpierw uruchom BAT widoków PNG."
                        )
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if hasattr(self, "write_log"):
                    self.write_log("FIX236C: nie utworzono HTML — brak PNG galerii.")
                return None

            html_path = self.get_output_dir_safe() / "openscad_viewset_gallery.html"

            def esc(s):
                return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

            cards = []
            for label, p in preferred:
                cards.append(
                    "<section class='card'>\\n"
                    f"  <h2>{esc(label)}</h2>\\n"
                    f"  <a href='{esc(p.name)}' target='_blank'><img src='{esc(p.name)}' alt='{esc(label)}'></a>\\n"
                    f"  <p>{esc(p.name)}</p>\\n"
                    "</section>"
                )

            html_lines = [
                "<!doctype html>",
                "<html lang='pl'>",
                "<head>",
                "<meta charset='utf-8'>",
                "<title>CaseLab 3D - OpenSCAD viewset</title>",
                "<style>",
                "body { font-family: Segoe UI, Arial, sans-serif; margin: 24px; background: #f4f4f4; color: #222; }",
                "h1 { margin: 0 0 8px 0; }",
                ".meta { margin-bottom: 20px; color: #555; font-size: 14px; }",
                ".grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 18px; }",
                ".card { background: white; border: 1px solid #d0d0d0; border-radius: 8px; padding: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }",
                ".card h2 { margin: 0 0 10px 0; font-size: 18px; }",
                ".card img { width: 100%; height: auto; border: 1px solid #ddd; background: #fff; }",
                ".card p { font-size: 12px; color: #555; word-break: break-all; }",
                "</style>",
                "</head>",
                "<body>",
                "<h1>CaseLab 3D - OpenSCAD viewset</h1>",
                "<div class='meta'>",
                f"Wersja: {esc(APP_VERSION_LABEL)}<br>",
                f"Katalog: {esc(self.get_output_dir_safe())}<br>",
                f"Źródło SCAD: {esc(scad_path.name if scad_path else 'brak / lista PNG')}",
                "</div>",
                "<div class='grid'>",
                "\\n".join(cards),
                "</div>",
                "</body>",
                "</html>",
            ]
            self.fs.store_text(html_path, "\\n".join(html_lines), encoding="utf-8")

            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: utworzono galerię HTML OpenSCAD: {html_path}")

            try:
                self.ui.messagebox.showinfo(
                    "Utworzono galerię HTML",
                    f"Utworzono plik:\\n{html_path}\\n\\nMożesz otworzyć go w przeglądarce."
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            return html_path
        except Exception as e:
            try:
                self.log_exception("create_openscad_viewset_html", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if show_messages:
                try:
                    self.ui.messagebox.showerror("Błąd galerii HTML", str(e))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    def open_openscad_viewset_html(self):
        """FIX231: otwiera galerię HTML widoków OpenSCAD, jeśli istnieje."""
        try:
            html_path = self.get_output_dir_safe() / "openscad_viewset_gallery.html"
            if not html_path.exists():
                html_path = self.create_openscad_viewset_html()
            if html_path and html_path.exists():
                try:
                    os.startfile(str(html_path))
                except Exception:
                    import webbrowser
                    webbrowser.open(html_path.as_uri())
                if hasattr(self, "write_log"):
                    self.write_log(f"FIX236C: otwarto galerię HTML: {html_path}")
        except Exception as e:
            try:
                self.log_exception("open_openscad_viewset_html", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd otwarcia HTML", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def open_output_folder(self):
        """FIX231: otwiera katalog output."""
        try:
            self.fs.ensure_dir(self.get_output_dir_safe(), parents=True, exist_ok=True)
            try:
                os.startfile(str(self.get_output_dir_safe()))
            except Exception:
                import webbrowser
                webbrowser.open(self.get_output_dir_safe().as_uri())
            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: otwarto katalog output: {self.get_output_dir_safe()}")
        except Exception as e:
            try:
                self.log_exception("open_output_folder", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd otwarcia output", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def open_path_with_system(self, path, title="Plik"):
        """FIX231: otwiera plik lub folder w domyślnej aplikacji systemu.

        Wspólna funkcja dla STL, PNG, HTML, logów i katalogu output.
        """
        try:
            p = Path(path)
            if not p.exists():
                try:
                    self.ui.messagebox.showwarning(title, f"Nie znaleziono:\n{p}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return False
            try:
                os.startfile(str(p))
            except Exception:
                try:
                    if sys.platform == "darwin":
                        subprocess.Popen(["open", str(p)])
                    else:
                        subprocess.Popen(["xdg-open", str(p)])
                except Exception:
                    webbrowser.open(p.as_uri())
            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: otwarto {title}: {p}")
            return True
        except Exception as e:
            try:
                self.log_exception("open_path_with_system", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror(f"Błąd otwierania: {title}", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False

    def reveal_path_in_explorer(self, path, title="Plik"):
        """FIX231: pokazuje plik w Eksploratorze, jeśli system to obsługuje."""
        try:
            p = Path(path)
            if not p.exists():
                try:
                    self.ui.messagebox.showwarning(title, f"Nie znaleziono:\n{p}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return False
            if sys.platform.startswith("win"):
                subprocess.Popen(["explorer", "/select,", str(p)])
            else:
                self.open_path_with_system(p.parent, "Folder pliku")
            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: pokazano w folderze: {p}")
            return True
        except Exception as e:
            try:
                self.log_exception("reveal_path_in_explorer", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror(f"Błąd pokazania: {title}", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False

    def get_latest_output_file(self, pattern):
        """FIX231: zwraca najnowszy plik z output według maski, np. *.stl."""
        try:
            out_dir = self.get_output_dir_safe()
            files = [p for p in out_dir.glob(pattern) if p.is_file()]
            if not files:
                return None
            return max(files, key=lambda p: p.stat().st_mtime)
        except Exception:
            return None

    def open_latest_stl_file(self):
        """FIX231: otwiera najnowszy STL w domyślnej aplikacji systemu."""
        p = self.get_latest_output_file("*.stl")
        if p is None:
            try:
                self.ui.messagebox.showwarning("Brak STL", "Nie znaleziono plików STL w katalogu output. Najpierw użyj Start BAT STL albo Generuj STL.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
        self.open_path_with_system(p, "Najnowszy STL")

    def reveal_latest_stl_file(self):
        """FIX231: zaznacza najnowszy STL w folderze output."""
        p = self.get_latest_output_file("*.stl")
        if p is None:
            try:
                self.ui.messagebox.showwarning("Brak STL", "Nie znaleziono plików STL w katalogu output.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
        self.reveal_path_in_explorer(p, "Najnowszy STL")

    def open_latest_png_file(self):
        """FIX231: otwiera najnowszy PNG z output."""
        p = self.get_latest_output_file("*.png")
        if p is None:
            try:
                self.ui.messagebox.showwarning("Brak PNG", "Nie znaleziono plików PNG w katalogu output. Najpierw użyj Start 6 widoków.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return
        self.open_path_with_system(p, "Najnowszy PNG")

    def open_stl_render_log(self):
        """FIX231: otwiera log eksportu STL."""
        self.open_path_with_system(self.get_openscad_stl_render_log_path(), "Log STL")

    def open_png_viewset_log(self):
        """FIX231: otwiera log renderu 6 widoków PNG."""
        self.open_path_with_system(self.get_openscad_render_log_path(viewset=True), "Log PNG 6 widoków")

    def open_bat_start_log(self):
        """FIX231: otwiera log ostatniego uruchomienia BAT."""
        self.open_path_with_system(self.get_output_dir_safe() / "openscad_bat_start_log.txt", "Log startu BAT")

    def cleanup_output_generated_files(self):
        """FIX231: czyści wygenerowane PNG/STL/logi/BAT/HTML z potwierdzeniem.

        Nie usuwa plików SCAD, JSON projektu ani szablonów. To celowo bezpieczny
        zakres porządkowania katalogu output.
        """
        try:
            out_dir = self.get_output_dir_safe()
            patterns = [
                "*.png",
                "*.stl",
                "openscad_*_log.txt",
                "openscad_bat_start_log.txt",
                "render_latest_scad_to_png.bat",
                "render_latest_scad_png_viewset.bat",
                "render_latest_scad_to_stl.bat",
                "openscad_viewset_gallery.html",
            ]
            files = []
            for pat in patterns:
                files.extend([p for p in out_dir.glob(pat) if p.is_file()])
            files = sorted(set(files), key=lambda p: p.name.lower())
            if not files:
                try:
                    self.ui.messagebox.showinfo("Czyszczenie output", "Nie ma wygenerowanych PNG/STL/logów/BAT/HTML do usunięcia.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return
            preview = "\n".join(f"- {p.name}" for p in files[:18])
            if len(files) > 18:
                preview += f"\n... oraz {len(files) - 18} kolejnych plików"
            ok = self.ui.messagebox.askyesno(
                "Wyczyścić wygenerowane pliki?",
                "Zostaną usunięte tylko pliki wynikowe z output:\n"
                "PNG, STL, logi OpenSCAD, BAT OpenSCAD i galeria HTML.\n\n"
                "Pliki SCAD zostają.\n\n"
                f"Do usunięcia: {len(files)} plików\n\n{preview}\n\nKontynuować?"
            )
            if not ok:
                return
            removed = 0
            errors = []
            for p in files:
                try:
                    self.fs.delete_path(p)
                    removed += 1
                except Exception as e:
                    errors.append(f"{p.name}: {e}")
            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: wyczyszczono output, usunięto {removed} plików.")
            try:
                self.ensure_openscad_helper_files_silent()
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if errors:
                self.ui.messagebox.showwarning("Czyszczenie częściowe", f"Usunięto {removed} plików. Błędy:\n" + "\n".join(errors[:10]))
            else:
                self.ui.messagebox.showinfo("Czyszczenie output", f"Usunięto {removed} plików wynikowych. BAT-y pomocnicze zostaną odtworzone przez diagnostykę.")
        except Exception as e:
            try:
                self.log_exception("cleanup_output_generated_files", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd czyszczenia output", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def launch_output_bat(self, bat_name):
        """FIX231: uruchamia BAT bez START; okno zostaje otwarte."""
        try:
            out_dir = self.get_output_dir_safe()
        except Exception:
            try:
                out_dir = self.get_output_dir()
            except Exception:
                out_dir = BASE_DIR / "output"

        bat_path = out_dir / bat_name

        try:
            if bat_name == "render_latest_scad_png_viewset.bat":
                self.create_openscad_png_viewset_bat()
            elif bat_name == "render_latest_scad_to_png.bat":
                self.create_openscad_png_bat()
            elif bat_name == "render_latest_scad_to_stl.bat":
                self.create_openscad_stl_bat(show_messages=False)

            if not bat_path.exists():
                try:
                    self.ui.messagebox.showwarning("Brak BAT", f"Nie znaleziono pliku:\n{bat_path}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return

            start_log = out_dir / "openscad_bat_start_log.txt"
            try:
                self.fs.store_text(start_log, "FIX237L BAT START\n"
                    f"BAT={bat_path}\n"
                    f"CWD={out_dir}\n"
                    f"CMD=cmd.exe /k \"{bat_path}\"\n", encoding="utf-8")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # FIX231: przed renderem PNG/STL czyścimy nieaktualne widoki PNG i HTML,
            # żeby podgląd nie mieszał obrazków z poprzedniego modelu.
            try:
                if bat_name == "render_latest_scad_png_viewset.bat":
                    self.cleanup_openscad_viewset_png_outputs("start nowego renderu PNG")
                elif bat_name == "render_latest_scad_to_stl.bat":
                    self.cleanup_openscad_viewset_png_outputs("start eksportu STL")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            subprocess.Popen(
                ["cmd.exe", "/k", str(bat_path)],
                cwd=str(out_dir),
                shell=False
            )

            if hasattr(self, "write_log"):
                self.write_log(f"FIX236C: uruchomiono BAT: {bat_path}")

            try:
                self.after(1500, self.refresh_export_diagnostics)
                self.after(1500, self.refresh_export_png_list)
                self.after(5000, self.refresh_export_diagnostics)
                self.after(5000, self.refresh_export_png_list)
                self.after(12000, self.refresh_export_diagnostics)
                self.after(30000, self.refresh_export_diagnostics)
                self.after(60000, self.refresh_export_diagnostics)
                self.after(120000, self.refresh_export_diagnostics)
                self.after(300000, self.refresh_export_diagnostics)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        except Exception as e:
            try:
                self.log_exception("launch_output_bat", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd uruchamiania BAT", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def launch_single_png_bat(self):
        """FIX231: uruchamia BAT pojedynczego PNG OpenSCAD."""
        return self.launch_output_bat("render_latest_scad_to_png.bat")

    def launch_viewset_png_bat(self):
        """FIX231: uruchamia BAT zestawu widoków PNG OpenSCAD."""
        return self.launch_output_bat("render_latest_scad_png_viewset.bat")

    def launch_stl_bat(self):
        """FIX231: uruchamia BAT eksportu STL z najnowszego SCAD OpenSCAD."""
        return self.launch_output_bat("render_latest_scad_to_stl.bat")

    def get_openscad_render_config_path(self):
        """FIX225: ścieżka konfiguracji renderu PNG OpenSCAD."""
        try:
            self.fs.ensure_dir(TEMPLATES_DIR, parents=True, exist_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return TEMPLATES_DIR / "openscad_render_settings.json"

    def get_openscad_render_settings(self):
        """FIX225: zwraca ustawienia renderu PNG OpenSCAD z UI lub konfiguracji."""
        defaults = {"img_w": 1400, "img_h": 1000, "camera_distance": 260}
        try:
            cfg = self.get_openscad_render_config_path()
            if cfg.exists():
                data = json.loads(cfg.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for key in defaults:
                        try:
                            defaults[key] = int(float(data.get(key, defaults[key])))
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # UI ma pierwszeństwo, jeśli zakładka eksportu została zbudowana.
        try:
            if hasattr(self, "openscad_img_w_var"):
                defaults["img_w"] = int(float(self.openscad_img_w_var.get()))
            if hasattr(self, "openscad_img_h_var"):
                defaults["img_h"] = int(float(self.openscad_img_h_var.get()))
            if hasattr(self, "openscad_camera_distance_var"):
                defaults["camera_distance"] = int(float(self.openscad_camera_distance_var.get()))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        defaults["img_w"] = max(320, min(4000, int(defaults["img_w"])))
        defaults["img_h"] = max(240, min(4000, int(defaults["img_h"])))
        defaults["camera_distance"] = max(50, min(2000, int(defaults["camera_distance"])))
        return defaults

    def save_openscad_render_settings(self):
        """FIX225: zapisuje ustawienia renderu PNG OpenSCAD."""
        try:
            data = self.get_openscad_render_settings()
            data["_app_version"] = APP_VERSION
            data["_app_version_label"] = APP_VERSION_LABEL
            self.fs.store_text(self.get_openscad_render_config_path(), json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            if hasattr(self, "write_log"):
                self.write_log(
                    f"FIX225: zapisano ustawienia renderu OpenSCAD PNG: "
                    f"{data['img_w']}x{data['img_h']}, kamera {data['camera_distance']}"
                )
            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showinfo(
                    "Zapisano ustawienia",
                    f"Zapisano ustawienia PNG OpenSCAD:\\n"
                    f"{data['img_w']} x {data['img_h']} px\\n"
                    f"Kamera: {data['camera_distance']}"
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("save_openscad_render_settings", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd ustawień renderu", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def load_openscad_render_settings_to_ui(self):
        """FIX225: ładuje ustawienia renderu PNG OpenSCAD do pól UI."""
        try:
            data = self.get_openscad_render_settings()
            if hasattr(self, "openscad_img_w_var"):
                self.openscad_img_w_var.set(str(data["img_w"]))
            if hasattr(self, "openscad_img_h_var"):
                self.openscad_img_h_var.set(str(data["img_h"]))
            if hasattr(self, "openscad_camera_distance_var"):
                self.openscad_camera_distance_var.set(str(data["camera_distance"]))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_expected_openscad_view_pngs(self):
        """FIX226: zwraca oczekiwane PNG widoków dla najnowszego SCAD."""
        try:
            scad_path = self.get_latest_scad_file_for_png_bat()
        except Exception:
            scad_path = None

        if scad_path is None:
            return None, []

        try:
            out_dir = self.get_output_dir_safe()
        except Exception:
            try:
                out_dir = self.get_output_dir()
            except Exception:
                out_dir = BASE_DIR / "output"

        suffixes = ["iso", "front", "back", "top", "right", "left"]
        return scad_path, [(suffix, out_dir / f"{scad_path.stem}_{suffix}.png") for suffix in suffixes]

    def get_png_viewset_check_text(self):
        """FIX226: zwraca tekst kontroli kompletności widoków PNG."""
        try:
            scad_path, expected = self.get_expected_openscad_view_pngs()
            lines = []
            lines.append("Kontrola widoków PNG OpenSCAD")
            lines.append("--------------------------------")
            if scad_path is None or not expected:
                lines.append("Brak pliku SCAD w katalogu output.")
                lines.append("Najpierw wygeneruj SCAD, potem BAT widoków PNG.")
                return "\n".join(lines)

            lines.append(f"SCAD: {scad_path.name}")
            ok_count = 0
            missing = []
            empty = []

            for suffix, path in expected:
                if not path.exists():
                    lines.append(f"[BRAK] {suffix}: {path.name}")
                    missing.append(suffix)
                    continue
                try:
                    size = path.stat().st_size
                except Exception:
                    size = 0
                if size <= 0:
                    lines.append(f"[PUSTY] {suffix}: {path.name}")
                    empty.append(suffix)
                else:
                    ok_count += 1
                    lines.append(f"[OK] {suffix}: {path.name} ({size / 1024:.1f} kB)")

            lines.append("")
            lines.append(f"Wynik: {ok_count}/{len(expected)} widoków OK")
            if missing:
                lines.append("Brakuje: " + ", ".join(missing))
            if empty:
                lines.append("Puste pliki: " + ", ".join(empty))
            if ok_count == len(expected):
                lines.append("Komplet widoków PNG jest gotowy.")
                try:
                    html_path = self.get_output_dir_safe() / "openscad_viewset_gallery.html"
                    if html_path.exists():
                        lines.append(f"Galeria HTML: gotowa — {html_path.name}")
                    else:
                        lines.append("Galeria HTML: utworzy się automatycznie po odświeżeniu diagnostyki.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                try:
                    viewset_bat = self.get_output_dir_safe() / "render_latest_scad_png_viewset.bat"
                    if viewset_bat.exists():
                        lines.append("Co dalej: użyj przycisku Start BAT widoki, aby wygenerować brakujące PNG.")
                    else:
                        lines.append("Co dalej: odśwież diagnostykę — program powinien odtworzyć BAT widoków automatycznie.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "\n".join(lines)
        except Exception as e:
            return f"Błąd kontroli PNG: {e}"

    def check_openscad_png_viewset(self):
        """FIX226: pokazuje kontrolę kompletności PNG widoków."""
        try:
            report = self.get_png_viewset_check_text()
            try:
                self.ui.messagebox.showinfo("Kontrola PNG widoków", report)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if hasattr(self, "write_log"):
                self.write_log("FIX226: wykonano kontrolę widoków PNG OpenSCAD.")
            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return report
        except Exception as e:
            try:
                self.log_exception("check_openscad_png_viewset", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("Błąd kontroli PNG", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    def copy_png_viewset_check_to_clipboard(self):
        """FIX226: kopiuje kontrolę PNG widoków do schowka."""
        try:
            report = self.get_png_viewset_check_text()
            self.clipboard_clear()
            self.clipboard_append(report)
            if hasattr(self, "write_log"):
                self.write_log("FIX226: skopiowano kontrolę PNG widoków do schowka.")
        except Exception as e:
            try:
                self.log_exception("copy_png_viewset_check_to_clipboard", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_openscad_render_log_path(self, viewset=True):
        """FIX226A: ścieżka logu renderowania OpenSCAD BAT."""
        try:
            out_dir = self.get_output_dir_safe()
        except Exception:
            try:
                out_dir = self.get_output_dir()
            except Exception:
                out_dir = BASE_DIR / "output"
        return out_dir / ("openscad_png_viewset_render_log.txt" if viewset else "openscad_png_single_render_log.txt")

    def get_openscad_render_log_tail(self, viewset=True, max_lines=30):
        """FIX226A: ostatnie linie logu BAT renderowania OpenSCAD."""
        try:
            p = self.get_openscad_render_log_path(viewset=viewset)
            if not p.exists():
                return f"brak: {p.name}"
            data = p.read_text(encoding="utf-8", errors="replace").splitlines()
            tail = data[-max_lines:]
            if not tail:
                return f"pusty: {p.name}"
            return "\n".join(tail)
        except Exception as e:
            return f"błąd odczytu logu: {e}"

    def open_openscad_render_log(self):
        """FIX226A: otwiera log renderowania zestawu PNG."""
        try:
            p = self.get_openscad_render_log_path(viewset=True)
            if not p.exists():
                try:
                    self.ui.messagebox.showwarning("Brak logu", f"Nie ma jeszcze pliku logu:\\n{p}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return
            try:
                os.startfile(str(p))
            except Exception:
                try:
                    self.ui.messagebox.showinfo("Log OpenSCAD", str(p))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("open_openscad_render_log", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def choose_openscad_exe_path(self):
        """FIX226C: ręczne wskazanie openscad.exe."""
        try:
            initial = r"C:\Program Files\OpenSCAD"
            current = self.load_openscad_exe_path()
            if current:
                try:
                    initial = str(Path(current).parent)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            path = self.ui.filedialog.askopenfilename(
                title="Wskaż openscad.exe",
                initialdir=initial,
                filetypes=[
                    ("OpenSCAD", "openscad.exe"),
                    ("EXE", "*.exe"),
                    ("Wszystkie pliki", "*.*"),
                ],
            )
            if not path:
                return

            p = Path(path)
            if not p.exists():
                self.ui.messagebox.showerror("OpenSCAD", f"Plik nie istnieje:\n{p}")
                return

            self.apply_detected_openscad_path(p, save=True, source="manual")
            if hasattr(self, "write_log"):
                self.write_log(f"OK: ręcznie ustawiono OpenSCAD EXE: {p}")
            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.ui.messagebox.showinfo("OpenSCAD", f"Zapisano ścieżkę:\n{p}")
        except Exception as e:
            try:
                self.log_exception("choose_openscad_exe_path", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.ui.messagebox.showerror("OpenSCAD", str(e))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
