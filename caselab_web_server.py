from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import sys

# R9.10B: jawna minimalna wersja Pythona, zweryfikowana kompilacją na 3.11.
if sys.version_info < (3, 11):
    raise SystemExit(
        "CaseLab 3D Web wymaga Pythona 3.11 lub nowszego; wykryto "
        + ".".join(str(part) for part in sys.version_info[:3])
    )

import json
import tempfile
from collections import deque
import copy
from caselab_core.project_repository import ProjectRepositoryError
from caselab_core.async_exporter import AsyncExporter, AsyncExportJob
from caselab_core.export_port import ExportFileSystemPort
from caselab_core.scad_engine_port import ScadEngineProcessRunner
import importlib.machinery
import importlib.util
import mimetypes
import os
import shutil
import socket
import subprocess
import threading
import traceback
import webbrowser
import time
import uuid
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from caselab_core import (ProjectCoreFacade, ScadService, ProjectValidationService,
    AssemblyValidationService, GeometryValidationService, ProjectController, SharedCoreAPI)
from caselab_app.version import APP_VERSION, APP_VERSION_LABEL, MAIN_LAUNCHER
from urllib.parse import urlparse, parse_qs, unquote, quote
from caselab_core.web_form_defaults import required_parameter_default
from caselab_core.command_manifest import CommandEnvelope, validate_command_payload, project_fingerprint
from caselab_core.lazy_preset_library import LazyPresetLibrary
from caselab_core.artifact_pipeline import ExportArtifactPipeline, EXPORT_PROFILES
from caselab_core.project_controller import DimensionValidationError, PlacementCollisionError
from caselab_core.default_project import make_blank_project

BUNDLE_ROOT = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("CASELAB_APP_DATA_DIR", "")).resolve() if os.environ.get("CASELAB_APP_DATA_DIR") else (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else BUNDLE_ROOT)
ROOT = DATA_ROOT
WEB = BUNDLE_ROOT / "web"
RUNTIME = Path(os.environ.get("CASELAB_WEB_RUNTIME_DIR", str(DATA_ROOT / "web" / "runtime"))).resolve()
PROJECTS = DATA_ROOT / "web_projects"
TEMPLATES = BUNDLE_ROOT / "templates"
OUTPUT = DATA_ROOT / "web_output"
CONFIG = DATA_ROOT / "caselab3d_config.json"
WEB_CONFIG = DATA_ROOT / "caselab_web_config.json"
HOST = "127.0.0.1"
PORT = int(os.environ.get("CASELAB_WEB_PORT", "8820"))

RENDER_JOBS = {}
RENDER_JOBS_LOCK = threading.Lock()


# R9.10A: lokalny serwer odpowiada wyłącznie na nazwy pętli zwrotnej.
# Chroni przed DNS rebinding (obca domena wskazująca na 127.0.0.1).
LOCAL_HOST_NAMES = ("127.0.0.1", "localhost", "[::1]")


def _host_header_allowed(host_header, port: int) -> bool:
    """Brak nagłówka (klient HTTP/1.0) jest dopuszczalny; przeglądarka zawsze go wysyła."""
    if host_header is None:
        return True
    host = str(host_header).strip().lower()
    if not host:
        return True
    allowed = set(LOCAL_HOST_NAMES)
    allowed.update(f"{name}:{port}" for name in LOCAL_HOST_NAMES)
    return host in allowed


def _origin_allowed(origin_header, port: int) -> bool:
    """POST z przeglądarki musi pochodzić z tego samego lokalnego serwera."""
    if origin_header is None:
        return True  # klienci spoza przeglądarki (urllib, testy, desktop)
    origin = str(origin_header).strip().lower()
    allowed = {f"http://{name}:{port}" for name in LOCAL_HOST_NAMES}
    return origin in allowed


def _resolve_inside(base: Path, rel: str) -> Path | None:
    """Zwraca ścieżkę wewnątrz ``base`` albo None (traversal, litera dysku, UNC)."""
    rel = str(rel or "").replace("\\", "/")
    if ":" in rel or rel.startswith("/"):
        return None
    base_resolved = base.resolve()
    candidate = (base_resolved / rel).resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        return None
    return candidate


def _content_disposition(filename: str) -> str:
    """Nagłówek bezpieczny dla latin-1 z pełną nazwą UTF-8 (RFC 6266/5987)."""
    ascii_name = "".join(c if 32 <= ord(c) < 127 and c not in '"\\' else "_" for c in filename) or "plik"
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename, safe='')}"
DESKTOP_ARROW_COMMAND_LOCK = threading.Lock()


def write_desktop_arrow_command(body: dict) -> dict:
    """R9.3D9: zapisz jedną komendę klawiatury z Mini3D do runtime.

    Serwer nasłuchuje wyłącznie na 127.0.0.1. Zapis jest atomowy i nie dotyka
    modelu projektu; właściwą zmianę X/Y wykonuje dopiero desktopowy kontroler.
    """
    key = str((body or {}).get("key", "") or "")
    if key not in {"Left", "Right", "Up", "Down"}:
        raise ValueError("Nieprawidłowy klawisz strzałki")
    payload = {
        "sequence": time.time_ns(),
        "updated_at": time.time(),
        "key": key,
        "shift": bool((body or {}).get("shift", False)),
        "ctrl": bool((body or {}).get("ctrl", False)),
    }
    RUNTIME.mkdir(parents=True, exist_ok=True)
    target = RUNTIME / "desktop_arrow_command.json"
    with DESKTOP_ARROW_COMMAND_LOCK:
        temp = target.with_name(target.name + ".tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(temp, target)
    return payload


class EventBroker:
    """Thread-safe, in-memory event log used by the Web SSE gateway."""

    def __init__(self, max_events: int = 512) -> None:
        self._events = deque(maxlen=max(16, int(max_events)))
        self._condition = threading.Condition()
        self._next_id = 1

    @property
    def latest_id(self) -> int:
        with self._condition:
            return self._next_id - 1

    def clear(self) -> None:
        with self._condition:
            self._events.clear()
            self._next_id = 1
            self._condition.notify_all()

    def publish(self, event: str, data: dict) -> dict:
        with self._condition:
            record = {
                "id": self._next_id,
                "event": str(event),
                "data": copy.deepcopy(dict(data)),
                "timestamp": time.time(),
            }
            self._next_id += 1
            self._events.append(record)
            self._condition.notify_all()
            return copy.deepcopy(record)

    def wait_since(self, last_id: int, timeout: float | None = None) -> list[dict]:
        cursor = max(0, int(last_id or 0))
        deadline = None if timeout is None else time.monotonic() + max(0.0, float(timeout))
        with self._condition:
            while True:
                ready = [copy.deepcopy(item) for item in self._events if int(item["id"]) > cursor]
                if ready:
                    return ready
                if timeout == 0:
                    return []
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    return []
                self._condition.wait(remaining)


EVENT_BROKER = EventBroker()


class ProjectCommandGateway:
    """Stateful Web session facade over the headless SharedCoreAPI dispatcher."""

    def __init__(self, shared_api, *, initial_project=None, event_broker=None) -> None:
        self._api = shared_api
        self._lock = threading.RLock()
        self._events = event_broker or EVENT_BROKER
        self._project = self._api.normalize_project(initial_project or DEFAULT_PROJECT)
        # Cache fingerprint together with the private session snapshot.  It is
        # invalidated only when execute() accepts a new backend snapshot.
        self._fingerprint = project_fingerprint(self._project)

    @property
    def snapshot(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._project)

    @property
    def fingerprint(self) -> str:
        with self._lock:
            return self._fingerprint

    def execute(self, request: dict) -> dict:
        if not isinstance(request, dict):
            raise TypeError("Żądanie komendy musi być obiektem JSON.")
        command = str(request.get("command") or "")
        payload = request.get("payload") or {}
        source = str(request.get("source") or "web-rest")
        # Walidacja odbywa się przed zmianą sesyjnego snapshotu.
        normalized_payload = validate_command_payload(command, payload)
        incoming = request.get("project", None)
        with self._lock:
            # SharedCoreAPI only reads the supplied mapping and owns all command
            # mutations internally, so this boundary no longer pre-clones it.
            base = incoming if incoming is not None else self._project
            response = self._api.dispatch_command({
                "project": base,
                "command": command,
                "payload": normalized_payload,
                "source": source,
            })
            result = response["result"]
            # Invalidate the private gateway snapshot only when model state
            # actually changed relative to this session.  No-op commands keep
            # the cached snapshot/fingerprint untouched.
            result_fingerprint = str(result["fingerprint"])
            if result_fingerprint != self._fingerprint:
                self._project = copy.deepcopy(result["snapshot"])
                self._fingerprint = result_fingerprint
        self._events.publish("project.model.changed", {
            "command": command,
            "source": source,
            "changed": bool(result.get("changed")),
            "fingerprint": result["fingerprint"],
            "contract_version": result["contract_version"],
        })
        return result


_COMMAND_GATEWAY = None
_COMMAND_GATEWAY_LOCK = threading.Lock()


def get_command_gateway():
    global _COMMAND_GATEWAY
    with _COMMAND_GATEWAY_LOCK:
        if _COMMAND_GATEWAY is None:
            _COMMAND_GATEWAY = ProjectCommandGateway(get_shared_core_api(), event_broker=EVENT_BROKER)
        return _COMMAND_GATEWAY


def reset_command_gateway_for_tests():
    """Deterministyczny reset sesji Web; używany wyłącznie przez testy integracyjne."""
    global _COMMAND_GATEWAY, _SHARED_CORE_API
    with _COMMAND_GATEWAY_LOCK:
        _COMMAND_GATEWAY = None
        _SHARED_CORE_API = None
    EVENT_BROKER.clear()


def console_safe_text(value, encoding=None):
    """Return console-printable text even on legacy Windows code pages.

    Python launched from .bat/.pyw may inherit cp1250.  UI/version labels can
    legitimately contain Unicode characters (for example U+2192), but a
    diagnostic print must never terminate the local web server.
    """
    text = str(value)
    enc = encoding or getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        return text.encode(enc, errors="replace").decode(enc, errors="replace")
    except (LookupError, UnicodeError):
        return text


def local_port_open(port: int) -> bool:
    try:
        with socket.create_connection((HOST, port), timeout=0.25):
            return True
    except OSError:
        return False

PROJECTS.mkdir(parents=True, exist_ok=True)
OUTPUT.mkdir(parents=True, exist_ok=True)
RUNTIME.mkdir(parents=True, exist_ok=True)

DEFAULT_PROJECT = make_blank_project({
    "_type": "CaseLab3D_web_project",
    "_app_version": APP_VERSION,
    "name": "Nowy projekt",
    "case_w": 70.0,
    "case_l": 90.0,
    "case_h": 30.0,
    "wall": 2.0,
    "bottom": 2.0,
    "lid_th": 2.0,
    "corner_r": 4.0,
    # Legacy lightweight Web preview aliases: values are preserved, preview OFF.
    "pcb_enabled": False,
    "pcb_w": 65.0,
    "pcb_l": 80.0,
    "pcb_x": 0.0,
    "pcb_y": 0.0,
    "pcb_z": 8.0,
    "pcb_th": 1.6,
})


_SHARED_CORE_API = None

def get_shared_core_api():
    global _SHARED_CORE_API
    if _SHARED_CORE_API is None:
        # R7.5: korzystaj z tej samej pełnej biblioteki presetów co Desktop.
        # Indeks zawiera wyłącznie metadane; LazyPresetLibrary doczytuje właściwe
        # definicje compound/single z presets/builtin dopiero na żądanie.
        preset_defs = LazyPresetLibrary(BUNDLE_ROOT / "presets")
        core = ProjectCoreFacade(preset_defs)
        controller = ProjectController(
            core=core,
            scad_service=ScadService(lambda params, mode: generate_full_scad(params, mode, False)),
            project_validation=ProjectValidationService(),
            assembly_validation=AssemblyValidationService(lambda params: []),
            geometry_validation=GeometryValidationService(),
        )
        _SHARED_CORE_API = SharedCoreAPI(controller, app_version=APP_VERSION)
    return _SHARED_CORE_API


def get_project_controller() -> ProjectController:
    """Publiczna brama Web -> ProjectController; bez bezpośredniego repozytorium."""
    return get_shared_core_api().controller


def safe_name(value: str, suffix: str) -> str:
    value = "".join(c if c.isalnum() or c in "-_" else "_" for c in value.strip())
    value = value.strip("._") or "projekt"
    return value[:80] + suffix


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_web_config(data: dict) -> None:
    WEB_CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def portable_openscad_candidates():
    """Szukaj wersji portable blisko katalogu CaseLab bez skanowania całego dysku."""
    names = ("openscad.exe", "OpenSCAD.exe", "openscad.com")
    roots = [ROOT, ROOT.parent, ROOT / "OpenSCAD", ROOT / "openscad"]
    seen = set()
    for base in roots:
        try:
            base = base.resolve()
        except Exception:
            continue
        if base in seen or not base.exists():
            continue
        seen.add(base)
        for name in names:
            direct = base / name
            if direct.is_file():
                yield str(direct)
        # Maksymalnie 4 poziomy — wystarczy dla typowych paczek portable.
        try:
            for candidate in base.glob("**/openscad.exe"):
                try:
                    rel_parts = candidate.relative_to(base).parts
                except Exception:
                    rel_parts = ()
                if len(rel_parts) <= 5 and candidate.is_file():
                    yield str(candidate)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def find_openscad() -> str | None:
    env = os.environ.get("OPENSCAD_EXE")
    candidates = [env] if env else []
    web_cfg = read_json(WEB_CONFIG, {})
    if web_cfg.get("openscad_path"):
        candidates.append(str(web_cfg["openscad_path"]))
    cfg = read_json(CONFIG, {})
    for key in ("openscad_path", "openscad_exe", "openscad"):
        if cfg.get(key):
            candidates.append(str(cfg[key]))
    candidates += list(portable_openscad_candidates())
    candidates += [
        str(ROOT / "OpenSCAD" / "openscad.exe"),
        r"C:\Program Files\OpenSCAD\openscad.exe",
        r"C:\Program Files (x86)\OpenSCAD\openscad.exe",
        shutil.which("openscad") or "",
    ]
    checked = set()
    for c in candidates:
        if not c:
            continue
        try:
            path = Path(c).expanduser().resolve()
        except Exception:
            continue
        key = str(path).lower()
        if key in checked:
            continue
        checked.add(key)
        if path.is_file():
            return str(path)
    return None


def choose_openscad_file() -> str | None:
    """Otwórz systemowe okno wyboru pliku na komputerze, na którym działa serwer."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        initial = find_openscad()
        initialdir = str(Path(initial).parent) if initial else str(ROOT)
        selected = filedialog.askopenfilename(
            title="Wskaż openscad.exe (wersja portable lub instalacyjna)",
            initialdir=initialdir,
            filetypes=[("OpenSCAD", "openscad.exe"), ("Programy EXE", "*.exe"), ("Wszystkie pliki", "*.*")],
        )
        root.destroy()
        return selected or None
    except Exception as exc:
        raise RuntimeError(f"Nie udało się otworzyć okna wyboru pliku: {exc}") from exc


def test_openscad(exe: str) -> tuple[bool, str]:
    try:
        proc = ScadEngineProcessRunner().run([exe, "--version"], capture_output=True, text=True, timeout=20)
        text = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, text or f"kod wyjścia {proc.returncode}"
    except Exception as exc:
        return False, str(exc)


def num(project, key, default, minimum=None):
    try:
        value = float(project.get(key, default))
    except Exception:
        value = float(default)
    if minimum is not None:
        value = max(minimum, value)
    return value


def generate_demo_scad(project: dict) -> str:
    w = num(project, "case_w", 70, 5)
    l = num(project, "case_l", 90, 5)
    h = num(project, "case_h", 30, 5)
    wall = min(num(project, "wall", 2, 0.4), min(w, l) / 3)
    bottom = min(num(project, "bottom", 2, 0.4), h / 2)
    lid_th = min(num(project, "lid_th", 2, 0.4), h / 2)
    r = max(0.0, min(num(project, "corner_r", 4, 0), min(w, l) / 2 - 0.01))
    pcb_enabled = bool(project.get("pcb_enabled", True))
    pcb_w = num(project, "pcb_w", 65, 1)
    pcb_l = num(project, "pcb_l", 80, 1)
    pcb_x = num(project, "pcb_x", 0)
    pcb_y = num(project, "pcb_y", 0)
    pcb_z = num(project, "pcb_z", 8, 0)
    pcb_th = num(project, "pcb_th", 1.6, 0.1)

    pcb = ""
    if pcb_enabled:
        pcb = f'''\n// Podgląd PCB (eksport PART=\"assembly\")\nmodule pcb_preview() {{\n  color([0.1,0.55,0.2,0.65]) translate([{pcb_x-pcb_w/2:.3f},{pcb_y-pcb_l/2:.3f},{pcb_z:.3f}]) cube([{pcb_w:.3f},{pcb_l:.3f},{pcb_th:.3f}]);\n}}\n'''
    return f'''// CaseLab 3D Web Local Prototype 12 — WebGL na osobnym porcie\n// Wygenerowano z projektu JSON\nPART = "assembly"; // body, lid, assembly\n$fn = 48;\n\ncase_w={w:.3f}; case_l={l:.3f}; case_h={h:.3f};\nwall={wall:.3f}; bottom={bottom:.3f}; lid_th={lid_th:.3f}; corner_r={r:.3f};\n\nmodule rounded2d(w,l,r) {{\n  if (r <= 0) square([w,l], center=true);\n  else offset(r=r) square([w-2*r,l-2*r], center=true);\n}}\nmodule body() {{\n  difference() {{\n    linear_extrude(case_h-lid_th) rounded2d(case_w,case_l,corner_r);\n    translate([0,0,bottom]) linear_extrude(case_h) rounded2d(case_w-2*wall,case_l-2*wall,max(0,corner_r-wall));\n  }}\n}}\nmodule lid() {{\n  translate([0,0,case_h-lid_th]) linear_extrude(lid_th) rounded2d(case_w,case_l,corner_r);\n}}\n{pcb}\nif (PART == "body") body();\nelse if (PART == "lid") lid();\nelse {{ body(); lid(); {'pcb_preview();' if pcb_enabled else ''} }}\n'''


def find_desktop_engine_path() -> Path:
    """Zwróć wyłącznie silnik przypisany do bieżącego wydania.

    Wydanie nie może samoczynnie przełączać się na historyczny launcher,
    ponieważ prowadziłoby to do generowania geometrii inną wersją programu.
    """
    return ROOT / MAIN_LAUNCHER


DESKTOP_ENGINE_PATH = find_desktop_engine_path()
_ENGINE = None
_ENGINE_ERROR = None


def load_desktop_engine():
    global _ENGINE, _ENGINE_ERROR
    if _ENGINE is not None:
        return _ENGINE
    if _ENGINE_ERROR is not None:
        raise RuntimeError(_ENGINE_ERROR)
    try:
        if not DESKTOP_ENGINE_PATH.is_file():
            raise FileNotFoundError(f"Brak silnika desktopowego: {DESKTOP_ENGINE_PATH.name}")
        loader = importlib.machinery.SourceFileLoader("caselab_desktop_engine", str(DESKTOP_ENGINE_PATH))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        if not hasattr(module, "generate_scad"):
            raise RuntimeError("Silnik nie udostępnia funkcji generate_scad()")
        _ENGINE = module
        return module
    except BaseException as exc:
        _ENGINE_ERROR = f"Nie udało się wczytać pełnego silnika CaseLab: {exc}"
        raise RuntimeError(_ENGINE_ERROR) from exc


def validate_managed_display_export_contract(project: dict) -> None:
    """Z157: dodatkowy TFT może wycinać tylko swoje *okno*.

    Gabaryt modułu jest referencją montażową i może służyć do kieszeni (recess),
    ale nigdy nie może zostać potraktowany jako drugi CUT. Dzięki temu eksport
    STL nie powiększy otworu do wymiaru PCB/modułu nawet przy starym lub
    ręcznie zmienionym projekcie.
    """
    displays = project.get("_web_displays")
    if displays is None:
        return
    if not isinstance(displays, list):
        raise ValueError("Lista dodatkowych wyświetlaczy jest uszkodzona.")
    holes = project.get("holes", project.get("hole_items", []))
    if not isinstance(holes, list):
        holes = []

    def num(value, label):
        try:
            result = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Nieprawidłowy wymiar wyświetlacza: {label}.") from exc
        if not (result > 0):
            raise ValueError(f"Wymiar wyświetlacza musi być dodatni: {label}.")
        return result

    for display in displays:
        if not isinstance(display, dict):
            raise ValueError("Uszkodzony wpis dodatkowego wyświetlacza.")
        did = str(display.get("id", "") or "").strip()
        if not did:
            raise ValueError("Dodatkowy wyświetlacz nie ma identyfikatora.")
        ww = num(display.get("window_w"), "window_w")
        wh = num(display.get("window_h"), "window_h")
        mw = num(display.get("module_w"), "module_w")
        mh = num(display.get("module_h"), "module_h")

        # Z157: na pionowych ściankach obudowy z dwóch połówek moduł może
        # należeć do BODY, do LID albo przecinać seam BODY/LID. Eksport ma
        # wyciąć odpowiednie części okna/kieszeni na obu połówkach; pilnujemy
        # tylko, aby cały moduł mieścił się w całkowitej wysokości roboczej ściany.
        mode_text = str(project.get("shell_construction_mode", project.get("construction_mode", "")) or "").strip().lower()
        two_halves = ("2 połówki" in mode_text or "2 polowki" in mode_text or "two halves" in mode_text)
        wall = str(display.get("wall", "") or "").strip().lower()
        if two_halves and wall in {"front", "back", "left", "right"}:
            try:
                case_h = float(project.get("case_h"))
                split = float(project.get("shell_split_z"))
                roof = max(0.0, float(project.get("shell_upper_top_th", project.get("lid_th", 0.0)) or 0.0))
                z = float(display.get("z"))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Wyświetlacz „{display.get('name', did)}” ma nieprawidłową pozycję względem podziału BODY/LID.") from exc
            pad, half = 0.6, mh / 2.0
            lo, hi = pad + half, case_h - roof - pad - half
            if not (lo <= hi + 1e-9):
                raise ValueError(
                    f"Eksport zatrzymany: wyświetlacz „{display.get('name', did)}” nie mieści się na tej ścianie. "
                    f"Moduł ma wysokość {mh:g} mm, a dostępna wysokość robocza ściany to {max(0.0, case_h - roof - 2 * pad):g} mm."
                )
            if z < lo - 1e-6 or z > hi + 1e-6:
                raise ValueError(
                    f"Eksport zatrzymany: wyświetlacz „{display.get('name', did)}” wychodzi poza wysokość roboczą ściany. "
                    f"Dozwolony środek Z: {lo:g}…{hi:g} mm. Obecnie: {z:g} mm."
                )
            # Informacyjnie ustalamy tryb położenia; nie blokujemy wersji split.
            lower, upper = z - half, z + half
            if upper <= split - pad + 1e-9:
                display.setdefault("_display_half", "body")
            elif lower >= split + pad - 1e-9:
                display.setdefault("_display_half", "lid")
            else:
                display.setdefault("_display_half", "split")

        owned = [h for h in holes if isinstance(h, dict) and str(h.get("_display_module_id", "")) == did]
        window_id, pocket_id = f"{did}:window", f"{did}:pocket"
        windows = [h for h in owned if str(h.get("_core_id", h.get("id", ""))) == window_id or h.get("_display_role") == "window"]
        if len(windows) != 1:
            raise ValueError(f"Wyświetlacz „{display.get('name', did)}” nie ma dokładnie jednego zarządzanego okna. Zapisz wyświetlacz ponownie przed eksportem STL.")
        window = windows[0]
        mode = str(window.get("feature_mode", window.get("mode", "cut")) or "cut").strip().lower()
        if mode != "cut":
            raise ValueError(f"Okno wyświetlacza „{display.get('name', did)}” nie jest otworem CUT.")
        try:
            hw, hh = float(window.get("w")), float(window.get("h"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Okno wyświetlacza „{display.get('name', did)}” ma uszkodzone wymiary.") from exc
        if abs(hw - ww) > 1e-6 or abs(hh - wh) > 1e-6:
            raise ValueError(
                f"Eksport zatrzymany: okno „{display.get('name', did)}” ma {hw:g}×{hh:g} mm, "
                f"a ustawienie wyświetlacza {ww:g}×{wh:g} mm. Użyj „Zapisz wyświetlacz” albo „Wczytaj zmiany z otworów”."
            )
        for h in owned:
            core = str(h.get("_core_id", h.get("id", "")))
            hmode = str(h.get("feature_mode", h.get("mode", "cut")) or "cut").strip().lower()
            if h is not window and hmode == "cut":
                raise ValueError(
                    f"Eksport zatrzymany: moduł „{display.get('name', did)}” zawiera dodatkowy CUT. "
                    "Gabaryt TFT jest tylko referencją; na wylot wolno wycinać wyłącznie okno."
                )
            if core == pocket_id or h.get("_display_role") == "module_recess":
                if hmode != "recess":
                    raise ValueError(f"Kieszeń modułu „{display.get('name', did)}” musi być wgłębieniem, nie otworem na wylot.")
                try:
                    pw, ph = float(h.get("w")), float(h.get("h"))
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Kieszeń modułu „{display.get('name', did)}” ma uszkodzone wymiary.") from exc
                if abs(pw - mw) > 1e-6 or abs(ph - mh) > 1e-6:
                    raise ValueError(f"Kieszeń modułu „{display.get('name', did)}” nie odpowiada gabarytowi modułu {mw:g}×{mh:g} mm.")


def prepare_full_project(project: dict) -> dict:
    """Zachowuje pełny JSON CaseLab i uzupełnia aliasy prototypu WWW."""
    p = get_project_controller().migrate_project_dict(project)
    alias_pairs = {
        "pcb_w": "pcb_board_w", "pcb_l": "pcb_board_l",
        "pcb_x": "pcb_board_x", "pcb_y": "pcb_board_y",
        "pcb_z": "pcb_board_z", "pcb_th": "pcb_board_th",
        "pcb_enabled": "pcb_board_enabled",
    }
    for web_key, full_key in alias_pairs.items():
        if web_key in p:
            p[full_key] = p[web_key]
        elif full_key in p:
            p[web_key] = p[full_key]
    if "wall" in p:
        for key in ("wall_front", "wall_back", "wall_left", "wall_right"):
            p.setdefault(key, p["wall"])
    else:
        walls = [p.get(k) for k in ("wall_front", "wall_back", "wall_left", "wall_right") if p.get(k) is not None]
        if walls:
            p["wall"] = min(float(v) for v in walls)
    p.setdefault("_type", "CaseLab3D_project")
    p.setdefault("_app_version", APP_VERSION)
    validate_managed_display_export_contract(p)
    return p


def generate_full_scad(project: dict, part: str = "assembly", fast_preview: bool = False) -> str:
    allowed = {"assembly", "body", "lid", "panel_front", "panel_back", "battery_cover", "display_clamp", "display_bezel", "display_bezel_fit_test", "display_bezel_fit_segment", "half_upper", "tilting_display_panel", "tilting_display_retainer", "tilting_display_pin", "tilting_display_set"}
    if part not in allowed:
        part = "assembly"
    engine = load_desktop_engine()
    params = prepare_full_project(project)
    if fast_preview:
        # Podgląd WWW nie potrzebuje pełnej rozdzielczości łuków.
        # Niższe $fn znacząco skraca render złożonych modeli w OpenSCAD.
        try:
            params["fn"] = min(int(params.get("fn", 64)), 20)
        except (TypeError, ValueError):
            params["fn"] = 20
    # generate_scad dodaje niektóre wartości domyślne przez setdefault, dlatego pracuje na kopii.
    # R9.11A (M4): generator prostokątny indeksuje parametry bez wartości
    # domyślnych, więc niepełny projekt (szablon, /api/default-project, klient
    # API) kończył się KeyError. Uzupełniamy WYŁĄCZNIE klucz, którego brak
    # przerwał generację: generatory liczące własne wartości (np. okrągły,
    # shell_split_z) dostają projekt bez zmian, a pełne projekty z UI/desktopu
    # nigdy nie wchodzą do tej pętli.
    filled: list[str] = []
    for _attempt in range(200):
        try:
            return engine.generate_scad(copy.deepcopy(params), part)
        except KeyError as exc:
            key = exc.args[0] if exc.args else None
            if not isinstance(key, str) or key in params:
                raise
            found, value = required_parameter_default(key)
            if not found:
                raise
            params[key] = value
            filled.append(key)
    raise RuntimeError("Nie udało się uzupełnić parametrów projektu: " + ", ".join(filled[-10:]))


def generate_scad_via_core(project: dict, part: str = "assembly", fast_preview: bool = False) -> str:
    """R5.2: jedyna publiczna brama Web -> SharedCoreAPI dla generowania SCAD.

    Zachowuje legacy semantykę dozwolonych części i fast-preview, ale endpointy,
    render worker i pipeline nie wywołują już desktopowego generatora bezpośrednio.
    """
    allowed = {"assembly", "body", "lid", "panel_front", "panel_back", "battery_cover", "display_clamp", "display_bezel", "display_bezel_fit_test", "display_bezel_fit_segment", "half_upper", "tilting_display_panel", "tilting_display_retainer", "tilting_display_pin", "tilting_display_set"}
    if part not in allowed:
        part = "assembly"
    params = prepare_full_project(project)
    if fast_preview:
        try:
            params["fn"] = min(int(params.get("fn", 64)), 20)
        except (TypeError, ValueError):
            params["fn"] = 20
    result = get_shared_core_api().generate_scad(params, part)
    return str(result["code"])


def _job_update(job_id: str, **values) -> None:
    event_data = None
    with RENDER_JOBS_LOCK:
        job = RENDER_JOBS.get(job_id)
        if job is not None:
            job.update(values)
            event_data = {"job_id": job_id}
            for key in ("status", "stage", "part", "cancel_requested", "filename", "url", "error", "elapsed", "elapsed_total"):
                if key in job and isinstance(job[key], (str, int, float, bool, type(None))):
                    event_data[key] = job[key]
    if event_data is not None:
        EVENT_BROKER.publish("render.job.status", event_data)


class WebExportRunner(AsyncExporter):
    """Z137: synchroniczny worker HTTP używa sprawdzonego eksportera desktopu.

    Nie tworzy widgetów ani kolejki UI. Dziedziczy atomowy zapis, timeout,
    opróżnianie stdout/stderr do plików i zatrzymywanie drzewa procesu.
    """
    def __init__(self, job_id):
        self.job_id = job_id
        self._current_lock = threading.Lock()
        self._current_process = None
        self._process_runner = ScadEngineProcessRunner()
        self._storage = ExportFileSystemPort()
        with RENDER_JOBS_LOCK:
            self._cancel_event = RENDER_JOBS[job_id]["cancel_event"]

    def _emit(self, job, stage, data):
        _job_update(self.job_id, stage={"started": "OpenSCAD: generowanie " + job.metadata["part"],
                    "fallback": "Ponawianie eksportu klasycznym silnikiem"}.get(stage, stage))


def reserve_render(project, part, fast_preview):
    """Jeden render naraz, także dla dwóch kart i starszego endpointu /api/stl."""
    with RENDER_JOBS_LOCK:
        if any(j["status"] in {"queued", "running"} for j in RENDER_JOBS.values()):
            raise RuntimeError("Eksport już trwa. Zaczekaj na wynik albo anuluj bieżący eksport.")
        # Zachowaj ograniczoną historię zakończonych zadań.
        while len(RENDER_JOBS) >= 100:
            RENDER_JOBS.pop(next(iter(RENDER_JOBS)))
        job_id = uuid.uuid4().hex
        RENDER_JOBS[job_id] = dict(job_id=job_id, status="queued", stage="Oczekiwanie",
            part=part, fast_preview=fast_preview, created=time.time(),
            cancel_requested=False, cancel_event=threading.Event(), elapsed=0)
        return job_id


def _render_worker(job_id: str, project: dict, part: str, fast_preview: bool) -> None:
    scad = None
    try:
        runner = WebExportRunner(job_id)
        if runner._cancel_event.is_set():
            _job_update(job_id, status="cancelled", stage="Anulowano")
            return
        exe = find_openscad()
        if not exe:
            raise RuntimeError("Nie znaleziono OpenSCAD. Wskaż openscad.exe w sekcji Eksport.")
        base = safe_name(str(project.get("name", "projekt")), "")
        stl = OUTPUT / f"{base}_{part}.stl"
        _job_update(job_id, status="running", stage="Przygotowanie pełnej geometrii CaseLab")
        text = generate_scad_via_core(project, part, fast_preview)
        fd, name = tempfile.mkstemp(prefix=".render-", suffix=".scad", dir=OUTPUT)
        scad = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        commands = []
        if fast_preview:
            commands.append([exe, "--backend=Manifold", "-o", str(stl), str(scad)])
        commands.append([exe, "-o", str(stl), str(scad)])
        result = runner.execute_export(AsyncExportJob("stl", commands, stl,
            900 if part == "assembly" else 600, lambda result: None,
            validator=lambda path: (path.is_file() and path.stat().st_size > 84,
                                    "STL nie istnieje albo jest pusty."), metadata={"part": part}))
        if result.cancelled:
            _job_update(job_id, status="cancelled", stage="Anulowano")
        elif result.success:
            _job_update(job_id, status="done", stage="Gotowe", filename=stl.name,
                url=f"/downloads/{quote(stl.name)}", elapsed_total=result.elapsed_s)
        else:
            raise RuntimeError(result.error or result.stderr or "Błąd eksportu STL")
    except Exception as exc:
        _job_update(job_id, status="error", stage="Błąd", error=str(exc), details=traceback.format_exc()[-6000:])
    finally:
        if scad is not None:
            scad.unlink(missing_ok=True)


def create_artifact_pipeline() -> ExportArtifactPipeline:
    exe = find_openscad()
    if not exe:
        raise RuntimeError("Nie znaleziono OpenSCAD. Wskaż openscad.exe w sekcji Eksport.")
    return ExportArtifactPipeline(
        output_root=OUTPUT,
        cache_root=RUNTIME / "artifact_cache",
        openscad=exe,
        scad_generator=lambda project, mode: generate_scad_via_core(dict(project), mode, False),
    )


class WebArtifactExportRunner(AsyncExporter):
    """R5.2: adapter tras /api/export/* ukrywający ExportArtifactPipeline.

    Warstwa HTTP widzi wyłącznie publiczną granicę eksportera; właściwy pipeline
    pozostaje szczegółem implementacyjnym adaptera i używa SharedCoreAPI do SCAD.
    """
    def __init__(self):
        self.pipeline = create_artifact_pipeline()

    def execute_artifact_request(self, path: str, project: dict, profile: str = "FULL_PACKAGE") -> dict:
        if path == "/api/export/complete-stl":
            return self.pipeline.export_complete_stl_set(project)
        if path == "/api/export/png-viewset":
            return self.pipeline.export_png_viewset(project)
        if path == "/api/export/package":
            return self.pipeline.export_profile(project, profile)
        raise ValueError(f"Nieznany endpoint eksportu artefaktów: {path}")


def _artifact_public_result(result: dict) -> dict:
    payload = copy.deepcopy(dict(result))
    zip_path = Path(str(payload.pop("zip_path", "")))
    if zip_path and zip_path.exists():
        try:
            rel = zip_path.resolve().relative_to(OUTPUT.resolve()).as_posix()
            payload["zip_url"] = f"/downloads/{quote(rel)}"
            payload["filename"] = zip_path.name
        except ValueError:
            pass
    public_files = []
    for raw in payload.get("files", []):
        path = Path(str(raw))
        try:
            rel = path.resolve().relative_to(OUTPUT.resolve()).as_posix()
            public_files.append({"name": path.name, "url": f"/downloads/{quote(rel)}"})
        except ValueError:
            continue
    payload["files"] = public_files
    return payload


def shutdown_renders():
    with RENDER_JOBS_LOCK:
        jobs = list(RENDER_JOBS.values())
        for job in jobs:
            if job["status"] in {"queued", "running"}:
                job["cancel_event"].set()
    for job in jobs:
        thread = job.get("thread")
        if thread is not None:
            thread.join()


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def guess_type(self, path):
        ctype = super().guess_type(path)
        text_types = ("text/html", "text/css", "text/javascript", "application/javascript", "application/json")
        if any(ctype.startswith(t) for t in text_types) and "charset=" not in ctype.lower():
            return ctype + "; charset=utf-8"
        return ctype

    def translate_path(self, path: str) -> str:
        parsed = unquote(urlparse(path).path)
        rel = parsed.lstrip("/") or "index.html"
        if rel == "runtime" or rel.startswith("runtime/"):
            runtime_rel = rel[len("runtime"):].lstrip("/")
            resolved = _resolve_inside(RUNTIME, runtime_rel)
        else:
            resolved = _resolve_inside(WEB, rel)
        if resolved is None:
            # R9.10A: ścieżka poza katalogiem web/runtime -> zawsze 404.
            return str(WEB.resolve() / "__caselab_forbidden__" / "missing")
        return str(resolved)

    def _request_allowed(self, *, mutating: bool) -> bool:
        """R9.10A: kontrola Host (DNS rebinding) i Origin/Content-Type (CSRF)."""
        port = int(self.server.server_address[1])
        # Odrzucone żądanie nie czyta treści, więc połączenie trzeba zamknąć.
        keep_close_flag = self.close_connection
        self.close_connection = True
        if not _host_header_allowed(self.headers.get("Host"), port):
            self.send_json({"ok": False, "error": "Niedozwolony nagłówek Host."}, 403)
            return False
        if mutating:
            if not _origin_allowed(self.headers.get("Origin"), port):
                self.send_json({"ok": False, "error": "Żądanie z innej strony zostało odrzucone."}, 403)
                return False
            ctype = str(self.headers.get("Content-Type", "") or "").split(";", 1)[0].strip().lower()
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                length = 1
            if length > 0 and ctype != "application/json":
                self.send_json({"ok": False, "error": "Wymagany Content-Type: application/json."}, 415)
                return False
        self.close_connection = keep_close_flag
        return True

    def do_HEAD(self):
        if not self._request_allowed(mutating=False):
            return
        return super().do_HEAD()

    def log_message(self, fmt, *args):
        print("[WEB]", fmt % args)

    def send_json(self, payload, status=200):
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_body_json(self):
        # Pełne projekty CaseLab mogą zawierać wiele parametrów i długie bloki SCAD.
        # Limit 64 MB zapobiega zerwaniu połączenia przy większym projekcie.
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0:
            raise ValueError("Nieprawidłowa długość danych")
        if length > 64_000_000:
            # Odczytaj i odrzuć dane, aby połączenie HTTP pozostało poprawne.
            remaining = length
            while remaining > 0:
                chunk = self.rfile.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
            raise ValueError("Projekt jest większy niż 64 MB")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8")) if raw else {}
        except UnicodeDecodeError as exc:
            raise ValueError("Dane projektu nie są zapisane jako UTF-8") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"Nieprawidłowy JSON: linia {exc.lineno}, kolumna {exc.colno}") from exc

    def send_sse_stream(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        try:
            limit = int(query.get("limit", ["0"])[0] or 0)
        except ValueError:
            limit = 0
        limit = max(0, min(limit, 1000))
        timeout_arg = query.get("timeout", [None])[0]
        try:
            finite_timeout = None if timeout_arg in (None, "") else max(0.0, float(timeout_arg))
        except ValueError:
            return self.send_json({"error": "Nieprawidłowy parametr timeout"}, 400)
        last_header = self.headers.get("Last-Event-ID", "")
        since_arg = query.get("since", [last_header])[0]
        try:
            cursor = int(since_arg) if str(since_arg).strip() else EVENT_BROKER.latest_id
        except ValueError:
            return self.send_json({"error": "Nieprawidłowy identyfikator zdarzenia"}, 400)

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        finite_stream = bool(limit or finite_timeout is not None)
        self.send_header("Connection", "close" if finite_stream else "keep-alive")
        if finite_stream:
            self.close_connection = True
        self.end_headers()
        sent = 0
        started = time.monotonic()
        try:
            while True:
                if limit and sent >= limit:
                    break
                if finite_timeout is None:
                    wait_for = 15.0
                else:
                    remaining = finite_timeout - (time.monotonic() - started)
                    if remaining <= 0:
                        break
                    wait_for = min(15.0, remaining)
                events = EVENT_BROKER.wait_since(cursor, timeout=wait_for)
                if not events:
                    if finite_timeout is not None:
                        continue
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                    continue
                for record in events:
                    payload = json.dumps(record["data"], ensure_ascii=False, separators=(",", ":"))
                    block = f"id: {record['id']}\nevent: {record['event']}\ndata: {payload}\n\n".encode("utf-8")
                    self.wfile.write(block)
                    self.wfile.flush()
                    cursor = int(record["id"])
                    sent += 1
                    if limit and sent >= limit:
                        break
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def do_GET(self):
        if not self._request_allowed(mutating=False):
            return
        path = unquote(urlparse(self.path).path)
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == "/api/events":
            return self.send_sse_stream()
        if path == "/api/core/status":
            return self.send_json(get_shared_core_api().dispatch({"operation": "status"}))
        if path == "/api/status":
            exe = find_openscad()
            ok, version = test_openscad(exe) if exe else (False, "")
            
            try:
                load_desktop_engine(); engine_ok, engine_error = True, ""
            except BaseException as exc:
                engine_ok, engine_error = False, str(exc)
            return self.send_json({"ok": True, "version": APP_VERSION, "openscad": exe, "openscad_ok": ok, "openscad_version": version, "engine_ok": engine_ok, "engine_error": engine_error})
        if path == "/api/export/profiles":
            return self.send_json({"ok": True, "profiles": EXPORT_PROFILES})
        if path.startswith("/api/render/status/"):
            job_id = path.rsplit("/", 1)[-1]
            with RENDER_JOBS_LOCK:
                job = dict(RENDER_JOBS.get(job_id, {}))
            if not job:
                return self.send_json({"error": "Nie znaleziono zadania renderowania"}, 404)
            for internal in ("process", "cancel_event", "thread"):
                job.pop(internal, None)
            job["server_time"] = time.time()
            return self.send_json(job)
        if path == "/api/default-project":
            return self.send_json(DEFAULT_PROJECT)
        if path == "/api/projects":
            items = []
            for p in sorted(PROJECTS.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
                try: data = read_json(p, {})
                except Exception: data = {}
                items.append({"file": p.name, "name": str(data.get("name") or p.stem), "modified": p.stat().st_mtime, "size": p.stat().st_size, "dimensions": [data.get("case_w"), data.get("case_l"), data.get("case_h")]})
            return self.send_json({"projects": items})
        if path == "/api/templates":
            items = []
            for p in sorted(TEMPLATES.glob("*.json")):
                try: data = read_json(p, {})
                except Exception: data = {}
                items.append({"file": p.name, "name": str(data.get("name") or p.stem), "dimensions": [data.get("case_w"), data.get("case_l"), data.get("case_h")], "description": str(data.get("description") or data.get("notes") or "")})
            return self.send_json({"templates": items})
        if path.startswith("/api/template/"):
            raw = path.split("/api/template/", 1)[1]
            name = Path(raw).name
            if name != raw or not name.lower().endswith((".json", ".caselab.json")):
                return self.send_json({"error": "Nieprawidłowa nazwa szablonu"}, 400)
            p = TEMPLATES / name
            if not p.exists(): return self.send_json({"error": "Nie znaleziono szablonu"}, 404)
            return self.send_json(read_json(p, {}))
        if path.startswith("/api/project/"):
            raw = path.split("/api/project/", 1)[1]
            name = Path(raw).name
            if name != raw or not name.lower().endswith((".json", ".caselab.json")):
                return self.send_json({"error": "Nieprawidłowa nazwa projektu"}, 400)
            p = PROJECTS / name
            if not p.exists():
                return self.send_json({"error": "Nie znaleziono projektu"}, 404)
            return self.send_json(read_json(p, {}))
        if path.startswith("/downloads/"):
            rel = path.split("/downloads/", 1)[1]
            p = _resolve_inside(OUTPUT, rel)
            if p is None or p == OUTPUT.resolve() or not p.is_file():
                return self.send_error(404)
            ctype = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
            data = p.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Disposition", _content_disposition(p.name))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        return super().do_GET()

    def do_POST(self):
        if not self._request_allowed(mutating=True):
            return
        path = urlparse(self.path).path
        try:
            body = self.read_body_json()
            if not isinstance(body, dict):
                raise ValueError("Żądanie musi być obiektem JSON.")
            if path == "/api/desktop/arrow":
                payload = write_desktop_arrow_command(body)
                return self.send_json({"ok": True, **payload}, 200)
            if path == "/api/command":
                try:
                    validate_command_payload(str(body.get("command") or ""), body.get("payload") or {})
                except (ValueError, TypeError, KeyError) as exc:
                    return self.send_json({"ok": False, "error_type": "validation_error", "error": str(exc)}, 400)
                try:
                    return self.send_json(get_command_gateway().execute(body), 200)
                except DimensionValidationError as exc:
                    return self.send_json({"ok": False, "error_type": "validation_error", "error": str(exc), "details": "parameter_contract"}, 400)
                except PlacementCollisionError as exc:
                    return self.send_json({"ok": False, "error_type": "placement_collision", "error": str(exc), "details": "placement_engine"}, 409)
                except (KeyboardInterrupt, SystemExit):
                    raise
                except BaseException as exc:
                    return self.send_json({"ok": False, "error_type": "execution_error", "error": str(exc) or exc.__class__.__name__}, 500)
            if path in {"/api/export/complete-stl", "/api/export/png-viewset", "/api/export/package"}:
                project = prepare_full_project(body.get("project", body))
                # R9.11B (M5): eksport pakietu uruchamia OpenSCAD, więc zajmuje
                # ten sam slot co render STL — dwa procesy naraz nie startują.
                kind = path.rsplit("/", 1)[-1]
                try:
                    job_id = reserve_render(project, f"export:{kind}", False)
                except RuntimeError as exc:
                    return self.send_json({"ok": False, "error": str(exc)}, 409)
                _job_update(job_id, status="running", stage=f"Eksport pakietu: {kind}")
                try:
                    result = WebArtifactExportRunner().execute_artifact_request(
                        path, project, str(body.get("profile") or "FULL_PACKAGE")
                    )
                except BaseException as exc:
                    _job_update(job_id, status="error", stage="Błąd eksportu pakietu",
                                error=str(exc) or exc.__class__.__name__)
                    raise
                _job_update(job_id, status="done", stage="Gotowe")
                return self.send_json({"ok": True, **_artifact_public_result(result)})
            project = body.get("project", body)
            if path in {"/api/save", "/api/scad", "/api/render/start", "/api/stl"}:
                project = prepare_full_project(project)
            if path == "/api/core":
                return self.send_json(get_shared_core_api().dispatch(body))
            if path == "/api/openscad/select":
                selected = choose_openscad_file()
                if not selected:
                    return self.send_json({"ok": False, "cancelled": True, "error": "Nie wybrano pliku OpenSCAD"}, 400)
                selected_path = Path(selected).resolve()
                if selected_path.name.lower() != "openscad.exe":
                    return self.send_json({"error": "Wybierz plik openscad.exe"}, 400)
                ok, version = test_openscad(str(selected_path))
                if not ok:
                    return self.send_json({"error": "Wybrany plik nie uruchamia się poprawnie", "details": version}, 400)
                cfg = read_json(WEB_CONFIG, {})
                cfg["openscad_path"] = str(selected_path)
                save_web_config(cfg)
                return self.send_json({"ok": True, "openscad": str(selected_path), "version": version})
            if path == "/api/openscad/test":
                exe = find_openscad()
                if not exe:
                    return self.send_json({"error": "Nie wskazano openscad.exe"}, 400)
                ok, version = test_openscad(exe)
                return self.send_json({"ok": ok, "openscad": exe, "version": version}, 200 if ok else 400)
            if path == "/api/save":
                name = safe_name(str(project.get("name", "projekt")), ".caselab.json")
                project.setdefault("_type", "CaseLab3D_project")
                project["_app_version"] = APP_VERSION
                get_project_controller().save_project_dict(project, PROJECTS / name)
                return self.send_json({"ok": True, "filename": name})
            if path == "/api/scad":
                name = safe_name(str(project.get("name", "projekt")), ".scad")
                scad = OUTPUT / name
                scad.write_text(generate_scad_via_core(project, str(body.get("part", "assembly")), bool(body.get("fast_preview", False))), encoding="utf-8")
                return self.send_json({"ok": True, "filename": name, "url": f"/downloads/{quote(name)}"})
            if path == "/api/render/start":
                exe = find_openscad()
                if not exe:
                    return self.send_json({"error": "Nie znaleziono OpenSCAD. Wskaż openscad.exe."}, 400)
                part = str(body.get("part", "body"))
                allowed = {"body", "lid", "assembly", "panel_front", "panel_back", "battery_cover", "display_clamp", "half_upper", "tilting_display_panel", "tilting_display_retainer", "tilting_display_pin", "tilting_display_set"}
                if part not in allowed:
                    part = "body"
                fast_preview = bool(body.get("fast_preview", True))
                try:
                    job_id = reserve_render(project, part, fast_preview)
                except RuntimeError as exc:
                    return self.send_json({"error": str(exc)}, 409)
                thread = threading.Thread(target=_render_worker, args=(job_id, project, part, fast_preview), daemon=True)
                _job_update(job_id, thread=thread)
                thread.start()
                return self.send_json({"ok": True, "job_id": job_id, "part": part})
            if path == "/api/render/cancel":
                job_id = str(body.get("job_id", ""))
                with RENDER_JOBS_LOCK:
                    job = RENDER_JOBS.get(job_id)
                    if not job:
                        return self.send_json({"error": "Nie znaleziono zadania"}, 404)
                    job["cancel_requested"] = True
                    job["cancel_event"].set()
                return self.send_json({"ok": True})
            if path == "/api/stl":
                part = str(body.get("part", "assembly"))
                if part not in {"body", "lid", "assembly", "panel_front", "panel_back", "battery_cover", "display_clamp", "half_upper", "tilting_display_panel", "tilting_display_retainer", "tilting_display_pin", "tilting_display_set"}:
                    raise ValueError("Nieznana część do eksportu.")
                fast_preview = bool(body.get("fast_preview", False))
                try:
                    job_id = reserve_render(project, part, fast_preview)
                except RuntimeError as exc:
                    return self.send_json({"error": str(exc)}, 409)
                _render_worker(job_id, project, part, fast_preview)
                with RENDER_JOBS_LOCK:
                    result = {k: v for k, v in RENDER_JOBS[job_id].items()
                              if k not in {"cancel_event", "thread"}}
                result["ok"] = result["status"] == "done"
                return self.send_json(result, 200 if result["ok"] else 500)
            return self.send_json({"error": "Nieznany endpoint"}, 404)
        except (ValueError, ProjectRepositoryError) as exc:
            return self.send_json({"error": str(exc)}, 400)
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as exc:
            details = traceback.format_exc()
            print("[WEB][ERROR]", details)
            try:
                return self.send_json({"error": str(exc) or exc.__class__.__name__, "details": details[-6000:]}, 500)
            except (BrokenPipeError, ConnectionResetError):
                return


class CaseLabHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows SO_REUSEADDR może pozwolić na współdzielenie portu z innym procesem.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def create_local_server(preferred_port=PORT):
    """Z136: bind rezerwuje port; port 0 zleca systemowi wybór wolnego portu."""
    if not 0 <= preferred_port <= 65535:
        raise ValueError("CASELAB_WEB_PORT musi być w zakresie 0–65535.")
    candidates = list(range(preferred_port, min(preferred_port + 10, 65536))) if preferred_port else []
    candidates.append(0)
    for candidate in candidates:
        try:
            return CaseLabHTTPServer((HOST, candidate), Handler)
        except OSError as exc:
            if candidate == 0:
                raise RuntimeError(
                    f"Nie można uruchomić lokalnego serwera nawet na porcie wybranym przez system: {exc}"
                ) from exc
            print(f"[WEB] Port {candidate} niedostępny: {exc}")



def _configure_swallowed_exception_log() -> None:
    """R9.11D: przy CASELAB_DIAGNOSTIC=1 zapisuj wyjątki pomijane przez moduły."""
    if os.environ.get("CASELAB_DIAGNOSTIC", "").strip() not in {"1", "true", "TAK", "tak"}:
        return
    import logging

    try:
        handler = logging.FileHandler(DATA_ROOT / "CaseLab3D_WEB_POMINIETE_WYJATKI.log", encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(name)s:%(lineno)d %(message)s"))
    logger = logging.getLogger("caselab.swallowed")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    logger.propagate = False


def main():
    _configure_swallowed_exception_log()
    os.chdir(WEB)
    try:
        load_desktop_engine()
        print("[WEB] Pełny silnik CaseLab: OK")
    except BaseException as exc:
        print("[WEB] Pełny silnik CaseLab: BŁĄD:", exc)
    server = create_local_server()
    port = server.server_address[1]
    url = f"http://{HOST}:{port}/?build={APP_VERSION}"
    print("=" * 64)
    print(console_safe_text(f"CaseLab 3D Web Local {APP_VERSION_LABEL}"))
    print("Adres:", url)
    if port != PORT:
        print(f"Wybrano wolny port {port}. Uzyj adresu podanego powyzej.")
    print("Zatrzymanie: Ctrl+C")
    print("=" * 64)
    if os.environ.get("CASELAB_WEB_NO_BROWSER", "").strip().lower() not in {"1", "true", "yes", "on"}:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        shutdown_renders()


if __name__ == "__main__":
    main()

