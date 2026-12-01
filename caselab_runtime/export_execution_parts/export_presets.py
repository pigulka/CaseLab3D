# -*- coding: utf-8 -*-
"""W1660 — wydzielona część kontrolera eksportu."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from .base import (
    copy, csv, hashlib, json, math, os, Path, re, shutil, subprocess, sys, threading,
    time, traceback, webbrowser, datetime, timedelta, Image, ImageTk, export_fs,
)
from caselab_geometry.lightpipe_insert import has_lightpipe_instances, lightpipe_host_counts
from caselab_core.resource_paths import bundled_resource_path
from caselab_core.scad_engine_port import ProcessCancelledError
from caselab_core.async_exporter import AsyncExportJob
from caselab_runtime.print_package import PrintExportCancelled
from caselab_core.reference_lid_compat import (
    approved_test3_half_upper_reference_available,
    safe_z46_reference_available,
)


class ExportPresetsMixin:

        @staticmethod
        def _exact_z46_lid_reference_path():
            """Zwraca skalibrowany STL dedykowanego LID-a Z46."""
            return bundled_resource_path("reference_geometry", "OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl")

        @staticmethod
        def _approved_test3_half_upper_reference_path():
            """Z112: zatwierdzony BACK-FLUSH half_upper bieżącego TEST3."""
            return bundled_resource_path("reference_geometry", "TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl")

        @staticmethod
        def _copy_exact_z46_lid_to(stl_path):
            """Kopiuje Z46 bez ponownej triangulacji przez OpenSCAD."""
            reference = ExportPresetsMixin._exact_z46_lid_reference_path()
            if not reference.is_file():
                raise FileNotFoundError(f"Brak wzorcowego LID-a Z46: {reference}")
            destination = Path(stl_path)
            fs = export_fs(None)
            fs.ensure_dir(destination.parent, parents=True, exist_ok=True)
            fs.copy2(reference, destination)
            return reference

        @staticmethod
        def _copy_exact_lid_reference_to(params, stl_path):
            """Z112: wybierz poprawny wzorzec dla AKTUALNEGO projektu.

            Z110 miało tu krytyczny błąd: ścieżka pojedynczego eksportu LID
            kopiowała Z46 bez sprawdzenia zgodności projektu. Dla TEST3
            omijało to zatwierdzony half_upper i przywracało starą geometrię.
            """
            if approved_test3_half_upper_reference_available(params):
                reference = ExportPresetsMixin._approved_test3_half_upper_reference_path()
                label = "TEST3 BACK-FLUSH"
            elif safe_z46_reference_available(params):
                reference = ExportPresetsMixin._exact_z46_lid_reference_path()
                label = "SAFE Z46"
            else:
                return None, None
            if not reference.is_file():
                raise FileNotFoundError(f"Brak wzorcowego LID-a {label}: {reference}")
            destination = Path(stl_path)
            fs = export_fs(None)
            fs.ensure_dir(destination.parent, parents=True, exist_ok=True)
            fs.copy2(reference, destination)
            return reference, label

        def _async_export_progress(self, stage, data):
            """Aktualizuje nieblokujące okno postępu wyłącznie w głównym wątku Tk."""
            job_id = str(data.get("job_id", ""))
            state = self._async_export_windows.get(job_id)
            if not state:
                return
            var = state.get("var")
            if var is not None:
                labels = {
                    "queued": "Oczekiwanie w kolejce…",
                    "started": "OpenSCAD pracuje…",
                    "fallback": "Pierwszy wariant nie zadziałał — próba awaryjna…",
                    "cancelling": "Anulowanie procesu…",
                    "finished": "Kończenie…",
                }
                text = labels.get(stage, stage)
                idx = data.get("command_index")
                cnt = data.get("command_count")
                if idx and cnt:
                    text += f"  ({idx}/{cnt})"
                try: var.set(text)
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def _open_async_export_progress(self, title, detail):
            win = self.ui.tk.Toplevel(self)
            win.title(title)
            win.geometry("520x190")
            win.resizable(False, False)
            win.transient(self)
            var = self.ui.tk.StringVar(value="Przygotowanie zadania…")
            self.ui.tk.Label(win, text=title, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18, pady=(16, 5))
            self.ui.tk.Label(win, text=detail, wraplength=480, justify="left").pack(anchor="w", padx=18)
            self.ui.ttk.Progressbar(win, mode="indeterminate", length=480).pack(padx=18, pady=14)
            progress = win.winfo_children()[-1]
            progress.start(12)
            self.ui.tk.Label(win, textvariable=var).pack(anchor="w", padx=18)
            btn = self.ui.tk.Button(win, text="Anuluj", command=self.async_exporter.cancel_current)
            btn.pack(anchor="e", padx=18, pady=10)
            win.protocol("WM_DELETE_WINDOW", self.async_exporter.cancel_current)
            return win, var, progress, btn

        def _finish_async_export_window(self, job_id):
            state = self._async_export_windows.pop(str(job_id), None)
            if not state:
                return
            try: state.get("progress").stop()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try: state.get("window").destroy()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def _build_async_stl_commands(self, openscad, scad_path, stl_path):
            commands = []
            if self.openscad_supports_manifold_backend(openscad):
                commands.append([openscad, "--backend=Manifold", "-o", str(stl_path), str(scad_path)])
            commands.append([openscad, "-o", str(stl_path), str(scad_path)])
            return commands

        def _build_async_png_commands(self, openscad, scad_path, png_path, img_w, img_h):
            base = [openscad, "-o", str(png_path), f"--imgsize={img_w},{img_h}"]
            try:
                if bool(self.png_preview_viewall_var.get()):
                    base.extend(["--viewall", "--autocenter"])
            except Exception:
                base.extend(["--viewall", "--autocenter"])
            base.append(str(scad_path))
            return [
                base,
                [openscad, "-o", str(png_path), f"--imgsize={img_w},{img_h}", str(scad_path)],
                [openscad, "-o", str(png_path), str(scad_path)],
            ]

        def generate_stl_file(self):
            """FIX278W480/Z112: nieblokujący eksport pojedynczego STL w kolejce OpenSCAD."""
            stats = self.async_exporter.stats()
            if stats.get("running") or stats.get("queued"):
                self.ui.messagebox.showinfo("Eksport zajęty", "Inny eksport OpenSCAD jest już wykonywany albo czeka w kolejce.")
                return
            if not self.ensure_export_preflight("Pojedynczy STL"):
                return
            mode = str(self.export_mode.get() or "assembly")
            scad_path = None
            prepare_scad = None

            # Z112: dla LID/half_upper najpierw generujemy SCAD (commit pól UI),
            # następnie wybieramy wzorzec na podstawie rzeczywistych parametrów.
            # Nigdy więcej bezwarunkowego kopiowania starego Z46 do TEST3.
            # Z112: half_upper wybiera wzorzec po realnym podpisie geometrii,
            # a nie po samym przełączniku edytora parametrycznego.
            if mode in {"lid", "half_upper"}:
                scad_path = self.generate_scad_file(for_stl=True)
                if not scad_path or not self.ensure_export_state_unchanged("Pojedynczy STL"):
                    return
                try:
                    params_now = self.read_params()
                except Exception:
                    params_now = {}
                stl_path = scad_path.with_suffix(".stl")
                try:
                    reference, reference_label = self._copy_exact_lid_reference_to(params_now, stl_path)
                    if reference is not None:
                        valid, validation_error = self._validate_stl_file(stl_path)
                        if not valid:
                            raise RuntimeError(validation_error or f"Skopiowany {reference_label} nie przeszedł walidacji STL")
                        self.write_log(f"OK Z112 exact LID {reference_label}: {reference} -> {stl_path.resolve()}")
                        try:
                            self.refresh_export_after_preset()
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                        self.set_status_message(f"Eksport LID zakończony — {reference_label}")
                        self.ui.messagebox.showinfo(
                            "Eksport LID zakończony",
                            f"Skopiowano dokładny wzorcowy LID {reference_label}:\n{stl_path.resolve()}\n\n"
                            f"Wzorzec:\n{reference.resolve()}\n\n"
                            f"Rozmiar: {stl_path.stat().st_size/1024:.1f} kB",
                        )
                        return stl_path
                except Exception as e:
                    self.write_log(f"BŁĄD Z112 exact LID reference: {e}")
                    self.ui.messagebox.showerror("Błąd eksportu dokładnego LID-a", str(e))
                    return

            # W1745O4: plik SCAD do właściwego STL zawsze ma pełne ``fn``.
            # Opcja szybszego F6 dotyczy tylko roboczego podglądu assembly.
            if scad_path is None:
                try:
                    captured = self.capture_async_scad_generation(mode=mode, for_stl=True)
                except Exception as e:
                    self.ui.messagebox.showerror("Błąd", str(e))
                    self.write_log(f"BŁĄD async SCAD capture: {e}")
                    return
                if not captured:
                    return
                scad_path, prepare_scad = captured
                if not self.ensure_export_state_unchanged("Pojedynczy STL"):
                    return
            try:
                openscad = self.get_openscad_executable()
            except Exception as e:
                self.ui.messagebox.showwarning("Brak OpenSCAD", str(e) + "\n\nPlik SCAD został zapisany, ale STL wymaga OpenSCAD.")
                return
            stl_path = scad_path.with_suffix(".stl")
            try:
                self.cleanup_openscad_viewset_png_outputs("asynchroniczny eksport STL")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            win, var, progress, btn = self._open_async_export_progress(
                "Eksport STL — w tle",
                f"Plik: {stl_path.name}\nTryb: {mode}\nMożesz dalej pracować w programie."
            )

            def done(result):
                self._finish_async_export_window(result.job_id)
                if result.cancelled:
                    self.write_log("INFO: asynchroniczny eksport STL anulowany")
                    self.set_status_message("Eksport STL anulowany")
                    return
                if not result.success:
                    self.write_log("BŁĄD async STL: " + (result.error or result.stderr or result.stdout))
                    self.ui.messagebox.showerror(
                        "Błąd eksportu STL",
                        (result.error or result.stderr or result.stdout or "Brak szczegółów")[:1400]
                    )
                    return
                self.write_log(f"OK: async STL {result.output_path.resolve()} ({result.elapsed_s:.2f} s)")
                try:
                    self.refresh_export_after_preset()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.ui.messagebox.showinfo(
                    "Eksport STL zakończony",
                    f"Wygenerowano:\n{result.output_path.resolve()}\n\n"
                    f"Rozmiar: {result.output_path.stat().st_size/1024:.1f} kB\n"
                    f"Czas: {result.elapsed_s:.1f} s"
                )

            job = AsyncExportJob(
                kind="stl",
                commands=self._build_async_stl_commands(openscad, scad_path, stl_path),
                output_path=stl_path,
                timeout=1800,
                callback=done,
                progress_callback=self._async_export_progress,
                validator=self._validate_stl_file,
                metadata={"mode": mode, "scad_path": str(scad_path)},
                prepare=prepare_scad,
            )
            self._async_export_windows[job.job_id] = {
                "window": win, "var": var, "progress": progress, "button": btn
            }
            self.async_exporter.submit(job)
            self.set_status_message("Eksport STL działa w tle")

        def generate_print_test_stl_set(self):
            """Generuje STL-e kuponów testowych do output/PRINT_TEST."""
            if getattr(self, "_print_progress_state", None):
                return
            if not self.ensure_export_preflight("Zestaw PRINT_TEST"):
                return

            modes = [
                ("test_front", "front"),
                ("test_back", "back"),
                ("test_left", "left"),
                ("test_right", "right"),
                ("test_bottom", "bottom"),
                ("test_lid", "lid"),
            ]

            try:
                params = self.read_params()
            except Exception as e:
                self.ui.messagebox.showerror("Błąd parametrów", str(e))
                self.write_log(f"BŁĄD PRINT_TEST: {e}")
                return

            if not self.ensure_export_state_unchanged("Zestaw PRINT_TEST"):
                return

            test_dir = self.get_output_dir() / "PRINT_TEST"
            try:
                export_fs(self).ensure_dir(test_dir, parents=True, exist_ok=True)
            except Exception as e:
                self.ui.messagebox.showerror("Błąd folderu PRINT_TEST", str(e))
                self.write_log(f"BŁĄD PRINT_TEST folder: {e}")
                return

            base = self.get_base_filename()
            try:
                openscad = self.get_openscad_executable()
            except Exception as e:
                openscad = None
                self.write_log(f"UWAGA PRINT_TEST: {e}")

            ok = []
            failed = []
            scad_only = []
            cancelled = False

            self._open_print_package_progress()
            try:
                total = len(modes)
                for idx, (mode, label) in enumerate(modes, start=1):
                    scad_path = test_dir / f"{base}_{label}_PRINT_TEST.scad"
                    stl_path = test_dir / f"{base}_{label}_PRINT_TEST.stl"
                    self._set_print_progress(
                        title="PRINT_TEST — STL próbne",
                        detail=f"{idx}/{total}: {mode}",
                        current=idx,
                        total=total,
                    )
                    try:
                        export_fs(self).store_text(scad_path, self.project_controller.generate_scad(params, mode), encoding="utf-8")
                        self.write_log(f"OK PRINT_TEST SCAD: {scad_path}")
                        if not openscad:
                            scad_only.append(scad_path)
                            continue
                        result = self.run_openscad_stl_export(
                            openscad,
                            scad_path,
                            stl_path,
                            timeout=1800,
                            stage_text=f"OpenSCAD renderuje PRINT_TEST: {mode}"
                        )
                        if result.returncode != 0:
                            failed.append((mode, result.stderr or result.stdout or "OpenSCAD zwrócił błąd"))
                            self.write_log(f"BŁĄD PRINT_TEST {mode}: {failed[-1][1]}")
                        else:
                            valid_stl, validation_error = self._validate_stl_file(stl_path)
                            if not valid_stl:
                                failed.append((mode, validation_error))
                                self.write_log(f"BŁĄD PRINT_TEST {mode}: {validation_error}")
                            else:
                                ok.append(stl_path)
                                self.write_log(f"OK PRINT_TEST STL: {stl_path}")
                    except PrintExportCancelled:
                        cancelled = True
                        self.write_log("INFO: PRINT_TEST anulowany przez użytkownika")
                        break
                    except Exception as e:
                        failed.append((mode, str(e)))
                        self.write_log(f"BŁĄD PRINT_TEST {mode}: {e}")
            finally:
                self._close_print_package_progress()

            try:
                self.refresh_export_after_preset()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if cancelled:
                self.ui.messagebox.showinfo(
                    "PRINT_TEST anulowany",
                    f"Operacja została anulowana. Gotowe STL: {len(ok)}/{len(modes)}\n\nFolder:\n{test_dir.resolve()}"
                )
            elif openscad and not failed:
                self.ui.messagebox.showinfo(
                    "PRINT_TEST gotowy",
                    f"Wygenerowano STL-e testowe: {len(ok)}/{len(modes)}\n\nFolder:\n{test_dir.resolve()}"
                )
            elif openscad:
                self.ui.messagebox.showwarning(
                    "PRINT_TEST częściowo gotowy",
                    f"OK STL: {len(ok)}/{len(modes)}\nBłędy: {len(failed)}\n\nFolder:\n{test_dir.resolve()}"
                )
            else:
                self.ui.messagebox.showwarning(
                    "PRINT_TEST — brak OpenSCAD",
                    f"Zapisano SCAD-y testowe: {len(scad_only)}\nNie wygenerowano STL, bo nie znaleziono OpenSCAD.\n\nFolder:\n{test_dir.resolve()}"
                )

        def refresh_export_after_preset(self):
            """FIX251D: wspolne odswiezenie statusow po prescie eksportu."""
            try:
                self.refresh_export_ready_table()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.refresh_export_png_list()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def run_export_preset_test(self):
            """FIX251D: szybki test aktualnego trybu - SCAD + pojedynczy STL."""
            try:
                self.write_log("Preset eksportu TEST: SCAD + STL aktualnego trybu.")
                self.generate_stl_file()
            finally:
                self.refresh_export_after_preset()

        def run_export_preset_print(self):
            """FIX251D: komplet STL czesci do druku."""
            try:
                self.write_log("Preset eksportu DRUK: komplet STL aktywnych czesci.")
                self.generate_complete_stl_set()
            finally:
                self.refresh_export_after_preset()

        def run_export_preset_presentation(self):
            """FIX251D: komplet PNG + HTML galerii."""
            try:
                self.write_log("Preset eksportu PREZENTACJA: SCAD + 6 PNG + HTML.")
                self.generate_scad_file("assembly")
                self.generate_png_preview_set()
                try:
                    self.create_openscad_viewset_html(show_messages=False)
                except TypeError:
                    self.create_openscad_viewset_html()
                except Exception as e:
                    self.write_log(f"UWAGA preset PREZENTACJA: HTML nieudany: {e}")
            finally:
                self.refresh_export_after_preset()

        def run_export_preset_full_package(self):
            """FIX251D: pelna paczka do druku z istniejacego mechanizmu programu."""
            try:
                self.write_log("Preset eksportu PACZKA: pelna paczka do druku.")
                self.generate_print_package_basic()
            finally:
                self.refresh_export_after_preset()

        def get_complete_stl_export_modes(self, params=None):
            """FIX251A: lista części do eksportu kompletu STL.

            Do druku eksportujemy osobne części, nie assembly. Panele trafiają na
            listę tylko wtedy, gdy są włączone w projekcie. Display clamp jest
            dodawany tylko wtedy, gdy faktycznie jest aktywny przy wyświetlaczu.
            """
            if params is None:
                params = self.read_params()

            if self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID")):
                modes = [("half_lower", "Połówka dolna"), ("half_upper", "Połówka górna")]
            else:
                modes = [("body", "Body / dolna część"), ("lid", "Lid / pokrywka")]

            try:
                if bool(params.get("front_panel_enabled", False)) and str(params.get("front_panel_mount", "")).strip().lower() != "scalony — udawany panel w ścianie":
                    modes.append(("panel_front", "Panel FRONT"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                if bool(params.get("back_panel_enabled", False)) and str(params.get("back_panel_mount", "")).strip().lower() != "scalony — udawany panel w ścianie":
                    modes.append(("panel_back", "Panel BACK"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                if bool(params.get("lid_display_enabled", False)) and not bool(params.get("tilting_display_enabled", False)) and bool(params.get("lid_display_clamp_enabled", False)):
                    modes.append(("display_clamp", "Docisk/ramka wyświetlacza"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                if bool(params.get("lid_display_enabled", False)) and not bool(params.get("tilting_display_enabled", False)) and bool(params.get("lid_display_bezel_enabled", False)):
                    modes.append(("display_bezel", "Ozdobna ramka wyświetlacza LID"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                if bool(params.get("battery_lipo_enabled", False)) and bool(params.get("battery_lipo_hatch_enabled", False)):
                    modes.append(("battery_cover", "Klapka baterii LiPo"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                _shape = str(params.get("case_shape", "prostokątna") or "prostokątna").strip().lower()
                if bool(params.get("tilting_display_enabled", False)) and not _shape.startswith("okr"):
                    # A50H10: LID/half_upper jest już na liście głównej. A50B
                    # ma jednak dodatkową, fizycznie osobną bazę zawiasu.
                    modes.append(("tilting_display_panel", "Ruchoma klapka TFT"))
                    _integration = str(params.get("tilting_display_lid_integration_mode", "flush") or "flush").strip().lower()
                    if _integration in {"separate_base", "a50b"} or "osobna baza" in _integration:
                        modes.append(("tilting_display_base", "Baza zawiasu TFT A50B"))
                    if str(params.get("tilting_display_mount_actual", "retainer")) == "retainer":
                        modes.append(("tilting_display_retainer", "Ramka dociskowa TFT"))
                    modes.append(("tilting_display_pin", "Oś / pin zawiasu TFT"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                if has_lightpipe_instances(params):
                    modes.append(("lightpipe_clear", "Light-pipe CLEAR — transparentne"))
                    modes.append(("lightpipe_holder", "LED holder BLACK — czarne"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            return modes

        def _get_exact_cache_modes(self, params):
            """W1746B3J: tryby cache dokładnego z osobnym BODY/LID dla light-pipe.

            ``lightpipe`` z kompletu STL jest zestawem ułożonym do druku. Do
            złożenia cache potrzebujemy natomiast dwóch lokalnych brył, aby wkładki
            podążały za dolną i górną częścią w każdym układzie podglądu.
            """
            modes = [item for item in self.get_complete_stl_export_modes(params) if item[0] not in {
                "lightpipe", "lightpipe_clear", "lightpipe_holder", "lightpipe_pair",
                "tilting_display_panel", "tilting_display_retainer", "tilting_display_base", "tilting_display_pin", "tilting_display_set",
            }]
            try:
                counts = lightpipe_host_counts(params)
                if counts.get("body", 0):
                    modes.append(("lightpipe_body_part", "Light-pipe CLEAR — BODY"))
                    modes.append(("lightpipe_holder_body_part", "LED holder BLACK — BODY"))
                if counts.get("lid", 0):
                    modes.append(("lightpipe_lid_part", "Light-pipe CLEAR — LID"))
                    modes.append(("lightpipe_holder_lid_part", "LED holder BLACK — LID"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return modes

        @staticmethod
        def _parse_f6_profile_openscad_summary(text):
            """W1745O6: wyciągnij najważniejsze dane z konsoli OpenSCAD 2021.01+.

            Zwraca (czas raportowany przez OpenSCAD w sekundach lub None,
            Simple yes/no lub '?'). Pomiar ścienny procesu jest wykonywany osobno
            i pozostaje źródłem prawdy dla porównywania części na danym komputerze.
            """
            raw = str(text or "")
            matches = re.findall(
                r"Total\s+rendering\s+time:\s*(\d+):(\d+):(\d+(?:\.\d+)?)",
                raw,
                flags=re.IGNORECASE,
            )
            render_s = None
            if matches:
                hh, mm, ss = matches[-1]
                try:
                    render_s = int(hh) * 3600.0 + int(mm) * 60.0 + float(ss)
                except Exception:
                    render_s = None
            simple_match = re.findall(r"\bSimple:\s*(yes|no)\b", raw, flags=re.IGNORECASE)
            simple = simple_match[-1].lower() if simple_match else "?"
            return render_s, simple

        @staticmethod
        def _f6_profile_triangle_count(stl_path):
            """W1745O7: liczba trójkątów zarówno binarnego, jak i ASCII STL."""
            try:
                path = Path(stl_path)
                size = path.stat().st_size
                if size <= 0:
                    return None
                if size >= 84:
                    with path.open("rb") as fh:
                        head = fh.read(84)
                    if len(head) == 84:
                        count = int.from_bytes(head[80:84], "little", signed=False)
                        if 84 + count * 50 == size:
                            return count
                # OpenSCAD 2021.01 często zapisuje ASCII STL. Liczymy pełne facety.
                count = 0
                with path.open("r", encoding="utf-8", errors="strict") as fh:
                    first = fh.readline().lstrip().lower()
                    if not first.startswith("solid"):
                        return None
                    for line in fh:
                        if line.lstrip().lower().startswith("facet normal"):
                            count += 1
                return count if count > 0 else None
            except Exception:
                return None

        @staticmethod
        def _f6_profile_feature_stats(params):
            """Lekka statystyka projektu do raportu — bez zmiany geometrii."""
            holes = params.get("holes")
            if not isinstance(holes, list):
                holes = params.get("hole_items")
            if not isinstance(holes, list):
                holes = []
            texts = params.get("texts")
            if not isinstance(texts, list):
                texts = params.get("text_items")
            if not isinstance(texts, list):
                texts = []

            wallpaper_by_wall = {}
            holes_by_wall = {}
            for item in holes:
                if not isinstance(item, dict):
                    continue
                enabled = item.get("enabled", True)
                if isinstance(enabled, str):
                    enabled = enabled.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
                if not enabled:
                    continue
                wall = str(item.get("wall", "?") or "?").strip().lower()
                target = wallpaper_by_wall if item.get("wallpaper_generated", False) else holes_by_wall
                target[wall] = target.get(wall, 0) + 1

            texts_by_wall = {}
            for item in texts:
                if not isinstance(item, dict):
                    continue
                enabled = item.get("enabled", True)
                if isinstance(enabled, str):
                    enabled = enabled.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
                if not enabled:
                    continue
                wall = str(item.get("wall", "?") or "?").strip().lower()
                texts_by_wall[wall] = texts_by_wall.get(wall, 0) + 1

            return {
                "wallpaper": wallpaper_by_wall,
                "holes": holes_by_wall,
                "texts": texts_by_wall,
                "display": bool(params.get("lid_display_enabled", False)),
                "front_panel": bool(params.get("front_panel_enabled", False)),
                "back_panel": bool(params.get("back_panel_enabled", False)),
            }

        @staticmethod
        def _format_f6_profile_wall_counts(values):
            if not values:
                return "brak"
            return ", ".join(f"{key}:{values[key]}" for key in sorted(values))

        def _write_f6_profile_report(self, report_path, params, results, total_elapsed):
            stats = self._f6_profile_feature_stats(params)
            lines = [
                "CaseLab 3D — PROFIL F6 CZĘŚCI",
                f"Wersja: {getattr(self, 'APP_VERSION', '') or 'FIX278W1745O7'}",
                f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                f"Łączny czas profilowania: {total_elapsed:.2f} s",
                "",
                "KONTEKST PROJEKTU",
                "Tapeta wg ścian: " + self._format_f6_profile_wall_counts(stats["wallpaper"]),
                "Pozostałe otwory wg ścian: " + self._format_f6_profile_wall_counts(stats["holes"]),
                "Napisy wg ścian: " + self._format_f6_profile_wall_counts(stats["texts"]),
                f"Wyświetlacz LID: {'tak' if stats['display'] else 'nie'}",
                f"Panel FRONT: {'tak' if stats['front_panel'] else 'nie'}",
                f"Panel BACK: {'tak' if stats['back_panel'] else 'nie'}",
                "",
                "WYNIKI — pełna jakość fn każdej części",
            ]
            for item in sorted(results, key=lambda row: row.get("elapsed_s", 0.0), reverse=True):
                tri = item.get("triangles")
                tri_text = str(tri) if tri is not None else "?"
                openscad_s = item.get("openscad_s")
                openscad_text = f"{openscad_s:.2f}s" if isinstance(openscad_s, (int, float)) else "?"
                lines.append(
                    f"- {item['label']} [{item['mode']}]: wall={item['elapsed_s']:.2f}s; "
                    f"OpenSCAD={openscad_text}; Simple={item.get('simple', '?')}; "
                    f"tri={tri_text}; status={item.get('status', '?')}"
                )
            if results:
                slowest = max(results, key=lambda row: row.get("elapsed_s", 0.0))
                lines.extend([
                    "",
                    f"NAJCIĘŻSZA CZĘŚĆ: {slowest['label']} [{slowest['mode']}] — {slowest['elapsed_s']:.2f} s",
                    "To jest pierwszy kandydat do cache dokładnego STL i dalszej optymalizacji.",
                ])
            export_fs(self).store_text(report_path, "\n".join(lines) + "\n", encoding="utf-8")
            latest = report_path.parent / "F6_PROFILE_LATEST.txt"
            try:
                shutil.copy2(report_path, latest)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return report_path

        def open_latest_f6_profile_report(self):
            path = self.get_output_dir() / "F6_PROFILE" / "F6_PROFILE_LATEST.txt"
            if not path.is_file():
                self.ui.messagebox.showinfo("Profil F6", "Brak raportu. Najpierw uruchom „Profiluj części”.")
                return
            try:
                if os.name == "nt":
                    os.startfile(str(path))
                else:
                    webbrowser.open(path.resolve().as_uri())
            except Exception as exc:
                self.ui.messagebox.showerror("Profil F6", f"Nie udało się otworzyć raportu:\n{exc}")

        def profile_f6_parts(self):
            """W1745O6: zmierz dokładny render każdej aktywnej części osobno.

            Profil jest celowo uruchamiany ręcznie. Każda część jest generowana z
            pełnym fn projektu, więc wynik pokazuje rzeczywisty koszt CGAL i może
            służyć do zaprojektowania cache dokładnych STL bez zgadywania.
            """
            if getattr(self, "_print_progress_state", None):
                return
            if not self.ensure_export_preflight("Profil F6 części"):
                return
            try:
                if not self.commit_pending_element_editors("Profil F6 części", parent=self, interactive=False):
                    return
                params = self.read_params()
                modes = list(self.get_complete_stl_export_modes(params))
                if not modes:
                    self.ui.messagebox.showinfo("Profil F6", "Brak aktywnych części do profilowania.")
                    return
                names = "\n".join(f"• {label}" for _mode, label in modes)
                if not self.ui.messagebox.askyesno(
                    "Profil F6 — pełna jakość",
                    "Program wyrenderuje każdą aktywną część osobno z pełnym fn.\n"
                    "Operacja może potrwać kilka minut, ale można ją anulować.\n\n"
                    f"Części ({len(modes)}):\n{names}\n\nKontynuować?",
                ):
                    return
                openscad = self.get_openscad_executable()
            except Exception as exc:
                self.ui.messagebox.showerror("Profil F6", str(exc))
                self.write_log(f"BŁĄD Profil F6: {exc}")
                return

            report_dir = self.get_output_dir() / "F6_PROFILE"
            export_fs(self).ensure_dir(report_dir, parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            report_path = report_dir / f"F6_PROFILE_{stamp}.txt"
            results = []
            cancelled = False
            total_started = time.monotonic()

            self._open_print_package_progress()
            try:
                with export_fs(self).temporary_directory_name(prefix="caselab_f6_profile_") as tmp_name:
                    tmp_dir = Path(tmp_name)
                    for idx, (mode, label) in enumerate(modes, start=1):
                        self._set_print_progress(
                            title="Profil F6 — dokładne części",
                            detail=f"{idx}/{len(modes)}: {label} [{mode}] — pełna jakość",
                            current=idx,
                            total=len(modes),
                        )
                        params_mode = copy.deepcopy(params)
                        # O4/O6: profil części ma zawsze pełny fn, niezależnie od
                        # ustawienia szybkiego assembly.
                        params_mode["_assembly_f6_fn_cap"] = 0
                        params_mode["_assembly_f6_quality_label"] = "profil pełny"
                        scad_path = tmp_dir / f"profile_{idx:02d}_{mode}.scad"
                        stl_path = tmp_dir / f"profile_{idx:02d}_{mode}.stl"
                        try:
                            scad_code = self.project_controller.generate_scad(params_mode, mode)
                            self.scad_service.write_text_atomic(scad_path, scad_code)
                            started = time.monotonic()
                            result = self.run_openscad_stl_export(
                                openscad,
                                scad_path,
                                stl_path,
                                timeout=1800,
                                stage_text=f"Profil F6: {label}",
                            )
                            elapsed = time.monotonic() - started
                            combined = (result.stdout or "") + "\n" + (result.stderr or "")
                            openscad_s, simple = self._parse_f6_profile_openscad_summary(combined)
                            valid, validation_error = self._validate_stl_file(stl_path)
                            ok = bool(result.returncode == 0 and valid)
                            item = {
                                "mode": mode,
                                "label": label,
                                "elapsed_s": elapsed,
                                "openscad_s": openscad_s,
                                "simple": simple,
                                "triangles": self._f6_profile_triangle_count(stl_path) if valid else None,
                                "status": "OK" if ok else (validation_error or f"returncode={result.returncode}"),
                            }
                            results.append(item)
                            self.write_log(
                                f"W1745O6 Profil F6 {label} [{mode}]: {elapsed:.2f} s; "
                                f"Simple={simple}; status={item['status']}"
                            )
                        except PrintExportCancelled:
                            cancelled = True
                            self.write_log("INFO: Profil F6 anulowany przez użytkownika")
                            break
                        except Exception as exc:
                            results.append({
                                "mode": mode,
                                "label": label,
                                "elapsed_s": 0.0,
                                "openscad_s": None,
                                "simple": "?",
                                "triangles": None,
                                "status": f"BŁĄD: {exc}",
                            })
                            self.write_log(f"BŁĄD Profil F6 {label} [{mode}]: {exc}")
            finally:
                self._close_print_package_progress()

            total_elapsed = time.monotonic() - total_started
            try:
                self._write_f6_profile_report(report_path, params, results, total_elapsed)
            except Exception as exc:
                self.write_log(f"UWAGA: nie zapisano raportu Profil F6: {exc}")

            good = [row for row in results if row.get("status") == "OK"]
            if good:
                slowest = max(good, key=lambda row: row.get("elapsed_s", 0.0))
                summary = (
                    f"Najcięższa: {slowest['label']} — {slowest['elapsed_s']:.1f} s | "
                    f"raport: {report_path.name}"
                )
                try:
                    self.f6_profile_status_var.set(summary)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                summary = "Brak poprawnie ukończonych części."

            if cancelled:
                self.ui.messagebox.showinfo(
                    "Profil F6 anulowany",
                    f"Zapisano wyniki ukończonych części: {len(good)}/{len(modes)}.\n\nRaport:\n{report_path.resolve()}",
                )
                return

            details = "\n".join(
                f"{row['label']}: {row['elapsed_s']:.1f} s ({row.get('status', '?')})"
                for row in sorted(results, key=lambda item: item.get("elapsed_s", 0.0), reverse=True)
            )
            self.ui.messagebox.showinfo(
                "Profil F6 gotowy",
                f"{details}\n\n{summary}\n\nRaport:\n{report_path.resolve()}",
            )


        # ==================================================================
        # W1745O7 — CACHE DOKŁADNYCH STL + RÓWNOLEGŁY RENDER CZĘŚCI
        # ==================================================================
        def _exact_cache_dir(self):
            path = self.get_output_dir() / "EXACT_STL_CACHE"
            export_fs(self).ensure_dir(path, parents=True, exist_ok=True)
            return path

        def _exact_cache_manifest_path(self):
            return self._exact_cache_dir() / "manifest.json"

        def _load_exact_cache_manifest(self):
            path = self._exact_cache_manifest_path()
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("parts"), dict):
                    return data
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return {"schema_version": 1, "parts": {}}

        def _save_exact_cache_manifest(self, manifest):
            path = self._exact_cache_manifest_path()
            tmp = path.with_suffix(".json.tmp")
            export_fs(self).store_text(tmp, json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            export_fs(self).replace(tmp, path)
            return path

        @staticmethod
        def _exact_cache_fingerprint(mode, scad_code):
            payload = ("CaseLab exact STL cache v1\n" + str(mode) + "\n" + str(scad_code)).encode("utf-8")
            return hashlib.sha256(payload).hexdigest()

        @staticmethod
        def _exact_cache_item_wall(item):
            if not isinstance(item, dict):
                return ""
            return str(item.get("wall") or item.get("side") or item.get("surface") or "").strip().lower()

        @staticmethod
        def _exact_cache_item_enabled(item):
            """Czy element faktycznie uczestniczy w geometrii."""
            if not isinstance(item, dict):
                return False
            value = item.get("enabled", True)
            if isinstance(value, str):
                return value.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
            return bool(value)

        @classmethod
        def _exact_cache_side_feature_z_span(cls, item):
            """W1745O7D: konserwatywna obwiednia Z elementu ściany pionowej.

            Dla obróconych prostokątów/owali/szczelin używamy AABB po obrocie,
            tak samo jak generator przy testach przecięcia panelu. Dla figur
            nieregularnych (HEX/diamond) prostokątna obwiednia jest celowo nieco
            większa od realnej geometrii — może dać dodatkowy rebuild, ale nie
            pozwoli błędnie zachować starego STL.
            """
            if not isinstance(item, dict):
                return None
            try:
                wall = cls._exact_cache_item_wall(item)
                if wall not in {
                    "front", "back", "left", "right",
                    "front_inside", "back_inside", "left_inside", "right_inside",
                }:
                    return None
                import math
                z = float(item.get("z", 0.0) or 0.0)
                w = abs(float(item.get("w", 0.0) or 0.0))
                h = abs(float(item.get("h", 0.0) or 0.0))
                if str(item.get("type", "") or "").strip().lower() == "circle":
                    h = w
                angle = float(item.get("rotate", item.get("rotation", 0.0)) or 0.0)
                a = math.radians(angle)
                half_z = (w * abs(math.sin(a)) + h * abs(math.cos(a))) / 2.0
                # Zabezpieczenie starych/niepełnych rekordów. Brak wymiaru nie
                # oznacza punktu — lepiej dopuścić mały konserwatywny zakres.
                half_z = max(half_z, 0.001)
                return z - half_z, z + half_z
            except Exception:
                return None

        @classmethod
        def _exact_cache_shell_hole_relevant(cls, item, mode, params):
            """Czy otwór może zmienić wskazaną poziomą połówkę obudowy.

            Kluczowa zasada O7C: FRONT/BACK/LEFT/RIGHT są dzielone przestrzennie
            według Z. Element całkowicie pod linią podziału nie unieważnia
            half_upper, a element całkowicie nad nią nie unieważnia half_lower.
            Element przecinający styk (lub leżący bardzo blisko niego) pozostaje
            celowo w fingerprintach obu połówek.
            """
            if not cls._exact_cache_item_enabled(item):
                return False
            mode = str(mode or "")
            if mode not in {"half_lower", "half_upper"}:
                return True
            p = params if isinstance(params, dict) else {}
            wall = cls._exact_cache_item_wall(item)

            lower_only = {"bottom", "bottom_inside", "case_bottom", "body_bottom"}
            upper_only = {"lid", "lid_inside", "top", "top_inside"}
            if wall in lower_only:
                return mode == "half_lower"
            if wall in upper_only:
                return mode == "half_upper"

            # W1746A1: otwory panel_front/panel_back w trybie scalonym są
            # fizycznie częścią dolnego BODY, nawet gdy sam obrys panelu wychodzi
            # ponad shell_split_z. Zmiana otworu nie zmienia wybrania LID — to
            # zależy wyłącznie od pozycji/wymiarów panelu (parametry bazowe).
            if wall == "panel_front" and str(p.get("front_panel_mount", "") or "").strip().lower() == "scalony — udawany panel w ścianie":
                return mode == "half_lower"
            if wall == "panel_back" and str(p.get("back_panel_mount", "") or "").strip().lower() == "scalony — udawany panel w ścianie":
                return mode == "half_lower"

            side_walls = {
                "front", "back", "left", "right",
                "front_inside", "back_inside", "left_inside", "right_inside",
            }
            if wall in side_walls:
                span = cls._exact_cache_side_feature_z_span(item)
                if span is None:
                    return True
                try:
                    case_h = max(float(p.get("case_h", 0.0) or 0.0), 0.0)
                    split = float(p.get("shell_split_z", case_h / 2.0) or case_h / 2.0)
                    # Mały pas bezpieczeństwa wokół styku uwzględnia tolerancję
                    # pióro/rowek i niedokładności zaokrągleń/AABB. Nie wpływa na
                    # typowe wzory położone wyraźnie w jednej połówce.
                    clearance = max(float(p.get("shell_joint_clearance", 0.30) or 0.0), 0.0)
                    guard = max(0.10, clearance + 0.10)
                    z0, z1 = span
                    if mode == "half_lower":
                        return z0 <= split + guard
                    return z1 >= split - guard
                except Exception:
                    return True

            # Otwory panel_front/panel_back oraz nieznane/historyczne powierzchnie
            # pozostają konserwatywnie zależnością obu połówek. Generator paneli
            # ma specjalne obejścia styku, więc nie zgadujemy ich wpływu po Z.
            return True

        @classmethod
        def _exact_cache_shell_text_relevant(cls, item, mode):
            """Bezpieczne filtrowanie napisów dla dwóch połówek.

            Napisy na dnie/LID mają jednoznacznego właściciela. Napisy pionowe
            zostawiamy w obu fingerprintach, ponieważ rzeczywisty bbox glifów
            zależy od fontu i wyrównania — tutaj bezpieczeństwo jest ważniejsze
            od dodatkowego HIT-u.
            """
            if not cls._exact_cache_item_enabled(item):
                return False
            wall = cls._exact_cache_item_wall(item)
            if wall in {"bottom", "bottom_inside", "case_bottom", "body_bottom"}:
                return mode == "half_lower"
            if wall in {"lid", "lid_inside", "top", "top_inside"}:
                return mode == "half_upper"
            return True

        @classmethod
        def _exact_cache_spatial_half_fingerprint(cls, mode, params):
            """W1745O7D: fingerprint przestrzenny dla half_lower/half_upper.

            Wszystkie parametry skalarne pozostają wspólne i konserwatywne — ich
            zmiana przebuduje obie połówki. Rozdzielamy tylko listy otworów wg
            realnego zakresu Z oraz jednoznaczne elementy BOTTOM/LID. Dzięki temu
            usunięcie fragmentu wzoru wyłącznie w jednej strefie Z może dać 5/6 HIT.
            """
            p = params if isinstance(params, dict) else {}
            dynamic_keys = {"holes", "hole_items", "texts", "text_items"}
            base = {}
            for key, value in p.items():
                skey = str(key)
                if skey in dynamic_keys or skey.endswith("_scad"):
                    continue
                base[skey] = value

            holes = []
            for name in ("holes", "hole_items"):
                candidate = p.get(name)
                if isinstance(candidate, list):
                    holes = [
                        item for item in candidate
                        if isinstance(item, dict) and cls._exact_cache_shell_hole_relevant(item, mode, p)
                    ]
                    break

            texts = []
            for name in ("texts", "text_items"):
                candidate = p.get(name)
                if isinstance(candidate, list):
                    texts = [
                        item for item in candidate
                        if isinstance(item, dict) and cls._exact_cache_shell_text_relevant(item, mode)
                    ]
                    break

            payload = {
                "schema": 3,
                "mode": str(mode or ""),
                "base": base,
                "holes": holes,
                "texts": texts,
            }
            raw = json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                default=str,
            ).encode("utf-8")
            return hashlib.sha256(b"CaseLab exact STL spatial half cache v3\n" + raw).hexdigest()

        @classmethod
        def _exact_cache_component_fingerprint(cls, mode, params, scad_code):
            """W1745O7D: component-aware + spatial-Z fingerprint cache STL.

            - half_lower / half_upper: przestrzenny fingerprint elementów ścian
              pionowych; elementy daleko od styku należą tylko do swojej połówki,
            - body / lid w klasycznym trybie: nadal pełny SCAD (bezpieczny fallback),
            - panele/ramka/klapka: komponentowy fingerprint z O7B.
            """
            mode = str(mode or "")
            if mode in {"half_lower", "half_upper"}:
                return cls._exact_cache_spatial_half_fingerprint(mode, params)
            if mode in {"body", "lid"}:
                return cls._exact_cache_fingerprint(mode, scad_code)

            p = params if isinstance(params, dict) else {}

            def selected_keys(prefixes=(), exact=()):
                out = {}
                for key, value in p.items():
                    skey = str(key)
                    if skey in exact or any(skey.startswith(pref) for pref in prefixes):
                        if skey.endswith("_scad"):
                            continue
                        out[skey] = value
                return out

            def filtered_items(source_names, allowed_walls):
                # Z158: aliasy (np. texts/text_items) są równorzędne. Pusta
                # pierwsza lista nie może zasłonić danych z drugiej, bo wtedy
                # fingerprint cache nie widział napisu i mógł zwrócić stary STL.
                src, positions = [], {}
                for name in source_names:
                    candidate = p.get(name)
                    if not isinstance(candidate, list):
                        continue
                    for item in candidate:
                        if not isinstance(item, dict):
                            continue
                        explicit = str(item.get("id") or item.get("_core_id") or "").strip()
                        identity = ("id", explicit) if explicit else (
                            "legacy", cls._exact_cache_item_wall(item),
                            str(item.get("text", item.get("label", item.get("name", "")))),
                            item.get("x", 0), item.get("y", 0), item.get("z", 0),
                            item.get("size", 0), item.get("mode", item.get("feature_mode", "")),
                        )
                        if identity in positions:
                            idx = positions[identity]
                            src[idx] = {**src[idx], **item}
                        else:
                            positions[identity] = len(src)
                            src.append(dict(item))
                return [
                    item for item in src
                    if cls._exact_cache_item_wall(item) in allowed_walls
                    and cls._exact_cache_item_enabled(item)
                ]

            payload = {"schema": 2, "mode": mode}

            if mode == "panel_front":
                payload["params"] = selected_keys(
                    prefixes=("front_panel_", "panel_"),
                    exact=("fn", "clearance", "pcb_board_w"),
                )
                walls = {"panel_front"}
                if bool(p.get("front_panel_copy_holes", True)):
                    walls.add("front")
                payload["holes"] = filtered_items(("holes", "hole_items"), walls)
                payload["texts"] = filtered_items(("texts", "text_items"), {"panel_front"})

            elif mode == "panel_back":
                payload["params"] = selected_keys(
                    prefixes=("back_panel_", "panel_"),
                    exact=("fn", "clearance", "pcb_board_w"),
                )
                walls = {"panel_back"}
                if bool(p.get("back_panel_copy_holes", True)):
                    walls.add("back")
                payload["holes"] = filtered_items(("holes", "hole_items"), walls)
                payload["texts"] = filtered_items(("texts", "text_items"), {"panel_back"})

            elif mode == "display_clamp":
                payload["params"] = selected_keys(
                    prefixes=("lid_display_clamp_",),
                    exact=(
                        "fn", "clearance", "lid_display_enabled",
                        "lid_display_screw_spacing_x", "lid_display_screw_spacing_y",
                    ),
                )

            elif mode in {"display_bezel", "display_bezel_fit_test", "display_bezel_fit_segment"}:
                payload["params"] = selected_keys(
                    prefixes=("lid_display_bezel_",),
                    exact=(
                        "fn", "lid_display_enabled",
                        "lid_display_window_w", "lid_display_window_h",
                    ),
                )

            elif mode == "battery_cover":
                payload["params"] = selected_keys(
                    prefixes=("battery_lipo_hatch_",),
                    exact=(
                        "fn", "battery_lipo_enabled",
                        "battery_lipo_w", "battery_lipo_l",
                    ),
                )

            else:
                return cls._exact_cache_fingerprint(mode, scad_code)

            raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
            return hashlib.sha256(b"CaseLab exact STL component cache v2\n" + raw).hexdigest()

        def _exact_cache_previous_cache_dirs(self):
            """W1745O7D: znajdź cache STL w sąsiednich paczkach CaseLab 3D.

            Typowy sposób testowania kolejnych buildów to rozpakowanie ich obok
            siebie w katalogu Pobrane.  Cache O7/O7A/O7B/O7C znajdował się wewnątrz
            konkretnej paczki, więc każda nowa wersja wymuszała kosztowny warm-up.
            O7D potrafi bezpiecznie odzyskać *wyłącznie* części o identycznym
            fingerprintcie.  Samo znalezienie pliku o tej samej nazwie nigdy nie
            wystarcza do importu.
            """
            try:
                current_cache = Path(self._exact_cache_dir()).resolve()
                output_dir = current_cache.parent
                current_root = output_dir.parent
                parent = current_root.parent
            except Exception:
                return []

            # Automatyczne skanowanie dotyczy tylko standardowego układu
            # <paczka>/output/EXACT_STL_CACHE.  Przy własnym katalogu wyjściowym
            # nie zgadujemy, gdzie użytkownik trzyma inne projekty.
            if output_dir.name.lower() != "output":
                return []
            if not current_root.name.lower().startswith("caselab3d_"):
                return []

            candidates = []
            try:
                for sibling in parent.iterdir():
                    try:
                        if not sibling.is_dir() or sibling.resolve() == current_root:
                            continue
                        if not sibling.name.lower().startswith("caselab3d_"):
                            continue
                        cache = sibling / "output" / "EXACT_STL_CACHE"
                        manifest = cache / "manifest.json"
                        if manifest.is_file():
                            candidates.append((manifest.stat().st_mtime, cache))
                    except Exception:
                        continue
            except Exception:
                return []

            candidates.sort(key=lambda item: item[0], reverse=True)
            # Kilkanaście ostatnich paczek w zupełności wystarcza, a chroni przed
            # kosztownym skanowaniem bardzo starego katalogu Downloads.
            return [cache for _mtime, cache in candidates[:16]]

        def _exact_cache_try_migrate_previous(self, manifest, entries):
            """W1745O7D: importuj zgodne STL ze starszej paczki bez renderowania.

            Warunki importu są celowo rygorystyczne:
            1) identyczny mode,
            2) identyczny SHA-256 fingerprint aktualnej części,
            3) źródłowy STL przechodzi tę samą walidację co lokalny cache.
            Dopiero wtedy plik jest kopiowany atomowo do cache bieżącej wersji.
            """
            misses = [entry for entry in entries if not entry.get("hit")]
            self._last_exact_cache_migrated_count = 0
            self._last_exact_cache_migrated_sources = []
            if not misses:
                return 0

            current_cache = Path(self._exact_cache_dir())
            parts = manifest.setdefault("parts", {})
            migrated = 0
            source_names = []

            for previous_cache in self._exact_cache_previous_cache_dirs():
                if not misses:
                    break
                previous_manifest_path = Path(previous_cache) / "manifest.json"
                try:
                    previous_manifest = json.loads(previous_manifest_path.read_text(encoding="utf-8"))
                    previous_parts = previous_manifest.get("parts", {})
                    if not isinstance(previous_parts, dict):
                        continue
                except Exception:
                    continue

                remaining = []
                used_here = False
                for entry in misses:
                    mode = str(entry.get("mode") or "")
                    old = previous_parts.get(mode, {})
                    if not isinstance(old, dict) or old.get("fingerprint") != entry.get("fingerprint"):
                        remaining.append(entry)
                        continue

                    source_stl = Path(previous_cache) / str(old.get("stl") or f"{mode}.stl")
                    valid, _error = self._validate_stl_file(source_stl)
                    if not valid:
                        remaining.append(entry)
                        continue

                    destination = Path(entry["stl_path"])
                    temp = destination.with_name(destination.name + ".migrating")
                    try:
                        export_fs(self).ensure_dir(destination.parent, parents=True, exist_ok=True)
                        shutil.copy2(source_stl, temp)
                        valid_copy, _copy_error = self._validate_stl_file(temp)
                        if not valid_copy:
                            raise ValueError("skopiowany STL nie przeszedł walidacji")
                        export_fs(self).replace(temp, destination)
                        # SCAD zapisujemy z bieżącego generatora; nie kopiujemy
                        # starego źródła tylko dlatego, że wynik STL jest zgodny.
                        self.scad_service.write_text_atomic(Path(entry["scad_path"]), entry["scad_code"])
                    except Exception:
                        try:
                            export_fs(self).delete_path(temp, missing_ok=True)
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                        remaining.append(entry)
                        continue

                    now = datetime.now().isoformat(timespec="seconds")
                    parts[mode] = {
                        "label": entry.get("label", mode),
                        "fingerprint": entry.get("fingerprint"),
                        "stl": destination.name,
                        "scad": Path(entry["scad_path"]).name,
                        "elapsed_s": old.get("elapsed_s"),
                        "openscad_s": old.get("openscad_s"),
                        "simple": old.get("simple", "?"),
                        "triangles": old.get("triangles"),
                        "built_at": old.get("built_at"),
                        "migrated_at": now,
                        "migrated_from": Path(previous_cache).parent.parent.name,
                    }
                    entry["hit"] = True
                    entry["migrated"] = True
                    entry["migrated_from"] = parts[mode]["migrated_from"]
                    migrated += 1
                    used_here = True

                if used_here:
                    source_names.append(Path(previous_cache).parent.parent.name)
                misses = remaining

            if migrated:
                manifest.update({
                    "schema_version": max(int(manifest.get("schema_version", 1) or 1), 1),
                    "app_version": getattr(self, "APP_VERSION", "FIX278W1746B3Z"),
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                    "last_migration_count": migrated,
                    "last_migration_sources": source_names,
                })
                self._save_exact_cache_manifest(manifest)
                try:
                    self.write_log(
                        "W1745O7D cache migration: zaimportowano "
                        f"{migrated} części z: {', '.join(source_names)}"
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self._last_exact_cache_migrated_count = migrated
            self._last_exact_cache_migrated_sources = source_names
            return migrated

        def _exact_cache_prepare_parts(self, params, modes):
            cache_dir = self._exact_cache_dir()
            manifest = self._load_exact_cache_manifest()
            entries = []
            for mode, label in modes:
                p = copy.deepcopy(params)
                # Cache zawsze odpowiada pełnej jakości wydruku.
                p["_assembly_f6_fn_cap"] = 0
                p["_assembly_f6_quality_label"] = "exact-cache-full"
                # Ustawienia samego widoku assembly nie zmieniają geometrii osobnego STL.
                # Kanonizujemy je, aby obrót/kolor/układ podglądu nie unieważniał cache.
                p["scad_preview_layout"] = "Złożone — bez szczeliny"
                p["scad_preview_lid_orientation"] = "Montażowa"
                p["scad_preview_style"] = "Techniczny kolorowy"
                p["scad_preview_show_body"] = True
                p["scad_preview_show_lid"] = True
                p["scad_preview_show_pcb"] = False
                p["scad_preview_show_panels"] = False
                p["scad_preview_panels_mode"] = "Osadzone w obudowie"
                p["scad_preview_show_display_clamp"] = False
                p["scad_preview_show_battery_cover"] = False
                p["scad_preview_show_lightpipe"] = False
                scad_code = self.project_controller.generate_scad(p, mode)
                fingerprint = self._exact_cache_component_fingerprint(mode, p, scad_code)
                scad_path = cache_dir / f"{mode}.scad"
                stl_path = cache_dir / f"{mode}.stl"
                old = manifest.get("parts", {}).get(mode, {})
                valid, _err = self._validate_stl_file(stl_path)
                hit = bool(old.get("fingerprint") == fingerprint and valid)
                entries.append({
                    "mode": mode,
                    "label": label,
                    "scad_code": scad_code,
                    "fingerprint": fingerprint,
                    "scad_path": scad_path,
                    "stl_path": stl_path,
                    "hit": hit,
                    "old": old,
                })
            # W1745O7D: nowa paczka może odzyskać zgodne, pełno-jakościowe STL
            # ze starszej paczki stojącej obok. Fingerprint pozostaje jedynym
            # kryterium zgodności geometrii.
            self._exact_cache_try_migrate_previous(manifest, entries)
            return manifest, entries

        def _run_exact_cache_worker(self, openscad, entry, use_manifold=False, timeout=1800):
            """Worker exact-cache przez wspólny ScadEngineProcessRunner R2.3."""
            mode = entry["mode"]
            scad_path = Path(entry["scad_path"])
            stl_path = Path(entry["stl_path"])
            temp_stl = stl_path.with_name(stl_path.stem + ".rendering.stl")
            self.scad_service.write_text_atomic(scad_path, entry["scad_code"])
            try:
                if temp_stl.exists():
                    export_fs(self).delete_path(temp_stl)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            commands = []
            if use_manifold:
                commands.append([openscad, "--backend=Manifold", "-o", str(temp_stl), str(scad_path)])
            commands.append([openscad, "-o", str(temp_stl), str(scad_path)])
            started = time.monotonic()
            last_text = ""
            last_code = 1

            lock = getattr(self, "_exact_cache_process_lock", None)
            if lock is None:
                lock = threading.Lock()
                self._exact_cache_process_lock = lock

            for cmd in commands:
                holder = {"process": None}

                def on_start(process):
                    holder["process"] = process
                    with lock:
                        processes = getattr(self, "_exact_cache_processes", set())
                        processes.add(process)
                        self._exact_cache_processes = processes

                def on_finish():
                    process = holder.get("process")
                    if process is not None:
                        try:
                            with lock:
                                self._exact_cache_processes.discard(process)
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                def cancelled():
                    state = getattr(self, "_print_progress_state", None)
                    return bool(state and state.get("cancel_requested"))

                elapsed = time.monotonic() - started
                remaining = float(timeout) - elapsed if timeout is not None else None
                if remaining is not None and remaining <= 0:
                    return {"mode": mode, "ok": False, "error": "timeout", "elapsed_s": elapsed}
                try:
                    completed = self.scad_process_runner.run_polled_capture(
                        cmd,
                        timeout=remaining,
                        cancel_requested=cancelled,
                        poll_interval=0.15,
                        on_start=on_start,
                        on_finish=on_finish,
                    )
                except ProcessCancelledError:
                    return {"mode": mode, "ok": False, "cancelled": True, "elapsed_s": time.monotonic()-started}
                except subprocess.TimeoutExpired:
                    return {"mode": mode, "ok": False, "error": "timeout", "elapsed_s": time.monotonic()-started}

                last_code = completed.returncode
                last_text = (completed.stdout or "") + "\n" + (completed.stderr or "")

                valid, validation_error = self._validate_stl_file(temp_stl)
                if last_code == 0 and valid:
                    export_fs(self).replace(temp_stl, stl_path)
                    openscad_s, simple = self._parse_f6_profile_openscad_summary(last_text)
                    return {
                        "mode": mode,
                        "ok": True,
                        "elapsed_s": time.monotonic()-started,
                        "openscad_s": openscad_s,
                        "simple": simple,
                        "triangles": self._f6_profile_triangle_count(stl_path),
                        "log": last_text,
                    }
                try:
                    if temp_stl.exists():
                        export_fs(self).delete_path(temp_stl)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                last_text += "\nWalidacja STL: " + str(validation_error)

            return {"mode": mode, "ok": False, "error": last_text[-1800:], "elapsed_s": time.monotonic()-started}

        def _build_exact_cached_assembly_scad(self, params, entries):
            """Złożenie mechanicznych części z gotowych STL — bez ponownego CGAL dla brył źródłowych."""
            by_mode = {e["mode"]: e for e in entries if Path(e["stl_path"]).is_file()}
            def qpath(path):
                return str(Path(path).resolve()).replace("\\", "/").replace('"', '\\"')
            def imp(mode, color_name=None, alpha=1.0, transform=""):
                e = by_mode.get(mode)
                if not e: return ""
                prefix = transform + " " if transform else ""
                color = f'color("{color_name}", {float(alpha):.3f}) ' if color_name else ""
                return f'{prefix}{color}import("{qpath(e["stl_path"])}", convexity=10);'

            case_w=float(params.get("case_w",80)); case_l=float(params.get("case_l",100)); case_h=float(params.get("case_h",30))
            split=float(params.get("shell_split_z", case_h/2)); gap=float(params.get("shell_preview_gap",12))
            upper_h=max(case_h-split,0.01); lid_th=float(params.get("lid_th",2))
            layout=str(params.get("scad_preview_layout","Pionowo — jedna nad drugą"))
            orient=str(params.get("scad_preview_lid_orientation","Montażowa"))
            style=str(params.get("scad_preview_style","Techniczny kolorowy"))
            alpha=0.38 if style=="Półprzezroczysty" else 1.0
            body_color="gainsboro" if style=="Jednolity" else "lightsteelblue"
            lid_color="gainsboro" if style=="Jednolity" else "#FFD400"
            two=self.is_two_halves_mode(params.get("shell_construction_mode","klasyczna BODY + LID"))
            lower_mode="half_lower" if two else "body"; upper_mode="half_upper" if two else "lid"
            show_body=bool(params.get("scad_preview_show_body",True)); show_lid=bool(params.get("scad_preview_show_lid",True))
            lines=["// CaseLab 3D W1745O7 — exact cached STL assembly", "$fn=24;", ""]
            if show_body:
                lines.append(imp(lower_mode, body_color, alpha))
            if show_lid:
                if two:
                    if layout=="Obok siebie":
                        tr=f"translate([{case_w+gap},0,{upper_h if orient=='Wnętrzem do góry' else 0}])"
                        if orient=="Wnętrzem do góry": tr += " rotate([180,0,0])"
                    elif layout=="Złożone — bez szczeliny": tr=f"translate([0,0,{split}])"
                    else:
                        z=split+gap+(upper_h if orient=='Wnętrzem do góry' else 0)
                        tr=f"translate([0,0,{z}])" + (" rotate([180,0,0])" if orient=='Wnętrzem do góry' else "")
                else:
                    if layout=="Obok siebie":
                        tr=f"translate([{case_w+gap},0,{lid_th if orient=='Wnętrzem do góry' else 0}])" + (" rotate([180,0,0])" if orient=='Wnętrzem do góry' else "")
                    elif layout=="Złożone — bez szczeliny": tr=f"translate([0,0,{case_h}])"
                    else:
                        z=case_h+gap+(lid_th if orient=='Wnętrzem do góry' else 0)
                        tr=f"translate([0,0,{z}])" + (" rotate([180,0,0])" if orient=='Wnętrzem do góry' else "")
                lines.append(imp(upper_mode, lid_color, alpha, tr))

            helper_x=case_w+max(gap,12)+18
            if bool(params.get("scad_preview_show_panels",False)):
                panel_mode=str(params.get("scad_preview_panels_mode","Osadzone w obudowie"))
                pth=float(params.get("panel_th",1.5))
                if panel_mode in {"Osadzone w obudowie","Osadzone i osobno"}:
                    if bool(params.get("front_panel_enabled",False)) and str(params.get("front_panel_mount","")).strip().lower() != "scalony — udawany panel w ścianie":
                        lines.append(imp("panel_front","gold",1.0,f"translate([{float(params.get('front_panel_x',0))},{-case_l/2+pth/2},{float(params.get('front_panel_z',0))}])"))
                    if bool(params.get("back_panel_enabled",False)) and str(params.get("back_panel_mount","")).strip().lower() != "scalony — udawany panel w ścianie":
                        lines.append(imp("panel_back","palegreen",1.0,f"translate([{float(params.get('back_panel_x',0))},{case_l/2-pth/2},{float(params.get('back_panel_z',0))}])"))
                if panel_mode in {"Pokazane osobno","Osadzone i osobno"}:
                    mh=max(float(params.get("front_panel_h",0)),float(params.get("back_panel_h",0)))
                    if bool(params.get("front_panel_enabled",False)) and str(params.get("front_panel_mount","")).strip().lower() != "scalony — udawany panel w ścianie": lines.append(imp("panel_front","gold",1.0,f"translate([{helper_x},{-mh},0])"))
                    if bool(params.get("back_panel_enabled",False)) and str(params.get("back_panel_mount","")).strip().lower() != "scalony — udawany panel w ścianie": lines.append(imp("panel_back","palegreen",1.0,f"translate([{helper_x},{mh},0])"))
            if bool(params.get("scad_preview_show_display_clamp",True)) and "display_clamp" in by_mode:
                lines.append(imp("display_clamp",None,1.0,f"translate([{helper_x},{-case_l/2-float(params.get('lid_display_clamp_h',0))-14},0])"))
            if "display_bezel" in by_mode:
                lines.append(imp("display_bezel","orange",1.0,f"translate([{helper_x},{case_l/2+float(params.get('lid_display_bezel_outer_h',0))+14},0])"))
            if bool(params.get("scad_preview_show_battery_cover",True)) and "battery_cover" in by_mode:
                cut_l=max(float(params.get("battery_lipo_l",0))+2*float(params.get("battery_lipo_hatch_margin",0)),4)
                sd=max(float(params.get("battery_lipo_hatch_screw_d",1)),1.0)
                hd=max(sd*2,4.2) if bool(params.get("battery_lipo_hatch_screw_enabled",False)) else 0
                ext=hd/2+1.0 if bool(params.get("battery_lipo_hatch_screw_enabled",False)) else 1.5
                cover_l=cut_l+2*ext
                lines.append(imp("battery_cover",None,1.0,f"translate([0,{-case_l/2-cover_l/2-24},0])"))

            # W1746B3J: dokładne wkładki korzystają z tych samych transformów co
            # BODY/LID, więc w cache nie zostają w pozycji montażowej podczas
            # widoku rozstrzelonego ani „obok siebie”.
            if bool(params.get("scad_preview_show_lightpipe", True)):
                if show_body and "lightpipe_body_part" in by_mode:
                    lines.append(imp("lightpipe_body_part", "LightCyan", 0.82))
                if show_body and "lightpipe_holder_body_part" in by_mode:
                    lines.append(imp("lightpipe_holder_body_part", "DimGray", 0.96))
                if show_lid and "lightpipe_lid_part" in by_mode:
                    if two:
                        if layout=="Obok siebie":
                            lp_tr=f"translate([{case_w+gap},0,{upper_h if orient=='Wnętrzem do góry' else 0}])" + (" rotate([180,0,0])" if orient=='Wnętrzem do góry' else "")
                        elif layout=="Złożone — bez szczeliny":
                            lp_tr=f"translate([0,0,{split}])"
                        else:
                            lp_z=split+gap+(upper_h if orient=='Wnętrzem do góry' else 0)
                            lp_tr=f"translate([0,0,{lp_z}])" + (" rotate([180,0,0])" if orient=='Wnętrzem do góry' else "")
                    else:
                        if layout=="Obok siebie":
                            lp_tr=f"translate([{case_w+gap},0,{lid_th if orient=='Wnętrzem do góry' else 0}])" + (" rotate([180,0,0])" if orient=='Wnętrzem do góry' else "")
                        elif layout=="Złożone — bez szczeliny":
                            lp_tr=f"translate([0,0,{case_h}])"
                        else:
                            lp_z=case_h+gap+(lid_th if orient=='Wnętrzem do góry' else 0)
                            lp_tr=f"translate([0,0,{lp_z}])" + (" rotate([180,0,0])" if orient=='Wnętrzem do góry' else "")
                    lines.append(imp("lightpipe_lid_part", "LightCyan", 0.82, lp_tr))
                    if "lightpipe_holder_lid_part" in by_mode:
                        lines.append(imp("lightpipe_holder_lid_part", "DimGray", 0.96, lp_tr))
            lines += ["", "// Złożenie z cache nie wykonuje booleanów pomiędzy częściami."]
            return "\n".join(line for line in lines if line) + "\n"

        def _write_exact_cached_assembly(self, params, entries):
            path=self._exact_cache_dir()/"assembly_cached.scad"
            self.scad_service.write_text_atomic(path, self._build_exact_cached_assembly_scad(params, entries))
            return path

        @staticmethod
        def _exact_cache_compact_labels(entries, *, hit):
            labels = [str(e.get("label") or e.get("mode") or "?") for e in entries if bool(e.get("hit")) is bool(hit)]
            return ", ".join(labels) if labels else "—"

        def _set_exact_cache_parts_status(self, entries, prefix=""):
            hits = sum(1 for e in entries if e.get("hit"))
            dirty = len(entries) - hits
            line1 = f"Cache: {hits}/{len(entries)} HIT | do renderu: {dirty}"
            migrated = int(getattr(self, "_last_exact_cache_migrated_count", 0) or 0)
            if migrated:
                line1 += f" | import: {migrated}"
            line2 = f"HIT: {self._exact_cache_compact_labels(entries, hit=True)}"
            line3 = f"RENDER: {self._exact_cache_compact_labels(entries, hit=False)}"
            try:
                self.exact_cache_status_var.set((prefix + " · " if prefix else "") + line1)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.exact_cache_parts_var.set(line2 + "\n" + line3)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return hits, dirty

        def refresh_exact_cache_status(self):
            """W1745O7D: bez renderu pokaż HIT/MISS z przestrzennym podziałem Z."""
            try:
                params = self.read_params()
                modes = list(self._get_exact_cache_modes(params))
                _manifest, entries = self._exact_cache_prepare_parts(params, modes)
                hits, dirty = self._set_exact_cache_parts_status(entries, "Status sprawdzony")
                self.write_log(f"W1745O7D cross-version spatial cache status: HIT={hits}, RENDER={dirty}")
                return entries
            except Exception as exc:
                try:
                    self.exact_cache_status_var.set("Cache: błąd sprawdzania")
                    self.exact_cache_parts_var.set(str(exc))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.ui.messagebox.showerror("Status cache STL", str(exc))
                return None

        def refresh_exact_cache_and_open(self):
            """W1745O7D: przebuduj wyłącznie przestrzennie brudne części i otwórz assembly."""
            return self.build_exact_stl_cache(open_after=True)

        def build_exact_stl_cache(self, open_after=False):
            """W1745O7D: component-aware + spatial-Z dirty cache; renderuje tylko MISS-y."""
            if getattr(self,"_print_progress_state",None): return
            if not self.ensure_export_preflight("Cache dokładnych STL"): return
            try:
                if not self.commit_pending_element_editors("Cache dokładnych STL", parent=self, interactive=False): return
                params=self.read_params(); modes=list(self._get_exact_cache_modes(params))
                openscad=self.get_openscad_executable()
                manifest, entries=self._exact_cache_prepare_parts(params,modes)
            except Exception as exc:
                self.ui.messagebox.showerror("Cache dokładnych STL",str(exc)); return
            dirty=[e for e in entries if not e["hit"]]
            hits=len(entries)-len(dirty)
            self._set_exact_cache_parts_status(entries, "Przed renderem")
            if not dirty:
                path=self._write_exact_cached_assembly(params,entries)
                msg=f"Cache aktualny: {len(entries)}/{len(entries)} części. Nic nie renderowano."
                self._set_exact_cache_parts_status(entries, "0 zmian")
                if open_after:
                    self.write_log(f"W1745O7D: 0 MISS — otwieram assembly z istniejącego cache: {path}")
                    return self.open_exact_cached_assembly()
                self.ui.messagebox.showinfo("Cache dokładnych STL",msg+f"\n\nAssembly: {path.name}")
                return

            self._exact_cache_processes=set(); self._exact_cache_process_lock=threading.Lock()
            self._open_print_package_progress()
            state=self._print_progress_state
            use_manifold=self.openscad_supports_manifold_backend(openscad)
            results={}; started=time.monotonic()
            try:
                from concurrent.futures import ThreadPoolExecutor
                max_workers=min(2,len(dirty))
                with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="CaseLabExactSTL") as pool:
                    futures={pool.submit(self._run_exact_cache_worker,openscad,e,use_manifold,1800):e for e in dirty}
                    while futures:
                        done=[]
                        for fut,e in list(futures.items()):
                            if fut.done():
                                try: results[e["mode"]]=fut.result()
                                except Exception as exc: results[e["mode"]]={"mode":e["mode"],"ok":False,"error":str(exc),"elapsed_s":0}
                                done.append(fut)
                        for fut in done: futures.pop(fut,None)
                        completed=len(results)
                        self._set_print_progress(title="Cache dokładnych STL — render równoległy",detail=f"Cache HIT: {hits} | render: {completed}/{len(dirty)} | procesy równoległe: {max_workers}",current=hits+completed,total=len(entries))
                        if state and state.get("cancel_requested"):
                            break
                        try: state["window"].update()
                        except Exception:  # noqa: E722
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                        time.sleep(0.15)
                if state and state.get("cancel_requested"):
                    raise PrintExportCancelled("Budowa cache anulowana")
            except PrintExportCancelled:
                self.ui.messagebox.showinfo("Cache dokładnych STL","Operacja anulowana. Poprawne wcześniejsze pliki cache pozostawiono.")
                return
            finally:
                self._close_print_package_progress()

            parts=manifest.setdefault("parts",{})
            failed=[]
            for e in entries:
                if e["hit"]: continue
                res=results.get(e["mode"],{})
                if res.get("ok"):
                    parts[e["mode"]]={
                        "label":e["label"],"fingerprint":e["fingerprint"],"stl":e["stl_path"].name,"scad":e["scad_path"].name,
                        "elapsed_s":round(float(res.get("elapsed_s",0)),3),"openscad_s":res.get("openscad_s"),"simple":res.get("simple","?"),
                        "triangles":res.get("triangles"),"built_at":datetime.now().isoformat(timespec="seconds"),
                    }
                else:
                    failed.append(f"{e['label']}: {res.get('error','błąd')}")
            manifest.update({"schema_version":1,"app_version":getattr(self,"APP_VERSION","FIX278W1745O7"),"updated_at":datetime.now().isoformat(timespec="seconds")})
            self._save_exact_cache_manifest(manifest)
            # Przelicz HIT-y po renderze, by nie tworzyć assembly z brakującą częścią.
            _manifest2, entries2=self._exact_cache_prepare_parts(params,modes)
            good=sum(1 for e in entries2 if e["hit"])
            assembly=self._write_exact_cached_assembly(params,entries2) if good else None
            elapsed=time.monotonic()-started
            summary=f"Cache: {good}/{len(entries2)} | HIT wcześniej: {hits} | przebudowano: {len(dirty)} | czas: {elapsed:.1f}s"
            self._set_exact_cache_parts_status(entries2, f"Gotowe {elapsed:.1f}s")
            if failed:
                self.ui.messagebox.showwarning("Cache dokładnych STL",summary+"\n\nNieudane:\n"+"\n".join(failed[:6]))
                return
            self.write_log(f"W1745O7D cross-version spatial component cache: HIT={hits}, rebuild={len(dirty)}, czas={elapsed:.1f}s")
            if open_after:
                return self.open_exact_cached_assembly()
            self.ui.messagebox.showinfo("Cache dokładnych STL",summary+f"\n\nAssembly cache:\n{assembly.resolve() if assembly else '-'}")

        def open_exact_cached_assembly(self):
            try:
                params=self.read_params(); modes=list(self._get_exact_cache_modes(params))
                _manifest, entries=self._exact_cache_prepare_parts(params,modes)
            except Exception as exc:
                self.ui.messagebox.showerror("Assembly z cache",str(exc)); return
            stale=[e["label"] for e in entries if not e["hit"]]
            if stale:
                self._set_exact_cache_parts_status(entries, "Cache nieaktualny")
                self.ui.messagebox.showinfo("Assembly z cache","Cache jest nieaktualny. Użyj „Odśwież zmienione + otwórz assembly”.\n\nDo renderu: "+", ".join(stale))
                return
            path=self._write_exact_cached_assembly(params,entries)
            try:
                openscad=self.get_openscad_gui_executable()
                subprocess.Popen([openscad,str(path)],shell=False)
                self.write_log(f"W1745O7: otwarto assembly z cache: {path}")
            except Exception as exc:
                self.ui.messagebox.showerror("Assembly z cache",f"Nie udało się otworzyć OpenSCAD:\n{exc}")

        def clear_exact_stl_cache(self):
            path=self._exact_cache_dir()
            if not self.ui.messagebox.askyesno("Wyczyść cache STL",f"Usunąć dokładny cache STL?\n\n{path.resolve()}"): return
            try:
                for child in path.iterdir():
                    if child.is_file(): export_fs(self).delete_path(child)
                try:self.exact_cache_status_var.set("Cache dokładny: pusty")
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:self.exact_cache_parts_var.set("HIT: —\nRENDER: wszystkie aktywne części")
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception as exc:
                self.ui.messagebox.showerror("Wyczyść cache STL",str(exc))

        def generate_complete_stl_set(self):
            """FIX251A: eksportuje komplet aktywnych części STL jednym przyciskiem.

            Generuje osobny SCAD i osobny STL dla każdej aktywnej części:
            body, lid, panel_front, panel_back oraz opcjonalnie display_clamp.
            Nie eksportuje assembly, bo to jest podgląd złożenia, a nie część do druku.
            """
            if not self.ensure_export_preflight("Komplet aktywnych części STL"):
                return
            try:
                self.show_log_panel_for_audit()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                params = self.read_params()
            except Exception as e:
                try:
                    self.ui.messagebox.showerror("Błąd parametrów", str(e))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.write_log(f"BŁĄD eksportu kompletu STL: {e}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return

            if not self.ensure_export_state_unchanged("Komplet aktywnych części STL"):
                return

            try:
                openscad = self.get_openscad_executable()
            except Exception as e:
                try:
                    self.ui.messagebox.showwarning(
                        "Brak OpenSCAD",
                        str(e) + "\n\nNie można wygenerować kompletu STL. Ustaw ścieżkę OpenSCAD w zakładce Eksport."
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.write_log(f"BŁĄD komplet STL: brak OpenSCAD: {e}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return

            modes = self.get_complete_stl_export_modes(params)
            if not modes:
                try:
                    self.ui.messagebox.showwarning("Komplet STL", "Brak części do eksportu STL.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return

            try:
                out_dir = self.get_output_dir_safe()
                export_fs(self).ensure_dir(out_dir, parents=True, exist_ok=True)
            except Exception:
                out_dir = self.get_output_dir()
                export_fs(self).ensure_dir(out_dir, parents=True, exist_ok=True)

            base_name = self.get_base_filename()
            ok = []
            failed = []

            try:
                self.cleanup_openscad_viewset_png_outputs("komplet STL")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.write_log("=== EKSPORT KOMPLETU STL ===")
            self.write_log("FIX251A: eksportuję osobne części do druku, bez assembly.")
            self.write_log("Części: " + ", ".join(label for _, label in modes))

            # FIX269W: ALL STL korzysta z tego samego modalnego postępu co szybki STL
            # i paczka do druku. Grab blokuje pulpit, więc ruchy myszy nie zmieniają projektu.
            if getattr(self, "_print_progress_state", None):
                return
            self._open_print_package_progress()
            self._set_print_progress(
                title="Eksport ALL STL",
                detail="Przygotowywanie kompletu aktywnych części...",
                current=0,
                total=len(modes),
            )
            try:
                for part_index, (mode, label) in enumerate(modes, start=1):
                    try:
                        self._set_print_progress(
                            title="Eksport ALL STL",
                            detail=f"Generowanie SCAD i renderowanie STL: {label} ({mode})",
                            current=part_index - 1,
                            total=len(modes),
                        )
                        scad_path = self.generate_scad_file(mode=mode)
                        if not scad_path:
                            failed.append((mode, "nie wygenerowano SCAD"))
                            self.write_log(f"BŁĄD komplet STL: {label} — nie wygenerowano SCAD")
                            continue

                        stl_path = scad_path.with_suffix(".stl")
                        cmd = [openscad, "-o", str(stl_path), str(scad_path)]
                        self.write_log(f"OpenSCAD komplet STL [{mode}]: " + " ".join(str(x) for x in cmd))
                        result = self._run_process_with_print_progress(
                            cmd,
                            timeout=1800,
                            stage_text=f"OpenSCAD renderuje STL: {label}",
                        )

                        if result.returncode != 0:
                            msg = (result.stderr or result.stdout or f"kod wyjścia {result.returncode}").strip()
                            failed.append((mode, msg[:500]))
                            self.write_log(f"BŁĄD komplet STL: {label} — OpenSCAD kod {result.returncode}")
                            if msg:
                                self.write_log(msg[:2000])
                            continue

                        if not stl_path.exists() or stl_path.stat().st_size <= 0:
                            failed.append((mode, "OpenSCAD zakończył pracę, ale STL nie powstał albo jest pusty"))
                            self.write_log(f"BŁĄD komplet STL: {label} — brak pliku {stl_path.name}")
                            continue

                        ok.append(stl_path)
                        self.write_log(f"OK komplet STL: {label} → {stl_path.name} ({stl_path.stat().st_size / 1024:.1f} kB)")
                        self._set_print_progress(
                            title="Eksport ALL STL",
                            detail=f"Gotowe: {label}",
                            current=part_index,
                            total=len(modes),
                        )

                    except subprocess.TimeoutExpired:
                        failed.append((mode, "przekroczono limit renderowania 30 minut"))
                        self.write_log(f"BŁĄD komplet STL: {label} — przekroczono limit 30 minut")
                    except Exception as e:
                        failed.append((mode, str(e)))
                        try:
                            self.write_log(f"BŁĄD komplet STL: {label} — {e}")
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            finally:
                self._close_print_package_progress()

            self.write_log("=== WYNIK EKSPORTU KOMPLETU STL ===")
            self.write_log(f"OK: {len(ok)} plików STL")
            for p in ok:
                try:
                    self.write_log(f"  - {p.name} ({p.stat().st_size / 1024:.1f} kB)")
                except Exception:
                    self.write_log(f"  - {p.name}")
            if failed:
                self.write_log(f"BŁĘDY: {len(failed)}")
                for mode, msg in failed:
                    self.write_log(f"  - {mode}: {msg}")
                try:
                    self.ui.messagebox.showwarning(
                        "Komplet STL",
                        f"Wygenerowano {len(ok)} plików STL, ale {len(failed)} części miało błędy. Szczegóły są w logu."
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                try:
                    self.ui.messagebox.showinfo(
                        "Komplet STL",
                        "Wygenerowano komplet STL:\n" + "\n".join(p.name for p in ok)
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                self.refresh_export_diagnostics()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
