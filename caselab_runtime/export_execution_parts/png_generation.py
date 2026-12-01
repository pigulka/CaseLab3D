# -*- coding: utf-8 -*-
"""W1660 — wydzielona część kontrolera eksportu."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.display_mode_contract import fixed_display_clamp_active
from caselab_core.async_exporter import AsyncExportJob
from caselab_runtime.print_package import PrintExportCancelled

from .base import (
    copy, csv, hashlib, json, math, os, Path, re, shutil, subprocess, sys, threading,
    time, traceback, webbrowser, datetime, timedelta, Image, ImageTk, export_fs,
)


class PngGenerationMixin:

        def generate_assembly_side_png_views(self, params, output_dir, base_name, img_w, img_h, scad_dir=None, log_prefix="komplet PNG"):
            """FIX179: generuje dodatkowe widoki całej obudowy (assembly) z każdej strony."""
            if scad_dir is None:
                scad_dir = output_dir

            ok_files = []
            failed = []

            try:
                assembly_src_scad_path = scad_dir / f"{base_name}_calosc_widoki_src.scad"
                export_fs(self).store_text(assembly_src_scad_path, self.project_controller.generate_scad(params, "assembly"), encoding="utf-8")
            except Exception as e:
                return ok_files, [("calosc_widoki_src", str(e))]

            views = [
                ("przod", [0, 0, 0]),
                ("tyl", [0, 0, 180]),
                ("lewy", [0, 0, 90]),
                ("prawy", [0, 0, -90]),
                ("gora", [90, 0, 0]),
                ("spod", [270, 0, 0]),
            ]

            for suffix, rot in views:
                try:
                    wrapper_scad_path = scad_dir / f"{base_name}_calosc_{suffix}.scad"
                    png_path = output_dir / f"{base_name}_calosc_{suffix}_preview.png"
                    wrapper_code = (
                        "// FIX179: wrapper dla widoku całej obudowy\n"
                        "module generated_model() {\n"
                        f"  include <{assembly_src_scad_path.name}>;\n"
                        "}\n\n"
                        f"rotate([{rot[0]}, {rot[1]}, {rot[2]}]) generated_model();\n"
                    )
                    export_fs(self).store_text(wrapper_scad_path, wrapper_code, encoding="utf-8")

                    ok, err = self.run_openscad_png_preview(wrapper_scad_path, png_path, img_w, img_h)
                    if ok:
                        ok_files.append(png_path)
                        self.write_log(f"OK: {log_prefix}: assembly {suffix} -> {png_path.resolve()}")
                    else:
                        failed.append((f"assembly_{suffix}", err))
                        self.write_log(f"BŁĄD: {log_prefix}: assembly {suffix}: {err}")
                except PrintExportCancelled:
                    raise
                except Exception as e:
                    failed.append((f"assembly_{suffix}", str(e)))
                    self.write_log(f"BŁĄD: {log_prefix}: assembly {suffix}: {e}")

            return ok_files, failed

        def generate_png_preview_file(self):
            """FIX278W480: nieblokujący eksport pojedynczego PNG w kolejce OpenSCAD."""
            stats = self.async_exporter.stats()
            if stats.get("running") or stats.get("queued"):
                self.ui.messagebox.showinfo("Eksport zajęty", "Inny eksport OpenSCAD jest już wykonywany albo czeka w kolejce.")
                return
            if not self.ensure_export_preflight("Pojedynczy podgląd PNG"):
                return
            try:
                self.save_app_config()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            preview_mode = self.get_png_preview_mode()
            img_w, img_h = self.get_png_preview_imgsize()
            try:
                captured = self.capture_async_scad_generation(mode=preview_mode, for_stl=False)
            except Exception as e:
                self.ui.messagebox.showerror("Błąd", str(e))
                self.write_log(f"BŁĄD async SCAD capture PNG: {e}")
                return
            if not captured:
                return
            scad_path, prepare_scad = captured
            if not self.ensure_export_state_unchanged("Pojedynczy podgląd PNG"):
                return
            if str(preview_mode).strip() == "assembly":
                try:
                    self.cleanup_openscad_viewset_png_outputs("nowy SCAD")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                openscad = self.get_openscad_executable()
            except Exception as e:
                self.ui.messagebox.showwarning("Brak OpenSCAD", str(e) + "\n\nPlik SCAD został zapisany, ale PNG wymaga OpenSCAD.")
                return
            png_path = scad_path.with_name(scad_path.stem + "_preview.png")
            win, var, progress, btn = self._open_async_export_progress(
                "PNG preview — w tle",
                f"Plik: {png_path.name}\nWidok: {preview_mode}, {img_w}×{img_h}\n"
                "Możesz dalej pracować w programie."
            )

            def validate_png(path):
                return self._validate_png_file(path, expected_size=(img_w, img_h))

            def done(result):
                self._finish_async_export_window(result.job_id)
                if result.cancelled:
                    self.write_log("INFO: asynchroniczny eksport PNG anulowany")
                    self.set_status_message("Eksport PNG anulowany")
                    return
                if not result.success:
                    self.write_log("BŁĄD async PNG: " + (result.error or result.stderr or result.stdout))
                    self.ui.messagebox.showerror(
                        "Błąd PNG preview",
                        (result.error or result.stderr or result.stdout or "Brak szczegółów")[:1400]
                    )
                    return
                self.write_log(f"OK: async PNG {result.output_path.resolve()} ({result.elapsed_s:.2f} s)")
                try:
                    if bool(self.png_preview_open_var.get()):
                        webbrowser.open(result.output_path.resolve().as_uri())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self.refresh_export_png_list(preferred_path=result.output_path)
                self.ui.messagebox.showinfo(
                    "PNG preview",
                    f"Wygenerowano:\n{result.output_path.resolve()}\n\n"
                    f"Widok: {preview_mode}\nRozmiar: {img_w}×{img_h}\n"
                    f"Czas: {result.elapsed_s:.1f} s"
                )

            job = AsyncExportJob(
                kind="png",
                commands=self._build_async_png_commands(openscad, scad_path, png_path, img_w, img_h),
                output_path=png_path,
                timeout=900,
                callback=done,
                progress_callback=self._async_export_progress,
                validator=validate_png,
                metadata={"mode": preview_mode, "imgsize": [img_w, img_h], "scad_path": str(scad_path)},
                prepare=prepare_scad,
            )
            self._async_export_windows[job.job_id] = {
                "window": win, "var": var, "progress": progress, "button": btn
            }
            self.async_exporter.submit(job)
            self.set_status_message("Eksport PNG działa w tle")

        def generate_png_preview_set(self):
            """FIX171C: generuje komplet obrazków PNG dla najważniejszych widoków.

            Eksportuje tylko widoki, które mają sens dla aktualnej konfiguracji:
            assembly, body, lid oraz aktywne panele / osłonę wyświetlacza.
            Dodatkowo tworzy pełny widok pokrywki od środka przez osobny wrapper SCAD.
            Nie zmienia geometrii STL ani sposobu generowania SCAD.
            """
            if not self.ensure_export_preflight("Komplet podglądów PNG"):
                return
            try:
                self.save_app_config()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                params = self.read_params()
            except Exception as e:
                self.ui.messagebox.showerror("Błąd parametrów", str(e))
                self.write_log(f"BŁĄD parametrów przy komplecie PNG: {e}")
                return

            if not self.ensure_export_state_unchanged("Komplet podglądów PNG"):
                return

            try:
                self.get_openscad_executable()
            except Exception as e:
                self.ui.messagebox.showwarning(
                    "Brak OpenSCAD",
                    str(e) + "\n\nKomplet PNG wymaga poprawnie wskazanego OpenSCAD."
                )
                self.write_log(f"UWAGA: komplet PNG bez OpenSCAD niemożliwy: {e}")
                return

            img_w, img_h = self.get_png_preview_imgsize()
            modes = [("assembly", "calosc"), ("body", "dol"), ("lid", "pokrywka")]

            try:
                if bool(params.get("front_panel_enabled", False)):
                    modes.append(("panel_front", "panel_przod"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                if bool(params.get("back_panel_enabled", False)):
                    modes.append(("panel_back", "panel_tyl"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                if fixed_display_clamp_active(params):
                    modes.append(("display_clamp", "oslona_wyswietlacza"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            base_name = self.get_base_filename()
            out_dir = self.get_output_dir() / f"{base_name}_PNG_preview"
            export_fs(self).ensure_dir(out_dir, parents=True, exist_ok=True)

            ok_files = []
            failed = []
            for mode, label in modes:
                try:
                    scad_code = self.project_controller.generate_scad(params, mode)
                    scad_path = out_dir / f"{base_name}_{label}.scad"
                    png_path = out_dir / f"{base_name}_{label}_preview.png"
                    export_fs(self).store_text(scad_path, scad_code, encoding="utf-8")

                    ok, err = self.run_openscad_png_preview(scad_path, png_path, img_w, img_h)
                    if ok:
                        ok_files.append(png_path)
                        self.write_log(f"OK: komplet PNG: {mode} -> {png_path.resolve()}")
                    else:
                        failed.append((mode, err))
                        self.write_log(f"BŁĄD: komplet PNG: {mode}: {err}")
                except Exception as e:
                    failed.append((mode, str(e)))
                    self.write_log(f"BŁĄD: komplet PNG: {mode}: {e}")

            # FIX171M: dodatkowy widok pokrywki od środka.
            # Nie obracamy kamery OpenSCAD, bo to dawało ucięty obraz.
            # Zamiast tego tworzymy wrapper SCAD, który używa modułu lid()
            # i obraca sam model o 180 stopni.
            try:
                lid_src_scad_path = out_dir / f"{base_name}_pokrywka_srodek_src.scad"
                export_fs(self).store_text(lid_src_scad_path, self.project_controller.generate_scad(params, "lid"), encoding="utf-8")

                lid_inside_wrapper_path = out_dir / f"{base_name}_pokrywka_srodek.scad"
                wrapper_code = (
                    "// FIX171M: wrapper dla widoku pokrywki od środka\n"
                    f"use <{lid_src_scad_path.name}>;\n\n"
                    "rotate([180,0,0]) lid();\n"
                )
                export_fs(self).store_text(lid_inside_wrapper_path, wrapper_code, encoding="utf-8")

                lid_inside_png_path = out_dir / f"{base_name}_pokrywka_srodek_preview.png"
                ok, err = self.run_openscad_png_preview(lid_inside_wrapper_path, lid_inside_png_path, img_w, img_h)
                if ok:
                    ok_files.append(lid_inside_png_path)
                    self.write_log(f"OK: komplet PNG: lid/pokrywka_srodek -> {lid_inside_png_path.resolve()}")
                else:
                    failed.append(("pokrywka_srodek", err))
                    self.write_log(f"BŁĄD: komplet PNG: lid/pokrywka_srodek: {err}")
            except Exception as e:
                failed.append(("pokrywka_srodek", str(e)))
                self.write_log(f"BŁĄD: komplet PNG: lid/pokrywka_srodek: {e}")

            # FIX179: dodatkowe widoki całej obudowy z każdej strony.
            try:
                side_ok, side_failed = self.generate_assembly_side_png_views(
                    params=params,
                    output_dir=out_dir,
                    base_name=base_name,
                    img_w=img_w,
                    img_h=img_h,
                    scad_dir=out_dir,
                    log_prefix="komplet PNG"
                )
                ok_files.extend(side_ok)
                failed.extend(side_failed)
            except Exception as e:
                failed.append(("assembly_all_sides", str(e)))
                self.write_log(f"BŁĄD: komplet PNG: assembly_all_sides: {e}")

            if ok_files:
                try:
                    if bool(self.png_preview_open_var.get()):
                        webbrowser.open(out_dir.resolve().as_uri())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if ok_files:
                self.refresh_export_png_list(preferred_path=ok_files[0])
                try:
                    if bool(self.png_html_auto_var.get()):
                        html_path = self.create_png_html_gallery(gallery_dir=out_dir, open_after=bool(self.png_preview_open_var.get()), show_messages=False)
                        if html_path:
                            self.write_log(f"OK: automatyczna galeria HTML po komplecie PNG: {html_path.resolve()}")
                except Exception as e:
                    self.write_log(f"UWAGA: automatyczna galeria HTML po komplecie PNG nieudana: {e}")

            if failed:
                fail_txt = "\n".join([f"- {mode}: {err}" for mode, err in failed[:6]])
                self.ui.messagebox.showwarning(
                    "Komplet PNG preview",
                    f"Wygenerowano {len(ok_files)} plików PNG w katalogu:\n{out_dir.resolve()}\n\n"
                    f"Nie udało się wygenerować {len(failed)} widoków:\n{fail_txt}"
                )
            else:
                self.ui.messagebox.showinfo(
                    "Komplet PNG preview",
                    f"Wygenerowano komplet PNG: {len(ok_files)} plików.\n\nKatalog:\n{out_dir.resolve()}\n\nZawiera także pełny widok: pokrywka od środka.\nRozmiar: {img_w}x{img_h}"
                )
