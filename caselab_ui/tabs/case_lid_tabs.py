"""Konstruktory zakładek Obudowa, Pokrywka i TFT.

Moduł zawiera wyłącznie tworzenie kontrolek. Logika operacji, callbacki,
stan projektu i generator SCAD pozostają w dotychczasowych warstwach.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import tkinter as tk
from tkinter import ttk, messagebox

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
block_reasons = _domain_symbol("caselab_geometry.cantilever_snap_planner", "block_reasons")
plan = _domain_symbol("caselab_geometry.cantilever_snap_planner", "plan")
from caselab_ui.wizards.wizard2_preset_library import display_geometry, display_preset_names


def resolve_tft_left_panel_layout(width):
    """Return responsive TFT layout metrics for the current left-panel width."""
    try:
        width = max(1, int(width))
    except Exception:
        width = 460
    return {
        "compact": width < 460,
        "wrap_main": max(180, width - 30),
        "wrap_nested": max(170, width - 42),
    }




# R9.2B3 — jawna rola słupków BODY względem otworów LID.
def _r9_2b3_body_lid_link_enabled(app):
    try:
        return bool(app.body_lid_mount_link_var.get())
    except Exception:
        return False


def _r9_2b3_auto_height_enabled(app):
    try:
        return bool(app.body_lid_mount_auto_height_var.get())
    except Exception:
        return False


def _r9_2b3_effective_body_post_positions(app):
    """Zwraca faktyczne XY słupków BODY, także w trybie auto narożniki."""
    manual = False
    try:
        manual = str(app.post_position_mode.get()).strip().lower() == "ręczne xy"
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if manual:
        return {
            cid: (app.get_entry_float(f"post_{cid}_x", 0.0), app.get_entry_float(f"post_{cid}_y", 0.0))
            for cid in ("fl", "fr", "bl", "br")
        }

    cw = app.get_entry_float("case_w", 80.0)
    cl = app.get_entry_float("case_l", 120.0)
    off = app.get_entry_float("post_offset", 9.0)
    x = max(cw / 2.0 - off, 0.0)
    y = max(cl / 2.0 - off, 0.0)
    return {
        "fl": (-x, -y), "fr": (x, -y),
        "bl": (-x, y),  "br": (x, y),
    }


def _r9_2b3_sync_lid_holes_from_body(app):
    """BODY jest źródłem: otwory LID trafiają osiowo w słupki BODY."""
    positions = _r9_2b3_effective_body_post_positions(app)
    for cid, (x, y) in positions.items():
        app.set_entry_value(f"lid_hole_{cid}_x", x)
        app.set_entry_value(f"lid_hole_{cid}_y", y)
    try:
        app.lid_mount_holes_var.set(1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return positions


def _r9_2b3_sync_body_posts_from_lid_holes(app):
    """LID jest źródłem: słupki BODY przechodzą na ręczne XY i trafiają pod otwory."""
    try:
        app.post_position_mode.set("ręczne XY")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    positions = {}
    for cid in ("fl", "fr", "bl", "br"):
        x = app.get_entry_float(f"lid_hole_{cid}_x", 0.0)
        y = app.get_entry_float(f"lid_hole_{cid}_y", 0.0)
        app.set_entry_value(f"post_{cid}_x", x)
        app.set_entry_value(f"post_{cid}_y", y)
        positions[cid] = (x, y)
    try:
        app.body_posts_var.set(1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return positions


def _r9_2b3_apply_body_post_auto_height(app):
    """Opcjonalnie doprowadza słupki BODY do spodu zamkniętej pokrywki."""
    if not (_r9_2b3_body_lid_link_enabled(app) and _r9_2b3_auto_height_enabled(app)):
        return False
    try:
        case_h = app.get_entry_float("case_h", 35.0)
        bottom = app.get_entry_float("bottom", 2.4)
        # 0.15 mm zapobiega nadmiernemu podparciu LID przy tolerancjach FDM.
        height = max(0.5, case_h - bottom - 0.15)
        app.set_entry_value("body_post_h", round(height, 3))
        return True
    except Exception:
        return False


# R9.2B4 — dwa różne systemy mocowania nie mogą być aktywne równocześnie.
# 1) BODY↔LID: śruba przechodzi przez otwór w LID i trafia w słupek BODY.
# 2) Słupki LID: osobne słupki są częścią pokrywki i mają własne XY.
# W trybie 1 słupki od spodu LID są zbędne i wizualnie tworzą drugi,
# przesunięty komplet okręgów, co wygląda jak błąd osiowania.
def _r9_2b4_enforce_mount_scheme_exclusivity(app, *, prefer="body_lid"):
    try:
        link_on = bool(app.body_lid_mount_link_var.get())
    except Exception:
        link_on = False
    try:
        lid_posts_on = bool(app.lid_posts_var.get())
    except Exception:
        lid_posts_on = False

    if not (link_on and lid_posts_on):
        return False

    if prefer == "lid_posts":
        # Użytkownik właśnie wybrał słupki LID: traktujemy je jako alternatywny
        # system mocowania i odpinamy BODY↔LID, nie kasując słupków BODY.
        try:
            app.body_lid_mount_link_var.set(0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    else:
        # Użytkownik właśnie wybrał połączenie BODY↔LID: otwory LID mają trafiać
        # wyłącznie w słupki BODY, więc wyłączamy niezależne słupki LID.
        try:
            app.lid_posts_var.set(0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def _r9_2b3_schedule(app):
    _r9_2b3_apply_body_post_auto_height(app)
    try:
        app.schedule_preview_update()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _r9_2b3_on_link_changed(app):
    """Włącza/wyłącza powiązanie. Istniejące słupki BODY mają pierwszeństwo."""
    if not _r9_2b3_body_lid_link_enabled(app):
        _r9_2b3_schedule(app)
        return

    # R9.2B4: połączenie śrubowe LID→BODY jest alternatywą dla słupków
    # montażowych od spodu LID. Nie pokazujemy dwóch konkurencyjnych kompletów.
    _r9_2b4_enforce_mount_scheme_exclusivity(app, prefer="body_lid")
    try:
        body_on = bool(app.body_posts_var.get())
    except Exception:
        body_on = False
    try:
        holes_on = bool(app.lid_mount_holes_var.get())
    except Exception:
        holes_on = False

    if body_on:
        # Słupki już istnieją (np. pod PCB) — nie ruszamy ich, tylko ustawiamy LID.
        _r9_2b3_sync_lid_holes_from_body(app)
    elif holes_on:
        # Otwory LID powstały pierwsze — tworzymy słupki dokładnie pod nimi.
        _r9_2b3_sync_body_posts_from_lid_holes(app)
    else:
        # Nowy układ: zachowujemy domyślne słupki BODY jako źródło.
        try:
            app.body_posts_var.set(1)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        _r9_2b3_sync_lid_holes_from_body(app)
    _r9_2b3_schedule(app)


def _r9_2b3_on_body_posts_changed(app):
    if _r9_2b3_body_lid_link_enabled(app):
        try:
            body_on = bool(app.body_posts_var.get())
            holes_on = bool(app.lid_mount_holes_var.get())
        except Exception:
            body_on = holes_on = False
        if body_on and holes_on:
            # Jeżeli otwory były już włączone, nowo włączone BODY dziedziczy ich XY.
            _r9_2b3_sync_body_posts_from_lid_holes(app)
        elif body_on:
            _r9_2b3_sync_lid_holes_from_body(app)
    _r9_2b3_schedule(app)


def _r9_2b3_on_lid_holes_changed(app):
    if _r9_2b3_body_lid_link_enabled(app):
        try:
            holes_on = bool(app.lid_mount_holes_var.get())
            body_on = bool(app.body_posts_var.get())
        except Exception:
            holes_on = body_on = False
        if holes_on and body_on:
            # Słupki BODY istnieją — są źródłem dla nowo włączonych otworów LID.
            _r9_2b3_sync_lid_holes_from_body(app)
        elif holes_on:
            _r9_2b3_sync_body_posts_from_lid_holes(app)
    _r9_2b3_schedule(app)

def _w1746b_float_entry(app, key, default=0.0):
    try:
        return float(str(app.entries[key].get()).replace(",", ".").strip())
    except Exception:
        return float(default)


def _w1746b_set_entry(app, key, value):
    """Wpis programowy do Entry także wtedy, gdy pole jest chwilowo zablokowane.

    Z96: pola dokładnego Z46 są celowo ``disabled`` dla użytkownika, ale
    migracja projektu nadal musi móc wpisać do nich kanoniczne wartości.
    Zachowujemy pierwotny stan widżetu i natychmiast go przywracamy.
    """
    if key not in getattr(app, "entries", {}):
        return
    entry = app.entries[key]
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
        app.set_entry_value(key, round(float(value), 3))
    except Exception:
        try:
            entry.delete(0, "end")
            entry.insert(0, str(round(float(value), 3)))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    finally:
        if old_state in ("disabled", "readonly"):
            try:
                entry.configure(state=old_state)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


# R9.3B — spójność wymiarowa ruchomego TFT.  Kieszeń pozycji 0° jest częścią
# tego samego zespołu mechanicznego, więc po zmianie gabarytu modułu musi
# zachować dotychczasowy zapas materiału i nadal mieścić fizyczny moduł.
def _r9_3b_receiver_outer_size(
    *,
    window_w, window_h, pocket_w, pocket_h,
    previous_window_w, previous_window_h, previous_pocket_w, previous_pocket_h,
    previous_receiver_w, previous_receiver_h, receiver_wall,
    case_w, case_l, center_x, center_y,
    wall_front=2.0, wall_back=2.0, wall_left=2.0, wall_right=2.0,
    lid_gap=0.30, lid_rim_wall=1.60,
):
    """Zwróć bezpieczne W/H kuwety 0° po zmianie rozmiaru TFT.

    Zachowujemy istniejący zapas ``receiver - module`` zamiast narzucać
    arbitralny nowy wymiar.  Minimalny zapas odpowiada kontraktowi dokładnej
    geometrii: 0.4 mm luzu na stronę plus dwie ścianki kuwety.
    """
    def _f(value, default=0.0):
        try:
            return float(value)
        except Exception:
            return float(default)

    window_w = max(_f(window_w), 0.1)
    window_h = max(_f(window_h), 0.1)
    pocket_w = max(_f(pocket_w), window_w)
    pocket_h = max(_f(pocket_h), window_h)
    prev_window_w = max(_f(previous_window_w, window_w), 0.1)
    prev_window_h = max(_f(previous_window_h, window_h), 0.1)
    prev_pocket_w = max(_f(previous_pocket_w, pocket_w), prev_window_w)
    prev_pocket_h = max(_f(previous_pocket_h, pocket_h), prev_window_h)
    wall = max(_f(receiver_wall, 1.6), 0.4)

    module_w = max(window_w, pocket_w)
    module_h = max(window_h, pocket_h)
    prev_module_w = max(prev_window_w, prev_pocket_w)
    prev_module_h = max(prev_window_h, prev_pocket_h)

    minimum_extra = 2.0 * wall + 0.8
    preserved_extra_w = max(_f(previous_receiver_w, module_w + minimum_extra) - prev_module_w, minimum_extra)
    preserved_extra_h = max(_f(previous_receiver_h, module_h + minimum_extra) - prev_module_h, minimum_extra)

    target_w = max(module_w + preserved_extra_w, module_w + minimum_extra)
    target_h = max(module_h + preserved_extra_h, module_h + minimum_extra)

    # Ten sam bezpieczny margines co w exact tilting_display_assembly.py.
    case_w = max(_f(case_w, target_w), 1.0)
    case_l = max(_f(case_l, target_h), 1.0)
    case_wall_max = max(
        _f(wall_front, 2.0), _f(wall_back, 2.0),
        _f(wall_left, 2.0), _f(wall_right, 2.0), 1.0,
    )
    safe_margin = case_wall_max + max(_f(lid_gap, 0.30), 0.0) + max(_f(lid_rim_wall, 1.60), 0.4) + 0.90
    min_w = module_w + minimum_extra
    min_h = module_h + minimum_extra
    max_w = max(case_w - 2.0 * (safe_margin + abs(_f(center_x))), min_w)
    max_h = max(case_l - 2.0 * (safe_margin + abs(_f(center_y))), min_h)

    return round(min(max(target_w, min_w), max_w), 3), round(min(max(target_h, min_h), max_h), 3)


def _r9_3b_anchor_updates(before, new_x, new_y, *, moving=False):
    """Policz wtórne X/Y po ręcznej zmianie głównego anchoru TFT.

    Funkcja nie narzuca wspólnego środka: zachowuje wszystkie istniejące
    offsety ramki, słupków i bezela.  Dla ruchomego TFT obejmuje także
    fizyczną kieszeń odbiorczą pozycji 0°.
    """
    before = dict(before or {})
    try:
        old_x = float(before.get("lid_display_x", new_x))
        old_y = float(before.get("lid_display_y", new_y))
        new_x = float(new_x)
        new_y = float(new_y)
    except Exception:
        return {}
    dx = new_x - old_x
    dy = new_y - old_y
    if abs(dx) <= 1e-12 and abs(dy) <= 1e-12:
        return {}

    updates = {}
    for x_key, y_key in (
        ("lid_display_frame_x", "lid_display_frame_y"),
        ("lid_display_posts_x", "lid_display_posts_y"),
        ("lid_display_bezel_x", "lid_display_bezel_y"),
    ):
        if x_key in before:
            updates[x_key] = round(float(before[x_key]) + dx, 3)
        if y_key in before:
            updates[y_key] = round(float(before[y_key]) + dy, 3)
    if moving:
        if "lid_inside_tft_zero_x" in before:
            updates["lid_inside_tft_zero_x"] = round(float(before["lid_inside_tft_zero_x"]) + dx, 3)
        if "lid_inside_tft_zero_y" in before:
            updates["lid_inside_tft_zero_y"] = round(float(before["lid_inside_tft_zero_y"]) + dy, 3)
    return updates


def _w1746b1_params_snapshot(app):
    """Zbiera pełną migawkę projektu do planera, bez ręcznego duplikowania parametrów."""
    try:
        params = app.get_project_params_snapshot()
        if isinstance(params, dict) and params:
            return dict(params)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # Awaryjnie najważniejsze parametry z pól UI.
    keys = [
        "case_w", "case_l", "case_h", "wall_front", "wall_back", "wall_left", "wall_right",
        "bottom", "corner_r", "shell_split_z", "shell_upper_top_th", "shell_cantilever_outward", "shell_cantilever_old_body_compat", "shell_cantilever_w",
        "shell_cantilever_t", "shell_cantilever_len", "shell_cantilever_anchor", "shell_cantilever_keepout",
        "shell_cantilever_pcb_clearance",
        "pcb_board_x", "pcb_board_y", "pcb_board_z", "pcb_board_w", "pcb_board_l", "pcb_board_th",
        "pcb_components_bottom_h", "pcb_components_top_h", "body_post_d", "body_post_h",
        "post_fl_x", "post_fl_y", "post_fr_x", "post_fr_y", "post_bl_x", "post_bl_y", "post_br_x", "post_br_y",
    ]
    params = {key: _w1746b_float_entry(app, key, 0.0) for key in keys if key in getattr(app, "entries", {})}
    params["holes"] = list(getattr(app, "holes", []) or [])
    params["pcb_board_enabled"] = bool(getattr(getattr(app, "pcb_board_enabled_var", None), "get", lambda: False)())
    for post in ("fl", "fr", "bl", "br"):
        var = getattr(app, f"post_enabled_{post}_var", None)
        params[f"post_enabled_{post}"] = bool(var.get()) if var is not None else True
    return params


def _w1746b1_set_enabled(app, key, enabled):
    _w1746b_set_entry(app, key, 1 if enabled else 0)


def auto_place_cantilever_snaps(app):
    """W1746B1: skanuje LEFT/RIGHT i ustawia zatrzaski wyłącznie w wolnych strefach."""
    params = _w1746b1_params_snapshot(app)
    holes = list(params.get("holes") or getattr(app, "holes", []) or [])
    result = plan(params, holes, count_per_side=2, step=0.5)
    summary = []
    for side in ("left", "right"):
        positions = list(result.get(side, {}).get("positions") or [])[:2]
        for idx in (1, 2):
            enabled = idx <= len(positions)
            _w1746b1_set_enabled(app, f"shell_cantilever_{side}_{idx}_enabled", enabled)
            if enabled:
                _w1746b_set_entry(app, f"shell_cantilever_{side}_y{idx}", positions[idx - 1])
        summary.append(f"{side.upper()}: {len(positions)}/2")

    text = "SMART auto: " + " | ".join(summary)
    if hasattr(app, "shell_cantilever_auto_status_var"):
        try:
            app.shell_cantilever_auto_status_var.set(text)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        app.schedule_preview_update()
    except Exception:
        try:
            app.draw_preview()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    missing = [side.upper() for side in ("left", "right") if len(result.get(side, {}).get("positions") or []) < 2]
    if missing:
        messagebox.showwarning(
            "Zatrzaski BODY/LID — SMART auto",
            text + "\n\nNie znaleziono dwóch bezkolizyjnych miejsc na: " + ", ".join(missing) +
            ".\nProgram wyłączył brakujące zatrzaski zamiast ustawiać je w kolizji. "
            "B3 ugina języczek LID na zewnątrz, więc PCB i wewnętrzne słupki nie blokują SMART auto. Jeśli nadal brakuje miejsca, zwykle blokuje je rzeczywisty otwór/element ściany albo strefa narożnika.",
        )
    else:
        messagebox.showinfo(
            "Zatrzaski BODY/LID — SMART auto",
            text + "\n\nCztery zatrzaski ustawiono w wolnych strefach LEFT/RIGHT. "
            "Zielone pasma w pełnym rzucie LEFT/RIGHT pokazują miejsca dopuszczalne, czerwone — strefy zablokowane.",
        )





def apply_workhorse_rigid_tongue_profile(app):
    """W1746B3Z1: robocze zamknięcie ABS na asymetrycznym progu sawtooth z prawdziwym dopasowaniem gniazda.

    Nie ma cienkich języczków ani sprężystych belek. Cztery progi 8 mm są
    integralną częścią pióra BODY. Przekrój ma długą rampę do zakładania LID,
    prawdziwą poziomą półkę ryglującą i krótkie czoło. Gniazdo LID jest
    wyliczane z tego samego profilu bazowego, z kontrolowanym luzem i depth.

    Profil tworzy parę BODY+LID i pozostaje ciasny dla ABS.
    """
    values = {
        # Ciasne prowadzenie; 0.18 mm łącznie = 0.09 mm na stronę.
        # Pióro 1.0 mm zostawia miejsce na wyraźny próg bez nadmiernego
        # pocieniania zewnętrznej skóry LID.
        "shell_joint_enabled": 1,
        "shell_joint_h": 2.0,
        "shell_joint_th": 1.0,
        "shell_joint_clearance": 0.18,
        # W1746B3X: parametry po fizycznym teście B3W. Szerszy próg 8 mm
        # i większe wysunięcie; głębokość gniazda jest już niezależna od luzu X/Y.
        "shell_snap_enabled": 1,
        "shell_snap_ridge_enabled": 1,
        "shell_snap_d": 8.0,
        "shell_snap_projection": 0.50,
        "shell_snap_clearance": 0.08,
        "shell_snap_socket_depth": 0.65,
        # W1746B3Y: dla LID większego o ok. 0.20 mm łącznie przesuwamy
        # każde gniazdo o 0.10 mm do środka, bez ruszania progów BODY.
        "shell_snap_socket_inset": 0.10,
        "shell_snap_lr": 1,
        "shell_snap_fb": 0,
        # żadnych nacięć, haków ani sprężystych ramion
        "shell_cantilever_enabled": 0,
        "shell_cantilever_outward": 0,
        "shell_cantilever_old_body_compat": 0,
        # ciasne obejście pseudo-panelu
        "panel_fake_lid_clearance": 0.08,
    }
    for key, value in values.items():
        _w1746b_set_entry(app, key, value)
    try:
        app.schedule_preview_update()
    except Exception:
        try:
            app.draw_preview()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(app, "shell_cantilever_auto_status_var"):
        try:
            app.shell_cantilever_auto_status_var.set(
                "B3Z1 ROBOCZY ABS — SAWTOOTH FIT: joint 0.18 mm | 4 progi 8.0 mm / wys. 0.50 / luz X/Y 0.08 / gniazdo 0.55 / korekta 0.10 | true-profile socket fit | cantilever OFF"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def apply_durable_click_profile(app):
    """W1746B3P: profil po fizycznym teście pęknięcia i słabego kliknięcia."""
    values = {
        "shell_cantilever_old_body_compat": 0,
        "shell_cantilever_w": 6.5,
        "shell_cantilever_t": 1.2,
        "shell_cantilever_len": 13.0,
        "shell_cantilever_hook": 0.8,
        "shell_cantilever_hook_h": 1.25,
        "shell_cantilever_clearance": 0.18,
        "shell_cantilever_anchor": 2.1,
    }
    for key, value in values.items():
        _w1746b_set_entry(app, key, value)
    try:
        app.schedule_preview_update()
    except Exception:
        try:
            app.draw_preview()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(app, "shell_cantilever_auto_status_var"):
        try:
            app.shell_cantilever_auto_status_var.set(
                "Profil TRWAŁY CLICK: 6.5 × 1.2 × 13 mm | hak 0.8 | luz 0.18 | nasada 2.1"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def apply_durable_b3k_body_profile(app):
    """W1746B3P: wzmocniony LID zgodny z BODY wydrukowanym z projektu B3K.

    Zachowuje interfejs zapisany w TEST2/B3K: szerokość 6.0, hak 0.8,
    wysokość haka 1.2, luz 0.25 i zachodzenie 2.0. Zwiększa wyłącznie
    długość strefy sprężystej do 13 mm i korzysta z bezpiecznego taperu B3N.
    Pozycje czterech zatrzasków nie są zmieniane.
    """
    values = {
        "shell_cantilever_old_body_compat": 1,
        "shell_cantilever_w": 6.0,
        "shell_cantilever_t": 1.2,
        "shell_cantilever_len": 13.0,
        "shell_cantilever_hook": 0.8,
        "shell_cantilever_hook_h": 1.2,
        "shell_cantilever_clearance": 0.25,
        "shell_cantilever_anchor": 2.0,
    }
    for key, value in values.items():
        _w1746b_set_entry(app, key, value)
    try:
        app.schedule_preview_update()
    except Exception:
        try:
            app.draw_preview()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(app, "shell_cantilever_auto_status_var"):
        try:
            app.shell_cantilever_auto_status_var.set(
                "TRWAŁY — BODY B3K: pozycje bez zmian | interfejs 6.0 / hak 0.8 / luz 0.25 | LID flex 13 mm + taper"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def apply_durable_old_body_profile(app):
    """W1746B3P: mocniejsza nasada LID z zachowaniem odbiornika starego BODY B3G.

    Nie zmienia położeń Y ani aktywności 4 zatrzasków. Wymiary części współpracującej
    z BODY pozostają zgodne z fizycznym TEST2: 6.0 / 1.2 / hak 0.7 / h 1.2 /
    luz 0.25 / zachodzenie 2.0. Wydłużamy wyłącznie strefę pracy LID do 13 mm;
    taper nasady B3N działa niezależnie od profilu.
    """
    values = {
        "shell_cantilever_old_body_compat": 1,
        "shell_cantilever_w": 6.0,
        "shell_cantilever_t": 1.2,
        "shell_cantilever_len": 13.0,
        "shell_cantilever_hook": 0.7,
        "shell_cantilever_hook_h": 1.2,
        "shell_cantilever_clearance": 0.25,
        "shell_cantilever_anchor": 2.0,
    }
    for key, value in values.items():
        _w1746b_set_entry(app, key, value)
    try:
        app.schedule_preview_update()
    except Exception:
        try:
            app.draw_preview()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(app, "shell_cantilever_auto_status_var"):
        try:
            app.shell_cantilever_auto_status_var.set(
                "TRWAŁY — STARY BODY: pozycje bez zmian | interfejs B3G 6.0 / hak 0.7 / luz 0.25 | LID flex 13 mm + taper"
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _w1746b_cantilever_collisions(app):
    """Zwraca listę czytelnych kolizji aktywnych zatrzasków z rzeczywistym projektem."""
    params = _w1746b1_params_snapshot(app)
    holes = list(params.get("holes") or getattr(app, "holes", []) or [])
    issues = []
    for side in ("left", "right"):
        for idx in (1, 2):
            en_key = f"shell_cantilever_{side}_{idx}_enabled"
            enabled = _w1746b_float_entry(app, en_key, 1.0) > 0
            if not enabled:
                continue
            y = _w1746b_float_entry(app, f"shell_cantilever_{side}_y{idx}", -20 if idx == 1 else 20)
            for reason in block_reasons(params, holes, side, y):
                issues.append(f"{side.upper()} {idx}: {reason}")
    return issues


def show_cantilever_collision_check(app):
    active = sum(_w1746b_float_entry(app, f"shell_cantilever_{side}_{idx}_enabled", 1.0) > 0 for side in ("left", "right") for idx in (1, 2))
    if active == 0:
        messagebox.showinfo(
            "Zatrzaski BODY/LID — kontrola",
            "Brak aktywnych zatrzasków. SMART auto wyłączył pozycje, których nie mógł bezpiecznie ustawić. W B3 PCB nie jest przeszkodą — sprawdź otwory/elementy ścian LEFT/RIGHT i margines narożników.",
        )
        return
    issues = _w1746b_cantilever_collisions(app)
    if issues:
        messagebox.showwarning(
            "Zatrzaski BODY/LID — kolizje",
            "Wykryto potencjalne kolizje:\n\n" + "\n".join(f"• {x}" for x in issues[:16]) +
            ("\n\n… i kolejne." if len(issues) > 16 else "") +
            "\n\nUżyj „SMART rozmieść 4”, aby program przeskanował LEFT/RIGHT i znalazł wolne miejsca. "
            "Jeśli na ścianie nie ma miejsca, brakujący zatrzask zostanie bezpiecznie wyłączony.",
        )
    else:
        messagebox.showinfo(
            "Zatrzaski BODY/LID — kontrola",
            "Nie wykryto kolizji aktywnych zatrzasków LEFT/RIGHT. W trybie B3 języczki pracują na zewnątrz ściany i nie zajmują przestrzeni PCB.",
        )

def build_case_tab(app):
    """Buduje zakładkę wydzieloną z CaseLabApp bez przenoszenia callbacków."""
    self = app
    quick_top = self.blue_label_frame(self.tab_case, text="Szybkie narzędzia obudowy", padding=8)
    quick_top.pack(anchor="nw", fill="x", pady=(0, 8))
    try:
        for c in range(8):
            quick_top.columnconfigure(c, weight=0)
        quick_top.columnconfigure(8, weight=1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    ttk.Label(
        quick_top,
        text="Najważniejsze ustawienia obudowy\nWybierz rozmiar startowy albo wpisz własne wymiary.",
        foreground="#404040",
        anchor="w",
    ).grid(row=0, column=0, columnspan=9, sticky="ew", padx=3, pady=(0, 6))

    ttk.Label(quick_top, text="Rozmiar startowy:").grid(row=1, column=0, sticky="w", padx=(3, 8), pady=2)
    ttk.Button(quick_top, text="Mała", width=8, command=lambda: self.apply_case_size_preset("small")).grid(row=1, column=1, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="Średnia", width=8, command=lambda: self.apply_case_size_preset("medium")).grid(row=1, column=2, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="TM5400", width=8, command=lambda: self.apply_case_size_preset("tm5400")).grid(row=1, column=3, sticky="w", padx=(0, 4), pady=2)

    ttk.Label(quick_top, text="Wszystkie ściany:").grid(row=2, column=0, sticky="w", padx=(3, 8), pady=2)
    ttk.Button(quick_top, text="2,0 mm", width=8, command=lambda: self.set_all_walls("2.0")).grid(row=2, column=1, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="2,4 mm", width=8, command=lambda: self.set_all_walls("2.4")).grid(row=2, column=2, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="3,0 mm", width=8, command=lambda: self.set_all_walls("3.0")).grid(row=2, column=3, sticky="w", padx=(0, 4), pady=2)

    ttk.Label(quick_top, text="Kopiuj grubość:").grid(row=3, column=0, sticky="w", padx=(3, 8), pady=2)
    ttk.Button(quick_top, text="Przód → tył", width=11, command=self.copy_front_wall_to_back).grid(row=3, column=1, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="Lewa → prawa", width=11, command=self.copy_left_wall_to_right).grid(row=3, column=2, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="Sprawdź wymiary", width=14, command=self.show_case_dimension_check).grid(row=3, column=3, sticky="w", padx=(0, 4), pady=2)

    ttk.Label(quick_top, text="Szybkie narożniki:").grid(row=4, column=0, sticky="w", padx=(3, 8), pady=2)
    ttk.Button(quick_top, text="Ostre", width=7, command=lambda: self.set_corner_quick("sharp", 0)).grid(row=4, column=1, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="R = 3 mm", width=9, command=lambda: self.set_corner_quick("round", 3)).grid(row=4, column=2, sticky="w", padx=(0, 4), pady=2)
    ttk.Button(quick_top, text="R = 5 mm", width=9, command=lambda: self.set_corner_quick("round", 5)).grid(row=4, column=3, sticky="w", padx=(0, 4), pady=2)

    frame = self.blue_label_frame(self.tab_case, text="Wymiary i konstrukcja", padding=8)
    frame.pack(anchor="nw", fill="x")

    frame.columnconfigure(0, weight=1, minsize=345)
    frame.columnconfigure(1, weight=0, minsize=72)
    frame.columnconfigure(2, weight=0, minsize=40)
    frame.columnconfigure(3, weight=1)

    # FIX238F: Wymiary podstawowe podzielone na czytelne bloki robocze.
    ttk.Label(
        frame,
        text="1. Kształt, konstrukcja i wymiary zewnętrzne",
        foreground="#1f4e79",
        anchor="w"
    ).grid(row=0, column=0, columnspan=4, sticky="ew", padx=3, pady=(0, 5))

    ttk.Label(frame, text="Kształt obudowy", anchor="w", justify="left", wraplength=255).grid(row=1, column=0, sticky="w", padx=(3, 6), pady=3)
    self.case_shape = ttk.Combobox(
        frame,
        values=["prostokątna", "okrągła"],
        width=14,
        state="readonly"
    )
    self.case_shape.grid(row=1, column=1, sticky="w", padx=(0, 3), pady=3)
    # FIX278W1740X: centralne wiązanie w _bind_live_preview.
    self.attach_field_tooltip(
        self.case_shape,
        "Najpierw wybierz kształt bryły. Prostokąt obsługuje panele i wszystkie tryby konstrukcji; tryb okrągły ma osobną geometrię."
    )

    # FIX266C: wybór konstrukcji znajduje się bezpośrednio po kształcie,
    # zanim użytkownik zacznie podawać wymiary zależne od sposobu podziału.
    construction_label = ttk.Label(frame, text="Sposób budowy obudowy", anchor="w", justify="left", wraplength=255)
    construction_label.grid(row=2, column=0, sticky="w", padx=(3, 6), pady=3)
    self.shell_construction_mode_var = tk.StringVar(value="klasyczna BODY + LID")
    self.shell_construction_mode = ttk.Combobox(
        frame,
        textvariable=self.shell_construction_mode_var,
        values=["klasyczna BODY + LID", "2 połówki poziome"],
        width=14,
        state="readonly"
    )
    self.shell_construction_mode_var.trace_add(
        "write", lambda *_args: self.after_idle(self.on_shell_construction_mode_changed)
    )
    self.shell_construction_mode.grid(row=2, column=1, sticky="w", padx=(0, 3), pady=3)
    self.shell_construction_mode.bind("<<ComboboxSelected>>", self.on_shell_construction_mode_changed)
    self.attach_field_tooltip(
        construction_label,
        "Wybierz układ części: klasyczny korpus BODY z pokrywką LID albo dwie poziome połówki rozdzielone na wybranej wysokości."
    )
    self.attach_field_tooltip(
        self.shell_construction_mode,
        "Klasyczna BODY + LID tworzy korpus i osobną pokrywkę. Tryb „2 połówki poziome” dzieli całą wysokość obudowy: BODY jest dołem, a LID górą. Nazwy half_lower i half_upper są tylko dodatkowymi trybami eksportu."
    )

    self._add_case_entry(frame, 3, "Szerokość zewnętrzna (X)", "case_w")
    self._add_case_entry(frame, 4, "Długość zewnętrzna (Y)", "case_l")
    self._add_case_entry(frame, 5, "Wysokość całkowita (Z)", "case_h")

    self.case_dimension_summary_var = tk.StringVar(value="Wewnętrzne: —")
    ttk.Label(
        frame,
        textvariable=self.case_dimension_summary_var,
        foreground="#404040",
        anchor="w"
    ).grid(row=6, column=0, columnspan=4, sticky="ew", padx=3, pady=(6, 2))

    ttk.Separator(frame, orient="horizontal").grid(row=7, column=0, columnspan=3, sticky="ew", pady=8)
    ttk.Label(
        frame,
        text="2. Grubości ścian i powierzchni",
        foreground="#1f4e79",
        anchor="w"
    ).grid(row=8, column=0, columnspan=4, sticky="ew", padx=3, pady=(0, 5))

    self._add_case_entry(frame, 9, "Ściana przednia (FRONT)", "wall_front")
    self._add_case_entry(frame, 10, "Ściana tylna (BACK)", "wall_back")
    self._add_case_entry(frame, 11, "Ściana lewa (LEFT)", "wall_left")
    self._add_case_entry(frame, 12, "Ściana prawa (RIGHT)", "wall_right")
    self._add_case_entry(frame, 13, "Grubość dna", "bottom")
    self._add_case_entry(frame, 14, "Pokrywa / dach górnej części", "lid_th")

    ttk.Separator(frame, orient="horizontal").grid(row=15, column=0, columnspan=3, sticky="ew", pady=8)
    ttk.Label(
        frame,
        text="3. Narożniki, tolerancja i materiał",
        foreground="#1f4e79",
        anchor="w"
    ).grid(row=16, column=0, columnspan=4, sticky="ew", padx=3, pady=(0, 5))

    ttk.Label(frame, text="Styl narożników", anchor="w", justify="left", wraplength=255).grid(row=17, column=0, sticky="w", padx=(3, 6), pady=3)
    self.corner_style = ttk.Combobox(frame, values=["round", "chamfer", "sharp"], width=12, state="readonly")
    self.corner_style.grid(row=17, column=1, sticky="w", padx=(0, 3), pady=3)

    # W1746B3Z1A11: opisy pomocnicze nie są już wciskane w wąską prawą
    # kolumnę. Pełny tekst ma własny wiersz pod polem, dzięki czemu pozostaje
    # czytelny przy standardowej szerokości panelu i nie zmienia szerokości pól.
    ttk.Label(
        frame,
        text="round = zaokrąglone   •   chamfer = ścięte   •   sharp = ostre",
        foreground="#666666",
        anchor="w",
        justify="left",
        wraplength=450,
    ).grid(row=18, column=0, columnspan=4, sticky="ew", padx=(3, 3), pady=(0, 3))

    self._add_case_entry(frame, 19, "Promień lub wielkość skosu", "corner_r")
    self._add_case_entry(frame, 20, "Dodatkowy luz otworów", "clearance")

    material_label = ttk.Label(frame, text="Materiał obudowy", anchor="w", justify="left", wraplength=345)
    material_label.grid(row=21, column=0, sticky="w", padx=(3, 6), pady=3)
    self.material_var = tk.StringVar(value="PLA")
    self.material = ttk.Combobox(
        frame,
        textvariable=self.material_var,
        values=["PLA", "PETG", "ABS", "ASA", "TPU", "Inny"],
        width=12,
        state="readonly",
    )
    self.material.grid(row=21, column=1, sticky="w", padx=(0, 3), pady=3)
    ttk.Label(
        frame,
        text="Materiał jest używany przez Audyt oraz SMART/FAST do doboru zaleceń i tolerancji. Sam wybór materiału nie zmienia geometrii.",
        foreground="#666666",
        anchor="w",
        justify="left",
        wraplength=450,
    ).grid(row=22, column=0, columnspan=4, sticky="ew", padx=(3, 3), pady=(0, 3))
    self.entries["material"] = self.material
    self.material.bind("<<ComboboxSelected>>", self.schedule_preview_update)
    self.attach_field_tooltip(material_label, "Materiał używany przez audyt oraz SMART/FAST do doboru luzów i minimalnych grubości. Sam wybór materiału nie zmienia geometrii, dopóki nie uruchomisz automatu.")
    self.attach_field_tooltip(self.material, "PLA: mały skurcz i sztywność; PETG: większa ciągliwość i zwykle większy luz; ABS/ASA: skurcz, zalecana komora; TPU: materiał elastyczny.")
    try:
        self.register_setting_search_item("material", "Materiał obudowy", self.material)
        self.register_setting_search_item("material", "Materiał obudowy", material_label)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Parametry używane wyłącznie w trybie dwóch poziomych połówek.
    halves_frame = self.blue_label_frame(self.tab_case, text="Połączenie dwóch poziomych połówek — NIEAKTYWNE", padding=8)
    self.halves_frame = halves_frame
    halves_frame.pack(anchor="nw", fill="x", pady=(8, 0))
    halves_frame.columnconfigure(0, weight=1, minsize=345)
    halves_frame.columnconfigure(1, weight=0, minsize=150)
    halves_frame.columnconfigure(2, weight=0, minsize=40)
    halves_frame.columnconfigure(3, weight=1)

    self.shell_construction_status_var = tk.StringVar(value="Tryb klasyczny jest aktywny. Poniższe parametry nie wpływają na model.")
    self.shell_construction_status_label = ttk.Label(
        halves_frame,
        textvariable=self.shell_construction_status_var,
        foreground="#8a5a00",
        font=("Segoe UI", 9, "bold"),
        wraplength=440,
        justify="left",
    )
    self.shell_construction_status_label.grid(row=0, column=0, columnspan=4, sticky="w", padx=3, pady=(0, 7))

    self._add_case_entry(halves_frame, 1, "Wysokość dolnej połówki BODY", "shell_split_z")
    self._add_case_entry(halves_frame, 2, "Wysokość górnej połówki LID", "shell_upper_h")
    self._add_case_entry(halves_frame, 3, "Grubość dachu górnej połówki", "shell_upper_top_th")

    ttk.Separator(halves_frame, orient="horizontal").grid(row=5, column=0, columnspan=4, sticky="ew", pady=8)
    ttk.Label(halves_frame, text="Łączenie połówek — pióro i rowek", foreground="#1f4e79", font=("Segoe UI", 9, "bold")).grid(
        row=6, column=0, columnspan=4, sticky="w", padx=3, pady=(0, 4)
    )
    self._add_case_entry(halves_frame, 7, "Połączenie pióro–rowek (0/1)", "shell_joint_enabled")
    self._add_case_entry(halves_frame, 8, "Wysokość pióra i rowka", "shell_joint_h")
    self._add_case_entry(halves_frame, 9, "Grubość pióra", "shell_joint_th")
    self._add_case_entry(halves_frame, 10, "Łączny luz pióro–rowek X/Y", "shell_joint_clearance")
    ttk.Label(
        halves_frame,
        text=("Pióro znajduje się na dolnej połówce, a dopasowany rowek w górnej. "
              "Wartości startowe dla PETG/ABS: wysokość 2.0 mm, grubość 1.2 mm, luz 0.25–0.35 mm."),
        wraplength=440, justify="left", foreground="#555555"
    ).grid(row=11, column=0, columnspan=4, sticky="w", padx=3, pady=(7, 0))

    ttk.Separator(halves_frame, orient="horizontal").grid(row=12, column=0, columnspan=4, sticky="ew", pady=8)
    ttk.Label(halves_frame, text="Zatrzaski punktowe „klik”", foreground="#1f4e79", font=("Segoe UI", 9, "bold")).grid(
        row=13, column=0, columnspan=4, sticky="w", padx=3, pady=(0, 4)
    )
    # W1746B3X: tryb RIDGE jest parametrem projektu, ale nie zajmuje osobnego
    # wiersza formularza. Użytkownik przełącza go profilem ROBOCZY ABS.
    if "shell_snap_ridge_enabled" not in self.entries:
        _ridge_mode_entry = ttk.Entry(halves_frame)
        _ridge_mode_entry.insert(0, "0")
        self.entries["shell_snap_ridge_enabled"] = _ridge_mode_entry
    self._add_case_entry(halves_frame, 14, "Zatrzaski punktowe „klik” (0/1)", "shell_snap_enabled")
    self._add_case_entry(halves_frame, 15, "Średnica punktu / długość progu RIDGE", "shell_snap_d")
    self._add_case_entry(halves_frame, 16, "Wysunięcie wypustki zatrzasku", "shell_snap_projection")
    self._add_case_entry(halves_frame, 17, "Luz X/Y gniazda zatrzasku", "shell_snap_clearance")
    self._add_case_entry(halves_frame, 18, "Głębokość gniazda RIDGE [mm] (wzorzec Z46: 0,65)", "shell_snap_socket_depth")
    self._add_case_entry(halves_frame, 19, "Korekta gniazd RIDGE do środka [mm/stronę]", "shell_snap_socket_inset")
    self._add_case_entry(halves_frame, 20, "Zatrzaski na ścianach LEFT/RIGHT (0/1)", "shell_snap_lr")
    self._add_case_entry(halves_frame, 21, "Zatrzaski na FRONT/BACK (0/1, automatycznie pomijane przy panelach)", "shell_snap_fb")
    # W1746B3Z1A9: porządek sekcji zatrzasków. Profil RIDGE i opis dostają
    # osobne wiersze, a stary blok cantilever nie nakłada nagłówków na pola.
    ttk.Button(
        halves_frame, text="ROBOCZY ABS\nSZTYWNY PRÓG",
        command=lambda: apply_workhorse_rigid_tongue_profile(self),
        width=14,
    ).grid(row=22, column=0, sticky="w", padx=(3, 8), pady=(7, 2))
    ttk.Label(
        halves_frame,
        text=("B3Z1: asymetryczny RIDGE sawtooth. Gniazdo jest dopasowane do profilu progu. "
              "Korekta gniazd kompensuje fizycznie większy LID; dla różnicy 0.20 mm łącznie "
              "0.10 mm jest tylko wartością domyślną. Korekta położenia gniazd ma zakres 0.00–0.20 mm/stronę."),
        wraplength=440, justify="left", foreground="#555555"
    ).grid(row=23, column=0, columnspan=4, sticky="ew", padx=3, pady=(2, 0))

    # Starsze zatrzaski wspornikowe pozostają dostępne dla zgodności projektów,
    # ale układ UI jest oddzielony od aktualnego RIDGE.
    ttk.Separator(halves_frame, orient="horizontal").grid(row=24, column=0, columnspan=4, sticky="ew", pady=8)
    ttk.Label(
        halves_frame,
        text="Starsze zatrzaski wspornikowe LID → BODY (LEFT/RIGHT)",
        foreground="#1f4e79", font=("Segoe UI", 9, "bold")
    ).grid(row=25, column=0, columnspan=4, sticky="w", padx=3, pady=(0, 4))

    self._add_case_entry(halves_frame, 26, "Zatrzaski wspornikowe (0/1)", "shell_cantilever_enabled", unit="")
    self._add_case_entry(halves_frame, 27, "Tryb zewnętrzny LID (0/1)", "shell_cantilever_outward", unit="")
    self._add_case_entry(halves_frame, 28, "Zgodność ze starym BODY B3G (0/1)", "shell_cantilever_old_body_compat", unit="")
    self._add_case_entry(halves_frame, 29, "Szerokość języczka", "shell_cantilever_w")
    self._add_case_entry(halves_frame, 30, "Grubość sprężystej skóry", "shell_cantilever_t")
    self._add_case_entry(halves_frame, 31, "Długość elastyczna w LID", "shell_cantilever_len")
    self._add_case_entry(halves_frame, 32, "Wysunięcie haka / głębokość zaczepu", "shell_cantilever_hook")
    self._add_case_entry(halves_frame, 33, "Wysokość rampy / haka", "shell_cantilever_hook_h")
    self._add_case_entry(halves_frame, 34, "Luz kieszeni haka", "shell_cantilever_clearance")
    self._add_case_entry(halves_frame, 35, "Zachodzenie języczka na BODY", "shell_cantilever_anchor")
    self._add_case_entry(halves_frame, 36, "Margines kolizji: otwory / elementy", "shell_cantilever_keepout")
    self._add_case_entry(halves_frame, 37, "Luz 3D zatrzask–PCB (tryb B2)", "shell_cantilever_pcb_clearance")

    ttk.Label(halves_frame, text="LEFT — zatrzaski 1 / 2", foreground="#555555", font=("Segoe UI", 8, "bold")).grid(
        row=39, column=0, columnspan=4, sticky="w", padx=3, pady=(7, 2)
    )
    self._add_case_entry(halves_frame, 40, "LEFT 1 aktywny (0/1)", "shell_cantilever_left_1_enabled", unit="")
    self._add_case_entry(halves_frame, 41, "LEFT 1 pozycja Y", "shell_cantilever_left_y1")
    self._add_case_entry(halves_frame, 42, "LEFT 2 aktywny (0/1)", "shell_cantilever_left_2_enabled", unit="")
    self._add_case_entry(halves_frame, 43, "LEFT 2 pozycja Y", "shell_cantilever_left_y2")

    ttk.Label(halves_frame, text="RIGHT — zatrzaski 1 / 2", foreground="#555555", font=("Segoe UI", 8, "bold")).grid(
        row=45, column=0, columnspan=4, sticky="w", padx=3, pady=(7, 2)
    )
    self._add_case_entry(halves_frame, 46, "RIGHT 1 aktywny (0/1)", "shell_cantilever_right_1_enabled", unit="")
    self._add_case_entry(halves_frame, 47, "RIGHT 1 pozycja Y", "shell_cantilever_right_y1")
    self._add_case_entry(halves_frame, 48, "RIGHT 2 aktywny (0/1)", "shell_cantilever_right_2_enabled", unit="")
    self._add_case_entry(halves_frame, 49, "RIGHT 2 pozycja Y", "shell_cantilever_right_y2")

    # Przyciski w dwóch rzędach — nie wychodzą poza wąski panel ustawień.
    snap_actions = ttk.Frame(halves_frame)
    snap_actions.grid(row=51, column=0, columnspan=4, sticky="w", padx=3, pady=(7, 2))
    ttk.Button(snap_actions, text="SMART rozmieść 4", command=lambda: auto_place_cantilever_snaps(self)).grid(row=0, column=0, sticky="w", padx=(0, 5), pady=(0, 3))
    ttk.Button(snap_actions, text="Profil TRWAŁY CLICK", command=lambda: apply_durable_click_profile(self)).grid(row=0, column=1, sticky="w", padx=(0, 5), pady=(0, 3))
    ttk.Button(snap_actions, text="Sprawdź kolizje", command=lambda: show_cantilever_collision_check(self)).grid(row=0, column=2, sticky="w", pady=(0, 3))
    ttk.Button(snap_actions, text="BODY B3K (.8)", command=lambda: apply_durable_b3k_body_profile(self)).grid(row=1, column=0, sticky="w", padx=(0, 5))
    ttk.Button(snap_actions, text="BODY B3G (.7)", command=lambda: apply_durable_old_body_profile(self)).grid(row=1, column=1, sticky="w", padx=(0, 5))

    self.shell_cantilever_auto_status_var = tk.StringVar(value="SMART auto: jeszcze nie uruchomiono")
    ttk.Label(
        halves_frame, textvariable=self.shell_cantilever_auto_status_var,
        foreground="#356859", font=("Segoe UI", 8, "bold"), wraplength=440, justify="left"
    ).grid(row=52, column=0, columnspan=4, sticky="ew", padx=3, pady=(3, 1))
    ttk.Label(
        halves_frame,
        text=("Sekcja zgodnościowa dla starszych projektów z języczkami cantilever. "
              "Dla nowych obudów używaj profilu RIDGE powyżej. SMART rozmieszcza stare języczki "
              "w wolnych strefach LEFT/RIGHT i omija wykryte kolizje."),
        wraplength=440, justify="left", foreground="#555555"
    ).grid(row=53, column=0, columnspan=4, sticky="ew", padx=3, pady=(5, 0))

    ttk.Separator(halves_frame, orient="horizontal").grid(row=54, column=0, columnspan=4, sticky="ew", pady=8)
    ttk.Label(halves_frame, text="Gwint obwodowy — tylko obudowa okrągła", foreground="#1f4e79", font=("Segoe UI", 9, "bold")).grid(
        row=55, column=0, columnspan=4, sticky="w", padx=3, pady=(0, 4)
    )
    self._add_case_entry(halves_frame, 56, "Gwint obwodowy (0/1)", "round_thread_enabled", unit="")
    self._add_case_entry(halves_frame, 57, "Skok gwintu", "round_thread_pitch")
    self._add_case_entry(halves_frame, 58, "Głębokość gwintu", "round_thread_depth")
    self._add_case_entry(halves_frame, 59, "Wysokość gwintu", "round_thread_h")
    self._add_case_entry(halves_frame, 60, "Luz gwintu", "round_thread_clearance")
    self._add_case_entry(halves_frame, 61, "Liczba początków gwintu", "round_thread_starts", unit="szt.")
    # W1746B3Z1A10: opisy mają własne wiersze. Wcześniej informacja o
    # wysokości BODY+LID była w row=59, czyli dokładnie na polu "Wysokość gwintu".
    # Dodatkowo wcześniejsza szerokość zawijania wychodziła poza realną szerokość panelu.
    ttk.Label(
        halves_frame,
        text=("Wysokość całej obudowy = BODY + LID. Zmiana wysokości całkowitej ustawia podział 50/50. "
              "Zmiana BODY automatycznie przelicza LID, a zmiana LID automatycznie przelicza BODY."),
        wraplength=430, justify="left", foreground="#555555"
    ).grid(row=62, column=0, columnspan=4, sticky="ew", padx=3, pady=(7, 2))
    ttk.Label(
        halves_frame,
        text=("Gwint działa tylko dla okrągłych dwóch połówek i ma pierwszeństwo przed piórem/rowkiem oraz zatrzaskami. "
              "Start FDM: skok 4 mm, głębokość 0.8 mm, wysokość 6 mm, luz 0.35 mm, 1 początek. "
              "PETG/ABS zwykle 0.30–0.40 mm luzu."),
        wraplength=430, justify="left", foreground="#555555"
    ).grid(row=63, column=0, columnspan=4, sticky="ew", padx=3, pady=(3, 0))

    # FIX266E: wzajemna synchronizacja wysokości całej obudowy i obu połówek.
    self._halves_height_sync_guard = False
    for _key, _callback in (
        ("case_h", self._on_total_case_height_changed),
        ("shell_split_z", self._on_lower_half_height_changed),
        ("shell_upper_h", self._on_upper_half_height_changed),
    ):
        try:
            if _key == "case_h":
                self.entries[_key].bind("<KeyRelease>", self._schedule_total_case_height_5050, add="+")
            elif _key == "shell_split_z":
                self.entries[_key].bind("<KeyRelease>", self._schedule_lower_half_height_sync, add="+")
            else:
                self.entries[_key].bind("<KeyRelease>", self._schedule_upper_half_height_sync, add="+")
            self.entries[_key].bind("<FocusOut>", _callback, add="+")
            self.entries[_key].bind("<Return>", _callback, add="+")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    round_frame = self.blue_label_frame(self.tab_case, text="Parametry obudowy okrągłej", padding=8)
    round_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    # W1746B3Z1A10: ten sam kompaktowy układ jak w pozostałej części zakładki.
    round_frame.columnconfigure(0, weight=0, minsize=255)
    round_frame.columnconfigure(1, weight=0, minsize=0)
    round_frame.columnconfigure(2, weight=0, minsize=0)
    round_frame.columnconfigure(3, weight=1)

    self._add_case_entry(round_frame, 0, "Średnica zewnętrzna obudowy", "round_d")
    self._add_case_entry(round_frame, 1, "Grubość ściany obudowy", "round_wall")
    self._add_case_entry(round_frame, 2, "Średnica rozmieszczenia słupków", "round_post_circle_d")
    self._add_case_entry(round_frame, 3, "Liczba słupków", "round_post_count", unit="szt.")

    ttk.Label(round_frame, text="Typ pokrywki okrągłej", anchor="w", justify="left", wraplength=255).grid(row=5, column=0, sticky="w", padx=(3, 6), pady=3)
    self.round_lid_style = ttk.Combobox(
        round_frame,
        values=["flat", "inner_rim", "outer_skirt"],
        width=12,
        state="readonly"
    )
    self.round_lid_style.grid(row=5, column=1, sticky="w", padx=(0, 3), pady=3)
    # FIX278W1740X: centralne wiązanie w _bind_live_preview.

    ttk.Label(
        round_frame,
        text="Obudowa okrągła obsługuje BODY, LID, słupki, otwory boczne oraz elementy pokrywki. Panele FRONT/BACK i prowadnice są dostępne tylko dla obudowy prostokątnej.",
        wraplength=430,
        justify="left",
        foreground="#555555"
    ).grid(row=6, column=0, columnspan=4, sticky="w", padx=3, pady=(8, 0))

    body_opts = self.blue_label_frame(self.tab_case, text="Elementy korpusu BODY", padding=8)
    body_opts.pack(anchor="nw", fill="x", pady=(8, 0))

    body_opts.columnconfigure(0, weight=1, minsize=345)
    body_opts.columnconfigure(1, weight=0, minsize=72)
    body_opts.columnconfigure(2, weight=0, minsize=40)
    body_opts.columnconfigure(3, weight=1)

    self.body_posts_var = tk.IntVar(value=1)
    ttk.Checkbutton(
        body_opts,
        text="Generuj słupki montażowe w BODY",
        variable=self.body_posts_var,
        command=lambda: _r9_2b3_on_body_posts_changed(self)
    ).grid(row=1, column=0, columnspan=4, sticky="w", padx=3, pady=3)

    # R9.2B3: słupki BODY mają dwie prawidłowe role. Bez powiązania mogą być
    # niezależnymi podporami PCB; z powiązaniem stają się osiami śrub LID.
    self.body_lid_mount_link_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        body_opts,
        text="Mocowanie LID do BODY: otwory LID → słupki BODY (wspólne osie X/Y)",
        variable=self.body_lid_mount_link_var,
        command=lambda: _r9_2b3_on_link_changed(self)
    ).grid(row=2, column=0, columnspan=4, sticky="w", padx=3, pady=(3, 1))

    self.body_lid_mount_auto_height_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        body_opts,
        text="Przy mocowaniu LID: wysokość słupków do spodu pokrywki (auto)",
        variable=self.body_lid_mount_auto_height_var,
        command=lambda: _r9_2b3_schedule(self)
    ).grid(row=3, column=0, columnspan=4, sticky="w", padx=21, pady=(1, 3))

    ttk.Label(
        body_opts,
        text="OFF = słupki BODY niezależne (np. PCB). ON = śruby przez LID do słupków BODY; słupki LID są wtedy wyłączane.",
        foreground="#555555"
    ).grid(row=4, column=0, columnspan=4, sticky="w", padx=21, pady=(0, 4))

    sync_row = ttk.Frame(body_opts)
    sync_row.grid(row=5, column=0, columnspan=4, sticky="ew", padx=3, pady=(1, 5))
    ttk.Button(
        sync_row, text="BODY → otwory LID",
        command=lambda: (_r9_2b3_sync_lid_holes_from_body(self), _r9_2b3_schedule(self))
    ).pack(side="left", padx=(0, 5))
    ttk.Button(
        sync_row, text="Otwory LID → BODY",
        command=lambda: (_r9_2b3_sync_body_posts_from_lid_holes(self), _r9_2b3_schedule(self))
    ).pack(side="left")

    self.body_snap_receivers_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        body_opts,
        text="Generuj gniazda zatrzasków klasycznej pokrywki",
        variable=self.body_snap_receivers_var,
        command=self.schedule_preview_update
    ).grid(row=6, column=0, columnspan=4, sticky="w", padx=3, pady=3)

    self._add_case_entry(body_opts, 7, "Luz gniazd klasycznej pokrywki", "body_snap_clearance")

    # Aktualizacja wysokości również po późniejszej zmianie wysokości BODY/dna.
    for _key in ("case_h", "bottom"):
        try:
            self.entries[_key].bind("<FocusOut>", lambda _e: _r9_2b3_schedule(self), add="+")
            self.entries[_key].bind("<Return>", lambda _e: _r9_2b3_schedule(self), add="+")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # Runtime (np. Bounds Audit) może poprosić o ponowne zastosowanie więzu
    # bez importowania warstwy Tk do modułów domenowych.
    self._r9_2b3_refresh_body_lid_mount_link = lambda: _r9_2b3_on_link_changed(self)

    self.on_shell_construction_mode_changed()

    help_box = self.blue_label_frame(self.tab_case, text="Zalecenia startowe", padding=8)
    help_box.pack(anchor="nw", fill="x", pady=(8, 0))

    help_text = (
        "Dla typowej obudowy elektroniki zacznij od ścian 2,0–2,8 mm. "
        "Dla PETG, ABS i ASA pokrywa 2,4 mm jest bezpiecznym punktem startowym. "
        "Dodatkowy luz otworów 0,20–0,35 mm zwykle ułatwia montaż, ale powinien być sprawdzony na próbce z tej samej drukarki i materiału."
    )
    ttk.Label(help_box, text=help_text, wraplength=320, justify="left").pack(anchor="w")

    btn_row = ttk.Frame(help_box)
    btn_row.pack(anchor="w", pady=(8, 0))
    ttk.Button(btn_row, text="Wszystkie ściany: 2,4 mm", command=lambda: self.set_all_walls("2.4")).pack(side="left", padx=(0, 6))
    ttk.Button(btn_row, text="Wszystkie ściany: 3,0 mm", command=lambda: self.set_all_walls("3.0")).pack(side="left")




def _r9_2b1_sync_new_lid_mount_partner(app, source):
    """Synchronizuje nowo włączony element pary otwór/słupek LID.

    Otwory i słupki pozostają później niezależnie edytowalne. Synchronizacja
    zachodzi wyłącznie w chwili włączenia drugiego członu pary, aby po
    Bounds Audit / zmianie wymiarów nie wracał on do starych współrzędnych.
    """
    try:
        holes_on = bool(app.lid_mount_holes_var.get())
        posts_on = bool(app.lid_posts_var.get())
    except Exception:
        return False

    if source == "posts" and posts_on and holes_on:
        src_prefix, dst_prefix = "lid_hole", "lid_post"
    elif source == "holes" and holes_on and posts_on:
        src_prefix, dst_prefix = "lid_post", "lid_hole"
    else:
        return False

    changed = False
    for cid in ("fl", "fr", "bl", "br"):
        for axis in ("x", "y"):
            src_key = f"{src_prefix}_{cid}_{axis}"
            dst_key = f"{dst_prefix}_{cid}_{axis}"
            try:
                value = app.get_entry_float(src_key, 0.0)
                app.set_entry_value(dst_key, value)
                changed = True
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return changed

def build_lid_tab(app):
    """Buduje zakładkę wydzieloną z CaseLabApp bez przenoszenia callbacków."""
    self = app
    frame = self.blue_label_frame(self.tab_lid, text="Konstrukcja i dopasowanie pokrywki", padding=8)
    frame.pack(anchor="nw", fill="x")

    # W1746B3Z1A12: styl pokrywki ma własny wiersz, a opis pomocniczy
    # osobny pełny wiersz. Wcześniej pierwsze pole liczbowe korzystało z row=1
    # i nachodziło na Combobox oraz opis stylu.
    ttk.Label(frame, text="Sposób wykonania pokrywki", width=14, anchor="w").grid(
        row=1, column=0, sticky="w", padx=(4, 8), pady=3
    )
    self.lid_style = ttk.Combobox(
        frame,
        values=["flat", "inner_rim", "outer_skirt"],
        width=14,
        state="readonly"
    )
    self.lid_style.grid(row=1, column=1, sticky="w", padx=(0, 2), pady=3)
    ttk.Label(
        frame,
        text="flat = płaska • inner_rim = rant wewnętrzny • outer_skirt = kołnierz zewnętrzny",
        wraplength=440,
        justify="left"
    ).grid(row=2, column=0, columnspan=4, sticky="w", padx=4, pady=(0, 5))

    self._add_entry(frame, 3, "Luz montażowy pokrywki", "lid_gap", unit="mm")
    self._add_entry(frame, 4, "Wysokość rantu od spodu", "lid_rim_h", unit="mm")
    self._add_entry(frame, 5, "Grubość ścianki rantu", "lid_rim_wall", unit="mm")
    self._add_entry(frame, 6, "Odsunięcie rantu od krawędzi", "lid_rim_inset", unit="mm")

    options = self.blue_label_frame(self.tab_lid, text="Mocowanie i elementy dodatkowe", padding=8)
    options.pack(anchor="nw", fill="x", pady=(8, 0))

    # Każda opcja ma własny wiersz. B3Z1A12 usuwa kolizję, gdzie w row=6
    # jednocześnie znajdowały się dwa checkboxy i pole szerokości zatrzasku.
    # R9.2A1: Blank Box wyłącza geometrię master-switchami. Starsza baza C/C1
    # mogła jednak zapisać także wszystkie cztery selektory narożników jako OFF.
    # Wtedy zaznaczenie LID mount/posts wyglądało na włączone, ale nie miało
    # żadnego aktywnego narożnika. Przy pierwszym włączeniu uzbrajamy komplet
    # narożników tylko wtedy, gdy użytkownik ma wyłączone wszystkie cztery.
    def _on_lid_hardware_option_changed(source=None):
        try:
            wants_mounts = bool(self.lid_mount_holes_var.get()) or bool(self.lid_posts_var.get())
        except Exception:
            wants_mounts = False
        if wants_mounts:
            corner_vars = [
                getattr(self, "post_enabled_fl_var", None),
                getattr(self, "post_enabled_fr_var", None),
                getattr(self, "post_enabled_bl_var", None),
                getattr(self, "post_enabled_br_var", None),
            ]
            active = []
            for var in corner_vars:
                try:
                    active.append(bool(var.get()) if var is not None else False)
                except Exception:
                    active.append(False)
            if corner_vars and not any(active):
                for var in corner_vars:
                    if var is not None:
                        try:
                            var.set(1)
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # R9.2B4: słupki od spodu LID są alternatywą dla śrubowego
        # połączenia LID→słupki BODY. Gdy użytkownik jawnie włącza słupki LID,
        # odpinamy więź BODY↔LID zamiast zostawiać dwa przesunięte komplety.
        if source == "posts":
            _r9_2b4_enforce_mount_scheme_exclusivity(self, prefer="lid_posts")

        # R9.2B1: jeżeli jeden człon pary LID został już poprawiony (np.
        # przez Bounds Audit po zmniejszeniu obudowy), to nowo włączony drugi
        # człon dziedziczy jego bieżące X/Y. Później oba zestawy pól nadal są
        # niezależne i użytkownik może je rozsunąć ręcznie.
        _r9_2b1_sync_new_lid_mount_partner(self, source)
        if source == "holes":
            _r9_2b3_on_lid_holes_changed(self)

        # R9.2A2: klasyczny zatrzask jest parą LID + BODY. Checkbox na karcie
        # Pokrywka steruje więc również odpowiadającymi mu gniazdami w BODY.
        # Osobny przełącznik w karcie Obudowa pozostaje dostępny dla starszych
        # projektów / ręcznego strojenia, ale zwykłe włączenie zatrzasków nie
        # może tworzyć tylko połowy mechanizmu.
        try:
            snaps_enabled = bool(self.lid_snaps_var.get())
            receiver_var = getattr(self, "body_snap_receivers_var", None)
            if receiver_var is not None:
                receiver_var.set(1 if snaps_enabled else 0)
            if snaps_enabled and hasattr(self, "show_lid_snap_preview"):
                self.show_lid_snap_preview.set(1)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.schedule_preview_update()

    self.lid_mount_holes_var = tk.IntVar(value=1)
    ttk.Checkbutton(
        options,
        text="Otwory montażowe pod śruby w pokrywce",
        variable=self.lid_mount_holes_var,
        command=lambda: _on_lid_hardware_option_changed("holes")
    ).grid(row=1, column=0, columnspan=4, sticky="w", padx=3, pady=3)

    self.lid_posts_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        options,
        text="Słupki montażowe od spodu pokrywki",
        variable=self.lid_posts_var,
        command=lambda: _on_lid_hardware_option_changed("posts")
    ).grid(row=2, column=0, columnspan=4, sticky="w", padx=3, pady=3)

    self.lid_snaps_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        options,
        text="Klasyczne zatrzaski pokrywki + gniazda BODY",
        variable=self.lid_snaps_var,
        command=lambda: _on_lid_hardware_option_changed("snaps")
    ).grid(row=3, column=0, columnspan=4, sticky="w", padx=3, pady=3)

    # A50H9 FLOW: stan geometryczny TFT pozostaje kompatybilny ze starymi
    # projektami, ale kontrolki zostały przeniesione do jednej warunkowej sekcji
    # TFT poniżej. Dzięki temu w „Mocowanie i elementy dodatkowe” nie mieszamy
    # zwykłych zatrzasków LID z opcjami wyświetlacza.
    self.lid_display_enabled_var = tk.IntVar(value=0)
    self.lid_display_posts_enabled_var = tk.IntVar(value=1)
    self.lid_display_clamp_enabled_var = tk.IntVar(value=0)
    self.lid_display_bezel_enabled_var = tk.IntVar(value=0)
    self.lid_display_bezel_follow_window_var = tk.IntVar(value=1)

    ttk.Separator(options, orient="horizontal").grid(
        row=4, column=0, columnspan=4, sticky="ew", padx=3, pady=(6, 5)
    )
    self._add_entry(options, 5, "Szerokość zatrzasku bocznego", "lid_snap_w", unit="mm")
    self._add_entry(options, 6, "Wysunięcie zatrzasku w głąb", "lid_snap_d", unit="mm")
    self._add_entry(options, 7, "Wysokość zatrzasku", "lid_snap_h", unit="mm")
    self._add_entry(options, 8, "Faza górnej krawędzi pokrywki", "lid_top_edge", unit="mm")

    lid_mount_xy = self.blue_label_frame(self.tab_lid, text="Niezależne pozycje słupków i otworów LID", padding=8)
    # A50H9 FLOW: pakujemy tę sekcję dopiero ZA konfiguracją TFT.

    # B3Z1A12: poprzednio dane zaczynały się również od row=1 i przykrywały
    # nagłówki tabeli. Teraz nagłówki są jednoznaczne, a cztery wiersze danych
    # zaczynają się od row=2.
    headers = ("Element", "Słupek X", "Słupek Y", "Otwór X", "Otwór Y")
    header_widths = (15, 9, 9, 9, 9)
    for col, (label, width) in enumerate(zip(headers, header_widths)):
        ttk.Label(lid_mount_xy, text=label, width=width, anchor="w").grid(
            row=1, column=col, sticky="w", padx=3, pady=(2, 4)
        )

    _lid_corner_rows = [("Lewy przód", "fl"), ("Prawy przód", "fr"), ("Lewy tył", "bl"), ("Prawy tył", "br")]
    for _row, (_label, _cid) in enumerate(_lid_corner_rows, start=2):
        ttk.Label(lid_mount_xy, text=_label, width=14, anchor="w").grid(
            row=_row, column=0, sticky="w", padx=3, pady=3
        )
        for _col, _key in [
            (1, f"lid_post_{_cid}_x"),
            (2, f"lid_post_{_cid}_y"),
            (3, f"lid_hole_{_cid}_x"),
            (4, f"lid_hole_{_cid}_y"),
        ]:
            _entry = ttk.Entry(lid_mount_xy, width=7)
            _entry.grid(row=_row, column=_col, sticky="w", padx=3, pady=3)
            self.entries[_key] = _entry
            # FIX278W1740X: KeyRelease/FocusOut są podpinane centralnie
            # przez _bind_live_preview po utworzeniu całego interfejsu.

    ttk.Button(
        lid_mount_xy,
        text="Ustaw wszystkie z pozycji słupków BODY",
        command=self.copy_body_posts_to_lid_mounts
    ).grid(row=7, column=0, columnspan=5, sticky="ew", padx=3, pady=(8, 3))
    ttk.Button(
        lid_mount_xy,
        text="Wyrównaj otwory do słupków LID",
        command=self.align_lid_holes_to_lid_posts
    ).grid(row=8, column=0, columnspan=5, sticky="ew", padx=3, pady=3)

    # Z116: wszystkie ustawienia TFT są prezentowane na jednej osobnej karcie.
    # Fallback do tab_lid zachowuje możliwość uruchomienia tego konstruktora
    # w starszych testach/integracjach, które nie tworzą jeszcze self.tab_tft.
    tft_parent = getattr(self, "tab_tft", self.tab_lid)

    # A50H9 FLOW — jedna nadrzędna decyzja steruje całym UI TFT.
    tft_master = self.blue_label_frame(
        tft_parent, text="Wyświetlacz", padding=6
    )
    tft_master.pack(anchor="nw", fill="x")
    tft_master.columnconfigure(0, weight=0)
    tft_master.columnconfigure(1, weight=1)

    self.tft_present_var = tk.BooleanVar(value=False)
    self.tft_mount_location_var = tk.StringVar(value="POKRYWKA / LID")
    self.tft_lid_type_var = tk.StringVar(value="STAŁY TFT W LID")
    self.tft_model_var = tk.StringVar(value="RĘCZNIE / INNY TFT")
    self.tft_other_surface_var = tk.StringVar(value="FRONT")
    # A50H15Z47: Z46 pozostaje bezpiecznym, sprawdzonym wydrukiem 1:1.
    # Dopiero jawne włączenie tej flagi odblokowuje generator parametryczny,
    # w którym pola okna/kieszeni poniżej rzeczywiście zmieniają LID.
    self.z47_parametric_tft_pocket_var = tk.BooleanVar(value=False)

    self.tft_present_check = ttk.Checkbutton(
        tft_master, text="Dodaj wyświetlacz do projektu", variable=self.tft_present_var
    )
    self.tft_present_check.grid(row=0, column=0, columnspan=2, sticky="w", padx=3, pady=(5, 8))

    self.tft_location_label = ttk.Label(tft_master, text="Położenie")
    self.tft_location_label.grid(row=1, column=0, sticky="w", padx=3, pady=3)
    self.tft_location_combo = ttk.Combobox(
        tft_master, textvariable=self.tft_mount_location_var,
        values=["POKRYWKA / LID", "INNA ŚCIANKA / PANEL — PRESET"],
        state="readonly", width=14,
    )
    self.tft_location_combo.grid(row=1, column=1, sticky="ew", padx=3, pady=3)

    self.tft_model_label = ttk.Label(tft_master, text="Model")
    self.tft_model_label.grid(row=2, column=0, sticky="w", padx=3, pady=3)
    _tft_models = [n for n in display_preset_names() if "TFT" in str(n).upper()]
    _tft_models.append("RĘCZNIE / INNY TFT")
    self.tft_model_combo = ttk.Combobox(
        tft_master, textvariable=self.tft_model_var, values=_tft_models,
        state="readonly", width=14,
    )
    self.tft_model_combo.grid(row=2, column=1, sticky="ew", padx=3, pady=3)

    self.tft_lid_type_label = ttk.Label(tft_master, text="Montaż")
    self.tft_lid_type_label.grid(row=3, column=0, sticky="w", padx=3, pady=3)
    self.tft_lid_type_combo = ttk.Combobox(
        tft_master, textvariable=self.tft_lid_type_var,
        values=["STAŁY TFT W LID", "RUCHOMY / UCHYLNY TFT"],
        state="readonly", width=14,
    )
    self.tft_lid_type_combo.grid(row=3, column=1, sticky="ew", padx=3, pady=3)
    self.tft_master_status = ttk.Label(
        tft_master,
        text="TFT wyłączony — pozostałe opcje wyświetlacza są ukryte.",
        foreground="#666666", wraplength=410, justify="left",
    )
    self.tft_master_status.grid(row=4, column=0, columnspan=2, sticky="ew", padx=3, pady=(4, 2))

    # Minimalna szerokość pól nie rozpycha wąskiego panelu formularza.
    for combo in (self.tft_location_combo, self.tft_model_combo, self.tft_lid_type_combo):
        combo.configure(width=14)
    tft_master.bind(
        "<Configure>",
        lambda event: self.tft_master_status.configure(wraplength=max(120, event.width - 30)),
        add="+",
    )

    # R9.3A: jedna, krótka sekcja odpowiada na pytanie "co ma powstać".
    # Dotychczas te same przełączniki były rozrzucone pomiędzy szczegółowymi
    # sekcjami TFT, przez co użytkownik musiał przewijać panel, aby zrozumieć
    # jaki zestaw geometrii jest aktywny. Używamy istniejących zmiennych projektu
    # — nie powstaje drugi stan ani nowa geometria.
    self.tft_generate_frame = self.blue_label_frame(
        tft_master, text="TFT — 2. CO GENEROWAĆ", padding=5
    )
    self.tft_generate_frame.grid(
        row=5, column=0, columnspan=2, sticky="ew", padx=3, pady=(6, 3)
    )
    self.tft_generate_frame.columnconfigure(0, weight=1)
    self.tft_generate_frame.columnconfigure(1, weight=1)

    self.tft_core_geometry_var = tk.BooleanVar(value=True)
    self.tft_core_geometry_check = ttk.Checkbutton(
        self.tft_generate_frame,
        text="Okno + kieszeń modułu TFT",
        variable=self.tft_core_geometry_var,
        state="disabled",
    )
    self.tft_core_geometry_check.grid(row=0, column=0, columnspan=2, sticky="w", padx=2, pady=1)

    self.tft_generate_posts_check = ttk.Checkbutton(
        self.tft_generate_frame, text="Słupki / punkty mocowania modułu",
        variable=self.lid_display_posts_enabled_var,
        command=self.schedule_preview_update,
    )
    self.tft_generate_posts_check.grid(row=1, column=0, columnspan=2, sticky="w", padx=2, pady=1)

    self.tft_generate_clamp_check = ttk.Checkbutton(
        self.tft_generate_frame, text="Docisk od spodu (TFT stały)",
        variable=self.lid_display_clamp_enabled_var,
        command=lambda: getattr(self, "_apply_tft_workflow_ui", self.schedule_preview_update)(),
    )
    self.tft_generate_clamp_check.grid(row=2, column=0, columnspan=2, sticky="w", padx=2, pady=1)

    self.tft_generate_bezel_check = ttk.Checkbutton(
        self.tft_generate_frame, text="Ramka od góry (TFT stały)",
        variable=self.lid_display_bezel_enabled_var,
        command=self.on_toggle_display_bezel,
    )
    self.tft_generate_bezel_check.grid(row=3, column=0, columnspan=2, sticky="w", padx=2, pady=1)

    ttk.Button(
        self.tft_generate_frame, text="GENERUJ / DOPASUJ Z WYBRANEGO MODELU",
        command=lambda: getattr(self, "_generate_tft_from_selection", lambda: None)(),
    ).grid(row=4, column=0, columnspan=2, sticky="ew", padx=2, pady=(6, 2))
    # R9.6C: oba działania mają pełną szerokość. W wąskim panelu lewym
    # wersja dwukolumnowa ucinała tekst i wyglądała jak dwa różne rozmiary
    # przycisków. Pionowy układ jest czytelniejszy i przewidywalny.
    ttk.Button(
        self.tft_generate_frame, text="WYRÓWNAJ KIESZEŃ + SŁUPKI DO OKNA",
        command=lambda: getattr(self, "_align_tft_to_window", lambda: None)(),
    ).grid(row=5, column=0, columnspan=2, sticky="ew", padx=2, pady=2)
    ttk.Button(
        self.tft_generate_frame, text="WYŚRODKUJ TFT W LID",
        command=lambda: getattr(self, "_center_tft_assembly", lambda: None)(),
    ).grid(row=6, column=0, columnspan=2, sticky="ew", padx=2, pady=2)

    self.tft_generate_summary_var = tk.StringVar(
        value=(
            "Wybierz model TFT. Ręczna zmiana X/Y przesuwa cały zespół; "
            "dla ruchomego TFT zmiana W/H dopasowuje również kieszeń pozycji 0°."
        )
    )
    self.tft_generate_summary = ttk.Label(
        self.tft_generate_frame, textvariable=self.tft_generate_summary_var,
        wraplength=400, justify="left", foreground="#1C5D99",
    )
    self.tft_generate_summary.grid(row=7, column=0, columnspan=2, sticky="ew", padx=2, pady=(4, 1))

    self.z47_parametric_tft_pocket_check = ttk.Checkbutton(
        tft_master,
        text="EDYTOWALNY LID INSIDE + TFT — generator parametryczny",
        variable=self.z47_parametric_tft_pocket_var,
    )
    self.z47_parametric_tft_pocket_check.grid(
        row=6, column=0, columnspan=2, sticky="w", padx=3, pady=(7, 2)
    )
    self.z47_parametric_tft_pocket_hint = ttk.Label(
        tft_master,
        text=(
            "WYŁ.: dokładny LID Z46 z udanego wydruku.  WŁ.: osobno edytujesz okno TFT "
            "oraz wnętrze LID-a: kieszeń USB-C i przestrzeń pozycji 0° TFT."
        ),
        foreground="#8A4B08", wraplength=410, justify="left",
    )
    self.z47_parametric_tft_pocket_hint.grid(
        row=7, column=0, columnspan=2, sticky="ew", padx=3, pady=(0, 3)
    )

    # A50H15Z48: najważniejsze parametry są bezpośrednio pod przełącznikiem.
    # W Z47 istniały, ale dla ruchomego TFT lądowały dopiero pod rozbudowaną
    # sekcją zawiasu, czyli poza widocznym obszarem bez przewinięcia panelu.
    self.z48_tft_pocket_vars = {
        key: tk.StringVar(value="") for key in (
            "lid_display_frame_x", "lid_display_frame_y",
            "lid_display_pocket_w", "lid_display_pocket_h",
            "lid_display_pocket_depth", "lid_display_frame_wall",
            "lid_display_window_w", "lid_display_window_h",
        )
    }
    self.z48_tft_pocket_quick_frame = self.blue_label_frame(
        tft_master, text="OKNO I KIESZEŃ TFT — pozycja i główne wymiary", padding=6
    )
    self.z48_tft_pocket_quick_frame.grid(
        row=8, column=0, columnspan=2, sticky="ew", padx=3, pady=(5, 3)
    )
    for col in (1, 3):
        self.z48_tft_pocket_quick_frame.columnconfigure(col, weight=1)

    _z48_quick_fields = (
        (0, 0, "Położenie X", "lid_display_frame_x"),
        (0, 2, "Położenie Y", "lid_display_frame_y"),
        (1, 0, "Szerokość kieszeni", "lid_display_pocket_w"),
        (1, 2, "Wysokość kieszeni", "lid_display_pocket_h"),
        (2, 0, "Głębokość kieszeni", "lid_display_pocket_depth"),
        (2, 2, "Grubość ścianki", "lid_display_frame_wall"),
        (3, 0, "Szerokość okna", "lid_display_window_w"),
        (3, 2, "Wysokość okna", "lid_display_window_h"),
    )
    self.z48_tft_pocket_quick_entries = []
    for row, col, label, key in _z48_quick_fields:
        ttk.Label(self.z48_tft_pocket_quick_frame, text=label).grid(
            row=row, column=col, sticky="w", padx=(2, 4), pady=2
        )
        entry = ttk.Entry(
            self.z48_tft_pocket_quick_frame,
            textvariable=self.z48_tft_pocket_vars[key], width=8,
        )
        entry.grid(row=row, column=col + 1, sticky="ew", padx=(0, 5), pady=2)
        self.z48_tft_pocket_quick_entries.append(entry)
        entry.bind("<KeyRelease>", lambda _e: self.schedule_preview_update(), add="+")
        entry.bind("<FocusOut>", lambda _e: self.schedule_preview_update(), add="+")
        try:
            self.register_setting_search_item(key, label, entry)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self.z48_tft_pocket_quick_status = ttk.Label(
        self.z48_tft_pocket_quick_frame,
        text="Tryb wzorcowy LID — włącz przełącznik powyżej, aby odblokować pola.",
        foreground="#8A4B08", wraplength=390, justify="left",
    )
    self.z48_tft_pocket_quick_status.grid(
        row=4, column=0, columnspan=4, sticky="ew", padx=2, pady=(4, 2)
    )

    # R9.6C: opisy reagują na faktyczną szerokość przewijanego panelu.
    # Stałe wraplength 390/410 były poprawne na szerokim ekranie, ale w
    # zwężonym workspace powodowały przycinanie lub niepotrzebnie szerokie
    # wiersze. Nie zmieniamy szerokości kolumny — tylko sposób łamania tekstu.
    def _r96c_fit_tft_texts(event):
        try:
            width = max(170, int(event.width) - 34)
            self.tft_master_status.configure(wraplength=width)
            self.z47_parametric_tft_pocket_hint.configure(wraplength=width)
            self.tft_generate_summary.configure(wraplength=max(150, width - 10))
            self.z48_tft_pocket_quick_status.configure(wraplength=max(150, width - 20))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    tft_master.bind("<Configure>", _r96c_fit_tft_texts, add="+")
    ttk.Button(
        self.z48_tft_pocket_quick_frame,
        text="PRZYWRÓĆ WYMIARY Z46: 47 × 35 × 3 mm",
        command=lambda: getattr(self, "_restore_z46_tft_values", lambda: None)(),
    ).grid(row=5, column=0, columnspan=4, sticky="ew", padx=2, pady=(3, 1))

    # A50H15Z49: niezależna geometria wnętrza LID-a. To NIE są wymiary
    # okna ekranu: pierwszy blok opisuje kuwetę dla zamkniętej klapki (0°),
    # drugi — obudowę/gniazdo pionowej płytki USB-C przy ścianie BACK.
    self.lid_inside_tft_zero_enabled_var = tk.BooleanVar(value=True)
    self.lid_inside_usb_pocket_enabled_var = tk.BooleanVar(value=False)
    self.z49_lid_inside_frame = self.blue_label_frame(
        tft_master,
        text="TFT RUCHOMY — 4. WNĘTRZE LID: pozycja 0° + kieszeń USB-C",
        padding=6,
    )
    self.z49_lid_inside_frame.grid(
        row=9, column=0, columnspan=2, sticky="ew", padx=3, pady=(5, 3)
    )
    for col in (1, 3):
        self.z49_lid_inside_frame.columnconfigure(col, weight=1)

    self.z49_lid_inside_entries = []

    # Z50: zakładka Pokrywka może zostać zbudowana leniwie już PO wykonaniu
    # globalnego _set_defaults(). Dlatego nowe pola muszą mieć wartości także
    # w chwili utworzenia widgetów — inaczej start bez wczytanego projektu
    # pozostawiał je puste i zatrzymywał podgląd komunikatem „musi być liczbą”.
    _z49_lid_inside_start_values = {
        "lid_inside_tft_zero_x": 0.0,
        "lid_inside_tft_zero_y": 15.0,
        "lid_inside_tft_zero_outer_w": 56.8,
        "lid_inside_tft_zero_outer_h": 47.2,
        "lid_inside_tft_zero_depth": 8.4,
        "lid_inside_tft_zero_wall": 1.6,
        "lid_inside_tft_zero_floor_th": 1.5,
        "lid_inside_tft_zero_top_gap": 0.9,
        "lid_inside_usb_x": -14.0,
        "lid_inside_usb_y": 40.7,
        "lid_inside_usb_inner_w": 21.0,
        "lid_inside_usb_inner_h": 8.0,
        "lid_inside_usb_depth": 15.5,
        "lid_inside_usb_z_from_roof": 8.4,
        "lid_inside_usb_wall": 1.4,
        "lid_inside_usb_floor_th": 1.4,
        "lid_inside_usb_wire_w": 5.0,
        "lid_inside_usb_wire_h": 3.0,
    }

    def _z49_inside_entry(row, col, label, key):
        ttk.Label(self.z49_lid_inside_frame, text=label).grid(
            row=row, column=col, sticky="w", padx=(2, 4), pady=2
        )
        entry = ttk.Entry(self.z49_lid_inside_frame, width=8)
        entry.insert(0, str(_z49_lid_inside_start_values[key]))
        entry.grid(row=row, column=col + 1, sticky="ew", padx=(0, 5), pady=2)
        self.entries[key] = entry
        self.z49_lid_inside_entries.append(entry)
        entry.bind("<KeyRelease>", lambda _e: self.schedule_preview_update(), add="+")
        entry.bind("<FocusOut>", lambda _e: self.schedule_preview_update(), add="+")
        try:
            self.ensure_parameter_undo_widget_bound(entry, key)
            self.register_setting_search_item(key, label, entry)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self.lid_inside_tft_zero_enabled_check = ttk.Checkbutton(
        self.z49_lid_inside_frame,
        text="KIESZEŃ POZYCJI 0° TFT",
        variable=self.lid_inside_tft_zero_enabled_var,
        command=self.schedule_preview_update,
    )
    self.lid_inside_tft_zero_enabled_check.grid(
        row=0, column=0, columnspan=4, sticky="w", padx=2, pady=(0, 2)
    )
    _z49_inside_entry(1, 0, "Pozycja X", "lid_inside_tft_zero_x")
    _z49_inside_entry(1, 2, "Pozycja Y", "lid_inside_tft_zero_y")
    _z49_inside_entry(2, 0, "Szerokość zewn.", "lid_inside_tft_zero_outer_w")
    _z49_inside_entry(2, 2, "Długość zewn.", "lid_inside_tft_zero_outer_h")
    _z49_inside_entry(3, 0, "Głębokość", "lid_inside_tft_zero_depth")
    _z49_inside_entry(3, 2, "Grubość ścian", "lid_inside_tft_zero_wall")
    _z49_inside_entry(4, 0, "Grubość dna", "lid_inside_tft_zero_floor_th")
    _z49_inside_entry(4, 2, "Luz nad klapką", "lid_inside_tft_zero_top_gap")

    ttk.Separator(self.z49_lid_inside_frame, orient="horizontal").grid(
        row=5, column=0, columnspan=4, sticky="ew", padx=2, pady=5
    )
    self.lid_inside_usb_pocket_enabled_check = ttk.Checkbutton(
        self.z49_lid_inside_frame,
        text="KIESZEŃ / OBUDOWA PŁYTKI USB-C (opcjonalna — domyślnie WYŁ.)",
        variable=self.lid_inside_usb_pocket_enabled_var,
        command=self.schedule_preview_update,
    )
    self.lid_inside_usb_pocket_enabled_check.grid(
        row=6, column=0, columnspan=4, sticky="w", padx=2, pady=(0, 2)
    )
    _z49_inside_entry(7, 0, "Pozycja X", "lid_inside_usb_x")
    _z49_inside_entry(7, 2, "Pozycja Y/BACK", "lid_inside_usb_y")
    _z49_inside_entry(8, 0, "Szerokość wewn.", "lid_inside_usb_inner_w")
    _z49_inside_entry(8, 2, "Wysokość wewn.", "lid_inside_usb_inner_h")
    _z49_inside_entry(9, 0, "Głębokość montażu", "lid_inside_usb_depth")
    _z49_inside_entry(9, 2, "Pozycja Z od dachu", "lid_inside_usb_z_from_roof")
    _z49_inside_entry(10, 0, "Grubość ścian", "lid_inside_usb_wall")
    _z49_inside_entry(10, 2, "Grubość półki", "lid_inside_usb_floor_th")
    _z49_inside_entry(11, 0, "Kanał przewodów W", "lid_inside_usb_wire_w")
    _z49_inside_entry(11, 2, "Kanał przewodów H", "lid_inside_usb_wire_h")

    self.z49_lid_inside_status = ttk.Label(
        self.z49_lid_inside_frame,
        text="Tryb wzorcowy LID — wartości widoczne, lecz zablokowane do czasu włączenia generatora.",
        foreground="#8A4B08", wraplength=390, justify="left",
    )
    self.z49_lid_inside_status.grid(
        row=12, column=0, columnspan=4, sticky="ew", padx=2, pady=(5, 2)
    )
    ttk.Button(
        self.z49_lid_inside_frame,
        text="PRZYWRÓĆ SPRAWDZONE WYMIARY LID INSIDE Z46",
        command=lambda: getattr(self, "_restore_z49_lid_inside_values", lambda: None)(),
    ).grid(row=13, column=0, columnspan=4, sticky="ew", padx=2, pady=(3, 1))

    tft_details = ttk.Frame(tft_parent)
    tft_details.pack(anchor="nw", fill="x")

    display_frame = self.blue_label_frame(tft_details, text="TFT — 3. WYMIARY I POZYCJA", padding=8)
    display_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    static_flags = ttk.Frame(display_frame)
    static_flags.grid(row=0, column=0, columnspan=4, sticky="ew", padx=3, pady=(0, 6))
    ttk.Label(
        static_flags,
        text="Elementy dodatkowe (słupki, docisk, ramka) wybierasz raz — w sekcji 2 u góry.",
        wraplength=390, justify="left", foreground="#555555",
    ).grid(row=0, column=0, sticky="ew", pady=1)

    lcd_lid_hint = self.blue_label_frame(display_frame, text="Grubość pokrywki w obszarze wyświetlacza", padding=6)
    lcd_lid_hint.grid(row=1, column=0, columnspan=6, sticky="ew", padx=3, pady=(0, 8))
    for col in range(6):
        lcd_lid_hint.columnconfigure(col, weight=1)

    ttk.Label(
        lcd_lid_hint,
        text="Grubość pokrywki jest liczona od jej górnej powierzchni do spodu. Okno wyświetlacza jest wycięciem na wylot.",
        wraplength=420,
        justify="left"
    ).grid(row=1, column=0, columnspan=6, sticky="w", padx=3, pady=(0, 6))

    ttk.Button(lcd_lid_hint, text="Ustaw 2,0 mm", command=lambda: self.set_lid_thickness_quick(2.0)).grid(row=2, column=0, sticky="ew", padx=3, pady=2)
    ttk.Button(lcd_lid_hint, text="Przejdź do pola grubości pokrywki", command=self.focus_lid_thickness_field).grid(row=3, column=0, columnspan=3, sticky="ew", padx=3, pady=2)
    ttk.Button(lcd_lid_hint, text="Ustaw 2,4 mm", command=lambda: self.set_lid_thickness_quick(2.4)).grid(row=2, column=1, sticky="ew", padx=3, pady=2)
    ttk.Button(lcd_lid_hint, text="Ustaw 3,0 mm", command=lambda: self.set_lid_thickness_quick(3.0)).grid(row=2, column=2, sticky="ew", padx=3, pady=2)

    # W1746B3Z1A: czytelny układ parametrów TFT w wąskim panelu.
    # Wcześniej nagłówki sekcji i pierwsze pola miały te same numery wierszy,
    # przez co etykiety nachodziły na Entry. Lokalny helper nie zmienia logiki
    # parametrów — tylko daje stałą kolumnę opisu, wartości i jednostki.
    display_frame.columnconfigure(0, weight=1, minsize=205)
    display_frame.columnconfigure(1, weight=0, minsize=66)
    display_frame.columnconfigure(2, weight=0, minsize=30)
    display_frame.columnconfigure(3, weight=0)

    def _add_display_entry(row, label, key, unit="mm", width=8):
        label_widget = ttk.Label(
            display_frame, text=label, anchor="w", justify="left", wraplength=202
        )
        label_widget.grid(row=row, column=0, sticky="ew", padx=(3, 6), pady=3)
        self.attach_field_tooltip(label_widget, self.get_field_tooltip_text(key, label))

        shared_var = getattr(self, "z48_tft_pocket_vars", {}).get(key)
        entry = ttk.Entry(display_frame, width=width, textvariable=shared_var)
        entry.grid(row=row, column=1, sticky="w", padx=(0, 2), pady=3)
        self.attach_field_tooltip(entry, self.get_field_tooltip_text(key, label))

        unit_text = self.get_param_unit_label(key, unit)
        ttk.Label(display_frame, text=unit_text, width=3, anchor="w").grid(
            row=row, column=2, sticky="w", padx=(0, 3), pady=3
        )
        self.entries[key] = entry
        # W1746B3Z1A5: pola ramki są parametrami geometrycznymi. Wcześniej
        # wpisanie nowej głębokości/pozycji wypustek nie wymuszało odświeżenia,
        # więc użytkownik widział starą geometrię aż do kolejnej niezależnej akcji.
        def _bezel_geometry_changed(_event=None):
            try:
                self.update_display_bezel_fit_status()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.schedule_preview_update(delay=30)
            except TypeError:
                try:
                    self.schedule_preview_update()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        entry.bind("<KeyRelease>", _bezel_geometry_changed, add="+")
        entry.bind("<FocusOut>", _bezel_geometry_changed, add="+")
        # R9.3B: zmiana głównego anchoru lub gabarytu TFT z klawiatury ma
        # ten sam kontrakt co drag/preset.  Snapshot z FocusIn pozwala
        # policzyć delta i zachować wzajemne offsety całego zespołu.
        if key in {
            "lid_display_x", "lid_display_y",
            "lid_display_window_w", "lid_display_window_h",
            "lid_display_pocket_w", "lid_display_pocket_h",
        }:
            entry.bind(
                "<FocusIn>",
                lambda _e, _k=key: getattr(self, "_r9_3b_capture_tft_edit", lambda *_a, **_kw: None)(_k),
                add="+",
            )
            entry.bind(
                "<FocusOut>",
                lambda _e, _k=key: getattr(self, "_r9_3b_commit_tft_edit", lambda *_a, **_kw: None)(_k),
                add="+",
            )
            entry.bind(
                "<Return>",
                lambda _e, _k=key: getattr(self, "_r9_3b_commit_tft_edit", lambda *_a, **_kw: None)(_k),
                add="+",
            )
        try:
            self.ensure_parameter_undo_widget_bound(entry, key)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.register_setting_search_item(key, label, entry)
            self.register_setting_search_item(key, label, label_widget)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return entry

    # W1746B3Z1A13: porządki UI sekcji TFT/LID — pełne etykiety, stałe pola i czytelne zawijanie.
    ttk.Label(display_frame, text="OKNO — położenie i rozmiar", font=("TkDefaultFont", 9, "bold")).grid(
        row=3, column=0, columnspan=3, sticky="w", padx=3, pady=(4, 2)
    )
    _add_display_entry(4, "Środek okna X", "lid_display_x")
    _add_display_entry(5, "Środek okna Y", "lid_display_y")
    _add_display_entry(6, "Szerokość otworu ekranu", "lid_display_window_w")
    _add_display_entry(7, "Wysokość otworu ekranu", "lid_display_window_h")

    ttk.Separator(display_frame, orient="horizontal").grid(row=8, column=0, columnspan=3, sticky="ew", padx=3, pady=7)
    ttk.Label(display_frame, text="RAMKA / KIESZEŃ — położenie i rozmiar", font=("TkDefaultFont", 9, "bold")).grid(
        row=9, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 2)
    )
    _add_display_entry(10, "Środek ramki/kieszeni X", "lid_display_frame_x")
    _add_display_entry(11, "Środek ramki/kieszeni Y", "lid_display_frame_y")
    _add_display_entry(12, "Szerokość kieszeni modułu", "lid_display_pocket_w")
    _add_display_entry(13, "Wysokość kieszeni modułu", "lid_display_pocket_h")
    _add_display_entry(14, "Głębokość kieszeni modułu", "lid_display_pocket_depth")
    _add_display_entry(15, "Szerokość ścianki ramki", "lid_display_frame_wall")

    def _restore_printed_z46_tft_values():
        values = {
            "lid_display_x": 0.0,
            "lid_display_y": 15.0,
            "lid_display_frame_x": -3.0,
            "lid_display_frame_y": 15.0,
            "lid_display_window_w": 38.0,
            "lid_display_window_h": 32.0,
            "lid_display_pocket_w": 47.0,
            "lid_display_pocket_h": 35.0,
            "lid_display_pocket_depth": 3.0,
            "lid_display_frame_wall": 1.0,
        }
        for key, value in values.items():
            entry = self.entries.get(key)
            if entry is None:
                continue
            entry.delete(0, "end")
            entry.insert(0, str(value))
        try:
            self.schedule_preview_update(delay=40)
        except TypeError:
            self.schedule_preview_update()

    self._restore_z46_tft_values = _restore_printed_z46_tft_values

    def _restore_printed_z46_lid_inside_values():
        values = {
            "lid_inside_tft_zero_x": 0.0,
            "lid_inside_tft_zero_y": 15.0,
            "lid_inside_tft_zero_outer_w": 56.8,
            "lid_inside_tft_zero_outer_h": 47.2,
            "lid_inside_tft_zero_depth": 8.4,
            "lid_inside_tft_zero_wall": 1.6,
            "lid_inside_tft_zero_floor_th": 1.5,
            "lid_inside_tft_zero_top_gap": 0.9,
            "lid_inside_usb_x": -14.0,
            "lid_inside_usb_y": 40.7,
            "lid_inside_usb_inner_w": 21.0,
            "lid_inside_usb_inner_h": 8.0,
            "lid_inside_usb_depth": 15.5,
            "lid_inside_usb_z_from_roof": 8.4,
            "lid_inside_usb_wall": 1.4,
            "lid_inside_usb_floor_th": 1.4,
            "lid_inside_usb_wire_w": 5.0,
            "lid_inside_usb_wire_h": 3.0,
        }
        for key, value in values.items():
            entry = self.entries.get(key)
            if entry is None:
                continue
            entry.delete(0, "end")
            entry.insert(0, str(value))
        try:
            self.schedule_preview_update(delay=40)
        except TypeError:
            self.schedule_preview_update()

    self._restore_z49_lid_inside_values = _restore_printed_z46_lid_inside_values

    ttk.Button(
        display_frame,
        text="Przywróć wymiary kieszeni z udanego wydruku Z46",
        command=_restore_printed_z46_tft_values,
    ).grid(row=16, column=0, columnspan=3, sticky="ew", padx=3, pady=(7, 3))

    ttk.Separator(display_frame, orient="horizontal").grid(row=17, column=0, columnspan=3, sticky="ew", padx=3, pady=7)
    ttk.Label(display_frame, text="SŁUPKI — położenie grupy", font=("TkDefaultFont", 9, "bold")).grid(
        row=18, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 2)
    )
    _add_display_entry(19, "Środek grupy słupków X", "lid_display_posts_x")
    _add_display_entry(20, "Środek grupy słupków Y", "lid_display_posts_y")
    _add_display_entry(21, "Średnica słupków wyświetlacza", "lid_display_post_d")
    _add_display_entry(22, "Średnica otworów pod śruby", "lid_display_screw_d")
    _add_display_entry(23, "Wysokość słupków wyświetlacza", "lid_display_post_h")
    _add_display_entry(24, "Rozstaw słupków w osi X", "lid_display_screw_spacing_x")
    _add_display_entry(25, "Rozstaw słupków w osi Y", "lid_display_screw_spacing_y")

    ttk.Button(
        display_frame,
        text="Dopasuj mocowanie do okna (bez zmiany pozycji)",
        command=self.autofit_display_mount_from_window
    ).grid(row=27, column=0, columnspan=3, sticky="ew", padx=3, pady=(8, 4))

    ttk.Label(
        display_frame,
        text="Okno, kieszeń, słupki i ramka zachowują własne offsety X/Y, ale przeciąganie TFT w podglądzie przesuwa cały zespół razem.",
        wraplength=360,
        justify="left"
    ).grid(row=28, column=0, columnspan=3, sticky="ew", padx=3, pady=(0, 4))

    tilt = self.blue_label_frame(tft_details, text="TFT RUCHOMY — 5. KLAPKA, ZAWIAS I MOCOWANIE", padding=8)
    tilt.pack(anchor="nw", fill="x", pady=(8, 0))
    for _col in range(4): tilt.columnconfigure(_col, weight=1)
    self.tilting_display_enabled_var = tk.BooleanVar(value=False)
    self.tilting_display_auto_fit_var = tk.BooleanVar(value=True)
    self.tilting_display_source_var = tk.StringVar(value="TFT Z PROJEKTU")
    self.tilting_display_mode_var = tk.StringVar(value="PODNIESIONY")
    self.tilting_display_angle_var = tk.DoubleVar(value=35.0)
    self.tilting_display_position_var = tk.StringVar(value="AUTO")
    self.tilting_display_window_w_var = tk.DoubleVar(value=38.0)
    self.tilting_display_window_h_var = tk.DoubleVar(value=18.0)
    self.tilting_display_panel_margin_var = tk.DoubleVar(value=6.0)
    self.tilting_display_panel_thickness_var = tk.DoubleVar(value=2.2)
    self.tilting_display_support_width_var = tk.DoubleVar(value=4.0)
    self.tilting_display_cable_slot_w_var = tk.DoubleVar(value=8.0)
    self.tilting_display_cable_slot_h_var = tk.DoubleVar(value=2.4)
    self.tilting_display_lock_notch_var = tk.BooleanVar(value=True)
    self.tilting_display_hinge_pin_d_var = tk.DoubleVar(value=2.4)
    self.tilting_display_hinge_clearance_var = tk.DoubleVar(value=0.25)
    # A50H13: fizyczny montaż osi H8 po wydruku — pin wchodzi przez bok LID.
    self.tilting_display_hinge_pin_entry_side_var = tk.StringVar(value="PRAWA")
    self.tilting_display_mount_hole_d_var = tk.DoubleVar(value=3.0)
    # A50H / A50F PRO: kompletny system mocowania TFT w ruchomej klapce.
    self.tilting_display_mount_mode_var = tk.StringVar(value="AUTO")
    self.tilting_display_retainer_thickness_var = tk.DoubleVar(value=1.8)
    self.tilting_display_retainer_screw_d_var = tk.DoubleVar(value=2.0)
    self.tilting_display_retainer_clearance_var = tk.DoubleVar(value=0.30)
    self.tilting_display_retainer_overlap_var = tk.DoubleVar(value=1.6)
    # A50H / A50G: finalne pasowanie PCB i odciążenie przewodu.
    self.tilting_display_pcb_clearance_var = tk.DoubleVar(value=0.30)
    self.tilting_display_locator_enabled_var = tk.BooleanVar(value=True)
    self.tilting_display_locator_clearance_var = tk.DoubleVar(value=0.18)
    self.tilting_display_strain_relief_enabled_var = tk.BooleanVar(value=True)
    # A50H9: trzy pełnoprawne warianty mechaniki ruchomego TFT.
    self.tilting_display_lid_integration_mode_var = tk.StringVar(value="ZLICOWANY Z LID — H8")
    self.tilting_display_lid_flush_gap_var = tk.DoubleVar(value=0.45)
    self.tilting_display_hinge_motion_clearance_var = tk.DoubleVar(value=0.40)

    ttk.Label(tilt, text="Ruchomy TFT jest aktywowany przez wybór powyżej.", foreground="#555555").grid(row=0, column=0, columnspan=2, sticky="w", padx=2, pady=(0, 3))
    ttk.Checkbutton(tilt, text="Sprawdź dopasowanie do LID", variable=self.tilting_display_auto_fit_var).grid(row=0, column=2, columnspan=2, sticky="w", padx=2, pady=(0, 3))
    ttk.Label(tilt, text="Tryb").grid(row=1, column=0, sticky="w", padx=2, pady=2)
    ttk.Combobox(tilt, textvariable=self.tilting_display_mode_var, values=["ZAMKNIĘTY", "PODNIESIONY"], state="readonly", width=14).grid(row=1, column=1, sticky="ew", padx=2, pady=2)
    ttk.Label(tilt, text="Kąt [°]").grid(row=1, column=2, sticky="w", padx=2, pady=2)
    self.tilting_display_angle_entry = ttk.Entry(tilt, textvariable=self.tilting_display_angle_var, width=8)
    self.tilting_display_angle_entry.grid(row=1, column=3, sticky="ew", padx=2, pady=2)

    # Z97: kąt ruchomego TFT musi natychmiast odświeżać również techniczny rzut 2D.
    # Mini3D już korzystał z bieżącej wartości, ale Canvas 2D pozostawał w cache
    # z ostatnim stanem (najczęściej 0°). Debounce nie uruchamia dokładnego SCAD.
    def _queue_tilting_tft_2d_refresh(*_args):
        try:
            pending = getattr(self, "_tilting_tft_2d_refresh_after_id", None)
            if pending is not None:
                self.after_cancel(pending)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        def _run():
            self._tilting_tft_2d_refresh_after_id = None
            try:
                self.schedule_preview_update(delay=24, live=False)
            except Exception:
                try:
                    self.request_preview_refresh(reason="tilting_tft_2d", immediate=False)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self._tilting_tft_2d_refresh_after_id = self.after(35, _run)
        except Exception:
            _run()

    for _visual_tft_var in (
        self.tilting_display_angle_var,
        self.tilting_display_mode_var,
        self.tilting_display_position_var,
    ):
        try:
            _visual_tft_var.trace_add("write", _queue_tilting_tft_2d_refresh)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.tilting_display_angle_entry.bind("<Return>", lambda _e: _queue_tilting_tft_2d_refresh(), add="+")
    self.tilting_display_angle_entry.bind("<FocusOut>", lambda _e: _queue_tilting_tft_2d_refresh(), add="+")

    ttk.Label(tilt, text="Pozycja").grid(row=2, column=0, sticky="w", padx=2, pady=2)
    ttk.Combobox(tilt, textvariable=self.tilting_display_position_var, values=["AUTO", "UPPER_LEFT", "UPPER_CENTER"], state="readonly", width=14).grid(row=2, column=1, sticky="ew", padx=2, pady=2)
    ttk.Label(tilt, text="Wycięcie ekranu W × H").grid(row=2, column=2, sticky="w", padx=2, pady=2)
    size_row = ttk.Frame(tilt)
    size_row.grid(row=2, column=3, sticky="ew", padx=2, pady=2)
    size_row.columnconfigure(0, weight=1); size_row.columnconfigure(2, weight=1)
    ttk.Entry(size_row, textvariable=self.tilting_display_window_w_var, width=6).grid(row=0, column=0, sticky="ew")
    ttk.Label(size_row, text="×").grid(row=0, column=1, padx=2)
    ttk.Entry(size_row, textvariable=self.tilting_display_window_h_var, width=6).grid(row=0, column=2, sticky="ew")

    ttk.Label(tilt, text="Margines panelu").grid(row=3, column=0, sticky="w", padx=2, pady=2)
    ttk.Entry(tilt, textvariable=self.tilting_display_panel_margin_var, width=8).grid(row=3, column=1, sticky="ew", padx=2, pady=2)
    ttk.Label(tilt, text="Grubość / wspornik").grid(row=3, column=2, sticky="w", padx=2, pady=2)
    hw_row = ttk.Frame(tilt)
    hw_row.grid(row=3, column=3, sticky="ew", padx=2, pady=2)
    hw_row.columnconfigure(0, weight=1); hw_row.columnconfigure(2, weight=1)
    ttk.Entry(hw_row, textvariable=self.tilting_display_panel_thickness_var, width=6).grid(row=0, column=0, sticky="ew")
    ttk.Label(hw_row, text="/").grid(row=0, column=1, padx=2)
    ttk.Entry(hw_row, textvariable=self.tilting_display_support_width_var, width=6).grid(row=0, column=2, sticky="ew")

    ttk.Checkbutton(tilt, text="Blokada ramki TFT 45° — 2 strony (FDM)", variable=self.tilting_display_lock_notch_var).grid(row=4, column=0, sticky="w", padx=2, pady=(3, 1))
    ttk.Label(tilt, text="Kanał przewodu W / gł.").grid(row=4, column=2, sticky="w", padx=2, pady=(3, 1))
    cable_row = ttk.Frame(tilt)
    cable_row.grid(row=4, column=3, sticky="ew", padx=2, pady=(3, 1))
    cable_row.columnconfigure(0, weight=1); cable_row.columnconfigure(2, weight=1)
    ttk.Entry(cable_row, textvariable=self.tilting_display_cable_slot_w_var, width=6).grid(row=0, column=0, sticky="ew")
    ttk.Label(cable_row, text="/").grid(row=0, column=1, padx=2)
    ttk.Entry(cable_row, textvariable=self.tilting_display_cable_slot_h_var, width=6).grid(row=0, column=2, sticky="ew")

    ttk.Label(tilt, text="Oś zawiasu Ø / luz").grid(row=5, column=0, sticky="w", padx=2, pady=(3, 1))
    hinge_row = ttk.Frame(tilt)
    hinge_row.grid(row=5, column=1, sticky="ew", padx=2, pady=(3, 1))
    hinge_row.columnconfigure(0, weight=1); hinge_row.columnconfigure(2, weight=1)
    ttk.Entry(hinge_row, textvariable=self.tilting_display_hinge_pin_d_var, width=6).grid(row=0, column=0, sticky="ew")
    ttk.Label(hinge_row, text="/").grid(row=0, column=1, padx=2)
    ttk.Entry(hinge_row, textvariable=self.tilting_display_hinge_clearance_var, width=6).grid(row=0, column=2, sticky="ew")
    ttk.Label(hinge_row, text="Pin od").grid(row=1, column=0, sticky="w", pady=(3,0))
    self.tilting_display_hinge_pin_entry_side_combo = ttk.Combobox(
        hinge_row, textvariable=self.tilting_display_hinge_pin_entry_side_var,
        values=["PRAWA", "LEWA"], state="readonly", width=7,
    )
    self.tilting_display_hinge_pin_entry_side_combo.grid(row=1, column=1, columnspan=2, sticky="ew", pady=(3,0))
    ttk.Label(tilt, text="Baza zawiasu").grid(row=5, column=2, sticky="w", padx=2, pady=(3, 1))
    self.tilting_display_hinge_base_status_label = ttk.Label(tilt, text="zintegrowana z LID — bez śrub", foreground="#555555")
    self.tilting_display_hinge_base_status_label.grid(row=5, column=3, sticky="ew", padx=2, pady=(3, 1))

    ttk.Label(tilt, text="Źródło wymiarów TFT").grid(row=6, column=0, sticky="w", padx=2, pady=(4, 1))
    self.tilting_display_source_combo = ttk.Combobox(
        tilt, textvariable=self.tilting_display_source_var,
        values=["TFT Z PROJEKTU", "RĘCZNIE"], state="readonly", width=14,
    )
    self.tilting_display_source_combo.grid(row=6, column=1, sticky="ew", padx=2, pady=(4, 1))
    ttk.Button(tilt, text="ODŚWIEŻ Z PROJEKTU", command=self.sync_tilting_display_from_project).grid(row=6, column=2, columnspan=2, sticky="ew", padx=2, pady=(4, 1))

    # A50F: wybór sposobu mocowania. AUTO wykorzystuje prawdziwe otwory TFT,
    # a gdy ich układ nie jest bezpieczny — automatycznie tworzy ramkę dociskową.
    ttk.Label(tilt, text="Mocowanie TFT").grid(row=7, column=0, sticky="w", padx=2, pady=(4,1))
    self.tilting_display_mount_mode_combo = ttk.Combobox(
        tilt, textvariable=self.tilting_display_mount_mode_var,
        values=["AUTO", "ŚRUBY Z PROJEKTU", "RAMKA DOCISKOWA"], state="readonly", width=14,
    )
    self.tilting_display_mount_mode_combo.grid(row=7, column=1, sticky="ew", padx=2, pady=(4,1))
    ttk.Label(tilt, text="Docisk: gr. / śruba Ø").grid(row=7, column=2, sticky="w", padx=2, pady=(4,1))
    ret_row = ttk.Frame(tilt); ret_row.grid(row=7, column=3, sticky="ew", padx=2, pady=(4,1))
    ret_row.columnconfigure(0,weight=1); ret_row.columnconfigure(2,weight=1)
    ttk.Entry(ret_row,textvariable=self.tilting_display_retainer_thickness_var,width=6).grid(row=0,column=0,sticky="ew")
    ttk.Label(ret_row,text="/").grid(row=0,column=1,padx=2)
    ttk.Entry(ret_row,textvariable=self.tilting_display_retainer_screw_d_var,width=6).grid(row=0,column=2,sticky="ew")
    ttk.Label(
        ret_row, text="FRONT CZYSTY · otwory śrub tylko od tyłu", foreground="#1f6d3a"
    ).grid(row=1,column=0,columnspan=3,sticky="w",pady=(2,0))

    ttk.Label(tilt, text="Luz kieszeni / prowadnik [mm]").grid(row=8, column=0, sticky="w", padx=2, pady=(4,1))
    fit_row = ttk.Frame(tilt); fit_row.grid(row=8, column=1, sticky="ew", padx=2, pady=(4,1))
    fit_row.columnconfigure(0,weight=1); fit_row.columnconfigure(2,weight=1)
    ttk.Entry(fit_row,textvariable=self.tilting_display_pcb_clearance_var,width=6).grid(row=0,column=0,sticky="ew")
    ttk.Label(fit_row,text="/").grid(row=0,column=1,padx=2)
    ttk.Entry(fit_row,textvariable=self.tilting_display_locator_clearance_var,width=6).grid(row=0,column=2,sticky="ew")
    pro_flags = ttk.Frame(tilt); pro_flags.grid(row=8, column=2, columnspan=2, sticky="ew", padx=2, pady=(4,1))
    _tft_locator_check = ttk.Checkbutton(pro_flags,text="Pozycjonery PCB",variable=self.tilting_display_locator_enabled_var)
    _tft_strain_check = ttk.Checkbutton(pro_flags,text="Odciążenie przewodu S",variable=self.tilting_display_strain_relief_enabled_var)
    _tft_locator_check.pack(side="left",padx=(0,8))
    _tft_strain_check.pack(side="left")

    ttk.Label(tilt, text="Konstrukcja klapki").grid(row=9, column=0, sticky="w", padx=2, pady=(4,1))
    self.tilting_display_lid_integration_mode_combo = ttk.Combobox(
        tilt, textvariable=self.tilting_display_lid_integration_mode_var,
        values=[
            "A50B — OSOBNA BAZA ZAWIASU",
            "H7 — NA POKRYWCE / ZAWIAS W LID",
            "ZLICOWANY Z LID — H8",
        ], state="readonly", width=14,
    )
    self.tilting_display_lid_integration_mode_combo.grid(row=9, column=1, columnspan=3, sticky="ew", padx=2, pady=(4,1))

    self.tilting_display_lid_flush_gap_label = ttk.Label(tilt, text="Szczelina klapka ↔ LID [mm]")
    self.tilting_display_lid_flush_gap_label.grid(row=10, column=0, sticky="w", padx=2, pady=(4,1))
    self.tilting_display_lid_flush_gap_entry = ttk.Entry(tilt, textvariable=self.tilting_display_lid_flush_gap_var, width=8)
    self.tilting_display_lid_flush_gap_entry.grid(row=10, column=1, sticky="ew", padx=2, pady=(4,1))
    self.tilting_display_hinge_motion_clearance_label = ttk.Label(tilt, text="Luz ruchu zawiasu [mm]")
    self.tilting_display_hinge_motion_clearance_label.grid(row=10, column=2, sticky="w", padx=2, pady=(4,1))
    self.tilting_display_hinge_motion_clearance_entry = ttk.Entry(tilt, textvariable=self.tilting_display_hinge_motion_clearance_var, width=8)
    self.tilting_display_hinge_motion_clearance_entry.grid(row=10, column=3, sticky="ew", padx=2, pady=(4,1))
    self.tilting_display_lid_integration_status = ttk.Label(tilt, text="LICUJE Z POWIERZCHNIĄ LID", foreground="#146C2E")

    self.tilting_display_lid_integration_help = ttk.Label(
        tilt,
        text="A50H9: wybierz A50B z osobną bazą, H7 z zawiasem integralnym nad LID albo H8 z klapką zlicowaną z dachem.",
        foreground="#555555", wraplength=430, justify="left",
    )
    self.tilting_display_lid_integration_help.grid(row=11, column=0, columnspan=4, sticky="ew", padx=2, pady=(4, 0))
    self.tilting_display_fit_status = ttk.Label(tilt, text="AUTO SYNC TFT: oczekiwanie na dane projektu…", foreground="#8A4B08", wraplength=430, justify="left")
    self.tilting_display_fit_status.grid(row=12, column=0, columnspan=4, sticky="ew", padx=2, pady=(3, 0))
    tilt_export = ttk.Frame(tilt)
    tilt_export.grid(row=13, column=0, columnspan=4, sticky="ew", pady=(5, 0))
    for _c in range(4): tilt_export.columnconfigure(_c, weight=1)
    _tft_export_panel = ttk.Button(tilt_export, text="STL KLAPKA", command=self.export_tilting_display_panel_stl)
    _tft_export_retainer = ttk.Button(tilt_export, text="STL DOCISK TFT", command=self.export_tilting_display_retainer_stl)
    _tft_export_lid = ttk.Button(tilt_export, text="STL LID", command=self.export_tilting_display_lid_stl)
    _tft_export_pin = ttk.Button(tilt_export, text="STL PIN", command=self.export_tilting_display_pin_stl)
    _tft_export_panel.grid(row=0, column=0, sticky="ew", padx=(0,2))
    _tft_export_retainer.grid(row=0, column=1, sticky="ew", padx=2)
    _tft_export_lid.grid(row=0, column=2, sticky="ew", padx=2)
    _tft_export_pin.grid(row=0, column=3, sticky="ew", padx=(2,0))

    self.tilting_display_base_export_button = ttk.Button(tilt_export, text="STL BAZA A50B", command=self.export_tilting_display_base_stl)
    self.tilting_display_base_export_button.grid(row=1, column=0, sticky="ew", padx=(0,2), pady=(4,0))
    _tft_export_set = ttk.Button(tilt_export, text="STL KLAPKA+DOCISK+PIN", command=self.export_tilting_display_set_stl)
    _tft_export_section = ttk.Button(tilt_export, text="PRZEKRÓJ TFT — MONTAŻ", command=self.open_tilting_display_section_in_openscad)
    _tft_export_set.grid(row=1, column=1, sticky="ew", padx=2, pady=(4,0))
    _tft_export_section.grid(row=1, column=2, columnspan=2, sticky="ew", padx=(2,0), pady=(4,0))

    tft_ready = self.blue_label_frame(tilt, text="TFT — GOTOWOŚĆ DO DRUKU", padding=6)
    tft_ready.grid(row=14, column=0, columnspan=4, sticky="ew", padx=2, pady=(7, 0))
    for _c in range(3): tft_ready.columnconfigure(_c, weight=1)
    self.tft_print_readiness_status_label = ttk.Label(
        tft_ready, text="NIE SPRAWDZONO · kontrola działa na żądanie", foreground="#666666",
        wraplength=430, justify="left",
    )
    self.tft_print_readiness_status_label.grid(row=0, column=0, columnspan=3, sticky="ew", padx=2, pady=(0,5))
    _tft_ready_check = ttk.Button(tft_ready, text="SPRAWDŹ GOTOWOŚĆ", command=self.check_tilting_display_print_readiness)
    _tft_ready_preview = ttk.Button(tft_ready, text="PODGLĄD MONTAŻU", command=self.open_tilting_display_assembly_preview)
    _tft_ready_package = ttk.Button(tft_ready, text="PACZKA DO DRUKU TFT", command=self.export_tilting_display_print_package)
    _tft_ready_check.grid(row=1, column=0, sticky="ew", padx=(0,2))
    _tft_ready_preview.grid(row=1, column=1, sticky="ew", padx=2)
    _tft_ready_package.grid(row=1, column=2, sticky="ew", padx=(2,0))

    tft_cal = self.blue_label_frame(tilt, text="TFT — TEST WYDRUKU / KALIBRACJA", padding=6)
    tft_cal.grid(row=15, column=0, columnspan=4, sticky="ew", padx=2, pady=(7, 0))
    for _c in range(3): tft_cal.columnconfigure(_c, weight=1)
    _tft_cal_help = ttk.Label(
        tft_cal,
        text=(
            "NAJPIERW wydrukuj małą próbkę, NIE cały LID. Test sprawdza kolejno: "
            "1) pasowanie PCB, 2) pin/zawias, 3) śrubę docisku, 4) przewód, "
            "5) dla H8 szczelinę klapka↔LID, 6) rzeczywisty ruch ramienia H14 0–90°. Drukuj 100% i tymi samymi ustawieniami co część finalna."
        ),
        foreground="#3B4C5A", wraplength=430, justify="left",
    )
    _tft_cal_help.grid(row=0, column=0, columnspan=3, sticky="ew", padx=2, pady=(0,5))
    _tft_cal_how = ttk.Button(tft_cal, text="JAK WYKONAĆ TEST?", command=self.show_tilting_display_calibration_instructions)
    _tft_cal_preview = ttk.Button(tft_cal, text="PODGLĄD TESTU", command=self.open_tilting_display_calibration_test_in_openscad)
    _tft_cal_stl = ttk.Button(tft_cal, text="STL TESTU TFT", command=self.export_tilting_display_calibration_test)
    _tft_cal_how.grid(row=1, column=0, sticky="ew", padx=(0,2))
    _tft_cal_preview.grid(row=1, column=1, sticky="ew", padx=2)
    _tft_cal_stl.grid(row=1, column=2, sticky="ew", padx=(2,0))

    def _mark_tft_print_readiness_stale(*_args):
        try:
            self.tft_print_readiness_status_label.configure(
                text="ZMIENIONO PARAMETRY · kliknij SPRAWDŹ GOTOWOŚĆ",
                foreground="#666666",
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    for _readiness_var in (
        self.tilting_display_window_w_var, self.tilting_display_window_h_var,
        self.tilting_display_panel_margin_var, self.tilting_display_panel_thickness_var,
        self.tilting_display_support_width_var, self.tilting_display_cable_slot_w_var,
        self.tilting_display_cable_slot_h_var, self.tilting_display_hinge_pin_d_var,
        self.tilting_display_hinge_clearance_var, self.tilting_display_hinge_pin_entry_side_var,
        self.tilting_display_mount_mode_var,
        self.tilting_display_retainer_thickness_var, self.tilting_display_retainer_screw_d_var,
        self.tilting_display_pcb_clearance_var, self.tilting_display_locator_enabled_var,
        self.tilting_display_locator_clearance_var, self.tilting_display_strain_relief_enabled_var,
        self.tilting_display_lid_integration_mode_var, self.tilting_display_lid_flush_gap_var,
        self.tilting_display_hinge_motion_clearance_var,
    ):
        try:
            _readiness_var.trace_add("write", _mark_tft_print_readiness_stale)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    _tft_engineering_note = ttk.Label(
        tilt,
        text="A50H15S: oba otwory osi w uszach zawiasu są pełnymi przelotami — po złączeniu ramion z uszami kanał jest ponownie czyszczony. Kanał w LID biegnie teraz przez całą długość roboczą osi, więc pręt można rzeczywiście wsunąć od zewnątrz. A50H15: front klapki H8 pozostaje pełną prostokątną ramką i nie ma otworów śrubowych — jedynym otworem od frontu jest aktywne okno LCD. Wszystkie otwory mocujące są ślepe i dostępne wyłącznie od tyłu. A50H14: Uszy zawiasu są opuszczone pod dolną krawędź jak w referencji, a gruby tył dochodzi do osi tylko dwoma wąskimi ramionami. LID ma kieszeń trajektorii ruchu 0–105° i boczne wsuwanie pinu. SPRAWDŹ GOTOWOŚĆ kontroluje geometrię, TFT, zawias, przewód, mocowanie i listę części bez uruchamiania OpenSCAD. PODGLĄD MONTAŻU pokazuje rozstrzelony zestaw. PACZKA DO DRUKU wymaga zaliczonej kontroli i przed eksportem pokazuje dokładną listę STL.",
        foreground="#555555", wraplength=430, justify="left",
    )
    _tft_engineering_note.grid(row=16, column=0, columnspan=4, sticky="ew", padx=2, pady=(6, 0))

    # R9.6D: wąski lewy panel ma prawdziwy tryb kompaktowy, zamiast ucinać
    # napisy w przyciskach. Przyciski przechodzą do mniejszej liczby kolumn,
    # a opisy łamią się do realnej szerokości sekcji ruchomego TFT.
    _r96d_layout_state = {"compact": None}

    def _r96d_apply_tilting_compact_layout(event=None):
        try:
            panel_width = int(getattr(event, "width", 0) or tilt.winfo_width() or 0)
            if panel_width <= 1:
                return
            metrics = resolve_tft_left_panel_layout(panel_width)
            wrap = metrics["wrap_main"]
            self.tilting_display_lid_integration_help.configure(wraplength=wrap)
            self.tilting_display_fit_status.configure(wraplength=wrap)
            self.tft_print_readiness_status_label.configure(wraplength=metrics["wrap_nested"])
            _tft_cal_help.configure(wraplength=metrics["wrap_nested"])
            _tft_engineering_note.configure(wraplength=wrap)

            compact = metrics["compact"]
            if _r96d_layout_state["compact"] is compact:
                return
            _r96d_layout_state["compact"] = compact

            base_visible = bool(self.tilting_display_base_export_button.grid_info())
            if compact:
                # Export STL: dwa czytelne przyciski w wierszu; długie akcje pełną szerokością.
                _tft_export_panel.grid_configure(row=0, column=0, columnspan=2, padx=(0,2), pady=(0,2))
                _tft_export_retainer.grid_configure(row=0, column=2, columnspan=2, padx=(2,0), pady=(0,2))
                _tft_export_lid.grid_configure(row=1, column=0, columnspan=2, padx=(0,2), pady=2)
                _tft_export_pin.grid_configure(row=1, column=2, columnspan=2, padx=(2,0), pady=2)
                self.tilting_display_base_export_button.grid_configure(row=2, column=0, columnspan=2, padx=(0,2), pady=(2,0))
                _tft_export_set.grid_configure(row=2, column=2, columnspan=2, padx=(2,0), pady=(2,0))
                _tft_export_section.grid_configure(row=3, column=0, columnspan=4, padx=0, pady=(4,0))

                # Gotowość i kalibracja: jeden pełny przycisk na wiersz.
                for row, widget in enumerate((_tft_ready_check, _tft_ready_preview, _tft_ready_package), start=1):
                    widget.grid_configure(row=row, column=0, columnspan=3, sticky="ew", padx=0, pady=(0 if row == 1 else 2, 0))
                for row, widget in enumerate((_tft_cal_how, _tft_cal_preview, _tft_cal_stl), start=1):
                    widget.grid_configure(row=row, column=0, columnspan=3, sticky="ew", padx=0, pady=(0 if row == 1 else 2, 0))

                # Dwa przełączniki PRO ustawiamy pionowo, gdy nie mieszczą się obok siebie.
                _tft_locator_check.pack_forget(); _tft_strain_check.pack_forget()
                _tft_locator_check.pack(anchor="w")
                _tft_strain_check.pack(anchor="w", pady=(2,0))
            else:
                _tft_export_panel.grid_configure(row=0, column=0, columnspan=1, padx=(0,2), pady=0)
                _tft_export_retainer.grid_configure(row=0, column=1, columnspan=1, padx=2, pady=0)
                _tft_export_lid.grid_configure(row=0, column=2, columnspan=1, padx=2, pady=0)
                _tft_export_pin.grid_configure(row=0, column=3, columnspan=1, padx=(2,0), pady=0)
                self.tilting_display_base_export_button.grid_configure(row=1, column=0, columnspan=1, padx=(0,2), pady=(4,0))
                _tft_export_set.grid_configure(row=1, column=1, columnspan=1, padx=2, pady=(4,0))
                _tft_export_section.grid_configure(row=1, column=2, columnspan=2, padx=(2,0), pady=(4,0))
                for col, widget in enumerate((_tft_ready_check, _tft_ready_preview, _tft_ready_package)):
                    widget.grid_configure(row=1, column=col, columnspan=1, sticky="ew", padx=(0,2) if col == 0 else ((2,0) if col == 2 else 2), pady=0)
                for col, widget in enumerate((_tft_cal_how, _tft_cal_preview, _tft_cal_stl)):
                    widget.grid_configure(row=1, column=col, columnspan=1, sticky="ew", padx=(0,2) if col == 0 else ((2,0) if col == 2 else 2), pady=0)
                _tft_locator_check.pack_forget(); _tft_strain_check.pack_forget()
                _tft_locator_check.pack(side="left", padx=(0,8))
                _tft_strain_check.pack(side="left")

            # grid_configure może przywrócić widget usunięty przez tryb H7/H8;
            # zachowujemy więc semantykę widoczności przycisku A50B.
            if not base_visible:
                self.tilting_display_base_export_button.grid_remove()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    tilt.bind("<Configure>", _r96d_apply_tilting_compact_layout, add="+")
    try:
        self.after_idle(_r96d_apply_tilting_compact_layout)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _update_tilting_lid_integration_ui(_event=None):
        mode_text = str(self.tilting_display_lid_integration_mode_var.get() or "").strip().upper()
        separate = mode_text.startswith("A50B") or "OSOBNA BAZA" in mode_text
        flush = mode_text.startswith("ZLICOWANY") or "H8" in mode_text
        try:
            self.tilting_display_lid_flush_gap_entry.configure(state=("normal" if flush else "disabled"))
            self.tilting_display_lid_flush_gap_label.configure(foreground=("#000000" if flush else "#777777"))
            self.tilting_display_hinge_motion_clearance_entry.configure(state=("normal" if flush else "disabled"))
            self.tilting_display_hinge_motion_clearance_label.configure(foreground=("#000000" if flush else "#777777"))
            self.tilting_display_hinge_pin_entry_side_combo.configure(state=("readonly" if flush else "disabled"))
            if separate:
                self.tilting_display_lid_integration_status.configure(text="A50B — OSOBNA BAZA", foreground="#1C5D99")
                self.tilting_display_hinge_base_status_label.configure(text="osobna, przykręcana do LID", foreground="#1C5D99")
                self.tilting_display_base_export_button.configure(text="STL BAZA A50B")
                self.tilting_display_base_export_button.grid()
                self.tilting_display_lid_integration_help.configure(
                    text="A50B — OSOBNA BAZA: klapka i baza zawiasu są osobnymi częściami jak na pierwotnym A50B. Baza ma dwa otwory montażowe; LID dostaje odpowiadające otwory i przepust przewodu."
                )
            elif flush:
                self.tilting_display_lid_integration_status.configure(text="LICUJE Z POWIERZCHNIĄ LID", foreground="#146C2E")
                _pin_side = str(self.tilting_display_hinge_pin_entry_side_var.get() or "PRAWA").upper()
                self.tilting_display_hinge_base_status_label.configure(
                    text=f"ukryta / pin od {_pin_side}", foreground="#146C2E"
                )
                self.tilting_display_base_export_button.grid_remove()
                self.tilting_display_lid_integration_help.configure(
                    text=(
                        "ZLICOWANY Z LID — H8/H14: klapka ma cofniętą krawędź od strony zawiasu i dwa wąskie ramiona. "
                        "LID ma lokalną kieszeń całej trajektorii ruchu, uszy mają osobne gniazda, a pin wsuwasz po wydruku "
                        f"przez fizyczny otwór po stronie {str(self.tilting_display_hinge_pin_entry_side_var.get() or 'PRAWA').upper()} LID."
                    )
                )
            else:
                self.tilting_display_lid_integration_status.configure(text="H7 — NAD LID", foreground="#8A4B08")
                self.tilting_display_hinge_base_status_label.configure(text="zintegrowana z LID — bez śrub", foreground="#8A4B08")
                self.tilting_display_base_export_button.grid_remove()
                self.tilting_display_lid_integration_help.configure(
                    text="H7 — NA POKRYWCE: geometria A50G–H7. Klapka znajduje się nad powierzchnią LID, a zawias jest integralną częścią pokrywki."
                )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _tilt_source_changed(_event=None):
        if self.tilting_display_source_var.get() == "TFT Z PROJEKTU":
            self.sync_tilting_display_from_project(update_status=True)
        else:
            try:
                self.tilting_display_fit_status.configure(text="RĘCZNIE: używane są pola Okno W/H i Margines panelu.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.tilting_display_source_combo.bind("<<ComboboxSelected>>", _tilt_source_changed, add="+")
    self.tilting_display_mount_mode_combo.bind("<<ComboboxSelected>>", lambda _e: self.sync_tilting_display_from_project(update_status=True), add="+")
    self.tilting_display_lid_integration_mode_combo.bind(
        "<<ComboboxSelected>>",
        lambda _e: (_update_tilting_lid_integration_ui(), self.sync_tilting_display_from_project(update_status=True)),
        add="+",
    )
    self.tilting_display_hinge_pin_entry_side_combo.bind(
        "<<ComboboxSelected>>",
        lambda _e: (_update_tilting_lid_integration_ui(), self.sync_tilting_display_from_project(update_status=True)),
        add="+",
    )
    try:
        self.tilting_display_lid_integration_mode_var.trace_add("write", lambda *_a: _update_tilting_lid_integration_ui())
        self.tilting_display_hinge_pin_entry_side_var.trace_add("write", lambda *_a: _update_tilting_lid_integration_ui())
        _update_tilting_lid_integration_ui()
        self._install_tilting_tft_project_autosync()
        self.sync_tilting_display_from_project(update_status=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    tft_other_frame = self.blue_label_frame(tft_details, text="TFT POZA LID — otwór / preset", padding=8)
    tft_other_frame.pack(anchor="nw", fill="x", pady=(8, 0))
    tft_other_frame.columnconfigure(1, weight=1)
    ttk.Label(tft_other_frame, text="Powierzchnia").grid(row=0, column=0, sticky="w", padx=3, pady=3)
    self.tft_other_surface_combo = ttk.Combobox(
        tft_other_frame, textvariable=self.tft_other_surface_var,
        values=["FRONT", "BACK", "LEFT", "RIGHT", "PANEL FRONT", "PANEL BACK"],
        state="readonly", width=14,
    )
    self.tft_other_surface_combo.grid(row=0, column=1, sticky="ew", padx=3, pady=3)
    ttk.Label(
        tft_other_frame,
        text="Poza LID CaseLab używa biblioteki Wyświetlacze i okna jako zwykłego otworu/presetu. "
             "Nie pokazujemy tu opcji zawiasu, kieszeni LID ani słupków pokrywki.",
        wraplength=430, justify="left", foreground="#555555",
    ).grid(row=1, column=0, columnspan=2, sticky="ew", padx=3, pady=(3, 6))

    def _go_to_tft_preset_holes():
        try:
            self.notebook.select(self.tab_holes)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self, "hole_preset") and self.tft_model_var.get() != "RĘCZNIE / INNY TFT":
                self.hole_preset.set(self.tft_model_var.get())
            if hasattr(self, "hole_wall"):
                _map = {
                    "FRONT": "front", "BACK": "back", "LEFT": "left", "RIGHT": "right",
                    "PANEL FRONT": "panel_front", "PANEL BACK": "panel_back",
                }
                self.hole_wall.set(_map.get(self.tft_other_surface_var.get(), "front"))
            if hasattr(self, "apply_hole_preset"):
                self.apply_hole_preset()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    ttk.Button(
        tft_other_frame, text="PRZEJDŹ DO OTWORY / PRESET TFT", command=_go_to_tft_preset_holes
    ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=3, pady=(2, 0))

    bezel_frame = self.blue_label_frame(tft_details, text="TFT STAŁY — 5. RAMKA WCISKANA OD GÓRY (osobny STL)", padding=8)
    bezel_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    # FIX278P: ta sekcja musi mieścić się także przy wąskim lewym panelu.
    # Etykiety są zawijane, a pola wartości pozostają w jednej, stałej kolumnie.
    bezel_frame.columnconfigure(0, weight=1, minsize=215)
    bezel_frame.columnconfigure(1, weight=0, minsize=62)
    bezel_frame.columnconfigure(2, weight=0, minsize=30)
    bezel_frame.columnconfigure(3, weight=0)
    bezel_frame.columnconfigure(4, weight=0)

    ttk.Label(
        bezel_frame,
        text="Ramka jest oddzielną częścią drukowaną. Dolna tuleja wchodzi w otwór wyświetlacza, a górny kołnierz i rancik pozostają widoczne na powierzchni LID.",
        wraplength=390,
        justify="left"
    ).grid(row=1, column=0, columnspan=3, sticky="ew", padx=3, pady=(0, 6))

    def _add_bezel_entry(row, label, key, unit="mm", width=7):
        label_widget = ttk.Label(
            bezel_frame, text=label, anchor="w", justify="left", wraplength=212
        )
        label_widget.grid(row=row, column=0, sticky="ew", padx=(3, 6), pady=3)
        self.attach_field_tooltip(label_widget, self.get_field_tooltip_text(key, label))

        entry = ttk.Entry(bezel_frame, width=width)
        entry.grid(row=row, column=1, sticky="w", padx=(0, 2), pady=3)
        self.attach_field_tooltip(entry, self.get_field_tooltip_text(key, label))

        unit_text = self.get_param_unit_label(key, unit)
        ttk.Label(bezel_frame, text=unit_text, width=3, anchor="w").grid(
            row=row, column=2, sticky="w", padx=(0, 3), pady=3
        )
        self.entries[key] = entry
        try:
            self.ensure_parameter_undo_widget_bound(entry, key)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.register_setting_search_item(key, label, entry)
            self.register_setting_search_item(key, label, label_widget)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return entry

    ttk.Checkbutton(
        bezel_frame,
        text="Automatycznie śledź położenie i rozmiar otworu wyświetlacza",
        variable=self.lid_display_bezel_follow_window_var,
        command=self.on_toggle_display_bezel_follow_window,
    ).grid(row=2, column=0, columnspan=3, sticky="w", padx=3, pady=(2, 5))

    # W1746B3Z1A: checkbox AUTO ma własny wiersz. Wcześniej Środek ramki X
    # był również w row=2 i przykrywał checkbox / blokował ręczną obsługę UI.
    _add_bezel_entry(3, "Środek ramki X", "lid_display_bezel_x")
    _add_bezel_entry(4, "Środek ramki Y", "lid_display_bezel_y")

    # W1746B3Z1A15: użytkownik steruje tylko JEDNYM rzeczywistym wymiarem
    # widocznego obrzeża. „Szerokość ramki” oznacza łączną różnicę pomiędzy
    # wymiarem zewnętrznym a światłem: 2.0 mm = 1.0 mm po lewej + 1.0 mm po prawej.
    # Wymiary zewnętrzne pozostają wewnętrznymi parametrami projektu/SCAD,
    # ale nie są już drugim, konkurencyjnym sposobem edycji tego samego wymiaru.
    for _hidden_key in ("lid_display_bezel_outer_w", "lid_display_bezel_outer_h"):
        _hidden_entry = ttk.Entry(bezel_frame, width=7)
        self.entries[_hidden_key] = _hidden_entry
        try:
            self.ensure_parameter_undo_widget_bound(_hidden_entry, _hidden_key)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    inner_w_entry = _add_bezel_entry(5, "Szerokość światła ramki", "lid_display_bezel_window_w")
    inner_h_entry = _add_bezel_entry(6, "Wysokość światła ramki", "lid_display_bezel_window_h")
    face_width_entry = _add_bezel_entry(7, "Szerokość ramki", "lid_display_bezel_face_width")
    bezel_outer_info_var = tk.StringVar(value="Wymiar zewnętrzny ramki: —")
    ttk.Label(
        bezel_frame,
        textvariable=bezel_outer_info_var,
        anchor="w",
        foreground="#4a4a4a",
    ).grid(row=8, column=0, columnspan=3, sticky="ew", padx=3, pady=(0, 4))

    _add_bezel_entry(9, "Grubość podstawy ramki", "lid_display_bezel_th")
    _add_bezel_entry(10, "Promień narożników", "lid_display_bezel_corner_r")
    _add_bezel_entry(11, "Luz tulei do otworu LID — na stronę", "lid_display_bezel_fit_clearance")
    _add_bezel_entry(12, "Głębokość ramki", "lid_display_bezel_insert_depth")
    _add_bezel_entry(13, "Grubość ścianki tulei", "lid_display_bezel_insert_wall")

    def _apply_bezel_face_width(_event=None):
        """Przelicza zewnętrzny obrys z RZECZYWISTEJ łącznej szerokości ramki."""
        try:
            total = max(float(face_width_entry.get().replace(",", ".")), 0.20)
            inner_w = max(float(inner_w_entry.get().replace(",", ".")), 0.10)
            inner_h = max(float(inner_h_entry.get().replace(",", ".")), 0.10)
            outer_w = inner_w + total
            outer_h = inner_h + total
            self.set_entry_value("lid_display_bezel_outer_w", self.format_preview_value(outer_w))
            self.set_entry_value("lid_display_bezel_outer_h", self.format_preview_value(outer_h))
            bezel_outer_info_var.set(
                f"Wymiar zewnętrzny ramki: {outer_w:g} × {outer_h:g} mm "
                f"({total/2:g} mm obrzeża na każdą stronę)"
            )
            try:
                self.update_display_bezel_fit_status()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.schedule_preview_update(delay=30)
            except TypeError:
                self.schedule_preview_update()
        except Exception:
            return

    for _bezel_dim_entry in (face_width_entry, inner_w_entry, inner_h_entry):
        _bezel_dim_entry.bind("<KeyRelease>", _apply_bezel_face_width, add="+")
        _bezel_dim_entry.bind("<FocusOut>", _apply_bezel_face_width, add="+")
    try:
        bezel_frame.after_idle(_apply_bezel_face_width)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self.lid_display_bezel_rim_enabled_var = tk.IntVar(value=1)
    ttk.Checkbutton(
        bezel_frame,
        text="Dekoracyjny rancik",
        variable=self.lid_display_bezel_rim_enabled_var,
        command=self.schedule_preview_update
    ).grid(row=16, column=0, columnspan=3, sticky="w", padx=3, pady=(6, 3))
    _add_bezel_entry(17, "Szerokość rancika", "lid_display_bezel_rim_w")
    _add_bezel_entry(18, "Wysokość rancika", "lid_display_bezel_rim_h")

    self.lid_display_bezel_lock_enabled_var = tk.IntVar(value=0)
    ttk.Checkbutton(
        bezel_frame,
        text="Wypustki blokujące po wsunięciu",
        variable=self.lid_display_bezel_lock_enabled_var,
        command=self.schedule_preview_update
    ).grid(row=20, column=0, columnspan=3, sticky="w", padx=3, pady=(6, 3))
    _add_bezel_entry(21, "Wysunięcie wypustek", "lid_display_bezel_lock_size")
    _add_bezel_entry(22, "Wysokość wypustek", "lid_display_bezel_lock_h")
    _add_bezel_entry(23, "Przesunięcie wypustek do wnętrza", "lid_display_bezel_lock_inside_shift")
    _add_bezel_entry(24, "Długość odcinka testowego", "lid_display_bezel_fit_test_length")

    # W1746B3Z1A4: pole przesunięcia wypustek ma własny wiersz. W B3Z1A3
    # przycisk autofit był również w row=22 i przykrywał to pole w GUI.
    # Kontrola pasowania została przesunięta niżej, bez zmiany geometrii.
    fit_box = ttk.LabelFrame(bezel_frame, text="Kontrola pasowania", padding=6)
    fit_box.grid(row=29, column=0, columnspan=3, sticky="ew", padx=3, pady=(7, 4))
    fit_box.columnconfigure(0, weight=1)
    self.display_bezel_fit_status_var = tk.StringVar(value="Naciśnij „Sprawdź pasowanie”.")
    ttk.Label(
        fit_box,
        textvariable=self.display_bezel_fit_status_var,
        wraplength=365,
        justify="left",
    ).grid(row=1, column=0, sticky="ew", padx=3, pady=(0, 5))
    ttk.Button(
        fit_box,
        text="Sprawdź pasowanie",
        command=self.show_display_bezel_fit_report,
    ).grid(row=2, column=0, sticky="ew", padx=3)
    ttk.Button(
        fit_box,
        text="Test narożnika — OpenSCAD",
        command=self.open_display_bezel_fit_test_in_openscad,
    ).grid(row=3, column=0, sticky="ew", padx=3, pady=(5, 2))
    ttk.Button(
        fit_box,
        text="Test narożnika — eksport STL",
        command=self.export_display_bezel_fit_test_stl,
    ).grid(row=4, column=0, sticky="ew", padx=3, pady=(2, 0))
    ttk.Button(
        fit_box,
        text="Prosty odcinek — OpenSCAD",
        command=self.open_display_bezel_fit_segment_in_openscad,
    ).grid(row=5, column=0, sticky="ew", padx=3, pady=(7, 2))
    ttk.Button(
        fit_box,
        text="Prosty odcinek — eksport STL",
        command=self.export_display_bezel_fit_segment_stl,
    ).grid(row=6, column=0, sticky="ew", padx=3, pady=(2, 0))

    for _fit_key in (
        "lid_display_window_w", "lid_display_window_h",
        "lid_display_bezel_fit_clearance", "lid_display_bezel_insert_wall", "lid_display_bezel_lock_h",
        "lid_display_bezel_lock_inside_shift", "lid_display_bezel_insert_depth", "lid_th",
    ):
        _fit_entry = self.entries.get(_fit_key)
        if _fit_entry is not None:
            _fit_entry.bind("<KeyRelease>", self.update_display_bezel_fit_status, add="+")
            _fit_entry.bind("<FocusOut>", self.update_display_bezel_fit_status, add="+")

    ttk.Button(
        bezel_frame,
        text="Dopasuj ramkę do aktualnego otworu TFT",
        command=self.autofit_display_bezel_from_window
    ).grid(row=25, column=0, columnspan=4, sticky="ew", padx=3, pady=(8, 3))

    bezel_export_row = ttk.Frame(bezel_frame)
    bezel_export_row.grid(row=26, column=0, columnspan=3, sticky="ew", padx=3, pady=(5, 3))
    bezel_export_row.columnconfigure(0, weight=1)
    ttk.Button(
        bezel_export_row,
        text="Otwórz samą ramkę w OpenSCAD",
        command=self.open_display_bezel_in_openscad,
    ).grid(row=1, column=0, sticky="ew", pady=(0, 3))
    ttk.Button(
        bezel_export_row,
        text="Eksportuj samą ramkę STL",
        command=self.export_display_bezel_stl,
    ).grid(row=2, column=0, sticky="ew", pady=3)
    ttk.Button(
        bezel_export_row,
        text="Wybierz ramkę w zestawie STL…",
        command=self.select_display_bezel_in_stl_selector,
    ).grid(row=4, column=0, sticky="ew", pady=(3, 0))

    clamp_frame = self.blue_label_frame(tft_details, text="TFT STAŁY — 4. DOCISK / OSŁONA OD SPODU", padding=8)
    clamp_frame.pack(anchor="nw", fill="x", pady=(8, 0))

    # W1746B3Z1A2: wąski panel TFT — lista rodzaju osłony ma własny wiersz.
    # W B3Z1A1 pierwszy parametr szerokości był w tym samym row=1 co Combobox,
    # przez co oba widgety nachodziły na siebie. Krótsze etykiety zachowują pełne
    # znaczenie, ale mieszczą się w bocznym panelu także przy skalowaniu Windows.
    try:
        clamp_frame.columnconfigure(0, weight=1, minsize=205)
        clamp_frame.columnconfigure(1, weight=0, minsize=88)
        clamp_frame.columnconfigure(2, weight=0, minsize=34)
        clamp_frame.columnconfigure(3, weight=1)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    ttk.Label(clamp_frame, text="Rodzaj osłony / docisku", anchor="w").grid(
        row=1, column=0, sticky="w", padx=(4, 8), pady=3
    )
    self.lid_display_clamp_mode = ttk.Combobox(
        clamp_frame,
        values=["ramka z oknem", "osłona pełna"],
        width=14,
        state="readonly"
    )
    self.lid_display_clamp_mode.grid(row=1, column=1, columnspan=2, sticky="w", padx=(0, 3), pady=3)
    self.lid_display_clamp_mode.bind("<<ComboboxSelected>>", self.schedule_preview_update)

    # Parametry zaczynają się od row=2 — brak kolizji z wyborem rodzaju osłony.
    self._add_entry(clamp_frame, 2, "Szerokość osłony", "lid_display_clamp_w", unit="mm", width=8)
    self._add_entry(clamp_frame, 3, "Wysokość osłony", "lid_display_clamp_h", unit="mm", width=8)
    self._add_entry(clamp_frame, 4, "Grubość osłony", "lid_display_clamp_th", unit="mm", width=8)
    self._add_entry(clamp_frame, 5, "Odstęp od słupków", "lid_display_clamp_offset_z", unit="mm", width=8)
    self._add_entry(clamp_frame, 6, "Szerokość okna", "lid_display_clamp_window_w", unit="mm", width=8)
    self._add_entry(clamp_frame, 7, "Wysokość okna", "lid_display_clamp_window_h", unit="mm", width=8)
    self._add_entry(clamp_frame, 8, "Promień narożników", "lid_display_clamp_corner_r", unit="mm", width=8)
    self._add_entry(clamp_frame, 9, "Średnica otworów", "lid_display_clamp_hole_d", unit="mm", width=8)

    def _apply_tft_model_preset(_event=None):
        name = str(self.tft_model_var.get() or "").strip()
        if not name or name == "RĘCZNIE / INNY TFT":
            return
        try:
            _r9_3b_before = None
            try:
                _r9_3b_before = getattr(self, "_r9_3b_capture_tft_edit", lambda *_a, **_kw: None)("preset")
            except Exception:
                _r9_3b_before = None
            geo = display_geometry(name)
            values = {
                "lid_display_window_w": geo["window_w"],
                "lid_display_window_h": geo["window_h"],
                "lid_display_pocket_w": geo["module_w"],
                "lid_display_pocket_h": geo["module_h"],
            }
            for key, value in values.items():
                if key in self.entries:
                    _w1746b_set_entry(self, key, value)
            try:
                self.tilting_display_window_w_var.set(float(geo["window_w"]))
                self.tilting_display_window_h_var.set(float(geo["window_h"]))
                margin = max(
                    (float(geo["module_w"]) - float(geo["window_w"])) / 2.0 + 1.5,
                    (float(geo["module_h"]) - float(geo["window_h"])) / 2.0 + 1.5,
                    2.0,
                )
                self.tilting_display_panel_margin_var.set(round(margin, 3))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.update_display_bezel_fit_status()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                getattr(self, "_r9_3b_commit_tft_edit", lambda *_a, **_kw: False)(
                    "preset", before=_r9_3b_before, refresh=False
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.schedule_preview_update(delay=40)
            except TypeError:
                self.schedule_preview_update()
            try:
                getattr(self, "_update_tft_generation_summary", lambda *_a, **_k: None)("Preset zastosowany.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception as exc:
            try:
                self.tft_master_status.configure(text=f"Nie udało się wczytać modelu TFT: {exc}", foreground="#A00000")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _tft_entry_float(key, default=0.0):
        try:
            widget = self.entries.get(key)
            raw = widget.get() if widget is not None else default
            return float(str(raw).strip().replace(",", "."))
        except Exception:
            return float(default)

    # R9.3B: wspólny kontrakt ręcznej edycji pól TFT.  Drag był już
    # atomowy od R9.3A1/A3; tutaj domykamy tę samą zasadę dla wpisywania
    # X/Y/W/H w formularzu oraz zmian presetu.
    _r9_3b_sync_keys = (
        "lid_display_x", "lid_display_y",
        "lid_display_frame_x", "lid_display_frame_y",
        "lid_display_posts_x", "lid_display_posts_y",
        "lid_display_bezel_x", "lid_display_bezel_y",
        "lid_inside_tft_zero_x", "lid_inside_tft_zero_y",
        "lid_display_window_w", "lid_display_window_h",
        "lid_display_pocket_w", "lid_display_pocket_h",
        "lid_inside_tft_zero_outer_w", "lid_inside_tft_zero_outer_h",
        "lid_inside_tft_zero_wall",
        "case_w", "case_l", "wall_front", "wall_back", "wall_left", "wall_right",
        "lid_gap", "lid_rim_wall",
    )

    def _r9_3b_capture_state():
        return {key: _tft_entry_float(key, 0.0) for key in _r9_3b_sync_keys}

    def _r9_3b_is_moving():
        try:
            present = bool(self.tft_present_var.get())
            on_lid = str(self.tft_mount_location_var.get() or "").startswith("POKRYWKA")
            moving = str(self.tft_lid_type_var.get() or "").startswith("RUCHOMY")
            receiver_on = bool(self.lid_inside_tft_zero_enabled_var.get())
            return present and on_lid and moving and receiver_on
        except Exception:
            return False

    def _r9_3b_sync_receiver_dimensions(before):
        if not _r9_3b_is_moving():
            return False
        before = dict(before or {})
        try:
            target_w, target_h = _r9_3b_receiver_outer_size(
                window_w=_tft_entry_float("lid_display_window_w", 0.0),
                window_h=_tft_entry_float("lid_display_window_h", 0.0),
                pocket_w=_tft_entry_float("lid_display_pocket_w", 0.0),
                pocket_h=_tft_entry_float("lid_display_pocket_h", 0.0),
                previous_window_w=before.get("lid_display_window_w", _tft_entry_float("lid_display_window_w", 0.0)),
                previous_window_h=before.get("lid_display_window_h", _tft_entry_float("lid_display_window_h", 0.0)),
                previous_pocket_w=before.get("lid_display_pocket_w", _tft_entry_float("lid_display_pocket_w", 0.0)),
                previous_pocket_h=before.get("lid_display_pocket_h", _tft_entry_float("lid_display_pocket_h", 0.0)),
                previous_receiver_w=before.get("lid_inside_tft_zero_outer_w", _tft_entry_float("lid_inside_tft_zero_outer_w", 0.0)),
                previous_receiver_h=before.get("lid_inside_tft_zero_outer_h", _tft_entry_float("lid_inside_tft_zero_outer_h", 0.0)),
                receiver_wall=_tft_entry_float("lid_inside_tft_zero_wall", 1.6),
                case_w=_tft_entry_float("case_w", 80.0),
                case_l=_tft_entry_float("case_l", 120.0),
                center_x=_tft_entry_float("lid_inside_tft_zero_x", _tft_entry_float("lid_display_x", 0.0)),
                center_y=_tft_entry_float("lid_inside_tft_zero_y", _tft_entry_float("lid_display_y", 0.0)),
                wall_front=_tft_entry_float("wall_front", 2.0),
                wall_back=_tft_entry_float("wall_back", 2.0),
                wall_left=_tft_entry_float("wall_left", 2.0),
                wall_right=_tft_entry_float("wall_right", 2.0),
                lid_gap=_tft_entry_float("lid_gap", 0.30),
                lid_rim_wall=_tft_entry_float("lid_rim_wall", 1.60),
            )
            _w1746b_set_entry(self, "lid_inside_tft_zero_outer_w", target_w)
            _w1746b_set_entry(self, "lid_inside_tft_zero_outer_h", target_h)
            return True
        except Exception:
            return False

    def _r9_3b_capture_tft_edit(_key=None):
        self._r9_3b_tft_edit_snapshot = _r9_3b_capture_state()
        return dict(self._r9_3b_tft_edit_snapshot)

    def _r9_3b_commit_tft_edit(key=None, *, before=None, refresh=True):
        before = dict(before or getattr(self, "_r9_3b_tft_edit_snapshot", {}) or {})
        if not before:
            before = _r9_3b_capture_state()
        key = str(key or "")
        changed = False

        # Główny anchor X/Y jest nadrzędny. Ręczny wpis ma przesuwać cały
        # zespół tak samo jak drag, ale nie kasować fabrycznych offsetów.
        if key in {"lid_display_x", "lid_display_y", "anchor"}:
            new_x = _tft_entry_float("lid_display_x", before.get("lid_display_x", 0.0))
            new_y = _tft_entry_float("lid_display_y", before.get("lid_display_y", 0.0))
            updates = _r9_3b_anchor_updates(
                before, new_x, new_y, moving=_r9_3b_is_moving()
            )
            for field, value in updates.items():
                if field in self.entries:
                    _w1746b_set_entry(self, field, value)
            changed = bool(updates)

        if key in {
            "lid_display_window_w", "lid_display_window_h",
            "lid_display_pocket_w", "lid_display_pocket_h",
            "size", "preset",
        }:
            changed = _r9_3b_sync_receiver_dimensions(before) or changed
            try:
                self.sync_tilting_display_from_project(update_status=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self._r9_3b_tft_edit_snapshot = _r9_3b_capture_state()
        if changed:
            try:
                _update_tft_generation_summary("Zespół TFT zsynchronizowany po edycji.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if refresh:
                try:
                    self.schedule_preview_update(delay=25)
                except TypeError:
                    self.schedule_preview_update()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return changed

    self._r9_3b_capture_tft_edit = _r9_3b_capture_tft_edit
    self._r9_3b_commit_tft_edit = _r9_3b_commit_tft_edit
    self._r9_3b_sync_receiver_dimensions = _r9_3b_sync_receiver_dimensions
    self._r9_3b_tft_edit_snapshot = _r9_3b_capture_state()

    def _update_tft_generation_summary(note=""):
        """R9.3A: krótki, jednoznaczny opis aktywnego zestawu TFT."""
        try:
            model = str(self.tft_model_var.get() or "RĘCZNIE / INNY TFT")
            moving = str(self.tft_lid_type_var.get() or "").startswith("RUCHOMY")
            win_w = _tft_entry_float("lid_display_window_w", 0.0)
            win_h = _tft_entry_float("lid_display_window_h", 0.0)
            pocket_w = _tft_entry_float("lid_display_pocket_w", 0.0)
            pocket_h = _tft_entry_float("lid_display_pocket_h", 0.0)
            extras = []
            if bool(self.lid_display_posts_enabled_var.get()):
                extras.append("słupki")
            if not moving and bool(self.lid_display_clamp_enabled_var.get()):
                extras.append("docisk")
            if not moving and bool(self.lid_display_bezel_enabled_var.get()):
                extras.append("ramka górna")
            if moving:
                extras.append("klapka + zawias")
            extra_text = ", ".join(extras) if extras else "bez dodatków montażowych"
            prefix = f"{model}: okno {win_w:g}×{win_h:g} mm, kieszeń {pocket_w:g}×{pocket_h:g} mm; {extra_text}."
            if note:
                prefix += f" {note}"
            self.tft_generate_summary_var.set(prefix)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _align_tft_to_window():
        """R9.3A: jedno kliknięcie ustawia wspólną oś okna, kieszeni i słupków."""
        try:
            x = _tft_entry_float("lid_display_x", 0.0)
            y = _tft_entry_float("lid_display_y", 0.0)
            for key, value in (
                ("lid_display_frame_x", x), ("lid_display_frame_y", y),
                ("lid_display_posts_x", x), ("lid_display_posts_y", y),
                ("lid_display_bezel_x", x), ("lid_display_bezel_y", y),
            ):
                if key in self.entries:
                    _w1746b_set_entry(self, key, value)
            try:
                self.sync_display_bezel_to_window(force=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            _update_tft_generation_summary("Wspólny środek X/Y został wyrównany do okna.")
            try:
                self.schedule_preview_update(delay=30)
            except TypeError:
                self.schedule_preview_update()
        except Exception as exc:
            try:
                self.tft_master_status.configure(text=f"Nie udało się wyrównać TFT: {exc}", foreground="#A00000")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _center_tft_assembly():
        """R9.3B: centruje cały zespół TFT, łącznie z odbiornikiem 0°."""
        try:
            _before = None
            try:
                _before = getattr(self, "_r9_3b_capture_tft_edit", lambda *_a, **_kw: None)("anchor")
            except Exception:
                _before = None
            for key in ("lid_display_x", "lid_display_y"):
                if key in self.entries:
                    _w1746b_set_entry(self, key, 0.0)
            try:
                getattr(self, "_r9_3b_commit_tft_edit", lambda *_a, **_kw: False)(
                    "anchor", before=_before, refresh=False
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            _align_tft_to_window()
            _update_tft_generation_summary("Zespół TFT wyśrodkowany w LID.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _generate_tft_from_selection():
        """R9.3A: spójny punkt wejścia do utworzenia/dopasowania zespołu TFT.

        Preset ustala okno i gabaryt modułu. Pozycja kieszeni, słupków i ramki
        jest następnie ustawiana względem jednego środka okna. Opcjonalne
        elementy korzystają z istniejących flag projektu, więc eksport/SCAD
        zachowują dotychczasowy kontrakt.
        """
        try:
            if not bool(self.tft_present_var.get()):
                self.tft_present_var.set(True)
            if not str(self.tft_mount_location_var.get() or "").startswith("POKRYWKA"):
                self.tft_mount_location_var.set("POKRYWKA / LID")

            name = str(self.tft_model_var.get() or "").strip()
            if name and name != "RĘCZNIE / INNY TFT":
                _apply_tft_model_preset()

            _align_tft_to_window()

            win_w = max(_tft_entry_float("lid_display_window_w", 1.0), 0.1)
            win_h = max(_tft_entry_float("lid_display_window_h", 1.0), 0.1)
            pocket_w = max(_tft_entry_float("lid_display_pocket_w", win_w + 8.0), win_w)
            pocket_h = max(_tft_entry_float("lid_display_pocket_h", win_h + 9.0), win_h)

            # Docisk ma obejmować moduł, ale jego włączenie pozostaje decyzją użytkownika.
            if bool(self.lid_display_clamp_enabled_var.get()):
                clamp_values = {
                    "lid_display_clamp_w": max(pocket_w + 4.0, win_w + 8.0),
                    "lid_display_clamp_h": max(pocket_h + 4.0, win_h + 8.0),
                    "lid_display_clamp_window_w": win_w,
                    "lid_display_clamp_window_h": win_h,
                }
                for key, value in clamp_values.items():
                    if key in self.entries:
                        _w1746b_set_entry(self, key, value)

            if bool(self.lid_display_bezel_enabled_var.get()):
                try:
                    self.sync_display_bezel_to_window(force=True)
                    self.update_display_bezel_fit_status()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            _apply_tft_workflow_ui(refresh=False)
            _update_tft_generation_summary("Zestaw wygenerowany/dopasowany.")
            try:
                self.schedule_preview_update(delay=30)
            except TypeError:
                self.schedule_preview_update()
        except Exception as exc:
            try:
                self.tft_master_status.configure(text=f"Błąd generowania TFT: {exc}", foreground="#A00000")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self._align_tft_to_window = _align_tft_to_window
    self._center_tft_assembly = _center_tft_assembly
    self._generate_tft_from_selection = _generate_tft_from_selection
    self._update_tft_generation_summary = _update_tft_generation_summary

    def _apply_tft_workflow_ui(_event=None, *, refresh=True):
        if getattr(self, "_tft_flow_ui_guard", False):
            return
        self._tft_flow_ui_guard = True
        try:
            present = bool(self.tft_present_var.get())
            location = str(self.tft_mount_location_var.get() or "POKRYWKA / LID")
            lid_here = location.startswith("POKRYWKA")
            moving = str(self.tft_lid_type_var.get() or "").startswith("RUCHOMY")
            editable_pocket = bool(self.z47_parametric_tft_pocket_var.get())
            usb_fallback_active = False
            safe_z46_active = False
            approved_z110_active = False
            if present and lid_here and moving and not editable_pocket:
                try:
                    from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
                    approved_test3_half_upper_reference_available = _domain_symbol("caselab_app.reference_lid_compat", "approved_test3_half_upper_reference_available")
                    procedural_usb_pocket_fallback_required = _domain_symbol("caselab_app.reference_lid_compat", "procedural_usb_pocket_fallback_required")
                    safe_z46_reference_available = _domain_symbol("caselab_app.reference_lid_compat", "safe_z46_reference_available")
                    _fallback_probe = self.read_params() if hasattr(self, "read_params") else {}
                    approved_z110_active = bool(approved_test3_half_upper_reference_available(_fallback_probe))
                    safe_z46_active = bool(safe_z46_reference_available(_fallback_probe))
                    usb_fallback_active = bool(procedural_usb_pocket_fallback_required(_fallback_probe))
                except Exception:
                    usb_fallback_active = False
                    safe_z46_active = False
                    approved_z110_active = False

            # Z95: przy samym wyborze TAK -> LID -> RUCHOMY synchronizujemy
            # PRAWDZIWE pola GUI, nie tylko renderer. To samo X/Y/W/H trafia potem
            # przez read_params do 2D, Mini3D, SCAD, STL i zapisu projektu.
            z92_migration_note = ""
            if present and lid_here and moving:
                try:
                    from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
                    canonicalize_legacy_tft_zero_receiver_params = _domain_symbol("caselab_app.reference_lid_compat", "canonicalize_legacy_tft_zero_receiver_params")

                    def _z95_entry_float(key, default=0.0):
                        try:
                            widget = self.entries.get(key)
                            raw = widget.get() if widget is not None else default
                            return float(str(raw).strip().replace(",", "."))
                        except Exception:
                            return float(default)

                    _probe = {
                        "tft_system_enabled": True,
                        "tft_mount_location": location,
                        "tft_lid_type": str(self.tft_lid_type_var.get() or "RUCHOMY / UCHYLNY TFT"),
                        "tilting_display_enabled": True,
                        "case_w": _z95_entry_float("case_w", 74.0),
                        "case_l": _z95_entry_float("case_l", 92.4),
                        "wall_front": _z95_entry_float("wall_front", 2.0),
                        "wall_back": _z95_entry_float("wall_back", 2.0),
                        "wall_left": _z95_entry_float("wall_left", 2.0),
                        "wall_right": _z95_entry_float("wall_right", 2.0),
                        "lid_gap": _z95_entry_float("lid_gap", 0.30),
                        "lid_rim_wall": _z95_entry_float("lid_rim_wall", 1.60),
                        "lid_display_x": _z95_entry_float("lid_display_x", 0.0),
                        "lid_display_y": _z95_entry_float("lid_display_y", 0.0),
                        "lid_display_window_w": _z95_entry_float("lid_display_window_w", 28.0),
                        "lid_display_window_h": _z95_entry_float("lid_display_window_h", 14.0),
                        "lid_display_pocket_w": _z95_entry_float("lid_display_pocket_w", 36.0),
                        "lid_display_pocket_h": _z95_entry_float("lid_display_pocket_h", 24.0),
                        "lid_display_screw_spacing_x": _z95_entry_float("lid_display_screw_spacing_x", 30.0),
                        "lid_display_screw_spacing_y": _z95_entry_float("lid_display_screw_spacing_y", 18.0),
                        "lid_display_post_d": _z95_entry_float("lid_display_post_d", 4.5),
                        "lid_display_posts_enabled": bool(self.lid_display_posts_enabled_var.get()) if hasattr(self, "lid_display_posts_enabled_var") else True,
                        "lid_inside_tft_zero_enabled": bool(self.lid_inside_tft_zero_enabled_var.get()) if hasattr(self, "lid_inside_tft_zero_enabled_var") else True,
                        "lid_inside_tft_zero_x": _z95_entry_float("lid_inside_tft_zero_x", 0.0),
                        "lid_inside_tft_zero_y": _z95_entry_float("lid_inside_tft_zero_y", 15.0),
                        "lid_inside_tft_zero_outer_w": _z95_entry_float("lid_inside_tft_zero_outer_w", 56.8),
                        "lid_inside_tft_zero_outer_h": _z95_entry_float("lid_inside_tft_zero_outer_h", 47.2),
                    }
                    _fixed, _repairs = canonicalize_legacy_tft_zero_receiver_params(_probe)
                    if _repairs:
                        self.lid_inside_tft_zero_enabled_var.set(bool(_fixed.get("lid_inside_tft_zero_enabled", True)))
                        for key in (
                            "lid_inside_tft_zero_x", "lid_inside_tft_zero_y",
                            "lid_inside_tft_zero_outer_w", "lid_inside_tft_zero_outer_h",
                        ):
                            if key in _fixed and key in self.entries:
                                _w1746b_set_entry(self, key, _fixed[key])
                        z92_migration_note = (
                            f" • Z96: kieszeń 0° = jedno źródło "
                            f"X={_fixed.get('lid_inside_tft_zero_x', 0):g}, "
                            f"Y={_fixed.get('lid_inside_tft_zero_y', 0):g}, "
                            f"W={_fixed.get('lid_inside_tft_zero_outer_w', 0):g}, "
                            f"H={_fixed.get('lid_inside_tft_zero_outer_h', 0):g}"
                        )
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # R9.3A: usuwamy wizualny duplikat edytora X/Y/W/H. Z48 pozostaje
            # jako warstwa kompatybilności (wspólne StringVar), ale użytkownik
            # edytuje te parametry tylko raz — w sekcji 3. Wnętrze LID jest
            # specyficzne dla ruchomego TFT i nie zaśmieca już trybu stałego.
            self.z48_tft_pocket_quick_frame.grid_remove()
            show_inside_editor = present and lid_here and moving
            if show_inside_editor:
                self.z49_lid_inside_frame.grid()
                self.z47_parametric_tft_pocket_check.grid()
                self.z47_parametric_tft_pocket_hint.grid()
            else:
                self.z49_lid_inside_frame.grid_remove()
                self.z47_parametric_tft_pocket_check.grid_remove()
                self.z47_parametric_tft_pocket_hint.grid_remove()

            show_generate = present and lid_here
            if show_generate:
                self.tft_generate_frame.grid()
            else:
                self.tft_generate_frame.grid_remove()
            try:
                fixed_state = "disabled" if moving else "normal"
                self.tft_generate_clamp_check.configure(state=fixed_state)
                self.tft_generate_bezel_check.configure(state=fixed_state)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            for entry in self.z48_tft_pocket_quick_entries:
                try:
                    entry.configure(state=("normal" if editable_pocket else "disabled"))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            for entry in self.z49_lid_inside_entries:
                try:
                    entry.configure(state=("normal" if editable_pocket else "disabled"))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            for check in (
                self.lid_inside_tft_zero_enabled_check,
                self.lid_inside_usb_pocket_enabled_check,
            ):
                try:
                    check.configure(state=("normal" if editable_pocket else "disabled"))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                if editable_pocket:
                    self.z48_tft_pocket_quick_status.configure(
                        text="EDYCJA AKTYWNA — wpisz wartości; X− lewo, X+ prawo, Y− front, Y+ back.",
                        foreground="#146C2E",
                    )
                    _usb_edit_note = (
                        " Fizyczna wnęka fallback została zachowana i jawnie włączona do edycji."
                        if bool(getattr(self, "_z109_usb_pocket_promoted_for_edit", False)) else ""
                    )
                    self.z49_lid_inside_status.configure(
                        text=("EDYCJA LID INSIDE AKTYWNA — USB-C i pozycja 0° TFT są niezależne od okna ekranu. "
                              "Rzut 2D: kliknij wnękę USB-C i przeciągnij; po zaznaczeniu użyj strzałek. "
                              "Ctrl+strzałka = 0,1 mm, Shift+strzałka = 10× krok." + _usb_edit_note),
                        foreground="#146C2E",
                    )
                else:
                    if approved_z110_active:
                        self.z48_tft_pocket_quick_status.configure(
                            text="Wzorcowy half_upper Z110 — włącz edytor parametryczny, aby odblokować pola.",
                            foreground="#8A4B08",
                        )
                        self.z49_lid_inside_status.configure(
                            text="Wzorcowy half_upper Z110 aktywny — geometria wydruku pozostaje zamrożona do czasu włączenia edytora.",
                            foreground="#8A4B08",
                        )
                    elif safe_z46_active:
                        self.z48_tft_pocket_quick_status.configure(
                            text="Dokładny Z46 — włącz przełącznik powyżej, aby odblokować pola.",
                            foreground="#8A4B08",
                        )
                        self.z49_lid_inside_status.configure(
                            text="Dokładny Z46 — wartości widoczne, lecz zablokowane do czasu włączenia generatora.",
                            foreground="#8A4B08",
                        )
                    elif usb_fallback_active:
                        self.z48_tft_pocket_quick_status.configure(
                            text="LID proceduralny — SAFE Z46 niedostępny dla bieżących wymiarów.",
                            foreground="#8A4B08",
                        )
                        self.z49_lid_inside_status.configure(
                            text=("USB-C: FALLBACK 3D aktywny. Wnęka jest generowana z zapisanych wymiarów "
                                  "bez zmiany checkboxa projektu. Włącz EDYTOWALNY LID INSIDE + TFT, aby zmieniać pola."),
                            foreground="#8A4B08",
                        )
                    else:
                        _usb_explicit = bool(self.lid_inside_usb_pocket_enabled_var.get()) if hasattr(self, "lid_inside_usb_pocket_enabled_var") else False
                        self.z48_tft_pocket_quick_status.configure(
                            text="LID proceduralny — SAFE Z46 nie jest używane w bieżącym trybie.",
                            foreground="#8A4B08",
                        )
                        self.z49_lid_inside_status.configure(
                            text=("USB-C proceduralne: WŁĄCZONE." if _usb_explicit else "USB-C proceduralne: WYŁĄCZONE."),
                            foreground=("#146C2E" if _usb_explicit else "#666666"),
                        )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            # Gdy TFT=nie, w UI pozostaje tylko nadrzędne pytanie.
            _secondary = [
                self.tft_location_label, self.tft_location_combo,
                self.tft_model_label, self.tft_model_combo,
            ]
            for widget in _secondary:
                (widget.grid if present else widget.grid_remove)()

            show_lid_type = present and lid_here
            for widget in (self.tft_lid_type_label, self.tft_lid_type_combo):
                (widget.grid if show_lid_type else widget.grid_remove)()

            display_frame.pack_forget()
            tilt.pack_forget()
            tft_other_frame.pack_forget()
            bezel_frame.pack_forget()
            clamp_frame.pack_forget()

            if not present:
                self.lid_display_enabled_var.set(0)
                self.tilting_display_enabled_var.set(False)
                self.tft_master_status.configure(
                    text="TFT: NIE — wszystkie opcje i geometria wyświetlacza są wyłączone.",
                    foreground="#666666",
                )
            elif not lid_here:
                self.lid_display_enabled_var.set(0)
                self.tilting_display_enabled_var.set(False)
                tft_other_frame.pack(anchor="nw", fill="x", pady=(8, 0))
                self.tft_master_status.configure(
                    text="TFT poza LID — używany jest wyłącznie właściwy preset/otwór dla wybranej powierzchni.",
                    foreground="#1C5D99",
                )
            elif moving:
                self.lid_display_enabled_var.set(1)
                self.tilting_display_enabled_var.set(True)
                if str(self.tilting_display_mode_var.get() or "").upper().startswith("WYŁ"):
                    self.tilting_display_mode_var.set("PODNIESIONY")
                tilt.pack(anchor="nw", fill="x", pady=(8, 0))
                # Z47: także ruchomy TFT potrzebuje dostępu do wymiarów i X/Y
                # kieszeni. Dotąd ten blok był ukrywany jako „tylko stały TFT”.
                display_frame.pack(anchor="nw", fill="x", pady=(8, 0))
                self.tft_master_status.configure(
                    text=("TFT w LID: RUCHOMY — klapka i zawias oraz edytowalne wymiary/położenie kieszeni są widoczne poniżej." + z92_migration_note),
                    foreground="#8A4B08",
                )
            else:
                self.lid_display_enabled_var.set(1)
                self.tilting_display_enabled_var.set(False)
                display_frame.pack(anchor="nw", fill="x", pady=(8, 0))
                if bool(self.lid_display_clamp_enabled_var.get()):
                    clamp_frame.pack(anchor="nw", fill="x", pady=(8, 0))
                if bool(self.lid_display_bezel_enabled_var.get()):
                    bezel_frame.pack(anchor="nw", fill="x", pady=(8, 0))
                self.tft_master_status.configure(
                    text=("TFT w LID: STAŁY — pokazane są tylko okno, kieszeń, słupki/docisk i opcjonalna ramka." + z92_migration_note),
                    foreground="#146C2E",
                )

            try:
                _update_tft_generation_summary()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if refresh:
                try:
                    self.schedule_preview_update(delay=50)
                except TypeError:
                    try:
                        self.schedule_preview_update()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        finally:
            self._tft_flow_ui_guard = False

    self._apply_tft_workflow_ui = _apply_tft_workflow_ui
    self._apply_tft_model_preset = _apply_tft_model_preset

    def _z109_toggle_parametric_tft_editor():
        # Z109: wejście do edytora parametrycznego przełącza źródło geometrii
        # z SAFE Z46 / fallbacku na generator proceduralny. Jeżeli przed kliknięciem
        # fizyczna wnęka USB-C istniała, zachowujemy ją jawnie przez checkbox.
        # Dotyczy to zarówno prawdziwego SAFE Z46, jak i fallbacku TEST3.
        if bool(self.z47_parametric_tft_pocket_var.get()):
            try:
                from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
                effective_lid_inside_usb_pocket_present = _domain_symbol("caselab_app.reference_lid_compat", "effective_lid_inside_usb_pocket_present")
                probe = self.read_params() if hasattr(self, "read_params") else {}
                probe = dict(probe or {})
                # Odtwórz stan SPRZED przełączenia: tylko wtedy można rozpoznać,
                # czy fizyczna wnęka pochodziła z SAFE Z46 albo fallbacku.
                probe["z47_parametric_tft_pocket_enabled"] = False
                if (
                    hasattr(self, "lid_inside_usb_pocket_enabled_var")
                    and not bool(self.lid_inside_usb_pocket_enabled_var.get())
                    and effective_lid_inside_usb_pocket_present(probe)
                ):
                    self.lid_inside_usb_pocket_enabled_var.set(True)
                    self._z109_usb_pocket_promoted_for_edit = True
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        else:
            # Marker jest wyłącznie komunikatem bieżącego wejścia do edytora.
            self._z109_usb_pocket_promoted_for_edit = False
        _apply_tft_workflow_ui()

    self.tft_present_check.configure(command=_apply_tft_workflow_ui)
    self.z47_parametric_tft_pocket_check.configure(command=_z109_toggle_parametric_tft_editor)
    self.tft_location_combo.bind("<<ComboboxSelected>>", _apply_tft_workflow_ui, add="+")
    self.tft_lid_type_combo.bind("<<ComboboxSelected>>", _apply_tft_workflow_ui, add="+")
    self.tft_model_combo.bind("<<ComboboxSelected>>", lambda _e: (_apply_tft_model_preset(), _apply_tft_workflow_ui()), add="+")
    try:
        self.lid_display_bezel_enabled_var.trace_add("write", lambda *_a: _apply_tft_workflow_ui(refresh=False))
        self.lid_display_clamp_enabled_var.trace_add("write", lambda *_a: _apply_tft_workflow_ui(refresh=False))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    _apply_tft_workflow_ui(refresh=False)

    # Po konfiguracji TFT wracają zwykłe pozycje mocowania samej pokrywki.
    lid_mount_xy.pack(anchor="nw", fill="x", pady=(8, 0))

    hint = self.blue_label_frame(self.tab_lid, text="Podpowiedzi projektowe", padding=8)
    hint.pack(anchor="nw", fill="x", pady=(8, 0))

    hint_text = (
        "Rant wewnętrzny centruje pokrywkę w BODY; jego luz należy dobrać do materiału i dokładności drukarki. "
        "Otwory montażowe można wyłączyć, gdy pokrywka jest mocowana zatrzaskami albo na wcisk. "
        "Klasyczne zatrzaski boczne tej zakładki dotyczą pokrywki jednoczęściowej i nie są tym samym co zatrzaski dwóch poziomych połówek. "
        "Faza górnej krawędzi jest uproszczonym ścięciem poprawiającym wygląd wydruku."
    )
    ttk.Label(hint, text=hint_text, wraplength=390, justify="left").pack(anchor="w")
