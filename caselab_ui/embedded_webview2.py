"""Osadzenie lokalnego viewera WebGL w ramce Tkinter na Windows — FIX278W1713B / Z69.

Nie wymaga biblioteki Python typu pywebview. Uruchamia Microsoft Edge w trybie
aplikacji, a następnie osadza jego natywne okno w istniejącym HWND ramki Tk.
Jeżeli Edge/WebView2 nie jest dostępny albo osadzenie się nie powiedzie, caller
może zachować lekki renderer Canvas jako fallback.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_app.ui_state_manager import io_adapter as _ui_io_adapter
io_fs = _ui_io_adapter()
import ctypes
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from ctypes import wintypes
from pathlib import Path
from urllib.parse import unquote

from caselab_ui.desktop_web_viewer import (
    _browser_candidates,
    _runtime_dir,
    begin_web_server_start,
    ensure_web_server,
    poll_web_server_start,
)


def _native_embed_scale_for_dpi(host_dpi: int | float, target_dpi: int | float) -> float:
    """R7.8a: przelicz logiczny rozmiar hosta na układ pikseli Chromium.

    ``GetClientRect`` hosta Tk zwraca wymiary w przestrzeni DPI jego HWND.
    Osadzane okno Edge/Chromium może jednak pracować w innej przestrzeni DPI.
    Typowy przypadek na Windows 150% to host=96 DPI i Chromium=144 DPI,
    więc natywny child musi dostać rozmiar 1.5x większy. Gdy oba HWND są już
    per-monitor-aware (np. 144 -> 144), współczynnik pozostaje 1.0.
    """
    try:
        host = float(host_dpi)
        target = float(target_dpi)
    except (TypeError, ValueError):
        return 1.0
    if host <= 0.0 or target <= 0.0:
        return 1.0
    scale = target / host
    # Odrzuć wartości ewidentnie uszkodzone z atrap/starych WinAPI.
    if not 0.5 <= scale <= 4.0:
        return 1.0
    if abs(scale - 1.0) < 0.01:
        return 1.0
    return scale


def _browser_device_scale_for_host(host_widget) -> float:
    """R9.1B4: CSS/DPR Chromium musi odpowiadać skali logicznego hosta Tk.

    Reparentowany Edge zachowuje własny raster. Na Windows ze skalą Tk 150%
    obserwowaliśmy host ~710 px, child ~1050 px i jednocześnie dpr=1.00.
    W takim układzie natywny child ma poprawny fizyczny rozmiar, ale strona
    układa się w ~1050 CSS px zamiast ~700 CSS px. Wyznaczamy więc skalę
    przeglądarki z efektywnego DPI Tk względem DPI HWND hosta.
    """
    try:
        host_hwnd = int(host_widget.winfo_id())
        get_dpi = getattr(ctypes.windll.user32, "GetDpiForWindow", None) if os.name == "nt" else None
        host_dpi = 96.0
        if callable(get_dpi):
            get_dpi.argtypes = [wintypes.HWND]
            get_dpi.restype = wintypes.UINT
            host_dpi = float(get_dpi(host_hwnd) or 96.0)
        tk_dpi = float(host_widget.winfo_fpixels("1i"))
        if not (host_dpi > 0.0 and tk_dpi > 0.0):
            return 1.0
        scale = tk_dpi / host_dpi
        if not 0.75 <= scale <= 3.0:
            return 1.0
        if abs(scale - 1.0) < 0.01:
            return 1.0
        return scale
    except Exception:
        return 1.0


def _embedding_user32():
    """Z150: jawne typy HWND/LONG_PTR — ctypes domyślnie używa 32-bitowego int."""
    u = ctypes.windll.user32
    signatures = {
        "GetParent": ([wintypes.HWND], wintypes.HWND),
        "SetParent": ([wintypes.HWND, wintypes.HWND], wintypes.HWND),
        "GetClientRect": ([wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        "MoveWindow": ([wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.BOOL], wintypes.BOOL),
        "SetWindowPos": ([wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT], wintypes.BOOL),
        "ShowWindowAsync": ([wintypes.HWND, ctypes.c_int], wintypes.BOOL),
    }
    suffix = "PtrW" if ctypes.sizeof(ctypes.c_void_p) == 8 else "W"
    signatures["GetWindowLong" + suffix] = ([wintypes.HWND, ctypes.c_int], ctypes.c_ssize_t)
    signatures["SetWindowLong" + suffix] = ([wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t)
    for name, (args, result) in signatures.items():
        fn = getattr(u, name)
        fn.argtypes, fn.restype = args, result
    return u


# R9.12C: okno Chromium należy do innego procesu. Synchroniczne SetWindowPos,
# MoveWindow, ShowWindow, RedrawWindow(RDW_UPDATENOW) i UpdateWindow blokują
# wątek Tk do czasu obsłużenia komunikatu przez tamten proces, a w trakcie
# oczekiwania Windows dostarcza do okna Tk komunikaty zwrotne. Tk wywołuje
# wtedy callback Pythona, gdy ctypes ma zwolniony GIL -> „Fatal Python error:
# PyEval_RestoreThread ... the GIL is released” (log z Windows, Python 3.14,
# embedded_webview2._embed -> SetWindowPos z SWP_FRAMECHANGED).
# Wersje asynchroniczne tylko wysyłają żądanie do wątku okna i wracają.
SWP_ASYNCWINDOWPOS = 0x4000
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010


def _set_window_pos_async(hwnd, x, y, width, height, flags) -> bool:
    """SetWindowPos bez blokowania wątku Tk (SWP_ASYNCWINDOWPOS)."""
    return bool(_embedding_user32().SetWindowPos(
        hwnd, None, int(x), int(y), int(width), int(height), int(flags) | SWP_ASYNCWINDOWPOS,
    ))


def _move_window_async(hwnd, x, y, width, height) -> bool:
    """Odpowiednik MoveWindow(..., True) bez synchronicznego oczekiwania."""
    return _set_window_pos_async(hwnd, x, y, width, height, _SWP_NOZORDER | _SWP_NOACTIVATE)


def _show_window_async(hwnd, command) -> bool:
    """ShowWindowAsync: nie czeka na wątek okna Chromium."""
    user32 = _embedding_user32()
    show = getattr(user32, "ShowWindowAsync", None)
    if callable(show):
        return bool(show(hwnd, int(command)))
    return bool(user32.ShowWindow(hwnd, int(command)))


# R9.12D: klasyfikacja próbek compositora Mini3D.
# Pusty compositor WebView2 to jednolita plama (1-2 kolory po kwantyzacji,
# rozpiętość luminancji ~0). Poprawnie wyrenderowana, oddalona scena też bywa
# w >90% biała (jasne tło + mały model), ale ma wiele kolorów i duży kontrast.
# Sam udział bieli NIE może więc oznaczać pustej powierzchni - inaczej watchdog
# w kółko restartuje sprawne Mini3D (log: white=0.915 q=9 span=94 -> restart).
VISUAL_DOMINANT_RATIO = 0.90
VISUAL_DOMINANT_MAX_COLORS = 3
VISUAL_UNIFORM_MAX_COLORS = 2
VISUAL_UNIFORM_MAX_SPAN = 10
VISUAL_CONTENT_MIN_SPAN = 40


def classify_visual_samples(pixels) -> tuple[bool, str]:
    """Zwraca (czy_pusty, opis) dla listy próbek (r, g, b) z compositora."""
    count = len(pixels)
    if count <= 0:
        return False, "no_samples"
    near_white = sum(1 for r, g, b in pixels if r >= 252 and g >= 252 and b >= 252)
    near_black = sum(1 for r, g, b in pixels if r <= 7 and g <= 7 and b <= 7)
    white_ratio = near_white / count
    black_ratio = near_black / count
    # Kwantyzacja 16 poziomów na kanał jest odporna na drobny dithering.
    quantized = {(r // 16, g // 16, b // 16) for r, g, b in pixels}
    lumas = [(r * 299 + g * 587 + b * 114) // 1000 for r, g, b in pixels]
    luma_span = max(lumas) - min(lumas)
    uniform = len(quantized) <= VISUAL_UNIFORM_MAX_COLORS and luma_span <= VISUAL_UNIFORM_MAX_SPAN
    dominant = white_ratio >= VISUAL_DOMINANT_RATIO or black_ratio >= VISUAL_DOMINANT_RATIO
    has_content = len(quantized) > VISUAL_DOMINANT_MAX_COLORS and luma_span >= VISUAL_CONTENT_MIN_SPAN
    blank = uniform or (dominant and not has_content)
    detail = (
        f"white={white_ratio:.3f} black={black_ratio:.3f} "
        f"q={len(quantized)} span={luma_span}"
    )
    return bool(blank), detail


class EmbeddedWebViewer:
    """Kontroler natywnego okna Edge osadzonego w widgetcie Tkinter."""

    POLL_MS = 120
    START_TIMEOUT_S = 10.0
    # R9.12J: ile watchdog czeka na serwer i uruchomienie Chromium przy starcie,
    # zanim potraktuje brak procesu jako awarię.
    STARTUP_LAUNCH_GRACE_S = 30.0
    # R9.5B: zimny start Chromium potrafi zwrócić gotowy HWND odrobinę
    # wcześniej niż SetParent/FRAMECHANGED jest akceptowany przez compositor.
    # Nie kończymy startupu po pojedynczej porażce osadzenia.
    ATTACH_RETRY_MS = 90
    HEALTH_MS = 2200
    HEARTBEAT_STALE_S = 8.0
    # A41F3: heartbeat sam w sobie jest tylko sygnałem diagnostycznym.
    # Restart może wywołać dopiero realny brak odpowiedzi natywnego okna.
    NATIVE_PING_TIMEOUT_MS = 320
    NATIVE_UNRESPONSIVE_LIMIT = 4
    NATIVE_UNRESPONSIVE_RETRY_MS = 1800
    RECOVERY_RETRY_MS = 280
    # A41F4: po realnej utracie HWND nie zabijaj od razu działającego Edge.
    # Chromium potrafi odtworzyć swoje okno aplikacji po kilku sekundach.
    REATTACH_GRACE_S = 12.0
    DEAD_PROCESS_RESTART_GRACE_S = 0.8
    EXACT_POST_RENDER_GRACE_S = 45.0
    # Z66: HWND może nadal istnieć, mimo że Edge zgubił stronę Mini3D i
    # pokazał zwykłą kartę/profil. Taki przypadek nie może być uznany za
    # zdrowy tylko dlatego, że IsWindow() i WM_NULL nadal odpowiadają.
    IDENTITY_LOST_GRACE_S = 5.0

    # Z68: HWND, parent i heartbeat mogą być poprawne, a mimo to warstwa
    # kompozytora Chromium potrafi po czasie zostać całkowicie biała/czarna.
    # Kontrola obrazu jest rzadsza niż zwykły health-check i działa wyłącznie,
    # gdy główne okno CaseLab jest faktycznie na pierwszym planie. Dzięki temu
    # nie mylimy zasłoniętego/minimalizowanego okna z awarią Mini3D.
    VISUAL_PROBE_INTERVAL_S = 6.0
    VISUAL_MIN_READY_S = 4.0
    # Z69/R9.3B1: po potwierdzeniu pustego compositora recovery ma mieć twardy
    # czas, ale pierwszy etap nie może od razu reparentować Chromium. Krótki
    # biały frame podczas FIT/rebuild jest legalny i natychmiastowy re-embed
    # powodował widoczne znikanie/pojawianie się panelu Mini3D.
    VISUAL_SOFT_REPAINT_DELAY_MS = 900
    VISUAL_REEMBED_DELAY_MS = 2500
    VISUAL_RELOAD_DELAY_MS = 7000

    def __init__(self, app, host_widget, *, on_ready=None, on_error=None, on_lost=None):
        self.app = app
        self.host = host_widget
        self.on_ready = on_ready
        self.on_error = on_error
        self.on_lost = on_lost
        self.process = None
        self.hwnd = 0
        self._poll_after = None
        self._health_after = None
        self._deadline = 0.0
        self._destroyed = False
        self._started_at = 0.0
        self._profile_dir = None
        self._window_token = uuid.uuid4().hex[:12]
        self._lost_since = 0.0
        # R9.12H: czy Mini3D było już choć raz osadzone w tej sesji.
        self._embedded_once = False
        self._last_title = ""
        self._last_title_change_at = 0.0
        self._reload_attempted_at = 0.0
        self._restart_times = []
        self._recovering = False
        # A41F2: heartbeat JS może być chwilowo nieregularny podczas ciężkiego
        # ręcznego renderu OpenSCAD oraz podczas późniejszego wczytywania dużego
        # STL do WebGL. HWND nadal jest wtedy kontrolowany, ale sam brak zmiany
        # tytułu nie może wywołać fałszywego restartu viewera.
        self._heartbeat_suspend_until = 0.0
        # A41F3: licznik rzeczywistych timeoutów Win32. Zwykły brak zmiany
        # heartbeat JS nie zwiększa już ryzyka restartu.
        self._native_unresponsive_count = 0
        self._heartbeat_stale_notified = False
        # Z66: osobny licznik utraty tożsamości strony. Jest niezależny od
        # heartbeat stale: brak tokenu/gl=ready oznacza inną stronę niż viewer.
        self._identity_lost_since = 0.0
        # Z68: stan watchdog-a realnego obrazu. Pierwszy pusty odczyt wykonuje
        # tylko ponowne osadzenie/repaint, drugi przeładowuje stronę, a trzeci
        # dopiero restartuje dedykowany proces Edge.
        self._visual_blank_count = 0
        self._visual_next_probe_at = 0.0
        self._visual_last_detail = ""
        self._visual_recovery_due_at = 0.0
        # A50H5: start serwera WEB jest stanem asynchronicznym odpytywanym
        # przez Tk.after(). Nie blokujemy głównego wątku oczekiwaniem na port.
        self._server_start_state = None
        self._server_after = None
        # A50H6: resize osadzonego Chromium jest scalany. W H5 dwa niezależne
        # callbacki <Configure> potrafiły wywoływać MoveWindow + update_idletasks
        # wielokrotnie dla jednej zmiany układu, co dawało ciągłe mikroprzycięcia.
        self._resize_after = None
        self._resize_force_pending = False
        self._last_embedded_size = (0, 0)
        # R7.8a: relacja przestrzeni DPI hosta Tk do natywnego Chromium.
        # Ustalana przed SetParent(), ponieważ Windows może po reparentingu
        # zmienić raportowany kontekst DPI okna z innego procesu.
        self._native_embed_scale = 1.0
        # R9.1B4: browser CSS scale is fixed at launch so DPR matches Tk.
        self._browser_device_scale = 1.0
        # R9.3B5: nie skracamy natywnego HWND Edge od dołu. R9.3B4 ujawnił
        # w ten sposób dolny pas ramki Chromium (czarny prostokąt). W trybie
        # osadzonym status strony jest teraz ukryty, a użytkowy status Mini3D
        # pozostaje w natywnej etykiecie Tk pod hostem.
        self._embedded_bottom_guard_logical_px = 0
        self._starting = False
        # R9.5B: HWND, który przeszedł handshake sceny, ale chwilowo nie dał
        # się jeszcze osadzić. Trzymamy go ukrytego i ponawiamy SetParent.
        self._pending_embed_hwnd = 0
        self._embed_attempt_count = 0
        self._last_embed_error = ""
        self._startup_perf_t0 = 0.0
        self._startup_profile = {}
        self._bind_id = self.host.bind("<Configure>", self._on_configure, add="+")
        self._map_bind_id = self.host.bind("<Map>", self._on_map, add="+")
        self.host.bind("<Destroy>", self._on_destroy, add="+")

    @property
    def ready(self) -> bool:
        """True tylko gdy zapamiętany HWND nadal istnieje.

        A41F1: wcześniej samo niezerowe ``self.hwnd`` oznaczało gotowy viewer.
        Po ubiciu/reutworzeniu okna Chromium zostawał stary uchwyt i przycisk
        „Uruchom” nie potrafił odtworzyć Mini3D.
        """
        return self._is_window_valid(self.hwnd)

    def _is_window_valid(self, hwnd: int | None = None) -> bool:
        target = int(hwnd or 0)
        if not target:
            return False
        if os.name != "nt":
            return bool(target)
        try:
            return bool(ctypes.windll.user32.IsWindow(target))
        except Exception:
            # Nie blokuj viewer'a tylko dlatego, że dana wersja ctypes/WinAPI
            # nie udostępniła IsWindow w środowisku testowym.
            return bool(target)

    def _prepare_persistent_profile(self, profile_dir: Path) -> None:
        """A50H2: przygotuj stały, lokalny profil tylko dla Mini3D.

        Wcześniej każda sesja dostawała nowy ``session_<token>``. Dla Edge
        oznaczało to ciągłe traktowanie Mini3D jak nowej instalacji profilu i
        mogło uruchamiać ekran synchronizacji/logowania przed właściwym viewerem.
        Profil Mini3D nie korzysta z danych zwykłej przeglądarki użytkownika.
        """
        io_fs.ensure_directory(profile_dir, parents=True, exist_ok=True)
        # Chromium/Edge rozpoznaje plik-sentinel First Run. To jest tylko
        # dodatkowa osłona obok --no-first-run; nie dotykamy profilu systemowego.
        try:
            sentinel = profile_dir / "First Run"
            if not sentinel.exists():
                io_fs.save_text(sentinel, 'CaseLab3D Mini3D profile initialized\n', encoding='utf-8')
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _startup_mark(self, name: str, *, detail: str = "") -> float:
        if not self._startup_perf_t0:
            self._startup_perf_t0 = time.perf_counter()
        elapsed_ms = max(0.0, (time.perf_counter() - self._startup_perf_t0) * 1000.0)
        self._startup_profile[str(name)] = {
            "elapsed_ms": round(elapsed_ms, 2),
            "detail": str(detail or ""),
        }
        return elapsed_ms

    def _save_startup_profile(self) -> None:
        """A50H5: zapisz realne czasy startu z komputera użytkownika."""
        try:
            payload = {
                "version": "Z69",
                "created_at": time.time(),
                "total_ms": round(max(0.0, (time.perf_counter() - self._startup_perf_t0) * 1000.0), 2)
                if self._startup_perf_t0 else 0.0,
                "stages": dict(self._startup_profile),
                "app_bootstrap_ms": round(float(getattr(self.app, "_startup_bootstrap_ms", 0.0) or 0.0), 2),
                "ui_build_ms": round(float(getattr(self.app, "_startup_ui_build_ms", 0.0) or 0.0), 2),
            }
            target = _runtime_dir(self.app) / "mini3d_startup_profile.json"
            io_fs.ensure_directory(target.parent, parents=True, exist_ok=True)
            io_fs.save_text(target, json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
            logger = getattr(self.app, "write_log", None)
            if callable(logger):
                stages = payload["stages"]
                def ms(key):
                    row = stages.get(key, {})
                    return float(row.get("elapsed_ms", 0.0) or 0.0)
                logger(
                    "Z69 START: "
                    f"UI={payload['ui_build_ms']:.0f} ms · "
                    f"sync={ms('project_synced'):.0f} ms · "
                    f"server={ms('server_ready'):.0f} ms · "
                    f"WebGL={ms('webgl_window_ready'):.0f} ms · "
                    f"embed={ms('embedded_ready'):.0f} ms"
                )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def start(self) -> None:
        if self._destroyed or self.ready or self._starting:
            return
        if os.name != "nt":
            self._fail("Osadzony viewer jest dostępny tylko w Windows")
            return
        browsers = _browser_candidates()
        if not browsers:
            self._fail("Nie znaleziono Microsoft Edge ani Google Chrome")
            return

        self._starting = True
        self._start_called_at = time.time()
        self._startup_perf_t0 = time.perf_counter()
        self._startup_profile = {}
        self._startup_mark("start_called")
        try:
            # Jedna synchronizacja projektu. A50H5 usuwa wcześniejszy drugi,
            # wymuszony sync z mini_3d_preview.py.
            sync_started = time.perf_counter()
            self.app.sync_desktop_web_viewer(force=False)
            self._startup_mark(
                "project_synced",
                detail=f"{(time.perf_counter()-sync_started)*1000.0:.1f} ms",
            )

            self._profile_dir = self._make_external_profile_dir()
            self._prepare_persistent_profile(self._profile_dir)
            self._startup_mark("profile_ready")

            # Zgodność dla lekkich testów/konsolowych hostów bez pętli Tk.
            # Prawdziwa aplikacja zawsze ma ``after`` i używa ścieżki async.
            if not callable(getattr(self.app, "after", None)):
                port = ensure_web_server(self.app)
                self._startup_mark("server_ready", detail=f"port={int(port)} sync-test")
                self._startup_browser = browsers[0]
                self._launch_browser(int(port))
                return

            # begin_web_server_start() tylko uruchamia proces i natychmiast
            # wraca. Dalsze oczekiwanie odbywa się w _poll_server_startup().
            self._server_start_state = begin_web_server_start(self.app)
            self._startup_mark("server_spawned")
            self._startup_browser = browsers[0]
            self._schedule_server_poll(25)
        except Exception as exc:
            self._starting = False
            self._fail(str(exc))

    def _schedule_server_poll(self, delay=45) -> None:
        if self._destroyed:
            return
        try:
            if self._server_after is not None:
                self.app.after_cancel(self._server_after)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._server_after = self.app.after(max(10, int(delay)), self._poll_server_startup)

    def _poll_server_startup(self) -> None:
        self._server_after = None
        if self._destroyed or not self._starting:
            return
        try:
            port = poll_web_server_start(self.app, self._server_start_state)
        except Exception as exc:
            self._starting = False
            self._fail(str(exc))
            return
        if not port:
            self._schedule_server_poll(45)
            return
        self._startup_mark("server_ready", detail=f"port={int(port)}")
        try:
            self._launch_browser(int(port))
        except Exception as exc:
            self._starting = False
            self._fail(str(exc))

    def _launch_browser(self, port: int) -> None:
        browser = str(getattr(self, "_startup_browser", "") or "")
        if not browser:
            candidates = _browser_candidates()
            browser = candidates[0] if candidates else ""
        if not browser:
            raise RuntimeError("Nie znaleziono przeglądarki dla Mini3D")
        self._browser_device_scale = _browser_device_scale_for_host(self.host)
        url = (
            f"http://127.0.0.1:{port}/desktop_viewer.html?desktop=1&embedded=1"
            f"&embed_id={self._window_token}&embed_scale={self._browser_device_scale:.4f}"
        )
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.process = subprocess.Popen(
            [
                browser,
                f"--app={url}",
                f"--user-data-dir={self._profile_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                # Z66: NIE używamy --guest. Profil Mini3D i tak jest całkowicie
                # izolowany przez --user-data-dir. Tryb Guest potrafił po czasie
                # otworzyć zwykłe okno Edge „Przeglądasz jako gość”, zostawiając
                # osadzony HWND biały. Stały profil eliminuje ten tor.
                "--profile-directory=Default",
                "--disable-sync",
                "--disable-features=Translate,CalculateNativeWinOcclusion",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding",
                "--disable-background-timer-throttling",
                "--disable-session-crashed-bubble",
                "--window-size=480,540",
                "--window-position=-1800,80",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
        self._started_at = time.time()
        self._deadline = self._started_at + self.START_TIMEOUT_S
        self._pending_embed_hwnd = 0
        self._embed_attempt_count = 0
        self._last_embed_error = ""
        self._startup_mark("browser_launched", detail=f"pid={getattr(self.process, 'pid', 0)}")
        self._schedule_poll(35)

    def reload(self) -> None:
        self.app.sync_desktop_web_viewer(force=True)
        if self.hwnd and os.name == "nt":
            try:
                user32 = ctypes.windll.user32
                WM_KEYDOWN, WM_KEYUP, VK_F5 = 0x0100, 0x0101, 0x74
                user32.PostMessageW(self.hwnd, WM_KEYDOWN, VK_F5, 0)
                user32.PostMessageW(self.hwnd, WM_KEYUP, VK_F5, 0)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


    def set_assembly_mode(self) -> None:
        """Przełącz Mini 3D na złożenie (skrót A obsługiwany przez viewer)."""
        if not self.hwnd or os.name != "nt":
            return
        try:
            user32 = ctypes.windll.user32
            WM_KEYDOWN, WM_KEYUP, VK_A = 0x0100, 0x0101, 0x41
            # FIX278W1740Q: PostMessage nie wymaga przejmowania fokusu.
            # SetFocus(self.hwnd) blokowało skróty 0-8 w Tkinterze do czasu TAB.
            user32.PostMessageW(self.hwnd, WM_KEYDOWN, VK_A, 0)
            user32.PostMessageW(self.hwnd, WM_KEYUP, VK_A, 0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def fit(self) -> None:
        """Dopasuj i wycentruj model w osadzonym viewerze (skrót F)."""
        if not self.hwnd or os.name != "nt":
            return
        try:
            user32 = ctypes.windll.user32
            WM_KEYDOWN, WM_KEYUP, VK_F = 0x0100, 0x0101, 0x46
            # FIX278W1740Q: dopasowanie Mini3D nie może przejmować klawiatury
            # głównego okna aplikacji.
            user32.PostMessageW(self.hwnd, WM_KEYDOWN, VK_F, 0)
            user32.PostMessageW(self.hwnd, WM_KEYUP, VK_F, 0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def refresh_after_parent_reveal(self) -> None:
        """R9.1C2: wybudź powierzchnię Chromium po ujawnieniu głównego okna.

        R9.1B12 utrzymuje główny Tk z ``alpha=0`` podczas startu, ponieważ
        WebView2 wymaga już zmapowanego hosta. Po powrocie do ``alpha=1`` DWM
        może przez krótki moment prezentować starą klatkę WebGL. Wymuszony resize
        generuje świeże WM_SIZE dla dziecka, repaint budzi compositor, a FIT
        wymusza nową klatkę po stronie JavaScript. Metoda nie zmienia projektu,
        trybu widoku ani geometrii.
        """
        if self._destroyed or not self.ready:
            return
        try:
            self.restore()
            self.resize(force=True)
            self._force_repaint()
            self.fit()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def restore_tk_focus_if_unowned(self) -> None:
        """Przywróć fokus głównemu Canvasowi tylko gdy Tk nie ma własnego fokusu."""
        try:
            focused = self.app.focus_get()
            if focused is not None:
                return
            canvas = getattr(self.app, "preview_canvas", None)
            if canvas is not None and bool(canvas.winfo_exists()):
                canvas.focus_set()
            else:
                self.app.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def restore(self) -> None:
        """W1745A3: przywróć osadzone okno, jeśli Windows je zminimalizował.

        Osadzony Edge jest zwykłym HWND. W starszych wydaniach kliknięcie
        przycisku minimalizacji w pozostawionym pasku tytułu ustawiało stan
        ``iconic`` i późniejsze ``MoveWindow`` nie potrafiło go odtworzyć.
        """
        if not self.hwnd or self._destroyed or os.name != "nt":
            return
        try:
            user32 = ctypes.windll.user32
            SW_RESTORE = 9
            SW_SHOW = 5
            if bool(user32.IsIconic(self.hwnd)):
                _show_window_async(self.hwnd, SW_RESTORE)
            elif not bool(user32.IsWindowVisible(self.hwnd)):
                _show_window_async(self.hwnd, SW_SHOW)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _window_dpi(self, hwnd: int | None) -> int:
        """R7.8a: DPI przypisane do konkretnego HWND, bez zmiany awareness procesu."""
        target = int(hwnd or 0)
        if not target or os.name != "nt":
            return 96
        try:
            get_dpi = getattr(ctypes.windll.user32, "GetDpiForWindow", None)
            if callable(get_dpi):
                get_dpi.argtypes = [wintypes.HWND]
                get_dpi.restype = wintypes.UINT
                value = int(get_dpi(target) or 0)
                if value > 0:
                    return value
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 96

    def _refresh_native_embed_scale(self, target_hwnd: int | None) -> float:
        """R7.8a: ustal skalę host->Chromium przed osadzeniem obcego HWND."""
        try:
            host_hwnd = int(self.host.winfo_id())
            host_dpi = self._window_dpi(host_hwnd)
            target_dpi = self._window_dpi(target_hwnd)
            # Fallback dla środowisk bez GetDpiForWindow: Tk zwykle zna
            # efektywne DPI monitora przez liczbę pikseli na cal.
            if target_dpi <= 96 and host_dpi <= 96:
                try:
                    tk_dpi = int(round(float(self.host.winfo_fpixels("1i"))))
                    if tk_dpi > target_dpi:
                        target_dpi = tk_dpi
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._native_embed_scale = _native_embed_scale_for_dpi(host_dpi, target_dpi)
        except Exception:
            self._native_embed_scale = 1.0
        return float(self._native_embed_scale)

    def _publish_runtime_embed_scale(self) -> None:
        """R9.1B6: opublikuj rzeczywistą skalę osadzenia po wykryciu HWND Edge.

        Skala przeglądarki nie jest znana przy budowie URL, ponieważ dopiero
        obce okno Edge ujawnia swoje DPI. Publikujemy ją więc po
        ``_refresh_native_embed_scale()`` do pliku runtime, a strona Mini3D
        pobiera wartość dla własnego ``embed_id`` i aktualizuje layout bez
        restartu procesu Chromium.
        """
        try:
            target = _runtime_dir(self.app) / "mini3d_embed_scale.json"
            payload = {
                "embed_id": str(self._window_token or ""),
                "scale": float(getattr(self, "_native_embed_scale", 1.0) or 1.0),
                "updated_at": time.time(),
            }
            # R9.7A: UI filesystem mutation must go through the designated adapter.
            io_fs.ensure_directory(target.parent, parents=True, exist_ok=True)
            io_fs.save_text(
                target,
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _host_client_size(self):
        """Rozmiar hosta w pikselach oczekiwanych przez natywne Chromium.

        R7.8a: przy DPI virtualization sam ``GetClientRect(host)`` może zwrócić
        logiczne 640x480, podczas gdy child Chromium na monitorze 150% wymaga
        960x720. Dla hosta już działającego w tym samym DPI skala wynosi 1.0.
        """
        rect = wintypes.RECT()
        if _embedding_user32().GetClientRect(int(self.host.winfo_id()), ctypes.byref(rect)):
            width = max(1, rect.right - rect.left)
            height = max(1, rect.bottom - rect.top)
        else:
            width = max(1, int(self.host.winfo_width()))
            height = max(1, int(self.host.winfo_height()))
        # R9.3B5: pole pozostaje kompatybilne z testami/starszymi buildami,
        # ale produkcyjna instancja używa 0 px. Fizyczne skracanie HWND ujawniało
        # dolną ramkę Chromium zamiast poprawiać czytelność stopki.
        try:
            bottom_guard = max(0, int(getattr(self, "_embedded_bottom_guard_logical_px", 0) or 0))
        except Exception:
            bottom_guard = 0
        height = max(1, height - bottom_guard)
        scale = float(getattr(self, "_native_embed_scale", 1.0) or 1.0)
        return max(1, int(round(width * scale))), max(1, int(round(height * scale)))

    def debug_geometry(self) -> str:
        """R9.1B3: krótka diagnostyka osadzenia bez zmiany stanu/rozmiaru.

        Celowo tylko odczytujemy host/child HWND oraz DPI. To pozwala odróżnić
        błąd kamery WebGL od błędu mapowania DPI bez kolejnych eksperymentów z
        ``MoveWindow``. Metoda jest bezpieczna także poza Windows.
        """
        if os.name != "nt":
            return "H? C? s1.00 dpi?/?"
        try:
            user32 = _embedding_user32()
            host_hwnd = int(self.host.winfo_id())
            host = wintypes.RECT()
            child = wintypes.RECT()
            if user32.GetClientRect(host_hwnd, ctypes.byref(host)):
                hw = max(0, int(host.right - host.left))
                hh = max(0, int(host.bottom - host.top))
            else:
                hw = max(0, int(self.host.winfo_width()))
                hh = max(0, int(self.host.winfo_height()))
            target = int(self.hwnd or 0)
            if target and user32.GetClientRect(target, ctypes.byref(child)):
                cw = max(0, int(child.right - child.left))
                ch = max(0, int(child.bottom - child.top))
            else:
                cw = ch = 0
            scale = float(getattr(self, "_native_embed_scale", 1.0) or 1.0)
            hdpi = int(self._window_dpi(host_hwnd))
            cdpi = int(self._window_dpi(target)) if target else 0
            browser_scale = float(getattr(self, "_browser_device_scale", 1.0) or 1.0)
            return f"H{hw}x{hh} C{cw}x{ch} s{scale:.2f} bs{browser_scale:.2f} dpi{hdpi}/{cdpi}"
        except Exception:
            return "H? C? s? dpi?/?"

    def resize(self, *, force: bool = False) -> None:
        """Dopasuj HWND do hosta bez pompowania kolejnej pętli zdarzeń Tk.

        A50H6: ``update_idletasks()`` wewnątrz callbacku <Configure> mogło
        synchronicznie wygenerować następne zdarzenia layoutu. Dodatkowo H5
        wykonywało MoveWindow nawet wtedy, gdy rozmiar w ogóle się nie zmienił.
        """
        self._resize_after = None
        if not self.hwnd or self._destroyed or os.name != "nt":
            return
        try:
            width, height = self._host_client_size()
            size = (width, height)
            from caselab_ui.native_content_bounds import chromium_content_insets
            insets = chromium_content_insets(self.hwnd)
            previous_hwnd = getattr(self, "_content_insets_hwnd", None)
            previous = getattr(self, "_last_content_insets", (0, 0, 0, 0))
            if insets is None:
                insets = previous if previous_hwnd == self.hwnd else (0, 0, 0, 0)
            if (not force and size == tuple(getattr(self, "_last_embedded_size", (0, 0)))
                    and previous_hwnd == self.hwnd and insets == previous):
                return
            left, top, right, bottom = insets
            self.restore()
            # Host przycina dekoracje; strona zachowuje pełny rozmiar docelowy.
            if not _move_window_async(
                self.hwnd, -left, -top, width + left + right, height + top + bottom
            ):
                return
            self._last_embedded_size = size
            self._last_content_insets = insets
            self._content_insets_hwnd = self.hwnd
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    INSET_SETTLE_DELAYS_MS = (150, 600)

    def _schedule_inset_settle(self) -> None:
        """R9.12E: ponów pomiar dekoracji Chromium po osadzeniu.

        Od R9.12C ruchy okna są asynchroniczne (SWP_ASYNCWINDOWPOS), więc
        resize() wołany zaraz po _embed() mierzy jeszcze starą geometrię i
        pasek tytułu Chromium mógł zostać widoczny nad Mini3D. Zwykły resize()
        przesuwa okno tylko przy zmianie marginesów, więc dwa opóźnione
        pomiary wymuszamy jawnie (force=True); to tylko 2 dodatkowe ruchy na
        osadzenie i nie zmienia deduplikacji zwykłych zdarzeń <Configure>.
        """
        if self._destroyed:
            return
        for delay in self.INSET_SETTLE_DELAYS_MS:
            try:
                self.app.after(int(delay), self._settle_insets)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _settle_insets(self) -> None:
        if self._destroyed or not self.hwnd:
            return
        self.resize(force=True)

    def _flush_resize(self) -> None:
        """Z150: zużyj połączone żądanie raz, po ustabilizowaniu układu."""
        self._resize_after = None
        force = bool(getattr(self, "_resize_force_pending", False))
        self._resize_force_pending = False
        self.resize(force=force)

    def request_resize(self, delay: int = 45, *, force: bool = False) -> None:
        """Zwykły Configure nie może skasować wymuszonego dopasowania po Map."""
        if self._destroyed or not self.hwnd:
            return
        self._resize_force_pending = bool(force) or bool(getattr(self, "_resize_force_pending", False))
        if self._resize_after is not None:
            try:
                self.app.after_cancel(self._resize_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._resize_after = None
        try:
            self._resize_after = self.app.after(max(10, int(delay)), self._flush_resize)
        except Exception:
            self._flush_resize()

    def stop(self) -> None:
        self._destroyed = True
        self._resize_force_pending = False
        # Z150: stary kontroler nie może odbierać Map/Configure po restarcie.
        for sequence, attr in (("<Configure>", "_bind_id"), ("<Map>", "_map_bind_id")):
            binding = getattr(self, attr, None)
            if binding:
                try:
                    self.host.unbind(sequence, binding)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                setattr(self, attr, None)
        if self._poll_after is not None:
            try:
                self.app.after_cancel(self._poll_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._poll_after = None
        if self._health_after is not None:
            try:
                self.app.after_cancel(self._health_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._health_after = None
        if self._server_after is not None:
            try:
                self.app.after_cancel(self._server_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._server_after = None
        if self._resize_after is not None:
            try:
                self.app.after_cancel(self._resize_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._resize_after = None
        self._server_start_state = None
        self._starting = False
        self._pending_embed_hwnd = 0
        self._embed_attempt_count = 0
        self._last_embed_error = ""
        self._health_after = None
        if self.hwnd and os.name == "nt":
            try:
                ctypes.windll.user32.PostMessageW(self.hwnd, 0x0010, 0, 0)  # WM_CLOSE
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.hwnd = 0
        if self.process is not None:
            try:
                self.process.terminate()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.process = None

    def _host_is_visible(self) -> bool:
        """Czy host Mini3D jest aktualnie widoczny na ekranie.

        Gdy główne okno jest zminimalizowane lub panel zwinięty, heartbeat JS
        może być przez Chromium celowo spowolniony. W takim stanie watchdog nie
        powinien niepotrzebnie restartować Edge.
        """
        try:
            state = str(self.app.state() or "").strip().lower()
            if state in {"iconic", "withdrawn"}:
                return False
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self.host, "winfo_ismapped") and not bool(self.host.winfo_ismapped()):
                return False
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    def _window_title(self, hwnd: int | None = None) -> str:
        if os.name != "nt":
            return ""
        target = int(hwnd or self.hwnd or 0)
        if not target:
            return ""
        try:
            user32 = ctypes.windll.user32
            length = max(0, int(user32.GetWindowTextLengthW(target)))
            buf = ctypes.create_unicode_buffer(max(2, length + 1))
            user32.GetWindowTextW(target, buf, len(buf))
            return str(buf.value or "")
        except Exception:
            return ""

    def _publish_telemetry_from_title(self, title: str | None = None) -> str:
        """R9.3B9: przenieś kompaktową telemetrię WebGL do natywnego UI Tk.

        Osadzony Edge publikuje telemetrię w tytule razem z heartbeat. Dzięki temu
        status nie zależy od dolnego wiersza HTML, który na części konfiguracji
        DPI/Chromium był fizycznie przycinany przez natywne okno.
        """
        value = self._window_title() if title is None else str(title or "")
        match = re.search(r"(?:^|\s)st=([^\s]+)", value)
        if not match:
            return ""
        try:
            text = unquote(match.group(1)).strip()
        except Exception:
            text = ""
        if not text:
            return ""
        text = text[:220]
        try:
            var = getattr(self.app, "mini_3d_telemetry_var", None)
            if var is not None:
                var.set(text)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return text

    def _print_preview_trap_detected(self, title: str | None = None) -> bool:
        """R9.0-015: wykryj awaryjny marker browserowego Print Preview.

        Normalne wejścia do drukowania blokuje ``mini3d_print_guard.js``.
        ``beforeprint`` pozostaje jednak ostatnią linią obrony dla skrótów
        obsłużonych przez Chromium przed kodem strony. Strona publikuje wtedy
        marker ``print=blocked`` w tytule, a host natychmiast odtwarza wyłącznie
        dedykowany proces Mini3D zamiast zostawiać użytkownika w pułapce dialogu.
        """
        value = self._window_title() if title is None else str(title or "")
        return "print=blocked" in value.lower()

    def _viewer_identity_ok(self, title: str | None = None) -> bool:
        """Czy tytuł należy do właściwej strony Mini3D tej instancji.

        Z66: samo istnienie HWND nie wystarcza. Edge może zachować to samo
        natywne okno, ale przełączyć jego zawartość na stronę Guest/New Tab.
        Prawidłowy viewer publikuje jednocześnie unikalny ``embed_id`` oraz
        ``gl=ready`` i heartbeat w tytule.
        """
        value = self._window_title() if title is None else str(title or "")
        if not value or not self._window_token:
            return False
        low = value.lower()
        return (
            self._window_token in value
            and "gl=ready" in low
            and re.search(r"\bhb=\d+\b", value, re.IGNORECASE) is not None
        )

    def _is_attached_to_host(self, hwnd: int | None = None) -> bool:
        """Sprawdź, czy HWND nadal należy do hierarchii ramki Mini3D.

        Z66 wykrywa także przypadek, gdy Chromium odparentuje działające okno
        i pokaże je jako osobne Edge. ``IsWindow`` nadal wtedy zwraca True.
        """
        target = int(hwnd or self.hwnd or 0)
        if not target:
            return False
        if os.name != "nt":
            return self._is_window_valid(target)
        try:
            host_hwnd = int(self.host.winfo_id())
            if target == host_hwnd:
                return False
            current = target
            seen = set()
            user32 = ctypes.windll.user32
            while current and current not in seen:
                seen.add(current)
                parent = int(user32.GetParent(current) or 0)
                if parent == host_hwnd:
                    return True
                if not parent:
                    return False
                current = parent
        except Exception:
            return False
        return False

    def _native_window_responds(self, hwnd: int | None = None) -> bool:
        """Sprawdź, czy natywne okno Chromium odpowiada na komunikaty Win32.

        A41F3: heartbeat w tytule może zostać spowolniony przez Chromium/Windows
        mimo poprawnego obrazu WebGL. Dlatego brak heartbeat nie jest już
        wystarczającym powodem do F5/restartu. Twardym sygnałem jest dopiero
        timeout ``SendMessageTimeout(WM_NULL)`` lub realna utrata HWND.
        """
        target = int(hwnd or self.hwnd or 0)
        if not target:
            return False
        if os.name != "nt":
            return self._is_window_valid(target)
        try:
            user32 = ctypes.windll.user32
            send_timeout = getattr(user32, "SendMessageTimeoutW", None)
            if callable(send_timeout):
                WM_NULL = 0x0000
                SMTO_BLOCK = 0x0001
                SMTO_ABORTIFHUNG = 0x0002
                result = wintypes.DWORD_PTR() if hasattr(wintypes, "DWORD_PTR") else ctypes.c_size_t()
                ok = send_timeout(
                    target,
                    WM_NULL,
                    0,
                    0,
                    SMTO_BLOCK | SMTO_ABORTIFHUNG,
                    int(self.NATIVE_PING_TIMEOUT_MS),
                    ctypes.byref(result),
                )
                return bool(ok)
            # Starsze/fikcyjne WinAPI w testach może nie wystawiać
            # SendMessageTimeoutW. Jeżeli HWND nadal istnieje, nie wolno przez
            # sam brak tej funkcji uznać renderera za martwy.
            hung = getattr(user32, "IsHungAppWindow", None)
            if callable(hung):
                return not bool(hung(target))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return self._is_window_valid(target)

    def session_healthy(self) -> bool:
        """Z68: publiczna, lekka ocena sesji osadzonego Mini3D.

        Nie wykonuje próby pikselowej. Służy m.in. przyciskowi „Osobne okno”,
        aby nie nadpisywał statusu osadzonego viewera fałszywym komunikatem.
        """
        if self._destroyed or not self.ready:
            return False
        try:
            return bool(self._is_attached_to_host() and self._viewer_identity_ok())
        except Exception:
            return False

    def _host_is_foreground_for_visual_probe(self) -> bool:
        """Czy można bezpiecznie odczytać piksele panelu z ekranu.

        GetPixel odczytuje końcową kompozycję ekranu. Jeżeli CaseLab jest
        zasłonięty inną aplikacją, wynik należałby do tej innej aplikacji.
        Dlatego Z68 sonduje obraz tylko wtedy, gdy root zawierający Mini3D jest
        aktywnym oknem foreground.
        """
        if os.name != "nt":
            return False
        try:
            user32 = ctypes.windll.user32
            get_ancestor = user32.GetAncestor
            get_ancestor.argtypes = [wintypes.HWND, wintypes.UINT]
            get_ancestor.restype = wintypes.HWND
            get_foreground = user32.GetForegroundWindow
            get_foreground.restype = wintypes.HWND
            host_hwnd = int(self.host.winfo_id())
            GA_ROOT = 2
            root = int(get_ancestor(host_hwnd, GA_ROOT) or 0)
            foreground = int(get_foreground() or 0)
            if not root or not foreground:
                return False
            foreground_root = int(get_ancestor(foreground, GA_ROOT) or foreground)
            if foreground_root != root:
                return False
            if bool(user32.IsIconic(root)) or not bool(user32.IsWindowVisible(root)):
                return False
            return True
        except Exception:
            return False

    def _visual_surface_probe(self) -> tuple[bool | None, str]:
        """Sprawdź, czy panel Mini3D nie jest jednolicie biały/czarny.

        Zwraca ``(True, detail)`` dla prawdopodobnie pustego compositora,
        ``(False, detail)`` dla obrazu z realną treścią oraz ``(None, reason)``
        gdy pomiar byłby niewiarygodny (np. CaseLab nie jest na pierwszym planie).

        Używamy wyłącznie Win32 GetPixel, bez Pillow i bez screenshotów. Próba
        obejmuje gęstą siatkę punktów całego hosta; normalny viewer ma tło
        #eef3f8/#f6f8fb, pasek narzędzi, tekst i model, natomiast obserwowana
        awaria daje niemal idealne #ffffff lub #000000.
        """
        if os.name != "nt" or not self._host_is_foreground_for_visual_probe():
            return None, "not_foreground"
        if not self.session_healthy():
            return None, "session_not_healthy"
        try:
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32
            get_dc = user32.GetDC
            get_dc.argtypes = [wintypes.HWND]
            get_dc.restype = wintypes.HDC
            release_dc = user32.ReleaseDC
            release_dc.argtypes = [wintypes.HWND, wintypes.HDC]
            release_dc.restype = ctypes.c_int
            get_pixel = gdi32.GetPixel
            get_pixel.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
            get_pixel.restype = wintypes.COLORREF
            host_hwnd = int(self.host.winfo_id())
            rect = wintypes.RECT()
            if not user32.GetClientRect(host_hwnd, ctypes.byref(rect)):
                return None, "GetClientRect_failed"
            width = int(rect.right - rect.left)
            height = int(rect.bottom - rect.top)
            if width < 140 or height < 120:
                return None, f"host_too_small={width}x{height}"

            origin = wintypes.POINT(0, 0)
            if not user32.ClientToScreen(host_hwnd, ctypes.byref(origin)):
                return None, "ClientToScreen_failed"

            # Sprawdź też, czy sam natywny HWND jest widoczny i ma rozmiar.
            target = int(self.hwnd or 0)
            if not bool(user32.IsWindowVisible(target)):
                return True, "native_hidden"
            child_rect = wintypes.RECT()
            if user32.GetClientRect(target, ctypes.byref(child_rect)):
                cw = int(child_rect.right - child_rect.left)
                ch = int(child_rect.bottom - child_rect.top)
                if cw < 100 or ch < 80:
                    return True, f"native_size={cw}x{ch}"

            # 15 x 11 = 165 odczytów co ~6 s. Koszt jest pomijalny, a siatka
            # łapie zarówno toolbar/status, jak i model znajdujący się w canvas.
            xs = [int(width * (i + 0.5) / 15.0) for i in range(15)]
            ys = [int(height * (i + 0.5) / 11.0) for i in range(11)]
            screen_dc = get_dc(0)
            if not screen_dc:
                return None, "GetDC_failed"
            pixels = []
            try:
                for y in ys:
                    sy = int(origin.y + y)
                    for x in xs:
                        sx = int(origin.x + x)
                        color = int(get_pixel(screen_dc, sx, sy))
                        if color == -1 or color == 0xFFFFFFFF:
                            continue
                        # COLORREF = 0x00BBGGRR
                        r = color & 0xFF
                        g = (color >> 8) & 0xFF
                        b = (color >> 16) & 0xFF
                        pixels.append((r, g, b))
            finally:
                release_dc(0, screen_dc)

            if len(pixels) < 40:
                return None, f"too_few_pixels={len(pixels)}"

            blank, detail = classify_visual_samples(pixels)
            return blank, f"{detail} size={width}x{height}"
        except Exception as exc:
            return None, f"probe_error={type(exc).__name__}:{exc}"

    def _recover_visual_surface(self, detail: str) -> None:
        """R9.3B1: odzyskuj obraz etapami bez migotania sprawnego Mini3D.

        Pojedyncza biała klatka może wystąpić legalnie podczas FIT, przebudowy
        sceny albo zmiany rozmiaru hosta. Dlatego pierwszy etap wykonuje tylko
        miękki repaint + FIT bez ``SetParent``/re-embed. Dopiero utrzymujący się
        pusty obraz eskaluje do re-embed, F5 i na końcu restartu procesu Edge.

        Etapy:
        1) soft repaint + FIT (~0.9 s obserwacji),
        2) re-embed + repaint (~2.5 s),
        3) reload strony (~7 s),
        4) restart dedykowanego Edge.
        """
        self._visual_blank_count = int(getattr(self, "_visual_blank_count", 0) or 0) + 1
        self._visual_last_detail = str(detail or "")
        stage = self._visual_blank_count
        now = time.time()

        if stage == 1:
            self._record_health_event("visual_blank", detail)
            # Nie zmieniamy parenta/okna na pierwszym podejrzeniu. To jest
            # krytyczne dla płynności po R9.3A7 (centrowanie po rzeczywistym bbox).
            try:
                self.restore()
                self.resize(force=True)
                self._force_repaint()
                self.fit()
                self._record_health_event("visual_soft_repaint", f"hwnd={int(self.hwnd or 0)}")
            except Exception as exc:
                self._record_health_event("visual_soft_repaint_failed", str(exc))
            self._visual_next_probe_at = 0.0
            self._visual_recovery_due_at = now + self.VISUAL_SOFT_REPAINT_DELAY_MS / 1000.0
            self._schedule_health(self.VISUAL_SOFT_REPAINT_DELAY_MS)
            return

        if stage == 2:
            self._record_health_event("visual_reembed", detail)
            self._notify_lost("Mini3D: obraz nadal pusty — ponowne osadzanie…")
            try:
                self._embed(int(self.hwnd or 0))
                self.restore()
                self.resize(force=True)
                self._force_repaint()
                self._schedule_inset_settle()
            except Exception as exc:
                self._record_health_event("visual_reembed_failed", str(exc))
            self._visual_next_probe_at = 0.0
            self._visual_recovery_due_at = now + self.VISUAL_REEMBED_DELAY_MS / 1000.0
            self._schedule_health(self.VISUAL_REEMBED_DELAY_MS)
            return

        if stage == 3:
            self._record_health_event("visual_reload", detail)
            self._notify_lost("Mini3D: compositor nadal pusty — przeładowuję stronę WebGL…")
            try:
                self.reload()
            except Exception as exc:
                self._record_health_event("visual_reload_failed", str(exc))
            self._visual_next_probe_at = 0.0
            self._visual_recovery_due_at = now + self.VISUAL_RELOAD_DELAY_MS / 1000.0
            self._schedule_health(self.VISUAL_RELOAD_DELAY_MS)
            return

        self._record_health_event("visual_restart", detail)
        self._notify_lost("Mini3D: compositor nie odzyskał obrazu — restart WebGL…")
        self._visual_blank_count = 0
        self._visual_next_probe_at = 0.0
        self._visual_recovery_due_at = 0.0
        self._restart_native("pusty compositor Mini3D")

    def _continue_visual_recovery(self, now: float | None = None) -> bool:
        """Kontynuuj rozpoczęte recovery; True oznacza obsłużony cykl health-check.

        Gdy CaseLab jest na pierwszym planie, przed eskalacją próbujemy jeszcze
        raz odczytać obraz i kończymy recovery natychmiast, jeśli wrócił. Gdy
        pomiar jest niewiarygodny (np. inne okno na wierzchu), po deadline
        przechodzimy do następnego etapu zamiast wisieć przez kilka minut.
        """
        stage = int(getattr(self, "_visual_blank_count", 0) or 0)
        if stage <= 0:
            return False
        current = time.time() if now is None else float(now)
        due = float(getattr(self, "_visual_recovery_due_at", 0.0) or 0.0)
        if due and current < due:
            remaining_ms = max(50, int((due - current) * 1000.0))
            self._schedule_health(remaining_ms)
            return True

        blank, detail = self._visual_surface_probe()
        if blank is False:
            self._record_health_event(
                "visual_recovered",
                f"after={stage} {detail}",
            )
            self._visual_blank_count = 0
            self._visual_last_detail = str(detail or "")
            self._visual_recovery_due_at = 0.0
            self._visual_next_probe_at = current + self.VISUAL_PROBE_INTERVAL_S
            self._schedule_health()
            return True

        if blank is True:
            next_detail = str(detail or self._visual_last_detail or "blank")
        else:
            # Znany pusty compositor + brak możliwości pomiaru (najczęściej
            # CaseLab nie jest foreground). Nie anulujemy recovery.
            next_detail = (
                f"probe={detail or 'unavailable'}; previous={self._visual_last_detail or 'blank'}"
            )
            self._record_health_event("visual_probe_deferred", next_detail)

        self._recover_visual_surface(next_detail)
        return True

    def _exact_render_active(self) -> bool:
        """Czy trwa świadomie uruchomiony dokładny render Mini3D.

        A41F2: OpenSCAD potrafi przez kilka minut mocno obciążać komputer.
        W tym czasie Chromium/JS może opóźniać heartbeat mimo poprawnego HWND.
        Watchdog ma wtedy nadal wykrywać utratę natywnego okna, ale nie wolno mu
        przeładowywać ani restartować sprawnego renderera wyłącznie za stary
        heartbeat.
        """
        try:
            if bool(getattr(self.app, "_mini3d_exact_job_running", False)):
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            process = getattr(self.app, "_mini3d_exact_process", None)
            if process is not None and process.poll() is None:
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def on_exact_render_finished(self) -> None:
        """Wznów kontrolę heartbeat łagodnie po ręcznym renderze OpenSCAD.

        Viewer może przez chwilę parsować/ładować nowy STL. Dajemy mu 45 s
        ochrony przed timeoutem heartbeat, ale utrata HWND nadal jest wykrywana
        natychmiast przez zwykły ``ready``/``ensure_healthy``.
        """
        if self._destroyed:
            return
        now = time.time()
        self._heartbeat_suspend_until = max(
            float(getattr(self, "_heartbeat_suspend_until", 0.0) or 0.0),
            now + self.EXACT_POST_RENDER_GRACE_S,
        )
        # Nie przenoś pięciominutowego "długu" heartbeat na moment zakończenia
        # renderu. Od tego miejsca timeout liczy się od nowa.
        self._last_title_change_at = now
        self._reload_attempted_at = 0.0
        self._native_unresponsive_count = 0
        self._heartbeat_stale_notified = False
        self._lost_since = 0.0
        if not self.ready:
            self.ensure_healthy(manual=False)
            return
        try:
            self.restore(); self.resize(); self._force_repaint()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._schedule_health(900)

    def _heartbeat_temporarily_suspended(self, now: float | None = None) -> bool:
        if self._exact_render_active():
            return True
        current = time.time() if now is None else float(now)
        try:
            return current < float(self._heartbeat_suspend_until or 0.0)
        except Exception:
            return False

    def _schedule_health(self, delay=None) -> None:
        if self._destroyed:
            return
        if self._health_after is not None:
            try:
                self.app.after_cancel(self._health_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self._health_after = self.app.after(
                self.HEALTH_MS if delay is None else max(50, int(delay)),
                self._health_check,
            )
        except Exception:
            self._health_after = None

    def _record_health_event(self, event: str, detail: str = "") -> None:
        """Zapisz krótki ślad diagnostyczny watchdoga Mini3D.

        Log powstaje wyłącznie przy zdarzeniach recovery/timeout, nie przy
        każdym cyklu health-check, więc nie rośnie podczas normalnej pracy.
        """
        try:
            stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            line = f"{stamp} | {str(event or '').strip()} | {str(detail or '').strip()}\n"
            target = _runtime_dir(self.app) / "mini3d_watchdog.log"
            # Ogranicz stary log bez komplikowania zwykłej ścieżki pracy.
            if target.exists() and target.stat().st_size > 256 * 1024:
                try:
                    old = target.read_text(encoding="utf-8", errors="replace")
                    io_fs.save_text(target, old[-128 * 1024:], encoding='utf-8')
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            with target.open("a", encoding="utf-8") as stream:
                stream.write(line)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _notify_lost(self, message: str) -> None:
        try:
            status = getattr(self.app, "mini_3d_web_status_var", None)
            if status is not None:
                status.set(message)
            status2 = getattr(self.app, "mini_3d_status_var", None)
            if status2 is not None:
                status2.set("odzyskiwanie WebGL…")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if callable(self.on_lost):
            try:
                self.on_lost(message)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _mark_healthy(self, *, notify=False) -> None:
        now = time.time()
        self._lost_since = 0.0
        self._recovering = False
        self._reload_attempted_at = 0.0
        self._native_unresponsive_count = 0
        self._heartbeat_stale_notified = False
        self._identity_lost_since = 0.0
        self._visual_blank_count = 0
        self._visual_last_detail = ""
        self._visual_recovery_due_at = 0.0
        self._visual_next_probe_at = now + self.VISUAL_MIN_READY_S
        title = self._window_title()
        self._publish_telemetry_from_title(title)
        if title:
            self._last_title = title
        self._last_title_change_at = now
        if notify and callable(self.on_ready):
            try:
                self.on_ready()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _window_class(self, hwnd: int | None) -> str:
        if os.name != "nt" or not hwnd:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(256)
            ctypes.windll.user32.GetClassNameW(int(hwnd), buf, len(buf))
            return str(buf.value or "")
        except Exception:
            return ""

    def _process_alive(self) -> bool:
        process = self.process
        if process is None:
            return False
        try:
            return process.poll() is None
        except Exception:
            return True

    def _root_child_under_host(self, hwnd: int, host_hwnd: int) -> int:
        """Zwróć najwyższe okno potomne znajdujące się bezpośrednio pod hostem.

        A41F4: po odtworzeniu surface Chromium nowe ``Chrome_WidgetWin`` bywa
        wnukiem dodatkowego okna-kontenera. Sam filtr ``GetParent == host``
        pomijał wtedy poprawny renderer.
        """
        if os.name != "nt" or not hwnd or not host_hwnd:
            return 0
        try:
            user32 = ctypes.windll.user32
            current = int(hwnd)
            seen = set()
            while current and current not in seen:
                seen.add(current)
                parent = int(user32.GetParent(current) or 0)
                if parent == host_hwnd:
                    return current
                if not parent:
                    return 0
                current = parent
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 0

    def _find_embedded_child(self) -> int:
        """Odszukaj żywy renderer Chromium już znajdujący się pod hostem Tk.

        A41F4: przeszukujemy całą hierarchię potomków, a nie tylko bezpośrednie
        ``Chrome_WidgetWin``. Jeżeli renderer jest zagnieżdżony, odzyskujemy
        najwyższy kontener bezpośrednio pod hostem i tylko go skalujemy.
        """
        if os.name != "nt":
            return 0
        try:
            user32 = ctypes.windll.user32
            host_hwnd = int(self.host.winfo_id())
            roots = []
            EnumChildProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def callback(hwnd, _lparam):
                try:
                    cls = self._window_class(int(hwnd))
                    if "Chrome_WidgetWin" not in cls and "Chrome_RenderWidgetHostHWND" not in cls:
                        return True
                    root = self._root_child_under_host(int(hwnd), host_hwnd)
                    if root and root not in roots:
                        roots.append(root)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return True

            user32.EnumChildWindows(host_hwnd, EnumChildProc(callback), 0)
            if not roots:
                return 0

            def root_has_token(root: int) -> bool:
                # Z66: nigdy nie adoptuj dowolnego Chrome_WidgetWin spod hosta.
                # Po awarii może tam zostać białe/Guest okno bez strony Mini3D.
                if self._window_token and self._window_token in self._window_title(root):
                    return True
                found = [False]

                def token_cb(child, _lp):
                    try:
                        if self._window_token and self._window_token in self._window_title(int(child)):
                            found[0] = True
                            return False
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    return True

                try:
                    user32.EnumChildWindows(root, EnumChildProc(token_cb), 0)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return bool(found[0])

            roots = [root for root in roots if root_has_token(root)]
            if not roots:
                return 0

            def score(hwnd: int):
                cls = self._window_class(hwnd)
                title = self._window_title(hwnd)
                token = bool(self._window_token and self._window_token in title)
                visible = bool(user32.IsWindowVisible(hwnd))
                chrome = "Chrome_WidgetWin" in cls
                return (100 if token else 0) + (20 if chrome else 0) + (5 if visible else 0)

            return max(roots, key=score)
        except Exception:
            return 0

    def _find_process_window_candidate(self) -> int:
        """Znajdź nowe top-level okno dedykowanego procesu Edge/Chrome.

        Po utracie starego HWND Chromium może najpierw utworzyć nowe okno z
        pustym tytułem, a heartbeat/embed_id pojawia się dopiero później.
        A41F4 może bezpiecznie przejąć takie okno, gdy należy do procesu
        uruchomionego wyłącznie dla tego viewera i ma klasę Chromium.
        """
        if os.name != "nt":
            return 0
        try:
            user32 = ctypes.windll.user32
            expected_pid = int(getattr(self.process, "pid", 0) or 0)
            candidates = []
            EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def callback(hwnd, _lparam):
                try:
                    if int(user32.GetParent(hwnd) or 0):
                        return True
                    cls = self._window_class(int(hwnd))
                    if "Chrome_WidgetWin" not in cls:
                        return True
                    pid = wintypes.DWORD()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    title = self._window_title(int(hwnd))
                    token = bool(self._window_token and self._window_token in title)
                    pid_match = bool(expected_pid and int(pid.value) == expected_pid)
                    if not token and not pid_match:
                        return True
                    visible = bool(user32.IsWindowVisible(hwnd))
                    generic = "CaseLab3D Mini3D" in title or "CaseLab 3D — Viewer desktop" in title
                    score = (100 if token else 0) + (40 if pid_match else 0) + (10 if generic else 0) + (5 if visible else 0)
                    candidates.append((score, int(hwnd), int(pid.value), cls, title[:80]))
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return True

            user32.EnumWindows(EnumWindowsProc(callback), 0)
            if not candidates:
                return 0
            candidates.sort(reverse=True)
            return int(candidates[0][1])
        except Exception:
            return 0

    def _find_replacement_window(self) -> int:
        # A50H3: podczas pierwszego startu nigdy nie przejmujemy przypadkowego
        # okna procesu po samym PID/ogólnym tytule. Jedyny legalny top-level HWND
        # musi przejść handshake WEBGL_READY. Już osadzone dziecko można natomiast
        # ponownie adoptować bez tej ścieżki.
        child = self._find_embedded_child()
        if child:
            return child
        ready = self._find_viewer_window()
        if ready:
            return ready
        return 0

    def _adopt_or_embed(self, hwnd: int) -> None:
        if not hwnd:
            raise OSError("Brak HWND Mini3D")
        # Z150: także odzyskane dziecko może mieć przywrócony pasek tytułu.
        self._embed(hwnd)
        self._embedded_once = True
        self.hwnd = int(hwnd)
        self.restore()
        self.resize(force=True)
        self._force_repaint()
        self._schedule_inset_settle()
        self._mark_healthy(notify=True)
        self._pending_embed_hwnd = 0
        self._embed_attempt_count = 0
        self._last_embed_error = ""
        self._starting = False
        self._startup_mark("embedded_ready", detail=f"hwnd={int(self.hwnd or 0)}")
        self._save_startup_profile()
        self._schedule_health()

    def _terminate_native_for_restart(self) -> None:
        if self.hwnd and os.name == "nt":
            try:
                if self._is_window_valid(self.hwnd):
                    ctypes.windll.user32.PostMessageW(self.hwnd, 0x0010, 0, 0)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.hwnd = 0
        if self.process is not None:
            try:
                self.process.terminate()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.process.wait(timeout=0.7)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.process = None

    def _restart_native(self, reason: str, *, manual=False) -> bool:
        if self._destroyed or os.name != "nt":
            return False
        now = time.time()
        self._restart_times = [t for t in self._restart_times if now - t < 60.0]
        if not manual and len(self._restart_times) >= 3:
            self._fail("Mini3D: renderer wielokrotnie znikał — użyj „Uruchom”, aby spróbować ponownie")
            return False
        self._restart_times.append(now)
        self._record_health_event("restart", reason)
        self._notify_lost(f"Mini3D: restart WebGL — {reason}")
        self._terminate_native_for_restart()
        self._window_token = uuid.uuid4().hex[:12]
        self._profile_dir = None
        self._last_title = ""
        self._last_title_change_at = now
        self._reload_attempted_at = 0.0
        self._heartbeat_suspend_until = 0.0
        self._native_unresponsive_count = 0
        self._heartbeat_stale_notified = False
        self._identity_lost_since = 0.0
        self._visual_blank_count = 0
        self._visual_last_detail = ""
        self._visual_recovery_due_at = 0.0
        self._visual_next_probe_at = 0.0
        self._lost_since = now
        self._recovering = True
        self.start()
        return True

    def ensure_healthy(self, *, manual=False) -> bool:
        """Natychmiastowa kontrola/reanimacja Mini3D.

        Używana przez watchdog, przycisk „Uruchom” i zdarzenie przywrócenia
        głównego okna. Nie uruchamia OpenSCAD ani nie przebudowuje projektu.
        """
        if self._destroyed:
            return False
        if os.name != "nt":
            return self.ready
        if self.ready:
            title = self._window_title()
            self._publish_telemetry_from_title(title)
            attached = self._is_attached_to_host()
            identity_ok = self._viewer_identity_ok(title)
            if attached and identity_ok:
                # Z68: ręczny „Uruchom” ma naprawiać także przypadek, w którym
                # HWND i heartbeat są formalnie zdrowe, ale panel jest biały.
                if manual:
                    blank, detail = self._visual_surface_probe()
                    if blank is True:
                        self._visual_blank_count = 0
                        self._visual_next_probe_at = 0.0
                        self._recover_visual_surface(detail)
                        return False
                try:
                    self.restore(); self.resize(); self._force_repaint()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self._schedule_health()
                return True
            # Z66: valid HWND bez hosta albo bez tokenu Mini3D nie jest zdrowy.
            self._record_health_event(
                "viewer_identity_lost",
                f"hwnd={int(self.hwnd or 0)} attached={int(attached)} title={title[:120]!r}",
            )
            if manual:
                self._restart_times.clear()
                return self._restart_native("utracona sesja Mini3D", manual=True)
            return self._restart_native("utracona sesja Mini3D")

        # R9.12J: start w toku (serwer jeszcze nie odpowiedział, Chromium nie
        # uruchomione) - to nie jest martwy proces. Wcześniej watchdog po 0,8 s
        # restartował viewer i przerywał własną sekwencję startu (2x "restart |
        # utracono natywne okno" + "timeout odzyskiwania" w logu). Sekwencja
        # startu ma własną obsługę błędów (_fail); po STARTUP_LAUNCH_GRACE_S
        # wraca zwykła ścieżka odzyskiwania.
        if (
            not manual
            and getattr(self, "_starting", False)
            and self.process is None
            and (time.time() - float(getattr(self, "_start_called_at", 0.0) or 0.0)) < self.STARTUP_LAUNCH_GRACE_S
        ):
            self._schedule_health()
            return False

        old_hwnd = int(self.hwnd or 0)
        self.hwnd = 0
        # R9.12H: zimny start (okna jeszcze nigdy nie było) nie jest zdarzeniem
        # recovery - nie zaśmieca mini3d_watchdog.log ani paska statusu.
        cold_start = (old_hwnd == 0 and not getattr(self, "_embedded_once", False))
        candidate = self._find_replacement_window()
        if candidate:
            try:
                self._adopt_or_embed(candidate)
                if not cold_start:
                    self._record_health_event(
                        "reattach",
                        f"old_hwnd={old_hwnd} new_hwnd={int(candidate)} process_alive={int(self._process_alive())}",
                    )
                return True
            except Exception as exc:
                self._record_health_event("reattach_failed", f"hwnd={int(candidate)} error={exc}")

        if manual:
            self._restart_times.clear()
            return self._restart_native("ręczne odzyskiwanie", manual=True)

        # A41F4: realna utrata HWND nie musi oznaczać utraty procesu. Chromium
        # potrafi odtworzyć okno aplikacji kilka sekund później. Dopóki proces
        # żyje, aktywnie szukamy nowego dziecka/top-level okna i restartujemy
        # dopiero po dłuższym grace period. Jeśli proces naprawdę się zakończył,
        # nie ma sensu czekać pełnych 12 sekund.
        now = time.time()
        process_alive = self._process_alive()
        if not self._lost_since:
            self._lost_since = now
            pid = int(getattr(self.process, "pid", 0) or 0)
            # R9.12H: przy zimnym starcie okna jeszcze nie było (hwnd=0, brak
            # procesu) - to nie jest utrata. Wcześniej każde uruchomienie
            # zapisywało "hwnd_lost" i pokazywało "utracono okno WebGL".
            if not cold_start:
                self._record_health_event(
                    "hwnd_lost",
                    f"old_hwnd={old_hwnd} process_alive={int(process_alive)} pid={pid}",
                )
                self._notify_lost("Mini3D: utracono okno WebGL — szukam nowego okna Chromium…")

        elapsed = now - self._lost_since
        restart_after = self.REATTACH_GRACE_S if process_alive else self.DEAD_PROCESS_RESTART_GRACE_S
        if elapsed >= restart_after:
            reason = "nie odnaleziono nowego okna Chromium" if process_alive else "utracono natywne okno"
            return self._restart_native(reason)

        self._schedule_health(self.RECOVERY_RETRY_MS)
        return False

    def _health_check(self) -> None:
        self._health_after = None
        if self._destroyed:
            return

        # Z69: jeżeli pusty compositor został już POTWIERDZONY, recovery ma
        # własny deadline i nie może zostać zatrzymane tylko dlatego, że CaseLab
        # przestał być foreground. To właśnie powodowało 4+ minuty zwłoki w Z68.
        if int(getattr(self, "_visual_blank_count", 0) or 0) > 0:
            if not self.ready:
                self.ensure_healthy(manual=False)
                return
            if self._continue_visual_recovery(time.time()):
                return

        if not self._host_is_visible():
            self._schedule_health()
            return
        if not self.ready:
            self.ensure_healthy(manual=False)
            return

        now = time.time()

        # Z66: dwa twarde warunki sesji: HWND musi nadal być pod hostem Tk,
        # a tytuł musi należeć do naszej strony (token + gl=ready + hb).
        # To naprawia przypadek ze zrzutu: białe Mini3D + osobne okno Edge Guest,
        # gdzie IsWindow/WM_NULL nadal były poprawne i stary watchdog nic nie robił.
        if not self._is_attached_to_host():
            self._record_health_event(
                "host_detached",
                f"hwnd={int(self.hwnd or 0)} title={self._window_title()[:120]!r}",
            )
            old = int(self.hwnd or 0)
            self.hwnd = 0
            self._lost_since = 0.0
            self._notify_lost("Mini3D: okno Chromium odłączyło się od panelu — odzyskiwanie…")
            # Jeżeli właściwe okno nadal istnieje jako top-level, ensure_healthy
            # odnajdzie je po tokenie i osadzi ponownie; inaczej uruchomi grace.
            self.ensure_healthy(manual=False)
            return

        identity_title = self._window_title()
        # R9.0-015: jeżeli Chromium mimo blokad JS weszło w Print Preview,
        # nie czekaj na zwykły grace utraty identity. Taki ekran w małym
        # osadzonym HWND może nie mieć dostępnego przycisku Anuluj/Esc.
        if self._print_preview_trap_detected(identity_title):
            self._record_health_event(
                "print_preview_blocked",
                f"hwnd={int(self.hwnd or 0)} title={identity_title[:120]!r}",
            )
            self._notify_lost("Mini3D: zablokowano podgląd wydruku — odzyskiwanie…")
            self._restart_native("zablokowany Print Preview Mini3D")
            return

        if not self._viewer_identity_ok(identity_title):
            if not self._identity_lost_since:
                self._identity_lost_since = now
                self._record_health_event(
                    "identity_lost",
                    f"hwnd={int(self.hwnd or 0)} title={identity_title[:120]!r}",
                )
                self._notify_lost("Mini3D: utracono stronę WebGL — sprawdzam sesję Edge…")
            if now - self._identity_lost_since >= self.IDENTITY_LOST_GRACE_S:
                self._restart_native("Edge zgubił stronę Mini3D")
                return
            self._schedule_health(500)
            return
        self._identity_lost_since = 0.0

        # Z68: osobna kontrola REALNEGO obrazu. To jest dokładnie przypadek,
        # którego nie wykrywa HWND + heartbeat: skrypt JS nadal działa, ale
        # powierzchnia DComp/Chromium w panelu robi się całkowicie biała/czarna.
        # Sondujemy rzadko i tylko przy aktywnym głównym oknie CaseLab.
        if (
            now - float(self._started_at or now) >= self.VISUAL_MIN_READY_S
            and now >= float(getattr(self, "_visual_next_probe_at", 0.0) or 0.0)
        ):
            blank, visual_detail = self._visual_surface_probe()
            self._visual_next_probe_at = now + self.VISUAL_PROBE_INTERVAL_S
            if blank is True:
                self._recover_visual_surface(visual_detail)
                return
            if blank is False:
                if int(getattr(self, "_visual_blank_count", 0) or 0) > 0:
                    self._record_health_event(
                        "visual_recovered",
                        f"after={int(self._visual_blank_count)} {visual_detail}",
                    )
                self._visual_blank_count = 0
                self._visual_recovery_due_at = 0.0
                self._visual_last_detail = visual_detail

        # A50H6: zdrowy viewer nie wymaga okresowego MoveWindow/RedrawWindow.
        # H5 robiło to co 2,2 s i potrafiło zatrzymywać Tk/Canvas na każdej
        # kontroli watchdoga. Watchdog ma tylko obserwować; repaint wykonujemy
        # wyłącznie przy starcie, realnym recovery lub zakończeniu exact renderu.

        # Heartbeat jest zapisywany przez desktop_viewer.html w tytule okna.
        # Dzięki temu wykrywamy nie tylko zniknięcie HWND, ale też zamrożony
        # renderer/JS przy nadal istniejącym natywnym oknie.
        title = self._window_title()
        self._publish_telemetry_from_title(title)
        heartbeat_title = bool(self._window_token and self._window_token in title and " hb=" in title)
        if title and title != self._last_title:
            self._last_title = title
            self._last_title_change_at = now
            self._reload_attempted_at = 0.0
            self._lost_since = 0.0
            self._recovering = False
        elif not self._last_title_change_at:
            self._last_title_change_at = now

        # A41F2: dokładny render OpenSCAD może trwać wiele minut. Sam brak
        # heartbeat podczas legalnego renderu nie jest awarią WebGL. Nadal
        # dochodzimy tutaj wyłącznie z poprawnym HWND; utrata okna została już
        # obsłużona przez gałąź ``not self.ready`` powyżej.
        if self._heartbeat_temporarily_suspended(now):
            self._last_title_change_at = now
            self._reload_attempted_at = 0.0
            self._schedule_health()
            return

        stale_for = now - self._last_title_change_at
        if heartbeat_title and stale_for >= self.HEARTBEAT_STALE_S:
            # A41F3: stary heartbeat nie oznacza już automatycznie awarii.
            # Chromium potrafi po kilkunastu minutach przyhamować timer JS,
            # podczas gdy WebGL i natywne okno nadal działają prawidłowo.
            # Wymagamy realnego braku odpowiedzi okna Win32 przez kilka
            # kolejnych kontroli zanim wykonamy restart.
            if self._native_window_responds():
                self._native_unresponsive_count = 0
                # Nie wykonujemy F5. Wystarcza istniejący repaint/resize;
                # webglcontextlost ma własne samoodzyskiwanie po stronie JS.
                if not self._heartbeat_stale_notified:
                    self._heartbeat_stale_notified = True
                self._schedule_health()
                return

            self._native_unresponsive_count += 1
            if self._native_unresponsive_count == 1:
                self._record_health_event(
                    "native_timeout",
                    f"heartbeat_stale={stale_for:.1f}s hwnd={int(self.hwnd or 0)}",
                )
            if self._native_unresponsive_count >= self.NATIVE_UNRESPONSIVE_LIMIT:
                self._restart_native("natywne okno WebGL nie odpowiada")
                return
            self._notify_lost(
                f"Mini3D: sprawdzanie renderera "
                f"({self._native_unresponsive_count}/{self.NATIVE_UNRESPONSIVE_LIMIT})…"
            )
            self._schedule_health(self.NATIVE_UNRESPONSIVE_RETRY_MS)
            return

        self._native_unresponsive_count = 0
        self._heartbeat_stale_notified = False
        self._schedule_health()

    def _park_cold_start_window(self) -> int:
        """R9.5B: trzymaj techniczne okno Chromium poza ekranem do embed.

        Nie używamy ``SW_HIDE`` przed handshake, ponieważ całkowicie ukryte
        okno może zostać potraktowane przez Chromium jako niewidoczne i
        przyhamować ``requestAnimationFrame``.  Zamiast tego top-level HWND
        dedykowanego procesu jest przesuwany daleko poza obszar roboczy.
        Pozostaje formalnie widoczny, więc WebGL może normalnie zbudować scenę,
        ale użytkownik nie widzi osobnego okna podczas zimnego startu.
        """
        if os.name != "nt" or self._destroyed:
            return 0
        try:
            hwnd = int(self._find_process_window_candidate() or 0)
            if not hwnd:
                return 0
            user32 = ctypes.windll.user32
            host_hwnd = int(self.host.winfo_id())
            if int(user32.GetParent(hwnd) or 0) == host_hwnd:
                return hwnd
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            _set_window_pos_async(
                hwnd, -32000, -32000, 0, 0,
                SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
            )
            return hwnd
        except Exception:
            return 0

    def _pending_embed_window(self) -> int:
        """R9.5B: zwróć zachowany HWND oczekujący na ponowne SetParent."""
        hwnd = int(getattr(self, "_pending_embed_hwnd", 0) or 0)
        if hwnd and self._is_window_valid(hwnd):
            return hwnd
        self._pending_embed_hwnd = 0
        return 0

    def _quarantine_startup_window(self, hwnd: int) -> None:
        """Ukryj gotowe top-level Mini3D do chwili udanego osadzenia.

        Na zimnym starcie SetParent może chwilowo nie przejść mimo gotowej
        sceny WebGL. Wcześniej takie okno pozostawało widoczne na pulpicie,
        a polling kończył się po pierwszym wyjątku. R9.5B zachowuje HWND i
        ponawia osadzenie bez eksponowania technicznego okna Chromium.
        """
        target = int(hwnd or 0)
        if not target or os.name != "nt":
            self._pending_embed_hwnd = target
            return
        try:
            user32 = ctypes.windll.user32
            host_hwnd = int(self.host.winfo_id())
            candidate = int(target)
            parent = int(user32.GetParent(candidate) or 0)
            if parent != host_hwnd:
                SW_HIDE = 0
                _show_window_async(candidate, SW_HIDE)
            self._pending_embed_hwnd = candidate
        except Exception:
            # Samo ukrycie jest ochroną UX, nie warunkiem osadzenia.
            self._pending_embed_hwnd = target

    def _abandon_pending_startup(self) -> None:
        """R9.5B: po ostatecznym timeoutcie nie zostawiaj ukrytego Edge."""
        pending = int(getattr(self, "_pending_embed_hwnd", 0) or 0)
        if pending and os.name == "nt":
            try:
                ctypes.windll.user32.PostMessageW(pending, 0x0010, 0, 0)  # WM_CLOSE
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._pending_embed_hwnd = 0
        if self.process is not None:
            try:
                self.process.terminate()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.process = None

    def _schedule_poll(self, delay=None):
        if self._destroyed:
            return
        self._poll_after = self.app.after(self.POLL_MS if delay is None else delay, self._poll_window)

    def _poll_window(self):
        self._poll_after = None
        self._health_after = None
        if self._destroyed:
            return

        # R9.5B: zanim handshake sceny będzie kompletny, techniczne okno
        # Chromium pozostaje poza ekranem. Nie jest ukrywane przez SW_HIDE,
        # więc WebGL/rAF mogą dojść do scene=ready bez throttlingu.
        if not self._pending_embed_window():
            self._park_cold_start_window()

        # Po pierwszym przejściu handshake nie szukamy kolejnego okna. Ten sam
        # HWND dostaje kolejne próby SetParent/FRAMECHANGED aż do deadline'u.
        hwnd = self._pending_embed_window() or self._find_replacement_window()
        if hwnd:
            first_attempt = int(getattr(self, "_pending_embed_hwnd", 0) or 0) != int(hwnd)
            if first_attempt:
                self._startup_mark("webgl_window_ready", detail=self._window_title(hwnd))
                self._quarantine_startup_window(hwnd)
            try:
                self._adopt_or_embed(hwnd)
                self._pending_embed_hwnd = 0
                self._embed_attempt_count = 0
                self._last_embed_error = ""
                try:
                    # Kilka lekkich repaintów po reparentingu stabilizuje Edge/Chrome
                    # bez przeładowywania projektu i bez uruchamiania OpenSCAD.
                    # A50H5: H3 gwarantuje już gotowy compositor przed SetParent.
                    self.app.after(70, self._force_repaint)
                    self.app.after(220, self.fit)
                    self.app.after(380, self.restore_tk_focus_if_unowned)
                    self.app.after(480, self._force_repaint)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return
            except Exception as exc:
                self.hwnd = 0
                self._embed_attempt_count = int(getattr(self, "_embed_attempt_count", 0) or 0) + 1
                self._last_embed_error = str(exc)
                self._record_health_event(
                    "startup_embed_retry",
                    f"attempt={self._embed_attempt_count} hwnd={int(hwnd)} error={exc}",
                )
                if time.time() < self._deadline:
                    self._schedule_poll(self.ATTACH_RETRY_MS)
                    return

        if time.time() >= self._deadline:
            if self._recovering and self._restart_native("timeout odzyskiwania"):
                return
            detail = str(getattr(self, "_last_embed_error", "") or "").strip()
            self._abandon_pending_startup()
            if detail:
                self._fail(f"Nie udało się osadzić Mini3D po ponowieniach: {detail}")
            else:
                self._fail("Przekroczono czas uruchamiania osadzonego viewera")
            return
        self._schedule_poll()

    def _find_viewer_window(self) -> int:
        user32 = ctypes.windll.user32
        matches = []
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        expected_pid = int(getattr(self.process, "pid", 0) or 0)

        def callback(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            pid = wintypes.DWORD()
            try:
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            except Exception:
                pid.value = 0
            token_matches = bool(self._window_token and self._window_token in title)
            pid_matches = bool(expected_pid and int(pid.value) == expected_pid)

            # A50H3: nie wystarcza samo załadowanie HTML. desktop_viewer.html
            # publikuje token dopiero PO utworzeniu kontekstu WebGL i pierwszych
            # dwóch klatkach requestAnimationFrame. Dodatkowo czekamy na drugi
            # heartbeat (hb>=2), czyli co najmniej ~1 s stabilnego compositora
            # przed SetParent(). To usuwa losowy wyścig: raz context WebGL był
            # gotowy przed reparentingiem, a raz powstawał dokładnie w jego trakcie.
            gl_ready = "gl=ready" in title.lower()
            scene_ready = "scene=ready" in title.lower()
            frame_match = re.search(r"\bframe=(\d+)\b", title, re.IGNORECASE)
            committed_frames = int(frame_match.group(1)) if frame_match else 0
            hb_match = re.search(r"\bhb=(\d+)\b", title, re.IGNORECASE)
            heartbeat = int(hb_match.group(1)) if hb_match else 0
            # R9.5A: host przejmuje Chromium dopiero po realnym zbudowaniu i
            # zatwierdzeniu pierwszej sceny. gl=ready oznacza tylko żywy context.
            strict_ready = token_matches and gl_ready and scene_ready and committed_frames >= 1 and heartbeat >= 2
            if strict_ready:
                # Nie przejmuj okna, które jest już dzieckiem innego hosta.
                if not user32.GetParent(hwnd):
                    matches.append(int(hwnd))
            return True

        user32.EnumWindows(EnumWindowsProc(callback), 0)
        return matches[-1] if matches else 0

    def _make_external_profile_dir(self) -> Path:
        """Z66: jeden trwały, izolowany profil Mini3D.

        Nie tworzymy nowego profilu przy każdym uruchomieniu. To było głównym
        źródłem ekranów pierwszego uruchomienia/synchronizacji Edge. Stare
        profile ``session_*`` są tylko sprzątane i nigdy ponownie używane.
        """
        base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
        root = Path(base) / "CaseLab3D" / "embedded_webview_profiles"
        io_fs.ensure_directory(root, parents=True, exist_ok=True)
        cutoff = time.time() - 2 * 24 * 3600
        for child in root.glob("session_*"):
            try:
                if child.is_dir() and child.stat().st_mtime < cutoff:
                    io_fs.remove_tree(child, ignore_errors=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return root / "mini3d_profile_v4"

    def _embed(self, hwnd: int) -> None:
        user32 = _embedding_user32()
        host_hwnd = int(self.host.winfo_id())
        # R7.8b: skalę DPI wolno przechwycić tylko przy PIERWSZYM osadzeniu.
        # Watchdog Z68 może później wywołać _embed() ponownie dla tego samego
        # HWND. Po SetParent() Windows potrafi raportować childowi DPI hosta;
        # ponowne target_dpi/host_dpi nadpisałoby wtedy poprawne 1.50 wartością
        # 1.00 i viewer skurczyłby się do ~2/3 przy skalowaniu Windows 150%.
        parent_before = int(user32.GetParent(hwnd) or 0)
        if parent_before != host_hwnd:
            self._refresh_native_embed_scale(hwnd)
            self._publish_runtime_embed_scale()
        GWL_STYLE = -16
        WS_CHILD = 0x40000000
        WS_POPUP = 0x80000000
        WS_CAPTION = 0x00C00000
        WS_THICKFRAME = 0x00040000
        WS_SYSMENU = 0x00080000
        WS_MINIMIZEBOX = 0x00020000
        WS_MAXIMIZEBOX = 0x00010000
        SW_SHOW = 5
        SWP_NOSIZE = 0x0001
        SWP_NOMOVE = 0x0002
        SWP_NOZORDER = 0x0004
        SWP_NOACTIVATE = 0x0010
        SWP_FRAMECHANGED = 0x0020

        get_style = user32.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user32.GetWindowLongW
        set_style = user32.SetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user32.SetWindowLongW
        style = int(get_style(hwnd, GWL_STYLE))
        style &= ~(WS_POPUP | WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX)
        style |= WS_CHILD
        set_style(hwnd, GWL_STYLE, style)
        if int(user32.GetParent(hwnd) or 0) != host_hwnd:
            user32.SetParent(hwnd, host_hwnd)
        if int(user32.GetParent(hwnd) or 0) != host_hwnd:
            raise OSError("SetParent nie przypisał okna viewera do ramki Tkinter")
        # W1745A3: sama zmiana GWL_STYLE nie przebudowuje natychmiast ramki
        # non-client. Bez SWP_FRAMECHANGED Chromium potrafił pozostawić pasek
        # tytułu wraz z przyciskiem minimalizacji już po osadzeniu w Tk.
        # W1745G1: przebuduj ramkę i od razu nadaj prawdziwy rozmiar klienta.
        # Sam FRAMECHANGED z zerowym rozmiarem nie zawsze budził compositor Edge.
        try:
            self.host.update_idletasks()
            width, height = self._host_client_size()
        except Exception:
            width, height = 480, 540
        if not _set_window_pos_async(
            hwnd, 0, 0, width, height,
            SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        ):
            raise OSError("Nie udało się dopasować ramki Mini3D")
        _show_window_async(hwnd, SW_SHOW)
        self._force_repaint(hwnd)

    def _force_repaint(self, hwnd: int | None = None) -> None:
        """W1745G1: wymuś repaint natywnego okna Chromium po reparentingu."""
        if os.name != "nt":
            return
        target = int(hwnd or self.hwnd or 0)
        if not target:
            return
        try:
            user32 = ctypes.windll.user32
            try:
                width, height = self._host_client_size()
                size = (width, height)
                if size != tuple(getattr(self, "_last_embedded_size", (0, 0))):
                    if _move_window_async(target, 0, 0, width, height):
                        self._last_embedded_size = size
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            redraw = getattr(user32, "RedrawWindow", None)
            if callable(redraw):
                RDW_INVALIDATE = 0x0001
                RDW_FRAME = 0x0400
                RDW_ALLCHILDREN = 0x0080
                # R9.12C: bez RDW_UPDATENOW i UpdateWindow — oba czekają
                # synchronicznie na WM_PAINT obcego procesu (patrz wyżej).
                redraw(target, None, None, RDW_INVALIDATE | RDW_FRAME | RDW_ALLCHILDREN)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _on_map(self, event=None):
        # Ponowne pokazanie panelu wymaga dopasowania nawet przy tym samym rozmiarze.
        if event is not None and event.widget is not self.host:
            return
        if not self._destroyed and self.ready:
            self.request_resize(45, force=True)

    def _on_configure(self, _event=None):
        if not self._destroyed and self.ready:
            self.request_resize(45)

    def _on_destroy(self, event=None):
        try:
            if event is not None and event.widget is not self.host:
                return
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.stop()

    def _fail(self, message: str) -> None:
        self._starting = False
        if self._server_after is not None:
            try:
                self.app.after_cancel(self._server_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._server_after = None
        if self._health_after is not None:
            try:
                self.app.after_cancel(self._health_after)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self._health_after = None
        if callable(self.on_error):
            self.on_error(message)
