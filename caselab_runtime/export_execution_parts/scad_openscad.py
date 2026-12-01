# -*- coding: utf-8 -*-
"""W1660 — wydzielona część kontrolera eksportu."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from .base import (
    copy, csv, hashlib, json, math, os, Path, re, shutil, subprocess, sys, threading,
    time, traceback, webbrowser, datetime, timedelta, Image, ImageTk, export_fs,
)


class ScadOpenScadMixin:

        @staticmethod
        def _count_active_wallpaper_elements(params):
            holes = params.get("holes")
            if not isinstance(holes, list):
                holes = params.get("hole_items")
            if not isinstance(holes, list):
                return 0
            count = 0
            for item in holes:
                if not isinstance(item, dict) or not item.get("wallpaper_generated", False):
                    continue
                enabled = item.get("enabled", True)
                if isinstance(enabled, str):
                    enabled = enabled.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
                if enabled:
                    count += 1
            return count

        def _assembly_f6_cap(self, params, mode, *, for_stl=False):
            """W1745O6: cap tessellacji wyłącznie dla roboczego F6 assembly.

            Eksport STL wykonywany przez CaseLab ma for_stl=True i zawsze zwraca 0,
            więc BODY/LID/połówki oraz nawet świadomy eksport assembly zachowują
            pełne ``fn`` projektu.
            """
            if for_stl or str(mode or "").strip() != "assembly":
                return 0, "pełny", self._count_active_wallpaper_elements(params)

            choice = "AUTO — tapeta 48"
            try:
                choice = str(self.openscad_assembly_f6_quality_var.get()).strip()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            wallpaper_count = self._count_active_wallpaper_elements(params)
            if choice == "Szybki 40":
                return 40, choice, wallpaper_count
            if choice == "Zbalansowany 48":
                return 48, choice, wallpaper_count
            if choice == "Pełny fn projektu":
                return 0, choice, wallpaper_count
            # AUTO: zwykłe projekty zachowują pełne fn. Dopiero duża tapeta,
            # która realnie obciąża CGAL, przełącza assembly na 48 segmentów.
            return (48 if wallpaper_count >= 60 else 0), "AUTO — tapeta 48", wallpaper_count

        def capture_async_scad_generation(self, mode=None, *, for_stl=False):
            """R6.3: capture UI state now, generate/write SCAD later in export worker.

            Only lightweight UI reads and one isolated deepcopy happen in the
            caller thread.  Geometry generation and atomic SCAD write are moved
            behind ``AsyncExportJob.prepare``.
            """
            if not self.commit_pending_element_editors("Generowanie SCAD", parent=self, interactive=False):
                return None
            params = self.read_params()
            if mode is None:
                mode = self.export_mode.get()
            mode = str(mode or "assembly").strip()
            selected_parts = ()
            if mode == "selection":
                if str(params.get("case_shape", "prostokątna")).lower() in ["okrągła", "okragla", "round", "circle"]:
                    raise ValueError("Wybór pojedynczych ścian jest obecnie dostępny dla obudowy prostokątnej.")
                selected_parts = tuple(self._get_selected_stl_parts())
            else:
                cap, quality_label, wallpaper_count = self._assembly_f6_cap(params, mode, for_stl=for_stl)
                params["_assembly_f6_fn_cap"] = int(cap)
                params["_assembly_f6_quality_label"] = str(quality_label)
                params["_assembly_f6_wallpaper_count"] = int(wallpaper_count)
                if cap > 0:
                    self.write_log(
                        f"W1745O6 F6 assembly: {quality_label}; tapeta={wallpaper_count}; "
                        f"cap fn={cap}. Eksport STL przez CaseLab pozostaje w pełnym fn."
                    )
                elif mode == "assembly":
                    self.write_log(f"W1745O6 F6 assembly: pełne fn projektu; tapeta={wallpaper_count}.")

            params_snapshot = copy.deepcopy(params)
            suffix = "" if mode == "assembly" else f"_{mode}"
            out_path = self.get_output_dir() / f"{self.get_base_filename()}{suffix}.scad"

            def prepare():
                if mode == "selection":
                    scad_code = self.project_controller.generate_scad_for_worker(params_snapshot, "__selection_none__")
                    scad_code = self._append_stl_selection_scad(
                        scad_code, selected_parts, getattr(self, "_stl_selection_gap", 12.0)
                    )
                else:
                    scad_code = self.project_controller.generate_scad_for_worker(params_snapshot, mode)
                self.scad_service.write_text_atomic(out_path, scad_code)

            return out_path, prepare

        def generate_scad_file(self, mode=None, *, for_stl=False):
            try:
                # Bezpośredni przycisk SCAD również nie może pominąć zmian wpisanych
                # w aktywnym formularzu otworu lub napisu.
                if not self.commit_pending_element_editors("Generowanie SCAD", parent=self, interactive=False):
                    return None
                params = self.read_params()
                if mode is None:
                    mode = self.export_mode.get()
                mode = str(mode or "assembly").strip()
                if mode == "selection":
                    if str(params.get("case_shape", "prostokątna")).lower() in ["okrągła", "okragla", "round", "circle"]:
                        raise ValueError("Wybór pojedynczych ścian jest obecnie dostępny dla obudowy prostokątnej.")
                    selected_parts = self._get_selected_stl_parts()
                    scad_code = self.project_controller.generate_scad(params, "__selection_none__")
                    scad_code = self._append_stl_selection_scad(
                        scad_code, selected_parts, getattr(self, "_stl_selection_gap", 12.0)
                    )
                else:
                    cap, quality_label, wallpaper_count = self._assembly_f6_cap(params, mode, for_stl=for_stl)
                    params["_assembly_f6_fn_cap"] = int(cap)
                    params["_assembly_f6_quality_label"] = str(quality_label)
                    params["_assembly_f6_wallpaper_count"] = int(wallpaper_count)
                    if cap > 0:
                        self.write_log(
                            f"W1745O6 F6 assembly: {quality_label}; tapeta={wallpaper_count}; "
                            f"cap fn={cap}. Eksport STL przez CaseLab pozostaje w pełnym fn."
                        )
                    elif mode == "assembly":
                        self.write_log(
                            f"W1745O6 F6 assembly: pełne fn projektu; tapeta={wallpaper_count}."
                        )
                    scad_code = self.project_controller.generate_scad(params, mode)

                suffix = "" if mode == "assembly" else f"_{mode}"
                out_path = self.get_output_dir() / f"{self.get_base_filename()}{suffix}.scad"

                # FIX271Z: zapisujemy SCAD do pliku tymczasowego i podmieniamy go atomowo.
                # OpenSCAD nie zobaczy dzięki temu pustego lub częściowo zapisanego pliku.
                self.scad_service.write_text_atomic(out_path, scad_code)

                # FIX231: po wygenerowaniu nowego głównego SCAD stare PNG/HTML mogą już nie pasować.
                # Usuwamy tylko widoki PNG/galerię, nie ruszamy STL ani projektu JSON.
                try:
                    if mode == "assembly":
                        self.cleanup_openscad_viewset_png_outputs("nowy SCAD")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                self.write_log(f"OK: wygenerowano {out_path.resolve()}")
                return out_path
            except Exception as e:
                self.ui.messagebox.showerror("Błąd", str(e))
                self.write_log(f"BŁĄD: {e}")
                return None

        def get_png_preview_mode(self):
            """FIX171B: zwraca tryb modelu używany tylko do PNG preview."""
            mode = "jak tryb eksportu"
            try:
                mode = self.png_preview_mode_var.get().strip()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if not mode or mode == "jak tryb eksportu":
                try:
                    return self.export_mode.get()
                except Exception:
                    return "assembly"
            return mode

        def get_png_preview_imgsize(self):
            """FIX171B: zamienia opis jakości na parametr --imgsize OpenSCAD."""
            quality = "szybka 800x600"
            try:
                quality = self.png_preview_quality_var.get().strip().lower()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            mapping = {
                "szybka 800x600": (800, 600),
                "normalna 1200x900": (1200, 900),
                "wysoka 1600x1200": (1600, 1200),
                "bardzo wysoka 2000x1500": (2000, 1500),
            }
            return mapping.get(quality, (800, 600))

        def _find_openscad_window_for_process(self, process=None):
            """Zwraca uchwyt głównego okna OpenSCAD należącego do podanego procesu.

            FIX271Z: wyszukiwanie odbywa się po PID, a nie tylko po tytule okna.
            Dzięki temu F5 trafia do instancji uruchomionej przez CaseLab, nawet gdy
            użytkownik ma równocześnie otwarty inny projekt OpenSCAD.
            """
            if os.name != "nt":
                return None
            try:
                import ctypes
                from ctypes import wintypes

                if process is None:
                    process = getattr(self, "_openscad_preview_process", None)
                if process is None or process.poll() is not None:
                    return None
                target_pid = int(process.pid)
                found = []
                user32 = ctypes.windll.user32

                EnumWindowsProc = ctypes.WINFUNCTYPE(
                    wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
                )

                def enum_proc(hwnd, _lparam):
                    pid = wintypes.DWORD()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if int(pid.value) != target_pid:
                        return True
                    if not user32.IsWindowVisible(hwnd):
                        return True
                    # Pomijamy pomocnicze okna bez tytułu.
                    title_len = user32.GetWindowTextLengthW(hwnd)
                    if title_len <= 0:
                        return True
                    found.append(hwnd)
                    return False

                callback = EnumWindowsProc(enum_proc)
                user32.EnumWindows(callback, 0)
                return found[0] if found else None
            except Exception as exc:
                self.write_log(f"UWAGA: nie znaleziono okna OpenSCAD: {exc}")
                return None

        def _send_f5_to_openscad(self, retry=0):
            """Wysyła F5 do instancji OpenSCAD uruchomionej przez CaseLab.

            Po pierwszym starcie okno może pojawić się z opóźnieniem, dlatego metoda
            wykonuje kilka krótkich prób. Przy kolejnych zapisach zwykle trafia od razu.
            """
            if os.name != "nt":
                return False
            proc = getattr(self, "_openscad_preview_process", None)
            if proc is None or proc.poll() is not None:
                return False

            hwnd = self._find_openscad_window_for_process(proc)
            if not hwnd:
                if retry < 12:
                    try:
                        self.after(250, lambda r=retry + 1: self._send_f5_to_openscad(r))
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                else:
                    self.write_log("UWAGA: nie udało się automatycznie wysłać F5 do OpenSCAD")
                return False

            try:
                import ctypes
                user32 = ctypes.windll.user32
                WM_KEYDOWN = 0x0100
                WM_KEYUP = 0x0101
                VK_F5 = 0x74

                # PostMessage nie zabiera użytkownikowi aktywnego okna.
                user32.PostMessageW(hwnd, WM_KEYDOWN, VK_F5, 0)
                user32.PostMessageW(hwnd, WM_KEYUP, VK_F5, 0)
                self.write_log("OK: automatycznie wysłano F5 do OpenSCAD")
                try:
                    self.set_status_message("OpenSCAD: podgląd odświeżony automatycznie (F5)")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return True
            except Exception as exc:
                self.write_log(f"UWAGA: automatyczne F5 nie powiodło się: {exc}")
                return False

        def _schedule_openscad_f5(self, delay_ms=250):
            """Planuje pojedyncze F5 po bezpiecznym zapisaniu pliku SCAD."""
            try:
                old_id = getattr(self, "_openscad_f5_after_id", None)
                if old_id:
                    try:
                        self.after_cancel(old_id)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self._openscad_f5_after_id = self.after(
                    max(50, int(delay_ms)), lambda: self._send_f5_to_openscad(0)
                )
            except Exception as exc:
                self.write_log(f"UWAGA: nie udało się zaplanować F5: {exc}")

        def open_openscad_only(self):
            """Otwiera sam program OpenSCAD z ręcznie wskazanej ścieżki."""
            try:
                openscad = self.get_openscad_gui_executable()
                subprocess.Popen([openscad], shell=False)
                self.write_log(f"OK: uruchomiono OpenSCAD: {openscad}")
            except Exception as e:
                self.ui.messagebox.showerror("Nie udało się otworzyć OpenSCAD", str(e))
                self.write_log(f"BŁĄD otwierania OpenSCAD: {e}")

        def open_scad_in_openscad(self, mode_override=None):
            """Generuje SCAD i wykorzystuje już otwarte okno OpenSCAD.

            FIX271Z: nie wysyłamy już dodatkowego F5. OpenSCAD 2021.01 przy włączonej
            opcji „Automatic Preview” sam przeładowuje atomowo zapisany plik. Wymuszone
            F5 powodowało drugi przebieg kompilacji, miganie pustej sceny i mogło
            zaburzać bieżący kadr. Pierwsze uruchomienie otwiera plik tylko raz, a
            kolejne aktualizacje zapisują ten sam plik bez uruchamiania nowej instancji.
            """
            scad_path = self.generate_scad_file(mode=mode_override)
            if not scad_path:
                return

            try:
                proc = getattr(self, "_openscad_preview_process", None)
                current_path = str(getattr(self, "_openscad_preview_path", "") or "")
                requested_path = str(scad_path.resolve())
                if proc is not None and proc.poll() is None and current_path == requested_path:
                    self.write_log(
                        f"OK: zaktualizowano SCAD; OpenSCAD wykona pojedynczy Automatic Preview: {scad_path.resolve()}"
                    )
                    try:
                        self.set_status_message("OpenSCAD: plik zaktualizowany — pojedynczy Automatic Preview")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    return

                openscad = self.get_openscad_gui_executable()
                proc = subprocess.Popen([openscad, str(scad_path)], shell=False)
                self._openscad_preview_process = proc
                self._openscad_preview_path = str(scad_path.resolve())
                self.write_log(f"OK: uruchomiono OpenSCAD z plikiem: {scad_path.resolve()}")
                try:
                    self.set_status_message("OpenSCAD: uruchomiony — bez dodatkowego F5")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception as e:
                self.ui.messagebox.showerror("Nie udało się otworzyć SCAD w OpenSCAD", str(e))
                self.write_log(f"BŁĄD otwierania SCAD w OpenSCAD: {e}")
