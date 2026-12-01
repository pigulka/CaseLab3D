"""CaseLab 3D Z160 — launcher źródłowy pakietu R9.3A3 + poprawki bezpieczeństwa Kreatora 2.0."""

from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

# R9.10B: CaseLab 3D wymaga Pythona 3.11 lub nowszego. Bez tej kontroli
# starszy Python uruchamiał program, a błąd pojawiał się dopiero w oknach
# otwieranych później.
MIN_PYTHON = (3, 11)
if sys.version_info < MIN_PYTHON and not getattr(sys, "frozen", False):
    _msg = (
        "CaseLab 3D wymaga Pythona {}.{} lub nowszego.\n"
        "Wykryto: Python {}.{}.{} ({}).\n\n"
        "Zainstaluj aktualny Python 3 z python.org i uruchom program ponownie."
    ).format(*MIN_PYTHON, *sys.version_info[:3], sys.executable)
    try:
        import tkinter as _tk
        from tkinter import messagebox as _messagebox
        _owner = _tk.Tk()
        _owner.withdraw()
        _messagebox.showerror("CaseLab 3D — za stara wersja Pythona", _msg, parent=_owner)
        _owner.destroy()
    except Exception:
        print(_msg, file=sys.stderr)
    raise SystemExit(1)


def _runtime_root() -> Path:
    """Folder roboczy aplikacji: katalog źródeł albo katalog EXE po spakowaniu."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


APP_ROOT = _runtime_root()
os.chdir(APP_ROOT)
if not getattr(sys, "frozen", False):
    root_text = str(APP_ROOT)
    if not sys.path or sys.path[0] != root_text:
        try:
            sys.path.remove(root_text)
        except ValueError:
            pass
        sys.path.insert(0, root_text)

from caselab_app.frozen_bootstrap import configure_frozen_runtime
configure_frozen_runtime()


def _configure_swallowed_exception_log() -> None:
    """R9.11D: w trybie diagnostycznym zapisuj wyjątki pomijane przez program.

    Moduły zamiast `except Exception: pass` logują je na poziomie DEBUG
    (logger ``caselab.swallowed.*``). Bez CASELAB_DIAGNOSTIC=1 nic nie jest
    zapisywane, więc normalna praca nie zmienia się.
    """
    if os.environ.get("CASELAB_DIAGNOSTIC", "").strip() not in {"1", "true", "TAK", "tak"}:
        return
    import logging

    try:
        handler = logging.FileHandler(APP_ROOT / "CaseLab3D_POMINIETE_WYJATKI.log", encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(name)s:%(lineno)d %(message)s"))
    logger = logging.getLogger("caselab.swallowed")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    logger.propagate = False


_configure_swallowed_exception_log()

from caselab_app import application as _application

# Zachowaj publiczne symbole historycznie dostępne z głównego pliku .pyw.
globals().update({
    name: value for name, value in vars(_application).items()
    if not name.startswith("__")
})


def _write_startup_error(exc: BaseException) -> None:
    """Zapisz błąd startu także przy uruchomieniu przez pythonw.exe."""
    try:
        log_path = APP_ROOT / "CaseLab3D_STARTUP_ERROR.txt"
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write("\n" + "=" * 80 + "\n")
            handle.write("CaseLab 3D Z160 — błąd uruchomienia\n")
            handle.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    except Exception:
        pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        owner = tk.Tk()
        owner.withdraw()
        messagebox.showerror(
            "CaseLab 3D — błąd startu",
            f"Nie udało się uruchomić programu.\n\n{exc}\n\n"
            f"Szczegóły: {APP_ROOT / 'CaseLab3D_STARTUP_ERROR.txt'}",
            parent=owner,
        )
        owner.destroy()
    except Exception:
        pass


def _run() -> None:
    if "--caselab-web-server" in sys.argv:
        from caselab_web_server import main as _run_web_server
        _run_web_server()
    else:
        _application.run_application()


if __name__ == "__main__":
    try:
        _run()
    except BaseException as exc:
        _write_startup_error(exc)
        raise
