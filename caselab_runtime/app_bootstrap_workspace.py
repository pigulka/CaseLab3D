"""FIX278W1540 MEGA: bootstrap aplikacji i kompozycja głównej przestrzeni roboczej."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_core.io_port import application_io as io_fs
import sys
import time
from pathlib import Path
from types import SimpleNamespace  # R9.10B: most strzałek Mini3D -> TFT

from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_core.async_exporter import AsyncExporter
from caselab_core.event_bus import EventBus
from caselab_core.facade import ProjectCoreFacade
from caselab_core.preset_plugin_manager import PresetPluginManager
from caselab_core.preview_cache import PreviewCache
from caselab_core.preview_scheduler import PreviewScheduler
from caselab_core.project_controller import ProjectController
from caselab_core.scad_service import ScadService
from caselab_core.shared_api import SharedCoreAPI
from caselab_core.validation_services import AssemblyValidationService, GeometryValidationService, ProjectValidationService
from caselab_geometry.hole_shapes import ALL_HOLE_SHAPES
from caselab_runtime.ui_bridge import ui_symbol as _r911_ui_symbol
LazyTabRegistry = _r911_ui_symbol("caselab_ui.lazy_tabs", "LazyTabRegistry")
ProjectEventBridge = _r911_ui_symbol("caselab_ui.project_event_bridge", "ProjectEventBridge")
ResponsiveLayoutManager = _r911_ui_symbol("caselab_ui.responsive_layout", "ResponsiveLayoutManager")
ThemeManager = _r911_ui_symbol("caselab_ui.theme_manager", "ThemeManager")
from caselab_runtime.ui_bridge import tk, ttk
from caselab_runtime.app_port import app_symbols
(
    APP_VERSION,
    CUSTOM_PRESETS_PATH,
    DEFAULT_OUTPUT_DIR,
    HOLE_PRESETS,
    Image,
    ImageTk,
    PIL_AVAILABLE,
    PRESET_REJECTED_REPORT_PATH,
    PRESET_USER_PLUGIN_DIR,
    SimpleTabNotebook,
    generate_rectangular_scad,
    generate_round_scad,
    parse_float,
    positive_number,
) = app_symbols(
    __name__,
    "APP_VERSION",
    "CUSTOM_PRESETS_PATH",
    "DEFAULT_OUTPUT_DIR",
    "HOLE_PRESETS",
    "Image",
    "ImageTk",
    "PIL_AVAILABLE",
    "PRESET_REJECTED_REPORT_PATH",
    "PRESET_USER_PLUGIN_DIR",
    "SimpleTabNotebook",
    "generate_rectangular_scad",
    "generate_round_scad",
    "parse_float",
    "positive_number",
)
TkPreviewEventLoopAdapter = _runtime_ui_symbol("caselab_ui.preview_event_loop_adapter", "TkPreviewEventLoopAdapter")
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
TkAsyncExportEventLoopAdapter = _runtime_ui_symbol("caselab_ui.async_export_event_loop_adapter", "TkAsyncExportEventLoopAdapter")
from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
ReactiveUiBridge = _runtime_ui_symbol("caselab_ui.reactive_bridge", "ReactiveUiBridge")


def _sync_app_globals(app):
    """R9.11C: powiąż symbole zadeklarowane przez app_symbols (bez kopiowania
    całej przestrzeni nazw aplikacji do globals() tego modułu)."""
    from caselab_runtime.app_port import ensure_app_symbols_bound

    ensure_app_symbols_bound(app)


def install_priority_arrow_key_router(app):
    """Instaluje pierwszy bindtag dla strzałek przesuwających zaznaczenie.

    Treeview i część kontrolek ttk mają klasowe bindy strzałek, które mogą
    zwrócić ``break`` zanim zdarzenie dotrze do ``bind_all``. Własny tag jest
    dodawany na początku bindtags każdego aktualnego widgetu. Handler sam
    przepuszcza zdarzenie dla Entry/Spinbox/Combobox/Text.
    """
    self = app
    tag = "CaseLabPriorityArrowRouter"

    def route(event):
        # FIX278W1734I: kliknięcie elementu na Canvas aktywuje jawny cel
        # klawiatury. Automatyczne wczytanie danych do pól nie może wtedy
        # odebrać strzałek zaznaczonemu otworowi. Dopiero rzeczywisty klik
        # użytkownika w pole edycyjne wyłącza przechwytywanie.
        capture = bool(getattr(self, "_preview_arrow_capture_active", False))
        try:
            widget = getattr(event, "widget", None)
            cls = str(widget.winfo_class()) if widget is not None else ""
            if cls in {"Entry", "TEntry", "Spinbox", "TSpinbox", "Text", "Combobox", "TCombobox"} and not capture:
                return None
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        target = getattr(self, "_preview_arrow_capture_selection", None)
        if capture and isinstance(target, dict) and target.get("kind"):
            try:
                self.preview_selected_element = {
                    "kind": target.get("kind"),
                    "data": dict(target.get("data", {}) or {}),
                }
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return self.move_selected_preview_element_by_arrow(event)

    def deactivate_capture_on_real_widget_click(event):
        try:
            widget = getattr(event, "widget", None)
            if widget is getattr(self, "preview_canvas", None):
                return None
            self._preview_arrow_capture_active = False
            self._preview_arrow_capture_selection = None
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    # Ten bind działa przed klasowymi bindami kontrolek. Klik w dowolny
    # widżet poza głównym Canvas oznacza świadome przejście do edycji UI.
    self.bind_class(tag, "<ButtonPress-1>", deactivate_capture_on_real_widget_click, add="+")

    for sequence in (
        "<Left>", "<Right>", "<Up>", "<Down>",
        "<Shift-Left>", "<Shift-Right>", "<Shift-Up>", "<Shift-Down>",
        "<Control-Left>", "<Control-Right>", "<Control-Up>", "<Control-Down>",
    ):
        self.bind_class(tag, sequence, route, add="+")

    # FIX278W1740Q: cyfry 0-8 muszą działać także wtedy, gdy po starcie
    # fokus znajduje się na readonly Comboboxie paska Status. TCombobox może
    # zatrzymać zdarzenie w swoim bindzie klasowym, zanim dotrze ono do
    # bind_all. Ten handler działa jako pierwszy bindtag każdego widgetu.
    def route_preview_number(event):
        try:
            state = int(getattr(event, "state", 0) or 0)
            if state & (0x0001 | 0x0004 | 0x0008 | 0x20000):
                return None

            widget = getattr(event, "widget", None)
            widget_class = str(widget.winfo_class()) if widget is not None else ""
            if widget_class in {"Entry", "TEntry", "Spinbox", "TSpinbox", "Text"}:
                return None
            if widget_class in {"Combobox", "TCombobox"}:
                # Edytowalny Combobox nadal przyjmuje cyfry jako tekst.
                # Readonly Combobox (np. Rzut na pasku Status) przepuszcza je
                # do globalnego wyboru rzutu.
                readonly = False
                try:
                    readonly = bool(widget.instate(("readonly",)))
                except Exception:
                    try:
                        readonly = str(widget.cget("state")).strip().lower() == "readonly"
                    except Exception:
                        readonly = False
                if not readonly:
                    return None

            keysym = str(getattr(event, "keysym", "") or "")
            mapping = {str(number): number for number in range(9)}
            mapping.update({f"KP_{number}": number for number in range(9)})
            number = mapping.get(keysym)
            if number is None:
                return None
            if number == 0:
                self.on_preview_auto_requested(event)
            else:
                self.select_single_preview_surface_by_number(number, event)
            return "break"
        except Exception as exc:
            try:
                self.log_exception("priority_preview_number_shortcut", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    for number in range(9):
        self.bind_class(tag, f"<KeyPress-{number}>", route_preview_number, add="+")
        self.bind_class(tag, f"<KeyPress-KP_{number}>", route_preview_number, add="+")

    def attach(widget):
        try:
            tags = tuple(widget.bindtags())
            if tag not in tags:
                widget.bindtags((tag,) + tags)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            for child in widget.winfo_children():
                attach(child)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    attach(self)
    self._priority_arrow_router_tag = tag





def install_mini3d_arrow_key_bridge(app):
    """Bezpieczny kanał Mini3D -> Desktop dla czterech strzałek.

    Mini3D działa w osobnym procesie Edge, więc jego KeyPress nie musi trafić do
    Tkintera. Viewer zapisuje małą komendę przez lokalny serwer HTTP do runtime,
    a TEN poller odczytuje ją wyłącznie z pętli Tk ``after()``. Nie ma hooków
    systemowych, obcych wątków ani wywołań Tk z callbacku Win32.
    """
    self = app
    try:
        import json
        from caselab_runtime.runtime_paths import web_runtime_dir
        command_path = web_runtime_dir() / "desktop_arrow_command.json"
    except Exception:
        return False

    state = {"sequence": 0, "mtime_ns": -1}
    try:
        if command_path.is_file():
            current = json.loads(command_path.read_text(encoding="utf-8"))
            state["sequence"] = int(current.get("sequence", 0) or 0)
            state["mtime_ns"] = int(command_path.stat().st_mtime_ns)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _moving_tft_enabled():
        try:
            return bool(self._get_preview_interaction_controller()._primary_tft_moving_enabled())
        except Exception:
            return False

    def _display_target():
        capture = getattr(self, "_preview_arrow_capture_selection", None)
        if (bool(getattr(self, "_preview_arrow_capture_active", False))
                and isinstance(capture, dict)
                and str(capture.get("kind", "")).lower() == "display"):
            return str((capture.get("data", {}) or {}).get("target", "tilting_display_flap") or "tilting_display_flap")
        selected = getattr(self, "preview_selected_element", None)
        if isinstance(selected, dict) and str(selected.get("kind", "")).lower() == "display":
            return str((selected.get("data", {}) or {}).get("target", "tilting_display_flap") or "tilting_display_flap")
        if _moving_tft_enabled():
            return "tilting_display_flap"
        return ""

    def _dispatch(payload):
        key = str(payload.get("key", "") or "")
        if key not in {"Left", "Right", "Up", "Down"}:
            return False
        target = _display_target()
        if not target:
            return False
        try:
            controller = self._get_preview_interaction_controller()
            controller._activate_display_arrow_capture(target)
            self.preview_selected_element = {"kind": "display", "data": {"target": target}}
            event_state = (0x0001 if bool(payload.get("shift")) else 0) | (0x0004 if bool(payload.get("ctrl")) else 0)
            result = self.move_selected_preview_element_by_arrow(
                SimpleNamespace(
                    keysym=key,
                    state=event_state,
                    widget=getattr(self, "preview_canvas", None),
                    _caselab_desktop_arrow_command=True,
                    _caselab_forced_display_target=target,
                )
            )
            if result == "break":
                try:
                    self.write_log(f"R9.4B: Mini3D -> TFT {key}, target={target}.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return True
        except Exception as exc:
            try:
                self.log_exception("mini3d_arrow_key_bridge_command", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def _poll():
        if bool(getattr(self, "_closing", False)):
            return
        try:
            if command_path.is_file():
                stat = command_path.stat()
                mtime_ns = int(stat.st_mtime_ns)
                if mtime_ns != state["mtime_ns"]:
                    state["mtime_ns"] = mtime_ns
                    payload = json.loads(command_path.read_text(encoding="utf-8"))
                    sequence = int(payload.get("sequence", 0) or 0)
                    updated_at = float(payload.get("updated_at", 0.0) or 0.0)
                    # Nie odtwarzaj starej komendy po restarcie ani po zawieszeniu.
                    if sequence > state["sequence"]:
                        state["sequence"] = sequence
                        if updated_at <= 0.0 or abs(time.time() - updated_at) <= 2.0:
                            _dispatch(payload)
        except Exception as exc:
            try:
                self.log_exception("mini3d_arrow_key_bridge_poll", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self._desktop_arrow_command_after_id = self.after(35, _poll)
        except Exception:
            self._desktop_arrow_command_after_id = None

    try:
        self._desktop_arrow_command_after_id = self.after(35, _poll)
        self._desktop_arrow_command_poller_installed = True
        try:
            self.write_log("R9.4B: kanał strzałek Mini3D aktywny (runtime command file).")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True
    except Exception:
        self._desktop_arrow_command_poller_installed = False
        return False

def initialize_application(app):
    _sync_app_globals(app)
    self = app
    # A50H5: rzeczywiste czasy bootstrapu trafiają do raportu Mini3D.
    # Sam profiler używa tylko perf_counter i nie zmienia kolejności startu.
    self._startup_bootstrap_t0 = time.perf_counter()
    self._startup_bootstrap_ms = 0.0
    self._startup_ui_build_ms = 0.0
    self._startup_config_load_ms = 0.0
    # R5.4: jeden jawny kontekst eksportu współdzielony przez worker async i
    # kontrolery runtime. Dzięki temu staging/I/O używa dokładnie jednego
    # ExportFileSystemPort, a UI pozostaje za adapterem.
    from caselab_runtime.export_context import ExportExecutionContext
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    TkExportUIBridge = _runtime_ui_symbol("caselab_ui.export_ui_bridge", "TkExportUIBridge")

    self.export_execution_context = ExportExecutionContext.from_host(
        self, ui=TkExportUIBridge()
    )
    self.async_exporter = AsyncExporter(
        TkAsyncExportEventLoopAdapter(self),
        storage=self.export_execution_context.fs,
    )
    self._async_export_windows = {}

    # FIX278W340: centralny scheduler podglądu. Wszystkie dotychczasowe
    # wywołania draw_preview() trafiają do jednej kolejki Tkinter, dzięki
    # czemu seria zmian generuje jeden rzeczywisty render.
    # FIX278W460: cache odcisku wizualnego pomija render, gdy projekt i widok
    # nie zmieniły się od poprzedniego rysowania.
    self.preview_cache = PreviewCache(snapshot_provider=self._preview_cache_snapshot)
    self.preview_scheduler = PreviewScheduler(
        event_loop=TkPreviewEventLoopAdapter(self),
        render_callback=self._draw_preview_now,
        delay_ms=28,
        preview_cache=self.preview_cache,
    )

    # FIX278W440: ScadService wybiera etapowy builder odpowiedni dla geometrii.
    # W fazie przejściowej sprawdzony generate_scad() pozostaje adapterem geometrii,
    # co gwarantuje bajtową zgodność wyników bez regresji modelu.
    self.scad_service = ScadService(
        rectangular_generator=generate_rectangular_scad,
        round_generator=generate_round_scad,
    )

    # FIX278W360: wspólny model wyników i niezależne serwisy walidacji.
    # Istniejące, sprawdzone reguły pozostają backendem adapterów, dlatego
    # etap architektoniczny nie zmienia progów ani geometrii projektu.
    self.project_validation_service = ProjectValidationService()
    self.assembly_validation_service = AssemblyValidationService(
        row_provider=self._assembly_validation_rows,
    )
    self.geometry_validation_service = GeometryValidationService()
    self.last_validation_reports = {}

    self.title("CaseLab Studio")
    self.geometry("1500x900")
    self.minsize(1024, 680)

    self.output_dir = DEFAULT_OUTPUT_DIR
    io_fs.ensure_directory(self.output_dir, exist_ok=True)

    self.app_config = {}
    self._layout_save_after_id = None
    self._restoring_layout = False
    self._print_progress_state = None

    self.openscad_path_var = tk.StringVar(value="")
    self.openscad_runtime_status_var = tk.StringVar(value="OpenSCAD: sprawdzam...")
    self.output_dir_var = tk.StringVar(value=str(DEFAULT_OUTPUT_DIR))
    # FIX171B: ustawienia podglądu PNG generowanego przez OpenSCAD.
    # Są niezależne od geometrii modelu i wpływają tylko na komendę eksportu obrazu.
    self.png_preview_mode_var = tk.StringVar(value="jak tryb eksportu")
    self.png_preview_quality_var = tk.StringVar(value="szybka 800x600")
    # W1745O4: jakość pełnego F6 dla pliku assembly jest niezależna od
    # jakości STL części drukowanych. AUTO obniża tylko podgląd assembly,
    # gdy gęsta tapeta powoduje kosztowne booleany CGAL.
    self.openscad_assembly_f6_quality_var = tk.StringVar(value="AUTO — tapeta 48")
    self.png_preview_open_var = tk.BooleanVar(value=False)
    self.png_preview_viewall_var = tk.BooleanVar(value=True)
    self.png_html_auto_var = tk.BooleanVar(value=False)
    self.last_png_gallery_html_path = None
    self.export_png_selected_var = tk.StringVar(value="")
    self.export_png_info_var = tk.StringVar(value="Brak PNG do podglądu.")
    self.export_png_gallery_status_var = tk.StringVar(value="Galeria PNG: 0/0")
    self.export_png_files = []
    self.export_png_current_path = None
    self.export_png_preview_photo = None
    self.export_png_zoom_var = tk.StringVar(value="Dopasuj")
    self.export_png_zoom_scale = 0.0
    self.export_png_zoom_fit = True
    # FIX238F: stan osadzonego podglądu PNG — przewijanie i przesuwanie po powiększeniu.
    self.export_png_image_id = None
    self.export_png_image_origin = (0, 0)
    self.export_png_render_size = (0, 0)
    self.export_png_resize_after_id = None
    self.main_preview_zoom_factor = 1.0
    self.main_preview_zoom_var = tk.StringVar(value="100%")
    # FIX278W34: dokładny wybór skali podglądu z listy wartości.
    self.main_preview_zoom_preset_var = tk.StringVar(value="100%")
    self.main_preview_pan_x = 0.0
    self.main_preview_pan_y = 0.0
    self.main_preview_pan_start = None
    # FIX278W35: historia kadrów podglądu używana przez Fokus/Wróć.
    self.main_preview_view_history = []
    self.main_preview_view_history_limit = 20
    # FIX278W41: cztery trwałe zakładki kamery podglądu.
    # Każdy slot przechowuje zoom, przesunięcie oraz opcjonalną nazwę użytkownika.
    self.preview_camera_bookmarks = {}
    # FIX278W45: kadry zapisane wewnątrz aktualnego projektu.
    # Są niezależne od globalnych kadrów użytkownika.
    self.project_preview_camera_bookmarks = {}
    self.project_preview_last_view = None
    # FIX278W140: projektowe akceptacje ostrzeżeń potwierdzonych fizycznym wydrukiem.
    self.project_assembly_warning_acceptances = {}
    self.project_release_branch_origin = {}
    # FIX278W170: wiele konfiguracji konstrukcji zapisanych w jednym projekcie.
    self.project_design_variants = {}
    self.active_project_design_variant_id = ""
    # FIX278W230: projektowy rejestr wykonanych wydruków i kontroli jakości.
    # Historia jest częścią pliku .caselab.json i zachowuje odcisk geometrii.
    self.project_print_job_history = []
    # FIX278W241: postęp interaktywnej instrukcji montażu zapisany w projekcie.
    self.project_assembly_instruction_progress = {}
    # FIX278W290: projektowe więzy geometryczne i relacje nadrzędny–podrzędny.
    self.project_constraints = []
    self._constraint_solver_active = False
    self._constraint_last_conflicts = []
    # FIX238F: konfigurowalny sposób przesuwania podglądu.
    # Domyślnie zostaje sprawdzone zachowanie: wciśnięcie rolki myszy.
    self.preview_pan_mode_var = tk.StringVar(value="Rolka")
    # FIX236C: tryb maksymalnego podglądu — zwęża/lepiej chowa panel parametrów.
    self.max_preview_mode_var = tk.IntVar(value=0)
    self.max_preview_toggle_var = tk.StringVar(value="Max podgląd")
    self.side_panel_toggle_var = tk.StringVar(value="Panel boczny")
    self._normal_preview_sash_pos = None
    self.main_preview_projection = tk.StringVar(value="auto")
    # FIX261: techniczny przekrój wnętrza tylko w podglądzie.
    self.section_position_var = tk.DoubleVar(value=0.0)
    self.section_position_text_var = tk.StringVar(value="0.0 mm")
    # FIX264: profil tolerancji drukarki. Sam wybór niczego nie zmienia;
    # wartości są wpisywane do projektu dopiero po użyciu przycisku Zastosuj.
    self.printer_tolerance_profile_var = tk.StringVar(value="Bieżące")
    self.printer_tolerance_status_var = tk.StringVar(value="Tolerancje: bez zmian")
    # FIX265: biblioteka typowych płytek/modułów. Wymiary są presetami
    # startowymi i po zastosowaniu pozostają zwykłymi, edytowalnymi polami.
    self.pcb_component_profile_var = tk.StringVar(value="Własne wymiary")
    self.pcb_component_status_var = tk.StringVar(value="PCB: własne wymiary")
    self.current_project_path = None
    self.current_project_name_var = tk.StringVar(value="brak projektu")
    self.project_title_var = tk.StringVar(value="Nowy")
    # FIX236C: górny pasek statusu — zawsze widoczny skrót stanu projektu i eksportu.
    self.top_status_project_var = tk.StringVar(value="Plik: brak")
    self.top_status_save_var = tk.StringVar(value="Zapis: nowy")
    self.top_status_png_var = tk.StringVar(value="PNG: niewygenerowane")
    self.top_status_preview_var = tk.StringVar(value="Podgląd: brak")
    self.top_status_stl_var = tk.StringVar(value="STL: niewygenerowany")
    self.top_status_openscad_var = tk.StringVar(value="OpenSCAD: sprawdzam…")
    # FIX252U: zawsze widoczny skrót położenia paneli względem dna i wpuszczonej pokrywki.
    self.top_status_panel_lid_var = tk.StringVar(value="Panele: ?")
    self.top_status_context_var = tk.StringVar(value="Kontekst: brak")
    self.top_status_context_hint_var = tk.StringVar(value="Kliknij element na podgladzie albo w tabeli, aby pokazac pasujace narzedzia.")
    # FIX253H: tryb bezpiecznej edycji — potwierdzenie operacji, które mogą przebudować projekt.
    self.safe_edit_mode_var = tk.IntVar(value=1)
    self.tight_case_audit_var = tk.IntVar(value=1)
    self.top_status_hint_var = tk.StringVar(value="Gotowe do pracy")
    # FIX278W892: zgodnościowy alias dla starszych ścieżek eksportu.
    # Jeden wspólny StringVar zapobiega rozjeżdżaniu się komunikatów statusu.
    self.status_var = self.top_status_hint_var
    self.top_status_badges = {}
    self._last_saved_project_hash = None
    self.recent_projects = []
    self.recent_project_selected_var = tk.StringVar(value="")
    self.preview_3d_angle_var = tk.DoubleVar(value=35.0)
    # W500: centralny motyw aplikacji; wartość jest odtwarzana z configu.
    self.theme_var = tk.StringVar(value="light")
    self.theme_manager = ThemeManager(self, initial="light")
    _config_t0 = time.perf_counter()
    try:
        self._startup_set_phase("Wczytywanie konfiguracji…", 28)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.load_app_config()
    self._startup_config_load_ms = (time.perf_counter() - _config_t0) * 1000.0
    self.theme_manager.apply(self.theme_var.get())
    try:
        raw_bookmarks = self.app_config.get("preview_camera_bookmarks", {})
        if isinstance(raw_bookmarks, dict):
            self.preview_camera_bookmarks = dict(raw_bookmarks)
    except Exception:
        self.preview_camera_bookmarks = {}
    self.load_preview_3d_angle()
    self.apply_saved_window_geometry()

    self.entries = {}
    # FIX250X: szybkie wyszukiwanie ustawień w zakładkach lewego panelu.
    self.setting_search_var = tk.StringVar(value="")
    self.setting_search_status_var = tk.StringVar(value="Szukaj ustawień: wpisz nazwę pola")
    self.setting_search_index = []
    self.setting_search_matches = []
    self.setting_search_match_pos = -1
    # FIX238ZU: podpowiedzi pól bez ikon — przypięte do istniejących opisów.
    self._field_tooltip_windows = []
    self._field_tooltip_closers = []
    self._active_field_tooltip = None
    self.vars = {}
    # FIX278W720: ProjectState jest właścicielem kolekcji domenowych.
    # CaseLabApp zachowuje aliasy kompatybilności, ale nie posiada już osobnych list.
    self.project_core = ProjectCoreFacade(HOLE_PRESETS)
    self.project_core.model.bind_legacy(
        holes=[], texts=[], constraints=self.project_constraints, current_path=None
    )
    self.holes = self.project_core.model.holes
    # FIX278W390: magistrala zdarzeń odłącza kontroler i moduły UI.
    # Na tym etapie obserwuje sprawdzone operacje bez zmiany ich mechaniki.
    self.event_bus = EventBus(history_limit=500)
    # FIX278W450: jeden reaktywny adapter odbiera zdarzenia zmian i jako jedyny
    # przekazuje żądania do PreviewScheduler. Callbacki UI nie znają już timera.
    self.reactive_ui = ReactiveUiBridge(self.event_bus, self.preview_scheduler)
    # FIX278W380: ProjectController koordynuje nowy rdzeń i usługi.
    # Dotychczasowe atrybuty pozostają aliasami kompatybilności dla starych modułów.
    self.project_controller = ProjectController(
        core=self.project_core,
        scad_service=self.scad_service,
        project_validation=self.project_validation_service,
        assembly_validation=self.assembly_validation_service,
        geometry_validation=self.geometry_validation_service,
        event_bus=self.event_bus,
    )
    self.hole_controller = self.project_controller.holes
    # FIX278W760: jeden most reaguje na project.model.changed i koaleskuje
    # odświeżenie drzew, podglądu, statusu oraz unieważnienie walidacji.
    self.project_event_bridge = ProjectEventBridge(self.event_bus, self)
    # W420: transakcje atomowe spinają komendy modyfikujące z jednym krokiem Undo.
    self.transaction_manager = self.project_controller.transactions
    # FIX278W400: wspólne API JSON dla desktopu i serwera webowego.
    # Nie zależy od Tkintera; desktop udostępnia mu tylko kontroler rdzenia.
    self.shared_core_api = SharedCoreAPI(self.project_controller, app_version=APP_VERSION)
    self._architecture_event_token = self.event_bus.subscribe(
        "*", self._on_architecture_event, weak=False
    )
    self.text_items = self.project_core.model.texts
    self.project_constraints = self.project_core.model.constraints
    # R9.8C: ProjectController zna adapter desktopowy od początku sesji, dzięki
    # czemu każda późniejsza mutacja domenowa może domknąć więzy przed preview.
    self.project_controller.bind(self)
    self.editing_text_index = None
    self.custom_hole_presets = {}
    self.custom_text_presets = {}
    self.editing_hole_index = None
    self._active_hole_identity = None
    self._suppress_hole_select = False
    self._preview_after_id = None
    self._last_preview_error = ""
    self.preview_hitboxes = []
    self._preview_image_refs = []
    # FIX193: widoczność ścian / pokrywki tylko w podglądzie.
    self.preview_visible_body_var = tk.IntVar(value=1)
    self.preview_visible_lid_var = tk.IntVar(value=1)
    self.preview_visible_front_var = tk.IntVar(value=1)
    self.preview_visible_back_var = tk.IntVar(value=1)
    self.preview_visible_left_var = tk.IntVar(value=1)
    self.preview_visible_right_var = tk.IntVar(value=1)
    # FIX270W: osobna konfiguracja widoku assembly generowanego do OpenSCAD.
    self.scad_preview_layout_var = tk.StringVar(value="Pionowo — jedna nad drugą")
    self.scad_preview_lid_orientation_var = tk.StringVar(value="Montażowa")
    self.scad_preview_style_var = tk.StringVar(value="Techniczny kolorowy")
    self.scad_preview_show_body_var = tk.IntVar(value=1)
    self.scad_preview_show_lid_var = tk.IntVar(value=1)
    self.scad_preview_show_pcb_var = tk.IntVar(value=1)
    self.scad_preview_show_panels_var = tk.IntVar(value=0)
    self.scad_preview_panels_mode_var = tk.StringVar(value="Osadzone w obudowie")
    self.scad_preview_show_display_clamp_var = tk.IntVar(value=1)
    self.scad_preview_show_battery_cover_var = tk.IntVar(value=1)
    # W1746B3J: osobna widoczność przezroczystych wkładek light-pipe.
    self.scad_preview_show_lightpipe_var = tk.IntVar(value=1)
    # FIX270Y: kreator automatycznego doboru bezpiecznej geometrii.
    self.smart_case_profile_var = tk.StringVar(value="ZRÓWNOWAŻONY")
    self.smart_case_mode_var = tk.StringVar(value="SMART CASE")
    self.smart_case_lock_case_w_var = tk.IntVar(value=0)
    self.smart_case_lock_case_l_var = tk.IntVar(value=0)
    self.smart_case_lock_case_h_var = tk.IntVar(value=1)
    self.smart_case_lock_connector_holes_var = tk.IntVar(value=1)
    self.smart_case_plan_var = tk.StringVar(value="Kliknij „Pokaż plan”, aby obliczyć proponowane ustawienia.")
    # FIX196: siatka pomocnicza pod elementy edycyjne w podglądzie.
    self.preview_grid_enabled_var = tk.IntVar(value=1)
    self.preview_grid_step_var = tk.StringVar(value="5")
    self.preview_grid_minor_var = tk.IntVar(value=1)
    # FIX197: mały opis pozycji zaznaczonego obiektu na podglądzie.
    self.preview_position_hud_enabled_var = tk.IntVar(value=0)
    # FIX278W1686/W1689: tryb wymiarowania i niezależne warstwy opisów.
    self.preview_dimension_mode_enabled_var = tk.IntVar(value=1)
    self.preview_dimension_body_enabled_var = tk.IntVar(value=1)
    self.preview_dimension_pcb_enabled_var = tk.IntVar(value=1)
    self.preview_dimension_lid_enabled_var = tk.IntVar(value=1)
    self.preview_dimension_lid_inside_enabled_var = tk.IntVar(value=1)
    self.preview_dimension_panels_enabled_var = tk.IntVar(value=1)
    self.preview_dimension_selected_only_var = tk.IntVar(value=0)
    # FIX278W1742A: edytowalna karta parametrów zaznaczenia jest domyślnie ukryta.
    # Użytkownik może ją włączyć z menu prawego przycisku na podglądzie.
    self.preview_selected_dimension_editor_visible_var = tk.IntVar(value=0)
    # FIX278W1693: stałe, zwijane panele informacji wymiarowych.
    self.preview_body_dimensions_panel_collapsed_var = tk.IntVar(value=0)
    self.preview_pcb_clearances_panel_collapsed_var = tk.IntVar(value=0)
    self.preview_fixed_dimension_panel_data = {}
    # FIX238F: opis współrzędnych zaznaczonego obiektu można przesuwać myszą.
    # Offset jest liczony w pikselach względem domyślnego położenia HUD w lewym dolnym rogu.
    self.preview_position_hud_offset = {"dx": 0.0, "dy": 0.0}
    self.preview_position_hud_hitbox = None
    self.preview_drag_original_position_hud_offset = None
    # FIX199: prowadnice X/Y zaznaczonego elementu na głównym rzucie.
    self.preview_selected_guides_enabled_var = tk.IntVar(value=1)
    # FIX278W1700: niezależne warstwy wyglądu zaznaczenia i hover.
    self.preview_selection_hover_enabled_var = tk.IntVar(value=1)
    self.preview_selection_outline_enabled_var = tk.IntVar(value=1)
    self.preview_selection_corners_enabled_var = tk.IntVar(value=1)
    self.preview_selection_label_enabled_var = tk.IntVar(value=1)
    self.preview_hover_hitbox = None
    # FIX238F: jedna ramka informacji prowadnic może być przesuwana myszą.
    self.preview_guide_info_box_offset = {"dx": 0.0, "dy": 0.0}
    self.preview_guide_info_box_hitbox = None
    self.preview_drag_original_guide_info_box_offset = None
    # FIX253R: ramka BODY / miejsce na elektronikę może być przesuwana i zwijana.
    self.body_space_overlay_visible_var = tk.IntVar(value=1)
    self.body_space_overlay_collapsed_var = tk.IntVar(value=0)
    self.body_space_overlay_offset = {"dx": 0.0, "dy": 0.0}
    self.body_space_overlay_hitbox = None
    self.body_space_overlay_toggle_hitbox = None
    self.preview_drag_original_body_space_overlay_offset = None
    # FIX278W31: wspólna blokada zabezpiecza ruchome ramki przed przypadkowym
    # przeciągnięciem lub resetem dwuklikiem podczas edycji modelu.
    self.preview_floating_overlays_locked_var = tk.IntVar(value=0)
    # FIX278W31: ruchome ramki mogą magnetycznie wyrównywać się do krawędzi podglądu.
    self.preview_floating_overlays_edge_snap_var = tk.IntVar(value=1)
    # FIX200B: długi opis podglądu można pokazać/ukryć przyciskiem "?".
    self.preview_info_visible_var = tk.IntVar(value=0)
    self.preview_info_toggle_var = tk.StringVar(value="?")
    self.preview_legend_visible_var = tk.IntVar(value=1)
    # FIX278W1697: osobna widoczność legendy tylko w wielorzutowym widoku AUTO.
    self.preview_auto_legend_visible_var = tk.IntVar(value=1)
    # FIX278W18: legenda może zostać zwinięta do samego nagłówka.
    # Widoczność i zwinięcie są niezależne, dzięki czemu menu „Więcej…”
    # nadal może całkowicie ukryć legendę.
    self.preview_legend_collapsed_var = tk.IntVar(value=0)
    # FIX278W26: legenda pozostaje nieruchoma w prawym dolnym rogu.
    # Nagłówek służy wyłącznie do zwijania i rozwijania.
    self.workspace_focus_mode_var = tk.IntVar(value=0)
    self.workspace_focus_mode_toggle_var = tk.StringVar(value="Więcej miejsca")
    # FIX249H: paski narzędzi można zwijać prawym przyciskiem Ukryj/Pokaż.
    self.top_tools_visible_var = tk.IntVar(value=1)
    self.top_tools_toggle_var = tk.StringVar(value="Ukryj")
    # FIX236C/FIX249H: całą sekcję Sterowanie podglądem można zwinąć, żeby powiększyć obszar rysunku.
    self.preview_controls_visible_var = tk.IntVar(value=1)
    self.preview_controls_toggle_var = tk.StringVar(value="Ukryj")
    # FIX198/FIX249H: pasek szybkiej edycji aktualnie zaznaczonego elementu.
    self.preview_selected_toolbar_visible_var = tk.IntVar(value=1)
    self.preview_selected_toolbar_toggle_var = tk.StringVar(value="Ukryj")
    self.preview_selected_toolbar_var = tk.StringVar(value="Zaznaczone: brak")
    self.preview_selected_toolbar_buttons = {}
    # FIX278W: niezależne zwijanie dwóch stałych pasków nad płótnem.
    self.preview_quick_actions_collapsed_var = tk.IntVar(value=0)
    self.preview_properties_collapsed_var = tk.IntVar(value=0)
    self.preview_quick_actions_toggle_var = tk.StringVar(value="Zwiń")
    self.preview_properties_toggle_var = tk.StringVar(value="Zwiń")
    # FIX236C: dwa osobne narzędzia pomiarowe:
    # Liniał = pomiar istniejącej linii, A-B = pomiar dwóch wskazanych punktów.
    self.preview_ruler_active_var = tk.IntVar(value=0)
    # FIX238F: tryb ML. 0 = pojedynczy pomiar, 1 = wiele pomiarów zostaje na ekranie.
    self.preview_ruler_multi_var = tk.IntVar(value=0)
    self.preview_ruler_mode = "off"  # "off", "line", "points"
    self.preview_ruler_status_var = tk.StringVar(value="Pomiar: wyłączony")
    self.preview_ruler_points = []
    self.preview_ruler_measurements = []
    self.preview_ruler_scale = 1.0
    self.preview_ruler_origin = (0.0, 0.0)
    self.preview_ruler_snap_tolerance = 10.0
    self.preview_ruler_last_mode = "points"
    # FIX194: blokady edycyjne z prawego menu — dotyczą przeciągania w podglądzie.
    self.preview_locked_body_var = tk.IntVar(value=0)
    self.preview_locked_lid_var = tk.IntVar(value=0)
    self.preview_locked_front_var = tk.IntVar(value=0)
    self.preview_locked_back_var = tk.IntVar(value=0)
    self.preview_locked_left_var = tk.IntVar(value=0)
    self.preview_locked_right_var = tk.IntVar(value=0)
    self.preview_locked_panels = set()
    self.preview_locked_pcb_clips = set()
    # FIX278W1742G: niezależne blokady ruchomych elementów LID/display.
    # Kluczami są targety hitboxów, np. lid_display_frame, lid_display_bezel,
    # lid_display_posts oraz indywidualne słupki/otwory LID.
    self.preview_locked_display_targets = set()
    self.preview_selected_element = None
    self.preview_object_info_window = None
    self.preview_object_info_text = None
    self.preview_object_info_title_var = None
    self.preview_object_info_after_id = None
    self.preview_multi_selection = []
    # FIX273D: trwały tryb zaznaczania wielu elementów. Nie wymaga Ctrl/Shift
    # i omija różnice raportowania klawiszy przez Windows/Tk.
    self.preview_multi_select_mode_var = tk.IntVar(value=0)
    # FIX273B: niezależne śledzenie modyfikatorów klawiatury. Na części
    # konfiguracji Windows/Tk event.state kliknięcia myszy nie zawiera Ctrl/Shift.
    self.preview_ctrl_key_down = False
    self.preview_shift_key_down = False
    self.preview_space_key_down = False
    self.preview_press_hitbox = None
    self.preview_drag_start = None
    drag_undo_snapshot = getattr(self, "preview_drag_undo_snapshot", None)
    self.preview_drag_original_hole = None
    self.preview_drag_original_hole_group = []
    self.preview_drag_original_panel = None
    self.preview_drag_original_text = None
    self.preview_drag_original_post = None
    self.preview_drag_original_pcb_board = None
    self.preview_drag_original_pcb_clip = None
    self.preview_drag_original_multi_selection = None
    self.preview_drag_group_active = False
    self.preview_drag_group_last_dx = 0.0
    self.preview_drag_group_last_dy = 0.0
    self.preview_drag_original_view_offsets = None
    self.preview_drag_original_panel_holes = []
    self.preview_drag_original_panel_texts = []
    self.preview_drag_panel_moved_holes_count = 0
    self.preview_drag_panel_moved_holes_names = []
    self.preview_drag_panel_moved_texts_count = 0
    self.preview_drag_panel_moved_texts_names = []
    self.preview_drag_active = False
    # FIX278W1740U: niezależny limiter klatek dla przeciągania otworów.
    self._hole_drag_live_after_id = None
    self._hole_drag_live_last_render = 0.0
    # FIX278W1743A: wspólny stan interakcji geometrycznej. Podczas ruchu
    # Canvas 2D działa normalnie, ale Mini3D nie serializuje projektu i nie
    # może uruchomić ani kontynuować dokładnego OpenSCAD.
    self._preview_geometry_drag_in_progress = False
    self._mini3d_drag_dirty_marked = False
    self._mini3d_exact_dirty = True
    self._mini3d_exact_dirty_reason = "startup"
    self._mini3d_exact_dirty_at = 0.0
    # W513: stan throttlingu podglądu panelu podczas przeciągania.
    self._panel_drag_live_after_id = None
    self._panel_drag_live_last_render = 0.0
    # FIX238ZQ: Snap/Siatka/Rzut przeniesione na górny pasek, więc zmienne muszą istnieć przed budową paska statusu.
    self.preview_snap_enabled = tk.IntVar(value=1)
    self.preview_snap_step = tk.StringVar(value="1")
    self.preview_panel_lock_enabled = tk.IntVar(value=0)
    # FIX249F: przełączniki Lid/Osie/rant/mont./zatrz./górna także są na górnym pasku,
    # więc muszą istnieć przed budową UI, a nie dopiero w panelu podglądu.
    self.show_axes = tk.IntVar(value=1)
    self.preview_3d_enabled = tk.IntVar(value=0)
    self.show_lid_rim_preview = tk.IntVar(value=1)
    self.show_lid_mount_preview = tk.IntVar(value=1)
    self.show_lid_snap_preview = tk.IntVar(value=1)
    self.show_lid_edge_preview = tk.IntVar(value=0)
    # FIX239H: przełącznik SPÓD jest używany w stałym górnym pasku,
    # więc musi istnieć przed self._build_ui(). W FIX239G był tworzony
    # dopiero w _build_preview_panel(), co powodowało błąd startu.
    self.show_body_bottom_preview = tk.IntVar(value=0)
    # FIX239Q: przełącznik LID od środka jest używany także w stałym pasku
    # i musi istnieć przed budową UI. Wcześniej był tworzony dopiero
    # w _build_preview_panel(), co utrudniało spójne sterowanie widokiem.
    self.show_lid_inside_preview = tk.IntVar(value=0)
    self.preview_lid_inside_dimensions_enabled_var = tk.IntVar(value=1)
    self.undo_stack = []
    self.redo_stack = []
    self.undo_limit = 80
    self._applying_undo_redo = False
    # FIX238T: historia cofania dla zmian wpisywanych w pola parametrów.
    # Snapshot jest pobierany przy wejściu do pola i zapisywany dopiero po
    # zakończeniu edycji, dzięki czemu jedna operacja wpisywania = jeden krok Cofnij.
    self._param_undo_bound_widgets = set()
    self._param_option_undo_bound_widgets = set()
    self._param_undo_snapshots = {}
    # FIX238T: niezależna historia wartości pól parametrów.
    # To jest fallback dla pól takich jak Z kieszeni, które potrafią ominąć snapshot projektu.
    self.param_value_undo_stack = []
    self.param_value_redo_stack = []
    self.param_value_undo_limit = 120
    # FIX238ZC: czytelny status historii Cofnij/Ponów na stałym pasku.
    self.undo_status_var = tk.StringVar(value="Cofnij: pusto | Ponów: pusto")
    # FIX238ZC: przyciski Cofnij/Ponów są automatycznie włączane/wyłączane
    # zależnie od tego, czy historia zawiera dostępne kroki.
    self.undo_buttons = []
    self.redo_buttons = []
    self.preview_drag_undo_snapshot = None
    # FIX272H: ochrona projektu przed przypadkowymi zmianami.
    # Stan blokady jest zapisywany razem z projektem i przywracany po otwarciu.
    self.project_edit_locked_var = tk.IntVar(value=0)
    self.project_edit_lock_label_var = tk.StringVar(value="Zablokuj")
    self._project_lock_widget_states = {}
    self._sensitive_change_confirmation_active = False
    # FIX278W510: deklaratywne pluginy presetów USER z katalogu presets/user.
    # Pliki JSON są walidowane i nie mogą wykonywać kodu Python.
    self.preset_plugin_manager = PresetPluginManager(PRESET_USER_PLUGIN_DIR, allowed_shapes=ALL_HOLE_SHAPES)
    self.preset_plugin_issues = []
    # FIX278W804: W800 przeniósł callbacki sprzętowe do modułu UI.
    # Zainstaluj je przed pierwszym wywołaniem load_custom_hole_presets().
    from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
    configure_hardware_tab_dependencies = _runtime_ui_symbol("caselab_ui.tabs.hardware_tabs", "configure_hardware_tab_dependencies")
    install_hardware_tab_methods = _runtime_ui_symbol("caselab_ui.tabs.hardware_tabs", "install_hardware_tab_methods")
    configure_hardware_tab_dependencies(
        custom_presets_path=CUSTOM_PRESETS_PATH,
        preset_user_plugin_dir=PRESET_USER_PLUGIN_DIR,
        preset_rejected_report_path=PRESET_REJECTED_REPORT_PATH,
        all_hole_shapes=ALL_HOLE_SHAPES,
        hole_presets=HOLE_PRESETS,
        pil_available=PIL_AVAILABLE,
        image_module=Image,
        image_tk_module=ImageTk,
        parse_float_func=parse_float,
        positive_number_func=positive_number,
    )
    install_hardware_tab_methods(type(self))
    self.load_custom_hole_presets()
    self.load_custom_text_presets()
    self.apply_saved_preview_ui_config()

    _ui_t0 = time.perf_counter()
    try:
        self._startup_set_phase("Budowanie paneli i narzędzi…", 46)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self._build_ui()
    self._startup_ui_build_ms = (time.perf_counter() - _ui_t0) * 1000.0
    try:
        self._startup_set_phase("Stabilizacja układu…", 74)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # FIX278W1734I: priorytetowy router strzałek jest instalowany po zbudowaniu
    # całego głównego UI. Jego bindtag działa przed klasowymi bindami Treeview,
    # które wcześniej potrafiły zatrzymać zdarzenie zanim dotarło do bind_all.
    self.install_priority_arrow_key_router()
    # R9.4B: jedna architektura ruchu klawiaturą. Sketch przechodzi przez
    # priority-router Tk, a osadzony Mini3D przez lokalny command bridge. Obie
    # ścieżki kończą w move_selected_preview_element_by_arrow().
    install_mini3d_arrow_key_bridge(self)
    try:
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        install_main_menu = _runtime_ui_symbol("caselab_ui.main_menu", "install_main_menu")
        install_main_menu(self)
    except Exception as exc:
        try:
            self.write_log(f"UWAGA: nie udało się zbudować menu głównego: {exc}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # W500: koloruj także widgety utworzone podczas budowy UI.
    self.theme_manager.apply(self.theme_var.get())
    self.update_undo_status_bar()
    self._set_defaults()
    # Z104: migawka domyślnych wartości pól projektu. Jest pobierana dokładnie
    # raz po zbudowaniu UI i służy tylko do wypełniania kluczy brakujących
    # w starszych plikach. Dzięki temu otwarcie projektu B po projekcie A nie
    # dziedziczy parametrów, których B nigdy nie zapisywał.
    try:
        self._project_default_entry_values = {
            str(key): widget.get()
            for key, widget in self.entries.items()
            if widget is not None and hasattr(widget, "get")
        }
    except Exception:
        self._project_default_entry_values = {}
    self._bind_live_preview()
    # FIX278W1740Y: jeden pełny przebieg po zbudowanym interfejsie wystarcza.
    # Historyczne powtórzenia po 1200 i 2500 ms skanowały całe drzewo widżetów
    # bez potrzeby. Zakładki budowane leniwie nadal otrzymują bindy przez
    # LazyTabRegistry._run_post_build_hooks().
    self.after(300, self.bind_parameter_undo_controls)
    self.protocol("WM_DELETE_WINDOW", self.on_close)
    self.bind("<Configure>", self.schedule_layout_save, add="+")
    self.bind("<Map>", self.schedule_layout_save, add="+")
    self.bind("<Unmap>", lambda event: self.save_window_layout() if getattr(event, "widget", None) is self else None, add="+")
    self.bind_all("<Control-z>", self.undo_project_change)
    self.bind_all("<Control-Z>", self.undo_project_change)
    self.bind_all("<Control-y>", self.redo_project_change)
    self.bind_all("<Control-Y>", self.redo_project_change)
    # FIX253A: standardowe ponawianie także przez Ctrl+Shift+Z.
    self.bind_all("<Control-Shift-Z>", self.redo_project_change)
    self.bind_all("<Control-Shift-z>", self.redo_project_change)
    self.bind_all("<Control-Shift-KeyPress-Z>", self.redo_project_change)
    self.bind_all("<Control-Shift-KeyPress-z>", self.redo_project_change)
    # FIX272R: kopiowanie, wklejanie i duplikowanie grupy otworów/napisów.
    self.edit_elements_clipboard = []
    self.bind_all("<Control-c>", self.copy_selected_edit_elements_shortcut)
    self.bind_all("<Control-C>", self.copy_selected_edit_elements_shortcut)
    self.bind_all("<Control-v>", self.paste_edit_elements_shortcut)
    self.bind_all("<Control-V>", self.paste_edit_elements_shortcut)
    self.bind_all("<Control-d>", self.duplicate_selected_edit_elements_shortcut)
    self.bind_all("<Control-D>", self.duplicate_selected_edit_elements_shortcut)
    self.bind_all("<Alt-r>", lambda e: self.rotate_selected_compound_group_90(True, e))
    self.bind_all("<Alt-R>", lambda e: self.rotate_selected_compound_group_90(False, e))
    self.bind_all("<Alt-x>", lambda e: self.mirror_selected_compound_group(0, e))
    self.bind_all("<Alt-y>", lambda e: self.mirror_selected_compound_group(1, e))
    # FIX278W1740B: skróty rzutów 0-8 działają w całym głównym oknie od startu.
    # Nie przechwytujemy cyfr wpisywanych do pól edycyjnych ani kombinacji
    # z Ctrl/Alt/Shift, więc Ctrl+0 i zwykła edycja liczb pozostają bez zmian.
    def _route_preview_number_shortcut(event):
        try:
            state = int(getattr(event, "state", 0) or 0)
            if state & (0x0001 | 0x0004 | 0x0008 | 0x20000):
                return None
            widget = getattr(event, "widget", None)
            widget_class = str(widget.winfo_class()) if widget is not None else ""
            if widget_class in {"Entry", "TEntry", "Spinbox", "TSpinbox", "Text"}:
                return None
            if widget_class in {"Combobox", "TCombobox"}:
                try:
                    if not bool(widget.instate(("readonly",))):
                        return None
                except Exception:
                    try:
                        if str(widget.cget("state")).strip().lower() != "readonly":
                            return None
                    except Exception:
                        return None
            keysym = str(getattr(event, "keysym", "") or "")
            mapping = {str(number): number for number in range(9)}
            mapping.update({f"KP_{number}": number for number in range(9)})
            number = mapping.get(keysym)
            if number is None:
                return None
            if number == 0:
                self.on_preview_auto_requested(event)
            else:
                self.select_single_preview_surface_by_number(number, event)
            return "break"
        except Exception as exc:
            try:
                self.log_exception("route_preview_number_shortcut", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return None

    for _preview_number in range(9):
        self.bind_all(f"<KeyPress-{_preview_number}>", _route_preview_number_shortcut, add="+")
        self.bind_all(f"<KeyPress-KP_{_preview_number}>", _route_preview_number_shortcut, add="+")

    # FIX278W1740Q: po starcie ustaw fokus na Canvas podglądu, jeśli żaden
    # edytowalny widget Tk nie został już świadomie wybrany. Dzięki temu 0-8
    # działa od pierwszego naciśnięcia, bez wcześniejszego używania TAB.
    def _restore_initial_preview_keyboard_focus():
        try:
            focused = self.focus_get()
            if focused is not None:
                cls = str(focused.winfo_class())
                if cls in {"Entry", "TEntry", "Spinbox", "TSpinbox", "Text"}:
                    return
                if cls in {"Combobox", "TCombobox"}:
                    try:
                        if not bool(focused.instate(("readonly",))):
                            return
                    except Exception:
                        return
            canvas = getattr(self, "preview_canvas", None)
            if canvas is not None and bool(canvas.winfo_exists()):
                canvas.focus_set()
            else:
                self.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    self.after(180, _restore_initial_preview_keyboard_focus)
    self.after(950, _restore_initial_preview_keyboard_focus)
    # FIX278W38: edytowalne skróty kamery i presetów są podpinane centralnie
    # po wczytaniu konfiguracji. Standardowe Ctrl+C/V/Z pozostają chronione.
    self.apply_custom_shortcut_bindings()
    # FIX278W34: standardowe skróty krokowego zoomu pozostają stałe.
    self.bind_all("<Control-plus>", self.zoom_main_preview_keyboard_in)
    self.bind_all("<Control-KP_Add>", self.zoom_main_preview_keyboard_in)
    self.bind_all("<Control-minus>", self.zoom_main_preview_keyboard_out)
    self.bind_all("<Control-KP_Subtract>", self.zoom_main_preview_keyboard_out)
    # FIX273B: śledzenie Ctrl/Shift niezależnie od event.state myszy.
    self.bind_all("<KeyPress-Control_L>", lambda _e: self.set_preview_modifier_key("ctrl", True), add="+")
    self.bind_all("<KeyPress-Control_R>", lambda _e: self.set_preview_modifier_key("ctrl", True), add="+")
    self.bind_all("<KeyRelease-Control_L>", lambda _e: self.set_preview_modifier_key("ctrl", False), add="+")
    self.bind_all("<KeyRelease-Control_R>", lambda _e: self.set_preview_modifier_key("ctrl", False), add="+")
    self.bind_all("<KeyPress-Shift_L>", lambda _e: self.set_preview_modifier_key("shift", True), add="+")
    self.bind_all("<KeyPress-Shift_R>", lambda _e: self.set_preview_modifier_key("shift", True), add="+")
    self.bind_all("<KeyRelease-Shift_L>", lambda _e: self.set_preview_modifier_key("shift", False), add="+")
    self.bind_all("<KeyRelease-Shift_R>", lambda _e: self.set_preview_modifier_key("shift", False), add="+")
    # FIX278W33: chwilowe narzędzie Pan jak w programach CAD — Spacja + LPM.
    self.bind_all("<KeyPress-space>", lambda _e: self.set_preview_modifier_key("space", True), add="+")
    self.bind_all("<KeyRelease-space>", lambda _e: self.set_preview_modifier_key("space", False), add="+")
    self.bind_all("<FocusOut>", self.reset_preview_modifier_keys_if_app_lost_focus, add="+")
    # FIX252Z: klawisz Delete kasuje aktualnie zaznaczony otwór/tekst z listy
    # albo obiekt zaznaczony na podglądzie. W polach edycyjnych Delete dalej
    # działa normalnie jako kasowanie znaku.
    self.bind_all("<Delete>", self.on_global_delete_key, add="+")
    self.bind_all("<KeyPress-Delete>", self.on_global_delete_key, add="+")
    # Klawisz Delete na bloku numerycznym jest raportowany osobno przez Tk.
    self.bind_all("<KP_Delete>", self.on_global_delete_key, add="+")
    self.bind_all("<KeyPress-KP_Delete>", self.on_global_delete_key, add="+")
    # FIX278W1734I: nie nadpisuj innych globalnych skrótów. Obsługa ruchu
    # zostaje dołączona do łańcucha bind_all i zawsze zwraca "break" po ruchu.
    for arrow_key in ["<Left>", "<Right>", "<Up>", "<Down>", "<Shift-Left>", "<Shift-Right>", "<Shift-Up>", "<Shift-Down>", "<Control-Left>", "<Control-Right>", "<Control-Up>", "<Control-Down>"]:
        self.bind_all(arrow_key, self.move_selected_preview_element_by_arrow, add="+")
    # FIX249J: globalne gaszenie dymków bez gaszenia ich w momencie tworzenia.
    self.bind_global_tooltip_autoclose_events()
    self.after(1800, self.save_window_layout)
    self.after(700, self.refresh_export_png_list)
    self.after(1100, self.run_startup_healthcheck)
    self.after(1300, lambda: self.validate_runtime_controller_contracts(strict=True))
    self.after(1500, self.check_untitled_recovery_on_startup)
    self._startup_bootstrap_ms = (time.perf_counter() - self._startup_bootstrap_t0) * 1000.0


def build_main_workspace(app):
    _sync_app_globals(app)
    self = app
    main = ttk.Frame(self, padding=8)
    self.main_container = main
    main.pack(fill="both", expand=True)

    # FIX236C: odzyskanie miejsca — usunięty stary nagłówek projektu,
    # pole tytułu i przycisk „Zastosuj tytuł”. Stan pliku jest w pasku statusu.
    self._build_top_status_bar(main)

    # Główny podział okna:
    # - lewa część: parametry i log
    # - prawa część: stały rysunek poglądowy
    content = ttk.PanedWindow(main, orient="horizontal")
    self.main_paned = content
    content.pack(fill="both", expand=True)

    # FIX238ZJ: lewa kolumna jest zwarta — docelowo ok. 25% szerokości okna.
    left_panel = ttk.Frame(content, width=300)
    right_panel = ttk.Frame(content, padding=2, width=950)
    # FIX236C: zapamiętujemy panele, żeby przełączać tryb dużego podglądu.
    self.left_panel = left_panel
    self.right_panel = right_panel

    content.add(left_panel, weight=1)
    content.add(right_panel, weight=3)
    # W540: separator korzysta z trwałego profilu proporcji podczas zmiany rozmiaru,
    # ale respektuje minimalną szerokość edytora i głównego podglądu.
    self.responsive_layout = ResponsiveLayoutManager(
        self,
        content,
        left_panel=left_panel,
        right_panel=right_panel,
        outer_frame=main,
        min_left=290,
        max_left=520,
        min_preview=560,
        default_ratio=0.20,
        debounce_ms=70,
    )
    self.after(800, lambda: self.apply_saved_or_default_sash(content))
    self.after(900, self._start_responsive_layout)

    left_panel.rowconfigure(0, weight=0)
    left_panel.rowconfigure(1, weight=1)
    left_panel.rowconfigure(2, weight=0)
    left_panel.columnconfigure(0, weight=1)

    self.tab_button_bar = tk.Frame(
        left_panel,
        bg="#dbeafe",
        bd=1,
        relief="solid",
        highlightthickness=1,
        highlightbackground="#93c5fd",
    )
    self.tab_button_bar.grid(row=0, column=0, sticky="ew", pady=(0, 4), padx=0)

    notebook = SimpleTabNotebook(left_panel)
    self.notebook = notebook
    notebook.grid(row=1, column=0, sticky="nsew")

    self.tab_case = self.create_scrollable_tab(notebook, "Obudowa")
    self.tab_lid = self.create_scrollable_tab(notebook, "Pokrywka")
    # Z116: komplet ustawień wyświetlacza ma własną, łatwo dostępną kartę.
    # Kontrolki nadal powstają w build_lid_tab, więc nazwy parametrów,
    # zapis projektów i kolejność inicjalizacji pozostają zgodne z Z115.
    self.tab_tft = self.create_scrollable_tab(notebook, "TFT")
    self.tab_screws = self.create_scrollable_tab(notebook, "Śruby")
    self.tab_posts = self.create_scrollable_tab(notebook, "Słupki")
    self.tab_pcb = self.create_scrollable_tab(notebook, "PCB")
    self.tab_lipo = self.create_scrollable_tab(notebook, "LiPo")
    self.tab_internal = self.create_scrollable_tab(notebook, "Wnętrze")
    self.tab_holes = self.create_scrollable_tab(notebook, "Otwory")
    self.tab_text = self.create_scrollable_tab(notebook, "Napisy / tekst")
    self.tab_panels = self.create_scrollable_tab(notebook, "Panele")
    self.tab_templates = self.create_scrollable_tab(notebook, "Szablony")
    self.tab_smart_case = self.create_scrollable_tab(notebook, "SMART / FAST")
    self.tab_preview_settings = self.create_scrollable_tab(notebook, "Podgląd")
    self.tab_export = self.create_scrollable_tab(notebook, "Eksport")
    self.tab_settings = self.create_scrollable_tab(notebook, "Settings")
    # W430: zakładki podstawowe powstają od razu, a cięższe narzędziowe
    # dopiero przy pierwszym wejściu. Strony Notebook są tworzone od razu,
    # dlatego pasek zakładek i zapis układu zachowują pełną zgodność.
    self.lazy_tabs = LazyTabRegistry(self, notebook)
    self.lazy_tabs.register(self.tab_templates, "Szablony", self._build_templates_tab)
    self.lazy_tabs.register(self.tab_smart_case, "SMART / FAST", self._build_smart_case_tab)
    self.lazy_tabs.register(self.tab_settings, "Settings", self._build_settings_tab)

    notebook.bind("<<NotebookTabChanged>>", self.on_notebook_tab_changed)
    self.build_custom_tab_button_bar()
    self.after(250, self.update_active_tab_marker)
    self.after(1000, self.apply_saved_selected_tab)
    self.after(1200, self.update_active_tab_marker)

    self._build_case_tab()
    self._build_lid_tab()
    self._build_screws_tab()
    self._build_internal_tab()
    self._build_holes_tab()
    self._build_text_tab()
    self._build_panels_tab()
    self._build_preview_settings_tab()
    self._build_preview_panel(right_panel)
    self._build_export_tab()

    # Jeśli zapisana konfiguracja wskazuje jedną z leniwych zakładek,
    # zostanie ona zbudowana przez zdarzenie zmiany strony.
    self.lazy_tabs.ensure_selected()

    # FIX241D/FIX242D: dodatkowe dymki dla ręcznie tworzonych pól oraz globalna pomoc dla przycisków/zaznaczeń.
    try:
        self.attach_manual_field_tooltips()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.attach_global_desktop_help()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX238V: po zbudowaniu wszystkich zakładek jawnie podpinamy
    # Cofnij/Ponów do formularzy specjalnych: Śruby, Otwory, Napisy.
    try:
        self.bind_object_editor_undo_controls()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX238ZJ: log UI domyślnie ukryty. Można go włączyć z zakładki Eksport.
    self.log_visible_var = tk.BooleanVar(value=False)
    self.log_frame = self.blue_label_frame(left_panel, text="Log", padding=6)
    self.log_frame.columnconfigure(0, weight=1)

    self.log = tk.Text(self.log_frame, height=5, wrap="word")
    self.log.grid(row=0, column=0, sticky="ew", padx=6, pady=6)
    self._log_panel_grid_info = {"row": 2, "column": 0, "sticky": "ew", "pady": (8, 0)}



class AppBootstrapWorkspaceController:
    def __init__(self, app):
        self.app = app

    def initialize_application(self):
        return initialize_application(self.app)

    def build_main_workspace(self):
        return build_main_workspace(self.app)
