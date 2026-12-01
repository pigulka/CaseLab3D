"""Widok diagnostyczny Preview Scheduler oraz lekkiego kanału Mini3D."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import tkinter as tk
from tkinter import ttk


def show_preview_scheduler_diagnostics(app):
    win = tk.Toplevel(app)
    win.title(
        f"Diagnostyka podglądu — "
        f"{app.APP_VERSION_LABEL if hasattr(app, 'APP_VERSION_LABEL') else 'CaseLab 3D'}"
    )
    win.geometry("860x790")
    win.minsize(740, 640)
    win.transient(app)

    outer = ttk.Frame(win, padding=12)
    outer.pack(fill="both", expand=True)
    ttk.Label(
        outer,
        text="Preview Scheduler + LIVE 2D + Mini3D LIVE — diagnostyka",
        font=("Segoe UI", 14, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        outer,
        text=(
            "Scheduler łączy serię żądań odświeżenia w jeden render. "
            "Sekcja LIVE 2D mierzy lokalny partial redraw i pilnuje kontraktu 0 pełnych "
            "renderów podczas B1-Motion. Mini3D LIVE pokazuje pakiety roboczego obrysu, "
            "ich opóźnienia, scalanie oraz odrzucone callbacki starszej interakcji."
        ),
        wraplength=770,
    ).pack(anchor="w", pady=(2, 10))

    stats_var = tk.StringVar(value="")
    partial_var = tk.StringVar(value="")
    live_var = tk.StringVar(value="")
    tree = ttk.Treeview(outer, columns=("reason", "count"), show="headings", height=11)
    tree.heading("reason", text="Źródło żądania")
    tree.heading("count", text="Liczba")
    tree.column("reason", width=520, anchor="w")
    tree.column("count", width=120, anchor="center")
    tree.pack(fill="both", expand=True)

    ttk.Label(outer, textvariable=stats_var, justify="left", font=("Consolas", 10)).pack(
        fill="x", pady=(10, 4)
    )
    partial_frame = ttk.LabelFrame(outer, text="LIVE 2D — partial redraw W1744B", padding=(8, 6))
    partial_frame.pack(fill="x", pady=(2, 6))
    ttk.Label(partial_frame, textvariable=partial_var, justify="left", font=("Consolas", 10)).pack(
        fill="x"
    )

    live_frame = ttk.LabelFrame(outer, text="Lekka interakcja Mini3D", padding=(8, 6))
    live_frame.pack(fill="x", pady=(2, 6))
    ttk.Label(live_frame, textvariable=live_var, justify="left", font=("Consolas", 10)).pack(
        fill="x"
    )

    def partial_stats():
        try:
            from caselab_ui.preview.partial_2d_drag_overlay import get_partial_2d_diagnostics

            return get_partial_2d_diagnostics(app)
        except Exception:
            return {}

    def live_stats():
        try:
            from caselab_ui.preview.live_mini3d_interaction import get_live_mini3d_diagnostics

            return get_live_mini3d_diagnostics(app)
        except Exception:
            return {}

    def refresh():
        stats = app.preview_scheduler.get_stats()
        stats_var.set(
            f"Żądania: {stats['requests']}    Rzeczywiste rendery: {stats['renders']}    "
            f"Połączone: {stats['coalesced']}\n"
            f"Błędy: {stats['errors']}    W trakcie: {stats['rendering']}    "
            f"Oczekuje: {stats['pending']}\n"
            f"Średni render: {stats['average_render_ms']:.1f} ms    "
            f"Ostatni: {stats['last_render_ms']:.1f} ms    "
            f"Maksymalny: {stats['max_render_ms']:.1f} ms"
        )
        tree.delete(*tree.get_children())
        for reason, count in stats.get("reasons", []):
            tree.insert("", "end", values=(reason, count))

        partial = partial_stats()
        if partial:
            invariant_ok = bool(partial.get("zero_full_redraw_during_drag", False))
            partial_var.set(
                f"Aktywny drag: {bool(partial.get('in_geometry_drag'))}    LIVE 2D: {bool(partial.get('active'))}    "
                f"Sesje: {partial.get('sessions', 0)}    Klatki: {partial.get('frames', 0)}\n"
                f"Klatka ostatnia / średnia / maks.: {partial.get('last_update_ms', 0.0):.3f} / "
                f"{partial.get('average_update_ms', 0.0):.3f} / {partial.get('max_update_ms', 0.0):.3f} ms    "
                f"Obrysy: {partial.get('last_boxes', 0)}\n"
                f"Zablokowane żądania pełnego redraw: {partial.get('suppressed_requests', 0)}    "
                f"Twarda bramka: {partial.get('hard_guard_blocks', 0)}\n"
                f"Pełne rendery podczas drag: {partial.get('full_redraws_during_drag', 0)}    "
                f"Kontrakt 0 redraw: {'OK' if invariant_ok else 'NARUSZONY'}\n"
                f"Pełne rendery łącznie: {partial.get('full_redraws', 0)}    "
                f"Hitboxy po ostatnim: {partial.get('last_hitbox_count', 0)}    "
                f"Rodzaj: {partial.get('last_kind') or '-'}    Powód: {partial.get('last_reason') or '-'}"
            )
        else:
            partial_var.set("LIVE 2D: brak danych diagnostycznych.")

        live = live_stats()
        if live:
            live_var.set(
                f"Aktywny: {bool(live.get('active'))}    Oczekujący: {bool(live.get('pending'))}    "
                f"Epoka: {live.get('epoch', 0)}    Sekwencja: {live.get('last_sequence', 0)}\n"
                f"Zaplanowane: {live.get('scheduled', 0)}    Zapisane: {live.get('writes', 0)}    "
                f"Aktywne: {live.get('active_writes', 0)}    Czyszczenia: {live.get('clear_writes', 0)}\n"
                f"Scalone: {live.get('coalesced', 0)}    Odrzucone stare callbacki: "
                f"{live.get('stale_callbacks', 0)}    Błędy: {live.get('errors', 0)}\n"
                f"Opóźnienie ostatnie / maks.: {live.get('last_latency_ms', 0.0):.1f} / "
                f"{live.get('max_latency_ms', 0.0):.1f} ms    "
                f"Rodzaj: {live.get('last_kind') or '-'}    Powód: {live.get('last_reason') or '-'}\n"
                f"Plik runtime: {bool(live.get('runtime_exists'))}    "
                f"Rozmiar: {live.get('runtime_bytes', 0)} B"
            )
        else:
            live_var.set("Kanał Mini3D LIVE: brak danych diagnostycznych.")

    def clear_partial_overlay():
        try:
            from caselab_ui.preview.partial_2d_drag_overlay import clear_partial_2d_drag_overlay

            clear_partial_2d_drag_overlay(app, reason="diagnostics_manual_clear")
        finally:
            refresh()

    def clear_live_overlay():
        try:
            from caselab_ui.preview.live_mini3d_interaction import clear_live_mini3d_interaction

            clear_live_mini3d_interaction(app, reason="diagnostics_manual_clear", force=True)
        finally:
            refresh()

    def reset_all_stats():
        app.preview_scheduler.reset_stats()
        app.preview_cache.reset_stats()
        try:
            from caselab_ui.preview.partial_2d_drag_overlay import reset_partial_2d_diagnostics

            reset_partial_2d_diagnostics(app)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            from caselab_ui.preview.live_mini3d_interaction import reset_live_mini3d_diagnostics

            reset_live_mini3d_diagnostics(app)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        refresh()

    buttons = ttk.Frame(outer)
    buttons.pack(fill="x", pady=(4, 0))
    ttk.Button(buttons, text="Odśwież dane", command=refresh).pack(side="left")
    ttk.Button(
        buttons,
        text="Wymuś render teraz",
        command=lambda: (app.draw_preview("diagnostics_force", immediate=True), refresh()),
    ).pack(side="left", padx=6)
    ttk.Button(
        buttons,
        text="Wyczyść cache",
        command=lambda: (app.preview_cache.invalidate("diagnostics"), refresh()),
    ).pack(side="left")
    ttk.Button(buttons, text="Wyczyść LIVE 2D", command=clear_partial_overlay).pack(side="left", padx=6)
    ttk.Button(buttons, text="Wyczyść duch 3D", command=clear_live_overlay).pack(side="left")
    ttk.Button(buttons, text="Wyzeruj statystyki", command=reset_all_stats).pack(side="left")
    ttk.Button(buttons, text="Zamknij", command=win.destroy).pack(side="right")

    refresh()
    return win
