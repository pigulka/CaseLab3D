# -*- coding: utf-8 -*-
"""FIX278W1430 — montaż wyświetlacza LID i informacje przegród.

Implementacje otrzymują bezpośrednio instancję CaseLabApp, dzięki czemu
zachowują istniejące widżety, zmienne Tkinter i kolejność aktualizacji.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import math
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import ttk as ttk

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    positive_number,
) = app_symbols(
    __name__,
    "positive_number",
)

def _impl_autofit_display_mount_from_window(self):
    """Dopasowuje kieszeń, słupki i osłonę do rozmiaru okna LCD."""
    try:
        win_w = positive_number(self.entries["lid_display_window_w"].get() or "1", "Okno ekran W")
        win_h = positive_number(self.entries["lid_display_window_h"].get() or "1", "Okno ekran H")

        frame_wall = 3.0
        pocket_margin = 8.0
        clamp_margin = 12.0

        pocket_w = win_w + pocket_margin
        pocket_h = win_h + pocket_margin
        clamp_w = win_w + clamp_margin
        clamp_h = win_h + clamp_margin

        # Rozstaw śrub / słupków trzymamy w obrębie ramki, ale poza oknem.
        screw_x = max(win_w + 8.0, pocket_w - 4.0)
        screw_y = max(win_h + 8.0, pocket_h - 4.0)

        values = {
            "lid_display_frame_wall": frame_wall,
            "lid_display_pocket_w": pocket_w,
            "lid_display_pocket_h": pocket_h,
            "lid_display_pocket_depth": 2.0,
            "lid_display_post_d": 4.5,
            "lid_display_screw_d": 2.0,
            "lid_display_post_h": 5.0,
            "lid_display_screw_spacing_x": screw_x,
            "lid_display_screw_spacing_y": screw_y,
            "lid_display_clamp_w": clamp_w,
            "lid_display_clamp_h": clamp_h,
            "lid_display_clamp_window_w": win_w,
            "lid_display_clamp_window_h": win_h,
            "lid_display_clamp_th": 1.6,
            "lid_display_clamp_corner_r": 2.0,
            "lid_display_clamp_hole_d": 2.2,
            "lid_display_clamp_offset_z": 0.3,
            "lid_display_bezel_x": self.get_entry_float("lid_display_x", 0.0),
            "lid_display_bezel_y": self.get_entry_float("lid_display_y", 0.0),
            "lid_display_bezel_window_w": win_w,
            "lid_display_bezel_window_h": win_h,
            "lid_display_bezel_outer_w": win_w + 8.0,
            "lid_display_bezel_outer_h": win_h + 8.0,
            "lid_display_bezel_th": 1.6,
            "lid_display_bezel_corner_r": 2.0,
            "lid_display_bezel_rim_w": 1.2,
            "lid_display_bezel_rim_h": 0.8,
        }

        for key, value in values.items():
            if key in self.entries:
                self.set_entry_value(key, self.format_preview_value(value))

        if hasattr(self, "lid_display_posts_enabled_var"):
            self.lid_display_posts_enabled_var.set(1)

        self.schedule_preview_update()
        self.write_log(
            "Dopasowano mocowanie LCD do okna: "
            f"okno {win_w:g}x{win_h:g}, kieszeń {pocket_w:g}x{pocket_h:g}, "
            f"osłona {clamp_w:g}x{clamp_h:g}."
        )
    except Exception as e:
        messagebox.showerror("Błąd dopasowania LCD", str(e))


def _impl_sync_display_bezel_to_window(self, force=False):
    """FIX278R: wiąże ramkę z otworem LCD bez kasowania jej ustawień ozdobnych.

    Aktualizowane są środek, światło ramki i wymiary zewnętrzne. Szerokość
    kołnierza pozostaje zachowana jako bieżący margines pomiędzy wymiarem
    zewnętrznym a światłem ramki.
    """
    try:
        follow = bool(getattr(self, "lid_display_bezel_follow_window_var", None).get()) if hasattr(self, "lid_display_bezel_follow_window_var") else False
        if not force and not follow:
            return False
        if not hasattr(self, "entries"):
            return False
        required = ("lid_display_x", "lid_display_y", "lid_display_window_w", "lid_display_window_h",
                    "lid_display_bezel_x", "lid_display_bezel_y", "lid_display_bezel_window_w",
                    "lid_display_bezel_window_h", "lid_display_bezel_outer_w", "lid_display_bezel_outer_h")
        if any(key not in self.entries for key in required):
            return False

        win_w = positive_number(self.entries["lid_display_window_w"].get() or "1", "Okno ekran W")
        win_h = positive_number(self.entries["lid_display_window_h"].get() or "1", "Okno ekran H")
        x = self.get_entry_float("lid_display_x", 0.0)
        y = self.get_entry_float("lid_display_y", 0.0)

        total_width = max(self.get_entry_float("lid_display_bezel_face_width", 2.0), 0.20)

        values = {
            "lid_display_bezel_x": x,
            "lid_display_bezel_y": y,
            "lid_display_bezel_window_w": win_w,
            "lid_display_bezel_window_h": win_h,
            "lid_display_bezel_outer_w": win_w + total_width,
            "lid_display_bezel_outer_h": win_h + total_width,
        }
        changed = False
        for key, value in values.items():
            current = self.get_entry_float(key, value)
            if abs(current - value) > 1e-6:
                self.set_entry_value(key, self.format_preview_value(value))
                changed = True
        return changed
    except Exception:
        return False


def _impl_on_toggle_display_bezel_follow_window(self):
    """Natychmiast synchronizuje ramkę po włączeniu śledzenia otworu."""
    try:
        if bool(self.lid_display_bezel_follow_window_var.get()):
            self.sync_display_bezel_to_window(force=True)
        self.schedule_preview_update(delay=30)
    except Exception as e:
        self.log_exception("on_toggle_display_bezel_follow_window", e)


def _impl_update_display_bezel_fit_status(self, *_args):
    """FIX278S: oblicza i pokazuje rzeczywiste pasowanie tulei ramki w otworze LID."""
    try:
        if not hasattr(self, "display_bezel_fit_status_var"):
            return
        enabled = bool(self.lid_display_bezel_enabled_var.get()) if hasattr(self, "lid_display_bezel_enabled_var") else False
        if not enabled:
            self.display_bezel_fit_status_var.set("Ramka wyłączona — włącz ją, aby sprawdzić pasowanie.")
            return

        hole_w = positive_number(self.entries["lid_display_window_w"].get() or "1", "Okno ekran W")
        hole_h = positive_number(self.entries["lid_display_window_h"].get() or "1", "Okno ekran H")
        clearance = max(self.get_entry_float("lid_display_bezel_fit_clearance", 0.2), 0.0)
        wall = max(self.get_entry_float("lid_display_bezel_insert_wall", 0.8), 0.0)
        depth = max(self.get_entry_float("lid_display_bezel_insert_depth", 2.4), 0.0)
        lock_shift = max(self.get_entry_float("lid_display_bezel_lock_inside_shift", 0.0), 0.0)
        lock_h = max(self.get_entry_float("lid_display_bezel_lock_h", 0.6), 0.0)
        lid_th = max(self.get_entry_float("lid_th", 2.0), 0.0)
        outer_w = hole_w - 2.0 * clearance
        outer_h = hole_h - 2.0 * clearance
        inner_w = outer_w - 2.0 * wall
        inner_h = outer_h - 2.0 * wall
        total_x = hole_w - outer_w
        total_y = hole_h - outer_h

        problems = []
        warnings = []
        if outer_w <= 0.4 or outer_h <= 0.4:
            problems.append("tuleja ma nieprawidłowy wymiar zewnętrzny")
        if inner_w <= 0.2 or inner_h <= 0.2:
            problems.append("ścianki tulei zamykają światło ramki")
        if clearance < 0.10:
            warnings.append("bardzo ciasne pasowanie")
        elif clearance > 0.50:
            warnings.append("duży luz montażowy")
        if wall < 0.60:
            warnings.append("cienka ścianka tulei")
        if depth < lid_th * 0.5:
            warnings.append("krótkie prowadzenie w otworze")
        if depth > lid_th + 5.0:
            warnings.append("tuleja mocno wystaje pod LID")
        max_lock_shift = max(depth - 1.5 * min(lock_h, depth), 0.0)
        effective_lock_shift = min(lock_shift, max_lock_shift)
        if lock_shift > max_lock_shift + 1e-6:
            warnings.append(f"przesunięcie wypustek ograniczy się do {max_lock_shift:.2f} mm")

        if problems:
            prefix = "BŁĄD: " + "; ".join(problems)
        elif warnings:
            prefix = "UWAGA: " + "; ".join(warnings)
        else:
            prefix = "OK — pasowanie prawidłowe"

        self.display_bezel_fit_status_var.set(
            f"{prefix}. Tuleja: {outer_w:.2f} × {outer_h:.2f} mm; "
            f"luz całkowity: X {total_x:.2f} mm, Y {total_y:.2f} mm "
            f"({clearance:.2f} mm na stronę); światło tulei: {inner_w:.2f} × {inner_h:.2f} mm; "
            f"głębokość tulei {depth:.2f} mm, przesunięcie wypustek do INSIDE {lock_shift:.2f} mm "
            f"(efektywnie {effective_lock_shift:.2f} mm), LID {lid_th:.2f} mm."
        )
    except Exception as e:
        self.display_bezel_fit_status_var.set(f"Nie można obliczyć pasowania: {e}")


def _impl_show_display_bezel_fit_report(self):
    """Pokazuje czytelny raport pasowania ramki przed OpenSCAD/STL."""
    self.update_display_bezel_fit_status()
    text = self.display_bezel_fit_status_var.get() if hasattr(self, "display_bezel_fit_status_var") else "Brak danych."
    messagebox.showinfo("Kontrola pasowania ramki LID", text)


def _impl_on_toggle_display_bezel(self):
    """Włącza ramkę i przy pierwszym użyciu dopasowuje ją do bieżącego okna LCD."""
    try:
        if bool(self.lid_display_bezel_enabled_var.get()):
            self.autofit_display_bezel_from_window()
        else:
            self.schedule_preview_update()
        self.update_display_bezel_fit_status()
    except Exception as e:
        self.log_exception("on_toggle_display_bezel", e)


def _impl_autofit_display_bezel_from_window(self):
    """FIX278M: dopasowuje wciskaną ramkę do aktualnego otworu wyświetlacza."""
    try:
        win_w = positive_number(self.entries["lid_display_window_w"].get() or "1", "Okno ekran W")
        win_h = positive_number(self.entries["lid_display_window_h"].get() or "1", "Okno ekran H")
        x = self.get_entry_float("lid_display_x", 0.0)
        y = self.get_entry_float("lid_display_y", 0.0)
        # W1746B3Z1A5: przycisk „Dopasuj tuleję i kołnierz” NIE może
        # kasować ręcznie dobranej mechaniki ramki. Zachowujemy więc luz tulei,
        # głębokość, grubość ścianki, wymiary/pozycję wypustek i rancik.
        # Synchronizowane są wyłącznie X/Y oraz światło/obrys ramki, z zachowaniem
        # bieżącego marginesu kołnierza.
        if hasattr(self, "lid_display_bezel_enabled_var"):
            self.lid_display_bezel_enabled_var.set(1)
        self.sync_display_bezel_to_window(force=True)
        self.schedule_preview_update()
        self.update_display_bezel_fit_status()
        self.write_log(
            f"Dopasowano położenie/obrys ramki LID do otworu {win_w:g} × {win_h:g} mm; "
            "ręczna głębokość tulei i pozycja wypustek zostały zachowane."
        )
    except Exception as e:
        messagebox.showerror("Błąd dopasowania ramki", str(e))


def _impl_copy_body_posts_to_lid_mounts(self):
    """Kopiuje bieżące pozycje słupków BODY do słupków i otworów LID."""
    try:
        for cid in ("fl", "fr", "bl", "br"):
            x = self.get_entry_float(f"post_{cid}_x", 0.0)
            y = self.get_entry_float(f"post_{cid}_y", 0.0)
            for prefix in ("lid_post", "lid_hole"):
                self.set_entry_value(f"{prefix}_{cid}_x", x)
                self.set_entry_value(f"{prefix}_{cid}_y", y)
        self.schedule_preview_update()
    except Exception as e:
        self.log_exception("copy_body_posts_to_lid_mounts", e)


def _impl_align_lid_holes_to_lid_posts(self):
    """Jednorazowo ustawia każdy otwór LID osiowo względem odpowiadającego słupka LID."""
    try:
        for cid in ("fl", "fr", "bl", "br"):
            self.set_entry_value(f"lid_hole_{cid}_x", self.get_entry_float(f"lid_post_{cid}_x", 0.0))
            self.set_entry_value(f"lid_hole_{cid}_y", self.get_entry_float(f"lid_post_{cid}_y", 0.0))
        self.schedule_preview_update()
    except Exception as e:
        self.log_exception("align_lid_holes_to_lid_posts", e)


def _impl_calculate_internal_divider_cell_info(self, params=None):
    """Liczy orientacyjny wymiar pojedynczej komórki organizera."""
    if params is None:
        params = self.read_params()

    cw = float(params.get("case_w", 0))
    cl = float(params.get("case_l", 0))
    wall_left = float(params.get("wall_left", 0))
    wall_right = float(params.get("wall_right", 0))
    wall_front = float(params.get("wall_front", 0))
    wall_back = float(params.get("wall_back", 0))
    inner_w = max(cw - wall_left - wall_right, 0)
    inner_l = max(cl - wall_front - wall_back, 0)

    div_x = max(0, int(params.get("internal_dividers_x", 0)))
    div_y = max(0, int(params.get("internal_dividers_y", 0)))
    div_th = max(float(params.get("internal_divider_th", 0)), 0)
    margin = max(float(params.get("internal_divider_margin", 0)), 0)

    usable_w = max(inner_w - 2 * margin, 0)
    usable_l = max(inner_l - 2 * margin, 0)
    cells_x = div_x + 1
    cells_y = div_y + 1

    free_w = max(usable_w - div_x * div_th, 0)
    free_l = max(usable_l - div_y * div_th, 0)
    cell_w = free_w / cells_x if cells_x > 0 else 0
    cell_l = free_l / cells_y if cells_y > 0 else 0

    return {
        "inner_w": inner_w,
        "inner_l": inner_l,
        "usable_w": usable_w,
        "usable_l": usable_l,
        "div_x": div_x,
        "div_y": div_y,
        "cells_x": cells_x,
        "cells_y": cells_y,
        "div_th": div_th,
        "cell_w": cell_w,
        "cell_l": cell_l,
        "cell_count": cells_x * cells_y,
    }


def _impl_format_internal_divider_cell_info(self, info):
    return (
        f"Komórki: {info['cells_x']} x {info['cells_y']} = {info['cell_count']} szt.   "
        f"Jedna komórka ok.: {info['cell_w']:.2f} x {info['cell_l']:.2f} mm   "
        f"Światło organizera: {info['usable_w']:.2f} x {info['usable_l']:.2f} mm"
    )


def _impl_update_internal_divider_cell_info_label(self, params=None):
    try:
        if not hasattr(self, "internal_divider_info_var"):
            return
        if params is None:
            params = self.read_params()
        if not bool(params.get("internal_dividers_enabled", False)):
            self.internal_divider_info_var.set("Komórki: przegrody wyłączone")
            return
        info = self.calculate_internal_divider_cell_info(params)
        self.internal_divider_info_var.set(self.format_internal_divider_cell_info(info))
    except Exception:
        try:
            self.internal_divider_info_var.set("Komórki: —")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_show_internal_divider_cell_info(self):
    """Pokazuje szczegółowe wymiary komórek organizera."""
    try:
        params = self.read_params()
        info = self.calculate_internal_divider_cell_info(params)
        body = [
            "Przegrody wewnętrzne / organizer",
            "",
            f"Liczba przegród X: {info['div_x']}",
            f"Liczba przegród Y: {info['div_y']}",
            f"Liczba komórek: {info['cells_x']} x {info['cells_y']} = {info['cell_count']} szt.",
            "",
            f"Wymiar pojedynczej komórki:",
            f"  szerokość X: {info['cell_w']:.2f} mm",
            f"  długość Y:   {info['cell_l']:.2f} mm",
            "",
            f"Wewnętrzny wymiar obudowy:",
            f"  {info['inner_w']:.2f} x {info['inner_l']:.2f} mm",
            "",
            f"Światło organizera po marginesach:",
            f"  {info['usable_w']:.2f} x {info['usable_l']:.2f} mm",
            "",
            "Uwaga:",
            "Wymiar komórki uwzględnia grubość przegród i margines od ścian.",
            "To wymiar orientacyjny w rzucie XY, bez uwzględniania zaokrąglonych narożników obudowy.",
        ]
        messagebox.showinfo("Wymiary komórek organizera", "\\n".join(body))
        self.update_internal_divider_cell_info_label(params)
    except Exception as e:
        messagebox.showerror("Błąd obliczeń", str(e))


class DisplayMountDividerController:
    """Obsługuje dopasowanie wyświetlacza LID i informacje o przegrodach."""

    def __init__(self, app):
        self.app = app
        # R9.11C: symbole aplikacji wiąże jawny port (app_symbols w nagłówku).
        from caselab_runtime.app_port import ensure_app_symbols_bound

        ensure_app_symbols_bound(app)

    def autofit_display_mount_from_window(self):
        return _impl_autofit_display_mount_from_window(self.app)

    def sync_display_bezel_to_window(self, force=False):
        return _impl_sync_display_bezel_to_window(self.app, force)

    def on_toggle_display_bezel_follow_window(self):
        return _impl_on_toggle_display_bezel_follow_window(self.app)

    def update_display_bezel_fit_status(self, *_args):
        return _impl_update_display_bezel_fit_status(self.app, *_args)

    def show_display_bezel_fit_report(self):
        return _impl_show_display_bezel_fit_report(self.app)

    def on_toggle_display_bezel(self):
        return _impl_on_toggle_display_bezel(self.app)

    def autofit_display_bezel_from_window(self):
        return _impl_autofit_display_bezel_from_window(self.app)

    def copy_body_posts_to_lid_mounts(self):
        return _impl_copy_body_posts_to_lid_mounts(self.app)

    def align_lid_holes_to_lid_posts(self):
        return _impl_align_lid_holes_to_lid_posts(self.app)

    def calculate_internal_divider_cell_info(self, params=None):
        return _impl_calculate_internal_divider_cell_info(self.app, params)

    def format_internal_divider_cell_info(self, info):
        return _impl_format_internal_divider_cell_info(self.app, info)

    def update_internal_divider_cell_info_label(self, params=None):
        return _impl_update_internal_divider_cell_info_label(self.app, params)

    def show_internal_divider_cell_info(self):
        return _impl_show_internal_divider_cell_info(self.app)
