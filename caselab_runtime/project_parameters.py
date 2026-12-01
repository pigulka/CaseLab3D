"""Kontroler synchronizacji parametrów projektu CaseLab 3D.

FIX278W1240: wydziela odczyt i nakładanie parametrów projektu z głównej
klasy aplikacji, zachowując publiczne API CaseLabApp.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
import sys

from caselab_core.tilting_display_assembly import normalize_tilting_display_spec
from caselab_core.display_mode_contract import normalize_display_project_state
from caselab_core.text_aliases import merge_text_aliases
from caselab_core.reference_lid_compat import repair_legacy_tft_project_params, restore_z91_legacy_tft_wall_holes, legacy_tft_zero_receiver_seed, canonicalize_legacy_tft_zero_receiver_params, safe_z46_reference_available, procedural_usb_pocket_fallback_required
from caselab_geometry.rigid_ridge_snap import (
    RIDGE_SOCKET_SKIN_MARGIN,
    ridge_socket_depth_limits,
)
from caselab_runtime.preview_selection.visibility_context import PreviewVisibilityContextMixin


# A50H15Z46: ten dedykowany build eksportuje LID z zatwierdzonej bryły
# referencyjnej Z46. Głębokość gniazd RIDGE jest więc cechą tej bryły, a nie
# parametrem ponownie generowanym przez ogólny generator. Utrzymujemy jedną
# wartość w GUI, podglądzie i zapisywanym projekcie, także po otwarciu starego
# pliku TEST3, w którym było jeszcze 0.70 mm.
Z46_REFERENCE_LID_SNAP_SOCKET_DEPTH_MM = 0.65
Z46_USES_CALIBRATED_REFERENCE_LID = True


def normalize_z46_reference_lid_params(params):
    """Zwraca kopię parametrów z kalibracją wymuszoną przez LID Z46."""
    normalized = dict(params) if isinstance(params, dict) else {}
    normalized["shell_snap_socket_depth"] = Z46_REFERENCE_LID_SNAP_SOCKET_DEPTH_MM
    return normalized


def _z96_force_entry_value(app, key, value):
    """Wpisuje wartość migracji do pola GUI niezależnie od jego blokady.

    Używane tylko do synchronizacji danych projektu. Stan ``disabled``/
    ``readonly`` jest przywracany po wpisie, więc użytkownik nie dostaje
    dodatkowych praw do edycji.
    """
    entry = getattr(app, "entries", {}).get(key)
    if entry is None:
        return False
    old_state = None
    try:
        try:
            old_state = str(entry.cget("state"))
        except Exception:
            old_state = None
        if old_state in ("disabled", "readonly"):
            try:
                entry.configure(state="normal")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            app.set_entry_value(key, value)
        except Exception:
            entry.delete(0, "end")
            entry.insert(0, str(value))
        return True
    except Exception:
        return False
    finally:
        if old_state in ("disabled", "readonly"):
            try:
                entry.configure(state=old_state)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def normalize_legacy_shell_snap_params(params):
    """Z90: usuwa przeciek ukrytego stanu RIDGE przy otwieraniu starych projektów.

    Projekty sprzed W1746B3W nie zapisywały ``shell_snap_ridge_enabled``.
    W takim pliku brak klucza oznacza klasyczny zatrzask punktowy, a nie
    "zachowaj to, co było w poprzednio otwartym projekcie".  Jawnie wpisujemy
    więc bezpieczne wartości nowych pól przed nakładaniem danych na widżety.

    Istniejących wartości NIE zmieniamy — projekt, który rzeczywiście zapisał
    RIDGE=1, nadal otworzy się z RIDGE=1.
    """
    normalized = dict(params) if isinstance(params, dict) else {}
    repairs = []
    if "shell_snap_ridge_enabled" not in normalized:
        normalized["shell_snap_ridge_enabled"] = False
        repairs.append("legacy_missing_ridge_disabled")
    if "shell_snap_socket_depth" not in normalized:
        normalized["shell_snap_socket_depth"] = Z46_REFERENCE_LID_SNAP_SOCKET_DEPTH_MM
        repairs.append("legacy_missing_ridge_socket_depth")
    if "shell_snap_socket_inset" not in normalized:
        normalized["shell_snap_socket_inset"] = 0.0
        repairs.append("legacy_missing_ridge_socket_inset")
    return normalized, repairs


def resolve_project_entry_values(params, default_entry_values, entry_keys):
    """Z104: deterministyczne wartości pól podczas wczytywania projektu.

    Stare projekty nie zawierają części nowszych kluczy. Brak klucza nie może
    oznaczać „zostaw wartość z poprzednio otwartego projektu”, bo wtedy ten sam
    plik daje inną geometrię zależnie od kolejności otwierania. Dla brakujących
    pól używamy migawki wartości startowych zapisanej po ``_set_defaults()``.

    Funkcja nie mutuje ``params`` — brak klucza nadal pozostaje widoczny dla
    migracji, które rozpoznają starszy format właśnie po jego nieobecności.
    """
    src = params if isinstance(params, dict) else {}
    defaults = default_entry_values if isinstance(default_entry_values, dict) else {}
    result = {}
    for key in entry_keys:
        if key in src:
            result[key] = src[key]
        elif key in defaults:
            result[key] = defaults[key]
    return result


def project_needs_legacy_tft_flush_mode(app):
    """Z82R1/R9.10B: True, gdy migracja Z80 rozpoznała projekt linii H7 -> H8 (flush).

    Wspólna reguła dla odczytu parametrów i odtwarzania kontrolek projektu.
    """
    try:
        repairs = tuple(getattr(app, "_z80_last_tft_project_repairs", ()) or ())
    except Exception:
        repairs = ()
    return "legacy_h7_to_h8" in repairs


def missing_tilting_display_control_defaults():
    """Z104: bezpieczny stan kontrolek dla projektu bez sekcji tilting_display_*.

    Zwracamy zwykły dict, aby release-test mógł zweryfikować kontrakt bez
    uruchamiania Tkintera.
    """
    return {
        "tilting_display_enabled_var": False,
        "tilting_display_source_var": "TFT Z PROJEKTU",
        "tilting_display_auto_fit_var": True,
        "tilting_display_mode_var": "WYŁĄCZONY",
        "tilting_display_angle_var": 35.0,
        "tilting_display_position_var": "UPPER_CENTER",
        "tilting_display_window_w_var": 38.0,
        "tilting_display_window_h_var": 18.0,
        "tilting_display_panel_margin_var": 6.0,
        "tilting_display_panel_thickness_var": 2.2,
        "tilting_display_support_width_var": 4.0,
        "tilting_display_cable_slot_w_var": 8.0,
        "tilting_display_cable_slot_h_var": 2.4,
        "tilting_display_lock_notch_var": True,
        "tilting_display_hinge_pin_d_var": 2.4,
        "tilting_display_hinge_clearance_var": 0.25,
        "tilting_display_hinge_pin_entry_side_var": "PRAWA",
        "tilting_display_mount_hole_d_var": 3.0,
        "tilting_display_mount_mode_var": "AUTO",
        "tilting_display_retainer_thickness_var": 1.8,
        "tilting_display_retainer_screw_d_var": 2.0,
        "tilting_display_retainer_clearance_var": 0.30,
        "tilting_display_retainer_overlap_var": 1.6,
        "tilting_display_pcb_clearance_var": 0.30,
        "tilting_display_locator_enabled_var": True,
        "tilting_display_locator_clearance_var": 0.18,
        "tilting_display_strain_relief_enabled_var": True,
        "tilting_display_lid_integration_mode_var": "ZLICOWANY Z LID — H8",
        "tilting_display_lid_flush_gap_var": 0.45,
        "tilting_display_hinge_motion_clearance_var": 0.40,
    }


class ProjectParametersController:
    """Odczytuje i stosuje parametry, delegując stan do CaseLabApp."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_global(self, name):
        """Pobiera jawnie helper z modułu głównego aplikacji."""
        module = sys.modules.get(self.app.__class__.__module__)
        if module is None or not hasattr(module, name):
            raise RuntimeError(f"Brak wymaganego helpera parametrów: {name}")
        return getattr(module, name)

    def read_params(self):
        # Jawne zależności od helperów modułu głównego — bez ukrytych globali.
        parse_float = self._app_global("parse_float")
        positive_float_from_entry = self._app_global("positive_float_from_entry")
        round_post_circle_safe_diameter = self._app_global("round_post_circle_safe_diameter")
        holes_to_scad = self._app_global("holes_to_scad")
        texts_to_scad = self._app_global("texts_to_scad")
        # FIX263: gdy aktywny jest tryb automatyczny, PCB Z oraz wysokości
        # słupków są synchronizowane z minimalną bezpieczną wysokością nad LiPo.
        # Synchronizacja odbywa się przed odczytem parametrów, dzięki czemu ten sam
        # wynik trafia do podglądu, audytu, pliku projektu i generatora SCAD/STL.
        try:
            self.sync_auto_pcb_z_over_lipo()
        except Exception as e:
            try:
                self.log_exception("read_params/sync_auto_pcb_z_over_lipo", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def auto_positive_float_from_entry(entry, name, default_value):
            """Pobiera dodatnią liczbę z pola albo akceptuje 'auto'.

            FIX251Q: pola wolnego środka ramki panelu mogą mieć wartość 'auto'.
            Wtedy wartość jest liczona z aktualnej szerokości PCB i zapasu, zamiast
            blokować zapis komunikatem 'wpisz liczbę'.
            """
            raw = str(entry.get()).strip().lower().replace(',', '.')
            if raw in ('', 'auto'):
                return max(0.0, float(default_value))
            value = parse_float(raw, name)
            if value < 0:
                raise ValueError(f"Pole '{name}' nie może być ujemne.")
            return value

        def bool_from_entry(key, default=False):
            """FIX259L: pola LiPo akceptuja 0/1 oraz true/false z pliku JSON."""
            try:
                entry = self.entries.get(key)
                raw = str(entry.get() if entry is not None else default).strip().lower()
            except Exception:
                raw = str(default).strip().lower()
            raw = raw.replace(",", ".")
            if raw in ["1", "1.0", "true", "tak", "yes", "on", "y", "t", "prawda"]:
                return True
            if raw in ["0", "0.0", "false", "nie", "no", "off", "n", "f", "falsz", "fałsz", ""]:
                return False
            try:
                return float(raw) > 0
            except Exception:
                return bool(default)

        # A50: ruchomy ekran jest pełnoprawnym stanem projektu, a nie tylko
        # chwilową wartością widgetów A49. Dzięki temu zapis/odczyt, Undo/Redo
        # i eksport ALL STL używają dokładnie tych samych wymiarów.
        def _var_value(attr, default):
            obj = getattr(self, attr, None)
            if obj is None:
                return default
            try:
                return obj.get()
            except Exception:
                return default

        tilting_display_source = str(_var_value("tilting_display_source_var", "TFT Z PROJEKTU") or "TFT Z PROJEKTU")

        def _should_force_legacy_tft_flush_mode():
            """Z82R1: wymusza H8/flush dla projektów naprawionych migracją Z80.

            Chroni eksport SCAD/STL i zapis projektu przed regresją, w której
            GUI lub zapisany projekt zachował historyczne "classic", mimo że
            otwarty projekt został już rozpoznany jako linia H8/flush.
            """
            return project_needs_legacy_tft_flush_mode(self)


        def _project_tft_source_values():
            try:
                enabled = bool(self.lid_display_enabled_var.get()) if hasattr(self, "lid_display_enabled_var") else False
            except Exception:
                enabled = False
            def _e(key, default=0.0):
                try:
                    widget = self.entries.get(key)
                    return float(str(widget.get()).strip().replace(",", ".")) if widget is not None else float(default)
                except Exception:
                    return float(default)
            ww = max(_e("lid_display_window_w", 0.0), 0.0)
            wh = max(_e("lid_display_window_h", 0.0), 0.0)
            pw = max(_e("lid_display_pocket_w", ww), ww)
            ph = max(_e("lid_display_pocket_h", wh), wh)
            pd = max(_e("lid_display_pocket_depth", 0.0), 0.0)
            spx = max(_e("lid_display_screw_spacing_x", 0.0), 0.0)
            spy = max(_e("lid_display_screw_spacing_y", 0.0), 0.0)
            post_d = max(_e("lid_display_post_d", 4.5), 2.4)
            screw_d = max(_e("lid_display_screw_d", 2.2), 1.0)
            try:
                posts_enabled = bool(self.lid_display_posts_enabled_var.get()) if hasattr(self, "lid_display_posts_enabled_var") else True
            except Exception:
                posts_enabled = True
            if ww <= 0.0 or wh <= 0.0:
                return {}
            margin = max((pw - ww) / 2.0 + 1.5, (ph - wh) / 2.0 + 1.5, 2.0)
            return {
                "enabled": enabled, "window_w": ww, "window_h": wh,
                "panel_margin": margin, "module_w": pw, "module_h": ph,
                "module_depth": pd, "screw_spacing_x": spx, "screw_spacing_y": spy,
                "post_d": post_d, "screw_d": screw_d, "posts_enabled": posts_enabled,
            }

        _project_tft = _project_tft_source_values() if tilting_display_source.strip().upper() == "TFT Z PROJEKTU" else {}
        _tilting_lid_integration_mode = _var_value("tilting_display_lid_integration_mode_var", "ZLICOWANY Z LID")
        if _should_force_legacy_tft_flush_mode():
            _raw_legacy_mode = str(_tilting_lid_integration_mode or "").strip().lower()
            _classic_aliases = {
                "classic", "h7 — na pokrywce / zawias w lid", "h7 - na pokrywce / zawias w lid",
                "klasyczny", "na pokrywce", "klasyczny / na pokrywce", "raised_on_lid",
            }
            if _raw_legacy_mode in _classic_aliases or not _raw_legacy_mode:
                _tilting_lid_integration_mode = "ZLICOWANY Z LID — H8"
                try:
                    if hasattr(self, "tilting_display_lid_integration_mode_var"):
                        self.tilting_display_lid_integration_mode_var.set(_tilting_lid_integration_mode)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        tilting_display_spec = normalize_tilting_display_spec({
            "enabled": _var_value("tilting_display_enabled_var", False),
            "auto_fit": _var_value("tilting_display_auto_fit_var", True),
            "mode": _var_value("tilting_display_mode_var", "PODNIESIONY"),
            "angle_deg": _var_value("tilting_display_angle_var", 35.0),
            "position": _var_value("tilting_display_position_var", "AUTO"),
            "window_w": _project_tft.get("window_w", _var_value("tilting_display_window_w_var", 38.0)),
            "window_h": _project_tft.get("window_h", _var_value("tilting_display_window_h_var", 18.0)),
            "panel_margin": _project_tft.get("panel_margin", _var_value("tilting_display_panel_margin_var", 6.0)),
            "panel_thickness": _var_value("tilting_display_panel_thickness_var", 2.2),
            "support_width": _var_value("tilting_display_support_width_var", 4.0),
            "cable_slot_w": _var_value("tilting_display_cable_slot_w_var", 8.0),
            "cable_slot_h": _var_value("tilting_display_cable_slot_h_var", 2.4),
            "lock_notch": _var_value("tilting_display_lock_notch_var", True),
            "hinge_pin_d": _var_value("tilting_display_hinge_pin_d_var", 2.4),
            "hinge_clearance": _var_value("tilting_display_hinge_clearance_var", 0.25),
            "hinge_pin_entry_side": _var_value("tilting_display_hinge_pin_entry_side_var", "PRAWA"),
            "hinge_pin_access_extra": 0.20,
            "mount_hole_d": _var_value("tilting_display_mount_hole_d_var", 3.0),
            "mount_mode": _var_value("tilting_display_mount_mode_var", "AUTO"),
            "retainer_thickness": _var_value("tilting_display_retainer_thickness_var", 1.8),
            "retainer_screw_d": _var_value("tilting_display_retainer_screw_d_var", 2.0),
            "retainer_clearance": _var_value("tilting_display_retainer_clearance_var", 0.30),
            "retainer_overlap": _var_value("tilting_display_retainer_overlap_var", 1.6),
            "pcb_clearance": _var_value("tilting_display_pcb_clearance_var", 0.30),
            "locator_enabled": _var_value("tilting_display_locator_enabled_var", True),
            "locator_clearance": _var_value("tilting_display_locator_clearance_var", 0.18),
            "strain_relief_enabled": _var_value("tilting_display_strain_relief_enabled_var", True),
            "strain_relief_offset": 1.2,
            "retainer_boss_height": 0.80,
            "lid_integration_mode": _tilting_lid_integration_mode,
            "lid_flush_gap": _var_value("tilting_display_lid_flush_gap_var", 0.45),
            "hinge_motion_clearance": _var_value("tilting_display_hinge_motion_clearance_var", 0.40),
        })

        # A50F: AUTO wybiera istniejące śruby TFT tylko przy bezpiecznym rozstawie.
        _mount_requested = str(tilting_display_spec.get("mount_mode", "auto") or "auto")
        _mount_actual = "retainer"
        if _project_tft:
            _ww = float(_project_tft.get("window_w", 0.0) or 0.0); _wh = float(_project_tft.get("window_h", 0.0) or 0.0)
            _mw = float(_project_tft.get("module_w", 0.0) or 0.0); _mh = float(_project_tft.get("module_h", 0.0) or 0.0)
            _spx = float(_project_tft.get("screw_spacing_x", 0.0) or 0.0); _spy = float(_project_tft.get("screw_spacing_y", 0.0) or 0.0)
            _pd = float(_project_tft.get("post_d", 4.5) or 4.5); _pr = _pd/2.0
            _px = _spx/2.0; _py = _spy/2.0
            _valid_posts = bool(_project_tft.get("posts_enabled", True)) and _spx > _pd+2.0 and _spy > _pd+2.0
            _valid_posts = _valid_posts and (_px+_pr <= _mw/2.0+3.0 and _py+_pr <= _mh/2.0+3.0)
            _valid_posts = _valid_posts and (_px-_pr >= _ww/2.0+0.35 or _py-_pr >= _wh/2.0+0.35)
            if _mount_requested == "project_screws" and _valid_posts:
                _mount_actual = "project_screws"
            elif _mount_requested == "auto" and _valid_posts:
                _mount_actual = "project_screws"

        # Wymiar mechaniczny A50F obejmuje nie tylko okno/PCB, ale również
        # cztery punkty śrub ramki dociskowej, jeżeli AUTO wybrał docisk.
        _resolved_panel_w = float(tilting_display_spec["panel_w"])
        _resolved_panel_h = float(tilting_display_spec["panel_h"])
        if _project_tft:
            _mw = float(_project_tft.get("module_w", 0.0) or 0.0); _mh = float(_project_tft.get("module_h", 0.0) or 0.0)
            _resolved_panel_w = max(_resolved_panel_w, _mw + 3.2)
            _resolved_panel_h = max(_resolved_panel_h, _mh + 3.2)
            if _mount_actual == "retainer":
                _rsd = float(tilting_display_spec.get("retainer_screw_d", 2.0))
                _boss_d = max(_rsd + 3.2, 5.0)
                _pocket_w = _mw + 0.70; _pocket_h = _mh + 0.70
                _boss_x = _pocket_w/2.0 + 1.0 + _boss_d/2.0
                _boss_y = _pocket_h/2.0 + 1.0 + _boss_d/2.0
                _resolved_panel_w = max(_resolved_panel_w, 2.0*(_boss_x + _boss_d/2.0 + 0.8))
                _resolved_panel_h = max(_resolved_panel_h, 2.0*(_boss_y + _boss_d/2.0 + 0.8))


        params = {
            "case_shape": self.case_shape.get() if hasattr(self, "case_shape") else "prostokątna",
            "material": (self.material_var.get() if hasattr(self, "material_var") else "PLA"),
            "round_lid_style": self.round_lid_style.get() if hasattr(self, "round_lid_style") else "inner_rim",
            "round_d": positive_float_from_entry(self.entries["round_d"], "Średnica zewnętrzna okrągłej obudowy"),
            "round_wall": positive_float_from_entry(self.entries["round_wall"], "Grubość ściany obudowy"),
            "round_post_circle_d": positive_float_from_entry(self.entries["round_post_circle_d"], "Średnica rozmieszczenia słupków"),
            "round_post_count": max(3, int(round(parse_float(self.entries["round_post_count"].get() or "4", "Liczba słupków okrągłych")))),
            "case_w": positive_float_from_entry(self.entries["case_w"], "Szerokość obudowy"),
            "case_l": positive_float_from_entry(self.entries["case_l"], "Długość obudowy"),
            "case_h": positive_float_from_entry(self.entries["case_h"], "Wysokość obudowy"),
            "shell_construction_mode": self.shell_construction_mode.get() if hasattr(self, "shell_construction_mode") else "klasyczna BODY + LID",
            "shell_split_z": positive_float_from_entry(self.entries["shell_split_z"], "Wysokość dolnej połówki BODY"),
            "shell_upper_h": positive_float_from_entry(self.entries["shell_upper_h"], "Wysokość górnej połówki LID"),
            "shell_upper_top_th": positive_float_from_entry(self.entries["shell_upper_top_th"], "Grubość dachu górnej połówki"),
            "shell_preview_gap": max(0.0, parse_float(self.entries["shell_preview_gap"].get() or "12", "Szczelina podglądu BODY–LID")),
            "scad_preview_layout": self.scad_preview_layout_var.get() if hasattr(self, "scad_preview_layout_var") else "Pionowo — jedna nad drugą",
            "scad_preview_lid_orientation": self.scad_preview_lid_orientation_var.get() if hasattr(self, "scad_preview_lid_orientation_var") else "Montażowa",
            "scad_preview_style": self.scad_preview_style_var.get() if hasattr(self, "scad_preview_style_var") else "Techniczny kolorowy",
            "scad_preview_show_body": bool(self.scad_preview_show_body_var.get()) if hasattr(self, "scad_preview_show_body_var") else True,
            "scad_preview_show_lid": bool(self.scad_preview_show_lid_var.get()) if hasattr(self, "scad_preview_show_lid_var") else True,
            "scad_preview_show_pcb": bool(self.scad_preview_show_pcb_var.get()) if hasattr(self, "scad_preview_show_pcb_var") else True,
            "scad_preview_show_panels": bool(self.scad_preview_show_panels_var.get()) if hasattr(self, "scad_preview_show_panels_var") else False,
            "scad_preview_panels_mode": self.scad_preview_panels_mode_var.get() if hasattr(self, "scad_preview_panels_mode_var") else "Osadzone w obudowie",
            "scad_preview_show_display_clamp": bool(self.scad_preview_show_display_clamp_var.get()) if hasattr(self, "scad_preview_show_display_clamp_var") else True,
            "scad_preview_show_battery_cover": bool(self.scad_preview_show_battery_cover_var.get()) if hasattr(self, "scad_preview_show_battery_cover_var") else True,
            "scad_preview_show_lightpipe": bool(self.scad_preview_show_lightpipe_var.get()) if hasattr(self, "scad_preview_show_lightpipe_var") else True,
            "audit_tight_case": bool(self.tight_case_audit_var.get()) if hasattr(self, "tight_case_audit_var") else True,
            "shell_joint_enabled": bool_from_entry("shell_joint_enabled", True),
            "shell_joint_h": positive_float_from_entry(self.entries["shell_joint_h"], "Wysokość pióra i rowka"),
            "shell_joint_th": positive_float_from_entry(self.entries["shell_joint_th"], "Grubość pióra"),
            "shell_joint_clearance": max(0.0, parse_float(self.entries["shell_joint_clearance"].get() or "0.30", "Luz między piórem a rowkiem")),
            "shell_snap_enabled": bool_from_entry("shell_snap_enabled", True),
            "shell_snap_ridge_enabled": bool_from_entry("shell_snap_ridge_enabled", False),
            "shell_snap_d": positive_float_from_entry(self.entries["shell_snap_d"], "Średnica wypustki zatrzasku"),
            "shell_snap_projection": positive_float_from_entry(self.entries["shell_snap_projection"], "Wysunięcie wypustki zatrzasku"),
            # W1746B3X: luz gniazda dotyczy wymiarów X/Y (długości i wysokości
            # progu), a głębokość w kierunku ściany jest osobnym parametrem.
            "shell_snap_clearance": max(0.0, parse_float(self.entries["shell_snap_clearance"].get() or "0.20", "Luz X/Y gniazda zatrzasku")),
            # A50H15Z46: nie czytamy chwilowo pustej zawartości Entry. Podczas
            # zamiany starego 0.70 na 0.65 Tk najpierw emituje stan pusty, który
            # wcześniej zatrzymywał podgląd i blokował zapis fałszywym błędem.
            "shell_snap_socket_depth": Z46_REFERENCE_LID_SNAP_SOCKET_DEPTH_MM,
            # W1746B3Y: korekta różnicy wymiaru wydrukowanego LID względem BODY.
            # 0.10 mm oznacza przesunięcie każdego gniazda LEFT/RIGHT o 0.10 mm do środka.
            "shell_snap_socket_inset": max(0.0, parse_float(self.entries["shell_snap_socket_inset"].get() or "0.00", "Korekta gniazd RIDGE do środka")),
            "shell_snap_lr": bool_from_entry("shell_snap_lr", True),
            "shell_snap_fb": bool_from_entry("shell_snap_fb", True),
            # W1746B: parametry serwisowych zatrzasków wspornikowych BODY/LID.
            "shell_cantilever_enabled": bool_from_entry("shell_cantilever_enabled", False),
            "shell_cantilever_outward": bool_from_entry("shell_cantilever_outward", True),
            "shell_cantilever_old_body_compat": bool_from_entry("shell_cantilever_old_body_compat", False),
            "shell_cantilever_w": positive_float_from_entry(self.entries["shell_cantilever_w"], "Szerokość języczka zatrzasku"),
            "shell_cantilever_t": positive_float_from_entry(self.entries["shell_cantilever_t"], "Grubość języczka zatrzasku"),
            "shell_cantilever_len": positive_float_from_entry(self.entries["shell_cantilever_len"], "Długość języczka zatrzasku"),
            "shell_cantilever_hook": positive_float_from_entry(self.entries["shell_cantilever_hook"], "Wysunięcie haka zatrzasku"),
            "shell_cantilever_hook_h": positive_float_from_entry(self.entries["shell_cantilever_hook_h"], "Wysokość haka zatrzasku"),
            "shell_cantilever_clearance": max(0.0, parse_float(self.entries["shell_cantilever_clearance"].get() or "0.25", "Luz zatrzasku wspornikowego")),
            "shell_cantilever_anchor": positive_float_from_entry(self.entries["shell_cantilever_anchor"], "Zakotwienie języczka zatrzasku"),
            "shell_cantilever_keepout": max(0.0, parse_float(self.entries["shell_cantilever_keepout"].get() or "1.0", "Margines kolizji zatrzasku")),
            "shell_cantilever_pcb_clearance": max(0.0, parse_float(self.entries["shell_cantilever_pcb_clearance"].get() or "0.30", "Luz PCB od zatrzasku")),
            "shell_cantilever_left_1_enabled": bool_from_entry("shell_cantilever_left_1_enabled", True),
            "shell_cantilever_left_2_enabled": bool_from_entry("shell_cantilever_left_2_enabled", True),
            "shell_cantilever_right_1_enabled": bool_from_entry("shell_cantilever_right_1_enabled", True),
            "shell_cantilever_right_2_enabled": bool_from_entry("shell_cantilever_right_2_enabled", True),
            "shell_cantilever_left_y1": parse_float(self.entries["shell_cantilever_left_y1"].get() or "-20", "Pozycja LEFT 1 zatrzasku"),
            "shell_cantilever_left_y2": parse_float(self.entries["shell_cantilever_left_y2"].get() or "20", "Pozycja LEFT 2 zatrzasku"),
            "shell_cantilever_right_y1": parse_float(self.entries["shell_cantilever_right_y1"].get() or "-20", "Pozycja RIGHT 1 zatrzasku"),
            "shell_cantilever_right_y2": parse_float(self.entries["shell_cantilever_right_y2"].get() or "20", "Pozycja RIGHT 2 zatrzasku"),
            "round_thread_enabled": bool_from_entry("round_thread_enabled", False),
            "round_thread_pitch": positive_float_from_entry(self.entries["round_thread_pitch"], "Skok gwintu okrągłego"),
            "round_thread_depth": positive_float_from_entry(self.entries["round_thread_depth"], "Głębokość gwintu okrągłego"),
            "round_thread_h": positive_float_from_entry(self.entries["round_thread_h"], "Wysokość gwintu okrągłego"),
            "round_thread_clearance": max(0.0, parse_float(self.entries["round_thread_clearance"].get() or "0.35", "Luz gwintu okrągłego")),
            "round_thread_starts": max(1, min(3, int(round(parse_float(self.entries["round_thread_starts"].get() or "1", "Liczba początków gwintu"))))),
            "wall_front": positive_float_from_entry(self.entries["wall_front"], "Ściana przednia (FRONT)"),
            "wall_back": positive_float_from_entry(self.entries["wall_back"], "Ściana tylna (BACK)"),
            "wall_left": positive_float_from_entry(self.entries["wall_left"], "Ściana lewa (LEFT)"),
            "wall_right": positive_float_from_entry(self.entries["wall_right"], "Ściana prawa (RIGHT)"),
            "bottom": positive_float_from_entry(self.entries["bottom"], "Grubość dna"),
            "lid_th": positive_float_from_entry(self.entries["lid_th"], "Grubość pokrywy"),
            "corner_r": positive_float_from_entry(self.entries["corner_r"], "Promień narożników"),
            "clearance": positive_float_from_entry(self.entries["clearance"], "Dodatkowy luz otworów"),
            "screw_hole_d": positive_float_from_entry(self.entries["screw_hole_d"], "Średnica otworu"),
            "screw_head_d": positive_float_from_entry(self.entries["screw_head_d"], "Średnica łba śruby"),
            "post_d": positive_float_from_entry(self.entries["post_d"], "Średnica słupka"),
            "post_h": positive_float_from_entry(self.entries["post_h"], "Wysokość słupka"),
            "post_offset": positive_float_from_entry(self.entries["post_offset"], "Odsunięcie słupków"),
            "body_post_d": positive_float_from_entry(self.entries["body_post_d"], "Podstawa: średnica słupka"),
            "body_post_h": positive_float_from_entry(self.entries["body_post_h"], "Podstawa: wysokość słupka"),
            "body_post_hole_d": positive_float_from_entry(self.entries["body_post_hole_d"], "Podstawa: średnica otworu"),
            "body_post_mode": self.body_post_mode.get() if hasattr(self, "body_post_mode") else "normalne z otworem",
            "body_lid_mount_link": bool(self.body_lid_mount_link_var.get()) if hasattr(self, "body_lid_mount_link_var") else False,
            "body_lid_mount_auto_height": bool(self.body_lid_mount_auto_height_var.get()) if hasattr(self, "body_lid_mount_auto_height_var") else False,
            "post_fl_mode": self.post_fl_mode.get() if hasattr(self, "post_fl_mode") else (self.body_post_mode.get() if hasattr(self, "body_post_mode") else "normalne z otworem"),
            "post_fr_mode": self.post_fr_mode.get() if hasattr(self, "post_fr_mode") else (self.body_post_mode.get() if hasattr(self, "body_post_mode") else "normalne z otworem"),
            "post_bl_mode": self.post_bl_mode.get() if hasattr(self, "post_bl_mode") else (self.body_post_mode.get() if hasattr(self, "body_post_mode") else "normalne z otworem"),
            "post_br_mode": self.post_br_mode.get() if hasattr(self, "post_br_mode") else (self.body_post_mode.get() if hasattr(self, "body_post_mode") else "normalne z otworem"),
            "body_post_slot_w": positive_float_from_entry(self.entries["body_post_slot_w"], "Nacięcie PCB - szerokość"),
            "body_post_slot_h": positive_float_from_entry(self.entries["body_post_slot_h"], "Nacięcie PCB - wysokość"),
            "body_post_slot_depth": positive_float_from_entry(self.entries["body_post_slot_depth"], "Nacięcie PCB - głębokość"),
            "body_post_slot_wall": positive_float_from_entry(self.entries["body_post_slot_wall"], "Górna warga nad PCB"),
            "pcb_clip_clearance": max(0.05, parse_float(self.entries.get("pcb_clip_clearance").get() if self.entries.get("pcb_clip_clearance") else "0.3", "Wycięcie tylnego słupka - luz nad PCB")),
            "pcb_clip_lip_len": max(0.4, parse_float(self.entries.get("pcb_clip_lip_len").get() if self.entries.get("pcb_clip_lip_len") else "2.4", "Wycięcie tylnego słupka - nieużywane")),
            "pcb_clip_lip_th": max(0.4, parse_float(self.entries.get("pcb_clip_lip_th").get() if self.entries.get("pcb_clip_lip_th") else "1.2", "Górna warga tylnego słupka")),
            "pcb_clip_lip_w": max(1.0, parse_float(self.entries.get("pcb_clip_lip_w").get() if self.entries.get("pcb_clip_lip_w") else "5.0", "Wycięcie tylnego słupka - nieużywane")),
            "lid_post_d": positive_float_from_entry(self.entries["lid_post_d"], "Pokrywka: średnica słupka"),
            "lid_post_h": positive_float_from_entry(self.entries["lid_post_h"], "Pokrywka: wysokość słupka"),
            "lid_post_hole_d": positive_float_from_entry(self.entries["lid_post_hole_d"], "Pokrywka: średnica otworu"),
            "post_position_mode": self.post_position_mode.get() if hasattr(self, "post_position_mode") else "auto narożniki",
            "post_enabled_fl": bool(self.post_enabled_fl_var.get()) if hasattr(self, "post_enabled_fl_var") else True,
            "post_enabled_fr": bool(self.post_enabled_fr_var.get()) if hasattr(self, "post_enabled_fr_var") else True,
            "post_enabled_bl": bool(self.post_enabled_bl_var.get()) if hasattr(self, "post_enabled_bl_var") else True,
            "post_enabled_br": bool(self.post_enabled_br_var.get()) if hasattr(self, "post_enabled_br_var") else True,
            "post_fl_x": parse_float(self.entries["post_fl_x"].get() or "0", "Słupek lewy przód X"),
            "post_fl_y": parse_float(self.entries["post_fl_y"].get() or "0", "Słupek lewy przód Y"),
            "post_fr_x": parse_float(self.entries["post_fr_x"].get() or "0", "Słupek prawy przód X"),
            "post_fr_y": parse_float(self.entries["post_fr_y"].get() or "0", "Słupek prawy przód Y"),
            "post_bl_x": parse_float(self.entries["post_bl_x"].get() or "0", "Słupek lewy tył X"),
            "post_bl_y": parse_float(self.entries["post_bl_y"].get() or "0", "Słupek lewy tył Y"),
            "post_br_x": parse_float(self.entries["post_br_x"].get() or "0", "Słupek prawy tył X"),
            "post_br_y": parse_float(self.entries["post_br_y"].get() or "0", "Słupek prawy tył Y"),
            "lid_post_fl_x": parse_float(self.entries["lid_post_fl_x"].get() or "0", "Słupek LID lewy przód X"),
            "lid_post_fl_y": parse_float(self.entries["lid_post_fl_y"].get() or "0", "Słupek LID lewy przód Y"),
            "lid_post_fr_x": parse_float(self.entries["lid_post_fr_x"].get() or "0", "Słupek LID prawy przód X"),
            "lid_post_fr_y": parse_float(self.entries["lid_post_fr_y"].get() or "0", "Słupek LID prawy przód Y"),
            "lid_post_bl_x": parse_float(self.entries["lid_post_bl_x"].get() or "0", "Słupek LID lewy tył X"),
            "lid_post_bl_y": parse_float(self.entries["lid_post_bl_y"].get() or "0", "Słupek LID lewy tył Y"),
            "lid_post_br_x": parse_float(self.entries["lid_post_br_x"].get() or "0", "Słupek LID prawy tył X"),
            "lid_post_br_y": parse_float(self.entries["lid_post_br_y"].get() or "0", "Słupek LID prawy tył Y"),
            "lid_hole_fl_x": parse_float(self.entries["lid_hole_fl_x"].get() or "0", "Otwór LID lewy przód X"),
            "lid_hole_fl_y": parse_float(self.entries["lid_hole_fl_y"].get() or "0", "Otwór LID lewy przód Y"),
            "lid_hole_fr_x": parse_float(self.entries["lid_hole_fr_x"].get() or "0", "Otwór LID prawy przód X"),
            "lid_hole_fr_y": parse_float(self.entries["lid_hole_fr_y"].get() or "0", "Otwór LID prawy przód Y"),
            "lid_hole_bl_x": parse_float(self.entries["lid_hole_bl_x"].get() or "0", "Otwór LID lewy tył X"),
            "lid_hole_bl_y": parse_float(self.entries["lid_hole_bl_y"].get() or "0", "Otwór LID lewy tył Y"),
            "lid_hole_br_x": parse_float(self.entries["lid_hole_br_x"].get() or "0", "Otwór LID prawy tył X"),
            "lid_hole_br_y": parse_float(self.entries["lid_hole_br_y"].get() or "0", "Otwór LID prawy tył Y"),
            "lid_gap": positive_float_from_entry(self.entries["lid_gap"], "Luz pokrywy"),
            "lid_rim_h": positive_float_from_entry(self.entries["lid_rim_h"], "Wysokość rantu pokrywki"),
            "lid_rim_wall": positive_float_from_entry(self.entries["lid_rim_wall"], "Grubość rantu pokrywki"),
            "lid_rim_inset": positive_float_from_entry(self.entries["lid_rim_inset"], "Wsunięcie rantu pokrywki"),
            "lid_mount_holes": bool(self.lid_mount_holes_var.get()) if hasattr(self, "lid_mount_holes_var") else True,
            "lid_posts": bool(self.lid_posts_var.get()) if hasattr(self, "lid_posts_var") else False,
            "lid_snaps": bool(self.lid_snaps_var.get()) if hasattr(self, "lid_snaps_var") else False,
            "lid_snap_w": positive_float_from_entry(self.entries["lid_snap_w"], "Szerokość zatrzasku"),
            "lid_snap_d": positive_float_from_entry(self.entries["lid_snap_d"], "Głębokość zatrzasku"),
            "lid_snap_h": positive_float_from_entry(self.entries["lid_snap_h"], "Wysokość zatrzasku"),
            "lid_top_edge": parse_float(self.entries["lid_top_edge"].get() or "0", "Zaokrąglenie / faza górnej krawędzi"),
            # A50H9 FLOW: nadrzędny stan konfiguratora TFT. Stare flagi LID
            # pozostają źródłem geometrii, a te pola zapamiętują wyłącznie wybór UI.
            "tft_system_enabled": bool(self.tft_present_var.get()) if hasattr(self, "tft_present_var") else (bool(self.lid_display_enabled_var.get()) if hasattr(self, "lid_display_enabled_var") else False),
            "tft_mount_location": str(self.tft_mount_location_var.get()) if hasattr(self, "tft_mount_location_var") else "POKRYWKA / LID",
            "tft_lid_type": str(self.tft_lid_type_var.get()) if hasattr(self, "tft_lid_type_var") else ("RUCHOMY / UCHYLNY TFT" if bool(_var_value("tilting_display_enabled_var", False)) else "STAŁY TFT W LID"),
            "tft_model_preset": str(self.tft_model_var.get()) if hasattr(self, "tft_model_var") else "RĘCZNIE / INNY TFT",
            "tft_other_surface": str(self.tft_other_surface_var.get()) if hasattr(self, "tft_other_surface_var") else "FRONT",
            "z47_parametric_tft_pocket_enabled": bool(self.z47_parametric_tft_pocket_var.get()) if hasattr(self, "z47_parametric_tft_pocket_var") else False,
            # A50H15Z49: LID INSIDE jest niezależny od okna i ramki TFT.
            "lid_inside_tft_zero_enabled": bool(self.lid_inside_tft_zero_enabled_var.get()) if hasattr(self, "lid_inside_tft_zero_enabled_var") else True,
            "lid_inside_tft_zero_x": parse_float(self.entries["lid_inside_tft_zero_x"].get() or "0", "LID inside: pozycja X kieszeni 0° TFT"),
            "lid_inside_tft_zero_y": parse_float(self.entries["lid_inside_tft_zero_y"].get() or "0", "LID inside: pozycja Y kieszeni 0° TFT"),
            "lid_inside_tft_zero_outer_w": positive_float_from_entry(self.entries["lid_inside_tft_zero_outer_w"], "LID inside: szerokość kieszeni 0° TFT"),
            "lid_inside_tft_zero_outer_h": positive_float_from_entry(self.entries["lid_inside_tft_zero_outer_h"], "LID inside: długość kieszeni 0° TFT"),
            "lid_inside_tft_zero_depth": positive_float_from_entry(self.entries["lid_inside_tft_zero_depth"], "LID inside: głębokość kieszeni 0° TFT"),
            "lid_inside_tft_zero_wall": positive_float_from_entry(self.entries["lid_inside_tft_zero_wall"], "LID inside: grubość ścian kieszeni 0° TFT"),
            "lid_inside_tft_zero_floor_th": positive_float_from_entry(self.entries["lid_inside_tft_zero_floor_th"], "LID inside: grubość dna kieszeni 0° TFT"),
            "lid_inside_tft_zero_top_gap": positive_float_from_entry(self.entries["lid_inside_tft_zero_top_gap"], "LID inside: luz nad kieszenią 0° TFT"),
            "lid_inside_usb_pocket_enabled": bool(self.lid_inside_usb_pocket_enabled_var.get()) if hasattr(self, "lid_inside_usb_pocket_enabled_var") else False,
            "lid_inside_usb_x": parse_float(self.entries["lid_inside_usb_x"].get() or "0", "LID inside: pozycja X kieszeni USB-C"),
            "lid_inside_usb_y": parse_float(self.entries["lid_inside_usb_y"].get() or "0", "LID inside: pozycja Y/BACK kieszeni USB-C"),
            "lid_inside_usb_inner_w": positive_float_from_entry(self.entries["lid_inside_usb_inner_w"], "LID inside: szerokość wewnętrzna kieszeni USB-C"),
            "lid_inside_usb_inner_h": positive_float_from_entry(self.entries["lid_inside_usb_inner_h"], "LID inside: wysokość wewnętrzna kieszeni USB-C"),
            "lid_inside_usb_depth": positive_float_from_entry(self.entries["lid_inside_usb_depth"], "LID inside: głębokość montażu USB-C"),
            "lid_inside_usb_z_from_roof": positive_float_from_entry(self.entries["lid_inside_usb_z_from_roof"], "LID inside: pozycja Z kieszeni USB-C"),
            "lid_inside_usb_wall": positive_float_from_entry(self.entries["lid_inside_usb_wall"], "LID inside: grubość ścian kieszeni USB-C"),
            "lid_inside_usb_floor_th": positive_float_from_entry(self.entries["lid_inside_usb_floor_th"], "LID inside: grubość półki USB-C"),
            "lid_inside_usb_wire_w": positive_float_from_entry(self.entries["lid_inside_usb_wire_w"], "LID inside: szerokość kanału przewodów USB-C"),
            "lid_inside_usb_wire_h": positive_float_from_entry(self.entries["lid_inside_usb_wire_h"], "LID inside: wysokość kanału przewodów USB-C"),
            "lid_display_enabled": bool(self.lid_display_enabled_var.get()) if hasattr(self, "lid_display_enabled_var") else False,
            "lid_display_x": parse_float(self.entries["lid_display_x"].get() or "0", "Okno wyświetlacza X"),
            "lid_display_y": parse_float(self.entries["lid_display_y"].get() or "0", "Okno wyświetlacza Y"),
            "lid_display_frame_x": parse_float(self.entries["lid_display_frame_x"].get() or "0", "Ramka wyświetlacza X"),
            "lid_display_frame_y": parse_float(self.entries["lid_display_frame_y"].get() or "0", "Ramka wyświetlacza Y"),
            "lid_display_posts_x": parse_float(self.entries["lid_display_posts_x"].get() or "0", "Słupki wyświetlacza X"),
            "lid_display_posts_y": parse_float(self.entries["lid_display_posts_y"].get() or "0", "Słupki wyświetlacza Y"),
            "lid_display_window_w": positive_float_from_entry(self.entries["lid_display_window_w"], "Okno wyświetlacza W"),
            "lid_display_window_h": positive_float_from_entry(self.entries["lid_display_window_h"], "Okno wyświetlacza H"),
            "lid_display_pocket_w": positive_float_from_entry(self.entries["lid_display_pocket_w"], "Kieszeń wyświetlacza W"),
            "lid_display_pocket_h": positive_float_from_entry(self.entries["lid_display_pocket_h"], "Kieszeń wyświetlacza H"),
            "lid_display_pocket_depth": positive_float_from_entry(self.entries["lid_display_pocket_depth"], "Głębokość kieszeni wyświetlacza"),
            "lid_display_frame_wall": positive_float_from_entry(self.entries["lid_display_frame_wall"], "Grubość ramki wyświetlacza"),
            "lid_display_post_d": positive_float_from_entry(self.entries["lid_display_post_d"], "Średnica słupka wyświetlacza"),
            "lid_display_screw_d": positive_float_from_entry(self.entries["lid_display_screw_d"], "Otwór śruby wyświetlacza"),
            "lid_display_post_h": positive_float_from_entry(self.entries["lid_display_post_h"], "Wysokość słupka wyświetlacza"),
            "lid_display_screw_spacing_x": positive_float_from_entry(self.entries["lid_display_screw_spacing_x"], "Rozstaw śrub wyświetlacza X"),
            "lid_display_screw_spacing_y": positive_float_from_entry(self.entries["lid_display_screw_spacing_y"], "Rozstaw śrub wyświetlacza Y"),
            "lid_display_posts_enabled": bool(self.lid_display_posts_enabled_var.get()) if hasattr(self, "lid_display_posts_enabled_var") else True,
            "lid_display_clamp_enabled": bool(self.lid_display_clamp_enabled_var.get()) if hasattr(self, "lid_display_clamp_enabled_var") else False,
            "lid_display_clamp_mode": self.lid_display_clamp_mode.get() if hasattr(self, "lid_display_clamp_mode") else "ramka z oknem",
            "lid_display_clamp_w": positive_float_from_entry(self.entries["lid_display_clamp_w"], "Szerokość osłony wyświetlacza"),
            "lid_display_clamp_h": positive_float_from_entry(self.entries["lid_display_clamp_h"], "Wysokość osłony wyświetlacza"),
            "lid_display_clamp_th": positive_float_from_entry(self.entries["lid_display_clamp_th"], "Grubość osłony wyświetlacza"),
            "lid_display_clamp_window_w": positive_float_from_entry(self.entries["lid_display_clamp_window_w"], "Okno osłony W"),
            "lid_display_clamp_window_h": positive_float_from_entry(self.entries["lid_display_clamp_window_h"], "Okno osłony H"),
            "lid_display_clamp_corner_r": parse_float(self.entries["lid_display_clamp_corner_r"].get() or "0", "Promień narożników osłony"),
            "lid_display_clamp_hole_d": positive_float_from_entry(self.entries["lid_display_clamp_hole_d"], "Otwory mocujące osłonę"),
            "lid_display_clamp_offset_z": parse_float(self.entries["lid_display_clamp_offset_z"].get() or "0", "Odsunięcie osłony od słupków"),
            "lid_display_bezel_enabled": bool(self.lid_display_bezel_enabled_var.get()) if hasattr(self, "lid_display_bezel_enabled_var") else False,
            "lid_display_bezel_follow_window": bool(self.lid_display_bezel_follow_window_var.get()) if hasattr(self, "lid_display_bezel_follow_window_var") else True,
            "lid_display_bezel_x": parse_float(self.entries["lid_display_bezel_x"].get() or "0", "Ozdobna ramka X"),
            "lid_display_bezel_y": parse_float(self.entries["lid_display_bezel_y"].get() or "0", "Ozdobna ramka Y"),
            "lid_display_bezel_outer_w": positive_float_from_entry(self.entries["lid_display_bezel_outer_w"], "Ozdobna ramka szerokość"),
            "lid_display_bezel_outer_h": positive_float_from_entry(self.entries["lid_display_bezel_outer_h"], "Ozdobna ramka wysokość"),
            "lid_display_bezel_window_w": positive_float_from_entry(self.entries["lid_display_bezel_window_w"], "Ozdobna ramka okno W"),
            "lid_display_bezel_window_h": positive_float_from_entry(self.entries["lid_display_bezel_window_h"], "Ozdobna ramka okno H"),
            "lid_display_bezel_face_width": positive_float_from_entry(self.entries["lid_display_bezel_face_width"], "Szerokość ramki"),
            "lid_display_bezel_th": positive_float_from_entry(self.entries["lid_display_bezel_th"], "Ozdobna ramka grubość"),
            "lid_display_bezel_corner_r": max(0.0, parse_float(self.entries["lid_display_bezel_corner_r"].get() or "0", "Ozdobna ramka promień")),
            "lid_display_bezel_fit_clearance": max(0.0, parse_float(self.entries["lid_display_bezel_fit_clearance"].get() or "0", "Ramka wciskana luz")),
            "lid_display_bezel_insert_depth": positive_float_from_entry(self.entries["lid_display_bezel_insert_depth"], "Głębokość wsunięcia ramki"),
            "lid_display_bezel_insert_wall": positive_float_from_entry(self.entries["lid_display_bezel_insert_wall"], "Grubość ścianki tulei"),
            "lid_display_bezel_lock_enabled": bool(self.lid_display_bezel_lock_enabled_var.get()) if hasattr(self, "lid_display_bezel_lock_enabled_var") else False,
            "lid_display_bezel_lock_size": max(0.0, parse_float(self.entries["lid_display_bezel_lock_size"].get() or "0", "Wysunięcie wypustek ramki")),
            "lid_display_bezel_lock_h": max(0.0, parse_float(self.entries["lid_display_bezel_lock_h"].get() or "0", "Wysokość wypustek ramki")),
            "lid_display_bezel_lock_inside_shift": max(0.0, parse_float(self.entries["lid_display_bezel_lock_inside_shift"].get() or "0", "Przesunięcie wypustek do INSIDE")),
            "lid_display_bezel_rim_enabled": bool(self.lid_display_bezel_rim_enabled_var.get()) if hasattr(self, "lid_display_bezel_rim_enabled_var") else True,
            "lid_display_bezel_rim_w": max(0.0, parse_float(self.entries["lid_display_bezel_rim_w"].get() or "0", "Ozdobna ramka szerokość rancika")),
            "lid_display_bezel_rim_h": max(0.0, parse_float(self.entries["lid_display_bezel_rim_h"].get() or "0", "Ozdobna ramka wysokość rancika")),
            "body_posts": bool(self.body_posts_var.get()) if hasattr(self, "body_posts_var") else True,
            "body_snap_receivers": bool(self.body_snap_receivers_var.get()) if hasattr(self, "body_snap_receivers_var") else False,
            "body_snap_clearance": parse_float(self.entries["body_snap_clearance"].get() or "0", "Luz gniazd klasycznej pokrywki"),
            "internal_dividers_enabled": bool(self.internal_dividers_enabled_var.get()) if hasattr(self, "internal_dividers_enabled_var") else False,
            "internal_divider_show_cell_labels": bool(self.internal_divider_show_cell_labels_var.get()) if hasattr(self, "internal_divider_show_cell_labels_var") else True,
            "internal_dividers_x": max(0, int(round(parse_float(self.entries["internal_dividers_x"].get() or "0", "Liczba przegród X")))),
            "internal_dividers_y": max(0, int(round(parse_float(self.entries["internal_dividers_y"].get() or "0", "Liczba przegród Y")))),
            "internal_divider_th": positive_float_from_entry(self.entries["internal_divider_th"], "Grubość przegród"),
            "internal_divider_h": positive_float_from_entry(self.entries["internal_divider_h"], "Wysokość przegród"),
            "internal_divider_floor": max(0, parse_float(self.entries["internal_divider_floor"].get() or "0", "Prześwit od dna")),
            "internal_divider_margin": max(0, parse_float(self.entries["internal_divider_margin"].get() or "0", "Margines od ścian")),
            "pcb_board_enabled": bool(self.pcb_board_enabled_var.get()) if hasattr(self, "pcb_board_enabled_var") else False,
            "pcb_board_locked": bool(self.pcb_board_locked_var.get()) if hasattr(self, "pcb_board_locked_var") else False,
            "pcb_image_enabled": bool(self.pcb_image_enabled_var.get()) if hasattr(self, "pcb_image_enabled_var") else False,
            "pcb_image_path": self.pcb_image_path_var.get() if hasattr(self, "pcb_image_path_var") else "",
            "pcb_image_fit_mode": self.pcb_image_fit_mode_var.get() if hasattr(self, "pcb_image_fit_mode_var") else "Dopasuj do obrysu PCB",
            "pcb_image_scale": parse_float(self.pcb_image_scale_var.get() or "100", "Skala obrazu PCB") if hasattr(self, "pcb_image_scale_var") else 100.0,
            "pcb_image_offset_x": parse_float(self.pcb_image_offset_x_var.get() or "0", "Przesunięcie obrazu PCB X") if hasattr(self, "pcb_image_offset_x_var") else 0.0,
            "pcb_image_offset_y": parse_float(self.pcb_image_offset_y_var.get() or "0", "Przesunięcie obrazu PCB Y") if hasattr(self, "pcb_image_offset_y_var") else 0.0,
            "pcb_image_rotation": int(float(self.pcb_image_rotation_var.get() or "0")) if hasattr(self, "pcb_image_rotation_var") else 0,
            "pcb_image_opacity": parse_float(self.pcb_image_opacity_var.get() or "70", "Przezroczystość obrazu PCB") if hasattr(self, "pcb_image_opacity_var") else 70.0,
            "pcb_image_auto_crop": bool(self.pcb_image_auto_crop_var.get()) if hasattr(self, "pcb_image_auto_crop_var") else True,
            "pcb_image_manual_crop_enabled": bool(self.pcb_image_manual_crop_enabled_var.get()) if hasattr(self, "pcb_image_manual_crop_enabled_var") else False,
            "pcb_image_manual_crop": self.pcb_image_manual_crop_var.get() if hasattr(self, "pcb_image_manual_crop_var") else "",
            "pcb_board_x": parse_float(self.entries["pcb_board_x"].get() or "0", "PCB X"),
            "pcb_board_y": parse_float(self.entries["pcb_board_y"].get() or "0", "PCB Y"),
            "pcb_board_z": parse_float(self.entries["pcb_board_z"].get() or "0", "PCB wysokość Z"),
            "pcb_board_w": positive_float_from_entry(self.entries["pcb_board_w"], "PCB szerokość"),
            "pcb_board_l": positive_float_from_entry(self.entries["pcb_board_l"], "PCB długość"),
            "pcb_board_th": positive_float_from_entry(self.entries["pcb_board_th"], "PCB laminat — grubość"),
            "pcb_components_bottom_h": max(0.0, parse_float(self.entries.get("pcb_components_bottom_h").get() if self.entries.get("pcb_components_bottom_h") else "0", "Elementy pod laminatem")),
            "pcb_components_top_h": max(0.0, parse_float(self.entries.get("pcb_components_top_h").get() if self.entries.get("pcb_components_top_h") else "0", "Elementy nad laminatem")),
            "pcb_zone_top_enabled": bool_from_entry("pcb_zone_top_enabled", True),
            "pcb_zone_top_h": max(0.0, parse_float(self.entries.get("pcb_zone_top_h").get() if self.entries.get("pcb_zone_top_h") else "10", "Elementy nad PCB")),
            "pcb_zone_top_margin": max(0.0, parse_float(self.entries.get("pcb_zone_top_margin").get() if self.entries.get("pcb_zone_top_margin") else "1", "Margines strefy nad PCB")),
            "pcb_post_edge_margin": max(0.5, parse_float(self.entries.get("pcb_post_edge_margin").get() if self.entries.get("pcb_post_edge_margin") else "5", "Margines słupków PCB od krawędzi")),
            "battery_lipo_enabled": bool_from_entry("battery_lipo_enabled", False),
            "battery_lipo_x": parse_float(self.entries.get("battery_lipo_x").get() if self.entries.get("battery_lipo_x") else "0", "LiPo X"),
            "battery_lipo_y": parse_float(self.entries.get("battery_lipo_y").get() if self.entries.get("battery_lipo_y") else "0", "LiPo Y"),
            "battery_lipo_w": max(1.0, parse_float(self.entries.get("battery_lipo_w").get() if self.entries.get("battery_lipo_w") else "35", "LiPo szerokość X")),
            "battery_lipo_l": max(1.0, parse_float(self.entries.get("battery_lipo_l").get() if self.entries.get("battery_lipo_l") else "50", "LiPo długość Y")),
            "battery_lipo_h": max(0.5, parse_float(self.entries.get("battery_lipo_h").get() if self.entries.get("battery_lipo_h") else "6", "LiPo grubość Z")),
            "battery_lipo_clearance": max(0.0, parse_float(self.entries.get("battery_lipo_clearance").get() if self.entries.get("battery_lipo_clearance") else "0.8", "Luz nad LiPo")),
            "battery_lipo_auto_raise_pcb": bool_from_entry("battery_lipo_auto_raise_pcb", True),
            "battery_lipo_tray_enabled": bool_from_entry("battery_lipo_tray_enabled", True),
            "battery_lipo_tray_wall": max(0.4, parse_float(self.entries.get("battery_lipo_tray_wall").get() if self.entries.get("battery_lipo_tray_wall") else "1.2", "Ścianka ramki LiPo")),
            "battery_lipo_tray_h": max(0.4, parse_float(self.entries.get("battery_lipo_tray_h").get() if self.entries.get("battery_lipo_tray_h") else "1.2", "Wysokość ramki LiPo")),
            "battery_lipo_tray_gap": max(0.0, parse_float(self.entries.get("battery_lipo_tray_gap").get() if self.entries.get("battery_lipo_tray_gap") else "0.6", "Luz ramki LiPo")),
            "battery_lipo_tray_end_stops": bool_from_entry("battery_lipo_tray_end_stops", True),
            "battery_lipo_wire_channel": bool_from_entry("battery_lipo_wire_channel", False),
            "battery_lipo_wire_channel_w": max(1.0, parse_float(self.entries.get("battery_lipo_wire_channel_w").get() if self.entries.get("battery_lipo_wire_channel_w") else "6", "Kanał przewodów W")),
            "battery_lipo_wire_channel_l": max(1.0, parse_float(self.entries.get("battery_lipo_wire_channel_l").get() if self.entries.get("battery_lipo_wire_channel_l") else "12", "Kanał przewodów L")),
            "battery_lipo_wire_channel_side": str(self.entries.get("battery_lipo_wire_channel_side").get() if self.entries.get("battery_lipo_wire_channel_side") else "BACK").strip().upper(),
            "battery_lipo_top_clips_enabled": bool_from_entry("battery_lipo_top_clips_enabled", False),
            "battery_lipo_top_clip_w": max(2.0, parse_float(self.entries.get("battery_lipo_top_clip_w").get() if self.entries.get("battery_lipo_top_clip_w") else "6", "Łapka szerokość")),
            "battery_lipo_top_clip_d": max(2.0, parse_float(self.entries.get("battery_lipo_top_clip_d").get() if self.entries.get("battery_lipo_top_clip_d") else "4", "Łapka długość")),
            "battery_lipo_top_clip_th": max(0.4, parse_float(self.entries.get("battery_lipo_top_clip_th").get() if self.entries.get("battery_lipo_top_clip_th") else "0.8", "Łapka grubość")),
            "battery_lipo_top_clip_z_gap": max(0.0, parse_float(self.entries.get("battery_lipo_top_clip_z_gap").get() if self.entries.get("battery_lipo_top_clip_z_gap") else "0.4", "Łapka luz Z")),
            "battery_lipo_hatch_enabled": bool_from_entry("battery_lipo_hatch_enabled", False),
            "battery_lipo_hatch_margin": max(0.0, parse_float(self.entries.get("battery_lipo_hatch_margin").get() if self.entries.get("battery_lipo_hatch_margin") else "3", "Klapka margines")),
            "battery_lipo_hatch_cover_th": min(1.0, max(0.6, parse_float(self.entries.get("battery_lipo_hatch_cover_th").get() if self.entries.get("battery_lipo_hatch_cover_th") else "1.0", "Klapka grubość"))),
            "battery_lipo_hatch_lip_h": max(0.0, parse_float(self.entries.get("battery_lipo_hatch_lip_h").get() if self.entries.get("battery_lipo_hatch_lip_h") else "0.8", "Język klapki H")),
            "battery_lipo_hatch_lip_gap": max(0.0, parse_float(self.entries.get("battery_lipo_hatch_lip_gap").get() if self.entries.get("battery_lipo_hatch_lip_gap") else "0.25", "Język klapki luz")),
            "battery_lipo_hatch_screw_enabled": bool_from_entry("battery_lipo_hatch_screw_enabled", False),
            "battery_lipo_hatch_screw_d": max(1.0, parse_float(self.entries.get("battery_lipo_hatch_screw_d").get() if self.entries.get("battery_lipo_hatch_screw_d") else "2.2", "Śruba klapki Ø")),
            "battery_lipo_pocket_enabled": bool_from_entry("battery_lipo_pocket_enabled", False),
            "battery_lipo_pocket_wall": max(0.6, parse_float(self.entries.get("battery_lipo_pocket_wall").get() if self.entries.get("battery_lipo_pocket_wall") else "1.2", "Wnęka ścianka")),
            "battery_lipo_pocket_h": max(1.0, parse_float(self.entries.get("battery_lipo_pocket_h").get() if self.entries.get("battery_lipo_pocket_h") else "8", "Wnęka wysokość")),
            "battery_lipo_pocket_gap": max(0.0, parse_float(self.entries.get("battery_lipo_pocket_gap").get() if self.entries.get("battery_lipo_pocket_gap") else "0.6", "Wnęka luz")),
            "battery_lipo_pocket_wire_holes": bool_from_entry("battery_lipo_pocket_wire_holes", False),
            "battery_lipo_pocket_wire_hole_d": max(0.8, parse_float(self.entries.get("battery_lipo_pocket_wire_hole_d").get() if self.entries.get("battery_lipo_pocket_wire_hole_d") else "2.2", "Otwór przewodów Ø")),
            "battery_lipo_pocket_wire_hole_spacing": max(0.0, parse_float(self.entries.get("battery_lipo_pocket_wire_hole_spacing").get() if self.entries.get("battery_lipo_pocket_wire_hole_spacing") else "6", "Otwory przewodów rozstaw")),
            "battery_lipo_pocket_wire_hole_side": ("RIGHT" if str(self.entries.get("battery_lipo_pocket_wire_hole_side").get() if self.entries.get("battery_lipo_pocket_wire_hole_side") else "LEFT").strip().upper() in ["RIGHT", "PRAWA", "P"] else "LEFT"),
            "battery_lipo_print_membrane_enabled": bool_from_entry("battery_lipo_print_membrane_enabled", False),
            "battery_lipo_print_membrane_th": min(0.6, max(0.2, parse_float(self.entries.get("battery_lipo_print_membrane_th").get() if self.entries.get("battery_lipo_print_membrane_th") else "0.2", "Membrana druku LiPo"))),
            "connector_offset_auto": bool(self.connector_offset_auto_var.get()) if hasattr(self, "connector_offset_auto_var") else False,
            "front_connector_overhang": parse_float(self.entries["front_connector_overhang"].get() or "0", "DB9/front wystaje"),
            "back_connector_overhang": parse_float(self.entries["back_connector_overhang"].get() or "0", "USB/back wystaje"),
            "front_connector_target_gap": parse_float(self.entries["front_connector_target_gap"].get() or "0", "Luz DB9 do FRONT"),
            "back_connector_target_gap": parse_float(self.entries["back_connector_target_gap"].get() or "0", "Luz USB do BACK"),
            "pcb_edge_holder_enabled": bool(self.pcb_edge_holder_enabled_var.get()) if hasattr(self, "pcb_edge_holder_enabled_var") else False,
            "pcb_edge_holder_side": self.pcb_edge_holder_side.get() if hasattr(self, "pcb_edge_holder_side") else "front",
            "pcb_edge_holder_1_x": parse_float(self.entries["pcb_edge_holder_1_x"].get() or "0", "Uchwyt PCB 1 X"),
            "pcb_edge_holder_1_y": parse_float(self.entries["pcb_edge_holder_1_y"].get() or "0", "Uchwyt PCB 1 Y"),
            "pcb_edge_holder_1_z": parse_float(self.entries["pcb_edge_holder_1_z"].get() or "0", "Uchwyt PCB 1 Z"),
            "pcb_edge_holder_2_enabled": bool(self.pcb_edge_holder_2_enabled_var.get()) if hasattr(self, "pcb_edge_holder_2_enabled_var") else False,
            "pcb_edge_holder_2_x": parse_float(self.entries["pcb_edge_holder_2_x"].get() or "0", "Uchwyt PCB 2 X"),
            "pcb_edge_holder_2_y": parse_float(self.entries["pcb_edge_holder_2_y"].get() or "0", "Uchwyt PCB 2 Y"),
            "pcb_edge_holder_2_z": parse_float(self.entries["pcb_edge_holder_2_z"].get() or "0", "Uchwyt PCB 2 Z"),
            "pcb_edge_holder_len": positive_float_from_entry(self.entries["pcb_edge_holder_len"], "Długość uchwytu PCB"),
            "pcb_edge_holder_depth": positive_float_from_entry(self.entries["pcb_edge_holder_depth"], "Głębokość uchwytu PCB"),
            "pcb_edge_holder_slot_h": positive_float_from_entry(self.entries["pcb_edge_holder_slot_h"], "Szczelina PCB"),
            "pcb_edge_holder_wall": positive_float_from_entry(self.entries["pcb_edge_holder_wall"], "Grubość ścianek uchwytu PCB"),
            "pcb_edge_holder_lip": positive_float_from_entry(self.entries["pcb_edge_holder_lip"], "Górna warga uchwytu PCB"),
            "front_panel_enabled": bool(self.front_panel_enabled_var.get()) if hasattr(self, "front_panel_enabled_var") else False,
            "back_panel_enabled": bool(self.back_panel_enabled_var.get()) if hasattr(self, "back_panel_enabled_var") else False,
            "front_panel_copy_holes": bool(self.front_panel_copy_holes_var.get()) if hasattr(self, "front_panel_copy_holes_var") else True,
            "back_panel_copy_holes": bool(self.back_panel_copy_holes_var.get()) if hasattr(self, "back_panel_copy_holes_var") else True,
            "front_panel_mount": self.front_panel_mount_mode.get() if hasattr(self, "front_panel_mount_mode") else "wpuszczany od przodu",
            "back_panel_mount": self.back_panel_mount_mode.get() if hasattr(self, "back_panel_mount_mode") else "wpuszczany od przodu",
            "front_panel_w": positive_float_from_entry(self.entries["front_panel_w"], "Szerokość panelu front"),
            "front_panel_h": positive_float_from_entry(self.entries["front_panel_h"], "Wysokość panelu front"),
            "front_panel_z": parse_float(self.entries["front_panel_z"].get() or "0", "Z środka panelu front"),
            "front_panel_x": parse_float(self.entries["front_panel_x"].get() or "0", "X panelu front"),
            "front_slide_pocket_w": positive_float_from_entry(self.entries["front_slide_pocket_w"], "Szerokość kieszeni panelu front"),
            "front_slide_pocket_h": positive_float_from_entry(self.entries["front_slide_pocket_h"], "Wysokość kieszeni panelu front"),
            "front_slide_rail_w": positive_float_from_entry(self.entries["front_slide_rail_w"], "Szerokość szyn panelu front"),
            "front_slide_rail_d": positive_float_from_entry(self.entries["front_slide_rail_d"], "Grubość szyn panelu front"),
            "front_slide_left_rail": bool(self.front_slide_left_rail_var.get()) if hasattr(self, "front_slide_left_rail_var") else True,
            "front_slide_right_rail": bool(self.front_slide_right_rail_var.get()) if hasattr(self, "front_slide_right_rail_var") else True,
            "front_slide_left_rail_w": positive_float_from_entry(self.entries["front_slide_left_rail_w"], "Szerokość lewej szyny panelu front"),
            "front_slide_right_rail_w": positive_float_from_entry(self.entries["front_slide_right_rail_w"], "Szerokość prawej szyny panelu front"),
            "front_slide_left_rail_d": positive_float_from_entry(self.entries["front_slide_left_rail_d"], "Głębokość lewej szyny panelu front"),
            "front_slide_right_rail_d": positive_float_from_entry(self.entries["front_slide_right_rail_d"], "Głębokość prawej szyny panelu front"),
            "front_slide_pocket_x": parse_float(self.entries["front_slide_pocket_x"].get() or "0", "X kieszeni panelu front"),
            "front_slide_pocket_z": parse_float(self.entries["front_slide_pocket_z"].get() or "0", "Z kieszeni panelu front"),
            "front_slide_bottom_stop": bool(self.front_slide_bottom_stop_var.get()) if hasattr(self, "front_slide_bottom_stop_var") else True,
            "front_slide_stop_w": positive_float_from_entry(self.entries["front_slide_stop_w"], "Szerokość poprzeczki stop front"),
            "front_slide_stop_x": parse_float(self.entries["front_slide_stop_x"].get() or "0", "X poprzeczki stop front"),
            "front_slide_stop_z_offset": parse_float(self.entries["front_slide_stop_z_offset"].get() or "0", "Podniesienie Z poprzeczki stop front"),
            "front_slide_stop_h": positive_float_from_entry(self.entries["front_slide_stop_h"], "Wysokość poprzeczki stop front"),
            "front_slide_stop_d": positive_float_from_entry(self.entries["front_slide_stop_d"], "Grubość/głębokość poprzeczki stop front"),
            "front_panel_near_pcb": bool(self.front_panel_near_pcb_var.get()) if hasattr(self, "front_panel_near_pcb_var") else False,
            "front_panel_center_relief_w": auto_positive_float_from_entry(self.entries["front_panel_center_relief_w"], "Wolny środek ramki front", parse_float(self.entries["pcb_board_w"].get() or "0", "PCB szerokość") + 4.0),
            "back_panel_w": positive_float_from_entry(self.entries["back_panel_w"], "Szerokość panelu back"),
            "back_panel_h": positive_float_from_entry(self.entries["back_panel_h"], "Wysokość panelu back"),
            "back_panel_z": parse_float(self.entries["back_panel_z"].get() or "0", "Z środka panelu back"),
            "back_panel_x": parse_float(self.entries["back_panel_x"].get() or "0", "X panelu back"),
            "back_slide_pocket_w": positive_float_from_entry(self.entries["back_slide_pocket_w"], "Szerokość kieszeni panelu back"),
            "back_slide_pocket_h": positive_float_from_entry(self.entries["back_slide_pocket_h"], "Wysokość kieszeni panelu back"),
            "back_slide_rail_w": positive_float_from_entry(self.entries["back_slide_rail_w"], "Szerokość szyn panelu back"),
            "back_slide_rail_d": positive_float_from_entry(self.entries["back_slide_rail_d"], "Grubość szyn panelu back"),
            "back_slide_left_rail": bool(self.back_slide_left_rail_var.get()) if hasattr(self, "back_slide_left_rail_var") else True,
            "back_slide_right_rail": bool(self.back_slide_right_rail_var.get()) if hasattr(self, "back_slide_right_rail_var") else True,
            "back_slide_left_rail_w": positive_float_from_entry(self.entries["back_slide_left_rail_w"], "Szerokość lewej szyny panelu back"),
            "back_slide_right_rail_w": positive_float_from_entry(self.entries["back_slide_right_rail_w"], "Szerokość prawej szyny panelu back"),
            "back_slide_left_rail_d": positive_float_from_entry(self.entries["back_slide_left_rail_d"], "Głębokość lewej szyny panelu back"),
            "back_slide_right_rail_d": positive_float_from_entry(self.entries["back_slide_right_rail_d"], "Głębokość prawej szyny panelu back"),
            "back_slide_pocket_x": parse_float(self.entries["back_slide_pocket_x"].get() or "0", "X kieszeni panelu back"),
            "back_slide_pocket_z": parse_float(self.entries["back_slide_pocket_z"].get() or "0", "Z kieszeni panelu back"),
            "back_slide_bottom_stop": bool(self.back_slide_bottom_stop_var.get()) if hasattr(self, "back_slide_bottom_stop_var") else True,
            "back_slide_stop_w": positive_float_from_entry(self.entries["back_slide_stop_w"], "Szerokość poprzeczki stop back"),
            "back_slide_stop_x": parse_float(self.entries["back_slide_stop_x"].get() or "0", "X poprzeczki stop back"),
            "back_slide_stop_z_offset": parse_float(self.entries["back_slide_stop_z_offset"].get() or "0", "Podniesienie Z poprzeczki stop back"),
            "back_slide_stop_h": positive_float_from_entry(self.entries["back_slide_stop_h"], "Wysokość poprzeczki stop back"),
            "back_slide_stop_d": positive_float_from_entry(self.entries["back_slide_stop_d"], "Grubość/głębokość poprzeczki stop back"),
            "back_panel_near_pcb": bool(self.back_panel_near_pcb_var.get()) if hasattr(self, "back_panel_near_pcb_var") else False,
            "back_panel_center_relief_w": auto_positive_float_from_entry(self.entries["back_panel_center_relief_w"], "Wolny środek ramki back", parse_float(self.entries["pcb_board_w"].get() or "0", "PCB szerokość") + 4.0),
            "panel_th": positive_float_from_entry(self.entries["panel_th"], "Grubość panelu"),
            "panel_recess_depth": positive_float_from_entry(self.entries["panel_recess_depth"], "Głębokość wpustu"),
            "panel_recess_sink_extra": max(0.0, parse_float(self.entries.get("panel_recess_sink_extra").get() if self.entries.get("panel_recess_sink_extra") else "0.15", "Dodatkowe zagłębienie panelu")),
            "panel_press_tabs_enabled": parse_float(self.entries.get("panel_press_tab_count").get() if self.entries.get("panel_press_tab_count") else "4", "Liczba wypustek") > 0,
            "panel_press_tab_count": (0 if parse_float(self.entries.get("panel_press_tab_count").get() if self.entries.get("panel_press_tab_count") else "4", "Liczba wypustek") <= 0 else (4 if parse_float(self.entries.get("panel_press_tab_count").get() if self.entries.get("panel_press_tab_count") else "4", "Liczba wypustek") >= 3 else 2)),
            "panel_press_tab_w": max(0.4, parse_float(self.entries.get("panel_press_tab_w").get() if self.entries.get("panel_press_tab_w") else "2.4", "Wypustka W")),
            "panel_press_tab_h": max(0.4, parse_float(self.entries.get("panel_press_tab_h").get() if self.entries.get("panel_press_tab_h") else "2.4", "Wypustka H")),
            "panel_press_tab_depth": max(0.3, parse_float(self.entries.get("panel_press_tab_depth").get() if self.entries.get("panel_press_tab_depth") else "1.2", "Wypustka głębokość")),
            "panel_press_tab_clearance": max(0.0, parse_float(self.entries.get("panel_press_tab_clearance").get() if self.entries.get("panel_press_tab_clearance") else "0.25", "Luz gniazda wypustki panelu")),
            "panel_clearance": parse_float(self.entries["panel_clearance"].get() or "0", "Luz montażowy panelu"),
            "panel_pocket_clearance": parse_float(self.entries["panel_pocket_clearance"].get() or "0", "Luz kieszeni panelu wsuwanego"),
            "panel_corner_r": parse_float(self.entries["panel_corner_r"].get() or "0", "Promień rogów panelu"),
            "panel_body_cut_margin": parse_float(self.entries["panel_body_cut_margin"].get() or "0", "Nadmiar otworu w body"),
            "panel_recess_keep_wall": positive_float_from_entry(self.entries["panel_recess_keep_wall"], "Minimalna grubość za wpustem"),
            "panel_recess_frame_min": positive_float_from_entry(self.entries["panel_recess_frame_min"], "Minimalna szerokość ramki wpustu"),
            "panel_rail_w": positive_float_from_entry(self.entries["panel_rail_w"], "Szerokość przedniej ramki"),
            "panel_rail_d": positive_float_from_entry(self.entries["panel_rail_d"], "Grubość tylnej prowadnicy"),
            "panel_guide_top_clearance": parse_float(self.entries["panel_guide_top_clearance"].get() or "0", "Luz prowadnic od rantu pokrywki"),
            "panel_slide_lid_lock": bool(self.panel_slide_lid_lock_var.get()) if hasattr(self, "panel_slide_lid_lock_var") else False,
            "panel_slide_lock_w": positive_float_from_entry(self.entries["panel_slide_lock_w"], "Szerokość blokady z pokrywki"),
            "panel_slide_lock_d": positive_float_from_entry(self.entries["panel_slide_lock_d"], "Głębokość blokady z pokrywki"),
            "panel_slide_lock_h": positive_float_from_entry(self.entries["panel_slide_lock_h"], "Wysokość blokady z pokrywki"),
            "screw_type": self.screw_type.get(),
            "corner_style": self.corner_style.get() or "round",
            "lid_style": self.lid_style.get() or "flat",
            "fn": 64,
            "tilting_display_enabled": bool(tilting_display_spec["enabled"]),
            # A50C: ruchomy TFT jest trybem całej pokrywy, nie ozdobnikiem FRONT.
            "lid_mode": ("tilting_tft" if bool(tilting_display_spec["enabled"]) else "classic"),
            "tilting_display_source": tilting_display_source,
            "tilting_display_source_module_w": float(_project_tft.get("module_w", 0.0) or 0.0),
            "tilting_display_source_module_h": float(_project_tft.get("module_h", 0.0) or 0.0),
            "tilting_display_source_module_depth": float(_project_tft.get("module_depth", 0.0) or 0.0),
            "tilting_display_auto_fit": bool(tilting_display_spec.get("auto_fit", True)),
            "tilting_display_mode": str(tilting_display_spec["mode"]),
            "tilting_display_angle_deg": float(tilting_display_spec["angle_deg"]),
            "tilting_display_position": str(tilting_display_spec["position"]),
            "tilting_display_window_w": float(tilting_display_spec["window_w"]),
            "tilting_display_window_h": float(tilting_display_spec["window_h"]),
            "tilting_display_panel_margin": float(tilting_display_spec["panel_margin"]),
            "tilting_display_panel_w": float(_resolved_panel_w),
            "tilting_display_panel_h": float(_resolved_panel_h),
            "tilting_display_panel_thickness": float(tilting_display_spec["panel_thickness"]),
            "tilting_display_support_width": float(tilting_display_spec["support_width"]),
            "tilting_display_cable_slot_w": float(tilting_display_spec["cable_slot_w"]),
            "tilting_display_cable_slot_h": float(tilting_display_spec["cable_slot_h"]),
            "tilting_display_lock_notch": bool(tilting_display_spec["lock_notch"]),
            "tilting_display_hinge_pin_d": float(tilting_display_spec["hinge_pin_d"]),
            "tilting_display_hinge_clearance": float(tilting_display_spec["hinge_clearance"]),
            "tilting_display_hinge_pin_entry_side": str(tilting_display_spec.get("hinge_pin_entry_side", "right")),
            "tilting_display_hinge_pin_access_extra": float(tilting_display_spec.get("hinge_pin_access_extra", 0.20)),
            "tilting_display_mount_hole_d": float(tilting_display_spec["mount_hole_d"]),
            "tilting_display_mount_mode": str(tilting_display_spec.get("mount_mode", "auto")),
            "tilting_display_mount_actual": str(_mount_actual),
            "tilting_display_retainer_thickness": float(tilting_display_spec.get("retainer_thickness", 1.8)),
            "tilting_display_retainer_screw_d": float(tilting_display_spec.get("retainer_screw_d", 2.0)),
            "tilting_display_retainer_clearance": float(tilting_display_spec.get("retainer_clearance", 0.30)),
            "tilting_display_retainer_overlap": float(tilting_display_spec.get("retainer_overlap", 1.6)),
            "tilting_display_pcb_clearance": float(tilting_display_spec.get("pcb_clearance", 0.30)),
            "tilting_display_locator_enabled": bool(tilting_display_spec.get("locator_enabled", True)),
            "tilting_display_locator_clearance": float(tilting_display_spec.get("locator_clearance", 0.18)),
            "tilting_display_strain_relief_enabled": bool(tilting_display_spec.get("strain_relief_enabled", True)),
            "tilting_display_strain_relief_offset": float(tilting_display_spec.get("strain_relief_offset", 1.2)),
            "tilting_display_retainer_boss_height": float(tilting_display_spec.get("retainer_boss_height", 0.80)),
            "tilting_display_lid_integration_mode": str(tilting_display_spec.get("lid_integration_mode", "flush")),
            "tilting_display_lid_flush_gap": float(tilting_display_spec.get("lid_flush_gap", 0.45)),
            "tilting_display_hinge_motion_clearance": float(tilting_display_spec.get("hinge_motion_clearance", 0.40)),
            "holes": self.holes,
        }

        # Z95 — ONE SOURCE OF TRUTH. Jeśli aktywujemy ruchomy TFT na LID
        # w starym projekcie, a pola kieszeni 0° nadal są brakujące albo mają
        # dokładny globalny default Z46, naprawiamy sam słownik parametrów
        # PRZED walidacją/podglądem/SCAD-em i od razu odbijamy te same wartości
        # do kontrolek GUI. Dzięki temu nie istnieje już osobna "efektywna"
        # kieszeń wyliczana tylko w rendererze 2D.
        try:
            params, _z95_zero_repairs = canonicalize_legacy_tft_zero_receiver_params(params)
            if _z95_zero_repairs:
                try:
                    self._z95_last_zero_receiver_repairs = tuple(_z95_zero_repairs)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    if hasattr(self, "lid_inside_tft_zero_enabled_var"):
                        self.lid_inside_tft_zero_enabled_var.set(bool(params.get("lid_inside_tft_zero_enabled", True)))
                    for _key in (
                        "lid_inside_tft_zero_x", "lid_inside_tft_zero_y",
                        "lid_inside_tft_zero_outer_w", "lid_inside_tft_zero_outer_h",
                    ):
                        if _key in params and _key in self.entries:
                            _z96_force_entry_value(self.app, _key, params[_key])
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _z95_zero_repairs = []

        if params["wall_left"] + params["wall_right"] >= params["case_w"]:
            raise ValueError("Suma grubości lewej i prawej ściany jest większa niż szerokość obudowy.")

        if params["wall_front"] + params["wall_back"] >= params["case_l"]:
            raise ValueError("Suma grubości przedniej i tylnej ściany jest większa niż długość obudowy.")

        # W1746B3X: gniazdo sztywnego progu ma niezależną głębokość, ale nie
        # może dobić wypustką do dna ani przebić zewnętrznej ścianki LID.
        if (
            params.get("shell_construction_mode") == "2 połówki poziome"
            and params.get("shell_snap_enabled")
            and params.get("shell_snap_ridge_enabled")
            and params.get("shell_snap_lr")
        ):
            min_socket_depth, max_socket_depth, tongue_th = ridge_socket_depth_limits(params)

            if max_socket_depth + 1e-9 < min_socket_depth:
                raise ValueError(
                    "Sztywny próg RIDGE nie mieści się bezpiecznie w ściance. "
                    f"Potrzeba gniazda co najmniej {min_socket_depth:.2f} mm, ale przy piórze {tongue_th:.2f} mm "
                    f"i marginesie {RIDGE_SOCKET_SKIN_MARGIN:.2f} mm można wyciąć najwyżej {max_socket_depth:.2f} mm. "
                    "Zwiększ grubość LEFT/RIGHT, zmniejsz wysunięcie progu albo zmniejsz grubość pióra."
                )
            if params["shell_snap_socket_depth"] + 1e-9 < min_socket_depth:
                raise ValueError(
                    f"Głębokość gniazda RIDGE jest za mała. Ustaw co najmniej {min_socket_depth:.2f} mm "
                    f"(wysunięcie {params['shell_snap_projection']:.2f} mm + 0.05 mm zapasu dna)."
                )
            if params["shell_snap_socket_depth"] - 1e-9 > max_socket_depth:
                raise ValueError(
                    f"Głębokość gniazda RIDGE jest za duża. Maksimum dla tej ścianki to {max_socket_depth:.2f} mm, "
                    f"aby zostało co najmniej {RIDGE_SOCKET_SKIN_MARGIN:.2f} mm pełnego materiału od zewnątrz."
                )
            # W1746B3Y: fizyczny LID wydrukowany otwartą stroną do stołu może
            # wyjść większy o ok. 0.1–0.2 mm łącznie. Gniazdo można więc celowo
            # przesunąć do środka. Ograniczamy korektę, aby nie tworzyć nadmiernej
            # interferencji nawet przy błędnym wpisie.
            socket_inset = params.get("shell_snap_socket_inset", 0.0)
            if socket_inset > 0.20 + 1e-9:
                raise ValueError("Korekta gniazd RIDGE do środka nie może przekraczać 0.20 mm na stronę.")
            effective_radial_depth = params["shell_snap_socket_depth"] - socket_inset
            max_preload = 0.12
            # A50H15Z46: dla zwykłej geometrii parametrycznej ten warunek jest
            # potrzebny. Tutaj LID jest jednak kopiowany 1:1 z fizycznie
            # sprawdzonej bryły Z46 (0.65 mm + istniejąca korekta 0.20 mm), więc
            # przeliczanie jej jak nowego gniazda parametrycznego daje fałszywy
            # wynik 0.45 mm i uniemożliwia zapis poprawnego projektu.
            if (
                not Z46_USES_CALIBRATED_REFERENCE_LID
                and effective_radial_depth + max_preload + 1e-9 < params["shell_snap_projection"]
            ):
                raise ValueError(
                    "Korekta gniazda RIDGE jest zbyt duża względem jego głębokości. "
                    f"Po korekcie efektywna głębokość wynosi {effective_radial_depth:.2f} mm przy wypuście "
                    f"{params['shell_snap_projection']:.2f} mm. Zwiększ głębokość gniazda albo zmniejsz korektę."
                )

        if params["corner_style"] not in ["round", "chamfer", "sharp"]:
            raise ValueError("Styl narożników musi być: round, chamfer albo sharp.")
        if params["post_position_mode"] not in ["auto narożniki", "ręczne XY"]:
            raise ValueError("Tryb pozycji słupków musi być: auto narożniki albo ręczne XY.")
        if params["panel_guide_top_clearance"] < 0:
            raise ValueError("Luz prowadnic od rantu pokrywki nie może być ujemny.")
        if params.get("front_panel_center_relief_w", 0) < 0 or params.get("back_panel_center_relief_w", 0) < 0:
            raise ValueError("Wolny środek ramki panelu nie może być ujemny.")

        if params["lid_style"] not in ["flat", "inner_rim", "outer_skirt"]:
            raise ValueError("Typ pokrywki musi być: flat, inner_rim albo outer_skirt.")

        if params["lid_rim_wall"] * 2 >= min(params["case_w"], params["case_l"]):
            raise ValueError("Grubość rantu pokrywki jest za duża względem wymiarów obudowy.")

        if params["lid_rim_h"] >= params["case_h"]:
            raise ValueError("Wysokość rantu pokrywki nie może być większa niż wysokość obudowy.")

        if params["lid_top_edge"] < 0:
            raise ValueError("Zaokrąglenie / faza górnej krawędzi nie może być ujemna.")

        if params["lid_top_edge"] >= params["lid_th"] / 2:
            raise ValueError("Zaokrąglenie / faza górnej krawędzi musi być mniejsze niż połowa grubości pokrywki.")

        if params["body_snap_clearance"] < 0:
            raise ValueError("Luz gniazd zatrzasków nie może być ujemny.")
        if params["panel_clearance"] < 0:
            raise ValueError("Luz wpustu panelu nie może być ujemny.")
        if params["panel_pocket_clearance"] < 0:
            raise ValueError("Luz kieszeni panelu wsuwanego nie może być ujemny.")
        if params["panel_corner_r"] < 0:
            raise ValueError("Promień rogów panelu nie może być ujemny.")
        if params["panel_body_cut_margin"] < 0:
            raise ValueError("Nadmiar otworu w body nie może być ujemny.")
        if params["panel_recess_keep_wall"] <= 0:
            raise ValueError("Minimalna grubość za wpustem musi być większa od zera.")
        if params["panel_recess_frame_min"] <= 0:
            raise ValueError("Minimalna szerokość ramki wpustu musi być większa od zera.")
        if params["panel_rail_w"] * 2 >= min(params["front_panel_w"], params["back_panel_w"]):
            raise ValueError("Szerokość listew prowadzących jest za duża względem szerokości panelu.")
        if params["panel_slide_lock_h"] >= params["lid_rim_h"] + params["lid_th"]:
            raise ValueError("Wysokość blokady z pokrywki jest za duża względem pokrywki/rantu.")
        if params["front_panel_mount"] not in ["wpuszczany od przodu", "wpuszczany od środka", "wsuwany od góry", "scalony — udawany panel w ścianie"]:
            raise ValueError("Nieprawidłowy tryb montażu panelu front.")
        if params["back_panel_mount"] not in ["wpuszczany od przodu", "wpuszczany od środka", "wsuwany od góry", "scalony — udawany panel w ścianie"]:
            raise ValueError("Nieprawidłowy tryb montażu panelu back.")
        # FIX265A: geometria wyłączonego panelu nie może blokować projektu.
        # Stare szablony często zachowują historyczne wartości W/X/Z, mimo że panel jest OFF.
        if params["front_panel_enabled"] and abs(params["front_panel_x"]) + params["front_panel_w"] / 2 > params["case_w"] / 2:
            raise ValueError("Panel front wychodzi poza szerokość obudowy. Zmień X panelu front albo szerokość panelu.")
        if params["back_panel_enabled"] and abs(params["back_panel_x"]) + params["back_panel_w"] / 2 > params["case_w"] / 2:
            raise ValueError("Panel back wychodzi poza szerokość obudowy. Zmień X panelu back albo szerokość panelu.")

        if params["front_panel_enabled"] and params["front_panel_mount"] == "wsuwany od góry":
            # FIX239A: nie nadpisujemy kieszeni parametrami panelu.
            # Panel jest wkładką; kieszeń/szyny/belka są elementem obudowy i mają własne pola.
            params["front_slide_stop_w"] = min(params["front_slide_stop_w"], params["front_slide_pocket_w"])
            if abs(params["front_slide_pocket_x"]) + params["front_slide_pocket_w"] / 2 > params["case_w"] / 2:
                raise ValueError("Kieszeń panelu front wychodzi poza szerokość obudowy.")
            # FIX238N: Z kieszeni w UI jest traktowane jako start/podparcie od podłogi body.
            # 0 mm jest poprawne; SCAD dodaje techniczne wtopienie szyny w dno (-0.2 mm).
            if params["front_slide_pocket_z"] < 0:
                raise ValueError("Z kieszeni panelu front nie może być ujemne. Ustaw 0 dla podparcia na podłodze body.")
            # FIX238P: limit góry kieszeni musi uwzględniać wpuszczaną pokrywkę/rant.
            # Dla inner_rim do dyspozycji zostaje case_h - lid_rim_h - panel_guide_top_clearance.
            front_pocket_top_limit = params["case_h"] - (params["lid_rim_h"] + params["panel_guide_top_clearance"] if params["lid_style"] == "inner_rim" else params["panel_guide_top_clearance"])
            if params["front_slide_pocket_z"] + params["front_slide_pocket_h"] > front_pocket_top_limit:
                raise ValueError(
                    f"Kieszeń panelu front koliduje z wpuszczaną pokrywką/rantem. "
                    f"Maks. góra kieszeni: {front_pocket_top_limit:.2f} mm. "
                    f"Zmniejsz Z kieszeni, wysokość kieszeni albo rant pokrywki."
                )
            front_left_w = params["front_slide_left_rail_w"] if params["front_slide_left_rail"] else 0
            front_right_w = params["front_slide_right_rail_w"] if params["front_slide_right_rail"] else 0
            if front_left_w + front_right_w >= params["front_slide_pocket_w"]:
                raise ValueError("Suma szerokości lewej/prawej szyny panelu front jest za duża względem szerokości kieszeni.")
            if not (params["front_slide_left_rail"] or params["front_slide_right_rail"]):
                raise ValueError("Panel front wsuwany od góry musi mieć przynajmniej jedną szynę: lewą albo prawą.")
        if params["back_panel_enabled"] and params["back_panel_mount"] == "wsuwany od góry":
            # FIX239A: nie nadpisujemy kieszeni parametrami panelu.
            # Panel jest wkładką; kieszeń/szyny/belka są elementem obudowy i mają własne pola.
            params["back_slide_stop_w"] = min(params["back_slide_stop_w"], params["back_slide_pocket_w"])
            if abs(params["back_slide_pocket_x"]) + params["back_slide_pocket_w"] / 2 > params["case_w"] / 2:
                raise ValueError("Kieszeń panelu back wychodzi poza szerokość obudowy.")
            # FIX238N: Z kieszeni w UI jest traktowane jako start/podparcie od podłogi body.
            # 0 mm jest poprawne; SCAD dodaje techniczne wtopienie szyny w dno (-0.2 mm).
            if params["back_slide_pocket_z"] < 0:
                raise ValueError("Z kieszeni panelu back nie może być ujemne. Ustaw 0 dla podparcia na podłodze body.")
            # FIX238P: limit góry kieszeni musi uwzględniać wpuszczaną pokrywkę/rant.
            back_pocket_top_limit = params["case_h"] - (params["lid_rim_h"] + params["panel_guide_top_clearance"] if params["lid_style"] == "inner_rim" else params["panel_guide_top_clearance"])
            if params["back_slide_pocket_z"] + params["back_slide_pocket_h"] > back_pocket_top_limit:
                raise ValueError(
                    f"Kieszeń panelu back koliduje z wpuszczaną pokrywką/rantem. "
                    f"Maks. góra kieszeni: {back_pocket_top_limit:.2f} mm. "
                    f"Zmniejsz Z kieszeni, wysokość kieszeni albo rant pokrywki."
                )
            back_left_w = params["back_slide_left_rail_w"] if params["back_slide_left_rail"] else 0
            back_right_w = params["back_slide_right_rail_w"] if params["back_slide_right_rail"] else 0
            if back_left_w + back_right_w >= params["back_slide_pocket_w"]:
                raise ValueError("Suma szerokości lewej/prawej szyny panelu back jest za duża względem szerokości kieszeni.")
            if not (params["back_slide_left_rail"] or params["back_slide_right_rail"]):
                raise ValueError("Panel back wsuwany od góry musi mieć przynajmniej jedną szynę: lewą albo prawą.")

        if params["front_panel_enabled"] and params["front_slide_stop_w"] > params["case_w"]:
            raise ValueError("Szerokość poprzeczki stop front jest większa niż szerokość obudowy.")
        if params["back_panel_enabled"] and params["back_slide_stop_w"] > params["case_w"]:
            raise ValueError("Szerokość poprzeczki stop back jest większa niż szerokość obudowy.")
        if params["front_panel_enabled"] and params["front_slide_bottom_stop"] and abs(params["front_slide_stop_x"]) + params["front_slide_stop_w"] / 2 > params["case_w"] / 2:
            raise ValueError("Poprzeczka stop front wychodzi poza szerokość obudowy. Zmień X albo szerokość.")
        if params["back_panel_enabled"] and params["back_slide_bottom_stop"] and abs(params["back_slide_stop_x"]) + params["back_slide_stop_w"] / 2 > params["case_w"] / 2:
            raise ValueError("Poprzeczka stop back wychodzi poza szerokość obudowy. Zmień X albo szerokość.")
        if params["front_panel_enabled"] and params["front_slide_stop_z_offset"] < 0:
            raise ValueError("Podniesienie Z poprzeczki stop front nie może być ujemne.")
        if params["back_panel_enabled"] and params["back_slide_stop_z_offset"] < 0:
            raise ValueError("Podniesienie Z poprzeczki stop back nie może być ujemne.")
        if params["front_panel_enabled"] and params["front_slide_bottom_stop"] and params["front_slide_stop_z_offset"] + params["front_slide_stop_h"] > params["front_slide_pocket_h"]:
            raise ValueError("Poprzeczka stop front jest za wysoko względem wysokości kieszeni.")
        if params["back_panel_enabled"] and params["back_slide_bottom_stop"] and params["back_slide_stop_z_offset"] + params["back_slide_stop_h"] > params["back_slide_pocket_h"]:
            raise ValueError("Poprzeczka stop back jest za wysoko względem wysokości kieszeni.")

        if params["front_panel_enabled"] and params["front_panel_z"] - params["front_panel_h"] / 2 < 0:
            raise ValueError("Panel front schodzi poniżej dna. Zwiększ Z albo zmniejsz wysokość.")
        if params["back_panel_enabled"] and params["back_panel_z"] - params["back_panel_h"] / 2 < 0:
            raise ValueError("Panel back schodzi poniżej dna. Zwiększ Z albo zmniejsz wysokość.")
        if params["front_panel_enabled"] and params["front_panel_z"] + params["front_panel_h"] / 2 > params["case_h"]:
            raise ValueError("Panel front wychodzi ponad dolną część obudowy. W tym etapie panel nie wycina pokrywki.")
        if params["back_panel_enabled"] and params["back_panel_z"] + params["back_panel_h"] / 2 > params["case_h"]:
            raise ValueError("Panel back wychodzi ponad dolną część obudowy. W tym etapie panel nie wycina pokrywki.")

        if params["bottom"] >= params["case_h"]:
            raise ValueError("Grubość dna musi być mniejsza od wysokości obudowy.")

        if params["post_offset"] >= min(params["case_w"], params["case_l"]) / 2:
            raise ValueError("Odsunięcie słupków od narożnika jest za duże.")

        # FIX170A:
        # W trybie okrągłym średnica obudowy i średnica okręgu słupków są osobne.
        # Po zmniejszeniu obudowy słupki nie mogą zostać poza obrysem, dlatego
        # automatycznie ograniczamy okrąg słupków do bezpiecznej średnicy wewnętrznej.
        if str(params.get("case_shape", "prostokątna")).lower() in ["okrągła", "okragla", "round", "circle"]:
            safe_post_circle_d = round_post_circle_safe_diameter(
                params.get("round_d", params.get("case_w", 80)),
                params.get("round_wall", params.get("wall_front", 2.4)),
                params.get("body_post_d", params.get("post_d", 7.0)),
                params.get("clearance", 0.25),
            )
            params["round_post_circle_safe_d"] = safe_post_circle_d
            if params.get("round_post_circle_d", safe_post_circle_d) > safe_post_circle_d:
                params["round_post_circle_d"] = safe_post_circle_d
                try:
                    entry = self.entries.get("round_post_circle_d")
                    if entry is not None and abs(parse_float(entry.get(), "Średnica rozmieszczenia słupków") - safe_post_circle_d) > 0.01:
                        entry.delete(0, "end")
                        entry.insert(0, f"{safe_post_circle_d:.2f}".rstrip("0").rstrip("."))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        hole_scad = holes_to_scad(self.holes, params)
        params.update(hole_scad)
        text_scad = texts_to_scad(getattr(self, "text_items", []), params)
        params.update(text_scad)
        params["texts"] = list(getattr(self, "text_items", []))

        # R9.1C1 — reference-layer intent is project state, separate from
        # numeric editor seeds.  Enabling a subsystem makes it explicitly
        # configured; otherwise a pristine blank project remains visually clean.
        pcb_ref = bool(getattr(self, "_pcb_reference_configured", False)) or bool(params.get("pcb_board_enabled", False))
        lipo_ref = bool(getattr(self, "_battery_lipo_reference_configured", False)) or bool(params.get("battery_lipo_enabled", False))
        usb_ref = bool(getattr(self, "_lid_inside_usb_reference_configured", False)) or bool(params.get("lid_inside_usb_pocket_enabled", False)) or bool(params.get("z47_parametric_tft_pocket_enabled", False))
        self._pcb_reference_configured = pcb_ref
        self._battery_lipo_reference_configured = lipo_ref
        self._lid_inside_usb_reference_configured = usb_ref
        params["pcb_reference_configured"] = pcb_ref
        params["battery_lipo_reference_configured"] = lipo_ref
        params["lid_inside_usb_reference_configured"] = usb_ref
        # R9.3D: zapis zawsze materializuje jeden kanoniczny stan TFT.
        # Dzięki temu master UI, geometria i eksport widzą ten sam tryb po reopen.
        params = normalize_display_project_state(params)
        return params

    def apply_params(self, params):
        # R9.3D: normalizujemy tryb TFT zanim jakikolwiek widżet dostanie stan.
        # Chroni to przed plikami z np. tilting_display_enabled=True, ale starym
        # tft_lid_type=STAŁY, który wcześniej potrafił wyłączyć ruchomy TFT przy reopen.
        params = normalize_display_project_state(params)

        # Z92: Z91 błędnie wyłączał stary otwór OLED/TFT na bocznej ścianie.
        # Jeżeli projekt został już zapisany przez Z91, przywracamy tylko elementy
        # oznaczone jego markerem. Zwykłych ręcznie wyłączonych otworów nie ruszamy.
        try:
            params, _z92_restored_holes = restore_z91_legacy_tft_wall_holes(params)
            self._z92_restored_z91_tft_holes = tuple(_z92_restored_holes)
        except Exception:
            self._z92_restored_z91_tft_holes = ()

        # R9.1C1: explicit markers are authoritative for new projects.  Older
        # files do not contain them, so preserve their historical semantics by
        # inferring "configured" from saved dimensions exactly as before.
        if "pcb_reference_configured" in params:
            self._pcb_reference_configured = bool(params.get("pcb_reference_configured", False))
        else:
            try:
                self._pcb_reference_configured = (
                    float(params.get("pcb_board_w", params.get("pcb_w", 0)) or 0) > 0
                    and float(params.get("pcb_board_l", params.get("pcb_board_h", params.get("pcb_l", 0))) or 0) > 0
                )
            except (TypeError, ValueError):
                self._pcb_reference_configured = False

        if "battery_lipo_reference_configured" in params:
            self._battery_lipo_reference_configured = bool(params.get("battery_lipo_reference_configured", False))
        else:
            try:
                self._battery_lipo_reference_configured = (
                    float(params.get("battery_lipo_w", 0) or 0) > 0
                    and float(params.get("battery_lipo_l", 0) or 0) > 0
                )
            except (TypeError, ValueError):
                self._battery_lipo_reference_configured = False

        if "lid_inside_usb_reference_configured" in params:
            self._lid_inside_usb_reference_configured = bool(params.get("lid_inside_usb_reference_configured", False))
        else:
            self._lid_inside_usb_reference_configured = any(
                key in params
                for key in (
                    "lid_inside_usb_x", "lid_inside_usb_y", "lid_inside_usb_inner_w",
                    "lid_inside_usb_inner_h", "lid_inside_usb_depth", "lid_inside_usb_wall",
                )
            )

        # Z95: projekty, które JUŻ mają aktywny ruchomy TFT, naprawiamy przed
        # wpisaniem wartości do GUI. Dla starego projektu, który dopiero po
        # otwarciu zostanie przełączony na TFT ruchomy, ta sama kanonizacja
        # wykona się w read_params() oraz bezpośrednio w workflow UI.
        try:
            params, _z95_zero_repairs = canonicalize_legacy_tft_zero_receiver_params(params)
            self._z95_last_zero_receiver_repairs = tuple(_z95_zero_repairs)
        except Exception:
            self._z95_last_zero_receiver_repairs = ()
        self._z92_legacy_tft_zero_seed = None
        self._z92_legacy_tft_zero_pending = False

        # Z90: najpierw jawnie uzupełniamy pola systemu zatrzasków, których
        # starsze projekty jeszcze nie zapisywały. To zapobiega dziedziczeniu
        # ukrytego RIDGE=1 z projektu otwartego wcześniej w tej samej sesji.
        params, _z90_snap_repairs = normalize_legacy_shell_snap_params(params)
        try:
            self._z90_last_shell_snap_repairs = tuple(_z90_snap_repairs)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # A50H15Z46: migracja projektu jest wykonywana przed wpisaniem wartości
        # do kontrolek. Stare TEST3 z 0.70 mm otwiera się od razu jako 0.65 mm;
        # nie trzeba kasować pola ręcznie, a zapis utrwala już poprawną wartość.
        params = normalize_z46_reference_lid_params(params)

        # W1746B3Z1A30: migawka mostu Kreatora 2.0 jest częścią stanu projektu.
        # Brak klucza oznacza projekt niezwiązany z Kreatorem 2.0.
        try:
            raw_wizard2_manifest = params.get("_wizard2_bridge_manifest") if isinstance(params, dict) else None
            self._wizard2_bridge_manifest = copy.deepcopy(raw_wizard2_manifest) if isinstance(raw_wizard2_manifest, dict) else None
            raw_wizard2_edit_state = params.get("_wizard2_edit_state") if isinstance(params, dict) else None
            self._wizard2_edit_state = copy.deepcopy(raw_wizard2_edit_state) if isinstance(raw_wizard2_edit_state, dict) else None
            self._wizard2_last_persistent_bridge_report = None
        except Exception:
            self._wizard2_bridge_manifest = None
            self._wizard2_edit_state = None
            self._wizard2_last_persistent_bridge_report = None

        # FIX278W1742G: przywracamy blokady przed odświeżeniem podglądu.
        # Brak klucza w starszym projekcie oznacza czysty, odblokowany stan.
        try:
            raw_preview_locks = params.get("_preview_element_locks", {}) if isinstance(params, dict) else {}
            PreviewVisibilityContextMixin.restore_preview_lock_state(self.app, raw_preview_locks)
        except Exception:
            PreviewVisibilityContextMixin.restore_preview_lock_state(self.app, {})

        # FIX278W290: więzy są częścią projektu i historii Cofnij/Ponów.
        try:
            raw_constraints = params.get("_project_constraints", []) if isinstance(params, dict) else []
            self.project_core.replace_constraints(
                copy.deepcopy(raw_constraints) if isinstance(raw_constraints, list) else [], modified=False
            )
        except Exception:
            self.project_core.replace_constraints([], modified=False)
        # FIX278W241: odtworzenie postępu instrukcji montażu.
        try:
            raw_progress = params.get("_assembly_instruction_progress", {}) if isinstance(params, dict) else {}
            self.project_assembly_instruction_progress = copy.deepcopy(raw_progress) if isinstance(raw_progress, dict) else {}
        except Exception:
            self.project_assembly_instruction_progress = {}
        # FIX278W230: odtworzenie projektowego rejestru wydruków przy otwieraniu,
        # Cofnij/Ponów, rollbacku i przełączaniu konfiguracji.
        try:
            raw_history = params.get("_print_job_history", []) if isinstance(params, dict) else []
            self.project_print_job_history = copy.deepcopy(raw_history) if isinstance(raw_history, list) else []
        except Exception:
            self.project_print_job_history = []
        # FIX278W170: biblioteka konfiguracji jest częścią projektu i historii Cofnij/Ponów.
        try:
            raw_variants = params.get("_design_variants", {}) if isinstance(params, dict) else {}
            self.project_design_variants = copy.deepcopy(raw_variants) if isinstance(raw_variants, dict) else {}
            self.active_project_design_variant_id = str(params.get("_active_design_variant_id", "") or "") if isinstance(params, dict) else ""
        except Exception:
            self.project_design_variants = {}
            self.active_project_design_variant_id = ""
        # FIX278W140: odtworzenie projektowych akceptacji ostrzeżeń również przy Cofnij/Ponów,
        # szablonach i transakcyjnym rollbacku projektu.
        try:
            raw_acceptances = params.get("_assembly_warning_acceptances", {}) if isinstance(params, dict) else {}
            self.project_assembly_warning_acceptances = dict(raw_acceptances) if isinstance(raw_acceptances, dict) else {}
        except Exception:
            self.project_assembly_warning_acceptances = {}
        # Z80: niedestrukcyjna migracja mechaniki ruchomego TFT.
        # Zachowuje preset i wszystkie wymiary TFT; koryguje tylko odziedziczony H7 -> H8.
        try:
            params, _z80_tft_repairs = repair_legacy_tft_project_params(params)
            if _z80_tft_repairs:
                try:
                    self._z80_last_tft_project_repairs = tuple(_z80_tft_repairs)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX190A: korekta paneli ze starych lub źle ustawionych szablonów.
        try:
            params = self.clamp_panel_positions_in_params(dict(params))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX188: tytuł projektu zapisany w pliku projektu.
        try:
            self.set_project_title(params.get("project_title", params.get("title", "Nowy")))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # Zgodność ze starszymi projektami, które miały jedno pole "wall".
        if "wall" in params:
            for key in ["wall_front", "wall_back", "wall_left", "wall_right"]:
                params.setdefault(key, params["wall"])

        # W1746B3Z1A15: „Szerokość ramki” oznacza teraz RZECZYWISTĄ łączną
        # różnicę wymiaru zewnętrznego względem światła (np. 40-38 = 2 mm).
        # Starsze projekty wyliczamy bezpośrednio z zapisanej geometrii, więc
        # samo otwarcie projektu nie zmienia rozmiaru ramki.
        source_version = str(params.get("_app_version", ""))
        if "lid_display_bezel_face_width" not in params:
            try:
                ow = float(params.get("lid_display_bezel_outer_w", 36.0))
                oh = float(params.get("lid_display_bezel_outer_h", 22.0))
                iw = float(params.get("lid_display_bezel_window_w", 28.0))
                ih = float(params.get("lid_display_bezel_window_h", 14.0))
                total_x = max(ow - iw, 0.20)
                total_y = max(oh - ih, 0.20)
                params["lid_display_bezel_face_width"] = min(total_x, total_y)
            except Exception:
                params["lid_display_bezel_face_width"] = 2.0
        elif "B3Z1A14" in source_version:
            # A14 zapisywał ten sam klucz jako szerokość NA JEDNĄ stronę.
            try:
                params["lid_display_bezel_face_width"] = max(
                    float(params["lid_display_bezel_face_width"]) * 2.0, 0.20
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # Z104: wszystkie pola projektu dostają wartość deterministycznie.
        # Jeżeli starszy plik nie zna nowszego Entry, bierzemy wartość startową
        # CaseLab zamiast pozostawiać stan z wcześniej otwartego projektu.
        _entry_defaults = getattr(self, "_project_default_entry_values", {})
        _entry_values = resolve_project_entry_values(params, _entry_defaults, self.entries.keys())
        for key, entry in self.entries.items():
            if key in _entry_values:
                self.set_entry_value(key, _entry_values[key])

        # Z96: cztery pola kieszeni 0° mogą być w tym momencie disabled przez
        # tryb dokładnego Z46. Zwykły set_entry_value() nie może wtedy wykonać
        # delete/insert. Wymuszamy więc TĘ SAMĄ wartość kanoniczną po pętli,
        # zachowując blokadę widżetów.
        for _z96_key in (
            "lid_inside_tft_zero_x", "lid_inside_tft_zero_y",
            "lid_inside_tft_zero_outer_w", "lid_inside_tft_zero_outer_h",
        ):
            if _z96_key in params:
                _z96_force_entry_value(self.app, _z96_key, params[_z96_key])

        if hasattr(self, "screw_type"):
            self.screw_type.set(params.get("screw_type", "M3"))

        if hasattr(self, "case_shape"):
            self.case_shape.set(params.get("case_shape", "prostokątna"))

        if hasattr(self, "shell_construction_mode"):
            self.shell_construction_mode.set(params.get("shell_construction_mode", "klasyczna BODY + LID"))
            self.on_shell_construction_mode_changed()

        preview_var_map = {
            "scad_preview_layout_var": ("scad_preview_layout", "Pionowo — jedna nad drugą", "str"),
            "scad_preview_lid_orientation_var": ("scad_preview_lid_orientation", "Montażowa", "str"),
            "scad_preview_style_var": ("scad_preview_style", "Techniczny kolorowy", "str"),
            "scad_preview_show_body_var": ("scad_preview_show_body", True, "bool"),
            "scad_preview_show_lid_var": ("scad_preview_show_lid", True, "bool"),
            "scad_preview_show_pcb_var": ("scad_preview_show_pcb", True, "bool"),
            "scad_preview_show_panels_var": ("scad_preview_show_panels", False, "bool"),
            "scad_preview_panels_mode_var": ("scad_preview_panels_mode", "Osadzone w obudowie", "str"),
            "scad_preview_show_display_clamp_var": ("scad_preview_show_display_clamp", True, "bool"),
            "scad_preview_show_battery_cover_var": ("scad_preview_show_battery_cover", True, "bool"),
            "scad_preview_show_lightpipe_var": ("scad_preview_show_lightpipe", True, "bool"),
        }
        for attr, (key, default, kind) in preview_var_map.items():
            if hasattr(self, attr):
                value = params.get(key, default)
                getattr(self, attr).set(1 if bool(value) else 0) if kind == "bool" else getattr(self, attr).set(str(value))

        if hasattr(self, "tight_case_audit_var"):
            self.tight_case_audit_var.set(1 if params.get("audit_tight_case", True) else 0)

        # A50: odtworzenie parametrów ruchomego ekranu z projektu. Starsze
        # projekty nie zawierają tych kluczy i wtedy zachowują bezpieczne wartości
        # domyślne widżetów.
        try:
            if any(key.startswith("tilting_display_") for key in params.keys()):
                restored_source = str(params.get("tilting_display_source", "TFT Z PROJEKTU") or "TFT Z PROJEKTU")
                restored_tilt = normalize_tilting_display_spec({
                    "enabled": params.get("tilting_display_enabled", False),
                    "auto_fit": params.get("tilting_display_auto_fit", True),
                    "mode": params.get("tilting_display_mode", "raised"),
                    "angle_deg": params.get("tilting_display_angle_deg", 35.0),
                    "position": params.get("tilting_display_position", "upper_center"),
                    "window_w": params.get("tilting_display_window_w", 38.0),
                    "window_h": params.get("tilting_display_window_h", 18.0),
                    "panel_margin": params.get("tilting_display_panel_margin", 6.0),
                    "panel_thickness": params.get("tilting_display_panel_thickness", 2.2),
                    "support_width": params.get("tilting_display_support_width", 4.0),
                    "cable_slot_w": params.get("tilting_display_cable_slot_w", 8.0),
                    "cable_slot_h": params.get("tilting_display_cable_slot_h", 2.4),
                    "lock_notch": params.get("tilting_display_lock_notch", True),
                    "hinge_pin_d": params.get("tilting_display_hinge_pin_d", 2.4),
                    "hinge_clearance": params.get("tilting_display_hinge_clearance", 0.25),
                    "hinge_pin_entry_side": params.get("tilting_display_hinge_pin_entry_side", "right"),
                    "hinge_pin_access_extra": params.get("tilting_display_hinge_pin_access_extra", 0.20),
                    "mount_hole_d": params.get("tilting_display_mount_hole_d", 3.0),
                    "mount_mode": params.get("tilting_display_mount_mode", "auto"),
                    "retainer_thickness": params.get("tilting_display_retainer_thickness", 1.8),
                    "retainer_screw_d": params.get("tilting_display_retainer_screw_d", 2.0),
                    "retainer_clearance": params.get("tilting_display_retainer_clearance", 0.30),
                    "retainer_overlap": params.get("tilting_display_retainer_overlap", 1.6),
                    "pcb_clearance": params.get("tilting_display_pcb_clearance", 0.30),
                    "locator_enabled": params.get("tilting_display_locator_enabled", True),
                    "locator_clearance": params.get("tilting_display_locator_clearance", 0.18),
                    "strain_relief_enabled": params.get("tilting_display_strain_relief_enabled", True),
                    "strain_relief_offset": params.get("tilting_display_strain_relief_offset", 1.2),
                    "retainer_boss_height": params.get("tilting_display_retainer_boss_height", 0.80),
                    # A50H9 compatibility: H7 and earlier had no flush-gap parameter,
                    # so reopening them must preserve the previous CLASSIC geometry.
                    # H8 already saved lid_flush_gap and therefore remains FLUSH.
                    "lid_integration_mode": params.get(
                        "tilting_display_lid_integration_mode",
                        ("flush" if "tilting_display_lid_flush_gap" in params else "classic"),
                    ),
                    "lid_flush_gap": params.get("tilting_display_lid_flush_gap", 0.45),
                    "hinge_motion_clearance": params.get("tilting_display_hinge_motion_clearance", 0.40),
                })
                tilting_restore_map = {
                    "tilting_display_enabled_var": bool(restored_tilt["enabled"]),
                    "tilting_display_source_var": restored_source,
                    "tilting_display_auto_fit_var": bool(restored_tilt.get("auto_fit", True)),
                    "tilting_display_mode_var": ("WYŁĄCZONY" if not restored_tilt["enabled"] else ("ZAMKNIĘTY" if restored_tilt["mode"] == "closed" else "PODNIESIONY")),
                    "tilting_display_angle_var": float(restored_tilt["angle_deg"]),
                    "tilting_display_position_var": ("UPPER_LEFT" if restored_tilt["position"] == "upper_left" else "UPPER_CENTER"),
                    "tilting_display_window_w_var": float(restored_tilt["window_w"]),
                    "tilting_display_window_h_var": float(restored_tilt["window_h"]),
                    "tilting_display_panel_margin_var": float(restored_tilt["panel_margin"]),
                    "tilting_display_panel_thickness_var": float(restored_tilt["panel_thickness"]),
                    "tilting_display_support_width_var": float(restored_tilt["support_width"]),
                    "tilting_display_cable_slot_w_var": float(restored_tilt["cable_slot_w"]),
                    "tilting_display_cable_slot_h_var": float(restored_tilt["cable_slot_h"]),
                    "tilting_display_lock_notch_var": bool(restored_tilt["lock_notch"]),
                    "tilting_display_hinge_pin_d_var": float(restored_tilt["hinge_pin_d"]),
                    "tilting_display_hinge_clearance_var": float(restored_tilt["hinge_clearance"]),
                    "tilting_display_hinge_pin_entry_side_var": ("LEWA" if restored_tilt.get("hinge_pin_entry_side") == "left" else "PRAWA"),
                    "tilting_display_mount_hole_d_var": float(restored_tilt["mount_hole_d"]),
                    "tilting_display_mount_mode_var": ("ŚRUBY Z PROJEKTU" if restored_tilt.get("mount_mode") == "project_screws" else ("RAMKA DOCISKOWA" if restored_tilt.get("mount_mode") == "retainer" else "AUTO")),
                    "tilting_display_retainer_thickness_var": float(restored_tilt.get("retainer_thickness", 1.8)),
                    "tilting_display_retainer_screw_d_var": float(restored_tilt.get("retainer_screw_d", 2.0)),
                    "tilting_display_retainer_clearance_var": float(restored_tilt.get("retainer_clearance", 0.30)),
                    "tilting_display_retainer_overlap_var": float(restored_tilt.get("retainer_overlap", 1.6)),
                    "tilting_display_pcb_clearance_var": float(restored_tilt.get("pcb_clearance", 0.30)),
                    "tilting_display_locator_enabled_var": bool(restored_tilt.get("locator_enabled", True)),
                    "tilting_display_locator_clearance_var": float(restored_tilt.get("locator_clearance", 0.18)),
                    "tilting_display_strain_relief_enabled_var": bool(restored_tilt.get("strain_relief_enabled", True)),
                    "tilting_display_lid_integration_mode_var": (
                        "A50B — OSOBNA BAZA ZAWIASU"
                        if restored_tilt.get("lid_integration_mode") == "separate_base"
                        else (
                            "H7 — NA POKRYWCE / ZAWIAS W LID"
                            if restored_tilt.get("lid_integration_mode") == "classic"
                            else "ZLICOWANY Z LID — H8"
                        )
                    ),
                    "tilting_display_lid_flush_gap_var": float(restored_tilt.get("lid_flush_gap", 0.45)),
                    "tilting_display_hinge_motion_clearance_var": float(restored_tilt.get("hinge_motion_clearance", 0.40)),
                }
                for attr, value in tilting_restore_map.items():
                    if hasattr(self, attr):
                        getattr(self, attr).set(value)
                try:
                    if project_needs_legacy_tft_flush_mode(self) and hasattr(self, "tilting_display_lid_integration_mode_var"):
                        self.tilting_display_lid_integration_mode_var.set("ZLICOWANY Z LID — H8")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                # Z104: stary projekt bez sekcji tilting_display_* musi zacząć
                # od bezpiecznych wartości domyślnych, a nie od mechaniki TFT
                # odziedziczonej z projektu otwartego wcześniej w tej sesji.
                _tilt_defaults = missing_tilting_display_control_defaults()
                for attr, value in _tilt_defaults.items():
                    if hasattr(self, attr):
                        getattr(self, attr).set(value)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if hasattr(self, "round_lid_style"):
            self.round_lid_style.set(params.get("round_lid_style", "inner_rim"))

        if hasattr(self, "corner_style"):
            self.corner_style.set(params.get("corner_style", "round"))

        if hasattr(self, "lid_style"):
            self.lid_style.set(params.get("lid_style", "inner_rim"))

        if hasattr(self, "lid_mount_holes_var"):
            self.lid_mount_holes_var.set(1 if params.get("lid_mount_holes", True) else 0)
        if hasattr(self, "lid_posts_var"):
            self.lid_posts_var.set(1 if params.get("lid_posts", False) else 0)
        if hasattr(self, "lid_snaps_var"):
            self.lid_snaps_var.set(1 if params.get("lid_snaps", False) else 0)

        # FIX113:
        # Przy wczytywaniu projektu trzeba odtworzyć również przełączniki LCD/TFT.
        # Same pola liczbowe były już wpisywane przez pętlę self.entries,
        # ale brakowało stanu checkboxów i comboboxa osłony, więc po otwarciu projektu
        # wyświetlacz znikał z podglądu i modelu.
        if hasattr(self, "lid_display_enabled_var"):
            self.lid_display_enabled_var.set(1 if params.get("lid_display_enabled", False) else 0)
        _z53_parametric_lid_editor = bool(params.get("z47_parametric_tft_pocket_enabled", False))
        if hasattr(self, "z47_parametric_tft_pocket_var"):
            self.z47_parametric_tft_pocket_var.set(_z53_parametric_lid_editor)
        if hasattr(self, "lid_inside_tft_zero_enabled_var"):
            self.lid_inside_tft_zero_enabled_var.set(
                bool(params.get("lid_inside_tft_zero_enabled", False if getattr(self, "_z92_legacy_tft_zero_pending", False) else True))
            )
        if hasattr(self, "lid_inside_usb_pocket_enabled_var"):
            # A50H15Z53 SAFE: starsze projekty Z49-Z52 zapisywały tę opcję jako TRUE
            # nawet wtedy, gdy główny edytor parametryczny był WYŁ. Po późniejszym
            # zaznaczeniu „EDYTOWALNY LID INSIDE + TFT” kieszeń USB-C nagle dodawała
            # materiał i mogła zasłonić sprawdzone wycięcie USB-C.
            # Jeżeli projekt startuje w bezpiecznym trybie Z46 (edytor WYŁ.), traktujemy
            # stary TRUE jako dawną wartość domyślną i ustawiamy USB pocket na OFF.
            _usb_pocket_saved = bool(params.get("lid_inside_usb_pocket_enabled", False))
            if _z53_parametric_lid_editor:
                _usb_pocket_runtime = _usb_pocket_saved
            elif safe_z46_reference_available(params):
                # SAFE Z46 ma wnękę już w referencyjnym STL — nie dokładamy drugiej proceduralnej.
                _usb_pocket_runtime = False
            else:
                # Z107: fallback USB-C jest stanem EFEKTYWNYM geometrii, a nie
                # zmianą zapisanego checkboxa. Otwarcie TEST3 nie może samo
                # przepisać lid_inside_usb_pocket_enabled=False na True.
                # Generator/2D/Mini3D używają procedural_usb_pocket_fallback_required().
                _usb_pocket_runtime = _usb_pocket_saved
            self.lid_inside_usb_pocket_enabled_var.set(_usb_pocket_runtime)
        if hasattr(self, "lid_display_posts_enabled_var"):
            self.lid_display_posts_enabled_var.set(1 if params.get("lid_display_posts_enabled", True) else 0)
        if hasattr(self, "lid_display_clamp_enabled_var"):
            self.lid_display_clamp_enabled_var.set(1 if params.get("lid_display_clamp_enabled", False) else 0)
        if hasattr(self, "lid_display_bezel_enabled_var"):
            self.lid_display_bezel_enabled_var.set(1 if params.get("lid_display_bezel_enabled", False) else 0)
        if hasattr(self, "lid_display_bezel_follow_window_var"):
            self.lid_display_bezel_follow_window_var.set(1 if params.get("lid_display_bezel_follow_window", True) else 0)
        if hasattr(self, "lid_display_bezel_rim_enabled_var"):
            self.lid_display_bezel_rim_enabled_var.set(1 if params.get("lid_display_bezel_rim_enabled", True) else 0)
        if hasattr(self, "lid_display_bezel_lock_enabled_var"):
            self.lid_display_bezel_lock_enabled_var.set(1 if params.get("lid_display_bezel_lock_enabled", False) else 0)
        if hasattr(self, "lid_display_clamp_mode"):
            self.lid_display_clamp_mode.set(params.get("lid_display_clamp_mode", "ramka z oknem"))

        # A50H9 FLOW: odtwórz nadrzędny wybór TFT. Dla starszych projektów
        # inferujemy go z istniejących flag, więc aktualizacja nie wyłącza ani
        # nie zmienia mechaniki dotychczasowych projektów.
        try:
            _legacy_tilt = bool(params.get("tilting_display_enabled", False))
            _legacy_lid_display = bool(params.get("lid_display_enabled", False))
            _tft_present = bool(params.get("tft_system_enabled", (_legacy_tilt or _legacy_lid_display)))
            _tft_location = str(params.get("tft_mount_location", "POKRYWKA / LID") or "POKRYWKA / LID")
            _tft_lid_type = str(params.get(
                "tft_lid_type",
                ("RUCHOMY / UCHYLNY TFT" if _legacy_tilt else "STAŁY TFT W LID"),
            ) or "STAŁY TFT W LID")
            _tft_model = str(params.get("tft_model_preset", "RĘCZNIE / INNY TFT") or "RĘCZNIE / INNY TFT")
            _tft_other_surface = str(params.get("tft_other_surface", "FRONT") or "FRONT")
            if hasattr(self, "tft_present_var"):
                self.tft_present_var.set(_tft_present)
            if hasattr(self, "tft_mount_location_var"):
                self.tft_mount_location_var.set(_tft_location)
            if hasattr(self, "tft_lid_type_var"):
                self.tft_lid_type_var.set(_tft_lid_type)
            if hasattr(self, "tft_model_var"):
                self.tft_model_var.set(_tft_model)
            if hasattr(self, "tft_other_surface_var"):
                self.tft_other_surface_var.set(_tft_other_surface)
            if hasattr(self, "_apply_tft_workflow_ui"):
                self._apply_tft_workflow_ui(refresh=False)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # A50F: po pełnym odtworzeniu parametrów TFT odśwież lustro danych
        # ruchomej klapki. Dzięki temu po otwarciu projektu nie trzeba klikać
        # „ODŚWIEŻ Z PROJEKTU”.
        try:
            if str(getattr(self, "tilting_display_source_var").get()).strip().upper() == "TFT Z PROJEKTU":
                self.sync_tilting_display_from_project(update_status=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if hasattr(self, "body_posts_var"):
            self.body_posts_var.set(1 if params.get("body_posts", True) else 0)
        if hasattr(self, "body_lid_mount_link_var"):
            self.body_lid_mount_link_var.set(1 if params.get("body_lid_mount_link", False) else 0)
        if hasattr(self, "body_lid_mount_auto_height_var"):
            self.body_lid_mount_auto_height_var.set(1 if params.get("body_lid_mount_auto_height", False) else 0)

        # R9.2B4: B3 przez chwilę pozwalał zapisać jednocześnie dwa
        # alternatywne systemy mocowania: BODY↔LID oraz słupki od spodu LID.
        # Przy odczycie takiego projektu pierwszeństwo ma jawnie zapisane
        # powiązanie BODY↔LID; usuwamy tylko konfliktujący checkbox słupków LID.
        try:
            if (hasattr(self, "body_lid_mount_link_var") and
                    bool(self.body_lid_mount_link_var.get()) and
                    hasattr(self, "lid_posts_var") and bool(self.lid_posts_var.get())):
                self.lid_posts_var.set(0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if hasattr(self, "post_position_mode"):
            self.post_position_mode.set(params.get("post_position_mode", "auto narożniki"))
        if hasattr(self, "body_post_mode"):
            self.body_post_mode.set(params.get("body_post_mode", "normalne z otworem"))
        default_post_mode = params.get("body_post_mode", "normalne z otworem")
        for attr, key in [
            ("post_fl_mode", "post_fl_mode"),
            ("post_fr_mode", "post_fr_mode"),
            ("post_bl_mode", "post_bl_mode"),
            ("post_br_mode", "post_br_mode"),
        ]:
            if hasattr(self, attr):
                getattr(self, attr).set(params.get(key, default_post_mode))
        post_flag_map = {
            "post_enabled_fl_var": "post_enabled_fl",
            "post_enabled_fr_var": "post_enabled_fr",
            "post_enabled_bl_var": "post_enabled_bl",
            "post_enabled_br_var": "post_enabled_br",
        }
        for attr, key in post_flag_map.items():
            if hasattr(self, attr):
                getattr(self, attr).set(1 if params.get(key, True) else 0)
        if hasattr(self, "body_snap_receivers_var"):
            self.body_snap_receivers_var.set(1 if params.get("body_snap_receivers", False) else 0)
        if hasattr(self, "internal_dividers_enabled_var"):
            self.internal_dividers_enabled_var.set(1 if params.get("internal_dividers_enabled", False) else 0)
        if hasattr(self, "internal_divider_show_cell_labels_var"):
            self.internal_divider_show_cell_labels_var.set(1 if params.get("internal_divider_show_cell_labels", True) else 0)
        self.update_internal_divider_cell_info_label(params)
        if hasattr(self, "pcb_board_enabled_var"):
            self.pcb_board_enabled_var.set(1 if params.get("pcb_board_enabled", False) else 0)
        if hasattr(self, "pcb_board_locked_var"):
            self.pcb_board_locked_var.set(1 if params.get("pcb_board_locked", False) else 0)
        if hasattr(self, "pcb_image_enabled_var"):
            self.pcb_image_enabled_var.set(1 if params.get("pcb_image_enabled", False) else 0)
        if hasattr(self, "pcb_image_path_var"):
            self.pcb_image_path_var.set(str(params.get("pcb_image_path", "") or ""))
        if hasattr(self, "pcb_image_fit_mode_var"):
            self.pcb_image_fit_mode_var.set(str(params.get("pcb_image_fit_mode", "Dopasuj do obrysu PCB")))
        if hasattr(self, "pcb_image_scale_var"):
            self.pcb_image_scale_var.set(str(params.get("pcb_image_scale", 100)))
        if hasattr(self, "pcb_image_offset_x_var"):
            self.pcb_image_offset_x_var.set(str(params.get("pcb_image_offset_x", 0)))
        if hasattr(self, "pcb_image_offset_y_var"):
            self.pcb_image_offset_y_var.set(str(params.get("pcb_image_offset_y", 0)))
        if hasattr(self, "pcb_image_rotation_var"):
            self.pcb_image_rotation_var.set(str(params.get("pcb_image_rotation", 0)))
        if hasattr(self, "pcb_image_opacity_var"):
            self.pcb_image_opacity_var.set(str(params.get("pcb_image_opacity", 70)))
        if hasattr(self, "pcb_image_auto_crop_var"):
            self.pcb_image_auto_crop_var.set(1 if params.get("pcb_image_auto_crop", True) else 0)
        if hasattr(self, "pcb_image_manual_crop_enabled_var"):
            self.pcb_image_manual_crop_enabled_var.set(1 if params.get("pcb_image_manual_crop_enabled", False) else 0)
        if hasattr(self, "pcb_image_manual_crop_var"):
            manual_crop = params.get("pcb_image_manual_crop", "")
            if isinstance(manual_crop, (list, tuple)):
                manual_crop = ",".join(str(v) for v in manual_crop)
            self.pcb_image_manual_crop_var.set(str(manual_crop or ""))
        if hasattr(self, "connector_offset_auto_var"):
            self.connector_offset_auto_var.set(1 if params.get("connector_offset_auto", True) else 0)
        if hasattr(self, "pcb_edge_holder_enabled_var"):
            self.pcb_edge_holder_enabled_var.set(1 if params.get("pcb_edge_holder_enabled", False) else 0)
        if hasattr(self, "pcb_edge_holder_2_enabled_var"):
            self.pcb_edge_holder_2_enabled_var.set(1 if params.get("pcb_edge_holder_2_enabled", True) else 0)
        if hasattr(self, "pcb_edge_holder_side"):
            self.pcb_edge_holder_side.set(params.get("pcb_edge_holder_side", "front"))
        if hasattr(self, "front_panel_enabled_var"):
            self.front_panel_enabled_var.set(1 if params.get("front_panel_enabled", False) else 0)
        if hasattr(self, "back_panel_enabled_var"):
            self.back_panel_enabled_var.set(1 if params.get("back_panel_enabled", False) else 0)
        if hasattr(self, "front_panel_copy_holes_var"):
            self.front_panel_copy_holes_var.set(1 if params.get("front_panel_copy_holes", True) else 0)
        if hasattr(self, "back_panel_copy_holes_var"):
            self.back_panel_copy_holes_var.set(1 if params.get("back_panel_copy_holes", True) else 0)
        if hasattr(self, "front_slide_bottom_stop_var"):
            self.front_slide_bottom_stop_var.set(1 if params.get("front_slide_bottom_stop", True) else 0)
        if hasattr(self, "back_slide_bottom_stop_var"):
            self.back_slide_bottom_stop_var.set(1 if params.get("back_slide_bottom_stop", True) else 0)
        if hasattr(self, "front_slide_left_rail_var"):
            self.front_slide_left_rail_var.set(1 if params.get("front_slide_left_rail", True) else 0)
        if hasattr(self, "front_slide_right_rail_var"):
            self.front_slide_right_rail_var.set(1 if params.get("front_slide_right_rail", True) else 0)
        if hasattr(self, "back_slide_left_rail_var"):
            self.back_slide_left_rail_var.set(1 if params.get("back_slide_left_rail", True) else 0)
        if hasattr(self, "back_slide_right_rail_var"):
            self.back_slide_right_rail_var.set(1 if params.get("back_slide_right_rail", True) else 0)
        if hasattr(self, "panel_slide_lid_lock_var"):
            self.panel_slide_lid_lock_var.set(1 if params.get("panel_slide_lid_lock", False) else 0)
        if hasattr(self, "front_panel_near_pcb_var"):
            self.front_panel_near_pcb_var.set(1 if params.get("front_panel_near_pcb", False) else 0)
        if hasattr(self, "back_panel_near_pcb_var"):
            self.back_panel_near_pcb_var.set(1 if params.get("back_panel_near_pcb", False) else 0)
        if hasattr(self, "front_panel_mount_mode"):
            self.front_panel_mount_mode.set(params.get("front_panel_mount", "wpuszczany od przodu"))
            self._front_panel_mount_confirmed_value = str(self.front_panel_mount_mode.get())
        if hasattr(self, "back_panel_mount_mode"):
            self.back_panel_mount_mode.set(params.get("back_panel_mount", "wpuszczany od przodu"))
            self._back_panel_mount_confirmed_value = str(self.back_panel_mount_mode.get())

        # FIX201: starsze projekty nie mają osobnych ustawień kieszeni wsuwanego panelu.
        # Gdy kluczy brak, wpisujemy sensowne wartości bazujące na rozmiarze/pozycji panelu.
        try:
            pocket_defaults = {
                "front_slide_pocket_w": params.get("front_slide_pocket_w", params.get("front_panel_w", self.entries["front_panel_w"].get())),
                "front_slide_pocket_h": params.get("front_slide_pocket_h", params.get("front_panel_h", self.entries["front_panel_h"].get())),
                "front_slide_rail_w": params.get("front_slide_rail_w", params.get("panel_rail_w", self.entries["panel_rail_w"].get())),
                "front_slide_rail_d": params.get("front_slide_rail_d", params.get("panel_rail_d", self.entries["panel_rail_d"].get())),
                "front_slide_left_rail": params.get("front_slide_left_rail", True),
                "front_slide_right_rail": params.get("front_slide_right_rail", True),
                "front_slide_left_rail_w": params.get("front_slide_left_rail_w", params.get("front_slide_rail_w", params.get("panel_rail_w", self.entries["panel_rail_w"].get()))),
                "front_slide_right_rail_w": params.get("front_slide_right_rail_w", params.get("front_slide_rail_w", params.get("panel_rail_w", self.entries["panel_rail_w"].get()))),
                "front_slide_left_rail_d": params.get("front_slide_left_rail_d", params.get("front_slide_rail_d", params.get("panel_rail_d", self.entries["panel_rail_d"].get()))),
                "front_slide_right_rail_d": params.get("front_slide_right_rail_d", params.get("front_slide_rail_d", params.get("panel_rail_d", self.entries["panel_rail_d"].get()))),
                "front_slide_pocket_x": params.get("front_slide_pocket_x", params.get("front_panel_x", self.entries["front_panel_x"].get())),
                "front_slide_pocket_z": params.get("front_slide_pocket_z", params.get("front_panel_z", self.entries["front_panel_z"].get())),
                "front_slide_bottom_stop": params.get("front_slide_bottom_stop", True),
                "front_slide_stop_w": params.get("front_slide_stop_w", params.get("front_slide_pocket_w", params.get("front_panel_w", self.entries["front_panel_w"].get()))),
                "front_slide_stop_x": params.get("front_slide_stop_x", params.get("front_slide_pocket_x", params.get("front_panel_x", self.entries["front_panel_x"].get()))),
                "front_slide_stop_z_offset": params.get("front_slide_stop_z_offset", 0),
                "front_slide_stop_h": params.get("front_slide_stop_h", params.get("panel_rail_w", self.entries["panel_rail_w"].get())),
                "front_slide_stop_d": params.get("front_slide_stop_d", params.get("front_slide_rail_d", params.get("panel_rail_d", self.entries["panel_rail_d"].get()))),
                "back_slide_pocket_w": params.get("back_slide_pocket_w", params.get("back_panel_w", self.entries["back_panel_w"].get())),
                "back_slide_pocket_h": params.get("back_slide_pocket_h", params.get("back_panel_h", self.entries["back_panel_h"].get())),
                "back_slide_rail_w": params.get("back_slide_rail_w", params.get("panel_rail_w", self.entries["panel_rail_w"].get())),
                "back_slide_rail_d": params.get("back_slide_rail_d", params.get("panel_rail_d", self.entries["panel_rail_d"].get())),
                "back_slide_left_rail": params.get("back_slide_left_rail", True),
                "back_slide_right_rail": params.get("back_slide_right_rail", True),
                "back_slide_left_rail_w": params.get("back_slide_left_rail_w", params.get("back_slide_rail_w", params.get("panel_rail_w", self.entries["panel_rail_w"].get()))),
                "back_slide_right_rail_w": params.get("back_slide_right_rail_w", params.get("back_slide_rail_w", params.get("panel_rail_w", self.entries["panel_rail_w"].get()))),
                "back_slide_left_rail_d": params.get("back_slide_left_rail_d", params.get("back_slide_rail_d", params.get("panel_rail_d", self.entries["panel_rail_d"].get()))),
                "back_slide_right_rail_d": params.get("back_slide_right_rail_d", params.get("back_slide_rail_d", params.get("panel_rail_d", self.entries["panel_rail_d"].get()))),
                "back_slide_pocket_x": params.get("back_slide_pocket_x", params.get("back_panel_x", self.entries["back_panel_x"].get())),
            }
            for k, v in pocket_defaults.items():
                if k in self.entries:
                    self.entries[k].delete(0, "end")
                    self.entries[k].insert(0, str(v))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.project_core.replace_holes(list(params.get("holes", [])), modified=False)
        self.project_core.replace_texts(merge_text_aliases(params), modified=False)

        # R9.8C: wczytanie projektu / snapshotu jest granicą mutacji. Więzy oraz
        # historyczna korekta Z otworów muszą zakończyć się tutaj, przed renderem.
        try:
            self.project_controller.normalize_after_geometry_mutation(
                self,
                params=self.read_params(),
                repair_holes=True,
                source="apply_params",
            )
        except Exception as exc:
            try:
                self.log_exception("R9.8C apply_params normalization", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.editing_hole_index = None
        self._active_hole_identity = None
        self.editing_text_index = None
        self.refresh_holes_tree()
        if hasattr(self, "texts_tree"):
            self.refresh_texts_tree()
        self.draw_preview()

    def get_project_params_snapshot(self) -> dict:
        """Zwraca bezpieczną migawkę aktualnych parametrów projektu."""
        try:
            params = self.read_params()
        except Exception as exc:
            try:
                self.log_exception("get_project_params_snapshot/read_params", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return {}
        return dict(params) if isinstance(params, dict) else {}
