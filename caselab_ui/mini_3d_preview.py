"""Lekki panel Mini 3D dla aplikacji desktopowej — FIX278W1711.

To celowo niezależny, szybki renderer orientacyjny. Nie zastępuje głównego
podglądu technicznego i nie zmienia geometrii projektu.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math
import weakref
import tkinter as tk
from tkinter import ttk

from caselab_ui.desktop_web_viewer import (
    open_desktop_web_viewer,
    request_exact_mini3d_refresh,
    sync_desktop_web_viewer,
)
from caselab_ui.embedded_webview2 import EmbeddedWebViewer
from caselab_app.ui_state_manager import ui_state_manager


def _cfg(app, key, default):
    cfg = getattr(app, "app_config", {})
    return cfg.get(key, default) if isinstance(cfg, dict) else default




def resolve_mini_3d_width(config):
    """R9.6C: resolve balanced Mini3D width without overwriting user choice.

    Returns ``(width, user_set)``. Legacy configs used 410 px as an implicit
    default and did not store ``mini_3d_width_user_set``. Only that implicit
    legacy default migrates to 380 px; any other stored width is preserved as
    an intentional user choice.
    """
    cfg = config if isinstance(config, dict) else {}
    legacy_default = 410
    balanced_default = 380
    try:
        stored_width = int(float(cfg.get("mini_3d_width", legacy_default)))
    except Exception:
        stored_width = legacy_default
    stored_flag = cfg.get("mini_3d_width_user_set", None)
    if stored_flag is None:
        user_set = stored_width != legacy_default
    else:
        user_set = bool(stored_flag)
    width = stored_width if user_set else balanced_default
    return max(300, min(720, int(width))), user_set


def build_mini_3d_panel(app, parent):
    # FIX278W1740Q: kolumna 1 jest wąskim uchwytem zmiany szerokości,
    # a kolumna 2 zawiera Mini3D. Główny Canvas pozostaje w kolumnie 0.
    parent.columnconfigure(1, weight=0)
    parent.columnconfigure(2, weight=0)

    app.mini_3d_expanded_var = tk.BooleanVar(value=bool(_cfg(app, "mini_3d_expanded", True)))
    app.mini_3d_enabled_var = tk.BooleanVar(value=bool(_cfg(app, "mini_3d_enabled", True)))
    app.mini_3d_show_body_var = tk.BooleanVar(value=bool(_cfg(app, "mini_3d_show_body", True)))
    app.mini_3d_show_lid_var = tk.BooleanVar(value=bool(_cfg(app, "mini_3d_show_lid", True)))
    app.mini_3d_show_pcb_var = tk.BooleanVar(value=bool(_cfg(app, "mini_3d_show_pcb", True)))
    app.mini_3d_angle_x = float(_cfg(app, "mini_3d_angle_x", -24.0))
    app.mini_3d_angle_z = float(_cfg(app, "mini_3d_angle_z", 34.0))
    app.mini_3d_zoom = float(_cfg(app, "mini_3d_zoom", 1.0))
    # R9.6C: Mini3D ma bardziej CAD-ową proporcję względem głównego Sketchu.
    # Stary domyślny rozmiar 410 px był wizualnie zbyt dominujący. Nowy
    # domyślny rozmiar to 380 px, ale każda świadomie ustawiona przez
    # użytkownika szerokość pozostaje bez zmian. Starsze konfiguracje nie
    # miały znacznika `mini_3d_width_user_set`, więc wartość różną od dawnego
    # defaultu 410 traktujemy jako ręczną i również zachowujemy.
    app.mini_3d_width, app.mini_3d_width_user_set = resolve_mini_3d_width(
        getattr(app, "app_config", {})
    )
    app._mini_3d_after_id = None
    app._mini_3d_drag_start = None

    # Uchwyt pomiędzy Canvas 2D i Mini3D. Przeciągnięcie w lewo zwiększa
    # Mini3D, przeciągnięcie w prawo zmniejsza. Podwójne kliknięcie przywraca
    # zbalansowane 380 px.
    resize_grip = tk.Frame(
        parent,
        width=7,
        cursor="sb_h_double_arrow",
        bg="#cbd5e1",
        highlightthickness=1,
        highlightbackground="#94a3b8",
    )
    resize_grip.grid(row=2, column=1, sticky="ns", padx=(5, 1))
    resize_grip.grid_propagate(False)
    app.mini_3d_resize_grip = resize_grip

    outer = ttk.Frame(
        parent,
        relief="groove",
        borderwidth=1,
        padding=(3, 3),
        width=app.mini_3d_width,
    )
    outer.grid(row=2, column=2, sticky="ns")
    # Kluczowa naprawa W1740L: dzieci panelu są zarządzane przez pack(), więc
    # samo grid_propagate(False) nie blokowało wzrostu szerokości. Długi status
    # po wczytaniu dokładnego STL rozpychał panel w lewo. Wyłączamy oba rodzaje
    # propagacji, dzięki czemu rozmiar zmienia wyłącznie użytkownik.
    outer.grid_propagate(False)
    outer.pack_propagate(False)
    parent.columnconfigure(2, minsize=app.mini_3d_width)
    app.mini_3d_frame = outer

    header = ttk.Frame(outer)
    header.pack(fill="x")
    title_label = ttk.Label(header, text="Mini 3D", font=("Segoe UI", 9, "bold"))
    title_label.pack(side="left", padx=(2, 4))
    app.mini_3d_status_var = tk.StringVar(value="uruchamianie WebGL…")
    status_label = ttk.Label(header, textvariable=app.mini_3d_status_var, foreground="#666666", font=("Segoe UI", 8))
    status_label.pack(side="left")

    def persist():
        try:
            app.app_config.update({
                "mini_3d_expanded": bool(app.mini_3d_expanded_var.get()),
                "mini_3d_enabled": bool(app.mini_3d_enabled_var.get()),
                "mini_3d_show_body": bool(app.mini_3d_show_body_var.get()),
                "mini_3d_show_lid": bool(app.mini_3d_show_lid_var.get()),
                "mini_3d_show_pcb": bool(app.mini_3d_show_pcb_var.get()),
                "mini_3d_angle_x": float(app.mini_3d_angle_x),
                "mini_3d_angle_z": float(app.mini_3d_angle_z),
                "mini_3d_zoom": float(app.mini_3d_zoom),
                "mini_3d_width": int(app.mini_3d_width),
                "mini_3d_width_user_set": bool(app.mini_3d_width_user_set),
            })
            app.save_app_config()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    content = ttk.Frame(outer)
    content.pack(fill="both", expand=True, pady=(3, 0))
    app.mini_3d_content = content

    def _set_display_width(width):
        # Ustaw rzeczywistą szerokość bez zmiany wartości zapisanej przez użytkownika.
        width = max(34, int(width))
        try:
            outer.configure(width=width)
            parent.columnconfigure(2, minsize=width)
            parent.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        viewer = getattr(app, "embedded_mini_3d_viewer", None)
        if viewer is not None and viewer.ready:
            try:
                app.after_idle(viewer.resize)
            except Exception:
                viewer.resize()

    def _apply_user_width(width, *, save=False):
        width = max(300, min(720, int(width)))
        app.mini_3d_width = width
        if save:
            # `save=True` oznacza świadomą zmianę szerokości (drag/reset/API).
            # Od tej chwili kolejne wydania nie mogą nadpisywać preferencji.
            app.mini_3d_width_user_set = True
        if app.mini_3d_expanded_var.get():
            _set_display_width(width)
        if save:
            persist()

    app.set_mini_3d_panel_width = lambda width, save=False: _apply_user_width(width, save=save)

    def _resize_start(event):
        app._mini_3d_width_drag = (int(event.x_root), int(app.mini_3d_width))

    def _resize_move(event):
        start = getattr(app, "_mini_3d_width_drag", None)
        if not start or not app.mini_3d_expanded_var.get():
            return
        # Uchwyt leży po lewej stronie panelu: ruch w lewo zwiększa szerokość.
        width = start[1] + (start[0] - int(event.x_root))
        _apply_user_width(width, save=False)

    def _resize_end(_event=None):
        if getattr(app, "_mini_3d_width_drag", None) is None:
            return
        app._mini_3d_width_drag = None
        app.mini_3d_width_user_set = True
        persist()

    def _resize_reset(_event=None):
        _apply_user_width(380, save=True)
        return "break"

    resize_grip.bind("<ButtonPress-1>", _resize_start)
    resize_grip.bind("<B1-Motion>", _resize_move)
    resize_grip.bind("<ButtonRelease-1>", _resize_end)
    resize_grip.bind("<Double-Button-1>", _resize_reset)

    def apply_expanded():
        if app.mini_3d_expanded_var.get():
            resize_grip.grid()
            content.pack(fill="both", expand=True, pady=(3, 0))
            if not status_label.winfo_manager():
                status_label.pack(side="left")
            _set_display_width(app.mini_3d_width)
            toggle.configure(text="−")
            schedule(10)
            viewer = getattr(app, "embedded_mini_3d_viewer", None)
            if viewer is not None and viewer.ready:
                try:
                    viewer.restore()
                    app.after_idle(viewer.resize)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        else:
            content.pack_forget()
            resize_grip.grid_remove()
            # W1745A3: w stanie zwiniętym zostawiamy zawsze widoczny nagłówek
            # „Mini 3D” + przycisk „+”. Poprzednie 34 px potrafiły całkowicie
            # schować przycisk przywracania.
            status_label.pack_forget()
            _set_display_width(108)
            toggle.configure(text="+")
        persist()

    def set_expanded(value=True):
        app.mini_3d_expanded_var.set(bool(value))
        apply_expanded()

    toggle = ttk.Button(header, text="−", width=3, command=lambda: set_expanded(not app.mini_3d_expanded_var.get()))
    toggle.pack(side="right")
    app.restore_mini_3d_panel = lambda: set_expanded(True)
    app.toggle_mini_3d_panel = lambda: set_expanded(not app.mini_3d_expanded_var.get())
    title_label.bind("<Double-Button-1>", lambda _e: set_expanded(True) if not app.mini_3d_expanded_var.get() else None)

    tools = ttk.Frame(content)
    tools.pack(fill="x", pady=(0, 3))

    web_host = tk.Frame(content, width=398, height=360, bg="#eef3f8", highlightthickness=1, highlightbackground="#aab2bd")
    web_host.pack(fill="both", expand=True)
    web_host.pack_propagate(False)
    app.mini_3d_web_host = web_host

    # Canvas pozostaje pod spodem wyłącznie jako bezpieczny fallback.
    canvas = tk.Canvas(web_host, width=398, height=360, bg="#f7f8fa", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    app.mini_3d_canvas = canvas

    def project_point(point, center, scale):
        x, y, z = point
        az = math.radians(app.mini_3d_angle_z)
        ax = math.radians(app.mini_3d_angle_x)
        x1 = x * math.cos(az) - y * math.sin(az)
        y1 = x * math.sin(az) + y * math.cos(az)
        y2 = y1 * math.cos(ax) - z * math.sin(ax)
        z2 = y1 * math.sin(ax) + z * math.cos(ax)
        return center[0] + x1 * scale, center[1] - z2 * scale

    def draw_box(w, d, h, z0, fill, outline, tag):
        pts = [
            (-w/2,-d/2,z0), (w/2,-d/2,z0), (w/2,d/2,z0), (-w/2,d/2,z0),
            (-w/2,-d/2,z0+h), (w/2,-d/2,z0+h), (w/2,d/2,z0+h), (-w/2,d/2,z0+h),
        ]
        p = [project_point(v, center, scale) for v in pts]
        faces = [(0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7), (4,5,6,7)]
        for face in faces:
            coords = [coord for idx in face for coord in p[idx]]
            canvas.create_polygon(*coords, fill=fill, outline=outline, width=1, tags=(tag,))

    def draw_cylinder(d, h, z0, fill, outline, tag, segments=28):
        radius = max(d / 2.0, 0.5)
        top = [project_point((math.cos(2 * math.pi * i / segments) * radius, math.sin(2 * math.pi * i / segments) * radius, z0 + h), center, scale) for i in range(segments)]
        bottom = [project_point((math.cos(2 * math.pi * i / segments) * radius, math.sin(2 * math.pi * i / segments) * radius, z0), center, scale) for i in range(segments)]
        order = sorted(range(segments), key=lambda idx: (bottom[idx][1] + top[idx][1]) / 2.0, reverse=True)
        for idx in order:
            j = (idx + 1) % segments
            coords = [*bottom[idx], *bottom[j], *top[j], *top[idx]]
            canvas.create_polygon(*coords, fill=fill, outline=outline, width=1, tags=(tag,))
        canvas.create_polygon(*[coord for pt in top for coord in pt], fill=fill, outline=outline, width=1, tags=(tag,))

    def render():
        app._mini_3d_after_id = None
        canvas.delete("all")
        if not app.mini_3d_enabled_var.get():
            canvas.create_text(133, 112, text="Mini 3D wyłączone", fill="#777777", font=("Segoe UI", 10, "bold"))
            app.mini_3d_status_var.set("wyłączone")
            return
        try:
            round_case = str(getattr(getattr(app, "case_shape", None), "get", lambda: "")() or "").strip().lower() in {"okrągła", "okragla", "round", "circle"}
            if round_case:
                round_d = max(1.0, app.get_entry_float("round_d", app.get_entry_float("case_w", 80.0)))
                w = round_d
                d = round_d
            else:
                w = max(1.0, app.get_entry_float("case_w", 80.0))
                d = max(1.0, app.get_entry_float("case_l", 120.0))
            h = max(1.0, app.get_entry_float("case_h", 35.0))
            lid_th = max(0.5, app.get_entry_float("lid_th", 2.4))
            split = app.get_entry_float("shell_split_z", h * 0.5)
            pcb_w = max(1.0, app.get_entry_float("pcb_board_w", app.get_entry_float("pcb_w", w * 0.7)))
            pcb_l = max(1.0, app.get_entry_float("pcb_board_l", app.get_entry_float("pcb_l", d * 0.7)))
            pcb_th = max(0.3, app.get_entry_float("pcb_board_th", app.get_entry_float("pcb_th", 1.6)))
        except Exception as exc:
            canvas.create_text(12, 12, anchor="nw", text=f"Brak danych do Mini 3D\n{exc}", fill="#9b1c1c")
            app.mini_3d_status_var.set("oczekuje na dane")
            return

        cw = max(120, canvas.winfo_width())
        ch = max(120, canvas.winfo_height())
        nonlocal center, scale
        center = (cw * 0.50, ch * 0.58)
        base = max(w, d, h * 2.0)
        scale = min(cw, ch) * 0.62 / base * max(0.45, min(2.5, app.mini_3d_zoom))

        canvas.create_text(8, 7, anchor="nw", text=f"{w:.1f} × {d:.1f} × {h:.1f} mm", fill="#48515c", font=("Segoe UI", 8))
        if app.mini_3d_show_body_var.get():
            body_h = min(max(split, 1.0), h)
            if round_case:
                draw_cylinder(w, body_h, 0.0, "#d7e8f7", "#3973a6", "body")
            else:
                draw_box(w, d, body_h, 0.0, "#d7e8f7", "#3973a6", "body")
        if app.mini_3d_show_pcb_var.get():
            pcb_z0 = max(2.0, min(h*0.35, h-pcb_th))
            if round_case:
                draw_cylinder(min(pcb_w, pcb_l, w*0.92), pcb_th, pcb_z0, "#cce7cf", "#3e7d48", "pcb")
            else:
                draw_box(min(pcb_w,w*0.92), min(pcb_l,d*0.92), pcb_th, pcb_z0, "#cce7cf", "#3e7d48", "pcb")
        if app.mini_3d_show_lid_var.get():
            gap = max(4.0, h * 0.18)
            if round_case:
                draw_cylinder(w, lid_th, h + gap, "#f4e3bd", "#a97824", "lid")
            else:
                draw_box(w, d, lid_th, h + gap, "#f4e3bd", "#a97824", "lid")
        canvas.create_text(cw-8, ch-7, anchor="se", text="LPM: obrót  •  rolka: zoom", fill="#6a727c", font=("Segoe UI", 8))
        if bool(getattr(app, "_mini3d_exact_dirty", True)):
            app.mini_3d_status_var.set("szybki · 3D nieaktualne")
        else:
            app.mini_3d_status_var.set("3D aktualne")

    center = (133, 135)
    scale = 1.0

    def schedule(delay=360):
        try:
            if app._mini_3d_after_id is not None:
                app.after_cancel(app._mini_3d_after_id)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            app._mini_3d_after_id = app.after(max(1, int(delay)), render)
        except Exception:
            render()

    app.schedule_mini_3d_refresh = schedule
    app.refresh_mini_3d_now = render

    # R9.3B6: osobny, stabilny footer Mini3D.
    # `mini_3d_web_status_var` pozostaje technicznym kanałem statusu i może być
    # często nadpisywany przez synchronizację FAST/EXACT. Footer widoczny dla
    # użytkownika nie może przez to znikać ani zamieniać się w diagnostykę.
    app.mini_3d_web_status_var = tk.StringVar(value="Viewer WEB gotowy")
    # R9.3B9: dwa natywne wiersze pod WebView2. Pierwszy niesie parametry
    # renderera, drugi czytelny stan użytkowy. Żaden nie może być przycięty
    # przez natywne okno Chromium.
    app.mini_3d_telemetry_var = tk.StringVar(value="Podgląd konstrukcyjny WebGL · oczekiwanie na dane…")
    app.mini_3d_footer_var = tk.StringVar(value="Podgląd konstrukcyjny · model wycentrowany")
    # R9.8A: globalny UIStateManager nie może przechowywać callbacku, który
    # domyka ``app`` silną referencją. Handler zachowuje tylko weakref.
    app_ref = weakref.ref(app)

    def sync_registered_webgl(*, force=False, request_exact=False):
        target_app = app_ref()
        if target_app is None:
            return False
        return sync_desktop_web_viewer(
            target_app, force=force, request_exact=request_exact
        )

    ui_state_manager.register_webgl_sync_handler(app, sync_registered_webgl)
    app.request_exact_mini3d_refresh = lambda: request_exact_mini3d_refresh(app)
    app.open_desktop_web_viewer = lambda: open_desktop_web_viewer(app)

    def reset_view():
        app.mini_3d_angle_x = -24.0
        app.mini_3d_angle_z = 34.0
        app.mini_3d_zoom = 1.0
        persist(); render()

    def option_changed():
        persist(); schedule(10)

    def start_embedded():
        viewer = getattr(app, "embedded_mini_3d_viewer", None)
        if viewer is not None:
            # A41F1: „Uruchom” jest pełnym ręcznym recovery. Nie ufamy już
            # samemu niezerowemu HWND — viewer sprawdza IsWindow, próbuje
            # ponownie przejąć dziecko Chromium, a w razie potrzeby restartuje Edge.
            viewer.ensure_healthy(manual=True)
            if viewer.ready:
                try:
                    viewer.fit()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def refresh_all():
        # FIX278W1740B: tylko ten przycisk uruchamia dokładny OpenSCAD.
        # Nie przeładowujemy WebView2 — dotychczasowy pełny model pozostaje
        # widoczny, a nowy overlay zostanie podmieniony atomowo po zakończeniu.
        app.mini_3d_web_status_var.set("Dokładny model 3D — render OpenSCAD w tle…")
        app.mini_3d_status_var.set("render dokładny…")
        request_exact_mini3d_refresh(app)
        viewer = getattr(app, "embedded_mini_3d_viewer", None)
        if viewer is not None and viewer.ready:
            viewer.resize()
            try:
                app.after(500, viewer.fit)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        else:
            render()

    def fit_embedded():
        viewer = getattr(app, "embedded_mini_3d_viewer", None)
        if viewer is not None and viewer.ready:
            viewer.restore()
            viewer.resize()
            viewer.fit()
            app.mini_3d_web_status_var.set("Model 3D dopasowany i wycentrowany")
            app.mini_3d_footer_var.set("Podgląd konstrukcyjny · model wycentrowany")
        else:
            reset_view()

    from caselab_ui.mini_3d_toolbar import build_mini_toolbar
    build_mini_toolbar(
        tools, refresh_all, fit_embedded, start_embedded,
        app.open_desktop_web_viewer,
    )
    # R9.3B9: telemetria i opis użytkowy są natywnymi wierszami Tk.
    # WebView2 kończy się powyżej nich, więc DPI/ramka Chromium nie może
    # przykryć żadnego tekstu.
    telemetry_label = ttk.Label(
        content,
        textvariable=app.mini_3d_telemetry_var,
        foreground="#4b5563",
        font=("Segoe UI", 8),
        anchor="w",
    )
    telemetry_label.pack(fill="x", anchor="w", pady=(3, 0))
    footer_label = ttk.Label(
        content,
        textvariable=app.mini_3d_footer_var,
        foreground="#2563a6",
        font=("Segoe UI", 8),
        anchor="w",
    )
    footer_label.pack(fill="x", anchor="w", pady=(1, 0))

    def drag_start(event):
        app._mini_3d_drag_start = (event.x, event.y, app.mini_3d_angle_z, app.mini_3d_angle_x)

    def drag_move(event):
        start = app._mini_3d_drag_start
        if not start:
            return
        app.mini_3d_angle_z = start[2] + (event.x-start[0]) * 0.7
        app.mini_3d_angle_x = max(-80.0, min(20.0, start[3] + (event.y-start[1]) * 0.5))
        render()

    def drag_end(_event):
        app._mini_3d_drag_start = None
        persist()

    def wheel(event):
        delta = getattr(event, "delta", 0)
        direction = 1 if delta > 0 or getattr(event, "num", 0) == 4 else -1
        app.mini_3d_zoom = max(0.45, min(2.5, app.mini_3d_zoom * (1.10 if direction > 0 else 1/1.10)))
        render(); persist()
        return "break"

    canvas.bind("<ButtonPress-1>", drag_start)
    canvas.bind("<B1-Motion>", drag_move)
    canvas.bind("<ButtonRelease-1>", drag_end)
    canvas.bind("<MouseWheel>", wheel)
    canvas.bind("<Button-4>", wheel)
    canvas.bind("<Button-5>", wheel)
    canvas.bind("<Configure>", lambda _e: schedule(60))
    # A50H6: EmbeddedWebViewer ma jeden własny, debounced <Configure>.
    # Drugi bezpośredni resize z H5 powodował dwa MoveWindow dla jednego layoutu.

    if not app.mini_3d_expanded_var.get():
        content.pack_forget()
        resize_grip.grid_remove()
        status_label.pack_forget()
        _set_display_width(108)
        toggle.configure(text="+")
    else:
        _set_display_width(app.mini_3d_width)
    def embedded_ready():
        try:
            canvas.pack_forget()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # R9.1B11: sygnał dla pojedynczego splash-a startowego.
        # Ustawiamy go dopiero, gdy osadzony viewer zgłosi rzeczywistą gotowość.
        # R9.5A: on_ready jest teraz emitowane dopiero po handshake
        # gl=ready + scene=ready + co najmniej jednej zatwierdzonej klatce.
        app._startup_mini3d_ready = True
        app._startup_mini3d_failed = False
        try:
            app._startup_set_phase("Mini3D gotowe…", 98)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        app.mini_3d_status_var.set("WebGL osadzony")
        app.mini_3d_web_status_var.set("Podgląd konstrukcyjny · model wycentrowany")
        app.mini_3d_footer_var.set("Podgląd konstrukcyjny · model wycentrowany")
        # R9.1B3: po regresji B2 nie zmieniamy geometrii HWND. Zbieramy wyłącznie
        # diagnostykę host/child/DPI, aby następna korekta była oparta na faktach.
        def _show_embed_metrics():
            viewer = getattr(app, "embedded_mini_3d_viewer", None)
            if viewer is None or not viewer.ready:
                return
            try:
                metrics = viewer.debug_geometry()
                app._mini_3d_geometry_diagnostics = metrics
                app.write_log(f"Mini3D DPI · {metrics}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            app.after(220, _show_embed_metrics)
            app.after(900, _show_embed_metrics)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # A50H5: stabilizacja po SetParent jest wykonywana centralnie przez
        # EmbeddedWebViewer. Nie planujemy tu drugiego zestawu fit/focus.

    def embedded_lost(message):
        # A41F1: podczas automatycznego odzyskiwania pokazujemy lekki Canvas
        # zamiast pustej szarej ramki. Po powrocie WebGL embedded_ready()
        # ponownie go schowa.
        try:
            if not canvas.winfo_manager():
                canvas.pack(fill="both", expand=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        render()
        app.mini_3d_status_var.set("odzyskiwanie WebGL…")
        try:
            app.mini_3d_footer_var.set("Podgląd konstrukcyjny · odzyskiwanie WebGL…")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        app.mini_3d_web_status_var.set(str(message))

    def embedded_error(message):
        app._startup_mini3d_failed = True
        try:
            if not canvas.winfo_manager():
                canvas.pack(fill="both", expand=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        app.mini_3d_status_var.set("fallback Canvas")
        app.mini_3d_web_status_var.set(f"WEB niedostępny: {message}")
        render()

    app.embedded_mini_3d_viewer = EmbeddedWebViewer(
        app,
        web_host,
        on_ready=embedded_ready,
        on_error=embedded_error,
        on_lost=embedded_lost,
    )
    app.restore_embedded_mini_3d = lambda: (
        app.embedded_mini_3d_viewer.ensure_healthy(manual=True),
    ) if getattr(app, "embedded_mini_3d_viewer", None) is not None else None
    def _recover_mini3d_after_map(event=None):
        try:
            if event is not None and event.widget is not app:
                return
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        viewer = getattr(app, "embedded_mini_3d_viewer", None)
        if viewer is not None:
            try:
                app.after(140, lambda: viewer.ensure_healthy(manual=False))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    try:
        app.bind("<Map>", _recover_mini3d_after_map, add="+")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # A50H5 FAST STARTUP:
    # - startujemy proces Mini3D wcześnie, aby Edge/serwer pracowały równolegle
    #   z pozostałymi zadaniami startowymi Tk,
    # - usunięto wymuszony sync po 420 ms; EmbeddedWebViewer.start() wykonuje
    #   dokładnie jedną synchronizację przed startem serwera,
    # - lekki Canvas fallback rysujemy chwilę później i tylko jako zabezpieczenie.
    app.after(80, app.embedded_mini_3d_viewer.start)
    app.after(140, render)
    return outer
