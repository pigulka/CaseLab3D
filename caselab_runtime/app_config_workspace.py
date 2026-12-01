"""Kontroler konfiguracji aplikacji i przestrzeni roboczej CaseLab 3D.

FIX278W1240: wydziela zapis/odczyt konfiguracji, układ okna, profile workspace
i presety podglądu bez zmiany publicznego API CaseLabApp.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.ui_bridge import ui_symbol as _r911_ui_symbol
normalize_geometry = _r911_ui_symbol("caselab_ui.window_geometry", "normalize_geometry")
normalize_workspace_snapshot = _r911_ui_symbol("caselab_ui.workspace_snapshot", "normalize_workspace_snapshot")
from caselab_runtime.app_port import app_symbols
(
    technical_log,
) = app_symbols(
    __name__,
    "technical_log",
)


class AppConfigWorkspaceController:
    """Obsługuje konfigurację aplikacji i układ przestrzeni roboczej."""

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

    def _app_constant(self, name, default=None):
        if self._app_module is not None and hasattr(self._app_module, name):
            return getattr(self._app_module, name)
        return self._app_globals.get(name, default)

    def apply_saved_preview_ui_config(self):
        """FIX239Q: odtwarza bezpieczne ustawienia paska podglądu po utworzeniu zmiennych Tk.

        Dotyczy tylko UI podglądu: rzut, widoczność warstw, siatka, snap, HUD
        oraz tryby Spód/LID środek. Nie wpływa na geometrię STL ani eksport.
        """
        try:
            cfg = self.app_config if isinstance(getattr(self, "app_config", None), dict) else {}
            projection = "auto"  # FIX275J: program zawsze startuje w widoku AUTO
            allowed = {"auto", "top", "spód", "spod", "case_bottom", "bottom inside", "bottom_inside", "spód inside", "spod inside", "lid", "lid inside", "front", "front inside", "back", "back inside", "left", "left inside", "right", "right inside", "panel front", "panel front inside", "panel back", "panel back inside", "przekrój x", "przekroj x", "section x", "przekrój y", "przekroj y", "section y"}
            if projection.lower() not in allowed:
                projection = "auto"
            if hasattr(self, "main_preview_projection"):
                self.main_preview_projection.set(projection)

            bool_map = {
                "preview_visible_body": ("preview_visible_body_var", True),
                "preview_visible_lid": ("preview_visible_lid_var", True),
                "preview_visible_front": ("preview_visible_front_var", True),
                "preview_visible_back": ("preview_visible_back_var", True),
                "preview_visible_left": ("preview_visible_left_var", True),
                "preview_visible_right": ("preview_visible_right_var", True),
                "preview_show_body_bottom": ("show_body_bottom_preview", False),
                "preview_show_lid_inside": ("show_lid_inside_preview", False),
                "preview_lid_inside_dimensions_enabled": ("preview_lid_inside_dimensions_enabled_var", True),
                "preview_grid_enabled": ("preview_grid_enabled_var", True),
                "preview_grid_minor": ("preview_grid_minor_var", True),
                "preview_snap_enabled": ("preview_snap_enabled", True),
                "preview_position_hud_enabled": ("preview_position_hud_enabled_var", False),
                "preview_dimension_mode_enabled": ("preview_dimension_mode_enabled_var", True),
                "preview_dimension_body_enabled": ("preview_dimension_body_enabled_var", True),
                "preview_dimension_pcb_enabled": ("preview_dimension_pcb_enabled_var", True),
                "preview_dimension_lid_enabled": ("preview_dimension_lid_enabled_var", True),
                "preview_dimension_lid_inside_enabled": ("preview_dimension_lid_inside_enabled_var", True),
                "preview_dimension_panels_enabled": ("preview_dimension_panels_enabled_var", True),
                "preview_dimension_selected_only": ("preview_dimension_selected_only_var", False),
                "preview_selected_dimension_editor_visible": ("preview_selected_dimension_editor_visible_var", False),
                "preview_body_dimensions_panel_collapsed": ("preview_body_dimensions_panel_collapsed_var", False),
                "preview_pcb_clearances_panel_collapsed": ("preview_pcb_clearances_panel_collapsed_var", False),
                "preview_selected_guides_enabled": ("preview_selected_guides_enabled_var", True),
                "preview_selection_hover_enabled": ("preview_selection_hover_enabled_var", True),
                "preview_selection_outline_enabled": ("preview_selection_outline_enabled_var", True),
                "preview_selection_corners_enabled": ("preview_selection_corners_enabled_var", True),
                "preview_selection_label_enabled": ("preview_selection_label_enabled_var", True),
                "preview_panel_lock_enabled": ("preview_panel_lock_enabled", False),
                "preview_quick_actions_collapsed": ("preview_quick_actions_collapsed_var", False),
                "preview_properties_collapsed": ("preview_properties_collapsed_var", False),
                "preview_legend_visible": ("preview_legend_visible_var", True),
                "preview_auto_legend_visible": ("preview_auto_legend_visible_var", True),
                "preview_legend_collapsed": ("preview_legend_collapsed_var", False),
                "body_space_overlay_visible": ("body_space_overlay_visible_var", True),
                "body_space_overlay_collapsed": ("body_space_overlay_collapsed_var", False),
                "preview_floating_overlays_locked": ("preview_floating_overlays_locked_var", False),
                "preview_floating_overlays_edge_snap": ("preview_floating_overlays_edge_snap_var", True),
                "workspace_focus_mode": ("workspace_focus_mode_var", False),
            }
            for key, (attr, default) in bool_map.items():
                if hasattr(self, attr):
                    try:
                        getattr(self, attr).set(1 if bool(cfg.get(key, default)) else 0)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # FIX278W26: położenia ruchomych ramek podglądu są częścią układu
            # stanowiska pracy. Odtwarzamy je z konfiguracji programu, a nie z
            # projektu, dzięki czemu pozostają takie same po zmianie projektu.
            for key, attr in {
                "preview_position_hud_offset": "preview_position_hud_offset",
                "preview_guide_info_box_offset": "preview_guide_info_box_offset",
                "body_space_overlay_offset": "body_space_overlay_offset",
            }.items():
                raw = cfg.get(key, {})
                if isinstance(raw, dict) and hasattr(self, attr):
                    try:
                        dx = max(-5000.0, min(5000.0, float(raw.get("dx", 0.0) or 0.0)))
                        dy = max(-5000.0, min(5000.0, float(raw.get("dy", 0.0) or 0.0)))
                        setattr(self, attr, {"dx": dx, "dy": dy})
                    except Exception:
                        setattr(self, attr, {"dx": 0.0, "dy": 0.0})

            # FIX274U: po odtworzeniu konfiguracji rzut jest źródłem prawdy.
            # Wcześniej zapisany przełącznik LID inside mógł nie zgadzać się z polem
            # main_preview_projection. W AUTO dawało to błędną orientację strzałek
            # aż do ręcznego przejścia przez duży LID i duży LID inside.
            projection_now = self._preview_projection_value()
            bottom_values = {"spód", "spod", "case_bottom", "case bottom", "body bottom", "dno", "bottom inside", "bottom_inside", "spód inside", "spod inside"}
            lid_inside_values = {"lid inside", "lid_inside", "lid od środka", "lid od srodka", "pokrywka od środka", "pokrywka od srodka"}
            if hasattr(self, "show_body_bottom_preview"):
                self.show_body_bottom_preview.set(1 if projection_now in bottom_values else 0)
            if hasattr(self, "show_lid_inside_preview"):
                # AUTO zaczyna jako zwykły LID. Widok od środka włącza się jawnie
                # przyciskiem In albo wyborem rzutu LID inside.
                self.show_lid_inside_preview.set(1 if projection_now in lid_inside_values else 0)

            if hasattr(self, "preview_grid_step_var"):
                self.preview_grid_step_var.set(str(cfg.get("preview_grid_step", self.preview_grid_step_var.get() or "5")))
            if hasattr(self, "preview_snap_step"):
                self.preview_snap_step.set(str(cfg.get("preview_snap_step", self.preview_snap_step.get() or "1")))
            if hasattr(self, "section_position_var"):
                try:
                    self.section_position_var.set(float(cfg.get("section_position", 0.0)))
                    self.section_position_text_var.set(f"{self.section_position_var.get():.1f} mm")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.log_exception("apply_saved_preview_ui_config", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _read_valid_app_config_file(self, path):
        """Wczytuje plik konfiguracji tylko wtedy, gdy zawiera poprawny słownik JSON."""
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(path)
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError(f"Konfiguracja nie jest obiektem JSON: {path.name}")
        return data

    def _write_app_config_atomic(self, config_data=None, create_backup=True):
        """Atomowo zapisuje konfigurację i zachowuje ostatnią poprawną kopię.

        FIX278W77: właściwy config nigdy nie jest nadpisywany w miejscu. Najpierw
        powstaje kompletny plik tymczasowy, jest ponownie parsowany, a dopiero
        potem zastępuje plik docelowy. Kopia zapasowa jest aktualizowana wyłącznie
        z wcześniej poprawnego pliku głównego.
        """
        data = config_data if isinstance(config_data, dict) else getattr(self, "app_config", {})
        if not isinstance(data, dict):
            data = {}
        payload = json.dumps(data, indent=2, ensure_ascii=False)
        # Kontrola serializacji przed dotknięciem jakiegokolwiek pliku.
        verify = json.loads(payload)
        if not isinstance(verify, dict):
            raise ValueError("Konfiguracja po serializacji nie jest słownikiem JSON")

        if create_backup and self._app_constant("CONFIG_PATH", Path.cwd() / "caselab_config.json").is_file():
            try:
                previous = self._read_valid_app_config_file(self._app_constant("CONFIG_PATH", Path.cwd() / "caselab_config.json"))
                self._atomic_write_text_file(
                    self._app_constant("CONFIG_BACKUP_PATH", Path.cwd() / "caselab_config.backup.json"),
                    json.dumps(previous, indent=2, ensure_ascii=False),
                )
            except Exception as exc:
                # Uszkodzony config główny nie może nadpisać dobrej kopii.
                self.log_exception("_write_app_config_atomic/backup", exc)

        self._atomic_write_text_file(self._app_constant("CONFIG_PATH", Path.cwd() / "caselab_config.json"), payload)
        # Końcowa kontrola pliku opublikowanego.
        published = self._read_valid_app_config_file(self._app_constant("CONFIG_PATH", Path.cwd() / "caselab_config.json"))
        if published != verify:
            raise IOError("Kontrola konfiguracji po atomowym zapisie nie powiodła się")
        return True

    def _preserve_broken_config_file(self, path, role):
        """Zachowuje uszkodzony plik konfiguracji do diagnostyki.

        FIX278W77: dotyczy zarówno pliku głównego, jak i kopii backup. Plik
        otrzymuje unikalną nazwę i nie jest bezpowrotnie kasowany.
        """
        try:
            path = Path(path)
            if not path.is_file():
                return None
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            safe_role = re.sub(r"[^A-Za-z0-9_-]+", "_", str(role or "config"))
            target = path.with_name(f"caselab3d_config.uszkodzony_{safe_role}_{stamp}.json")
            os.replace(path, target)
            return target
        except Exception as exc:
            self.log_exception(f"preserve_broken_config/{role}", exc)
            return None

    def _load_app_config_with_recovery(self):
        """Wczytuje config główny i odzyskuje backup także po zniknięciu pliku.

        FIX278W77: poprawna kopia jest używana nie tylko po uszkodzeniu JSON,
        lecz również wtedy, gdy plik główny został usunięty albo zniknął po
        awarii synchronizacji/antywirusa. Uszkodzona kopia jest zachowywana
        diagnostycznie zamiast pozostawać aktywną przy kolejnych startach.
        """
        main_exists = self._app_constant("CONFIG_PATH", Path.cwd() / "caselab_config.json").is_file()
        if main_exists:
            try:
                return self._read_valid_app_config_file(self._app_constant("CONFIG_PATH", Path.cwd() / "caselab_config.json")), None
            except Exception as main_exc:
                self.log_exception("load_app_config/main_invalid", main_exc)
        else:
            try:
                technical_log(
                    "Brak caselab3d_config.json; próba odzyskania z kopii backup.",
                    context="load_app_config/main_missing",
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if self._app_constant("CONFIG_BACKUP_PATH", Path.cwd() / "caselab_config.backup.json").is_file():
            try:
                recovered = self._read_valid_app_config_file(self._app_constant("CONFIG_BACKUP_PATH", Path.cwd() / "caselab_config.backup.json"))
                # Odtwórz główny config atomowo. Nie aktualizujemy backupu,
                # bo właśnie z niego odzyskujemy dane.
                self._write_app_config_atomic(recovered, create_backup=False)
                return recovered, "backup_missing" if not main_exists else "backup"
            except Exception as backup_exc:
                self.log_exception("load_app_config/backup_invalid", backup_exc)
                self._preserve_broken_config_file(self._app_constant("CONFIG_BACKUP_PATH", Path.cwd() / "caselab_config.backup.json"), "backup")

        # Zachowaj uszkodzony plik główny do diagnostyki zamiast go usuwać.
        if main_exists:
            self._preserve_broken_config_file(self._app_constant("CONFIG_PATH", Path.cwd() / "caselab_config.json"), "main")
        return {}, "empty"

    def sanitize_legacy_preview_config(self, save_to_disk=False):
        """FIX239P: usuwa stare klucze pseudo-3D z konfiguracji i układu okna.

        Funkcja jest celowo defensywna: stare paczki mogły zapisać ustawienia
        w różnych miejscach configu. Nowy podgląd techniczny ma używać wyłącznie
        stabilnych rzutów 2D, więc legacy klucze są kasowane przy starcie i przed
        każdym zapisem konfiguracji.
        """
        try:
            if not isinstance(getattr(self, "app_config", None), dict):
                self.app_config = {}
            legacy_keys = {
                "preview_3d",
                "preview_3d_enabled",
                "preview_3d_angle",
                "preview_3d_angle_var",
                "technical_3d_preview",
                "pseudo_3d",
                "pseudo3d",
            }

            def clean_dict(obj):
                changed = False
                if not isinstance(obj, dict):
                    return False
                for key in list(obj.keys()):
                    if str(key).strip().lower() in legacy_keys:
                        obj.pop(key, None)
                        changed = True
                    else:
                        val = obj.get(key)
                        if isinstance(val, dict):
                            changed = clean_dict(val) or changed
                return changed

            changed = clean_dict(self.app_config)
            layout = self.app_config.get("window_layout")
            if isinstance(layout, dict):
                changed = clean_dict(layout) or changed

            if save_to_disk and changed:
                try:
                    self._write_app_config_atomic(self.app_config)
                except Exception as e:
                    self.log_exception("sanitize_legacy_preview_config/write", e)
            return changed
        except Exception as e:
            try:
                self.log_exception("sanitize_legacy_preview_config", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return False

    def load_app_config(self):
        """Wczytuje lokalne ustawienia programu, np. ścieżkę do OpenSCAD i układ okna."""
        try:
            self.app_config, recovery_mode = self._load_app_config_with_recovery()
            if recovery_mode in {"backup", "backup_missing"}:
                try:
                    reason = (
                        "brakującego pliku głównego"
                        if recovery_mode == "backup_missing"
                        else "uszkodzonego pliku głównego"
                    )
                    technical_log(
                        f"Odzyskano caselab3d_config.json z ostatniej poprawnej kopii po wykryciu {reason}.",
                        context="load_app_config/recovered",
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            elif recovery_mode == "empty":
                try:
                    technical_log(
                        "Konfiguracja główna i kopia były niepoprawne; uruchomiono ustawienia domyślne.",
                        context="load_app_config/defaults",
                    )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            theme_key = str(self.app_config.get("theme", "light")).strip().lower()
            if theme_key not in self._app_constant("THEMES", {}):
                theme_key = "light"
            if hasattr(self, "theme_var"):
                self.theme_var.set(theme_key)
            self.openscad_path_var.set(str(self.app_config.get("openscad_path", "")))
            # FIX253X: przy starcie spróbuj zsynchronizować OpenSCAD z portable/PATH/typową instalacją.
            # Działa cicho; jeśli nic nie znajdzie, audyt nadal pokaże ostrzeżenie konfiguracyjne.
            try:
                self.ensure_openscad_path_var(silent=True, save=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # FIX250R: nie przenosimy do nowej paczki starego absolutnego katalogu output
            # z poprzednich wersji ani z testów. Wcześniej program potrafił próbować
            # uruchomić output\render_latest_scad_to_stl.bat w złym katalogu albo
            # tworzyć ścieżki typu C:\Users\... ze starej paczki.
            saved_output_dir = str(self.app_config.get("output_dir", "")).strip()
            self.output_dir = self.normalize_saved_output_dir(saved_output_dir)
            self.output_dir.mkdir(parents=True, exist_ok=True)
            if hasattr(self, "output_dir_var"):
                self.output_dir_var.set(str(self.output_dir))
            self.app_config["output_dir"] = str(self.output_dir)

            # FIX171B: odtworzenie ostatnich ustawień PNG preview.
            if hasattr(self, "png_preview_mode_var"):
                self.png_preview_mode_var.set(str(self.app_config.get("png_preview_mode", "jak tryb eksportu")))
            if hasattr(self, "png_preview_quality_var"):
                self.png_preview_quality_var.set(str(self.app_config.get("png_preview_quality", "szybka 800x600")))
            if hasattr(self, "openscad_assembly_f6_quality_var"):
                f6_quality = str(self.app_config.get("openscad_assembly_f6_quality", "AUTO — tapeta 48")).strip()
                allowed_f6 = {"AUTO — tapeta 48", "Szybki 40", "Zbalansowany 48", "Pełny fn projektu"}
                if f6_quality not in allowed_f6:
                    f6_quality = "AUTO — tapeta 48"
                self.openscad_assembly_f6_quality_var.set(f6_quality)
            if hasattr(self, "png_preview_open_var"):
                self.png_preview_open_var.set(bool(self.app_config.get("png_preview_open_after", False)))
            if hasattr(self, "png_preview_viewall_var"):
                self.png_preview_viewall_var.set(bool(self.app_config.get("png_preview_viewall", True)))
            if hasattr(self, "png_html_auto_var"):
                self.png_html_auto_var.set(bool(self.app_config.get("png_html_auto_after_set", False)))
            if hasattr(self, "preview_pan_mode_var"):
                mode = str(self.app_config.get("preview_pan_mode", "Rolka")).strip()
                if mode not in ["Rolka", "Alt+LPM", "Ctrl+LPM", "LPM tło"]:
                    mode = "Rolka"
                self.preview_pan_mode_var.set(mode)

            # FIX239O: stary techniczny pseudo-3D jest wyłączony na stałe.
            # Czyścimy jego zapis z konfiguracji, żeby stare paczki lub ręczna
            # edycja caselab3d_config.json nie mogły przywrócić tej ścieżki podglądu.
            try:
                layout = self.app_config.get("window_layout")
                if isinstance(layout, dict):
                    layout.pop("preview_3d", None)
                self.app_config.pop("preview_3d", None)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # FIX239P: dodatkowa defensywna normalizacja po wczytaniu całej konfiguracji.
            # Jeżeli config zawierał legacy klucze pseudo-3D, zapisujemy od razu wersję oczyszczoną.
            self.sanitize_legacy_preview_config(save_to_disk=True)

            # FIX278W1740Q: główny widok AUTO ma po każdym uruchomieniu zaczynać
            # od uporządkowanego układu wyliczonego przez AutoPreviewLayout.
            # Ręczne przesuwanie kafli pozostaje dostępne w bieżącej sesji, ale
            # zapisane przesunięcia z poprzedniej sesji nie rozjeżdżają startu.
            try:
                layout = self.app_config.get("window_layout")
                if not isinstance(layout, dict):
                    layout = {}
                    self.app_config["window_layout"] = layout
                layout["preview_view_offsets"] = {
                    "front": {"dx": 0.0, "dy": 0.0},
                    "back": {"dx": 0.0, "dy": 0.0},
                    "left": {"dx": 0.0, "dy": 0.0},
                    "right": {"dx": 0.0, "dy": 0.0},
                    "lid": {"dx": 0.0, "dy": 0.0},
                    "lid_inside": {"dx": 0.0, "dy": 0.0},
                    "case_bottom": {"dx": 0.0, "dy": 0.0},
                    "panel_front": {"dx": 0.0, "dy": 0.0},
                    "panel_back": {"dx": 0.0, "dy": 0.0},
                    "round_body": {"dx": 0.0, "dy": 0.0},
                    "edge_front_label": {"dx": 0.0, "dy": 0.0},
                    "edge_back_label": {"dx": 0.0, "dy": 0.0},
                }
                self.app_config["preview_auto_align_on_start"] = True
            except Exception as e:
                self.log_exception("auto_align_preview_views_on_start", e)

            # FIX273C: ostatnio używane projekty JSON.
            # Po rozpakowaniu programu do nowego katalogu stare ścieżki absolutne
            # często przestają istnieć. Wtedy odbudowujemy listę z lokalnego
            # katalogu projekty, zamiast pokazywać pustą listę „Ostatnie”.
            recent = self.app_config.get("recent_projects", [])
            if isinstance(recent, list):
                self.recent_projects = [str(p) for p in recent if str(p).strip()][:12]
            else:
                self.recent_projects = []
            try:
                existing_recent = [str(Path(x).resolve()) for x in self.recent_projects if Path(x).exists()]
                local_projects = sorted(
                    [p for p in self._app_constant("PROJECTS_DIR", Path.cwd() / "projects").glob("*.json") if p.is_file()],
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                merged = []
                for item in existing_recent + [str(p.resolve()) for p in local_projects]:
                    if item not in merged:
                        merged.append(item)
                self.recent_projects = merged[:12]
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            # Konfiguracja nie może blokować startu programu.
            self.app_config = {}
            self.openscad_path_var.set("")
            self.output_dir = self._app_constant("DEFAULT_OUTPUT_DIR", str(Path.cwd()))
            self.output_dir.mkdir(parents=True, exist_ok=True)
            if hasattr(self, "output_dir_var"):
                self.output_dir_var.set(str(self.output_dir))
            if hasattr(self, "png_preview_mode_var"):
                self.png_preview_mode_var.set("jak tryb eksportu")
            if hasattr(self, "png_preview_quality_var"):
                self.png_preview_quality_var.set("szybka 800x600")
            if hasattr(self, "openscad_assembly_f6_quality_var"):
                self.openscad_assembly_f6_quality_var.set("AUTO — tapeta 48")
            if hasattr(self, "png_preview_open_var"):
                self.png_preview_open_var.set(False)
            if hasattr(self, "png_preview_viewall_var"):
                self.png_preview_viewall_var.set(True)
            if hasattr(self, "png_html_auto_var"):
                self.png_html_auto_var.set(False)
            if hasattr(self, "preview_pan_mode_var"):
                self.preview_pan_mode_var.set("Rolka")

    def save_app_config(self):
        """Zapisuje lokalne ustawienia programu."""
        if not isinstance(getattr(self, "app_config", None), dict):
            self.app_config = {}

        self.app_config["openscad_path"] = self.openscad_path_var.get().strip()
        if hasattr(self, "theme_var"):
            self.app_config["theme"] = str(self.theme_var.get()).strip().lower() or "light"
        # FIX278W60: znacznik ułatwia rozpoznanie, z której wersji pochodzi
        # lokalna konfiguracja; nie resetuje ustawień użytkownika.
        self.app_config["_config_build"] = self._app_constant("APP_VERSION", "FIX278W1240")
        self.app_config["output_dir"] = self.output_dir_var.get().strip() if hasattr(self, "output_dir_var") else str(self.output_dir)
        if hasattr(self, "png_preview_mode_var"):
            self.app_config["png_preview_mode"] = self.png_preview_mode_var.get().strip()
        if hasattr(self, "png_preview_quality_var"):
            self.app_config["png_preview_quality"] = self.png_preview_quality_var.get().strip()
        if hasattr(self, "openscad_assembly_f6_quality_var"):
            self.app_config["openscad_assembly_f6_quality"] = self.openscad_assembly_f6_quality_var.get().strip()
        if hasattr(self, "png_preview_open_var"):
            self.app_config["png_preview_open_after"] = bool(self.png_preview_open_var.get())
        if hasattr(self, "png_preview_viewall_var"):
            self.app_config["png_preview_viewall"] = bool(self.png_preview_viewall_var.get())
        if hasattr(self, "png_html_auto_var"):
            self.app_config["png_html_auto_after_set"] = bool(self.png_html_auto_var.get())
        if hasattr(self, "preview_pan_mode_var"):
            self.app_config["preview_pan_mode"] = str(self.preview_pan_mode_var.get()).strip() or "Rolka"
        # FIX239Q: zapamiętywanie bezpiecznych opcji stałego paska podglądu.
        if hasattr(self, "main_preview_projection"):
            self.app_config["main_preview_projection"] = str(self.main_preview_projection.get()).strip() or "auto"
        if hasattr(self, "section_position_var"):
            self.app_config["section_position"] = float(self.section_position_var.get())
        for key, attr in {
            "preview_visible_body": "preview_visible_body_var",
            "preview_visible_lid": "preview_visible_lid_var",
            "preview_visible_front": "preview_visible_front_var",
            "preview_visible_back": "preview_visible_back_var",
            "preview_visible_left": "preview_visible_left_var",
            "preview_visible_right": "preview_visible_right_var",
            "preview_show_body_bottom": "show_body_bottom_preview",
            "preview_show_lid_inside": "show_lid_inside_preview",
            "preview_lid_inside_dimensions_enabled": "preview_lid_inside_dimensions_enabled_var",
            "preview_grid_enabled": "preview_grid_enabled_var",
            "preview_grid_minor": "preview_grid_minor_var",
            "preview_snap_enabled": "preview_snap_enabled",
            "preview_position_hud_enabled": "preview_position_hud_enabled_var",
            "preview_dimension_mode_enabled": "preview_dimension_mode_enabled_var",
            "preview_dimension_body_enabled": "preview_dimension_body_enabled_var",
            "preview_dimension_pcb_enabled": "preview_dimension_pcb_enabled_var",
            "preview_dimension_lid_enabled": "preview_dimension_lid_enabled_var",
            "preview_dimension_lid_inside_enabled": "preview_dimension_lid_inside_enabled_var",
            "preview_dimension_panels_enabled": "preview_dimension_panels_enabled_var",
            "preview_dimension_selected_only": "preview_dimension_selected_only_var",
            "preview_selected_dimension_editor_visible": "preview_selected_dimension_editor_visible_var",
            "preview_body_dimensions_panel_collapsed": "preview_body_dimensions_panel_collapsed_var",
            "preview_pcb_clearances_panel_collapsed": "preview_pcb_clearances_panel_collapsed_var",
            "preview_selected_guides_enabled": "preview_selected_guides_enabled_var",
            "preview_selection_hover_enabled": "preview_selection_hover_enabled_var",
            "preview_selection_outline_enabled": "preview_selection_outline_enabled_var",
            "preview_selection_corners_enabled": "preview_selection_corners_enabled_var",
            "preview_selection_label_enabled": "preview_selection_label_enabled_var",
            "preview_panel_lock_enabled": "preview_panel_lock_enabled",
            "preview_quick_actions_collapsed": "preview_quick_actions_collapsed_var",
            "preview_properties_collapsed": "preview_properties_collapsed_var",
            "preview_legend_visible": "preview_legend_visible_var",
            "preview_auto_legend_visible": "preview_auto_legend_visible_var",
            "preview_legend_collapsed": "preview_legend_collapsed_var",
            "body_space_overlay_visible": "body_space_overlay_visible_var",
            "body_space_overlay_collapsed": "body_space_overlay_collapsed_var",
            "preview_floating_overlays_locked": "preview_floating_overlays_locked_var",
            "preview_floating_overlays_edge_snap": "preview_floating_overlays_edge_snap_var",
            "workspace_focus_mode": "workspace_focus_mode_var",
        }.items():
            if hasattr(self, attr):
                try:
                    self.app_config[key] = bool(getattr(self, attr).get())
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if hasattr(self, "preview_grid_step_var"):
            self.app_config["preview_grid_step"] = str(self.preview_grid_step_var.get()).strip() or "5"
        if hasattr(self, "preview_snap_step"):
            self.app_config["preview_snap_step"] = str(self.preview_snap_step.get()).strip() or "1"
        # FIX278W26: zapamiętywanie położeń ruchomych ramek na płótnie.
        for key, attr in {
            "preview_position_hud_offset": "preview_position_hud_offset",
            "preview_guide_info_box_offset": "preview_guide_info_box_offset",
            "body_space_overlay_offset": "body_space_overlay_offset",
        }.items():
            raw = getattr(self, attr, None)
            if isinstance(raw, dict):
                try:
                    self.app_config[key] = {
                        "dx": float(raw.get("dx", 0.0) or 0.0),
                        "dy": float(raw.get("dy", 0.0) or 0.0),
                    }
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if hasattr(self, "recent_projects"):
            self.app_config["recent_projects"] = list(self.recent_projects[:12])
        # FIX278W38: normalizacja konfigurowalnych skrótów przed zapisem.
        try:
            self.app_config["custom_shortcuts"] = self.get_custom_shortcuts()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            # FIX239P: config zapisujemy zawsze bez pozostałości po pseudo-3D.
            self.sanitize_legacy_preview_config(save_to_disk=False)
            self._write_app_config_atomic(self.app_config)
        except Exception as e:
            self.log_exception("save_app_config", e)

    def get_window_layout_config(self):
        """Zwraca słownik konfiguracji układu okna."""
        if not isinstance(getattr(self, "app_config", None), dict):
            self.app_config = {}
        layout = self.app_config.get("window_layout")
        if not isinstance(layout, dict):
            layout = {}
        self.app_config["window_layout"] = layout
        return layout

    def apply_window_workspace_profile(self, profile, *, persist=True):
        """FIX278W540: ustawia gotową proporcję edytora i podglądu.

        Profil zmienia wyłącznie układ okna. Nie ingeruje w widoczność części,
        kamerę, zaznaczenie ani geometrię projektu.
        """
        try:
            profiles = {
                "editor": (0.34, "Większy edytor"),
                "balanced": (0.27, "Zrównoważony"),
                "preview": (0.22, "Większy podgląd"),
            }
            key = str(profile or "").strip().lower()
            if key not in profiles:
                return False
            ratio, label = profiles[key]
            pane = getattr(self, "main_paned", None)
            manager = getattr(self, "responsive_layout", None)
            if pane is None or manager is None:
                return False

            # Świadomie wychodzimy ze zwiniętego panelu. Preset jest jawną
            # decyzją użytkownika i powinien zawsze dać przewidywalny układ.
            manager.set_preferred_ratio(ratio)
            manager.request_update(reason="workspace-profile", immediate=True)
            self.side_panel_collapsed = False
            try:
                self.side_panel_toggle_var.set("Zwiń panel")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            layout = self.get_window_layout_config()
            layout["main_sash_ratio"] = ratio
            layout["layout_workspace_profile"] = key
            layout["layout_profile_version"] = 2
            try:
                sash = int(pane.sashpos(0))
                if sash > 120:
                    layout["main_sash"] = sash
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if persist:
                self.save_app_config()
            self.write_log(f"UI: układ okna — {label}.")
            return True
        except Exception as exc:
            self.log_exception("apply_window_workspace_profile", exc)
            return False

    def apply_window_workspace_profile_shortcut(self, profile, event=None):
        """FIX278W540: obsługa skrótów presetów układu okna."""
        try:
            self.apply_window_workspace_profile(profile)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"

    def save_personal_workspace_snapshot(self, event=None):
        """FIX278W570: zapisuje jeden prywatny układ roboczy użytkownika.

        Zapis obejmuje wyłącznie interfejs: geometrię okna, stan maksymalizacji,
        proporcję separatora oraz aktywną zakładkę. Nie zapisuje ani nie zmienia
        geometrii modelu, kamery podglądu czy zaznaczenia.
        """
        try:
            self.update_idletasks()
            layout = self.get_window_layout_config()
            state = self._safe_get_window_state()
            geometry = str(self.geometry())
            if state == "zoomed":
                geometry = str(layout.get("normal_geometry") or layout.get("geometry") or geometry)

            ratio = layout.get("main_sash_ratio", 0.27)
            try:
                pane = getattr(self, "main_paned", None)
                if pane is not None:
                    width = int(pane.winfo_width())
                    sash = int(pane.sashpos(0))
                    if width > 500 and sash > 120:
                        ratio = sash / width
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            raw = {
                "version": 1,
                "geometry": geometry,
                "maximized": state == "zoomed",
                "main_sash_ratio": ratio,
                "selected_tab": self.get_current_tab_title(),
            }
            snapshot = normalize_workspace_snapshot(raw)
            if snapshot is None:
                raise ValueError("nie udało się utworzyć poprawnego profilu")
            layout["personal_workspace_snapshot"] = snapshot
            self.save_app_config()
            self.write_log("UI: zapisano własny układ roboczy.")
        except Exception as exc:
            self.log_exception("save_personal_workspace_snapshot", exc)
        return "break"

    def restore_personal_workspace_snapshot(self, event=None):
        """FIX278W570: bezpiecznie odtwarza zapisany prywatny układ roboczy."""
        try:
            layout = self.get_window_layout_config()
            snapshot = normalize_workspace_snapshot(layout.get("personal_workspace_snapshot"))
            if snapshot is None:
                self.write_log("UI: brak zapisanego własnego układu roboczego.")
                return "break"

            self._safe_set_window_state("normal")
            self.update_idletasks()
            sx, sy, sw, sh = self._window_virtual_screen_bounds()
            safe_geometry = normalize_geometry(
                snapshot["geometry"], screen_x=sx, screen_y=sy,
                screen_width=sw, screen_height=sh,
                min_width=1024, min_height=680, margin=24,
            )
            self.geometry(safe_geometry)
            self.update_idletasks()

            ratio = float(snapshot["main_sash_ratio"])
            manager = getattr(self, "responsive_layout", None)
            if manager is not None:
                manager.set_preferred_ratio(ratio)
                manager.request_update(reason="workspace-profile", immediate=True)
            self.side_panel_collapsed = False
            try:
                self.side_panel_toggle_var.set("Zwiń panel")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            tab = snapshot.get("selected_tab", "")
            if tab:
                self.select_tab_by_title(tab)
            if snapshot.get("maximized"):
                self.after(80, lambda: self._safe_set_window_state("zoomed"))

            layout["main_sash_ratio"] = ratio
            layout["layout_workspace_profile"] = "personal"
            self.after(160, self.save_window_layout)
            self.write_log("UI: przywrócono własny układ roboczy.")
        except Exception as exc:
            self.log_exception("restore_personal_workspace_snapshot", exc)
        return "break"

    def reset_window_layout(self, save=True):
        """Przywraca domyślny układ okna i opcjonalnie zapisuje go do konfiguracji."""
        try:
            self.geometry("1500x900")
            self._safe_set_window_state("normal")
            if hasattr(self, "main_paned"):
                self.after(150, lambda: self._set_initial_sash_positions(self.main_paned, 99))
            try:
                if hasattr(self, "responsive_layout"):
                    self.after(220, lambda: self.responsive_layout.reset(0.27))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.select_tab_by_title("Obudowa")

            # FIX278W26: reset układu obejmuje również ruchome ramki podglądu.
            self.preview_position_hud_offset = {"dx": 0.0, "dy": 0.0}
            self.preview_guide_info_box_offset = {"dx": 0.0, "dy": 0.0}
            self.body_space_overlay_offset = {"dx": 0.0, "dy": 0.0}
            if hasattr(self, "body_space_overlay_collapsed_var"):
                self.body_space_overlay_collapsed_var.set(0)
            if hasattr(self, "preview_legend_collapsed_var"):
                self.preview_legend_collapsed_var.set(0)

            if save:
                layout = self.get_window_layout_config()
                layout.clear()
                layout.update({
                    "geometry": "1500x900",
                    "normal_geometry": "1500x900",
                    "window_state": "normal",
                    "maximized": False,
                    "main_sash": 405,
                    "main_sash_ratio": 0.27,
                    "layout_profile_version": 2,
                    "layout_workspace_profile": "balanced",
                    "selected_tab": "Obudowa",
                })
                self.save_app_config()
                try:
                    self.write_log("Przywrócono i zapisano domyślny układ okna.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as e:
            try:
                self.write_log(f"UWAGA: nie udało się przywrócić układu okna: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def save_window_layout(self):
        """Zapisuje aktualny rozmiar okna, separator, zakładkę i stan maksymalizacji."""
        try:
            if getattr(self, "_restoring_layout", False):
                return

            layout = self.get_window_layout_config()
            state = self._safe_get_window_state()
            if state in ["iconic", "withdrawn"]:
                state = "normal"

            geometry = str(self.geometry())
            if not re.match(r"^\d+x\d+([+-]\d+){0,2}$", geometry):
                geometry = str(layout.get("geometry", "1500x900"))

            # Przy maksymalizacji zapisujemy stan, ale nie nadpisujemy ostatniego
            # normalnego rozmiaru okna. Dzięki temu po zdjęciu maksymalizacji jest
            # do czego wrócić.
            layout["geometry"] = geometry
            if state == "normal" and geometry != "1x1+0+0":
                layout["normal_geometry"] = geometry
            elif not str(layout.get("normal_geometry", "")).strip():
                layout["normal_geometry"] = str(layout.get("geometry", "1500x900"))

            layout["window_state"] = "zoomed" if state == "zoomed" else "normal"
            layout["maximized"] = state == "zoomed"

            main_sash = None
            try:
                if hasattr(self, "main_paned"):
                    main_sash = int(self.main_paned.sashpos(0))
            except Exception:
                main_sash = layout.get("main_sash", None)

            if isinstance(main_sash, int) and main_sash > 0:
                # Nie zapisujemy jako profilu szerokości całkowicie zwiniętego panelu.
                if main_sash > 120:
                    layout["main_sash"] = main_sash
                    try:
                        pane_width = int(self.main_paned.winfo_width())
                        if pane_width > 500:
                            ratio = max(0.12, min(0.46, main_sash / pane_width))
                            layout["main_sash_ratio"] = round(ratio, 6)
                            layout["layout_profile_version"] = 2
                            if abs(ratio - 0.34) < 0.006:
                                layout["layout_workspace_profile"] = "editor"
                            elif abs(ratio - 0.27) < 0.006:
                                layout["layout_workspace_profile"] = "balanced"
                            elif abs(ratio - 0.22) < 0.006:
                                layout["layout_workspace_profile"] = "preview"
                            else:
                                layout["layout_workspace_profile"] = "custom"
                            manager = getattr(self, "responsive_layout", None)
                            if manager is not None:
                                manager.set_preferred_ratio(ratio)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            selected_tab = self.get_current_tab_title()
            if selected_tab:
                layout["selected_tab"] = selected_tab

            self.save_app_config()
        except Exception as e:
            self.log_exception("save_window_layout", e)

    def schedule_layout_save(self, event=None):
        """Opóźniony zapis układu, żeby nie zapisywać przy każdym pikselu zmiany rozmiaru."""
        if getattr(self, "_restoring_layout", False):
            return
        try:
            if getattr(event, "widget", None) is not self:
                return
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if hasattr(self, "_layout_save_after_id") and self._layout_save_after_id:
            try:
                self.after_cancel(self._layout_save_after_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._layout_save_after_id = self.after(900, self.save_window_layout)

    def apply_workspace_focus_mode(self, persist=True):
        """FIX278W14: jeden przełącznik porządkuje ekran do pracy na rysunku."""
        try:
            active = bool(self.workspace_focus_mode_var.get())
            if active:
                if not hasattr(self, "_workspace_focus_restore_state"):
                    self._workspace_focus_restore_state = {
                        "top_tools": True,
                        "preview_controls": True,
                        "selected_toolbar": True,
                        "preview_info": bool(self.preview_info_visible_var.get()),
                    }
                self.top_tools_visible_var.set(0)
                self.preview_controls_visible_var.set(0)
                self.preview_selected_toolbar_visible_var.set(0)
                self.preview_info_visible_var.set(0)
                self.workspace_focus_mode_toggle_var.set("Normalny UI")
            else:
                state = getattr(self, "_workspace_focus_restore_state", None) or {}
                self.top_tools_visible_var.set(1 if state.get("top_tools", True) else 0)
                self.preview_controls_visible_var.set(1 if state.get("preview_controls", True) else 0)
                self.preview_selected_toolbar_visible_var.set(1 if state.get("selected_toolbar", True) else 0)
                self.preview_info_visible_var.set(1 if state.get("preview_info", False) else 0)
                self.workspace_focus_mode_toggle_var.set("Więcej miejsca")
                self._workspace_focus_restore_state = None

            self.apply_top_tools_visibility()
            self.apply_preview_controls_visibility()
            self.apply_preview_selected_toolbar_visibility()
            self.apply_preview_info_visibility()
            self.apply_preview_compact_bars_visibility(schedule_update=False, persist=False)
            self.schedule_preview_update()
            if persist:
                self.save_app_config()
        except Exception as e:
            try:
                self.log_exception("apply_workspace_focus_mode", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def toggle_workspace_focus_mode(self):
        """FIX278W14: szybkie przełączenie między normalnym UI i większym rysunkiem."""
        try:
            self.close_all_field_tooltips()
            self.workspace_focus_mode_var.set(0 if self.workspace_focus_mode_var.get() else 1)
            self.apply_workspace_focus_mode()
            self.write_log(
                "UI: tryb Więcej miejsca ON — schowano gęste paski nad rysunkiem."
                if self.workspace_focus_mode_var.get()
                else "UI: tryb Więcej miejsca OFF — przywrócono normalny układ."
            )
        except Exception as e:
            try:
                self.log_exception("toggle_workspace_focus_mode", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def apply_preview_workspace_preset(self, preset):
        """FIX278W14: gotowe presety widoku do pracy na rysunku."""
        try:
            preset = str(preset or "").strip().lower()
            if preset == "clean":
                self.workspace_focus_mode_var.set(1)
                self.preview_grid_enabled_var.set(0)
                self.preview_grid_minor_var.set(0)
                self.preview_position_hud_enabled_var.set(0)
                self.preview_selected_guides_enabled_var.set(0)
                self.preview_legend_visible_var.set(0)
                self.body_space_overlay_visible_var.set(0)
                label = "Czysty rysunek"
            elif preset == "technical":
                self.workspace_focus_mode_var.set(0)
                self.preview_grid_enabled_var.set(1)
                self.preview_grid_minor_var.set(1)
                self.preview_position_hud_enabled_var.set(1)
                self.preview_selected_guides_enabled_var.set(1)
                self.preview_legend_visible_var.set(1)
                self.body_space_overlay_visible_var.set(1)
                label = "Techniczny"
            elif preset == "edit":
                self.workspace_focus_mode_var.set(0)
                self.preview_grid_enabled_var.set(1)
                self.preview_grid_minor_var.set(0)
                self.preview_position_hud_enabled_var.set(1)
                self.preview_selected_guides_enabled_var.set(1)
                self.preview_legend_visible_var.set(1)
                self.body_space_overlay_visible_var.set(1)
                label = "Edycja"
            else:
                return

            self.apply_workspace_focus_mode(persist=False)
            self.apply_top_tools_visibility()
            self.apply_preview_controls_visibility()
            self.apply_preview_info_visibility()
            self.schedule_preview_update()
            self.save_app_config()
            self.write_log(f"UI: zastosowano preset widoku — {label}.")
        except Exception as e:
            try:
                self.log_exception("apply_preview_workspace_preset", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def apply_preview_workspace_preset_shortcut(self, preset, event=None):
        """FIX278W14: skróty Ctrl+Alt+1/2/3 dla presetów widoku."""
        try:
            self.apply_preview_workspace_preset(preset)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"

    def toggle_workspace_focus_mode_shortcut(self, event=None):
        """FIX278W14: Ctrl+Alt+0 przełącza większy obszar rysunku."""
        try:
            self.toggle_workspace_focus_mode()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break"
