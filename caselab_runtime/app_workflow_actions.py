"""FIX278W1540 MEGA: centralne akcje przepływu pracy aplikacji."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
import json
from pathlib import Path
import sys

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.ui_bridge import messagebox
from caselab_runtime.app_port import app_symbols
(
    DEFAULT_OUTPUT_DIR,
    PROJECTS_DIR,
) = app_symbols(
    __name__,
    "DEFAULT_OUTPUT_DIR",
    "PROJECTS_DIR",
)


def _sync_app_globals(app):
    """R9.11C: powiąż symbole zadeklarowane przez app_symbols (bez kopiowania
    całej przestrzeni nazw aplikacji do globals() tego modułu)."""
    from caselab_runtime.app_port import ensure_app_symbols_bound

    ensure_app_symbols_bound(app)


def on_panel_mount_selected_confirmed(self, event=None, side=None):
    """FIX272P: pojedyncza, deterministyczna obsługa zmiany montażu FRONT/BACK.

    Combobox zmienia StringVar przed wysłaniem <<ComboboxSelected>>. Dlatego:
    - nowa wartość jest odczytywana z widżetu,
    - poprzednia pochodzi WYŁĄCZNIE z *_confirmed_value,
    - po „Nie” cofamy tylko StringVar, bez odtwarzania całej migawki projektu,
    - wartość zatwierdzona zmienia się wyłącznie po „Tak”.
    """
    if side not in ("front", "back"):
        return "break"

    widget = getattr(self, f"{side}_panel_mount_combo", None)
    mount_var = getattr(self, f"{side}_panel_mount_mode", None)
    if widget is None or mount_var is None:
        return "break"

    guard_name = f"_{side}_panel_mount_handler_active"
    if bool(getattr(self, guard_name, False)):
        return "break"

    setattr(self, guard_name, True)
    try:
        new_value = str(mount_var.get() or "")
        confirmed_name = f"_{side}_panel_mount_confirmed_value"
        old_value = str(getattr(self, confirmed_name, "") or "")

        # Pierwsza inicjalizacja po uruchomieniu/wczytaniu projektu.
        if not old_value:
            setattr(self, confirmed_name, new_value)
            return "break"

        if new_value == old_value:
            return "break"

        # W projekcie zablokowanym zawsze wracamy do ostatniej zatwierdzonej wartości.
        if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
            mount_var.set(old_value)
            widget.set(old_value)
            try:
                self.bell()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break"

        accepted = messagebox.askyesno(
            "Potwierdzenie sposobu montażu panelu",
            f"Zmiana sposobu montażu panelu {side.upper()} może przebudować "
            "kieszeń, prowadnice, wycięcia i geometrię panelu.\n\n"
            f"Było: {old_value}\n"
            f"Będzie: {new_value}\n\n"
            "Zastosować tę zmianę?",
            parent=self,
        )

        if not accepted:
            # Nie odtwarzamy całego projektu. W chwili wyboru zmieniła się jedynie
            # wartość StringVar; jej cofnięcie jest kompletne i nie generuje
            # kolejnego <<ComboboxSelected>>.
            mount_var.set(old_value)
            widget.set(old_value)
            self.schedule_preview_update()
            self.write_log(
                f"Anulowano zmianę sposobu montażu panelu {side.upper()}: "
                f"pozostaje „{old_value}”."
            )
            return "break"

        # Dopiero „Tak” aktualizuje stabilny punkt odniesienia.
        setattr(self, confirmed_name, new_value)
        try:
            self.push_parameter_value_undo(
                f"{side}_panel_mount",
                old_value,
                new_value,
                f"sposób montażu panelu {side.upper()}",
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.schedule_preview_update()
        self.write_log(
            f"Potwierdzono sposób montażu panelu {side.upper()}: "
            f"{old_value} → {new_value}."
        )
        return "break"
    except Exception as e:
        try:
            self.log_exception("on_panel_mount_selected_confirmed", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"
    finally:
        setattr(self, guard_name, False)


def apply_export_work_profile(self, profile):
    """Przelacza zestaw ustawien eksportu bez zmiany geometrii projektu."""
    try:
        profile = str(profile or "").strip().lower()
        profiles = {
            "fast": {
                "label": "Szybki podglad",
                "quality": "szybka 800x600",
                "open_after": False,
                "viewall": True,
                "html_auto": False,
                "w": "800",
                "h": "600",
            },
            "check": {
                "label": "Dokladna kontrola",
                "quality": "normalna 1200x900",
                "open_after": False,
                "viewall": True,
                "html_auto": False,
                "w": "1200",
                "h": "900",
            },
            "print": {
                "label": "Druk koncowy",
                "quality": "wysoka 1600x1200",
                "open_after": False,
                "viewall": True,
                "html_auto": True,
                "w": "1600",
                "h": "1200",
            },
        }
        data = profiles.get(profile, profiles["fast"])
        self.png_preview_mode_var.set("jak tryb eksportu")
        self.png_preview_quality_var.set(data["quality"])
        self.png_preview_open_var.set(bool(data["open_after"]))
        self.png_preview_viewall_var.set(bool(data["viewall"]))
        self.png_html_auto_var.set(bool(data["html_auto"]))
        if hasattr(self, "openscad_img_w_var"):
            self.openscad_img_w_var.set(data["w"])
        if hasattr(self, "openscad_img_h_var"):
            self.openscad_img_h_var.set(data["h"])
        if hasattr(self, "openscad_camera_distance_var"):
            self.openscad_camera_distance_var.set("260")
        self.save_app_config()
        self.refresh_openscad_runtime_status(show_popup=False)
        self.refresh_export_diagnostics()
        self.write_log(f"OK: profil eksportu ustawiony: {data['label']}")
        try:
            self.update_top_status_bar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception as e:
        try:
            self.log_exception("apply_export_work_profile", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        messagebox.showerror("Profil eksportu", str(e))


def open_projects_folder(self):
    """FIX230: otwiera folder projektów JSON."""
    try:
        io_fs.ensure_directory(PROJECTS_DIR, parents=True, exist_ok=True)
        self.open_path_with_system(PROJECTS_DIR, "Folder projektów")
    except Exception as e:
        try:
            self.log_exception("open_projects_folder", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            messagebox.showerror("Folder projektów", f"Nie udało się otworzyć folderu projektów.\n\n{e}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def reveal_current_project_file(self):
    """FIX230: pokazuje aktualny projekt JSON w Eksploratorze."""
    try:
        path = getattr(self, "current_project_path", None)
        if not path:
            messagebox.showinfo("Aktualny projekt", "Aktualny projekt nie ma jeszcze pliku. Użyj: Zapisz jako.")
            return
        p = Path(path)
        if not p.exists():
            messagebox.showwarning("Aktualny projekt", f"Plik projektu nie istnieje:\n{p}")
            return
        self.reveal_path_in_explorer(p, "Aktualny projekt")
    except Exception as e:
        try:
            self.log_exception("reveal_current_project_file", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            messagebox.showerror("Aktualny projekt", str(e))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def get_project_json_info(self, path):
    """FIX230: bezpiecznie odczytuje podstawowe informacje z pliku projektu JSON."""
    info = {
        "exists": False,
        "valid_json": False,
        "size": 0,
        "type": "brak",
        "title": "",
        "app_version": "",
        "holes": 0,
        "texts": 0,
        "error": "",
    }
    try:
        if not path:
            return info
        p = Path(path)
        info["exists"] = p.exists() and p.is_file()
        if not info["exists"]:
            return info
        info["size"] = p.stat().st_size
        data = json.loads(p.read_text(encoding="utf-8"))
        info["valid_json"] = isinstance(data, dict)
        if isinstance(data, dict) and data.get("_type") == "CaseLab3D_project_wrapper" and isinstance(data.get("params"), dict):
            data = data["params"]
        if isinstance(data, dict):
            info["type"] = str(data.get("_type", "JSON"))
            info["title"] = str(data.get("project_title", data.get("title", "")))
            info["app_version"] = str(data.get("_app_version_label", data.get("_app_version", "")))
            info["holes"] = len(data.get("holes", [])) if isinstance(data.get("holes", []), list) else 0
            texts = data.get("text_items", data.get("texts", []))
            info["texts"] = len(texts) if isinstance(texts, list) else 0
    except Exception as e:
        info["error"] = str(e)
    return info


def generate_print_set_stl(self):
    """Generuje osobne STL: obudowa, pokrywka, panele i osłony."""
    if not self.ensure_export_preflight("Komplet STL części"):
        return
    result = self.generate_print_set_scad()
    if not result:
        return

    if not self.ensure_export_state_unchanged("Komplet STL części"):
        return

    out_dir, created = result

    try:
        openscad = self.get_openscad_executable()
    except Exception as e:
        messagebox.showwarning(
            "Brak OpenSCAD",
            str(e) + "\n\nWygenerowałem komplet SCAD. Po wskazaniu OpenSCAD możesz ponowić eksport STL."
        )
        self.write_log(f"UWAGA: {e}")
        return

    ok_count = 0
    failed = []

    for mode, label, scad_path in created:
        stl_path = scad_path.with_suffix(".stl")
        try:
            self.write_log(f"OpenSCAD STL: {stl_path.name}")
            result = self.run_openscad_stl_export_quiet(openscad, scad_path, stl_path)

            valid_stl, validation_error = self._validate_stl_file(stl_path)
            if result.returncode != 0 or not valid_stl:
                err = result.stderr[:1000] if result.returncode != 0 else validation_error
                failed.append((stl_path.name, err))
                self.write_log(f"BŁĄD OpenSCAD/walidacji dla {stl_path.name}:")
                self.write_log(err)
            else:
                ok_count += 1
                self.write_log(f"OK: wygenerowano {stl_path.resolve()}")
        except Exception as e:
            failed.append((stl_path.name, str(e)))
            self.write_log(f"BŁĄD eksportu {stl_path.name}: {e}")

    if failed:
        txt = "\n\n".join([f"{name}:\n{err}" for name, err in failed[:3]])
        messagebox.showerror(
            "Eksport kompletu STL częściowo nieudany",
            f"Wygenerowano poprawnie: {ok_count}/{len(created)} STL.\n\n{txt}"
        )
    else:
        messagebox.showinfo(
            "Eksport kompletu STL",
            f"Wygenerowano komplet STL do druku:\n{out_dir.resolve()}"
        )


def save_preview_png(self):
    """
    Zapis rysunku jako PNG.

    Tkinter Canvas natywnie zapisuje PostScript. Tutaj zapisujemy PS,
    a PNG próbujemy utworzyć przez Pillow, jeśli jest zainstalowany.
    Jeśli Pillow nie ma, zostaje plik .ps.
    """
    try:
        self.draw_preview()

        out_dir = DEFAULT_OUTPUT_DIR
        io_fs.ensure_directory(out_dir, exist_ok=True)

        base_name = self.get_base_filename()
        ps_path = out_dir / f"{base_name}_rysunek_pogladowy.ps"
        png_path = out_dir / f"{base_name}_rysunek_pogladowy.png"

        self.preview_canvas.postscript(file=str(ps_path), colormode="color")

        try:
            from PIL import Image
            img = Image.open(ps_path)
            img.save(png_path, "png")
            self.write_log(f"OK: zapisano rysunek PNG: {png_path.resolve()}")
            messagebox.showinfo("Zapisano", f"Zapisano rysunek:\n{png_path}")
        except Exception:
            self.write_log(f"Zapisano PostScript: {ps_path.resolve()}")
            self.write_log("PNG wymaga biblioteki Pillow. Możesz zainstalować: pip install pillow")
            messagebox.showinfo(
                "Zapisano PS",
                f"Zapisano rysunek jako PostScript:\n{ps_path}\n\n"
                "Do PNG zainstaluj Pillow:\n"
                "pip install pillow"
            )

    except Exception as e:
        messagebox.showerror("Błąd zapisu rysunku", str(e))
        self.write_log(f"BŁĄD zapisu rysunku: {e}")


class AppWorkflowActionsController:
    def __init__(self, app):
        self.app=app

    def _call(self, name, *args, **kwargs):
        _sync_app_globals(self.app)
        return globals()[name](self.app, *args, **kwargs)

    def on_panel_mount_selected_confirmed(self, *args, **kwargs):
        return self._call("on_panel_mount_selected_confirmed", *args, **kwargs)

    def apply_export_work_profile(self, *args, **kwargs):
        return self._call("apply_export_work_profile", *args, **kwargs)

    def open_projects_folder(self, *args, **kwargs):
        return self._call("open_projects_folder", *args, **kwargs)

    def reveal_current_project_file(self, *args, **kwargs):
        return self._call("reveal_current_project_file", *args, **kwargs)

    def get_project_json_info(self, *args, **kwargs):
        return self._call("get_project_json_info", *args, **kwargs)

    def generate_print_set_stl(self, *args, **kwargs):
        return self._call("generate_print_set_stl", *args, **kwargs)

    def save_preview_png(self, *args, **kwargs):
        return self._call("save_preview_png", *args, **kwargs)
