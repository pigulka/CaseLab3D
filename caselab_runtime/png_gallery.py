"""Kontroler galerii PNG i podglądu eksportu CaseLab 3D.

FIX278W1240: wydziela listę PNG, nawigację, zoom/pan, galerię HTML i ZIP.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import json
import re
import os
import shutil
import sys
import tempfile
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path
from html import escape as html_escape
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import ttk as ttk

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    Image = None
    ImageTk = None
    PIL_AVAILABLE = False


class PngGalleryController:
    """Obsługuje podgląd i pakowanie obrazów PNG po eksporcie."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)
        module = sys.modules.get(app.__class__.__module__)
        object.__setattr__(self, "_app_module", module)
        init_method = getattr(app.__class__, "__init__", None)
        object.__setattr__(self, "_app_globals", getattr(init_method, "__globals__", {}))

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name in {"app", "_app_module", "_app_globals"}:
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_global(self, name, default=None):
        if self._app_module is not None and hasattr(self._app_module, name):
            return getattr(self._app_module, name)
        return self._app_globals.get(name, default)

    def get_output_png_candidates(self):
        """FIX231: zwraca PNG bez mieszania starych widoków z kolejnym eksportem STL.

        Priorytetem są aktualne 6 widoków OpenSCAD dla aktywnego SCAD. Dopiero gdy ich
        nie ma, pokazujemy inne PNG z output/podfolderów. Dzięki temu galeria w zakładce
        Eksport nie miesza starych obrazków z nowo wygenerowanym STL.
        """
        try:
            out_dir = self.get_output_dir()
        except Exception:
            out_dir = self.output_dir if hasattr(self, "output_dir") else self._app_global("DEFAULT_OUTPUT_DIR", Path.cwd() / "output")

        if not out_dir.exists():
            return []

        # 1. Najpierw aktualny zestaw 6 widoków dla aktywnego SCAD.
        try:
            scad_path = self.get_latest_scad_file_for_png_bat()
            if scad_path is not None:
                expected = [p for p in self.get_openscad_viewset_png_paths(scad_path) if p.exists() and p.is_file()]
                if expected:
                    order = {"iso": 0, "front": 1, "back": 2, "top": 3, "right": 4, "left": 5}
                    def view_key(path):
                        name = path.stem
                        suffix = name.rsplit("_", 1)[-1]
                        return order.get(suffix, 99)
                    return sorted(expected, key=view_key)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # 2. Fallback: inne PNG, ale bez technicznych/starych viewsetów innego SCAD w katalogu głównym.
        files = []
        try:
            active_stem = self.get_active_scad_stem_for_outputs()
        except Exception:
            active_stem = ""
        try:
            view_suffixes = ("_iso.png", "_front.png", "_back.png", "_top.png", "_right.png", "_left.png")
            for path in out_dir.rglob("*.png"):
                try:
                    if not path.is_file():
                        continue
                    # Stare widoki w głównym output dla innej nazwy SCAD pomijamy.
                    if path.parent == out_dir and path.name.endswith(view_suffixes) and active_stem and not path.name.startswith(active_stem + "_"):
                        continue
                    files.append(path)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            self.log_exception("get_output_png_candidates", e)
            return []

        files = sorted(files, key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
        return files


    def update_export_png_gallery_status(self):
        """FIX171I: aktualizuje licznik galerii PNG, np. Galeria PNG: 2/5."""
        try:
            count = len(self.export_png_files) if self.export_png_files else 0
            if count <= 0:
                self.export_png_gallery_status_var.set("Galeria PNG: 0/0")
                return

            idx = self.get_current_export_png_index()
            if idx < 0:
                idx = 0
            self.export_png_gallery_status_var.set(f"Galeria PNG: {idx + 1}/{count}")
        except Exception:
            try:
                self.export_png_gallery_status_var.set("Galeria PNG: ?/?")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


    def refresh_export_png_list(self, preferred_path=None):
        """FIX171D: odświeża listę PNG dostępnych do wyświetlenia w zakładce Eksport."""
        self.export_png_files = self.get_output_png_candidates()
        values = []
        try:
            base_dir = self.get_output_dir().resolve()
        except Exception:
            base_dir = None

        for path in self.export_png_files:
            try:
                label = str(path.resolve().relative_to(base_dir)) if base_dir is not None else path.name
            except Exception:
                label = path.name
            values.append(label)

        if hasattr(self, "export_png_combo"):
            self.export_png_combo["values"] = values

        selected_path = None
        if preferred_path:
            preferred = Path(preferred_path)
            for path in self.export_png_files:
                try:
                    if path.resolve() == preferred.resolve():
                        selected_path = path
                        break
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if selected_path is None and self.export_png_current_path is not None:
            for path in self.export_png_files:
                try:
                    if path.resolve() == self.export_png_current_path.resolve():
                        selected_path = path
                        break
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if selected_path is None and self.export_png_files:
            selected_path = self.export_png_files[0]

        if selected_path is None:
            self.export_png_selected_var.set("")
            self.export_png_current_path = None
            self.clear_export_png_preview()
            self.export_png_info_var.set("Brak PNG. Użyj: Generuj PNG preview albo Generuj komplet PNG.")
            self.update_export_png_gallery_status()
            return

        try:
            selected_index = self.export_png_files.index(selected_path)
            if values and 0 <= selected_index < len(values):
                self.export_png_selected_var.set(values[selected_index])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.display_export_png(selected_path)
        self.update_export_png_gallery_status()


    def clear_export_png_preview(self):
        """Czyści obszar osadzonego podglądu PNG."""
        try:
            self.export_png_canvas.delete("all")
            self.export_png_canvas.create_text(450, 180, text="Brak podglądu PNG", fill="#666666", font=("Segoe UI", 12))
            self.export_png_preview_photo = None
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


    def on_export_png_selected(self, event=None):
        """Wyświetla PNG wybrany z listy w zakładce Eksport."""
        selection = self.export_png_selected_var.get().strip()
        if not selection or not self.export_png_files:
            return
        values = list(getattr(self.export_png_combo, "cget", lambda *_: [])("values") or [])
        try:
            idx = values.index(selection)
        except ValueError:
            idx = -1
        if 0 <= idx < len(self.export_png_files):
            self.display_export_png(self.export_png_files[idx])


    def show_latest_export_png(self):
        """Ustawia na liście najnowszy PNG i pokazuje go w osadzonym podglądzie."""
        self.refresh_export_png_list()


    def _get_export_png_anchor(self, event=None):
        """FIX238F: zwraca kotwicę zoomu PNG w układzie obrazu.

        Kotwica zapisuje punkt obrazu, który ma zostać pod kursorem albo w środku
        okna po przeskalowaniu. Dzięki temu zoom kółkiem i +/- nie odjeżdża.
        """
        try:
            canvas = self.export_png_canvas
            canvas.update_idletasks()
            cw = max(1, int(canvas.winfo_width() or 640))
            ch = max(1, int(canvas.winfo_height() or 300))
            if event is not None:
                px = max(0, min(cw, int(getattr(event, "x", cw // 2))))
                py = max(0, min(ch, int(getattr(event, "y", ch // 2))))
            else:
                px = cw // 2
                py = ch // 2

            cx = float(canvas.canvasx(px))
            cy = float(canvas.canvasy(py))
            x0, y0 = getattr(self, "export_png_image_origin", (0, 0))
            rw, rh = getattr(self, "export_png_render_size", (1, 1))
            rw = max(1, float(rw or 1))
            rh = max(1, float(rh or 1))
            fx = (cx - float(x0)) / rw
            fy = (cy - float(y0)) / rh
            fx = max(0.0, min(1.0, fx))
            fy = max(0.0, min(1.0, fy))
            return {"fx": fx, "fy": fy, "px": px, "py": py}
        except Exception:
            return None


    def display_export_png(self, png_path, anchor=None):
        """FIX238F: wyświetla PNG ze stabilnym zoomem i przewijaniem.

        Poprawka względem FIX237L: po zmianie zoomu nie zachowujemy ślepo starej
        frakcji scrollbarów, tylko utrzymujemy konkretny punkt obrazu pod kursorem
        myszy albo w środku okna. To usuwa efekt uciekania obrazu poza centrum.
        """
        try:
            png_path = Path(png_path)
            if not png_path.exists():
                self.export_png_info_var.set(f"Nie znaleziono pliku PNG: {png_path}")
                self.clear_export_png_preview()
                return

            self.export_png_current_path = png_path
            try:
                self.update_export_png_gallery_status()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            old_xview = (0.0, 1.0)
            old_yview = (0.0, 1.0)
            try:
                old_xview = self.export_png_canvas.xview()
                old_yview = self.export_png_canvas.yview()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.export_png_canvas.update_idletasks()
            canvas_w = max(320, int(self.export_png_canvas.winfo_width() or 640))
            canvas_h = max(220, int(self.export_png_canvas.winfo_height() or 300))
            self.export_png_canvas.delete("all")
            self.export_png_image_id = None

            rendered_w = rendered_h = 0

            if PIL_AVAILABLE and Image is not None and ImageTk is not None:
                image = Image.open(png_path)
                img_w, img_h = image.size

                fit_scale = min(canvas_w / max(1, img_w), canvas_h / max(1, img_h))
                fit_scale = max(0.02, fit_scale)

                if getattr(self, "export_png_zoom_fit", True):
                    scale = fit_scale
                    self.export_png_zoom_var.set("Dopasuj")
                else:
                    scale = max(0.10, min(8.0, float(getattr(self, "export_png_zoom_scale", 1.0) or 1.0)))
                    self.export_png_zoom_scale = scale
                    self.export_png_zoom_var.set(f"{int(round(scale * 100))}%")

                rendered_w = max(1, int(img_w * scale))
                rendered_h = max(1, int(img_h * scale))
                if (rendered_w, rendered_h) != (img_w, img_h):
                    image = image.resize((rendered_w, rendered_h), Image.LANCZOS)

                self.export_png_preview_photo = ImageTk.PhotoImage(image)
            else:
                image = tk.PhotoImage(file=str(png_path))
                img_w = max(1, int(image.width()))
                img_h = max(1, int(image.height()))

                if getattr(self, "export_png_zoom_fit", True):
                    factor = max(1, int(max(img_w / max(1, canvas_w), img_h / max(1, canvas_h))))
                    self.export_png_zoom_var.set("Dopasuj")
                else:
                    factor = 1
                    self.export_png_zoom_scale = 1.0
                    self.export_png_zoom_var.set("100%")
                if factor > 1:
                    image = image.subsample(factor, factor)

                rendered_w = max(1, int(image.width()))
                rendered_h = max(1, int(image.height()))
                self.export_png_preview_photo = image

            x0 = max(0, (canvas_w - rendered_w) // 2)
            y0 = max(0, (canvas_h - rendered_h) // 2)
            self.export_png_image_origin = (x0, y0)
            self.export_png_render_size = (rendered_w, rendered_h)
            self.export_png_image_id = self.export_png_canvas.create_image(
                x0, y0,
                image=self.export_png_preview_photo,
                anchor="nw",
                tags=("png_image",)
            )

            scroll_w = max(canvas_w, x0 + rendered_w)
            scroll_h = max(canvas_h, y0 + rendered_h)
            self.export_png_canvas.configure(scrollregion=(0, 0, scroll_w, scroll_h))
            self.export_png_canvas.create_rectangle(4, 4, canvas_w - 4, canvas_h - 4, outline="#d0d0d0")

            # FIX238F: stabilne ustawienie widoku po zoomie.
            try:
                if getattr(self, "export_png_zoom_fit", True):
                    self.export_png_canvas.xview_moveto(0)
                    self.export_png_canvas.yview_moveto(0)
                elif anchor:
                    fx = max(0.0, min(1.0, float(anchor.get("fx", 0.5))))
                    fy = max(0.0, min(1.0, float(anchor.get("fy", 0.5))))
                    px = max(0, min(canvas_w, int(anchor.get("px", canvas_w // 2))))
                    py = max(0, min(canvas_h, int(anchor.get("py", canvas_h // 2))))
                    target_x = x0 + fx * rendered_w
                    target_y = y0 + fy * rendered_h
                    left = max(0.0, min(float(max(0, scroll_w - canvas_w)), target_x - px))
                    top = max(0.0, min(float(max(0, scroll_h - canvas_h)), target_y - py))
                    self.export_png_canvas.xview_moveto(left / max(1.0, float(scroll_w)))
                    self.export_png_canvas.yview_moveto(top / max(1.0, float(scroll_h)))
                else:
                    # Przeładowanie bez aktywnego zoomu — zachowaj z grubsza obecne położenie.
                    self.export_png_canvas.xview_moveto(max(0.0, min(1.0, float(old_xview[0]))))
                    self.export_png_canvas.yview_moveto(max(0.0, min(1.0, float(old_yview[0]))))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            size_txt = "?"
            try:
                size_txt = f"{png_path.stat().st_size / 1024:.1f} kB"
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            gallery_txt = ""
            try:
                idx = self.get_current_export_png_index()
                total = len(self.export_png_files) if self.export_png_files else 0
                if total > 0 and idx >= 0:
                    gallery_txt = f" | {idx + 1}/{total}"
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.export_png_info_var.set(
                f"Podgląd: {png_path.name}{gallery_txt} | {size_txt} | zoom: {self.export_png_zoom_var.get()} | kółko = płynny zoom, przeciągnij obraz albo użyj pasków"
            )
        except Exception as e:
            self.log_exception("display_export_png", e)
            self.clear_export_png_preview()
            self.export_png_info_var.set(f"Nie udało się wyświetlić PNG: {e}")


    def redisplay_current_export_png(self, anchor=None):
        """FIX238F: odświeża aktualny PNG po zmianie zoomu, opcjonalnie z kotwicą."""
        try:
            if self.export_png_current_path is not None:
                self.display_export_png(self.export_png_current_path, anchor=anchor)
        except Exception as e:
            self.write_log(f"UWAGA: nie udało się odświeżyć zoomu PNG: {e}")


    def get_export_png_zoom_scale_for_step(self):
        """FIX238F: zwraca aktualny zoom procentowy do obsługi +/- i kółka."""
        try:
            if getattr(self, "export_png_zoom_fit", True):
                return 1.0
            return max(0.10, min(8.0, float(getattr(self, "export_png_zoom_scale", 1.0) or 1.0)))
        except Exception:
            return 1.0


    def zoom_export_png_in(self):
        """FIX238F: powiększa PNG małym krokiem wokół środka aktualnego widoku."""
        anchor = self._get_export_png_anchor()
        self.export_png_zoom_fit = False
        current = self.get_export_png_zoom_scale_for_step()
        self.export_png_zoom_scale = min(8.0, current * 1.10)
        self.redisplay_current_export_png(anchor=anchor)


    def zoom_export_png_out(self):
        """FIX238F: pomniejsza PNG małym krokiem wokół środka aktualnego widoku."""
        anchor = self._get_export_png_anchor()
        self.export_png_zoom_fit = False
        current = self.get_export_png_zoom_scale_for_step()
        self.export_png_zoom_scale = max(0.10, current / 1.10)
        self.redisplay_current_export_png(anchor=anchor)


    def zoom_export_png_100(self):
        """FIX238F: ustawia podgląd PNG na 100% i centruje okolice obecnego widoku."""
        anchor = self._get_export_png_anchor()
        self.export_png_zoom_fit = False
        self.export_png_zoom_scale = 1.0
        self.redisplay_current_export_png(anchor=anchor)


    def zoom_export_png_fit(self):
        """FIX238F: dopasowuje podgląd PNG do okna."""
        self.export_png_zoom_fit = True
        self.export_png_zoom_var.set("Dopasuj")
        self.redisplay_current_export_png(anchor=None)


    def on_export_png_mouse_wheel_zoom(self, event):
        """FIX238F: płynniejszy zoom PNG kółkiem z kotwicą pod kursorem."""
        try:
            steps = 0
            if hasattr(event, "delta") and event.delta:
                # Windows zwykle daje +/-120, touchpad potrafi dawać mniejsze wartości.
                delta = float(event.delta)
                steps = int(delta / 120.0) if abs(delta) >= 120 else (1 if delta > 0 else -1)
            elif getattr(event, "num", None) == 4:
                steps = 1
            elif getattr(event, "num", None) == 5:
                steps = -1

            if steps == 0:
                return "break"

            anchor = self._get_export_png_anchor(event)
            self.export_png_zoom_fit = False
            current = self.get_export_png_zoom_scale_for_step()

            # Mały krok daje płynniejsze sterowanie niż wcześniejsze 20%.
            step_factor = 1.06
            if steps > 0:
                new_scale = current * (step_factor ** min(6, steps))
            else:
                new_scale = current / (step_factor ** min(6, abs(steps)))
            self.export_png_zoom_scale = max(0.10, min(8.0, new_scale))

            self.redisplay_current_export_png(anchor=anchor)
            return "break"
        except Exception as e:
            self.write_log(f"UWAGA: błąd płynnego zoomu kółkiem myszy PNG: {e}")
            return "break"


    def on_export_png_pan_start(self, event):
        """FIX238F: rozpoczęcie przesuwania powiększonego PNG myszą."""
        try:
            self.export_png_canvas.focus_set()
            self.export_png_canvas.scan_mark(event.x, event.y)
            self.export_png_canvas.configure(cursor="fleur")
            return "break"
        except Exception:
            return "break"


    def on_export_png_pan_drag(self, event):
        """FIX238F: przeciąganie powiększonego PNG w osadzonym podglądzie."""
        try:
            self.export_png_canvas.scan_dragto(event.x, event.y, gain=1)
            return "break"
        except Exception:
            return "break"


    def on_export_png_pan_end(self, event):
        """FIX238F: zakończenie przesuwania PNG."""
        try:
            self.export_png_canvas.configure(cursor="")
            return "break"
        except Exception:
            return "break"


    def on_export_png_canvas_configure(self, event=None):
        """FIX238F: przy zmianie rozmiaru okna odświeża dopasowany podgląd PNG."""
        try:
            if not getattr(self, "export_png_zoom_fit", True):
                return
            if self.export_png_current_path is None:
                return
            old_id = getattr(self, "export_png_resize_after_id", None)
            if old_id:
                try:
                    self.after_cancel(old_id)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.export_png_resize_after_id = self.after(180, self.redisplay_current_export_png)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


    def get_current_export_png_index(self):
        """FIX171G: zwraca indeks aktualnego obrazka w galerii PNG."""
        if not self.export_png_files:
            return -1
        current = self.export_png_current_path
        if current is None:
            return 0
        try:
            current_resolved = Path(current).resolve()
            for idx, path in enumerate(self.export_png_files):
                try:
                    if Path(path).resolve() == current_resolved:
                        return idx
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 0


    def select_export_png_by_index(self, index):
        """FIX171G: wybiera obrazek PNG z galerii według indeksu."""
        if not self.export_png_files:
            self.refresh_export_png_list()
        if not self.export_png_files:
            return

        count = len(self.export_png_files)
        index = index % count
        path = self.export_png_files[index]

        try:
            values = list(self.export_png_combo["values"])
            if 0 <= index < len(values):
                self.export_png_selected_var.set(values[index])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.display_export_png(path)
        self.update_export_png_gallery_status()


    def show_previous_export_png(self):
        """FIX171G: pokazuje poprzedni obrazek PNG z listy."""
        if not self.export_png_files:
            self.refresh_export_png_list()
        idx = self.get_current_export_png_index()
        if idx < 0:
            return
        self.select_export_png_by_index(idx - 1)


    def show_next_export_png(self):
        """FIX171G: pokazuje następny obrazek PNG z listy."""
        if not self.export_png_files:
            self.refresh_export_png_list()
        idx = self.get_current_export_png_index()
        if idx < 0:
            return
        self.select_export_png_by_index(idx + 1)


    def create_png_html_gallery(self, gallery_dir=None, open_after=True, show_messages=True):
        """FIX172A: tworzy prostą galerię HTML ze znalezionych plików PNG."""
        try:
            self.refresh_export_png_list()
            files = list(self.export_png_files or [])
            if not files:
                if show_messages:
                    messagebox.showinfo(
                        "Galeria HTML",
                        "Brak plików PNG do pokazania. Najpierw użyj: Generuj PNG preview albo Generuj komplet PNG."
                    )
                return None

            try:
                out_dir = self.get_output_dir()
            except Exception:
                out_dir = self.output_dir if hasattr(self, "output_dir") else self._app_global("DEFAULT_OUTPUT_DIR", Path.cwd() / "output")

            # Jeśli podano konkretny folder, używamy go. W przeciwnym razie:
            # jeśli aktualny PNG jest w podkatalogu kompletu PNG, galerię zapisujemy w tym podkatalogu.
            if gallery_dir is None:
                gallery_dir = out_dir
                try:
                    current = Path(self.export_png_current_path) if self.export_png_current_path else None
                    if current is not None and current.exists():
                        gallery_dir = current.parent
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                gallery_dir = Path(gallery_dir)

            io_fs.ensure_directory(gallery_dir, parents=True, exist_ok=True)
            html_path = gallery_dir / "CaseLab3D_PNG_galeria.html"

            # Do galerii bierzemy PNG z aktualnego folderu galerii, a jeśli ich tam nie ma,
            # fallbackiem jest pełna lista z katalogu wyjściowego.
            local_files = []
            try:
                local_files = sorted(
                    [p for p in gallery_dir.glob("*.png") if p.is_file()],
                    key=lambda p: p.stat().st_mtime if p.exists() else 0,
                    reverse=True
                )
            except Exception:
                local_files = []

            gallery_files = local_files if local_files else files

            cards = []
            for path in gallery_files:
                try:
                    rel = path.name if path.parent == gallery_dir else path.resolve().as_uri()
                    title = path.name
                    size_kb = "?"
                    try:
                        size_kb = f"{path.stat().st_size / 1024:.1f} kB"
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                    cards.append(
                        "        <figure>\n"
                        f"            <a href=\"{html_escape(rel)}\" target=\"_blank\">"
                        f"<img src=\"{html_escape(rel)}\" alt=\"{html_escape(title)}\"></a>\n"
                        f"            <figcaption>{html_escape(title)}<br><span>{html_escape(size_kb)}</span></figcaption>\n"
                        "        </figure>"
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            html = f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<title>CaseLab 3D - galeria PNG</title>
<style>
    body {{
        font-family: Segoe UI, Arial, sans-serif;
        margin: 24px;
        background: #f4f4f4;
        color: #222;
    }}
    h1 {{
        margin: 0 0 6px 0;
        font-size: 24px;
    }}
    .meta {{
        color: #666;
        margin-bottom: 18px;
    }}
    .grid {{
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
        gap: 16px;
    }}
    figure {{
        margin: 0;
        padding: 12px;
        background: white;
        border: 1px solid #d0d0d0;
        border-radius: 8px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.08);
    }}
    img {{
        width: 100%;
        height: auto;
        display: block;
        border: 1px solid #ddd;
        background: white;
    }}
    figcaption {{
        font-size: 13px;
        margin-top: 8px;
        word-break: break-word;
    }}
    figcaption span {{
        color: #666;
    }}
</style>
</head>
<body>
<h1>CaseLab 3D - galeria PNG</h1>
<div class="meta">Wygenerowano: {html_escape(stamp)} | Plików PNG: {len(gallery_files)}</div>
<div class="grid">
{chr(10).join(cards)}
</div>
</body>
</html>
"""
            io_fs.save_text(html_path, html, encoding='utf-8')
            self.last_png_gallery_html_path = html_path
            if open_after:
                webbrowser.open(html_path.resolve().as_uri())
            self.write_log(f"OK: utworzono galerię HTML PNG: {html_path.resolve()}")
            self.export_png_info_var.set(f"Galeria HTML: {html_path.name} | plików PNG: {len(gallery_files)}")
            return html_path
        except Exception as e:
            self.log_exception("create_png_html_gallery", e)
            if show_messages:
                messagebox.showerror("Galeria HTML", f"Nie udało się utworzyć galerii HTML.\n\n{e}")
            return None


    def open_last_png_html_gallery(self):
        """FIX172B: otwiera ostatnio utworzoną galerię HTML PNG albo szuka jej w aktualnym folderze PNG."""
        try:
            html_path = None
            if self.last_png_gallery_html_path is not None:
                try:
                    candidate = Path(self.last_png_gallery_html_path)
                    if candidate.exists():
                        html_path = candidate
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if html_path is None:
                try:
                    current = Path(self.export_png_current_path) if self.export_png_current_path else None
                    if current is not None and current.exists():
                        candidate = current.parent / "CaseLab3D_PNG_galeria.html"
                        if candidate.exists():
                            html_path = candidate
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if html_path is None:
                try:
                    out_dir = self.get_output_dir()
                    candidates = sorted(
                        [p for p in out_dir.rglob("CaseLab3D_PNG_galeria.html") if p.is_file()],
                        key=lambda p: p.stat().st_mtime if p.exists() else 0,
                        reverse=True
                    )
                    if candidates:
                        html_path = candidates[0]
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if html_path is None or not Path(html_path).exists():
                messagebox.showinfo(
                    "Galeria HTML",
                    "Nie znaleziono gotowej galerii HTML.\n\nNajpierw użyj: Galeria HTML albo Generuj komplet PNG z opcją HTML po komplecie PNG."
                )
                return

            self.last_png_gallery_html_path = Path(html_path)
            webbrowser.open(Path(html_path).resolve().as_uri())
            self.export_png_info_var.set(f"Otwarta galeria HTML: {Path(html_path).name}")
        except Exception as e:
            self.log_exception("open_last_png_html_gallery", e)
            messagebox.showerror("Galeria HTML", f"Nie udało się otworzyć galerii HTML.\n\n{e}")


    def get_current_png_gallery_dir(self):
        """FIX172C: zwraca folder aktualnej galerii PNG."""
        try:
            current = Path(self.export_png_current_path) if self.export_png_current_path else None
            if current is not None and current.exists():
                return current.parent
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            if self.last_png_gallery_html_path is not None:
                candidate = Path(self.last_png_gallery_html_path)
                if candidate.exists():
                    return candidate.parent
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            return self.get_output_dir()
        except Exception:
            return self.output_dir if hasattr(self, "output_dir") else self._app_global("DEFAULT_OUTPUT_DIR", Path.cwd() / "output")


    def _unique_output_file(self, path):
        """Zwraca nieistniejącą ścieżkę pliku bez nadpisywania poprzedniego wyniku."""
        path = Path(path)
        if not path.exists():
            return path
        stem, suffix = path.stem, path.suffix
        for index in range(1, 10000):
            candidate = path.with_name(f"{stem}_{index:03d}{suffix}")
            if not candidate.exists():
                return candidate
        raise RuntimeError(f"Nie można wyznaczyć unikalnej nazwy pliku: {path}")


    def _write_zip_atomic(self, zip_path, file_entries, text_entries=None):
        """Tworzy ZIP atomowo i sprawdza jego strukturę oraz CRC przed publikacją."""
        zip_path = Path(zip_path)
        io_fs.ensure_directory(zip_path.parent, parents=True, exist_ok=True)
        text_entries = list(text_entries or [])
        file_entries = [(Path(src), str(arcname)) for src, arcname in file_entries]
        expected_names = [arcname for _, arcname in file_entries] + [name for name, _ in text_entries]
        fd, tmp_name = io_fs.make_temp_file(prefix=f'.{zip_path.stem}_', suffix='.zip.tmp', dir=str(zip_path.parent))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
                for source, arcname in file_entries:
                    if not source.is_file():
                        raise FileNotFoundError(f"Brak pliku do ZIP: {source}")
                    archive.write(source, arcname)
                for arcname, content in text_entries:
                    archive.writestr(arcname, content)

            if not tmp_path.is_file() or tmp_path.stat().st_size < 22:
                raise RuntimeError("Utworzony ZIP jest pusty albo niekompletny.")

            with zipfile.ZipFile(tmp_path, "r") as archive:
                names = archive.namelist()
                missing = [name for name in expected_names if name not in names]
                if missing:
                    raise RuntimeError("Brak wpisów w ZIP: " + ", ".join(missing[:5]))
                bad_name = archive.testzip()
                if bad_name:
                    raise RuntimeError(f"Błąd CRC wpisu ZIP: {bad_name}")

            io_fs.atomic_replace(tmp_path, zip_path)
            return zip_path
        except Exception:
            try:
                io_fs.remove_path(tmp_path, missing_ok=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            # Nie pozostawiamy częściowego pliku docelowego z tej próby.
            try:
                if zip_path.exists() and zip_path.stat().st_size < 22:
                    io_fs.remove_path(zip_path)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            raise


    def create_png_gallery_zip(self):
        """FIX172C: pakuje aktualny folder galerii PNG/HTML do jednego pliku ZIP."""
        try:
            gallery_dir = Path(self.get_current_png_gallery_dir())
            if not gallery_dir.exists():
                messagebox.showinfo("ZIP galerii", "Nie znaleziono folderu galerii PNG.")
                return

            png_files = sorted([p for p in gallery_dir.glob("*.png") if p.is_file()])
            html_files = sorted([p for p in gallery_dir.glob("*.html") if p.is_file()])
            scad_files = sorted([p for p in gallery_dir.glob("*.scad") if p.is_file()])

            if not png_files and not html_files:
                messagebox.showinfo(
                    "ZIP galerii",
                    "Brak plików PNG/HTML do spakowania. Najpierw wygeneruj komplet PNG albo galerię HTML."
                )
                return

            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            safe_base = re.sub(r"[^A-Za-z0-9_\-]+", "_", gallery_dir.name).strip("_") or "CaseLab3D_PNG"
            zip_path = self._unique_output_file(gallery_dir.parent / f"{safe_base}_{stamp}.zip")

            file_entries = [(path, path.name) for path in png_files + html_files]
            file_entries.extend((path, f"scad/{path.name}") for path in scad_files)
            info = (
                "CaseLab 3D - paczka galerii PNG\n"
                f"Utworzono: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"Folder źródłowy: {gallery_dir.resolve()}\n"
                f"PNG: {len(png_files)}\n"
                f"HTML: {len(html_files)}\n"
                f"SCAD: {len(scad_files)}\n"
            )
            self._write_zip_atomic(
                zip_path,
                file_entries,
                [("README_PNG_GALERIA.txt", info)],
            )

            self.write_log(f"OK: spakowano galerię PNG do ZIP: {zip_path.resolve()}")
            self.export_png_info_var.set(f"ZIP galerii: {zip_path.name}")

            try:
                webbrowser.open(zip_path.parent.resolve().as_uri())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            messagebox.showinfo(
                "ZIP galerii",
                f"Spakowano galerię PNG/HTML:\n{zip_path.resolve()}\n\n"
                f"PNG: {len(png_files)}\nHTML: {len(html_files)}\nSCAD: {len(scad_files)}"
            )
        except Exception as e:
            self.log_exception("create_png_gallery_zip", e)
            messagebox.showerror("ZIP galerii", f"Nie udało się spakować galerii.\n\n{e}")

    def open_selected_export_png(self):
        """Otwiera aktualnie wybrany plik PNG w zewnętrznym podglądzie systemowym."""
        path = self.export_png_current_path
        if not path or not Path(path).exists():
            messagebox.showinfo("Podgląd PNG", "Brak wybranego pliku PNG do otwarcia.")
            return
        try:
            webbrowser.open(Path(path).resolve().as_uri())
        except Exception as e:
            messagebox.showerror("Podgląd PNG", f"Nie udało się otworzyć pliku PNG.\n\n{e}")

    def open_selected_export_png_folder(self):
        """Otwiera folder aktualnie wybranego pliku PNG."""
        path = self.export_png_current_path
        if not path or not Path(path).exists():
            try:
                self.open_output_dir()
            except Exception:
                messagebox.showinfo("Folder PNG", "Brak wybranego pliku PNG ani katalogu do otwarcia.")
            return
        try:
            webbrowser.open(Path(path).resolve().parent.as_uri())
        except Exception as e:
            messagebox.showerror("Folder PNG", f"Nie udało się otworzyć folderu PNG.\n\n{e}")

